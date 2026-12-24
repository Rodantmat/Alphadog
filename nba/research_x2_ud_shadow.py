#!/usr/bin/env python3
"""
X2 Underdog SHADOW (paper) tracker and candidate pack. Research only: never places an entry, never touches production.
Spec: nba/research/X2_UD_CANDIDATE.md. Construction re-used from research_x2_udmodel_check.py (independent re-derivation).

Writes only nba_research.x2_ud_shadow_{slips,legs,log,out} and nba/research/X2_UD_SHADOW_LOG.md (in the checkout; the run prints it).
Run: nba-research-run.yml, script=research_x2_ud_shadow.py
  env (shadow, default): FROM=YYYY-MM-DD TO=YYYY-MM-DD  (default: every completed game date after the last tracked one, plus pending)
                         TODAY's slate before the games: FROM=d TO=d  -> stored as pending, graded by a later run
                         REBUILD=1 rebuild a pending date instead of grading the stored slips ; WRITE=0 dry run
  env (pack):            MODE=pack  (PART 1 numbers on data through PACK_TO, default 2026-12-21)
History = nba_research.x2_model_legs. Target dates (and dates newer than x2_legs) are read straight from the pre-tip 'window'
board snapshots with the builder's own function research_x2_legs_build.process (in memory, nothing written to x2_legs).
"""
import io
import json
import math
import multiprocessing as mp
import os
import time
import warnings
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_pricing as PR
import research_x2_legs_build as LB

warnings.filterwarnings("ignore")
T0 = time.time()
ENV = os.environ
MODE = ENV.get("MODE", "shadow")
WRITE = ENV.get("WRITE", "1") == "1"
RULE = "ud_mixU_std2_k10_v1"
K_RULE = 10
TRACK_START = "2026-12-17"
MODEL_RANKS = ["m_blend", "m_app", "m_gbm", "m_mktcal", "e_blend", "e_app", "e_gbm"]
UNDER_SLOTS = ["psl|rebounds|U|regular|#1", "psl|rebounds|U|regular|#2", "psl|assists|U|regular|#2", "psl|threes_made|U|regular|#1",
               "psl|pts_ast|U|regular|#2", "sl|ALL|U|regular|#1", "sl|ALL|U|regular|#2"]
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "research", "X2_UD_SHADOW_LOG.md")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def md(line=""):
    print("MD|" + line, flush=True)


def copy_sql(conn, sql):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(c)
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) and len(df[c].dropna()) and set(df[c].dropna().unique()) <= {"t", "f"}:
            df[c] = df[c].map({"t": True, "f": False})
    return df


def iso(x):
    return pd.Timestamp(x).strftime("%Y-%m-%d")


conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '900s'")

DDL = [
    """CREATE TABLE IF NOT EXISTS nba_research.x2_ud_shadow_slips (game_date date, slip_no int, rule text, status text, n_legs int,
       entry_snapshot_ts timestamptz, first_tip timestamptz, late_capture boolean, legs_hit int, payout real, profit real,
       run_at timestamptz default now(), PRIMARY KEY (game_date, slip_no))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_ud_shadow_legs (game_date date, slip_no int, leg_no int, player text, name_key text,
       player_id int, prop text, line real, side text, mult real, team text, opp text, snapshot_ts timestamptz, pool_rank int, slot text,
       rank_key text, band_pos int, stat_actual real, result text, PRIMARY KEY (game_date, slip_no, leg_no))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_ud_shadow_log (game_date date PRIMARY KEY, status text, slips int, hits int,
       legs_hit int, legs int, profit real, cum_profit real, cum_slips int, cum_roi real, losing_streak int, drawdown real,
       note text, updated_at timestamptz default now())""",
]


def ensure_tables():
    for s in DDL:
        conn.execute(s)


# ====================================================================== what to run
def complete_dates(a, b):
    """game dates in [a, b] on which every team in the calendar has box-score rows."""
    rows = conn.execute("""
      WITH t AS (SELECT game_date, home_team_tricode tm FROM nba_calendar.games WHERE game_date BETWEEN %s AND %s
                 UNION SELECT game_date, away_team_tricode FROM nba_calendar.games WHERE game_date BETWEEN %s AND %s),
           g AS (SELECT DISTINCT game_date, split_part(matchup, ' ', 1) tm FROM nba_stats.player_game_log
                 WHERE game_date BETWEEN %s AND %s
                 UNION SELECT DISTINCT game_date, split_part(matchup, ' ', 1) FROM nba_stats.player_game_log_postseason
                 WHERE game_date BETWEEN %s AND %s)
      SELECT t.game_date FROM t LEFT JOIN g USING (game_date, tm) GROUP BY 1 HAVING count(*) = count(g.tm) ORDER BY 1""",
                        (a, b) * 4).fetchall()
    return [r[0].isoformat() for r in rows]


def board_dates(a, b):
    rows = conn.execute("SELECT DISTINCT game_date FROM nba_market.board_snapshots WHERE bookmaker='underdog' AND snapshot_label='window' "
                        "AND game_date BETWEEN %s AND %s ORDER BY 1", (a, b)).fetchall()
    return [r[0].isoformat() for r in rows]


max_hist = conn.execute("SELECT max(game_date) FROM nba_research.x2_legs WHERE app='underdog'").fetchone()[0].isoformat()
stored_pending = []
if MODE == "shadow":
    if WRITE:
        ensure_tables()
    has_log = conn.execute("SELECT to_regclass('nba_research.x2_ud_shadow_log') IS NOT NULL").fetchone()[0]
    last_done = None
    if has_log:
        last_done = conn.execute("SELECT max(game_date) FROM nba_research.x2_ud_shadow_log WHERE status='graded'").fetchone()[0]
        stored_pending = [r[0].isoformat() for r in conn.execute(
            "SELECT game_date FROM nba_research.x2_ud_shadow_log WHERE status='pending' ORDER BY 1").fetchall()]
    FROM = ENV.get("FROM") or (iso(last_done + timedelta(days=1)) if last_done else TRACK_START)
    TO = ENV.get("TO")
    if not TO:
        done_ = complete_dates(FROM, date.today().isoformat())
        TO = done_[-1] if done_ else None
    targets = []
    if TO:
        targets = board_dates(FROM, TO)
        if not ENV.get("TO"):
            ok_ = set(complete_dates(FROM, TO))
            targets = [d_ for d_ in targets if d_ in ok_]
    if not ENV.get("FROM"):
        targets = sorted(set(targets) | set(stored_pending))
    if not targets:
        log(f"nothing to do (from {FROM})")
        raise SystemExit(0)
    TO = max(targets)
    log(f"shadow targets {targets}")
