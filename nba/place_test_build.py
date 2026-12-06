#!/usr/bin/env python3
"""PLACEMENT PAGE - TEST SLIPS (owner 2026-12-05 20:18 PT: "get the apps current board and use the legs for tomorrow games, create a second page,
this one to be temporary to test if all these work"). Pulls each app's CURRENT board with the existing scrapers into a scratch folder (nothing is
committed, no production board file or table is touched), picks plain legs from the target slate's games (default: tomorrow, PT) and builds a few
small test slips per app with the ids each app's link needs. Writes ONE row to nba_place.test_payload (the placement page's own schema) - nothing else.
Env: DATABASE_URL, PROXY_URL, BETR_SESSION_STATE, BETR_CLIENT_ID, PLACE_DATE (YYYY-MM-DD, optional)."""
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg

HERE = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")
TMP = Path(os.environ.get("PLACE_TMP", "/tmp/place_boards"))
TMP.mkdir(parents=True, exist_ok=True)
TARGET = dt.date.fromisoformat(os.environ["PLACE_DATE"]) if os.environ.get("PLACE_DATE") else (dt.datetime.now(PT) + dt.timedelta(days=1)).date()
PROPS = ["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast"]
notes = []


def run(script, extra):
    env = dict(os.environ, **extra)
    p = subprocess.run([sys.executable, str(HERE / script)], env=env, capture_output=True, text=True, timeout=900)
    tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
    print(f"[{script}] exit {p.returncode}: {' | '.join(tail)[:400]}", flush=True)
    return p.returncode


def pt_date(iso):
    try:
        return dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(PT).date()
    except Exception:  # noqa: BLE001
        return None


def leg(app, player, prop, side, line, team=None, opp=None, tip=None, ids=None, game=None, gid=None):
    return {"id": f"test~{app}~{player}~{prop}~{line}~{side}", "app": app, "player": player, "pid": player, "prop": prop, "label": prop, "side": side, "line": float(line),
            "team": team, "opp": opp, "game": game, "gpk": str(gid) if gid else None, "tip": tip, "ids": ids, "lt": "regular", "odd": False, "edge": None, "hp": None,
            "adj": False, "changed": None, "udp": False}


CAP = {"prizepicks": 2, "sleeper": 2, "betr": 2, "underdog": 1, "fliff": 1}


def build_slips(app, legs, sizes, stake, mode):
    """a few small slips: different players, each slip from >= 2 teams, the app's per-game cap (Underdog / Fliff 1, others 2)"""
    slips, used = [], set()
    pool = [l for l in legs if l["player"] not in used]
    for k, n in enumerate(sizes):
        pick, games, teams = [], {}, set()
        for l in pool:
            g = l["gpk"] or "-".join(sorted([str(l["team"]), str(l["opp"])]))
            if l["player"] in used or games.get(g, 0) >= CAP[app] or any(x["player"] == l["player"] for x in pick):
                continue
            pick.append(l); games[g] = games.get(g, 0) + 1; teams.add(l["team"])
            if len(pick) == n:
                break
        if len(pick) == n and len(teams) >= 2:
            used.update(x["player"] for x in pick)
            slips.append({"i": len(slips), "app": app, "title": f"TEST {n}-pick {'Flex' if mode == 'flex' else 'Power'}", "mode": mode, "size": n, "stake": stake,
                          "strategy": f"TEST_{app}_{k}", "rule": "sub", "track": "test", "mult": None, "place_by": None, "next": [], "legs": pick})
    rest = [l for l in legs if l["player"] not in used][:25]
    return slips, rest


def prizepicks():
    if run("scrape_prizepicks_nba_board.py", {"PP_NBA_OUT_DIR": str(TMP)}) != 0 and not (TMP / "prizepicks_nba_current.json").exists():
        notes.append("PrizePicks board not reachable"); return [], []
    d = json.loads((TMP / "prizepicks_nba_current.json").read_text())
    players = {x["id"]: x["attributes"] for x in d.get("included", []) if x.get("type") == "new_player"}
    STAT = {"Points": "points", "Rebounds": "rebounds", "Assists": "assists", "3-PT Made": "threes_made", "Pts+Rebs+Asts": "pra", "Pts+Rebs": "pts_reb", "Pts+Asts": "pts_ast", "Rebs+Asts": "reb_ast"}
    out = []
    for p in d.get("data", []):
        a = p.get("attributes", {})
        if a.get("odds_type") != "standard" or a.get("status") != "pre_game" or a.get("is_live") or a.get("in_game") or a.get("event_type") != "team":
            continue
        prop = STAT.get(a.get("stat_type"))
        if not prop or pt_date(a.get("start_time")) != TARGET:
            continue
        pl = players.get(((p.get("relationships") or {}).get("new_player") or {}).get("data", {}).get("id"), {})
        if not pl or pl.get("combo") or "+" in str(pl.get("name", "")):
            continue
        side = "o"
        out.append(leg("prizepicks", pl.get("display_name") or pl.get("name"), prop, side, a["line_score"], pl.get("team"), a.get("description"), a.get("start_time"),
                       {"projection_id": str(p["id"])}, f"{pl.get('team')} vs {a.get('description')}", a.get("game_id")))
    out.sort(key=lambda l: (PROPS.index(l["prop"]), -l["line"]))
    return build_slips("prizepicks", out, [2, 3, 4], 1.0, "flex")


