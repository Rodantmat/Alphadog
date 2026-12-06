#!/usr/bin/env python3
"""PLACEMENT PAGE - TEST SLIPS (owner 2026-12-05 20:18 PT: "get the apps current board and use the legs for tomorrow games, create a second page,
this one to be temporary to test if all these work"; 21:39 PT: "put some under ... mixed prop lines and directions for all apps, 3 different slip sizes
for each"). Pulls each app's CURRENT board with the existing scrapers into a scratch folder (nothing is committed, no production board file or table
is touched), picks plain legs from the target slate's games (default: tomorrow, PT) and builds a 2-, 3- and 4-pick test slip per app - mixed props,
Over AND Under in every slip - plus a leg bank, in the SAME leg shape as the main UI's slips (so its live check, payout math and save logic apply).
The three slips carry the three leg-gone rules (2-pick DROP, 3-pick SHRINK, 4-pick SUB). Writes ONE row to nba_place.test_payload - nothing else.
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


SEQ = [0]


def leg(app, player, prop, side, line, team=None, opp=None, tip=None, ids=None, game=None, gid=None, factor=1.0, pid=None):
    """one leg in the SAME shape as the main UI's slip legs (what its live check, payout math and save route read)"""
    SEQ[0] += 1
    sd = "less" if side == "u" else "more"   # 2026-12-06: the main UI's own words (more/less) - livecheck's Sleeper re-resolve reads "less", so "under" turned Unders into Overs
    return {"board_row_id": f"{TARGET}~test~{app}~{SEQ[0]}", "source_key": app, "player_name": player, "player_id": str(pid or player), "mlb_player_id": str(pid or player),
            "canonical_prop_key": prop, "prop_label": prop, "line_value": float(line), "selected_side": sd, "line_type": "regular", "is_goblin": 0, "is_demon": 0,
            "leg_factor": float(factor or 1.0), "team_abbr": team, "opponent_abbr": opp, "team_id": team, "game_pk": str(gid) if gid else None, "game_label": game,
            "official_game_time_utc": tip, "link": {"ids": ids, "tip_utc": tip, "side": side, "line": float(line)},
            "hit_probability_0_100": 57.0, "edge_0_100": round(5 + (SEQ[0] * 7919 % 100) / 20, 2)}


CAP = {"prizepicks": 2, "sleeper": 2, "betr": 2, "underdog": 1, "fliff": 1}
RULE = {"sub": "H_TEST_sub", "shrink": "H_S7_test", "drop": "H_S9_test"}   # the strategy name carries the leg-gone rule (LEG_GONE_RULE: S7 shrink, S9 drop)
LBL = {("prizepicks", "power"): "Power", ("prizepicks", "flex"): "Flex", ("underdog", "power"): "Standard", ("underdog", "flex"): "Flex", ("sleeper", "power"): "Power",
       ("sleeper", "flex"): "Flex", ("betr", "power"): "Perfect", ("betr", "flex"): "Dynamic", ("fliff", "power"): "Max"}


def mix(legs):
    """round-robin across props, so every slip mixes prop types"""
    by = {}
    for l in legs:
        by.setdefault(l["canonical_prop_key"], []).append(l)
    out = []
    while any(by.values()):
        for p in PROPS:
            if by.get(p):
                out.append(by[p].pop(0))
    return out


