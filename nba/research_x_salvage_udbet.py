#!/usr/bin/env python3
"""RESEARCH: the same original engines on the BET-TIME Underdog legs (nba_research.x_bettime_legs, ok = bettable at the decision window).
Variants: bet (stored score), betpit (pre-tip inputs only). Writes only nba_research.x_salvage_*."""
import os, tempfile, psycopg
import research_x_salvage_udclean as U

def build():
    U.C = C = psycopg.connect(U.URL, autocommit=True); C.execute("SET statement_timeout = 0")
    L = U.q("""select game_date d, player_id::text pid, prop::text prop, line::float8 line, side::text side, mult::float8 mult, won::float8 won, coalesce(voided,false) voided, player
               from nba_research.x_bettime_legs where app='underdog' and ok and game_date>=date '2025-10-01'""")
    U.say("bet-time UD legs", len(L))
    L["pid"] = L.pid.str.replace("nba_", "", regex=False); L["pn"] = L.player.map(U.norm)
    L["p_pit"] = U.pit_probability(L)
    C.execute("drop table if exists nba_research.x_salvage_udbet_pit")
    C.execute("create table nba_research.x_salvage_udbet_pit(d date, pid text, prop text, line double precision, side text, p_pit double precision)")
    U.copy_df("nba_research.x_salvage_udbet_pit", L[["d", "pid", "prop", "line", "side", "p_pit"]].drop_duplicates(["d", "pid", "prop", "line", "side"]))
    C.execute("analyze nba_research.x_salvage_udbet_pit")
    have = set(U.cols_of("nba_research.x_bettime_legs"))
    base = "b.app='underdog' and b.ok and b.game_date>=date '2025-04-07'"
    graded = base + " and not coalesce(b.voided,false) and b.won is not null"
    for short, table, where in (("graded", "nba_research.legs_graded", graded + " and b.game_date<=date '2026-12-16'"),
                                ("live", "nba_research.legs_graded_live", base + " and b.game_date>=date '2026-12-17'"),
                                ("board", "nba_score.board_roi", base)):
        cols = U.cols_of(table); cl = ",".join(f'"{c}"' for c in cols)
        for v in ("bet", "betpit"):
            sel = []
            for c in cols:
                if v == "betpit" and c in ("hit_prob", "hit_rate_est", "hit_rate_d"): e = "m.p_pit"
                elif v == "betpit" and c == "score_certified": e = "100*m.p_pit"
                elif v == "betpit" and c in ("roi", "roi_floor", "score_roi"): e = "m.p_pit*b.mult-1"
                elif c == "breakeven": e = "1.0/nullif(b.mult,0)"
                elif c == "roi": e = "b.hit_rate_est*b.mult-1"
                elif c in have: e = f'b."{c}"'
                else: e = "null"
                sel.append(e)
            t = f"nba_research.x_salvage_ud_{short}_{v}"
            join = " join nba_research.x_salvage_udbet_pit m on m.d=b.game_date and m.pid=replace(b.player_id::text,'nba_','') and m.prop=b.prop::text and m.line=b.line::float8 and m.side=b.side::text" if v == "betpit" else ""
            C.execute(f"drop table if exists {t} cascade"); C.execute(f"create table {t} (like {table} including defaults)")
            C.execute(f"insert into {t} ({cl}) select {','.join(sel)} from nba_research.x_bettime_legs b{join} where {where}")
            C.execute(f"create index on {t}(app, game_date)"); C.execute(f"create index on {t}(game_date, player_id, prop)"); C.execute(f"analyze {t}")
            C.execute(f"create or replace view nba_research.x_salvage_v_{short}_{v} as select {cl} from {table} where app<>'underdog' union all select {cl} from {t}")
            U.say("built", t, C.execute(f"select count(*) from {t}").fetchone()[0])

def main():
    build(); C = U.C
    sitedir = tempfile.mkdtemp(); open(os.path.join(sitedir, "sitecustomize.py"), "w").write(U.SITE)
    C.execute("create table if not exists nba_research.x_salvage_ud_metrics(variant text, setname text, win text, roi double precision, slips int, days int, losing_days int, max_dd double precision)")
    C.execute("delete from nba_research.x_salvage_ud_metrics where variant in ('bet','betpit')")
    variants = ("bet", "betpit")
    for v in variants:
        for name, env in (("struct", dict(PART="struct")), ("roi0", dict(PART="roi", VETO="0", APP="underdog", MODES="STUDY", RUN="fc_roi0")), ("prim", dict(PART="prim", VETO="1", RUN="fc_prim"))):
            U.run_engine(v, name, "research_final_yardstick.py", env, sitedir)
        t = f"nba_research.x_salvage_rg{v}_final_series"
        if C.execute("select to_regclass(%s)::text", (t,)).fetchone()[0] is None: U.say("NO SERIES", t); continue
        for sid, label in U.SETS:
            df = U.q(f"select d, profit, staked, n from {t} where run='fc1' and app='UD' and setid=%s", (sid,))
            if len(df) == 0: U.say(f"MET|{v}|{sid}|none"); continue
            m = U.metrics(df)
            for k in m:
                C.execute("insert into nba_research.x_salvage_ud_metrics values (%s,%s,%s,%s,%s,%s,%s,%s)", (v, label, k, None if m[k][0] != m[k][0] else float(m[k][0]), m[k][1], m[k][2], m[k][3], m[k][4]))
            U.say("MET", v, sid, m)
    for v in variants:
        U.run_engine(v, "p3", "research_x_deep_comp.py", dict(NPLAC=os.environ.get("NPLAC", "1")), sitedir)
        try: U.p3_report(v)
        except Exception as e: U.say("P3 report failed", repr(e)[:500])
    U.say("DONE")

if __name__ == "__main__": main()
