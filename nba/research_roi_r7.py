#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 7 (front: internal data analysis / ROI finding), 2026-12-22.
Builds on research_roi_r6.py / research_structure_r6.py (exact v3.5 replay, r5hre rank, strict monthly walk-forward qualification n>=60,
REAL void evaluator, PLACEABLE-ONLY, postseason switch). Output table nba_research.x_roi_r7_lines (read-only otherwise).
MODE:
  K1  task 1 + task 4(a,b): calibrated-hre family. Calibration by (prop family x side x line-bucket x line_type) with hierarchical empirical-Bayes
      shrinkage (fitted monthly on graded legs strictly before the month), Platt-style L2 logistic stack, blends with sr, 20 placebos each, paired CI vs sr.
  F   task 2: ROI vs slips/day frontier for UD2, UD4, UD2+UD4, PP5 (Flex), SL5 (UD regular legs at PP-Flex proxy payouts) under caps (player/leg, share, game).
  FAM task 3: per prop family / side slip construction (as-of exclusion + weighting + single-family/side slips), placebo = shuffled cell stats.
  KEL task 4(c): Kelly-fraction staking with drawdown cap on the recommended-cell daily series (as-of edge estimate).
Env: MODE POS PLACE RUN PROCS NPLC B DEND KEYS
Pre-registered keys/forms and tests are listed in nba/research/AGENT_ROI_LOG_ENTRY7.md."""
import os, sys, math, collections, datetime as dt, time, bisect, itertools
import numpy as np, psycopg
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r4 as R4
import research_structure_r6 as S
import research_roi_r6 as R6

E = os.environ.get; D = dt.date.fromisoformat
MODE = E("MODE", "K1"); POS = R6.POS; PLACE = R6.PLACE; RUN = E("RUN", "roi7"); PROCS = int(E("PROCS", "4")); NPLC = int(E("NPLC", "20")); BOOT = int(E("B", "3000"))
WF0 = R.WF0; SPLIT = R.SPLIT; VOIDP = R.VOID
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r7_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r7_lines(run,mode,line) values (%s,%s,%s)", (RUN + ("_po" if POS else "") + ("" if PLACE else "_np"), MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


# ================================================================== calibration family
FAM = R6.FAM; FAMS = ["pts", "reb", "ast", "tpm", "combo", "def", "oth"]; FIX = {f: i for i, f in enumerate(FAMS)}
LTC = {"regular": 0, "lower_payout": 1, "higher_payout": 2}


def lgt(p): p = np.clip(p, .02, .98); return np.log(p / (1 - p))


def design(hre, hd, mm, side, lt, lb, fam):
    """raw design columns (numeric block first, then dummies); standardisation of the numeric block done by caller with pre-WF0 stats"""
    hdm = np.isnan(hd); hd2 = np.where(hdm, hre, hd)
    num = np.column_stack([lgt(hre), lgt(hd2), np.log(np.clip(mm, .3, 3.0)), lgt(hre) * side])
    dum = [hdm.astype(float), side.astype(float), (lt == 1).astype(float), (lt == 2).astype(float), (lb == 0).astype(float), (lb == 2).astype(float)]
    for f in range(1, 7): dum.append((fam == f).astype(float)); dum.append(((fam == f) & (side == 1)).astype(float))
    return num, np.column_stack(dum)


def fit_logit(X, y, lam=8.0, it=30):
    n, k = X.shape; w = np.zeros(k); pen = np.r_[0.0, np.ones(k - 1)]
    for _ in range(it):
        z = np.clip(X @ w, -30, 30); p = 1 / (1 + np.exp(-z)); g = X.T @ (p - y) + lam * pen * w
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.diag(pen); step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-6: break
    return w


def attach_cal7(raw, lines, legs):
    """attach to every leg (d>=WF0): cal (=r6 cal), c2a, c2b, c2c150, c2c400, hier, c2d, stk. All fitted on graded UD rows strictly before the leg's month."""
    t0 = time.time(); gi = [i for i, r in enumerate(raw) if not r[11]]; N = len(gi)
    d_ = np.array([raw[i][0].toordinal() for i in gi]); side = np.array([1 if raw[i][1] == "Under" else 0 for i in gi]); prop = [raw[i][2] for i in gi]
    lt = np.array([LTC.get(raw[i][3], 0) for i in gi]); won = np.array([raw[i][4] for i in gi], float); hre = np.array([raw[i][6] for i in gi], float)
    hd = np.array([np.nan if raw[i][7] is None else raw[i][7] for i in gi], float); mm = np.array([raw[i][5] / 1.7857 for i in gi], float)
    ln = np.array([np.nan if lines[i] is None else lines[i] for i in gi], float); fam = np.array([FIX[FAM.get(p, "oth")] for p in prop]); pu = sorted(set(prop)); pix = {p: i for i, p in enumerate(pu)}; pc = np.array([pix[p] for p in prop])
    # line bucket per prop from pre-WF0 rows
    q = {}
    pre = d_ < WF0.toordinal()
    for p in pu:
        m = pre & (pc == pix[p]) & ~np.isnan(ln)
        if m.sum() >= 200: q[p] = (np.quantile(ln[m], 1 / 3), np.quantile(ln[m], 2 / 3))
    def lbucket(props, lnv):
        out = np.ones(len(props), int)
        for i, (p, l) in enumerate(zip(props, lnv)):
            if p in q and not np.isnan(l): out[i] = 0 if l <= q[p][0] else (2 if l > q[p][1] else 1)
        return out
    lb = lbucket(prop, ln)
    num, dum = design(hre, hd, mm, side, lt, lb, fam); mu = num[pre].mean(0); sd = num[pre].std(0) + 1e-9; Xall = np.column_stack([np.ones(N), (num - mu) / sd, dum])
    # legs
    LM = {}; HM = {}
    for r, l_ in zip(raw, lines):
        k = (r[0], r[8], r[2], r[1], r[3])
        if l_ is not None and (k not in LM or l_ < LM[k]): LM[k] = l_
        if k not in HM and r[7] is not None: HM[k] = r[7]
    L = [l for l in legs if l["d"] >= WF0]; nL = len(L)
    lprop = [l["b"][1] for l in L]; lside = np.array([1 if l["b"][0] == "Under" else 0 for l in L]); llt = np.array([LTC.get(l["b"][2], 0) for l in L])
    lh = np.array([l["hre"] for l in L], float); lmm = np.array([l["mm"] for l in L], float); lfam = np.array([FIX[FAM.get(p, "oth")] for p in lprop])
    lln = np.array([LM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in L], float); lhd = np.array([HM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in L], float)
    llb = lbucket(lprop, lln); lpc = np.array([pix.get(p, 0) for p in lprop]); ld = np.array([l["d"].toordinal() for l in L])
    lnum, ldum = design(lh, lhd, lmm, lside, llt, llb, lfam); LX = np.column_stack([np.ones(nL), (lnum - mu) / sd, ldum])
    cell = lambda f, s, t_, b_: ((f * 2 + s) * 3 + t_) * 3 + b_
    NC = 7 * 2 * 3 * 3
    out = {k: np.array([l["hre"] for l in L], float) for k in ("cal", "c2a", "c2b", "c2c150", "c2c400", "hier", "c2d", "stk")}
    months = sorted(set((l["d"].year, l["d"].month) for l in L))
    for (y, m) in months:
        st = dt.date(y, m, 1).toordinal(); tr = d_ < st; li = np.where((ld >= st) & (ld < dt.date(y + (m == 12), m % 12 + 1, 1).toordinal()))[0]
        if len(li) == 0: continue
        # cal1: isotonic by family x side (as r6) ; identity if n<500
        p1_tr = hre[tr].copy(); p1_L = lh[li].copy(); trix = np.where(tr)[0]
        for f in range(7):
            for s in (0, 1):
                mt = tr & (fam == f) & (side == s)
                if mt.sum() < 500: continue
                xs, ys = R6.fit_iso(hre[mt], won[mt]); pos = np.searchsorted(trix, np.where(mt)[0]); p1_tr[pos] = np.clip(np.interp(hre[mt], xs, ys), .02, .98)
                ml = (lfam[li] == f) & (lside[li] == s)
                if ml.any(): p1_L[ml] = np.clip(np.interp(lh[li][ml], xs, ys), .02, .98)
        res = won[tr] - p1_tr
        def delta(codes_tr, codes_L, n_codes, k):
            n_ = np.bincount(codes_tr, minlength=n_codes).astype(float); s_ = np.bincount(codes_tr, weights=res, minlength=n_codes); return (s_ / (n_ + k))[codes_L], (s_ / (n_ + k))[codes_tr]
        ft, st_, ltt, lbt, pt = fam[tr], side[tr], lt[tr], lb[tr], pc[tr]
        ca_tr = (ft * 2 + st_) * 3 + ltt; ca_L = (lfam[li] * 2 + lside[li]) * 3 + llt[li]
        cb_tr = (ft * 2 + st_) * 3 + lbt; cb_L = (lfam[li] * 2 + lside[li]) * 3 + llb[li]
        cc_tr = cell(ft, st_, ltt, lbt); cc_L = cell(lfam[li], lside[li], llt[li], llb[li])
        cd_tr = (pt * 2 + st_) * 3 + ltt; cd_L = (lpc[li] * 2 + lside[li]) * 3 + llt[li]
        out["cal"][li] = p1_L
        da, da_tr = delta(ca_tr, ca_L, 42, 150.0); out["c2a"][li] = p1_L + da
        db, _ = delta(cb_tr, cb_L, 42, 150.0); out["c2b"][li] = p1_L + db
        dc, _ = delta(cc_tr, cc_L, NC, 150.0); out["c2c150"][li] = p1_L + dc
        dc4, _ = delta(cc_tr, cc_L, NC, 400.0); out["c2c400"][li] = p1_L + dc4
        dd_, _ = delta(cd_tr, cd_L, len(pu) * 6, 150.0); out["c2d"][li] = p1_L + dd_
        # hierarchical: level a (fam,side,lt) k=150, then residual by full cell k=150
        res_save = res; res = res_save - da_tr
        dh, _ = delta(cc_tr, cc_L, NC, 150.0); res = res_save
        out["hier"][li] = p1_L + da + dh
        # Platt-style L2 logistic stack on all graded rows before the month
        w = fit_logit(Xall[tr], won[tr], lam=8.0); out["stk"][li] = 1 / (1 + np.exp(-np.clip(LX[li] @ w, -30, 30)))
    for k in out: out[k] = np.clip(out[k], .02, .98)
    for j, l in enumerate(L):
        for k in out: l["p_" + k] = float(out[k][j])
        l["cal"] = l["p_cal"]; l["pe"] = l["cal"] * l["mm"]; l["fam"] = FIX[FAM.get(l["b"][1], "oth")]; l["sd"] = 1 if l["b"][0] == "Under" else 0
    for l in legs:
        if l["d"] < WF0:
            for k in out: l["p_" + k] = l["hre"]
            l["cal"] = l["hre"]; l["pe"] = l["hre"] * l["mm"]; l["fam"] = FIX[FAM.get(l["b"][1], "oth")]; l["sd"] = 1 if l["b"][0] == "Under" else 0
    tee(f"{MODE}|calibration family attached for {nL} legs, {len(months)} monthly fits, {N} graded rows in {time.time()-t0:.0f}s")


