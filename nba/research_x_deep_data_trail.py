N_ = len(L)
hist = (~void) & (~L.derived.values)
hdf = L.loc[hist, ["d", "pid", "prop", "side", "line", "lt"]]
hmask = np.zeros(N_, bool); hmask[hdf.drop_duplicates().index.values] = True
dayn = L.d.values.astype("datetime64[D]").astype(np.int64)
spv = np.nan_to_num(X["abs_spread"], nan=-1); totv = np.nan_to_num(X["total"], nan=-1)
L["spb"] = np.digitize(spv, [0, 3.5, 7.5, 11.5]); L["tob"] = np.digitize(totv, [0, 221, 228, 235]); L["hm"] = np.nan_to_num(X["home"], nan=-1).astype(int)
L["b2"] = np.nan_to_num(X["b2b"], nan=0).astype(int); L["pos"] = L.pid.map(posmap).fillna("F"); L["dow"] = L.d.dt.dayofweek
L["ref"] = leadref[ki]; L["outf"] = np.digitize(np.nan_to_num(X["vac_min"], nan=0), [1, 30, 60]); L["mband"] = np.digitize(mult, [1.2, 1.5, 1.7, 1.85, 2.1, 2.7, 4])
L["rst"] = np.digitize(np.nan_to_num(X["days_off"], nan=2), [2, 3, 5])
def keyhist(cols):
    code = L.groupby(cols, sort=False, dropna=False).ngroup().values.astype(np.int64)
    comp = code * 100000 + dayn
    h = pd.DataFrame({"c": comp[hmask], "w": won[hmask].astype(float)}).groupby("c").w.agg(["sum", "size"])
    hc = h.index.values; cw = np.concatenate([[0], np.cumsum(h["sum"].values)]); cn = np.concatenate([[0], np.cumsum(h["size"].values)])
    hk = hc // 100000
    startpos = np.searchsorted(hk, code, "left"); endpos = np.searchsorted(hc, comp, "left")
    return cw, cn, startpos, endpos
def window(state, N):
    cw, cn, a, b = state
    lo = a if N is None else np.maximum(a, b - N)
    return (cw[b] - cw[lo]).astype(np.float32), (cn[b] - cn[lo]).astype(np.float32)
