"""T8 SIMULATION for calib_map_v2 (read-only). Truth = the stored production set of the last as-of date (Monday 2026-11-30) applied to real board legs
(real baseline_hp, line, L0, prop, side). For each of N simulated seasons: draw outcomes won ~ Bernoulli(p_truth) with seed s, refit the whole hierarchy
with the production code (fit_set on the simulated labels), apply it, and compare with p_truth. Gate: no drift = the mean signed error stays ~0 in every
probability bin and the error shrinks like sampling noise; reports bias, mean/max |error| and bet-population (p_truth>=.65) bias per sim and the spread.
Env: SIM_N (default 20), SIM_FROM/SIM_TO (data range), SIM_FRAC (row fraction, default 1.0).  Prints SIM| lines."""
import os, sys, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v2 as C
A = os.environ.get("SIM_FROM", "2025-10-22"); B = os.environ.get("SIM_TO", "2026-04-30")
N = int(os.environ.get("SIM_N", "20")); FR = float(os.environ.get("SIM_FRAC", "1.0"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
for s in pd.date_range(A, B, freq="5D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=4), pd.Timestamp(B)).date()
    p_ = None
    for t in range(6):
        try:
            p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except Exception as e:
            print(f"SIM|retry|{lo}|{type(e).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            conn = psycopg.connect(os.environ["DATABASE_URL"])
    if p_ is None: raise SystemExit("load failed")
    if len(p_): parts.append(p_)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
if FR < 1.0: df = df.sample(frac=FR, random_state=1).reset_index(drop=True)
cur = conn.cursor()
cur.execute("SELECT level, cell_key, theta, n_train FROM nba_score.calib_map_v2 WHERE as_of_date=(SELECT max(as_of_date) FROM nba_score.calib_map_v2)")
truth_cells = C.cells_from_rows(cur.fetchall())
RAW = os.environ.get("SIM_RAW", "0") == "1"   # 1 = no monotone projection in truth AND estimate (pure estimator check, realizable truth)
PAV = os.environ.get("SIM_PAV", "0") == "1"   # 1 = isotonic (pool-adjacent-violators) projection of the fitted curve on a z grid, d bucketed to .25
ZG = np.round(np.arange(-4, 4.0001, 0.05), 4)
def _pav(y):
    v = list(y); w = [1.0] * len(v); out_v = []; out_w = []
    for a, b in zip(v, w):
        out_v.append(a); out_w.append(b)
        while len(out_v) > 1 and out_v[-2] > out_v[-1]:
            tw = out_w[-2] + out_w[-1]; tv = (out_v[-2] * out_w[-2] + out_v[-1] * out_w[-1]) / tw
            out_v[-2:] = [tv]; out_w[-2:] = [tw]
    res = []
    for a, b in zip(out_v, out_w): res += [a] * int(round(b))
    return np.array(res)
def _apply_pav(cells, d_):
    th = np.tile(cells[(0, ())][0], (len(d_), 1))
    for li, cols in enumerate(C.CHAIN, start=1):
        keys = list(zip(*[d_[c].values for c in cols]))
        for i, k in enumerate(keys):
            c = cells.get((li, k))
            if c is not None: th[i] = c[0]
    z = d_.z.values; db = np.round(d_.d.values * 4) / 4
    out = C.sig(np.einsum("ij,ij->i", C.basis(z, db), th))      # raw (tails stay as fitted)
    ids = pd.Series(list(map(tuple, np.round(th, 12)))).factorize()[0]
    inr = np.abs(z) <= 4.0
    keyf = pd.Series(ids * 1000 + (db * 4).astype(int) + 500)
    for kk, idx in keyf[inr].groupby(keyf[inr]).indices.items():
        ii = np.flatnonzero(inr)[idx]
        g = np.einsum("ij,ij->i", C.basis(ZG, np.full_like(ZG, db[ii[0]])), np.tile(th[ii[0]], (len(ZG), 1)))
        gp = _pav(g)
        out[ii] = C.sig(np.interp(z[ii], ZG, gp))
    return out
def _apply(cells, d_):
    if PAV: return _apply_pav(cells, d_)
    if not RAW: return C.apply_set(cells, d_)
    th = np.tile(cells[(0, ())][0], (len(d_), 1))
    for li, cols in enumerate(C.CHAIN, start=1):
        keys = list(zip(*[d_[c].values for c in cols]))
        for i, k in enumerate(keys):
            c = cells.get((li, k))
            if c is not None: th[i] = c[0]
    return C.sig(np.einsum("ij,ij->i", C.basis(d_.z.values, d_.d.values), th))
pt = _apply(truth_cells, df)
INR = (np.abs(df.z.values) <= 4.0)
print(f"SIM|mode|raw={RAW}|share_in_range={INR.mean():.4f}", flush=True)
print(f"SIM|data|legs={len(df):,}|truth_cells={len(truth_cells)}|mean_p={pt.mean():.4f}|bet_legs={(pt>=.65).sum():,}", flush=True)
bins = [0, .4, .5, .6, .65, .7, .8, 1.0001]
res = []
for s in range(N):
    rng = np.random.default_rng(1000 + s)
    d2 = df.copy(); d2["won"] = (rng.random(len(df)) < pt).astype(int)
    cells = C.fit_set(d2)
    ph = _apply(cells, d2)
    err = ph - pt
    ein = err[INR].mean(); eout = err[~INR].mean() if (~INR).any() else 0.0
    bet = pt >= .65
    bb = pd.cut(pt, bins, right=False)
    binbias = pd.Series(err).groupby(bb, observed=True).mean()
    ll_t = -np.mean(d2.won * np.log(pt) + (1 - d2.won) * np.log(1 - pt)); ll_h = -np.mean(d2.won * np.log(ph) + (1 - d2.won) * np.log(1 - ph))
    res.append((err.mean(), np.abs(err).mean(), np.abs(err).max(), err[bet].mean(), binbias.abs().max(), ll_h - ll_t))
    print(f"SIM|{s}|bias={err.mean():+.5f}|mae={np.abs(err).mean():.5f}|maxabs={np.abs(err).max():.4f}|bet_bias={err[bet].mean():+.5f}|worst_bin_bias={binbias.abs().max():.5f}|ll_excess={ll_h-ll_t:+.6f}|bias_inrange={ein:+.5f}|bias_tail={eout:+.5f}", flush=True)
r = np.array(res)
print(f"SIM|SUMMARY|N={N}|bias mean={r[:,0].mean():+.5f} sd={r[:,0].std():.5f}|mae mean={r[:,1].mean():.5f}|bet_bias mean={r[:,3].mean():+.5f} sd={r[:,3].std():.5f} max|.|={np.abs(r[:,3]).max():.5f}|worst_bin_bias max={r[:,4].max():.5f}|ll_excess mean={r[:,5].mean():+.6f}")
ok = abs(r[:,0].mean()) < 0.002 and abs(r[:,3].mean()) < 0.005 and r[:,4].max() < 0.02
print(f"SIM|OVERALL|{'PASS' if ok else 'FAIL'}|gate: |mean bias|<.2pt, |bet bias|<.5pt, every bin bias<2pt in every simulated season")