PN = ["cal", "c2a", "c2b", "c2c150", "c2c400", "hier", "c2d", "stk"]
FORMS = ["p", "pe", "b50", "b25"]


def rankpct(x):
    o = np.argsort(np.argsort(x)); return o / max(len(x) - 1, 1)


def mkkey7(pname, form):
    def f(a, perm=None):
        if pname == "sr": return rankpct(a["sr"])
        if pname == "hre": return a["hre"]
        p = a["P"][pname]; ref = a["hre"] if pname == "cal" else a["P"]["cal"]
        if perm is not None: p = ref + (p - ref)[perm]
        if form == "p": return p
        if form == "pe": return p * a["mm"]
        if form == "b50": return .5 * rankpct(p) + .5 * rankpct(a["sr"])
        if form == "b25": return .25 * rankpct(p) + .75 * rankpct(a["sr"])
        raise ValueError(form)
    return f


# ================================================================== cells
CELLS = []; KEYS = {}


def prep_cell(sname, T, rkv, extra=False):
    sets = S.structure(sname, T, rkv, "sr", "none", "hi"); dk = ("r5hre", "real"); pre = []
    for st in sets:
        pl = S.pool(dk, st["T"], st["RK"], st["veto"], st["excl"]); pd = {}
        for d, C in pl.items():
            if not C: continue
            a = dict(C=C, sr=np.array([c["sr"] for c in C]), hre=np.array([c["hre"] for c in C]), mm=np.array([c["mm"] for c in C]), pid=[c["pid"] for c in C],
                     P={k: np.array([c["p_" + k] for c in C]) for k in PN}, fam=np.array([c["fam"] for c in C]), sd=np.array([c["sd"] for c in C]), won=np.array([c["won"] for c in C]), void=np.array([c["void"] for c in C]))
            pd[d] = a
        pre.append(pd)
    return dict(name=f"{sname}|T{T:.3f}|rk{rkv}", sets=sets, pre=pre)


