#!/usr/bin/env python3
"""
RESEARCH X2 - today's PrizePicks payout tables from PrizePicks' own price quote (2026-12-23). READ-ONLY.

Only POST /game_types (a price quote) is used, through the existing quoter classes of nba/pp_payout_map.py; nothing is created,
placed or signed in to. No proxy and no credential is read (the quoter goes direct from the runner). The only write is
nba_research.x2_pp_quote. Sections:
  X2_STD     all-standard 2-6 picks, one player per game (some with Less legs)
  X2_SG      all-standard 2-pick same-game pairs by relation (team/opp, same/opposite direction)
  X2_SGN     all-standard 3-6 picks containing one same-team same-direction pair
  X2_SINGLE  one goblin / demon (More or Less) + one standard from another game -> the leg factor
  X2_ALT     2-6 picks with 1+ goblin / demon from the X2_SINGLE pool
"""
import json
import os
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("PP_MAX_QUOTES", "300")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "primp", "curl_cffi"], check=True)
import psycopg  # noqa: E402
import pp_payout_map as M  # noqa: E402

RUN = os.environ.get("GITHUB_RUN_ID", "local")


def main():
    doc = M.fetch_board(None)
    if not doc:
        print("board unavailable - stop")
        return
    rows = M.parse_board(doc)
    now = datetime.now(timezone.utc)

    def soon(r):
        try:
            t = datetime.fromisoformat(str(r["start"]).replace("Z", "+00:00"))
        except ValueError:
            return False
        return now + timedelta(minutes=30) < t < now + timedelta(hours=30)

    rows = [r for r in rows if soon(r)]
    rng = random.Random(int(os.environ.get("X2_SEED", "20261223")))
    std = [r for r in rows if r["odds"] == "standard"]
    alt = [r for r in rows if r["odds"] in ("goblin", "demon")]
    games = sorted({r["game"] for r in std})
    print(f"board rows next 30h: {len(rows)} std {len(std)} alt {len(alt)} games {len(games)}", flush=True)
    if len(games) < 6:
        print("fewer than 6 games - stop")
        return
    can_under = [r for r in std if r.get("allow") in ("", "under_or_over")]

    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        db.execute("CREATE SCHEMA IF NOT EXISTS nba_research")
        db.execute("""CREATE TABLE IF NOT EXISTS nba_research.x2_pp_quote (id bigserial PRIMARY KEY, quoted_at timestamptz DEFAULT now(),
                      run_id text, section text, note text, n int, status int, power jsonb, flex jsonb, power_adj boolean,
                      flex_adj boolean, legs jsonb, error text)""")
        probe = [(r["id"], "over") for r in M.pick_distinct(std, 2)]
        q = M.make_quoter(None, probe)

        def run(section, legs, note=""):
            rec = q.quote([(l["id"], l["side"]) for l in legs])
            db.execute("""INSERT INTO nba_research.x2_pp_quote (run_id, section, note, n, status, power, flex, power_adj, flex_adj,
                          legs, error) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                       (RUN, section, note, len(legs), rec.get("status"), json.dumps(rec.get("power")), json.dumps(rec.get("flex")),
                        rec.get("power_adj"), rec.get("flex_adj"),
                        json.dumps([dict(l, team=team.get(l["id"])) for l in legs]), rec.get("error")))
            n = str(len(legs))
            print(f"Q|{section}|{note}|n={n}|st={rec.get('status')}|P={(rec.get('power') or {}).get(n)}|"
                  f"F={(rec.get('flex') or {}).get(n)}|adj={rec.get('power_adj')}/{rec.get('flex_adj')}", flush=True)

        team = {r["id"]: r["team"] for r in rows}

        def spread(pool, k, used_games=(), used_players=()):
            p = pool[:]
            rng.shuffle(p)
            return M.pick_distinct(p, k, used_games, used_players)

        try:
            # 1. all-standard, one per game
            for n in range(2, 7):
                for i in range(6):
                    picks = spread(std, n)
                    if len(picks) < n:
                        continue
                    legs = [M.leg(r) for r in picks]
                    if i >= 3:                       # half of them carry Less legs
                        for j, r in enumerate(picks):
                            if r in can_under and (i == 5 or j % 2 == 0):
                                legs[j] = M.leg(r, "under")
                    run("X2_STD", legs, "mixed_side" if i >= 3 else "all_more")

            # 2. same-game 2-picks by relation
            by_game = {}
            for r in std:
                by_game.setdefault(r["game"], []).append(r)
            for rel in ("team", "opp"):
                for sides in (("over", "over"), ("over", "under"), ("under", "under")):
                    cand = []
                    for g, rs in by_game.items():
                        s = rs[:]
                        rng.shuffle(s)
                        got = 0
                        for a in s:
                            for b in s:
                                if got >= 2 or a["player"] == b["player"] or (a["team"] == b["team"]) != (rel == "team"):
                                    continue
                                if (sides[0] == "under" and a not in can_under) or (sides[1] == "under" and b not in can_under):
                                    continue
                                cand.append((a, b))
                                got += 1
                    rng.shuffle(cand)
                    for a, b in cand[:7]:
                        run("X2_SG", [M.leg(a, sides[0]), M.leg(b, sides[1])], f"{rel}_{sides[0]}_{sides[1]}")

            # 3. 3-6 picks containing one same-team same-direction pair
            for n in range(3, 7):
                for i in range(5):
                    g = rng.choice(list(by_game))
                    s = by_game[g][:]
                    rng.shuffle(s)
                    a = s[0]
                    b = next((x for x in s if x["team"] == a["team"] and x["player"] != a["player"]), None)
                    if not b:
                        continue
                    rest = spread(std, n - 2, (g,))
                    run("X2_SGN", [M.leg(a), M.leg(b)] + [M.leg(r) for r in rest], "one_teammate_pair")

            # 4. single alternates -> factor
            pool = []
            gob = [r for r in alt if r["odds"] == "goblin"]
            dem = [r for r in alt if r["odds"] == "demon"]
            for kind, src, side, k in (("gob_more", gob, "over", 16), ("dem_more", dem, "over", 16),
                                       ("gob_less", [r for r in gob if r.get("allow") == "under_or_over"], "under", 6),
                                       ("dem_less", [r for r in dem if r.get("allow") == "under_or_over"], "under", 6)):
                for r in spread(src, len(games)) + spread(src, len(games)):
                    if sum(1 for _, _, kk in pool if kk == kind) >= k or any(r["id"] == x["id"] and side == s for x, s, _ in pool):
                        continue
                    p = spread(std, 1, (r["game"],), (r["player"],))
                    if p:
                        run("X2_SINGLE", [M.leg(p[0]), M.leg(r, side)], kind)
                        pool.append((r, side, kind))

            # 5. multi-pick slips with alternates from that pool
            for n in range(2, 7):
                for i in range(22):
                    n_alt = min(n, (1, 1, 2, 2, 3, n)[i % 6])
                    order = pool[:]
                    rng.shuffle(order)
                    legs, gs, ps = [], set(), set()
                    for r, side, _ in order:
                        if len(legs) >= n_alt:
                            break
                        if r["game"] not in gs and r["player"] not in ps:
                            legs.append(M.leg(r, side))
                            gs.add(r["game"])
                            ps.add(r["player"])
                    legs += [M.leg(r) for r in spread(std, n - len(legs), gs, ps)]
                    if len(legs) == n:
                        run("X2_ALT", legs, f"alts={n_alt}")
        except M.Stop as exc:
            print(f"stopped: {exc}", flush=True)
        c = db.execute("SELECT count(*), count(*) FILTER (WHERE status = 200) FROM nba_research.x2_pp_quote WHERE run_id = %s",
                       (RUN,)).fetchone()
        print(f"DONE run {RUN}: {c[0]} quotes, {c[1]} answered", flush=True)


if __name__ == "__main__":
    main()
