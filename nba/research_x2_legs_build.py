#!/usr/bin/env python3
"""
X2 LEGS: clean, pre-tip leg table nba_research.x2_legs (one row per game_date, app, player, prop, line, side) from the WINDOW board snapshot.
Writes ONLY nba_research.x2_legs. Reads board_snapshots / fliff_pickem_board / board_tiers_v2 / pp_mined_leg / pp_leg_price / ud_line_flags /
game_lines_snapshots / nba_stats logs in date chunks and computes in pandas.

Capture selection (pre-tip):
  backfilled history (event_id not 'live-*'): per event the latest snapshot_ts before the day's earliest tip; an event with none takes the
      latest before its own tip (late_capture = true).
  live archive (event_id 'live-*'): the upsert keeps old rows of pulled lines, so only the rows of ONE capture (fetched_at) are used: the latest
      capture before the day's earliest tip; if none, the latest before the leg's own tip (late_capture = true).
  A row captured at or after its own game's tip is never used.
As-of rule: every form number uses game-log rows with game_date STRICTLY BEFORE the leg's game_date (np.searchsorted side='left').

Env: X2_DATES=YYYY-MM-DD,...  or X2_FROM / X2_TO ; X2_WRITE=1 to write (default: dry run); X2_CHUNK days (default 7).
"""
import os
import time
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg

import nba_names as NN
import grade_board_outcomes as G

T0 = time.time()
DFS = ["prizepicks", "prizepicks_promo", "underdog", "sleeper", "betr", "betr_us_dfs", "pick6"]
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "bovada", "betonlineag", "fanatics", "pinnacle", "novig", "prophetx"]
APPNAME = {"prizepicks": "prizepicks", "prizepicks_promo": "prizepicks", "underdog": "underdog", "sleeper": "sleeper",
           "betr": "betr", "betr_us_dfs": "betr", "pick6": "pick6", "fliff": "fliff_sb"}
PROP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks",
        "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
        "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
BOOKCOL = {"pinnacle": "p_pin", "draftkings": "p_dk", "fanduel": "p_fd", "betmgm": "p_mgm", "bovada": "p_bov",
           "novig": "p_nov", "prophetx": "p_px"}
PERIOD = ("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")
DEC137 = 1 + 100 / 137
LOGCOLS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "ftm", "fta", "fgm", "fga", "fg3a", "oreb", "dreb", "pf"]
OVERRIDES = dict(NN.NAME_OVERRIDES)
OVERRIDES.update(G.NAME_OVERRIDES)

COLS = ["game_date", "season", "app", "player_id", "name_key", "prop", "line", "side", "line_type", "is_alt", "playable", "mult", "mult_src",
        "mult_model", "mult_quote2", "promo_mult", "team", "opp", "is_home", "game_id", "snapshot_ts", "commence_time", "mins_to_tip",
        "late_capture", "stat_actual", "won", "void", "void_reason", "p_mkt", "n_books", "p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px", "hr5", "hr10", "hr20", "hr_season",
        "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "gp", "spread", "total", "gl_src", "b2b", "opp_b2b"]
INT_COLS = {"player_id", "won", "n_books", "rest_days", "gp"}
BOOL_COLS = {"is_alt", "playable", "is_home", "late_capture", "void", "b2b", "opp_b2b"}
DDL = """CREATE TABLE IF NOT EXISTS nba_research.x2_legs (
 game_date date NOT NULL, season text NOT NULL, app text NOT NULL, player_id int, name_key text NOT NULL, prop text NOT NULL, line real NOT NULL,
 side text NOT NULL, line_type text NOT NULL, is_alt boolean, playable boolean, mult real, mult_src text NOT NULL, mult_model real,
 mult_quote2 real, promo_mult real, team text, opp text, is_home boolean, game_id text, snapshot_ts timestamptz, commence_time timestamptz,
 mins_to_tip real, late_capture boolean, stat_actual real, won smallint, void boolean, void_reason text, p_mkt real, n_books smallint,
 p_pin real, p_dk real, p_fd real, p_mgm real, p_bov real, p_nov real, p_px real, hr5 real, hr10 real, hr20 real, hr_season real, mean10 real, sd10 real, mean20 real, sd20 real, min5 real, min10 real,
 rest_days smallint, gp smallint, spread real, total real, gl_src text, b2b boolean, opp_b2b boolean)"""


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def season_of(d):
    y = d.year if d.month >= 9 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


# determinism test hook: a seed shuffles every raw read BEFORE the canonical sort, so two seeds must give identical legs
SHUFFLE = [int(os.environ["X2_SHUFFLE"]) if os.environ.get("X2_SHUFFLE") else None]


def canon(df):
    """canonical row order (every column, stable): nothing downstream may depend on the order Postgres returns rows in"""
    if len(df) > 1:
        if SHUFFLE[0] is not None:
            df = df.sample(frac=1, random_state=SHUFFLE[0])
        df = df.sort_values(list(df.columns), kind="mergesort", na_position="last").reset_index(drop=True)
    return df


def q(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return canon(pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description]))