def build_cells():
    for sname in ("2Px2+4Fx1", "4Fx3"):
        for T in (.545, .55, .555):
            for rkv in (0, 1): CELLS.append(prep_cell(sname, T, rkv))
    return [i for i, c in enumerate(CELLS) if c["name"] == "2Px2+4Fx1|T0.550|rk0"][0]


def run_cell(ci, kname, seed=None):
    cell = CELLS[ci]; spec = KEYS[kname]; nd = len(S.GDAYS); P = np.zeros(nd); Sl = np.zeros(nd)
    for di, d in enumerate(S.GDAYS):
        for si, st in enumerate(cell["sets"]):
            a = cell["pre"][si].get(d)
            if a is None: continue
            C = a["C"]; perm = None
            if seed is not None: perm = np.random.default_rng(seed * 1000003 + di * 31 + si).permutation(len(C))
            sc = spec(a, perm); idx = [i for i in sorted(range(len(C)), key=lambda i: (-sc[i], -a["hre"][i], a["pid"][i])) if sc[i] > -1e8]
            slips = S.build_set([C[i] for i in idx], st["size"], st["n"], set(), {}, [])
            for cur in slips:
                size = st["size"]; kind = st["kind"]; al = [not l["void"] for l in cur]
                pr = (R.pay("UD", size, kind, cur) if all(al) else R.pay_void("UD", size, kind, cur, al)) - 1.0
                P[di] += pr; Sl[di] += 1
    return P, Sl


def _task(t):
    ci, k, seed = t
    try: return (ci, k, seed, run_cell(ci, k, seed))
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (ci, k, seed, None)


def run_all(tasks):
    out = {}
    with Pool(PROCS) as pl:
        for i, (ci, k, seed, res) in enumerate(pl.imap_unordered(_task, tasks, chunksize=3)):
            out[(ci, k, seed)] = res
            if (i + 1) % 400 == 0: tee(f"{MODE}|PROG {i+1}/{len(tasks)}")
    return out


def masks(): return np.array([d >= SPLIT for d in S.GDAYS])


def pooled(res, k, seed=None):
    P = np.array([res[(c, k, seed)][0] for c in range(len(CELLS))]); Sl = np.array([res[(c, k, seed)][1] for c in range(len(CELLS))]); return P, Sl


def roi3(P, Sl):
    h2 = masks(); r = lambda m: 100 * P[:, m].sum() / max(Sl[:, m].sum(), 1e-9); return 100 * P.sum() / max(Sl.sum(), 1e-9), r(~h2), r(h2)


def pair_stat(Pa, Pb, B=BOOT, blk=7, seed=11):
    dif = Pb - Pa; dd = dif.mean(0); n = len(dd); rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]; bs = dd[ix].mean(1)
    h2 = masks(); pc = dif.mean(1)
    return dict(m=float(dd.mean()), l90=float(np.percentile(bs, 5)), h90=float(np.percentile(bs, 95)), l95=float(np.percentile(bs, 2.5)), h95=float(np.percentile(bs, 97.5)), p=float((bs <= 0).mean()), h1=float(dd[~h2].mean()), h2=float(dd[h2].mean()), cpos=int((pc > 0).sum()), nc=len(pc))


def pline(tag, name, q): tee(f"{MODE}|{tag}|{name}| du/day {q['m']:+.3f} CI90 [{q['l90']:+.3f},{q['h90']:+.3f}] CI95 [{q['l95']:+.3f},{q['h95']:+.3f}] P(<=0) {q['p']:.3f} | H1 {q['h1']:+.3f} H2 {q['h2']:+.3f} | cells>0 {q['cpos']}/{q['nc']}")


def cmet(res, ci, k, seed=None): P, Sl = res[(ci, k, seed)][:2]; return R4.met(P, Sl, S.GDAYS)


