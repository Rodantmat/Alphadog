#!/usr/bin/env python3
"""
COMBINATION RESEARCH, ROUND 2 (owner 2026-11-28 23:53 PT): PrizePicks with better ROI and more strategies, Sleeper closer to the live set (more strategies), Fliff and Betr with small
structures (2/3-pick Power, 3/4-pick Flex; Fliff may keep a few big slips). Reads nba_score.combo_cand{SFX} / combo_cand_slips{SFX} (research_combo_replay.py with CB_SFX), writes
nba_score.combo_result{SFX}. Same merge as round 1 (strategies in priority order; a slip is kept while the app is under its slot count and no player is in `cap` kept slips; PrizePicks
game cap 6), same grading, same shrink / drop / sub policies. Score on the selection window = ROI - a * longest losing-day streak - b * drawdown (a, b per option: the smaller they are,
the more the option chases ROI). Selection window = every slate before 2026-11-08, except option `allwin` (Fliff), which selects on ALL slates and so has no holdout left.
Seeded options (Sleeper) start from the deployed strategies in their live order and remove (trim) or remove / add (plus) one strategy at a time while the score improves.
Env: DATABASE_URL, FL_APP, CB_SFX, CB_PROFILE (pp | sleeper | fliff | betr).
"""
import json
import os
import time
from collections import defaultdict

import numpy as np
import psycopg

APP = os.environ["FL_APP"].lower()
SFX = os.environ.get("CB_SFX", "")
PROFILE = os.environ["CB_PROFILE"]
N8 = "2026-11-08"
T0 = time.time()
NMIN = 150 if APP == "prizepicks" else 25
GC = 6 if APP == "prizepicks" else 99
PROFILES = {
    "pp": [dict(name="roi1", a=.01, b=.001, maxs=10, slots=15), dict(name="roi2", a=.004, b=.0004, maxs=10, slots=15), dict(name="wide", a=.01, b=.001, maxs=12, slots=15, rkmax=2, skmax=3)],
    "sleeper": [dict(name="live_trim", a=.01, b=.001, seed="trim", slots=12), dict(name="live_plus", a=.01, b=.001, seed="plus", maxs=14, slots=14),
                dict(name="wide", a=.01, b=.001, maxs=12, slots=14, rkmax=2, skmax=3)],
    "fliff": [dict(name="small", a=.01, b=.001, nobig=True, maxs=8, slots=14), dict(name="small_roi", a=.004, b=.0004, nobig=True, maxs=8, slots=14),
              dict(name="small_big2", a=.01, b=.001, bigmax=2, maxs=8, slots=14), dict(name="allwin", a=.01, b=.001, bigmax=2, maxs=8, slots=14, sel="all")],
    "betr": [dict(name="small", a=.01, b=.001, nobig=True, maxs=8, slots=14), dict(name="small_roi", a=.004, b=.0004, nobig=True, maxs=8, slots=14),
             dict(name="small_div", a=.01, b=.001, nobig=True, maxs=8, slots=14, rkmax=1)],
}


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


conn = psycopg.connect(os.environ["DATABASE_URL"])
C = {}
for r in conn.execute(f"SELECT cid, rk, tier, side, gcap, pdif, st, k, start, nsl, altcap, parity, lord FROM nba_score.combo_cand{SFX} WHERE app = %s", (APP,)).fetchall():
    C[r[0]] = dict(rk=r[1], side=r[3], gcap=r[4], pdif=r[5], st=r[6], k=r[7], start=r[8], nsl=r[9], altcap=r[10], parity=r[11], lord=r[12])
bad = [c for c, v in C.items() if not v["parity"]]
POOL = [c for c, v in C.items() if v["parity"]]
log(f"{APP}/{PROFILE}: {len(C)} candidates, {len(bad)} failed the parity check (left out), {len(POOL)} used")
rows = conn.execute(f"SELECT cid, game_date::text, j, k, ps, pd, pu, nvoid, players, games FROM nba_score.combo_cand_slips{SFX} WHERE app = %s ORDER BY cid, game_date, j", (APP,)).fetchall()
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


