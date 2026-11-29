#!/usr/bin/env python3
"""
COMBINATION RESEARCH, STEP 2 (reads nba_score.combo_cand / combo_cand_slips written by research_combo_replay.py; writes nba_score.combo_result).
Builds combinations of the app's candidate strategies the way the live engine merges a day (strategies in priority order, a slip kept while the app is under its slot
count and none of its players is already in `cap` kept slips; optional game cap and near-duplicate rule) and searches them greedily on the SELECTION window
(every slate before 2026-11-08); the HOLDOUT (2026-11-08 on) is never used to choose anything.
Options (objective on the selection window): roi (max ROI), smooth (ROI - 0.02 per losing-day streak day - 0.002 per unit of drawdown), calm (units / drawdown),
div (smooth, with distinct rankers and at most 2 strategies of the same structure). Slips a day: average kept inside 5..8.5, hard slot cap `slots`.
Each option is then graded under exposure variants (player cap 99/3/2, game cap, near-duplicate rule) and fallback policies for a void/pulled leg:
shrink (slip plays smaller), drop (slip not played), sub (next unused ranked leg takes the place, blind to its result).
Env: DATABASE_URL, FL_APP, CB_SLOTS (default 14), CB_MAXS (max strategies, default 7).
"""
import json
import os
import time
from collections import defaultdict

import numpy as np
import psycopg

APP = os.environ["FL_APP"].lower()
N8 = "2026-11-08"
SLOTS = int(os.environ.get("CB_SLOTS", 14))
MAXS = int(os.environ.get("CB_MAXS", 7))
T0 = time.time()
NMIN = 150 if APP == "prizepicks" else 25
GC_APP = 6 if APP == "prizepicks" else 99


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


conn = psycopg.connect(os.environ["DATABASE_URL"])
C = {}
for r in conn.execute("SELECT cid, rk, tier, side, gcap, pdif, st, k, start, nsl, altcap, parity, u26, n26 FROM nba_score.combo_cand WHERE app = %s", (APP,)).fetchall():
    C[r[0]] = dict(rk=r[1], tier=r[2], side=r[3], gcap=r[4], pdif=r[5], st=r[6], k=r[7], start=r[8], nsl=r[9], altcap=r[10], parity=r[11])
bad = [c for c, v in C.items() if not v["parity"]]
POOL = [c for c, v in C.items() if v["parity"]]
log(f"{APP}: {len(C)} candidates, {len(bad)} failed the parity check with the sweep (left out), {len(POOL)} used")
rows = conn.execute("SELECT cid, game_date::text, j, k, ps, pd, pu, nvoid, players, games FROM nba_score.combo_cand_slips WHERE app = %s ORDER BY cid, game_date, j", (APP,)).fetchall()
live = conn.execute("SELECT game_date::text, count(*), sum(profit) FROM nba_score.frame_slips WHERE app = %s AND tag = 'final' AND merged AND profit IS NOT NULL GROUP BY 1", (APP,)).fetchall()
dates = sorted({r[1] for r in rows} | {r[0] for r in live})
DI = {d: i for i, d in enumerate(dates)}
nD = len(dates)
SL = defaultdict(lambda: defaultdict(list))
for cid, gd, j, k, ps, pd_, pu, nv, pl, gm in rows:
    SL[cid][DI[gd]].append((j, k, (ps, pd_, pu), nv, tuple(pl.split(".")), tuple(gm.split("."))))
dd_ = np.array(dates)
M = {"24": dd_ < "2025-07-01", "25": (dd_ >= "2025-07-01") & (dd_ < "2026-07-01"), "26": dd_ >= "2026-07-01", "26a": (dd_ >= "2026-07-01") & (dd_ < N8), "n8": dd_ >= N8,
     "sel": dd_ < N8, "all": np.ones(nD, bool)}
POL = {"ps": 0, "pd": 1, "pu": 2}
log(f"{len(rows):,} candidate slips on {nD} days")


def merge(order, pol="ps", cap=3, gc=99, slots=SLOTS, ovl=0, track=False):
    u = np.zeros(nD); n = np.zeros(nD, int); aff = np.zeros(nD, int); pi = POL[pol]; by = defaultdict(lambda: [0, 0.0])
    for di in range(nD):
        cnt = defaultdict(int); gcnt = defaultdict(int); kept = []; full = False
        for cid in order:
            for (j, k, vals, nv, pl, gm) in SL[cid].get(di, ()):
                if n[di] >= slots:
                    full = True; break
                v = vals[pi]
                if v is None:
                    continue
                if cap < 99 and any(cnt[p] >= cap for p in pl):
                    continue
                if gc < 99 and any(gcnt[z] + gm.count(z) > gc for z in set(gm)):
                    continue
                if ovl and any(len(set(pl) & kp) >= ovl for kp in kept):
                    continue
                for p in pl:
                    cnt[p] += 1
                for z in gm:
                    gcnt[z] += 1
                kept.append(set(pl)); u[di] += v; n[di] += 1; aff[di] += int(nv > 0)
                if track:
                    by[cid][0] += 1; by[cid][1] += v
            if full:
                break
    return (u, n, aff, dict(by)) if track else (u, n, aff)


def met(u, n, mask):
    idx = np.where(mask & (n > 0))[0]
    if len(idx) == 0:
        return None
    uu = u[idx]; nn = n[idx]
    cum = np.cumsum(uu); peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    lr = 0; run = 0
    for x in uu:
        run = run + 1 if x < -1e-9 else 0
        lr = max(lr, run)
    return dict(days=int(len(idx)), n=int(nn.sum()), u=round(float(uu.sum()), 2), roi=round(float(uu.sum() / nn.sum()), 4), dd=round(float((peak - cum).max()), 2), lrun=int(lr),
                avg=round(float(nn.mean()), 2), mx=int(nn.max()), lossd=round(float((uu < -1e-9).mean()), 3))


