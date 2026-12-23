#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 16 (front: slip strategy and structure), 2026-12-23.
Imports research_structure_r15 (-> r14 -> r13b -> ... r6): same evaluator, legs_graded UNION legs_graded_live through 12-21, monthly as-of qualification (n>=60), void-aware exact pricing, joint exposure caps, deflation (8 pts), 7-day block paired CIs.
Stages (env STG16):
  VAR   task 1 : day-level variance model with block structure / slate-size regime, cross-season + leave-one-month-out calibration, volatility-targeted safe daily budget
  GATE  task 2 : P5 mechanism (admission order x tr10 gate x source group, placebo, cluster regression) + rebuild of the book with the tr10>=.6 gated sources as the CORE (nested walk-forward)
  PLC   task 2 : shuffled-tr10 placebo of the gated book (env SEEDS=1,2,3 ...)
  FRONT task 3 : max slips/day frontier 6..30 for the P5 family on UD with stake tiers (source tiers + position tiers), marginal ROI by admission position
Env: STG16 RUN16 PROCS LIMIT SEEDS. Writes only nba_research.x_structure_r16_lines / x_structure_r16_cells / x_structure_r16_series.
tr10 gate = research_roi_r12 definition (mean of the last 10 earlier appearance-days of the same player/prop/side, >= 6 prior days, thr .6) BUT computed as-of for every candidate (also legs whose player later does not play): the r12 replica gave void legs NaN (=failed the gate), a mild look-ahead; both variants are built ('a' as-of, 'v' r12-style) and compared."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r15 as R15
R14 = R15.R14; B13 = R14.B13; R13 = R14.R13; R12, R11, R10 = R14.R12, R14.R11, R14.R10
R9, R8, R7, R6 = R14.R9, R14.R8, R14.R7, R14.R6
S_, mk8, pnl = R8.S_, R8.mk8, R8.pnl
M = R10.M
STG = os.environ.get("STG16", "VAR"); RUN = os.environ.get("RUN16", "r16"); LIMIT = int(os.environ.get("LIMIT", "0"))
fx = R13.fx; cap_select = R13.cap_select; arr_w = R13.arr_w
neff_cap, PW, PORDER, fl, drought_is, daily_stats, build_port0 = R14.neff_cap, R14.PW, R14.PORDER, R14.fl, R14.drought_is, R14.daily_stats, R14.build_port
nested, risk_cap, pair_corr_table, evm, maxdd = R15.nested, R15.risk_cap, R15.pair_corr_table, R15.evm, R15.maxdd
WSCH, KAPS = R15.WSCH, R15.KAPS
NAN = float("nan")
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r16_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r16_lines(run,stage,line) values (%s,%s,%s)", (RUN, STG, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r16_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r16_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN, stage, name, "M", r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s, n=None):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r16_series(run text, name text, d date, profit double precision, staked double precision, n double precision)")
        c.execute("delete from nba_research.x_structure_r16_series where run=%s and name=%s", (RUN, name))
        nn = n if n is not None else s
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r16_series values (%s,%s,%s,%s,%s,%s)", [(RUN, name, d, float(a), float(b), float(z)) for d, a, b, z in zip(R6.GDAYS, p, s, nn) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R15, R14, B13, R13, R12, R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (R15, R14, R13, R12, R11, R10, R9, R8, R7): m_.save_series = save_series
R13.save_cell = save_cell; R14.save_cell = save_cell; R15.save_cell = save_cell
R11.save_cell = lambda *a, **k: None

# ------------------------------------------------------------------ tr10 gate machinery (research only; fork-inherited by the par8 workers)
TR = {}; TRV = {}; CURG = [None]
_BASE_POOL = R15._P0; _BASE_E8 = R15._E8


def build_tr(rawu, w=10, minp=6):
    """as-of tr10 for EVERY (pid,prop,side,day) that appears in raw (graded or void board leg): mean of the day-means of 'won' over the last w earlier days on which that player/prop/side was graded (non-void); NaN if < minp.
    returns (TR as-of for all candidates, TRV r12-style: only days with a graded row get a value, void-only days are absent -> NaN)"""
    h = collections.defaultdict(dict); alld = collections.defaultdict(set)
    for r in rawu:
        k = (r[8], r[2], r[1]); alld[k].add(r[0])
        if r[11] or r[4] is None: continue
        a = h[k].setdefault(r[0], [0.0, 0]); a[0] += float(r[4]); a[1] += 1
    tr = {}; trv = {}
    for k, days in alld.items():
        gd = sorted(h[k]) if k in h else []; vals = [h[k][d][0] / h[k][d][1] for d in gd]; j = 0
        for d in sorted(days):
            while j < len(gd) and gd[j] < d: j += 1          # j = number of graded days strictly before d
            pr = vals[max(0, j - w):j]; v = (sum(pr) / len(pr)) if len(pr) >= minp else NAN
            tr[(k[0], k[1], k[2], d)] = v
            if d in h.get(k, {}): trv[(k[0], k[1], k[2], d)] = v
    return tr, trv


def pool_g(dk, T, RK, veto, excl):
    base = _BASE_POOL(dk, T, RK, veto, excl); g = CURG[0]
    if g is None: return base
    thr, mode = g; tab = TR if mode == "a" else TRV; out = {}
    for d, L in base.items():
        keep = [c for c in L if tab.get((c["pid"], c["prop"], c["side"], d), NAN) >= thr]
        if keep: out[d] = keep
    return out


def eval8_g(cfg):
    CURG[0] = cfg.get("gate")
    try: return _BASE_E8(cfg)
    finally: CURG[0] = None


R6.pool = pool_g; R8.eval8 = eval8_g


def ud_ctx16():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); return "ud_rank", rawu


def collect3(byn, C, order, prfn=None):
    out = R14.collect2(byn, C, order, prfn); it = iter(out)
    for k in C:
        r = byn.get(k)
        if r is None: continue
        for rr in r["recs"]:
            x = next(it); x["size"] = rr[2]; x["kind"] = rr[3]
    return out


