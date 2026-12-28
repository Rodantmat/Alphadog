#!/usr/bin/env python3
"""X2 DAY10: builds and grades the final sets for single dates with the publisher's own code (dry, prints only, writes nothing).
Run: nba-research-run.yml script=research_x2_day10.py env="DATES=2026-12-22,2026-12-23"."""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["WRITE"] = "0"
import psycopg
import x2_publish_slips as P

conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '600s'")
conn.execute("SET max_parallel_workers_per_gather = 0")
F = P.fw(); days = F.Days()
for d in os.environ.get("DATES", "2026-12-22,2026-12-23").split(","):
    settled = P.settle_rows(conn, d)
    for live in (True, False):
        try:
            built, why, pools = P.build_daily(d, days, live)
        except Exception as e:
            traceback.print_exc(); print("R|FAILED", d, live, str(e)[:200], flush=True); continue
        print("R|BUILT", d, "live", live, {k: len(v) for k, v in built.items()}, "missing", why, flush=True)
        for key, slips in built.items():
            for i, s in enumerate(slips, 1):
                legs = [dict(l, st=settled.get((s["app"], l["name_key"], l["prop"], round(float(l["line"]), 2), l["side"]))) for l in s["legs"]]
                res = "UNSETTLED" if any(l["st"] is None for l in legs) else round(P.grade_slip(s["app"], s["structure"], legs), 4)
                print("R|SLIP", d, live, key, i, s["structure"], res, "".join(l["st"] or "?" for l in legs),
                      [(l["name_key"], l["prop"], l["line"], l["side"], l["mult"]) for l in legs], flush=True)
print("R|DONE")