else:
    TO = ENV.get("PACK_TO", "2026-12-21")
    targets = []

# ====================================================================== data
raw = copy_sql(conn, f"SELECT * FROM nba_research.x2_model_legs WHERE app='underdog' AND game_date <= '{iso(TO)}'")
log(f"history rows {len(raw):,}")
raw["game_date"] = pd.to_datetime(raw.game_date).dt.strftime("%Y-%m-%d")

outcomes = {}          # (date, name_key, prop, line, side) -> (result, stat_actual, void_reason)
meta = {}              # same key -> (player display, player_id, first tip)
if MODE == "shadow":
    fresh_dates = sorted(set(targets) | set(board_dates(iso(pd.Timestamp(max_hist) + timedelta(days=1)), TO)))
    raw = raw[~raw.game_date.isin(fresh_dates)]
    tm = LB.q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    teams = dict(zip(tm.full_name, tm.abbreviation))
    teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    L = LB.Logs(conn)
    names = dict(conn.execute("SELECT player_id, max(display_name) FROM nba_ref.player_name_map "
                              "WHERE display_name NOT LIKE 'alias ->%' GROUP BY 1").fetchall())
    frames = []
    for gd in fresh_dates:
        d_ = date.fromisoformat(gd)
        f = LB.process(conn, L, teams, d_, d_, defaultdict(int))
        f = f[f.app == "underdog"].reset_index(drop=True)
        if not len(f):
            continue
        f["game_date"] = gd
        cal = conn.execute("SELECT home_team_tricode, away_team_tricode, game_datetime_utc FROM nba_calendar.games WHERE game_date=%s",
                           (gd,)).fetchall()
        game_of = {}
        for h, a, _t in cal:
            game_of[h], game_of[a] = (a, True), (h, False)
        first_tip = min([t for _h, _a, t in cal if t is not None], default=None)
        # strict live view: club = last club with a game log BEFORE this date (never today's box score)
        team, opp, home = [], [], []
        for pid in f.player_id:
            t = None if pid is None or pid != pid else L.last_team(int(pid), d_)
            t = t if t in game_of else None
            team.append(t)
            opp.append(game_of[t][0] if t else None)
            home.append(game_of[t][1] if t else None)
        f["team"], f["opp"], f["is_home"] = pd.Series(team, dtype=object), pd.Series(opp, dtype=object), pd.Series(home, dtype=object)
        f["game_id"] = None
        for r in f.itertuples(index=False):
            k = (gd, r.name_key, r.prop, round(float(r.line), 2), r.side)
            res = "void" if bool(r.void) else ("hit" if r.won == 1 else "miss" if r.won == 0 else None)
            outcomes[k] = (res, r.stat_actual, r.void_reason)
            pid = None if r.player_id is None or r.player_id != r.player_id else int(r.player_id)
            meta[k] = (names.get(pid, r.name_key), pid, first_tip)
        # ungradable rows must stay in the ranked universe (a live build cannot know they will be ungradable); an unresolved name is
        # knowable before the tip and stays excluded, as in the research
        if gd in targets:
            ung = f.won.isna() & (f.void_reason != "unmatched_player")
            f.loc[ung, "void"] = True
        frames.append(f)
        log(f"{gd}: window board legs {len(f):,}, late {int(f.late_capture.astype(bool).sum())}")
    if frames:
        fresh = pd.concat(frames, ignore_index=True)
        for c in ("snapshot_ts", "commence_time"):
            fresh[c] = fresh[c].astype(str)
        raw = pd.concat([raw, fresh], ignore_index=True)

day = raw.game_date
alt = ~raw.is_alt.map(lambda v: str(v).lower() in ("false", "f", "0", "0.0"))
adm = ((raw.mult_src == "default") & (raw.line_type == "regular") & ~alt & (day >= "2024-07-01") & (day <= "2026-06-30")).values
raw.loc[adm, "mult"] = 1.0
raw.loc[adm, "mult_src"] = "table_constant"
raw["ud_def"] = adm.astype(np.float32)
df, info = E.prepare_legs(raw, "underdog", E.Opts())
del raw
dates = np.asarray(info.pop("dates"), dtype=str)
info.pop("excluded_mult_src", None)
log(f"prepared {info}")

N, D = len(df), len(dates)
d = df.d.values.astype(np.int64)
tie = E.tie_hash(df)
y = df.y.values.astype(np.int8)
mult = df.mult.values.astype(float)
dec = df.dec.values.astype(float)
prop = df["prop"].astype(str).values
side = df.side.values.astype(str)
lt = df.line_type.astype(str).values
player = df.name_key.astype(str).values
team = [t if isinstance(t, str) else None for t in df.team]
opp = [t if isinstance(t, str) else None for t in df.opp]
# one leg per game: the two clubs (identical before and after the game)
game = ["-".join(sorted((t, p))) if t and p else (t or "p:" + n) for t, p, n in zip(team, opp, player)]
ud_def = df.ud_def.values > 0
late = df.late_capture.map(lambda v: str(v).lower() in ("true", "t", "1", "1.0")).values.astype(bool)
gdate = dates[d]
per = np.where(gdate < "2025-07-01", 0, np.where(gdate < "2026-07-01", 1, np.where(gdate <= "2026-11-08", 2, 3)))
day_per = np.zeros(D, int)
day_per[d] = per
folds = X.month_folds(list(dates), 40)
test = np.zeros(D, bool)
for f_ in folds:
    test |= (dates >= f_["test_from"]) & (dates <= f_["test_to"])
need = list(range(len(folds)))
if MODE == "shadow":
    need = [i for i, f_ in enumerate(folds) if any(t[:7] == f_["fold"] for t in targets)]
log(f"folds {len(folds)}; used {[folds[i]['fold'] for i in need]}")

# ====================================================================== walk-forward band selection (monthly)
LEVELS = {"psl": ["prop", "side", "line_type"], "sl": ["side", "line_type"], "l": ["line_type"], "all": []}
GROUPS = {}
for lev, cols in LEVELS.items():
    if cols:
        g = df.groupby(cols, sort=True, dropna=False)
        gid = g.ngroup().values.astype(np.int64)
        lab = df[cols].assign(_g=gid).drop_duplicates("_g").sort_values("_g").drop(columns="_g").reset_index(drop=True)
    else:
        gid, lab = np.zeros(N, np.int64), pd.DataFrame(index=[0])
    for c in ("prop", "side", "line_type"):
        if c not in lab:
            lab[c] = "ALL"
    GROUPS[lev] = (gid, lab)
