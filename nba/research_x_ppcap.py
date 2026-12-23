#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production): PP core P6L5G12 with and without the owner's player cap of 2 PrizePicks slips, built by the engine
and nba/final_books.py's own functions. ROI by period, stake-weighted (as yardstick fc1) and flat (one stake per slip, as placed). No writes."""
import os, sys, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.update(REF="1", DATES="2026-12-21")
import final_books as F

Z = F.Z; Z.setup(); Z.prepare_base()
nonpo = Z.CTX["nonpo"]; G = list(F.R6.GDAYS); cfg = F.pp_cfg()
res = F.R8.par8([Z.mk8(k, *cfg[k][:3]) for k in cfg])
base = F.pp_slips({c["name"]: r for c, r in res}, cfg, 6)
cap = F.pp_slips(F.pp_recs(cfg, list(cfg)), cfg, F.PP_PLAYER_CAP)
D = dt.date
PER = [("all", lambda d: True), ("25/26", lambda d: d < D(2026, 7, 1)), ("26/27 before 11-09", lambda d: D(2026, 7, 1) <= d < D(2026, 11, 9)),
       ("26/27 from 11-09", lambda d: d >= D(2026, 11, 9)), ("hold-out 12-10..21", lambda d: D(2026, 12, 10) <= d <= D(2026, 12, 21))]
for nm, L in (("cap6 (before)", base), ("cap2 (now)", cap)):
    L = [x for x in L if nonpo[x["di"]]]
    worst = 0; byd = collections.defaultdict(collections.Counter)
    for x in L: byd[x["di"]].update(l[0] for l in x["legs"])
    worst = max(max(c.values()) for c in byd.values())
    print(f"PPCAP|{nm}|max slips per player in a day {worst}", flush=True)
    for pn, f in PER:
        S = [x for x in L if f(G[x["di"]])]
        if not S: print(f"PPCAP|{nm}|{pn}|no slips"); continue
        days = collections.defaultdict(float); wp = ws = 0.0
        for x in S:
            w = F.PPW[x["set"]]; wp += w * x["pr"]; ws += w; days[x["di"]] += x["pr"]
        run = peak = dd = 0.0
        for di in sorted(days):
            run += days[di]; peak = max(peak, run); dd = max(dd, peak - run)
        print(f"PPCAP|{nm}|{pn}|slips {len(S)} days {len(days)} per_day {len(S)/len(days):.2f} | ROI weighted {100*wp/ws:+.1f} flat {100*sum(x['pr'] for x in S)/len(S):+.1f} | flat units {sum(x['pr'] for x in S):+.1f} losing days {sum(1 for v in days.values() if v < 0)} maxDD {dd:.1f}", flush=True)
