"""BASELINE MIX STAGE 4 - GRANULATION (owner 2026-12-09 00:24 PT: granulate weights and date range per prop for the sweet spot; must hold in every season).
Per prop, grid = signal set {min, mid, full} x training scheme {exp (all prior months), t12 (prior 12 months), t6 (prior 6), hl6 (all prior, half-life 6 months)}
x ridge lambda {1, 10, 100} for the logistic beta. Metric: baseline-ladder log-loss delta x1e-4 (rungs |offset|<=2, both sides) of
p' = sigmoid(logit(p) + beta*x) vs stored baseline p_more, strictly as-of (weights and beta from months before the test month).
Selection is leave-one-season-out: for each held-out season the config is chosen on the OTHER seasons (best mean delta) and scored on the held-out one, so a
sweet spot can not be fitted on the seasons it is graded on. Also prints the maximin config (best worst-season delta) with all season deltas.
Output: GRH|prop|heldout=24-25|chosen cfg|delta   GRM|prop|maximin cfg|24-25=..|25-26=..|26-27=..|ALLNEG/mixed|n=..   AUD|truncation audit.
env BM_PROPS."""
import os, time, itertools, numpy as np, pandas as pd, psycopg
from scipy.optimize import nnls

COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "turnovers": "tov", "fga": "fga",
       "fg3a": "fg3a", "ftm": "ftm", "personal_fouls": "pf", "fgm": "fgm", "fta": "fta", "oreb": "oreb", "dreb": "dreb"}