def sleeper():
    if run("scrape_sleeper_board.py", {"SLEEPER_OUT_DIR": str(TMP), "SLEEPER_SPORTS": "nba"}) != 0 and not (TMP / "sleeper_nba_current.json").exists():
        notes.append("Sleeper board not reachable"); return [], []
    d = json.loads((TMP / "sleeper_nba_current.json").read_text())
    games = d.get("games") or {}
    W = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes_made", "pts_reb_ast": "pra", "points_and_rebounds": "pts_reb",
         "points_and_assists": "pts_ast", "rebounds_and_assists": "reb_ast"}
    out = []
    for l in d.get("legs", []):
        prop = W.get(str(l.get("wager_type")))
        if not prop or l.get("alt") or l.get("line_type") != "normal" or str(l.get("game_date")) != TARGET.isoformat() or l.get("over_status") != "active" or l.get("game_status") != "pre_game":
            continue
        g = games.get(str(l.get("game_id"))) or {}
        opp = g.get("home") if g.get("away") == l.get("team") else g.get("away")
        out.append(leg("sleeper", l["player"], prop, "o", l["line"], l.get("team"), opp, g.get("start_time"), {"line_id": str(l.get("over_line_id") or l["line_id"])},
                       f"{g.get('away')} @ {g.get('home')}", l.get("game_id")))
    out.sort(key=lambda l: (PROPS.index(l["prop"]), -l["line"]))
    return build_slips("sleeper", out, [2, 3], 1.0, "power")


def underdog():
    if run("scrape_underdog_board.py", {"UNDERDOG_OUT_DIR": str(TMP), "UNDERDOG_SPORTS": "NBA"}) != 0 and not (TMP / "underdog_nba_current.json").exists():
        notes.append("Underdog board not reachable"); return [], []
    d = json.loads((TMP / "underdog_nba_current.json").read_text())
    out = []
    for l in d.get("legs", []):
        prop = str(l.get("stat_key") or "")
        prop = {"pts_rebs_asts": "pra", "pts_rebs": "pts_reb", "pts_asts": "pts_ast", "rebs_asts": "reb_ast", "three_points_made": "threes_made"}.get(prop, prop)
        if prop not in PROPS or l.get("appearance_type") != "Player" or l.get("line_type") != "balanced" or l.get("live") or l.get("status") != "active":
            continue
        if l.get("higher_status") != "active" or pt_date(l.get("game_start")) != TARGET or l.get("line") is None:
            continue
        gt = str(l.get("game_title") or "")
        teams = [t.strip() for t in gt.replace(" vs ", " @ ").split(" @ ")]
        opp = next((t for t in teams if t and t != l.get("team")), None)
        out.append(leg("underdog", l["player"], prop, "o", float(l["line"]), l.get("team"), opp, l.get("game_start"), None, gt, l.get("game_id")))
    out.sort(key=lambda l: (PROPS.index(l["prop"]), -l["line"]))
    return build_slips("underdog", out, [3, 3], 1.0, "flex")


def betr():
    if run("betr_board_direct.py", {"BETR_OUT_DIR": str(TMP), "BETR_LEAGUE": "NBA"}) != 0 and not (TMP / "betr_nba_current.json").exists():
        notes.append("Betr board not reachable"); return [], []
    d = json.loads((TMP / "betr_nba_current.json").read_text())
    S = {"POINTS": "points", "REBOUNDS": "rebounds", "ASSISTS": "assists", "THREE_POINTERS_MADE": "threes_made", "POINTS_REBOUNDS_ASSISTS": "pra", "POINTS_REBOUNDS": "pts_reb",
         "POINTS_ASSISTS": "pts_ast", "ASSISTS_REBOUNDS": "reb_ast", "REBOUNDS_ASSISTS": "reb_ast"}
    out = []
    for l in d.get("legs", []):
        prop = S.get(str(l.get("stat")))
        if not prop or l.get("alt") or l.get("tier") != "REGULAR" or l.get("status") != "OPENED" or not l.get("over") or pt_date(l.get("start_time")) != TARGET:
            continue
        out.append(leg("betr", l["player"], prop, "o", l["line"], l.get("team"), None, l.get("start_time"),
                       {"player_id": l["player_id"], "event_id": l["event_id"], "stat": l["stat"], "tier": "REGULAR"}, None, l.get("event_id")))
    out.sort(key=lambda l: (PROPS.index(l["prop"]), -l["line"]))
    return build_slips("betr", out, [2, 3], 1.0, "flex")


