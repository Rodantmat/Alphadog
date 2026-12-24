#!/usr/bin/env python3
"""X2 RAW BACKFILL (2026-12-23). Fills ONLY gaps proven absent from the database (see nba/research/X2_RAW_BACKFILL.md):
2022-23 player games/periods (history season, stored nowhere), dunks 2023-24 and 2026-27 after the last stored date, tip times
2022-24, 2026-27 and postseason quarter rows that exist in nba/data files but not in the database. Sources: NBA public CDN
(cdn.nba.com liveData boxscore + play-by-play, plain HTTPS, no proxy, no credentials) and the repo's own nba/data files.

Writes ONLY new tables nba_research.x2_raw_*; never updates or deletes. Resumable (a game is written once).
Env: X2_MODE probe (default, no writes) | repo | load | certify ; X2_THREADS (default 3)
STATUS 2026-12-23: only X2_MODE=repo has loaded data (quarter rows from nba/data). cdn.nba.com returned 403 to the GitHub runner
on every probe game, so probe/load/certify (the CDN path) have NOT run against real data and are not certified. Do not
work around the refusal.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import psycopg

MODE = os.environ.get("X2_MODE", "probe")
THREADS = int(os.environ.get("X2_THREADS", "3"))
BASE = "https://cdn.nba.com/static/json/liveData"
HEADERS = {"User-Agent": "research-data-client/1.0", "Accept": "application/json"}

STATS = ["pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "pfd", "blka"]
BOXKEY = {"pts": "points", "fgm": "fieldGoalsMade", "fga": "fieldGoalsAttempted", "fg3m": "threePointersMade",
          "fg3a": "threePointersAttempted", "ftm": "freeThrowsMade", "fta": "freeThrowsAttempted",
          "oreb": "reboundsOffensive", "dreb": "reboundsDefensive", "ast": "assists", "stl": "steals",
          "blk": "blocks", "tov": "turnovers", "pf": "foulsPersonal", "pfd": "foulsDrawn", "blka": "blocksReceived"}


def fetch(url):
    """returns (status, json or None). Retries transient errors only; 403/404 are returned as they are."""
    last = 0
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
                return 200, json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e.code
            if e.code in (403, 404):
                return e.code, None
        except Exception:  # noqa: BLE001
            last = -1
        time.sleep(2 * (attempt + 1))
    return last, None


def secs(iso):
    m = re.match(r"PT(\d+)M([\d.]+)S", iso or "")
    return int(m.group(1)) * 60 + float(m.group(2)) if m else 0.0


def pid(x):
    return f"nba_{x}"


def parse(box, pbp):
    g = box["game"]
    acts = sorted(pbp["game"]["actions"], key=lambda a: (a["period"], a.get("orderNumber", a["actionNumber"])))
    players, team_of, team_ids = {}, {}, []
    for side in ("homeTeam", "awayTeam"):
        t = g[side]
        team_ids.append(t["teamId"])
        for p in t.get("players") or []:
            i = p["personId"]
            team_of[i] = t["teamId"]
            st = p.get("statistics") or {}
            row = {k: int(st.get(BOXKEY[k]) or 0) for k in STATS}
            row.update(player=i, team=t["teamId"], name=p.get("name"), status=p.get("status"),
                       played=str(p.get("played")) == "1", starter=str(p.get("starter")) == "1", position=p.get("position"),
                       npr=p.get("notPlayingReason"), npd=p.get("notPlayingDescription"),
                       sec=secs(st.get("minutes")), plus_minus=int(st.get("plusMinusPoints") or 0),
                       tech=int(st.get("foulsTechnical") or 0), dunks_made=0, dunks_att=0)
            players[i] = row
    home = team_ids[0]
    nper = max(a["period"] for a in acts)

    per = defaultdict(lambda: dict({k: 0 for k in STATS}, sec=0.0, plus_minus=0, dunks_made=0, dunks_att=0, started=False))
    events = []

    def add(i, period, key, n=1):
        if i in players:
            per[(period, i)][key] += n

    for n, a in enumerate(acts):
        t, sub, i, p = a.get("actionType"), (a.get("subType") or ""), a.get("personId") or 0, a["period"]
        made = a.get("shotResult") == "Made"
        ev, pts, other = None, 0, a.get("assistPersonId")
        if t in ("2pt", "3pt"):
            ev = t
            add(i, p, "fga")
            if t == "3pt":
                add(i, p, "fg3a")
            if "dunk" in sub.lower():
                ev = "dunk"
                add(i, p, "dunks_att")
                if made:
                    add(i, p, "dunks_made")
            if made:
                pts = 3 if t == "3pt" else 2
                add(i, p, "fgm")
                if t == "3pt":
                    add(i, p, "fg3m")
                add(i, p, "pts", pts)
                if other:
                    add(other, p, "ast")
            elif a.get("blockPersonId"):
                add(i, p, "blka")
                other = a.get("blockPersonId")
        elif t == "freethrow":
            ev = "ft"
            add(i, p, "fta")
            if made:
                pts = 1
                add(i, p, "ftm")
                add(i, p, "pts")
        elif t == "rebound" and i:
            ev = "oreb" if sub.lower() == "offensive" else "dreb"
            add(i, p, ev)
        elif t == "turnover" and i:
            ev = "tov"
            add(i, p, "tov")
        elif t in ("steal", "block") and i:
            ev = "stl" if t == "steal" else "blk"
            add(i, p, ev)
        elif t == "foul" and i:
            if sub.lower() != "technical":
                ev = "pf"
                add(i, p, "pf")
                if a.get("foulDrawnPersonId"):
                    add(a["foulDrawnPersonId"], p, "pfd")
                    other = a["foulDrawnPersonId"]
            else:
                ev = "tech"
        elif t == "jumpball":
            ev = "jump"
        elif t == "substitution" and i:
            ev = "sub_" + sub.lower()
        if ev:
            events.append((n, p, secs(a.get("clock")), a.get("teamId"), i or None, ev, made if t in ("2pt", "3pt", "freethrow") else None, pts, other))

    # ---- lineups: minutes and plus/minus per period from substitutions ----
    by_period = defaultdict(list)
    for a in acts:
        by_period[a["period"]].append(a)
    on_start = {}
    for p in range(1, nper + 1):
        for team in team_ids:
            seen, start = set(), set()
            for a in by_period[p]:
                t, sub, i = a.get("actionType"), (a.get("subType") or "").lower(), a.get("personId") or 0
                cands = []
                if t == "substitution":
                    cands = [(i, sub == "in")]
                else:
                    if not (t == "foul" and sub == "technical") and t not in ("ejection", "violation"):
                        cands.append((i, False))
                    cands += [(a.get("assistPersonId"), False)]
                for j, is_in in cands:
                    if not j or j not in players or team_of[j] != team or j in seen:
                        continue
                    seen.add(j)
                    if not is_in:
                        start.add(j)
            if p == 1:
                box_start = {i for i, r in players.items() if r["team"] == team and r["starter"]}
                if len(box_start) == 5:
                    start = box_start
            on_start[(p, team)] = (start, seen)

    def run_period(p, team, start):
        plen = 720.0 if p <= 4 else 300.0
        on = {i: plen for i in start}
        out = defaultdict(float)
        for a in by_period[p]:
            if a.get("actionType") != "substitution" or a.get("teamId") != team:
                continue
            i, c = a.get("personId"), secs(a.get("clock"))
            if (a.get("subType") or "").lower() == "out":
                if i in on:
                    out[i] += on.pop(i) - c
            elif i in players:
                on.setdefault(i, c)
        for i, since in on.items():
            out[i] += since
        return out

    totals = defaultdict(float)
    short = []
    for key, (start, seen) in on_start.items():
        if len(start) >= 5:
            for i, s in run_period(key[0], key[1], start).items():
                totals[i] += s
        else:
            short.append(key)
    for p, team in sorted(short):  # a player with no event in the period: take the one whose minutes are most unexplained
        start, seen = on_start[(p, team)]
        while len(start) < 5:
            c = [i for i, r in players.items() if r["team"] == team and r["played"] and i not in seen and i not in start]
            if not c:
                break
            start.add(max(c, key=lambda i: players[i]["sec"] - totals[i]))
        for i, s in run_period(p, team, start).items():
            totals[i] += s
    for (p, team), (start, _) in on_start.items():
        for i, s in run_period(p, team, start).items():
            per[(p, i)]["sec"] = s
            per[(p, i)]["started"] = i in start
    # plus/minus: replay scoring against the lineup in force
    lineup = {}
    prev = (0, 0)
    for p in range(1, nper + 1):
        for team in team_ids:
            lineup[team] = set(on_start[(p, team)][0])
        for a in by_period[p]:
            if a.get("actionType") == "substitution" and a.get("teamId") in lineup:
                if (a.get("subType") or "").lower() == "out":
                    lineup[a["teamId"]].discard(a.get("personId"))
                elif a.get("personId") in players:
                    lineup[a["teamId"]].add(a.get("personId"))
                continue
            cur = (int(a.get("scoreHome") or prev[0]), int(a.get("scoreAway") or prev[1]))
            d = (cur[0] - prev[0]) - (cur[1] - prev[1])
            prev = cur
            if d:
                for team in team_ids:
                    for i in lineup[team]:
                        per[(p, i)]["plus_minus"] += d if team == home else -d

    # ---- verify: periods must sum to the official box ----
    summed = defaultdict(lambda: defaultdict(float))
    for (p, i), r in per.items():
        for k in STATS + ["sec", "plus_minus", "dunks_made", "dunks_att"]:
            summed[i][k] += r[k]
    mism, min_mism, bad = 0, 0, []
    for i, r in players.items():
        r["dunks_made"], r["dunks_att"] = int(summed[i]["dunks_made"]), int(summed[i]["dunks_att"])
        diff = {k: (r[k], int(summed[i][k])) for k in STATS if int(summed[i][k]) != r[k]}
        if diff:
            mism += 1
            bad.append((r["name"], diff))
        if abs(summed[i]["sec"] - r["sec"]) > 5:
            min_mism += 1
    gtype = {"001": "PRE", "002": "REG", "003": "ALLSTAR", "004": "PO", "005": "PLAYIN", "006": "CUPFINAL"}.get(g["gameId"][:3])
    y = 2000 + int(g["gameId"][3:5])
    tri = (g["homeTeam"]["teamTricode"], g["awayTeam"]["teamTricode"])
    game = dict(game_id=g["gameId"], season=f"{y}-{(y + 1) % 100:02d}", game_type=gtype, game_date=g["gameEt"][:10],
                tip=datetime.fromisoformat(g["gameTimeUTC"].replace("Z", "+00:00")), home=team_ids[0], away=team_ids[1],
                home_tri=tri[0], away_tri=tri[1], periods=nper, n_players=len(players), mism=mism, min_mism=min_mism)
    return game, players, per, events, team_of, bad


def get_game(gid):
    s1, box = fetch(f"{BASE}/boxscore/boxscore_{gid}.json")
    if box is None:
        return gid, f"box:{s1}", None
    if box["game"].get("gameStatus") != 3:
        return gid, "not_final", None
    s2, pbp = fetch(f"{BASE}/playbyplay/playbyplay_{gid}.json")
    if pbp is None:
        return gid, f"pbp:{s2}", None
    time.sleep(0.15)
    try:
        return gid, "ok", parse(box, pbp)
    except Exception as e:  # noqa: BLE001
        return gid, f"parse:{type(e).__name__}:{e}", None


DDL = [
    """CREATE TABLE IF NOT EXISTS nba_research.x2_raw_games (game_id text PRIMARY KEY, season text, game_type text, game_date date,
       tip_utc timestamptz, home_team_id text, away_team_id text, home_tri text, away_tri text, periods smallint,
       n_players smallint, stat_mismatch_players smallint, minute_mismatch_players smallint, loaded_at timestamptz default now())""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_raw_player_game (game_id text, player_id text, team_id text, game_date date, season text,
       player_name text, status text, played boolean, starter boolean, position text, not_playing_reason text, not_playing_desc text,
       sec real, """ + ", ".join(f"{k} smallint" for k in STATS) + """, plus_minus smallint, tech smallint, dunks_made smallint,
       dunks_att smallint, PRIMARY KEY (game_id, player_id))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_raw_player_period (game_id text, period smallint, player_id text, team_id text,
       game_date date, season text, source text, sec real, """ + ", ".join(f"{k} smallint" for k in STATS) +
    """, plus_minus smallint, dunks_made smallint, dunks_att smallint, PRIMARY KEY (game_id, player_id, period))""",
    """CREATE TABLE IF NOT EXISTS nba_research.x2_raw_dunks (season text, game_id text, game_date date, player_id text,
       dunks_made smallint, dunks_att smallint, PRIMARY KEY (game_id, player_id))""",
]
PG_COLS = ["game_id", "player_id", "team_id", "game_date", "season", "player_name", "status", "played", "starter", "position",
           "not_playing_reason", "not_playing_desc", "sec"] + STATS + ["plus_minus", "tech", "dunks_made", "dunks_att"]
PP_COLS = ["game_id", "period", "player_id", "team_id", "game_date", "season", "source", "sec"] + STATS + ["plus_minus", "dunks_made", "dunks_att"]
CMP = ["pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]


def write(con, batch, full):
    with con.transaction():
        cur = con.cursor()
        if full:  # season stored nowhere else: keep everything
            with cur.copy(f"COPY nba_research.x2_raw_player_game ({','.join(PG_COLS)}) FROM STDIN") as cp:
                for game, players, *_ in batch:
                    for i, r in players.items():
                        cp.write_row([game["game_id"], pid(i), pid(r["team"]), game["game_date"], game["season"], r["name"], r["status"],
                                      r["played"], r["starter"], r["position"], r["npr"], r["npd"], r["sec"]] + [r[k] for k in STATS] +
                                     [r["plus_minus"], r["tech"], r["dunks_made"], r["dunks_att"]])
            with cur.copy(f"COPY nba_research.x2_raw_player_period ({','.join(PP_COLS)}) FROM STDIN") as cp:
                for game, players, per, _, team_of, _ in batch:
                    for (p, i), r in per.items():
                        if r["sec"] == 0 and not any(r[k] for k in STATS):
                            continue
                        cp.write_row([game["game_id"], p, pid(i), pid(team_of[i]), game["game_date"], game["season"], "cdn_pbp", round(r["sec"], 1)]
                                     + [r[k] for k in STATS] + [r["plus_minus"], r["dunks_made"], r["dunks_att"]])
        else:  # box and quarters already stored: keep the dunks only
            with cur.copy("COPY nba_research.x2_raw_dunks (season,game_id,game_date,player_id,dunks_made,dunks_att) FROM STDIN") as cp:
                for game, players, *_ in batch:
                    for i, r in players.items():
                        if r["dunks_att"]:
                            cp.write_row([game["season"], game["game_id"], game["game_date"], pid(i), r["dunks_made"], r["dunks_att"]])
        cur.executemany("""INSERT INTO nba_research.x2_raw_games (game_id,season,game_type,game_date,tip_utc,home_team_id,away_team_id,
            home_tri,away_tri,periods,n_players,stat_mismatch_players,minute_mismatch_players) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        [(g["game_id"], g["season"], g["game_type"], g["game_date"], g["tip"], pid(g["home"]), pid(g["away"]), g["home_tri"],
                          g["away_tri"], g["periods"], g["n_players"], g["mism"], g["min_mism"]) for g, *_ in batch])


