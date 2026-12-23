#!/usr/bin/env python3
"""ROUTING round 1 (AlphaDog NBA): cross-app UD <-> PP slip routing at equal lines.
STAGE=ALL. READ-ONLY on production; writes only nba_research.x_routing_r1_* (slip-level audit table).
Tasks: (1) strict matched set + real tables, slip-level EV diff by pick count/structure; (2) slip-level router, void-aware, placebo, cross-season margin choice, hold-out;
(3) selection vs price-gap decomposition; (4) frustration metrics + daily slips; (5) per-app table.
Payout engine: UD per-leg mm = mult/1.7857 (real stored modifiers, ud_line_flags Prediction/hidden excluded in load_legs); PP regular legs only, table payouts (no per-leg proxy)."""
import os, sys, itertools, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

Q = float(os.environ.get("VOIDQ", "0.028"))
HOLD = D("2026-12-10")
NSL = {2: 3, 3: 3, 4: 6, 5: 6, 6: 3}
_ST = {}
def st(n):
    if n not in _ST:
        S = np.array(list(itertools.product((0, 1, 2), repeat=n)), dtype=np.int8)
        W = S == 0; V = S == 2
        _ST[n] = (W, V, (~V).sum(1), W.sum(1))
    return _ST[n]

def ev(app, n, flex, mm, p, q):
    """expected payout (multiple of stake) over W/L/V states. p = win prob among non-void (or 0/1 realised)."""
    W, V, nact, hits = st(n)
    pr = np.prod(np.where(W, (1 - q) * p, np.where(V, q, (1 - q) * (1 - p))), axis=1)
    act = ~V
    mmall = np.prod(np.where(act, mm, 1.0), axis=1); mmw = np.prod(np.where(W, mm, 1.0), axis=1)
    pay = np.zeros(len(pr))
    if app == "pp":
        if flex:
            for na in (3, 4, 5, 6):
                for h, val in PPF[na].items(): pay[(nact == na) & (hits == h)] = val
            pay[(nact == 2) & (hits == 2)] = PPP[2]
        else:
            for na in (2, 3, 4, 5, 6): pay[(nact == na) & (hits == na)] = PPP[na]
    else:
        pay[(nact == 2) & (hits == 2)] = 3.5 * mmall[(nact == 2) & (hits == 2)]
        if flex:
            tabs = {3: ((3, 3.25, "a"), (2, 1.09, "w")), 4: ((4, 7.2, "a"), (3, 1.5, "w")), 5: ((5, 10.0, "a"), (4, 2.5, "w")), 6: ((6, 25.0, "a"), (5, 2.6, "w"), (4, 0.25, "w"))}
            for na, rows in tabs.items():
                for h, val, k in rows:
                    m = (nact == na) & (hits == h); pay[m] = val * (mmall[m] if k == "a" else mmw[m])
    pay[nact < 2] = 1.0
    return float((pr * pay).sum())

def bootci(days, x, w=None):
    b = day_boot(days, x, w); return b["mean"], b["p5"], b["p95"]

def load_all(c):
    U = load_legs(c, app="underdog", lts=("regular", "lower_payout", "higher_payout"))
    Pp = load_legs(c, app="prizepicks", lts=("regular",), flags=False)
    P("UD legs", len(U), "PP regular legs", len(Pp))
    key = ["d", "pid", "prop", "line", "side"]
    U = U.drop_duplicates(key); Pp = Pp.drop_duplicates(key)
    M = U.merge(Pp[key + ["hre", "hd", "mult", "won"]], on=key, suffixes=("", "_p"))
    P("matched", len(M), "won agree", float((M.won == M.won_p).mean()), "corr hre", float(np.corrcoef(M.hre, M.hre_p)[0, 1]), "mean |hre diff|", float((M.hre - M.hre_p).abs().mean()))
    M = M.rename(columns={"mult": "mult_u", "mult_p": "mult_pp"}); M["mm"] = M.mult_u / 1.7857
    M["season"] = M.d.map(season)
    return M

