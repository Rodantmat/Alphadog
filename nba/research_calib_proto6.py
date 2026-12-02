"""CALIBRATION PROTOTYPE 6 (read-only): generic hierarchical level chain on the STATIONARY baseline_hp, monthly walk-forward, train = all prior months, NO caps.
Same map as P4/P5: z -> c0 + c1*z + hinges + d + d*z (d = (line-L0)/sqrt(max(L0,1))), ridge toward the parent cell's map (strength K per level).
Chain is configurable (granularity test):  CP_CHAIN = ';'-separated levels, each a ','-separated list of columns from
  side, fam, prop, role, var, lt   (each level's columns must contain the previous level's columns)
  CP_K = ','-separated ridge strengths, one per level, first entry = the global level (parent = identity).
Default chain = P5 (side; fam,side; prop,side; prop,side,lt).  Prints CP6| lines incl. top-bin gaps by prop x side and by role tier."""
import os, numpy as np, pandas as pd, psycopg
A = os.environ.get("CP_FROM", "2024-10-22"); B = os.environ.get("CP_TO", "2026-06-30")
CHAIN = [tuple(x.split(",")) for x in os.environ.get("CP_CHAIN", "side/fam,side/prop,side/prop,side,lt").replace(";", "/").replace(":", "/").split("/")]
KS = [float(x) for x in os.environ.get("CP_K", "3000,1500,600,300,150").split(",")]
assert len(KS) == len(CHAIN) + 1, "CP_K needs global + one K per level"
TAG = os.environ.get("CP_TAG", "p6")
KNOTS = np.array([-3.0, -1.5, -0.6, 0.0, 0.6, 1.5, 3.0])
FAM = {"points": "vol", "rebounds": "vol", "assists": "vol", "threes_made": "vol", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "steals": "rare", "blocks": "rare", "turnovers": "rare", "stocks": "rare"}
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won,
 COALESCE(h.role_tier,'NA') role, COALESCE(h.var_band,'NA') var
FROM nba_score.board_scored b
JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
LEFT JOIN (SELECT DISTINCT ON (game_date, player_id, prop) game_date, player_id, prop, role_tier, var_band FROM nba_score.baseline_history WHERE game_date BETWEEN %s AND %s ORDER BY game_date, player_id, prop) h
  ON h.game_date=b.game_date AND h.player_id=b.player_id AND h.prop=b.prop
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
for per in pd.period_range(A, B, freq="M"):
    lo = max(pd.Timestamp(A), per.start_time).date(); hi = min(pd.Timestamp(B), per.end_time).date()
    p_ = pd.read_sql(SQL, conn, params=(lo, hi, lo, hi, list(FAM)))
    if len(p_):
        for c in ("hp", "line", "l0"): p_[c] = p_[c].astype("float32")
        parts.append(p_)
    print(f"CP6|load|{per}|{len(p_):,}", flush=True)
df = pd.concat(parts, ignore_index=True); del parts
E = 1e-4; df["hp"] = df.hp.clip(E, 1 - E); df["z"] = np.log(df.hp / (1 - df.hp))
df["mon"] = pd.to_datetime(df.game_date).dt.to_period("M"); df["fam"] = df.prop.map(FAM)
df["d"] = (df.line - df.l0) / np.sqrt(np.maximum(df.l0, 1.0))
r_ = np.minimum(np.maximum(np.abs(np.round(df.line - df.l0)), 1), 3).astype(int)
df["lt"] = np.where(np.abs(df.line - df.l0) < 1e-9, "R", np.where(df.line < df.l0, "G", "D") + pd.Series(r_, index=df.index).astype(str))
print(f"CP6|rows|{len(df):,}|chain={CHAIN}|K={KS}", flush=True)
def basis(z, d): return np.c_[np.ones(len(z)), z, np.maximum(z[:, None] - KNOTS[None, :], 0), d, d * z]
ID = np.zeros(4 + len(KNOTS)); ID[1] = 1
def fit(X, y, prior, k):
    th = prior.copy()
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(X @ th, -30, 30)))
        g = X.T @ (y - p) - k * (th - prior); H = -(X.T * (p * (1 - p))) @ X - k * np.eye(X.shape[1])
        s = np.linalg.solve(H, g); th -= s
        if abs(s).max() < 1e-8: break
    return th
