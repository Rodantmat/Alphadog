#!/usr/bin/env python3
"""
X2 TIMING: does ENTRY TIME (morning / window / close), cross-app line divergence or a stale app line pay?
Reads nba_market.board_snapshots / fliff_pickem_board / ud_line_flags, nba_calendar, nba_stats logs (via research_x2_legs_build.Logs).
Writes ONLY nba_research.x2_timing_legs (one row per date, app, player, prop; main lines only) when X2_WRITE=1.
No look-ahead: every rule at time t uses lines / odds captured at or before t. Outcomes are graded at the line taken.
Env: X2_FROM X2_TO (default both seasons + 2026-27), X2_DATES, X2_WRITE=1, X2_PERM (placebo draws, default 100).
"""
import os
import time
import warnings
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg

import nba_names as NN
import research_x2_legs_build as B
import research_x2_pricing as PR

T0 = time.time()
LABS = ["morning", "window", "close"]
S = {"morning": "m", "window": "w", "close": "c"}
DFS = ["prizepicks", "underdog", "sleeper", "betr", "betr_us_dfs"]   # 'fliff' in board_snapshots = sportsbook: NOT used
BOOKS = B.BOOKS
PROPS = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",),
         "blocks": ("blk",), "turnovers": ("tov",), "stocks": ("stl", "blk"), "pts_reb": ("pts", "reb"),
         "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "pra": ("pts", "reb", "ast")}
MK = {"player_" + k: v for k, v in B.PROP.items() if v in PROPS}
GROUP = {"points": "scoring", "pra": "scoring", "pts_reb": "scoring", "pts_ast": "scoring", "rebounds": "reb_ast",
         "assists": "reb_ast", "reb_ast": "reb_ast"}
BE = {"prizepicks": 0.5503, "underdog": 0.5345, "underdog_priced": 0.5345, "betr": 0.5425, "fliff": 0.5556, "sleeper": np.nan}
APPS = ["prizepicks", "underdog", "underdog_priced", "sleeper", "betr", "fliff"]
PERIODS = ["2024-25", "2025-26", "26A", "26B"]


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def period(d):
    if d < date(2025, 9, 1):
        return "2024-25"
    if d < date(2026, 9, 1):
        return "2025-26"
    return "26A" if d <= date(2026, 11, 8) else "26B"


# ------------------------------------------------------------------ build
def capture_filter(df):
    """rows of ONE capture per (date, book, label[, event]), strictly before the leg's own tip."""
    live = df.event_id.astype(str).str.startswith("live-")
    df = df.assign(cap=df.fetched_at.where(live, df.snapshot_ts),
                   grp=np.where(live & ~df.book.isin(BOOKS), "live", df.event_id.astype(str)))
    own = df.tip.fillna(df.first_tip)
    df = df[own.notna() & (df.cap < own)]
    if not len(df):
        return df
    keys = ["game_date", "book", "label", "grp"]
    early = df[df.cap < df.first_tip].groupby(keys).cap.max().rename("t_early")
    anyc = df.groupby(keys).cap.max().rename("t_any")
    df = df.join(early, on=keys).join(anyc, on=keys)
    target = df.t_early.where(df.t_early.notna(), df.t_any)
    df = df[(df.cap <= target) & (df.cap >= target - pd.Timedelta(minutes=10))]
    return df.drop(columns=["t_early", "t_any", "grp"])