class Cross:
    """parser certification against what the database already holds (read in memory, nothing copied)."""

    def __init__(self, con, season):
        q = ",".join(CMP)
        self.gl = {(r[0], r[1]): r[2:] for r in con.execute(f"SELECT game_id,player_id,min,{q} FROM nba_stats.player_game_log WHERE season=%s AND min>0", (season,))}
        self.pl = {(r[0], r[1], r[2]): r[3:] for r in con.execute(
            "SELECT game_id,'nba_'||player_id,period,min,pts,reb,ast,fg3m,fga,fta,stl,blk,tov,pf FROM nba_stats.player_period_log WHERE season=%s", (season.replace("-", "_"),))}
        self.n = defaultdict(int)
        self.examples = []

    def check(self, game, players, per):
        gid = game["game_id"]
        for i, r in players.items():
            have = self.gl.get((gid, pid(i)))
            if have is None:
                continue
            self.n["player_games"] += 1
            diff = {k: (float(have[j + 1]), r[k]) for j, k in enumerate(CMP) if have[j + 1] is not None and float(have[j + 1]) != r[k]}
            if diff:
                self.n["player_games_stat_diff"] += 1
                if len(self.examples) < 8:
                    self.examples.append((gid, r["name"], diff))
            if abs(float(have[0]) * 60 - r["sec"]) > 5:
                self.n["player_games_min_diff"] += 1
        for (p, i), r in per.items():
            have = self.pl.get((gid, pid(i), p))
            if have is None:
                continue
            self.n["player_periods"] += 1
            mine = (r["pts"], r["oreb"] + r["dreb"], r["ast"], r["fg3m"], r["fga"], r["fta"], r["stl"], r["blk"], r["tov"], r["pf"])
            if any(float(a or 0) != b for a, b in zip(have[1:], mine)):
                self.n["player_periods_stat_diff"] += 1
            if abs(float(have[0]) * 60 - r["sec"]) > 5:
                self.n["player_periods_min_diff"] += 1


