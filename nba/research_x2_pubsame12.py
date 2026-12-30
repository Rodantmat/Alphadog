#!/usr/bin/env python3
"""X2 PUBSAME12: does the publisher build the same slips WITHOUT the paper tracker's stored slips of the day? READ-ONLY: prints, writes nothing.
Decides whether 'Publish X2 slips' may run before 'Forward tracker'. Env DATES."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import x2_publish_slips as P
c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET default_transaction_read_only = on"); c.execute("SET statement_timeout='300s'")
F = P.fw(); days = F.Days()
key = lambda legs, f: tuple(sorted((l[f[0]], l[f[1]], round(float(l["line"]), 2), str(l["side"])[0]) for l in legs))
for d in os.environ["DATES"].split(","):
    t = time.time(); cfg = P.live_switch(c)[1]; sets = P.wanted(cfg, None)[0]
    built, why, pools = P.build_daily(d, days, sets=sets); st = {k: v for k, v in P.stored_port(c, d).items() if k in sets}
    pub = {}
    for cand, legs in c.execute("SELECT cand, legs FROM nba_score.final_slips WHERE game_date=%s AND left(cand,3)='X2_' ORDER BY cand", (d,)): pub.setdefault(cand.rsplit("_", 1)[0], []).append(key(legs, ("nk", "x2prop")))
    for s in sets:
        b = [key(x["legs"], ("name_key", "prop")) for x in built.get(s, [])]; tr = [key(x["legs"], ("name_key", "prop")) for x in st.get(s, [])]; p = pub.get(P.SETS[s][1], [])
        print(f"PG|{d} {s} built {len(b)} tracker {len(tr) if s in st else '-'} published {len(p)} | built=published {sorted(b)==sorted(p)} same order {b==p} | built=tracker {sorted(b)==sorted(tr) if s in st else '-'} {why.get(s,'')}", flush=True)
        if sorted(b) != sorted(p): print("PG|   built", b, "\nPG|   publ", p, flush=True)
    print(f"PG|{d} seconds {time.time()-t:.0f}", flush=True)
