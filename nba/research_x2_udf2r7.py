#!/usr/bin/env python3
"""X2 UDF2R7: Underdog 2-pick Standard candidate ranked by the final score f2.1, three seasons. Research only, paper only, NBA.
Own loader and rankers; slip builder, official settlement and metrics are imported (not edited) from research_x2_slate7 /
research_x2_settle so the exposure rules are identical. p_adj = research_x2_final.build (availability-adjusted baseline, as PORT2).
Writes only nba_research.x2_udf2r7_out (aggregates). Run: nba-research-run.yml script=research_x2_udf2r7.py"""
import json, math, os, time
import multiprocessing as mp
import numpy as np
import pandas as pd
import research_x2_slate7 as S7

T0 = time.time()
END = "2026-12-22"
BE = math.sqrt(1 / 3.5)
NS = "nba_research."
OUT = []
G1 = int(os.environ.get("G1", "200"))      # random pairings, headline cells
G2 = int(os.environ.get("G2", "60"))       # random pairings, neighbour cells
NPERM = int(os.environ.get("NPERM", "500"))
PER = S7.PER + [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30")]
S7.PER = PER


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))


# ------------------------------------------------------------------ load
def raw_load():
    import research_x2_final as F
    c = F.conn()
    B = F.load_base(c, f"game_date BETWEEN '2024-10-01' AND '{END}'")
    PHID = F.phi_defaults(B)
    log("base rows", len(B["t"]), "avail", len(B["av"]))
    parts = []
    for m in pd.period_range("2024-10", END[:7], freq="M"):
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), END)
        raw = F.q(c, "SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, "
                     "l.mult_src, l.mult_model, l.p_mkt, l.n_books, l.team, l.game_id game, s.status::text status, l.side_status ss, l.special sp, "
                     "l.prediction_market::int pm "
                     f"FROM {NS}x2_legs l JOIN {NS}x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                     f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.app='underdog' AND l.playable IS NOT FALSE AND l.is_alt IS NOT TRUE "
                     "AND l.line_type IN ('regular','lower_payout','higher_payout')")
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        X = F.build(raw, B, PHID)
        parts.append(X[["d", "nk", "prop", "line", "side", "lt", "mult", "team", "game", "status", "ss", "sp", "pm", "p_adj"]].copy())
        log(m, len(X))
    L = pd.concat(parts, ignore_index=True)
    sc = F.q(c, f"SELECT s.game_date d, n.name_key nk, p.prop, s.line, s.side::text side, s.p_win pw, s.p_win_latest pwl, s.p_base pb "
                f"FROM {NS}x2_final2_scores s JOIN {NS}x2_final2_names n USING (nk_id) JOIN {NS}x2_final2_props p USING (prop_id) "
                f"WHERE s.app=1 AND s.game_date<='{END}'")
    sc["d"] = sc.d.astype(str).str[:10]
    for X in (L, sc):
        X["l2"] = X.line.astype(float).round(2)
    K = ["d", "nk", "prop", "l2", "side"]
    n0 = len(L)
    L = L.merge(sc.drop(columns="line").drop_duplicates(K), on=K, how="left")
    assert len(L) == n0
    slate = F.q(c, f"SELECT game_date d, count(DISTINCT game_id) g FROM {NS}x2_legs WHERE app IN ('underdog','prizepicks') AND game_date<='{END}' GROUP BY 1")
    slate = {str(d)[:10]: int(g) for d, g in zip(slate.d, slate.g)}
    port = F.q(c, f"SELECT d, rank, nk, prop, line, team, game, status, p::float8 p FROM {NS}x2_port2_legs WHERE app='underdog' AND side='U' AND d<='{END}'")
    port["d"] = port.d.astype(str).str[:10]
    daily = F.q(c, f"SELECT game_date d, name_key nk, prop, line, mult, p_win pw, pre_tip::int pre, play_rank FROM {NS}x2_daily_final2 "
                   "WHERE app='underdog' AND side='U' AND play_ok AND line>0")
    daily["d"] = daily.d.astype(str).str[:10]
    mods = F.q(c, f"SELECT month, fitted_at::text f, data->>'n' n FROM {NS}x2_final2_models WHERE kind='final' AND fv=201 ORDER BY month")
    emit("wf", months=[[r.month, r.n, str(r.f)[:16]] for r in mods.itertuples()])
    log("legs", len(L), "scores", len(sc))
    return c, L, slate, port, daily