MAXN = 100
pnl_leg = np.where(y == 1, dec - 1, np.where(y == 0, -1.0, 0.0))
EDGES = np.array([e - 1 for e in E.STORE_EDGES if e <= MAXN])
BI, BJ = np.array([(a, b) for a in EDGES for b in EDGES if b >= a]).T
R = {}
fold_train = []


def positions(gid, score):
    idx = np.flatnonzero(np.isfinite(score))
    order = idx[np.lexsort((tie[idx], -score[idx], d[idx], gid[idx]))]
    if not len(order):
        return order, order
    g, dd = gid[order], d[order]
    start = np.flatnonzero(np.r_[True, (g[1:] != g[:-1]) | (dd[1:] != dd[:-1])])
    return order, np.arange(len(order)) - np.repeat(start, np.diff(np.r_[start, len(order)]))


def select_one(args):
    lev, name = args
    gid, lab = GROUPS[lev]
    G = len(lab)
    big = np.bincount(gid, minlength=G) >= 40
    order, pos = positions(gid, R[name])
    keep = (pos < MAXN) & big[gid[order]]
    order, pos = order[keep], pos[keep]
    out = []
    if not len(order):
        return out
    key = (gid[order] * D + d[order]) * MAXN + pos
    cnt = np.bincount(key, minlength=G * D * MAXN).reshape(G, D, MAXN)
    pnl = np.bincount(key, weights=pnl_leg[order], minlength=G * D * MAXN).reshape(G, D, MAXN)
    for fi, days in fold_train:
        c, p = cnt[:, days].sum(1), pnl[:, days].sum(1)
        cc = np.concatenate([np.zeros((G, 1)), np.cumsum(c, 1)], 1)
        pc = np.concatenate([np.zeros((G, 1)), np.cumsum(p, 1)], 1)
        n = cc[:, BJ + 1] - cc[:, BI]
        pr = pc[:, BJ + 1] - pc[:, BI]
        z = np.where((n >= 40) & (c[:, BI] >= 20) & (pr > 0), pr / np.sqrt(np.maximum(n, 1)), -np.inf)
        b = z.argmax(1)
        for g in range(G):
            if np.isfinite(z[g, b[g]]):
                l = lab.iloc[g]
                out.append((fi, (lev, l["prop"], l["side"], l["line_type"]), dict(
                    level=lev, gid=g, rank=name, i=int(BI[b[g]]) + 1, j=int(BJ[b[g]]) + 1, z=float(z[g, b[g]]),
                    roi=float(pr[g, b[g]] / max(n[g, b[g]], 1)))))
    return out


def build_mix(extra):
    """-> (mix score per leg, slot per leg, rank key per leg, band position per leg, per-fold slot picks)."""
    global R, fold_train
    R = E.rank_registry(df, extra=extra)
    fold_train = [(i, np.flatnonzero(dates < folds[i]["test_from"])) for i in need]
    log(f"ranks {len(R)}")
    with mp.get_context("fork").Pool(4) as pool:
        results = pool.map(select_one, [(lev, n) for lev in LEVELS for n in list(R)], chunksize=4)
    found = {i: {} for i in need}
    for res in results:
        for fi, key, c in res:
            found[fi].setdefault(key, []).append(c)
    log("band totals done")
    cache = {}

    def band_mask(c):
        key = (c["level"], c["rank"])
        if key not in cache:
            order, pos = positions(GROUPS[c["level"]][0], R[c["rank"]])
            a = np.zeros(N, np.int32)
            a[order] = pos + 1
            cache[key] = a
        pos = cache[key]
        return (GROUPS[c["level"]][0] == c["gid"]) & (pos >= c["i"]) & (pos <= c["j"]), pos

    specs = []
    for fi in need:
        tr = dates[d] < folds[fi]["test_from"]
        rows = []
        for gkey, cands in sorted(found[fi].items()):
            cands = sorted(cands, key=lambda c: (-c["z"], c["rank"]))[:12]
            kept, masks = [], []
            for c in cands:
                m = band_mask(c)[0] & tr
                ok = True
                for x in masks:
                    u = np.count_nonzero(m | x)
                    if u and np.count_nonzero(m & x) / u > 0.6:
                        ok = False
                        break
                if ok:
                    kept.append(c)
                    masks.append(m)
                    if len(kept) == 2:
                        break
            for r, c in enumerate(kept, 1):
                rows.append(dict(c, fold=fi, slot="|".join(gkey) + f"|#{r}"))
        rows.sort(key=lambda c: (-c["z"], c["slot"]))
        specs += rows[:60]
    log(f"base bands {len(specs)}")
    S, pos_of, rank_of = [], [], []
    for slot in UNDER_SLOTS:
        score, pp, rk = np.full(N, np.nan), np.zeros(N, int), np.full(N, "", object)
        for s in [s for s in specs if s["slot"] == slot]:
            f_ = folds[s["fold"]]
            m, pos = band_mask(s)
            idx = np.flatnonzero(m & (dates[d] >= f_["test_from"]) & (dates[d] <= f_["test_to"]))
            score[idx] = -pos[idx] + 1e-3 * np.clip(s["roi"], -1, 5)
            pp[idx] = pos[idx]
            rk[idx] = s["rank"]
        S.append(np.where(np.isfinite(score), score, -np.inf))
        pos_of.append(pp)
        rank_of.append(rk)
    S = np.vstack(S)
    best = S.argmax(0)
    mix = S[best, np.arange(N)]
    mix = np.where(np.isfinite(mix) & (side == "U"), mix, np.nan)
    slot_of = np.array(UNDER_SLOTS, object)[best]
    rk = np.vstack(rank_of)[best, np.arange(N)]
    bp = np.vstack(pos_of)[best, np.arange(N)]
    picks = {folds[s["fold"]]["fold"] + " " + s["slot"]: (s["rank"], s["i"], s["j"]) for s in specs if s["slot"] in UNDER_SLOTS}
    return mix, slot_of, rk, bp, picks


