"""BIN LAYER BY LINE TIER study (candidate LL3 granularity): like research_bin_layer.py but the as-of probability-bin recalibration is fitted per (prop, side, line tier).
Tier = line tercile within the prop (cut points = 33.3 / 66.7 percentiles of ladder_offset 0 lines of that prop over the study window; a wired version would freeze them as numbers). Tier is known at board time (the line), so live and back data use the same code.
Method per (prop, side, tier): month m uses strictly earlier months; per 0.05 bin d_b = sum(y-p)/(sum p(1-p)+K); linear interpolation across bin mean probabilities; z' = z + d(p). Walk-forward log-loss delta vs stored final_hp_v2 (negative = better).
Env: BT_FROM (2024-11-04), BT_TO (2026-12-03), BT_KS (100,300,1000), BT_PROPS (default every prop with >20000 legs), BT_MIN (as-of pool gate per key, default 0), BT_NT (tiers, default 3).
Output: BTS|prop|side|tier|K=..|24-25=..|25-26=..|26-27=..|ALLNEG/mixed, and BTP|prop|side|K=..|pooled tiers delta per season (tiers summed by leg count) so it can be compared with the untiered BLS lines."""
import os, time, psycopg
import numpy as np, pandas as pd
A = os.environ.get("BT_FROM", "2024-11-04"); B = os.environ.get("BT_TO", "2026-12-03")
KS = [float(x) for x in os.environ.get("BT_KS", "100,300,1000").split(",")]
NT = int(os.environ.get("BT_NT", "3")); MINP = int(os.environ.get("BT_MIN", "0"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"BT|retry|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
sig = lambda z: 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
want = os.environ.get("BT_PROPS")
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    parts.append(pd.DataFrame(q("""SELECT f.prop, f.side, f.game_date, f.line::float8, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL""", (lo, hi)), columns=["prop", "side", "gd", "line", "p", "y"]))
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["mo"] = df.gd.dt.to_period("M").astype(str)
df["season"] = np.where(df.gd < "2025-09-01", "24-25", np.where(df.gd < "2026-09-01", "25-26", "26-27"))
df["p"] = df.p.astype("float64").clip(1e-4, 1 - 1e-4)
print(f"BT|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}", flush=True)
cnt = df.groupby("prop").size()
props = want.split(",") if want else [p for p in cnt.index if cnt[p] > 20000]
NB = 20
SUM = {}; POOL = {}
for prop in props:
    d0 = df[df.prop == prop].copy()
    cuts = np.quantile(d0.line.values, [(i + 1) / NT for i in range(NT - 1)])
    d0["tier"] = np.searchsorted(cuts, d0.line.values, side="right")
    print(f"BT|{prop}|cuts={','.join(f'{c:g}' for c in cuts)}", flush=True)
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
    print(f"BT|{prop}|done", flush=True)
for (prop, side, tier, K), v in sorted(SUM.items()):
    print(f"BTS|{prop}|{side}|t{tier}|K={K:g}|" + "|".join(f"{sn}={v[sn]:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")) + "|" + ("ALLNEG" if all(x < 0 for x in v.values()) else "mixed"), flush=True)
for (prop, side, K), v in sorted(POOL.items()):
    print(f"BTP|{prop}|{side}|K={K:g}|" + "|".join(f"{sn}={v[sn][0] / v[sn][1] * 1e4:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")) + "|" + ("ALLNEG" if all(x[0] < 0 for x in v.values()) else "mixed"), flush=True)
print("BT|DONE", flush=True)
