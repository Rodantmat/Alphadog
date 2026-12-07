"""BIN LAYER study (candidate LL2): per (prop, side), as-of monthly, a smooth probability-bin recalibration on top of the stored final_hp_v2 (post PL1/RC1/LL1).
Why: certify C4 shows cells (prop, side, stated-probability bin of width 0.05) off by 1.5-3 points at z 3.4-3.9 even after clustering by date; the miscalibration is a SHAPE in probability space, not a line effect.
Method: for month m, training legs = ladder_offset 0 legs of strictly earlier months. Per 0.05 bin: d_b = sum(y - p) / (sum p(1-p) + K)  (one ridge Newton step of the logit offset, K in information units).
Offsets are linearly interpolated across the bin mean probabilities (continuous, no jumps) and applied as z' = z + d(p). Walk-forward log-loss on month m. No caps, no hand constants other than the K grid being searched.
Env: BL_FROM (2024-11-04), BL_TO (2026-12-03), BL_KS (default 100,300,1000), BL_PROPS (default every prop with >20000 legs). Output: BL|prop|side|K|season|n|base|new|delta (e-4, negative = better) and BL|prop|ALL|K|season|... for both sides together."""
import os, time, psycopg
import numpy as np, pandas as pd
A = os.environ.get("BL_FROM", "2024-11-04"); B = os.environ.get("BL_TO", "2026-12-03")
KS = [float(x) for x in os.environ.get("BL_KS", "100,300,1000").split(",")]
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"BL|retry|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
sig = lambda z: 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
want = os.environ.get("BL_PROPS")
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    parts.append(pd.DataFrame(q("""SELECT f.prop, f.side, f.game_date, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL""", (lo, hi)), columns=["prop", "side", "gd", "p", "y"]))
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["mo"] = df.gd.dt.to_period("M").astype(str)
df["season"] = np.where(df.gd < "2025-09-01", "24-25", np.where(df.gd < "2026-09-01", "25-26", "26-27"))
df["p"] = df.p.astype("float64").clip(1e-4, 1 - 1e-4)
print(f"BL|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}", flush=True)
cnt = df.groupby("prop").size()
props = want.split(",") if want else [p for p in cnt.index if cnt[p] > 20000]
NB = 20
MINP = int(os.environ.get("BL_MIN", "0"))
SUM = {}
for prop in props:
    d0 = df[df.prop == prop]
    for side in ("Over", "Under", "ALL"):
        d = d0 if side == "ALL" else d0[d0.side == side]
        if len(d) < 5000: continue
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
                if ok.sum() < 3 or n_b.sum() < MINP: continue   # data-sufficiency gate: layer off until the as-of pool of this (prop, side) holds MINP legs
                dlt = cS1[i - 1] / (cI[i - 1] + K); mp = cSP[i - 1][ok] / n_b[ok]
                idx = np.where(mo_i == i)[0]
                off = np.interp(p[idx], mp, dlt[ok])
                new[idx] = sig(logit(p[idx]) + off)
            sel = mo_i >= 1
            for sn in ("24-25", "25-26", "26-27"):
                m = sel & (seas == sn)
                if m.sum() == 0: continue
                bb = ll(p[m], y[m]).mean(); nn = ll(new[m], y[m]).mean()
                SUM.setdefault((prop, side, K), {})[sn] = (nn - bb) * 1e4
    print(f"BL|{prop}|done", flush=True)
for (prop, side, K), v in sorted(SUM.items()):
    print(f"BLS|{prop}|{side}|K={K:g}|" + "|".join(f"{sn}={v[sn]:+.2f}" if sn in v else f"{sn}=NA" for sn in ("24-25", "25-26", "26-27")) + "|" + ("ALLNEG" if all(x < 0 for x in v.values()) else "mixed"), flush=True)
print("BL|DONE", flush=True)
