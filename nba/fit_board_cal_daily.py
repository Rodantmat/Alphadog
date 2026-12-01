#!/usr/bin/env python3
"""
DAILY BOARD-CENTRED TUNABLES FOR THE SLATE (ONE FRAME, 2026-11-30; NBA_ONE_FRAME_REBUILD_2026-11-30.md issue I5).
The one-formula store prices every past date with a final_hp_board_cal set fitted AS OF that date on every graded board leg before it
(final_hp_board_cal.py, BC_TRAIN_SRC=outcomes). Live used a set frozen at 2026-10-23. This step gives the live slate the same rule:
  1. board_std_line (the standard line of each training leg) is materialized for the dates it does not cover yet, up to the day before
     the slate, so the fit reads the table instead of rescanning every board snapshot;
  2. final_hp_board_cal.run_fit for the slate date with BC_TRAIN_SRC=outcomes - the exact function and training rule of the store.
Run in P2B before build_final_hp.py. Env: DATABASE_URL, BC_DATE (default today Pacific), BC_WRITE (default 1).
"""
import datetime as dt
import os
import sys
from zoneinfo import ZoneInfo

os.environ["BC_TRAIN_SRC"] = "outcomes"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg  # noqa: E402
import final_hp_board_cal as BC  # noqa: E402


def main():
    day = dt.date.fromisoformat(os.environ.get("BC_DATE") or str(dt.datetime.now(ZoneInfo("America/Los_Angeles")).date()))
    write = (os.environ.get("BC_WRITE") or "1") == "1"
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    conn.execute("SET statement_timeout = 0")
    if not conn.execute("SELECT 1 FROM nba_market.board_rung_keys WHERE game_date = %s LIMIT 1", (day,)).fetchone():
        print(f"no board keys for {day} - nothing to fit", flush=True)
        return
    lo = conn.execute("SELECT min(game_date) FROM nba_score.baseline_history").fetchone()[0]
    have = conn.execute("SELECT min(game_date), max(game_date) FROM nba_score.board_std_line").fetchone()
    start = (have[1] + dt.timedelta(days=1)) if have and have[1] else lo
    end = day - dt.timedelta(days=1)
    if start <= end:
        print(f"board_std_line: materializing {start} .. {end}: {BC.materialize_std_lines(conn, start, end):,} rows", flush=True)
    if have and have[0] and have[0] > lo:
        print(f"board_std_line starts {have[0]} after the store's first date {lo}: materializing {lo} .. {have[0] - dt.timedelta(days=1)}", flush=True)
        BC.materialize_std_lines(conn, lo, have[0] - dt.timedelta(days=1))
    BC.run_fit(conn, [day], write)
    row = conn.execute("SELECT as_of_date, n_train, built_at FROM nba_score.final_hp_board_cal WHERE as_of_date = %s", (day,)).fetchone()
    print(f"board-centred set for {day}: {row}", flush=True)


if __name__ == "__main__":
    main()
