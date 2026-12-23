#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - FINAL CANDIDATES common yardstick (2026-12-22).
Driver (no PART): runs each export part as its own process (one mode per process), then SCORE.
Parts rebuild each finalist with the ORIGINAL engine (imported, unchanged) and write one daily series (date, profit, staked, slips) per set to
nba_research.x_final_series; SCORE computes every metric with one function over one day set. Rank-chain sets are read from nba_research.x_rank_r12_pool.
Writes only nba_research.x_final_series / x_final_lines. Env: PART PARTS APP VETO."""
import os, sys, json, subprocess, collections, datetime as dt, time, traceback
import numpy as np, psycopg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault("DEND", "2026-12-21")
D = dt.date.fromisoformat
PART = os.environ.get("PART", "")
RUNID = os.environ.get("RUNID", "fc1")
_c = None


def db():
    global _c
    if _c is None or _c.closed:
        _c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); _c.execute("SET statement_timeout = 0")
        _c.execute("create table if not exists nba_research.x_final_series(run text, app text, setid text, d date, profit double precision, staked double precision, n double precision)")
        _c.execute("create table if not exists nba_research.x_final_lines(run text, ts timestamptz default now(), line text)")
    return _c


def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True)
    try: db().execute("insert into nba_research.x_final_lines(run,line) values (%s,%s)", (RUNID, m))
    except Exception as e: print("say-fail", e, flush=True)


def save(app, setid, rows):
    """rows: {date: (profit, staked, n)}"""
    c = db(); c.execute("delete from nba_research.x_final_series where run=%s and app=%s and setid=%s", (RUNID, app, setid))
    with c.cursor() as cur:
        cur.executemany("insert into nba_research.x_final_series values (%s,%s,%s,%s,%s,%s,%s)", [(RUNID, app, setid, d, float(v[0]), float(v[1]), float(v[2])) for d, v in rows.items() if v[2] > 0 or v[1] > 0])
    say(f"SAVED|{app}|{setid}|days {sum(1 for v in rows.values() if v[2] > 0)} slips {sum(v[2] for v in rows.values()):.0f} units {sum(v[0] for v in rows.values()):+.1f}")


def arrs(dates, P, S, N):
    return {d: (p, s, n) for d, p, s, n in zip(dates, P, S, N) if n > 0 or s > 0}


# ------------------------------------------------------------------ slip-level helpers (structure chain)
def share_filter(slips, cnt):
    """Underdog owner rule: no two slips of the same book/day may share 2+ players. greedy in priority order."""
    byd = collections.defaultdict(list)
    for x in slips: byd[x["di"]].append(x)
    out = []
    for di, L in byd.items():
        acc = []
        for x in sorted(L, key=lambda z: (z["prio"], z["seq"])):
            ps = set(l[0] for l in x["legs"]); cnt["seen"] += 1
            if len(ps) < 2: cnt["single"] += 1; continue
            if any(len(ps & a) > 1 for a in acc): cnt["drop"] += 1; continue
            acc.append(ps); out.append(x)
    return out


def part_struct():
    import research_structure_r17 as Z
    X, R14, R15, R13, R12, R8, R6 = Z.X, Z.R14, Z.R15, Z.R13, Z.R12, Z.R8, Z.R6
    for m in (Z, X, R15, R14, R13): m.save_series = lambda *a, **k: None; m.save_cell = lambda *a, **k: None
    Z.setup(); Z.prepare_base()
    C = Z.CTX; slips = C["slips"]; nonpo = C["nonpo"]; G = list(R6.GDAYS); PW = Z.PW; wfW0 = lambda x: PW[x["set"]]

    def out(app, sid, kept, wf=None, share=False):
        if share:
            cnt = collections.Counter(); kept = share_filter(kept, cnt); say(f"SHARE|{sid}|slips {cnt['seen']} dropped-for-sharing-2+ {cnt['drop']} single-leg {cnt['single']}")
        rows = collections.defaultdict(lambda: [0.0, 0.0, 0])
        sizes = collections.Counter()
        for x in kept:
            w = 1.0 if wf is None else wf(x); r = rows[G[x["di"]]]; r[0] += w * x["pr"]; r[1] += w; r[2] += 1; sizes[len(x["legs"])] += 1
        say(f"SIZES|{sid}|{dict(sizes)}"); save(app, sid, rows)
    order = set(C["order"])
    out("UD", "PRIMARY", [x for x in cap_(Z, slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]], None, True)
    fullk = [x for x in cap_(Z, slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]; p4k, _ = Z.neff_cap(fullk, wfW0, .5); out("UD", "P4", p4k, wfW0, True)
    fk = [x for x in cap_(Z, slips, order, (6, 5, 12)) if nonpo[x["di"]]]; W2 = Z.WSCH["W2"]; wf2 = lambda x: W2[x["set"]]; k2, _ = Z.neff_cap(fk, wf2, .3); out("UD", "P5", k2, wf2, True)
    # count caps: share rule applied to the base list BEFORE the cap so that N is filled with compliant slips
    base = C["base"]; cnt = collections.Counter(); bs = share_filter(base, cnt); say(f"SHARE|COUNTCAP base|slips {cnt['seen']} dropped {cnt['drop']}")
    byd = collections.defaultdict(list)
    for x in bs: byd[x["di"]].append(x)
    for N in (6, 10, 15, 30):
        kept = [x for L in byd.values() for x in sorted(L, key=lambda z: (z["prio"], z["seq"]))[:N]]; out("UD", f"CAP{N}", kept, wfW0)
    # gated GA Wa k.5 (series only; engine returns daily arrays)
    try:
        byn_g = X.gate_build(C["ds"], C["fixed"], (.6,), "a"); SER, _ = X.gate_series(byn_g, C["byn"], .6, "", nonpo, phis=(0.0,), kappas=(.3, .5))
        p, s, n = SER[(.6, 0.0, "Wa", .5)]; save("UD", "GATE_GA", arrs(G, p, s, n))
    except Exception: say("FAIL|GATE_GA", traceback.format_exc()[-600:])
    # PP / Betr / Sleeper / Fliff books (R14 APP recipes)
    S_, mk8 = Z.S_, Z.mk8
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", ["regular"]); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("sl_nat", rs, "r5hre", True, "none"); R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); R12.finish_prep(); G2 = list(R6.GDAYS)
    say(f"DAYSCHECK|ud days {len(G)} after adding SL/FL {len(G2)}"); G = G2; nonpo = Z.M["nonpo"]

    def one(sz, kd, n_, T, RK, ds, price): return (ds, [S_(sz, kd, n_, T, RK, "hre", "b2", "none")], "chain", price)
    CPP = collections.OrderedDict([("PP4F59", one(4, "F", 3, .59, 5, "pp_excl", "PP")), ("PP4F57", one(4, "F", 3, .57, 5, "pp_excl", "PP")), ("PP5F57", one(5, "F", 3, .57, 5, "pp_excl", "PP")), ("PP5F59", one(5, "F", 3, .59, 5, "pp_excl", "PP"))])
    CSL = collections.OrderedDict([("SL3P57", one(3, "P", 1, .57, 5, "sl_nat", "SL")), ("SL2P57", one(2, "P", 1, .57, 5, "sl_nat", "SL")), ("SL4F57", one(4, "F", 1, .57, 5, "sl_nat", "SL"))])
    CFL = collections.OrderedDict([("FL3P57", one(3, "P", 1, .57, 5, "fl_nat", "FL")), ("FL3P55b", one(3, "P", 2, .55, 5, "fl_nat", "FL")), ("FL4P57", one(4, "P", 1, .57, 5, "fl_nat", "FL"))])
    ALL = collections.OrderedDict(list(CPP.items()) + list(CSL.items()) + list(CFL.items()))
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in ALL]); byn = {c["name"]: r for c, r in res}
    W = {"PP4F59": 1, "PP4F57": .5, "PP5F57": .5, "PP5F59": .5, "SL3P57": 1, "SL2P57": .5, "SL4F57": .5, "FL3P57": 1, "FL3P55b": .5, "FL4P57": .5}; wfa = lambda x: W[x["set"]]
    for app, CC, books in (("PP", CPP, [("BOOK_P3L2G6", (3, 2, 6), lambda: R14.pr_scale("PP", 1.0)), ("BOOK_P6L5G12", (6, 5, 12), lambda: R14.pr_scale("PP", 1.0))]),
                           ("BETR", CPP, [("PPLEGS_P3L2G6", (3, 2, 6), lambda: R14.pr_scale("BETR", 1.0)), ("PPLEGS_P6L5G12", (6, 5, 12), lambda: R14.pr_scale("BETR", 1.0))]),
                           ("SL", CSL, [("NATIVE_x0.9", (3, 2, 6), lambda: R14.pr_sl(.9)), ("NATIVE_x1.0", (3, 2, 6), lambda: R14.pr_sl(1.0))]),
                           ("FL", CFL, [("NATIVE_x0.9", (3, 2, 6), lambda: R14.pr_fl(.9)), ("NATIVE_x1.0", (3, 2, 6), lambda: R14.pr_fl(1.0))])):
        srcs = [k for k in CC if k in byn]
        for nm, cap, mkpr in books:
            try:
                sl = R14.collect2(byn, {k: ALL[k] for k in srcs}, srcs, mkpr()); kept = [x for x in cap_(Z, sl, set(srcs), cap) if nonpo[x["di"]]]
                out(app, nm, kept, wfa)
            except Exception: say(f"FAIL|{app} {nm}", traceback.format_exc()[-600:])


def cap_(Z, slips, srcs, cap):
    return Z.cap_select(slips, srcs, cap)


def part_roi():
    import research_roi_r14 as R
    veto = R.VETO; R.NPL = 0
    R.grid_spec = (lambda: {"vebA_k8_w10": (.55, .6, .65), "vebX_k8_w10": (0.0, .03, .06)}) if veto else (lambda: {"tr10": (.5, .55, .6, .65)})
    orig = R.series_report

    def hook(tag, nm, P, Sl, P0, S0, M, with_pair=True):
        G = M[0]; sn = tag.split("|")[1]
        want = {False: {"N3 tr10 tr10>=0.6": "TR10_N3", "N0 ungated": "UD2_UNGATED_N3"},
                True: {"FIX vebA_k8_w10 vebA_k8_w10>=0.6 T0.535 RK5": "VEBA_FIX", "FIX vebA vebA_k8_w10>=0.6 T0.535 RK5": "VEBA_FIX", "FIX vebA vebA_k8_w10>=0.6 T0.535 RK5": "VEBA_FIX"}}[veto]
        sid = want.get(nm)
        if sid is None and veto and nm.startswith("FIX veb") and nm.endswith("RK5") and "0.6" in nm and "vebA" in nm: sid = "VEBA_FIX"
        if sid is None and veto and nm.startswith("N3 vebX"): sid = "VEBX_N3"
        if sid is None and (not veto) and nm.startswith("N3 tr10"): sid = "TR10_N3"
        say(f"ROISERIES|{sn}|{nm}|sel {sid}")
        if sid and sn.upper().startswith("UD2"): save("UD", "UD2_" + sid, arrs(G, P, Sl, Sl))
        return None
    R.series_report = hook
    R.main()


def part_prim():
    import research_roi_r14c as R
    VT = R.VETO
    R.HEADG = [("vebX_k8_w10", .03)]
    R.mkvariants = lambda: [("ungated T.55 base", .55, "base", {}), ("vebX_k8_w10>=0.03 T.53 base", .53, "base", {0: ("vebX_k8_w10", .03), 1: ("vebX_k8_w10", .03)})]
    R.NPL = 0
    import research_structure_r10 as ST
    orig = ST.caps_series

    def hook(slips, sub, cap, order, G):
        p, s = orig(slips, sub, cap, order, G)
        if cap == R.CAPS["P3L2G6"] and any("vebX" in x for x in sub):
            kept, _ = R.caps_keep([k for k in slips if k["set"] in sub], sub, cap, order, G)
            gi = {str(d): i for i, d in enumerate(G)}
            byd = collections.defaultdict(list)
            for k in kept: byd[k["d"]].append(k)
            rows = {}; drop = 0
            for d, L in byd.items():
                i = gi[d]
                if not ST.M["nonpo"][i]: continue
                acc = []; tot = 0.0; n = 0
                for k in sorted(L, key=lambda z: order.index(z["set"])):
                    ps = set(l[0] for l in k["legs"])
                    if any(len(ps & a) > 1 for a in acc): drop += 1; continue
                    acc.append(ps); tot += k["pr"]; n += 1
                rows[G[i]] = (tot, n, n)
            say(f"SHARE|PRIM_VEBX|dropped {drop}"); save("UD", "PRIM_VEBX_T53", rows)
        return p, s
    ST.caps_series = hook
    R.main()


def part_atlas():
    import research_atlas as ra
    import research_atlas2 as r2
    import research_atlas3_s3 as s3
    import research_atlas4_s4 as a4
    APP = a4.APP
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = r2.prep_versions(conn); df = versions["A"]
    g = r2.load_log2(conn); T, gm = r2.team_tables(g)
    u, F, team, A, agg, comp = r2.process(df, g, T, gm, None, do_rows=False, do_comp=True)
    ctx = s3.make_ctx(u, comp, F); s3.attach_games(ctx, gm)
    env = a4.load_env(conn); a4.attach_env(ctx, env)
    sp = lambda k, side, team, nst=1: dict(k=k, side=side, team=team, env=0, nst=nst, pa=False, tw=None)
    sets = {"underdog": [("UD", "STK_S1_2Px8", ("W3", -0.03, "mmw", "RL"), 2, "P", "o2_AN", 8), ("UD", "STK_S4_4Fx12", ("W1", 0.03, "mmw", "ALL"), 4, "F", "o2x2_AN", 12), ("UD", "STK_NAT_2Px8", ("W3", -0.03, "mmw", "RL"), 2, "P", "nat", 8)],
            "prizepicks": [("PP", "STK_L1_6Fx8", ("W1", 0.0, "mmw", "REG"), 6, "F", "o2_UU", 8), ("PP", "STK_2x2_5Fx8", ("W3", -0.03, "mmw", "REG"), 5, "F", "o2x2_AN", 8)],
            "sleeper": [("SL", "STK_L1_6Fx8", ("W3", -0.03, "mmw", "REG"), 6, "F", "o2x2_AN", 8), ("SL", "STK_L2_3Px5", ("W3", -0.03, "mmw", "REG"), 3, "P", "o2_AN", 5)],
            "fliff": [("FL", "STK_L1_6Fx8", ("W3", -0.03, "mmw", "REG"), 6, "F", "o2x2_AN", 8), ("FL", "STK_L2_3Px5", ("W3", -0.03, "mmw", "REG"), 3, "P", "o2_AN", 5)]}[APP]
    for app, sid, pk, size, st, sn, ns in sets:
        try:
            spec = a4.SPECS[sn]
            if not a4.compat(spec, size, st): say(f"FAIL|{app} {sid} incompatible spec"); continue
            pl = s3.pool(ctx, *pk); H, MA, MW, SG, TL, TE = a4.build4(ctx, pl, size, spec)
            pr = a4.payvec4(size, st, H, MA, MW, SG); p, c = a4.series(pr, H, ns)
            test = u.blk_day >= 1
            save(app, sid + ("_PROXY" if app in ("SL", "FL") else ""), arrs([d for d, t in zip(u.dates, test) if t], p[test], c[test], c[test]))
            if app == "SL":
                SL_ALLIN = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}
                try:
                    import research_structure_r9 as R9
                    SL_ALLIN, SL_CL = R9.SL_ALLIN, R9.SL_CLASSIC
                except Exception:
                    SL_CL = {2: {2: 0.5 * 0 + 3.0}, 3: {3: 3.0, 2: 1.0}, 4: {4: 5.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0}, 6: {6: 20.0, 5: 2.5}}
                Hh = np.nan_to_num(H); gross = np.zeros_like(Hh)
                tab = {size: SL_ALLIN[size]} if st == "P" else SL_CL[size]
                for h, v in tab.items(): gross = np.where(Hh == h, v * MW * (1.788 / 1.808) ** h, gross)
                for scl, lab in ((0.9, "x0.9"), (1.0, "x1.0")):
                    p2, c2 = a4.series(gross * scl - 1.0, H, ns)
                    save(app, f"{sid}_SLTABLE_{lab}", arrs([d for d, t in zip(u.dates, test) if t], p2[test], c2[test], c2[test]))
        except Exception: say(f"FAIL|{app} {sid}", traceback.format_exc()[-800:])


# ------------------------------------------------------------------ SCORE
RANK = [  # app, setid, key
    ("UD", "VETO_Q_2P", "R12P|UD|UD2|K|K|rav|BLD|mvw3b2&a08q"), ("UD", "VETO_Q_4F", "R12P|UD|UD4|K|K|rav|BLD|mvw3b2&a08q"),
    ("PP", "KEEP_EV_4F", "R12P|PP|PP4|K|Kpv|base|BLD|keepwf_def"), ("PP", "KEEP_EV_5F", "R12P|PP|PP5|K|Kpv|base|BLD|keepwf_def"),
    ("PP", "KEEP_MVETO_4F", "R12P|PP|PP4|K|K|base|BLD|keepwf_def&mveto3"), ("PP", "KEEP_5F", "R12P|PP|PP5|K|K|base|BLD|keepwf_def"),
    ("SL", "DERIV_PPkeep_X2", "R12D|PP|sleeper|X2|K|K|rav|BLD|keepwf_def&mveto3"), ("SL", "DERIV_PPkeep_X4F", "R12D|PP|sleeper|X4F|K|K|base|BLD|keepwf_def&pvv35"),
    ("SL", "DERIV_PPkeep_X5F", "R12D|PP|sleeper|X5F|K|K|rav|BLD|keepwf_def&mveto3"), ("SL", "DERIV_UD_X5F", "R12D|UD|sleeper|X5F|K|K|base|BLD|a08q"),
    ("FL", "DERIV_PPkeep_X2", "R12D|PP|fliff|X2|K|K|rav|BLD|keepwf_def&mveto3"), ("FL", "DERIV_PPkeep_X4F", "R12D|PP|fliff|X4F|K|K|base|BLD|keepwf_def&pvv35"),
    ("FL", "DERIV_UD_X5F", "R12D|UD|fliff|X5F|K|K|base|BLD|a08q")]


def load_rank():
    c = db()
    for app, sid, key in RANK:
        r = c.execute("select days, xv, c from nba_research.x_rank_r12_pool where key=%s", (key,)).fetchone()
        if not r: say(f"NORANK|{app}|{sid}|{key}"); continue
        days, xv, cc = (json.loads(z) for z in r)
        save(app, sid, {dt.date.fromordinal(int(d)): (v / 9.0, n / 9.0, n / 9.0) for d, v, n in zip(days, xv, cc) if n > 0})


def is_reg(d): return not (D("2026-04-14") <= d <= D("2026-06-30")) and D("2026-01-01") <= d <= D("2026-12-21")


def metrics(rows, days):
    first = min(rows); uni = [d for d in days if d >= first]
    P = np.array([rows.get(d, (0, 0, 0))[0] for d in uni]); S = np.array([rows.get(d, (0, 0, 0))[1] for d in uni]); N = np.array([rows.get(d, (0, 0, 0))[2] for d in uni])
    def roi(f):
        m = np.array([f(d) for d in uni]) & (S > 0)
        return (100 * P[m].sum() / S[m].sum(), int(m.sum()), float(N[m].sum())) if m.any() else (float("nan"), 0, 0.0)
    a = roi(lambda d: True); h1 = roi(lambda d: d < D("2026-07-01")); h2 = roi(lambda d: d >= D("2026-07-01")); nv = roi(lambda d: d >= D("2026-11-07")); ho = roi(lambda d: D("2026-12-10") <= d <= D("2026-12-21"))
    pre = roi(lambda d: D("2026-07-01") <= d < D("2026-11-07"))
    ws = [(1.0, nv), (0.7, pre), (0.5, h1)]; ws = [(w, z) for w, z in ws if z[1] > 0]
    wroi = sum(w * z[0] for w, z in ws) / sum(w for w, _ in ws)
    bet = S > 0; x = P[bet]; bd = [d for d, b in zip(uni, bet) if b]
    run = best = 0
    for v in x:
        run = run + 1 if v < -1e-9 else 0; best = max(best, run)
    cs = np.cumsum(x); pk = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((pk - cs).max())
    peak = 0.0; cum = 0.0; cur = 0; dr = 0; prev = None
    for d, v in zip(bd, x):
        cum += v; gap = 1 if prev is None else min((d - prev).days, 7); prev = d
        if cum >= peak - 1e-9: peak = max(peak, cum); cur = 0
        else: cur += gap
        dr = max(dr, cur)
    return dict(spd=float(N.sum() / len(uni)), nsl=float(N.sum()), bet=int(bet.sum()), roi=a[0], h1=h1[0], h1d=h1[1], h2=h2[0], h2d=h2[1], nov=nv[0], ho=ho[0], hon=ho[2], defl=a[0] - 8, wroi=wroi - 8,
                run=best, lose=100 * float((x < -1e-9).mean()), dr=dr, dd=dd, units=float(P.sum()), stake=float(S[bet].mean()), first=str(first), du=float(P.sum()) / dd if dd > 0 else float("nan"))


def score():
    load_rank()
    c = db(); days = [r[0] for r in c.execute("select distinct game_date from (select game_date from nba_research.legs_graded where app='underdog' union select game_date from nba_research.legs_graded_live where app='underdog') z order by 1").fetchall()]
    days = [d for d in days if is_reg(d)]; say(f"SCORE|day set {len(days)} regular days {days[0]}..{days[-1]} (25/26 {sum(d < D('2026-07-01') for d in days)}, 26/27 {sum(d >= D('2026-07-01') for d in days)})")
    data = collections.defaultdict(dict)
    for app, sid, d, p, s, n in c.execute("select app,setid,d,profit,staked,n from nba_research.x_final_series where run=%s", (RUNID,)).fetchall():
        if is_reg(d): data[(app, sid)][d] = (p, s, n)
    res = {k: metrics(v, days) for k, v in data.items() if v}
    for (app, sid), m in sorted(res.items()):
        say("METRIC|" + app + "|" + sid + "|" + json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()}))


def main():
    if PART == "struct": part_struct()
    elif PART == "roi": part_roi()
    elif PART == "prim": part_prim()
    elif PART == "atlas": part_atlas()
    elif PART == "score": score()
    else:
        parts = os.environ.get("PARTS", "struct,roi0,roi1,prim,atlas_ud,atlas_pp,atlas_sl,atlas_fl,score").split(",")
        procs = {"struct": dict(PART="struct"), "roi0": dict(PART="roi", VETO="0", APP="underdog", MODES="STUDY", RUN="fc_roi0"), "roi1": dict(PART="roi", VETO="1", APP="underdog", MODES="STUDY", RUN="fc_roi1"),
                 "prim": dict(PART="prim", VETO="1", RUN="fc_prim"), "atlas_ud": dict(PART="atlas", APP="underdog"), "atlas_pp": dict(PART="atlas", APP="prizepicks"),
                 "atlas_sl": dict(PART="atlas", APP="sleeper"), "atlas_fl": dict(PART="atlas", APP="fliff"), "score": dict(PART="score")}
        for p in parts:
            t = time.time(); env = dict(os.environ); env.update(procs[p])
            r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__)], env=env, capture_output=True, text=True, timeout=2400)
            tail = (r.stdout[-1500:] if r.returncode else "") + r.stderr[-2500:]
            say(f"PART|{p}|rc {r.returncode}|{time.time()-t:.0f}s" + ("" if r.returncode == 0 else "|" + tail))
            print(r.stdout[-4000:], flush=True)


if __name__ == "__main__": main()