def build_chunk(conn, L, teams, a, b):
    board = B.q(conn, """SELECT game_date, bookmaker book, snapshot_label label, market_key, player, side, line::float8 line, price,
                                multiplier::float8 mult, snapshot_ts, fetched_at, commence_time, event_id, home_team, away_team
                         FROM nba_market.board_snapshots WHERE game_date BETWEEN %s AND %s AND bookmaker = ANY(%s)
                           AND snapshot_label = ANY(%s) AND (market_key = ANY(%s) OR (bookmaker = ANY(%s) AND market_key = ANY(%s)))
                           AND line IS NOT NULL""",
                (a, b, DFS + BOOKS, LABS, list(MK), BOOKS, [k + "_alternate" for k in MK]))
    fp = B.q(conn, """SELECT game_date, label, snapshot_ts, player, prop, line::float8 line, option_type, multiplier::float8 mult, tip_utc
                      FROM nba_market.fliff_pickem_board WHERE game_date BETWEEN %s AND %s AND label = ANY(%s)""", (a, b, LABS))
    if not len(board):
        return None
    for c in ("snapshot_ts", "fetched_at", "commence_time"):
        board[c] = B.ts(board[c])
    if len(fp):
        fp = fp[fp.prop.isin(PROPS)].copy()
        fp["snapshot_ts"] = B.ts(fp.snapshot_ts)
        fp["commence_time"] = B.ts(fp.tip_utc)
        fp["fetched_at"] = fp.snapshot_ts
        fp["book"], fp["event_id"] = "fliff_pickem", "live-fp"
        fp["market_key"] = fp.prop.map({v: k for k, v in MK.items()})
        fp["side"] = np.where(fp.option_type == 0, "Over", "Under")
        fp["price"] = np.nan
        fp["home_team"] = fp["away_team"] = None
        board = pd.concat([board, fp[[c for c in board.columns if c in fp.columns]]], ignore_index=True)
    # tips
    cal = B.q(conn, "SELECT game_date, home_team_tricode h, away_team_tricode a, game_datetime_utc t, game_id::text gid "
                    "FROM nba_calendar.games WHERE game_date BETWEEN %s AND %s", (a, b))
    team_tip, team_game = {}, {}
    for r in cal.itertuples(index=False):
        for t in (r.h, r.a):
            if r.t is not None:
                team_tip[(r.game_date, t)] = pd.Timestamp(r.t).tz_convert("UTC")
            team_game[(r.game_date, t)] = r.gid
    ev = board.dropna(subset=["home_team", "commence_time"]).groupby(["game_date", "home_team", "away_team"]).commence_time.min()
    for (gd, h, aw), t in ev.items():
        for tm in (teams.get(h), teams.get(aw)):
            if tm:
                team_tip.setdefault((gd, tm), t)
    first = {}
    for (gd, _), t in team_tip.items():
        if pd.notna(t) and (gd not in first or t < first[gd]):
            first[gd] = t
    # identity (team today only used for game / tip, never for a decision feature)
    board = board[~board.player.astype(str).str.contains(" + ", regex=False)].copy()
    nk = {p: NN.norm_name(p) for p in board.player.unique()}
    board["nk"] = board.player.map(nk)
    ids = {}
    for gd, k in set(zip(board.game_date, board.nk)):
        pid = L.resolve(k, B.season_of(gd))
        team = None
        if pid is not None:
            today = L.rec.get((pid, gd))
            team = today["team"] if today else L.last_team(pid, gd)
        ids[(gd, k)] = (pid, team)
    board["pid"] = pd.Series([ids[(d, k)][0] for d, k in zip(board.game_date, board.nk)], index=board.index, dtype="object")
    board["team"] = pd.Series([ids[(d, k)][1] for d, k in zip(board.game_date, board.nk)], index=board.index, dtype="object")
    board = board[board.pid.notna()].copy()
    board["pid"] = board.pid.astype(int)
    board["tip"] = B.ts(pd.Series([c if pd.notna(c) else team_tip.get((d, t), pd.NaT)
                                   for c, d, t in zip(list(board.commence_time), board.game_date, board.team)],
                                  index=board.index, dtype="object"))
    board["first_tip"] = B.ts(pd.Series([first.get(d) for d in board.game_date], index=board.index, dtype="object"))
    board = capture_filter(board)
    if not len(board):
        return None
    board["prop"] = board.market_key.str.replace("_alternate", "", regex=False).map(MK)
    board["s"] = np.where(board.side.astype(str).str.lower().str[0].isin(["o", "y", "m", "h"]), "o", "u")

    # ---- sharp books: two-way devig per book at the same label and line
    bk = board[board.book.isin(BOOKS)].copy()
    pr = pd.to_numeric(bk.price, errors="coerce").astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        bk["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
    bk = bk[pr.notna() & (pr != 0)]
    K = ["game_date", "label", "pid", "prop", "line"]
    bk = bk.sort_values("cap").drop_duplicates(K + ["book", "s"], keep="last")
    shp = None
    if len(bk):
        o = bk[bk.s == "o"][K + ["book", "ip", "cap"]]
        u = bk[bk.s == "u"][K + ["book", "ip", "cap"]]
        w = o.merge(u, on=K + ["book"], suffixes=("_o", "_u"))
        if len(w):
            w["p"] = w.ip_o / (w.ip_o + w.ip_u)
            w["pcap"] = w[["cap_o", "cap_u"]].max(axis=1)
            shp = w.groupby(K).agg(pm=("p", "mean"), nb=("p", "size"), pcap=("pcap", "max")).reset_index()

    # ---- DFS main lines
    d = board[~board.book.isin(BOOKS)].copy()
    d["app"] = d.book.map({"betr_us_dfs": "betr", "fliff_pickem": "fliff"}).fillna(d.book)
    hid = B.q(conn, """SELECT game_date, snapshot_label label, player, market_key, line::float8 line FROM nba_market.ud_line_flags
                       WHERE hide AND game_date BETWEEN %s AND %s""", (a, b))
    if len(hid):
        hs = {(r.game_date, r.label, r.player, r.market_key, round(r.line, 2)) for r in hid.itertuples(index=False)}
        drop = [(ap == "underdog") and ((g, lb, pl, m, round(float(ln), 2)) in hs) for ap, g, lb, pl, m, ln in
                zip(d.app, d.game_date, d.label, d.player, d.market_key, d.line)]
        d = d[~np.array(drop, dtype=bool)]
    # multiplier: PP / betr standard = 1; UD = feed factor (missing with the -137 placeholder = 1)
    m = pd.to_numeric(d["mult"], errors="coerce").astype(float)
    m = m.where(~d.app.isin(["prizepicks", "betr"]), 1.0)
    m = m.where(~((d.app == "underdog") & m.isna() & (pd.to_numeric(d.price, errors="coerce") == -137)), 1.0)
    d["mult"] = m
    d = d[d["mult"].notna()]
    K2 = ["game_date", "app", "label", "pid", "prop", "line"]
    d = d.sort_values("cap").drop_duplicates(K2 + ["s"], keep="last")
    base = d.groupby(K2).agg(cap=("cap", "max"), tip=("tip", "min"), team=("team", "first"), ns=("s", "size")).reset_index()
    for side in ("o", "u"):
        base = base.merge(d[d.s == side][K2 + ["mult"]].rename(columns={"mult": "mu_" + side}), on=K2, how="left")
    # several "main" lines for one leg: two-sided first, then the most balanced
    target = np.where(base.app.isin(["sleeper", "fliff"]), 1.8, 1.0)
    base["bal"] = (base.mu_o.fillna(9) - target).abs() + (base.mu_u.fillna(9) - target).abs()
    base = base.sort_values(["ns", "bal"], ascending=[False, True]).drop_duplicates(K2[:-1])
    if shp is not None:
        base = base.merge(shp, on=K, how="left")
        late = base.pcap.notna() & (B.ts(base.pcap) > base.cap + pd.Timedelta(minutes=5))   # odds stamped after entry
        base.loc[late, ["pm", "nb"]] = np.nan
    else:
        base["pm"] = base["nb"] = np.nan
    base["mtt"] = (base.tip - base.cap).dt.total_seconds() / 60.0
    out = None
    KK = ["game_date", "app", "pid", "prop"]
    for lab in LABS:
        x = base[base.label == lab][KK + ["line", "mu_o", "mu_u", "cap", "mtt", "pm", "nb", "team"]]
        x = x.rename(columns={c: f"{c}_{S[lab]}" for c in ["line", "mu_o", "mu_u", "cap", "mtt", "pm", "nb", "team"]})
        out = x if out is None else out.merge(x, on=KK, how="outer")
    out["team"] = out.team_c.fillna(out.team_w).fillna(out.team_m)
    out = out.drop(columns=["team_m", "team_w", "team_c"])
    stat, gid = [], []
    for gd, pid, prop, team in zip(out.game_date, out.pid, out["prop"], out.team):
        r = L.rec.get((pid, gd))
        stat.append(float(sum(r[c.upper()] for c in PROPS[prop])) if r is not None and r["played"] else np.nan)
        gid.append(team_game.get((gd, team)) or (r["game_id"] if r else None) or f"{gd}:{team}")
    out["stat"] = stat
    out["game_id"] = gid
    return out[out.game_date.isin(L.dates)]            # a date without box scores cannot be graded


COLS = ["game_date", "app", "pid", "prop", "team", "game_id", "stat"] + [f"{c}_{t}" for t in "mwc"
        for c in ("line", "mu_o", "mu_u", "cap", "mtt", "pm", "nb")]


def write(conn, df):
    types = {"game_date": "date", "app": "text", "pid": "int", "prop": "text", "team": "text", "game_id": "text", "stat": "real"}
    ddl = ", ".join(f"{c} {types.get(c, 'timestamptz' if c.startswith('cap') else 'smallint' if c.startswith('nb') else 'real')}"
                    for c in COLS)
    with conn.transaction():
        conn.execute("DROP TABLE IF EXISTS nba_research.x2_timing_legs")
        conn.execute(f"CREATE TABLE nba_research.x2_timing_legs ({ddl})")
        with conn.cursor() as cur, cur.copy("COPY nba_research.x2_timing_legs (" + ",".join(COLS) + ") FROM STDIN") as cp:
            ints = {"pid"} | {f"nb_{t}" for t in "mwc"}
            for row in df[COLS].itertuples(index=False, name=None):
                cp.write_row([None if (v is None or v is pd.NaT or v != v) else (int(v) if c in ints else v)
                              for v, c in zip(row, COLS)])
    conn.execute("ANALYZE nba_research.x2_timing_legs")
    log("x2_timing_legs size " + conn.execute(
        "SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_timing_legs'))").fetchone()[0])


# ------------------------------------------------------------------ analysis
def add_consensus(t):
    """for each leg and time: median line of the OTHER apps captured within 30 min of this app's capture."""
    apps = ["prizepicks", "underdog", "sleeper", "betr", "fliff"]
    K = ["game_date", "pid", "prop"]
    idx = pd.MultiIndex.from_frame(t[K])
    own_app = t.app.to_numpy()
    for x in "mwc":
        src = t[(t.app != "underdog") | (((t[f"mu_o_{x}"].fillna(t[f"mu_u_{x}"])) - 1).abs() <= 0.2)]
        V = src.pivot_table(index=K, columns="app", values=f"line_{x}", aggfunc="first").reindex(columns=apps).reindex(idx).to_numpy(float).copy()
        C = src.pivot_table(index=K, columns="app", values=f"sec_{x}", aggfunc="first").reindex(columns=apps).reindex(idx).to_numpy(float)
        own = t[f"sec_{x}"].to_numpy(float)
        for j, a in enumerate(apps):
            V[own_app == a, j] = np.nan
        V[~(np.abs(C - own[:, None]) <= 1800)] = np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            t[f"cons_{x}"] = np.nanmedian(V, axis=1)
        t[f"nc_{x}"] = np.isfinite(V).sum(axis=1)
    # stale: mean move of the other apps between two times (only apps present at both)
    for a0, a1 in (("m", "w"), ("m", "c"), ("w", "c")):
        t["_d"] = t[f"line_{a1}"] - t[f"line_{a0}"]
        V = t.pivot_table(index=K, columns="app", values="_d", aggfunc="first").reindex(columns=apps).reindex(idx).to_numpy(float).copy()
        for j, a in enumerate(apps):
            V[own_app == a, j] = np.nan
        n = np.isfinite(V).sum(axis=1)
        t[f"om_{a0}{a1}"] = np.where(n > 0, np.nansum(V, axis=1) / np.maximum(n, 1), np.nan)
    return t.drop(columns="_d")


def long_form(t):
    """one row per leg-side-entry time."""
    rows = []
    for x in "mwc":
        base = t[t[f"line_{x}"].notna()]
        for side, sg in (("O", 1), ("U", -1)):
            z = base[base[f"mu_{side.lower()}_{x}"].notna()]
            line = z[f"line_{x}"].to_numpy(float)
            stat = z.stat.to_numpy(float)
            won = np.where(np.isnan(stat) | (np.abs(stat - line) < 1e-6), np.nan, ((stat - line) * sg > 0).astype(float))
            pm = z[f"pm_{x}"].to_numpy(float)
            r = pd.DataFrame({"d": z.game_date.values, "app": z.app.values, "pid": z.pid.values, "prop": z["prop"].values,
                              "team": z.team.values, "game_id": z.game_id.values, "t": x, "side": side, "line": line,
                              "mult": z[f"mu_{side.lower()}_{x}"].to_numpy(float), "cap": z[f"sec_{x}"].values, "won": won,
                              "p": pm if sg > 0 else 1 - pm,
                              "gap": (z[f"cons_{x}"].to_numpy(float) - line) * sg, "nc": z[f"nc_{x}"].values,
                              "avail_c": z.line_c.notna().values,
                              "clv": (z.line_c.to_numpy(float) - line) * sg})
            for a0, a1 in (("m", "w"), ("m", "c"), ("w", "c")):
                if a1 == x:
                    same = np.abs(z[f"line_{a0}"].to_numpy(float) - line) < 1e-6
                    r[f"st_{a0}"] = np.where(same, z[f"om_{a0}{a1}"].to_numpy(float) * sg, np.nan)
                    p0 = z[f"pm_{a0}"].to_numpy(float)
                    r[f"sp_{a0}"] = np.where(same, (pm - p0) * sg, np.nan)
            rows.append(r)
    d = pd.concat(rows, ignore_index=True)
    # Underdog: strict regular (multiplier 1) and, separately, every main line priced with its own multiplier
    ud = d[d.app == "underdog"]
    pri = ud[(ud.mult >= 0.75) & (ud.mult <= 1.25)].assign(app="underdog_priced")
    d = d[(d.app != "underdog") | ((d.mult - 1).abs() < 0.005)]
    d = pd.concat([d, pri], ignore_index=True)
    be0 = d.app.map(BE).astype(float)
    # Sleeper and Fliff quote a decimal multiplier per side (Fliff 1.45-2.40), so their break-even is 1/mult (flat 55.56% = 1.80 only)
    d["be"] = np.where(d.app.isin(["sleeper", "fliff"]), 1.0 / d.mult,
                       np.where(d.app == "underdog_priced", be0 / d.mult, be0))
    d["per"] = [period(x) for x in d.d]
    d["grp"] = d["prop"].map(GROUP).fillna("counting")
    return d


def stats(x):
    g = x[x.won.notna()]
    n = len(g)
    if not n:
        return None
    r = g.won / g.be - 1
    day = r.groupby(g.d).agg(["sum", "size"])
    roi = r.mean()
    se = np.sqrt(((day["sum"] - roi * day["size"]) ** 2).sum()) / n if len(day) > 1 else np.nan
    return dict(n=n, days=len(day), hit=g.won.mean(), be=g.be.mean(), roi=roi, se=se)


def fmt(s):
    if s is None:
        return "-"
    return f"n={s['n']} hit={100 * s['hit']:.1f} be={100 * s['be']:.1f} roi={100 * s['roi']:+.1f}+-{100 * 1.96 * s['se']:.1f}"


def rules(d):
    """name -> (entry time, boolean mask, strength). Every mask uses only columns known at that entry time."""
    out = {}
    nan = pd.Series(np.nan, index=d.index)
    for x in "mwc":
        at = d.t == x
        for thr in (0.5, 1.0, 1.5):
            out[f"DIV{thr}@{x}"] = (x, at & (d.gap >= thr - 1e-9), d.gap)
            out[f"DIV{thr}@{x}/2apps"] = (x, at & (d.gap >= thr - 1e-9) & (d.nc >= 2), d.gap)
        for mg in (0.0, 0.02, 0.04):
            out[f"SHARP+{int(mg * 100)}@{x}"] = (x, at & (d.p >= d.be + mg), d.p - d.be)
    for a0, a1 in (("m", "w"), ("m", "c"), ("w", "c")):
        st = d[f"st_{a0}"] if f"st_{a0}" in d else nan
        sp = d[f"sp_{a0}"] if f"sp_{a0}" in d else nan
        for thr in (0.5, 1.0):
            out[f"STALE{thr}@{a0}>{a1}"] = (a1, (d.t == a1) & (st >= thr - 1e-9), st)
        out[f"SHARPMOVE3@{a0}>{a1}"] = (a1, (d.t == a1) & (sp >= 0.03), sp)
    return out


def split(x):
    yield "all", x
    for s in ("O", "U"):
        yield s, x[x.side == s]
    for g in ("scoring", "reb_ast", "counting"):
        yield g, x[x.grp == g]


def placebo(u, sel_index, k):
    """shuffle outcomes inside (date, prop, side) among all legs of that app and entry time: keeps base rates, kills selection."""
    u = u[u.won.notna()]
    sel = u.index.isin(sel_index)
    if not sel.sum():
        return None
    codes = u.groupby(["d", "prop", "side"], sort=False).ngroup().to_numpy()
    order = np.argsort(codes, kind="stable")
    won, be = u.won.to_numpy(float)[order], u.be.to_numpy(float)[order]
    c, s = codes[order], sel[order]
    rng = np.random.default_rng(7)
    res = []
    for _ in range(k):
        perm = np.lexsort((rng.random(len(c)), c))
        res.append(np.mean(won[perm][s] / be[s] - 1))
    return float(np.mean(res)), float(np.quantile(res, 0.95))


def random_time(d, m, k=50):
    """same (date, app, player, prop, side) as the rule's picks but entered at a random offered time, graded at that line."""
    keys = ["d", "app", "pid", "prop", "side"]
    picks = d.loc[m, keys].drop_duplicates()
    if not len(picks):
        return None
    z = d[keys + ["won", "be"]].merge(picks.assign(k=np.arange(len(picks))), on=keys)
    z = z[z.won.notna()].sort_values("k")
    if not len(z):
        return None
    r = (z.won / z.be - 1).to_numpy()
    _, start, cnt = np.unique(z.k.to_numpy(), return_index=True, return_counts=True)
    rng = np.random.default_rng(11)
    return float(np.mean([r[start + (rng.random(len(cnt)) * cnt).astype(int)].mean() for _ in range(k)]))


STRUCT = {"prizepicks": "power", "underdog": "standard", "underdog_priced": "standard", "sleeper": "max", "betr": "perfect",
          "fliff": "max"}


def slips(x, app, strength, size, per_day=3):
    """greedy: same decision time (one capture), distinct games, one leg per player per day; best strength first; <= per_day."""
    x = x.assign(st=strength.reindex(x.index)).sort_values(["d", "cap", "st", "pid"], ascending=[True, True, False, True])
    papp = "underdog" if app == "underdog_priced" else app
    out = []
    for d_, day in x.groupby("d", sort=True):
        used, n = set(), 0
        for _cap, slot in day.groupby("cap", sort=True):
            while n < per_day:
                cur, games = [], set()
                for r in slot.itertuples():
                    if r.pid in used or r.game_id in games or any(c.pid == r.pid for c in cur):
                        continue
                    cur.append(r)
                    games.add(r.game_id)
                    if len(cur) == size:
                        break
                if len(cur) < size:
                    break
                legs = [{"line_type": "standard", "mult": float(c.mult), "side": "over" if c.side == "O" else "under",
                         "game_id": c.game_id, "team": c.team, "player": c.pid} for c in cur]
                res = ["void" if np.isnan(c.won) else ("hit" if c.won else "miss") for c in cur]
                out.append((d_, PR.slip_payout(papp, STRUCT[app], legs, res)))
                used |= {c.pid for c in cur}
                n += 1
    return pd.DataFrame(out, columns=["d", "pay"])


def slip_stats(s, ndays):
    if not len(s):
        return "no slips"
    pl = (s.pay - 1).groupby(s.d).sum()
    cum = pl.cumsum().to_numpy()
    dd = float((np.maximum.accumulate(np.maximum(cum, 0)) - cum).max())
    streak = best = 0
    for v in pl:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    dry = bd = 0
    for v in s.groupby("d").pay.max():
        dry = dry + 1 if v <= 1 else 0
        bd = max(bd, dry)
    return (f"slips={len(s)} days={s.d.nunique()}/{ndays} perday={len(s) / max(ndays, 1):.2f} win={100 * (s.pay > 1).mean():.1f}% "
            f"roi={100 * (s.pay.mean() - 1):+.1f}% losedays={int((pl < 0).sum())} streak={best} maxdd={dd:.1f}u drought={bd}d")


def analyse(d):
    perm = int(os.environ.get("X2_PERM", "100"))
    print("\n##A FLAT all legs by app x entry time x side (per period)")
    for app in APPS:
        for x in "mwc":
            z = d[(d.app == app) & (d.t == x)]
            if not len(z):
                continue
            for side in ("O", "U"):
                y = z[z.side == side]
                print(f"A {app} @{x} {side} | " + " | ".join(f"{p}: {fmt(stats(y[y.per == p]))}" for p in PERIODS))
    print("\n##A2 MATCHED legs (offered at every time that exists for that app in that period), both sides")
    K = ["d", "app", "pid", "prop", "side"]
    nt = d.groupby(["per", "app"]).t.nunique()
    have = d.groupby(K).t.transform("size")
    need = pd.Series(list(zip(d.per, d.app)), index=d.index).map(nt.to_dict())
    z = d[(have == need) & (need > 1)]
    for app in APPS:
        for x in "mwc":
            y = z[(z.app == app) & (z.t == x)]
            if len(y):
                print(f"A2 {app} @{x} | " + " | ".join(f"{p}: {fmt(stats(y[y.per == p]))}" for p in PERIODS))
    print("\n##A3 early (@m, @w) app x side x prop cells with roi>0 in 2025-26 AND a 2026-27 half (n>=100)")
    for x in "mw":
        y = d[d.t == x]
        for (app, side, prop), c in y.groupby(["app", "side", "prop"]):
            v = {p: stats(c[c.per == p]) for p in PERIODS}
            pos = [p for p in PERIODS if v[p] and v[p]["roi"] > 0 and v[p]["n"] >= 100]
            if "2025-26" in pos and ("26A" in pos or "26B" in pos):
                print(f"A3 {app} @{x} {side} {prop} | " + " | ".join(f"{p}: {fmt(v[p])}" for p in PERIODS))
    print("\n##B DESCRIPTIVE (not tradable): entry line vs the close line, both sides")
    for app in APPS:
        for x in "mw":
            y = d[(d.app == app) & (d.t == x)]
            if not len(y):
                continue
            for nm, mk in (("moved_for", y.clv > 0), ("same", y.clv == 0), ("moved_against", y.clv < 0), ("gone_at_close", ~y.avail_c)):
                print(f"B {app} @{x} {nm} | " + " | ".join(f"{p}: {fmt(stats(y[mk & (y.per == p)]))}" for p in PERIODS))
    print("\n##W WALK-FORWARD cell selector: cell=(app,time,side,prop); bet a date only if the cell's PRIOR hit >= prior be + 1pt, n>=200")
    g = d[d.won.notna()]
    day = g.groupby(["app", "t", "side", "prop", "d"]).agg(w=("won", "sum"), n=("won", "size"), b=("be", "sum")).reset_index()
    day = day.sort_values("d")
    c = day.groupby(["app", "t", "side", "prop"])
    pw, pn, pb = c.w.cumsum() - day.w, c.n.cumsum() - day.n, c.b.cumsum() - day.b
    day["on"] = (pn >= 200) & ((pw - pb) / pn.replace(0, np.nan) >= 0.01)
    wf = g.merge(day[day.on][["app", "t", "side", "prop", "d"]], on=["app", "t", "side", "prop", "d"])
    for app in APPS:
        for x in "mwc":
            y = wf[(wf.app == app) & (wf.t == x)]
            if len(y):
                print(f"W {app} @{x} | " + " | ".join(f"{p}: {fmt(stats(y[y.per == p]))}" for p in PERIODS))
    R = rules(d)
    res = []
    for name, (x, m, st) in R.items():
        m = m.fillna(False)
        for app in APPS:
            z = d[m & (d.app == app)]
            if len(z) < 30:
                continue
            for sp, y in split(z):
                v = {p: stats(y[y.per == p]) for p in PERIODS}
                v["2026-27"] = stats(y[y.per.isin(["26A", "26B"])])
                res.append((app, name, sp, v))
    log(f"rule cells evaluated: {len(res)}")
    print("\n##C TRADABLE rules, split=all (every app x rule)")
    for app, name, sp, v in res:
        if sp == "all":
            print(f"C {app} {name} | " + " | ".join(f"{p}: {fmt(v[p])}" for p in PERIODS))
    print("\n##P cells with roi>0 in BOTH 2025-26 (n>=100) and 2026-27 (n>=100)")
    npos = nboth = 0
    for app, name, sp, v in res:
        a, b = v["2025-26"], v["2026-27"]
        if a and b and a["n"] >= 100 and b["n"] >= 100:
            nboth += 1
            if a["roi"] > 0 and b["roi"] > 0:
                npos += 1
                print(f"P {app} {name} [{sp}] | " + " | ".join(f"{p}: {fmt(v[p])}" for p in PERIODS + ["2026-27"]))
    print(f"P summary: {npos} of {nboth} cells testable in both seasons are positive in both")
    print("\n##S best 2 rules per app: chosen on the EARLIEST period with n>=150 (split=all), then followed forward")
    for app in APPS:
        cand = [(n, v) for a, n, sp, v in res if a == app and sp == "all"]
        train = next((p for p in PERIODS if any(v[p] and v[p]["n"] >= 150 for _, v in cand)), None)
        if not train:
            print(f"S {app}: no rule with 150 legs")
            continue
        ranked = sorted([(v[train]["roi"], n, v) for n, v in cand if v[train] and v[train]["n"] >= 150],
                        key=lambda q: q[0], reverse=True)
        for rank, (_, name, v) in enumerate(ranked[:2]):
            x, m, st = R[name]
            m = m.fillna(False) & (d.app == app)
            print(f"S {app} #{rank + 1} {name} chosen on {train}")
            for p in PERIODS:
                y = d[m & (d.per == p)]
                if not len(y):
                    continue
                scope = d[(d.app == app) & (d.per == p)]
                pl = placebo(scope[scope.t == x], y.index, perm)
                rt = random_time(scope, m.reindex(scope.index))
                print(f"S   {p}{' (train)' if p == train else ''} flat {fmt(v[p])} | random-time roi="
                      f"{'-' if rt is None else f'{100 * rt:+.1f}'} | placebo mean/p95="
                      f"{'-' if pl is None else f'{100 * pl[0]:+.1f}/{100 * pl[1]:+.1f}'}")
                ndays = scope[scope.t == x].d.nunique()
                for size in (2, 3):
                    print(f"S     {size}-pick {slip_stats(slips(y, app, st, size), ndays)}")


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    tm = B.q(conn, "SELECT full_name, abbreviation FROM nba_ref.teams")
    teams = dict(zip(tm.full_name, tm.abbreviation))
    teams.update({"Los Angeles Clippers": "LAC", "LA Clippers": "LAC"})
    L = B.Logs(conn)
    chunks = []
    if os.environ.get("X2_DATES"):
        chunks = [(date.fromisoformat(x), date.fromisoformat(x)) for x in os.environ["X2_DATES"].split(",")]
    else:
        spans = [(date(2024, 10, 22), date(2025, 6, 30)), (date(2025, 10, 21), date(2026, 6, 30)),
                 (date(2026, 10, 20), date(2026, 12, 22))]
        if os.environ.get("X2_FROM"):
            spans = [(date.fromisoformat(os.environ["X2_FROM"]), date.fromisoformat(os.environ["X2_TO"]))]
        for a, b in spans:
            while a <= b:
                e = min(b, a + timedelta(days=6))
                chunks.append((a, e))
                a = e + timedelta(days=1)
    parts = []
    for a, b in chunks:
        x = build_chunk(conn, L, teams, a, b)
        if x is not None and len(x):
            parts.append(x)
            log(f"{a}..{b}: {len(x):,} rows")
        time.sleep(0.5)
    t = pd.concat(parts, ignore_index=True)
    for c in COLS:
        if c not in t:
            t[c] = np.nan
    for x in "mwc":
        t[f"cap_{x}"] = B.ts(t[f"cap_{x}"])
        t[f"sec_{x}"] = (t[f"cap_{x}"] - pd.Timestamp("2024-01-01", tz="UTC")).dt.total_seconds()
    log(f"total rows {len(t):,}")
    if os.environ.get("X2_WRITE") == "1":
        write(conn, t)
    conn.close()
    t["per"] = [period(x) for x in t.game_date]
    print("\n##COV per period x app: days, rows; per time m/w/c = share of rows with a line / median min before tip / share with sharp p / days")
    for (p, a), g in t.groupby(["per", "app"]):
        print(f"COV {p} {a} days={g.game_date.nunique()} rows={len(g)} " + " ".join(
            f"{x}:{g[f'line_{x}'].notna().mean():.2f}/{g[f'mtt_{x}'].median():.0f}min/pm"
            f"{(g[f'pm_{x}'].notna().sum() / max(g[f'line_{x}'].notna().sum(), 1)):.2f}/d{g[g[f'line_{x}'].notna()].game_date.nunique()}"
            for x in "mwc"))
    print("\n##MOVE share of legs whose app line changed")
    for (p, a), g in t.groupby(["per", "app"]):
        out = []
        for x, y in (("m", "w"), ("w", "c"), ("m", "c")):
            z = g[g[f"line_{x}"].notna() & g[f"line_{y}"].notna()]
            if len(z):
                out.append(f"{x}>{y} n={len(z)} moved={(z[f'line_{x}'] != z[f'line_{y}']).mean():.3f} "
                           f"absmean={(z[f'line_{y}'] - z[f'line_{x}']).abs().mean():.3f}")
        print(f"MOVE {p} {a} " + " ; ".join(out))
    t = add_consensus(t.drop(columns="per").reset_index(drop=True))
    d = long_form(t)
    log(f"long rows {len(d):,}")
    analyse(d)
    log("DONE")


if __name__ == "__main__":
    main()
