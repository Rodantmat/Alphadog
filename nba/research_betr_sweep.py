#!/usr/bin/env python3
"""
BETR (2026-11-28 owner: "Betr sure had the current season ... for the previous season derive from what we have from the other apps ... run all possible variations"): the sweep of research_frame_sweep.py on the
Underdog / PrizePicks frame (FL_APP) as the source of legs and orders (Betr production maps those lists onto Betr's board), restricted to Betr's seven single stats; from 2026-10-27 a leg exists only if
Betr's own board (window snapshots) carries the same player, stat, line and side; earlier slates (2024-25, 2025-26, 2026-27 before Betr) use the source app's legs as Betr's (derived). Priced with Betr's own tables
(pp_slip_rules betr_payout_v1: Perfect for power, Dynamic for flex, all-LESS table only when every pick is Under; a void drops the pick and pays the smaller table; < 2 live picks = refund).
Writes nba_score.frame_sweep with app = betr, tag = betr_<FL_APP>_<SW_TAG>.

EVERY STRATEGY ON THE SHARED FRAME (owner 2026-11-28: "I need all possible strategies to all apps, so I can decide again which ones I will use").
For one app, builds the frame of every past slate exactly as research_frame_replay.py does (same predictions, honest scores, final_live.build_frame), then plays a GRID of
strategies on it: ranker x tier x side x game cap x prop-diff x alt cap x structure (Flex / Power, picks) x skip-top x slips a day. Each strategy's slips are built by the
live engine's own slip builder (final_live.build_slips) and graded by research_frame_replay.grade_void (void legs shrink the slip, as the apps do).
CHECK: the deployed strategies of the app (final_set.json) are played through the same code; sweep vs frame_slips (standalone) must agree to the cent (SWC| lines).
Writes nba_score.frame_sweep (one row per strategy: periods, drawdown, losing-day run). Env: DATABASE_URL, FL_APP, SW_TAG (default grid), SW_SHARD "i/n" (rankers shard),
SW_FROM, SW_TO (default the replay's range), SW_RK (override: comma list of rankers).
"""
import itertools
import json
import os
import sys
import time
from collections import defaultdict

os.environ["LM_SRC"] = "frame"
import numpy as np
import pandas as pd
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import final_live as FL                                         # noqa: E402
import research_frame_replay as RP                              # noqa: E402  (grade_void)

APP = FL.APP
TAG = "betr_" + APP[:2] + "_" + (os.environ.get("SW_TAG") or "grid")
OUT_APP = "betr"
SINGLE = ("points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers")
BETR0 = "2026-10-27"
T0 = time.time()
N8 = "2026-11-08"
CORE = ["fhp", "score", "conf", "ph", "pb", "blend", "bline_d", "geo", "avg", "pb_ret", "tr_pl10", "tr_plall10"]
APPCOL = {"prizepicks": ["gbm", "ret_blend"], "underdog": ["gbm", "ret_blend"], "sleeper": ["gbm_s", "ret_gbms"], "fliff": ["gbm_s", "ret_gbms"]}
SIDES = ["both", "Under"]
TIERS = {"prizepicks": ["regular"], "underdog": ["regular"]}
GCAPS = {"prizepicks": [1, 2, 3], "underdog": [1, 2, 3]}
ALTCAP = {"prizepicks": [-1], "underdog": [-1]}
STRUCT = {a_: [("flex", k) for k in (2, 3, 4, 5, 6)] + [("power", k) for k in (2, 3, 4, 5, 6)] for a_ in ("prizepicks", "underdog")}
STARTS = [1, 2, 3]
NSLS = ["1", "2", "g15", "g30"]


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def rankers():
    if os.environ.get("SW_RK"):
        return os.environ["SW_RK"].split(",")
    cols = CORE + APPCOL[APP]
    r = cols + [a + "+" + b for a, b in itertools.combinations(cols, 2)]
    si = os.environ.get("SW_SHARD")
    if si:
        i, n = map(int, si.split("_")); r = [x for j, x in enumerate(r) if j % n == i]
    return r


def specs():
    """strategy specs: list-level keys (rk, tier, side, gcap, pdif) -> structure keys (st, k, start, nsl, altcap)"""
    lists = [(rk, t, s, g, p) for rk in rankers() for t in TIERS[APP] for s in SIDES for g in GCAPS[APP] for p in (0, 1)]
    structs = [(st, k, sa, ns, ac) for (st, k) in STRUCT[APP] for sa in STARTS for ns in NSLS for ac in ALTCAP[APP]]
    return lists, structs


def sort_key(d):
    o = d.sort_values(["player_id", "prop", "line"], kind="mergesort").index.values
    rk = np.empty(len(d), int); rk[o] = np.arange(len(d))
    return rk


