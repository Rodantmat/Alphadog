THRS = (0.54, 0.56, 0.575, 0.59, 0.61)
done_masks = set()
def builds(app, sname, score, thr, extra_mask=None, pgs=("ALL", "core4", "combos", "defmisc"), lts=tuple(LTSETS), sides=tuple(SIDEMASK)):
    base = score >= thr
    if extra_mask is not None: base = base & extra_mask
    ix = APPIDX[app]; ix = ix[base[ix]]
    if len(ix) < 200: return
    m_app = np.zeros(len(L), bool); m_app[ix] = True
    for lt in lts:
        m1 = m_app & LTMASK[lt]
        for sd in sides:
            m2 = m1 & SIDEMASK[sd]
            for pg in pgs:
                sub = ix[m2[ix] & PGMASK[pg][ix]]
                if len(sub) < 200: continue
                h = (app, sname, len(sub), int(sub.sum()))
                if h in done_masks: continue
                done_masks.add(h)
                mk_ = np.zeros(len(L), bool); mk_[sub] = True
                run_build(app, score, mk_, dict(model=sname, thr=float(thr), lts=lt, side=sd, pg=pg))
def block(tag, scores, thrs=THRS, **kw):
    for name, sc in scores.items():
        for app in APPS:
            for t in thrs: builds(app, name, sc, t, **kw)
        flush("fast", f"{tag} {name}")
mmf = mmv.astype(np.float32)
noise_ = (np.random.default_rng(3).random(len(L)) * 1e-5).astype(np.float32)
def ev(p): return (p.astype(np.float32) * mmf + noise_).astype(np.float32)
log("=== market")
pm_mkt = X["p_mkt"].astype(np.float32)
MK_SC = {"mkt": ev(pm_mkt)}
MK_SC["mkt_books3"] = np.where(np.nan_to_num(X["books"]) >= 3, MK_SC["mkt"], np.nan).astype(np.float32)
MK_SC["mkt_gap"] = np.where(np.nan_to_num(X["gap_book"]) > 0.05, MK_SC["mkt"], np.nan).astype(np.float32)
MK_SC["mkt_moved"] = np.where(np.nan_to_num(X["line_move"]) < 0, MK_SC["mkt"], np.nan).astype(np.float32)
block("market", MK_SC)
log("=== trailings")
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "research_x_deep_data_trail.py")).read()
seg = src[src.index('N_ = len(L)'):src.index('gate_rows = []')]
exec(seg)
keep_w = {"leg": [5, 10, None], "pps": [10, 20, None], "opp": [10], "team": [10], "lineb": [None], "spreadb": [None], "totalb": [None], "homeb": [None], "posopp": [None], "pvo": [None], "pout": [10], "psp": [None], "prest": [None], "ph": [10]}
def variants(name, w_, n_, fam, min_n=3):
    r = (w_ + 3 * p0) / (n_ + 3); r = np.where(n_ >= min_n, r, np.nan).astype(np.float32)
    do_score(name + "|ev", (r * mmv).astype(np.float32) + noise, fam)
for name, cols, _ in TRAILS:
    if name not in keep_w: continue
    st = keyhist(cols)
    for Nw in keep_w[name]:
        w_, n_ = window(st, Nw); variants(f"{name}{Nw or 'all'}", w_, n_, name)
for nm__, c_ in [("gl5", "gl5_n"), ("gl10", "gl10_n"), ("gl20", "gl20_n"), ("glopp", "glopp_n"), ("glha", "glha_n")]:
    n_ = X[c_]; variants(nm__, (np.nan_to_num(X[nm__]) * n_).astype(np.float32), n_.astype(np.float32), nm__)
save("trail_bands", pd.DataFrame(bands_rows))
log(f"bands tried {band_count['tried']} pass25&26 {band_count['pass']} placebo mean {band_perm.mean():.0f}")
composed = (np.nan_to_num(compose, nan=-1) + 0.01 * np.minimum(agree, 20) / 20 + noise_).astype(np.float32); composed[~np.isfinite(compose)] = np.nan
block("trail", {"trail_composed": composed}, thrs=(0.55, 0.575, 0.60, 0.625))
raw = {}
for tag, N in (("raw_gl10", "gl10"), ("raw_gl20", "gl20"), ("raw_gl5", "gl5"), ("raw_glopp", "glopp")):
    raw[tag] = (ev((np.nan_to_num(X[N]) * X[N + "_n"] + 1.5) / (X[N + "_n"] + 3)))
    raw[tag] = np.where(X[N + "_n"] >= 5, raw[tag], np.nan).astype(np.float32)