def fetch_games(con, label, ids, full, cross):
    have = {r[0] for r in con.execute("SELECT game_id FROM nba_research.x2_raw_games")}
    todo = [g for g in ids if g not in have]
    print(f"{label}: {len(todo)} games to fetch", flush=True)
    fails, done, streak = defaultdict(list), 0, 0
    with ThreadPoolExecutor(THREADS) as ex:
        for k in range(0, len(todo), 60):
            batch = []
            for gid, status, res in ex.map(get_game, todo[k:k + 60]):
                if status == "ok":
                    batch.append(res)
                    done += 1
                    streak = 0
                    if cross:
                        cross.check(res[0], res[1], res[2])
                else:
                    fails[status].append(gid)
                    streak += gid.startswith("002")
            if batch:
                write(con, batch, full)
            if streak > 80:
                print("ABORT: source is refusing requests; stopping rather than hammering", {s: len(v) for s, v in fails.items()}, flush=True)
                sys.exit(1)
            if k % 600 == 0:
                print(f"  {label}: {done} loaded, {sum(map(len, fails.values()))} failed", flush=True)
    print(f"  {label}: DONE {done} loaded", flush=True)
    for s, v in fails.items():
        print(f"  FAIL {label} {s}: n={len(v)} e.g. {v[:12]}", flush=True)
    if cross:
        print(f"CROSS {label}: {dict(cross.n)}", flush=True)
        for e in cross.examples:
            print("   diff (db, cdn):", e, flush=True)