# ================================================================== MODE K1
def mode_k1():
    prim = build_cells(); KEYS["sr"] = mkkey7("sr", "p"); KEYS["hre"] = mkkey7("hre", "p")
    for pn in PN:
        for fm_ in FORMS: KEYS[f"{pn}:{fm_}"] = mkkey7(pn, fm_)
    kl = list(KEYS); tee(f"{MODE}|{len(CELLS)} cells x {len(kl)} keys; frame: postseason {'IN' if POS else 'OUT'}, placeable-only {PLACE}")
    res = run_all([(ci, k, None) for ci in range(len(CELLS)) for k in kl]); PB = {k: pooled(res, k)[0] for k in kl}; SB = {k: pooled(res, k)[1] for k in kl}
    for k in kl:
        r = roi3(PB[k], SB[k]); tee(f"{MODE}|KEY {k}| pooled ROI {r[0]:+.1f} (H1 {r[1]:+.1f} H2 {r[2]:+.1f}) slips/day/cell {SB[k].sum(0).mean()/len(CELLS):.2f} | rec cell: {R4.fm(cmet(res, prim, k))}")
    for k in kl:
        if k in ("sr", "hre"): continue
        pline("PAIR", f"{k} minus sr", pair_stat(PB["sr"], PB[k]))
    for k in kl:
        if k in ("sr", "hre", "cal:p"): continue
        pline("PAIRcal", f"{k} minus cal:p", pair_stat(PB["cal:p"], PB[k]))
    pk = [k for k in kl if k not in ("sr", "hre")]
    pres = run_all([(ci, k, s) for ci in range(len(CELLS)) for k in pk for s in range(1, NPLC + 1)])
    for k in pk:
        act = pair_stat(PB["sr"], PB[k])["m"]; ps = np.array([float((np.array([pres[(ci, k, s)][0] for ci in range(len(CELLS))]) - PB["sr"]).mean()) for s in range(1, NPLC + 1)])
        pr = np.array([roi3(np.array([pres[(ci, k, s)][0] for ci in range(len(CELLS))]), np.array([pres[(ci, k, s)][1] for ci in range(len(CELLS))]))[0] for s in range(1, NPLC + 1)])
        tee(f"{MODE}|PLACEBO {k} minus sr| actual {act:+.3f} | placebo mean {ps.mean():+.3f} sd {ps.std():.3f} max {ps.max():+.3f} | actual beats {int((ps < act).sum())}/{NPLC} | placebo pooled ROI mean {pr.mean():+.1f}")
    tee(f"{MODE}|SUMMARY frame {'POS-IN' if POS else 'POS-OUT'} placeable={PLACE}: " + "; ".join(f"{k} {roi3(PB[k], SB[k])[0]:+.1f}/{roi3(PB[k], SB[k])[1]:+.1f}/{roi3(PB[k], SB[k])[2]:+.1f}" for k in kl))
    kelly_block(res, prim, ["sr", "cal:p", "hier:p", "stk:p", "hier:b50", "stk:b50"], PB, SB)


# ================================================================== Kelly with drawdown cap (task 4c)
def kelly_path(r, bet, kf, ddcap, fmax=.25, warm=30, prior_n=30, ctrl=True):
    """r = per-day return per unit staked (profit/slips); returns (terminal wealth, max DD, mean stake fraction). Edge/variance estimated as-of from earlier bet days only.
    F_t = clip(kf * mu_hat/var_hat, 0, fmax) ; drawdown control: F_t *= max(0, 1 - dd_t/ddcap)."""
    B = 1.0; peak = 1.0; mdd = 0.0; hist = []; Fs = []
    for i in range(len(r)):
        if not bet[i]: continue
        if len(hist) >= warm:
            h = np.array(hist); mu = h.sum() / (len(h) + prior_n); var = h.var() + 1e-6; F = float(np.clip(kf * mu / var, 0, fmax))
        else: F = 0.01
        dd = 1 - B / peak
        if ctrl: F *= max(0.0, 1 - dd / ddcap)
        B *= 1 + F * r[i]; B = max(B, 1e-6); peak = max(peak, B); mdd = max(mdd, 1 - B / peak); Fs.append(F); hist.append(r[i])
    return B, mdd, float(np.mean(Fs)) if Fs else 0.0


def kelly_block(res, prim, keys, PB, SB):
    for k in keys:
        if (prim, k, None) not in res: continue
        P, Sl = res[(prim, k, None)]; bet = Sl > 0; r = np.where(bet, P / np.maximum(Sl, 1), 0.0)
        out = []
        for lab, kf, cap, ctrl in (("flat2%", 0, 0, False), ("flat5%", 0, 0, False), ("K.25 dd20", .25, .20, True), ("K.5 dd20", .5, .20, True), ("K.5 nocap", .5, .20, False), ("K1 dd30", 1.0, .30, True)):
            if lab.startswith("flat"):
                f = .02 if lab == "flat2%" else .05; B = 1.0; pk = 1.0; md = 0.0
                for i in range(len(r)):
                    if bet[i]: B *= 1 + f * r[i]; pk = max(pk, B); md = max(md, 1 - B / pk)
                out.append(f"{lab}: x{B:.2f} DD {100*md:.0f}%")
            else:
                B, md, mf = kelly_path(r, bet, kf, cap, ctrl=ctrl); out.append(f"{lab}: x{B:.2f} DD {100*md:.0f}% avgF {100*mf:.1f}%")
        tee(f"{MODE}|KELLY rec cell key {k}| " + " | ".join(out))


