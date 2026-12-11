"""COMPOSITE BASELINE MIX GRID (coverage plan P2, 2026-12-09). Composite props (pra, pts_reb, pts_ast, reb_ast, stocks, fantasy_score) have anchor-only rows in
baseline_history_v2 (rate36 / proj_min NULL). Here the composite per-game stat is the SUM of the component stats from nba_stats.player_game_log, its signals
(l5..l60, e04..e30, std; shift(1) per player) are the same as for direct props, projected minutes and the production rate come from the component rows
(proj_min = mean over components, prod = sum of component rate36 x multiplier). Same grid, same leave-one-season-out selection, same ladder-level metric
(rungs |offset|<=2, both sides) as research_baseline_mix_grid.py (stage 4). Output: COMPD|prop|..., GRH, GRM lines like stage 4, AUD truncation audit.
env BM_PROPS (default all six), BM_SETS (default min,mid,full), BM_SCHEMES (default exp,t12,t6,hl6), BM_LAMS (default 1,10,100)."""
import os, time, itertools, numpy as np, pandas as pd, psycopg
from scipy.optimize import nnls

# prop: ([(component prop, multiplier)], stat expression on game-log columns)
COMP = {
    "pra": ([("points", 1.0), ("rebounds", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["reb"] + g["ast"]),
    "pts_reb": ([("points", 1.0), ("rebounds", 1.0)], lambda g: g["pts"] + g["reb"]),
    "pts_ast": ([("points", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["ast"]),
    "reb_ast": ([("rebounds", 1.0), ("assists", 1.0)], lambda g: g["reb"] + g["ast"]),
    "stocks": ([("steals", 1.0), ("blocks", 1.0)], lambda g: g["stl"] + g["blk"]),
    "fantasy_score": ([("points", 1.0), ("rebounds", 1.2), ("assists", 1.5), ("steals", 3.0), ("blocks", 3.0), ("turnovers", -1.0)],
                      lambda g: g["pts"] + 1.2 * g["reb"] + 1.5 * g["ast"] + 3.0 * g["stl"] + 3.0 * g["blk"] - g["tov"]),
}
PROPS = [p for p in os.environ.get("BM_PROPS", ",".join(COMP)).split(",") if p in COMP]
MINTRAIN = 3000
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
GL = pd.read_sql("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf from nba_stats.player_game_log where season>='2023-24' and \"min\">0", conn)
GL = GL.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)
ALLSETS = {"min": ["anchor", "prod", "l60", "std"], "mid": ["anchor", "prod", "l20", "l60", "e30", "std"],
           "full": ["anchor", "prod", "l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]}
SETS = {k: ALLSETS[k] for k in os.environ.get("BM_SETS", "min,mid,full").split(",") if k in ALLSETS}
SCHEMES = os.environ.get("BM_SCHEMES", "exp,t12,t6,hl6").split(","); LAMS = [float(x) for x in os.environ.get("BM_LAMS", "1,10,100").split(",")]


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


# LEAK AUDIT on the composite stat (pra): truncated log must give identical signals for every row before the cut
_cut = pd.Timestamp("2025-12-01").date()
GL["_pra"] = COMP["pra"][1](GL)
_f = signals(GL, "_pra"); _t = signals(GL[GL["gd"] < _cut].reset_index(drop=True), "_pra")
_m = _f.merge(_t, on=["pid", "gid"], suffixes=("_f", "_t"))
_bad = max(float(np.nanmax(np.abs(_m[c + "_f"] - _m[c + "_t"]))) for c in ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"])
print("AUD|truncation invariance (pra): max abs diff %.3g over %d rows -> %s" % (_bad, len(_m), "PASS" if _bad < 1e-9 else "FAIL"), flush=True)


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
    tp = time.time(); comps, fn = COMP[prop]
    GL["_stat"] = fn(GL)
    # composite rows (offset 0) + component rows for minutes and production rate
    bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, anchor::float anchor from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s", conn, params=(prop,))
    pmv = None; r36 = None; ok_all = None
    for cp, mult in comps:
        c = pd.read_sql("select player_id::text pid, game_id::text gid, proj_min::float pm, rate36::float r36 from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s and proj_min is not null and rate36 is not null", conn, params=(cp,))
        c = c.drop_duplicates(["pid", "gid"]).rename(columns={"pm": "pm_" + cp, "r36": "r_" + cp})
        bh = bh.merge(c, on=["pid", "gid"], how="left" if prop == "fantasy_score" else "inner")
    if prop == "fantasy_score":
        _GC = {"points": "pts", "rebounds": "reb", "assists": "ast", "steals": "stl", "blocks": "blk", "turnovers": "tov"}
        for cp, _m in comps:
            fs_ = signals(GL, _GC[cp])[["pid", "gid", "l60"]].rename(columns={"l60": "f_" + cp})
            bh = bh.merge(fs_, on=["pid", "gid"], how="left")
            bh["r_" + cp] = bh["r_" + cp].fillna(bh["f_" + cp])
        bh = bh[bh[["pm_" + cp for cp, _m in comps]].notna().any(axis=1)]
    bh["pm"] = bh[["pm_" + cp for cp, _ in comps]].mean(axis=1)
    bh["r36"] = sum(mult * bh["r_" + cp] for cp, mult in comps)
    sg = signals(GL, "_stat"); yy = GL[["pid", "gid", "_stat"]].rename(columns={"_stat": "y"})
    d = bh[["gd", "pid", "gid", "anchor", "pm", "r36"]].merge(sg, on=["pid", "gid"], how="left").merge(yy, on=["pid", "gid"], how="inner").dropna()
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
    print("COMPD|%s|d=%d lad=%d res=%d nanmix=%d seasrows=%s" % (prop, len(d), len(lad), len(res), int(np.isnan(mD).sum()), [int((seas == s).sum()) for s in range(3)]), flush=True)
    for h in range(3):
        oth = [s for s in range(3) if s != h]
        cand = {c: np.nanmean([v[s] for s in oth]) for c, v in res.items() if not np.isnan([v[s] for s in oth]).any()}
        if not cand or np.isnan(res[min(cand, key=cand.get)][h]): continue
        c = min(cand, key=cand.get); print("GRH|%s|heldout=%s|%s|%+.2f" % (prop, names[h], "/".join(map(str, c)), res[c][h]), flush=True)
    full = {c: v for c, v in res.items() if not np.isnan(v).any()}
    if not full:
        full = {c: [(-999.0 if np.isnan(t) else t) for t in v] for c, v in res.items() if not np.isnan(v).all()}
        key = lambda k: max(t for t in full[k] if t != -999.0)
    else:
        key = lambda k: max(full[k])
    if full:
        c = min(full, key=key); v = [(np.nan if t == -999.0 else t) for t in full[c]]
        print("GRM|%s|%s|24-25=%+.2f|25-26=%+.2f|26-27=%+.2f|%s|n=%d|%ds" % (prop, "/".join(map(str, c)), v[0], v[1], v[2], "ALLNEG" if np.nanmax(v) < 0 else "mixed", int(len(z)), time.time() - tp), flush=True)
print("GRM|DONE")
