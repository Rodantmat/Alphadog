#!/usr/bin/env python3
"""X2 PUB10 certification of nba/x2_publish_slips.py, DRY only (writes nba_research.x2_pub_dry / _legs, nothing else).
Run: nba-research-run.yml script=research_x2_pub10.py. Output lines start with R|."""
import json, os, sys, time
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ["WRITE"] = "0"
import psycopg
import x2_publish_slips as P

DAILY = ["2026-12-25", "2026-12-26", "2026-12-27"]
MAP8 = {"UV2": "UV2", "UVF4": "UVF4r", "F2": "F2", "F3": "F3", "PP3P": "P5a", "PP4F": "P5b", "S1": "S1"}
G = int(os.environ.get("G", "100"))


def out(*a):
    print("R|" + "|".join(str(x) for x in a), flush=True)


def sig(slips):
    """set of slips, each a set of (player, prop, line, side)."""
    return Counter(frozenset((l["name_key"], l["prop"], round(float(l["line"]), 2), l["side"]) for l in s["legs"]) for s in slips)


def legset(slips):
    return set().union(*sig(slips)) if slips else set()


def view_check(conn):
    """the screen view's own SQL run on the dry table."""
    v = conn.execute("select pg_get_viewdef('nba_score.final_slips_screen'::regclass, true)").fetchone()[0]
    assert "nba_score.final_slips f" in v
    q = v.replace("nba_score.final_slips f", "nba_research.x2_pub_dry f").rstrip().rstrip(";")
    shown = {(str(r[0]), r[1], r[2]) for r in conn.execute(f"select game_date, app, cand from ({q}) z").fetchall()}
    allr = conn.execute("select game_date::text, app, cand, set_name from nba_research.x2_pub_dry").fetchall()
    tot, hid = Counter(), Counter()
    for d, a, c, s in allr:
        tot[s] += 1
        if (d, a, c) not in shown:
            hid[s] += 1
            out("HIDDEN", d, a, c)
    out("VIEW", "rows", dict(tot), "hidden_by_screen_view", dict(hid))


def daily(conn):
    F = P.fw(); days = F.Days()
    import research_x2_slate8 as S8
    import research_x2_slate7 as S7
    for d in DAILY:
        t = time.time()
        built, why, pools = P.build_daily(d, days)
        secs = time.time() - t
        mp = P.Mapper(conn, d)
        rows = mp.rows(built)
        settled = P.settle_rows(conn, d)
        P.write_dry(conn, d, rows, "daily", None, settled)
        out("DAILY", d, "seconds", round(secs), "slips", {k: len(v) for k, v in built.items()}, "missing", why)
        stored = P.stored_port(conn, d)
        for k, s in stored.items():
            b = built.get(k, [])
            out("STORED", d, k, "stored", len(s), "built", len(b), "identical_slips", sig(s) == sig(b), "identical_legs", legset(s) == legset(b),
                "only_stored", sorted(legset(s) - legset(b)), "only_built", sorted(legset(b) - legset(s)))
        picks = {}
        for rid, nk, prop, line, side in conn.execute("select rule_id, name_key, prop, line::float8, side from nba_research.x2_fwd_picks "
                                                      "where game_date=%s and rule_id in ('R65','R79','R80','R81','R82')", (d,)).fetchall():
            picks.setdefault(rid, set()).add((nk, prop, round(line, 2), side))
        for k, rid in (("UV2", "R80"), ("UVF4", "R80"), ("F2", "R65"), ("F3", "R79"), ("S1", "R81"), ("PP3P", "R82"), ("PP4F", "R82")):
            if rid in picks and k in built:
                used = legset(built[k])
                out("PICKS", d, k, rid, "legs_used", len(used), "not_in_tracker_picks", sorted(used - picks[rid]))
        # the same pools through slate8's builder (rank sets must be identical slips; random sets identical legs)
        games = conn.execute("select count(*) from nba_calendar.slate_games where game_date=%s", (d,)).fetchone()[0]
        for k, sname in MAP8.items():
            src = {"UV2": "UV", "UVF4": "UV", "PP3P": "P5a", "PP4F": "P5a"}.get(k, k)
            if src not in pools or k not in built or (k == "F3" and "F2" not in pools):
                continue
            sd = S8.sets()[sname]
            legs = pools[src]
            if k == "F3":
                ex = {l["name_key"] for l in pools["F2"][:10]}
                legs = [l for l in legs if l["name_key"] not in ex]
            L = [S7.Leg(l["app"], d, l["name_key"], l["prop"], l["line"], l["side"], l["mult"], l["team"], l["game"], "N") for l in legs]
            got = S8.build_app(sd.app, [(sname, sd)], d, games, {sd.pool: {d: L}}, np.random.default_rng([7, 0, int(d.replace("-", ""))]), {}, .34, 2)
            s8 = [dict(legs=[dict(name_key=x.nk, prop=x.prop, line=x.line, side=x.side) for x in sl]) for _, sl in got]
            out("SLATE8", d, k, "n", len(s8), "vs", len(built[k]), "identical_slips", sig(s8) == sig(built[k]), "identical_legs", legset(s8) == legset(built[k]))


