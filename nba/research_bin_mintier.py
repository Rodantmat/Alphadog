"""BIN LAYER BY PLAYER MINUTES TIER study (granularity candidate): the LL2-style as-of monthly probability-bin recalibration, fitted per (prop, side, tier) where tier = tercile of the player's mean minutes over his last 10 appearances BEFORE the game (as-of, same rule live and back).
Method per (prop, side, tier): month m uses strictly earlier months; per 0.05 bin d_b = sum(y-p)/(sum p(1-p)+K); linear interpolation across bin mean probabilities; z' = z + d(p). Walk-forward log-loss delta vs stored final_hp_v2 (negative = better).
Env: BM_FROM (2024-11-04), BM_TO (2026-12-03), BM_KS (100,300,1000), BM_PROPS, BM_MIN (as-of pool gate per key, default 0), BM_NT (tiers, default 3).
Output: BMS|prop|side|tier|K=..|season deltas|ALLNEG/mixed and BMP|prop|side|K=..|pooled deltas (legs-weighted across tiers)."""
import os, time, psycopg
import numpy as np, pandas as pd
A = os.environ.get("BM_FROM", "2024-11-04"); B = os.environ.get("BM_TO", "2026-12-03")
KS = [float(x) for x in os.environ.get("BM_KS", "100,300,1000").split(",")]
NT = int(os.environ.get("BM_NT", "3")); MINP = int(os.environ.get("BM_MIN", "0"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"BM|retry|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
sig = lambda z: 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
# trailing-10 minutes per (player, date), strictly before the date
pg = pd.DataFrame(q("""SELECT nba_player_id::text, game_date, "min"::float FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL AND "min" > 0 ORDER BY 1, 2"""), columns=["pid", "gd", "mn"])
pg["gd"] = pd.to_datetime(pg.gd)
pg["m10"] = pg.groupby("pid")["mn"].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
m10 = pg.dropna(subset=["m10"]).drop_duplicates(["pid", "gd"])[["pid", "gd", "m10"]]
print(f"BM|minutes rows|{len(m10):,}", flush=True)
want = os.environ.get("BM_PROPS")
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    parts.append(pd.DataFrame(q("""SELECT f.prop, f.side, f.game_date, f.player_id, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL""", (lo, hi)), columns=["prop", "side", "gd", "pid", "p", "y"]))
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["pid"] = df.pid.astype(str)
df = df.merge(m10, on=["pid", "gd"], how="inner")
df["mo"] = df.gd.dt.to_period("M").astype(str)
df["season"] = np.where(df.gd < "2025-09-01", "24-25", np.where(df.gd < "2026-09-01", "25-26", "26-27"))
df["p"] = df.p.astype("float64").clip(1e-4, 1 - 1e-4)
cuts = np.quantile(df.m10.values, [(i + 1) / NT for i in range(NT - 1)])
df["tier"] = np.searchsorted(cuts, df.m10.values, side="right")
print(f"BM|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}|minute cuts={','.join(f'{c:.2f}' for c in cuts)}", flush=True)
cnt = df.groupby("prop").size()
props = want.split(",") if want else [p for p in cnt.index if cnt[p] > 20000]
NB = 20
SUM = {}; POOL = {}
for prop in props:
    d0 = df[df.prop == prop]
    for side in ("Over", "Under"):
        for tier in range(NT):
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
                    SUM.setdefault((prop, side, tier, K), {})[sn] = dd / m.sum() * 1e4
                    a = POOL.setdefault((prop, side, K), {}).setdefault(sn, [0.0, 0]); a[0] += dd; a[1] += m.sum()
    print(f"BM|{prop}|done", flush=True)
for (prop, side, K), v in sorted(POOL.items()):
    print(f"BMP|{prop}|{side}|K={K:g}|" + "|".join(f"{sn}={v[sn][0] / v[sn][1] * 1e4:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")) + "|" + ("ALLNEG" if all(x[0] < 0 for x in v.values()) else "mixed"), flush=True)
for (prop, side, tier, K), v in sorted(SUM.items()):
    print(f"BMS|{prop}|{side}|t{tier}|K={K:g}|" + "|".join(f"{sn}={v[sn]:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")), flush=True)
print("BM|DONE", flush=True)
