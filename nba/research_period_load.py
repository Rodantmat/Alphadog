#!/usr/bin/env python3
"""Load the per-quarter player game logs (nba/data/nba_player_game_log_q{1..4}_{season}.json, scraped from stats.nba.com
playergamelogs Period=1..4 by nba/scrape_nba_periods.py) into ONE new table nba_stats.player_period_log so period props
(points_q1, rebounds_q1, assists_q1, *_h1, quarters_with_*) can get real period signals instead of the parent-prop share.

New table only; nothing existing is touched. Idempotent: per (season) delete + reload. Env: PL_SEASONS (default all four slugs).
Columns: season slug, period 1..4, player_id (bare), team_id, game_id, game_date, min and the Base box-score counters.
"""
import json
import os
from pathlib import Path

import psycopg

SLUGS = [s for s in os.environ.get("PL_SEASONS", "2023_24,2024_25,2025_26,2026_27").split(",") if s]
DATA = Path("nba/data")
COLS = ["MIN", "PTS", "REB", "AST", "FG3M", "FG3A", "FGA", "FGM", "FTM", "FTA", "STL", "BLK", "TOV", "PF", "OREB", "DREB", "PLUS_MINUS"]

DDL = """
CREATE TABLE IF NOT EXISTS nba_stats.player_period_log (
  season text NOT NULL, period smallint NOT NULL, player_id text NOT NULL, team_id text, game_id text NOT NULL, game_date date NOT NULL,
  matchup text, min float8, pts float8, reb float8, ast float8, fg3m float8, fg3a float8, fga float8, fgm float8, ftm float8, fta float8,
  stl float8, blk float8, tov float8, pf float8, oreb float8, dreb float8, plus_minus float8,
  PRIMARY KEY (season, period, player_id, game_id));
CREATE INDEX IF NOT EXISTS player_period_log_date ON nba_stats.player_period_log (game_date);
"""


def num(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def main():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=False) as con:
        con.execute(DDL)
        con.commit()
        for slug in SLUGS:
            rows = []
            for p in (1, 2, 3, 4):
                f = DATA / f"nba_player_game_log_q{p}_{slug}.json"
                if not f.exists():
                    print(f"PLL|{slug}|q{p}|missing", flush=True)
                    continue
                recs = json.loads(f.read_text()).get("records") or []
                for r in recs:
                    pid = str(r.get("PLAYER_ID") or "").strip()
                    gid = str(r.get("GAME_ID") or "").strip()
                    gd = str(r.get("GAME_DATE") or "")[:10]
                    if not (pid and gid and gd):
                        continue
                    rows.append((slug, p, pid, str(r.get("TEAM_ID") or ""), gid, gd, r.get("MATCHUP"), *[num(r.get(c)) for c in COLS]))
                print(f"PLL|{slug}|q{p}|records={len(recs)}", flush=True)
            if not rows:
                continue
            with con.cursor() as cur:
                cur.execute("DELETE FROM nba_stats.player_period_log WHERE season = %s", (slug,))
                with cur.copy("COPY nba_stats.player_period_log (season, period, player_id, team_id, game_id, game_date, matchup, min, pts, reb, ast, fg3m, fg3a, fga, fgm, ftm, fta, stl, blk, tov, pf, oreb, dreb, plus_minus) FROM STDIN") as cp:
                    for r in rows:
                        cp.write_row(r)
            con.commit()
            print(f"PLL|{slug}|loaded rows={len(rows)}", flush=True)
        cur = con.execute("SELECT season, period, count(*), min(game_date), max(game_date) FROM nba_stats.player_period_log GROUP BY 1,2 ORDER BY 1,2")
        for r in cur.fetchall():
            print("PLL|check|" + "|".join(str(x) for x in r), flush=True)
    print("PLL|DONE", flush=True)


if __name__ == "__main__":
    main()