def hist(conn):
    import research_x2_slate8 as S8
    import research_x2_slate7 as S7
    udv = S8.raw_udv(conn)
    S8.GR.update(S8.raw_grades(conn))
    pools, slate = S8.load("drop", conn, udv)
    days = [d for d in S7.season_days(slate) if d >= "2026-07-01"]
    out("HIST", "days", len(days), days[0], days[-1])
    pub = {}
    for name, js in conn.execute("select data->>'name', data::text from nba_research.x2_slate8_out where section='single' and data->>'mode'='drop' "
                                 "and data->>'era'='today' and data->>'period'='26-27'").fetchall():
        pub[name] = json.loads(js)
    D = S8.sets()
    draw0 = {}
    for key, sname in MAP8.items():
        sd = D[sname]
        nm, Z, slips = S8.run([(sname, sd)], pools, slate, G, days, keep=True)
        before = len(S7.OUT)
        S8.table("single", sname, nm, Z, days, slate, mode="drop")
        mine = [json.loads(j) for s, j in S7.OUT[before:]]
        mine = next((r for r in mine if r.get("period") == "26-27" and r.get("era") == "today"), None)
        # the publisher's own grader on every slip of every draw
        prof, stake, bad, p0, s0 = 0.0, 0.0, 0, 0.0, 0.0
        for g, d, name, app, legs, net in slips:
            st = P.STAKE[app]
            v = P.grade_slip(app, sd.structure, [dict(st=l.st, team=l.team, game=l.game, mult=l.m, side=l.side) for l in legs])
            prof += st * (v - 1); stake += st
            bad += abs(st * (v - 1) - net) > 0.005
            if g == 0:
                p0 += st * (v - 1); s0 += st
                draw0.setdefault((key, d), []).append(legs)
        p = pub.get(sname, {})
        out("ROI", key, "published_roi", round(100 * p.get("roi", float("nan")), 3), "published_profit", p.get("profit"), "published_slips", p.get("slips"),
            "rerun_roi", round(100 * mine["roi"], 3), "rerun_profit", mine["profit"], "rerun_slips", mine["slips"],
            "pubgrader_roi", round(100 * prof / stake, 3), "pubgrader_profit_mean", round(prof / G, 4), "slips_graded", len(slips),
            "slip_mismatch", bad, "draw0_roi", round(100 * p0 / s0, 2), "draw0_profit", round(p0, 2), "draw0_stake", s0)
    # 10 earlier dates spread over the season: through the publisher's mapping into the dry table
    full = sorted(d for d in days if d >= "2026-10-20" and sum((k, d) in draw0 for k in MAP8) >= 5)
    pick = [full[int(round(i * (len(full) - 1) / 9))] for i in range(10)]
    for d in pick:
        mp = P.Mapper(conn, d)
        built = {}
        for key, sname in MAP8.items():
            sd = D[sname]
            if (key, d) in draw0:
                built[key] = [dict(app=sd.app, structure=sd.structure, legs=[P.as_dict(l) for l in sl]) for sl in draw0[(key, d)]]
        rows = mp.rows(built)
        P.write_dry(conn, d, rows, "hist", None, P.settle_rows(conn, d))
        # round trip: stored x2 keys of the dry rows against slate8's slips
        back = {}
        for cand, sn, nk, prop, line, side in conn.execute("select cand, set_name, name_key, x2_prop, line::float8, side from "
                                                           "nba_research.x2_pub_dry_legs where game_date=%s", (d,)).fetchall():
            back.setdefault((sn, cand), set()).add((nk, prop, round(line, 2), side))
        for key in built:
            a = Counter(frozenset(v) for (sn, _), v in back.items() if sn == key)
            b = Counter(frozenset((l.nk, l.prop, round(l.line, 2), l.side) for l in sl) for sl in draw0[(key, d)])
            nulls = Counter(f for r in rows if r["set_name"] == key for o in r["legs"] for f in ("pid", "player", "team", "event_id", "hre") if o.get(f) is None)
            legsn = sum(len(r["legs"]) for r in rows if r["set_name"] == key)
            out("REPLAY", d, key, "slips", len(built[key]), "identical_to_slate8", a == b, "legs", legsn, "nulls", dict(nulls))
    got = conn.execute("select set_name, src, count(*), count(*) filter (where status='graded'), round(sum(stake*profit)::numeric,2), sum(stake) filter "
                       "(where status='graded') from nba_research.x2_pub_dry group by 1,2 order by 1,2").fetchall()
    for r in got:
        out("DRYTABLE", *r)


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    conn.execute("SET max_parallel_workers_per_gather = 0")
    for s in P.DDL:
        conn.execute(s)
    for part, fn in (("daily", daily), ("hist", hist), ("view", view_check)):
        if part in os.environ.get("PARTS", "daily,hist,view").split(","):
            try:
                fn(conn)
            except Exception as e:
                import traceback
                traceback.print_exc()
                out("FAILED", part, f"{type(e).__name__}: {e}"[:300])
    # nulls of the daily rows
    for r in conn.execute("select l.set_name, count(*), count(*) filter (where l.player_id is null), count(*) filter (where l.team is null), "
                          "count(*) filter (where l.event_id is null), count(*) filter (where l.settle is null) from nba_research.x2_pub_dry_legs l "
                          "where l.src='daily' group by 1 order by 1").fetchall():
        out("DAILYNULLS", "set,legs,no_pid,no_team,no_event,no_settle", *r)
    out("DONE")


if __name__ == "__main__":
    main()
