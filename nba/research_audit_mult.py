#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 0 MULTIPLIER / GOBLIN AUDIT (owner directive 2026-12-17).
Per app / line_type / side / season: leg counts, mult distribution (min, p10, median, p90, max), share of legs whose mult is off the app's usual ladder.
Then PP goblin/demon legs by side and mult band: hit rate, implied hit rate (1/mult), ROI, and whether the SAME player+prop+day also has a regular PP leg
(any line, same side) and a leg on another app (a real counterpart). Legs with no counterpart anywhere and mult >= 1.6 are flagged 'orphan' (suspect synthetic).
Reads nba_research.legs_graded only. Prints AM| lines.
"""
import os, time
import psycopg
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
def season_case():
    return "CASE WHEN game_date < DATE '2025-07-01' THEN '24-25' WHEN game_date < DATE '2026-07-01' THEN '25-26' ELSE '26-27' END"
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); conn.execute("SET max_parallel_workers_per_gather = 0")
    log("A: mult distribution per app/line_type/side/season")
    q = f"""SELECT app, line_type, side, {season_case()} AS s, count(*) n,
              min(mult), percentile_cont(0.1) WITHIN GROUP (ORDER BY mult), percentile_cont(0.5) WITHIN GROUP (ORDER BY mult),
              percentile_cont(0.9) WITHIN GROUP (ORDER BY mult), max(mult), avg(won::float8), avg(won::float8 * mult - 1)
            FROM nba_research.legs_graded GROUP BY 1,2,3,4 ORDER BY 1,2,3,4"""
    for r in conn.execute(q).fetchall():
        app, lt, sd, s, n, mn, p10, med, p90, mx, hit, roi = r
        print(f"AM|dist|{app}|{lt}|{sd}|{s}|n={n}|mult min={mn:.2f} p10={p10:.2f} med={med:.2f} p90={p90:.2f} max={mx:.2f}|hit={100*hit:.1f}%|roi={100*roi:+.1f}%", flush=True)
    log("B: PP goblin/demon by side and mult band")
    q = """SELECT line_type, side, width_bucket(mult, ARRAY[1.0,1.3,1.6,2.0,2.5,3.0]::float8[]) b, count(*) n, avg(1.0/mult), avg(won::float8), avg(won::float8*mult-1), min(mult), max(mult)
           FROM nba_research.legs_graded WHERE app='prizepicks' AND line_type IN ('goblin','demon') GROUP BY 1,2,3 ORDER BY 1,2,3"""
    for r in conn.execute(q).fetchall():
        lt, sd, b, n, imp, hit, roi, mn, mx = r
        print(f"AM|ppband|{lt}|{sd}|bucket{b}|n={n}|mult {mn:.2f}-{mx:.2f}|implied={100*imp:.1f}%|hit={100*hit:.1f}%|roi={100*roi:+.1f}%", flush=True)
    log("C: PP goblin/demon counterpart check (mult >= 1.6)")
    q = """WITH g AS (SELECT game_date, player_id, prop, side, line_type, line, mult, won FROM nba_research.legs_graded
                    WHERE app='prizepicks' AND line_type IN ('goblin','demon') AND mult >= 1.6),
           reg AS (SELECT DISTINCT game_date, player_id, prop, side FROM nba_research.legs_graded WHERE app='prizepicks' AND line_type='regular'),
           oth AS (SELECT DISTINCT game_date, player_id, prop, side FROM nba_research.legs_graded WHERE app<>'prizepicks')
           SELECT g.line_type, g.side, (reg.player_id IS NOT NULL) AS has_reg, (oth.player_id IS NOT NULL) AS has_other, count(*) n,
                  avg(g.mult), avg(g.won::float8), avg(g.won::float8*g.mult-1)
           FROM g LEFT JOIN reg USING (game_date, player_id, prop, side) LEFT JOIN oth USING (game_date, player_id, prop, side)
           GROUP BY 1,2,3,4 ORDER BY 1,2,3,4"""
    for r in conn.execute(q).fetchall():
        lt, sd, hr, ho, n, m, hit, roi = r
        print(f"AM|counterpart|{lt}|{sd}|pp_regular_same_side={hr}|other_app={ho}|n={n}|mult={m:.2f}|hit={100*hit:.1f}%|roi={100*roi:+.1f}%", flush=True)
    log("D: goblin Under mult >= 1.6 per month (is it a pricing regime or a data artifact)")
    q = """SELECT to_char(game_date,'YYYY-MM') m, count(*) n, avg(mult), avg(won::float8), avg(won::float8*mult-1)
           FROM nba_research.legs_graded WHERE app='prizepicks' AND line_type='goblin' AND side='Under' AND mult >= 1.6 GROUP BY 1 ORDER BY 1"""
    for r in conn.execute(q).fetchall():
        m, n, mu, hit, roi = r
        print(f"AM|gobunder_month|{m}|n={n}|mult={mu:.2f}|hit={100*hit:.1f}%|roi={100*roi:+.1f}%", flush=True)
    log("done")
if __name__ == "__main__": main()