def build_slips(app, legs, plan, stake):
    """plan = [(size, mode, rule)]: slips mixing props and BOTH directions (each slip holds an Over and an Under), different players,
    each slip from >= 2 teams, the app's per-game cap; the rest is the leg bank (both sides) the subs come from"""
    legs = mix(legs)
    slips, used = [], set()
    gk = lambda l: l["game_pk"] or "-".join(sorted([str(l["team_abbr"]), str(l["opponent_abbr"])]))
    for size, mode, rule in plan:
        pick, games, teams = [], {}, set()
        for want in ["over", "under"] * 6:
            for l in legs:
                if len(pick) == size:
                    break
                if l["selected_side"] != want or l["player_name"] in used or games.get(gk(l), 0) >= CAP[app] or any(x["player_name"] == l["player_name"] for x in pick):
                    continue
                if len(pick) == size - 1 and teams == {l["team_abbr"]}:
                    continue   # the last pick must bring a second team
                pick.append(l); games[gk(l)] = games.get(gk(l), 0) + 1; teams.add(l["team_abbr"])
                break
            if len(pick) == size:
                break
        if len(pick) == size and len(teams) >= 2:
            used.update(x["player_name"] for x in pick)
            lab = f"{size}-pick {LBL[(app, mode)]}"
            slips.append({"source_key": app, "entry_mode": mode, "slip_size": size, "slip_type": f"{size}-pick", "structure_label": lab,
                          "track_label": f"TEST - if a leg is gone: {rule.upper()}", "strategy": RULE[rule], "play_usd": stake,
                          "stake_label": f"TEST - play ${stake:.2f}", "next_ranked": [], "legs": pick})
        else:
            notes.append(f"{app}: not enough legs for a {size}-pick")
    rest = [l for l in legs if l["player_name"] not in used][:40]
    return slips, rest


def sides(l_over, l_under, i):
    """alternate Over / Under down the list, using the side the app offers"""
    if i % 2 and l_under is not None:
        return l_under
    return l_over if l_over is not None else l_under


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
        pid = ((p.get("relationships") or {}).get("new_player") or {}).get("data", {}).get("id")
        pl = players.get(pid, {})
        if not pl or pl.get("combo") or "+" in str(pl.get("name", "")):
            continue
        side = "u" if len(out) % 2 else "o"   # a standard PrizePicks line takes both More and Less
        tm, op = pl.get("team"), a.get("description")
        out.append(leg("prizepicks", pl.get("display_name") or pl.get("name"), prop, side, a["line_score"], tm, op, a.get("start_time"),
                       {"projection_id": str(p["id"]), "odds_type": "standard"}, f"{tm} vs {op}", a.get("game_id"), 1.0, pid))
    return build_slips("prizepicks", out, [(2, "power", "drop"), (3, "flex", "shrink"), (4, "power", "sub")], 1.0)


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
        if not prop or l.get("alt") or l.get("promo") or l.get("line_type") != "normal" or str(l.get("game_date")) != TARGET.isoformat() or l.get("game_status") != "pre_game":
            continue
        g = games.get(str(l.get("game_id"))) or {}
        opp = g.get("home") if g.get("away") == l.get("team") else g.get("away")
        mk = lambda sd, lid, m: leg("sleeper", l["player"], prop, sd, l["line"], l.get("team"), opp, g.get("start_time"), {"line_id": str(lid)},
                                    f"{g.get('away')} @ {g.get('home')}", l.get("game_id"), m, l.get("player_id"))
        o = mk("o", l["over_line_id"], l.get("over_multiplier")) if l.get("over_status") == "active" and l.get("over_line_id") and l.get("over_multiplier") else None
        u = mk("u", l["under_line_id"], l.get("under_multiplier")) if l.get("under_status") == "active" and l.get("under_line_id") and l.get("under_multiplier") else None
        x = sides(o, u, len(out))
        if x:
            out.append(x)
    return build_slips("sleeper", out, [(2, "power", "drop"), (3, "flex", "shrink"), (4, "power", "sub")], 1.0)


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
        if pt_date(l.get("game_start")) != TARGET or l.get("line") is None:
            continue
        gt = str(l.get("game_title") or "")
        teams = [t.strip() for t in gt.replace(" vs ", " @ ").split(" @ ")]
        opp = next((t for t in teams if t and t != l.get("team")), None)
        mk = lambda sd, m: leg("underdog", l["player"], prop, sd, float(l["line"]), l.get("team"), opp, l.get("game_start"), None, gt, l.get("game_id"), m, l.get("player_id"))
        o = mk("o", l.get("higher_payout_modifier")) if l.get("higher_status") == "active" and l.get("higher_payout_modifier") else None
        u = mk("u", l.get("lower_payout_modifier")) if l.get("lower_status") == "active" and l.get("lower_payout_modifier") else None
        x = sides(o, u, len(out))
        if x:
            out.append(x)
    return build_slips("underdog", out, [(2, "power", "drop"), (3, "flex", "shrink"), (4, "power", "sub")], 1.0)


