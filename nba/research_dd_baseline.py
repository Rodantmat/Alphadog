"""Binary DD/TD baseline study (read-only). One formula built ONLY from nba_stats.player_game_log (prior games), so it is identical for back data and live.
Train: games of seasons DD_TRAIN (default 2024-25,2025-26); test: Over legs of the board in cal_truth for 2026-27 (truth = cal_truth.won, Over side), compared with
the live ladder baseline (baseline_history p_more at line 0.5) and a constant base rate. Env: DD_PROP (double_double|triple_double), DD_L2 (1.0).
Prints DD| lines."""
import os, numpy as np, pandas as pd, psycopg
from scipy.optimize import minimize
PROP = os.environ.get("DD_PROP", "double_double"); L2 = float(os.environ.get("DD_L2", "1.0"))
FLAG = "dd2" if PROP == "double_double" else "td3"
con = psycopg.connect(os.environ["DATABASE_URL"])
g = pd.read_sql("SELECT nba_player_id::text pid, season, game_date, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, dd2::int dd2, td3::int td3 FROM nba_stats.player_game_log WHERE min IS NOT NULL ORDER BY nba_player_id, game_date", con)
g["game_date"] = pd.to_datetime(g.game_date)
g["y"] = g[FLAG]; g["p10"] = (g.pts >= 10).astype(float); g["r10"] = (g.reb >= 10).astype(float); g["a10"] = (g.ast >= 10).astype(float)
def roll(s, w): return s.shift(1).rolling(w, min_periods=3).mean()
gb = g.groupby("pid", sort=False)
F = pd.DataFrame(index=g.index)
for nm, col in (("y", "y"), ("p", "p10"), ("r", "r10"), ("a", "a10")):
    F[nm + "20"] = gb[col].transform(lambda s: roll(s, 20)); F[nm + "8"] = gb[col].transform(lambda s: roll(s, 8))
F["yall"] = gb["y"].transform(lambda s: s.shift(1).expanding(min_periods=5).mean()); F["n"] = gb.cumcount()
F["m8"] = gb["mn"].transform(lambda s: roll(s, 8)); F["m20"] = gb["mn"].transform(lambda s: roll(s, 20))
F["reb8"] = gb["reb"].transform(lambda s: roll(s, 8)); F["ast8"] = gb["ast"].transform(lambda s: roll(s, 8)); F["pts8"] = gb["pts"].transform(lambda s: roll(s, 8))
X = pd.concat([g[["pid", "season", "game_date", "y"]], F], axis=1)
def lg(p, e=0.02): p = np.clip(p, e, 1 - e); return np.log(p / (1 - p))
def feats(d):
    return np.column_stack([np.ones(len(d)), lg(d.y20.values, .01), lg(d.y8.values, .01), lg(d.yall.values, .01), d.m8.values / 36, d.m20.values / 36,
                            d.p20.values, d.r20.values, d.a20.values, d.reb8.values / 10, d.ast8.values / 10, d.pts8.values / 20])
need = ["y20", "y8", "yall", "m8", "m20", "p20", "r20", "a20", "reb8", "ast8", "pts8"]
D = X.dropna(subset=need)
train = D[D.season.isin(os.environ.get("DD_TRAIN", "2024-25,2025-26").split(",")) & (D.m20 >= 16)]
print(f"DD|prop={PROP}|train_n={len(train):,}|base={train.y.mean():.4f}", flush=True)
A = feats(train); yv = train.y.values
def nll(w): z = A @ w; return np.mean(np.logaddexp(0, z) - yv * z) + L2 * 1e-3 * np.sum(w[1:] ** 2)
def grad(w): z = A @ w; p = 1 / (1 + np.exp(-z)); return A.T @ (p - yv) / len(yv) + 2 * L2 * 1e-3 * np.r_[0, w[1:]]
w = minimize(nll, np.zeros(A.shape[1]), jac=grad, method="L-BFGS-B").x
print("DD|coef|" + ",".join(f"{c:.3f}" for c in w), flush=True)
def model_p(d): return 1 / (1 + np.exp(-(feats(d) @ w)))
T = pd.read_sql("""SELECT t.game_date, g.nba_player_id::text pid, t.won::int won, h.p_more::float8 live
 FROM nba_score.cal_truth t JOIN nba_stats.player_game_log g ON g.nba_player_id::text = t.player_id AND g.game_date = t.game_date
 LEFT JOIN nba_score.baseline_history h ON h.game_date = t.game_date AND h.player_id::text = t.player_id AND h.prop = %s AND h.line = 0.5
 WHERE t.prop = %s AND t.side = 'Over' AND t.game_date >= '2026-10-20'""", con, params=(PROP, PROP))
T["game_date"] = pd.to_datetime(T.game_date)
M = T.merge(D[["pid", "game_date"] + need], on=["pid", "game_date"], how="left")
n0 = len(M); M = M.dropna(subset=need).copy(); M = M.drop_duplicates(["pid", "game_date"])
M["mdl"] = model_p(M)
def ll(p, y, e=1e-4): p = np.clip(p, e, 1 - e); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
base = float(train.y.mean()); y = M.won.values.astype(float); M["live"] = pd.to_numeric(M.live, errors="coerce").astype(float)
print(f"DD|test legs={n0:,} usable={len(M):,} hit={y.mean():.4f} mean_model={M.mdl.mean():.4f} mean_live={M.live.mean():.4f}", flush=True)
print(f"DD|ll const={ll(np.full(len(M), base), y):.5f} model={ll(M.mdl.values, y):.5f} live={ll(M.live.fillna(base).values, y):.5f} (live nan={int(M.live.isna().sum())})", flush=True)
M["dec"] = pd.qcut(M.mdl, 8, duplicates="drop")
for k, d in M.groupby("dec", observed=True): print(f"DD|dec|{k}|n={len(d)}|model={d.mdl.mean():.3f}|live={d.live.mean():.3f}|hit={d.won.mean():.3f}", flush=True)
for lab, d in (("early", M[M.game_date < "2026-11-20"]), ("late", M[M.game_date >= "2026-11-20"])):
    if len(d): print(f"DD|{lab}|n={len(d)}|ll model={ll(d.mdl.values, d.won.values):.5f} live={ll(d.live.fillna(base).values, d.won.values):.5f}", flush=True)