def ranked(d, v, tie, mask, under, gid, prp, pid, alt, gcap, pdif):
    m = mask & np.isfinite(v)
    if not m.any():
        return [], None, 0
    idx = np.where(m)[0]
    o = np.lexsort((tie[idx], -v[idx])); idx = idx[o]
    _, first = np.unique(pid[idx], return_index=True); idx = idx[np.sort(first)]           # first (best) row of each player
    ngames = len(set(gid[idx])); lst = []; ug = defaultdict(int); upr = set()
    for i in idx:
        if ug[gid[i]] >= gcap or (pdif and prp[i] in upr):
            continue
        lst.append(i); ug[gid[i]] += 1; upr.add(prp[i])
        if len(lst) >= 40:
            break
    return lst, alt, ngames


BR = None


def betr_rules(conn):
    global BR
    if BR is None:
        r = conn.execute("SELECT rule_json FROM nba_config.pp_slip_rules WHERE rule_key = 'betr_payout_v1'").fetchone()[0]
        BR = r if isinstance(r, dict) else json.loads(r)
    return BR


def betr_grade(rows, st, k):
    """profit of one Betr slip (None = a leg without a result yet). Void legs drop out and the smaller table pays; fewer than 2 live picks = refund."""
    w = [r.get("w") for r in rows]
    if any(x is None for x in w):
        return None, 0
    live = [r for r in rows if r["w"] == r["w"]]
    nv = len(rows) - len(live)
    k2 = len(live)
    if k2 < 2:
        return 0.0, nv
    hits = int(sum(r["w"] for r in live))
    allless = all(bool(r["under"]) for r in live)
    t = BR
    if st == "power":
        tab = t["perfect_all_less"] if allless else t["perfect_regular"]
        pay = float(tab.get(str(k2), 0.0)) if hits == k2 else 0.0
    else:
        tab = t["dynamic_all_less"] if allless else t["dynamic_regular"]
        pay = float((tab.get(str(k2)) or {}).get(str(hits), 0.0))
    return pay - 1.0, nv


def betr_board(conn, gd):
    """set of (player_id, prop, line, is_under) on Betr's own board (window snapshots of the day, main lines)"""
    import betr_live_slip_engine as BE
    rows = conn.execute("""SELECT DISTINCT nm.player_id::text, b.market_key, b.line::float, lower(left(b.side, 1)) NOT IN ('o', 'm', 'h')
                           FROM nba_market.board_snapshots b JOIN nba_ref.player_name_map nm ON nm.norm_name = nba_ref.norm_name(b.player)
                           WHERE b.bookmaker IN ('betr', 'betr_us_dfs') AND b.game_date = %s AND b.market_key = ANY(%s)""", (gd, list(BE.RSD.MK))).fetchall()
    out = set()
    for pid, mk, ln, und in rows:
        if mk.endswith("_alternate") or mk not in BE.RSD.MK:
            continue
        out.add((pid, BE.RSD.MK[mk], float(ln), bool(und)))
    return out