# ---------------------------------------------------------------- game logs (loaded once)
class Logs:
    def __init__(self, conn):
        sel = "nba_player_id::bigint pid, game_date, season, game_id, matchup, min::float8 AS mins, nba_fantasy_pts::float8 fp, " + \
              ", ".join(f"{c}::float8 {c}" for c in LOGCOLS)
        df = q(conn, f"SELECT {sel} FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' UNION ALL "
                     f"SELECT {sel} FROM nba_stats.player_game_log_postseason WHERE game_date >= '2023-10-01'")
        df = df.dropna(subset=["pid", "game_date"]).drop_duplicates(["pid", "game_date"])
        log(f"game logs: {len(df):,} rows {df.game_date.min()} .. {df.game_date.max()}")
        nm = q(conn, "SELECT player_id::bigint pid, display_name, norm_name FROM nba_ref.player_name_map")
        # a player has one register row plus "alias -> X" rows under the same player_id: keep EVERY name, never let an alias row
        # replace the register name (its display_name is the text "alias -> ...", its norm_name is the alias spelling)
        self.names_of = defaultdict(set)
        for p, d, n in zip(nm.pid, nm.display_name, nm.norm_name):
            alias = str(d or "").startswith("alias ->")
            for x in (n, None if alias else d):
                if x and NN.norm_name(x):
                    self.names_of[int(p)].add(NN.norm_name(x))
        self.global_pid = defaultdict(set)
        for p, ns in self.names_of.items():
            for n in ns:
                self.global_pid[n].add(p)
        # quarters (repo files, same source the grader uses)
        quarter = {}
        for slug in ("2023_24", "2024_25", "2025_26", "2026_27"):
            for qq in (1, 2, 3, 4):
                recs = G._optional_records(f"nba_player_game_log_q{qq}_{slug}.json") + \
                    G._optional_records(f"nba_player_game_log_q{qq}_postseason_{slug}.json")
                for x in recs:
                    quarter[(int(x.get("PLAYER_ID")), str(x.get("GAME_DATE"))[:10], qq)] = x
        log(f"quarter rows: {len(quarter):,}")
        qdates = defaultdict(set)
        for (_p, d, qq) in quarter:
            qdates[qq].add(d)
        self.rec, self.by_player, self.season_names, self.team_day = {}, defaultdict(list), defaultdict(dict), {}
        votes = defaultdict(lambda: defaultdict(int))
        for r in df.sort_values("game_date", kind="mergesort").itertuples(index=False):
            pid, d = int(r.pid), r.game_date
            rec = {c.upper(): (getattr(r, c) if getattr(r, c) is not None and getattr(r, c) == getattr(r, c) else 0.0) for c in LOGCOLS}
            rec["NBA_FANTASY_PTS"] = r.fp if r.fp is not None and r.fp == r.fp else None
            mins = r.mins if r.mins is not None and r.mins == r.mins else 0.0
            parts = str(r.matchup or "").split()
            team = parts[0] if parts else None
            opp = parts[-1] if parts else None
            home = None if len(parts) < 3 else ("vs" in parts[1])
            rec.update(MIN=mins, played=mins > 0, team=team, opp=opp, home=home, game_id=r.game_id)
            ds = d.isoformat()
            qs = {qq: quarter.get((pid, ds, qq)) for qq in (1, 2, 3, 4)}
            if all(ds in qdates[qq] for qq in (1, 2, 3, 4)):
                rec["QDATA"] = True
                for qq in (1, 2, 3, 4):
                    rec[f"PTS_Q{qq}"] = (qs[qq].get("PTS") or 0) if qs[qq] is not None else 0
            for col in ("PTS", "REB", "AST", "FG3M"):
                for qq in (1, 2, 3, 4):
                    if qs[qq] is not None:
                        rec[f"{col}_Q{qq}"] = qs[qq].get(col) or 0
                if qs[1] is not None and qs[2] is not None:
                    rec[f"{col}_H1"] = (qs[1].get(col) or 0) + (qs[2].get(col) or 0)
                if qs[3] is not None and qs[4] is not None:
                    rec[f"{col}_H2"] = (qs[3].get(col) or 0) + (qs[4].get(col) or 0)
            self.rec[(pid, d)] = rec
            self.by_player[pid].append((d, rec))
            for n in self.names_of.get(pid, ()):
                self.season_names[season_of(d)].setdefault(n, set()).add(pid)
            if team:
                votes[(team, d)][(opp, home, r.game_id)] += 1
        # one wrong player row must not decide a team's opponent: majority of rows, text order on a tie
        self.team_day = {k: max(v.items(), key=lambda kv: (kv[1], str(kv[0])))[0] for k, v in votes.items()}
        self.alias = {s: NN.build_alias_index(set(m)) for s, m in self.season_names.items()}
        self.dates = {d for _, d in self.rec}
        self._vals, self._res = {}, {}

    def resolve(self, key, season):
        """board name key -> player_id or None. Season-active players first; ambiguous names stay unresolved."""
        k = (key, season)
        if k in self._res:
            return self._res[k]
        act = self.season_names.get(season, {})
        pid = None
        hit = next((c for c in (key, OVERRIDES.get(key)) if c and c in act), None)
        if hit:
            pid = next(iter(act[hit])) if len(act[hit]) == 1 else None
        else:
            g = self.global_pid.get(key) or self.global_pid.get(OVERRIDES.get(key) or "")
            cand = self.alias.get(season, {}).get((key[-6:], key[0])) if len(key) >= 6 else None
            if g and len(g) == 1:
                pid = next(iter(g))          # exact name known league-wide, not yet in this season's logs
            elif cand and len(act[cand]) == 1:
                pid = next(iter(act[cand]))
        self._res[k] = pid
        return pid

    def stat_fn(self, base):
        m = G.QUARTERS_N.match(base)
        if m:
            n = int(m.group(1))
            return lambda r: G.quarters_with(r, n)
        if base in G.YES_NO:
            return lambda r: 1.0 if G.dd(r) else 0.0
        if base in G.YES_NO_TD:
            return lambda r: 1.0 if G.td(r) else 0.0
        return G.BASE.get(base)

    def values(self, pid, base):
        """(date ordinals, values, minutes) over this player's PLAYED games; value nan when the stat is not available for a game."""
        k = (pid, base)
        if k not in self._vals:
            fn = self.stat_fn(base)
            ds, vs, ms = [], [], []
            for d, r in self.by_player.get(pid, []):
                if not r["played"]:
                    continue
                try:
                    v = float(fn(r)) if fn else np.nan
                except (KeyError, TypeError):
                    v = np.nan
                ds.append(d.toordinal())
                vs.append(v)
                ms.append(r["MIN"])
            self._vals[k] = (np.array(ds), np.array(vs, dtype=float), np.array(ms, dtype=float))
        return self._vals[k]

    def last_team(self, pid, d):
        t = None
        for dd_, r in self.by_player.get(pid, []):
            if dd_ >= d:
                break
            t = r["team"]
        return t


# ---------------------------------------------------------------- capture selection
def select_capture(df):
    """needs game_date, book, event_id, snapshot_ts, fetched_at, tip (leg's game tip, may be NaT), first_tip"""
    live = df.event_id.astype(str).str.startswith("live-")
    cap = df.fetched_at.where(live, df.snapshot_ts)
    df = df.assign(cap=cap, grp=np.where(live, "live", df.event_id.astype(str)))
    own = df.tip.fillna(df.first_tip)
    df = df[own.isna() | (df.cap < own)]
    if not len(df):
        return df.assign(late_capture=False)
    keys = ["game_date", "book", "grp"]
    early = df.first_tip.isna() | (df.cap < df.first_tip)
    best_early = df[early].groupby(keys).cap.max().rename("t_early")
    best_any = df.groupby(keys).cap.max().rename("t_any")
    df = df.join(best_early, on=keys).join(best_any, on=keys)
    has = df.t_early.notna()
    target = df.t_early.where(has, df.t_any)
    df = df[df.cap == target].copy()
    df["late_capture"] = df.t_early.isna()
    return df.drop(columns=["t_early", "t_any", "grp"])


def ts(s):
    return pd.to_datetime(s, utc=True)


# ParlayAPI (16-char event_id) filed Bovada combo markets under the single-stat key in captures up to 11-04 (X2_PMKT_AUDIT.md).
# Those ParlayAPI rows are excluded; the Odds API (32-char) Bovada rows are clean and stay. After 11-04 the payload text is checked.
BOVADA_END = date(2026, 11, 4)
BOV_RE = r"^player_(points|rebounds|assists)"
BOV_EXCLUDED = {}