st = keyhist(["pid", "prop", "side", "lt", "line"]); w_, n_ = window(st, 10)
for th in (0.8, 0.9):
    raw[f"raw_leg10_ge{int(th*100)}"] = np.where((n_ >= 5) & (w_ >= th * n_ - 1e-6), ev((w_ + 1.5) / (n_ + 3)), np.nan).astype(np.float32)
block("rawform", raw, thrs=(0.0, 0.575, 0.65))
block("trailfam", {"trail_" + f: fam_score[f] + noise_ for f in sorted(fam_score)}, thrs=(0.55, 0.575), pgs=("ALL", "core4", "combos"), lts=("reg", "reg+low", "all"))
log("=== models")
from sklearn.ensemble import HistGradientBoostingClassifier as GBC, HistGradientBoostingRegressor as GBR
from sklearn.linear_model import LogisticRegression
def lgt(p): p = np.clip(p, 0.01, 0.99); return np.log(p / (1 - p))
PUREK = [k for k in X if k not in ("p_mkt", "mkt_exact", "books", "mkt_sd", "n_lines", "gap_book", "mkt_mu_z", "gap_pp", "gap_ud", "n_apps", "line_move", "agree", "compose")]
MKTK = PUREK + ["p_mkt", "mkt_exact", "books", "mkt_sd", "n_lines", "gap_book", "mkt_mu_z", "gap_pp", "gap_ud", "n_apps", "line_move"]
propc = pd.factorize(L.prop)[0].astype(np.float32); ltn = pd.factorize(L["lt"])[0].astype(np.float32)
extra = [line, over.astype(np.float32), propc, ltn]
def matrix(keys, ix): return np.column_stack([X[k][ix] for k in keys] + [e[ix] for e in extra]).astype(np.float32)
def san(A_):
    for j in range(A_.shape[1]):
        v = A_[:, j]; v = v[np.isfinite(v)]
        if not len(v) or v.min() == v.max(): A_[0, j] = 0.0; A_[1, j] = 1.0
    return A_
first = ~L.duplicated(["d", "pid", "prop", "line", "side"]).values
trainable = first & (~void)
months = [m for m in yms if m >= 2025 * 12 + 12]
P = {k: np.full(len(L), np.nan, np.float32) for k in ("gbm_pure", "gbm_mkt", "logit", "dist", "quant")}
LOGK = ["z_ew", "z_med", "z_seas", "z_l5", "gl10", "gl20", "glopp", "z_proj", "oo_z", "vac_ratio", "def_pos_side", "floor_gap", "cv", "hot", "regress", "abs_spread", "b2b", "gap_book", "mkt_mu_z", "gap_pp"]
def logm(ix):
    A_ = np.column_stack([X[k][ix] for k in LOGK] + [lgt(np.nan_to_num(X["p_mkt"][ix], nan=0.5)), np.isfinite(X["p_mkt"][ix]), over[ix], (ltv[ix] == "regular")]).astype(np.float32)
    return np.clip(np.nan_to_num(A_), -10, 10)