def repo_periods(con):
    """quarter rows present in nba/data files but not in nba_stats.player_period_log (nothing is pulled from outside)."""
    in_db = {r[0] for r in con.execute("SELECT DISTINCT game_id FROM nba_stats.player_period_log")}
    in_db |= {r[0] for r in con.execute("SELECT DISTINCT game_id FROM nba_research.x2_raw_player_period")}
    files = [(f"{q}_2026_27", q, "2026-27") for q in (1, 2, 3, 4)]
    files += [(f"{q}_postseason_{s}", q, s.replace("_", "-")) for s in ("2023_24", "2024_25", "2025_26", "2026_27") for q in (1, 2, 3, 4)]
    rows = {}
    for name, q, season in files:
        f = Path("nba/data") / f"nba_player_game_log_q{name}.json"
        if not f.exists():
            continue
        for r in json.loads(f.read_text()).get("records") or []:
            gid = r["GAME_ID"]
            if gid in in_db:
                continue
            v = {k: (int(r[k.upper()]) if r.get(k.upper()) is not None else None) for k in STATS + ["plus_minus"]}
            rows[(gid, pid(r["PLAYER_ID"]), q)] = [gid, q, pid(r["PLAYER_ID"]), pid(r["TEAM_ID"]), r["GAME_DATE"][:10], season, "repo_stats_file",
                                                   float(r["MIN"] or 0) * 60] + [v[k] for k in STATS] + [v["plus_minus"], None, None]
    with con.transaction():
        with con.cursor().copy(f"COPY nba_research.x2_raw_player_period ({','.join(PP_COLS)}) FROM STDIN") as cp:
            for r in rows.values():
                cp.write_row(r)
    print(f"REPO_PERIODS loaded rows={len(rows)} games={len({k[0] for k in rows})}", flush=True)


