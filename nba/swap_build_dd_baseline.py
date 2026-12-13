"""ONE binary baseline for double_double / triple_double (see research_dd_baseline.py, doc 2026-12-12 18:50Z).
Logistic on PRIOR games only from nba_stats.player_game_log; coefficients fitted on DDB_TRAIN seasons (default 2024-25,2025-26, m20>=16).
Writes one row per player-game (line 0.5, anchor 0.5, offset 0, period FULL) into nba_score.baseline_history_v2 (twin store ONLY).
Env: DDB_WRITE=1 to write (default dry run, prints DDB| lines), DDB_FROM (2024-10-22), DDB_TO (2099-01-01), DDB_PROPS (double_double,triple_double), DDB_L2 (1.0)."""
import os, numpy as np, pandas as pd, psycopg
from scipy.optimize import minimize
WRITE = os.environ.get("DDB_WRITE", "0") == "1"; L2 = float(os.environ.get("DDB_L2", "1.0"))
FROM = os.environ.get("DDB_FROM", "2024-10-22"); TO = os.environ.get("DDB_TO", "2099-01-01")
PROPS = os.environ.get("DDB_PROPS", "double_double,triple_double").split(",")
TRAIN = os.environ.get("DDB_TRAIN", "2024-25,2025-26").split(",")
RECIPE = "rolling_rate_binary_v1 (player_game_log prior games; logistic; one formula back+live)"
con = psycopg.connect(os.environ["DATABASE_URL"])
g = pd.read_sql("SELECT nba_player_id::text pid, game_id, season, game_date, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, dd2::int dd2, td3::int td3 FROM nba_stats.player_game_log WHERE min IS NOT NULL ORDER BY nba_player_id, game_date", con)
g["game_date"] = pd.to_datetime(g.game_date)
# LIVE MODE (2026-12-13): LIVE_DATE=YYYY-MM-DD builds the slate day from PRIOR games only (same formula as back data; shift(1) features of a virtual not-yet-played row).
# Slate players come from the day's already-built production baseline (prop points). LIVE_TABLE = target (default twin; production = nba_score.baseline_history).
LIVE = os.environ.get("LIVE_DATE", ""); TBL = os.environ.get("LIVE_TABLE", "nba_score.baseline_history_v2")
if LIVE:
    FROM = TO = LIVE; g = g[g.game_date < LIVE].copy()
    S = pd.read_sql("SELECT DISTINCT player_id pid, game_id, season FROM nba_score.baseline_history WHERE prop='points' AND game_date=%s", con, params=(LIVE,)); S["game_date"] = pd.Timestamp(LIVE)
    g = pd.concat([g, S], ignore_index=True).sort_values(["pid", "game_date"], kind="stable").reset_index(drop=True)
for nm, c in (("p10", "pts"), ("r10", "reb"), ("a10", "ast")): g[nm] = (g[c] >= 10).astype(float)
def roll(s, w): return s.shift(1).rolling(w, min_periods=3).mean()
need = ["y20", "y8", "yall", "m8", "m20", "p20", "r20", "a20", "reb8", "ast8", "pts8"]
def lg(p, e=0.02): p = np.clip(p, e, 1 - e); return np.log(p / (1 - p))
def feats(d):
    return np.column_stack([np.ones(len(d)), lg(d.y20.values, .01), lg(d.y8.values, .01), lg(d.yall.values, .01), d.m8.values / 36, d.m20.values / 36,
                            d.p20.values, d.r20.values, d.a20.values, d.reb8.values / 10, d.ast8.values / 10, d.pts8.values / 20])
def tier(m): return "IRON_MAN" if m >= 34 else "HIGH_USAGE_STARTER" if m >= 30 else "STARTER" if m >= 26 else "ROTATION" if m >= 20 else "FRINGE" if m >= 12 else "BENCH"
cur = con.cursor()
for PROP in PROPS:
    FLAG = "dd2" if PROP == "double_double" else "td3"
    g["y"] = g[FLAG]; gb = g.groupby("pid", sort=False)
    F = pd.DataFrame(index=g.index)
    for nm, col in (("y", "y"), ("p", "p10"), ("r", "r10"), ("a", "a10")):
        F[nm + "20"] = gb[col].transform(lambda s: roll(s, 20)); F[nm + "8"] = gb[col].transform(lambda s: roll(s, 8))
    F["yall"] = gb["y"].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
    F["m8"] = gb["mn"].transform(lambda s: roll(s, 8)); F["m20"] = gb["mn"].transform(lambda s: roll(s, 20))
    F["reb8"] = gb["reb"].transform(lambda s: roll(s, 8)); F["ast8"] = gb["ast"].transform(lambda s: roll(s, 8)); F["pts8"] = gb["pts"].transform(lambda s: roll(s, 3 * 0 + 8))
    D = pd.concat([g[["pid", "game_id", "season", "game_date", "y"]], F], axis=1).dropna(subset=need)
    tr = D[D.season.isin(TRAIN) & (D.m20 >= 16)]; A = feats(tr); yv = tr.y.values.astype(float)
    nll = lambda w: np.mean(np.logaddexp(0, A @ w) - yv * (A @ w)) + L2 * 1e-3 * np.sum(w[1:] ** 2)
    def grad(w): p = 1 / (1 + np.exp(-(A @ w))); return A.T @ (p - yv) / len(yv) + 2 * L2 * 1e-3 * np.r_[0, w[1:]]
    w = minimize(nll, np.zeros(A.shape[1]), jac=grad, method="L-BFGS-B").x
    O = D[(D.game_date >= FROM) & (D.game_date <= TO)].copy(); O["p"] = np.clip(1 / (1 + np.exp(-(feats(O) @ w))), 0.0005, 0.9995)
    print(f"DDB|{PROP}|train_n={len(tr):,}|coef={','.join(f'{c:.3f}' for c in w)}|out_rows={len(O):,}|mean_p={O.p.mean():.4f}|hit={O.y.mean():.4f}", flush=True)
    if not WRITE: continue
    cur.execute("DELETE FROM nba_score.baseline_history_v2 WHERE prop=%s AND period='FULL' AND game_date BETWEEN %s AND %s", (PROP, FROM, TO))
    rows = [(r.season, r.game_date.date(), r.pid, r.game_id, PROP, "FULL", 0.5, 0.5, 0, round(float(r.p), 4), round(1 - float(r.p), 4), round(float(r.p), 4), tier(r.m20), False, RECIPE) for r in O.itertuples()]
    cur.executemany("INSERT INTO nba_score.baseline_history_v2 (season,game_date,player_id,game_id,prop,period,line,anchor,ladder_offset,p_more,p_less,p_raw,role_tier,used_emp,recipe,loaded_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT DO NOTHING", rows)
    con.commit(); print(f"DDB|{PROP}|written={len(rows):,}", flush=True)
