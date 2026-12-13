"""ONE baseline for dunks (player_dunks from stats.nba.com shotchartdetail ACTION_TYPE 'Dunk'; PrizePicks player_dunks). 2026-12-13.
NB count model on PRIOR games only: mu = lstsq blend of rolling dunks (8/20/all) fitted on DNK_TRAIN seasons (mn_20>=12), alpha from residuals.
Ladder: anchor=floor(mu)+0.5, offsets -3..+6 (lines>=0.5), p_more=P(X>line). Rows in nba_score.baseline_history_v2 (twin ONLY) prop 'dunks' period FULL.
Truth (DNK_TRUTH=1): nba_score.cal_truth label 'dunks'. Env DNK_WRITE=1, DNK_FROM, DNK_TO, DNK_TRAIN. LIVE_DATE/LIVE_TABLE live mode (same formula, prior games only)."""
import os, numpy as np, pandas as pd, psycopg
from scipy.stats import nbinom
WRITE = os.environ.get("DNK_WRITE", "0") == "1"; TRUTH = os.environ.get("DNK_TRUTH", "0") == "1"
FROM = os.environ.get("DNK_FROM", "2024-10-22"); TO = os.environ.get("DNK_TO", "2099-01-01")
TRAIN = os.environ.get("DNK_TRAIN", "2024_25,2025_26").split(",")
LABEL = "dunks"; RECIPE = "rolling_nb_dunks_v1 (player_dunks prior games; NB; one formula back+live)"
con = psycopg.connect(os.environ["DATABASE_URL"])
P = pd.read_sql("SELECT player_id::text pid, game_id, game_date, period, min::float8 mn, season FROM nba_stats.player_period_log", con)
P["game_date"] = pd.to_datetime(P.game_date)
G = P.groupby(["pid", "game_id", "game_date", "season"], as_index=False).agg(mn=("mn", "sum"), np_=("period", "count"))
G = G[G.np_ == 4]
D0 = pd.read_sql("SELECT player_id::text pid, game_id, dunks_made FROM nba_stats.player_dunks", con)
G = G.merge(D0, on=["pid", "game_id"], how="left")
cov = G.groupby("season").dunks_made.apply(lambda s: s.notna().mean()); print("DNK|coverage|" + ",".join(f"{k}={v:.3f}" for k, v in cov.items()), flush=True)
G["dunks_made"] = G.dunks_made.where(G.dunks_made.notna() | ~G.season.map(cov).gt(0.02), 0)  # player played, scrape covers season -> no dunk row = 0
G = G.sort_values(["pid", "game_date"]).reset_index(drop=True)
LIVE = os.environ.get("LIVE_DATE", ""); TBL = os.environ.get("LIVE_TABLE", "nba_score.baseline_history_v2")
if LIVE:
    FROM = TO = LIVE; TRUTH = False; G = G[G.game_date < LIVE].copy()
    S = pd.read_sql("SELECT DISTINCT player_id pid, game_id, season FROM nba_score.baseline_history WHERE prop='points' AND game_date=%s", con, params=(LIVE,)); S["game_date"] = pd.Timestamp(LIVE); S["season"] = S.season.str.replace("-", "_")
    G = pd.concat([G, S], ignore_index=True).sort_values(["pid", "game_date"], kind="stable").reset_index(drop=True)
gb = G.groupby("pid", sort=False)
def roll(col, w): return gb[col].transform(lambda s: s.shift(1).rolling(w, min_periods=3).mean())
def expd(col): return gb[col].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
for c in ("dunks_made", "mn"):
    G[c + "_8"] = roll(c, 8); G[c + "_20"] = roll(c, 20); G[c + "_all"] = expd(c)
