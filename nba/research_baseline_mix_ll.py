"""BASELINE MIX STAGE 2 (owner 2026-12-08 23:03 PT). Stage 1 (research_baseline_window.py) showed a walk-forward NNLS mix of long/short windows beats
anchor+prodEWMA on Poisson deviance in every prop and season. Stage 2: does that extra information survive the whole production chain?
For each prop: as-of monthly NNLS gives mean mC (all windows) and mD (anchor + prod EWMA only). Signed standardized gap on each ladder_offset=0 leg:
  x = sgn(side) * (mC - mD) / sqrt(mD + 0.5), sgn = +1 Over / -1 Under.
A ridge logistic beta (as-of, strictly earlier months) is fitted on logit(final_hp_v2): p' = sigmoid(logit(final_hp) + beta*x).
Output (log-loss delta x1e-4, negative = better, vs stored final_hp_v2): BML|prop|side|24-25=..|25-26=..|26-27=..|beta=..|n=..|ALLNEG/mixed
env BM_PROPS, BM_LAMBDA (default 1.0), BM_MINTRAIN (default 3000)."""
import os, time, numpy as np, pandas as pd, psycopg
from scipy.optimize import nnls

COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "turnovers": "tov", "fga": "fga",
       "fg3a": "fg3a", "ftm": "ftm", "personal_fouls": "pf", "fgm": "fgm", "fta": "fta", "oreb": "oreb", "dreb": "dreb"}
PROPS = [p for p in os.environ.get("BM_PROPS", ",".join(COL)).split(",") if p in COL]
MINTRAIN = int(os.environ.get("BM_MINTRAIN", "3000")); LAM = float(os.environ.get("BM_LAMBDA", "1.0"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
gl = pd.read_sql("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf from nba_stats.player_game_log where season>='2023-24' and \"min\">0", conn)
gl = gl.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)


def signals(stat):
    per36 = gl[stat] / gl["mn"] * 36.0
    df = pd.DataFrame({"pid": gl["pid"], "gid": gl["gid"]})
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


def fitnn(X, y, wt):
    sw = np.sqrt(wt); w, _ = nnls(X * sw[:, None], y * sw); return w


def beta_fit(z, x, y):
    b = 0.0
    for _ in range(12):
        p = 1 / (1 + np.exp(-(z + b * x))); g = ((p - y) * x).sum() + LAM * b; h = (p * (1 - p) * x * x).sum() + LAM
        b -= g / h
    return b


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


for prop in PROPS:
    tp = time.time(); stat = COL[prop]
    bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, anchor::float anchor, proj_min::float pm, rate36::float r36 from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s and proj_min is not null and rate36 is not null", conn, params=(prop,))
    sg = signals(stat); y = gl[["pid", "gid", stat]].rename(columns={stat: "y"})
    d = bh.merge(sg, on=["pid", "gid"], how="left").merge(y, on=["pid", "gid"], how="inner").dropna()
    d["gd"] = pd.to_datetime(d["gd"]); d = d.sort_values("gd").reset_index(drop=True)
    cols = ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]
    X = np.column_stack([d["anchor"].values, d["r36"].values * d["pm"].values / 36.0] + [d[c].values * d["pm"].values / 36.0 for c in cols])
    yv = d["y"].values.astype(float); wt = 1.0 / np.clip(d["anchor"].values, 0.5, None)
    mo = np.array([str(p) for p in d["gd"].dt.to_period("M")])
    mC = np.full(len(d), np.nan); mD = mC.copy()
    for m in sorted(set(mo)):
        te = mo == m; tr = mo < m
        if tr.sum() < MINTRAIN or te.sum() == 0: continue
        wC = fitnn(X[tr], yv[tr], wt[tr]); wD = fitnn(X[tr][:, :2], yv[tr], wt[tr])
        mC[te] = X[te] @ wC; mD[te] = X[te][:, :2] @ wD
    d["mC"] = mC; d["mD"] = mD; d = d.dropna(subset=["mC", "mD"])
    d["gdk"] = d["gd"].dt.strftime("%Y-%m-%d")
    legs = pd.read_sql("select f.game_date::date gd, f.player_id::text pid, f.side, f.final_hp::float p, t.won::int y from nba_score.final_hp_v2 f join nba_score.cal_truth t on t.game_date=f.game_date and t.player_id=f.player_id and t.prop=f.prop and t.line=f.line and t.side=f.side where f.prop=%s and f.ladder_offset=0", conn, params=(prop,))
    legs["gdk"] = pd.to_datetime(legs["gd"]).dt.strftime("%Y-%m-%d")
    L = legs.merge(d[["gdk", "pid", "mC", "mD"]], on=["gdk", "pid"], how="inner")
    L["x"] = np.where(L["side"] == "Over", 1.0, -1.0) * (L["mC"] - L["mD"]) / np.sqrt(L["mD"].clip(lower=0.05) + 0.5)
    L["z"] = np.log(np.clip(L["p"], 1e-4, 1 - 1e-4) / (1 - np.clip(L["p"], 1e-4, 1 - 1e-4)))
    L["m"] = pd.to_datetime(L["gdk"]).dt.to_period("M").astype(str)
    L = L.sort_values("gdk").reset_index(drop=True)
    pnew = np.full(len(L), np.nan); BETAS = []
    for m in sorted(set(L["m"])):
        te = (L["m"] == m).values; tr = (L["m"] < m).values
        if tr.sum() < 1500: continue
        b = beta_fit(L["z"].values[tr], L["x"].values[tr], L["y"].values[tr].astype(float)); BETAS.append(b)
        pnew[te] = 1 / (1 + np.exp(-(L["z"].values[te] + b * L["x"].values[te])))
    L["pn"] = pnew; L = L.dropna(subset=["pn"])
    L["s"] = np.where(L["gdk"] < "2025-09-01", "s1", np.where(L["gdk"] < "2026-09-01", "s2", "s3"))
    for side in ("Over", "Under"):
        S = L[L["side"] == side]; vals = {}
        for s in ("s1", "s2", "s3"):
            Q = S[S["s"] == s]
            vals[s] = float((ll(Q["pn"].values, Q["y"].values).mean() - ll(Q["p"].values, Q["y"].values).mean()) * 1e4) if len(Q) > 300 else None
        have = [v for v in vals.values() if v is not None]
        tag = "ALLNEG" if have and all(v < 0 for v in have) else "mixed"
        f = lambda v: "None" if v is None else "%+.2f" % v
        print("BML|%s|%s|24-25=%s|25-26=%s|26-27=%s|beta=%.3f|n=%d|%s|%ds" % (prop, side, f(vals["s1"]), f(vals["s2"]), f(vals["s3"]), float(np.mean(BETAS[-6:])) if BETAS else 0.0, len(S), tag, time.time() - tp), flush=True)
print("BML|DONE")
