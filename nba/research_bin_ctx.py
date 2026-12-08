"""BIN LAYER BY GAME CONTEXT study (granularity candidate LL4): the LL2/LL3-style as-of monthly probability-bin recalibration fitted per (prop, side, context tier).
Context (all known before tip, same rule live and back): HA = home/away of the player's team in this game (nba_calendar.games, team = team of his latest prior game); B2B = his team played the previous calendar day (last appearance date == game date - 1, a proxy from the box-score log).
CX_MODE: ha (2 tiers), b2b (2 tiers), hab (4 tiers = ha x b2b). Walk-forward log-loss delta vs stored final_hp_v2 (negative = better), per season; ridge K sweep.
Env: CX_FROM (2024-11-04), CX_TO (2026-12-03), CX_KS (100,300,1000), CX_MODE (ha), CX_PROPS (default props with >20000 legs), CX_MIN (as-of pool gate per tier, default 0).
Output: CXS|prop|side|tier|K|season deltas|ALLNEG/mixed, CXP|prop|side|K|pooled tiers per season|ALLNEG/mixed."""
import os, time, psycopg
import numpy as np, pandas as pd
A = os.environ.get("CX_FROM", "2024-11-04"); B = os.environ.get("CX_TO", "2026-12-03")
KS = [float(x) for x in os.environ.get("CX_KS", "100,300,1000").split(",")]
MODE = os.environ.get("CX_MODE", "ha"); MINP = int(os.environ.get("CX_MIN", "0"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"CX|retry|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
sig = lambda z: 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
cal = {str(r[0]): (str(r[1]), str(r[2])) for r in q("SELECT game_id, home_team_id, away_team_id FROM nba_calendar.games")}
pg = pd.DataFrame(q("""SELECT nba_player_id::text, game_date, team_id::text FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL AND "min" > 0 ORDER BY 1, 2"""), columns=["pid", "gd", "tid"])
pg["gd"] = pd.to_datetime(pg.gd)
pg["prev_gd"] = pg.groupby("pid")["gd"].shift(1); pg["prev_tid"] = pg.groupby("pid")["tid"].shift(1)
# for a game on date d the player's last appearance is the previous log row; we need it for the (pid, d) of the board leg -> asof merge
lastapp = pg[["pid", "gd", "tid"]].rename(columns={"gd": "lgd", "tid": "ltid"}).sort_values("lgd")
want = os.environ.get("CX_PROPS")
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    parts.append(pd.DataFrame(q("""SELECT f.prop, f.side, f.game_date, f.player_id::text, f.game_id::text, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL""", (lo, hi)), columns=["prop", "side", "gd", "pid", "gid", "p", "y"]))
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd)
df = df.sort_values("gd")
_ids = {k: i for i, k in enumerate(sorted(set(df.pid.astype(object)) | set(lastapp.pid.astype(object))))}
df["pid"] = df.pid.astype(object).map(_ids).astype("int64"); lastapp["pid"] = lastapp.pid.astype(object).map(_ids).astype("int64")
lastapp = lastapp.sort_values("lgd")
df = pd.merge_asof(df, lastapp.rename(columns={"lgd": "lgd"}), left_on="gd", right_on="lgd", by="pid", direction="backward", allow_exact_matches=False)
df = df.dropna(subset=["lgd"])
def ha(r):
    g = cal.get(r.gid)
    if not g or r.ltid not in g: return -1
    return 1 if g[0] == r.ltid else 0
df["ha"] = [ha(r) for r in df[["gid", "ltid"]].itertuples(index=False)]
df["b2b"] = ((df.gd - df.lgd).dt.days == 1).astype(int)
df = df[df.ha >= 0]
if MODE == "ha": df["tier"] = df.ha
elif MODE == "b2b": df["tier"] = df.b2b
else: df["tier"] = df.ha * 2 + df.b2b
df["mo"] = df.gd.dt.to_period("M").astype(str)
df["season"] = np.where(df.gd < "2025-09-01", "24-25", np.where(df.gd < "2026-09-01", "25-26", "26-27"))
df["p"] = df.p.astype("float64").clip(1e-4, 1 - 1e-4)
print(f"CX|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}|mode={MODE}|b2b share={df.b2b.mean():.3f}|home share={df.ha.mean():.3f}", flush=True)
cnt = df.groupby("prop").size()
props = want.split(",") if want else [p for p in cnt.index if cnt[p] > 20000]
NB = 20
SUM = {}; POOL = {}
for prop in props:
    d0 = df[df.prop == prop]
    for side in ("Over", "Under"):
        for tier in sorted(d0.tier.unique()):
            d = d0[(d0.side == side) & (d0.tier == tier)]
            if len(d) < 3000: continue
            months = sorted(d.mo.unique()); b = np.minimum((d.p.values * NB).astype(int), NB - 1)
            mo_i = d.mo.map({m: i for i, m in enumerate(months)}).values
            p = d.p.values; y = d.y.values.astype("float64")
            S1 = np.zeros((len(months), NB)); I = np.zeros((len(months), NB)); SP = np.zeros((len(months), NB)); N = np.zeros((len(months), NB))
            np.add.at(S1, (mo_i, b), y - p); np.add.at(I, (mo_i, b), p * (1 - p)); np.add.at(SP, (mo_i, b), p); np.add.at(N, (mo_i, b), 1)
            cS1, cI, cSP, cN = (np.cumsum(a, axis=0) for a in (S1, I, SP, N))
            seas = d.season.values
            for K in KS:
                new = p.copy()
                for i in range(1, len(months)):
                    n_b = cN[i - 1]; ok = n_b > 0
                    if ok.sum() < 3 or n_b.sum() < MINP: continue
                    dlt = cS1[i - 1] / (cI[i - 1] + K); mp = cSP[i - 1][ok] / n_b[ok]
                    idx = np.where(mo_i == i)[0]
                    new[idx] = sig(logit(p[idx]) + np.interp(p[idx], mp, dlt[ok]))
                sel = mo_i >= 1
                for sn in ("24-25", "25-26", "26-27"):
                    m = sel & (seas == sn)
                    if m.sum() == 0: continue
                    dd = (ll(new[m], y[m]) - ll(p[m], y[m])).sum()
                    SUM.setdefault((prop, side, int(tier), K), {})[sn] = dd / m.sum() * 1e4
                    a = POOL.setdefault((prop, side, K), {}).setdefault(sn, [0.0, 0]); a[0] += dd; a[1] += m.sum()
    print(f"CX|{prop}|done", flush=True)
for (prop, side, K), v in sorted(POOL.items()):
    print(f"CXP|{prop}|{side}|K={K:g}|" + "|".join(f"{sn}={v[sn][0] / v[sn][1] * 1e4:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")) + "|" + ("ALLNEG" if all(x[0] < 0 for x in v.values()) else "mixed"), flush=True)
for (prop, side, tier, K), v in sorted(SUM.items()):
    print(f"CXS|{prop}|{side}|t{tier}|K={K:g}|" + "|".join(f"{sn}={v[sn]:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")), flush=True)
print("CX|DONE", flush=True)
