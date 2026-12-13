"""ONE binary baseline for quarters_with_3+_points / quarters_with_5+_points (study: research_period_count_baseline.py, 2026-12-13).
Over 3.5 = the player reaches the threshold in ALL FOUR quarters. Logistic on PRIOR games only from nba_stats.player_period_log; coefficients fitted on QCB_TRAIN seasons
(default 2024_25,2025_26, mn_20>=12). One row per player-game (line 3.5, anchor 3.5, offset 0, period FULL) into nba_score.baseline_history_v2 (twin store ONLY).
Prop labels: quarters_3p_points, quarters_5p_points. Env: QCB_WRITE=1 to write (default dry run, prints QCB| lines), QCB_FROM (2024-10-22), QCB_TO (2099-01-01)."""
import os, numpy as np, pandas as pd, psycopg
from scipy.optimize import minimize
WRITE = os.environ.get("QCB_WRITE", "0") == "1"
FROM = os.environ.get("QCB_FROM", "2024-10-22"); TO = os.environ.get("QCB_TO", "2099-01-01")
TRAIN = os.environ.get("QCB_TRAIN", "2024_25,2025_26").split(",")
RECIPE = "rolling_rate_quarters_v1 (player_period_log prior games; logistic; one formula back+live)"
con = psycopg.connect(os.environ["DATABASE_URL"])
P = pd.read_sql("SELECT player_id::text pid, game_id, game_date, period, min::float8 mn, pts::float8 pts, season FROM nba_stats.player_period_log", con)
P["game_date"] = pd.to_datetime(P.game_date)
P["q3"] = (P.pts >= 3).astype(float); P["q5"] = (P.pts >= 5).astype(float)
G = P.groupby(["pid", "game_id", "game_date", "season"], as_index=False).agg(mn=("mn", "sum"), n3=("q3", "sum"), n5=("q5", "sum"), np_=("period", "count"))
G = G[G.np_ == 4].sort_values(["pid", "game_date"]).reset_index(drop=True)
# LIVE MODE (2026-12-13): LIVE_DATE=YYYY-MM-DD builds that slate day from PRIOR games only (virtual not-yet-played rows; same formula as back data). LIVE_TABLE = target.
LIVE = os.environ.get("LIVE_DATE", ""); TBL = os.environ.get("LIVE_TABLE", "nba_score.baseline_history_v2")
if LIVE:
    FROM = TO = LIVE; G = G[G.game_date < LIVE].copy()
    S = pd.read_sql("SELECT DISTINCT player_id pid, game_id, season FROM nba_score.baseline_history WHERE prop='points' AND game_date=%s", con, params=(LIVE,)); S["game_date"] = pd.Timestamp(LIVE); S["season"] = S.season.str.replace("-", "_")
    G = pd.concat([G, S], ignore_index=True).sort_values(["pid", "game_date"], kind="stable").reset_index(drop=True)
G["a3"] = (G.n3 >= 4).astype(float); G["a5"] = (G.n5 >= 4).astype(float)
gb = G.groupby("pid", sort=False)
def roll(col, w): return gb[col].transform(lambda s: s.shift(1).rolling(w, min_periods=3).mean())
def expd(col): return gb[col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
for c in ("mn", "n3", "n5", "a3", "a5"):
    G[c + "_8"] = roll(c, 8); G[c + "_20"] = roll(c, 20); G[c + "_all"] = expd(c)
def lg(p, e=0.01): p = np.clip(p, e, 1 - e); return np.log(p / (1 - p))
def tier(m): return "IRON_MAN" if m >= 34 else "HIGH_USAGE_STARTER" if m >= 30 else "STARTER" if m >= 26 else "ROTATION" if m >= 20 else "FRINGE" if m >= 12 else "BENCH"
cur = con.cursor()
for key, flag, label in (("3", "a3", "quarters_3p_points"), ("5", "a5", "quarters_5p_points")):
    fc = [flag + "_8", flag + "_20", flag + "_all", "n" + key + "_20", "mn_20"]
    def feats(d): return np.column_stack([np.ones(len(d)), lg(d[flag + "_20"].values), lg(d[flag + "_8"].values), lg(d[flag + "_all"].values), d["n" + key + "_20"].values / 4, d.mn_20.values / 36])
    D = G.dropna(subset=fc); tr = D[D[flag].notna() & D.season.isin(TRAIN) & (D.mn_20 >= 12)]
    A = feats(tr); yv = tr[flag].values
    def nll(w_): z = A @ w_; return np.mean(np.logaddexp(0, z) - yv * z) + 1e-3 * np.sum(w_[1:] ** 2)
    def gr(w_): z = A @ w_; p = 1 / (1 + np.exp(-z)); return A.T @ (p - yv) / len(yv) + 2e-3 * np.r_[0, w_[1:]]
    w = minimize(nll, np.zeros(A.shape[1]), jac=gr, method="L-BFGS-B").x
    O = D[(D.game_date >= FROM) & (D.game_date <= TO)].copy(); O["p"] = np.clip(1 / (1 + np.exp(-(feats(O) @ w))), 0.0005, 0.9995)
    print(f"QCB|{label}|train_n={len(tr):,}|coef={','.join(f'{c:.3f}' for c in w)}|out_rows={len(O):,}|mean_p={O.p.mean():.4f}|hit={O[flag].mean():.4f}", flush=True)
    if not WRITE: continue
    cur.execute("DELETE FROM nba_score.baseline_history_v2 WHERE prop=%s AND period='FULL' AND game_date BETWEEN %s AND %s", (label, FROM, TO))
    rows = [(r.season.replace("_", "-"), r.game_date.date(), r.pid, r.game_id, label, "FULL", 3.5, 3.5, 0, round(float(r.p), 4), round(1 - float(r.p), 4), round(float(r.p), 4), tier(r.mn_20), False, RECIPE) for r in O.itertuples()]
    cur.executemany("INSERT INTO nba_score.baseline_history_v2 (season,game_date,player_id,game_id,prop,period,line,anchor,ladder_offset,p_more,p_less,p_raw,role_tier,used_emp,recipe,loaded_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT DO NOTHING", rows)
    con.commit(); print(f"QCB|{label}|written={len(rows):,}", flush=True)
