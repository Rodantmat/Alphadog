"""BASELINE MIX STAGE 3 (owner 2026-12-08 23:03 PT): same as research_baseline_mix_ll.py but measured at the BASELINE level on every ladder rung
(baseline_history_v2 p_more, all offsets, both sides; outcome = actual box-score stat vs line from nba_stats.player_game_log), so all 15 direct props
are covered, thin ones included. Features per (player, game): as-of NNLS means mC (all windows) and mD (anchor + prod EWMA).
x = sgn(side) * (mC - mD) / sqrt(mD + 0.5); p' = sigmoid(logit(p) + beta*x), beta fitted as-of (strictly earlier months, ridge), one beta per prop.
Output: BMB|prop|side|24-25=..|25-26=..|26-27=..|beta=..|n=..|ALLNEG/mixed  (log-loss delta x1e-4, negative = better) and BMO|prop|offset bucket deltas."""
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
    lad = pd.read_sql("select player_id::text pid, game_id::text gid, game_date::date gd, line::float line, ladder_offset off, p_more::float p from nba_score.baseline_history_v2 where period='FULL' and prop=%s and p_more is not null", conn, params=(prop,))
    lad = lad.merge(d[["pid", "gid", "mC", "mD", "y"]], on=["pid", "gid"], how="inner")
    lad["ov"] = (lad["y"] > lad["line"]).astype(float)
    ov = lad.assign(side="Over", pp=lad["p"], yy=lad["ov"], sg=1.0)
    un = lad.assign(side="Under", pp=1 - lad["p"], yy=1 - lad["ov"], sg=-1.0)
    L = pd.concat([ov, un], ignore_index=True)
    L["x"] = L["sg"] * (L["mC"] - L["mD"]) / np.sqrt(L["mD"].clip(lower=0.05) + 0.5)
    pc = np.clip(L["pp"].values, 1e-4, 1 - 1e-4); L["z"] = np.log(pc / (1 - pc))
    L["gdk"] = pd.to_datetime(L["gd"]).dt.strftime("%Y-%m-%d"); L["m"] = L["gdk"].str[:7]
    L = L.sort_values("gdk").reset_index(drop=True)
    pnew = np.full(len(L), np.nan); BETAS = []
    for m in sorted(set(L["m"])):
        te = (L["m"] == m).values; tr = (L["m"] < m).values
        if tr.sum() < 5000: continue
        b = beta_fit(L["z"].values[tr], L["x"].values[tr], L["yy"].values[tr]); BETAS.append(b)
        pnew[te] = 1 / (1 + np.exp(-(L["z"].values[te] + b * L["x"].values[te])))
    L["pn"] = pnew; L = L.dropna(subset=["pn"])
    L["s"] = np.where(L["gdk"] < "2025-09-01", "s1", np.where(L["gdk"] < "2026-09-01", "s2", "s3"))
    f = lambda v: "None" if v is None else "%+.2f" % v
    for side in ("Over", "Under"):
        S = L[L["side"] == side]; vals = {}
        for s in ("s1", "s2", "s3"):
            Q = S[S["s"] == s]
            vals[s] = float((ll(Q["pn"].values, Q["yy"].values).mean() - ll(Q["pp"].values, Q["yy"].values).mean()) * 1e4) if len(Q) > 1000 else None
        have = [v for v in vals.values() if v is not None]
        tag = "ALLNEG" if have and all(v < 0 for v in have) else "mixed"
        print("BMB|%s|%s|24-25=%s|25-26=%s|26-27=%s|beta=%.3f|n=%d|%s|%ds" % (prop, side, f(vals["s1"]), f(vals["s2"]), f(vals["s3"]), float(np.mean(BETAS[-6:])) if BETAS else 0.0, len(S), tag, time.time() - tp), flush=True)
    ab = L["off"].abs()
    for nm, k in (("0", ab == 0), ("1-3", (ab >= 1) & (ab <= 3)), ("4+", ab >= 4)):
        Q = L[k]
        if len(Q) > 1000: print("BMO|%s|off%s|%+.2f|n=%d" % (prop, nm, float((ll(Q["pn"].values, Q["yy"].values).mean() - ll(Q["pp"].values, Q["yy"].values).mean()) * 1e4), len(Q)), flush=True)
print("BMB|DONE")