def main():
    import research_leg_model_h as LM
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    LM.LIVE = None
    df, X = LM.load(conn); df = df.reset_index(drop=True); X = X.reset_index(drop=True)
    pp = pd.read_sql("""SELECT game_date::text gd, player_id, prop, side, line::float8 line, kind, p_blend::float8 p_blend, p_gbm::float8 p_gbm, p_gbm_s::float8 p_gbm_s
                        FROM nba_score.frame_legs_p WHERE app = %s""", conn, params=(APP,))
    k_ = ["gd", "player_id", "prop", "side", "line", "kind"]
    df["_row"] = np.arange(len(df))
    mg = df[k_ + ["_row"]].merge(pp.drop_duplicates(k_), on=k_, how="left").sort_values("_row")
    P = {"blend": mg["p_blend"].values, "gbm": mg["p_gbm"].values, "gbm_s": mg["p_gbm_s"].values}
    bsall = pd.read_sql("""SELECT game_date::text gd, player_id, player, prop, line::float8 line, lower(side) side, final_hp::float8 fhp, score::float8 score, confidence::float8 conf
                           FROM nba_score.board_scored_v2 WHERE app = %s""", conn, params=(APP,))
    bsd = {g: x.drop(columns=["gd"]) for g, x in bsall.groupby("gd")}
    slp = None
    betr_rules(conn)
    real_ = df["src"].astype(str).values == "real"
    D1 = os.environ.get("SW_TO") or ("2026-11-27" if APP == "prizepicks" else "2026-11-25"); D0 = os.environ.get("SW_FROM") or "2024-10-01"
    dates = [g for g in sorted(set(df["gd"].values[real_])) if D0 <= g <= D1 and np.isfinite(P["gbm"][df["gd"].values == g]).any()]
    lists, structs = specs()
    deployed = []
    lists_all = sorted(set(lists) | set(deployed))
    sid = {}; meta = []
    for l_ in lists_all:
        for s_ in structs:
            sid[l_ + s_] = len(meta); meta.append(l_ + s_)
    dep_ids = {}
    nS, nD = len(meta), len(dates)
    log(f"{APP}: {nD} slates, {len(lists_all)} lists x {len(structs)} structures = {nS:,} strategies ({len(deployed)} deployed in the check)")
    U = np.zeros((nS, nD), np.float32); N = np.zeros((nS, nD), np.int16); UG = np.zeros((nS, nD), np.int16); VD = np.zeros((nS, nD), np.int16)
    for di, gd in enumerate(dates):
        d = FL.build_frame(conn, df, X, P, gd=gd, bs=bsd.get(gd))
        d["w"] = np.where(d["hit_raw"].notna(), d["hit_raw"], np.nan)
        recs = d.to_dict("records")
        bmem = np.ones(len(d), bool)
        if gd >= BETR0:
            bset = betr_board(conn, gd)
            bmem = np.array([(p_, pr_, float(l_), bool(u_)) in bset for p_, pr_, l_, u_ in zip(d["player_id"], d["prop"], d["line"], d["under"])])
        single = d["prop"].isin(SINGLE).values
        if APP == "prizepicks":
            single = single & (d["line"].values % 1 != 0)
        tie = sort_key(d); under = d["under"].values; gid = d["gid"].values; prp = d["prop"].values; pid = d["player_id"].values; alt = d["alt"].values.astype(bool)
        cache = {}
        rkc = {}
        by_list = defaultdict(list)
        for (key, i) in sid.items():
            by_list[key[:5]].append((key, i))
        for l_, items in by_list.items():
            rk, t, s, g, p = l_
            if rk not in rkc:
                rkc[rk] = FL.ranker(d, rk)
            mask = FL.tier_mask(d, t) & bmem & single
            if s == "Under":
                mask = mask & under
            elif s == "Over":
                mask = mask & ~under
            lst, _, ngames = ranked(d, rkc[rk], tie, mask, under, gid, prp, pid, alt, g, p)
            if len(lst) == 0:
                continue
            for key, i in items:
                _, _, _, _, _, st, k, sa, ns, ac = key
                nsl = int(ns) if str(ns).isdigit() else max(1, round(ngames * int(str(ns)[1:]) / 100))
                for rows in FL.build_slips(lst, alt, k, nsl, sa, None if ac == -1 else ac):
                    ck = (st, k, tuple(rows))
                    if ck not in cache:
                        cache[ck] = betr_grade([recs[r] for r in rows], st, k)
                    prof, nv = cache[ck]
                    if prof is None:
                        UG[i, di] += 1; continue
                    U[i, di] += prof; N[i, di] += 1; VD[i, di] += int(nv > 0)
        if di % 10 == 9 or di == nD - 1:
            log(f"{gd}: day {di + 1}/{nD}, {len(cache):,} distinct slips graded today")
    conn.close()
    # ---- periods, drawdown, losing-day run
    dd = np.array(dates)
    per = np.where(dd < "2025-07-01", 0, np.where(dd < "2026-07-01", 1, 2))
    msk = {"24": per == 0, "25": per == 1, "26": per == 2, "26a": (per == 2) & (dd < N8), "n8": dd >= N8}
    rows = []
    cum = np.cumsum(U[:, msk["26"]], axis=1) if msk["26"].any() else np.zeros((nS, 1))
    ddv = (np.maximum.accumulate(np.concatenate([np.zeros((nS, 1)), cum], axis=1), axis=1)[:, 1:] - cum).max(axis=1)
    neg = (U[:, msk["26"]] < 0) & (N[:, msk["26"]] > 0)
    lrun = np.zeros(nS, int); run = np.zeros(nS, int)
    for j in range(neg.shape[1]):
        run = np.where(neg[:, j], run + 1, np.where(N[:, msk["26"]][:, j] > 0, 0, run)); lrun = np.maximum(lrun, run)
    for i, key in enumerate(meta):
        r = list(key) + [str(x) for x in ()]
        vals = []
        for lab in ("24", "25", "26", "26a", "n8"):
            m_ = msk[lab]
            vals += [int(N[i, m_].sum()), float(U[i, m_].sum())]
        vals += [int(UG[i].sum()), int(VD[i].sum()), float(ddv[i]), int(lrun[i]), int((N[i, msk["26"]] > 0).sum())]
        rows.append((OUT_APP, TAG, key[0], key[1], key[2], int(key[3]), int(key[4]), key[5], int(key[6]), int(key[7]), str(key[8]), int(key[9])) + tuple(vals))
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=False)
    c.execute("""CREATE TABLE IF NOT EXISTS nba_score.frame_sweep (app text, tag text, rk text, tier text, side text, gcap int, pdif int, st text, k int, start int, nsl text, altcap int,
                 n24 int, u24 float8, n25 int, u25 float8, n26 int, u26 float8, n26a int, u26a float8, nn8 int, un8 float8, ungraded int, nvoid int, dd26 float8, lrun26 int, days26 int)""")
    c.execute("DELETE FROM nba_score.frame_sweep WHERE app = %s AND tag = %s AND rk = ANY(%s)", (OUT_APP, TAG, sorted({m[0] for m in meta})))
    with c.cursor() as cur:
        with cur.copy("COPY nba_score.frame_sweep FROM STDIN") as cp:
            for r in rows:
                cp.write_row(r)
    c.execute("CREATE INDEX IF NOT EXISTS frame_sweep_i ON nba_score.frame_sweep (app, tag)")
    c.commit(); c.close()
    log(f"SW|DONE {APP} {len(rows):,} strategies written")


if __name__ == "__main__":
    main()