def ids_2022():
    ids = {f"00222{n:05d}" for n in range(1, 1231)}
    ids |= {f"0042200{r}{se}{g}" for r, ns in ((1, 8), (2, 4), (3, 2), (4, 1)) for se in range(ns) for g in range(1, 8)}
    ids |= {f"0052200{a}{b}1" for a in (1, 2) for b in range(4)}
    return sorted(ids)


def load(con):
    for d in DDL:
        con.execute(d)
    repo_periods(con)
    fetch_games(con, "2022-23 full", ids_2022(), True, None)
    ids = sorted(r[0] for r in con.execute("SELECT DISTINCT game_id FROM nba_stats.player_game_log WHERE season='2023-24'"))
    ids += sorted(r[0] for r in con.execute("SELECT DISTINCT game_id FROM nba_stats.player_game_log_postseason WHERE season='2023-24'"))
    fetch_games(con, "2023-24 dunks", ids, False, Cross(con, "2023-24"))
    ids = sorted(r[0] for r in con.execute("""SELECT DISTINCT game_id FROM nba_stats.player_game_log WHERE season='2026-27'
              AND game_date > (SELECT max(game_date) FROM nba_stats.player_dunks WHERE season='2026-27')"""))
    fetch_games(con, "2026-27 dunks", ids, False, Cross(con, "2026-27"))


