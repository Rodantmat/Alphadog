"""BASELINE WINDOW / WEIGHT STUDY (owner 2026-12-08 23:03 PT: test other windows/weights for the baseline, per prop).
Question: does a multi-horizon blend of as-of per-36 rates (last 5/10/20/40, EWMA fast+slow, season-to-date, last-60) add accuracy on top of
the PRODUCTION anchor (shrunk EWMA x proj_min) and the production EWMA rate36 itself?
Method (walk-forward, strictly as-of): per prop, rows = baseline_history_v2 ladder_offset=0 FULL. Features are expected-count signals
  production anchor, rate36*proj_min/36 (prod EWMA), and alt rates*proj_min/36 (all shift(1), carried across seasons).
For each test month, weights are fit by NNLS (inverse-mean weighted least squares) on rows STRICTLY BEFORE the month; compare:
  B = scale-only on the anchor (same recalibration freedom), C = NNLS over all signals, D = NNLS over anchor + prod EWMA only.
Metric: mean Poisson deviance per row (x1e4 difference, negative = C better than B), per season. Output:
  BWS|prop|24-25=..|25-26=..|26-27=..|n=..|ALLNEG/mixed|w:name=val,... (mean weights of the last 6 test months)
env: BW_PROPS (default all 15 direct props), BW_MINTRAIN (default 3000)."""
import os, time, numpy as np, pandas as pd, psycopg
from scipy.optimize import nnls

COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "turnovers": "tov", "fga": "fga",
       "fg3a": "fg3a", "ftm": "ftm", "personal_fouls": "pf", "fgm": "fgm", "fta": "fta", "oreb": "oreb", "dreb": "dreb"}
PROPS = [p for p in os.environ.get("BW_PROPS", ",".join(COL)).split(",") if p in COL]
MINTRAIN = int(os.environ.get("BW_MINTRAIN", "3000"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
t0 = time.time()
gl = pd.read_sql("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf from nba_stats.player_game_log where season>='2023-24' and \"min\">0", conn)
gl = gl.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)
print("BW|gamelog rows", len(gl), "%ds" % (time.time() - t0), flush=True)


def signals(stat):
    g = gl.groupby("pid", sort=False)
    per36 = gl[stat] / gl["mn"] * 36.0
    df = pd.DataFrame({"pid": gl["pid"], "gid": gl["gid"], "season": gl["season"]})
    st = gl[stat]; mn = gl["mn"]
    for n in (5, 10, 20, 40, 60):
        sm = st.groupby(gl["pid"]).transform(lambda s: s.shift(1).rolling(n, min_periods=3).sum())
        mm = mn.groupby(gl["pid"]).transform(lambda s: s.shift(1).rolling(n, min_periods=3).sum())
        df["l%d" % n] = sm / mm * 36.0
    for a in (0.04, 0.08, 0.16, 0.30):
        df["e%02d" % int(a * 100)] = per36.groupby(gl["pid"]).transform(lambda s: s.shift(1).ewm(alpha=a, adjust=False, min_periods=3).mean())
    sm = st.groupby([gl["pid"], gl["season"]]).transform(lambda s: s.shift(1).expanding(min_periods=3).sum())
    mm = mn.groupby([gl["pid"], gl["season"]]).transform(lambda s: s.shift(1).expanding(min_periods=3).sum())
    df["std"] = sm / mm * 36.0
    return df


def dev(y, mu):
    mu = np.clip(mu, 0.05, None)
    t = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0)
    return 2 * (t - (y - mu))


def fit(X, y, wt):
    sw = np.sqrt(wt)
    w, _ = nnls(X * sw[:, None], y * sw)
    return w


for prop in PROPS:
    tp = time.time(); stat = COL[prop]
    bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, season, anchor::float anchor, proj_min::float pm, rate36::float r36 from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s and proj_min is not null and rate36 is not null", conn, params=(prop,))
    sg = signals(stat)
    y = gl[["pid", "gid", stat]].rename(columns={stat: "y"})
    d = bh.merge(sg.drop(columns=["season"]), on=["pid", "gid"], how="left").merge(y, on=["pid", "gid"], how="inner").dropna()
    print("BW|%s bh=%d merged=%d" % (prop, len(bh), len(d)), flush=True)
    d["gd"] = pd.to_datetime(d["gd"]); d = d.sort_values("gd").reset_index(drop=True)
    names = ["anchor", "prod", "l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]
    X = np.column_stack([d["anchor"].values, d["r36"].values * d["pm"].values / 36.0] + [d[c].values * d["pm"].values / 36.0 for c in names[2:]])
    yv = d["y"].values.astype(float); wt = 1.0 / np.clip(d["anchor"].values, 0.5, None)
    mo = d["gd"].dt.to_period("M").values
    dB = np.full(len(d), np.nan); dC = dB.copy(); dD = dB.copy(); WS = []
    for m in sorted(set(mo)):
        te = mo == m; tr = np.array([x < m for x in mo])
        if tr.sum() < MINTRAIN or te.sum() == 0: continue
        wB = fit(X[tr][:, :1], yv[tr], wt[tr]); wC = fit(X[tr], yv[tr], wt[tr]); wD = fit(X[tr][:, :2], yv[tr], wt[tr])
        dB[te] = dev(yv[te], X[te][:, :1] @ wB); dC[te] = dev(yv[te], X[te] @ wC); dD[te] = dev(yv[te], X[te][:, :2] @ wD); WS.append(wC)
    ok = ~np.isnan(dB)
    sea = np.where(d["gd"] < pd.Timestamp("2025-09-01"), "s1", np.where(d["gd"] < pd.Timestamp("2026-09-01"), "s2", "s3"))
    out = {}
    for s in ("s1", "s2", "s3"):
        k = ok & (sea == s)
        out[s] = (float((dC[k].mean() - dD[k].mean()) * 1e4), float((dD[k].mean() - dB[k].mean()) * 1e4), int(k.sum())) if k.sum() > 300 else None
    have = [v[0] for v in out.values() if v]
    tag = "ALLNEG" if have and all(v < 0 for v in have) else "mixed"
    f = lambda v: "None" if v is None else "%+.1f" % v[0]
    f2 = lambda v: "None" if v is None else "%+.1f" % v[1]
    wm = np.mean(WS[-6:], axis=0) if WS else np.zeros(len(names))
    print("BWS|%s|C-vs-D(mix over anchor+prodEWMA) 24-25=%s|25-26=%s|26-27=%s|%s|D-vs-B(prodEWMA over anchor, quantization) %s/%s/%s|n=%d|w:%s|%ds" % (prop, f(out["s1"]), f(out["s2"]), f(out["s3"]), tag, f2(out["s1"]), f2(out["s2"]), f2(out["s3"]), int(ok.sum()),
          ",".join("%s=%.2f" % (n_, w_) for n_, w_ in zip(names, wm) if w_ > 0.005), time.time() - tp), flush=True)
print("BWS|DONE")
