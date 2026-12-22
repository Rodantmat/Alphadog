"""Round 4 part b: honest walk-forward (monthly refit on prior legs only) fitted demote rules for new-idea features (group A) and referee-crew
features (group B), random-feature placebos through the identical pipeline, layering with S1 and nested monthly rule selection."""
import os, collections, random
import numpy as np
import research_factors2 as f2, research_factors3 as f3
from research_factors2 import blk, summarize
P = f2.print; NPLAC = int(os.environ.get("NPLAC", "20"))
GA = ["rest", "seq", "tz", "alt", "load", "ret", "role", "mintr", "form", "home", "oppdef", "pace", "blow", "restr", "role2", "chg", "gt", "spr", "tt", "gtspr", "tb", "fav", "role_fav", "role_tot", "opp_b2b", "radv"]
GB = ["r_pf", "r_fta", "r_res", "r_pace", "refpf", "reffta"]
FAMS = ["pts", "reb", "ast", "tpm", "ra", "oth"]; NB = 16

def build_mat(legs, feats):
    M = -np.ones((len(legs), len(feats)), int); vocab = [{} for _ in feats]
    for i, l in enumerate(legs):
        fe = l["fe"]
        for j, f in enumerate(feats):
            b = fe.get(f)
            if b is not None: M[i, j] = vocab[j].setdefault(b, len(vocab[j]))
    return M, vocab

def wf_flags(side, fam, res, od, M, months, minn=250, thr=-0.015):
    N, K = M.shape; valid = M >= 0; Mc = np.where(valid, M, 0)
    cell = ((side[:, None] * len(FAMS) + fam[:, None]) * K + np.arange(K)[None, :]) * NB + Mc; ncell = 2 * len(FAMS) * K * NB
    flags = np.zeros(N, bool); mo = np.array([d.replace(day=1).toordinal() for d in od_dates(od)]) if False else None
    return flags, cell, valid, ncell

def od_dates(od): return od

def fit_wf(legs_ord, month_ord, side, fam, res, M, months, minn=250, thr=-0.015, need=1):
    N, K = M.shape; valid = M >= 0; Mc = np.where(valid, M, 0)
    cell = ((side[:, None] * len(FAMS) + fam[:, None]) * K + np.arange(K)[None, :]) * NB + Mc; ncell = 2 * len(FAMS) * K * NB
    resb = np.broadcast_to(res[:, None], M.shape); flags = np.zeros(N, bool)
    for ms in months:
        mso = ms.toordinal(); pm = (legs_ord < mso)[:, None] & valid
        n = np.bincount(cell[pm], minlength=ncell); s = np.bincount(cell[pm], weights=resb[pm], minlength=ncell)
        fl = (n >= minn) & (s / np.maximum(n, 1) <= thr)
        idx = np.where(month_ord == mso)[0]
        if len(idx): flags[idx] = (fl[cell[idx]] & valid[idx]).sum(1) >= need
    return flags