def tier(m): return "IRON_MAN" if m >= 34 else "HIGH_USAGE_STARTER" if m >= 30 else "STARTER" if m >= 26 else "ROTATION" if m >= 20 else "FRINGE" if m >= 12 else "BENCH"
cols = ["dunks_made_8", "dunks_made_20", "dunks_made_all"]
D = G.dropna(subset=cols + ["mn_20"]); tr = D[D.dunks_made.notna() & D.season.isin(TRAIN) & (D.mn_20 >= 12)]
A = np.column_stack([tr[c] for c in cols]); yv = tr.dunks_made.values
w = np.linalg.lstsq(A, yv, rcond=None)[0]
mu_tr = np.clip(A @ w, 0.02, None); alpha = max(1e-3, float(np.mean((yv - mu_tr) ** 2 - mu_tr) / np.mean(mu_tr ** 2)))
O = D[(D.game_date >= FROM) & (D.game_date <= TO) & (D.mn_20 >= 12)].copy()
O["mu"] = np.clip(np.column_stack([O[c] for c in cols]) @ w, 0.02, None)
print(f"DNK|train_n={len(tr):,}|w={','.join(f'{x:.3f}' for x in w)}|alpha={alpha:.4f}|out_games={len(O):,}|mean_mu={O.mu.mean():.3f}|mean_dunks={O.dunks_made.mean():.3f}", flush=True)
r = 1 / alpha; rows = []; truth = []
for x in O.itertuples():
    p_nb = r / (r + x.mu); anchor = np.floor(x.mu) + 0.5
    for off in range(-3, 7):
        ln = anchor + off
        if ln < 0.5: continue
        pm = float(np.clip(1 - nbinom.cdf(np.floor(ln), r, p_nb), 0.0005, 0.9995))
        rows.append((x.season.replace("_", "-"), x.game_date.date(), x.pid, x.game_id, LABEL, "FULL", float(ln), float(anchor), off, round(pm, 4), round(1 - pm, 4), round(pm, 4), tier(x.mn_20), False, RECIPE))
        if x.dunks_made == x.dunks_made:
            won = 1 if x.dunks_made > ln else 0
            truth.append((x.game_date.date(), x.pid, LABEL, float(ln), "Over", won)); truth.append((x.game_date.date(), x.pid, LABEL, float(ln), "Under", 1 - won))
pm_all = np.array([t[9] for t in rows]); ov = np.array([t[5] for t in truth if t[4] == "Over"])
print(f"DNK|rows={len(rows):,}|mean_p={pm_all.mean():.4f}|hit_over={ov.mean() if len(ov) else float('nan'):.4f}", flush=True)
if len(ov) == len(pm_all):
    for k in range(10):
        m = (pm_all >= k / 10) & (pm_all < (k + 1) / 10 + (k == 9))
        if m.sum(): print(f"DNK|bin{k}|n={m.sum()}|p={pm_all[m].mean():.3f}|hit={ov[m].mean():.3f}", flush=True)
if WRITE:
    cur = con.cursor()
    cur.execute(f"DELETE FROM {TBL} WHERE prop=%s AND game_date BETWEEN %s AND %s", (LABEL, FROM, TO))
    for i in range(0, len(rows), 20000):
        cur.executemany(f"INSERT INTO {TBL} (season,game_date,player_id,game_id,prop,period,line,anchor,ladder_offset,p_more,p_less,p_raw,role_tier,used_emp,recipe,loaded_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT DO NOTHING", rows[i:i + 20000])
    con.commit(); print(f"DNK|written={len(rows):,}", flush=True)
if TRUTH:
    cur = con.cursor()
    cur.execute("DELETE FROM nba_score.cal_truth WHERE prop=%s AND game_date BETWEEN %s AND %s", (LABEL, FROM, TO))
    for i in range(0, len(truth), 20000):
        cur.executemany("INSERT INTO nba_score.cal_truth (game_date, player_id, prop, line, side, won) VALUES (%s,%s,%s,%s,%s,%s)", truth[i:i + 20000])
    con.commit(); print(f"DNK|truth_written={len(truth):,}", flush=True)
