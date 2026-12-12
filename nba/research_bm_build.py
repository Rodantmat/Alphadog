"""LL0 BASELINE MIX - coefficient builder (owner directive 2026-12-08 23:03 / 2026-12-09 00:24 PT).
Builds nba_score.baseline_mix_coef(prop, mo, kind, signal, w): per prop and per month (mo = first day of the month the coefficients APPLY to), strictly as-of
(trained on months before mo only): kind 'C' = NNLS weights of the prop's sweet-spot signal set, kind 'D' = NNLS weights of [anchor, prod], kind 'B' signal 'beta' = ridge logit slope.
LL0 apply: p' = sigmoid(logit(p_more) + beta * x), x = sgn(side) * (mC - mD) / sqrt(max(mD,0.05) + 0.5), m* = sum_w w*signal*proj_min/36 (anchor / rate36*pm/36 / rolling signals*pm/36).
Months with too little training have NO row -> layer inactive -> p unchanged (deterministic live and back).
Sweet spots (stage 4, run 48260708399 / 48277041775): CFG below = set/scheme/lambda. Prints BMR|prop|24-25=..|25-26=..|26-27=.. (reproduction of the grid delta, x1e-4) so the build is checked against the study.
env BM_PROPS (default all in CFG), BM_WRITE=1 to write the table (default dry run)."""
import os, time, numpy as np, pandas as pd, psycopg
from scipy.optimize import nnls

COL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "blocks": "blk", "steals": "stl", "turnovers": "tov", "fga": "fga",
       "fg3a": "fg3a", "ftm": "ftm", "personal_fouls": "pf", "fgm": "fgm", "fta": "fta", "oreb": "oreb", "dreb": "dreb"}
CFG = {"points": ("mid", "hl6", 10.0), "rebounds": ("full", "exp", 1.0), "assists": ("full", "t12", 1.0), "threes_made": ("min", "t12", 10.0),
       "blocks": ("full", "t6", 1.0), "steals": ("mid", "t12", 1.0), "turnovers": ("full", "t12", 10.0), "fga": ("full", "exp", 1.0),
       "fg3a": ("full", "exp", 10.0), "ftm": ("min", "hl6", 100.0), "personal_fouls": ("mid", "t12", 100.0), "dreb": ("full", "exp", 1.0),
       "fgm": ("min", "exp", 100.0), "fta": ("min", "hl6", 10.0), "oreb": ("mid", "exp", 1.0)}