CERT = {
    "games": """SELECT season, game_type, count(*) games, sum((periods>4)::int) ot_games, sum(stat_mismatch_players) stat_mm,
                sum(minute_mismatch_players) min_mm, min(game_date), max(game_date) FROM nba_research.x2_raw_games GROUP BY 1,2 ORDER BY 1,2""",
    "player_game_2022": """SELECT season, count(*) rows, count(*) FILTER (WHERE played) played, count(DISTINCT game_id) games,
                count(*) FILTER (WHERE starter) starters FROM nba_research.x2_raw_player_game GROUP BY 1""",
    "period_sum_vs_box": """WITH s AS (SELECT game_id, player_id, """ + ", ".join(f"sum({k}) {k}" for k in STATS) +
    """, sum(sec) sec FROM nba_research.x2_raw_player_period WHERE source='cdn_pbp' GROUP BY 1,2) SELECT p.season, count(*) n,
                count(*) FILTER (WHERE (""" + ",".join(f"p.{k}" for k in STATS) + ") IS DISTINCT FROM (" + ",".join(f"coalesce(s.{k},0)" for k in STATS) +
    """)) stat_mm, count(*) FILTER (WHERE abs(p.sec-coalesce(s.sec,0))>5) min_mm FROM nba_research.x2_raw_player_game p
                LEFT JOIN s USING(game_id,player_id) WHERE p.played GROUP BY 1""",
    "repo_periods_vs_game_log": """WITH s AS (SELECT game_id, player_id, count(*) q, sum(pts) pts, sum(ast) ast, sum(oreb+dreb) reb
                FROM nba_research.x2_raw_player_period WHERE source='repo_stats_file' AND season='2026-27' GROUP BY 1,2)
                SELECT l.season, CASE WHEN t.tm>490 THEN 'OT' ELSE 'reg' END len, count(*) n, count(*) FILTER (WHERE (l.pts,l.ast,l.reb) IS DISTINCT FROM (s.pts::numeric,s.ast::numeric,s.reb::numeric)) diff
                FROM s JOIN nba_stats.player_game_log l USING(game_id,player_id)
                JOIN (SELECT game_id, sum(min) tm FROM nba_stats.player_game_log WHERE season='2026-27' GROUP BY 1) t USING(game_id) GROUP BY 1,2""",
    "dunks": """SELECT season, count(*) rows, count(DISTINCT game_id) games, sum(dunks_made) made, sum(dunks_att) att, min(game_date), max(game_date)
                FROM nba_research.x2_raw_dunks GROUP BY 1 ORDER BY 1""",
    "dups": """SELECT (SELECT count(*)-count(DISTINCT (game_id,player_id)) FROM nba_research.x2_raw_player_game) pg,
               (SELECT count(*)-count(DISTINCT (game_id,player_id,period)) FROM nba_research.x2_raw_player_period) pp,
               (SELECT count(*)-count(DISTINCT (game_id,player_id)) FROM nba_research.x2_raw_dunks) dk""",
    "sizes": """SELECT relname, pg_total_relation_size(c.oid)/1024 kb FROM pg_class c JOIN pg_namespace n ON n.oid=relnamespace
               WHERE nspname='nba_research' AND relname LIKE 'x2_raw%' AND relkind='r'""",
}