# ================================================================== MODE F: frontier
UDK = ("r5hre", "real"); PPK = ("pp", "real"); SLK = ("sl", "real")
STRUCTS = {"UD2": [("UD", 2, "P", 1.0)], "UD4": [("UD", 4, "F", 1.0)], "UD24": [("UD", 2, "P", 1.0), ("UD", 4, "F", .34)], "PP5": [("PP", 5, "F", 1.0)], "SL5": [("SL", 5, "F", 1.0)]}
SRCDK = {"UD": UDK, "PP": PPK, "SL": SLK}
CAPS = {"c0": (1, 1, 1), "c1": (2, 1, 2), "c2": (3, 1, 2), "c3": (4, 2, 2), "c4": (6, 2, 1), "c5": (10, 3, 2)}   # (player/leg cap per day, share between slips, legs per game)
NS = [1, 2, 3, 4, 6, 8, 10, 12, 15, 20, 30]; NMAX = 30
GAME = {}


def load_game(conn):
    for p_, d_, mt in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, matchup from nba_stats.player_game_log where game_date>=date '2025-06-01' and matchup is not null order by 1,2"):
        tk = mt.replace(" vs. ", " @ ").split(" @ "); GAME[(p_, d_)] = tuple(sorted((tk[0].strip(), tk[-1].strip())))


def attach_game(legs):
    for l in legs: l["game"] = GAME.get((l["pid"], l["d"]), ("T", l["team"]))


def day_slips(Cs, size, nmax, pcap, share, gcap):
    slips = []; sets = []; pc = {}; sh = min(share, size - 1)
    for _ in range(nmax):
        cur = []; ts = set(); ps = set(); gc = {}
        for c in Cs:
            if len(cur) == size: break
            pid = c["pid"]
            if c["team"] in ts or pid in ps or pc.get(pid, 0) >= pcap or gc.get(c["game"], 0) >= gcap: continue
            if any(len(ps & u) + (1 if pid in u else 0) > sh for u in sets): continue
            cur.append(c); ts.add(c["team"]); ps.add(pid); gc[c["game"]] = gc.get(c["game"], 0) + 1
        if len(cur) < size: break
        slips.append(cur); sets.append(ps)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def exp_iid(price, size, kind, cur):
    tot = 0.0
    for mask in range(1 << size):
        al = [(mask >> i) & 1 for i in range(size)]; k = sum(al); pr = (1 - VOIDP) ** k * VOIDP ** (size - k)
        tot += pr * (R.pay(price, size, kind, cur) if k == size else R.pay_void(price, size, kind, cur, al))
    return tot - 1.0


def slip_profit(src, size, kind, cur):
    price = "UD" if src == "UD" else "PP"
    if src == "PP": return exp_iid(price, size, kind, cur)
    al = [not l["void"] for l in cur]; return (R.pay(price, size, kind, cur) if all(al) else R.pay_void(price, size, kind, cur, al)) - 1.0


FILT = E("FILT", "none")


def keep_leg(c):
    side, prop = c["b"][0], c["b"][1]; f = FAM.get(prop, "oth")
    if "noover" in FILT and side == "Over": return False
    if "nopts" in FILT and f == "pts": return False
    if "nocombo" in FILT and f == "combo": return False
    return True


def eval_struct(sname, T, RK, key, cap, seed=None, nl=None):
    """returns {n: (P[nd], S[nd])} (prefix property of the greedy builder: n slips = first n of the NMAX build)."""
    pcap, share, gcap = CAPS[cap]; nd = len(S.GDAYS); ix = {d: i for i, d in enumerate(S.GDAYS)}; nl = nl or NS
    out = {n: (np.zeros(nd), np.zeros(nd)) for n in nl}
    parts = STRUCTS[sname]
    pools = [S.pool(SRCDK[src], T, RK, "none", "hi" if src == "UD" else "none") for src, _, _, _ in parts]
    for d in S.GDAYS:
        di = ix[d]
        for (src, size, kind, frac), pl in zip(parts, pools):
            C = pl.get(d)
            if not C: continue
            if FILT != "none": C = [c for c in C if keep_leg(c)]
            if not C: continue
            if seed is None: Cs = sorted(C, key=lambda c: (-c[key], -c["hre"], c["pid"]))
            else:
                rg = np.random.default_rng(seed * 100003 + di); Cs = [C[i] for i in rg.permutation(len(C))]
            sl = day_slips(Cs, size, NMAX, pcap, share, gcap); pr = [slip_profit(src, size, kind, cur) for cur in sl]; cs = np.concatenate([[0.0], np.cumsum(pr)])
            for n in nl:
                nn = min(len(sl), int(math.ceil(n * frac)))
                out[n][0][di] += cs[nn]; out[n][1][di] += nn
    return out


def _ftask(t):
    try: return (t, eval_struct(*t))
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (t, None)


def frun(tasks):
    out = {}
    with Pool(PROCS) as pl:
        for i, (t, r) in enumerate(pl.imap_unordered(_ftask, tasks, chunksize=1)):
            if r is not None: out[t] = r
            if (i + 1) % 20 == 0: tee(f"{MODE}|PROG {i+1}/{len(tasks)}")
    return out