GF = ["min_ew", "min_l3", "min_l10", "min_sd", "min_trend", "usg_ew", "usg_trend", "start5", "days_off", "home", "b2b", "g4", "road", "pace10", "opp_pace10", "def10", "opp_def10", "spread", "abs_spread", "total", "implied", "vac_min", "vac_usg", "n_out", "oo_min", "oo_usg", "own_status", "pos_c", "season_day", "altitude", "opp_b2b"]
krow = kidx.reindex(pd.MultiIndex.from_frame(G[["d", "pid"]])).values
kg = krow.astype(np.int64); gsr = K.srow.values[kg]; gd64 = G.d.values
MAINS = ["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "steals", "blocks", "stocks", "turnovers", "fga", "ftm", "fta", "oreb", "dreb", "personal_fouls", "fg3a", "fgm"]
def statm(rows_k, rows_s, s):
    j = SI[s]; base = [F[c][rows_k] for c in GF]
    for nm2 in ("ew", "l5", "l10", "m20", "seas", "sd", "rate"):
        base.append(np.where(rows_s >= 0, S2[nm2][np.maximum(rows_s, 0), j], np.nan))
    return np.column_stack(base).astype(np.float32)
leg_s = K.srow.values[ki]
QS = [0.2, 0.35, 0.5, 0.65, 0.8]; QMAIN = ["points", "rebounds", "assists", "pra"]
qmods = {}
ymv = L.ym.values
for mi, m in enumerate(months):
    start = pd.Timestamp((m - 1) // 12, (m - 1) % 12 + 1, 1)
    te = np.where((ymv == m))[0]
    tr = np.where(trainable & (L.d < start).values)[0]
    if len(tr) < 3000: continue
    rg = np.random.default_rng(m)
    if len(tr) > 350000:
        wts = np.where(per[tr] >= 4, 3.0, 1.0); tr = rg.choice(tr, 350000, replace=False, p=wts / wts.sum())
    for name, keys in (("gbm_pure", PUREK), ("gbm_mkt", MKTK)):
        mdl = GBC(max_iter=150, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=600, l2_regularization=5.0, early_stopping=False, random_state=1)
        mdl.fit(san(matrix(keys, tr)), won[tr])
        for c0 in range(0, len(te), 300000):
            t_ = te[c0:c0 + 300000]; P[name][t_] = mdl.predict_proba(matrix(keys, t_))[:, 1]
    lr = LogisticRegression(C=0.05, max_iter=300).fit(logm(tr), won[tr]); P["logit"][te] = lr.predict_proba(logm(te))[:, 1]
    gtr = np.where(gd64 < np.datetime64(start))[0]
    for s in MAINS:
        t_ = te[(propv[te] == s) & (leg_s[te] >= 0)]
        if not len(t_): continue
        ytr = G[s].values[gtr].astype(float); okg = np.isfinite(ytr) & (gsr[gtr] >= 0)
        Xg = san(statm(kg[gtr][okg], gsr[gtr][okg], s)); yg = np.maximum(ytr[okg], 0)
        rgm = GBR(loss="poisson", max_iter=120, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, early_stopping=False).fit(Xg, yg)
        Xl = statm(ki[t_], leg_s[t_], s); mu = np.clip(rgm.predict(Xl), 0.02, 80)
        mtr = np.clip(rgm.predict(Xg), 0.02, 80); ex = ((yg - mtr) ** 2 - mtr)
        rr_ = float(np.sum(mtr ** 2) / max(np.sum(ex), 1e-6)) if ex.sum() > 0 else 200.0; rr_ = min(max(rr_, 1.0), 200.0)
        k_ = np.floor(line[t_]); po = sps.nbinom.sf(k_, rr_, rr_ / (rr_ + mu))
        P["dist"][t_] = np.where(over[t_], po, 1 - po)
        if s in QMAIN:
            if (mi % 3 == 0) or s not in qmods:
                qmods[s] = [GBR(loss="quantile", quantile=a_, max_iter=80, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=200, early_stopping=False).fit(Xg, yg) for a_ in QS]
            Qp = np.sort(np.column_stack([mm_.predict(Xl) for mm_ in qmods[s]]), axis=1)
            ln_ = np.floor(line[t_]) + 0.5
            cdf = np.array([np.interp(l_, q_, QS, left=0.1, right=0.9) for l_, q_ in zip(ln_, Qp)])
            P["quant"][t_] = np.where(over[t_], 1 - cdf, cdf)
    log(f"month {start.date()} train {len(tr)} test {len(te)}")
def stk(ix): return np.column_stack([lgt(np.nan_to_num(v[ix], nan=0.5)) for v in (pm_mkt, P["dist"], P["gbm_mkt"], P["gbm_pure"], P["logit"])])
P["blend"] = np.full(len(L), np.nan, np.float32); P["ens"] = np.full(len(L), np.nan, np.float32); P["mktdist"] = np.full(len(L), np.nan, np.float32)
have = np.isfinite(P["gbm_mkt"])
for m in months:
    te = np.where((ymv == m) & have)[0]; tr = np.where(have & trainable & (ymv < m))[0]
    if not len(te): continue
    if len(tr) > 5000:
        lr = LogisticRegression(C=0.5, max_iter=300).fit(stk(tr), won[tr]); P["blend"][te] = lr.predict_proba(stk(te))[:, 1]
    Z = stk(te); P["ens"][te] = 1 / (1 + np.exp(-Z[:, :3].mean(1)))
P["mktdist"] = np.where(have, 1 / (1 + np.exp(-(lgt(np.nan_to_num(pm_mkt, nan=0.5)) + lgt(np.nan_to_num(P["dist"], nan=0.5))) / 2)), np.nan).astype(np.float32)
P["mktdist"][~(np.isfinite(pm_mkt) & np.isfinite(P["dist"]))] = np.nan
crow = []
for name, p in list(P.items()) + [("market", pm_mkt)]:
    for j, nm__ in enumerate(PER):
        s = np.where((per == j) & np.isfinite(p) & np.isfinite(pm_mkt) & trainable)[0]
        if len(s) < 500: continue
        ll = lambda pp: float(-(won[s] * np.log(np.clip(pp, .01, .99)) + (1 - won[s]) * np.log(1 - np.clip(pp, .01, .99))).mean())
        top = s[np.argsort(-(p[s] * mmv[s]))[:max(len(s) // 50, 100)]]
        crow.append(dict(model=name, period=nm__, n=len(s), logloss=ll(p[s]), market_logloss=ll(pm_mkt[s]), top2pct_hit=float(won[top].mean()), top2pct_value=float((won[top] * mmv[top]).mean())))
save("calib", pd.DataFrame(crow))
MD = {k: ev(v) for k, v in P.items()}
block("models", {k: MD[k] for k in ("blend", "mktdist", "ens", "gbm_mkt", "dist", "gbm_pure", "quant", "logit")})
agm = np.where((np.nan_to_num(MD["gbm_mkt"]) >= .565) & (np.nan_to_num(MD["mkt"] if "mkt" in MD else MK_SC["mkt"]) >= .545) & (np.nan_to_num(MD["dist"]) >= .565), (MD["gbm_mkt"] + MK_SC["mkt"] + MD["dist"]) / 3, np.nan).astype(np.float32)
MD["mkt"] = MK_SC["mkt"]
agt = np.where(np.nan_to_num(composed) >= .575, MD["mktdist"], np.nan).astype(np.float32)
agr = np.where((np.nan_to_num(MD["mkt"]) >= .555) & (np.nan_to_num(MD["mktdist"]) >= .57) & (np.nan_to_num(raw["raw_gl20"]) >= .55), MD["mkt"], np.nan).astype(np.float32)
block("layers", {"agree3": agm, "trail_x_mktdist": agt, "mkt_dist_form": agr}, thrs=(0.0, 0.575, 0.59))
log("=== signal filters")
nz = lambda k, d=0.0: np.nan_to_num(X[k], nan=d)
FIL = {"noQ": nz("own_status") < 3, "nob2b": nz("b2b") == 0, "close_game": nz("abs_spread", 99) <= 7.5, "blowout": nz("abs_spread") >= 9, "hi_total": nz("total") >= 231, "lo_total": nz("total", 999) <= 224,
       "teammate_out": nz("vac_min") >= 30, "full_team": nz("vac_min") < 1, "stable_min": nz("min_sd", 99) <= 5, "role_up": nz("min_trend") >= 2, "role_down": nz("min_trend") <= -2, "rested": nz("days_off") >= 3,
       "oo_boost": nz("oo_z") >= 0.15, "soft_def": nz("def_pos_side") >= 0.05, "floor": nz("floor_gap") > 0, "vs_form": nz("hot") < -0.2, "with_form": nz("hot") > 0.2, "ref_hi_fta": nz("ref_fta") >= 46, "ref_lo_fta": nz("ref_fta", 999) <= 42,
       "starter": nz("start5") >= 0.8, "bench": nz("start5", 1) <= 0.2, "home": nz("home") == 1, "road": nz("home", 1) == 0}
for fn, fm in FIL.items():
    for base_name, sc in (("mkt", MD["mkt"]), ("blend", MD["blend"]), ("mktdist", MD["mktdist"]), ("trail_composed", composed)):
        for app in APPS:
            for t in (0.56, 0.59): builds(app, f"{base_name}+{fn}", sc, t, extra_mask=fm, pgs=("ALL", "core4", "combos"), lts=("reg", "reg+low", "all"))
    flush("fast", f"filter {fn}")
def honest():
    rows = []
    for (app, k2), lst in R.hon.items():
        a = np.unique(np.round(np.array(lst, float), 6), axis=0)
        t, r25, rA, rB, nB = a.T
        o = np.argsort(-t)
        rules = {"all_eligible": np.arange(len(a)), "pass_25pos_A30": np.where((r25 > 0) & (rA > 30))[0], "top20_t": o[:20], "top100_t": o[:100], "top1000_t": o[:1000]}
        for rn, ix in rules.items():
            if not len(ix): continue
            b = rB[ix]
            rows.append(dict(app=app, kind="real" if k2 == 0 else f"placebo{k2}", rule=rn, strategies=int(len(ix)), mean_b=float(b.mean()), median_b=float(np.median(b)), share_b_pos=float((b > 0).mean()), share_b_45=float((b > 45).mean()), slip_weighted_b=float((b * nB[ix]).sum() / nB[ix].sum())))
    save("honest", pd.DataFrame(rows))
honest()
log("=== batch 2: filter pairs on model scores")
BASE2 = ["noQ", "rested", "nob2b", "vs_form", "teammate_out", "bench", "starter", "stable_min", "role_down", "floor", "close_game"]
import itertools
for fa, fb in itertools.combinations(BASE2, 2):
    fm = FIL[fa] & FIL[fb]
    for base_name, sc in (("blend", MD["blend"]), ("mktdist", MD["mktdist"]), ("gbm_mkt", MD["gbm_mkt"]), ("ens", MD["ens"])):
        for app in APPS:
            for t in (0.56, 0.59): builds(app, f"{base_name}+{fa}+{fb}", sc, t, extra_mask=fm, pgs=("ALL", "core4"), lts=("reg", "reg+low", "all"))
    flush("fast", f"pair {fa} {fb}")
honest()
