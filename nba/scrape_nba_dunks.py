#!/usr/bin/env python3
"""Dunks per player-game for the PrizePicks player_dunks market (no dunks column exists in nba_stats.player_game_log).
Source: stats.nba.com/stats/shotchartdetail, league-wide (PlayerID=0, TeamID=0), one call per month window; dunk = ACTION_TYPE contains 'Dunk'
(Dunk Shot, Driving Dunk, Alley Oop Dunk, Reverse Dunk, Putback Dunk, Tip Dunk, Cutting Dunk...), made = SHOT_MADE_FLAG 1.
Output table nba_stats.player_dunks (season, game_id, game_date, player_id, dunks_made, dunks_att); rows exist only for players with >=1 dunk attempt,
absence = 0 for players who played (join nba_stats.player_game_log). Idempotent: deletes the month window then inserts.
Env: DATABASE_URL, PROXY_URL (optional), DUNK_SEASONS (e.g. 2024-25,2025-26), DUNK_MONTHS (YYYY-MM list, empty = Oct..Jun of each season)."""
import os, sys, time, datetime as dt, calendar
from collections import defaultdict
sys.path.insert(0, "nba")
import psycopg
from curl_cffi import requests

H = {"Host": "stats.nba.com", "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nba.com/",
     "Origin": "https://www.nba.com", "x-nba-stats-origin": "stats", "x-nba-stats-token": "true",
     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"}


def fetch(season, d0, d1, proxies):
    url = ("https://stats.nba.com/stats/shotchartdetail?AheadBehind=&CFID=&CFPARAMS=&ClutchTime=&Conference=&ContextFilter=&ContextMeasure=FGM"
           f"&DateFrom={d0:%m/%d/%Y}&DateTo={d1:%m/%d/%Y}&Division=&EndPeriod=10&EndRange=28800&GROUP_ID=&GameEventID=&GameID=&GameSegment="
           "&LastNGames=0&LeagueID=00&Location=&Month=0&OnOff=&OppPlayerID=&OpponentTeamID=0&Outcome=&PORound=0&Period=0&PlayerID=0&PlayerPosition="
           f"&PointDiff=&Position=&RangeType=0&RookieYear=&Season={season}&SeasonSegment=&SeasonType=Regular+Season&ShotClockRange=&StartPeriod=1"
           "&StartRange=0&TeamID=0&VsConference=&VsDivision=&VsPlayerID1=&VsPlayerID2=&VsPlayerID3=&VsPlayerID4=&VsPlayerID5=&VsTeamID=")
    last = None
    for a in range(4):
        try:
            r = requests.get(url, headers=H, timeout=120, proxies=proxies, impersonate="chrome124")
            if r.status_code == 200:
                rs = next((x for x in r.json().get("resultSets", []) if x.get("name") == "Shot_Chart_Detail"), None)
                if rs is None:
                    raise RuntimeError("Shot_Chart_Detail missing")
                return rs["headers"], rs["rowSet"]
            last = f"http {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = str(e)[:120]
        time.sleep(5 * (a + 1))
    raise RuntimeError(f"fetch failed {season} {d0}..{d1}: {last}")


def month_windows(season, months):
    y0 = int(season[:4])
    out = []
    for m in (10, 11, 12, 1, 2, 3, 4, 5, 6):
        y = y0 if m >= 10 else y0 + 1
        if months and f"{y}-{m:02d}" not in months:
            continue
        out.append((dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])))
    return out


def main():
    px = os.environ.get("PROXY_URL", "").strip(); proxies = {"https": px, "http": px} if px else None
    seasons = [s.strip() for s in os.environ["DUNK_SEASONS"].split(",") if s.strip()]
    months = {m.strip() for m in os.environ.get("DUNK_MONTHS", "").split(",") if m.strip()}
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute("""CREATE TABLE IF NOT EXISTS nba_stats.player_dunks (season text, game_id text, game_date date, player_id text,
                   dunks_made int, dunks_att int, PRIMARY KEY (game_id, player_id))""")
    for season in seasons:
        for d0, d1 in month_windows(season, months):
            if d0 > dt.date.today():
                continue
            hdr, rows = fetch(season, d0, min(d1, dt.date.today()), proxies)
            ix = {h: i for i, h in enumerate(hdr)}
            agg = defaultdict(lambda: [0, 0, None])
            for r in rows:
                at = str(r[ix["ACTION_TYPE"]] or "")
                if "dunk" not in at.lower():
                    continue
                k = (str(r[ix["GAME_ID"]]), str(r[ix["PLAYER_ID"]]))
                a = agg[k]; a[1] += 1; a[0] += int(r[ix["SHOT_MADE_FLAG"]] or 0)
                gd = str(r[ix["GAME_DATE"]]); a[2] = dt.date(int(gd[:4]), int(gd[4:6]), int(gd[6:8]))
            with con.transaction():
                con.execute("DELETE FROM nba_stats.player_dunks WHERE season=%s AND game_date BETWEEN %s AND %s", (season, d0, d1))
                with con.cursor() as cur:
                    cur.executemany("INSERT INTO nba_stats.player_dunks (season,game_id,game_date,player_id,dunks_made,dunks_att) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (game_id,player_id) DO UPDATE SET dunks_made=EXCLUDED.dunks_made, dunks_att=EXCLUDED.dunks_att",
                                    [(season, k[0], v[2], k[1], v[0], v[1]) for k, v in agg.items()])
            tot = sum(v[0] for v in agg.values())
            print(f"DUNK|{season}|{d0:%Y-%m}|shot_rows={len(rows):,}|player_games_with_dunk_att={len(agg):,}|dunks_made={tot:,}", flush=True)
            time.sleep(3)
    print("DUNK|DONE", flush=True)


if __name__ == "__main__":
    main()