def score(m, obj):
    if m is None or m["n"] < NMIN:
        return -9.0
    if obj == "roi":
        return m["roi"]
    if obj == "calm":
        return m["u"] / max(m["dd"], 4.0)
    return m["roi"] - 0.02 * m["lrun"] - 0.002 * m["dd"]


def diverse_ok(order, cid):
    if any(C[o]["rk"] == C[cid]["rk"] for o in order):
        return False
    return sum(1 for o in order if (C[o]["st"], C[o]["k"]) == (C[cid]["st"], C[cid]["k"])) < 2


def greedy(obj, diversity=False):
    order = []; cur = None
    while len(order) < MAXS:
        best = None
        for cid in POOL:
            if cid in order or (diversity and not diverse_ok(order, cid)):
                continue
            u, n, _ = merge(order + [cid], gc=GC_APP)
            m = met(u, n, M["sel"])
            if m is None or m["avg"] > 8.5:
                continue
            s = score(m, obj)
            if best is None or s > best[0]:
                best = (s, cid, m)
        if best is None:
            break
        if cur is not None and cur["avg"] >= 5 and best[0] <= score(cur, obj) + 1e-9:
            break
        order.append(best[1]); cur = best[2]
    return order


def spec(c):
    v = C[c]
    return f"{v['rk']}|{v['side']}|gc{v['gcap']}|{v['st']}-{v['k']}|s{v['start']}|{v['nsl']}" + ("|pdif" if v["pdif"] else "")


def window_rows(u, n):
    return {w: met(u, n, M[w]) for w in ("24", "25", "26a", "n8", "sel", "all")}


def line(tag, wr):
    def f(m):
        return "-" if m is None else f"{m['n']}/{m['u']:+.1f}/{100 * m['roi']:.0f}%"
    a = wr["all"]
    return (f"{tag}: 24-25 {f(wr['24'])} | 25-26 {f(wr['25'])} | 26-27a {f(wr['26a'])} | Nov8+ {f(wr['n8'])} | avg {a['avg'] if a else '-'} max {a['mx'] if a else '-'} | "
            f"streak all {a['lrun'] if a else '-'} dd all {a['dd'] if a else '-'}")


result = {}
# the live set of today for reference
lu = np.zeros(nD); ln = np.zeros(nD, int)
for gd, c_, p_ in live:
    lu[DI[gd]] = float(p_ or 0); ln[DI[gd]] = int(c_)
result["live"] = dict(windows=window_rows(lu, ln))
log("CBR|" + line("LIVE set (elected 11-27, replayed)", result["live"]["windows"]))
# every single candidate alone, for the record
single = {}
for cid in POOL:
    u, n, _ = merge([cid], gc=GC_APP)
    single[cid] = window_rows(u, n)
for obj, div in (("roi", False), ("smooth", False), ("calm", False), ("smooth", True)):
    name = obj + ("_div" if div else "")
    order = greedy(obj, div)
    if not order:
        log(f"CBR|{name}: no combination found"); continue
    ex = {}
    for lab, kw in (("none", dict(cap=99)), ("cap3", dict(cap=3)), ("cap2", dict(cap=2)), ("cap3+game", dict(cap=3, gc=GC_APP if GC_APP < 99 else 4)), ("cap3+game4", dict(cap=3, gc=4)),
                    ("cap3+ovl3", dict(cap=3, ovl=3)), ("cap3+game+ovl3", dict(cap=3, gc=GC_APP if GC_APP < 99 else 4, ovl=3))):
        u, n, _ = merge(order, **kw)
        ex[lab] = window_rows(u, n)
    pol = {}
    for p in ("ps", "pd", "pu"):
        u, n, aff = merge(order, pol=p, cap=3, gc=GC_APP)
        pol[p] = dict(windows=window_rows(u, n), affected=int(aff.sum()), affected_n8=int(aff[M["n8"]].sum()))
    u, n, aff, by = merge(order, cap=3, gc=GC_APP, track=True)
    final = window_rows(u, n)
    strat = [dict(cid=c, spec=spec(c), kept_slips=by.get(c, [0, 0])[0], kept_units=round(by.get(c, [0, 0.0])[1], 2), alone=single[c]["all"]) for c in order]
    result[name] = dict(order=order, specs=[spec(c) for c in order], strategies=strat, final=final, exposure=ex, policy=pol)
    log("CBR|" + f"== option {name}: {len(order)} strategies: " + " + ".join(spec(c) for c in order))
    log("CBR|" + line("  final (cap3" + (f"+game{GC_APP}" if GC_APP < 99 else "") + ", shrink)", final))
    for lab, w in ex.items():
        log("CBR|" + line(f"  exposure {lab}", w))
    for p, w in pol.items():
        log("CBR|" + line(f"  policy {p} (affected slips {w['affected']}, Nov8+ {w['affected_n8']})", w["windows"]))
c = psycopg.connect(os.environ["DATABASE_URL"])
c.execute("CREATE TABLE IF NOT EXISTS nba_score.combo_result (app text, opt text, ts timestamptz DEFAULT now(), payload text)")
c.execute("DELETE FROM nba_score.combo_result WHERE app = %s", (APP,))
for k_, v in result.items():
    c.execute("INSERT INTO nba_score.combo_result (app, opt, payload) VALUES (%s, %s, %s)", (APP, k_, json.dumps(v)))
c.commit(); c.close()
log(f"CB|DONE {APP}")
