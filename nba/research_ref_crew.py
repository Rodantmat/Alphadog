#!/usr/bin/env python3
"""RESEARCH (READ-ONLY): referee crew tendency signal on UD regular legs.
Per referee: prior-games mean of (game total points - season mean) and (game total FTA - season mean), strictly before the game date, >=MINP prior games.
Crew score = mean over crew refs with enough history. Tertiles of crew score; compare actual hit vs model est by block/side/prop.
Prints RC| lines."""
import os, numpy as np, pandas as pd, psycopg
MINP = int(os.environ.get("MINP") or 25)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
q = lambda s: pd.read_sql(s, conn)
g = q("""select game_id, game_date, season, sum(pts) pts, sum(fta) fta from nba_stats.player_game_log
         where game_date>=DATE '2024-10-01' group by 1,2,3""")
g["game_date"] = pd.to_datetime(g["game_date"])
g["pts"] = g["pts"].astype(float); g["fta"] = g["fta"].astype(float)
g["rp"] = g["pts"] - g.groupby("season")["pts"].transform("mean")
g["rf"] = g["fta"] - g.groupby("season")["fta"].transform("mean")
a = q("select game_id, game_date, o1, o2, o3, o4 from nba_research.ref_history")
b = q("""select game_id, game_date, official_name from nba_ref.referee_assignments where game_date>=DATE '2026-10-06'""")
long = []
for _, r in a.iterrows():
    for o in (r.o1, r.o2, r.o3, r.o4):
        if o: long.append((r.game_id, pd.Timestamp(r.game_date), o))
for _, r in b.iterrows():
    long.append((r.game_id, pd.Timestamp(r.game_date), r.official_name))
L = pd.DataFrame(long, columns=["game_id", "game_date", "ref"]).drop_duplicates(["game_id", "ref"])
L = L.merge(g[["game_id", "rp", "rf"]], on="game_id").sort_values(["ref", "game_date", "game_id"])
# prior mean (exclude same-day games to avoid leakage)
def prior(df, col):
    cs = df[col].cumsum() - df[col]; n = np.arange(len(df))
    out = []
    # same-day exclusion: use value at first row of each date
    first = df.groupby("game_date").cumcount() == 0
    csd = df.groupby("game_date")[col].transform("sum")
    base = (cs).where(first); base = base.ffill(); nb = pd.Series(np.where(first, n, np.nan), index=df.index).ffill()
    return (base / nb.replace(0, np.nan)).where(nb >= MINP), nb
res = []
for ref, df in L.groupby("ref"):
    df = df.copy(); df["tp"], df["n"] = prior(df, "rp"); df["tf"], _ = prior(df, "rf"); res.append(df)
R = pd.concat(res)
crew = R.groupby("game_id").agg(cp=("tp", "mean"), cf=("tf", "mean"), k=("tp", "count")).reset_index()
crew = crew[crew.k >= 2]
print("RC|crews=%d|refrows=%d" % (len(crew), len(R)), flush=True)
legs = q("""select g.game_date, g.side, g.prop, g.won, g.hit_rate_est, tm.game_id
  from nba_research.legs_graded g
  join (select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_','') pid, game_date, game_id
        from nba_stats.player_game_log order by 1,2) tm on tm.pid=replace(g.player_id,'nba_','') and tm.game_date=g.game_date
  where g.app='underdog' and g.line_type='regular' and g.hit_rate_est is not null and g.game_date>=DATE '2025-07-01'
    and g.prop in ('points','pra','pts_reb','pts_ast','threes_made','rebounds','assists')""")
legs = legs.merge(crew, on="game_id")
legs["game_date"] = pd.to_datetime(legs["game_date"])
legs["blk"] = np.where(legs.game_date >= "2026-10-09", "oos", "last")
for col in ("cp", "cf"):
    qs = legs[col].quantile([1/3, 2/3]).values
    legs[col + "_t"] = np.where(legs[col] <= qs[0], "lo", np.where(legs[col] <= qs[1], "mid", "hi"))
    print("RC|cut|%s|%.2f|%.2f" % (col, qs[0], qs[1]), flush=True)
legs["won"] = legs["won"].astype(float); legs["hit_rate_est"] = legs["hit_rate_est"].astype(float)
for col in ("cp_t", "cf_t"):
    t = legs.groupby(["blk", "side", "prop", col]).agg(n=("won", "size"), act=("won", "mean"), est=("hit_rate_est", "mean")).reset_index()
    for _, r in t.iterrows():
        print("RC|%s|%s|%s|%s|%s|n=%d|act=%.3f|est=%.3f" % (col, r.blk, r.side, r.prop, r[col], r.n, r.act, r.est), flush=True)