def load_extra(conn):
    raw_pp = []
    for d, s, p, lt, w, m, h, hd, pid, rf, sr in conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi from nba_research.legs_graded
        where app='prizepicks' and line_type='regular' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null""", (S.DEND,)):
        if not POS and S.PO0 <= d <= S.PO1: continue
        raw_pp.append((d, s, p, lt, float(w), 1.7857, float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False))
    return raw_pp


def mode_f(conn, raw):
    raw_pp = load_extra(conn); raw_sl = [r[:5] + (1.7857,) + r[6:] for r in raw if r[3] == "regular"]
    S.DS[PPK] = S.finalize(S.make_legs(raw_pp, "r5hre", False)); S.DS[SLK] = S.finalize(S.make_legs(raw_sl, "r5hre", True))
    for k in (UDK, PPK, SLK): attach_game(S.DS[k]["legs"])
    S.GDAYS = sorted(set(d for A in S.DS.values() for d in A["byday"] if WF0 <= d <= S.DEND))
    tee(f"{MODE}|PP raw {len(raw_pp)} rows, SL raw {len(raw_sl)} rows; days {len(S.GDAYS)}; PP legs {len(S.DS[PPK]['legs'])} SL legs {len(S.DS[SLK]['legs'])}")
    Ts = [float(x) for x in E("TS", ".52,.535,.545,.55").split(",")]; RKs = [int(x) for x in E("RKS", "3,5,7").split(",")]; keys = E("KEYS", "sr").split(","); structs = E("STRUCTS", "UD2,UD4,UD24,PP5,SL5").split(","); caps = E("CAPSET", "c0,c1,c2,c3,c4,c5").split(",")
    for sname in structs:
        for T in Ts:
            for RK in RKs:
                for src, _, _, _ in STRUCTS[sname]: S.pool(SRCDK[src], T, RK, "none", "hi" if src == "UD" else "none")
    tasks = [(sn, T, RK, key, cap, None, None) for sn in structs for T in Ts for RK in RKs for key in keys for cap in caps]
    tasks = [t[:5] for t in tasks]; tee(f"{MODE}|frontier tasks {len(tasks)} (structs {structs} T {Ts} RK {RKs} keys {keys} caps {caps})"); res = frun(tasks)
    # control: structure-r6 recommended cell (2Px2+4Fx1 T.55 RK(5,3), sr, c1) from the same evaluator
    ctrl = control_series(); cP, cS = ctrl; days = S.GDAYS; m2 = np.array([d >= SPLIT for d in days])
    tee(f"{MODE}|CONTROL rec cell sr: {R4.fm(R4.met(cP, cS, days))}")
    rows = []
    for t, r in res.items():
        for n in NS:
            P, Sl = r[n]; v = R4.met(P, Sl, days)
            if v is None: continue
            rows.append((t, n, v, P, Sl))
    for t, n, v, P, Sl in rows:
        tee(f"{MODE}|FR {t[0]} T{t[1]:.3f} RK{t[2]} {t[3]} {t[4]} n{n}: {R4.fm(v)}")
    # grid means per (struct, key, n) and qualified maxima
    gmap = collections.defaultdict(list)
    for t, n, v, P, Sl in rows: gmap[(t[0], t[3], n)].append((t, v))
    for (sn, key, n), L in sorted(gmap.items()):
        ok = [x for x in L if x[1]["roi"] > 0 and x[1]["h1"] == x[1]["h1"] and x[1]["h1"] > 0 and x[1]["h2"] == x[1]["h2"] and x[1]["h2"] > 0]
        best = max(ok, key=lambda x: x[1]["roi"]) if ok else None
        tee(f"{MODE}|GRID {sn} {key} n{n}: configs {len(L)} mean ROI {np.mean([x[1]['roi'] for x in L]):+.1f} mean H1 {np.nanmean([x[1]['h1'] for x in L]):+.1f} H2 {np.nanmean([x[1]['h2'] for x in L]):+.1f} spd {np.mean([x[1]['spd'] for x in L]):.1f} both>0 {len(ok)}/{len(L)}"
            + (f" | best both>0: T{best[0][1]:.3f} RK{best[0][2]} {best[0][4]} ROI {best[1]['roi']:+.1f} H1 {best[1]['h1']:+.1f} H2 {best[1]['h2']:+.1f} spd {best[1]['spd']:.1f}" if best else " | none both>0"))
    # largest achieved slips/day with ROI>0 in both seasons, per structure
    for sn in structs:
        for key in keys:
            ok = [(v["spd"], t, n, v) for t, n, v, P, Sl in rows if t[0] == sn and t[3] == key and v["roi"] > 0 and v["h1"] == v["h1"] and v["h1"] > 0 and v["h2"] == v["h2"] and v["h2"] > 0]
            if ok:
                ok.sort(key=lambda x: -x[0]); sp, t, n, v = ok[0]; tee(f"{MODE}|MAXSPD {sn} {key}: largest slips/day with ROI>0 in both seasons = {sp:.1f} (T{t[1]:.3f} RK{t[2]} {t[4]} n{n}): {R4.fm(v)}")
            else: tee(f"{MODE}|MAXSPD {sn} {key}: no config positive in both seasons")
    # nested walk-forward choice of (T, RK, cap) per (struct, key, n): choose on days before each month, evaluate next month (first 45 days = warm-up)
    for sn in structs:
        for key in keys:
            cfgs = [t for t in res if t[0] == sn and t[3] == key]
            if not cfgs: continue
            for n in (3, 6, 10, 15, 30):
                Pm = np.array([res[t][n][0] for t in cfgs]); Sm = np.array([res[t][n][1] for t in cfgs]); ci = list(range(len(cfgs)))
                for crit, k in (("roi", 1), ("roi", 5), ("tstat", 5)):
                    prof, sl, ev, picks, rho = R4.nested(Pm, Sm, days, ci, crit, k)
                    if ev.sum() < 20: continue
                    e = np.where(ev)[0]; v = R4.met(prof[e], sl[e], [days[i] for i in e]); m = sl[e] > 0
                    lo, hi, dd = S.boot_ci(prof[e][m], sl[e][m]) if m.sum() > 10 else (float("nan"),) * 3
                    s_ = Sm[:, ev].sum(1); p_ = Pm[:, ev].sum(1); ok = s_ >= 30; mr = float((100 * p_[ok] / s_[ok]).mean()) if ok.any() else float("nan")
                    tee(f"{MODE}|NEST {sn} {key} filt {FILT} n{n} crit {crit} k{k}: {R4.fm(v)} | boot90 ROI [{lo:+.1f},{hi:+.1f}] | mean cfg ROI same window {mr:+.1f} | rank-corr {rho:+.2f} | eval days {int(ev.sum())}")
    # candidates: per (struct,key,n in {3,6,10,15,30}) top-3 by ROI among both>0 -> bootstrap CI, paired vs control, 20 random-fill placebos
    cand = []
    for (sn, key, n), L in gmap.items():
        if n not in (3, 6, 10, 15, 30): continue
        ok = sorted([x for x in L if x[1]["roi"] > 0 and x[1]["h1"] > 0 and x[1]["h2"] > 0], key=lambda x: -x[1]["roi"])[:2]
        for t, v in ok: cand.append((t, n))
    tee(f"{MODE}|placebo candidates {len(cand)}")
    ptasks = sorted(set((t[0], t[1], t[2], t[3], t[4], s, tuple(NS)) for t, n in cand for s in range(1, NPLC + 1)))
    pres = frun_placebo(ptasks)
    for t, n in sorted(cand):
        P, Sl = res[t][n]; v = R4.met(P, Sl, days); m = Sl > 0; lo, hi, dd = S.boot_ci(P[m], Sl[m]); q = S.paired(cP, cS, P, Sl, np.ones(len(days), bool))
        pr = np.array([100 * pres[(t[0], t[1], t[2], t[3], t[4], s, tuple(NS))][n][0].sum() / max(pres[(t[0], t[1], t[2], t[3], t[4], s, tuple(NS))][n][1].sum(), 1e-9) for s in range(1, NPLC + 1) if (t[0], t[1], t[2], t[3], t[4], s, tuple(NS)) in pres])
        tee(f"{MODE}|CAND {t[0]} T{t[1]:.3f} RK{t[2]} {t[3]} {t[4]} n{n}: {R4.fm(v)} | boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95 {dd:.1f}u | vs control dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P(>0) {q['p']:.2f} dprofit/day {q['d_pd']:+.3f} [{q['pd_lo']:+.3f},{q['pd_hi']:+.3f}] | random-fill placebo ROI mean {pr.mean():+.1f} max {pr.max():+.1f} actual beats {int((pr < v['roi']).sum())}/{len(pr)}")


def control_series():
    nd = len(S.GDAYS); P = np.zeros(nd); Sl = np.zeros(nd); pl2 = S.pool(UDK, .55, 5, "none", "hi"); pl4 = S.pool(UDK, .55, 3, "none", "hi")
    for di, d in enumerate(S.GDAYS):
        for pl, size, kind, n in ((pl2, 2, "P", 2), (pl4, 4, "F", 1)):
            C = pl.get(d)
            if not C: continue
            Cs = sorted(C, key=lambda c: (-c["sr"], -c["hre"], c["pid"]))
            for cur in S.build_set(Cs, size, n, set(), {}, []): P[di] += slip_profit("UD", size, kind, cur); Sl[di] += 1
    return P, Sl


def _ptask(t):
    sn, T, RK, key, cap, seed, nl = t
    try: return (t, eval_struct(sn, T, RK, key, cap, seed, list(nl)))
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (t, None)


def frun_placebo(tasks):
    out = {}
    with Pool(PROCS) as pl:
        for i, (t, r) in enumerate(pl.imap_unordered(_ptask, tasks, chunksize=2)):
            if r is not None: out[t] = r
            if (i + 1) % 100 == 0: tee(f"{MODE}|PROG placebo {i+1}/{len(tasks)}")
    return out


# ================================================================== MODE FAM: family / side construction
def add_fs(cell_list):
    """as-of (fam, side) value stats from each cell's own qualified-pool legs on days before each month (all slots of the cell)."""
    for c in cell_list:
        seen = {}
        for pd in c["pre"]:
            for d, a in pd.items(): seen.setdefault(d, []).append(a)
        days = sorted(seen); snaps = {}; acc = np.zeros((14, 2)); i = 0
        mstarts = sorted(set(dt.date(d.year, d.month, 1) for d in days if d >= WF0))
        for ms in mstarts:
            while i < len(days) and days[i] < ms:
                for a in seen[days[i]]:
                    ok = ~a["void"]; code = a["fam"] * 2 + a["sd"]
                    np.add.at(acc[:, 0], code[ok], 1); np.add.at(acc[:, 1], code[ok], (a["won"] * a["mm"])[ok])
                i += 1
            snaps[ms] = acc.copy()
        for pd in c["pre"]:
            for d, a in pd.items():
                ac = snaps.get(dt.date(d.year, d.month, 1))
                if ac is None: a["fsn"] = np.zeros(len(a["pid"])); a["fsv"] = np.full(len(a["pid"]), .5); continue
                prior = ac[:, 1].sum() / max(ac[:, 0].sum(), 1); code = a["fam"] * 2 + a["sd"]
                a["fsn"] = ac[code, 0]; a["fsv"] = (ac[code, 1] + 60 * prior) / (ac[code, 0] + 60); a["prior"] = prior