def fliff():
    sys.path.insert(0, str(HERE))
    try:
        import probe_fliff_pickem_quote as Q  # the public-feed client: nothing signed, nothing placed
        from geo_proxy import geo
        fc = Q.FliffClient(proxy=geo(Q.PROXY) or Q.PROXY)
        fc.ping()
        host = fc.ping_data.get("skipper_public_feed_endpoint")
        st, t = Q.raw(fc, host, {"__object_class_name": "FCM__Skipper_GetLeagues__Request"})
        nba = [lg["id"] for lg in json.loads(t)["result"]["response"]["collections"]["page"] if str(lg.get("abbreviation")).upper() == "NBA"][0]
        st, t = Q.raw(fc, host, {"__object_class_name": "FCM__Skipper_GetGames__Request", "variables": {"filter": {"league": nba}}})
        games = {}
        for g in json.loads(t)["result"]["response"]["games"]["page"]:
            r = g["game_render_data"]
            tip = int(r["start_time_stamp_utc_millis"])
            if dt.datetime.fromtimestamp(tip / 1000, PT).date() == TARGET:
                games[r["id"]] = (r["away_team"]["abbreviation"], r["home_team"]["abbreviation"], tip)
        CAT = {"1060": "points", "1031": "rebounds", "1058": "assists", "1032": "threes_made", "1033": "pra", "1034": "reb_ast", "1035": "pts_reb", "1036": "pts_ast"}
        out = []
        for gid, (aw, hm, tip) in list(games.items())[:6]:
            for cid, prop in CAT.items():
                st, t = Q.raw(fc, host, {"__object_class_name": "FCM__Skipper_GetCards__Request",
                                         "variables": {"filter": {"league": nba, "games": [gid], "prop_categories": [f"fkey__sk_prop_category__{cid}"]}}})
                try:
                    packs = json.loads(t)["result"]["response"].get("cards_packs") or []
                except Exception:  # noqa: BLE001
                    continue
                for pk in packs:
                    for cd in pk.get("cards") or []:
                        pr = cd.get("player_prop_render_data") or {}
                        if not pr.get("name"):
                            continue
                        for o in (cd.get("betting_options") or {}).get("options") or []:
                            if o.get("is_main_line") and o.get("option_type") == 0 and o.get("status") == 0:
                                tm = (pr.get("team") or {}).get("abbreviation")
                                out.append(leg("fliff", pr["name"], prop, "o", float(o["line"]), tm, hm if tm == aw else aw,
                                               dt.datetime.fromtimestamp(tip / 1000, dt.timezone.utc).isoformat(), None, f"{aw} @ {hm}", gid))
        print(f"[fliff] {len(games)} games, {len(out)} main Over lines", flush=True)
        out.sort(key=lambda l: (PROPS.index(l["prop"]), -l["line"]))
        return build_slips("fliff", out, [2, 3], 5.0, "power")
    except Exception as e:  # noqa: BLE001
        notes.append(f"Fliff board not reachable ({str(e)[:80]})")
        return [], []


def main():
    print(f"PLACE_TEST|target slate {TARGET}", flush=True)
    slips, pool, counts = [], [], {}
    for name, fn in (("prizepicks", prizepicks), ("betr", betr), ("underdog", underdog), ("sleeper", sleeper), ("fliff", fliff)):
        try:
            s, p = fn()
        except Exception as e:  # noqa: BLE001
            notes.append(f"{name}: {str(e)[:100]}"); s, p = [], []
        for x in s:
            x["i"] = len(slips); slips.append(x)
        pool += p
        counts[name] = len(s)
        print(f"PLACE_TEST|{name}: {len(s)} test slips, {len(p)} pool legs", flush=True)
    payload = {"slips": slips, "pool": pool, "note": f"Test slips from the boards for {TARGET} (built {dt.datetime.now(PT):%b %d %I:%M %p} PT).",
               "board_notes": "; ".join(notes) or None, "counts": counts}
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        c.execute("INSERT INTO nba_place.test_payload (slate_date, payload) VALUES (%s, %s::jsonb)", (TARGET, json.dumps(payload)))
        c.commit()
    print(f"PLACE_TEST|stored: {counts} notes: {notes}", flush=True)


if __name__ == "__main__":
    main()
