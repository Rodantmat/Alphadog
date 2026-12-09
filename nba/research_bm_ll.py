"""Per prop x season log-loss of nba_score.final_hp_v2.final_hp (both sides) against cal_truth, stored in nba_score.bm_ll_snapshot(tag, prop, season, n, ll) for pre/post comparison of a layer.
env BM_TAG (required, e.g. pre_ll0 / post_ll0), BM_PROPS (default all 15). Prints BML2|tag|prop|24-25 ll n|25-26 ..|26-27 ..; with BM_CMP=tagA:tagB prints deltas x1e-4 (B-A), negative = B better."""
import os, time, psycopg
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
PROPS = os.environ.get("BM_PROPS", "points,rebounds,assists,threes_made,blocks,steals,turnovers,fga,fg3a,ftm,personal_fouls,fgm,fta,oreb,dreb").split(",")
CMP = os.environ.get("BM_CMP")
cc = conn.cursor()
cc.execute("CREATE TABLE IF NOT EXISTS nba_score.bm_ll_snapshot (tag text, prop text, season text, n bigint, ll float8, PRIMARY KEY (tag, prop, season))")
if CMP:
    a, b = CMP.split(":")
    cc.execute("select x.prop, x.season, x.n, y.n, (y.ll-x.ll)*1e4 from nba_score.bm_ll_snapshot x join nba_score.bm_ll_snapshot y on x.prop=y.prop and x.season=y.season where x.tag=%s and y.tag=%s order by 1,2", (a, b))
    cur = None; row = {}
    for p, s, n0, n1, d in cc.fetchall(): row.setdefault(p, {})[s] = (d, n0, n1)
    for p, r in row.items():
        v = [r[s][0] for s in ("24-25", "25-26", "26-27") if s in r]
        print("BML2|CMP|%s|%s|%s" % (p, "|".join("%s=%+.2f(n%d/%d)" % (s, r[s][0], r[s][1], r[s][2]) for s in ("24-25", "25-26", "26-27") if s in r), "ALLNEG" if v and max(v) < 0 else "mixed"), flush=True)
    print("BML2|DONE"); raise SystemExit(0)
TAG = os.environ["BM_TAG"]
for prop in PROPS:
    t0 = time.time()
    cc.execute("""select case when f.game_date<'2025-09-01' then '24-25' when f.game_date<'2026-09-01' then '25-26' else '26-27' end s, count(*), avg(-(t.won*ln(greatest(least(f.final_hp,0.9999),0.0001))+(1-t.won)*ln(1-greatest(least(f.final_hp,0.9999),0.0001))))::float
                 from nba_score.final_hp_v2 f join nba_score.cal_truth t on t.game_date=f.game_date and t.player_id=f.player_id and t.prop=f.prop and t.line=f.line and t.side=f.side
                 where f.prop=%s and f.final_hp is not null group by 1 order by 1""", (prop,))
    rows = cc.fetchall()
    for s, n, ll in rows:
        cc.execute("INSERT INTO nba_score.bm_ll_snapshot VALUES (%s,%s,%s,%s,%s) ON CONFLICT (tag,prop,season) DO UPDATE SET n=EXCLUDED.n, ll=EXCLUDED.ll", (TAG, prop, s, n, ll))
    print("BML2|%s|%s|%s|%ds" % (TAG, prop, "|".join("%s ll=%.5f n=%d" % (s, ll, n) for s, n, ll in rows), time.time() - t0), flush=True)
print("BML2|DONE", flush=True)
