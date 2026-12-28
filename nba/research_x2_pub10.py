#!/usr/bin/env python3
"""X2 PUB10 certification of nba/x2_publish_slips.py, DRY only (writes nba_research.x2_pub_dry / _legs, nothing else).
Run: nba-research-run.yml script=research_x2_pub10.py. Output lines start with R|.
env: PARTS (default hist; daily REWRITES the x2_pub_dry rows of DAILY, which research_x2_pubrehearse.py compares with),
HIST_DATES=d1,d2 (default 10 slate days spread over 2026-10-20..2026-12-22), HIST_FULL=1 (also the whole-history ROI replay).
hist reads day by day: the month-sized Underdog extract of slate8 ran into the statement timeout."""
import json, os, re, sys, time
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


# slate8's SQL_UDV for ONE date: each large table is cut to the date before the join
SQL_UDV_DAY = """WITH l AS MATERIALIZED (SELECT game_date,name_key,prop,line,side,mult,team,game_id FROM nba_research.x2_legs WHERE app='underdog' AND side='U'
 AND game_date='{d}' AND playable IS NOT FALSE AND is_alt IS NOT TRUE AND line_type IN ('regular','lower_payout','higher_payout')
 AND line>0 AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE))),
s AS MATERIALIZED (SELECT game_date,name_key,prop,line,side,status,combo_status FROM nba_research.x2_settle_legs WHERE app='underdog' AND game_date='{d}'),
f AS MATERIALIZED (SELECT game_date,nk_id,prop_id,line,side,p_win FROM nba_research.x2_final2_scores WHERE app=1 AND game_date='{d}')
SELECT concat_ws('|',l.game_date,l.name_key,l.prop,l.line,coalesce(l.mult,1),coalesce(l.team,''),coalesce(l.game_id,''),coalesce(s.combo_status,s.status),coalesce(round(f.p_win::numeric,6)::text,''))
 FROM l JOIN s ON s.game_date=l.game_date AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
 JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key JOIN nba_research.x2_final2_props p ON p.prop=l.prop
 JOIN f ON f.game_date=l.game_date AND f.nk_id=n.nk_id AND f.prop_id=p.prop_id AND f.line=l.line AND f.side=l.side"""
NEEDED = ("slate", "disc", "fs", "flfav", "anchor")      # the slate7 extracts behind the seven published sets (UV comes from raw_udv)


def udv_rows(conn, S8, dates):
    out_ = []
    for n, d in enumerate(dates, 1):
        out_ += [x.split("|") for x in S8.read_lines(conn, SQL_UDV_DAY.format(d=d))]
        if n % 25 == 0 or n == len(dates):
            S8.log("udv days", n, "of", len(dates), "rows", len(out_))
    return out_


def all_udv_dates(conn, S8):
    ds = [str(r[0]) for r in conn.execute("SELECT DISTINCT game_date FROM nba_research.x2_legs WHERE app='underdog' AND game_date>='2024-10-01' "
                                          "ORDER BY 1").fetchall()]
    return [d for d in ds if any(a <= d < b for a, b in S8.month_starts())]


def restrict(S7, S8, dates):
    """cut slate7's extracts to these dates (slips of a date depend only on that date's legs)."""
    assert all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in dates)
    ds = "(" + ",".join(f"'{d}'" for d in dates) + ")"
    edits = {"slate": [("AND game_date<=", f"AND game_date IN {ds} AND game_date<=")],
             "disc": [("WHERE app NOT IN", f"WHERE game_date IN {ds} AND app NOT IN"), ("WHERE app='prizepicks'", f"WHERE game_date IN {ds} AND app='prizepicks'")],
             "fs": [("WHERE f.variant IN", f"WHERE f.d IN {ds} AND f.variant IN")],
             "flfav": [("WHERE l.game_date>=", f"WHERE l.game_date IN {ds} AND s.game_date IN {ds} AND l.game_date>=")],
             "anchor": [("x2_online7_pp WHERE game_date<=", f"x2_online7_pp WHERE game_date IN {ds} AND game_date<=")]}
    for key, pairs in edits.items():
        with_, cols = S7.QUERIES[key]
        for a, b in pairs:
            assert with_.count(a) == 1, (key, a)
            with_ = with_.replace(a, b)
        S7.QUERIES[key] = (with_, cols)
    real = S8._extract
    S8._extract = lambda key, c: real(key, c) if key in NEEDED else []


def pick_dates(conn):
    env = os.environ.get("HIST_DATES")
    if env:
        return env.split(",")
    ds = [str(r[0]) for r in conn.execute("SELECT game_date FROM nba_calendar.games WHERE game_date BETWEEN '2026-10-20' AND '2026-12-22' "
                                          "GROUP BY 1 HAVING count(*) >= 3 ORDER BY 1").fetchall()]
    return sorted({ds[int(round(i * (len(ds) - 1) / 9))] for i in range(10)})


def daily(conn):
    F = P.fw(); days = F.Days()
    import research_x2_slate8 as S8
    import research_x2_slate7 as S7
    for d in DAILY:
        t = time.time()
        built, why, pools = P.build_daily(d, days)
        secs = time.time() - t
        mp = P.Mapper(conn, d)
        rows = P.profiles(mp.rows(built))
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