# ------------------------------------------------------------------ pools
GL = {}


def season(d):
    return "24-25" if d < "2025-07-01" else "25-26" if d < "2026-07-01" else "26-27"


def prep(L):
    L = L.copy()
    L["m"] = L["mult"].astype(float).round(3)
    L.loc[~np.isfinite(L.m), "m"] = 1.0
    L["pa"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
    L["st"] = L.status.fillna("").astype(str)
    for k in ("team", "game"):
        L[k] = L[k].map(lambda x: "" if x is None or x != x else str(x))
    new = L.d >= "2026-10-01"
    ok = (L.line.astype(float) > 0) & (~new | ((L.ss == 1) & (L.sp == 0) & (L.pm != 1)))
    emit("pool_raw", rows={f"{s}|{lt}|{side}": int(n) for (s, lt, side), n in L.assign(s=L.d.map(season)).groupby(["s", "lt", "side"]).size().items()},
         excluded_line_le0=int((L.line.astype(float) <= 0).sum()), excluded_not_playable_26=int((new & ~ok).sum()))
    k = L[ok & (L.side == "U") & (L["lt"] == "regular")]
    GL["have"] = {(a, b, c, round(float(e), 2)) for a, b, c, e in zip(k.d, k.nk, k["prop"], k.line)}      # before the settlement filter, as slate7
    L = L[ok & L.st.isin(["W", "L", "T", "V"])].copy()
    L = L.sort_values(["d", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
    L["leg"] = [S7.Leg("underdog", r.d, r.nk, r.prop, r.line, r.side, r.m, r.team, r.game, r.st) for r in L.itertuples()]
    return L


RANKERS = {
    "f21_val": lambda X: -(X.pw * X.m),
    "f21_diff": lambda X: -(X.pw - .5345 / X.m),
    "f21_pw": lambda X: -X.pw,
    "f21_latest_val": lambda X: -(X.pwl * X.m),
    "adj_pw": lambda X: -X.pa,
    "adj_val": lambda X: -(X.pa * X.m),
    "pbase_val": lambda X: -(X.pb * X.m),
    "rnd": lambda X: pd.Series(0.0, index=X.index),
}


def make_pool(L, lines, subset, ranker, side):
    """-> {day: legs best first, one per player} (rnd: all legs of the day, shuffled per seed later)."""
    X = L[L.side == side]
    if lines == "1x":
        X = X[X["lt"] == "regular"]
    if subset == "both":
        X = X[np.isfinite(X.pw) & np.isfinite(X.pa)]
    key = RANKERS[ranker](X)
    X = X.assign(k=key.astype(float).round(7))
    X = X[np.isfinite(X.k)].sort_values(["d", "k", "nk", "prop", "line"], kind="stable")
    if ranker != "rnd":
        X = X.drop_duplicates(["d", "nk"])
    return {d: list(g) for d, g in X.groupby("d", sort=True).leg}


def shuffle_one(legs, rng):
    seen, out = set(), []
    for i in rng.permutation(len(legs)):
        x = legs[i]
        if x.nk not in seen:
            seen.add(x.nk)
            out.append(x)
    return out


def simulate(pool, days, slate, N, k, structure, uses=1, pair="random", G=1, share=.34, rnd=False, keep=0):
    """same rules as slate7.run for one set; -> matrices (G x days) and slips of the first `keep` seeds."""
    nd = len(days)
    Z = {e: dict(S=np.zeros((G, nd)), N=np.zeros((G, nd)), C=np.zeros((G, nd)), W=np.zeros((G, nd))) for e in ("today", "paid")}
    sd = S7.SetDef("x", N, k, structure, "underdog", uses, None, pair)
    slips = []
    for j, d in enumerate(days):
        if d not in pool:
            continue
        for g in range(G):
            rng = np.random.default_rng([7, g, int(d.replace("-", ""))])
            p = {"x": {d: shuffle_one(pool[d], np.random.default_rng([99, g, int(d.replace("-", ""))]))}} if rnd else {"x": pool}
            for _, legs in S7.build_app("underdog", [("x", sd)], d, slate.get(d, 0), p, rng, {}, share, 2):
                for e in ("today", "paid"):
                    v = S7.settle("underdog", structure, legs, d, e)
                    z = Z[e]
                    z["S"][g, j] += 2.0
                    z["N"][g, j] += 2.0 * (v - 1)
                    z["C"][g, j] += 1
                    z["W"][g, j] += v > 1 + 1e-9
                if g < keep:
                    slips.append((g, d, legs, S7.settle("underdog", structure, legs, d, "today")))
    return Z, slips


# ------------------------------------------------------------------ one cell
def cell_name(c):
    return "|".join(str(c[k]) for k in ("side", "lines", "subset", "ranker", "N", "struct", "uses", "pair", "cap"))


def leg_stats(pool, N):
    out = {}
    for d, legs in pool.items():
        r = out.setdefault(season(d), [0, 0, 0, 0.0, 0.0, 0, 0, 0])
        for x in legs[:N]:
            r[0] += 1
            r[5] += x.m < 1 - 1e-9
            r[6] += x.m > 1 + 1e-9
            if x.st in ("W", "L"):
                r[1] += 1
                r[2] += x.st == "W"
                r[3] += BE / x.m
                r[4] += (x.st == "W") * x.m / BE - 1
    return {s: dict(legs=r[0], graded=r[1], hit=r[2] / r[1], be=r[3] / r[1], flat_roi=r[4] / r[1], below1=r[5] / r[0], above1=r[6] / r[0])
            for s, r in out.items() if r[1]}


def run_cell(c):
    days, slate = GL["days"], GL["slate"]
    pool = GL["pools"][(c["lines"], c["subset"], c["ranker"], c["side"])]
    k, structure = (2, "standard") if c["struct"] == "2std" else (3, "flex")
    G = c["G"] if (c["pair"] == "random" or c["ranker"] == "rnd") else 1
    Z, slips = simulate(pool, days, slate, c["N"], k, structure, c["uses"], c["pair"], G,
                        None if c["cap"] == "nocap" else .34, c["ranker"] == "rnd", c.get("keep", 0))
    da = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    res = {}
    for e in ("today", "paid"):
        z = Z[e]
        for per, a, b in PER:
            m = (da >= a) & (da <= b)
            if not m.any() or not (z["S"][:, m] > 0).any():
                continue
            act = np.flatnonzero((z["S"] > 0).any(0))
            m &= (np.arange(len(days)) >= act[0]) & (np.arange(len(days)) <= act[-1])
            r = S7.summarize(da[m], onegame[m], z["S"][:, m], z["N"][:, m], z["C"][:, m], z["W"][:, m])
            if r:
                res[(e, per)] = r
    daily = {e: (Z[e]["S"].mean(0), Z[e]["N"].mean(0)) for e in Z}
    sl = [(d, [x.uid for x in legs], v) for g, d, legs, v in slips]
    ls = None if c["ranker"] == "rnd" else leg_stats(pool, c["N"])
    return cell_name(c), c, res, daily, sl, ls


def cells():
    out = []

    def add(side, lines, subset, ranker, N=10, struct="2std", uses=1, pair="random", cap="cap34", G=None, keep=0):
        out.append(dict(side=side, lines=lines, subset=subset, ranker=ranker, N=N, struct=struct, uses=uses, pair=pair, cap=cap,
                        G=G or G1, keep=keep))

    main_all = ["f21_val", "f21_diff", "f21_pw", "f21_latest_val", "adj_pw", "adj_val", "pbase_val"]
    main_1x = ["f21_pw", "f21_latest_val", "adj_pw", "pbase_val"]
    for pair in ("random", "rank"):
        for r in main_all:
            add("U", "all", "both", r, pair=pair, keep=20)
        for r in main_1x:
            add("U", "1x", "both", r, pair=pair, keep=20)
        add("U", "all", "scored", "f21_val", pair=pair, keep=20)          # the +27.0 construction
        add("U", "all", "scored", "f21_pw", pair=pair, keep=20)           # what play_rank orders today
    add("U", "all", "both", "rnd")
    add("U", "1x", "both", "rnd")
    for N in (5, 8, 12, 15, 20):
        for lines, r in (("all", "f21_val"), ("all", "f21_pw"), ("all", "adj_pw"), ("all", "adj_val"), ("1x", "f21_pw"), ("1x", "adj_pw")):
            add("U", lines, "scored" if (lines == "all" and r.startswith("f21")) else "both", r, N=N, G=G2, keep=5)
        add("U", "all", "both", "rnd", N=N, G=G2)
    for lines, subset, r in (("all", "scored", "f21_val"), ("all", "scored", "f21_pw"), ("all", "both", "adj_pw"),
                             ("1x", "both", "f21_pw"), ("1x", "both", "adj_pw"), ("all", "both", "rnd")):
        add("U", lines, subset, r, uses=2, keep=10)
        add("U", lines, subset, r, uses=2, pair="rank")
        for N in (10, 15):
            add("U", lines, subset, r, N=N, struct="3flex", G=G2)
        add("U", lines, subset, r, cap="nocap", G=G2)
    for lines, subset, r in (("all", "scored", "f21_val"), ("all", "scored", "f21_pw"), ("all", "both", "adj_pw"), ("all", "both", "adj_val"),
                             ("1x", "both", "f21_pw"), ("1x", "both", "adj_pw"), ("all", "both", "rnd"), ("1x", "both", "rnd")):
        add("O", lines, subset, r)
        add("O", lines, subset, r, struct="3flex", G=G2)
    return out


# ------------------------------------------------------------------ paired difference and shuffle
def paired(a, b, days, e):
    """ROI(a) - ROI(b), days resampled together."""
    da = np.array(days)
    res = {}
    rng = np.random.default_rng(5)
    for per, lo, hi in PER:
        (s1, n1), (s0, n0) = a[e], b[e]
        m = (da >= lo) & (da <= hi) & ((s1 > 0) | (s0 > 0))
        if m.sum() < 5 or s1[m].sum() == 0 or s0[m].sum() == 0:
            continue
        x = np.stack([s1[m], n1[m], s0[m], n0[m]])
        ix = rng.integers(0, x.shape[1], (4000, x.shape[1]))
        t = x[:, ix].sum(2)
        dif = t[1] / np.maximum(t[0], 1e-9) - t[3] / np.maximum(t[2], 1e-9)
        res[per] = dict(days=int(m.sum()), diff=float(n1[m].sum() / s1[m].sum() - n0[m].sum() / s0[m].sum()),
                        lo=float(np.quantile(dif, .025)), hi=float(np.quantile(dif, .975)))
    return res


def shuffle_test(L, sl_by_cell):
    """outcomes permuted among the day's legs of the same side (mode 'day'), or same side and price band (mode 'price')."""
    st = L.st.values
    m = L.m.values
    day = pd.factorize(L.d + L.side)[0]
    band = np.digitize(m, [.7, .8, .9, .97, 1.001, 1.03, 1.1, 1.2])
    groups = {"day": day, "price": day * 20 + band}
    code = np.where(st == "W", 1, np.where(st == "L", 0, 2)).astype(np.int8)
    C = {}
    for name, sl in sl_by_cell.items():
        sl = [s for s in sl if len(s[1]) == 2]
        if not sl:
            continue
        ix = np.array([s[1] for s in sl])
        d = np.array([s[0] for s in sl])
        pay = np.floor(3.5 * m[ix[:, 0]] * m[ix[:, 1]] * 100 + .5) / 100
        for s, p in zip(sl, pay):
            c0, c1 = code[s[1][0]], code[s[1][1]]
            v = 1.0 if 2 in (c0, c1) else (p if c0 == 1 and c1 == 1 else 0.0)
            pay_ok = abs(v - s[2]) < .0101
            assert pay_ok, (name, s[0], v, s[2])
        per = {k: (d >= a) & (d <= b) for k, a, b in PER if k in ("24-25", "25-26", "26-27", "pooled")}
        C[name] = (ix, pay, {k: v for k, v in per.items() if v.any()})
    log("shuffle: cells", len(C), "payout check passed")

    def rois(cd):
        out = {}
        for name, (ix, pay, per) in C.items():
            a, b = cd[ix[:, 0]], cd[ix[:, 1]]
            v = np.where((a == 2) | (b == 2), 1.0, np.where((a == 1) & (b == 1), pay, 0.0)) - 1
            for k, mk in per.items():
                out[(name, k)] = v[mk].mean()
        return out

    obs = rois(code)
    for mode, grp in groups.items():
        rng = np.random.default_rng(17)
        base = np.lexsort((np.arange(len(grp)), grp))
        draws = []
        for _ in range(NPERM):
            o = np.lexsort((rng.random(len(grp)), grp))
            cd = code.copy()
            cd[base] = code[o]
            draws.append(rois(cd))
        keys = list(obs)
        A = np.array([[dr[k] for k in keys] for dr in draws])
        best = {}
        for per in ("24-25", "25-26", "26-27", "pooled"):
            j = [i for i, k in enumerate(keys) if k[1] == per]
            if j:
                mx = A[:, j].max(1)
                best[per] = dict(cells=len(j), null_best_median=float(np.median(mx)), null_best_p95=float(np.quantile(mx, .95)),
                                 observed_best=float(max(obs[keys[i]] for i in j)))
        emit("null_best", mode=mode, by_period=best)
        for i, k in enumerate(keys):
            col = A[:, i]
            emit("null", mode=mode, cell=k[0], period=k[1], observed=obs[k], null_mean=float(col.mean()),
                 null_p95=float(np.quantile(col, .95)), p_one_sided=float((col >= obs[k] - 1e-12).mean()),
                 fw_p=float((A[:, [n for n, q in enumerate(keys) if q[1] == k[1]]].max(1) >= obs[k] - 1e-12).mean()))


# ------------------------------------------------------------------ reproduction, checks
def reproduce(L, slate, port, pools):
    days = sorted(d for d in slate if "2024-07-01" <= d <= END)
    # (a) as slate7: stored PORT2 ranks, filtered to open / special 0 / non-prediction in 2026-27
    X = L[(L.side == "U") & (L["lt"] == "regular")]
    have = GL["have"]
    P = {}
    for r in port.sort_values(["d", "rank"]).itertuples():
        if float(r.line) <= 0 or (r.d >= "2026-10-01" and (r.d, r.nk, r.prop, round(float(r.line), 2)) not in have):
            continue
        P.setdefault(r.d, []).append(S7.Leg("underdog", r.d, r.nk, r.prop, r.line, "U", 1.0, r.team if isinstance(r.team, str) else "",
                                            str(r.game) if r.game == r.game else "", r.status))
    # (b) p_adj recomputed here against the stored PORT2 p
    mine = {(r.d, r.nk, r.prop, round(float(r.line), 2)): r.pa for r in X.itertuples()}
    dif = np.array([abs(mine[k] - r.p) for r in port.itertuples() for k in [(r.d, r.nk, r.prop, round(float(r.line), 2))] if k in mine])
    a, b = P, pools[("1x", "both", "adj_pw", "U")]
    ov = [len({x.key for x in a[d][:10]} & {x.key for x in b[d][:10]}) / min(10, len(a[d])) for d in a if d in b]
    emit("repro_padj", matched=len(dif), of=len(port), max_abs_diff=float(dif.max()), share_le_1e4=float((dif <= 1e-4).mean()),
         top10_overlap_port2_vs_own=float(np.mean(ov)))
    for lab, pool in (("wired U1, stored PORT2 ranks, slate7 seeds", P), ("wired U1, own p_adj, slate7 seeds", pools[("1x", "both", "adj_pw", "U")]),
                      ("f21 value, all main lines, slate7 seeds", pools[("all", "scored", "f21_val", "U")])):
        for cap, share in (("cap34", .34), ("nocap", None)):
            names, Z, _, _ = S7.run([("x", S7.SetDef("x", 10, 2, "standard", "underdog"))], {"x": pool}, slate, 100, days, game_share=share)
            o = S7.rows("repro", lab, names, Z, days, slate, cap=cap)
            r = o.get(("today", "26-27"))
            log("REPRO", lab, cap, r and (round(100 * r["roi"], 1), round(100 * r["lo"], 1), round(100 * r["hi"], 1)))


def composition(L, pools):
    X = L[(L.side == "U") & (L.d >= "2026-10-01")]
    top = {}
    for lab, key in (("adj_1x", ("1x", "both", "adj_pw", "U")), ("f21_all", ("all", "scored", "f21_val", "U"))):
        v = [x for d, legs in pools[key].items() if d >= "2026-10-01" for x in legs[:10]]
        top[lab] = v
        u = set(X.uid[X["lt"] == "regular"])
        emit("top10_26", ranker=lab, legs=len(v), m_lt1=sum(x.m < .999 for x in v), m_eq1=sum(abs(x.m - 1) < .001 for x in v),
             m_gt1=sum(x.m > 1.001 for x in v), not_in_1x_pool=sum(x.uid not in u for x in v),
             no_padj=int(sum(not np.isfinite(X.pa.get(x.uid, np.nan)) for x in v)),
             props=pd.Series([x.prop for x in v]).value_counts().head(12).to_dict(),
             bands={b: dict(n=len(w), hit=sum(x.st == "W" for x in w) / max(1, sum(x.st in "WL" for x in w)),
                            flat_roi=sum((x.st == "W") * x.m / BE - 1 for x in w if x.st in "WL") / max(1, sum(x.st in "WL" for x in w)))
                    for b, w in (("m<1", [x for x in v if x.m < .999]), ("m=1", [x for x in v if abs(x.m - 1) < .001]),
                                 ("m>1", [x for x in v if x.m > 1.001])) if w})
    both = {x.uid for x in top["adj_1x"]} & {x.uid for x in top["f21_all"]}
    emit("overlap_26", shared=len(both), adj=len(top["adj_1x"]), f21=len(top["f21_all"]))
    per_day = L.groupby([L.d.map(season), "side", "lt"]).size() / L.groupby([L.d.map(season), "side", "lt"]).d.nunique()
    emit("pool_day", legs_per_day={"|".join(k): float(v) for k, v in per_day.items()},
         with_pw={s: float(np.isfinite(g.pw).mean()) for s, g in L.groupby(L.d.map(season))},
         with_padj={s: float(np.isfinite(g.pa).mean()) for s, g in L.groupby(L.d.map(season))})


def wiring(pools, daily):
    res = []
    hist = pools[("all", "scored", "f21_val", "U")]
    for d, g in daily.groupby("d"):
        if d not in hist:
            continue
        g = g.assign(v=(g.pw * g["mult"]).round(7)).dropna(subset=["v"]).sort_values(["v", "nk", "prop", "line"], ascending=[False, True, True, True])
        g = g.drop_duplicates("nk").head(10)
        a = {(r.nk, r.prop, round(float(r.line), 2)) for r in g.itertuples()}
        b = {(x.nk, x.prop, round(x.line, 2)) for x in hist[d][:10]}
        res.append([d, len(a & b), len(a), len(b), int(g.pre.min())])
    emit("wiring", days=res)


def main(loaded=None):
    conn, L, slate, port, daily = loaded or raw_load()
    L = prep(L)
    L["uid"] = np.arange(len(L))

    class ULeg(S7.Leg):            # leg objects carry their row number
        __slots__ = ("uid",)
    legs = []
    for u, x in zip(L.uid.values, L.leg.values):
        y = ULeg(x.app, x.d, x.nk, x.prop, x.line, x.side, x.m, x.team, x.game, x.st)
        y.team, y.game, y.uid = x.team, x.game, int(u)
        legs.append(y)
    L["leg"] = legs
    days = sorted(d for d in slate if "2024-07-01" <= d <= END)
    CS = cells()
    pools = {}
    for c in CS:
        key = (c["lines"], c["subset"], c["ranker"], c["side"])
        if key not in pools:
            pools[key] = make_pool(L, *key)
    GL.update(L=L, days=days, slate=slate, pools=pools)
    reproduce(L, slate, port, pools)
    composition(L, pools)
    wiring(pools, daily)
    log("cells", len(CS))
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as P:
        R = P.map(run_cell, CS, chunksize=1)
    log("cells done")
    daily_by, slips_by = {}, {}
    for name, c, res, dl, sl, ls in R:
        daily_by[name] = dl
        if c["keep"] and c["struct"] == "2std":
            slips_by[name] = sl
        for (e, per), r in res.items():
            emit("cell", cell=name, era=e, period=per, **r)
        if ls and c["struct"] == "2std" and c["uses"] == 1 and c["pair"] == "random" and c["cap"] == "cap34":
            emit("leg", cell=name, by_season=ls)
        if name in ("U|all|scored|f21_val|10|2std|1|rank|cap34", "U|1x|both|f21_pw|10|2std|1|rank|cap34"):
            for d in ("2024-12-04", "2025-12-01", "2026-12-01"):
                for g_d, uids, v in sl:
                    if g_d >= d:
                        emit("spot", cell=name, d=g_d, net=2 * (v - 1),
                             legs=[[L.leg.iat[u].nk, L.leg.iat[u].prop, L.leg.iat[u].line, L.leg.iat[u].side, L.leg.iat[u].m, L.leg.iat[u].st] for u in uids])
                        break
    for pair in ("random", "rank"):
        tail = f"|10|2std|1|{pair}|cap34"
        for a, b in (("U|all|scored|f21_val", "U|all|both|adj_pw"), ("U|all|both|f21_val", "U|all|both|adj_pw"),
                     ("U|all|both|f21_val", "U|all|both|adj_val"), ("U|all|scored|f21_pw", "U|all|both|adj_pw"),
                     ("U|1x|both|f21_pw", "U|1x|both|adj_pw"), ("U|all|scored|f21_val", "U|1x|both|adj_pw"),
                     ("U|all|scored|f21_val", "U|1x|both|f21_pw")):
            for e in ("today", "paid"):
                emit("paired", a=a, b=b, pair=pair, era=e, by_period=paired(daily_by[a + tail], daily_by[b + tail], days, e))
    shuffle_test(L, slips_by)
    emit("meta", cells=len(CS), G1=G1, G2=G2, nperm=NPERM, end=END)
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {NS}x2_udf2r7_out")
            cur.execute(f"CREATE TABLE {NS}x2_udf2r7_out (id serial, section text, data jsonb)")
            with cur.copy(f"COPY {NS}x2_udf2r7_out (section, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row(r)
    log("DONE rows", len(OUT))
    return OUT


if __name__ == "__main__":
    main()