def mode_t3(legs, conn, m):
    rng = np.random.default_rng(77)
    from research_factors3 import months_of
    months = months_of(legs)
    FT = float(os.environ.get("FTHR", "-0.015")); FM = int(os.environ.get("FMINN", "250")); FN = int(os.environ.get("FNEED", "1"))
    P(f"INFO4|WF fit params thr={FT} minn={FM} need>={FN} cells", flush=True)
    side = np.array([0 if l["side"] == "Over" else 1 for l in legs]); fam = np.array([FAMS.index(m.FAM(l["prop"])) for l in legs])
    res = np.array([l["res"] for l in legs]); lo = np.array([l["d"].toordinal() for l in legs]); mo = np.array([l["d"].replace(day=1).toordinal() for l in legs])
    test = lo >= f3.TEST_FROM.toordinal()
    cfgs = {n: m.Cfg(legs, n) for n in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(",")}
    for C in cfgs.values(): m.with_tot(C.legs, "tot")
    FL = {}   # (group, 'real'|seed) -> flags array
    for grp, feats in (("A_ideas", GA), ("B_refs", GB)):
        M, vocab = build_mat(legs, feats); valid = M >= 0
        P(f"INFO4|{grp}|features={len(feats)}|coverage=" + ",".join(f"{f}:{valid[:, j].mean():.2f}" for j, f in enumerate(feats)), flush=True)
        fr = fit_wf(lo, mo, side, fam, res, M, months, FM, FT, FN); FL[(grp, "real")] = fr
        K_ = M.shape[1]; Mc = np.where(valid, M, 0); cellx = ((side[:, None] * len(FAMS) + fam[:, None]) * K_ + np.arange(K_)[None, :]) * NB + Mc; nc = 2 * len(FAMS) * K_ * NB
        seas = np.array([blk(l["d"]) for l in legs]); rb = np.broadcast_to(res[:, None], M.shape)
        def cs(mask):
            mm_ = mask[:, None] & valid; return np.bincount(cellx[mm_], minlength=nc), np.bincount(cellx[mm_], weights=rb[mm_], minlength=nc)
        nA, sA = cs(np.ones(len(legs), bool)); n1, s1_ = cs(seas == 1); n2, s2_ = cs(seas == 2)
        inv = [{v: k for k, v in vc.items()} for vc in vocab]; rows_ = []
        for c in np.where((nA >= FM) & (sA / np.maximum(nA, 1) <= FT))[0]:
            bn = c % NB; r_ = c // NB; j = r_ % K_; r_ //= K_; fm_ = r_ % len(FAMS); sd_ = r_ // len(FAMS)
            rows_.append((nA[c], f"{'Over' if sd_ == 0 else 'Under'}|{FAMS[fm_]}|{feats[j]}={inv[j].get(bn)}|n={nA[c]} res={100*sA[c]/nA[c]:+.2f}pt|25/26 n={n1[c]} {100*s1_[c]/max(1,n1[c]):+.2f}|26/27 n={n2[c]} {100*s2_[c]/max(1,n2[c]):+.2f}"))
        P(f"CELLS4|{grp}|cells flagged on all data (descriptive, in-sample): {len(rows_)}", flush=True)
        for _, t in sorted(rows_, reverse=True)[:int(os.environ.get('NCELL', '25'))]: P(f"CELL4|{grp}|{t}", flush=True)
        stat = lambda fl: (res[fl & test].mean() * 100 if (fl & test).sum() else 0.0, (fl & test).sum())
        sr = stat(fr); sp = []
        for s in range(NPLAC):
            r2 = np.random.default_rng(900 + s); R = r2.integers(0, 3, M.shape); R[~valid] = -1
            fp = fit_wf(lo, mo, side, fam, res, R, months, FM, FT, FN); FL[(grp, s)] = fp; sp.append(stat(fp))
        spa = np.array(sp)
        P(f"LEGWF4|{grp}|flagged test legs n={sr[1]} ({100*sr[1]/test.sum():.1f}%) mean centred resid {sr[0]:+.2f}pt|placebo mean resid {spa[:,0].mean():+.2f} (p10 {np.percentile(spa[:,0],10):+.2f}) n mean {spa[:,1].mean():.0f}|real below {100*(spa[:,0] > sr[0]).mean():.0f}% of placebos", flush=True)
        for nm, C in cfgs.items():
            idmap = {id(l): i for i, l in enumerate(legs)}
            def mk(arr): return {id(l): bool(arr[idmap[id(l)]]) for l in C.legs}
            fl = mk(fr); dda, cnta = C.run(adj=lambda l: 10.0 if fl[id(l)] else 0.0); dl = C.delta(dda, cnta); lo_, hi_ = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng)
            pds = np.array([C.delta(*C.run(adj=(lambda l, f=mk(FL[(grp, s)]): 10.0 if f[id(l)] else 0.0))) for s in range(NPLAC)])
            P(f"WFSLIP4|{grp}|{nm}|demote|ADJ {summarize(dda, cnta)}|d 25/26 {dl[0]:+.1f} 26/27 {dl[1]:+.1f} all {dl[2]:+.1f}|plc all mean {pds[:,2].mean():+.1f} p90 {np.percentile(pds[:,2],90):+.1f} beat {100*(pds[:,2]<dl[2]).mean():.0f}%|plc 26/27 mean {pds[:,1].mean():+.1f} p90 {np.percentile(pds[:,1],90):+.1f}|CI all [{lo_:+.1f},{hi_:+.1f}]", flush=True)
    apriori(legs, cfgs, m)
    # ---------- layering + nested selection (at most 2 rules combined)
    idmap = {id(l): i for i, l in enumerate(legs)}
    for nm, C in cfgs.items():
        L = C.legs; ix = np.array([idmap[id(l)] for l in L])
        s1 = np.array([(l["side"] == "Under" and l["tot"] is not None and l["tot"] > 232.5) for l in L])
        s2 = np.array([(l["side"] == "Under" and l["tot"] is not None and l["sp"] is not None and l["tot"] > 232.5 and abs(l["sp"]) >= 9) for l in L])
        def runflag(f):
            d = {id(l): bool(x) for l, x in zip(L, f)}; return C.run(adj=lambda l: 10.0 if d[id(l)] else 0.0)
        def cands(a, b, s1_, s2_):
            return {"base": (C.ddb, C.cntb), "S1": runflag(s1_), "S2": runflag(s2_), "A": runflag(a), "B": runflag(b), "S1|A": runflag(s1_ | a), "S1|B": runflag(s1_ | b)}
        real = cands(FL[("A_ideas", "real")][ix], FL[("B_refs", "real")][ix], s1, s2)
        dS1 = C.delta(*real["S1"])
        for k, (dd, cn) in real.items():
            dl = C.delta(dd, cn)
            P(f"LAYER4|{nm}|{k}|{summarize(dd, cn)}|d 25/26 {dl[0]:+.1f} 26/27 {dl[1]:+.1f} all {dl[2]:+.1f}", flush=True)
        for X in ("A", "B"):
            dX = C.delta(*real[X]); dU = C.delta(*real["S1|" + X]); inter = dU[2] - dS1[2] - dX[2]
            pl = []
            for s in range(NPLAC):
                f = FL[("A_ideas" if X == "A" else "B_refs", s)][ix]; pl.append(C.delta(*runflag(s1 | f))[2] - dS1[2])
            pl = np.array(pl)
            P(f"INTER4|{nm}|S1+{X}|incremental over S1 all {dU[2]-dS1[2]:+.1f} (25/26 {dU[0]-dS1[0]:+.1f}, 26/27 {dU[1]-dS1[1]:+.1f})|interaction {inter:+.1f}|placebo-X incremental mean {pl.mean():+.1f} p90 {np.percentile(pl,90):+.1f} beat {100*(pl<dU[2]-dS1[2]).mean():.0f}%", flush=True)
        # nested monthly selection
        def nested(cd):
            ms_ = sorted({d.replace(day=1) for d in C.ddb}); ms_ = [x for x in ms_ if x >= f3.TEST_FROM]
            msum = {k: {x: sum(v for d, v in dd.items() if d.replace(day=1) == x) for x in ms_} for k, (dd, cn) in cd.items()}
            ddp = collections.defaultdict(float); cnp = collections.defaultdict(int); picks = []
            for i, x in enumerate(ms_):
                if i == 0: pick = "base"
                else:
                    sc = {k: sum(msum[k][y] for y in ms_[:i]) for k in cd}; pick = max(cd, key=lambda k: (sc[k], k == "base"))
                picks.append(pick); dd, cn = cd[pick]
                for d in dd:
                    if d.replace(day=1) == x: ddp[d] += dd[d]; cnp[d] += cn[d]
            return ddp, cnp, picks
        ddp, cnp, picks = nested(real); dn = C.delta(ddp, cnp)
        pn = []
        for s in range(NPLAC):
            rr = np.random.default_rng(300 + s); 
            el = np.array([l["side"] == "Under" and l["tot"] is not None for l in L])
            def rnd(f): return el & (rr.random(len(f)) < f[el].mean())
            s1p = rnd(s1); s2p = rnd(s2)
            cd = cands(FL[("A_ideas", s)][ix], FL[("B_refs", s)][ix], s1p, s2p)
            a, b, _ = nested(cd); pn.append(C.delta(a, b)[2])
        pn = np.array(pn)
        P(f"NEST4|{nm}|monthly rule selection from {{base,S1,S2,A,B,S1|A,S1|B}} using prior months only|picks {','.join(picks)}|{summarize(ddp, cnp)}|d 25/26 {dn[0]:+.1f} 26/27 {dn[1]:+.1f} all {dn[2]:+.1f}|placebo-candidates nested all mean {pn.mean():+.1f} p90 {np.percentile(pn,90):+.1f} beat {100*(pn<dn[2]).mean():.0f}%", flush=True)