def hist_full(conn, S7, S8, pools, slate, days):
    """the whole-history replay: slate8 rerun against the published ROI, and the publisher's own grader on every slip."""
    out("HIST", "days", len(days), days[0], days[-1])
    pub = {}
    for name, js in conn.execute("select data->>'name', data::text from nba_research.x2_slate8_out where section='single' and data->>'mode'='drop' "
                                 "and data->>'era'='today' and data->>'period'='26-27'").fetchall():
        pub[name] = json.loads(js)
    D = S8.sets()
    for key, sname in MAP8.items():
        sd = D[sname]
        nm, Z, slips = S8.run([(sname, sd)], pools, slate, G, days, keep=True)
        before = len(S7.OUT)
        S8.table("single", sname, nm, Z, days, slate, mode="drop")
        mine = [json.loads(j) for s, j in S7.OUT[before:]]
        mine = next((r for r in mine if r.get("period") == "26-27" and r.get("era") == "today"), None)
        prof, stake, bad = 0.0, 0.0, 0
        for g, d, name, app, legs, net in slips:
            st = S7.STAKE[app]
            v = P.grade_slip(app, sd.structure, [dict(st=l.st, team=l.team, game=l.game, mult=l.m, side=l.side) for l in legs])
            prof += st * (v - 1); stake += st
            bad += abs(st * (v - 1) - net) > 0.005
        p = pub.get(sname, {})
        out("ROI", key, "published_roi", round(100 * p.get("roi", float("nan")), 3), "published_profit", p.get("profit"), "published_slips", p.get("slips"),
            "rerun_roi", round(100 * mine["roi"], 3), "rerun_profit", mine["profit"], "rerun_slips", mine["slips"],
            "pubgrader_roi", round(100 * prof / stake, 3), "slips_graded", len(slips), "slip_mismatch", bad)


def hist(conn):
    """slate8's slips of the picked dates (its own draw 0) through the publisher's mapping into the dry table, then compared."""
    import research_x2_slate8 as S8
    import research_x2_slate7 as S7
    full = os.environ.get("HIST_FULL") == "1"
    pick = pick_dates(conn)
    t = time.time()
    if not full:
        restrict(S7, S8, pick)
    udv = udv_rows(conn, S8, all_udv_dates(conn, S8) if full else pick)
    S8.GR.update(S8.raw_grades(conn))
    pools, slate = S8.load("drop", conn, udv)
    out("SECONDS", "hist_extracts", round(time.time() - t))
    if full:
        hist_full(conn, S7, S8, pools, slate, [d for d in S7.season_days(slate) if d >= "2026-07-01"])
    D = S8.sets()
    total = Counter()
    for d in pick:
        t = time.time()
        drawn = {}
        for key, sname in MAP8.items():
            sd = D[sname]
            _, _, slips = S8.run([(sname, sd)], pools, slate, 1, [d], keep=True)
            if slips:
                drawn[key] = [(legs, net / S7.STAKE[app]) for _, _, _, app, legs, net in slips]
        mp = P.Mapper(conn, d)
        built = {key: [dict(app=D[MAP8[key]].app, structure=D[MAP8[key]].structure, legs=[P.as_dict(l) for l in legs]) for legs, _ in v]
                 for key, v in drawn.items()}
        rows = P.profiles(mp.rows(built))
        settled = P.settle_rows(conn, d)
        P.write_dry(conn, d, rows, "hist", None, settled)
        for key in MAP8:
            if key not in drawn:
                out("REPLAY", d, key, "no slip in slate8")
                continue
            mine = {r["cand"]: r for r in rows if r["set_name"] == key}
            same_legs = same_grade = 0
            nulls = Counter()
            for i, (legs, net) in enumerate(drawn[key], 1):
                r = mine.get(f"{P.SETS[key][1]}_{i}")
                if r is None:
                    continue                          # refused by the publisher's guard: the "skipped" line says why
                same_legs += {(o["nk"], o["x2prop"], round(o["line"], 2), o["side"][0]) for o in r["legs"]} == {(l.nk, l.prop, round(l.line, 2), l.side) for l in legs}
                status, _h, _v, profit = P.grade_row(r, settled)
                same_grade += status == "graded" and abs(profit - net) < 0.005
                nulls.update(f for o in r["legs"] for f in ("pid", "player", "team", "event_id", "hre") if o.get(f) is None)
            total.update(slips=len(drawn[key]), published=len(mine), same_legs=same_legs, same_profit=same_grade)
            out("REPLAY", d, key, "slate8_slips", len(drawn[key]), "published", len(mine), "same_legs", same_legs, "same_profit", same_grade,
                "nulls", dict(nulls))
        out("SECONDS", "hist", d, round(time.time() - t, 1))
    out("HISTTOTAL", "dates", len(pick), dict(total))


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    conn.execute("SET max_parallel_workers_per_gather = 0")
    for s in P.DDL:
        conn.execute(s)
    for part, fn in (("daily", daily), ("hist", hist), ("view", view_check)):
        if part in os.environ.get("PARTS", "hist").split(","):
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
