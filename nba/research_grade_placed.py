#!/usr/bin/env python3
"""Grade the owner's PLACED slips with the one mechanic (placed_grade) and print per app / day results. GP_UPDATE=1 also rebuilds live_unit_app (the text's source)
via unit_per_app.update. Env: DATABASE_URL, GP_LAST (default 2026-11-27)."""
import os
import sys

import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import placed_grade as PG  # noqa: E402
import unit_per_app as UPA  # noqa: E402

LAST = os.environ.get("GP_LAST") or "2026-11-27"
with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
    if os.environ.get("GP_UPDATE") == "1":
        import datetime as dt
        UPA.update(c, dt.date.fromisoformat(LAST))
    else:
        PG.grade_pending(c, dt.date.fromisoformat(LAST) if False else __import__("datetime").date.fromisoformat(LAST))
    print("\n=== PLACED RESULTS (units = payout-1 per slip)")
    for r in c.execute("""SELECT slate_date, source_key, count(*), sum((status='graded' and payout>0)::int), sum(payout-1) FILTER (WHERE status='graded'),
                          sum((status<>'graded')::int) FROM nba_score.ui_saved_slips WHERE slate_date >= '2026-11-24' AND slate_date <= %s
                          GROUP BY 1,2 ORDER BY 1,2""", (LAST,)).fetchall():
        print(f"RES|{r[0]}|{r[1]}|slips {r[2]}|cashed {r[3]}|units {r[4]}|not_graded {r[5]}")
    if os.environ.get("GP_UPDATE") == "1":
        for r in c.execute("SELECT game_date, app, profit, unit_usd FROM nba_score.live_unit_app WHERE game_date >= '2026-11-24' ORDER BY game_date, app").fetchall():
            print(f"LUA|{r[0]}|{r[1]}|{r[2]:+.2f}|unit {r[3]}")