def betr():
    if run("betr_board_direct.py", {"BETR_OUT_DIR": str(TMP), "BETR_LEAGUE": "NBA"}) != 0 and not (TMP / "betr_nba_current.json").exists():
        notes.append("Betr board not reachable"); return [], []
    d = json.loads((TMP / "betr_nba_current.json").read_text())
    S = {"POINTS": "points", "REBOUNDS": "rebounds", "ASSISTS": "assists", "THREE_POINTERS_MADE": "threes_made", "POINTS_REBOUNDS_ASSISTS": "pra", "POINTS_REBOUNDS": "pts_reb",
         "POINTS_ASSISTS": "pts_ast", "ASSISTS_REBOUNDS": "reb_ast", "REBOUNDS_ASSISTS": "reb_ast"}
    out = []
    for l in d.get("legs", []):
        prop = S.get(str(l.get("stat")))
        if not prop or l.get("alt") or l.get("tier") != "REGULAR" or l.get("status") != "OPENED" or pt_date(l.get("start_time")) != TARGET:
            continue
        ids = {"player_id": l["player_id"], "event_id": l["event_id"], "stat": l["stat"], "tier": "REGULAR"}
        mk = lambda sd: leg("betr", l["player"], prop, sd, l["line"], l.get("team"), None, l.get("start_time"), ids, None, l.get("event_id"), 1.0, l["player_id"])
        x = sides(mk("o") if l.get("over") else None, mk("u") if l.get("under") else None, len(out))
        if x:
            out.append(x)
    return build_slips("betr", out, [(2, "power", "drop"), (3, "flex", "shrink"), (4, "power", "sub")], 1.0)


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
        for gid, (aw, hm, tip) in list(games.items())[:8]:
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
                        tm = (pr.get("team") or {}).get("abbreviation")
                        opt = {}
                        for o in (cd.get("betting_options") or {}).get("options") or []:
                            if o.get("is_main_line") and o.get("option_type") in (0, 1) and o.get("status") == 0 and o.get("eu_odds"):
                                opt[o["option_type"]] = o
                        mk = lambda sd, o: leg("fliff", pr["name"], prop, sd, float(o["line"]), tm, hm if tm == aw else aw,
                                               dt.datetime.fromtimestamp(tip / 1000, dt.timezone.utc).isoformat(), None, f"{aw} @ {hm}", gid, float(o["eu_odds"]))
                        x = sides(mk("o", opt[0]) if 0 in opt else None, mk("u", opt[1]) if 1 in opt else None, len(out))
                        if x:
                            out.append(x)
        print(f"[fliff] {len(games)} games, {len(out)} main lines", flush=True)
        return build_slips("fliff", out, [(2, "power", "drop"), (3, "power", "shrink"), (4, "power", "sub")], 5.0)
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
        slips += s
        pool += p
        counts[name] = len(s)
        print(f"PLACE_TEST|{name}: {len(s)} test slips, {len(p)} pool legs", flush=True)
    payload = {"slips": slips, "pool": pool, "note": f"Test slips from the boards for {TARGET} (built {dt.datetime.now(PT):%b %d %I:%M %p} PT).",
               "board_notes": "; ".join(notes) or None, "counts": counts,
               "max_per_game": CAP}
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        c.execute("INSERT INTO nba_place.test_payload (slate_date, payload) VALUES (%s, %s::jsonb)", (TARGET, json.dumps(payload)))
        c.commit()
    print(f"PLACE_TEST|stored: {counts} notes: {notes}", flush=True)


if __name__ == "__main__":
    main()
