"""Period count props baseline study (read-only): pra_h1 (ladder, NB count model), quarters_with_3+/5+_points (binary Over 3.5 = all four quarters).
One formula built ONLY from nba_stats.player_period_log prior games (identical back + live). Tests on real graded board legs (nba_market.board_outcomes
stat_actual / leg_result, Over side) vs a constant base. Prints PP| lines."""
import os, numpy as np, pandas as pd, psycopg
from scipy.optimize import minimize
from scipy.stats import nbinom
con = psycopg.connect(os.environ["DATABASE_URL"])
P = pd.read_sql("SELECT player_id::text pid, game_id, game_date, period, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, season FROM nba_stats.player_period_log", con)
P["game_date"] = pd.to_datetime(P.game_date)
P["pra"] = P.pts + P.reb + P.ast
P["q3"] = (P.pts >= 3).astype(float); P["q5"] = (P.pts >= 5).astype(float)
g = P.groupby(["pid", "game_id", "game_date", "season"], as_index=False).agg(
    mn=("mn", "sum"))
h1 = P[P.period <= 2].groupby(["pid", "game_id"]).agg(h1pra=("pra", "sum"), h1min=("mn", "sum")).reset_index()
q = P.groupby(["pid", "game_id"]).agg(n3=("q3", "sum"), n5=("q5", "sum"), np_=("period", "count")).reset_index()
G = g[["pid", "game_id", "game_date", "season", "mn"]].merge(h1, on=["pid", "game_id"], how="left").merge(q, on=["pid", "game_id"], how="left")
G = G[G.np_ == 4].sort_values(["pid", "game_date"]).reset_index(drop=True)
G["a3"] = (G.n3 >= 4).astype(float); G["a5"] = (G.n5 >= 4).astype(float)
gb = G.groupby("pid", sort=False)
def roll(col, w): return gb[col].transform(lambda s: s.shift(1).rolling(w, min_periods=3).mean())
def expd(col): return gb[col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
for c in ("h1pra", "h1min", "mn", "n3", "n5", "a3", "a5"):
    G[c + "_8"] = roll(c, 8); G[c + "_20"] = roll(c, 20); G[c + "_all"] = expd(c)
def ll(p, y, e=1e-4): p = np.clip(p, e, 1 - e); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def lg(p, e=0.01): p = np.clip(p, e, 1 - e); return np.log(p / (1 - p))
L = pd.read_sql("""SELECT game_date, nba_ref.norm_name(player) nm, market_key, line::float8 line, stat_actual::float8 act, leg_result FROM nba_market.board_outcomes
 WHERE side='Over' AND market_key IN ('player_pra_h1','player_quarters_with_3+_points_alternate','player_quarters_with_5+_points_alternate')
 AND leg_result IN ('over_win','under_win')""", con)
L["game_date"] = pd.to_datetime(L.game_date)
nm = pd.read_sql("SELECT norm_name nm, player_id::text pid FROM nba_ref.player_name_map", con)
L = L.merge(nm, on="nm", how="left").dropna(subset=["pid"]).drop_duplicates(["game_date", "pid", "market_key", "line"])
L["y"] = (L.leg_result == "over_win").astype(float)
M = L.merge(G, on=["pid", "game_date"], how="left")
TR = G[G.season.isin(["2024_25", "2025_26"]) & (G.mn_20 >= 12)]
# ---- pra_h1: NB count model, mu = blend of rolling means fitted by least squares on all training games
cols = ["h1pra_8", "h1pra_20", "h1pra_all"]
D = TR.dropna(subset=cols + ["h1pra"])
A = np.column_stack([D[c] for c in cols]); yv = D.h1pra.values
w = np.linalg.lstsq(A, yv, rcond=None)[0]
mu = np.clip(A @ w, 0.5, None); res = yv - mu
alpha = max(1e-3, (np.mean(res ** 2 - mu) / np.mean(mu ** 2)))
print(f"PP|pra_h1 train_n={len(D):,} w={np.round(w,3)} alpha={alpha:.4f}", flush=True)
def p_over_nb(mu, line):
    r = 1 / alpha; p = r / (r + mu); k = np.floor(line)  # Over line (half or whole) = X > line
    return 1 - nbinom.cdf(k, r, p)
S = M[(M.market_key == "player_pra_h1")].dropna(subset=cols)
S = S[S.line % 1 == 0.5]
mus = np.clip(S[cols].values @ w, 0.5, None)
S = S.assign(mdl=p_over_nb(mus, S.line.values), mu=mus)
print(f"PP|pra_h1 test n={len(S):,} hit={S.y.mean():.4f} mean_model={S.mdl.mean():.4f} ll model={ll(S.mdl.values, S.y.values):.5f} const={ll(np.full(len(S), S.y.mean()), S.y.values):.5f}", flush=True)
S["dec"] = pd.qcut(S.mdl, 8, duplicates="drop")
for k, d in S.groupby("dec", observed=True): print(f"PP|pra_h1 dec|{k}|n={len(d)}|model={d.mdl.mean():.3f}|hit={d.y.mean():.3f}", flush=True)
# ---- quarters_with_k: logistic on rolling features -> P(all four quarters >= k pts)
for key, flag, mk in (("3", "a3", "player_quarters_with_3+_points_alternate"), ("5", "a5", "player_quarters_with_5+_points_alternate")):
    fc = [flag + "_8", flag + "_20", flag + "_all", "n" + key + "_20", "mn_20"]
    D = TR.dropna(subset=fc + [flag])
    def feats(d): return np.column_stack([np.ones(len(d)), lg(d[flag + "_20"].values), lg(d[flag + "_8"].values), lg(d[flag + "_all"].values), d["n" + key + "_20"].values / 4, d.mn_20.values / 36])
    A = feats(D); yv = D[flag].values
    def nll(w_): z = A @ w_; return np.mean(np.logaddexp(0, z) - yv * z) + 1e-3 * np.sum(w_[1:] ** 2)
    def gr(w_): z = A @ w_; p = 1 / (1 + np.exp(-z)); return A.T @ (p - yv) / len(yv) + 2e-3 * np.r_[0, w_[1:]]
    wq = minimize(nll, np.zeros(A.shape[1]), jac=gr, method="L-BFGS-B").x
    T = M[(M.market_key == mk) & (M.line == 3.5)].dropna(subset=fc)
    T = T.assign(mdl=1 / (1 + np.exp(-(feats(T) @ wq))))
    print(f"PP|q{key} train_n={len(D):,} base={yv.mean():.4f} coef={np.round(wq,3)}", flush=True)
    print(f"PP|q{key} test n={len(T):,} hit={T.y.mean():.4f} mean_model={T.mdl.mean():.4f} ll model={ll(T.mdl.values, T.y.values):.5f} const_train={ll(np.full(len(T), yv.mean()), T.y.values):.5f} const_test={ll(np.full(len(T), T.y.mean()), T.y.values):.5f}", flush=True)
    T["dec"] = pd.qcut(T.mdl, 6, duplicates="drop")
    for k, d in T.groupby("dec", observed=True): print(f"PP|q{key} dec|{k}|n={len(d)}|model={d.mdl.mean():.3f}|hit={d.y.mean():.3f}", flush=True)
    for lab, d in (("early", T[T.game_date < "2026-11-20"]), ("late", T[T.game_date >= "2026-11-20"])):
        if len(d): print(f"PP|q{key} {lab}|n={len(d)}|ll model={ll(d.mdl.values, d.y.values):.5f} const_train={ll(np.full(len(d), yv.mean()), d.y.values):.5f}", flush=True)
