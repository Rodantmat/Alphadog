#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI round 9 helper: dumps the adopted UDBR / UDHR slips (structure round-10 engine, monthly qualification, chain mode) to
nba_research.x_roi_r9_slips (run 'r9dump') so that research_roi_r9.py MODE=D3C can compose Under-only sets with them under exposure caps."""
import os, json, time
os.environ.setdefault("DEND", "2026-12-21")
os.environ.setdefault("RUN10", "r9dump")
import numpy as np, psycopg
import research_structure_r10 as X
R8, R7, R6 = X.R8, X.R7, X.R6


def main():
    t0 = time.time(); rawu, _ = X.setup_core(ud_only=True)
    X.build_pair("ud_none", rawu, "none"); X.build_pair("ud_rank", rawu, "rank"); R7.set_days(); X.make_masks(); G = R6.GDAYS
    C = X.frozen_sets(""); names = [k for k in ("UDBR", "UDHR") if k in C]
    res = R8.par8([X.mk8(k, C[k][0], C[k][1], C[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = X.collect_slips(byn, {k: C[k] for k in names if k in byn}, G)
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("create table if not exists nba_research.x_roi_r9_slips(run text, setname text, d date, pr double precision, legs text, games text)")
    c.execute("delete from nba_research.x_roi_r9_slips where run='r9dump'")
    rows = [("r9dump", s["set"], s["d"], float(s["pr"]), json.dumps([list(l) for l in s["legs"]]), json.dumps(s["game"])) for s in slips]
    with c.cursor() as cur: cur.executemany("insert into nba_research.x_roi_r9_slips values (%s,%s,%s,%s,%s,%s)", rows)
    for nm in names:
        sub = [s for s in slips if s["set"] == nm]; X.tee(f"R9DUMP {nm}: {len(sub)} slips, ROI {100*sum(s['pr'] for s in sub)/max(len(sub),1):+.1f}% over {len(set(s['d'] for s in sub))} days, {min(s['d'] for s in sub)}..{max(s['d'] for s in sub)}")
    X.tee(f"R9DUMP done in {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
