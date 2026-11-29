#!/usr/bin/env python3
"""
COMBINATION RESEARCH, STEP 1 (owner 2026-11-28 22:37 PT: "find the best combinations, very low losing streak and very high ROI ... leg exposure control, correlation
treatment, drop / shrink / sub for legs pulled or drifted").
Takes the strongest strategies of one app from nba_score.frame_sweep (the shared frame, tag grid), replays each one on every past slate with the SAME code as the sweep
(final_live.build_frame, the sweep's ranked(), final_live.build_slips, research_frame_replay.grade_void), and stores every slip with its legs so combinations can be
built, capped and graded without recomputing:
  nba_score.combo_cand        one row per candidate (spec, sweep numbers, parity with the sweep)
  nba_score.combo_cand_slips{SFX}  one row per slip: profit if a void leg SHRINKS the slip (ps), if the slip is DROPPED (pd, NULL), if the void leg is SUBBED by the next
                              unused ranked leg (pu); players and games of the slip
PARITY CHECK: each candidate's replayed slips / units per period must equal its frame_sweep row to the cent (CCK| lines); a candidate that differs is flagged bad.
Env: DATABASE_URL, FL_APP, CB_POOL_ROI (default 60), CB_POOL_CALM (default 30), SW_TO (default 2026-11-25).
"""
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
import research_frame_replay as RP                              # noqa: E402
import research_betr_sweep as SW                                # noqa: E402  (Betr board, Betr grading, same ranked())

SRC = FL.APP                                                    # the source app whose legs and orders Betr maps
APP = "betr"
OFF = 0 if SRC == "prizepicks" else 1000
TAG = "betr_" + SRC[:2] + "_grid"
N8 = "2026-11-08"
T0 = time.time()
SFX = os.environ.get("CB_SFX", "")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def pick_candidates(conn):
    cols = ["rk", "tier", "side", "gcap", "pdif", "st", "k", "start", "nsl", "altcap", "n24", "u24", "n25", "u25", "n26", "u26", "n26a", "u26a", "nn8", "un8", "dd26", "lrun26"]
    rows = conn.execute("SELECT " + ",".join(cols) + " FROM nba_score.frame_sweep WHERE app = 'betr' AND tag = %s", (TAG,)).fetchall()
    f0 = pd.DataFrame(rows, columns=cols)
    f0["key"] = list(zip(f0.rk, f0.tier, f0.side, f0.gcap.astype(int), f0.pdif.astype(int), f0.st, f0.k.astype(int), f0.start.astype(int), f0.nsl.astype(str), f0.altcap.astype(int)))
    lk = {(s["rk"], s["tier"], s["side"], int(s["gcap"]), int(s["pdif"]), s["st"], int(s["k"]), int(s["start"]), str(s["nsl"]), int(s["altcap"])): int(s["ord"]) for s in FL.SET}
    f0["lord"] = np.nan                                            # Betr has no deployed list of its own here
    f = f0
    if os.environ.get("CB_STRUCTS"):
        allowed = set(os.environ["CB_STRUCTS"].split(","))
        f = f[(f.st + "-" + f.k.astype(str)).isin(allowed)]
    ok = (f.n26a >= int(os.environ.get('CB_N26A', 25))) & (f.u26a > 0) & (f.nn8 >= int(os.environ.get('CB_NN8', 12))) & (f.un8 > 0) & ((f.n24 < 50) | (f.u24 > 0)) & ((f.n25 < 50) | (f.u25 > 0))   # derived seasons count where they have 50+ slips
    f = f[ok].copy()
    f["sig"] = list(zip(f.n24, f.u24.round(3), f.n25, f.u25.round(3), f.n26a, f.u26a.round(3), f.nn8, f.un8.round(3)))
    f = f.drop_duplicates("sig")
    nn = (f.n24 + f.n25 + f.n26).clip(lower=1)
    f["roi_all"] = (f.u24 + f.u25 + f.u26) / nn
    f["calm"] = f.u26 / (f.dd26 + 2.0) - 0.05 * f.lrun26
    if os.environ.get("CB_PER_STRUCT"):                          # top candidates inside every (structure, picks) class, so small and big slips are all in the pool
        a = f.sort_values("roi_all", ascending=False).groupby(["st", "k"]).head(int(os.environ["CB_PER_STRUCT"]))
    else:
        a = f.sort_values("roi_all", ascending=False).head(int(os.environ.get("CB_POOL_ROI", 60)))
    b = f.sort_values("calm", ascending=False).head(int(os.environ.get("CB_POOL_CALM", 30)))
    f = pd.concat([a, b])
    if os.environ.get("CB_INCLUDE_LIVE"):                        # the deployed strategies are always candidates (even when they fail the rule), keeping their live order
        f = pd.concat([f, f0[f0.lord.notna()]])
    f = f.sort_values("lord", na_position="last").drop_duplicates("key").reset_index(drop=True)
    log(f"{TAG}: {len(rows):,} sweep rows -> {int(ok.sum()):,} pass the reliability rule -> pool of {len(f)} candidates ({int(f.lord.notna().sum())} deployed)")
    return f