def task1_set(M):
    g = M.groupby(["season", "lt"]).agg(n=("won", "size"), days=("d", "nunique"), wr=("won", "mean"), hre=("hre", "mean"), mult_ud=("mult_u", "mean"), mm_min=("mm", "min"), mm_max=("mm", "max")).reset_index()
    P("== T1a matched-leg set (UD line types vs PP regular, strict equal line, Prediction/hidden excluded, PP goblin/demon excluded)"); pr(g, None, 3)
    P("matched total", len(M), M.season.value_counts().to_dict())

def build_slips(M, tmm, pool_name, mask):
    sub = M[mask]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is None: continue
        byday[r.d].append(dict(pid=r.pid, team=t, hre=r.hre, won=float(r.won), mm=float(r.mm), lt=r.lt))
    rows = []
    for d in sorted(byday):
        for n in (2, 3, 4, 5, 6):
            for si, s in enumerate(build_day_slips(byday[d], n, NSL[n], cap=2, share=1, keycol="hre")):
                mm = np.array([l["mm"] for l in s]); p = np.array([l["hre"] for l in s]); w = np.array([l["won"] for l in s])
                rec = dict(pool=pool_name, d=d, n=n, si=si, nlow=sum(l["lt"] == "lower_payout" for l in s), nhigh=sum(l["lt"] == "higher_payout" for l in s), mmprod=float(np.prod(mm)), phit=float(np.prod(p)), hits=int(w.sum()))
                for qn, qq in (("v", Q), ("0", 0.0)):
                    flx = n >= 3
                    rec[f"ud_ex{qn}"] = ev("ud", n, flx, mm, p, qq); rec[f"ud_re{qn}"] = ev("ud", n, flx, mm, w, qq)
                    rec[f"ppp_ex{qn}"] = ev("pp", n, False, mm, p, qq); rec[f"ppp_re{qn}"] = ev("pp", n, False, mm, w, qq)
                    if n >= 3: rec[f"ppf_ex{qn}"] = ev("pp", n, True, mm, p, qq); rec[f"ppf_re{qn}"] = ev("pp", n, True, mm, w, qq)
                    else: rec[f"ppf_ex{qn}"] = rec[f"ppp_ex{qn}"]; rec[f"ppf_re{qn}"] = rec[f"ppp_re{qn}"]
                rows.append(rec)
    S = pd.DataFrame(rows); S["season"] = S.d.map(season); S["struct"] = S.n.map(lambda n: "2P" if n == 2 else f"{n}F")
    return S

def task1_slips(S, pool):
    P(f"== T1b slip-level realised EV diff PP minus UD on the SAME legs, pool={pool} (stake 1; units of stake; void-aware q={Q}); 90% day-block CI")
    rows = []
    for (stt), g in list(S.groupby("struct")) + [("ALL", S)]:
        for sea, gg in list(g.groupby("season")) + [("both", g)]:
            if len(gg) < 30: continue
            for lab, col in (("PPsame-UD", "ppf_rev"), ("PPpower-UD", "ppp_rev")):
                if lab == "PPpower-UD" and stt in ("2P",): continue
                d = (gg[col] - gg["ud_rev"]).values; m, lo, hi = bootci(gg.d, d)
                rows.append(dict(struct=stt, season=sea, cmp=lab, slips=len(gg), pnl_ud=float((gg.ud_rev - 1).mean()), pnl_pp=float((gg[col] - 1).mean()), diff=m, lo5=lo, hi95=hi, diff_per_leg=(m / (2 if stt == "2P" else int(stt[0]))) if stt != "ALL" else float("nan"),
                                 ex_ante_diff=float((gg[col.replace("re", "ex")] - gg["ud_exv"]).mean())))
    R = pd.DataFrame(rows); pr(R, None, 4)
    P("-- by number of UD lower_payout legs in slip (PPsame-UD, both seasons)")
    rows = []
    for (stt, k), gg in S.groupby(["struct", S.nlow.clip(upper=3)]):
        if len(gg) < 40: continue
        d = (gg.ppf_rev - gg.ud_rev).values; m, lo, hi = bootci(gg.d, d); rows.append(dict(struct=stt, nlow=int(k), slips=len(gg), pnl_ud=float((gg.ud_rev - 1).mean()), pnl_pp=float((gg.ppf_rev - 1).mean()), diff=m, lo5=lo, hi95=hi))
    pr(pd.DataFrame(rows), None, 4)