def build_port16(ds):
    fixed, depth = R14.port_sources(ds); names = list(fixed)
    if LIMIT: names = names[:LIMIT]
    res = R8.par8([mk8(k, fixed[k][0], fixed[k][1], fixed[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    res2 = R13.par13(depth if not LIMIT else depth[:1]); byn.update({c["name"]: r for c, r in res2})
    C = {k: (None, None, None, "UD") for k in PORDER if k in byn}; order = [k for k in PORDER if k in byn]
    return byn, collect3(byn, C, order), order, fixed


def block_ci(p, s, mask, B=1000, blk=7, seed=16):
    ix = np.where(mask & (s > 0))[0]; n = len(ix)
    if n < 10: return NAN, NAN
    rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); v = []
    for _ in range(B):
        st = rng.integers(0, n, nb); q = ix[np.concatenate([(np.arange(blk) + z) % n for z in st])[:n]]
        v.append(100 * p[q].sum() / max(s[q].sum(), 1e-9))
    return float(np.percentile(v, 5)), float(np.percentile(v, 95))


def eval_line(label, p, s, n, p0=None, s0=None, stage="R16", save=True, extra=None):
    r = R13.full(p, s, label, stage, n=n, save=False)
    if r is None: tee(f"R16|{stage} {label}: too few slips"); return None
    pl = (" | " + R13.pair("vs T55 primary", p0, s0, p, s)) if p0 is not None else ""
    tee(f"R16|{stage} " + fl(r, label, p, s) + pl + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} | " + daily_stats(p, s, n))
    if save: save_cell(stage, label, r, json.dumps(extra or dict(dis=drought_is(p, s))))
    return r


# ====================================================================================== VAR (task 1)
def slate_sizes():
    """distinct games per day from the game map (R7.GAME: (pid, day) -> game)"""
    g = collections.defaultdict(set)
    for (pid, d), gm in R7.GAME.items(): g[d].add(gm)
    return {d: len(v) for d, v in g.items()}


def build_days(kept, wf, tkey):
    byd = collections.defaultdict(list)
    for x in kept: byd[x["di"]].append(x)
    D = {}
    for di, L in byd.items():
        n = len(L); w = np.array([wf(x) for x in L], float); pr = np.array([x["pr"] for x in L], float); t = np.array([tkey(x) for x in L], int)
        gs = [set(x["game"]) for x in L]; ps = [set(l[0] for l in x["legs"]) for x in L]; I = []; J = []; Cg = []; Cp = []
        for i in range(n):
            for j in range(i + 1, n):
                sg = len(gs[i] & gs[j]); sp = len(ps[i] & ps[j]); cg = min(sg, 2); I.append(i); J.append(j); Cg.append(cg); Cp.append((4 if sg >= 2 else 3) if sp >= 1 else cg)
        D[di] = dict(w=w, pr=pr, t=t, I=np.array(I, int), J=np.array(J, int), Cg=np.array(Cg, int), Cp=np.array(Cp, int), n=n)
    return D


def fit_rho(D, days, typed, cls):
    """mu/sd per type (or global), rho per pair class from z-products"""
    allpr = np.concatenate([D[di]["pr"] for di in days]); allt = np.concatenate([D[di]["t"] if typed else np.zeros(D[di]["n"], int) for di in days])
    mu = {}; sd = {}
    for t in np.unique(allt):
        v = allpr[allt == t]; mu[int(t)] = float(v.mean()); sd[int(t)] = float(max(v.std(), 1e-6))
    gm, gs = float(allpr.mean()), float(max(allpr.std(), 1e-6)); K = 5 if cls == "Cp" else 3; sums = np.zeros(K); cnt = np.zeros(K)
    for di in days:
        d = D[di]; t = d["t"] if typed else np.zeros(d["n"], int)
        z = (d["pr"] - np.array([mu.get(int(a), gm) for a in t])) / np.array([sd.get(int(a), gs) for a in t])
        if len(d["I"]):
            np.add.at(sums, d[cls], z[d["I"]] * z[d["J"]]); np.add.at(cnt, d[cls], 1)
    rho = np.where(cnt > 0, sums / np.maximum(cnt, 1), 0.0)
    return dict(mu=mu, sd=sd, gm=gm, gs=gs, rho=rho, typed=typed, cls=cls)


def day_cq(D, di, m):
    d = D[di]; t = d["t"] if m["typed"] else np.zeros(d["n"], int)
    mu = np.array([m["mu"].get(int(a), m["gm"]) for a in t]); sd = np.array([m["sd"].get(int(a), m["gs"]) for a in t]); w = d["w"]
    C = float((w * (d["pr"] - mu)).sum()); a = w * sd; Q = float((a * a).sum())
    if len(d["I"]): Q += 2.0 * float((a[d["I"]] * a[d["J"]] * m["rho"][d[m["cls"]]]).sum())
    return C, max(Q, 1e-9), float(w.sum())


def regime_of(sz, cuts):
    return 0 if sz <= cuts[0] else (1 if sz <= cuts[1] else 2)


def calib(cs, qs, ws, rg, label, kind, fitd, lam=None, tau=0.0):
    """evaluate predicted variance qs*lam[rg] + tau*ws^2 against realised C: ratio, mean z2, median-based, lower-tail frequencies, gaussian log score"""
    cs = np.array(cs); qs = np.array(qs); ws = np.array(ws); rg = np.array(rg)
    pred = qs * (np.array([lam[r] for r in rg]) if lam is not None else 1.0) + tau * ws * ws
    z2 = cs * cs / pred; z = cs / np.sqrt(pred)
    return dict(n=len(cs), ratio=float((cs * cs).sum() / pred.sum()), zbar2=float(z2.mean()), zmed=float(np.median(z2) / 0.4549), t5=float((z < -1.645).mean()), t1=float((z < -2.326).mean()),
                abs2=float((np.abs(z) > 1.96).mean()), ls=float((-0.5 * (np.log(pred) + z2)).mean()), pred_sd=float(np.sqrt(pred.mean())), real_sd=float(np.sqrt((cs * cs).mean())))


def model_eval(D, cuts, szmap, G, fit_days, test_days, name_fold, book):
    """six models; fit on fit_days only; evaluate on test_days"""
    out = {}
    rg = lambda di: regime_of(szmap.get(G[di], cuts[0]), cuts)
    specs = [("A global,games", False, "Cg"), ("B typed,games", True, "Cg"), ("C typed,players+games", True, "Cp")]
    fits = {nm: fit_rho(D, fit_days, ty, cl) for nm, ty, cl in specs}
    for nm, ty, cl in specs:
        m = fits[nm]; tr_ = [day_cq(D, di, m) for di in test_days]
        out[nm] = calib([a[0] for a in tr_], [a[1] for a in tr_], [a[2] for a in tr_], [rg(di) for di in test_days], nm, name_fold, fit_days)
    m = fits["C typed,players+games"]; fc = [day_cq(D, di, m) for di in fit_days]; fcs = np.array([a[0] for a in fc]); fqs = np.array([a[1] for a in fc]); fws = np.array([a[2] for a in fc]); frg = np.array([rg(di) for di in fit_days])
    tc = [day_cq(D, di, m) for di in test_days]; tcs = [a[0] for a in tc]; tqs = [a[1] for a in tc]; tws = [a[2] for a in tc]; trg = [rg(di) for di in test_days]
    lam1 = float((fcs ** 2).sum() / fqs.sum()); out["G +lambda global"] = calib(tcs, tqs, tws, trg, "G", name_fold, fit_days, lam={0: lam1, 1: lam1, 2: lam1})
    lam = {r: (float((fcs[frg == r] ** 2).sum() / fqs[frg == r].sum()) if (frg == r).sum() >= 8 else lam1) for r in (0, 1, 2)}; out["D +lambda by slate regime"] = calib(tcs, tqs, tws, trg, "D", name_fold, fit_days, lam=lam)
    tau = max(0.0, float(((fcs ** 2 - fqs) * fws ** 2).sum() / (fws ** 4).sum())); out["E +common day factor"] = calib(tcs, tqs, tws, trg, "E", name_fold, fit_days, tau=tau)
    return out, dict(lam1=lam1, lam=lam, tau=tau, rho=m["rho"].tolist())


def fmt_cal(c): return f"n {c['n']} ratio {c['ratio']:.2f} mean z2 {c['zbar2']:.2f} med-based {c['zmed']:.2f} P(z<-1.645) {100*c['t5']:.1f}% P(z<-2.33) {100*c['t1']:.1f}% P(|z|>1.96) {100*c['abs2']:.1f}% logscore {c['ls']:+.3f} (pred sd {c['pred_sd']:.2f} real sd {c['real_sd']:.2f})"


def autocorr_block(label, p, s, mask):
    G = R6.GDAYS; out = []
    for sn, mk in (("25/26", M["H1"]), ("26/27", M["H2"])):
        idx = np.where(mk & mask)[0]
        if len(idx) < 40: continue
        pp = p[idx].copy(); ss = s[idx]; roi = pp.sum() / max(ss.sum(), 1e-9); r = pp - roi * ss; r = r - r.mean() * 0
        ac = [float(np.corrcoef(r[:-k], r[k:])[0, 1]) if len(r) > k + 5 else NAN for k in (1, 2, 3, 7)]
        v1 = float(np.var(r)); vr = {}
        for k in (3, 7, 14, 28):
            nb = len(r) // k
            if nb >= 4: vr[k] = float(np.var(r[:nb * k].reshape(nb, k).sum(1)) / (k * v1))
        out.append(f"{sn}: ac lag1/2/3/7 " + "/".join(f"{a:+.2f}" for a in ac) + " VR(k) " + " ".join(f"{k}:{v:.2f}" for k, v in vr.items()))
    tee(f"R16|VARBLOCK {label}: " + " | ".join(out))


def stage_VAR():
    ds, rawu = ud_ctx16(); nonpo = M["nonpo"]; G = R6.GDAYS; nd = len(G)
    tee("R16|PREREG VAR (frozen before any run): data = R15 P5 candidate list (all 16 sources, caps P12L10G24, weights W0 1/.5/.25/.1), the live-sized P4 k.5 book and the T.55 primary. Realised day deviation C_d = sum_i w_i (pr_i - mu_type(i)); model predicted variance Q_d = sum w^2 sd_t^2 + 2 sum_{i<j} w_i w_j sd_i sd_j rho(class). Models: A global mu/sd + rho by shared games (R15); B per-type (size,kind) mu/sd; C = B + pair class (shared player: 1 game / 2+ games; no shared player: 0/1/2+ games); G = C x one lambda; D = C x lambda by slate-size regime (terciles of distinct games on the day's board); E = C + common day factor tau^2 W^2. All parameters fitted on the FIT days only. Folds: fit 25/26 -> test 26/27, fit 26/27 -> test 25/26, leave-one-month-out pooled, fit <=12-09 -> test 12-10..12-21. Scores: realised/predicted ratio, mean z^2, tail frequencies, Gaussian log score. Block structure: autocorrelation lag 1/2/3/7 of the demeaned day pnl and variance ratio VR(k) of k-day sums. Budget: volatility targeting (stake multiplier per day = T / sqrt(lambda_r Q_d)), cross-fitted by season.")
    byn, slips, order, fixed = build_port16(ds); av = set(order)
    szmap = slate_sizes(); days_all = [i for i in range(nd) if nonpo[i]]; vals = sorted(szmap.get(G[i], 0) for i in days_all if szmap.get(G[i], 0) > 0)
    cuts = (vals[len(vals) // 3], vals[2 * len(vals) // 3]); tee(f"R16|VARSLATE distinct games per regular day: min {vals[0]} median {vals[len(vals)//2]} max {vals[-1]}; regime cuts small<= {cuts[0]} mid<= {cuts[1]} large above; days per regime " + "/".join(str(sum(1 for v in vals if regime_of(v, cuts) == r)) for r in (0, 1, 2)))
    wfW0 = lambda x: PW[x["set"]]; tkey_map = {}
    def tkey(x): return tkey_map.setdefault((x["size"], x["kind"]), len(tkey_map))
    books = {}
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; books["T55 primary P3L2G6"] = (kept0, lambda x: 1.0)
    poolk = [x for x in cap_select(slips, set(order), (12, 10, 24)) if nonpo[x["di"]]]; books["P5 wide P12L10G24 W0"] = (poolk, wfW0)
    fullk = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]; p4k, _ = neff_cap(fullk, wfW0, .5); books["P4 k.5 P6L5G12 W0"] = (p4k, wfW0)
    rt, v = pair_corr_table(poolk); rho15 = {c: rt[c][0] for c in rt}
    tee("R16|VARREF R15 rho by shared games reproduced: " + " / ".join(f"{rho15[c]:+.3f}" for c in (0, 1, 2)) + f" per-slip sd {math.sqrt(v):.2f}u (R15: -0.015/+0.068/+0.257, 1.74u)")
    pr_by_type = collections.defaultdict(list)
    for x in poolk: pr_by_type[(x["size"], x["kind"])].append(x["pr"])
    tee("R16|VARTYPE per-slip net units by type (size,kind) in the wide list: " + " | ".join(f"{k}: n {len(v_)} mean {np.mean(v_):+.2f} sd {np.std(v_):.2f}" for k, v_ in sorted(pr_by_type.items())))
    allres = {}
    for bn, (kept, wf) in books.items():
        D = build_days(kept, wf, tkey); days = sorted(D); tee(f"R16|VARBOOK {bn}: {len(kept)} slips on {len(days)} days (mean {len(kept)/len(days):.1f}/day; pair classes counted)")
        h1 = [i for i in days if M["H1"][i]]; h2 = [i for i in days if M["H2"][i]]; ho = [i for i in days if M["HO"][i]]; pre = [i for i in days if i not in set(ho)]
        folds = [("fit 25/26 -> test 26/27", h1, h2), ("fit 26/27 -> test 25/26", h2, h1), ("fit pre-12-10 -> test HO 12-10..21", pre, ho)]
        for nm, fd, td in folds:
            if len(fd) < 30 or len(td) < 5: continue
            res, par = model_eval(D, cuts, szmap, G, fd, td, nm, bn); allres[(bn, nm)] = (res, par)
            tee(f"R16|VARFOLD {bn} | {nm} | fitted lambda global {par['lam1']:.2f} by regime S/M/L {par['lam'][0]:.2f}/{par['lam'][1]:.2f}/{par['lam'][2]:.2f} tau2 {par['tau']:.3f} rho(g0,g1,g2+,p1g,p2g) " + "/".join(f"{x:+.3f}" for x in par["rho"]))
            for mn, c in res.items(): tee(f"R16|VARCAL {bn} | {nm} | {mn}: " + fmt_cal(c))
        # leave-one-month-out
        months = sorted(set((G[i].year, G[i].month) for i in days)); acc = {}
        for mo in months:
            td = [i for i in days if (G[i].year, G[i].month) == mo]; fd = [i for i in days if (G[i].year, G[i].month) != mo]
            if len(td) < 3 or len(fd) < 60: continue
            res, par = model_eval(D, cuts, szmap, G, fd, td, "LOMO", bn)
            for mn in res:
                # pooled: recompute pieces by reconstructing realised/pred from calib stats (weighted by n)
                a = acc.setdefault(mn, dict(n=0, num=0.0, den=0.0, z2=0.0, t5=0.0, t1=0.0, ls=0.0, med=[]))
                c = res[mn]; a["n"] += c["n"]; a["num"] += c["real_sd"] ** 2 * c["n"]; a["den"] += c["pred_sd"] ** 2 * c["n"]; a["z2"] += c["zbar2"] * c["n"]; a["t5"] += c["t5"] * c["n"]; a["t1"] += c["t1"] * c["n"]; a["ls"] += c["ls"] * c["n"]; a["med"].append((c["zmed"], c["n"]))
        for mn, a in acc.items():
            n_ = a["n"]; tee(f"R16|VARCAL {bn} | leave-one-month-out pooled | {mn}: n {n_} ratio {a['num']/a['den']:.2f} mean z2 {a['z2']/n_:.2f} P(z<-1.645) {100*a['t5']/n_:.1f}% P(z<-2.33) {100*a['t1']/n_:.1f}% logscore {a['ls']/n_:+.3f}")
        # in-sample day variance by season relative to R15 model A (rho by games, global sd): the R15 ratios
        m_all = fit_rho(D, days, False, "Cg")
        for sn, mk in (("25/26", h1), ("26/27", h2)):
            cq = [day_cq(D, di, m_all) for di in mk]
            if cq: tee(f"R16|VARINS {bn} | in-sample model A season {sn}: realised/predicted {sum(a[0]**2 for a in cq)/sum(a[1] for a in cq):.2f}")
        # block structure of the daily pnl of the book (at its weights)
        p, s, n = arr_w(kept, wf); autocorr_block(bn, p, s, nonpo & (s > 0))
        # regime table: realised/predicted by slate regime with day-block bootstrap CI (model C, fit on all days)
        mC = fit_rho(D, days, True, "Cp"); cq = {di: day_cq(D, di, mC) for di in days}; rgd = {di: regime_of(szmap.get(G[di], cuts[0]), cuts) for di in days}; rng = np.random.default_rng(16)
        for r_, nm_ in ((0, "small slate"), (1, "mid slate"), (2, "large slate")):
            dd_ = [di for di in days if rgd[di] == r_]
            if len(dd_) < 6: continue
            num = np.array([cq[di][0] ** 2 for di in dd_]); den = np.array([cq[di][1] for di in dd_]); bs = []
            for _ in range(400):
                ix = rng.integers(0, len(dd_), len(dd_)); bs.append(num[ix].sum() / den[ix].sum())
            tee(f"R16|VARREGIME {bn} | {nm_} (days {len(dd_)}, mean slips/day {np.mean([D[di]['n'] for di in dd_]):.1f}): realised/predicted {num.sum()/den.sum():.2f} [{np.percentile(bs,5):.2f},{np.percentile(bs,95):.2f}] (model C, all-days fit, in-sample)")
    # ---------------------------------------------------------------- volatility-targeted safe daily budget (cross-fitted by season)
    tee("R16|VARBUDGET definition: target T = day-pnl sd of the live T.55 primary at 0.3u/core-unit (realised, pooled) ; stake multiplier on day d = min(cap, T / sqrt(lambda_r Q_d)) with lambda_r and rho fitted on the OTHER season; compare realised day sd / T, tails, stake distribution and risk metrics with the fixed-stake SD-parity of R15")
    p_ref, s_ref, n_ref = arr_w(kept0); sd_ref = float(np.std(p_ref[nonpo & (s_ref > 0)])); T0 = .3 * sd_ref
    tee(f"R16|VARTARGET primary at 0.3u: day pnl sd {T0:.2f}u (1u-core day sd {sd_ref:.2f}u), mean daily stake {.3*s_ref[nonpo&(s_ref>0)].mean():.2f}u p95 {.3*np.percentile(s_ref[nonpo&(s_ref>0)],95):.2f}u")
    for bn in ("P5 wide P12L10G24 W0", "P4 k.5 P6L5G12 W0"):
        kept, wf = books[bn]; D = build_days(kept, wf, tkey); days = sorted(D); h1 = [i for i in days if M["H1"][i]]; h2 = [i for i in days if M["H2"][i]]
        p, s, n = arr_w(kept, wf)
        for tmult in (.75, 1.0, 1.25):
            T = T0 * tmult; mult = np.zeros(nd); cmap = {}
            for fd, td in ((h1, h2), (h2, h1)):
                m = fit_rho(D, fd, True, "Cp"); fc = [day_cq(D, di, m) for di in fd]; fcs = np.array([a[0] for a in fc]); fqs = np.array([a[1] for a in fc]); frg = np.array([regime_of(szmap.get(G[di], cuts[0]), cuts) for di in fd])
                lam1 = float((fcs ** 2).sum() / fqs.sum()); lam = {r: (float((fcs[frg == r] ** 2).sum() / fqs[frg == r].sum()) if (frg == r).sum() >= 8 else lam1) for r in (0, 1, 2)}
                for di in td:
                    c, q, w_ = day_cq(D, di, m); mult[di] = T / math.sqrt(lam[regime_of(szmap.get(G[di], cuts[0]), cuts)] * q)
            for cap_nm, capm in (("uncapped multiplier", 1e9), ("multiplier <= 2x median", 2.0 * float(np.median(mult[mult > 0])))):
                mm_ = np.minimum(mult, capm); pv = p * mm_; sv = s * mm_; bm = nonpo & (s > 0)
                r = R13.full(pv, sv, "vt", "VAR", n=n, save=False)
                if r is None: continue
                st = sv[bm]; dp = pv[bm]
                tee(f"R16|VARVT {bn} target {tmult:.2f}xT0 ({T:.2f}u) {cap_nm}: ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} | realised day sd {dp.std():.2f}u ({dp.std()/T:.2f}x target; 25/26 {pv[bm&M['H1']].std()/T:.2f}x 26/27 {pv[bm&M['H2']].std()/T:.2f}x) | worst day {dp.min():.2f}u p1 {np.percentile(dp,1):.2f} p5 {np.percentile(dp,5):.2f} | lose {r['lose']:.0f}% run {r['run']} drought {drought_is(pv, sv)}d dd {r['dd']:.1f}u | daily stake mean {st.mean():.2f}u p95 {np.percentile(st,95):.2f}u max {st.max():.2f}u")
            # fixed-stake comparison at the same mean stake
            fs = (sv[bm].mean() / s[bm].mean()) if s[bm].mean() > 0 else NAN; pf = p * fs; sf = s * fs; dpf = pf[bm]
            tee(f"R16|VARFIXED {bn} fixed stake with the same mean daily stake ({sf[bm].mean():.2f}u, scale {fs:.3f} per core unit): day sd {dpf.std():.2f}u ({dpf.std()/T:.2f}x target; 25/26 {pf[bm&M['H1']].std()/T:.2f}x 26/27 {pf[bm&M['H2']].std()/T:.2f}x) | worst day {dpf.min():.2f}u p5 {np.percentile(dpf,5):.2f} | dd {R13.full(pf, sf, 'f', 'VAR', n=n, save=False)['dd']:.1f}u")
    # fixed-stake safe scale by three criteria (pooled / worst-season sd parity / tail parity) on the R15 budget books
    tee("R16|VARSAFE safe fixed-stake scale per core unit (primary 0.3u): a = pooled sd parity (R15); b = worst-season sd parity; c = 5%-tail parity (5th pct of day pnl, worst of pooled/season); safe = min(a,b,c)")
    poolk2 = books["P5 wide P12L10G24 W0"][0]; sets = []
    for mode, lim in (("N", 2.0), ("N", 2.5), ("N", 3.0), ("N", 3.5), ("R", 3.0), ("R", 4.22), ("N", 99.0)):
        kk, ne, rk = risk_cap(poolk2, wfW0, rho15, mode, lim); sets.append((f"P5 P12L10G24 {'risk R' if mode=='R' else 'N_emp'}<={lim}", kk, wfW0))
    sets.append(("P4 k.5 P6L5G12 W0", p4k, wfW0)); fk = [x for x in cap_select(slips, set(order), (6, 5, 12)) if nonpo[x["di"]]]
    W2 = WSCH["W2"]; wf2 = lambda x: W2[x["set"]]; k2_, _ = neff_cap(fk, wf2, .3); sets.append(("P5 P6L5G12 W2 k.3 (core-heavy, hindsight)", k2_, wf2))
    bmk = nonpo & (s_ref > 0)
    for nm, kk, wf in sets:
        p, s, n = arr_w(kk, wf); r = R13.full(p, s, nm, "VARSAFE", n=n, save=False)
        if r is None: continue
        bm = nonpo & (s > 0); sc = {}
        sc["a"] = .3 * p_ref[bmk].std() / p[bm].std()
        sc["b"] = min(.3 * p_ref[bmk & mk].std() / p[bm & mk].std() for mk in (M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20)
        sc["c"] = min(.3 * abs(np.percentile(p_ref[bmk & mk], 5)) / abs(np.percentile(p[bm & mk], 5)) for mk in (nonpo, M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20)
        safe = min(sc.values()); st = s[bm]
        tee(f"R16|VARSAFEROW {nm}: spd {r['spd']:.2f} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} | scale a {sc['a']:.3f} b {sc['b']:.3f} c {sc['c']:.3f} -> SAFE {safe:.3f}u per core unit | daily stake at SAFE mean {safe*st.mean():.2f}u p95 {safe*np.percentile(st,95):.2f}u max {safe*st.max():.2f}u | dd at SAFE {safe*r['dd']:.1f}u drought {drought_is(p, s)}d")
        save_cell("VARSAFE", nm, r, json.dumps(dict(a=sc["a"], b=sc["b"], c=sc["c"], safe=safe)))
    tee("R16|VAR done")


# ====================================================================================== GATE / PLC (task 2)
GN = ["B57", "H57", "F4", "F4b", "B55", "H55"]
WGA = {"B57": 1, "H57": 1, "F4": .5, "F4b": .5, "B55": .5, "H55": .5}
WGB = {"B57": 1, "H57": 1, "F4": .75, "F4b": .75, "B55": .75, "H55": .75}
FILL = ["BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"]
PHIS = (0.0, .25, .5); KAPG = tuple(KAPS) + (99.0,)
GRP = {"BD": "core", "HD": "core", "B57": "core", "H57": "core", "F4": "fill", "F4b": "fill", "B55": "fill", "H55": "fill"}


def pct(t): return int(round(t * 100))


def gate_build(ds, fixed, ths, mode="a", names=GN, tag=""):
    cfgs = [mk8(f"g{pct(t)}{tag}_{n}", ds, fixed[n][1], "chain", gate=(t, mode)) for t in ths for n in names]
    res = R8.par8(cfgs); return {c["name"]: r for c, r in res}


def gate_series(byn_g, byn_u, thr, tag, nonpo, phis=PHIS, kappas=KAPG):
    gn = [f"g{pct(thr)}{tag}_{n}" for n in GN if f"g{pct(thr)}{tag}_{n}" in byn_g]
    order = gn + [k for k in FILL if k in byn_u]; C = {k: (None, None, None, "UD") for k in order}; byn = dict(byn_u); byn.update(byn_g)
    slips = collect3(byn, C, order); SER = {}
    for phi in phis:
        srcs = set(gn) | (set(k for k in FILL if k in byn_u) if phi > 0 else set())
        kept = [x for x in cap_select(slips, srcs, (6, 5, 12)) if nonpo[x["di"]]]
        for wn, Wg in (("Wa", WGA), ("Wb", WGB)):
            Wm = {f"g{pct(thr)}{tag}_{n}": Wg[n] for n in GN}; Wm.update({k: phi * PW[k] for k in FILL})
            wf = lambda x, Wm=Wm: Wm[x["set"]]
            for kap in kappas:
                k2, _ = neff_cap(kept, wf, kap); SER[(thr, phi, wn, kap)] = arr_w(k2, wf)
    return SER, slips


def shuffled_tr(tr, seed):
    rng = np.random.default_rng(seed); groups = collections.defaultdict(list)
    for k in tr: groups[(k[3].year * 12 + k[3].month, k[1], k[2])].append(k)
    out = {}
    for g, ks in groups.items():
        ks = sorted(ks, key=lambda k: (k[3], str(k[0]))); vals = [tr[k] for k in ks]; perm = rng.permutation(len(vals))
        for k, j in zip(ks, perm): out[k] = vals[j]
    return out


def eval_mask(nonpo, G):
    nd = len(G); em = np.zeros(nd, bool)
    for mo in sorted(set((d.year, d.month) for d in G)):
        idx = np.array([(d.year, d.month) == mo for d in G]) & nonpo
        if not idx.any(): continue
        f0 = int(np.argmax(idx))
        if int(nonpo[:f0].sum()) >= 40: em |= idx
    return em


def roi1(L):
    """unweighted 1u-per-slip ROI% over a list of slips"""
    return (100 * float(np.mean([x["pr"] for x in L])), len(L)) if L else (NAN, 0)


def seg_roi(L):
    out = []
    for nm, mk in (("25/26", M["H1"]), ("26/27", M["H2"]), ("HO", M["HO"])):
        S = [x for x in L if mk[x["di"]]]; out.append(f"{nm} {fx(roi1(S)[0])} (n {len(S)})")
    return " | ".join(out)


def mech_study(slips, order, nonpo, G, fixed):
    tee("R16|PREREG MECH (frozen before any run): P5 candidate list = all 16 sources, cap P12L10G24 (R15), slips at 1u. Flags per slip from as-of tr10 of its legs (thr .6): allpass (every leg tr10>=.6), hasfail (some leg <.6), nanonly (no fail, some leg without >=6 prior days). Groups core = BD,HD,B57,H57; fill = F4,F4b,B55,H55; vol = V*. Tests: ROI by group x flag, ROI by admission position, shuffled-flag placebo within (group, month) 2000 draws, cluster-bootstrap regression pr ~ allpass + group + ln(position), admitted vs excluded by the kappa budget.")
    poolk = [x for x in cap_select(slips, set(order), (12, 10, 24)) if nonpo[x["di"]]]; byd = collections.defaultdict(list)
    for x in poolk: byd[x["di"]].append(x)
    for di, L in byd.items():
        for j, x in enumerate(sorted(L, key=lambda z: (z["prio"], z["seq"]))): x["pos"] = j + 1
    for x in poolk:
        d = G[x["di"]]; t = [TR.get((l[0], l[1], l[2], d), NAN) for l in x["legs"]]
        x["gp"] = all(v >= .6 for v in t); x["gf"] = any(v < .6 for v in t); x["gn"] = any(v != v for v in t)
        x["gc"] = "allpass" if x["gp"] else ("hasfail" if x["gf"] else "nanonly"); x["grp"] = GRP.get(x["set"], "vol")
    tee(f"R16|MECHN slips {len(poolk)} on {len(byd)} days; allpass {sum(x['gp'] for x in poolk)} hasfail {sum(x['gf'] for x in poolk)} nanonly {sum((not x['gp']) and (not x['gf']) for x in poolk)}; by group " + ", ".join(f"{g_} {sum(1 for x in poolk if x['grp']==g_)}" for g_ in ("core", "fill", "vol")))
    for g_ in ("core", "fill", "vol", "all"):
        for c_ in ("allpass", "hasfail", "nanonly", "ALL"):
            L = [x for x in poolk if (g_ == "all" or x["grp"] == g_) and (c_ == "ALL" or x["gc"] == c_)]
            if len(L) < 10: continue
            r, n = roi1(L); tee(f"R16|MECHGRP group {g_} flag {c_}: n {n} ROI {fx(r)} | " + seg_roi(L))
    # position
    for lo, hi in ((1, 1), (2, 2), (3, 3), (4, 6), (7, 12), (13, 24)):
        L = [x for x in poolk if lo <= x["pos"] <= hi]
        if len(L) < 10: continue
        r, n = roi1(L); Lp = [x for x in L if x["gp"]]; Lf = [x for x in L if not x["gp"]]
        tee(f"R16|MECHPOS position {lo}-{hi}: n {n} ROI {fx(r)} allpass share {100*len(Lp)/n:.0f}% | allpass ROI {fx(roi1(Lp)[0])} (n {len(Lp)}) vs not {fx(roi1(Lf)[0])} (n {len(Lf)}) | " + seg_roi(L))
    # placebo: shuffle allpass flags within (group, month)
    rng = np.random.default_rng(16); gm = collections.defaultdict(list)
    for i, x in enumerate(poolk): gm[(x["grp"], G[x["di"]].year * 12 + G[x["di"]].month)].append(i)
    pr = np.array([x["pr"] for x in poolk]); fl0 = np.array([x["gp"] for x in poolk]); gname = np.array([x["grp"] for x in poolk]); h1 = np.array([bool(M["H1"][x["di"]]) for x in poolk]); h2 = np.array([bool(M["H2"][x["di"]]) for x in poolk])
    def diff(f, mk): 
        a = pr[f & mk]; b = pr[(~f) & mk]
        return 100 * (a.mean() - b.mean()) if len(a) > 5 and len(b) > 5 else NAN
    for nm, mk in (("core", gname == "core"), ("core+fill", gname != "vol"), ("all", np.ones(len(pr), bool))):
        real = diff(fl0, mk); real1 = diff(fl0, mk & h1); real2 = diff(fl0, mk & h2); v = []; v1 = []; v2 = []
        for _ in range(2000):
            f2 = fl0.copy()
            for idx in gm.values():
                ix = np.array(idx); f2[ix] = fl0[ix][rng.permutation(len(ix))]
            v.append(diff(f2, mk)); v1.append(diff(f2, mk & h1)); v2.append(diff(f2, mk & h2))
        v = np.array(v); v1 = np.array(v1); v2 = np.array(v2)
        tee(f"R16|MECHPLC {nm}: ROI(allpass)-ROI(not) real {real:+.1f} (25/26 {real1:+.1f}, 26/27 {real2:+.1f}) | placebo mean {np.nanmean(v):+.1f} sd {np.nanstd(v):.1f} p95 {np.nanpercentile(v,95):+.1f} | real exceeds {100*np.nanmean(v<=real):.0f}% (25/26 {100*np.nanmean(v1<=real1):.0f}%, 26/27 {100*np.nanmean(v2<=real2):.0f}%)")
    # regression with day-cluster bootstrap
    days = np.array([x["di"] for x in poolk]); X = np.column_stack([np.ones(len(pr)), fl0.astype(float), (gname == "fill").astype(float), (gname == "vol").astype(float), np.log([x["pos"] for x in poolk])])
    beta = np.linalg.lstsq(X, pr, rcond=None)[0]; ud = sorted(set(days.tolist())); bidx = {d: np.where(days == d)[0] for d in ud}; bs = []
    for _ in range(300):
        pick = rng.choice(len(ud), len(ud)); ix = np.concatenate([bidx[ud[i]] for i in pick]); bs.append(np.linalg.lstsq(X[ix], pr[ix], rcond=None)[0])
    bs = np.array(bs)
    tee("R16|MECHREG pr ~ const + allpass + fill + vol + ln(position) (net units per slip, day-cluster bootstrap 90%): " + " | ".join(f"{nm} {beta[i]:+.3f} [{np.percentile(bs[:,i],5):+.3f},{np.percentile(bs[:,i],95):+.3f}]" for i, nm in enumerate(("const", "allpass", "fill", "vol", "ln(pos)"))))
    # budget: admitted vs excluded
    fk = [x for x in cap_select(slips, set(order), (6, 5, 12)) if nonpo[x["di"]]]; W2 = WSCH["W2"]; wf2 = lambda x: W2[x["set"]]
    for kap in (.3, .5, 1.0):
        k2, _ = neff_cap(fk, wf2, kap); adm = set(id(x) for x in k2); ex = [x for x in fk if id(x) not in adm]
        for x in fk:
            if "gp" not in x:
                d = G[x["di"]]; t = [TR.get((l[0], l[1], l[2], d), NAN) for l in x["legs"]]; x["gp"] = all(v >= .6 for v in t)
        tee(f"R16|MECHKAP P5 P6L5G12 W2 kappa {kap}: admitted n {len(k2)} ROI {fx(roi1(k2)[0])} allpass share {100*np.mean([x['gp'] for x in k2]):.0f}% core share {100*np.mean([GRP.get(x['set'],'vol')=='core' for x in k2]):.0f}% | excluded n {len(ex)} ROI {fx(roi1(ex)[0])} allpass share {100*np.mean([x['gp'] for x in ex]) if ex else NAN:.0f}% core share {100*np.mean([GRP.get(x['set'],'vol')=='core' for x in ex]) if ex else NAN:.0f}% | admitted: " + seg_roi(k2))


def stage_GATE():
    global TR, TRV
    ds, rawu = ud_ctx16(); nonpo = M["nonpo"]; G = R6.GDAYS; nd = len(G)
    TR, TRV = build_tr(rawu); v_ = [v for v in TR.values() if v == v]
    tee(f"R16|TRBUILD tr10 as-of keys {len(TR)} (r12-style graded-day-only keys {len(TRV)}), defined {len(v_)}, share >=.6 {100*np.mean([v >= .6 for v in v_]):.0f}%")
    tee("R16|PREREG GATE (frozen before any run): gate = tr10>=thr on candidate legs after as-of qualification, thr .6 / window 10 / min 6 frozen from R12 (picked there on in-sample days; thr .55/.65 are surface checks). Gated core sources gB57,gH57 (T.57 chain), gF4,gF4b (4F add-ons), gB55,gH55 (T.55 chain) = the R14 P4 source shapes with the gate on the pool. Books: GA = gated sources only; GB(phi) = gated core + the UNGATED P4 sources at phi x W0 (phi .25/.5) behind it (joint caps P6L5G12 dedupe identical leg sets). Weights Wa 1/1/.5/.5/.5/.5, Wb 1/1/.75/.75/.75/.75; N_eff budget kappa {.3,.4,.5,.6,.75,1.0,none}. Nested walk-forward by month (R15 eval days, config of month m from regular days strictly before m): space A (thr .6 fixed) PRIMARY rule ROI, LOWDD; space B (thr {.55,.6,.65} also chosen). Comparators on the same eval days: T.55 primary, R15 P4 nested ROI (re-run here), R15 P5 P6L5G12 nested LOWDD (re-run here). Deflated = raw - 8. Void bias check: r12-style (void legs fail) vs as-of gate.")
    byn_u, slips, order, fixed = build_port16(ds); av = set(order); em = eval_mask(nonpo, G)
    tee(f"R16|EVAL eval days {int(em.sum())} of {int(nonpo.sum())} regular days, 25/26 {int((em & M['H1']).sum())} 26/27 {int((em & M['H2']).sum())} HO {int((em & M['HO']).sum())}")
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0f, s0f, n0f = arr_w(kept0); p0, s0, n0 = evm(p0f, s0f, n0f, em)
    eval_line("T55 primary (eval days)", p0, s0, n0, stage="GATEREF", save=False)
    mech_study(slips, order, nonpo, G, fixed)
    # reference nested series (R15 spaces, re-run in this process)
    SERU = {}
    for bn, srcs in R15.BOOKS:
        srcs = [k for k in srcs if k in av]; kept = [x for x in cap_select(slips, set(srcs), (6, 5, 12)) if nonpo[x["di"]]]
        for wn, W in WSCH.items():
            wf = lambda x, W=W: W[x["set"]]
            for kap in KAPS:
                k2, _ = neff_cap(kept, wf, kap); SERU[(bn, wn, kap)] = arr_w(k2, wf)
    refs = {}
    for bn, rule, nm in (("P4", "ROI", "R15 P4 nested ROI [R15 primary]"), ("P5", "LOWDD", "R15 P5 P6L5G12 nested LOWDD")):
        keys = [(wn, kap) for wn in WSCH for kap in KAPS]; series = {k: SERU[(bn, k[0], k[1])] for k in keys}
        po, so, no, ch = nested(series, keys, rule, em); refs[nm] = (po, so, no); eval_line(nm, po, so, no, p0, s0, stage="GATEREF", save=False)
    # gated sources
    t0 = time.time(); byn_g = gate_build(ds, fixed, (.55, .6, .65), "a"); tee(f"R16|GATEBUILD gated sources built {len(byn_g)} in {time.time()-t0:.0f}s")
    byn_v = gate_build(ds, fixed, (.6,), "v", names=["B57", "H57"], tag="v")
    for nm_ in ("B57", "H57"):
        for lab, k in (("as-of gate", f"g60_{nm_}"), ("r12-style (void legs fail)", f"g60v_{nm_}"), ("ungated", nm_)):
            bb = byn_g if k.startswith("g60_") else (byn_v if k.startswith("g60v") else byn_u)
            if k not in bb: continue
            sl = collect3(bb, {k: (None, None, None, "UD")}, [k]); kk = [x for x in cap_select(sl, {k}, (8, 6, 16)) if nonpo[x["di"]]]; p, s, n = arr_w(kk); r = R13.full(p, s, k, "VOIDBIAS", n=n, save=False)
            if r: tee(f"R16|VOIDBIAS {nm_} {lab}: " + fl(r, k, p, s) + f" | slips with a void leg {sum(1 for x in kk if any(l[5] for l in x['legs']))}")
    SER = {}; SLG = {}
    for thr in (.55, .6, .65):
        SER_t, sl_t = gate_series(byn_g, byn_u, thr, "", nonpo); SER.update(SER_t); SLG[thr] = sl_t
    tee(f"R16|GATESER config series {len(SER)}")
    def ev(k): p, s, n = SER[k]; return evm(p, s, n, em)
    def allv(k): return SER[k]
    # fixed configs: eval days and all days
    fixedcfg = [((.6, 0.0, "Wa", .5), "GA gated-only Wa k.5"), ((.6, 0.0, "Wa", 99.0), "GA gated-only Wa no budget"), ((.6, 0.0, "Wa", .3), "GA gated-only Wa k.3"), ((.6, 0.0, "Wb", .3), "GA gated-only Wb k.3"), ((.6, .25, "Wa", .5), "GB phi.25 Wa k.5"),
                ((.6, .5, "Wa", .5), "GB phi.5 Wa k.5"), ((.6, .25, "Wb", .3), "GB phi.25 Wb k.3"), ((.55, 0.0, "Wa", .5), "GA thr.55 Wa k.5"), ((.65, 0.0, "Wa", .5), "GA thr.65 Wa k.5")]
    pP4 = refs["R15 P4 nested ROI [R15 primary]"]
    for k, nm in fixedcfg:
        if k not in SER: continue
        p, s, n = ev(k); r = eval_line(f"FIXED eval-days {nm}", p, s, n, p0, s0, stage="GATEFIX", save=True)
        if r: tee("R16|GATEFIXP " + nm + ": " + R13.pair("vs R15 P4 nested", pP4[0], pP4[1], p, s))
        pa, sa, na = allv(k); eval_line(f"FIXED all-days {nm}", pa, sa, na, None, None, stage="GATEFIXALL", save=False)
    # surface in threshold at fixed config
    surf = []
    for t in (.55, .6, .65):
        row = []
        for kk in (.5, .75, 99.0):
            p, s_, n = ev((t, 0.0, "Wa", kk)); rr = R13.full(p, s_, "x", "S", n=n, save=False); pa_, sa_, na_ = allv((t, 0.0, "Wa", kk)); ra_ = R13.full(pa_, sa_, "x", "S", n=na_, save=False)
            row.append(f"k{kk}: {fx(rr['roi']) if rr else 'na'} (spd {rr['spd'] if rr else NAN:.1f}) | all {fx(ra_['roi']) if ra_ else 'na'}")
        surf.append(f"thr {t}: " + " ; ".join(row))
    tee("R16|GATESURF threshold surface GA Wa, eval days | all days: " + " || ".join(surf))
    # nested
    spaces = [("A thr.6", [k for k in SER if k[0] == .6]), ("B thr chosen", list(SER))]
    rng = np.random.default_rng(16); months = sorted(set((d.year, d.month) for d in G)); mos = [(mo, np.array([(d.year, d.month) == mo for d in G]) & em) for mo in months]; mos = [(mo, ix) for mo, ix in mos if ix.any()]
    for sn, keys in spaces:
        series = {k: SER[k] for k in keys}; fixed_r = {}
        for k in keys:
            p, s, n = ev(k); r = R13.full(p, s, "x", "GATE", n=n, save=False)
            if r: fixed_r[k] = r["roi"]
        for rule in ("ROI", "LOWDD", "SHARPE"):
            po, so, no, ch = nested(series, keys, rule, em); r = R13.full(po, so, f"NESTED gated {sn} {rule}", "GATE", n=no, save=False)
            if r is None: continue
            primary = (sn == "A thr.6" and rule == "ROI"); rank = 1 + sum(1 for k in fixed_r if fixed_r[k] > r["roi"])
            pl = " | " + R13.pair("vs T55 primary", p0, s0, po, so)
            for rn_, rv in refs.items(): pl += " | " + R13.pair("vs " + rn_, rv[0], rv[1], po, so)
            tee(f"R16|NESTRES {'[PRIMARY] ' if primary else ''}" + fl(r, f"NESTED gated {sn} rule {rule}", po, so) + f" | rank among {len(fixed_r)} fixed configs {rank}" + pl + " | " + daily_stats(po, so, no))
            tee(f"R16|NESTCHOICE {sn} {rule}: " + " ".join(f"{mo[0]%100}-{mo[1]:02d}:t{k[0]}/phi{k[1]}/{k[2]}/k{k[3]}" for mo, k in ch))
            save_cell("GATENEST", f"NESTED gated {sn} {rule}", r, json.dumps(dict(primary=primary, rank=rank))); save_series(f"GATENEST_{sn.replace(' ', '_')}_{rule}", po, so, no)
        vals = []
        for _ in range(5000):
            ps = 0.0; ss = 0.0
            for mo, ix in mos:
                k = keys[rng.integers(len(keys))]; ps += series[k][0][ix].sum(); ss += series[k][1][ix].sum()
            vals.append(100 * ps / max(ss, 1e-9))
        po, so, no, _ = nested(series, keys, "ROI", em); real = 100 * po.sum() / max(so.sum(), 1e-9); vals = np.array(vals)
        tee(f"R16|NESTPLACEBO {sn}: random config per month (5000) ROI mean {vals.mean():+.1f} sd {vals.std():.1f} p95 {np.percentile(vals,95):+.1f} | nested ROI rule {real:+.1f} = percentile {100*np.mean(vals<=real):.0f}%")
    # save the best-known gated series for the ELECT stage
    for k, nm in (((.6, 0.0, "Wa", .5), "GA_Wa_k.5"), ((.6, .25, "Wa", .5), "GB25_Wa_k.5"), ((.6, 0.0, "Wb", .3), "GA_Wb_k.3")):
        if k in SER: p, s, n = SER[k]; save_series("GATEFIX_" + nm, p, s, n)
    for nm, rv in refs.items(): save_series("REF_" + nm.split()[1] + "_" + nm.split()[-1], rv[0], rv[1], rv[2])
    tee("R16|GATE done")


def stage_PLC():
    global TR, TRV
    ds, rawu = ud_ctx16(); nonpo = M["nonpo"]; G = R6.GDAYS; TR0, TRV = build_tr(rawu); byn_u, slips, order, fixed = build_port16(ds); em = eval_mask(nonpo, G)
    seeds = [int(x) for x in os.environ.get("SEEDS", "0,1,2").split(",") if x != ""]
    tee(f"R16|PREREG PLC (frozen): tr10 values shuffled within (month, prop, side) over all candidate keys (NaN pattern kept); gated sources thr .6 rebuilt from the shuffled gate; statistics = fixed GA Wa k.5 (all days and eval days) and nested ROI / LOWDD over space A (thr .6; 42 configs) on the eval days. seed 0 = REAL gate (same-process reference). seeds {seeds}")
    for sd in seeds:
        TR = TR0 if sd == 0 else shuffled_tr(TR0, sd)
        byn_g = gate_build(ds, fixed, (.6,), "a"); SER, _ = gate_series(byn_g, byn_u, .6, "", nonpo)
        k = (.6, 0.0, "Wa", .5); pa, sa, na = SER[k]; ra = R13.full(pa, sa, "x", "PLC", n=na, save=False); pe, se, ne_ = evm(pa, sa, na, em); re_ = R13.full(pe, se, "x", "PLC", n=ne_, save=False)
        keys = list(SER); series = {kk: SER[kk] for kk in keys}; txt = []
        for rule in ("ROI", "LOWDD"):
            po, so, no, ch = nested(series, keys, rule, em); r = R13.full(po, so, "x", "PLC", n=no, save=False)
            if r: txt.append(f"nested {rule} ROI {fx(r['roi'])} (25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])}, spd {r['spd']:.2f})")
        tee(f"R16|PLCRES seed {sd} {'REAL' if sd == 0 else 'SHUFFLED'}: GA Wa k.5 all-days ROI {fx(ra['roi']) if ra else 'na'} spd {ra['spd'] if ra else NAN:.2f} (25/26 {fx(ra['h1']) if ra else 'na'} 26/27 {fx(ra['h2']) if ra else 'na'}) | eval days ROI {fx(re_['roi']) if re_ else 'na'} | " + " | ".join(txt))
    tee("R16|PLC done")


# ====================================================================================== FRONT (task 3)
NSL = (6, 8, 10, 12, 15, 18, 20, 24, 27, 30)
P4S = ["BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"]


def posw(j): return 1.0 if j <= 3 else (.6 if j <= 6 else (.3 if j <= 12 else (.15 if j <= 20 else .08)))


FMODE = os.environ.get("FMODE", "EXP"); BASE = {}


def stage_FRONT():
    ds, rawu = ud_ctx16(); nonpo = M["nonpo"]; G = R6.GDAYS; nd = len(G)
    tee("R16|PREREG FRONT (frozen before any run): max slips/day N in 6,8,10,12,15,18,20,24,27,30 FMODE EXP = exposure-cap family: joint caps (N, round(.8N), 2N) = (player, leg, game) exposure caps NOT a slips/day cap [R14: P6L5G12, P8L6G16, P12L10G24]; FMODE TRUNC = explicit max-slips-per-day: the day list built under exposure caps (16,12,32) is cut to its first N slips in priority order (source order, then build sequence); tiers = stake weights: W0 (1/.5/.25/.1 by source), W2 (1/.75/.75/.4/.2), W1 core-heavy (1/.5/.25/.1/.05), P4only (W0 on the 8 core+fill sources, no volume tier), POS (weight by admission position within the day: 1-3 1.0, 4-6 .6, 7-12 .3, 13-20 .15, 21+ .08, any source). All ungated, all UD, P5 family, all regular days (no nested selection: static configs). SD-parity scale per core unit = 0.3 x (primary day-pnl sd / book day-pnl sd); daily stake and DD are reported at that scale. Flag POS-DEFL = deflated ROI > 0 and 25/26 > 0 and 26/27 > 0 and hold-out 12-10..12-21 > 0; flag CI = boot90 lower bound of ROI > 8 (deflated lower bound > 0).")
    byn, slips, order, fixed = build_port16(ds); av = set(order); ordr = [k for k in PORDER if k in av]
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0); bm0 = nonpo & (s0 > 0); sd_ref = float(np.std(p0[bm0]))
    tee(f"R16|FRONTREF T.55 primary: sd of day pnl {sd_ref:.2f}u at 1u core; (0.3u -> {.3*sd_ref:.2f}u)")
    W0 = PW; W1 = WSCH["W1"]; W2 = WSCH["W2"]
    rows = []
    for N in NSL:
        cap = (N, int(round(.8 * N)), 2 * N)
        for tier in ("W0", "W2", "W1", "P4only", "POS"):
            srcs = set(P4S) & av if tier == "P4only" else set(ordr)
            if FMODE == "TRUNC":
                ck = (tier == "P4only")
                if ck not in BASE: BASE[ck] = [x for x in cap_select(slips, srcs, (16, 12, 32)) if nonpo[x["di"]]]
                bd = collections.defaultdict(list)
                for x in BASE[ck]: bd[x["di"]].append(x)
                kept = []
                for di, L in bd.items(): kept.extend(sorted(L, key=lambda z: (z["prio"], z["seq"]))[:N])
                cap = ("max", N, "exp 16/12/32")
            else:
                kept = [x for x in cap_select(slips, srcs, cap) if nonpo[x["di"]]]
            if tier == "POS":
                byd = collections.defaultdict(list)
                for x in kept: byd[x["di"]].append(x)
                wm = {}
                for di, L in byd.items():
                    for j, x in enumerate(sorted(L, key=lambda z: (z["prio"], z["seq"]))): wm[id(x)] = posw(j + 1)
                wf = lambda x, wm=wm: wm[id(x)]
            else:
                Wm = {"W0": W0, "W2": W2, "W1": W1, "P4only": W0}[tier]; wf = lambda x, Wm=Wm: Wm[x["set"]]
            p, s, n = arr_w(kept, wf); r = R13.full(p, s, f"{FMODE} N{N} {tier}", "FRONT", n=n, save=False)
            if r is None: continue
            bm = nonpo & (s > 0); sdb = float(np.std(p[bm])); scale = .3 * sd_ref / sdb if sdb > 0 else NAN; st = s[bm]
            ok = r["defl"] > 0 and r["h1"] > 0 and r["h2"] > 0 and r["ho"] == r["ho"] and r["ho"] > 0; okci = (r["lo"] - 8) > 0
            dr = drought_is(p, s)
            tee(f"R16|FRONTROW {FMODE} N{N} {tier} cap {cap}: spd {r['spd']:.2f} slips {r['nsl']} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) boot90 [{fx(r['lo'])},{fx(r['hi'])}] 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} (n {r['ho_n']}) | lose {r['lose']:.0f}% run {r['run']} drought {dr}d dd1u {r['dd']:.1f}u | SD-parity scale {scale:.3f}u/core unit -> daily stake mean {scale*st.mean():.2f}u p95 {scale*np.percentile(st,95):.2f}u, dd {scale*r['dd']:.1f}u | {'POS-DEFL' if ok else 'not-pos-defl'}{' +CI' if (ok and okci) else ''}")
            save_cell("FRONT", f"{FMODE} N{N} {tier}", r, json.dumps(dict(cap=cap, scale=scale, drought=dr, ok=bool(ok), okci=bool(okci), stake_mean=float(scale * st.mean()), stake_p95=float(scale * np.percentile(st, 95))))); rows.append((N, tier, r, ok, okci))
            if tier in ("W0", "POS") and N in (6, 12, 20, 30): save_series(f"FRONT_{FMODE}_N{N}_{tier}", p, s, n)
    # compact verdict: for each tier, which N are positive deflated
    for tier in ("W0", "W2", "W1", "P4only", "POS"):
        tee(f"R16|FRONTVERDICT {FMODE} {tier}: " + " ".join(f"N{N}:{'POS' if ok else 'neg'}{'+CI' if (ok and okci) else ''}({r['spd']:.1f}spd,{fx(r['defl'])})" for N, t, r, ok, okci in rows if t == tier))
    # marginal ROI by admission position (uncapped-ish list N=30)
    kept = [x for x in cap_select(slips, set(ordr), (30, 24, 60)) if nonpo[x["di"]]]; byd = collections.defaultdict(list)
    for x in kept: byd[x["di"]].append(x)
    for di, L in byd.items():
        for j, x in enumerate(sorted(L, key=lambda z: (z["prio"], z["seq"]))): x["pos"] = j + 1
    tee(f"R16|MARG list N30 cap (30,24,60): {len(kept)} slips, {len(kept)/max(1,len(byd)):.1f}/day, max/day {max(len(L) for L in byd.values())}")
    for lo, hi in ((1, 3), (4, 6), (7, 9), (10, 12), (13, 15), (16, 18), (19, 24), (25, 30)):
        L = [x for x in kept if lo <= x["pos"] <= hi]
        if len(L) < 20: continue
        P = np.zeros(nd); S = np.zeros(nd)
        for x in L: P[x["di"]] += x["pr"]; S[x["di"]] += 1
        lo_, hi_ = block_ci(P, S, nonpo); r, n = roi1(L)
        tee(f"R16|MARGPOS position {lo}-{hi}: n {n} ({n/max(1,sum(1 for d_ in byd if any(lo<=x['pos']<=hi for x in byd[d_]))):.1f} per day with such slips) ROI {fx(r)} (defl {fx(r-8)}) boot90 [{fx(lo_)},{fx(hi_)}] | " + seg_roi(L) + f" | mean weight W0 {np.mean([W0[x['set']] for x in L]):.2f}")
    tee("R16|FRONT done")


STAGES = {"VAR": stage_VAR, "GATE": stage_GATE, "PLC": stage_PLC, "FRONT": stage_FRONT}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R16|START stage {STG} run {RUN} procs {R8.PROCS} limit {LIMIT}")
    STAGES[STG](); tee(f"R16|DONE stage {STG} in {time.time()-t0:.0f}s")