def mkfs(base, mode, par):
    b = mkkey7(*base)
    def f(a, perm=None):
        sc = np.array(b(a, perm), float); v = a["fsv"]; n = a["fsn"]
        if perm is not None: v = v[perm]; n = n[perm]
        if mode == "excl": return np.where((n >= 80) & (v < par), -1e9, sc)
        if mode == "wt": return sc + par * (v - a.get("prior", .52))
        raise ValueError(mode)
    return f


def mkonly(base, kind, val):
    b = mkkey7(*base)
    def f(a, perm=None):
        sc = np.array(b(a, perm), float); m = (a["fam"] == val) if kind == "fam" else (a["sd"] == val); return np.where(m, sc, -1e9)
    return f


def mkdrop(base, kind, val):
    b = mkkey7(*base)
    def f(a, perm=None):
        sc = np.array(b(a, perm), float); m = (a["fam"] == val) if kind == "fam" else (a["sd"] == val); return np.where(m, -1e9, sc)
    return f


def mkdropm(base, items):
    b = mkkey7(*base)
    def f(a, perm=None):
        sc = np.array(b(a, perm), float); m = np.zeros(len(sc), bool)
        for kind, val in items: m |= ((a["fam"] == val) if kind == "fam" else (a["sd"] == val))
        return np.where(m, -1e9, sc)
    return f