def route_eval(S, m=0.0, K=4, typ="same", col_ex="ex", mask=None):
    """returns per-slip pnl under router, flag, base pnl"""
    pe = "ppf" if typ == "same" else None
    if typ == "same": ppx, ppr = S["ppf_exv"].values, S["ppf_rev"].values
    else:
        use_p = S["ppp_exv"].values > S["ppf_exv"].values; ppx = np.where(use_p, S["ppp_exv"].values, S["ppf_exv"].values); ppr = np.where(use_p, S["ppp_rev"].values, S["ppf_rev"].values)
    adv = ppx - S["ud_exv"].values; flag = adv > m
    if K is not None:
        idx = pd.Series(adv, index=S.index).where(flag)
        rank = idx.groupby(S["d"]).rank(ascending=False, method="first"); flag = flag & (rank.values <= K)
    pnl = np.where(flag, ppr, S["ud_rev"].values) - 1.0
    return pnl, flag, S["ud_rev"].values - 1.0

def metrics(d, pnl):
    r = pd.DataFrame(dict(d=d, pnl=pnl)); m = summarize(r)
    g = r.groupby("d").pnl.sum()
    for sea in ("25/26", "26/27"):
        gs = g[[season(x) == sea for x in g.index]]; m[f"lose%_{sea}"] = 100 * float((gs < 0).mean()) if len(gs) else float("nan")
    return m

def task2(S, pool):
    P(f"== T2 slip-level router, pool={pool}, void-aware (q={Q}); router rule: send slip to PP if ex-ante E[pay PP]-E[pay UD] > margin; PP cap K/day")
    rows = []
    for typ in ("same", "xtype"):
        for K in (2, 4, 8, None):
            for m in (0.0, 0.02, 0.05, 0.10, 0.20):
                pnl, flag, base = route_eval(S, m, K, typ); dl = pnl - base
                for sea in ("both", "25/26", "26/27", "hold"):
                    msk = np.ones(len(S), bool) if sea == "both" else ((S.season == sea).values if sea != "hold" else (S.d >= HOLD).values)
                    if msk.sum() < 30: continue
                    mu, lo, hi = bootci(S.d[msk], dl[msk])
                    rows.append(dict(typ=typ, K=K if K else 999, margin=m, sea=sea, slips=int(msk.sum()), routed=int(flag[msk].sum()), base_roi=100 * base[msk].mean(), routed_roi=100 * pnl[msk].mean(), gain_pts=100 * mu, lo5=100 * lo, hi95=100 * hi))
    R = pd.DataFrame(rows); pr(R[(R.margin == 0.0) | (R.sea != "both")].query("K in (4,999)"), None, 2)
    P("-- by structure (typ=same, K=999, margin 0 and 0.05; both seasons)")
    rr = []
    for stt, gg in S.groupby("struct"):
        for m in (0.0, 0.05):
            pnl, flag, base = route_eval(gg, m, None, "same"); dl = pnl - base
            for sea in ("25/26", "26/27", "both"):
                msk = np.ones(len(gg), bool) if sea == "both" else (gg.season == sea).values
                mu, lo, hi = bootci(gg.d[msk], dl[msk]); rr.append(dict(struct=stt, margin=m, sea=sea, slips=int(msk.sum()), routed_share=float(flag[msk].mean()), base_roi=100 * base[msk].mean(), routed_roi=100 * pnl[msk].mean(), gain_pts=100 * mu, lo5=100 * lo, hi95=100 * hi))
    pr(pd.DataFrame(rr), None, 2)
    # cross-season margin choice (nested): choose margin on one season, evaluate on the other (K=4,same)
    P("-- nested cross-season margin choice (typ=same, K=4)")
    cs = []
    for tr, te in (("25/26", "26/27"), ("26/27", "25/26")):
        best = None
        for m in (0.0, 0.02, 0.05, 0.10, 0.20):
            pnl, flag, base = route_eval(S, m, 4, "same"); dl = pnl - base; msk = (S.season == tr).values
            g = dl[msk].mean()
            if best is None or g > best[1]: best = (m, g)
        pnl, flag, base = route_eval(S, best[0], 4, "same"); dl = pnl - base; msk = (S.season == te).values
        mu, lo, hi = bootci(S.d[msk], dl[msk]); cs.append(dict(train=tr, margin=best[0], test=te, gain_pts=100 * mu, lo5=100 * lo, hi95=100 * hi, routed=int(flag[msk].sum()), slips=int(msk.sum())))
    pr(pd.DataFrame(cs), None, 2)
    # placebo: same number routed per (day,struct) at random
    P("-- placebo: random routing, same routed count per (day,struct) (typ=same, K=4, margin 0), 300 reps")
    pnl, flag, base = route_eval(S, 0.0, 4, "same"); real = (pnl - base).sum() / len(S)
    dlt_all = (S.ppf_rev.values - S.ud_rev.values); grp = S.groupby(["d", "struct"]).indices; cnt = {k: int(flag[v].sum()) for k, v in grp.items()}
    rng = np.random.default_rng(7); sims = []
    for _ in range(300):
        tot = 0.0
        for k, v in grp.items():
            c = cnt[k]
            if c: tot += dlt_all[rng.choice(v, c, replace=False)].sum()
        sims.append(tot / len(S))
    sims = np.array(sims)
    P(f"router gain/slip {100*real:.2f} pts; placebo mean {100*sims.mean():.2f} sd {100*sims.std():.2f} p95 {100*np.percentile(sims,95):.2f} max {100*sims.max():.2f}; share placebo>=router {float((sims>=real).mean()):.3f}")
    return R

