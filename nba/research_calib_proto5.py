"""CALIBRATION PROTOTYPE 5 (full two seasons, per-month load, float32; train = ALL prior months so 2025-26 carries the 2024-25 season)
Prev: CALIBRATION PROTOTYPE 4 (= P2 + board line features d = (line-L0)/sqrt(max(L0,1)), d*z, and a line-type level R/G/D x rung under prop x side; input baseline_hp by default).
map(z) = c0 + c1*z + sum_j c_j * relu(z - knot_j) + d + d*z. No caps: every level fits freely; ridge strength K per level (effective legs).
Hierarchy: global -> side -> family x side -> prop x side -> prop x side x line-type.
Walk-forward monthly. Prints CP5| lines (logloss, brier, top-65 gap by prop x side, raw vs calibrated)."""
import os, numpy as np, pandas as pd, psycopg
A = os.environ.get("CP_FROM", "2024-10-22"); B = os.environ.get("CP_TO", "2026-06-30")
KS = [float(x) for x in os.environ.get("CP_K", "3000,1500,600,300,150").split(",")]
KNOTS = np.array([-3.0, -1.5, -0.6, 0.0, 0.6, 1.5, 3.0])
FAM = {"points": "vol", "rebounds": "vol", "assists": "vol", "threes_made": "vol", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "steals": "rare", "blocks": "rare", "turnovers": "rare", "stocks": "rare"}
conn = psycopg.connect(os.environ["DATABASE_URL"])
COL = os.environ.get("CP_COL", "baseline_hp")
assert COL in ("final_hp", "baseline_hp")
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.{COL}::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side""".replace("{COL}", COL)
parts = []
for per in pd.period_range(A, B, freq="M"):
    lo = max(pd.Timestamp(A), per.start_time).date(); hi = min(pd.Timestamp(B), per.end_time).date()
    p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(FAM)))
    if len(p_): p_["hp"] = p_.hp.astype("float32"); p_["line"] = p_.line.astype("float32"); p_["l0"] = p_.l0.astype("float32"); p_["prop"] = p_.prop.astype("category"); p_["side"] = p_.side.astype("category"); parts.append(p_)
    print(f"CP5|load|{per}|{len(p_):,}", flush=True)
df = pd.concat(parts, ignore_index=True); del parts
df["prop"] = df.prop.astype(str); df["side"] = df.side.astype(str)
E = 1e-4; df["hp"] = df.hp.clip(E, 1 - E); df["z"] = np.log(df.hp / (1 - df.hp)); df["mon"] = pd.to_datetime(df.game_date).dt.to_period("M"); df["fam"] = df.prop.map(FAM)
df["d"] = (df.line - df.l0) / np.sqrt(np.maximum(df.l0, 1.0))
r_ = np.minimum(np.maximum(np.abs(np.round(df.line - df.l0)), 1), 3).astype(int)
df["lt"] = np.where(np.abs(df.line - df.l0) < 1e-9, "R", np.where(df.line < df.l0, "G", "D") + pd.Series(r_, index=df.index).astype(str))
print(f"CP5|rows|{len(df):,}|K={KS}", flush=True)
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
out = []
for m in sorted(df.mon.unique())[1:]:
    tr = df[df.mon < m]; te = df[df.mon == m].copy()
    if len(tr) < 100000: continue
    Xtr = basis(tr.z.values, tr.d.values); y = tr.won.values
    t0 = fit(Xtr, y, ID, KS[0])
    t1 = {s: fit(Xtr[(tr.side == s).values], y[(tr.side == s).values], t0, KS[1]) for s in ("Over", "Under")}
    t2 = {}
    for (f, s), g in tr.groupby(["fam", "side"]):
        idx = ((tr.fam == f) & (tr.side == s)).values; t2[(f, s)] = fit(Xtr[idx], y[idx], t1[s], KS[2])
    t3 = {}
    for (p, s), g in tr.groupby(["prop", "side"]):
        idx = ((tr.prop == p) & (tr.side == s)).values; t3[(p, s)] = fit(Xtr[idx], y[idx], t2[(FAM[p], s)], KS[3])
    t4 = {}
    for (p, s_, l_), g in tr.groupby(["prop", "side", "lt"]):
        idx = ((tr.prop == p) & (tr.side == s_) & (tr["lt"] == l_)).values
        t4[(p, s_, l_)] = fit(Xtr[idx], y[idx], t3[(p, s_)], KS[4]) if idx.sum() > 0 else t3[(p, s_)]
    Xte = basis(te.z.values, te.d.values); pc = np.empty(len(te))
    for i, (p, s, l_) in enumerate(zip(te.prop.values, te.side.values, te["lt"].values)):
        th = t4.get((p, s, l_), t3.get((p, s), t2.get((FAM[p], s), t1[s]))); pc[i] = sig(Xte[i] @ th)
    te["pc"] = pc; out.append(te)
    print(f"CP5|month={m}|train={len(tr):,}|test={len(te):,}|ll_raw={ll(te.hp.values, te.won.values):.5f}|ll_cal={ll(te.pc.values, te.won.values):.5f}", flush=True)
r = pd.concat(out)
print(f"CP5|ALL|n={len(r):,}|ll_raw={ll(r.hp.values, r.won.values):.5f}|ll_cal={ll(r.pc.values, r.won.values):.5f}|brier_raw={np.mean((r.hp-r.won)**2):.5f}|brier_cal={np.mean((r.pc-r.won)**2):.5f}")
for lab, col in (("raw", "hp"), ("cal", "pc")):
    for lo, hi in ((0.5, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.8), (0.8, 1.01)):
        d = r[(r[col] >= lo) & (r[col] < hi)]
        if len(d): print(f"CP5|{lab}_bin|{lo}-{hi}|n={len(d):,}|stated={d[col].mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d[col].mean():+.4f}")
for (p, s), d in r.groupby(["prop", "side"]):
    dr, dc = d[d.hp >= .65], d[d.pc >= .65]
    if len(dr) < 500 or len(dc) < 300: continue
    print(f"CP5|PS|{p}|{s}|n_top_raw={len(dr)}|gap_raw={dr.won.mean()-dr.hp.mean():+.4f}|n_top_cal={len(dc)}|gap_cal={dc.won.mean()-dc.pc.mean():+.4f}|ll_raw={ll(d.hp.values,d.won.values):.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}")
print("CP5|DONE")