def mode_fam():
    prim = build_cells(); add_fs(CELLS)
    bases = {"sr": ("sr", "p"), "cal": ("cal", "p"), "hier": ("hier", "b50"), "hierp": ("hier", "p")}
    for bn, b in bases.items():
        KEYS[bn] = mkkey7(*b)
        for thr in (.48, .50, .52): KEYS[f"{bn}|excl{thr}"] = mkfs(b, "excl", thr)
        for lam in (5.0, 15.0): KEYS[f"{bn}|wt{int(lam)}"] = mkfs(b, "wt", lam)
        for fi, f in enumerate(FAMS[:6]): KEYS[f"{bn}|only_{f}"] = mkonly(b, "fam", fi); KEYS[f"{bn}|drop_{f}"] = mkdrop(b, "fam", fi)
        for sd, nm in ((0, "Over"), (1, "Under")): KEYS[f"{bn}|only_{nm}"] = mkonly(b, "side", sd); KEYS[f"{bn}|drop_{nm}"] = mkdrop(b, "side", sd)
    for bn in ("sr", "hierp"):
        b = bases[bn]; KEYS[f"{bn}|drop_Over_pts"] = mkdropm(b, [("side", 0), ("fam", 0)]); KEYS[f"{bn}|drop_Over_combo"] = mkdropm(b, [("side", 0), ("fam", 4)]); KEYS[f"{bn}|drop_Over_pts_combo"] = mkdropm(b, [("side", 0), ("fam", 0), ("fam", 4)])
    kl = list(KEYS); res = run_all([(ci, k, None) for ci in range(len(CELLS)) for k in kl]); PB = {k: pooled(res, k)[0] for k in kl}; SB = {k: pooled(res, k)[1] for k in kl}
    # leg-level family x side table in qualified pools (all cells pooled, dedup by (d,pid,prop,side))
    seen = set(); tab = collections.defaultdict(lambda: [0, 0.0, 0.0, 0, 0.0, 0])
    for c in CELLS:
        for pd in c["pre"]:
            for d, a in pd.items():
                for j, l in enumerate(a["C"]):
                    kk = (l["d"], l["pid"], l["b"])
                    if kk in seen or l["void"]: continue
                    seen.add(kk); h = 0 if l["d"] < SPLIT else 1; z = tab[(FAMS[l["fam"]], "Under" if l["sd"] else "Over")]
                    if h == 0: z[0] += 1; z[1] += l["won"] * l["mm"]; z[2] += l["won"]
                    else: z[3] += 1; z[4] += l["won"] * l["mm"]; z[5] += l["won"]
    for k, z in sorted(tab.items()):
        tee(f"{MODE}|LEGTAB {k[0]}/{k[1]}: H1 n={z[0]} v={z[1]/max(z[0],1):.3f} hit={z[2]/max(z[0],1):.3f} | H2 n={z[3]} v={z[4]/max(z[3],1):.3f} hit={z[5]/max(z[3],1):.3f}")
    for k in kl:
        r = roi3(PB[k], SB[k]); tee(f"{MODE}|KEY {k}| pooled ROI {r[0]:+.1f} (H1 {r[1]:+.1f} H2 {r[2]:+.1f}) slips/day/cell {SB[k].sum(0).mean()/len(CELLS):.2f} | rec cell: {R4.fm(cmet(res, prim, k))}")
    for bn in bases:
        for k in kl:
            if k.startswith(bn + "|"): pline("PAIR", f"{k} minus {bn}", pair_stat(PB[bn], PB[k]))
    for k in kl:
        if k.startswith("hierp|"): pline("PAIRsr", f"{k} minus sr", pair_stat(PB["sr"], PB[k]))

    pk = [k for k in kl if ("|excl" in k or "|wt" in k)]
    pres = run_all([(ci, k, s) for ci in range(len(CELLS)) for k in pk for s in range(1, NPLC + 1)])
    for k in pk:
        bn = k.split("|")[0]; act = pair_stat(PB[bn], PB[k])["m"]; ps = np.array([float((np.array([pres[(ci, k, s)][0] for ci in range(len(CELLS))]) - PB[bn]).mean()) for s in range(1, NPLC + 1)])
        tee(f"{MODE}|PLACEBO {k} minus {bn}| actual {act:+.3f} | placebo mean {ps.mean():+.3f} sd {ps.std():.3f} max {ps.max():+.3f} | actual beats {int((ps < act).sum())}/{NPLC}")


# ================================================================== main
def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per
    raw, lines, nv, nfl = R6.load_all(conn); S.RAW = raw
    tee(f"{MODE}|loaded {len(raw)} UD legs ({nv} void), placeable filter dropped {nfl}, postseason {'IN' if POS else 'OUT'}, placeable-only {PLACE}, DEND {S.DEND} in {time.time()-t0:.0f}s")
    S.build_datasets(["r5hre"], ["real"]); legs = S.DS[UDK]["legs"]; tee(f"{MODE}|dataset legs {len(legs)} days {len(S.GDAYS)} {S.GDAYS[0]}..{S.GDAYS[-1]}")
    R6.PROCS = PROCS; load_game(conn); attach_game(legs); attach_cal7(raw, lines, legs)
    if MODE == "F": mode_f(conn, raw)
    elif MODE == "K1": mode_k1()
    elif MODE == "FAM": mode_fam()
    else: raise ValueError(MODE)
    tee(f"{MODE}|DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