def task3(M):
    P("== T3 selection vs true payout gap (matched legs, realised outcomes)")
    M = M.copy(); M["bk"] = pd.cut(M.mm, [0, 0.7, 0.85, 0.95, 1.05, 9], labels=["<.70", ".70-.85", ".85-.95", "~1", ">1.05"])
    rows = []
    for (sea, bk), g in M.groupby(["season", "bk"], observed=True):
        mu, lo, hi = bootci(g.d, (g.won - g.hre).values)
        rows.append(dict(season=sea, ud_mm=str(bk), n=len(g), wr=float(g.won.mean()), hre=float(g.hre.mean()), wr_minus_hre=mu, lo5=lo, hi95=hi, ud_roi=float((g.won * g.mult_u - 1).mean()), pp_flat_roi=float((g.won * 1.7857 - 1).mean())))
    pr(pd.DataFrame(rows), None, 3)
    P("-- same hre bin, UD line type vs wr (does the UD discount carry hit info beyond hre?)")
    M["hb"] = pd.cut(M.hre, [0, .45, .5, .55, .6, .65, 1.0]); rows = []
    for (sea, hb), g in M.groupby(["season", "hb"], observed=True):
        r = {"season": sea, "hre_bin": str(hb)}
        for lt in ("regular", "lower_payout", "higher_payout"):
            gg = g[g["lt"] == lt]; r[f"n_{lt[:3]}"] = len(gg); r[f"wr_{lt[:3]}"] = float(gg.won.mean()) if len(gg) >= 100 else float("nan")
        rows.append(r)
    pr(pd.DataFrame(rows), None, 3)
    P("-- gain decomposition per leg in mm units (PP flat 1.0 minus UD mm), routed legs = UD discount legs (mm<0.95)")
    rows = []
    for sea in ("25/26", "26/27", "both"):
        g = M[(M.mm < 0.95)] if sea == "both" else M[(M.mm < 0.95) & (M.season == sea)]
        wbar = M.won.mean() if sea == "both" else M[M.season == sea].won.mean(); gap = (1.0 - g.mm).values
        tot = g.won.values * gap; t1 = wbar * gap; t2 = (g.won.values - wbar) * gap; ex = g.hre.values * gap
        for nm, x in (("realised gain", tot), ("price gap at season-avg wr", t1), ("selection cov(won,gap)", t2), ("ex-ante gain at hre", ex)):
            mu, lo, hi = bootci(g.d, x); rows.append(dict(season=sea, term=nm, n=len(g), per_leg=mu, lo5=lo, hi95=hi))
    pr(pd.DataFrame(rows), None, 4)
    P("-- UD price efficiency: ln(wr) vs ln(mult_u) slope across mult buckets (slope -1 = UD price offsets hit prob exactly)")
    M["qb"] = pd.qcut(M.mult_u, 12, duplicates="drop")
    for sea in ("25/26", "26/27"):
        g = M[M.season == sea].groupby("qb", observed=True).agg(n=("won", "size"), wr=("won", "mean"), mu=("mult_u", "mean")); sl = np.polyfit(np.log(g.mu), np.log(g.wr), 1, w=np.sqrt(g.n))[0]
        P(sea, "slope", round(float(sl), 3), "ROI by bucket at UD mult:", [round(float(a * b - 1), 3) for a, b in zip(g.wr, g.mu)])
    # PP side: does PP 'regular' proxy mult correlate with won
    X = M[["won", "mult_pp", "mult_u"]].dropna()
    P("PP regular proxy mult corr with won", round(float(np.corrcoef(X.won, X.mult_pp)[0, 1]), 4), "with UD mult", round(float(np.corrcoef(X.mult_u, X.mult_pp)[0, 1]), 4))