def mode_t5(legs, conn, m): mode_t3(legs, conn, m)


def apriori(legs, cfgs, m):
    rng = np.random.default_rng(55)
    # leg-level referee cells (centred residual, pt)
    S = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        fm = m.FAM(l["prop"])
        for f in GB[:4]:
            b = l["fe"].get(f)
            if b is not None:
                a = S[(l["side"], fm, f, b, l["blk"])]; a[0] += 1; a[1] += l["res"]
    for k in sorted(S):
        if k[4] == 1:
            a1 = S[k]; a2 = S.get(k[:4] + (2,), [0, 0.0])
            if a1[0] >= 300 and a2[0] >= 60:
                P(f"REFCELL4|{k[0]}|{k[1]}|{k[2]}={k[3]}|25/26 n={a1[0]} {100*a1[1]/a1[0]:+.2f}pt|26/27 n={a2[0]} {100*a2[1]/max(1,a2[0]):+.2f}pt", flush=True)
    F = lambda l, f: l["fe"].get(f)
    pts = lambda l: l["prop"] in m.PTS
    def R(name, pop, flag):
        for nm, C in cfgs.items(): m.rule_test(C, name, (lambda l: bool(pop(l)) and bool(flag(l))), pop, ("demote",), rng=rng)
    # referee a-priori (direction from foul/pace logic, no fitting)
    R("REF Under pts & crew pf HIGH", lambda l: l["side"] == "Under" and pts(l) and F(l, "r_pf") is not None, lambda l: F(l, "r_pf") == "high")
    R("REF Over pts & crew pf LOW", lambda l: l["side"] == "Over" and pts(l) and F(l, "r_pf") is not None, lambda l: F(l, "r_pf") == "low")
    R("REF Over pts & crew fta LOW", lambda l: l["side"] == "Over" and pts(l) and F(l, "r_fta") is not None, lambda l: F(l, "r_fta") == "low")
    R("REF Under pts & crew fta HIGH", lambda l: l["side"] == "Under" and pts(l) and F(l, "r_fta") is not None, lambda l: F(l, "r_fta") == "high")
    R("REF Over any & crew pace LOW", lambda l: l["side"] == "Over" and F(l, "r_pace") is not None, lambda l: F(l, "r_pace") == "low")
    R("REF Under any & crew pace HIGH", lambda l: l["side"] == "Under" and F(l, "r_pace") is not None, lambda l: F(l, "r_pace") == "high")
    R("REF Over any & crew total-vs-line LOW", lambda l: l["side"] == "Over" and F(l, "r_res") is not None, lambda l: F(l, "r_res") == "low")
    R("REF Under any & crew total-vs-line HIGH", lambda l: l["side"] == "Under" and F(l, "r_res") is not None, lambda l: F(l, "r_res") == "high")
    # sharp-heuristic ideas (blowout / minutes / fatigue / pace)
    R("IDEA Over heavy-min & |spread|>=12 (blowout starters)", lambda l: l["side"] == "Over" and F(l, "role") == "heavy" and l["sp"] is not None, lambda l: abs(l["sp"]) >= 12)
    R("IDEA Over heavy-min & own fav>=10", lambda l: l["side"] == "Over" and F(l, "role") == "heavy" and l["own"] is not None, lambda l: l["own"] <= -10)
    R("IDEA Over heavy-min & b2b & |spread|>=9", lambda l: l["side"] == "Over" and F(l, "role") == "heavy" and F(l, "rest") == "b2b" and l["sp"] is not None, lambda l: abs(l["sp"]) >= 9)
    R("IDEA Under pts-family & total>=235 (S1 pts only)", lambda l: l["side"] == "Under" and pts(l) and l["tot"] is not None, lambda l: l["tot"] >= 235)
    R("IDEA Over & total<222 (slow game)", lambda l: l["side"] == "Over" and l["tot"] is not None, lambda l: l["tot"] < 222)
    R("IDEA Over & opp on b2b? (control: expect no demote value)", lambda l: l["side"] == "Over" and F(l, "opp_b2b") is not None, lambda l: F(l, "opp_b2b") == "yes")
    R("IDEA Over & rest disadvantage (rest gap <=-2 days vs opp)", lambda l: l["side"] == "Over" and F(l, "radv") is not None, lambda l: F(l, "radv") == "dis")
    R("IDEA Under & rest advantage vs tired opp", lambda l: l["side"] == "Under" and F(l, "radv") is not None, lambda l: F(l, "radv") == "adv")