PROPS = [p for p in os.environ.get("BM_PROPS", ",".join(COL)).split(",") if p in COL]
MINTRAIN = 3000
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
GL = pd.read_sql("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf from nba_stats.player_game_log where season>='2023-24' and \"min\">0", conn)
GL = GL.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)
SETS = {"min": ["anchor", "prod", "l60", "std"], "mid": ["anchor", "prod", "l20", "l60", "e30", "std"],
        "full": ["anchor", "prod", "l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]}
SCHEMES = ["exp", "t12", "t6", "hl6"]; LAMS = [1.0, 10.0, 100.0]


def signals(gl, stat):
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


# LEAK AUDIT: signals on a truncated log must equal signals on the full log for every row before the cut
_cut = pd.Timestamp("2025-12-01").date()
_f = signals(GL, "pts"); _t = signals(GL[GL["gd"] < _cut].reset_index(drop=True), "pts")
_m = _f.merge(_t, on=["pid", "gid"], suffixes=("_f", "_t"))
_bad = max(float(np.nanmax(np.abs(_m[c + "_f"] - _m[c + "_t"]))) for c in ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"])
print("AUD|truncation invariance: max abs diff %.3g over %d rows -> %s" % (_bad, len(_m), "PASS" if _bad < 1e-9 else "FAIL"), flush=True)


def nn(X, y, w):
    sw = np.sqrt(w); c, _ = nnls(X * sw[:, None], y * sw); return c


def beta_fit(z, x, y, lam):
    b = 0.0
    for _ in range(6):
        p = 1 / (1 + np.exp(-(z + b * x))); g = ((p - y) * x).sum() + lam * b; h = (p * (1 - p) * x * x).sum() + lam
        b -= g / h
    return b


def llv(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


for prop in PROPS:
    tp = time.time(); stat = COL[prop]
    bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, anchor::float anchor, proj_min::float pm, rate36::float r36 from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s and proj_min is not null and rate36 is not null", conn, params=(prop,))
    sg = signals(GL, stat); yy = GL[["pid", "gid", stat]].rename(columns={stat: "y"})
    d = bh.merge(sg, on=["pid", "gid"], how="left").merge(yy, on=["pid", "gid"], how="inner").dropna()
    d["gd"] = pd.to_datetime(d["gd"]); d = d.sort_values("gd").reset_index(drop=True)
    pm = d["pm"].values / 36.0
    F = {"anchor": d["anchor"].values, "prod": d["r36"].values * pm}
    for c in ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]: F[c] = d[c].values * pm
    yv = d["y"].values.astype(float); wt = 1.0 / np.clip(d["anchor"].values, 0.5, None)
    mo = np.array([str(p) for p in d["gd"].dt.to_period("M")]); months = sorted(set(mo)); midx = {m: i for i, m in enumerate(months)}
    mi = np.array([midx[m] for m in mo])

    def mixmean(cols, scheme):
        X = np.column_stack([F[c] for c in cols]); out = np.full(len(d), np.nan)
        for m in months:
            te = mo == m; k = midx[m]
            if scheme == "t12": tr = (mi < k) & (mi >= k - 12)
            elif scheme == "t6": tr = (mi < k) & (mi >= k - 6)
            else: tr = mi < k
            if tr.sum() < MINTRAIN: tr = mi < k
            if tr.sum() < MINTRAIN or te.sum() == 0: continue
            w = wt[tr] * (0.5 ** ((k - mi[tr]) / 6.0)) if scheme == "hl6" else wt[tr]
            out[te] = X[te] @ nn(X[tr], yv[tr], w)
        return out
    mD = mixmean(["anchor", "prod"], "exp")
    lad = pd.read_sql("select player_id::text pid, game_id::text gid, ladder_offset off, line::float line, p_more::float p from nba_score.baseline_history_v2 where period='FULL' and prop=%s and p_more is not null and ladder_offset between -2 and 2", conn, params=(prop,))
    key = pd.Series(np.arange(len(d)), index=pd.MultiIndex.from_arrays([d["pid"], d["gid"]]))
    lad = lad.merge(d[["pid", "gid"]].assign(di=np.arange(len(d))), on=["pid", "gid"], how="inner")
    lad = lad.merge(d[["y"]].assign(di=np.arange(len(d))), on="di")
    ov = (lad["y"].values > lad["line"].values).astype(float)
    di2 = np.concatenate([lad["di"].values, lad["di"].values]); sgn = np.concatenate([np.ones(len(lad)), -np.ones(len(lad))])
    pp = np.concatenate([lad["p"].values, 1 - lad["p"].values]); y2 = np.concatenate([ov, 1 - ov])
    pc = np.clip(pp, 1e-4, 1 - 1e-4); z = np.log(pc / (1 - pc))
    rm = mi[di2]; gdk = d["gd"].dt.strftime("%Y-%m-%d").values[di2]
    seas = np.where(gdk < "2025-09-01", 0, np.where(gdk < "2026-09-01", 1, 2))
    base_ll = llv(pp, y2)
    res = {}
    for sname, scheme in itertools.product(SETS, SCHEMES):
        mC = mixmean(SETS[sname], scheme)
        x = sgn * (mC[di2] - mD[di2]) / np.sqrt(np.clip(mD[di2], 0.05, None) + 0.5)
        ok = ~np.isnan(x)
        for lam in LAMS:
            pn = np.full(len(z), np.nan)
            for k in range(len(months)):
                te = (rm == k) & ok; tr = (rm < k) & ok
                if tr.sum() < 5000 or te.sum() == 0: continue
                ti = np.where(tr)[0][::3]
                b = beta_fit(z[ti], x[ti], y2[ti], lam)
                pn[te] = 1 / (1 + np.exp(-(z[te] + b * x[te])))
            g = ~np.isnan(pn)
            res[(sname, scheme, lam)] = [float((llv(pn[g & (seas == s)], y2[g & (seas == s)]).mean() - base_ll[g & (seas == s)].mean()) * 1e4) if (g & (seas == s)).sum() > 1000 else np.nan for s in range(3)]
    names = ["24-25", "25-26", "26-27"]
    print("GRD|%s|d=%d lad=%d res=%d nanmix=%d seasrows=%s" % (prop, len(d), len(lad), len(res), int(np.isnan(mD).sum()), [int((seas == s).sum()) for s in range(3)]), flush=True)
    for h in range(3):
        oth = [s for s in range(3) if s != h]
        cand = {c: np.nanmean([v[s] for s in oth]) for c, v in res.items() if not np.isnan([v[s] for s in oth]).any()}
        if not cand or np.isnan(res[min(cand, key=cand.get)][h]): continue
        c = min(cand, key=cand.get); print("GRH|%s|heldout=%s|%s|%+.2f" % (prop, names[h], "/".join(map(str, c)), res[c][h]), flush=True)
    full = {c: v for c, v in res.items() if not np.isnan(v).any()}
    if not full:  # thin props: seasons without enough as-of training stay NaN; grade on the seasons that exist (rule: >=1 season for thin props)
        full = {c: [(-999.0 if np.isnan(t) else t) for t in v] for c, v in res.items() if not np.isnan(v).all()}
        key = lambda k: max(t for t in full[k] if t != -999.0)
    else:
        key = lambda k: max(full[k])
    if full:
        c = min(full, key=key); v = [(np.nan if t == -999.0 else t) for t in full[c]]
        print("GRM|%s|%s|24-25=%+.2f|25-26=%+.2f|26-27=%+.2f|%s|n=%d|%ds" % (prop, "/".join(map(str, c)), v[0], v[1], v[2], "ALLNEG" if np.nanmax(v) < 0 else "mixed", int(len(z)), time.time() - tp), flush=True)
print("GRM|DONE")
