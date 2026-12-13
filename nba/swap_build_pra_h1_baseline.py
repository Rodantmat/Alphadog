"""ONE baseline for pra_h1 (first-half points+rebounds+assists; Betr only on the board, lines 8-25). Study: research_period_count_baseline.py (2026-12-13).
NB count model on PRIOR games only from nba_stats.player_period_log: mu = lstsq blend of rolling h1pra (8 / 20 / all) fitted on PRAH_TRAIN seasons (mn_20>=12), alpha from residuals.
Ladder: anchor = floor(mu)+0.5, rungs offset -8..+8 (lines >= 0.5), p_more = P(X > line). One row per player-game-rung in nba_score.baseline_history_v2 (twin ONLY), prop label pra_h1, period FULL.
Truth (PRAH_TRUTH=1): nba_score.cal_truth rows Over/Under for every rung from the real h1 PRA (periods 1-2). Env: PRAH_WRITE=1 (default dry run, prints PRAH| lines), PRAH_FROM 2024-10-22, PRAH_TO 2099-01-01, PRAH_TRAIN."""
import os, numpy as np, pandas as pd, psycopg
from scipy.stats import nbinom
WRITE = os.environ.get("PRAH_WRITE", "0") == "1"; TRUTH = os.environ.get("PRAH_TRUTH", "0") == "1"
FROM = os.environ.get("PRAH_FROM", "2024-10-22"); TO = os.environ.get("PRAH_TO", "2099-01-01")
TRAIN = os.environ.get("PRAH_TRAIN", "2024_25,2025_26").split(",")
LABEL = "pra_h1"; RECIPE = "rolling_nb_h1pra_v1 (player_period_log prior games; NB; one formula back+live)"
con = psycopg.connect(os.environ["DATABASE_URL"])
P = pd.read_sql("SELECT player_id::text pid, game_id, game_date, period, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, season FROM nba_stats.player_period_log", con)
P["game_date"] = pd.to_datetime(P.game_date); P["pra"] = P.pts + P.reb + P.ast
g = P.groupby(["pid", "game_id", "game_date", "season"], as_index=False).agg(mn=("mn", "sum"), np_=("period", "count"))
h1 = P[P.period <= 2].groupby(["pid", "game_id"]).agg(h1pra=("pra", "sum"), h1min=("mn", "sum")).reset_index()
G = g.merge(h1, on=["pid", "game_id"], how="left"); G = G[G.np_ == 4].sort_values(["pid", "game_date"]).reset_index(drop=True)
# LIVE MODE (2026-12-13): LIVE_DATE=YYYY-MM-DD builds that slate day from PRIOR games only (virtual not-yet-played rows; same formula as back data). LIVE_TABLE = target. No truth written in live mode.
LIVE = os.environ.get("LIVE_DATE", ""); TBL = os.environ.get("LIVE_TABLE", "nba_score.baseline_history_v2")
if LIVE:
    FROM = TO = LIVE; TRUTH = False; G = G[G.game_date < LIVE].copy()
    S = pd.read_sql("SELECT DISTINCT player_id pid, game_id, season FROM nba_score.baseline_history WHERE prop='points' AND game_date=%s", con, params=(LIVE,)); S["game_date"] = pd.Timestamp(LIVE); S["season"] = S.season.str.replace("-", "_")
    G = pd.concat([G, S], ignore_index=True).sort_values(["pid", "game_date"], kind="stable").reset_index(drop=True)
gb = G.groupby("pid", sort=False)
def roll(col, w): return gb[col].transform(lambda s: s.shift(1).rolling(w, min_periods=3).mean())
def expd(col): return gb[col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
for c in ("h1pra", "mn"):
    G[c + "_8"] = roll(c, 8); G[c + "_20"] = roll(c, 20); G[c + "_all"] = expd(c)
def tier(m): return "IRON_MAN" if m >= 34 else "HIGH_USAGE_STARTER" if m >= 30 else "STARTER" if m >= 26 else "ROTATION" if m >= 20 else "FRINGE" if m >= 12 else "BENCH"
cols = ["h1pra_8", "h1pra_20", "h1pra_all"]
D = G.dropna(subset=cols + ["mn_20"]); tr = D[D.h1pra.notna() & D.season.isin(TRAIN) & (D.mn_20 >= 12)]
A = np.column_stack([tr[c] for c in cols]); yv = tr.h1pra.values
w = np.linalg.lstsq(A, yv, rcond=None)[0]
mu_tr = np.clip(A @ w, 0.5, None); alpha = max(1e-3, float(np.mean((yv - mu_tr) ** 2 - mu_tr) / np.mean(mu_tr ** 2)))
O = D[(D.game_date >= FROM) & (D.game_date <= TO)].copy()
O["mu"] = np.clip(np.column_stack([O[c] for c in cols]) @ w, 0.5, None)
print(f"PRAH|train_n={len(tr):,}|w={','.join(f'{x:.3f}' for x in w)}|alpha={alpha:.4f}|out_games={len(O):,}|mean_mu={O.mu.mean():.2f}|mean_h1pra={O.h1pra.mean():.2f}", flush=True)
r = 1 / alpha
rows = []; truth = []
for x in O.itertuples():
    p_nb = r / (r + x.mu); anchor = np.floor(x.mu) + 0.5
    for off in range(-8, 9):
        ln = anchor + off
        if ln < 0.5: continue
        pm = float(np.clip(1 - nbinom.cdf(np.floor(ln), r, p_nb), 0.0005, 0.9995))
        rows.append((x.season.replace("_", "-"), x.game_date.date(), x.pid, x.game_id, "pra", "H1", float(ln), float(anchor), off, round(pm, 4), round(1 - pm, 4), round(pm, 4), tier(x.mn_20), False, RECIPE))
        won = 1 if x.h1pra > ln else 0
        truth.append((x.game_date.date(), x.pid, LABEL, float(ln), "Over", won)); truth.append((x.game_date.date(), x.pid, LABEL, float(ln), "Under", 1 - won))
pm_all = np.array([t[9] for t in rows]); ov = np.array([t[5] for t in truth if t[4] == "Over"])
print(f"PRAH|rows={len(rows):,}|mean_p={pm_all.mean():.4f}|hit_over={ov.mean():.4f}", flush=True)
if WRITE:
    cur = con.cursor()
    cur.execute("DELETE FROM nba_score.baseline_history_v2 WHERE prop='pra' AND period='H1' AND game_date BETWEEN %s AND %s", (FROM, TO))
    cur.execute("DELETE FROM nba_score.baseline_history_v2 WHERE prop=%s AND game_date BETWEEN %s AND %s", (LABEL, FROM, TO))   # the first (FULL-period) version of this builder wrote prop pra_h1
    for i in range(0, len(rows), 20000):
        cur.executemany("INSERT INTO nba_score.baseline_history_v2 (season,game_date,player_id,game_id,prop,period,line,anchor,ladder_offset,p_more,p_less,p_raw,role_tier,used_emp,recipe,loaded_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT DO NOTHING", rows[i:i + 20000])
    con.commit(); print(f"PRAH|written={len(rows):,}", flush=True)
if TRUTH:
    cur = con.cursor()
    cur.execute("DELETE FROM nba_score.cal_truth WHERE prop=%s AND game_date BETWEEN %s AND %s", (LABEL, FROM, TO))
    for i in range(0, len(truth), 20000):
        cur.executemany("INSERT INTO nba_score.cal_truth (game_date, player_id, prop, line, side, won) VALUES (%s,%s,%s,%s,%s,%s)", truth[i:i + 20000])
    con.commit(); print(f"PRAH|truth_written={len(truth):,}", flush=True)