def merge(order, pol="ps", cap=3, gc=99, slots=14, track=False):
    u = np.zeros(nD); n = np.zeros(nD, int); aff = np.zeros(nD, int); pi = POL[pol]; by = defaultdict(lambda: [0, 0.0])
    for di in range(nD):
        cnt = defaultdict(int); gcnt = defaultdict(int); full = False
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
                for p in pl:
                    cnt[p] += 1
                for z in gm:
                    gcnt[z] += 1
                u[di] += v; n[di] += 1; aff[di] += int(nv > 0)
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


def spec(c):
    v = C[c]
    return f"{v['rk']}|{v['side']}|gc{v['gcap']}|{v['st']}-{v['k']}|s{v['start']}|{v['nsl']}" + ("|pdif" if v["pdif"] else "") + ("|alt0" if v["altcap"] == 0 else "")


def window_rows(u, n):
    return {w: met(u, n, M[w]) for w in ("24", "25", "26a", "n8", "sel", "all")}


def line(tag, wr):
    def f(m):
        return "-" if m is None else f"{m['n']}/{m['u']:+.1f}/{100 * m['roi']:.0f}%"
    a = wr["all"]
    return (f"{tag}: 24-25 {f(wr['24'])} | 25-26 {f(wr['25'])} | 26-27a {f(wr['26a'])} | Nov8+ {f(wr['n8'])} | avg {a['avg'] if a else '-'} max {a['mx'] if a else '-'} | "
            f"streak all {a['lrun'] if a else '-'} dd all {a['dd'] if a else '-'}")


def run(o):
    mask = M[o.get("sel", "sel")]; a_, b_ = o["a"], o["b"]; maxs = o.get("maxs", 14); slots = o["slots"]
    pool = [c for c in POOL if not (o.get("nobig") and C[c]["k"] >= 5)]

    def score(order):
        u, n, _ = merge(order, gc=GC, slots=slots)
        m = met(u, n, mask)
        if m is None or m["n"] < NMIN or m["avg"] > 8.5:
            return None, m
        return m["roi"] - a_ * m["lrun"] - b_ * m["dd"], m

    def allowed(order, cid):
        if o.get("bigmax") is not None and C[cid]["k"] >= 5 and sum(1 for x in order if C[x]["k"] >= 5) >= o["bigmax"]:
            return False
        if o.get("rkmax") and sum(1 for x in order if C[x]["rk"] == C[cid]["rk"]) >= o["rkmax"]:
            return False
        if o.get("skmax") and sum(1 for x in order if (C[x]["st"], C[x]["k"]) == (C[cid]["st"], C[cid]["k"])) >= o["skmax"]:
            return False
        return True

    if o.get("seed"):
        order = [c for c in sorted((c for c in POOL if C[c]["lord"] is not None), key=lambda c: C[c]["lord"])]
        cs, cm = score(order)
        log(f"CBR|  seed = the {len(order)} deployed strategies, score {cs}, avg {cm['avg'] if cm else '-'}")
        while True:
            best = None
            for i in range(len(order)):
                if len(order) > 1:
                    t = order[:i] + order[i + 1:]; s, _ = score(t)
                    if s is not None and (cs is None or s > cs + 1e-6) and (best is None or s > best[0]):
                        best = (s, t)
            if o["seed"] == "plus" and len(order) < maxs:
                for cid in pool:
                    if cid in order or not allowed(order, cid):
                        continue
                    t = order + [cid]; s, _ = score(t)
                    if s is not None and (cs is None or s > cs + 1e-6) and (best is None or s > best[0]):
                        best = (s, t)
            if best is None:
                break
            cs, order = best
        return order
    order = []; cur = None
    while len(order) < maxs:
        best = None
        for cid in pool:
            if cid in order or not allowed(order, cid):
                continue
            s, m = score(order + [cid])
            if s is not None and (best is None or s > best[0]):
                best = (s, cid, m)
        if best is None:
            break
        if cur is not None and cur["avg"] >= 5 and best[0] <= cur["s"] + 1e-9:
            break
        order.append(best[1]); cur = dict(best[2], s=best[0])
    return order