def sig(x): return 1 / (1 + np.exp(-np.clip(x, -30, 30)))
def ll(p, y): p = np.clip(p, E, 1 - E); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
def keys(frame, cols): return list(zip(*[frame[c].values for c in cols]))
out = []
for m in sorted(df.mon.unique())[1:]:
    tr = df[df.mon < m]; te = df[df.mon == m].copy()
    if len(tr) < 100000: continue
    Xtr = basis(tr.z.values, tr.d.values); y = tr.won.values
    th0 = fit(Xtr, y, ID, KS[0])
    levels = []
    prev_cols, prev_map = None, None
    for li, cols in enumerate(CHAIN):
        kcol = keys(tr, cols); ser = pd.Series(range(len(tr))).groupby(pd.Series(kcol, dtype=object).values).indices
        cur = {}
        for key, idx in ser.items():
            if prev_cols is None: par = th0
            else:
                pk = tuple(key[cols.index(c)] for c in prev_cols); par = prev_map.get(pk, th0)
            cur[key] = fit(Xtr[idx], y[idx], par, KS[li + 1])
        levels.append((cols, cur)); prev_cols, prev_map = cols, cur
    Xte = basis(te.z.values, te.d.values); pc = np.empty(len(te))
    tk = [keys(te, cols) for cols, _ in levels]
    for i in range(len(te)):
        th = th0
        for li in range(len(levels)):
            c = levels[li][1].get(tk[li][i])
            if c is None: break
            th = c
        pc[i] = sig(Xte[i] @ th)
    te["pc"] = pc; out.append(te)
    print(f"CP6|month={m}|train={len(tr):,}|test={len(te):,}|ll_raw={ll(te.hp.values, te.won.values):.5f}|ll_cal={ll(te.pc.values, te.won.values):.5f}", flush=True)
r = pd.concat(out)
print(f"CP6|{TAG}|ALL|n={len(r):,}|ll_raw={ll(r.hp.values, r.won.values):.5f}|ll_cal={ll(r.pc.values, r.won.values):.5f}|brier_raw={np.mean((r.hp-r.won)**2):.5f}|brier_cal={np.mean((r.pc-r.won)**2):.5f}")
for lab, col in (("raw", "hp"), ("cal", "pc")):
    for lo, hi in ((0.5, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.8), (0.8, 1.01)):
        d = r[(r[col] >= lo) & (r[col] < hi)]
        if len(d): print(f"CP6|{TAG}|{lab}_bin|{lo}-{hi}|n={len(d):,}|stated={d[col].mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d[col].mean():+.4f}")
for (p, s), d in r.groupby(["prop", "side"]):
    dr, dc = d[d.hp >= .65], d[d.pc >= .65]
    if len(dc) < 100: continue
    print(f"CP6|{TAG}|PS|{p}|{s}|n_top_cal={len(dc)}|gap_cal={dc.won.mean()-dc.pc.mean():+.4f}|gap_raw={dr.won.mean()-dr.hp.mean() if len(dr) else float('nan'):+.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}")
for g in ("role", "var", "lt"):
    for k, d in r.groupby(g):
        dc = d[d.pc >= .65]
        if len(dc) >= 300: print(f"CP6|{TAG}|{g}|{k}|n={len(d):,}|n_top={len(dc)}|gap_top={dc.won.mean()-dc.pc.mean():+.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}|ll_raw={ll(d.hp.values,d.won.values):.4f}")
print(f"CP6|{TAG}|DONE")
