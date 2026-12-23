#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 14 (2026-12-22). Output table nba_research.x_roi_r14_lines (run, mode, ts, line).
Imports research_roi_r13 (-> r12 canonical-order builder replica -> r11 exact builder replica) and research_roi_r14f (as-of features). Builder, production tables and other workflows untouched.
Env: APP (underdog|prizepicks|sleeper|fliff) QUAL (own|pp) TRAIL (own|pp) MODES (MECH,STUDY) RUN NPL PROCS.
PRE-REGISTRATION (written before any r14 run; r13 results were read, the families tr10/trE/trav/trb10 are therefore post-hoc, the EB family is new and preregistered here):
 Task 1  EB (empirical-Bayes line-bucket) trailing. Line bucket = (prop, side, floor(line)); every past row of the player/prop/side is compared with what its own bucket paid as-of that day
         (two-level shrunk base rate bucket->prop-side->.5, K0=40, K00=50). excess = won - p_bucket. ebX_k{4,8,16}_w{5,10,20} = sum(excess, last W appearance-days)/(n+K), n>=3;
         ebA_k{4,8,16}_w10 = (sum won + K*p0_current_bucket)/(n+K).
         Grid: ebX thr {0,.03,.06}; ebA thr {.55,.6,.65} (reduced to .55,.60 for K 4,16); comparators tr10 thr {.5,.55,.6,.65}, trE same, trav same, trb10 {.6}.
         Cells: T{.535,.545} x RK{3,5,7}, cap o10, key p_hier, as-of side drop S:A:r0, UD2 n10 / UD4 n6 (PP2P,PP3P n10; PP4F,PP5F n6), nested rule = r12 (>=100 slips before the month, max profit/(slips+100)).
         HEADLINE EB spec frozen BEFORE running: ebX_k8_w10 >= .03 and ebA_k8_w10 >= .60 (analogues of tr10>=.6); headline comparators tr10>=.6, trE>=.6, trav>=.6, trb10>=.6.
         Statistics: per-family nested N1 (cell x thr x feature-in-family chosen walk-forward), N3 (headline thr fixed, cell nested), fixed cells A=UD2 T.535 RK7, B=UD4 T.535 RK7, shuffled-feature placebo of the whole family procedure (NPL sweeps).
 Task 2  Out-of-sample windows: IS <= 12-12; HO9 = 12-13..12-21; OOS5 = 12-17..12-21 (legs_graded_live). n reported for every candidate. Nested series pick their December cell from days < 12-01 only.
 Task 4  risk per candidate: slips/day, losing-day %, longest losing run, max DD, drought, by season.
VETO=1 (post-hoc round, motivated by the r14c D2 diagnostic that slips with a leg lacking history (NaN tr10) earn +37% while slips with a KNOWN-cold leg earn -14%): features v<name> = feature with NaN -> 1.0, same grids,
 headline vtr10>=.6, vtrE>=.6, vtrav>=.6, vtrb10>=.6, vebX_k8_w10>=.03, vebA_k8_w10>=.6. Chosen after seeing r14 round-1 results: in-sample family selection, protected only by nested + placebo.