TRAILS = [
    ("leg", ["pid", "prop", "side", "lt", "line"], [5, 10, 20, None]),
    ("pps", ["pid", "prop", "side"], [5, 10, 20, None]),
    ("ppsl", ["pid", "prop", "side", "lt"], [10, None]),
    ("ps", ["pid", "side"], [10, 30, None]),
    ("opp", ["opp", "prop", "side", "lt"], [10, 30, None]),
    ("team", ["tri", "prop", "side"], [10, None]),
    ("lineb", ["prop", "side", "line", "lt"], [30, None]),
    ("spreadb", ["prop", "side", "lt", "spb"], [None]),
    ("totalb", ["prop", "side", "lt", "tob"], [None]),
    ("homeb", ["prop", "side", "lt", "hm"], [None]),
    ("b2bb", ["prop", "side", "lt", "b2"], [None]),
    ("posopp", ["pos", "opp", "prop", "side"], [30, None]),
    ("dowb", ["prop", "side", "lt", "dow"], [None]),
    ("refb", ["ref", "prop", "side"], [None]),
    ("multb", ["prop", "side", "mband"], [None]),
    ("ph", ["pid", "prop", "side", "hm"], [10, None]),
    ("pvo", ["pid", "opp", "prop", "side"], [None]),
    ("pout", ["pid", "prop", "side", "outf"], [10, None]),
    ("psp", ["pid", "prop", "side", "spb"], [10, None]),
    ("prest", ["pid", "prop", "side", "rst"], [10, None]),
]
base_rate = {k: float(won[hmask & (ltv == k) & (per <= 1)].mean()) if (hmask & (ltv == k) & (per <= 1)).sum() > 100 else 0.5 for k in np.unique(ltv)}
p0 = pd.Series(ltv).map(base_rate).values.astype(np.float32)
DEPTH = [1, 2, 3, 5, 8, 10, 15, 20, 30, 50]; ND = len(DEPTH)
ym = L.ym.values; yms = np.unique(ym[per >= 0]); ymi = np.searchsorted(yms, ym); NY = len(yms)
season_of_ym = np.array([((y - 1) // 12) if ((y - 1) % 12 + 1) >= 7 else ((y - 1) // 12 - 1) for y in yms])
WT = np.zeros((NY, NY))
for i in range(NY):
    for j in range(i):
        gap = season_of_ym[i] - season_of_ym[j]; WT[i, j] = {0: 1.0, 1: 0.5}.get(int(gap), 0.25)
ld = pd.MultiIndex.from_arrays([L.app, L.prop, L["lt"], L.side]); gc1, gu1 = pd.factorize(ld)
ld2 = pd.MultiIndex.from_arrays([L.app, L["lt"], L.side]); gc2, gu2 = pd.factorize(ld2)
GROUPS = [(gc1.astype(np.int64), [tuple(x) for x in gu1]), (gc2.astype(np.int64), [(a, "ALL", b, c) for a, b, c in gu2])]
noise = rng.random(N_).astype(np.float32) * 1e-5
valid = (~void) & (per >= 0)
vv = (won * np.where(mmv > 0, mmv, 1)).astype(np.float64); vvP = WP.astype(np.float64) * mmv[None, :]
BE = 0.565
bands_rows = []; band_count = collections.Counter(); band_perm = np.zeros(5)
fam_score = {}; compose = np.full(N_, np.nan, np.float32); agree = np.zeros(N_, np.float32)
def ranks(score, gc):
    ix = np.where((per >= 0) & np.isfinite(score))[0]
    o = np.lexsort((-score[ix], day_codes[ix], gc[ix])); s = ix[o]
    key = gc[s] * 100000 + day_codes[s]
    st_ = np.r_[0, np.where(np.diff(key))[0] + 1]
    rk = np.arange(len(s)) - np.repeat(st_, np.diff(np.r_[st_, len(s)]))
    return s, rk
def do_score(name, score, fam):
    global compose
    best_leg = np.full(N_, np.nan, np.float32)
    for gi, (gc, labels) in enumerate(GROUPS):
        s, rk = ranks(score, gc)
        b = np.searchsorted(DEPTH, rk + 1); keep = b < ND; s = s[keep]; b = b[keep]
        ng = len(labels); v_ = valid[s]
        idx = (gc[s] * ND + b)
        def agg(col, weights, ncol):
            return np.bincount(idx * ncol + col, weights, ng * ND * ncol).reshape(ng, ND, ncol).cumsum(1)
        n = agg(per[s], v_.astype(float), 6); w = agg(per[s], v_ * won[s], 6); val = agg(per[s], v_ * vv[s], 6)
        ms = agg(per[s], v_ * mult[s], 6)
        n25 = n[..., 2] + n[..., 3]; n26 = n[..., 4] + n[..., 5]
        with np.errstate(all="ignore"):
            v25 = (val[..., 2] + val[..., 3]) / n25; v26 = (val[..., 4] + val[..., 5]) / n26; v24 = (val[..., 0] + val[..., 1]) / (n[..., 0] + n[..., 1])
            vA = val[..., 4] / n[..., 4]; vB = val[..., 5] / n[..., 5]
        elig = (n25 >= 100) & (n26 >= 50)
        band_count["tried"] += int(elig.sum()); band_count["pass"] += int((elig & (v25 > BE) & (v26 > BE)).sum()); band_count["near"] += int((elig & (v25 > .535) & (v26 > .535)).sum())
        for k_ in range(5):
            pv = vvP[k_][s]; pval = agg(per[s], v_ * pv, 6)
            with np.errstate(all="ignore"):
                band_perm[k_] += int((elig & ((pval[..., 2] + pval[..., 3]) / n25 > BE) & ((pval[..., 4] + pval[..., 5]) / n26 > BE)).sum())
        ok = elig & (np.nan_to_num(v25) > .545) & (np.nan_to_num(v26) > .545)
        for g_, k_ in zip(*np.where(ok)):
            lab = labels[g_]
            r_ = dict(trail=name, app=lab[0], prop=lab[1], lt=lab[2], side=lab[3], depth=DEPTH[k_], v24=v24[g_, k_], v25=v25[g_, k_], v26=v26[g_, k_], v26A=vA[g_, k_], v26B=vB[g_, k_],
                      n24=int(n[g_, k_, 0] + n[g_, k_, 1]), n25=int(n25[g_, k_]), n26=int(n26[g_, k_]))
            with np.errstate(all="ignore"):
                for j, nm__ in enumerate(PER): r_["hit" + nm__] = w[g_, k_, j] / n[g_, k_, j]; r_["mult" + nm__] = ms[g_, k_, j] / n[g_, k_, j]
            bands_rows.append(r_)
        nm_m = agg(ymi[s], v_.astype(float), NY); vl_m = agg(ymi[s], v_ * vv[s], NY)
        wn = nm_m @ WT.T; wv = vl_m @ WT.T
        prior = ((wv + 100 * 0.50) / (wn + 100)).astype(np.float32); prior[wn < 60] = np.nan
        pm_ = np.fmax.accumulate(prior[:, ::-1, :], axis=1)[:, ::-1, :]
        val_leg = pm_[gc[s], b, ymi[s]]
        best_leg[s] = np.fmax(best_leg[s], val_leg)
    fam_score[fam] = np.fmax(fam_score.get(fam, np.full(N_, np.nan, np.float32)), best_leg)
    agree[:] = agree + (np.nan_to_num(best_leg) >= 0.57)
    compose = np.fmax(compose, best_leg)
gate_rows = []