def probe():
    ok = True
    for gid in ["0022200001", "0022200500", "0022300061", "0022300001", "0022600420"]:
        _, status, res = get_game(gid)
        if status != "ok":
            print(f"PROBE {gid}: {status}", flush=True)
            ok = False
            continue
        game, players, per, events, _, bad = res
        print(f"PROBE {gid}: {game['season']} {game['game_date']} periods={game['periods']} players={len(players)} "
              f"periodrows={len(per)} stat_mismatch={game['mism']} minute_mismatch={game['min_mism']} "
              f"dunks={sum(r['dunks_made'] for r in players.values())}", flush=True)
        for b in bad[:6]:
            print("   BAD", b, flush=True)
        if os.environ.get("DATABASE_URL"):
            with psycopg.connect(os.environ["DATABASE_URL"]) as con:
                c = Cross(con, game["season"])
                c.check(game, players, per)
                print("   CROSS", dict(c.n), c.examples[:3], flush=True)
    print("PROBE_DONE", ok, flush=True)


def certify(con):
    for name, sql in CERT.items():
        cur = con.execute(sql)
        print(f"CERT {name}: {[d.name for d in cur.description]}", flush=True)
        for r in cur.fetchall():
            print("  ", json.dumps([str(x) for x in r]), flush=True)


def main():
    if MODE == "probe":
        return probe()
    if MODE == "repo":  # no network: only quarter rows already in nba/data (cdn.nba.com returned 403 to the runner, 2026-12-23)
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as con:
            con.execute(DDL[2])
            repo_periods(con)
            for k in ("repo_periods_vs_game_log",):
                print("CERT", k, [list(map(str, r)) for r in con.execute(CERT[k]).fetchall()], flush=True)
            for r in con.execute("""SELECT season, period, count(*), count(DISTINCT game_id), min(game_date), max(game_date),
                    count(*)-count(DISTINCT (game_id,player_id)) dups FROM nba_research.x2_raw_player_period GROUP BY 1,2 ORDER BY 1,2""").fetchall():
                print("CERT loaded", list(map(str, r)), flush=True)
        print("DONE", flush=True)
        return
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as con:
        if MODE == "load":
            load(con)
        certify(con)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
