"""LL5 measurement: per-season log-loss delta (x1e-4, negative = better) of stored final_hp_v2 (post-LL5) vs final_hp_v2_prepr (pre-LL5), ladder_offset=0, per prop/side.
Prints PRM|prop|side|24-25=..|25-26=..|26-27=..|n=..|ALLNEG/mixed."""
import os, time, psycopg
KEYS = [("threes_made", "Over"), ("threes_made", "Under"), ("stocks", "Over"), ("double_double", "Over"), ("double_double", "Under"),
        ("fta", "Over"), ("oreb", "Under"), ("personal_fouls", "Over"), ("personal_fouls", "Under"), ("fantasy_score", "Over"),
        ("blocks", "Over"), ("blocks", "Under"), ("steals", "Over"), ("steals", "Under"), ("turnovers", "Over"), ("fg3a", "Over"), ("fg3a", "Under")]
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
SQL = """with j as (select case when a.game_date<'2025-09-01' then 's1' when a.game_date<'2026-09-01' then 's2' else 's3' end s, t.won::int y,
 greatest(least(b.final_hp,0.9999),0.0001) pb, greatest(least(a.final_hp,0.9999),0.0001) pa
 from nba_score.final_hp_v2 a join nba_score.final_hp_v2_prepr b using (game_date,player_id,prop,line,side,ladder_offset)
 join nba_score.cal_truth t on t.game_date=a.game_date and t.player_id=a.player_id and t.prop=a.prop and t.line=a.line and t.side=a.side
 where a.prop=%s and a.side=%s and a.ladder_offset=0)
 select s, count(*), (avg(-(y*ln(pa)+(1-y)*ln(1-pa))) - avg(-(y*ln(pb)+(1-y)*ln(1-pb))))*10000, sum((pa<>pb)::int) from j group by 1 order by 1"""
for prop, side in KEYS:
    t0 = time.time()
    with conn.cursor() as cur:
        cur.execute(SQL, (prop, side))
        rows = {r[0]: r for r in cur.fetchall()}
    vals = {k: (float(rows[k][2]) if k in rows else None) for k in ("s1", "s2", "s3")}
    have = [v for v in vals.values() if v is not None]
    tag = "ALLNEG" if have and all(v < 0 for v in have) else "mixed"
    f = lambda v: "None" if v is None else "%+.2f" % v
    n = sum(int(r[1]) for r in rows.values()); ch = sum(int(r[3]) for r in rows.values())
    print("PRM|%s|%s|24-25=%s|25-26=%s|26-27=%s|n=%d|changed=%d|%s|%ds" % (prop, side, f(vals["s1"]), f(vals["s2"]), f(vals["s3"]), n, ch, tag, time.time() - t0), flush=True)
print("PRM|DONE")