def parlay_mismatch(conn, d):
    """ParlayAPI Bovada items of this date whose market text does not match the stat of their market_key (0 = defect absent)"""
    return conn.execute("""
        SELECT count(*) FROM nba_market.parlay_props_captures c,
               jsonb_array_elements(CASE WHEN jsonb_typeof(c.payload)='array' THEN c.payload ELSE '[]'::jsonb END) it
        WHERE c.capture_date = %s AND c.label = 'window' AND it->>'bookmaker' = 'bovada'
          AND it->>'market_key' ~ '^player_(points|rebounds|assists)(_alternate)?

def base_market(mk):
    return mk.replace("_alternate", "").replace("_promo", "")


def prop_of(base):
    s = base[7:] if base.startswith("player_") else base
    for suf in PERIOD:
        if s.endswith(suf):
            return PROP.get(s[:-3], s[:-3]) + suf
    return PROP.get(s, s)


def side_of(s):
    return "O" if str(s).lower()[:1] in ("o", "y", "m", "h") else "U"


def process(conn, L, teams, a, b, stats):
    board = pull_board(conn, a, b, DFS + ["fliff"])
    books = pull_board(conn, a, b, BOOKS)
    fp = q(conn, """SELECT game_date, snapshot_ts, player, prop, line::float8 line, option_type, multiplier::float8 multiplier, team, tip_utc
                    FROM nba_market.fliff_pickem_board WHERE game_date BETWEEN %s AND %s AND label = 'window'""", (a, b))
    if not len(board) and not len(fp):
        return pd.DataFrame(columns=COLS)
    for df in (board, books):
        for c in ("snapshot_ts", "fetched_at", "commence_time"):
            df[c] = ts(df[c])
    # ---- tips: calendar first, then the board's own commence times
    cal = q(conn, "SELECT game_date, home_team_tricode h, away_team_tricode a, game_datetime_utc t FROM nba_calendar.games "
                  "WHERE game_date BETWEEN %s AND %s", (a, b))
    team_tip = {}
    for r in cal.itertuples(index=False):
        for t in (r.h, r.a):
            team_tip[(r.game_date, t)] = pd.Timestamp(r.t).tz_convert("UTC") if r.t is not None else pd.NaT
    ev = pd.concat([x[["game_date", "home_team", "away_team", "commence_time"]] for x in (board, books)])
    ev = ev.dropna(subset=["home_team", "commence_time"]).groupby(["game_date", "home_team", "away_team"]).commence_time.min()
    for (gd, h, aw), t in ev.items():
        for tm in (teams.get(h), teams.get(aw)):
            if tm:
                team_tip.setdefault((gd, tm), t)
    first = defaultdict(list)
    for (gd, _t), t in team_tip.items():
        if pd.notna(t):
            first[gd].append(t)
    for x in (board, books):
        for gd, t in x.groupby("game_date").commence_time.min().items():
            if pd.notna(t):
                first[gd].append(t)
    first_tip = {gd: min(v) for gd, v in first.items()}

    def enrich(df):
        """name key, player id, team, leg tip"""
        keys = {p: NN.norm_name(p) for p in df.player.unique()}
        df["name_key"] = df.player.map(keys)
        df["season"] = [season_of(d) for d in df.game_date]
        # a combo leg ("A + B") has no single player: the suffix alias rule must never see the glued key
        pids = [L.resolve(k, s) if k and " + " not in str(pl) else None for k, s, pl in zip(df.name_key, df.season, df.player)]
        df["pid"] = pd.Series(pids, index=df.index, dtype="object")
        team, tip = [], []
        for pid, gd, h, aw, ct in zip(pids, df.game_date, df.home_team, df.away_team, df.commence_time):
            t = None
            if pid is not None:
                pair = {teams.get(h), teams.get(aw)} - {None}
                t = L.last_team(pid, gd)
                today = L.rec.get((pid, gd))
                if today:
                    t = today["team"]          # identity only (today's club, e.g. after a trade); never used in a form number
                if pair and t not in pair:
                    t = None
            team.append(t)
            tip.append(ct if pd.notna(ct) else team_tip.get((gd, t), pd.NaT))
        df["team"] = pd.Series(team, index=df.index, dtype="object")
        df["tip"] = ts(pd.Series(tip, index=df.index, dtype="object"))
        df["first_tip"] = ts(pd.Series([first_tip.get(d) for d in df.game_date], index=df.index, dtype="object"))
        return df

    # ---- DFS boards + Fliff sportsbook
    out = []
    if len(board):
        board = enrich(board)
        n0 = board.groupby("book").size()
        board = select_capture(board)
        for k, v in n0.items():
            stats[f"raw_{k}"] += int(v)
        for k, v in board.groupby("book").size().items():
            stats[f"sel_{k}"] += int(v)
    if len(board):
        board["app"] = board.book.map(APPNAME)
        board["base"] = board.market_key.map(base_market)
        board["prop"] = board.base.map(prop_of)
        board["s"] = board.side.map(side_of)
        board["is_alt"] = board.market_key.str.endswith("_alternate")
        board["promo"] = board.market_key.str.endswith("_promo") | (board.book == "prizepicks_promo")
        pp_live = board.book.str.startswith("prizepicks") & board.event_id.astype(str).str.startswith("live-")
        board["snap"] = board.fetched_at.where(pp_live, board.snapshot_ts)
        out.append(board)
    if len(fp):
        fp = fp.rename(columns={"prop": "fprop", "team": "fteam"})
        fp["snapshot_ts"] = ts(fp.snapshot_ts)
        fp["tip_utc"] = ts(fp.tip_utc)
        fp["home_team"] = None
        fp["away_team"] = None
        fp["commence_time"] = fp.tip_utc
        fp["book"] = "fliff_pickem"
        fp["event_id"] = "live-fp"
        fp["fetched_at"] = fp.snapshot_ts
        fp["price"] = None
        fp = enrich(fp)
        stats["raw_fliff_pickem"] += len(fp)
        fp = select_capture(fp)
        stats["sel_fliff_pickem"] += len(fp)
        if len(fp):
            fp["app"] = "fliff"
            fp["prop"] = fp.fprop
            inv = {v: "player_" + k for k, v in PROP.items()}
            fp["base"] = fp.fprop.map(inv).fillna("player_" + fp.fprop)
            fp["market_key"] = fp.base
            fp["s"] = np.where(fp.option_type == 0, "O", "U")
            fp["is_alt"] = False
            fp["promo"] = False
            fp["snap"] = fp.snapshot_ts
            out.append(fp)
    if not out:
        return pd.DataFrame(columns=COLS)
    df = pd.concat(out, ignore_index=True)

    # ---- one row per key (main before alternate before promo; promo multiplier kept beside)
    key = ["game_date", "app", "name_key", "prop", "line", "s"]
    promo = df[df.promo.astype(bool)].drop_duplicates(key)[key + ["multiplier"]].rename(columns={"multiplier": "promo_mult"})
    df["rank"] = df.promo.astype(int) * 2 + df.is_alt.astype(int)
    n1 = len(df)
    df = df.sort_values(key + ["rank", "snap"], ascending=[True] * len(key) + [True, False]).drop_duplicates(key).reset_index(drop=True)
    stats["dup_rows_collapsed"] += n1 - len(df)
    df = df.merge(promo, on=key, how="left")
    df["promo"] = df.promo.astype(bool)
    df["is_alt"] = df.is_alt.astype(bool)

    # ---- line type and multiplier
    n = len(df)
    lt = np.where(df.promo, "promo", np.where(df.is_alt, "alternate", "regular")).astype(object)
    mult = np.full(n, np.nan)
    src = np.full(n, "missing", dtype=object)
    model = np.full(n, np.nan)
    quote = np.full(n, np.nan)
    playable = np.ones(n, dtype=bool)
    m = pd.to_numeric(df.multiplier, errors="coerce").values.astype(float)
    price = pd.to_numeric(df.price, errors="coerce").values.astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        dec = np.where(price > 0, 1 + price / 100.0, 1 + 100.0 / -price)

    pp = (df.app == "prizepicks").values
    if pp.any():
        tiers = q(conn, """SELECT game_date, player, base_market, side, line::float8 line, kind FROM nba_market.board_tiers_v2
                           WHERE bookmaker='prizepicks' AND snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        tk = {(r.game_date, NN.norm_name(r.player), base_market(r.base_market), side_of(r.side), round(r.line, 2)): r.kind
              for r in tiers.itertuples(index=False)}
        pl = q(conn, """SELECT game_date, nm, base_market, side, line::float8 line, kind, factor::float8 factor FROM nba_market.pp_leg_price
                        WHERE snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        pk = {(r.game_date, NN.norm_name(r.nm), r.base_market, side_of(r.side), round(r.line, 2)): (r.kind, r.factor)
              for r in pl.itertuples(index=False)}
        mined = q(conn, """SELECT (quoted_at AT TIME ZONE 'America/New_York')::date game_date, player, base_market, side, line::float8 line, kind,
                                  quoted_at, factor_mined::float8 f, two_pick_power::float8 tp FROM nba_market.pp_mined_leg
                           WHERE quoted_at >= %s AND quoted_at < %s AND base_market IS NOT NULL AND kind IN ('goblin','demon')""",
                  (a, b + timedelta(days=2)))
        mk_ = {}
        for r in mined.sort_values("quoted_at").itertuples(index=False):
            ft = first_tip.get(r.game_date)
            if ft is not None and pd.Timestamp(r.quoted_at).tz_convert("UTC") >= ft:
                continue
            mk_[(r.game_date, NN.norm_name(r.player), r.base_market, side_of(r.side), round(r.line, 2))] = (r.kind, r.f, r.tp)
        std = df[pp & ~df.is_alt.values & ~df.promo.values].groupby(["game_date", "name_key", "prop"]).line.first().to_dict()
        gds, nks, bases, ss, lns, props = df.game_date.values, df.name_key.values, df.base.values, df.s.values, df.line.values, df["prop"].values
        alts, promos = df.is_alt.values, df.promo.values
        for i in np.flatnonzero(pp):
            gd, nk, base, s, line = gds[i], nks[i], bases[i], ss[i], round(float(lns[i]), 2)
            k = (gd, nk, base, s, line)
            if promos[i]:
                continue
            if alts[i]:
                kind = tk.get(k) or (pk.get(k) or (None,))[0]
                if kind not in ("goblin", "demon"):
                    kind = mk_.get(k, (None,))[0]
                    if s == "U" and kind in ("goblin", "demon"):   # the quote carries PrizePicks' line label; we label by direction
                        kind = "demon" if kind == "goblin" else "goblin"
                if kind not in ("goblin", "demon"):
                    sl = std.get((gd, nk, props[i]))
                    if s == "O":
                        kind = "demon" if price[i] == 100 else "goblin"
                    elif sl is not None and line != sl:
                        kind = "goblin" if line > sl else "demon"
                    else:
                        kind = "alternate"
                lt[i] = kind
            else:
                mult[i], src[i] = 1.0, "table_constant"
                continue
            q_ = mk_.get(k)
            p_ = pk.get(k)
            if p_ and p_[1] is not None and p_[1] == p_[1]:
                model[i] = p_[1]
            if q_ and q_[1] is not None and q_[1] == q_[1]:
                mult[i], src[i], quote[i] = q_[1], "captured", q_[2]
            elif not np.isnan(model[i]):
                src[i] = "modelled"

    apps = df.app.values
    alts, promos = df.is_alt.values, df.promo.values
    livecap = df.event_id.astype(str).str.startswith("live-").values
    for i in np.flatnonzero(np.isin(apps, ["underdog", "pick6"])):
        if not np.isnan(m[i]):
            # backfilled main lines are exactly 1.0 with the placeholder price -137 on every row: a feed default, not a quoted multiplier
            dflt = (not livecap[i]) and (not alts[i]) and (not promos[i]) and m[i] == 1.0 and price[i] == -137
            mult[i], src[i] = m[i], ("default" if dflt else "captured")
        elif apps[i] == "underdog":
            if price[i] == -137:
                mult[i], src[i] = 1.0, "default"
            elif price[i] == price[i]:
                mult[i], src[i] = round(float(dec[i]) / DEC137, 3), "price_derived"
        if not promos[i] and not np.isnan(mult[i]):
            lt[i] = "regular" if abs(mult[i] - 1) < 0.005 else ("higher_payout" if mult[i] > 1 else "lower_payout")
    for i in np.flatnonzero(np.isin(apps, ["sleeper", "fliff"])):
        if not np.isnan(m[i]):
            mult[i], src[i] = m[i], "captured"
    for i in np.flatnonzero(apps == "fliff_sb"):
        if not np.isnan(dec[i]):
            mult[i], src[i] = dec[i], "captured"
    # Betr: the feed carries no multiplier (live: no price either; 2025-26: the -137 placeholder on every row) -> NULL / missing

    # Underdog rows the app does not actually offer (alternate rungs of prediction-market lines)
    if (apps == "underdog").any():
        fl = q(conn, """SELECT game_date, player, market_key, line::float8 line FROM nba_market.ud_line_flags
                        WHERE hide AND snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        hid = {(r.game_date, r.player, r.market_key, round(r.line, 2)) for r in fl.itertuples(index=False)}
        if hid:
            for i in np.flatnonzero(apps == "underdog"):
                if (df.game_date.iat[i], df.player.iat[i], df.market_key.iat[i], round(float(df.line.iat[i]), 2)) in hid:
                    playable[i] = False

    # ---- market consensus at the window (two-way devig per book, mean across books)
    mkt = {}
    if len(books):
        books = enrich(books)
        books = select_capture(books)
        books["base"] = books.market_key.map(base_market)
        books["s"] = books.side.map(side_of)
        books["who"] = [str(p) if p is not None and p == p else k for p, k in zip(books.pid, books.name_key)]
        pr = pd.to_numeric(books.price, errors="coerce").astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            books["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
        books = books[pr.notna() & (pr > -100000) & (pr != 0)]
        k4 = ["game_date", "who", "base", "line", "book"]
        books = books.sort_values("market_key").drop_duplicates(k4 + ["s"])
        w = books.set_index(k4 + ["s"]).ip.unstack("s")
        if "O" in w and "U" in w:
            w = w.dropna(subset=["O", "U"])
            w["p"] = w.O / (w.O + w.U)
            w = w.reset_index()
            agg = w.groupby(["game_date", "who", "base", "line"]).p.agg(["mean", "count"])
            per = {c: w[w.book == bk].groupby(["game_date", "who", "base", "line"]).p.mean().to_dict() for bk, c in BOOKCOL.items()}
            for k, mean, cnt in zip(agg.index, agg["mean"], agg["count"]):
                mkt[k] = (mean, int(cnt), {c: per[c].get(k) for c in per})

    # ---- game lines: the window snapshot, else the morning one; only rows stamped before the tip
    gl = q(conn, """SELECT game_date, snapshot_label, home_team, away_team, commence_time, snapshot_ts, market, outcome, point::float8 point
                    FROM nba_market.game_lines_snapshots WHERE game_date BETWEEN %s AND %s AND market IN ('spreads','totals')
                      AND snapshot_label IN ('window','morning')""", (a, b))
    lines = {}
    if len(gl):
        gl = gl[ts(gl.snapshot_ts) < ts(gl.commence_time)]
        for lab in ("morning", "window"):          # window overwrites morning
            g = gl[gl.snapshot_label == lab]
            sp = g[g.market == "spreads"].groupby(["game_date", "outcome"]).point.median()
            tot = g[(g.market == "totals") & (g.outcome == "Over")].groupby(["game_date", "home_team", "away_team"]).point.median()
            totals = {}
            for (gd, h, aw), v in tot.items():
                totals[(gd, teams.get(h))] = v
                totals[(gd, teams.get(aw))] = v
            for (gd, o), v in sp.items():
                t = teams.get(o)
                lines[(gd, t)] = (v, totals.get((gd, t)), lab)

    # ---- outcome, form, context
    res = {c: [None] * n for c in ("opp", "is_home", "game_id", "stat_actual", "won", "void", "void_reason", "p_mkt", "n_books", "p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px",
                                   "hr5", "hr10", "hr20", "hr_season", "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "gp",
                                   "spread", "total", "gl_src", "b2b", "opp_b2b")}
    teams_played = defaultdict(set)
    for (t, d) in L.team_day:
        teams_played[d].add(t)
    cal_games = {}
    for r in cal.itertuples(index=False):
        cal_games[(r.game_date, r.h)] = (r.a, True)
        cal_games[(r.game_date, r.a)] = (r.h, False)
    for i, (gd, season, pid, player, base, line, s, team, nk) in enumerate(zip(df.game_date, df.season, df.pid, df.player, df.base, df.line,
                                                                           df.s, df.team, df.name_key)):
        pid = None if pid is None or pid != pid else int(pid)
        team = team if isinstance(team, str) else None
        line = float(line)
        who = str(pid) if pid is not None else nk
        mm = mkt.get((gd, who, base, line))
        if mm:
            res["p_mkt"][i] = mm[0] if s == "O" else 1 - mm[0]
            res["n_books"][i] = mm[1]
            for c_, v_ in mm[2].items():
                if v_ is not None and v_ == v_:
                    res[c_][i] = v_ if s == "O" else 1 - v_
        if team:
            tg = L.team_day.get((team, gd))
            if tg:
                res["opp"][i], res["is_home"][i], res["game_id"][i] = tg
            elif (gd, team) in cal_games:
                res["opp"][i], res["is_home"][i] = cal_games[(gd, team)]
            ln = lines.get((gd, team))
            if ln:
                res["spread"][i], res["total"][i], res["gl_src"][i] = ln
            y = gd - timedelta(days=1)
            res["b2b"][i] = team in teams_played.get(y, ())
            if res["opp"][i]:
                res["opp_b2b"][i] = res["opp"][i] in teams_played.get(y, ())
        # ----- outcome
        act, reason = None, None
        yn = base in G.YES_NO or base in G.YES_NO_TD
        eff = 0.5 if yn else line
        if base in G.COMBO:
            parts = [NN.norm_name(p) for p in str(player).split(" + ")]
            pids = [L.resolve(p, season) for p in parts]
            if len(parts) != 2 or None in pids:
                reason = "unmatched_player"
            elif gd not in L.dates:
                reason = "no_boxscore"
            else:
                rr = [L.rec.get((p, gd)) for p in pids]
                if any(r is None or not r["played"] for r in rr):
                    reason = "dnp"
                else:
                    act = float(sum(r[G.COMBO[base]] or 0 for r in rr))
        elif pid is None:
            reason = "unmatched_player"
        elif gd not in L.dates:
            reason = "no_boxscore"
        else:
            r = L.rec.get((pid, gd))
            if r is None:
                lt_team = team or L.last_team(pid, gd)
                reason = "dnp" if (lt_team is None or lt_team in teams_played.get(gd, ())) else "game_not_found"
            elif not r["played"]:
                reason = "dnp"
            else:
                fn = L.stat_fn(base)
                if fn is None:
                    reason = "no_stat"
                else:
                    try:
                        act = float(fn(r))
                    except (KeyError, TypeError):
                        reason = "no_stat"
        if act is not None:
            res["stat_actual"][i] = act
            if abs(act - eff) < 1e-6:
                reason = "push"
            else:
                res["won"][i] = int((act > eff) == (s == "O"))
        res["void_reason"][i] = reason
        res["void"][i] = reason in ("dnp", "push", "game_not_found")
        # ----- as-of form (strictly before gd)
        if pid is None or base in G.COMBO:
            continue
        ds, vs, ms = L.values(pid, base)
        if not len(ds):
            res["gp"][i] = 0
            continue
        idx = int(np.searchsorted(ds, gd.toordinal(), side="left"))
        i0 = int(np.searchsorted(ds, date(int(season[:4]), 9, 1).toordinal(), side="left"))
        res["gp"][i] = max(idx - i0, 0)
        if idx == 0:
            continue
        res["rest_days"][i] = min(gd.toordinal() - int(ds[idx - 1]), 999)
        res["min5"][i] = float(ms[max(0, idx - 5):idx].mean())
        res["min10"][i] = float(ms[max(0, idx - 10):idx].mean())
        hv = vs[:idx]
        v = hv[np.isfinite(hv)]
        if not len(v):
            continue

        def rate(x):
            x = x[np.abs(x - eff) > 1e-6]
            if not len(x):
                return None
            o = float((x > eff).mean())
            return o if s == "O" else 1 - o

        res["hr5"][i] = rate(v[-5:])
        res["hr10"][i] = rate(v[-10:])
        res["hr20"][i] = rate(v[-20:])
        sv = vs[i0:idx]
        res["hr_season"][i] = rate(sv[np.isfinite(sv)])
        for w_ in (10, 20):
            x = v[-w_:]
            res[f"mean{w_}"][i] = float(x.mean())
            res[f"sd{w_}"][i] = float(x.std(ddof=1)) if len(x) > 1 else None

    for c, v in res.items():
        df[c] = pd.Series(v, index=df.index, dtype="object")
    df["line_type"] = lt
    df["mult"] = mult
    df["mult_src"] = src
    df["mult_model"] = model
    df["mult_quote2"] = quote
    df["playable"] = playable
    df["player_id"] = df.pid
    df["side"] = df.s
    df["snapshot_ts"] = df.snap
    df["commence_time"] = df.tip
    df["mins_to_tip"] = (df.tip - df.snap).dt.total_seconds() / 60.0
    return df[COLS].copy()


def clean(v, c):
    if v is None or v is pd.NaT or v is pd.NA:
        return None
    if isinstance(v, (float, np.floating)) and v != v:
        return None
    if c in INT_COLS:
        return int(v)
    if c in BOOL_COLS:
        return bool(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


def write(conn, df, dates):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("DELETE FROM nba_research.x2_legs WHERE game_date = ANY(%s)", (dates,))
            with cur.copy("COPY nba_research.x2_legs (" + ", ".join(COLS) + ") FROM STDIN") as cp:
                for row in df.itertuples(index=False, name=None):
                    cp.write_row([clean(v, c) for v, c in zip(row, COLS)])


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    do_write = os.environ.get("X2_WRITE") == "1"
    size0 = conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    log(f"db size before {size0}; write={do_write}")
    tm = q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    teams = dict(zip(tm.full_name, tm.abbreviation))
    teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    L = Logs(conn)
    if do_write:
        conn.execute(DDL)
    if os.environ.get("X2_DATES"):
        chunks = [(date.fromisoformat(d), date.fromisoformat(d)) for d in os.environ["X2_DATES"].split(",")]
    else:
        a, b = date.fromisoformat(os.environ["X2_FROM"]), date.fromisoformat(os.environ["X2_TO"])
        step = int(os.environ.get("X2_CHUNK", "7"))
        chunks = []
        while a <= b:
            e = min(b, a + timedelta(days=step - 1))
            chunks.append((a, e))
            a = e + timedelta(days=1)
    stats = defaultdict(int)
    total = 0
    for a, b in chunks:
        df = process(conn, L, teams, a, b, stats)
        total += len(df)
        if do_write:
            write(conn, df, [a + timedelta(days=i) for i in range((b - a).days + 1)])
        log(f"{a}..{b}: {len(df):,} legs (total {total:,})" + (" | " + str(df.groupby('app').size().to_dict()) if len(df) else ""))
        if len(chunks) <= 12 and len(df):
            summary(df)
        time.sleep(1)
    log("capture stats " + str(dict(sorted(stats.items()))))
    if do_write:
        conn.execute("CREATE INDEX IF NOT EXISTS x2_legs_app_date ON nba_research.x2_legs (app, game_date)")
        conn.execute("ANALYZE nba_research.x2_legs")
        r = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_legs')), "
                         "pg_size_pretty(pg_database_size(current_database()))").fetchone()
        log(f"x2_legs size {r[0]}; db size after {r[1]}")
    log("DONE")


def summary(df):
    g = df.assign(mc=df.mult.notna(), mk=df.p_mkt.notna(), w=pd.to_numeric(df.won, errors="coerce"), um=df.void_reason == "unmatched_player",
                  dn=df.void_reason == "dnp", ns=df.void_reason.isin(["no_stat", "no_boxscore", "game_not_found"]), pid=df.player_id.notna(),
                  gm=df.game_id.notna(), sp=df.spread.notna(), f=df.hr10.notna(), late=df.late_capture.astype(float))
    t = g.groupby(["app", "line_type"]).agg(n=("um", "size"), mult=("mc", "mean"), mkt=("mk", "mean"), won=("w", "mean"), unm=("um", "mean"),
                                             dnp=("dn", "mean"), nostat=("ns", "mean"), pid=("pid", "mean"), game=("gm", "mean"),
                                             spread=("sp", "mean"), form=("f", "mean"), late=("late", "mean"),
                                             mtt_min=("mins_to_tip", "min"), mtt_med=("mins_to_tip", "median"))
    print(t.round(3).to_string(), flush=True)
    print("mult_src:", df.groupby(["app", "mult_src"]).size().to_dict(), flush=True)


if __name__ == "__main__":
    main()

          AND lower(it->>'market') !~ (CASE split_part(it->>'market_key','_',2)
                WHEN 'points' THEN '^(total points($| - )|points milestones)'
                WHEN 'rebounds' THEN '^(total rebounds($| - )|rebounds milestones)'
                ELSE '^(total assists($| - )|assists milestones)' END)""", (d,)).fetchone()[0]


def pull_board(conn, a, b, books):
    df = q(conn, """SELECT game_date, bookmaker book, market_key, player, side, line::float8 line, price, multiplier::float8 multiplier,
                             snapshot_ts, fetched_at, commence_time, event_id, home_team, away_team
                      FROM nba_market.board_snapshots WHERE game_date BETWEEN %s AND %s AND bookmaker = ANY(%s) AND snapshot_label = 'window'
                        AND line IS NOT NULL""", (a, b, books))
    if "bovada" not in books or not len(df):
        return df
    bov = (df.book == "bovada") & (df.event_id.astype(str).str.len() == 16) & df.market_key.str.match(BOV_RE)
    hist = bov & (df.game_date >= date(2026, 10, 1)) & (df.game_date <= BOVADA_END)
    cand = bov & (df.game_date > BOVADA_END)
    bad = {d for d in sorted(set(df.game_date[cand])) if parlay_mismatch(conn, d) > 0}
    drop = hist | (cand & df.game_date.isin(bad))
    if not drop.any():
        return df
    for d, n in df[drop].groupby("game_date").size().items():
        BOV_EXCLUDED[d] = int(n)
    return df[~drop].reset_index(drop=True)


def one_quote_per_side(books, k4):
    """THE sportsbook source rule (history and daily job). For one (date, player, market, line, book):
    1. source priority: Odds API (32-char event_id) before ParlayAPI (16-char). The Odds API window snapshot is stamped before the
       app boards are captured; ParlayAPI is stamped minutes after them. ParlayAPI only fills what the Odds API does not have.
    2. if some source has both sides, both sides come from the best such source (never a devig across two sources).
    3. then per side: main market before alternate, latest capture, event_id, player spelling, price. Total order, stable sort."""
    n_ = books.event_id.astype(str).str.len()
    books = books.assign(src=np.where(n_ == 32, 0, np.where(n_ == 16, 1, 2)))
    sides = books.groupby(k4 + ["src"]).s.nunique()
    best = sides[sides >= 2].reset_index().groupby(k4).src.min().rename("best")
    books = books.join(best, on=k4)
    books = books[books.best.isna() | (books.src == books.best)]
    order = k4 + ["s", "src", "market_key", "cap", "event_id", "player", "price"]
    return books.sort_values(order, ascending=[c != "cap" for c in order], kind="mergesort").drop_duplicates(k4 + ["s"])


def base_market(mk):
    return mk.replace("_alternate", "").replace("_promo", "")


def prop_of(base):
    s = base[7:] if base.startswith("player_") else base
    for suf in PERIOD:
        if s.endswith(suf):
            return PROP.get(s[:-3], s[:-3]) + suf
    return PROP.get(s, s)


def side_of(s):
    return "O" if str(s).lower()[:1] in ("o", "y", "m", "h") else "U"


def process(conn, L, teams, a, b, stats):
    board = pull_board(conn, a, b, DFS + ["fliff"])
    books = pull_board(conn, a, b, BOOKS)
    fp = q(conn, """SELECT game_date, snapshot_ts, player, prop, line::float8 line, option_type, multiplier::float8 multiplier, team, tip_utc
                    FROM nba_market.fliff_pickem_board WHERE game_date BETWEEN %s AND %s AND label = 'window'""", (a, b))
    if not len(board) and not len(fp):
        return pd.DataFrame(columns=COLS)
    for df in (board, books):
        for c in ("snapshot_ts", "fetched_at", "commence_time"):
            df[c] = ts(df[c])
    # ---- tips: calendar first, then the board's own commence times
    cal = q(conn, "SELECT game_date, home_team_tricode h, away_team_tricode a, game_datetime_utc t FROM nba_calendar.games "
                  "WHERE game_date BETWEEN %s AND %s", (a, b))
    team_tip = {}
    for r in cal.itertuples(index=False):
        for t in (r.h, r.a):
            team_tip[(r.game_date, t)] = pd.Timestamp(r.t).tz_convert("UTC") if r.t is not None else pd.NaT
    ev = pd.concat([x[["game_date", "home_team", "away_team", "commence_time"]] for x in (board, books)])
    ev = ev.dropna(subset=["home_team", "commence_time"]).groupby(["game_date", "home_team", "away_team"]).commence_time.min()
    for (gd, h, aw), t in ev.items():
        for tm in (teams.get(h), teams.get(aw)):
            if tm:
                team_tip.setdefault((gd, tm), t)
    first = defaultdict(list)
    for (gd, _t), t in team_tip.items():
        if pd.notna(t):
            first[gd].append(t)
    for x in (board, books):
        for gd, t in x.groupby("game_date").commence_time.min().items():
            if pd.notna(t):
                first[gd].append(t)
    first_tip = {gd: min(v) for gd, v in first.items()}

    def enrich(df):
        """name key, player id, team, leg tip"""
        keys = {p: NN.norm_name(p) for p in df.player.unique()}
        df["name_key"] = df.player.map(keys)
        df["season"] = [season_of(d) for d in df.game_date]
        # a combo leg ("A + B") has no single player: the suffix alias rule must never see the glued key
        pids = [L.resolve(k, s) if k and " + " not in str(pl) else None for k, s, pl in zip(df.name_key, df.season, df.player)]
        df["pid"] = pd.Series(pids, index=df.index, dtype="object")
        team, tip = [], []
        for pid, gd, h, aw, ct in zip(pids, df.game_date, df.home_team, df.away_team, df.commence_time):
            t = None
            if pid is not None:
                pair = {teams.get(h), teams.get(aw)} - {None}
                t = L.last_team(pid, gd)
                today = L.rec.get((pid, gd))
                if today:
                    t = today["team"]          # identity only (today's club, e.g. after a trade); never used in a form number
                if pair and t not in pair:
                    t = None
            team.append(t)
            tip.append(ct if pd.notna(ct) else team_tip.get((gd, t), pd.NaT))
        df["team"] = pd.Series(team, index=df.index, dtype="object")
        df["tip"] = ts(pd.Series(tip, index=df.index, dtype="object"))
        df["first_tip"] = ts(pd.Series([first_tip.get(d) for d in df.game_date], index=df.index, dtype="object"))
        return df

    # ---- DFS boards + Fliff sportsbook
    out = []
    if len(board):
        board = enrich(board)
        n0 = board.groupby("book").size()
        board = select_capture(board)
        for k, v in n0.items():
            stats[f"raw_{k}"] += int(v)
        for k, v in board.groupby("book").size().items():
            stats[f"sel_{k}"] += int(v)
    if len(board):
        board["app"] = board.book.map(APPNAME)
        board["base"] = board.market_key.map(base_market)
        board["prop"] = board.base.map(prop_of)
        board["s"] = board.side.map(side_of)
        board["is_alt"] = board.market_key.str.endswith("_alternate")
        board["promo"] = board.market_key.str.endswith("_promo") | (board.book == "prizepicks_promo")
        pp_live = board.book.str.startswith("prizepicks") & board.event_id.astype(str).str.startswith("live-")
        board["snap"] = board.fetched_at.where(pp_live, board.snapshot_ts)
        out.append(board)
    if len(fp):
        fp = fp.rename(columns={"prop": "fprop", "team": "fteam"})
        fp["snapshot_ts"] = ts(fp.snapshot_ts)
        fp["tip_utc"] = ts(fp.tip_utc)
        fp["home_team"] = None
        fp["away_team"] = None
        fp["commence_time"] = fp.tip_utc
        fp["book"] = "fliff_pickem"
        fp["event_id"] = "live-fp"
        fp["fetched_at"] = fp.snapshot_ts
        fp["price"] = None
        fp = enrich(fp)
        stats["raw_fliff_pickem"] += len(fp)
        fp = select_capture(fp)
        stats["sel_fliff_pickem"] += len(fp)
        if len(fp):
            fp["app"] = "fliff"
            fp["prop"] = fp.fprop
            inv = {v: "player_" + k for k, v in PROP.items()}
            fp["base"] = fp.fprop.map(inv).fillna("player_" + fp.fprop)
            fp["market_key"] = fp.base
            fp["s"] = np.where(fp.option_type == 0, "O", "U")
            fp["is_alt"] = False
            fp["promo"] = False
            fp["snap"] = fp.snapshot_ts
            out.append(fp)
    if not out:
        return pd.DataFrame(columns=COLS)
    df = pd.concat(out, ignore_index=True)

    # ---- one row per key (main before alternate before promo; promo multiplier kept beside)
    key = ["game_date", "app", "name_key", "prop", "line", "s"]
    promo = df[df.promo.astype(bool)].drop_duplicates(key)[key + ["multiplier"]].rename(columns={"multiplier": "promo_mult"})
    df["rank"] = df.promo.astype(int) * 2 + df.is_alt.astype(int)
    n1 = len(df)
    df = df.sort_values(key + ["rank", "snap"], ascending=[True] * len(key) + [True, False]).drop_duplicates(key).reset_index(drop=True)
    stats["dup_rows_collapsed"] += n1 - len(df)
    df = df.merge(promo, on=key, how="left")
    df["promo"] = df.promo.astype(bool)
    df["is_alt"] = df.is_alt.astype(bool)

    # ---- line type and multiplier
    n = len(df)
    lt = np.where(df.promo, "promo", np.where(df.is_alt, "alternate", "regular")).astype(object)
    mult = np.full(n, np.nan)
    src = np.full(n, "missing", dtype=object)
    model = np.full(n, np.nan)
    quote = np.full(n, np.nan)
    playable = np.ones(n, dtype=bool)
    m = pd.to_numeric(df.multiplier, errors="coerce").values.astype(float)
    price = pd.to_numeric(df.price, errors="coerce").values.astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        dec = np.where(price > 0, 1 + price / 100.0, 1 + 100.0 / -price)

    pp = (df.app == "prizepicks").values
    if pp.any():
        tiers = q(conn, """SELECT game_date, player, base_market, side, line::float8 line, kind FROM nba_market.board_tiers_v2
                           WHERE bookmaker='prizepicks' AND snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        tk = {(r.game_date, NN.norm_name(r.player), base_market(r.base_market), side_of(r.side), round(r.line, 2)): r.kind
              for r in tiers.itertuples(index=False)}
        pl = q(conn, """SELECT game_date, nm, base_market, side, line::float8 line, kind, factor::float8 factor FROM nba_market.pp_leg_price
                        WHERE snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        pk = {(r.game_date, NN.norm_name(r.nm), r.base_market, side_of(r.side), round(r.line, 2)): (r.kind, r.factor)
              for r in pl.itertuples(index=False)}
        mined = q(conn, """SELECT (quoted_at AT TIME ZONE 'America/New_York')::date game_date, player, base_market, side, line::float8 line, kind,
                                  quoted_at, factor_mined::float8 f, two_pick_power::float8 tp FROM nba_market.pp_mined_leg
                           WHERE quoted_at >= %s AND quoted_at < %s AND base_market IS NOT NULL AND kind IN ('goblin','demon')""",
                  (a, b + timedelta(days=2)))
        mk_ = {}
        for r in mined.sort_values("quoted_at").itertuples(index=False):
            ft = first_tip.get(r.game_date)
            if ft is not None and pd.Timestamp(r.quoted_at).tz_convert("UTC") >= ft:
                continue
            mk_[(r.game_date, NN.norm_name(r.player), r.base_market, side_of(r.side), round(r.line, 2))] = (r.kind, r.f, r.tp)
        std = df[pp & ~df.is_alt.values & ~df.promo.values].groupby(["game_date", "name_key", "prop"]).line.first().to_dict()
        gds, nks, bases, ss, lns, props = df.game_date.values, df.name_key.values, df.base.values, df.s.values, df.line.values, df["prop"].values
        alts, promos = df.is_alt.values, df.promo.values
        for i in np.flatnonzero(pp):
            gd, nk, base, s, line = gds[i], nks[i], bases[i], ss[i], round(float(lns[i]), 2)
            k = (gd, nk, base, s, line)
            if promos[i]:
                continue
            if alts[i]:
                kind = tk.get(k) or (pk.get(k) or (None,))[0]
                if kind not in ("goblin", "demon"):
                    kind = mk_.get(k, (None,))[0]
                    if s == "U" and kind in ("goblin", "demon"):   # the quote carries PrizePicks' line label; we label by direction
                        kind = "demon" if kind == "goblin" else "goblin"
                if kind not in ("goblin", "demon"):
                    sl = std.get((gd, nk, props[i]))
                    if s == "O":
                        kind = "demon" if price[i] == 100 else "goblin"
                    elif sl is not None and line != sl:
                        kind = "goblin" if line > sl else "demon"
                    else:
                        kind = "alternate"
                lt[i] = kind
            else:
                mult[i], src[i] = 1.0, "table_constant"
                continue
            q_ = mk_.get(k)
            p_ = pk.get(k)
            if p_ and p_[1] is not None and p_[1] == p_[1]:
                model[i] = p_[1]
            if q_ and q_[1] is not None and q_[1] == q_[1]:
                mult[i], src[i], quote[i] = q_[1], "captured", q_[2]
            elif not np.isnan(model[i]):
                src[i] = "modelled"

    apps = df.app.values
    alts, promos = df.is_alt.values, df.promo.values
    livecap = df.event_id.astype(str).str.startswith("live-").values
    for i in np.flatnonzero(np.isin(apps, ["underdog", "pick6"])):
        if not np.isnan(m[i]):
            # backfilled main lines are exactly 1.0 with the placeholder price -137 on every row: a feed default, not a quoted multiplier
            dflt = (not livecap[i]) and (not alts[i]) and (not promos[i]) and m[i] == 1.0 and price[i] == -137
            mult[i], src[i] = m[i], ("default" if dflt else "captured")
        elif apps[i] == "underdog":
            if price[i] == -137:
                mult[i], src[i] = 1.0, "default"
            elif price[i] == price[i]:
                mult[i], src[i] = round(float(dec[i]) / DEC137, 3), "price_derived"
        if not promos[i] and not np.isnan(mult[i]):
            lt[i] = "regular" if abs(mult[i] - 1) < 0.005 else ("higher_payout" if mult[i] > 1 else "lower_payout")
    for i in np.flatnonzero(np.isin(apps, ["sleeper", "fliff"])):
        if not np.isnan(m[i]):
            mult[i], src[i] = m[i], "captured"
    for i in np.flatnonzero(apps == "fliff_sb"):
        if not np.isnan(dec[i]):
            mult[i], src[i] = dec[i], "captured"
    # Betr: the feed carries no multiplier (live: no price either; 2025-26: the -137 placeholder on every row) -> NULL / missing

    # Underdog rows the app does not actually offer (alternate rungs of prediction-market lines)
    if (apps == "underdog").any():
        fl = q(conn, """SELECT game_date, player, market_key, line::float8 line FROM nba_market.ud_line_flags
                        WHERE hide AND snapshot_label='window' AND game_date BETWEEN %s AND %s""", (a, b))
        hid = {(r.game_date, r.player, r.market_key, round(r.line, 2)) for r in fl.itertuples(index=False)}
        if hid:
            for i in np.flatnonzero(apps == "underdog"):
                if (df.game_date.iat[i], df.player.iat[i], df.market_key.iat[i], round(float(df.line.iat[i]), 2)) in hid:
                    playable[i] = False

    # ---- market consensus at the window (two-way devig per book, mean across books)
    mkt = {}
    if len(books):
        books = enrich(books)
        books = select_capture(books)
        books["base"] = books.market_key.map(base_market)
        books["s"] = books.side.map(side_of)
        books["who"] = [str(p) if p is not None and p == p else k for p, k in zip(books.pid, books.name_key)]
        pr = pd.to_numeric(books.price, errors="coerce").astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            books["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
        books = books[pr.notna() & (pr > -100000) & (pr != 0)]
        k4 = ["game_date", "who", "base", "line", "book"]
        books = books.sort_values("market_key").drop_duplicates(k4 + ["s"])
        w = books.set_index(k4 + ["s"]).ip.unstack("s")
        if "O" in w and "U" in w:
            w = w.dropna(subset=["O", "U"])
            w["p"] = w.O / (w.O + w.U)
            w = w.reset_index()
            agg = w.groupby(["game_date", "who", "base", "line"]).p.agg(["mean", "count"])
            per = {c: w[w.book == bk].groupby(["game_date", "who", "base", "line"]).p.mean().to_dict() for bk, c in BOOKCOL.items()}
            for k, mean, cnt in zip(agg.index, agg["mean"], agg["count"]):
                mkt[k] = (mean, int(cnt), {c: per[c].get(k) for c in per})

    # ---- game lines: the window snapshot, else the morning one; only rows stamped before the tip
    gl = q(conn, """SELECT game_date, snapshot_label, home_team, away_team, commence_time, snapshot_ts, market, outcome, point::float8 point
                    FROM nba_market.game_lines_snapshots WHERE game_date BETWEEN %s AND %s AND market IN ('spreads','totals')
                      AND snapshot_label IN ('window','morning')""", (a, b))
    lines = {}
    if len(gl):
        gl = gl[ts(gl.snapshot_ts) < ts(gl.commence_time)]
        for lab in ("morning", "window"):          # window overwrites morning
            g = gl[gl.snapshot_label == lab]
            sp = g[g.market == "spreads"].groupby(["game_date", "outcome"]).point.median()
            tot = g[(g.market == "totals") & (g.outcome == "Over")].groupby(["game_date", "home_team", "away_team"]).point.median()
            totals = {}
            for (gd, h, aw), v in tot.items():
                totals[(gd, teams.get(h))] = v
                totals[(gd, teams.get(aw))] = v
            for (gd, o), v in sp.items():
                t = teams.get(o)
                lines[(gd, t)] = (v, totals.get((gd, t)), lab)

    # ---- outcome, form, context
    res = {c: [None] * n for c in ("opp", "is_home", "game_id", "stat_actual", "won", "void", "void_reason", "p_mkt", "n_books", "p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px",
                                   "hr5", "hr10", "hr20", "hr_season", "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "gp",
                                   "spread", "total", "gl_src", "b2b", "opp_b2b")}
    teams_played = defaultdict(set)
    for (t, d) in L.team_day:
        teams_played[d].add(t)
    cal_games = {}
    for r in cal.itertuples(index=False):
        cal_games[(r.game_date, r.h)] = (r.a, True)
        cal_games[(r.game_date, r.a)] = (r.h, False)
    for i, (gd, season, pid, player, base, line, s, team, nk) in enumerate(zip(df.game_date, df.season, df.pid, df.player, df.base, df.line,
                                                                           df.s, df.team, df.name_key)):
        pid = None if pid is None or pid != pid else int(pid)
        team = team if isinstance(team, str) else None
        line = float(line)
        who = str(pid) if pid is not None else nk
        mm = mkt.get((gd, who, base, line))
        if mm:
            res["p_mkt"][i] = mm[0] if s == "O" else 1 - mm[0]
            res["n_books"][i] = mm[1]
            for c_, v_ in mm[2].items():
                if v_ is not None and v_ == v_:
                    res[c_][i] = v_ if s == "O" else 1 - v_
        if team:
            tg = L.team_day.get((team, gd))
            if tg:
                res["opp"][i], res["is_home"][i], res["game_id"][i] = tg
            elif (gd, team) in cal_games:
                res["opp"][i], res["is_home"][i] = cal_games[(gd, team)]
            ln = lines.get((gd, team))
            if ln:
                res["spread"][i], res["total"][i], res["gl_src"][i] = ln
            y = gd - timedelta(days=1)
            res["b2b"][i] = team in teams_played.get(y, ())
            if res["opp"][i]:
                res["opp_b2b"][i] = res["opp"][i] in teams_played.get(y, ())
        # ----- outcome
        act, reason = None, None
        yn = base in G.YES_NO or base in G.YES_NO_TD
        eff = 0.5 if yn else line
        if base in G.COMBO:
            parts = [NN.norm_name(p) for p in str(player).split(" + ")]
            pids = [L.resolve(p, season) for p in parts]
            if len(parts) != 2 or None in pids:
                reason = "unmatched_player"
            elif gd not in L.dates:
                reason = "no_boxscore"
            else:
                rr = [L.rec.get((p, gd)) for p in pids]
                if any(r is None or not r["played"] for r in rr):
                    reason = "dnp"
                else:
                    act = float(sum(r[G.COMBO[base]] or 0 for r in rr))
        elif pid is None:
            reason = "unmatched_player"
        elif gd not in L.dates:
            reason = "no_boxscore"
        else:
            r = L.rec.get((pid, gd))
            if r is None:
                lt_team = team or L.last_team(pid, gd)
                reason = "dnp" if (lt_team is None or lt_team in teams_played.get(gd, ())) else "game_not_found"
            elif not r["played"]:
                reason = "dnp"
            else:
                fn = L.stat_fn(base)
                if fn is None:
                    reason = "no_stat"
                else:
                    try:
                        act = float(fn(r))
                    except (KeyError, TypeError):
                        reason = "no_stat"
        if act is not None:
            res["stat_actual"][i] = act
            if abs(act - eff) < 1e-6:
                reason = "push"
            else:
                res["won"][i] = int((act > eff) == (s == "O"))
        res["void_reason"][i] = reason
        res["void"][i] = reason in ("dnp", "push", "game_not_found")
        # ----- as-of form (strictly before gd)
        if pid is None or base in G.COMBO:
            continue
        ds, vs, ms = L.values(pid, base)
        if not len(ds):
            res["gp"][i] = 0
            continue
        idx = int(np.searchsorted(ds, gd.toordinal(), side="left"))
        i0 = int(np.searchsorted(ds, date(int(season[:4]), 9, 1).toordinal(), side="left"))
        res["gp"][i] = max(idx - i0, 0)
        if idx == 0:
            continue
        res["rest_days"][i] = min(gd.toordinal() - int(ds[idx - 1]), 999)
        res["min5"][i] = float(ms[max(0, idx - 5):idx].mean())
        res["min10"][i] = float(ms[max(0, idx - 10):idx].mean())
        hv = vs[:idx]
        v = hv[np.isfinite(hv)]
        if not len(v):
            continue

        def rate(x):
            x = x[np.abs(x - eff) > 1e-6]
            if not len(x):
                return None
            o = float((x > eff).mean())
            return o if s == "O" else 1 - o

        res["hr5"][i] = rate(v[-5:])
        res["hr10"][i] = rate(v[-10:])
        res["hr20"][i] = rate(v[-20:])
        sv = vs[i0:idx]
        res["hr_season"][i] = rate(sv[np.isfinite(sv)])
        for w_ in (10, 20):
            x = v[-w_:]
            res[f"mean{w_}"][i] = float(x.mean())
            res[f"sd{w_}"][i] = float(x.std(ddof=1)) if len(x) > 1 else None

    for c, v in res.items():
        df[c] = pd.Series(v, index=df.index, dtype="object")
    df["line_type"] = lt
    df["mult"] = mult
    df["mult_src"] = src
    df["mult_model"] = model
    df["mult_quote2"] = quote
    df["playable"] = playable
    df["player_id"] = df.pid
    df["side"] = df.s
    df["snapshot_ts"] = df.snap
    df["commence_time"] = df.tip
    df["mins_to_tip"] = (df.tip - df.snap).dt.total_seconds() / 60.0
    return df[COLS].copy()


def clean(v, c):
    if v is None or v is pd.NaT or v is pd.NA:
        return None
    if isinstance(v, (float, np.floating)) and v != v:
        return None
    if c in INT_COLS:
        return int(v)
    if c in BOOL_COLS:
        return bool(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


def write(conn, df, dates):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("DELETE FROM nba_research.x2_legs WHERE game_date = ANY(%s)", (dates,))
            with cur.copy("COPY nba_research.x2_legs (" + ", ".join(COLS) + ") FROM STDIN") as cp:
                for row in df.itertuples(index=False, name=None):
                    cp.write_row([clean(v, c) for v, c in zip(row, COLS)])


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    do_write = os.environ.get("X2_WRITE") == "1"
    size0 = conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    log(f"db size before {size0}; write={do_write}")
    tm = q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    teams = dict(zip(tm.full_name, tm.abbreviation))
    teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    L = Logs(conn)
    if do_write:
        conn.execute(DDL)
    if os.environ.get("X2_DATES"):
        chunks = [(date.fromisoformat(d), date.fromisoformat(d)) for d in os.environ["X2_DATES"].split(",")]
    else:
        a, b = date.fromisoformat(os.environ["X2_FROM"]), date.fromisoformat(os.environ["X2_TO"])
        step = int(os.environ.get("X2_CHUNK", "7"))
        chunks = []
        while a <= b:
            e = min(b, a + timedelta(days=step - 1))
            chunks.append((a, e))
            a = e + timedelta(days=1)
    stats = defaultdict(int)
    total = 0
    for a, b in chunks:
        df = process(conn, L, teams, a, b, stats)
        total += len(df)
        if do_write:
            write(conn, df, [a + timedelta(days=i) for i in range((b - a).days + 1)])
        log(f"{a}..{b}: {len(df):,} legs (total {total:,})" + (" | " + str(df.groupby('app').size().to_dict()) if len(df) else ""))
        if len(chunks) <= 12 and len(df):
            summary(df)
        time.sleep(1)
    log("capture stats " + str(dict(sorted(stats.items()))))
    if do_write:
        conn.execute("CREATE INDEX IF NOT EXISTS x2_legs_app_date ON nba_research.x2_legs (app, game_date)")
        conn.execute("ANALYZE nba_research.x2_legs")
        r = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_legs')), "
                         "pg_size_pretty(pg_database_size(current_database()))").fetchone()
        log(f"x2_legs size {r[0]}; db size after {r[1]}")
    log("DONE")


def summary(df):
    g = df.assign(mc=df.mult.notna(), mk=df.p_mkt.notna(), w=pd.to_numeric(df.won, errors="coerce"), um=df.void_reason == "unmatched_player",
                  dn=df.void_reason == "dnp", ns=df.void_reason.isin(["no_stat", "no_boxscore", "game_not_found"]), pid=df.player_id.notna(),
                  gm=df.game_id.notna(), sp=df.spread.notna(), f=df.hr10.notna(), late=df.late_capture.astype(float))
    t = g.groupby(["app", "line_type"]).agg(n=("um", "size"), mult=("mc", "mean"), mkt=("mk", "mean"), won=("w", "mean"), unm=("um", "mean"),
                                             dnp=("dn", "mean"), nostat=("ns", "mean"), pid=("pid", "mean"), game=("gm", "mean"),
                                             spread=("sp", "mean"), form=("f", "mean"), late=("late", "mean"),
                                             mtt_min=("mins_to_tip", "min"), mtt_med=("mins_to_tip", "median"))
    print(t.round(3).to_string(), flush=True)
    print("mult_src:", df.groupby(["app", "mult_src"]).size().to_dict(), flush=True)


if __name__ == "__main__":
    main()