result = {}
lu = np.zeros(nD); ln = np.zeros(nD, int)
for gd, c_, p_ in live:
    lu[DI[gd]] = float(p_ or 0); ln[DI[gd]] = int(c_)
result["live"] = dict(windows=window_rows(lu, ln))
log("CBR|" + line("LIVE set (frame_slips final)", result["live"]["windows"]))
seedc = [c for c in sorted((c for c in POOL if C[c]["lord"] is not None), key=lambda c: C[c]["lord"])]
if seedc:
    u, n, _ = merge(seedc, gc=GC, slots=12)
    result["live_replayed"] = dict(windows=window_rows(u, n), order=seedc)
    log("CBR|" + line(f"LIVE set re-merged here ({len(seedc)} strategies, 12 slots)", result["live_replayed"]["windows"]))
single = {}
for cid in POOL:
    u, n, _ = merge([cid], gc=GC, slots=15)
    single[cid] = window_rows(u, n)
for o in PROFILES[PROFILE]:
    order = run(o)
    name = o["name"]
    if not order:
        log(f"CBR|{name}: no combination found"); continue
    slots = o["slots"]
    ex = {}
    for lab, kw in (("none", dict(cap=99)), ("cap3", dict(cap=3)), ("cap2", dict(cap=2)), ("cap3+game", dict(cap=3, gc=GC if GC < 99 else 4)), ("cap3+game4", dict(cap=3, gc=4))):
        u, n, _ = merge(order, slots=slots, **kw)
        ex[lab] = window_rows(u, n)
    pol = {}
    for p in ("ps", "pd", "pu"):
        u, n, aff = merge(order, pol=p, cap=3, gc=GC, slots=slots)
        pol[p] = dict(windows=window_rows(u, n), affected=int(aff.sum()), affected_n8=int(aff[M["n8"]].sum()))
    u, n, aff, by = merge(order, cap=3, gc=GC, slots=slots, track=True)
    final = window_rows(u, n)
    strat = [dict(cid=c, spec=spec(c), lord=C[c]["lord"], kept_slips=by.get(c, [0, 0])[0], kept_units=round(by.get(c, [0, 0.0])[1], 2), alone=single[c]["all"]) for c in order]
    result[name] = dict(order=order, specs=[spec(c) for c in order], strategies=strat, final=final, exposure=ex, policy=pol, opt={k: v for k, v in o.items()})
    log("CBR|" + f"== option {name}: {len(order)} strategies, selection on {o.get('sel', 'pre-Nov-8')}")
    for i, c in enumerate(order, 1):
        log(f"CBR|   {i}. {spec(c)}   (deployed #{C[c]['lord']})" if C[c]["lord"] is not None else f"CBR|   {i}. {spec(c)}")
    log("CBR|" + line("  final", final))
    for lab, w in ex.items():
        if lab in ("none", "cap2", "cap3+game4"):
            log("CBR|" + line(f"  exposure {lab}", w))
    for p, w in pol.items():
        log("CBR|" + line(f"  policy {p} (affected {w['affected']}, Nov8+ {w['affected_n8']})", w["windows"]))
c = psycopg.connect(os.environ["DATABASE_URL"])
c.execute(f"CREATE TABLE IF NOT EXISTS nba_score.combo_result{SFX} (app text, opt text, ts timestamptz DEFAULT now(), payload text)")
c.execute(f"DELETE FROM nba_score.combo_result{SFX} WHERE app = %s", (APP,))
for k_, v in result.items():
    c.execute(f"INSERT INTO nba_score.combo_result{SFX} (app, opt, payload) VALUES (%s, %s, %s)", (APP, k_, json.dumps(v)))
c.commit(); c.close()
log(f"CB|DONE {APP}")
