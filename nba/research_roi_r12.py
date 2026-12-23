#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 12 (2026-12-22). Output table nba_research.x_roi_r12_lines (run, mode, ts, line).
Imports research_roi_r11 (exact builder replica, unchanged) and adds ONLY: (1) deterministic input ordering (canonical total sort of the loaded rows) + data fingerprints,
(2) trailing hit-rate features tr5/tr10/tr15/tr20 (strictly earlier appearance-days, min appearances 3/6/9/12), (3) pre-registered gate grid + NESTED walk-forward month-by-month cell choice,
(4) day-block paired bootstrap vs builder, (5) shuffled-trailing placebo of the whole nested procedure, (6) extended hold-out 12-10..12-21.
Env: APP (underdog|prizepicks|sleeper|fliff) MODES (DETQ,DET,GRID12) RUN QUAL NPL PROCS.
PRE-REGISTRATION (fixed before any run): thr {.5,.55,.6,.65,.7}; window {5,10,15,20}; T {.53,.535,.54,.545,.55,.555,.56}; RK {3,5,7}; cap o10 (share<=1), key p_hier, as-of side drop S:A:r0.
Structures/n: UD2 n10, UD4 (4-Flex) n6; PP/SL/FL: P2,P3 n10; F4,F5 n6. Nested rule: for each test month M from 2026-03, among cells with >=100 slips on days < M choose max profit/(slips+100) (shrunk ROI), evaluate on M.
Comparators: N0 nested over ungated cells (same rule); N1 nested over gated cells; N2 nested over gated+ungated."""
import os, sys, math, collections, datetime as dt, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, psycopg
import research_roi_r11 as X
R9 = X.R9; R8 = X.R8; R7 = X.R7; R6 = X.R6; S = X.S
E = os.environ.get; D = dt.date.fromisoformat
APPN = X.APPN; TA = X.TA; QUAL = X.QUAL
MODES = E("MODES", "DETQ").split(","); RUN = E("RUN", "r12"); NPL = int(E("NPL", "12"))
_wc = None; T0 = time.time()


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r12_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r12_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_" + TA, "R12", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (X, R9, R8, R7, R6, S): _m.tee = tee

TS = (.53, .535, .54, .545, .55, .555, .56); RKS = (3, 5, 7); WS = (5, 10, 15, 20); THS = (.5, .55, .6, .65, .7); MINP = {5: 3, 10: 6, 15: 9, 20: 12}
NL = (6, 10, 30); MINN = 100; KSH = 100.0
EX = "hi" if TA == "UD" else "none"
STR = [("UD2", 10), ("UD4", 6)] if TA == "UD" else [("PP2P", 10), ("PP3P", 10), ("PP4F", 6), ("PP5F", 6)]


# ================================================================== determinism
def canon(raw, lines):
    def k(i):
        r = raw[i]; ln = lines[i]
        return (r[0], r[1], r[2], r[3], r[8], -1.0 if ln is None else ln, r[5], r[6], -1.0 if r[7] is None else r[7], -9.0 if r[4] is None else r[4], 1 if r[11] else 0, -1.0 if r[9] is None else r[9], -1.0 if r[10] is None else r[10])
    idx = sorted(range(len(raw)), key=k)
    return [raw[i] for i in idx], [lines[i] for i in idx]


def fp(raw, lines, lo=None, hi=None):
    h = hashlib.md5(); n = 0
    for r, l in zip(raw, lines):
        if lo is not None and r[0] < lo: continue
        if hi is not None and r[0] > hi: continue
        h.update(repr((r, l)).encode()); n += 1
    return f"{h.hexdigest()[:12]}({n})"


def hp(P):
    return hashlib.md5(np.round(np.asarray(P, float), 9).tobytes()).hexdigest()[:10]


def setup12():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per
    raw, lines, nv, nfl = X.ld(conn, APPN); R7.load_game(conn); ppraw = None
    if QUAL == "pp" and APPN in ("sleeper", "fliff"):
        rp, lp, _, _ = X.ld(conn, "prizepicks"); ppraw = canon(rp, lp)[0]
    tee(f"SETUP12|loaded {len(raw)} {APPN} rows ({nv} void) DEND {S.DEND} in {time.time()-t0:.0f}s")
    return conn, raw, lines, ppraw


def attach_trail(raw, legs):
    import pandas as pd, research_atlas as ra
    nvr = [r for r in raw if not r[11]]
    t = pd.DataFrame({"pid": [r[8] for r in nvr], "prop": [r[2] for r in nvr], "side": [r[1] for r in nvr], "d": [r[0].toordinal() for r in nvr], "won": [r[4] for r in nvr]})
    day = t.groupby(["pid", "prop", "side", "d"], sort=True).won.mean().reset_index(); gc = day.groupby(["pid", "prop", "side"], sort=False).ngroup().values
    m = day[["pid", "prop", "side", "d"]].copy()
    for w in WS: m[f"tr{w}"] = ra.roll_prior(gc, day.won.values, None, w, MINP[w])
    q = pd.DataFrame({"pid": [l["pid"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs], "d": [l["d"].toordinal() for l in legs]}).merge(m, on=["pid", "prop", "side", "d"], how="left")
    assert len(q) == len(legs)
    for w in WS:
        a = q[f"tr{w}"].values
        for i, l in enumerate(legs): l[f"tr{w}"] = float(a[i]) if a[i] == a[i] else float("nan")


def build_state(raw, lines, ppraw=None):
    S.RAW = raw; S.DS.clear(); S.PC.clear(); X.PCX.clear(); X.RAWG["raw"] = raw; X.RAWG["lines"] = lines
    S.build_datasets(["r5hre"], ["real"]); legs = S.DS[X.UDK]["legs"]
    R7.attach_game(legs); R8.attach_cal8(raw, lines, legs)
    if ppraw is not None:
        lg = S.finalize(S.make_legs(ppraw, "r5hre", True)); S.DS[X.UDK]["snaps"] = lg["snaps"]
    S.GDAYS = sorted(d for d in S.DS[X.UDK]["byday"] if S.WF0 <= d <= S.DEND)
    attach_trail(raw, legs)
    return legs


def sp0(T, RK): return ("S", T, RK, "none", EX)


def det_tasks():
    s2, s4 = STR[0][0], [x for x in STR if x[0].endswith("4") or x[0].endswith("4F")][0][0]
    return [(s2, sp0(.535, 5), "p_hier", "o10", "S:A:r0", NL, ""), (s2, sp0(.535, 7), "p_hier", "o10", "S:A:r0", NL, ""), (s2, sp0(.545, 3), "p_hier", "c5", "S:A:r0", NL, ""),
            (s2, sp0(.535, 7), "p_hier", "o10", "S:A:r0", NL, "g:tr10:0.6"), (s4, sp0(.535, 7), "p_hier", "o10", "S:A:r0", NL, ""), (s4, sp0(.535, 7), "p_hier", "o10", "S:A:r0", NL, "g:tr10:0.6")]


def cell_lines(tag, res):
    out = {}
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        n = 10 if t[0] in ("UD2", "PP2P") else 6; P, Sl = o[n]; a = R9.summ(P, Sl, R9.gmasks()[0])
        key = f"{t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} {t[6] or 'builder'} n{n}"
        out[key] = (None if a is None else a["roi"], None if a is None else a["n"], hp(P) + "/" + hp(Sl))
        tee(f"{tag}|{key}: IS ROI {'na' if a is None else '%+.3f' % a['roi']} slips {0 if a is None else a['n']:.0f} hashP/S {hp(P)}/{hp(Sl)}")
    return out


def mode_detq(conn, raw, lines, ppraw):
    cr, cl = canon(raw, lines); tee(f"DETQ|data fingerprint canonical all {fp(cr, cl)} <=12-12 {fp(cr, cl, None, D('2026-12-12'))} >12-12 {fp(cr, cl, D('2026-12-13'), None)}")
    legs = build_state(cr, cl, ppraw); tee(f"DETQ|legs {len(legs)} order-hash {hashlib.md5(repr([(l['pid'], l['d'], l['b'], l['hre'], l['rk']) for l in legs]).encode()).hexdigest()[:10]} days {len(S.GDAYS)}")
    return cell_lines("DETQ", X.prun(det_tasks()))


def mode_deto(conn, raw, lines, ppraw):
    """one input ordering per FRESH process (ORD env): orig | perm1 | perm2 (unsorted) or canon | cperm1 | cperm2 (canonical sort of a permutation)"""
    o = E("ORD", "canon"); r, l = raw, lines
    if o.endswith(("perm1", "perm2")):
        s_ = int(o[-1]); p = np.random.default_rng(s_).permutation(len(raw)); r = [raw[i] for i in p]; l = [lines[i] for i in p]
    if o in ("canon", "cperm1", "cperm2"): r, l = canon(r, l)
    tee(f"DETO|ORD {o} input order-sensitive fp {hashlib.md5(repr(r[:3000]).encode()).hexdigest()[:8]} multiset fp {fp(*canon(r, l))}")
    build_state(r, l, ppraw); return cell_lines(f"DETO|{o}", X.prun(det_tasks()))


def mode_det(conn, raw, lines, ppraw):
    """task 1: reproduce the noise (random input order) and prove the fix (canonical total sort) in one process"""
    tee(f"DET|PRE-REG: the loaders have no total ORDER BY; leg ranks/sorts break ties by pid only, so duplicate rows (same player/bucket, different line) order by physical row order -> run-to-run noise. Test: unsorted permutations differ, canonical-sorted permutations are bit-identical")
    variants = [("orig", raw, lines)]
    for s in (1, 2):
        p = np.random.default_rng(s).permutation(len(raw)); variants.append((f"perm{s}", [raw[i] for i in p], [lines[i] for i in p]))
    cr, cl = canon(raw, lines); variants.append(("canon", cr, cl))
    for s in (1, 2):
        p = np.random.default_rng(s).permutation(len(raw)); r = [raw[i] for i in p]; l = [lines[i] for i in p]; a, b = canon(r, l); variants.append((f"canon_perm{s}", a, b))
    tab = {}
    for name, r, l in variants:
        t0 = time.time(); build_state(r, l, ppraw); tee(f"DET|variant {name} input fp(order-sensitive) {hashlib.md5(repr(r[:3000]).encode()).hexdigest()[:8]} state built {time.time()-t0:.0f}s")
        tab[name] = cell_lines("DET|" + name, X.prun(det_tasks()))
    keys = list(tab["canon"].keys())
    for k in keys:
        u = [tab[v][k][0] for v in ("orig", "perm1", "perm2") if tab[v][k][0] is not None]; c = [tab[v][k][0] for v in ("canon", "canon_perm1", "canon_perm2") if tab[v][k][0] is not None]
        tee(f"DET|SUMMARY {k}: unsorted ROI {', '.join('%+.2f' % x for x in u)} (range {max(u)-min(u):.2f}) | canonical ROI {', '.join('%+.2f' % x for x in c)} (range {max(c)-min(c):.2f}); hashes identical across canonical: {len(set(tab[v][k][2] for v in ('canon', 'canon_perm1', 'canon_perm2'))) == 1}")


# ================================================================== grid + nested
def roi(P, Sl, m):
    s = Sl[m].sum(); return float("nan") if s <= 0 else 100 * P[m].sum() / s


def grid_tasks():
    out = []
    for sn, _ in STR:
        for T in TS:
            for RK in RKS:
                out.append((sn, sp0(T, RK), "p_hier", "o10", "S:A:r0", NL, ""))
                for w in WS:
                    for th in THS: out.append((sn, sp0(T, RK), "p_hier", "o10", "S:A:r0", NL, f"g:tr{w}:{th:g}"))
    return out


def cid_of(t):
    if not t[6]: return (t[1][1], t[1][2], 0, 0.0)
    _, at, th = t[6].split(":"); return (t[1][1], t[1][2], int(at[2:]), float(th))


def collect(res):
    C = collections.defaultdict(dict)
    for t, o in res.items(): C[t[0]][cid_of(t)] = o
    return C


def nested(cells, n, G):
    """cells: cid -> {n:(P,S)}; returns (P,S) nested series and picks. choice for month M uses only days < M"""
    nd = len(G); ids = sorted(cells); cp = {c: np.cumsum(cells[c][n][0]) for c in ids}; cs = {c: np.cumsum(cells[c][n][1]) for c in ids}
    Pn = np.zeros(nd); Sn = np.zeros(nd); picks = []; months = sorted(set((d.year, d.month) for d in G if d >= D("2026-03-01")))
    for (y, m) in months:
        i0 = next(i for i, d in enumerate(G) if (d.year, d.month) == (y, m)); idx = [i for i, d in enumerate(G) if (d.year, d.month) == (y, m)]
        best = None
        for c in ids:
            sn_ = cs[c][i0 - 1] if i0 > 0 else 0.0
            if sn_ < MINN: continue
            sc = (cp[c][i0 - 1]) / (sn_ + KSH)
            if best is None or sc > best[0] + 1e-12: best = (sc, c, cp[c][i0 - 1] / sn_, sn_)
        if best is None: picks.append(((y, m), None)); continue
        c = best[1]; Pn[idx] = cells[c][n][0][idx]; Sn[idx] = cells[c][n][1][idx]; picks.append(((y, m), best))
    return Pn, Sn, picks


def pbs(Pa, Sa, Pb, Sb, mask, blk=2, B=4000, seed=5):
    idx = np.where(mask)[0]; n = len(idx)
    if n < 4: return None
    xa, sa, xb, sb = Pa[idx], Sa[idx], Pb[idx], Sb[idx]; rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]
    ra = 100 * xa[ix].sum(1) / np.maximum(sa[ix].sum(1), 1e-9); rb = 100 * xb[ix].sum(1) / np.maximum(sb[ix].sum(1), 1e-9); d = rb - ra
    return dict(d=float(100 * xb.sum() / max(sb.sum(), 1e-9) - 100 * xa.sum() / max(sa.sum(), 1e-9)), lo=float(np.percentile(d, 5)), hi=float(np.percentile(d, 95)), p=float((d <= 0).mean()), nd=n)


def pf2(q): return "na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] P(<=0) {q['p']:.2f} ({q['nd']}d)"


def cfmt(c): return "none" if c is None else f"T{c[0]} RK{c[1]} {'nogate' if c[2] == 0 else 'tr%d>=%g' % (c[2], c[3])}"


def mode_grid12(conn, raw, lines, ppraw):
    cr, cl = canon(raw, lines); tee(f"GRID12|data fp all {fp(cr, cl)}"); legs = build_state(cr, cl, ppraw); G = S.GDAYS; nd = len(G)
    is_, ho, h1, h2, m3 = R9.gmasks(); hox = np.array([D("2026-12-10") <= d for d in G]); ho13 = ho
    tasks = grid_tasks(); tee(f"GRID12|{TA} tasks {len(tasks)} structures {STR} days {nd} {G[0]}..{G[-1]}"); res = X.prun(tasks); C = collect(res)
    refs = [(STR[0][0], sp0(.545, 3), "p_hier", "c5", "S:A:r0", NL, "")]; rr = X.prun(refs)
    for sn, n in STR:
        cells = C[sn]; base = {c: v for c, v in cells.items() if c[2] == 0}; gated = {c: v for c, v in cells.items() if c[2] != 0}
        tee(f"GRID12|=== {TA} {sn} n{n}: {len(base)} ungated cells, {len(gated)} gated cells")
        # main effect table: mean over the 21 (T,RK) of the gate effect vs the same ungated cell (IS days)
        for w in WS:
            row = []
            for th in THS:
                dus = []; drs = []; pos = 0; sp_ = []
                for (T, RK, w_, th_), o in gated.items():
                    if w_ != w or th_ != th: continue
                    Pb, Sb = base[(T, RK, 0, 0.0)][n]; Pg, Sg = o[n]
                    dus.append((Pg - Pb)[is_].mean()); drs.append(roi(Pg, Sg, is_ & (Sg > 0)) - roi(Pb, Sb, is_ & (Sb > 0))); sp_.append(Sg[is_].mean() / max(Sb[is_].mean(), 1e-9))
                    pos += drs[-1] > 0
                row.append(f"thr{th:g}: du {np.mean(dus):+.3f} dROI {np.nanmean(drs):+.1f} pos {pos}/{len(drs)} vol {np.mean(sp_):.2f}")
            tee(f"GRID12|EFFECT {sn} tr{w} (mean over {len(dus)} T/RK cells, IS): " + " | ".join(row))
        # nested
        picks_all = {}
        for nm, pool in (("N0 ungated", base), ("N1 gated", gated), ("N2 gated+ungated", cells)):
            Pn, Sn, pk = nested(pool, n, G); picks_all[nm] = (Pn, Sn)
            tee(X.mline(f"GRID12|NEST {sn} {nm}", Pn, Sn)); tee(f"GRID12|NEST {sn} {nm} picks: " + "; ".join(f"{y}-{m:02d} {cfmt(b[1]) if b else 'none'}" + ("" if not b else f" (prior {100*b[2]:+.1f}% on {b[3]:.0f})") for (y, m), b in pk))
            if nm.startswith("N2"): tee(f"GRID12|NEST {sn} N2 months choosing a gated cell: {sum(1 for _, b in pk if b and b[1][2] != 0)}/{sum(1 for _, b in pk if b)}")
        n3 = {c: v for c, v in gated.items() if c[2] == 10 and c[3] == .6}
        if n3:
            Pn3, Sn3, pk3 = nested(n3, n, G); picks_all["N3 fixed tr10>=.6"] = (Pn3, Sn3); tee(X.mline(f"GRID12|NEST {sn} N3 fixed tr10>=.6 (T,RK chosen nested)", Pn3, Sn3))
            tee(f"GRID12|NEST {sn} N3 picks: " + "; ".join(f"{y}-{m:02d} {cfmt(b[1]) if b else 'none'}" for (y, m), b in pk3))
        for nm_, (Pm, Sm) in picks_all.items():
            tee(f"GRID12|MONTHLY {sn} {nm_}: " + "; ".join(f"{y}-{m:02d} {Sm[[i for i, d in enumerate(G) if (d.year, d.month) == (y, m)]].sum():.0f} slips {roi(Pm, Sm, np.array([(d.year, d.month) == (y, m) for d in G])):+.1f}%" for (y, m) in sorted(set((d.year, d.month) for d in G if d >= D('2026-03-01')))))
        P0, S0 = picks_all["N0 ungated"]
        for nm in [k for k in ("N1 gated", "N2 gated+ungated", "N3 fixed tr10>=.6") if k in picks_all]:
            P1, S1 = picks_all[nm]; tee(f"GRID12|NEST {sn} {nm} minus N0 (IS days, paired day-block bootstrap): {R9.pf(R9.pair_days(P0, S0, P1, S1, is_ & ((S0 > 0) | (S1 > 0))))}")
            tee(f"GRID12|NEST {sn} {nm} minus N0 on extended HO 12-10..12-21: {pf2(pbs(P0, S0, P1, S1, hox & ((S0 > 0) | (S1 > 0)), 2))}; strict HO 12-13..12-21: {pf2(pbs(P0, S0, P1, S1, ho13 & ((S0 > 0) | (S1 > 0)), 2))}")
        if sn == STR[0][0] and rr:
            Pr, Sr = list(rr.values())[0][10]; tee(X.mline(f"GRID12|REF fixed production builder {sn} T.545 RK3 n10 c5", Pr, Sr))
            P1, S1 = picks_all["N1 gated"]; tee(f"GRID12|NEST {sn} N1 minus fixed production builder (IS): {R9.pf(R9.pair_days(Pr, Sr, P1, S1, is_ & ((Sr > 0) | (S1 > 0))))}")
        # ex-post best cells (in-sample, for reference only)
        L = []
        for c, o in gated.items():
            Pg, Sg = o[n]; Pb, Sb = base[(c[0], c[1], 0, 0.0)][n]
            if Sg[is_].sum() < 150: continue
            L.append(((Pg - Pb)[is_].mean(), c))
        for g_, c in sorted(L, reverse=True)[:6]:
            Pg, Sg = gated[c][n]; Pb, Sb = base[(c[0], c[1], 0, 0.0)][n]; tee(X.mline(f"GRID12|TOPGAIN {sn} {cfmt(c)} (du/day vs same ungated {g_:+.3f})", Pg, Sg)); tee(X.mline(f"GRID12|TOPGAIN {sn} {cfmt((c[0], c[1], 0, 0))} (same cell ungated)", Pb, Sb))
        # lead cell + extended hold-out + risk metrics
        for (T, RK, w, th) in ((.535, 7, 10, .6), (.545, 3, 10, .6), (.535, 5, 10, .6), (.545, 5, 10, .6)):
            if (T, RK, w, th) not in gated: continue
            Pg, Sg = gated[(T, RK, w, th)][n]; Pb, Sb = base[(T, RK, 0, 0.0)][n]
            tee(X.mline(f"GRID12|LEAD {sn} T{T} RK{RK} tr10>=.6 n{n}", Pg, Sg)); tee(X.mline(f"GRID12|LEAD {sn} T{T} RK{RK} builder n{n}", Pb, Sb))
            for nm, mk in (("ext HO 12-10..12-21", hox), ("strict HO 12-13..12-21", ho13)):
                bd = lambda P_, S_: f"{S_[mk].sum():.0f} slips {int(((S_ > 0) & mk).sum())}d {P_[mk].sum():+.1f}u ROI {roi(P_, S_, mk):+.1f}"
                tee(f"GRID12|LEADHO {sn} T{T} RK{RK} {nm}: gate {bd(Pg, Sg)} | builder {bd(Pb, Sb)} | paired {pf2(pbs(Pb, Sb, Pg, Sg, mk & ((Sb > 0) | (Sg > 0)), 2))}")
        for (T, RK, w, th) in ((.535, 7, 10, .6),):
            if (T, RK, w, th) in gated:
                for n2 in (30,):
                    if n2 in gated[(T, RK, w, th)]:
                        Pg, Sg = gated[(T, RK, w, th)][n2]; Pb, Sb = base[(T, RK, 0, 0.0)][n2]; tee(X.mline(f"GRID12|LEAD {sn} T{T} RK{RK} tr10>=.6 n{n2}", Pg, Sg)); tee(X.mline(f"GRID12|LEAD {sn} T{T} RK{RK} builder n{n2}", Pb, Sb))
    # ---------------- placebo: shuffle every trailing feature within (month, bucket), rerun the whole gated grid and the nested choice
    realst = {}
    for sn, n in STR:
        base = {c: v for c, v in C[sn].items() if c[2] == 0}; gated = {c: v for c, v in C[sn].items() if c[2] != 0}
        P0, S0, _ = nested(base, n, G); P1, S1, _ = nested(gated, n, G); lead = (.535, 7, 10, .6)
        eff = np.mean([(o[n][0] - base[(c[0], c[1], 0, 0.0)][n][0])[is_].mean() for c, o in gated.items() if c[2] == 10 and c[3] == .6])
        realst[sn] = dict(gain=float((P1 - P0)[is_].mean()), roi1=roi(P1, S1, is_ & (S1 > 0)), roi0=roi(P0, S0, is_ & (S0 > 0)), eff=float(eff),
                          lead=float((gated[lead][n][0] - base[lead[:2] + (0, 0.0)][n][0])[is_].mean()) if lead in gated else float("nan"))
        tee(f"GRID12|PLACEBO real {sn}: nested gated ROI {realst[sn]['roi1']:+.1f} vs nested ungated {realst[sn]['roi0']:+.1f}; nested du/day gain {realst[sn]['gain']:+.3f}; mean tr10>=.6 effect over cells {realst[sn]['eff']:+.3f}; lead-cell effect {realst[sn]['lead']:+.3f}")
    ORIG = {w: np.array([l[f"tr{w}"] for l in legs]) for w in WS}; n_ = len(legs); bm = {}; Bq = np.array([bm.setdefault(l["b"], len(bm)) for l in legs]); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); g = mon * 1000 + Bq
    o1 = np.lexsort((np.arange(n_), g)); gtasks = [t for t in tasks if t[6]]; pl = []
    for seed in range(NPL):
        rng = np.random.default_rng(1000 + seed); o2 = np.lexsort((rng.random(n_), g))
        for w in WS:
            new = np.empty(n_); new[o1] = ORIG[w][o2]
            for l, v in zip(legs, new): l[f"tr{w}"] = float(v)
        S.PC.clear(); X.PCX.clear(); pr = X.prun(gtasks); Cp = collect(pr); st = {}
        for sn, n in STR:
            base = {c: v for c, v in C[sn].items() if c[2] == 0}; gated = Cp[sn]; P0, S0, _ = nested(base, n, G); P1, S1, _ = nested(gated, n, G); lead = (.535, 7, 10, .6)
            eff = np.mean([(o[n][0] - base[(c[0], c[1], 0, 0.0)][n][0])[is_].mean() for c, o in gated.items() if c[2] == 10 and c[3] == .6])
            st[sn] = dict(gain=float((P1 - P0)[is_].mean()), roi1=roi(P1, S1, is_ & (S1 > 0)), eff=float(eff), lead=float((gated[lead][n][0] - base[lead[:2] + (0, 0.0)][n][0])[is_].mean()) if lead in gated else float("nan"))
            tee(f"GRID12|PLACEBO seed {seed} {sn}: nested gated ROI {st[sn]['roi1']:+.1f} gain {st[sn]['gain']:+.3f} eff(tr10>=.6) {st[sn]['eff']:+.3f} lead {st[sn]['lead']:+.3f}")
        pl.append(st)
    for w in WS:
        for l, v in zip(legs, ORIG[w]): l[f"tr{w}"] = float(v)
    S.PC.clear(); X.PCX.clear()
    for sn, n in STR:
        for k, lab in (("gain", "nested du/day gain over N0"), ("roi1", "nested gated ROI"), ("eff", "mean tr10>=.6 effect over cells"), ("lead", "lead-cell effect")):
            arr = np.array([p[sn][k] for p in pl]); rv = realst[sn][k]
            tee(f"GRID12|PLACEBO {sn} {lab}: real {rv:+.3f} | placebo mean {np.nanmean(arr):+.3f} sd {np.nanstd(arr):.3f} max {np.nanmax(arr):+.3f} | real exceeds {100*np.mean(arr < rv):.0f}% of {len(arr)}")


def main():
    conn, raw, lines, ppraw = setup12(); tee(f"START12|APP {APPN} modes {MODES} QUAL {QUAL} procs {X.PROCS} NPL {NPL}")
    for m in MODES:
        t1 = time.time()
        if m == "DETQ": mode_detq(conn, raw, lines, ppraw)
        elif m == "DET": mode_det(conn, raw, lines, ppraw)
        elif m == "DETO": mode_deto(conn, raw, lines, ppraw)
        elif m == "GRID12": mode_grid12(conn, raw, lines, ppraw)
        tee(f"{m}|DONE {time.time()-t1:.0f}s")
    tee(f"ALL12|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
