#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 15 (front: slip strategy and structure), 2026-12-22/23.
Imports research_structure_r14 (-> r13b -> r13 -> ... r6): same evaluator, legs_graded UNION legs_graded_live (R10 loader, hold-out 12-10..12-21 complete), monthly as-of qualification (n>=60), void-aware pricing, caps, deflation (8 pts), 7-day block paired CIs.
Stages (env STG15):
  NEST  tasks 1+3 : nested walk-forward of the N_eff-budget book (kappa / weights chosen from prior months only) + paired CI vs primary + placebo; empirical-independent-bets risk budget from the realised day correlation (and stake budget in units)
  LATE  task 2    : late-game-only second wave (pool restricted to games tipping >= first tip + D minutes), does it add independent bets
  WIDE  task 4    : widen the PP and Fliff pools (as-of), do they reach 6+/day honestly
Env: STG15 RUN15 PROCS LIMIT.  Writes only nba_research.x_structure_r15_lines / x_structure_r15_cells / x_structure_r15_series."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r14 as R14
B13 = R14.B13; R13 = R14.R13; R12, R11, R10 = R14.R12, R14.R11, R14.R10
R9, R8, R7, R6 = R14.R9, R14.R8, R14.R7, R14.R6
S_, mk8, pnl = R8.S_, R8.mk8, R8.pnl
M = R10.M
STG = os.environ.get("STG15", "NEST"); RUN = os.environ.get("RUN15", "r15"); LIMIT = int(os.environ.get("LIMIT", "0"))
fx = R13.fx; cap_select = R13.cap_select; arr_w = R13.arr_w; seg = R13.seg
collect2, neff_cap, ud_ctx, build_port, PW, PORDER, fl, drought_is, daily_stats = R14.collect2, R14.neff_cap, R14.ud_ctx, R14.build_port, R14.PW, R14.PORDER, R14.fl, R14.drought_is, R14.daily_stats
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r15_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r15_lines(run,stage,line) values (%s,%s,%s)", (RUN, STG, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r15_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r15_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN, stage, name, "M", r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r15_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r15_series where run=%s and name=%s", (RUN, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r15_series values (%s,%s,%s,%s,%s)", [(RUN, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R14, B13, R13, R12, R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (R14, R13, R12, R11, R10, R9, R8, R7): m_.save_series = save_series
R13.save_cell = save_cell; R14.save_cell = save_cell
R11.save_cell = lambda *a, **k: None

# ------------------------------------------------------------------ wave filter (late-game pool) : wraps R6.pool / R8.eval8 (research only; fork-inherited by the workers)
TIP = {}; FIRST = {}; CURW = [None]
_P0 = R6.pool; _E8 = R8.eval8


def pool_w(dk, T, RK, veto, excl):
    base = _P0(dk, T, RK, veto, excl); w = CURW[0]
    if w is None: return base
    kind, mins = w; out = {}
    for d, L in base.items():
        f = FIRST.get(d)
        if f is None: continue
        cut = f + dt.timedelta(minutes=mins); keep = []
        for c in L:
            t = TIP.get((d, c["team"]))
            if t is None: continue
            if (kind == "late" and t >= cut) or (kind == "early" and t < cut): keep.append(c)
        if keep: out[d] = keep
    return out


def eval8_w(cfg):
    CURW[0] = cfg.get("wave")
    try: return _E8(cfg)
    finally: CURW[0] = None


R6.pool = pool_w; R8.eval8 = eval8_w


# ------------------------------------------------------------------ helpers
def evm(p, s, n, em): return p * em, s * em, n * em


def metrics_line(label, kept, wf, p0=None, s0=None, em=None, stage="R15", dd=False, save=True):
    p, s, n = arr_w(kept, wf)
    if em is not None: p, s, n = evm(p, s, n, em)
    r = R13.full(p, s, label, stage, n=n, save=False)
    if r is None: tee(f"R15|{stage} {label}: too few slips"); return None, p, s, n
    pl = (" | " + R13.pair("vs T55 primary", p0, s0, p, s)) if p0 is not None else ""
    tee(f"R15|{stage} " + fl(r, label, p, s) + pl + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} | " + daily_stats(p, s, n))
    if dd: R13.ddline(label, p, s)
    if save: save_cell(stage, label, r, json.dumps(dict(dis=drought_is(p, s))))
    return r, p, s, n


def maxdd(p):
    c = np.cumsum(p); return float(np.max(np.maximum.accumulate(c) - c)) if len(c) else 0.0


# ------------------------------------------------------------------ NEST (tasks 1 and 3)
WSCH = {
    "W0": dict(PW),
    "W1": {"BD": 1, "HD": 1, "B57": 1, "H57": 1, "F4": .5, "F4b": .5, "B55": .25, "H55": .25, "VM4": .1, "VM2": .1, "VH4": .1, "VH2": .1, "VW4": .05, "VW2": .05, "VX4": .05, "VX2": .05},
    "W2": {"BD": 1, "HD": 1, "B57": 1, "H57": 1, "F4": .75, "F4b": .75, "B55": .75, "H55": .75, "VM4": .4, "VM2": .4, "VH4": .4, "VH2": .4, "VW4": .2, "VW2": .2, "VX4": .2, "VX2": .2},
}
KAPS = (.3, .4, .5, .6, .75, 1.0)
BOOKS = [("P4", ["BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"]), ("P5", PORDER)]
CAPSN = [("P6L5G12", (6, 5, 12)), ("P12L10G24", (12, 10, 24))]


def nested(series, keys, rule, em, nmin=40):
    """walk-forward by calendar month over EVAL days em: config of the month chosen only from days strictly before the month (regular days).
    rule ROI: max prior staked ROI | SHARPE: max prior mean/sd of day profit | LOWDD: among prior ROI>=10 the smallest prior max drawdown (else ROI) | SMOOTH: max of ROI averaged over the kappa neighbours (same weights)"""
    G = R6.GDAYS; nonpo = M["nonpo"]; nd = len(G); po = np.zeros(nd); so = np.zeros(nd); no = np.zeros(nd); chosen = []; months = sorted(set((d.year, d.month) for d in G))
    for mo in months:
        idx = np.array([(d.year, d.month) == mo for d in G]) & em
        if not idx.any(): continue
        first = int(np.argmax(idx)); prior = nonpo & (np.arange(nd) < first); sc = {}
        roi = {}
        for k in keys:
            pp, ss = series[k][0][prior], series[k][1][prior]
            roi[k] = (pp.sum() / ss.sum()) if ss.sum() >= nmin else None
        for k in keys:
            pp, ss = series[k][0][prior], series[k][1][prior]
            if roi[k] is None: sc[k] = None; continue
            if rule == "ROI": sc[k] = roi[k]
            elif rule == "SHARPE":
                b = ss > 0; sc[k] = float(pp[b].mean() / max(pp[b].std(), 1e-9))
            elif rule == "LOWDD": sc[k] = (-maxdd(pp[ss > 0]) if roi[k] * 100 >= 10 else -1e6 + roi[k])
            elif rule == "SMOOTH":
                w, kp = k; i = KAPS.index(kp); nb = [(w, KAPS[j]) for j in (i - 1, i, i + 1) if 0 <= j < len(KAPS) and roi.get((w, KAPS[j])) is not None]
                sc[k] = float(np.mean([roi[x] for x in nb]))
        valid = [k for k in keys if sc[k] is not None]
        kstar = max(valid, key=lambda k: sc[k]) if valid else keys[0]
        po[idx] = series[kstar][0][idx]; so[idx] = series[kstar][1][idx]; no[idx] = series[kstar][2][idx]; chosen.append((mo, kstar))
    return po, so, no, chosen


def pair_corr_table(kept, nb=200, seed=15):
    """realised same-day correlation of slip outcomes by the number of shared games (0,1,2+): rho_c = E[(pr_i-mu)(pr_j-mu)]/var, day-block bootstrap CI"""
    pr = np.array([x["pr"] for x in kept]); mu = pr.mean(); v = pr.var()
    byd = collections.defaultdict(list)
    for x in kept: byd[x["di"]].append(x)
    S = {0: [], 1: [], 2: []}; D = {}
    for di, L in byd.items():
        a = {0: [0.0, 0], 1: [0.0, 0], 2: [0.0, 0]}
        for i in range(len(L)):
            gi = set(L[i]["game"])
            for j in range(i + 1, len(L)):
                c = min(2, len(gi & set(L[j]["game"]))); a[c][0] += (L[i]["pr"] - mu) * (L[j]["pr"] - mu); a[c][1] += 1
        D[di] = a
    days = list(D); rng = np.random.default_rng(seed); res = {}
    for c in (0, 1, 2):
        tot = sum(D[d][c][0] for d in days); cnt = sum(D[d][c][1] for d in days); est = tot / cnt / v if cnt else float("nan"); bs = []
        for _ in range(nb):
            ss = rng.choice(len(days), len(days)); t_ = sum(D[days[i]][c][0] for i in ss); n_ = sum(D[days[i]][c][1] for i in ss)
            if n_: bs.append(t_ / n_ / v)
        res[c] = (est, float(np.percentile(bs, 5)) if bs else float("nan"), float(np.percentile(bs, 95)) if bs else float("nan"), cnt)
    return res, v


def rho_fit(kept_by_days, days_ok, nb=0):
    """rho_c estimated only from slips on days in days_ok (boolean array over GDAYS); returns dict c->rho"""
    pr_all = [x["pr"] for x in kept_by_days if days_ok[x["di"]]]; mu = float(np.mean(pr_all)); v = float(np.var(pr_all)); acc = {0: [0.0, 0], 1: [0.0, 0], 2: [0.0, 0]}
    byd = collections.defaultdict(list)
    for x in kept_by_days:
        if days_ok[x["di"]]: byd[x["di"]].append(x)
    for L in byd.values():
        for i in range(len(L)):
            gi = set(L[i]["game"])
            for j in range(i + 1, len(L)):
                c = min(2, len(gi & set(L[j]["game"]))); acc[c][0] += (L[i]["pr"] - mu) * (L[j]["pr"] - mu); acc[c][1] += 1
    return {c: (acc[c][0] / acc[c][1] / v if acc[c][1] else 0.0) for c in acc}, v


def risk_cap(kept, wf, rho, mode, lim):
    """per day: admit slips in priority order while (mode 'R': sd of the weighted day pnl in core-slip-sd units sqrt(Q) <= lim | mode 'N': N_emp=(sum w)^2/Q <= lim),
    Q = sum w^2 + sum_{i!=j} w_i w_j rho(shared games)"""
    byday = collections.defaultdict(list)
    for x in kept: byday[x["di"]].append(x)
    out = []; ne = {}; rk = {}
    for di, L in byday.items():
        adm = []; Q = 0.0; W = 0.0
        for x in sorted(L, key=lambda z: (z["prio"], z["seq"])):
            w = wf(x); gx = set(x["game"]); cross = sum(wf(y) * rho[min(2, len(gx & set(y["game"])))] for y in adm); Q2 = Q + w * w + 2 * w * cross; W2 = W + w
            ok = (math.sqrt(max(Q2, 0)) <= lim + 1e-9) if mode == "R" else (W2 * W2 / max(Q2, 1e-9) <= lim + 1e-9)
            if ok or not adm: adm.append(x); Q, W = Q2, W2; out.append(x)
        ne[di] = W * W / max(Q, 1e-9); rk[di] = math.sqrt(max(Q, 0))
    return out, ne, rk


def stage_NEST():
    ds = ud_ctx(); nonpo = M["nonpo"]; G = R6.GDAYS; nd = len(G)
    tee("R15|PREREG NEST (frozen before any run): sources/priority/caps as R14 PORT. Config space per book x cap = weights {W0 frozen 1/.5/.25/.1; W1 core-heavy 1/.5/.25(fill)/.1/.05; W2 flat-ish 1/.75/.75/.4/.2} x kappa {.3,.4,.5,.6,.75,1.0} (N_eff budget rho .15, R14 rule). Nested walk-forward by calendar month: config of month m chosen ONLY from regular days strictly before m (prior staked n>=40). Evaluation days = regular days from the first month with >=40 prior regular days. PRIMARY nested test (pre-registered): book P4 (BD,HD,B57,H57,F4,F4b,B55,H55) cap P6L5G12, rule ROI, space = 18 configs; robustness (labelled): rules SHARPE / LOWDD / SMOOTH, book P5, cap P12L10G24, all-book joint space. Comparators on the SAME eval days: T.55 primary (B55+H55 P3L2G6), fixed W0/kappa .5 (R14 headline, hindsight), W0/kappa 1.0, median fixed config, best fixed in hindsight. Placebo: random config per month (5000 draws). Paired CI 7-day blocks vs primary. Deflated = raw - 8. Data: legs_graded UNION legs_graded_live (R10 loader) through 12-21.")
    byn, slips, order = build_port(ds); av = set(order); tee("R15|NEST sources built: " + ", ".join(f"{k}:{sum(1 for x in slips if x['set']==k)}" for k in order))
    nrd = nonpo.copy(); cum = np.cumsum(nonpo); first = None
    months = sorted(set((d.year, d.month) for d in G)); em = np.zeros(nd, bool)
    for mo in months:
        idx = np.array([(d.year, d.month) == mo for d in G]) & nonpo
        if not idx.any(): continue
        f0 = int(np.argmax(idx)); prior_n = int(nonpo[:f0].sum())
        if prior_n >= 40: em |= idx
    tee(f"R15|NEST eval days {int(em.sum())} of {int(nonpo.sum())} regular days ({G[int(np.argmax(em))]} onward), 25/26 {int((em & M['H1']).sum())} 26/27 {int((em & M['H2']).sum())}, HO {int((em & M['HO']).sum())}")
    M["nonpo_all"] = nonpo.copy()
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0f, s0f, n0f = arr_w(kept0); p0, s0, n0 = evm(p0f, s0f, n0f, em)
    r0 = R13.full(p0, s0, "T55 primary", "NEST", n=n0, save=False); tee("R15|NESTREF " + fl(r0, "T55 primary P3L2G6 (eval days only)", p0, s0))
    # series for every (book, cap, W, kappa)
    SER = {}
    for bn, srcs in BOOKS:
        srcs = [k for k in srcs if k in av]
        for cn, cap in CAPSN:
            if bn == "P4" and cn == "P12L10G24": continue
            kept = [x for x in cap_select(slips, set(srcs), cap) if nonpo[x["di"]]]
            for wn, W in WSCH.items():
                wf = lambda x, W=W: W[x["set"]]
                for kap in KAPS:
                    k2, _ = neff_cap(kept, wf, kap); p, s, n = arr_w(k2, wf); SER[(bn, cn, wn, kap)] = (p, s, n)
    tee(f"R15|NEST config series built: {len(SER)}")
    def ev(key):
        p, s, n = SER[key]; return evm(p, s, n, em)
    spaces = [("P4 P6L5G12", [(k[2], k[3]) for k in SER if k[:2] == ("P4", "P6L5G12")], ("P4", "P6L5G12")), ("P5 P6L5G12", [(k[2], k[3]) for k in SER if k[:2] == ("P5", "P6L5G12")], ("P5", "P6L5G12")),
              ("P5 P12L10G24", [(k[2], k[3]) for k in SER if k[:2] == ("P5", "P12L10G24")], ("P5", "P12L10G24"))]
    rng = np.random.default_rng(15); table = []
    for sn, keys, bc in spaces:
        series = {k: SER[(bc[0], bc[1], k[0], k[1])] for k in keys}
        fixed = {}
        for k in keys:
            p, s, n = evm(*series[k], em); r = R13.full(p, s, "x", "NEST", n=n, save=False)
            if r: fixed[k] = (r, p, s, n)
        rois = {k: v[0]["roi"] for k, v in fixed.items()}; med = sorted(rois, key=lambda k: rois[k])[len(rois) // 2]; best = max(rois, key=lambda k: rois[k])
        tee(f"R15|NESTFIX {sn}: fixed configs on eval days (ROI): " + " | ".join(f"{k[0]}/k{k[1]} {rois[k]:+.1f}" for k in sorted(rois)) + f" | median {med} {rois[med]:+.1f} | best-in-hindsight {best} {rois[best]:+.1f}")
        for rule in ("ROI", "SHARPE", "LOWDD", "SMOOTH"):
            po, so, no, ch = nested(series, keys, rule, em); r = R13.full(po, so, f"NESTED {sn} {rule}", "NEST", n=no, save=False)
            if r is None: continue
            primary = (sn == "P4 P6L5G12" and rule == "ROI")
            pl = " | " + R13.pair("vs T55 primary", p0, s0, po, so)
            if (("W0", .5) in fixed): pl += " | " + R13.pair("vs fixed W0/k.5", fixed[("W0", .5)][1], fixed[("W0", .5)][2], po, so)
            if (("W0", 1.0) in fixed): pl += " | " + R13.pair("vs fixed W0/k1.0", fixed[("W0", 1.0)][1], fixed[("W0", 1.0)][2], po, so)
            pl += " | " + R13.pair("vs median fixed", fixed[med][1], fixed[med][2], po, so)
            rank = 1 + sum(1 for k in rois if rois[k] > r["roi"])
            tee(f"R15|NESTRES {'[PRIMARY] ' if primary else ''}" + fl(r, f"NESTED {sn} rule {rule}", po, so) + f" | rank among {len(rois)} fixed configs by ROI {rank}" + pl + " | " + daily_stats(po, so, no))
            tee(f"R15|NESTCHOICE {sn} {rule}: " + " ".join(f"{mo[0]%100}-{mo[1]:02d}:{k[0]}/k{k[1]}" for mo, k in ch))
            save_cell("NEST", f"NESTED {sn} {rule}", r, json.dumps(dict(primary=primary, rank=rank))); save_series(f"NEST_{sn.replace(' ', '_')}_{rule}", po, so)
            table.append((sn, rule, r))
        # placebo: random config per month
        mos = [(mo, np.array([(d.year, d.month) == mo for d in G]) & em) for mo in months]; mos = [(mo, ix) for mo, ix in mos if ix.any()]
        vals = []
        for _ in range(5000):
            ps = 0.0; ss = 0.0
            for mo, ix in mos:
                k = keys[rng.integers(len(keys))]; ps += series[k][0][ix].sum(); ss += series[k][1][ix].sum()
            vals.append(100 * ps / max(ss, 1e-9))
        po, so, no, _ = nested(series, keys, "ROI", em); real = 100 * po.sum() / max(so.sum(), 1e-9); vals = np.array(vals)
        tee(f"R15|NESTPLACEBO {sn}: random config per month (5000 draws) ROI mean {vals.mean():+.1f} sd {vals.std():.1f} p05 {np.percentile(vals,5):+.1f} p95 {np.percentile(vals,95):+.1f} | nested(ROI rule) {real:+.1f} = percentile {100*np.mean(vals<=real):.0f}% | fixed W0/k.5 {rois.get(('W0',.5), float('nan')):+.1f} percentile {100*np.mean(vals<=rois.get(('W0',.5), -99)):.0f}%")
    # all-book joint space (book x cap x W x kappa) rule ROI/SHARPE
    keysA = [k for k in SER if k[:2] in (("P4", "P6L5G12"), ("P5", "P6L5G12"), ("P5", "P12L10G24"))]
    for rule in ("ROI", "SHARPE"):
        series = {k: SER[k] for k in keysA}
        # nested() expects (w,kappa) keys for SMOOTH only; ROI/SHARPE are key-agnostic
        po, so, no, ch = nested(series, keysA, rule, em); r = R13.full(po, so, "x", "NEST", n=no, save=False)
        if r: tee(f"R15|NESTRES JOINT-{len(keysA)} " + fl(r, f"NESTED all-books rule {rule}", po, so) + " | " + R13.pair("vs T55 primary", p0, s0, po, so) + " | choices: " + " ".join(f"{mo[0]%100}-{mo[1]:02d}:{k[0]}{k[1]}/{k[2]}/k{k[3]}" for mo, k in ch))
    # ------------------------------------------------------------------ task 3: realised correlation -> empirical independent bets -> daily budget
    tee("R15|PREREG EMP (frozen before any run): candidate list = P5 uncapped-ish (P12L10G24), weights W0; slip outcome correlation by shared games (0,1,2+) estimated from same-day slip pairs (demeaned, divided by slip variance), day-block bootstrap CI; N_emp(day) = (sum w)^2 / (sum w^2 + sum_{i!=j} w_i w_j rho_ij); budget forms: risk budget sqrt(Q) <= R (core-slip-sd units) and N_emp <= Nmax; admission in priority order; out-of-sample check of the model: rho fitted on one season, predicted/realised day-pnl variance on the other; parity budget = the primary's mean day risk; stake scaling to 0.3u primary equivalents.")
    pool_k = [x for x in cap_select(slips, set(order), (12, 10, 24)) if nonpo[x["di"]]]; wfW0 = lambda x: PW[x["set"]]
    rt, v = pair_corr_table(pool_k)
    tee("R15|EMPRHO realised same-day correlation of slip outcomes (P5 P12L10G24 slips, %d): " % len(pool_k) + " | ".join(f"shared games {('2+' if c==2 else c)}: {rt[c][0]:+.3f} [{rt[c][1]:+.3f},{rt[c][2]:+.3f}] ({rt[c][3]} pairs)" for c in (0, 1, 2)) + f" | per-slip sd {math.sqrt(v):.2f}u")
    rho = {c: rt[c][0] for c in rt}
    # out-of-sample model check: fit on 25/26 -> check 26/27 and reverse
    for fitm, tstm, nm in ((M["H1"], M["H2"], "fit 25/26 -> test 26/27"), (M["H2"], M["H1"], "fit 26/27 -> test 25/26")):
        rr, vv = rho_fit(pool_k, fitm)
        for bn_, srcs_ in (("P4 k.5 W0", None),):
            pass
        kept = [x for x in cap_select(slips, set(order), (12, 10, 24)) if tstm[x["di"]]]; mu_t = float(np.mean([y["pr"] for y in kept]))
        byd = collections.defaultdict(list)
        for x in kept: byd[x["di"]].append(x)
        pred = []; real = []
        for di, L in byd.items():
            W = sum(wfW0(x) for x in L); Q = sum(wfW0(x) ** 2 for x in L) + sum(wfW0(L[i]) * wfW0(L[j]) * 2 * rr[min(2, len(set(L[i]["game"]) & set(L[j]["game"])))] for i in range(len(L)) for j in range(i + 1, len(L)))
            pred.append(Q * vv); real.append(sum(wfW0(x) * (x["pr"] - mu_t) for x in L) ** 2)
        tee(f"R15|EMPCHECK {nm}: rho {rr[0]:+.3f}/{rr[1]:+.3f}/{rr[2]:+.3f}; mean predicted day variance {np.mean(pred):.1f}u^2 vs realised mean squared day pnl (demeaned) {np.mean(real):.1f}u^2, ratio realised/predicted {np.mean(real)/np.mean(pred):.2f} (independent-slips model would give {np.mean([sum(wfW0(x)**2 for x in L)*vv for L in byd.values()]):.1f})")
    # primary reference risk (weights 1, T.55 primary slips)
    byp = collections.defaultdict(list)
    for x in kept0: byp[x["di"]].append(x)
    def day_q(L, wf_=lambda x: 1.0):
        Q = sum(wf_(x) ** 2 for x in L)
        for i in range(len(L)):
            for j in range(i + 1, len(L)): Q += 2 * wf_(L[i]) * wf_(L[j]) * rho[min(2, len(set(L[i]["game"]) & set(L[j]["game"])))]
        return Q
    Rp = np.array([math.sqrt(day_q(L)) for L in byp.values()]); Wp = np.array([len(L) for L in byp.values()]); Np = Wp ** 2 / np.array([day_q(L) for L in byp.values()])
    tee(f"R15|EMPPRIMARY T.55 primary (3.5 slips/day): mean day risk sqrt(Q) {Rp.mean():.2f} (p95 {np.percentile(Rp,95):.2f}) core-slip-sd units; empirical independent bets/day N_emp {Np.mean():.2f} (p95 {np.percentile(Np,95):.2f}); naive count {Wp.mean():.2f}")
    p_ref, s_ref, n_ref = arr_w(kept0); sd_ref = float(np.std(p_ref[nonpo & (s_ref > 0)]))
    rows = []
    # budgets
    Rgrid = sorted(set([round(Rp.mean() * f, 2) for f in (.9, 1.0, 1.15, 1.3, 1.5, 1.75, 2.0)] + [3.0, 99.0]))
    for mode, grid in (("R", Rgrid), ("N", [2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 99.0])):
        for lim in grid:
            kk, ne, rk = risk_cap(pool_k, wfW0, rho, mode, lim); p, s, n = arr_w(kk, wfW0); r = R13.full(p, s, "x", "EMP", n=n, save=False)
            if r is None: continue
            nm = f"EMP {'risk R' if mode=='R' else 'N_emp'} <= {lim}"
            sdb = float(np.std(p[nonpo & (s > 0)])); scale = .3 * sd_ref / sdb if sdb > 0 else float("nan")
            sm = nonpo & (s > 0); st = s[sm]
            tee("R15|EMPBOOK " + fl(r, nm, p, s) + " | " + R13.pair("vs T55 primary", p_ref, s_ref, p, s) + f" | mean N_emp/day {np.mean(list(ne.values())):.2f} mean risk {np.mean(list(rk.values())):.2f} | day-pnl sd {sdb:.2f}u vs primary {sd_ref:.2f}u -> SD-parity scale per core unit {scale:.3f}u | daily stake in units at 0.3u/core unit: mean {.3*st.mean():.2f} p95 {.3*np.percentile(st,95):.2f} max {.3*st.max():.2f}; at SD-parity scale: mean {scale*st.mean():.2f} p95 {scale*np.percentile(st,95):.2f} max {scale*st.max():.2f}")
            save_cell("EMP", nm, r, json.dumps(dict(scale=scale, mean_neff=float(np.mean(list(ne.values()))))))
            rows.append((nm, lim, mode, r, scale, st))
    # compare with proxy kappa books at the same days
    for kap in (.4, .5):
        k2, ne = neff_cap(pool_k, wfW0, kap); p, s, n = arr_w(k2, wfW0); r = R13.full(p, s, "x", "EMP", n=n, save=False)
        if r:
            mr = [math.sqrt(day_q(L, wfW0)) for L in [[x for x in k2 if x["di"] == di] for di in sorted(set(x["di"] for x in k2))][:400]]
            tee("R15|EMPPROXY " + fl(r, f"R14 proxy N_eff kappa {kap} (P5 P12L10G24 W0)", p, s) + f" | proxy budget mean {np.mean(list(ne.values()))*kap:.1f} weighted units vs empirical risk of the admitted set mean {np.mean(mr):.2f} sd units")
    tee("R15|NEST done")


# ------------------------------------------------------------------ LATE (task 2)
def stage_LATE():
    global TIP, FIRST
    ds = ud_ctx(); nonpo = M["nonpo"]; G = R6.GDAYS
    TIP.update(R14.load_tips())
    for (d, k), t in TIP.items():
        if d not in FIRST or t < FIRST[d]: FIRST[d] = t
    tee(f"R15|PREREG LATE (frozen before any run): wave 2 = slips built from a LATE pool: only candidate legs whose game tips >= first tip of the day + D minutes (D in 90,150); EARLY pool = tips < first tip + D (wave 1). Sources per wave: B57,H57 (T.57 chain), F4 (4Fx2 T.57 RK5), B55,H55 (T.55 chain); as-of qualification unchanged (no hindsight; the pool filter uses only tip times known at build time). Weights 1/1/.5/.5/.5. Books: LATE alone, EARLY alone, SPLIT = EARLY+LATE jointly capped, ADD = full-pool P4 (R14 headline kappa .5) + late wave on top; compare daily-pnl correlation, empirical independent bets N_emp (realised rho by shared games), paired vs P4 k.5 and vs primary. Same-night test: late slips skipped if every wave-1 slip settled (last tip +2.5h) before the late slip's first tip -5min lost (k>=1), placebo 400 within-day shuffles. Tip keys resolved {len(TIP)}, days with tips {len(FIRST)}.")
    byn, slips, order = build_port(ds)
    tee(f"R15|LATE full-pool sources built {len(byn)}")
    wfP = lambda x: PW.get(x["set"], LWALL.get(x["set"], .5))
    fullk = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]
    p4k, _ = neff_cap(fullk, wfP, .5); p4p, p4s, p4n = arr_w(p4k, wfP)
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    r4 = R13.full(p4p, p4s, "P4k.5", "LATE", n=p4n, save=False); tee("R15|LATEREF " + fl(r4, "P4 book kappa .5 P6L5G12 (full pool, R14 headline reproduced)", p4p, p4s))
    pool_k = [x for x in cap_select(slips, set(order), (12, 10, 24)) if nonpo[x["di"]]]; rt, v = pair_corr_table(pool_k); rho = {c: rt[c][0] for c in rt}
    tee("R15|LATERHO realised rho by shared games " + " | ".join(f"{('2+' if c==2 else c)}: {rho[c]:+.3f}" for c in (0, 1, 2)))
    def nemp(kept, wf):
        byd = collections.defaultdict(list)
        for x in kept: byd[x["di"]].append(x)
        out = []
        for L in byd.values():
            W = sum(wf(x) for x in L); Q = sum(wf(x) ** 2 for x in L) + sum(2 * wf(L[i]) * wf(L[j]) * rho[min(2, len(set(L[i]["game"]) & set(L[j]["game"])))] for i in range(len(L)) for j in range(i + 1, len(L)))
            out.append(W * W / max(Q, 1e-9))
        return float(np.mean(out)) if out else float("nan")
    tee(f"R15|LATENEMP full-pool P4 k.5: empirical independent bets/day {nemp(p4k, wfP):.2f} (slips/day {p4n[nonpo & (p4n>0)].mean():.2f}); T.55 primary {nemp(kept0, lambda x: 1.0):.2f}")
    SRC = [("B57", R13.src_sets(.57, "sr")), ("H57", R13.src_sets(.57, "rav_hand_shr")), ("F4", [S_(4, "F", 2, .57, 5, "sr", "none", "hi")]), ("B55", R13.src_sets(.55, "sr")), ("H55", R13.src_sets(.55, "rav_hand_shr"))]
    LW0 = {"B57": 1, "H57": 1, "F4": .5, "B55": .5, "H55": .5}
    for D in (90, 150):
        for kind in ("late", "early"):
            cfgs = [mk8(f"{kind[0]}{D}_{n}", ds, sets, "chain", wave=(kind, D)) for n, sets in SRC]
            res = R8.par8(cfgs); b2 = {c["name"]: r for c, r in res}
            for n, w in LW0.items(): LWALL[f"{kind[0]}{D}_{n}"] = w
            C = {f"{kind[0]}{D}_{n}": (None, None, None, "UD") for n in LW0}; ordr = [f"{kind[0]}{D}_{n}" for n, _ in SRC if f"{kind[0]}{D}_{n}" in b2]
            sl = collect2(b2, {k: C[k] for k in ordr}, ordr)
            WAVE[(kind, D)] = (sl, ordr)
            dayspool = len(set(x["di"] for x in sl if nonpo[x["di"]]))
            tee(f"R15|LATEBUILT {kind} D={D}: slips {len(sl)} on {dayspool} regular days")
        # per wave books
        for kind in ("late", "early"):
            sl, ordr = WAVE[(kind, D)]
            wfK = lambda x: LWALL[x["set"]]
            kept = [x for x in cap_select(sl, set(ordr), (4, 3, 8)) if nonpo[x["di"]]]
            r, p, s, n = metrics_line(f"{kind.upper()} wave alone D={D} P4L3G8", kept, wfK, p0, s0, None, "LATE", dd=False)
            WAVE[(kind, D, "k")] = kept
        # correlations and additions
        kl, ke = WAVE[("late", D, "k")], WAVE[("early", D, "k")]
        pl_, sl_, nl_ = arr_w(kl, lambda x: LWALL[x["set"]]); pe_, se_, ne_ = arr_w(ke, lambda x: LWALL[x["set"]])
        tee(f"R15|LATECORR D={D}: daily pnl corr LATE~EARLY {R12.corr(pl_, pe_, nonpo):+.2f} | LATE~full P4 k.5 {R12.corr(pl_, p4p, nonpo):+.2f} | EARLY~full P4 k.5 {R12.corr(pe_, p4p, nonpo):+.2f} | late days with slips {int(((sl_>0)&nonpo).sum())}, late slips/day on those {nl_[(sl_>0)&nonpo].mean() if ((sl_>0)&nonpo).any() else 0:.2f}")
        # cross-wave slip correlation realised: pairs (early slip, late slip) same day
        cr = []; bd = collections.defaultdict(lambda: ([], []))
        for x in kl: bd[x["di"]][0].append(x)
        for x in ke: bd[x["di"]][1].append(x)
        allp = [x["pr"] for x in kl + ke]; mu = np.mean(allp); vv = np.var(allp); within_l = []; cross = []; within_e = []
        for di, (A, Bq) in bd.items():
            for i in range(len(A)):
                for j in range(i + 1, len(A)): within_l.append((A[i]["pr"] - mu) * (A[j]["pr"] - mu))
            for i in range(len(Bq)):
                for j in range(i + 1, len(Bq)): within_e.append((Bq[i]["pr"] - mu) * (Bq[j]["pr"] - mu))
            for a in A:
                for b in Bq: cross.append((a["pr"] - mu) * (b["pr"] - mu))
        tee(f"R15|LATEXRHO D={D}: realised slip correlation within LATE {np.mean(within_l)/vv if within_l else float('nan'):+.3f} ({len(within_l)} pairs), within EARLY {np.mean(within_e)/vv if within_e else float('nan'):+.3f} ({len(within_e)}), LATE x EARLY same day {np.mean(cross)/vv if cross else float('nan'):+.3f} ({len(cross)}) (games disjoint by construction)")
        # SPLIT and ADD books with kappa
        allsl = WAVE[("late", D)][0] + WAVE[("early", D)][0]; ordall = WAVE[("early", D)][1] + WAVE[("late", D)][1]
        for sl in allsl: sl["prio"] = ordall.index(sl["set"])
        wfL = lambda x: LWALL[x["set"]]
        for cn, cap in (("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16))):
            ks = [x for x in cap_select(allsl, set(ordall), cap) if nonpo[x["di"]]]
            for kap in (.5, .75, 1.0):
                k2, _ = neff_cap(ks, wfL, kap); r, p, s, n = metrics_line(f"SPLIT early+late D={D} {cn} kappa {kap}", k2, wfL, p0, s0, None, "LATE")
                if r: tee(f"R15|LATESPLIT D={D} {cn} k{kap}: N_emp {nemp(k2, wfL):.2f} | " + R13.pair("vs full-pool P4 k.5", p4p, p4s, p, s))
        # ADD: full-pool P4 k.5 admitted slips + late-wave slips (late priority after, own weights) under a joint kappa budget
        ordl = WAVE[("late", D)][1]
        for sl in WAVE[("late", D)][0]: sl["prio"] = 100 + ordl.index(sl["set"])
        wfA = lambda x: PW[x["set"]] if x["set"] in PW else LWALL[x["set"]]
        for kap in (.5, .6, .75):
            comb = fullk + [x for x in kl]
            for x in comb:
                if "prio" not in x: x["prio"] = 0
            k2, _ = neff_cap(comb, wfA, kap)
            r, p, s, n = metrics_line(f"ADD late(D={D}) onto P4 P6L5G12 kappa {kap}", k2, wfA, p0, s0, None, "LATE")
            if r: tee(f"R15|LATEADD D={D} k{kap}: N_emp {nemp(k2, wfA):.2f} vs P4 k.5 {nemp(p4k, wfP):.2f} | " + R13.pair("vs P4 k.5", p4p, p4s, p, s))
        # ADDCAP: late wave on top of P4, JOINTLY capped (player/leg/game/team caps over the union), then the N_eff budget
        P4S = {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}; uni = slips + WAVE[("late", D)][0]
        for cn, cap in (("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16))):
            ksu = [x for x in cap_select(uni, P4S | set(ordl), cap) if nonpo[x["di"]]]
            for kap in (.5, .6, .75):
                k2, _ = neff_cap(ksu, wfA, kap); r, p, s, n = metrics_line(f"ADDCAP late(D={D}) onto P4 jointly capped {cn} kappa {kap}", k2, wfA, p0, s0, None, "LATE")
                if r: tee(f"R15|LATEADDCAP D={D} {cn} k{kap}: N_emp {nemp(k2, wfA):.2f} | share of admitted slips from the late wave {100*sum(1 for x in k2 if x['set'] in LWALL)/max(len(k2),1):.0f}% | " + R13.pair("vs P4 k.5", p4p, p4s, p, s))
        # extra independent N: late-only incremental N_emp when added to the P4 k.5 admitted set without budget
        un = p4k + kl; tee(f"R15|LATEINDEP D={D}: N_emp P4 k.5 {nemp(p4k, wfP):.2f} -> P4 k.5 + late wave (no budget) {nemp(un, wfA):.2f}; slips/day {arr_w(un, wfA)[2][nonpo & (arr_w(un, wfA)[2]>0)].mean():.2f} vs {p4n[nonpo & (p4n>0)].mean():.2f}")
        # same-night rule: skip late slips if all settled wave-1 slips lost
        SETTLE = dt.timedelta(hours=2.5); LEAD = dt.timedelta(minutes=5); rng = np.random.default_rng(15)
        for x in kl + p4k:
            t = R14.slip_tips(x, TIP)
            if t: x["ft"], x["lt"] = t
        L_ok = [x for x in kl if "ft" in x]; E_ok = [x for x in p4k if "lt" in x]; bdl = collections.defaultdict(list); bde = collections.defaultdict(list)
        for x in L_ok: bdl[x["di"]].append(x)
        for x in E_ok: bde[x["di"]].append(x)
        def rule(prs=None):
            saved = 0.0; sk = 0; held = 0; tot = 0
            for di, Ls in bdl.items():
                Es = bde.get(di, [])
                for j, x in enumerate(Ls):
                    tot += 1; settled = [y for y in Es if y["lt"] + SETTLE <= x["ft"] - LEAD]
                    if not settled: continue
                    held += 1
                    pr_e = [y["pr"] for y in settled] if prs is None else prs[di](len(settled))
                    if all(v_ < 0 for v_ in pr_e): saved -= x["pr"]; sk += 1
            return saved, sk, held, tot
        real, sk, held, tot = rule(); pl = []
        allE = {di: [y["pr"] for y in Es] for di, Es in bde.items()}
        for _ in range(400):
            prs = {di: (lambda k, di=di: list(rng.choice(allE[di], size=k, replace=False)) if len(allE.get(di, [])) >= k else [0.0]) for di in bdl}
            pl.append(rule(prs)[0])
        pl = np.array(pl)
        tee(f"R15|LATESEQ D={D}: late slips {tot}, holdable (a wave-1 slip settled >=5min before its first tip) {held} ({100*held/max(tot,1):.0f}%), skipped {sk}, profit saved {real:+.1f}u | placebo mean {pl.mean():+.1f} sd {pl.std():.1f} -> z {(real-pl.mean())/max(pl.std(),1e-9):+.1f}")
    tee("R15|LATE done")


# ------------------------------------------------------------------ WIDE (task 4)
def stage_WIDE():
    rawu, rawp = R12.prep(True, False)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", ["regular"]); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); R12.finish_prep(); nonpo = M["nonpo"]
    tee("R15|PREREG WIDE (frozen before any run): PP core = R14 book (PP4F59 w1; PP4F57, PP5F57, PP5F59 w.5, all x3 RK5 T as named). PP wide sources (as-of qualification n>=60, chain mode, priority order below, weights): PP3F57x3 RK5 .5; PP3F55x3 RK6 .25; PP4F55x4 RK6 .25; PP5F55x3 RK6 .25; PP6F57x2 RK6 .25; PP2P57x3 RK5 .25; PP3P57x3 RK5 .25; PP4F53x4 RK7 .1; PP5F53x4 RK7 .1; PP3F53x4 RK7 .1; PP4P57x2 RK5 .1. Fliff core = R14 book (FL3P57 x1 w1; FL3P55 x2 .5; FL4P57 x1 .5), Fliff wide: FL3F57x2 RK5 .5; FL4F57x2 RK5 .5; FL5F57x1 RK5 .25; FL3P55x4 RK6 .25; FL4P55x2 RK6 .25; FL3F55x3 RK6 .25; FL4F55x3 RK6 .25; FL5F55x2 RK6 .1; FL3P53x4 RK7 .1; FL4P53x3 RK7 .1; FL3F53x4 RK7 .1 (Fliff Flex priced with the PP Flex proxy x own per-leg mult, scale .9; table UNCONFIRMED). Caps P3L2G6..P16L12G32 + kappa N_eff budget. 'Reaches 6+/day honestly' = spd >= 6 AND deflated ROI > 0 AND both seasons positive (Fliff: 26/27 only, so 'not testable' on 25/26) AND hold-out 12-10..12-21 > 0 AND in-season drought <= 60 d. Deflated = raw - 8.")
    CPP = collections.OrderedDict([("PP4F59", (4, "F", 3, .59, 5, 1.0)), ("PP4F57", (4, "F", 3, .57, 5, .5)), ("PP5F57", (5, "F", 3, .57, 5, .5)), ("PP5F59", (5, "F", 3, .59, 5, .5)),
                                   ("PP3F57", (3, "F", 3, .57, 5, .5)), ("PP3F55", (3, "F", 3, .55, 6, .25)), ("PP4F55", (4, "F", 4, .55, 6, .25)), ("PP5F55", (5, "F", 3, .55, 6, .25)), ("PP6F57", (6, "F", 2, .57, 6, .25)),
                                   ("PP2P57", (2, "P", 3, .57, 5, .25)), ("PP3P57", (3, "P", 3, .57, 5, .25)), ("PP4F53", (4, "F", 4, .53, 7, .1)), ("PP5F53", (5, "F", 4, .53, 7, .1)), ("PP3F53", (3, "F", 4, .53, 7, .1)), ("PP4P57", (4, "P", 2, .57, 5, .1))])
    CFL = collections.OrderedDict([("FL3P57", (3, "P", 1, .57, 5, 1.0)), ("FL3P55b", (3, "P", 2, .55, 5, .5)), ("FL4P57", (4, "P", 1, .57, 5, .5)),
                                   ("FL3F57", (3, "F", 2, .57, 5, .5)), ("FL4F57", (4, "F", 2, .57, 5, .5)), ("FL5F57", (5, "F", 1, .57, 5, .25)), ("FL3P55w", (3, "P", 4, .55, 6, .25)), ("FL4P55", (4, "P", 2, .55, 6, .25)),
                                   ("FL3F55", (3, "F", 3, .55, 6, .25)), ("FL4F55", (4, "F", 3, .55, 6, .25)), ("FL5F55", (5, "F", 2, .55, 6, .1)), ("FL3P53", (3, "P", 4, .53, 7, .1)), ("FL4P53", (4, "P", 3, .53, 7, .1)), ("FL3F53", (3, "F", 4, .53, 7, .1))])
    ALL = collections.OrderedDict()
    for k, (sz, kd, n, T, RK, w) in CPP.items(): ALL[k] = ("pp_excl", [S_(sz, kd, n, T, RK, "hre", "b2", "none")], "chain", "PP")
    for k, (sz, kd, n, T, RK, w) in CFL.items(): ALL[k] = ("fl_nat", [S_(sz, kd, n, T, RK, "hre", "b2", "none")], "chain", "FL")
    names = list(ALL)
    if LIMIT: names = names[:LIMIT] + [k for k in names if k.startswith("FL")][:LIMIT]
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    W = {k: v[5] for k, v in list(CPP.items()) + list(CFL.items())}; wf = lambda x: W[x["set"]]
    for app, CC, mkpr in (("PP", CPP, lambda: R14.pr_scale("PP", 1.0)), ("FL", CFL, lambda: R14.pr_fl(.9))):
        srcs = [k for k in CC if k in byn]; prf = mkpr()
        for k in srcs:
            slk = [x for x in collect2(byn, {k: ALL[k]}, [k], prf)]; kk = [x for x in cap_select(slk, {k}, (8, 6, 16)) if nonpo[x["di"]]]; p, s, n = arr_w(kk); r = R13.full(p, s, k, "WIDEALONE", n=n, save=False)
            if r: tee("R15|WIDEALONE " + fl(r, f"{k} alone P8L6G16 1u/slip", p, s) + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'}")
        slips = collect2(byn, {k: ALL[k] for k in srcs}, srcs, prf)
        ndef = [k for k in srcs if (CC[k][5] >= .5)]
        stepsets = [("core R14 book", [k for k in srcs if k in (("PP4F59", "PP4F57", "PP5F57", "PP5F59") if app == "PP" else ("FL3P57", "FL3P55b", "FL4P57"))]), ("+ weight>=.5 wide", ndef), ("+ weight>=.25", [k for k in srcs if CC[k][5] >= .25]), ("all sources", srcs)]
        p0 = s0 = None; rows = []
        for sn, ss in stepsets:
            if not ss: continue
            for cn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8)), ("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16)), ("P12L10G24", (12, 10, 24)), ("P16L12G32", (16, 12, 32))):
                kept = [x for x in cap_select(slips, set(ss), cap) if nonpo[x["di"]]]
                r, p, s, n = metrics_line(f"{app} {sn} {cn}", kept, wf, None, None, None, "WIDE")
                if r is None: continue
                ok = r["spd"] >= 6 and r["defl"] > 0 and (r["h1"] != r["h1"] or r["h1"] > 0) and r["h2"] > 0 and r["ho"] == r["ho"] and r["ho"] > 0 and drought_is(p, s) <= 60
                tee(f"R15|WIDEVERDICT {app} {sn} {cn}: spd {r['spd']:.2f} defl {r['defl']:+.1f} 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} drought {drought_is(p, s)}d -> {'REACHES 6+/day honestly' if ok else ('below 6/day' if r['spd'] < 6 else 'fails honesty test')}")
                rows.append((sn, cn, cap, kept, r))
            # kappa budget on the widest cap
            for cn, cap in (("P12L10G24", (12, 10, 24)),):
                kept = [x for x in cap_select(slips, set(ss), cap) if nonpo[x["di"]]]
                for kap in (.4, .5, .75, 1.0):
                    k2, _ = neff_cap(kept, wf, kap); r, p, s, n = metrics_line(f"{app} {sn} {cn} kappa {kap}", k2, wf, None, None, None, "WIDEK")
                    if r: tee(f"R15|WIDEKV {app} {sn} {cn} k{kap}: spd {r['spd']:.2f} defl {r['defl']:+.1f} 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} drought {drought_is(p, s)}d")
        # payout-scale sensitivity for the best >=6/day row if any, and for the widest book
        for sc in (.8, .9, 1.0, 1.1, 1.2):
            prx = R14.pr_scale("PP", sc) if app == "PP" else R14.pr_fl(sc * .9)
            slx = collect2(byn, {k: ALL[k] for k in srcs}, srcs, prx); kx = [x for x in cap_select(slx, set(stepsets[2][1]), (12, 10, 24)) if nonpo[x["di"]]]; px, sx, nx = arr_w(kx, wf); rx = R13.full(px, sx, "x", "WIDES", n=nx, save=False)
            if rx: tee(f"R15|WIDESCALE {app} '+ weight>=.25' P12L10G24 payout scale x{sc}: spd {rx['spd']:.2f} ROI {fx(rx['roi'])} defl {fx(rx['defl'])} (25/26 {fx(rx['h1'])}, 26/27 {fx(rx['h2'])})")
    tee("R15|WIDE done")


STAGES = {"NEST": stage_NEST, "LATE": stage_LATE, "WIDE": stage_WIDE}
LWALL = {}; WAVE = {}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R15|START stage {STG} run {RUN} procs {R8.PROCS} limit {LIMIT}")
    STAGES[STG](); tee(f"R15|DONE stage {STG} in {time.time()-t0:.0f}s")