def task4(S, pool):
    P(f"== T4 frustration + daily slips, pool={pool}, typ=same, K=4 and 999, margin 0 / 0.05 (void-aware)")
    rows = []
    for lab, kw in (("UD only", None), ("PP only", "pp"), ("route K4 m0", (0.0, 4)), ("route K4 m.05", (0.05, 4)), ("route K999 m0", (0.0, None)), ("route K999 m.05", (0.05, None))):
        if kw is None: pnl = S.ud_rev.values - 1; fl = np.zeros(len(S), bool)
        elif kw == "pp": pnl = S.ppf_rev.values - 1; fl = np.ones(len(S), bool)
        else:
            pnl, fl, _ = route_eval(S, kw[0], kw[1], "same")
        m = metrics(S.d.values, pnl); days = S.d.nunique(); m.update(book=lab, ud_per_day=float((~fl).sum() / days), pp_per_day=float(fl.sum() / days)); rows.append(m)
    R = pd.DataFrame(rows)[["book", "slips_day", "ud_per_day", "pp_per_day", "roi", "roi2526", "roi2627", "losedays", "lose%_25/26", "lose%_26/27", "lose_run", "maxdd", "units"]]; pr(R, None, 2)
    P("-- by structure, book route K999 m.05 vs UD only")
    rr = []
    for stt, gg in S.groupby("struct"):
        pnl, fl, base = route_eval(gg, 0.05, None, "same")
        for lab, x in (("UD", base), ("route", pnl)):
            m = metrics(gg.d.values, x); m.update(struct=stt, book=lab, routed=float(fl.mean())); rr.append(m)
    pr(pd.DataFrame(rr)[["struct", "book", "slips_day", "routed", "roi", "roi2526", "roi2627", "losedays", "lose_run", "maxdd"]], None, 2)

def save_slips(c, S):
    t = "nba_research.x_routing_r1_slips"; S2 = S.copy(); S2["d"] = S2.d.astype(str)
    c.execute(f"drop table if exists {t}")
    cols = ", ".join(f'"{k}" ' + ("double precision" if pd.api.types.is_float_dtype(S2[k]) else ("bigint" if pd.api.types.is_integer_dtype(S2[k]) else "text")) for k in S2.columns)
    c.execute(f"create table {t} ({cols})")
    with c.cursor() as cur:
        with cur.copy(f"copy {t} from stdin") as cp:
            for row in S2.itertuples(index=False): cp.write_row(list(row))
    P("SAVED", t, len(S2))

if __name__ == "__main__":
    c = conn(); M = load_all(c); tmm = team_map(c)
    task1_set(M); task3(M)
    Mq = M.copy(); Mq["rk"] = Mq.groupby(["d", "side", "prop", "lt"])["hre"].rank(ascending=False, method="first"); Mq["v"] = Mq.won * np.maximum(Mq.mm, 1.0)
    qual = asof_qual(Mq, RK=5, T=0.55, valcol="v")
    pools = {"P0_rk5": (Mq.rk <= 5).values, "P1_qual": qual.fillna(False).values.astype(bool)}
    allS = []
    for nm, mask in pools.items():
        P("pool", nm, "legs", int(mask.sum()))
        S = build_slips(Mq, tmm, nm, mask).reset_index(drop=True); P("slips", len(S), S.groupby("struct").size().to_dict())
        task1_slips(S, nm); task2(S, nm); task4(S, nm); allS.append(S)
    save_slips(c, pd.concat(allS, ignore_index=True)); P("DONE ROUTING R1")
