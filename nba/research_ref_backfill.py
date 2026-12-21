#!/usr/bin/env python3
"""RESEARCH: backfill game officials 2024-10-22..2026-10-05 from official.nba.com get-game-officials into nba_research.ref_history.
Writes ONLY to the new research table nba_research.ref_history (idempotent upsert on game_id). No pipeline table touched.
Prints RB| progress lines."""
import os, json, time, datetime as dt, urllib.request, psycopg
S, E = dt.date(2024, 10, 22), dt.date(2026, 10, 5)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.autocommit = True
conn.execute("""create table if not exists nba_research.ref_history(
  game_id text primary key, game_date date, home_abbr text, away_abbr text,
  o1 text, o2 text, o3 text, o4 text, fetched_at timestamptz default now())""")
have = {r[0] for r in conn.execute("select distinct game_date from nba_research.ref_history")}
d, n_days, n_games, errs = S, 0, 0, 0
while d <= E:
    if d in have:
        d += dt.timedelta(days=1); continue
    u = "https://official.nba.com/wp-json/api/v1/get-game-officials?date=" + d.isoformat()
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        j = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
        rows = (((j.get("nba") or {}).get("Table") or {}).get("rows")) or []
        for r in rows:
            conn.execute("""insert into nba_research.ref_history(game_id,game_date,home_abbr,away_abbr,o1,o2,o3,o4)
              values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict (game_id) do nothing""",
              (r.get("game_id"), d, r.get("home_team_abbr"), r.get("away_team_abbr"),
               r.get("official1"), r.get("official2"), r.get("official3"), r.get("official4")))
            n_games += 1
        n_days += 1
    except Exception as e:
        errs += 1
        print("RB|ERR|%s|%s" % (d, e), flush=True)
    if n_days % 30 == 0:
        print("RB|progress|%s|days=%d|games=%d|errs=%d" % (d, n_days, n_games, errs), flush=True)
    time.sleep(0.25)
    d += dt.timedelta(days=1)
print("RB|done|days=%d|games=%d|errs=%d" % (n_days, n_games, errs), flush=True)
