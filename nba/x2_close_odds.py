#!/usr/bin/env python3
"""X2 CLOSING SPORTSBOOK PRICES for the legs of the day's X2 slips (owner's yes 2026-12-28 23:43 Bogota: item 7, about 10 Odds API credits a day).
Reads nba_score.final_slips, writes ONLY nba_research.x2_close_odds and x2_close_odds_runs. Nothing live reads them.
Cost: 1 credit per game and market. HARD CAP of CO_CAP (10) credits per slate date, counted over all runs of the date.
Runs once a day when NBA Close Capture starts (first tip - 25 min): for later games it is the last price before the first tip, not their own close.
Order when the cap binds: PrizePicks, Fliff, Underdog, Sleeper; base markets before alternate ladders. Quarter / half legs are not covered.
Env: DATABASE_URL, ODDS2_API_KEY, CO_DATE (Pacific date, default today), CO_CAP (max 10), CO_DRY=1 (plan only, no paid call),
     CO_SMOKE=1 (one market of the next listed game, at most 1 credit, counted, prices not stored)."""
import datetime as dt, json, os, sys, urllib.error, urllib.request, zoneinfo

BASE = "https://api.the-odds-api.com/v4/sports/basketball_nba"
PT = zoneinfo.ZoneInfo("America/Los_Angeles")
CAP, FLOOR, T = 10, 2000, "nba_research.x2_close_odds"
MARKET = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
          "blocks": "player_blocks", "steals": "player_steals", "turnovers": "player_turnovers", "stocks": "player_blocks_steals",
          "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
          "reb_ast": "player_rebounds_assists", "double_double": "player_double_double"}
ALT = {"points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast"}
ORDER = {"prizepicks": 0, "fliff": 1, "underdog": 2, "sleeper": 3}
NAME = dict(ATL="Hawks", BOS="Celtics", BKN="Nets", CHA="Hornets", CHI="Bulls", CLE="Cavaliers", DAL="Mavericks", DEN="Nuggets", DET="Pistons",
            GSW="Warriors", HOU="Rockets", IND="Pacers", LAC="Clippers", LAL="Lakers", MEM="Grizzlies", MIA="Heat", MIL="Bucks", MIN="Timberwolves",
            NOP="Pelicans", NYK="Knicks", OKC="Thunder", ORL="Magic", PHI="76ers", PHX="Suns", POR="Trail Blazers", SAC="Kings", SAS="Spurs",
            TOR="Raptors", UTA="Jazz", WAS="Wizards")


def when(e): return dt.datetime.fromisoformat(str(e["commence_time"]).replace("Z", "+00:00"))


def plan(legs, events, day, now, done, budget):
    """legs: (app, team, prop). -> ({event_id: [market, ...]}, uncovered). One credit per market; never more than budget."""
    up = [e for e in events if when(e).astimezone(PT).date() == day and when(e) > now]
    want, miss = [], []
    for app, team, prop in legs:
        ev = next((e for e in up if NAME.get(team) and any((e.get(k) or "").endswith(NAME[team]) for k in ("home_team", "away_team"))), None)
        if ev is None or prop not in MARKET: miss.append((app, team, prop)); continue
        want.append((0, ORDER.get(app, 9), ev["id"], MARKET[prop]))
        if prop in ALT: want.append((1, ORDER.get(app, 9), ev["id"], MARKET[prop] + "_alternate"))
    out, n = {}, 0
    for _, _, ev, mk in sorted(want):
        if n >= budget: break
        if (ev, mk) in done or mk in out.get(ev, []): continue
        out.setdefault(ev, []).append(mk); n += 1
    return out, miss


def get(url):
    """one attempt only: a repeated paid call could be charged twice. Never prints the url (it holds the key)."""
    try:
        with urllib.request.urlopen(url, timeout=60) as r: return json.loads(r.read()), r.headers, None
    except urllib.error.HTTPError as e: return None, e.headers, f"http {e.code}"
    except Exception as e: return None, None, type(e).__name__


def used(headers, planned):
    """credits this call cost; the planned number when the answer does not say (never undercounted)."""
    try: return int(headers.get("x-requests-last"))
    except Exception: return planned