def main():
    import research_leg_model_h as LM
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    cand = pick_candidates(conn)
    LM.LIVE = None
    df, X = LM.load(conn); df = df.reset_index(drop=True); X = X.reset_index(drop=True)
    pp = pd.read_sql("""SELECT game_date::text gd, player_id, prop, side, line::float8 line, kind, p_blend::float8 p_blend, p_gbm::float8 p_gbm, p_gbm_s::float8 p_gbm_s
                        FROM nba_score.frame_legs_p WHERE app = %s""", conn, params=(SRC,))
    k_ = ["gd", "player_id", "prop", "side", "line", "kind"]
    df["_row"] = np.arange(len(df))
    mg = df[k_ + ["_row"]].merge(pp.drop_duplicates(k_), on=k_, how="left").sort_values("_row")
    P = {"blend": mg["p_blend"].values, "gbm": mg["p_gbm"].values, "gbm_s": mg["p_gbm_s"].values}
    bsall = pd.read_sql("""SELECT game_date::text gd, player_id, player, prop, line::float8 line, lower(side) side, final_hp::float8 fhp, score::float8 score, confidence::float8 conf
                           FROM nba_score.board_scored_v2 WHERE app = %s""", conn, params=(SRC,))
    bsd = {g: x.drop(columns=["gd"]) for g, x in bsall.groupby("gd")}
    slp = None
    SW.betr_rules(conn)
    real_ = df["src"].astype(str).values == "real"
    D1 = os.environ.get("SW_TO") or ("2026-11-27" if SRC == "prizepicks" else "2026-11-25"); D0 = os.environ.get("SW_FROM") or "2024-10-01"
    dates = [g for g in sorted(set(df["gd"].values[real_])) if D0 <= g <= D1 and np.isfinite(P["gbm"][df["gd"].values == g]).any()]
    specs = [(r.rk, r.tier, r.side, int(r.gcap), int(r.pdif), r.st, int(r.k), int(r.start), str(r.nsl), int(r.altcap)) for r in cand.itertuples()]
    by_list = defaultdict(list)
    for cid, s in enumerate(specs):
        by_list[s[:5]].append((cid, s))
    log(f"{TAG}: {len(dates)} slates, {len(specs)} candidates in {len(by_list)} lists")
    out = []                                                   # combo_cand_slips rows
    for di, gd in enumerate(dates):
        d = FL.build_frame(conn, df, X, P, gd=gd, bs=bsd.get(gd))
        d["w"] = np.where(d["hit_raw"].notna(), d["hit_raw"], np.nan)
        recs = d.to_dict("records")
        bmem = np.ones(len(d), bool)
        if gd >= SW.BETR0:
            bset = SW.betr_board(conn, gd)
            bmem = np.array([(p_, pr_, float(l_), bool(u_)) in bset for p_, pr_, l_, u_ in zip(d["player_id"], d["prop"], d["line"], d["under"])])
        single = d["prop"].isin(SW.SINGLE).values
        if SRC == "prizepicks":
            single = single & (d["line"].values % 1 != 0)
        tie = SW.sort_key(d); under = d["under"].values; gid = d["gid"].values; prp = d["prop"].values; pid = d["player_id"].values; alt = d["alt"].values.astype(bool)
        rkc = {}; cache = {}
        for l_, items in by_list.items():
            rk, t, s, g, p = l_
            if rk not in rkc:
                rkc[rk] = FL.ranker(d, rk)
            mask = FL.tier_mask(d, t) & bmem & single
            if s == "Under":
                mask = mask & under
            elif s == "Over":
                mask = mask & ~under
            lst, _, ngames = SW.ranked(d, rkc[rk], tie, mask, under, gid, prp, pid, alt, g, p)
            if len(lst) == 0:
                continue
            for cid, sp in items:
                _, _, _, _, _, st, k, sa, ns, ac = sp
                nsl = int(ns) if str(ns).isdigit() else max(1, round(ngames * int(str(ns)[1:]) / 100))
                slips = FL.build_slips(lst, alt, k, nsl, sa, None if ac == -1 else ac)
                used = {r for s_ in slips for r in s_}
                bank = [r for r in lst[sa - 1:] if r not in used]
                for j, rows in enumerate(slips):
                    ck = (st, k, tuple(rows))
                    if ck not in cache:
                        cache[ck] = SW.betr_grade([recs[r] for r in rows], st, k)
                    ps, nv = cache[ck]
                    if ps is None:
                        continue
                    pdrop = ps if nv == 0 else None
                    psub = ps
                    if nv > 0:                                   # sub: each void leg is replaced by the next unused ranked leg (blind to its result), then graded again
                        have = {pid[r] for r in rows}; new = []; bi = 0
                        for r in rows:
                            if recs[r]["w"] == recs[r]["w"]:
                                new.append(r); continue
                            while bi < len(bank) and pid[bank[bi]] in have:
                                bi += 1
                            if bi < len(bank):
                                new.append(bank[bi]); have.add(pid[bank[bi]]); bi += 1
                        if len(new) == len(rows):
                            sk = (st, k, tuple(new))
                            if sk not in cache:
                                cache[sk] = SW.betr_grade([recs[r] for r in new], st, k)
                            q = cache[sk][0]
                            psub = q if q is not None else ps
                    out.append((APP, OFF + cid, gd, j, st, k, ps, pdrop, psub, nv, ".".join(str(pid[r]) for r in rows), ".".join(str(gid[r]) for r in rows)))
        if di % 20 == 19 or di == len(dates) - 1:
            log(f"{gd}: day {di + 1}/{len(dates)}, {len(out):,} slips stored")
    conn.close()
    # ---- parity with the sweep
    S = pd.DataFrame(out, columns=["app", "cid", "gd", "j", "st", "k", "ps", "pd", "pu", "nv", "pl", "gm"])
    S["per"] = np.where(S.gd < "2025-07-01", "24", np.where(S.gd < "2026-07-01", "25", "26"))
    ok = []
    for cid, r in enumerate(cand.itertuples()):
        x = S[S.cid == OFF + cid]
        chk = [(int((x.per == "24").sum()), float(x.ps[x.per == "24"].sum()), r.n24, r.u24), (int((x.per == "25").sum()), float(x.ps[x.per == "25"].sum()), r.n25, r.u25),
               (int((x.per == "26").sum()), float(x.ps[x.per == "26"].sum()), r.n26, r.u26),
               (int(((x.per == "26") & (x.gd < N8)).sum()), float(x.ps[(x.per == "26") & (x.gd < N8)].sum()), r.n26a, r.u26a),
               (int((x.gd >= N8).sum()), float(x.ps[x.gd >= N8].sum()), r.nn8, r.un8)]
        good = all(a == int(b) and abs(c - e) < 1e-3 for a, c, b, e in chk)
        ok.append(good)
    log(f"CCK|{APP}: {sum(ok)} of {len(ok)} candidates identical to their frame_sweep row to the cent")
    c = psycopg.connect(os.environ["DATABASE_URL"])
    c.execute(f"""CREATE TABLE IF NOT EXISTS nba_score.combo_cand{SFX} (app text, cid int, rk text, tier text, side text, gcap int, pdif int, st text, k int, start int, nsl text, altcap int,
                 n24 int, u24 float8, n25 int, u25 float8, n26 int, u26 float8, n26a int, u26a float8, nn8 int, un8 float8, dd26 float8, lrun26 int, parity bool{', lord int' if SFX else ''})""")
    c.execute(f"""CREATE TABLE IF NOT EXISTS nba_score.combo_cand_slips{SFX} (app text, cid int, game_date date, j int, st text, k int, ps float8, pd float8, pu float8, nvoid int, players text, games text)""")
    c.execute(f"DELETE FROM nba_score.combo_cand{SFX} WHERE app = %s AND cid >= %s AND cid < %s", (APP, OFF, OFF + 1000)); c.execute(f"DELETE FROM nba_score.combo_cand_slips{SFX} WHERE app = %s AND cid >= %s AND cid < %s", (APP, OFF, OFF + 1000))
    with c.cursor() as cur:
        with cur.copy(f"COPY nba_score.combo_cand{SFX} FROM STDIN") as cp:
            for cid, r in enumerate(cand.itertuples()):
                cp.write_row((APP, OFF + cid, r.rk, r.tier, r.side, int(r.gcap), int(r.pdif), r.st, int(r.k), int(r.start), str(r.nsl), int(r.altcap), int(r.n24), float(r.u24), int(r.n25), float(r.u25),
                              int(r.n26), float(r.u26), int(r.n26a), float(r.u26a), int(r.nn8), float(r.un8), float(r.dd26), int(r.lrun26), bool(ok[cid])) + ((None if r.lord is None or r.lord != r.lord else int(r.lord),) if SFX else ()))
        with cur.copy(f"COPY nba_score.combo_cand_slips{SFX} FROM STDIN") as cp:
            for r in out:
                cp.write_row(r)
    c.execute(f"CREATE INDEX IF NOT EXISTS combo_cand_slips_i{SFX} ON nba_score.combo_cand_slips{SFX} (app, cid, game_date)")
    c.commit(); c.close()
    log(f"CB|DONE {APP} {len(cand)} candidates, {len(out):,} slips")


if __name__ == "__main__":
    main()