SETS = {"min": ["anchor", "prod", "l60", "std"], "mid": ["anchor", "prod", "l20", "l60", "e30", "std"],
        "full": ["anchor", "prod", "l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]}
# COMPOSITES (coverage plan P2): stat = sum of component game-log stats; minutes and production rate come from the component baseline rows (same as research_comp_grid.py)
COMP = {
    "pra": ([("points", 1.0), ("rebounds", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["reb"] + g["ast"]),
    "pts_reb": ([("points", 1.0), ("rebounds", 1.0)], lambda g: g["pts"] + g["reb"]),
    "pts_ast": ([("points", 1.0), ("assists", 1.0)], lambda g: g["pts"] + g["ast"]),
    "reb_ast": ([("rebounds", 1.0), ("assists", 1.0)], lambda g: g["reb"] + g["ast"]),
    "stocks": ([("steals", 1.0), ("blocks", 1.0)], lambda g: g["stl"] + g["blk"]),
    "fantasy_score": ([("points", 1.0), ("rebounds", 1.2), ("assists", 1.5), ("steals", 3.0), ("blocks", 3.0), ("turnovers", -1.0)],
                      lambda g: g["pts"] + 1.2 * g["reb"] + 1.5 * g["ast"] + 3.0 * g["stl"] + 3.0 * g["blk"] - g["tov"]),
}
CFG.update({"pra": ("full", "exp", 10.0), "pts_reb": ("mid", "hl6", 100.0), "pts_ast": ("mid", "hl6", 100.0), "reb_ast": ("min", "exp", 10.0), "stocks": ("mid", "t12", 10.0), "fantasy_score": ("full", "t6", 1.0)})


def comp_bh(prop):
    comps, _ = COMP[prop]
    bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, anchor::float anchor from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s", conn, params=(prop,))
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
    bh["pm"] = bh[["pm_" + cp for cp, _m in comps]].mean(axis=1)
    bh["r36"] = sum(mult * bh["r_" + cp] for cp, mult in comps)
    return bh[["gd", "pid", "gid", "anchor", "pm", "r36"]]


COL.update({"two_pointers_made": "fg2m", "two_pointers_attempted": "fg2a"})
CFG.update({"two_pointers_made": ("full", "exp", 10.0), "two_pointers_attempted": ("full", "exp", 10.0)})
for _kv in [x for x in os.environ.get("BM_CFG", "").split(",") if x]:  # BM_CFG=prop:set:scheme:lam,... grid override (study only)
    _p, _s, _sc, _l = _kv.split(":"); CFG[_p] = (_s, _sc, float(_l))
PROPS = [p for p in os.environ.get("BM_PROPS", ",".join(CFG)).split(",") if p in CFG]
WRITE = os.environ.get("BM_WRITE", "0") == "1"
MINTRAIN = 3000
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
GL = pd.read_sql("select nba_player_id::text pid, game_id::text gid, season, game_date::date gd, \"min\"::float mn, pts,reb,ast,fg3m,fg3a,blk,stl,tov,fga,fgm,ftm,fta,oreb,dreb,pf from nba_stats.player_game_log where season>='2023-24' and \"min\">0", conn)
GL = GL.sort_values(["pid", "gd", "gid"]).reset_index(drop=True)
GL["fg2m"] = GL["fgm"] - GL["fg3m"]; GL["fg2a"] = GL["fga"] - GL["fg3a"]  # derived props two_pointers_made / two_pointers_attempted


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


out_rows = []
for prop in PROPS:
    tp = time.time(); sname, scheme, lam = CFG[prop]; cols = SETS[sname]
    if prop in COMP:
        GL["_stat"] = COMP[prop][1](GL); stat = "_stat"; bh = comp_bh(prop)
    else:
        stat = COL[prop]
        bh = pd.read_sql("select game_date::date gd, player_id::text pid, game_id::text gid, anchor::float anchor, proj_min::float pm, rate36::float r36 from nba_score.baseline_history_v2 where ladder_offset=0 and period='FULL' and prop=%s and proj_min is not null and rate36 is not null", conn, params=(prop,))
    sg = signals(GL, stat); yy = GL[["pid", "gid", stat]].rename(columns={stat: "y"})
    d = bh.merge(sg, on=["pid", "gid"], how="left").merge(yy, on=["pid", "gid"], how="inner").dropna()
    d["gd"] = pd.to_datetime(d["gd"]); d = d.sort_values("gd").reset_index(drop=True)
    pm = d["pm"].values / 36.0
    F = {"anchor": d["anchor"].values, "prod": d["r36"].values * pm}
    for c in ["l5", "l10", "l20", "l40", "l60", "e04", "e08", "e16", "e30", "std"]: F[c] = d[c].values * pm
    yv = d["y"].values.astype(float); wt = 1.0 / np.clip(d["anchor"].values, 0.5, None)
    mo = np.array([str(p) for p in d["gd"].dt.to_period("M")]); months = sorted(set(list(mo) + [m_ for m_ in os.environ.get("BM_NEXTMO", "").split(",") if m_])); midx = {m: i for i, m in enumerate(months)}  # BM_NEXTMO=2027-01 adds a future month (no test rows) so its coefficients, trained only on earlier months, exist BEFORE its first slate
    mi = np.array([midx[m] for m in mo])
    coefs = {}  # month index -> (wC, wD) ; only months with enough training

    def mixmean(cl, sch, key):
        X = np.column_stack([F[c] for c in cl]); out = np.full(len(d), np.nan)
        for m in months:
            te = mo == m; k = midx[m]
            if sch == "t12": tr = (mi < k) & (mi >= k - 12)
            elif sch == "t6": tr = (mi < k) & (mi >= k - 6)
            else: tr = mi < k
            if tr.sum() < MINTRAIN: tr = mi < k
            if tr.sum() < MINTRAIN: continue
            w = wt[tr] * (0.5 ** ((k - mi[tr]) / 6.0)) if sch == "hl6" else wt[tr]
            c = nn(X[tr], yv[tr], w); out[te] = X[te] @ c; coefs[(key, k)] = c
        return out
    mD = mixmean(["anchor", "prod"], "exp", "D"); mC = mixmean(cols, scheme, "C")
    lad = pd.read_sql("select player_id::text pid, game_id::text gid, ladder_offset off, line::float line, coalesce(p_pre_ll0, p_more)::float p from nba_score.baseline_history_v2 where period='FULL' and prop=%s and p_more is not null and ladder_offset between -2 and 2", conn, params=(prop,))
    lad = lad.merge(d[["pid", "gid"]].assign(di=np.arange(len(d))), on=["pid", "gid"], how="inner")
    lad = lad.merge(d[["y"]].assign(di=np.arange(len(d))), on="di")
    ov = (lad["y"].values > lad["line"].values).astype(float)
    di2 = np.concatenate([lad["di"].values, lad["di"].values]); sgn = np.concatenate([np.ones(len(lad)), -np.ones(len(lad))])
    pp = np.concatenate([lad["p"].values, 1 - lad["p"].values]); y2 = np.concatenate([ov, 1 - ov])
    pc = np.clip(pp, 1e-4, 1 - 1e-4); z = np.log(pc / (1 - pc))
    rm = mi[di2]; gdk = d["gd"].dt.strftime("%Y-%m-%d").values[di2]
    seas = np.where(gdk < "2025-09-01", 0, np.where(gdk < "2026-09-01", 1, 2))
    x = sgn * (mC[di2] - mD[di2]) / np.sqrt(np.clip(mD[di2], 0.05, None) + 0.5)
    ok = ~np.isnan(x); pn = np.full(len(z), np.nan); betas = {}
    for k in range(len(months)):
        te = (rm == k) & ok; tr = (rm < k) & ok
        if tr.sum() < 5000: continue
        ti = np.where(tr)[0][::3]
        b = beta_fit(z[ti], x[ti], y2[ti], lam); betas[k] = b
        if te.sum(): pn[te] = 1 / (1 + np.exp(-(z[te] + b * x[te])))
    g = ~np.isnan(pn); base_ll = llv(pp, y2)
    dl = [float((llv(pn[g & (seas == s)], y2[g & (seas == s)]).mean() - base_ll[g & (seas == s)].mean()) * 1e4) if (g & (seas == s)).sum() > 1000 else float("nan") for s in range(3)]
    print("BMR|%s|%s/%s/%g|24-25=%+.2f|25-26=%+.2f|26-27=%+.2f|months_with_beta=%d|%ds" % (prop, sname, scheme, lam, dl[0], dl[1], dl[2], len(betas), time.time() - tp), flush=True)
    # rows to store: a month is ACTIVE only if C, D and beta all exist
    for k, b in betas.items():
        if ("C", k) not in coefs or ("D", k) not in coefs: continue
        m0 = months[k] + "-01"
        for c_, w_ in zip(cols, coefs[("C", k)]): out_rows.append((prop, m0, "C", c_, float(w_)))
        for c_, w_ in zip(["anchor", "prod"], coefs[("D", k)]): out_rows.append((prop, m0, "D", c_, float(w_)))
        out_rows.append((prop, m0, "B", "beta", float(b)))
ONLYMO = [m for m in os.environ.get("BM_ONLYMO", "").split(",") if m]  # e.g. 2027-01 : append-only monthly roll-forward (touches ONLY those months)
BSCALE = {kv.split(":")[0]: float(kv.split(":")[1]) for kv in os.environ.get("BM_BSCALE", "").split(",") if ":" in kv}  # e.g. pts_reb:0.5,fta:0.5 (owner-kept half strength)
if BSCALE:
    out_rows = [(p_, m_, k_, s_, (w_ * BSCALE.get(p_, 1.0) if k_ == "B" else w_)) for (p_, m_, k_, s_, w_) in out_rows]
if ONLYMO:
    out_rows = [r for r in out_rows if r[1][:7] in ONLYMO]
if WRITE:
    with conn.cursor() as cc:
        cc.execute("CREATE TABLE IF NOT EXISTS nba_score.baseline_mix_coef (prop text, mo date, kind text, signal text, w float8, PRIMARY KEY (prop, mo, kind, signal))")
        if ONLYMO:
            for p in PROPS:
                for m in ONLYMO: cc.execute("DELETE FROM nba_score.baseline_mix_coef WHERE prop=%s AND to_char(mo,'YYYY-MM')=%s", (p, m))
        else:
            for p in PROPS: cc.execute("DELETE FROM nba_score.baseline_mix_coef WHERE prop=%s", (p,))
        cc.executemany("INSERT INTO nba_score.baseline_mix_coef (prop, mo, kind, signal, w) VALUES (%s,%s,%s,%s,%s)", out_rows)
    print("BMR|written %d rows" % len(out_rows), flush=True)
print("BMR|DONE", flush=True)
