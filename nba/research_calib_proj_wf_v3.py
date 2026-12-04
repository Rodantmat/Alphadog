"""Walk-forward comparison of projection variants (cur / raw / pav) on REAL out-of-sample legs. Read-only.
For each as-of Monday D (PW_DATES, default 6 spread over the history): fit_set on labels < D (production code), score legs in [D, D+PW_DAYS) with each variant.
Prints PW| lines: log-loss, Brier, ECE20, signed bias overall / bet population (p>=.65) / Over / Under, worst bin bias, and monotone-violation share along z for sampled cells."""
import os, sys, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v2 as C, calib_proj_v3 as P
A = os.environ.get("PW_FROM", "2024-10-22"); B = os.environ.get("PW_TO", "2026-12-02")
DAYS = int(os.environ.get("PW_DAYS", "28"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b
JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
for s in pd.date_range(A, B, freq="5D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=4), pd.Timestamp(B)).date()
    p_ = None
    for t in range(6):
        try: p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except Exception as e:
            print(f"PW|retry|{lo}|{type(e).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            conn = psycopg.connect(os.environ["DATABASE_URL"])
    if p_ is None: raise SystemExit("load failed")
    if len(p_): parts.append(p_)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
df["gd"] = pd.to_datetime(df.game_date)
print(f"PW|data|{len(df):,}", flush=True)
days = sorted(df.gd.unique())
dates = [pd.Timestamp(x) for x in os.environ["PW_DATES"].split(",")] if os.environ.get("PW_DATES") else [pd.Timestamp(days[i]) for i in np.linspace(len(days) * 0.25, len(days) - 30, 6).astype(int)]
# snap to Mondays
dates = [d - pd.Timedelta(days=(d.dayofweek) % 7) for d in dates]
V = {"cur": P.cur, "raw": P.raw, "pav": P.pav}
acc = {k: [] for k in V}
def ece(p, y, nb=20):
    b = np.minimum((p * nb).astype(int), nb - 1); e = 0.0
    for i in range(nb):
        m = b == i
        if m.any(): e += m.mean() * abs(p[m].mean() - y[m].mean())
    return e
for D in dates:
    tr = df[df.gd < D]; te = df[(df.gd >= D) & (df.gd < D + pd.Timedelta(days=DAYS))]
    if len(te) < 1000: continue
    cells = C.fit_set(tr); y = te.won.values.astype(float)
    for k, f in V.items():
        p = np.clip(f(cells, te), 1e-6, 1 - 1e-6)
        ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)); br = np.mean((p - y) ** 2); e = ece(p, y)
        bet = p >= .65; ov = (te.side.values == "Over"); un = ~ov
        bias = lambda m: float((y[m] - p[m]).mean()) if m.any() else float("nan")
        acc[k].append((ll, br, e, bias(np.ones(len(p), bool)), bias(bet), bias(ov & bet), bias(un & bet), len(te)))
        print(f"PW|{D.date()}|{k}|n={len(te):,}|ll={ll:.5f}|brier={br:.5f}|ece={e:.5f}|bias={bias(np.ones(len(p),bool)):+.5f}|bet_bias={bias(bet):+.5f}|bet_over={bias(ov&bet):+.5f}|bet_under={bias(un&bet):+.5f}", flush=True)
    zs = np.linspace(-4, 4, 161); viol = {k: 0 for k in V}; tot = 0
    for key, (th, n) in list(cells.items())[:60]:
        for dv in (-1.0, 0.0, 1.0):
            dd = pd.DataFrame({"z": zs, "d": dv, "prop": "points", "side": "Over", "line": 0.0, "l0": 0.0, "hp": 0.5, "fam": "vol", "lt": "R"})
            tot += 1
            for k in V:
                one = {(0, ()): (th, n)}
                if np.diff(V[k](one, dd)).min() < -1e-9: viol[k] += 1
    print(f"PW|{D.date()}|monotone_violating_cells|" + "|".join(f"{k}={viol[k]}/{tot}" for k in V), flush=True)
for k in V:
    r = np.array(acc[k]); w = r[:, 7] / r[:, 7].sum()
    print(f"PW|SUMMARY|{k}|ll={np.dot(r[:,0],w):.5f}|brier={np.dot(r[:,1],w):.5f}|ece={np.dot(r[:,2],w):.5f}|bias={np.dot(r[:,3],w):+.5f}|bet_bias={np.nanmean(r[:,4]):+.5f}|bet_over={np.nanmean(r[:,5]):+.5f}|bet_under={np.nanmean(r[:,6]):+.5f}", flush=True)
print("PW|DONE", flush=True)