# ====================================================================== pools and slip construction (as research_x2_udmodel_check)
def day_pools(score):
    idx = np.flatnonzero(np.isfinite(score))
    idx = idx[np.lexsort((tie[idx], -score[idx], d[idx]))]
    if not len(idx):
        return {}
    cut = np.flatnonzero(np.r_[True, d[idx][1:] != d[idx][:-1], True])
    return {int(d[idx[a]]): idx[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}


def fill(n, order, core, used, prior):
    cur = list(core)
    pl = {player[i] for i in cur}
    gm = {game[i] for i in cur}
    tm_ = {team[i] for i in cur}
    for i in order:
        if len(cur) == n:
            break
        if i in used or i in cur or player[i] in pl or game[i] in gm or team[i] is None or team[i] in tm_:
            continue
        cur.append(i)
        pl.add(player[i])
        gm.add(game[i])
        tm_.add(team[i])
        if len(cur) == n and prior is not None and any(len(pl & s) > 1 for s in prior):
            cur.pop()
            pl.discard(player[i])
            gm.discard(game[i])
            tm_.discard(team[i])
    if len(cur) != n or (prior is not None and any(len(pl & s) > 1 for s in prior)):
        return None
    return cur


def compose(order, n, comp):
    out = []
    if comp == "chunk":
        used, prior = set(), []
        while True:
            s = fill(n, order, (), used, prior)
            if s is None:
                return out
            out.append(s)
            used |= set(s)
            prior.append({player[i] for i in s})
    core = next((i for i in order if team[i] is not None), None)
    if core is None or len(order) < n:
        return out
    used = set()
    rest = [i for i in order if i != core]
    while True:
        s = fill(n, rest, (core,), used, None)
        if s is None:
            return out
        out.append(s)
        used |= set(s) - {core}


def build(pools, K, n, structure, comp):
    """K None = the whole day's pool. 3-pick Standard = rebound Unders only (owner-approved form)."""
    items = []
    reb = structure == "standard" and n == 3
    for day_, order in pools.items():
        o = [i for i in order if prop[i] == "rebounds"] if reb else order
        items += [(day_, s) for s in compose(o if K is None else o[:K], n, comp)]
    return items


STD_TODAY = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0, 6: 35.0}
FLEX_TODAY = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}
ERAS = [({2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.0, 1.0), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
        ({2: 3.5, 3: 6.5, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.25, 1.09), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
        (STD_TODAY, FLEX_TODAY)]


def table(tabs, structure):
    T = np.zeros((3, 7, 7))
    for e, (std, flex) in enumerate(tabs):
        for r in range(2, 7):
            if structure == "flex" and r >= 3:
                for m, v in enumerate(flex[r]):
                    T[e, r, m] = v
            else:
                T[e, r, 0] = std[r]
    return T


# ====================================================================== shadow mode
def run_shadow():
    mix, slot_of, rank_of, band_pos, picks = build_mix(MODEL_RANKS)
    for k in sorted(picks):
        flag = "  [MODEL RANK: needs x2_model_p for the date]" if picks[k][0].replace("neg_", "") in MODEL_RANKS else ""
        log(f"band {k}: rank {picks[k][0]} positions {picks[k][1]}-{picks[k][2]}{flag}")
    pools = day_pools(mix)
    dindex = {x: i for i, x in enumerate(dates)}

    def lkey(i):
        return (str(gdate[i]), player[i], prop[i], round(float(df.line.iat[i]), 2), side[i])

    def built(gd):
        order = pools.get(dindex.get(gd), [])
        out = []
        for s in compose(order[:K_RULE], 2, "chunk"):
            out.append([dict(player=meta[lkey(i)][0], name_key=player[i], player_id=meta[lkey(i)][1], prop=prop[i],
                             line=float(df.line.iat[i]), side=side[i], mult=round(float(mult[i]), 3), team=team[i], opp=opp[i],
                             snapshot_ts=str(df.snapshot_ts.iat[i]), pool_rank=order.index(i) + 1, slot=slot_of[i],
                             rank_key=str(rank_of[i]), band_pos=int(band_pos[i]), late=bool(late[i])) for i in s])
        return out, len(order)

    def stored(gd):
        rows = conn.execute("SELECT l.slip_no, l.player, l.name_key, l.player_id, l.prop, l.line, l.side, l.mult, l.team, l.opp, "
                            "l.snapshot_ts::text, l.pool_rank, l.slot, l.rank_key, l.band_pos, s.late_capture "
                            "FROM nba_research.x2_ud_shadow_legs l JOIN nba_research.x2_ud_shadow_slips s USING (game_date, slip_no) "
                            "WHERE l.game_date=%s ORDER BY l.slip_no, l.leg_no", (gd,)).fetchall()
        cols = ["player", "name_key", "player_id", "prop", "line", "side", "mult", "team", "opp", "snapshot_ts", "pool_rank", "slot",
                "rank_key", "band_pos", "late"]
        out = {}
        for r in rows:
            out.setdefault(r[0], []).append(dict(zip(cols, r[1:])))
        return [out[k] for k in sorted(out)]

    complete = set(complete_dates(min(targets), max(targets)))
    day_rows = {}
    for gd in targets:
        keep = gd in stored_pending and ENV.get("REBUILD") != "1"
        slips, pool_n = (stored(gd), None) if keep else built(gd)
        done = gd in complete
        srows, lrows = [], []
        first_tip = next((meta[k][2] for k in meta if k[0] == gd), None)
        for no, legs in enumerate(slips, 1):
            res = []
            for leg in legs:
                o = outcomes.get((gd, leg["name_key"], leg["prop"], round(float(leg["line"]), 2), leg["side"]), (None, None, None))
                r = o[0] if done else None
                if done and r is None:
                    r = "void"
                    log(f"WARNING {gd} {leg['player']} {leg['prop']} ungradable ({o[2]}) on a completed date -> void")
                leg["result"], leg["stat_actual"] = r, o[1] if done else None
                res.append(r)
            pay = None
            if done:
                pl = [dict(mult=float(g["mult"]), side="less" if g["side"] == "U" else "more", team=g["team"],
                           game_id="-".join(sorted((g["team"], g["opp"] or ""))), line_type="standard") for g in legs]
                pay = float(PR.slip_payout("underdog", "standard", pl, res, mode="conservative"))
            srows.append((gd, no, RULE, "graded" if done else "pending", len(legs), max(g["snapshot_ts"] for g in legs), first_tip,
                          any(g["late"] for g in legs), sum(r == "hit" for r in res) if done else None, pay,
                          None if pay is None else pay - 1))
            for ln, g in enumerate(legs, 1):
                pid = g["player_id"]
                sa = g["stat_actual"]
                lrows.append((gd, no, ln, g["player"], g["name_key"], None if pid is None else int(pid), g["prop"], g["line"], g["side"],
                              g["mult"], g["team"], g["opp"], g["snapshot_ts"], g["pool_rank"], g["slot"], g["rank_key"], g["band_pos"],
                              None if sa is None or sa != sa else float(sa), g["result"]))
        note = f"pool {pool_n}" if pool_n is not None else "graded from stored pre-tip slips"
        if any(r[7] for r in srows):
            note += f"; {sum(bool(r[7]) for r in srows)} slip(s) use a late capture"
        day_rows[gd] = dict(status="graded" if done else "pending", slips=len(srows), note=note,
                            hits=sum((r[9] or 0) > 1 for r in srows), legs_hit=sum(r[8] or 0 for r in srows),
                            legs=sum(r[4] for r in srows), profit=sum(r[10] or 0 for r in srows))
        for r in lrows:
            print(f"LEG|{r[0]}|{r[1]}.{r[2]}|{r[3]}|{r[6]} {r[8]}{r[7]:g} x{r[9]:g}|{r[10]} v {r[11]}|{r[15]} #{r[16]}|"
                  f"actual {r[17]}|{r[18]}", flush=True)
        if WRITE:
            with conn.transaction():
                for t in ("slips", "legs", "log"):
                    conn.execute(f"DELETE FROM nba_research.x2_ud_shadow_{t} WHERE game_date=%s", (gd,))
                with conn.cursor() as cur:
                    cur.executemany("INSERT INTO nba_research.x2_ud_shadow_slips (game_date,slip_no,rule,status,n_legs,entry_snapshot_ts,"
                                    "first_tip,late_capture,legs_hit,payout,profit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", srows)
                    cur.executemany("INSERT INTO nba_research.x2_ud_shadow_legs VALUES (" + ",".join(["%s"] * 19) + ")", lrows)
                    x = day_rows[gd]
                    cur.execute("INSERT INTO nba_research.x2_ud_shadow_log (game_date,status,slips,hits,legs_hit,legs,profit,note) "
                                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (gd, x["status"], x["slips"], x["hits"], x["legs_hit"], x["legs"],
                                                                     x["profit"], x["note"]))
    finish_log(day_rows)


def finish_log(day_rows):
    """recompute the running columns over all tracked dates and rewrite the log file."""
    if WRITE:
        rows = conn.execute("SELECT game_date::text, status, slips, hits, legs_hit, legs, profit, note "
                            "FROM nba_research.x2_ud_shadow_log ORDER BY game_date").fetchall()
    else:
        rows = [(k, v["status"], v["slips"], v["hits"], v["legs_hit"], v["legs"], v["profit"], v["note"])
                for k, v in sorted(day_rows.items())]
    cum = n = peak = streak = 0
    lines = ["# X2 Underdog shadow (paper) log - rule " + RULE, "",
             "Paper only: nothing is placed. 1u per slip (owner stake $2 = 1u). Spec: X2_UD_CANDIDATE.md. Tables "
             "nba_research.x2_ud_shadow_slips / _legs / _log. This file is rewritten from the log table by research_x2_ud_shadow.py.", "",
             "| date | status | slips | winning slips | legs hit | profit u | cum u | cum ROI | losing-day streak | drawdown u | note |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for gd, status, slips, hits, lh, legs, profit, note in rows:
        if status == "graded":
            cum += profit
            n += slips
            peak = max(peak, cum)
            if slips:
                streak = streak + 1 if profit < -1e-9 else 0
            roi = cum / n if n else 0.0
            vals = (f"{profit:+.2f}", f"{cum:+.2f}", f"{100 * roi:+.1f}%", str(streak), f"{peak - cum:.2f}")
            if WRITE:
                conn.execute("UPDATE nba_research.x2_ud_shadow_log SET cum_profit=%s, cum_slips=%s, cum_roi=%s, losing_streak=%s, "
                             "drawdown=%s, updated_at=now() WHERE game_date=%s", (cum, n, roi, streak, peak - cum, gd))
        else:
            vals = ("-", "-", "-", "-", "-")
        lines.append(f"| {gd} | {status} | {slips} | {hits if status == 'graded' else '-'} | "
                     f"{str(lh) + '/' + str(legs) if status == 'graded' else '-'} | " + " | ".join(vals) + f" | {note} |")
    with open(LOG_PATH, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    for ln in lines:
        md(ln)


# ====================================================================== pack mode (PART 1)
_seed_job = None


def _run_seed(seed):
    return _seed_job(seed)


def run_pack():
    global _seed_job
    day_era = np.array([0 if x < "2026-02-20" else 1 if x < "2026-07-30" else 2 for x in dates])
    TAB = {(era, st): table(ERAS if era else [(STD_TODAY, FLEX_TODAY)] * 3, st)
           for era in (False, True) for st in ("standard", "flex")}
    mult_hc = np.where(ud_def, mult * 0.983, mult)
    PRICE = [("today", False, False), ("today+hc", False, True), ("era", True, False), ("era+hc", True, True)]
    PERS = [("2024-25", lambda p: p == 0), ("2025-26", lambda p: p == 1), ("26-27 to 11-08", lambda p: p == 2),
            ("26-27 from 11-09", lambda p: p == 3), ("2026-27", lambda p: p >= 2), ("all", lambda p: p >= 0)]

    def grade(items, structure, era=False, hc=False, yy=None, mm=None):
        yy = y if yy is None else yy
        two = yy.ndim == 2
        Y = yy if two else yy[None, :]
        out = np.zeros((len(Y), len(items)))
        m_ = mm if mm is not None else (mult_hc if hc else mult)
        days = np.array([it[0] for it in items], np.int64)
        sizes = np.array([len(it[1]) for it in items])
        T = TAB[(era, structure)]
        for n in np.unique(sizes):
            ix = np.flatnonzero(sizes == n)
            L_ = np.array([items[k][1] for k in ix], np.int64)
            res = Y[:, L_]
            hit, miss, void = res == 1, res == 0, res == -1
            r = n - void.sum(2)
            base = T[day_era[days[ix]][None, :], r, miss.sum(2)]
            v = np.minimum(5000.0, np.floor(base * np.where(hit, m_[L_][None], 1.0).prod(2) * 100 + 1e-6) / 100)
            out[:, ix] = np.where(r < 2, 1.0, v)
        return out if two else out[0]

    def arrays(items, pay):
        days = np.array([it[0] for it in items], np.int64)
        return np.bincount(days, weights=pay - 1, minlength=D), np.bincount(days, minlength=D).astype(float)

    def boot(p, s, B=4000, block=7, seed=7):
        n = len(p)
        if not s.sum():
            return (np.nan, np.nan)
        rng = np.random.default_rng(seed)
        starts = rng.integers(0, n, (B, int(math.ceil(n / block))))
        ix = (starts[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n] % n
        num, den = p[ix].sum(1), s[ix].sum(1)
        r = num[den > 0] / den[den > 0]
        return (float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975)))

    def stats(items, pay, sel):
        p, s = arrays(items, pay)
        dm = test & sel(day_per)
        idx = np.flatnonzero(dm & (s > 0))
        if not len(idx):
            return None
        pd_, sd_ = p[idx], s[idx]
        eq = np.cumsum(pd_)
        peak = np.maximum.accumulate(np.r_[0.0, eq])[1:]
        dt = dates[idx].astype("datetime64[D]")
        streak = best = 0
        for v in pd_:
            streak = streak + 1 if v < -1e-9 else 0
            best = max(best, streak)
        top, last, drought = 0.0, dt[0], 0
        for t, e in zip(dt, eq):
            if e > top + 1e-9:
                top, last = e, t
            else:
                drought = max(drought, int((t - last).astype(int)))
        ser = pd.Series(pd_, index=pd.DatetimeIndex(dt))
        wk = ser.groupby([ser.index.isocalendar().year, ser.index.isocalendar().week]).sum()
        mo = ser.groupby(ser.index.strftime("%Y-%m")).sum()
        order = np.argsort(-pd_)
        wo = {k: (pd_[order[k:]].sum() / sd_[order[k:]].sum() if sd_[order[k:]].sum() else np.nan) for k in (3, 5)}
        lo, hi = boot(p[dm], s[dm])
        return dict(slips=int(sd_.sum()), days=len(idx), spd=sd_.sum() / len(idx), u=pd_.sum(), roi=pd_.sum() / sd_.sum(), lo=lo, hi=hi,
                    ld=int((pd_ < -1e-9).sum()), lds=float((pd_ < -1e-9).mean()), streak=best, dd=float((peak - eq).max()),
                    drought=drought, ww=float(wk.min()), wm=float(mo.min()), wo3=wo[3], wo5=wo[5])

    def pc(x, sign=True):
        return "-" if x is None or x != x else (f"{100 * x:+.1f}" if sign else f"{100 * x:.0f}")

    mix, slot_of, rank_of, band_pos, picks = build_mix(MODEL_RANKS)
    mix2 = build_mix([])[0]                                     # live-buildable: no model ranks
    POOLS, POOLS2 = day_pools(mix), day_pools(mix2)
    POOLSL = day_pools(np.where(late, np.nan, mix))
    md("## Frozen band picks by month (rank key, positions)")
    for f_ in folds:
        if f_["fold"] >= "2026-10":
            md(f"- {f_['fold']}: " + "; ".join(f"{s.replace('|regular', '')}: {picks[k][0]} {picks[k][1]}-{picks[k][2]}"
                                                 for s in UNDER_SLOTS for k in [f_["fold"] + " " + s] if k in picks))
    nm = sum(v[0].replace("neg_", "") in MODEL_RANKS for v in picks.values())
    late_m = [k + " " + v[0] for k, v in picks.items() if k >= "2026-10" and v[0].replace("neg_", "") in MODEL_RANKS]
    md(f"model-ranked slot-months: {nm} of {len(picks)}; since 2026-10: {late_m}")

    base = build(POOLS, K_RULE, 2, "standard", "chunk")
    viol = sum(len({game[i] for i in s}) < len(s) or len({team[i] for i in s}) < len(s) for _, s in base)
    md(f"base rule slips {len(base)}, same game/team violations {viol}, late-capture slip share "
       f"{np.mean([any(late[i] for i in s) for _, s in base]):.3f}")

    base_pay, no_on = grade(base, "standard"), defaultdict(int)
    for k, (day_, s) in enumerate(base):
        gd = str(dates[day_])
        if gd >= TRACK_START:
            no_on[gd] += 1
            for ln, i in enumerate(s, 1):
                print(f"P1|{gd}|{no_on[gd]}.{ln}|{player[i]}|{prop[i]} {side[i]}{float(df.line.iat[i]):g} x{mult[i]:g}|"
                      f"{int(y[i])}|{base_pay[k]:g}", flush=True)
    if ENV.get("CHECK_ONLY") == "1":
        return

    VAR = [("2-pick K10 (RULE)", POOLS, 10, 2, "standard", "chunk")]
    VAR += [(f"2-pick K{k}", POOLS, k, 2, "standard", "chunk") for k in (6, 8, 12, 16, 20, 30)]
    VAR += [("2-pick full pool", POOLS, None, 2, "standard", "chunk"),
            ("3-pick Std rebU K10 chunk", POOLS, 10, 3, "standard", "chunk"),
            ("3-pick Std rebU K16 chunk", POOLS, 16, 3, "standard", "chunk"),
            ("3-pick Std rebU K10 wheel", POOLS, 10, 3, "standard", "wheel"),
            ("3-pick Std rebU K16 wheel", POOLS, 16, 3, "standard", "wheel")]
    VAR += [(f"3 Flex K{k or ' full'}", POOLS, k, 3, "flex", "chunk") for k in (10, 12, 16, 20, None)]
    VAR += [(f"4 Flex K{k or ' full'}", POOLS, k, 4, "flex", "chunk") for k in (12, 16, 20, None)]
    VAR += [("2-pick K10 no model ranks", POOLS2, 10, 2, "standard", "chunk"),
            ("2-pick K10 no late captures", POOLSL, 10, 2, "standard", "chunk")]
    ITEMS = [build(v[1], v[2], v[3], v[4], v[5]) for v in VAR]

    # nulls
    rng = np.random.default_rng(11)
    strata = pd.DataFrame(dict(d=d, p=prop, t=lt, s=side, m=np.round(np.log(mult) / 0.05).astype(int))).groupby(
        ["d", "p", "t", "s", "m"], sort=False).ngroup().values
    base_order = np.argsort(strata, kind="stable")
    Ys = np.empty((200, N), np.int8)
    for k in range(200):
        perm = np.lexsort((rng.random(N), strata))
        Ys[k, base_order] = y[perm]
    uni, unir = {}, {}
    for i in np.flatnonzero((side == "U") & test[d]):
        uni.setdefault(int(d[i]), []).append(int(i))
        if prop[i] == "rebounds":
            unir.setdefault(int(d[i]), []).append(int(i))

    def ip(items):
        return day_per[np.array([it[0] for it in items], np.int64)]

    def per_means(items, pay):
        p_ = ip(items)
        return [float((pay[sel(p_)] - 1).mean()) if sel(p_).any() else np.nan for _, sel in PERS]

    def seed_job(seed):
        r = np.random.default_rng(1000 + seed)
        out = []
        for name, pools, K, n, st, comp in VAR:
            reb = st == "standard" and n == 3
            items = []
            for day_, order in pools.items():
                o = [i for i in order if prop[i] == "rebounds"] if reb else order
                want = len(o) if K is None else min(K, len(o))
                u = (unir if reb else uni).get(day_, [])
                if not u or not want:
                    continue
                draw = [u[j] for j in r.choice(len(u), min(want, len(u)), replace=False)]
                items += [(day_, s) for s in compose(draw, n, comp)]
            out.append([per_means(items, grade(items, st, era, hc)) for _, era, hc in (PRICE[0], PRICE[3])])
        return out

    _seed_job = seed_job
    with mp.get_context("fork").Pool(4) as pool:
        seeds = np.array(pool.map(_run_seed, range(500), chunksize=5))       # seeds x variants x 2 prices x periods
    log("random control done")

    RES = {}
    for vi, ((name, pools, K, n, st, comp), items) in enumerate(zip(VAR, ITEMS)):
        for pn, era, hc in PRICE:
            pay = grade(items, st, era, hc)
            sh_all = None
            if pn in ("today", "era+hc"):
                sh_all = np.vstack([grade(items, st, era, hc, Ys[c0:c0 + 50]) for c0 in range(0, 200, 50)])
            for pi, (lab, sel) in enumerate(PERS):
                s = stats(items, pay, sel)
                if s is None:
                    continue
                if sh_all is not None:
                    sh = sh_all[:, sel(ip(items))].mean(1) - 1
                    s["pp"] = ((sh >= s["roi"]).sum() + 1) / 201
                    rv = seeds[:, vi, 0 if pn == "today" else 1, pi]
                    rv = rv[np.isfinite(rv)]
                    s["pr"] = ((rv >= s["roi"]).sum() + 1) / (len(rv) + 1)
                    s["rmean"] = float(rv.mean())
                RES[(name, pn, lab)] = s
        log(f"variant {name} done")

    md("")
    md("## B. Frozen rule by period (1u per slip; $ at $2)")
    md("| pricing | period | slips | slips/playing day | units | $ | ROI % [95% day-block] | losing days | streak | max DD u | drought d | "
       "worst wk u | worst mo u | ROI w/o best 3 / 5 days | placebo p | random-leg p (mean ROI) |")
    md("|" + "---|" * 16)
    for pn, _, _ in PRICE:
        for lab, _sel in PERS:
            s = RES.get(("2-pick K10 (RULE)", pn, lab))
            if not s:
                continue
            nul = f"{s['pp']:.3f} | {s['pr']:.3f} ({pc(s['rmean'])})" if "pp" in s else "- | -"
            md(f"| {pn} | {lab} | {s['slips']} | {s['spd']:.1f} | {s['u']:+.1f} | {2 * s['u']:+.0f} | {pc(s['roi'])} "
               f"[{pc(s['lo'])}, {pc(s['hi'])}] | {s['ld']}/{s['days']} ({pc(s['lds'], False)}%) | {s['streak']} | {s['dd']:.1f} | "
               f"{s['drought']} | {s['ww']:+.1f} | {s['wm']:+.1f} | {pc(s['wo3'])} / {pc(s['wo5'])} | {nul} |")
    md("")
    md("### 2026-27 by month (identical under all four pricings)")
    md("| month | slips | slips/day | units | ROI % [95%] | losing days | streak | max DD | ROI w/o best 3 |")
    md("|" + "---|" * 9)
    pay = grade(base, "standard")
    for m in ("2026-10", "2026-11", "2026-12"):
        keep = [k for k, it in enumerate(base) if dates[it[0]].startswith(m)]
        s = stats([base[k] for k in keep], pay[keep], lambda q_: q_ >= 0) if keep else None
        if s:
            md(f"| {m} | {s['slips']} | {s['spd']:.1f} | {s['u']:+.1f} | {pc(s['roi'])} [{pc(s['lo'])}, {pc(s['hi'])}] | "
               f"{s['ld']}/{s['days']} | {s['streak']} | {s['dd']:.1f} | {pc(s['wo3'])} |")

    md("")
    md("## C. Variants: ROI % by period and pricing")
    md("Q = positive in BOTH 2025-26 and 2026-27 (pooled). ROI today columns: 24-25 / 25-26 / 26A / 26B / 2026-27.")
    md("| variant | slips all | slips/day 26-27 | ROI today | today+hc 24-25 / 25-26 | era 24-25 / 25-26 | era+hc 24-25 / 25-26 | "
       "26-27 units / $ | 26-27 95% | Q today | Q era | Q era+hc |")
    md("|" + "---|" * 12)
    labs = [l for l, _ in PERS[:5]]
    for name, *_ in VAR:
        def row(pn, ls):
            return " / ".join(pc(RES[(name, pn, l)]["roi"]) if (name, pn, l) in RES else "-" for l in ls)

        def q(pn):
            a, b = RES.get((name, pn, "2025-26")), RES.get((name, pn, "2026-27"))
            return "yes" if a and b and a["roi"] > 0 and b["roi"] > 0 else "no"

        a, c = RES.get((name, "today", "all")), RES.get((name, "today", "2026-27"))
        md(f"| {name} | {a['slips']} | {c['spd']:.1f} | {row('today', labs)} | {row('today+hc', labs[:2])} | {row('era', labs[:2])} | "
           f"{row('era+hc', labs[:2])} | {c['u']:+.1f} / {2 * c['u']:+.0f} | {pc(c['lo'])}, {pc(c['hi'])} | {q('today')} | {q('era')} | "
           f"{q('era+hc')} |")
    for pn, lab in (("today", "2026-27"), ("today", "2025-26"), ("era+hc", "2025-26"), ("today", "2024-25"), ("era+hc", "2024-25")):
        md("")
        md(f"### Risk, {lab}, {pn}")
        md("| variant | slips | /day | ROI % | losing days | streak | max DD u | drought d | worst wk / mo u | ROI w/o best 3 / 5 | "
           "placebo p | random p (mean) |")
        md("|" + "---|" * 12)
        for name, *_ in VAR:
            s = RES.get((name, pn, lab))
            if not s:
                continue
            md(f"| {name} | {s['slips']} | {s['spd']:.1f} | {pc(s['roi'])} | {s['ld']}/{s['days']} ({pc(s['lds'], False)}%) | "
               f"{s['streak']} | {s['dd']:.1f} | {s['drought']} | {s['ww']:+.1f} / {s['wm']:+.1f} | {pc(s['wo3'])} / {pc(s['wo5'])} | "
               f"{s.get('pp', float('nan')):.3f} | {s.get('pr', float('nan')):.3f} ({pc(s.get('rmean'))}) |")

    if WRITE:
        conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_ud_shadow_out (section text, variant text, pricing text, period text,"
                     " v jsonb, run_at timestamptz default now())")
        conn.execute("DELETE FROM nba_research.x2_ud_shadow_out WHERE section='variant'")
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO nba_research.x2_ud_shadow_out (section, variant, pricing, period, v) "
                            "VALUES ('variant',%s,%s,%s,%s)",
                            [(k[0], k[1], k[2], json.dumps({a: (None if b != b else round(float(b), 5)) for a, b in v.items()}))
                             for k, v in RES.items()])

    gone_report(mix, base, grade, stats, PERS, pc)


def gone_report(mix, base, grade, stats, PERS, pc):
    """leg gone / moved, using the 'close' snapshot as the moment of placing (the latest the data can show)."""
    cl = copy_sql(conn, "SELECT game_date, market_key, player, side, line::float8 AS line, price, multiplier::float8 AS multiplier, "
                        "snapshot_ts, fetched_at, commence_time, event_id FROM nba_market.board_snapshots "
                        "WHERE bookmaker='underdog' AND snapshot_label='close' AND line IS NOT NULL")
    for c in ("snapshot_ts", "fetched_at", "commence_time"):
        cl[c] = pd.to_datetime(cl[c], utc=True, format="ISO8601")
    live = cl.event_id.astype(str).str.startswith("live-")
    cl["cap"] = cl.fetched_at.where(live, cl.snapshot_ts)
    cl["live"] = live
    cl = cl[~(cl.cap >= cl.commence_time)]
    newest = cl.groupby(["game_date", "commence_time", "live"], dropna=False).cap.transform("max")
    cl = cl[~(cl.live & (cl.cap < newest))].copy()
    cl["date"] = pd.to_datetime(cl.game_date).dt.strftime("%Y-%m-%d")
    nmap = {p: LB.NN.norm_name(p) for p in cl.player.dropna().unique()}
    cl["nk"] = cl.player.map(nmap)
    cl["prop"] = [LB.prop_of(LB.base_market(m)) for m in cl.market_key]
    cl = cl[[LB.side_of(s) == "U" for s in cl.side]].copy()
    pr = pd.to_numeric(cl.price, errors="coerce").astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        dc = np.where(pr > 0, 1 + pr / 100.0, 1 + 100.0 / -pr)
    m = pd.to_numeric(cl.multiplier, errors="coerce").astype(float)
    cl["m"] = np.where(m.notna(), m, np.where(pr == -137, 1.0, np.round(dc / LB.DEC137, 3)))
    cl["alt"] = cl.market_key.str.endswith("_alternate")
    cl = cl.sort_values(["alt", "cap"])
    lines = {}
    for r in cl.itertuples(index=False):
        lines.setdefault((r.date, r.nk, r.prop), {}).setdefault(round(float(r.line), 1), float(r.m))
    have = set(cl.date)
    dates_line = df.line.values.astype(float)

    def status(i):
        gd = str(gdate[i])
        if gd not in have:
            return "no_close_date", None
        ls = lines.get((gd, player[i], prop[i]))
        if not ls:
            return "gone", None
        l0 = round(float(dates_line[i]), 1)
        if l0 in ls:
            return "same", None
        up = [l for l in ls if l > l0 and ls[l] == ls[l]]
        if up:
            return "better", (min(up), ls[min(up)])
        return "worse", None

    order_of = day_pools(mix)
    stt = {}
    for day_, order in order_of.items():
        for i in order:
            stt[i] = status(i)
    ok = ("same", "no_close_date")
    md("")
    md("## A2. Leg gone / moved between the window snapshot and the close snapshot (rule's legs)")
    for lab, sel in PERS:
        legs = [i for day_, s in base if sel(day_per[day_]) for i in s]
        if legs:
            sh = pd.Series([stt[i][0] for i in legs]).value_counts(normalize=True)
            md(f"{lab}: " + ", ".join(f"{k} {100 * v:.1f}%" for k, v in sh.items()))

    stat = pd.to_numeric(df.stat_actual, errors="coerce").values.astype(float)

    def policy(name):
        """-> items, multiplier vector, outcome vector. A leg moved to a higher line is re-graded at that line."""
        items, mm, yy = [], mult.copy(), y.copy()
        byday = {}
        for day_, s in base:
            byday.setdefault(day_, []).append(s)
        for day_, slips in byday.items():
            used = {i for s in slips for i in s}
            for s in slips:
                cur, failed = [], False
                for i in s:
                    st_, alt_ = stt[i]
                    if st_ in ok:
                        cur.append(i)
                    elif st_ == "better" and name.startswith("keep"):
                        cur.append(i)
                        mm[i] = alt_[1]
                        if stat[i] == stat[i] and y[i] != -1 or (stat[i] == stat[i] and abs(stat[i] - dates_line[i]) < 1e-6):
                            yy[i] = -1 if abs(stat[i] - alt_[0]) < 1e-6 else int(stat[i] < alt_[0])
                if len(cur) < len(s):
                    if name.endswith("sub"):
                        for i in order_of[day_]:
                            if (i in used or stt[i][0] not in ok or team[i] is None or player[i] in {player[j] for j in cur}
                                    or game[i] in {game[j] for j in cur} or team[i] in {team[j] for j in cur}):
                                continue
                            cur.append(i)
                            used.add(i)
                            if len(cur) == len(s):
                                break
                    failed = len(cur) < len(s)
                if not failed:
                    items.append((day_, cur))
        return items, mm, yy

    md("")
    md("| policy at placing time (close snapshot) | pricing | slips 26-27 / all | ROI % 24-25 / 25-26 / 26A / 26B / 2026-27 | "
       "26-27 units | losing days | streak | max DD | drought |")
    md("|" + "---|" * 9)
    for name, label in ((None, "enter at window as built (frozen rule)"), ("drop", "drop the slip"),
                        ("sub", "substitute next ranked leg of the pool, else drop"), ("keep-drop", "keep at better line, else drop"),
                        ("keep-sub", "keep at better line, else substitute")):
        items, mm, yy = (base, None, None) if name is None else policy(name)
        for pn, era, hc in (("today", False, False), ("era+hc", True, True)):
            m_ = None
            if mm is not None:
                m_ = np.where(ud_def, mm * 0.983, mm) if hc else mm
            pay = grade(items, "standard", era, hc, yy, m_)
            res = [stats(items, pay, sel) for _, sel in PERS[:5]]
            c = res[4]
            md(f"| {label} | {pn} | {c['slips']} / {len(items)} | " + " / ".join(pc(r['roi']) if r else "-" for r in res)
               + f" | {c['u']:+.1f} | {c['ld']}/{c['days']} | {c['streak']} | {c['dd']:.1f} | {c['drought']} |")


if MODE == "pack":
    run_pack()
else:
    run_shadow()
log("DONE")