def rows_of(day, data, snap):
    return [(day, data["id"], snap, bk.get("key"), mk.get("key"), o.get("description") or o.get("name"), o.get("name"), o.get("point"),
             o.get("price"), data.get("home_team"), data.get("away_team"), data.get("commence_time"))
            for bk in data.get("bookmakers") or [] for mk in bk.get("markets") or [] for o in mk.get("outcomes") or []]


def main():
    import psycopg
    key = (os.environ.get("ODDS2_API_KEY") or "").strip()
    if not key: print("::error::ODDS2_API_KEY missing", flush=True); sys.exit(1)
    now = dt.datetime.now(dt.timezone.utc); day = dt.date.fromisoformat(os.environ.get("CO_DATE") or now.astimezone(PT).date().isoformat())
    cap = max(0, min(CAP, int(os.environ.get("CO_CAP") or CAP))); c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute(f"""CREATE TABLE IF NOT EXISTS {T} (game_date date, event_id text, snapshot_ts timestamptz, bookmaker text, market_key text, player text,
              side text, line numeric, price numeric, home_team text, away_team text, commence_time timestamptz)""")
    c.execute(f"CREATE TABLE IF NOT EXISTS {T}_runs (game_date date, at timestamptz DEFAULT now(), event_id text, markets text, credits int, remaining int, n_rows int, note text)")
    events, h, err = get(f"{BASE}/events?apiKey={key}")          # free call
    if err: print(f"::error::events list failed: {err}", flush=True); sys.exit(1)
    try: left = int(h.get("x-requests-remaining"))
    except Exception: left = None
    spent = c.execute(f"SELECT coalesce(sum(credits),0) FROM {T}_runs WHERE game_date=%s", (day,)).fetchone()[0]
    smoke = os.environ.get("CO_SMOKE") == "1"
    if smoke:
        up = sorted((e for e in events if when(e) > now), key=when); todo, miss = ({up[0]["id"]: ["player_points"]} if up and spent < cap else {}), []
    else:
        legs = c.execute("""SELECT DISTINCT app, l->>'x2team', l->>'prop' FROM nba_score.final_slips, jsonb_array_elements(legs) l
                            WHERE game_date=%s AND left(cand,3)='X2_'""", (day,)).fetchall()
        done = {tuple(r) for r in c.execute(f"SELECT DISTINCT event_id, unnest(string_to_array(markets,',')) FROM {T}_runs WHERE game_date=%s AND note='ok'", (day,)).fetchall()}
        todo, miss = plan(sorted(legs), events, day, now, done, cap - spent); print(f"CO|{day} {len(legs)} game-stat pairs in our slips", flush=True)
    print(f"CO|plan {sum(map(len, todo.values()))} credits in {len(todo)} games | already used today {spent} of {cap} | not covered {miss} | remaining {left}", flush=True)
    if os.environ.get("CO_DRY") == "1": return
    if left is None or left < FLOOR: print("::warning::credits unknown or below the floor: nothing pulled", flush=True); return
    ok = 0
    for ev, mks in todo.items():
        if spent + len(mks) > cap: print("CO|cap reached", flush=True); break
        data, h, err = get(f"{BASE}/events/{ev}/odds?regions=us&markets={','.join(mks)}&oddsFormat=american&apiKey={key}")
        cost = used(h, len(mks)); spent += cost; R = [] if err or not data else rows_of(day, data, dt.datetime.now(dt.timezone.utc))
        try: left = int(h.get("x-requests-remaining"))
        except Exception: pass
        if R and not smoke:
            with c.cursor() as cur: cur.executemany(f"INSERT INTO {T} VALUES ({','.join(['%s'] * 12)})", R)
        c.execute(f"INSERT INTO {T}_runs (game_date,event_id,markets,credits,remaining,n_rows,note) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (day, ev, ",".join(mks), cost, left, len(R), "smoke" if smoke else (err or "ok"))); ok += not err
        print(f"CO|{ev} {','.join(mks)} | {len(R)} prices | {cost} credits | {err or 'ok'}", flush=True)
    print(f"CO|DONE used today {spent} of {cap} | remaining {left}", flush=True)
    if todo and not ok: sys.exit(1)


if __name__ == "__main__": main()
