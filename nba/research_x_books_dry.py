#!/usr/bin/env python3
"""RESEARCH (READ-ONLY): DRY run of the final books writer (nba/final_books.py WRITE=1 DRY=1 FORCE=1) for each date. Env: DATES."""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
for d in os.environ.get("DATES", "2026-12-21").split(","):
    e = dict(os.environ, WRITE="1", DRY="1", FORCE="1", D=d, MODE="snapshot"); e.pop("DATE", None)
    r = subprocess.run([sys.executable, "-u", os.path.join(HERE, "final_books.py")], env=e, capture_output=True, text=True, timeout=1200)
    for ln in r.stdout.splitlines():
        if ln.startswith(("BOOKW|", "BOOKINFO", "BOOKN")): print("DRYB|" + ln, flush=True)
    print(f"DRYB|{d}|rc {r.returncode}" + ("" if r.returncode == 0 else "|" + r.stderr[-2500:]), flush=True)
    if r.returncode: sys.exit(1)
