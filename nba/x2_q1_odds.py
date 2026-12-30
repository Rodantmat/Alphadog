#!/usr/bin/env python3
"""X2 FIRST-QUARTER SPORTSBOOK PRICES, points / rebounds / assists (owner's yes 2026-12-30 08:52 Bogota). RECORDER ONLY: nothing live reads it.
Writes ONLY nba_research.x2_q1_odds and x2_q1_odds_runs. Cost: 1 credit per game and market that comes back.
HARD CAP of 24 credits per slate date over all runs (8 games x 3 markets; games in tip order).
Runs beside P3, so the prices are from the time our picks are made. A game already stored for the date is not bought again.
Env: DATABASE_URL, ODDS2_API_KEY, QO_DATE (Pacific date, default today), QO_CAP (max 24), QO_GAMES=n (first n games only), QO_DRY=1 (plan only, no paid call)."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x2_close_odds import BASE, PT, FLOOR, get, rows_of, used, when

MARKETS, CAP, T = ["player_points_q1", "player_rebounds_q1", "player_assists_q1"], 24, "nba_research.x2_q1_odds"


def plan(events, day, now, done, budget, games=None):
    """event ids to buy, in tip order; whole games only, never more than budget"""
    up = sorted((e for e in events if when(e).astimezone(PT).date() == day and when(e) > now and e["id"] not in done), key=lambda e: (when(e), e["id"]))
    return [e["id"] for e in up[:games]][:max(0, budget) // len(MARKETS)]


def main():
    import psycopg
    key = (os.environ.get("ODDS2_API_KEY") or "").strip()
    if not key: print("::error::ODDS2_API_KEY missing", flush=True); sys.exit(1)
    now = dt.datetime.now(dt.timezone.utc); day = dt.date.fromisoformat(os.environ.get("QO_DATE") or now.astimezone(PT).date().isoformat())
    cap = max(0, min(CAP, int(os.environ.get("QO_CAP") or CAP))); games = int(os.environ["QO_GAMES"]) if os.environ.get("QO_GAMES") else None
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute(f"""CREATE TABLE IF NOT EXISTS {T} (game_date date, event_id text, snapshot_ts timestamptz, bookmaker text, market_key text, player text,
              side text, line numeric, price numeric, home_team text, away_team text, commence_time timestamptz)""")
    c.execute(f"CREATE TABLE IF NOT EXISTS {T}_runs (game_date date, at timestamptz DEFAULT now(), event_id text, markets text, credits int, remaining int, n_rows int, note text)")
    events, h, err = get(f"{BASE}/events?apiKey={key}")          # free call
    if err: print(f"::error::events list failed: {err}", flush=True); sys.exit(1)
    try: left = int(h.get("x-requests-remaining"))
    except Exception: left = None
    spent = c.execute(f"SELECT coalesce(sum(credits),0) FROM {T}_runs WHERE game_date=%s", (day,)).fetchone()[0]
    done = {r[0] for r in c.execute(f"SELECT DISTINCT event_id FROM {T}_runs WHERE game_date=%s AND n_rows>0 AND at>now()-interval '2 hours'", (day,)).fetchall()}
    todo = plan(events, day, now, done, cap - spent, games)
    print(f"QO|{day} plan {len(todo)} games, at most {len(todo)*len(MARKETS)} credits | already stored {len(done)} games | used today {spent} of {cap} | remaining {left}", flush=True)
    if os.environ.get("QO_DRY") == "1": return
    if left is None or left < FLOOR: print("::warning::credits unknown or below the floor: nothing pulled", flush=True); return
    ok = 0
    for ev in todo:
        if spent + len(MARKETS) > cap: print("QO|cap reached", flush=True); break
        data, h, err = get(f"{BASE}/events/{ev}/odds?regions=us&markets={','.join(MARKETS)}&oddsFormat=american&apiKey={key}")
        cost = used(h, len(MARKETS)); spent += cost; R = [] if err or not data else rows_of(day, data, dt.datetime.now(dt.timezone.utc))
        try: left = int(h.get("x-requests-remaining"))
        except Exception: pass
        c.execute(f"INSERT INTO {T}_runs (game_date,event_id,markets,credits,remaining,n_rows,note) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (day, ev, ",".join(MARKETS), cost, left, len(R), err or "ok")); ok += not err
        if R:
            with c.cursor() as cur: cur.executemany(f"INSERT INTO {T} VALUES ({','.join(['%s'] * 12)})", R)
        by = {}
        for r in R: by.setdefault((r[4], r[3]), set()).add(r[5])
        print(f"QO|{ev} | {len(R)} prices | {cost} credits | {err or 'ok'} | " + "; ".join(f"{m[7:]} {b} {len(p)} players" for (m, b), p in sorted(by.items())), flush=True)
    print(f"QO|DONE used today {spent} of {cap} | remaining {left}", flush=True)
    if todo and not ok: sys.exit(1)


if __name__ == "__main__": main()
