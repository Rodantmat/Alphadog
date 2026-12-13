"""Study (owner 2026-12-13: cover all prop lines, all apps): PrizePicks two-player combo props ('A + B', market_key player_<stat>_(combo)).
Price = P(X_A + X_B > line) from the two players' stored baseline ladders (twin baseline_history_v2), independent convolution, optional
same-team correlation via a Gaussian-copula-free shrink: p' = sigmoid(logit(p) * S) with S fit on the first half of the days (reported).
Truth from nba_stats.player_game_log (sum of the two lines; whole-number lines that tie are skipped). Prints log-loss vs 0.5 and vs hit rate, per stat and side.
Env: CB_FROM (2026-10-20), CB_TO (2026-12-12), CB_SNAP (window)."""
import os, time, psycopg
import numpy as np, pandas as pd
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(s, a=None):
    with conn.cursor() as c:
        c.execute(s, a); return c.fetchall()
A = os.environ.get("CB_FROM", "2026-10-20"); B = os.environ.get("CB_TO", "2026-12-12"); SNAP = os.environ.get("CB_SNAP", "window")
STAT = {"player_points_(combo)": ("points", "pts"), "player_3-pt_made_(combo)": ("threes_made", "fg3m"), "player_rebounds_(combo)": ("rebounds", "reb"), "player_assists_(combo)": ("assists", "ast")}
legs = q("""SELECT b.game_date, b.market_key, b.line::float8, b.side, split_part(b.player,' + ',1), split_part(b.player,' + ',2) FROM nba_market.board_snapshots b
            WHERE b.bookmaker='prizepicks' AND b.market_key = ANY(%s) AND b.game_date BETWEEN %s AND %s AND lower(b.snapshot_label)=%s AND b.player LIKE '%% + %%'""", (list(STAT), A, B, SNAP))
print(f"CMB|legs|{len(legs):,}", flush=True)
nm = {r[0]: r[1] for r in q("SELECT norm_name, player_id::text FROM nba_ref.player_name_map")}
def nn(s): return q("SELECT nba_ref.norm_name(%s)", (s,))[0][0]
cache = {}
def nrm(s):
    if s not in cache: cache[s] = nn(s)
    return cache[s]
pgl = pd.DataFrame(q("""SELECT game_date, nba_player_id::text, pts::float8, fg3m::float8, reb::float8, ast::float8 FROM nba_stats.player_game_log WHERE game_date BETWEEN %s AND %s""", (A, B)), columns=["gd", "pid", "pts", "fg3m", "reb", "ast"])
pgl["gd"] = pd.to_datetime(pgl.gd)
truth = {(r.gd, r.pid): r for r in pgl.itertuples()}
lad_cache = {}
def ladder(d, pid, prop):
    k = (d, pid, prop)
    if k not in lad_cache:
        rows = q("""SELECT line::float8, p_more::float8 FROM nba_score.baseline_history_v2 WHERE game_date=%s AND player_id::text=%s AND prop=%s AND coalesce(period,'FULL')='FULL' ORDER BY line""", (d, pid, prop))
        lad_cache[k] = rows
    return lad_cache[k]
def pmf(rows):
    ln = np.array([r[0] for r in rows]); pm = np.array([r[1] for r in rows])
    if len(ln) < 4: return None
    lo, hi = int(np.floor(ln[0])), int(np.ceil(ln[-1])) + 1
    ks = np.arange(0, hi + 1)
    def surv(x):   # P(X > x)
        if x < ln[0]: return 1.0
        if x > ln[-1]: return 0.0
        return float(np.interp(x, ln, pm))
    s = np.array([surv(k - 0.5) for k in ks] + [0.0]); p = s[:-1] - np.array([surv(k + 0.5) for k in ks])
    p = np.clip(p, 0, None); tot = p.sum()
    return p / tot if tot > 0 else None
out = []
for (d, mk, line, side, a, b) in legs:
    prop, col = STAT[mk]
    pa, pb = nm.get(nrm(a)), nm.get(nrm(b))
    if not pa or not pb: continue
    ta, tb = truth.get((pd.Timestamp(d), pa)), truth.get((pd.Timestamp(d), pb))
    if ta is None or tb is None: continue
    fa, fb = pmf(ladder(d, pa, prop)), pmf(ladder(d, pb, prop))
    if fa is None or fb is None: continue
    c = np.convolve(fa, fb); ks = np.arange(len(c))
    po = float(c[ks > line].sum()); tie = float(c[ks == line].sum()) if line == int(line) else 0.0
    po = po / (1 - tie) if tie < 1 else po
    tot = getattr(ta, col) + getattr(tb, col)
    if tot == line: continue
    y = int(tot > line) if side == "Over" else int(tot < line)
    p = po if side == "Over" else 1 - po
    out.append((d, mk, side, p, y))
df = pd.DataFrame(out, columns=["d", "mk", "side", "p", "y"])
print(f"CMB|priced legs|{len(df):,}", flush=True)
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
for (mk, side), g in df.groupby(["mk", "side"]):
    hr = g.y.mean()
    print(f"CMB|{mk}|{side}|n={len(g)}|mean_p={g.p.mean():.4f}|hit={hr:.4f}|ll={ll(g.p.to_numpy(), g.y.to_numpy()):.4f}|const={ll(np.full(len(g), hr), g.y.to_numpy()):.4f}|coin=0.6931", flush=True)
from scipy.optimize import minimize
def lg(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sg(z): return 1 / (1 + np.exp(-z))
# walk-forward shrink: expanding window by date (min 14 days of history), z' = a + S * logit(p), ridge toward (a,S)=(0,1), per stat+side (K=ridge strength)
for K in (20.0, 100.0):
    tot = {}
    for (mk, side), g in df.groupby(["mk", "side"]):
        g = g.sort_values("d"); days = sorted(g.d.unique()); res_p, res_y, base_p = [], [], []
        for i, dd in enumerate(days):
            if i < 14: continue
            tr = g[g.d < dd]; te = g[g.d == dd]
            if len(tr) < 100: continue
            z, y = lg(tr.p.to_numpy()), tr.y.to_numpy()
            f = lambda w: -np.sum(y * np.log(sg(w[0] + w[1] * z)) + (1 - y) * np.log(1 - sg(w[0] + w[1] * z))) + K * (w[0] ** 2 + (w[1] - 1) ** 2)
            w = minimize(f, [0.0, 1.0], method="BFGS").x
            res_p += list(sg(w[0] + w[1] * lg(te.p.to_numpy()))); res_y += list(te.y); base_p += list(te.p)
        if res_p:
            a = ll(np.array(base_p), np.array(res_y)); b = ll(np.array(res_p), np.array(res_y)); c0 = ll(np.full(len(res_y), np.mean(res_y)), np.array(res_y))
            print(f"CMB|WF K={K:g}|{mk}|{side}|n={len(res_y)}|raw={a:.4f}|shrunk={b:.4f}|const_insample={c0:.4f}|w=({w[0]:+.2f},{w[1]:.2f})", flush=True)
print("CMB|DONE")