Decision rule for the forward test: choose the candidate with the best (deflated nested ROI, placebo rank, both seasons positive, OOS5/HO9 not negative); if none, say so."""
import os, sys, math, collections, datetime as dt, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, psycopg
import research_roi_r13 as R13
import research_roi_r14f as FT
Y = R13.Y; X = Y.X; R9 = Y.R9; S = Y.S; R7 = Y.R7; R8 = Y.R8; R6 = Y.R6
E = os.environ.get; D = dt.date.fromisoformat
RUN = E("RUN", "r14"); NPL = int(E("NPL", "10")); MODES = E("MODES", "STUDY").split(","); TRAIL = E("TRAIL", "own")
TA = Y.TA; APPN = Y.APPN; EX = Y.EX; STR = Y.STR
_wc = None; T0 = time.time()


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r14_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r14_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_" + TA, "R14", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (X, R9, R8, R7, R6, S, Y, R13): _m.tee = tee

VETO = E("VETO", "0") == "1"
HEAD = {"tr10": ("tr10", .6), "trE": ("trE", .6), "trav": ("trav", .6), "trb10": ("trb10", .6), "ebX": ("ebX_k8_w10", .03), "ebA": ("ebA_k8_w10", .6)}
if VETO: HEAD = {"v" + k: ("v" + v[0], v[1]) for k, v in HEAD.items()}


def grid_spec():
    if VETO:
        sp = {"vtr10": (.5, .55, .6, .65), "vtrE": (.5, .55, .6, .65), "vtrav": (.5, .55, .6, .65), "vtrb10": (.5, .55, .6, .65)}
        for K in (4, 8, 16): sp[f"vebX_k{K}_w10"] = (0.0, .03, .06)
        sp["vebX_k8_w5"] = (0.0, .03, .06); sp["vebX_k8_w20"] = (0.0, .03, .06); sp["vebA_k8_w10"] = (.55, .6, .65); sp["vebA_k4_w10"] = (.55, .6)
        return sp
    sp = {"tr10": (.5, .55, .6, .65), "trE": (.5, .55, .6, .65), "trav": (.5, .55, .6, .65), "trb10": (.6,)}
    for K in FT.EBK:
        for W in FT.EBW: sp[f"ebX_k{K}_w{W}"] = (0.0, .03, .06)
        sp[f"ebA_k{K}_w10"] = (.55, .6, .65) if K == 8 else (.55, .6)
    return sp


def fam_of(f):
    if f.startswith("ebX"): return "ebX"
    if f.startswith("ebA"): return "ebA"
    if f.startswith("vebX"): return "vebX"
    if f.startswith("vebA"): return "vebA"
    return f


def masks14():
    G = S.GDAYS; is_, ho, h1, h2, m3 = R9.gmasks(); ho9 = np.array([d >= D("2026-12-13") for d in G]); oos5 = np.array([d >= D("2026-12-17") for d in G]); hox = np.array([d >= D("2026-12-10") for d in G])
    return G, is_, ho9, oos5, hox, h1, h2


def win_txt(P, Sl, mk):
    n = float(Sl[mk].sum()); nd = int(((Sl > 0) & mk).sum())
    return f"{n:.0f}sl/{nd}d/{P[mk].sum():+.1f}u/{('na' if n == 0 else '%+.0f%%' % (100 * P[mk].sum() / n))}"


def risk(P, Sl, mk):
    a = R9.summ(P, Sl, mk)
    if a is None: return "n/a"
    return f"spd {a['spd']:.1f} sl {a['n']:.0f} nd {a['nd']} ROI {a['roi']:+.1f} lose {a['lose']:.0f}% run {a['run']} dd {a['dd']:.1f}u dry {a['dry']}"


def series_report(tag, nm, P, Sl, P0, S0, M, with_pair=True):
    G, is_, ho9, oos5, hox, h1, h2 = M; allm = np.ones(len(G), bool)
    tee(f"{tag}|SERIES {nm}: ALL[{risk(P, Sl, allm)}] | 25/26[{risk(P, Sl, h1)}] | 26/27[{risk(P, Sl, h2)}]")
    tee(f"{tag}|WIN {nm}: IS {win_txt(P, Sl, is_)} | HO9 12-13..21 {win_txt(P, Sl, ho9)} | OOS5 12-17..21 {win_txt(P, Sl, oos5)} | twin(N0) HO9 {win_txt(P0, S0, ho9)} OOS5 {win_txt(P0, S0, oos5)}")
    if with_pair:
        tee(f"{tag}|PAIR {nm} minus twin: IS {R9.pf(R9.pair_days(P0, S0, P, Sl, is_ & ((S0 > 0) | (Sl > 0))))} | HO9 {Y.pf2(Y.pbs(P0, S0, P, Sl, ho9 & ((S0 > 0) | (Sl > 0)), 2))} | OOS5 {Y.pf2(Y.pbs(P0, S0, P, Sl, oos5 & ((S0 > 0) | (Sl > 0)), 2))}")


# ================================================================== MECH (leg level, as-of)
def arr(cs, k): return np.array([c.get(k, np.nan) for c in cs], float)


def ols(y, Z):
    ok = np.all(np.isfinite(Z), 1) & np.isfinite(y)
    if ok.sum() < 200: return None
    A = np.column_stack([np.ones(ok.sum()), Z[ok] - Z[ok].mean(0)]); yv = y[ok]; b, *_ = np.linalg.lstsq(A, yv, rcond=None); e = yv - A @ b; se = np.sqrt(np.diag(np.linalg.pinv(A.T @ A) * e.var())); return b, se, int(ok.sum())


def mech14(legs):
    G, is_, ho9, oos5, hox, h1, h2 = masks14()
    feats = ["tr10", "trE", "trav", "trb10", "ebX_k8_w10", "ebX_k4_w5", "ebX_k16_w20", "ebX_k8_w20", "ebA_k8_w10"]
    if VETO: feats = ["v" + f for f in ("tr10", "trE", "trav", "trb10", "ebX_k8_w10", "ebA_k8_w10")]
    for (T, RK) in ((.535, 7), (.545, 3)):
        pool = S.pool(X.UDK, T, RK, "none", EX); cs = [c for d in G for c in (pool.get(d) or []) if not c["void"]]
        won = arr(cs, "won"); ph = arr(cs, "p_hier"); res = won - ph; sd = np.array([c["d"] for c in cs]); over = np.array([c["b"][0] == "Over" for c in cs]); s2 = np.array([c["d"] >= R9.SPLIT for c in cs])
        tee(f"MECH|{TA} pool T{T} RK{RK}: n {len(cs)} won {np.nanmean(won):.3f} p_hier {np.nanmean(ph):.3f} resid {np.nanmean(res):+.4f}")
        for f in feats:
            x = arr(cs, f); fin = np.isfinite(x)
            r = ols(res, x[:, None])
            r1 = ols(res[~s2], x[~s2][:, None]); r2 = ols(res[s2], x[s2][:, None]); r_o = ols(res[over], x[over][:, None]); r_u = ols(res[~over], x[~over][:, None])
            fm = lambda q: "na" if q is None else "b %+.3f t %+.1f n %d" % (q[0][1], q[0][1] / q[1][1], q[2])
            tee(f"MECH|{TA} T{T} RK{RK} OLS resid~{f}: all {fm(r)} | 25/26 {fm(r1)} | 26/27 {fm(r2)} | Over {fm(r_o)} | Under {fm(r_u)} | cover {100*fin.mean():.0f}%")
            if fin.sum() > 400:
                qs = np.nanquantile(x[fin], (.2, .4, .6, .8)); edges = [-9] + list(qs) + [9]; parts = []
                for a, b in zip(edges[:-1], edges[1:]):
                    m = fin & (x > a) & (x <= b); parts.append("%d:%+.3f" % (m.sum(), np.nanmean(res[m])) if m.sum() > 20 else "na")
                tee(f"MECH|{TA} T{T} RK{RK} quintile resid {f} (n:resid, edges {', '.join('%.3f' % q for q in qs)}): " + " | ".join(parts))
        for f1, f2 in (("tr10", "ebX_k8_w10"), ("tr10", "trE"), ("ebX_k8_w10", "ebA_k8_w10")):
            q = ols(res, np.column_stack([arr(cs, f1), arr(cs, f2)])); cc = np.isfinite(arr(cs, f1)) & np.isfinite(arr(cs, f2))
            if q: tee(f"MECH|{TA} T{T} RK{RK} joint OLS resid~{f1}+{f2}: b1 {q[0][1]:+.3f} (t {q[0][1]/q[1][1]:+.1f}) b2 {q[0][2]:+.3f} (t {q[0][2]/q[1][2]:+.1f}) n {q[2]}; corr {np.corrcoef(arr(cs, f1)[cc], arr(cs, f2)[cc])[0, 1]:+.2f}")
        # by appearance count tier for the EB feature (does shrinkage matter?)
        n10 = arr(cs, "n10"); x = arr(cs, "ebX_k8_w10")
        for lo, hi in ((3, 5), (6, 9), (10, 11)):
            m = np.isfinite(x) & (n10 >= lo) & (n10 <= hi); r = ols(res[m], x[m][:, None]) if m.sum() > 200 else None
            tee(f"MECH|{TA} T{T} RK{RK} ebX_k8_w10 by n10 in [{lo},{hi}]: n {int(m.sum())} " + ("na" if r is None else "b %+.3f t %+.1f" % (r[0][1], r[0][1] / r[1][1])))
        # headline gate pass/fail at leg level per window (the OOS leg-level check)
        for nm, (f, th) in HEAD.items():
            x = arr(cs, f); fin = np.isfinite(x); p = fin & (x >= th); q = fin & (x < th); parts = []
            for wn, mk in (("IS<=12-12", sd <= D("2026-12-12")), ("HO9 12-13..21", sd >= D("2026-12-13")), ("OOS5 12-17..21", sd >= D("2026-12-17"))):
                def sg(m):
                    m = m & mk
                    return "n %d won %.3f resid %+.3f" % (m.sum(), np.nanmean(won[m]), np.nanmean(res[m])) if m.sum() > 3 else "n %d" % m.sum()
                parts.append(f"{wn}: PASS {sg(p)} | FAIL {sg(q)}")
            tee(f"MECH|{TA} T{T} RK{RK} LEGOOS {nm} {f}>={th:g}: " + " || ".join(parts))


# ================================================================== STUDY
def study(legs, spec, cells, npl):
    G, is_, ho9, oos5, hox, h1, h2 = M14 = masks14(); n_ = len(legs); feats = list(spec)
    tasks = []
    for sn, n in STR:
        for (T, RK) in cells:
            tasks.append((sn, Y.sp0(T, RK), "p_hier", "o10", "S:A:r0", Y.NL, ""))
            for f in feats:
                for th in spec[f]: tasks.append((sn, Y.sp0(T, RK), "p_hier", "o10", "S:A:r0", Y.NL, f"g:{f}:{th:g}"))
    tee(f"STUDY|{TA} tasks {len(tasks)} feats {len(feats)} cells {cells} structs {STR} days {len(G)} {G[0]}..{G[-1]}")
    res = X.prun(tasks); C = R13.collect13(res)
    fams = collections.OrderedDict()
    for f in feats: fams.setdefault(fam_of(f), []).append(f)
    real = {}
    for sn, n in STR:
        cc = C[sn]; base = {c: v for c, v in cc.items() if not c[2]}; gated = {c: v for c, v in cc.items() if c[2]}
        tee(f"STUDY|=== {TA} {sn} n{n}: {len(base)} ungated, {len(gated)} gated cells")
        surf = {}
        for f in feats:
            row = []
            for th in spec[f]:
                du = []; dr = []; d1 = []; d2 = []; vol = []; pos = 0
                for (T, RK) in cells:
                    Pb, Sb = base[(T, RK, "", 0.0)][n]; Pg, Sg = gated[(T, RK, f, th)][n]
                    a, b = R13.fmt_eff(Pg, Sg, Pb, Sb, is_); du.append(a); dr.append(b); pos += (b > 0); d1.append((Pg - Pb)[is_ & h1].mean()); d2.append((Pg - Pb)[is_ & h2].mean()); vol.append(Sg[is_].mean() / max(Sb[is_].mean(), 1e-9))
                surf[(f, th)] = float(np.mean(du)); row.append(f"{th:g}: du {np.mean(du):+.3f} dROI {np.nanmean(dr):+.1f} pos {pos}/{len(cells)} H1 {np.mean(d1):+.2f} H2 {np.mean(d2):+.2f} vol {np.mean(vol):.2f}")
            tee(f"STUDY|EFFECT {sn} {f}: " + " | ".join(row))
        P0, S0, pk0 = R13.nested_g(base, n, G); series = {"N0 ungated": (P0, S0)}; picks = {}
        for fam, fl in fams.items():
            nf = {c: v for c, v in gated.items() if c[2] in fl}
            Pn, Sn, pk = R13.nested_g(nf, n, G); series[f"N1 {fam}"] = (Pn, Sn); picks[f"N1 {fam}"] = pk
            tee(f"STUDY|NEST {sn} N1 {fam} picks: " + "; ".join(f"{y}-{m:02d} {R13.cf(b[1]) if b else 'none'}" for (y, m), b in pk))
            hf, hth = HEAD[fam]
            if fam in HEAD:
                n3 = {c: v for c, v in gated.items() if c[2] == hf and abs(c[3] - hth) < 1e-9}
                if n3:
                    Pn, Sn, pk = R13.nested_g(n3, n, G); series[f"N3 {fam} {hf}>={hth:g}"] = (Pn, Sn)
                    # fixed frozen cells A (T.535 RK7) at the headline thr
                    for (T, RK) in ((.535, 7), (.535, 5)):
                        if (T, RK, hf, hth) in gated: series[f"FIX {fam} {hf}>={hth:g} T{T} RK{RK}"] = gated[(T, RK, hf, hth)][n]
        for T, RK in ((.535, 7), (.535, 5)): series[f"FIX ungated T{T} RK{RK}"] = base[(T, RK, "", 0.0)][n]
        for nm, (Pm, Sm) in series.items():
            tee(X.mline(f"STUDY|NEST {sn} {nm}", Pm, Sm))
            twin = (P0, S0)
            if nm.startswith("FIX"): twin = base[(.535, 7 if nm.endswith("RK7") else 5, "", 0.0)][n]
            if nm != "N0 ungated" and not nm.startswith("FIX ungated"): series_report(f"STUDY|{sn}", nm, Pm, Sm, twin[0], twin[1], M14)
            else: series_report(f"STUDY|{sn}", nm, Pm, Sm, Pm, Sm, M14, with_pair=False)
        # day detail OOS5 for the headline series
        ix = [i for i, d in enumerate(G) if d >= D("2026-12-13")]
        for nm in ("N0 ungated",) + tuple(k for k in series if k.startswith("N3")) + tuple(k for k in series if k.startswith("N1")):
            Pm, Sm = series[nm]; tee(f"STUDY|HODAY {sn} {nm}: " + " ".join(f"{str(G[i])[5:]}:{int(Sm[i])}sl/{Pm[i]:+.1f}u" for i in ix if Sm[i] > 0))
        real[sn] = dict(gain={k: float((v[0] - P0)[is_].mean()) for k, v in series.items() if k.startswith("N1") or k.startswith("N3")}, surf=surf)
    # ---------------- placebo (shuffle every feature within month x bucket, rerun whole grid and the per-family nested choices)
    ORIG = {f: np.array([l[f] for l in legs]) for f in feats}; bm = {}; Bq = np.array([bm.setdefault(l["b"], len(bm)) for l in legs]); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); g = mon * 1000 + Bq
    o1 = np.lexsort((np.arange(n_), g)); gtasks = [t for t in tasks if t[6]]; pl = []
    for seed in range(npl):
        rng = np.random.default_rng(7000 + seed); o2 = np.lexsort((rng.random(n_), g))
        for f in feats:
            new = np.empty(n_); new[o1] = ORIG[f][o2]; R13.set_feat(legs, f, new)
        S.PC.clear(); X.PCX.clear(); pr = X.prun(gtasks); Cp = R13.collect13(pr); st = {}
        for sn, n in STR:
            base = {c: v for c, v in C[sn].items() if not c[2]}; gated = Cp[sn]; P0, S0, _ = R13.nested_g(base, n, G); d_ = {}
            for fam, fl in fams.items():
                nf = {c: v for c, v in gated.items() if c[2] in fl}; Pn, Sn, _ = R13.nested_g(nf, n, G); d_[f"N1 {fam}"] = float((Pn - P0)[is_].mean())
                if fam in HEAD:
                    hf, hth = HEAD[fam]; n3 = {c: v for c, v in gated.items() if c[2] == hf and abs(c[3] - hth) < 1e-9}
                    if n3: Pn, Sn, _ = R13.nested_g(n3, n, G); d_[f"N3 {fam} {hf}>={hth:g}"] = float((Pn - P0)[is_].mean())
            st[sn] = d_
        pl.append(st); tee(f"STUDY|PLACEBO seed {seed} done " + " ".join(f"{sn}:{st[sn].get('N1 ebX', float('nan')):+.3f}" for sn, _ in STR))
    for f in feats: R13.set_feat(legs, f, ORIG[f])
    S.PC.clear(); X.PCX.clear()
    for sn, n in STR:
        for k, rv in real[sn]["gain"].items():
            a = np.array([p[sn][k] for p in pl if k in p[sn]])
            if len(a): tee(f"STUDY|PLACEBO {sn} {k} du/day gain over N0: real {rv:+.3f} | placebo mean {a.mean():+.3f} sd {a.std():.3f} max {a.max():+.3f} | real exceeds {100*np.mean(a < rv):.0f}% of {len(a)}")


def main():
    conn, raw, lines, ppraw = Y.setup12(); tee(f"START14|APP {APPN} QUAL {Y.QUAL} TRAIL {TRAIL} modes {MODES} NPL {NPL}")
    cr, cl = Y.canon(raw, lines); legs = Y.build_state(cr, cl, ppraw); G = S.GDAYS
    old10 = np.array([l["tr10"] for l in legs], float)
    src_r, src_l = cr, cl
    if TRAIL == "pp" and APPN != "prizepicks":
        rp, lp, _, _ = X.ld(conn, "prizepicks"); src_r, src_l = Y.canon(rp, lp)
    F = FT.build(src_r, src_l, legs)
    if VETO: F.update(FT.add_veto(F, legs))
    if TRAIL == "own":
        dif = np.abs(F["tr10"] - old10); tee(f"CHECK|tr10 vs r12: NaN mismatch {int((np.isfinite(old10) != np.isfinite(F['tr10'])).sum())}, max abs diff {np.nanmax(dif) if np.isfinite(dif).any() else 0:.2e}")
    tee(f"FEATS|{len(legs)} legs; coverage " + " ".join(f"{k}:{np.isfinite(a).mean():.2f}" for k, a in F.items() if not k.startswith("n")))
    tee(f"DATA|last graded day in state {max(G)}; days {len(G)}; OOS5 days {sum(1 for d in G if d >= D('2026-12-17'))}; HO9 days {sum(1 for d in G if d >= D('2026-12-13'))}")
    cells = [(T, RK) for T in (.535, .545) for RK in (3, 5, 7)]
    for m in MODES:
        t1 = time.time()
        if m == "MECH": mech14(legs)
        elif m == "STUDY": study(legs, grid_spec(), cells, NPL)
        tee(f"{m}|DONE {time.time()-t1:.0f}s")
    tee(f"ALL14|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
