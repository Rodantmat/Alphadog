#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 9 (front: trailings & rankings), engine nba/research_rank_r9.py, on top of research_rank_r8 -> r7 -> r6 -> r5 -> r3 -> rank_pool.
Writes only nba_research.x_rank_lines (tee) and nba_research.x_rank_r9_pool (plateau daily arrays). Reads nba_research.x_rank_r8_legs (EXT=1 redirect of legs_graded), x_rank_r8_pool (external references).
Nothing production is touched.  Pre-registration: nba/research/AGENT_RANKING_LOG_ENTRY9_PREREG.md (frozen before any R9 number).

MODES (env MODE9):  run   GRP=t1|t2|t3|t4   run the frozen candidate list of a task for SETS (UD2,UD4); every run is (qualification key q, ranking key r, fill, rule, side mask)
                    agg   GRP=...            paired CIs / reality check / hold-out / verdicts over the stored arrays
                    diag  GRP=t2|t3          leg-level diagnostics (partial information of p_hier vs p_lcb; window choice per family x side, OOS)
KEY DESIGN (task 1): qualification statistics (cell value by K-rank, rule BLD/R1/R2/BLD0) are computed from the builder key K; the leg RANK inside (side,prop,line_type) buckets, and so eligibility rank<=qb,
the cap RK and the fill sort key come from the ranking key r.  r=K reproduces the builder exactly (sanity line R9SANITY).
Env: MODE9 GRP SETS TS RKS FILLS(unused) TAG"""
import os, re, sys, math, json, collections, datetime as dt
os.environ.setdefault("MODE", "r9")
import numpy as np, pandas as pd, psycopg
import research_rank_r8 as R8
R7 = R8.R7; R6 = R8.R6; R5 = R8.R5; RP = R8.RP; tee = R8.tee; D = dt.date
TAG9 = os.environ.get("TAG", "r9"); RP.TAG = TAG9
MODE9 = os.environ.get("MODE9", "run"); GRP = os.environ.get("GRP", "t1")
HO0, HO1 = R8.HO0, R8.HO1
R2N = "W1k40n12d0.03D2s1"; R1N = "W0k40n12d0.03D2s1"
_pw9 = None


def store9(key, days, XV, C):
    global _pw9
    if _pw9 is None:
        _pw9 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw9.execute("create table if not exists nba_research.x_rank_r9_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw9.execute("delete from nba_research.x_rank_r9_pool where key=%s", (key,))
    _pw9.execute("insert into nba_research.x_rank_r9_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                 (TAG9, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))


# ====================================================================================== extra sort keys / rank-sum with a third component
X3 = [None]
_orig_rsk = R5.rav_sort_key


def rsk(E, ix, a, b, ev):
    c = X3[0]
    if c is None: return _orig_rsk(E, ix, a, b, ev)
    kv = np.zeros(E.n); dn = E.dn[ix]; o = np.argsort(dn, kind="stable"); ixs = ix[o]; dns = dn[o]
    cuts = np.r_[0, np.where(dns[1:] != dns[:-1])[0] + 1, len(ixs)]
    for u, v in zip(cuts[:-1], cuts[1:]):
        g = ixs[u:v]; ra = np.argsort(np.argsort(-a[g])); rb = np.argsort(np.argsort(-b[g])); rc = np.argsort(np.argsort(-np.where(np.isfinite(c[g]), c[g], -1e9)))
        kv[g] = -(ra + rb + rc) + 1e-6 * ev[g]
    return kv


R5.rav_sort_key = rsk


# ====================================================================================== context
class Ctx9(R7.Ctx7):
    def P2(self, rname, mname, xmask):
        b = self.b; cx = self.cx; rkey = b.RANKK[rname]; R6.DETG[0] = cx.det
        Pst = b.stats_P("R_" + rname, rkey)
        dropm = b.drop | (~xmask if xmask is not None else np.zeros(len(b.drop), bool))
        if dropm.any():
            nm = "Rpl_" + rname + ("" if mname == "ov0" else "|" + mname)
            rk2 = np.where(dropm, -1e9, rkey); Pp = cx.P(nm, rk2, "det", cx.det); return dict(Pst, rk=Pp["rk"])
        return Pst

    def resolve9(self, fill, r, Pq, rk_sel, qb, pr):
        b = self.b; E = self.E; XK = b.XK; key = b.RANKK[r]; X3[0] = None
        if fill in ("base", "rav_hand_shr"): return R7.resolve7(b, fill, r, Pq, rk_sel, qb, None, pr)
        if fill == "hp": return XK["hp"] + 1e-9 * key
        if fill == "hpe": return XK["hpe"] + 1e-9 * key
        if fill == "lcb": return XK["plx"] + 1e-6 * key
        if fill == "rav_hand_lcb": return ("rav", b.hand, XK["plx"], key)
        if fill == "rav_hand_hpe": return ("rav", b.hand, XK["hpe"], key)
        if fill == "rav_hand_tsw": return ("rav", b.hand, XK["tsw"], key)
        shr = R7.resolve7(b, "rav_hand_shr", r, Pq, rk_sel, qb, None, pr)          # ("rav", hand, shr, key)
        if fill == "rav3_hand_shr_lcb": X3[0] = XK["plx"]; return shr
        if fill == "rav3_hand_shr_tsw": X3[0] = XK["tsw"]; return shr
        if fill == "rav3_hand_shr_hpe": X3[0] = XK["hpe"]; return shr
        raise ValueError(fill)

    def run9(self, q, r, fill, rule, T, RK, size, ns, flex, lt, mname="ov0"):
        b = self.b; E = self.E; cx = self.cx; xmask = b.MASK.get(mname)
        R6.DETG[0] = cx.det
        Pq, _ = self.pst(q)
        P2 = self.P2(r, mname, xmask)
        qb = self.qbfun(q, rule, T, RK)
        sk = self.resolve9(fill, r, Pq, P2["rk"], qb, R7.parse_rule(rule))
        keep = b.keep if lt == "rl" else (b.keep & (b.df.ltp.values == "regular"))
        if xmask is not None: keep = keep & xmask
        sl = R5.fill(E, P2, qb, sk, cx.det, size, ns, RK, keep)
        X3[0] = None
        XV, X0, C = R5.settle_exact(E, sl, flex)
        return XV, X0, C, sl


# ====================================================================================== feature builders
def nf(a, fill=.5): return np.where(np.isfinite(a), a, fill)


def build_base(need):
    conn, df, b = R8.build_ud_bundle()
    E = b.E; hd = b.hd; mm = b.mm; K = hd * mm; b.RANKK["K"] = K; b.XK = {}; b.MASK = {}
    won = E.won.astype(float)
    n = len(K)
    for s in (1, 2): b.RANKK[f"Krand{s}"] = np.random.RandomState(900 + s).rand(n)
    plx = None
    if "plx" in need:
        zmed, ps, pl = R7.gl_feats(conn, b.df); plx = np.where(np.isfinite(pl), pl, hd); b.XK["plx"] = plx
        b.RANKK["Kpl3"] = K * np.exp(3.0 * (plx - .5))
        grp = pd.DataFrame({"d": b.df.d.values, "p": b.df.prop.values}).groupby(["d", "p"]).indices
        for s in (1, 2, 3):
            rng = np.random.RandomState(80 + s); sh = plx.copy()
            for ix in grp.values():
                if len(ix) > 1: sh[ix] = plx[rng.permutation(ix)]
            b.XK[f"plx_pl{s}"] = sh; b.RANKK[f"Kpl3pl{s}"] = K * np.exp(3.0 * (sh - .5))
    return conn, df, b, won, K, plx


def line_buckets(df):
    d = df.d.values; ln = df.line.values.astype(float); prop = df.prop.values; lb = np.ones(len(df), int); cut = D(2025, 12, 1)
    for p, ix in pd.Series(np.arange(len(df))).groupby(prop).indices.items():
        pre = ix[(d[ix] < cut) & np.isfinite(ln[ix])]
        if len(pre) >= 200:
            q1, q2 = np.quantile(ln[pre], [1 / 3, 2 / 3]); l = ln[ix]; lb[ix] = np.where(l <= q1, 0, np.where(l > q2, 2, 1))
    return lb


def hier_p(df, hd, won):
    """as-of monthly hierarchical EB-shrunk calibration of hd (ROI r7 'hier' form, hd instead of the replay-fitted hre): level 0 = isotonic(hd) by family x side (R7.iso_keys, refit each month on earlier legs);
    level a = residual by (family,side,line_type) shrunk k=150; level h = residual of that by (family,side,line_type,line tercile) shrunk k=150.  Everything uses legs strictly before the month."""
    hdi = R7.iso_keys(df, hd, won); fam = np.array([R7.fam_of(p) for p in df.prop.values]); side = df.side.values; ltp = df.ltp.values; lb = line_buckets(df)
    ca = pd.factorize(pd.Series(fam) + "|" + pd.Series(side) + "|" + pd.Series(ltp))[0]; ch = pd.factorize(pd.Series(fam) + "|" + pd.Series(side) + "|" + pd.Series(ltp) + "|" + pd.Series(lb.astype(str)))[0]
    res = won - hdi; d = df.d.values; mo = np.array([x.year * 12 + x.month for x in d]); out = hdi.copy(); K0 = 150.0
    dn = df.dn.values
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); tr = dn < ms; li = np.where(mo == m)[0]
        if tr.sum() < 500: continue
        na = np.bincount(ca[tr], minlength=ca.max() + 1).astype(float); sa = np.bincount(ca[tr], weights=res[tr], minlength=ca.max() + 1); da = sa / (na + K0)
        r2 = res[tr] - da[ca[tr]]; nh = np.bincount(ch[tr], minlength=ch.max() + 1).astype(float); sh = np.bincount(ch[tr], weights=r2, minlength=ch.max() + 1); dh = sh / (nh + K0)
        out[li] = hdi[li] + da[ca[li]] + dh[ch[li]]
    return np.clip(out, .02, .98), hdi


def asof_over_mask(b, rkK, nmin=300, margin=.02):
    """as-of Over drop: Over legs are removed on day d iff, over K-top-5 legs (placeable, strictly before d), n_over>=nmin & n_under>=nmin and V_over < V_under - margin (V = mean won*mm)."""
    E = b.E; over = b.df.side.values == "Over"; v = E.won * E.mm; top = (rkK <= 5) & b.keep
    di = np.searchsorted(E.days, E.dn); nd = len(E.days)
    No = np.bincount(di[top & over], minlength=nd).astype(float); Nu = np.bincount(di[top & ~over], minlength=nd).astype(float)
    So = np.bincount(di[top & over], weights=v[top & over], minlength=nd); Su = np.bincount(di[top & ~over], weights=v[top & ~over], minlength=nd)
    cNo, cNu, cSo, cSu = [np.cumsum(x) - x for x in (No, Nu, So, Su)]
    allow = ~((cNo >= nmin) & (cNu >= nmin) & (cSo / np.maximum(cNo, 1) < cSu / np.maximum(cNu, 1) - margin))
    tee(f"R9OVER|as-of Over drop active on {int((~allow[E.days >= R5.EVD0]).sum())} of {int((E.days >= R5.EVD0).sum())} eval days")
    return ~over | allow[di]


def trail_arrays(conn, b, rkK, rkmax=20):
    P, _ = RP.load_log(conn); df2 = b.df.copy(); df2["rk"] = rkK
    t0 = pd.Timestamp.now(); F = R8.trail_feats(df2, P, rkmax)
    tee(f"R9TRAIL|features rk<={rkmax} in {(pd.Timestamp.now() - t0).total_seconds():.0f}s|coverage: " + ",".join(f"{k}={np.isfinite(v[rkK <= rkmax]).mean():.2f}" for k, v in F.items()))
    return F


def window_choice(df, rkK, won, F, mode, seed=0, nmin=200):
    """as-of window choice per (family x side) cell (mode 'fam'), a single global window (mode 'glob'), or a random window per cell-month (mode 'rand').  Criterion = AUC of the trailing hit rate for won among
    K-top-5 legs strictly before the month (cell n>=nmin else global choice; before enough data: tsw).  returns chosen-signal array and the chosen-window id per leg"""
    W = ["t3", "t5", "t10", "t20", "tsw"]; n = len(df); fam = np.array([R7.fam_of(p) for p in df.prop.values]); side = df.side.values; cell = pd.factorize(pd.Series(fam) + "|" + pd.Series(side))[0]
    dn = df.dn.values; d = df.d.values; mo = np.array([x.year * 12 + x.month for x in d]); fin = np.all([np.isfinite(F[w]) for w in W], axis=0) & (rkK <= 5)
    sig = np.full(n, np.nan); wid = np.full(n, 4); rng = np.random.RandomState(500 + seed)
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); tr = fin & (dn < ms); li = np.where(mo == m)[0]
        gA = [R5.legauc(won[tr], F[w][tr]) if tr.sum() >= 500 else np.nan for w in W]; gw = int(np.nanargmax(gA)) if np.isfinite(gA).any() else 4
        if mode == "glob": wid[li] = gw
        else:
            for c in np.unique(cell[li]):
                mt = tr & (cell == c); lc = li[cell[li] == c]
                if mode == "rand": wid[lc] = rng.randint(0, 5); continue
                if mt.sum() >= nmin:
                    a = [R5.legauc(won[mt], F[w][mt]) for w in W]; wid[lc] = int(np.nanargmax(a)) if np.isfinite(a).any() else gw
                else: wid[lc] = gw
        for j, w in enumerate(W):
            sel = li[wid[li] == j]; sig[sel] = F[w][sel]
    return sig, wid


# ====================================================================================== candidate lists (frozen in the pre-registration)
def S(label, q, r, fill, rule="BLD", m="ov0", role="cand"): return dict(label=label, q=q, r=r, fill=fill, rule=rule, m=m, role=role)


def specs_for(grp):
    out = []
    # references / comparators common to every group
    out += [S("K|K|base|BLD", "K", "K", "base", role="refB"), S("K|K|rav|BLD", "K", "K", "rav_hand_shr", role="refR" if grp != "t1k" else "cand")]
    if grp == "t1":
        for fl in ("base", "rav_hand_shr"):
            f = "base" if fl == "base" else "rav"
            if fl == "rav_hand_shr": pass
            out += [S(f"K|K|{f}|{R2N}", "K", "K", fl, R2N, role="comp"), S(f"K|K|{f}|{R1N}", "K", "K", fl, R1N, role="comp"), S(f"K|K|{f}|BLD0", "K", "K", fl, "BLD0", role="comp")]
            for rn, rule in (("BLD", "BLD"), ("R2", R2N), ("R1", R1N), ("BLD0", "BLD0")):
                out.append(S(f"qK|rKpl3|{f}|{rn}", "K", "Kpl3", fl, rule, role="cand"))
            for pk in ("Kpl3pl1", "Kpl3pl2", "Kpl3pl3", "Krand1", "Krand2"):
                out.append(S(f"qK|r{pk}|{f}|BLD", "K", pk, fl, "BLD", role="placebo"))
            out.append(S(f"qKpl3|rKpl3|{f}|BLD", "Kpl3", "Kpl3", fl, "BLD", role="comp"))      # r8 starvation reference (recomputed)
    elif grp == "t1k":      # POST-HOC re-roling of the K-rank rule/fill variants (all already stored by t1) as one candidate family, for an honest multiplicity count (7 candidates vs live builder-base)
        for f, fl in (("base", "base"), ("rav", "rav_hand_shr")):
            for rule in (R2N, R1N, "BLD0"):
                out.append(S(f"K|K|{f}|{rule}", "K", "K", fl, rule, role="cand"))
    elif grp == "t2":
        for mk in ("ov0", "ovA", "ovS"):
            tg = "" if mk == "ov0" else "|" + mk
            if mk != "ov0":
                out += [S(f"K|K|base|BLD{tg}", "K", "K", "base", m=mk, role="comp"), S(f"K|K|rav|BLD{tg}", "K", "K", "rav_hand_shr", m=mk, role="comp")]
            out += [S(f"qK|rKpl3|base|BLD{tg}", "K", "Kpl3", "base", m=mk, role="comp" if mk == "ov0" else "cand"), S(f"qK|rKpl3|rav|BLD{tg}", "K", "Kpl3", "rav_hand_shr", m=mk, role="comp" if mk == "ov0" else "cand")]
            out += [S(f"qK|rK|hp|BLD{tg}", "K", "K", "hp", m=mk), S(f"qK|rK|hpe|BLD{tg}", "K", "K", "hpe", m=mk),
                    S(f"qK|rKhp|base|BLD{tg}", "K", "Khp", "base", m=mk), S(f"qK|rKpl3|hpe|BLD{tg}", "K", "Kpl3", "hpe", m=mk),
                    S(f"qK|rKhppl3|base|BLD{tg}", "K", "Khppl3", "base", m=mk), S(f"qK|rKpl3|rav_hand_hpe|BLD{tg}", "K", "Kpl3", "rav_hand_hpe", m=mk)]
        for pk in ("Khppl3pl1", "Khppl3pl2"):
            out.append(S(f"qK|r{pk}|base|BLD|ovA", "K", pk, "base", m="ovA", role="placebo"))
        out.append(S("qK|rKpl3pl1|hpe|BLD|ovA", "K", "Kpl3pl1", "hpe", m="ovA", role="placebo"))
    elif grp == "t3":
        keys = ["Kt3", "Kt5", "Kt10", "Kt20", "Ktsw", "Ktglob", "Ktfam"]
        for fl, f in (("base", "base"), ("rav_hand_shr", "rav")):
            out.append(S(f"qK|rKpl3|{f}|BLD", "K", "Kpl3", fl, role="comp"))
            for k in keys: out.append(S(f"qK|r{k}|{f}|BLD", "K", k, fl))
            for k in ("Ktrand1", "Ktrand2"): out.append(S(f"qK|r{k}|{f}|BLD", "K", k, fl, role="placebo"))
    elif grp == "t4":
        for rn in ("K", "Kpl3"):
            for fl in ("lcb", "rav_hand_lcb", "rav3_hand_shr_lcb", "rav_hand_tsw", "rav3_hand_shr_tsw"):
                out.append(S(f"qK|r{rn}|{fl}|BLD", "K", rn, fl))
        out += [S("qK|rKpl3|base|BLD", "K", "Kpl3", "base", role="comp"), S("qK|rKpl3|rav|BLD", "K", "Kpl3", "rav_hand_shr", role="comp")]
    seen = set(); res = []
    for s in out:
        if s["label"] not in seen: seen.add(s["label"]); res.append(s)
    return res


def pairs_for(grp):
    P = []
    if grp == "t1":
        for f in ("base", "rav"):
            P += [(f"qK|rKpl3|{f}|BLD", f"qKpl3|rKpl3|{f}|BLD", "fix starvation: qualify K rank Kpl3 vs qualify+rank Kpl3"), (f"qK|rKpl3|{f}|BLD", f"K|K|{f}|BLD", "Kpl3 rank vs K rank, rule BLD"),
                  (f"qK|rKpl3|{f}|R2", f"K|K|{f}|{R2N}", "Kpl3 rank vs K rank, rule R2"), (f"qK|rKpl3|{f}|R1", f"K|K|{f}|{R1N}", "Kpl3 rank vs K rank, rule R1"),
                  (f"qK|rKpl3|{f}|BLD0", f"K|K|{f}|BLD0", "Kpl3 rank vs K rank, rule BLD0"), (f"qK|rKpl3|{f}|R2", "EXT:R2+Kpl3|" + f, "qualify-on-K vs r8 R2+Kpl3 (q=r=Kpl3)"),
                  (f"qK|rKpl3|{f}|BLD", f"K|K|{f}|{R2N}", "BLD+Kpl3 rank vs R2 K")]
    elif grp == "t1k":
        P += [(f"K|K|rav|{R2N}", "K|K|rav|BLD", "R2 vs BLD, rav fill (same fill)"), (f"K|K|rav|{R1N}", "K|K|rav|BLD", "R1 vs BLD, rav fill"), (f"K|K|rav|BLD0", "K|K|rav|BLD", "BLD0 vs BLD, rav fill"),
              (f"K|K|base|{R2N}", "K|K|base|BLD", "R2 vs BLD, base fill"), (f"K|K|base|{R1N}", "K|K|base|BLD", "R1 vs BLD, base fill"), (f"K|K|rav|{R2N}", f"K|K|base|{R2N}", "rav vs base fill under R2")]
    elif grp == "t2":
        for mk in ("ov0", "ovA", "ovS"):
            tg = "" if mk == "ov0" else "|" + mk
            P += [(f"qK|rKhppl3|base|BLD{tg}", f"qK|rKhp|base|BLD{tg}", f"[{mk}] does lcb tilt add to hier (rank)"), (f"qK|rKpl3|hpe|BLD{tg}", f"qK|rK|hpe|BLD{tg}", f"[{mk}] does Kpl3 rank add to hier fill"),
                  (f"qK|rKhp|base|BLD{tg}", f"qK|rKpl3|base|BLD{tg}", f"[{mk}] hier rank vs lcb rank (same info?)"), (f"qK|rKhppl3|base|BLD{tg}", f"qK|rKpl3|base|BLD{tg}", f"[{mk}] hier+lcb vs lcb rank"),
                  (f"qK|rKpl3|rav_hand_hpe|BLD{tg}", f"qK|rKpl3|rav|BLD{tg}", f"[{mk}] hier in rav (replaces shr) vs rav")]
        P += [("qK|rKpl3|base|BLD|ovA", "qK|rKpl3|base|BLD", "as-of Over drop on Kpl3 base"), ("qK|rKpl3|rav|BLD|ovA", "qK|rKpl3|rav|BLD", "as-of Over drop on Kpl3 rav"), ("K|K|base|BLD|ovA", "K|K|base|BLD", "as-of Over drop on builder"),
              ("qK|rKpl3|base|BLD|ovA", "qK|rKpl3|base|BLD|ovS", "as-of vs static Under-only (hindsight)"), ("qK|rKhppl3|base|BLD|ovA", "K|K|base|BLD|ovA", "hier+lcb+ovA vs builder+ovA")]
    elif grp == "t3":
        for f in ("base", "rav"):
            P += [(f"qK|rKtfam|{f}|BLD", f"qK|rKtglob|{f}|BLD", "per-family window vs as-of global window"), (f"qK|rKtfam|{f}|BLD", f"qK|rKtsw|{f}|BLD", "per-family window vs fixed tsw"),
                  (f"qK|rKtglob|{f}|BLD", f"qK|rKtsw|{f}|BLD", "as-of global window vs fixed tsw"), (f"qK|rKtfam|{f}|BLD", f"qK|rKtrand1|{f}|BLD", "per-family vs random window (placebo 1)"),
                  (f"qK|rKtfam|{f}|BLD", f"qK|rKtrand2|{f}|BLD", "per-family vs random window (placebo 2)"), (f"qK|rKtfam|{f}|BLD", f"qK|rKpl3|{f}|BLD", "per-family trailing tilt vs Kpl3 tilt")]
            P += [(f"qK|rKt{w}|{f}|BLD", f"K|K|{f}|BLD", f"fixed window {w} tilt vs K") for w in ("3", "5", "10", "20", "sw")]
    elif grp == "t4":
        for rn, base in (("K", "K|K"), ("Kpl3", "qK|rKpl3")):
            for fl in ("lcb", "rav_hand_lcb", "rav3_hand_shr_lcb", "rav_hand_tsw", "rav3_hand_shr_tsw"):
                P += [(f"qK|r{rn}|{fl}|BLD", f"{base}|base|BLD", f"fill {fl} vs base sort (rank {rn})"), (f"qK|r{rn}|{fl}|BLD", f"{base}|rav|BLD", f"fill {fl} vs rav_hand_shr (rank {rn})")]
    return P


def real_of(lab):
    for pk, real in (("Khppl3pl1", "Khppl3"), ("Khppl3pl2", "Khppl3"), ("Kpl3pl1", "Kpl3"), ("Kpl3pl2", "Kpl3"), ("Kpl3pl3", "Kpl3"), ("Krand1", "Kpl3"), ("Krand2", "Kpl3"), ("Ktrand1", "Ktfam"), ("Ktrand2", "Ktfam")):
        if "|r" + pk + "|" in lab: return lab.replace("|r" + pk + "|", "|r" + real + "|")
    return None


def need_for(grp):
    return {"t1": {"plx"}, "t2": {"plx", "hier"}, "t3": {"plx", "trail"}, "t4": {"plx", "trail"}}[grp]


def prepare(grp):
    need = need_for(grp)
    conn, df, b, won, K, plx = build_base(need)
    c9 = Ctx9(b); rkK = c9.pst("K")[0]["rk"]; hd = b.hd; mm = b.mm
    b.MASK["ov0"] = None
    if "hier" in need:
        php, hdi = hier_p(b.df, hd, won); b.XK["hp"] = php; b.XK["hpe"] = php * mm
        b.RANKK["Khp"] = php * mm; b.RANKK["Khppl3"] = php * mm * np.exp(3.0 * (plx - .5))
        for s in (1, 2): b.RANKK[f"Khppl3pl{s}"] = php * mm * np.exp(3.0 * (b.XK[f"plx_pl{s}"] - .5))
        b.MASK["ovA"] = asof_over_mask(b, rkK); b.MASK["ovS"] = (b.df.side.values == "Under")
        tee(f"R9HIER|p_hier vs hd: mean|diff|={np.mean(np.abs(php - hd)):.4f} corr={np.corrcoef(php, hd)[0, 1]:.4f}; corr(p_hier,p_lcb)={np.corrcoef(php, plx)[0, 1]:.4f}")
    if "trail" in need:
        F = trail_arrays(conn, b, rkK, 20); b.F = F
        tsw = F["tsw"]; b.XK["tsw"] = nf(tsw, .5) + 0.0
        for w in ("t3", "t5", "t10", "t20", "tsw"): b.RANKK["K" + w] = K * np.exp(3.0 * (nf(F[w]) - .5))
        for mode, nm_ in (("glob", "Ktglob"), ("fam", "Ktfam")):
            sig, wid = window_choice(b.df, rkK, won, F, mode); b.RANKK[nm_] = K * np.exp(3.0 * (nf(sig) - .5)); b.XK["wid_" + mode] = wid
        for s in (1, 2):
            sig, wid = window_choice(b.df, rkK, won, F, "rand", seed=s); b.RANKK[f"Ktrand{s}"] = K * np.exp(3.0 * (nf(sig) - .5))
    return conn, df, b, c9, rkK, won


def mode_run():
    grp = GRP; conn, df, b, c9, rkK, won = prepare(grp)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); TS, RKS, _, LTS = R7.grid_env(); E = c9.E; days = E.days[E.days >= R5.EVD0]; ncell = len(TS) * len(RKS)
    specs = specs_for(grp)
    only = os.environ.get("ONLY")
    if only: specs = [s for s in specs if s["role"] in ("refB",) or re.search(only, s["label"])]
    for st in sets:
        size, flex, ns = R6.ST[st]
        for sp in specs:
            cells = []
            for T in TS:
                for RK in RKS:
                    XV, X0, C, sl = c9.run9(sp["q"], sp["r"], sp["fill"], sp["rule"], T, RK, size, ns, flex, "rl", sp["m"]); cells.append((XV, X0, C))
            tag = f"R9P|UD|{st}|{sp['label']}"
            XVp, Cp = R6.plateau_line(tag, E, cells); store9(tag, days, XVp, Cp)
            tee(f"R9HO|{tag}|{R8.slice_line(days, XVp, Cp, ncell)}")


# ====================================================================================== agg
def load9(conn, st, labels):
    out = {}
    for lab in labels:
        r = conn.execute("select days, xv, c from nba_research.x_rank_r9_pool where key=%s", (f"R9P|UD|{st}|{lab}",)).fetchone()
        if r: out[lab] = (np.array(json.loads(r[0])), np.array(json.loads(r[1])), np.array(json.loads(r[2])))
    return out


def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); ncell = int(os.environ.get("NCELL", "9")); specs = specs_for(GRP)
    role = {s["label"]: s["role"] for s in specs}; verd = collections.defaultdict(dict)
    refB = [s["label"] for s in specs if s["role"] == "refB"][0]; refR = next((s["label"] for s in specs if s["role"] == "refR"), "NONE")
    for st in sets:
        A = load9(conn, st, [s["label"] for s in specs])
        if refB not in A: tee(f"R9AGG|{GRP} {st}|no reference"); continue
        days, bx, bc = A[refB]; rB = (bx, bc); rR = (A[refR][1], A[refR][2]) if refR in A else None
        # external reference: r8 R2+Kpl3 (q=r=Kpl3), same fill
        if GRP == "t1":
            for f, fl in (("base", "base"), ("rav", "rav_hand_shr")):
                r_ = conn.execute("select days, xv, c from nba_research.x_rank_r8_pool where key=%s", (f"R8P|UD|{st}|rank=Kpl3|fill={fl}|lt=rl|rule={R2N}",)).fetchone()
                if r_: A["EXT:R2+Kpl3|" + f] = (np.array(json.loads(r_[0])), np.array(json.loads(r_[1])), np.array(json.loads(r_[2])))
        for a_, b_, why in pairs_for(GRP):
            if a_ in A and b_ in A:
                d_ = R6.pdiff((A[a_][1], A[a_][2]), (A[b_][1], A[b_][2])); ho_ = R8.roi_m(A[a_][1], A[a_][2], days >= HO0) - R8.roi_m(A[b_][1], A[b_][2], days >= HO0)
                tee(f"R9PAIR|{st}|{why}|{a_} minus {b_}|dROI={d_[0]:+.1f} [{d_[1]:+.1f},{d_[2]:+.1f}] P>0={d_[3]:.2f}|holdout dROI={ho_:+.1f}|ROI {100 * A[a_][1].sum() / max(A[a_][2].sum(), 1e-9):+.1f} vs {100 * A[b_][1].sum() / max(A[b_][2].sum(), 1e-9):+.1f}")
        for k in [x for x in A if role.get(x) == "placebo"]:
            rl_ = real_of(k)
            if rl_ in A: tee(f"R9PLB|{st}|{k}|ROI={100 * A[k][1].sum() / max(A[k][2].sum(), 1e-9):+.1f} vs real {rl_} ROI={100 * A[rl_][1].sum() / max(A[rl_][2].sum(), 1e-9):+.1f}")
        cand = {k: (v[1], v[2]) for k, v in A.items() if role.get(k) == "cand"}
        names, Dobs, sd, pe, sb = R7.reality_check(cand, rB) if cand else ([], np.array([0.0]), None, {}, 0.0)
        tee(f"R9RC|{GRP} {st}|vs {refB}|k={len(names)} candidates|best raw dROI={Dobs.max():+.1f}, selection bias E[max]={sb:+.1f} => deflated {Dobs.max() - sb:+.1f}")
        def line(k, tagname):
            _, xv, c = A[k]; s = R8.pstats(days, xv, c, ncell); ho = R8.roi_m(xv, c, days >= HO0); fr = R8.roi_m(xv, c, days >= HO1)
            dB = R6.pdiff((xv, c), rB) if k != refB else (0, 0, 0, .5); dR = R6.pdiff((xv, c), rR) if rR is not None and k != refR else (0, 0, 0, .5)
            hoB = R8.roi_m(bx, bc, days >= HO0); hoR = R8.roi_m(*rR, days >= HO0) if rR is not None else float("nan")
            dr = 100 * xv.sum() / max(c.sum(), 1e-9) - 100 * bx.sum() / max(bc.sum(), 1e-9)
            defl = dr - sb if tagname == "CAND" else float("nan")
            tee(f"R9{tagname}|{st}|{k}|ROI={100 * xv.sum() / max(c.sum(), 1e-9):+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|holdout={ho:+.1f}|fresh={fr:+.1f}|dROI vs builder-base={dr:+.1f} [{dB[1]:+.1f},{dB[2]:+.1f}] P>0={dB[3]:.2f}"
                f"|vs builder-rav={100 * xv.sum() / max(c.sum(), 1e-9) - 100 * rR[0].sum() / max(rR[1].sum(), 1e-9) if rR is not None else float('nan'):+.1f} [{dR[1]:+.1f},{dR[2]:+.1f}] P>0={dR[3]:.2f}"
                f"|RC p={pe.get(k, float('nan')):.3f}|deflated={defl:+.1f}|hold dROI vs base={ho - hoB:+.1f} vs rav={ho - hoR:+.1f}|spd={c.sum() / ncell / len(days):.2f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}")
            return dict(d=dr, p5=dB[1], pg=dB[3], defl=defl, hod=ho - hoB, r26=s["r26"], r27=s["r27"])
        for k in [x for x in A if x in role]:
            if role[k] in ("refB", "refR", "comp", "placebo"): line(k, {"refB": "REF", "refR": "REF", "comp": "COMP", "placebo": "PLACEBO"}[role[k]])
        for i in np.argsort(-Dobs):
            if not names: break
            k = names[i]; verd[k][st] = line(k, "CAND")
    tee("R9VERDICT|rule: ADOPT iff in BOTH UD2 and UD4 paired dROI vs the live builder (K,K,base,BLD) p5>0 & deflated>+1 & holdout dROI>=0 & 25/26>0 & 26/27>0; SHADOW iff both sets dROI>=+2 & P(>0)>=.80 & both seasons>0 & holdout dROI>=-3; else REJECT")
    for k, m in verd.items():
        if all(st in m for st in sets):
            v = [m[st] for st in sets]
            ad = all(x["p5"] > 0 and x["defl"] > 1 and x["hod"] >= 0 and x["r26"] > 0 and x["r27"] > 0 for x in v)
            sh = all(x["d"] >= 2 and x["pg"] >= .8 and x["r26"] > 0 and x["r27"] > 0 and x["hod"] >= -3 for x in v)
            tee(f"R9VERDICT|{GRP}|{k}|" + ("ADOPT" if ad else ("SHADOW" if sh else "REJECT")) + "|" + " ".join(f"{st}:d={x['d']:+.1f},p5={x['p5']:+.1f},defl={x['defl']:+.1f},hold={x['hod']:+.1f}" for st, x in zip(sets, v)))


# ====================================================================================== diag
def logit(p): p = np.clip(p, .02, .98); return np.log(p / (1 - p))


def irls(X, y, it=25):
    w = np.zeros(X.shape[1])
    for _ in range(it):
        z = np.clip(X @ w, -30, 30); p = 1 / (1 + np.exp(-z)); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(X.shape[1]); w += np.linalg.solve(H, X.T @ (y - p))
    return w, np.sqrt(np.diag(np.linalg.inv(H)))


def mode_diag():
    grp = GRP; conn, df, b, c9, rkK, won = prepare(grp); E = b.E; hd = b.hd; mm = b.mm; plx = b.XK["plx"]; sea = (b.df.d.values >= D(2026, 7, 1)); top = (rkK <= 5) & b.keep & (b.df.dn.values >= R5.EVD0)
    if grp == "t2":
        php = b.XK["hp"]
        for nm, f in (("hd", hd), ("p_hier", php), ("p_lcb", plx), ("hd+3(lcb-.5)", hd + 3 * (plx - .5) / 3), ("p_hier+p_lcb avg", .5 * (php + plx))):
            parts = [f"{lbl}: AUC={R5.legauc(won[top & mk], f[top & mk]):.4f} n={int((top & mk).sum())}" for lbl, mk in (("25/26", ~sea), ("26/27", sea))]
            tee(f"R9T2AUC|{nm}|K-top5 legs, eval days|" + " | ".join(parts))
        for lbl, mk in (("25/26", ~sea), ("26/27", sea), ("both", np.ones(len(sea), bool))):
            m = top & mk; X = np.column_stack([np.ones(m.sum()), logit(php[m]), logit(plx[m])]); w, se = irls(X, won[m].astype(float))
            tee(f"R9T2LOGIT|{lbl}|won ~ logit(p_hier)+logit(p_lcb) on K-top5 legs n={int(m.sum())}|b_hier={w[1]:+.3f} (se {se[1]:.3f})|b_lcb={w[2]:+.3f} (se {se[2]:.3f})|corr(logit)={np.corrcoef(X[:, 1], X[:, 2])[0, 1]:.3f}")
        over = b.df.side.values == "Over"
        for lbl, mk in (("Over", over), ("Under", ~over)):
            for sl, sm in (("25/26", ~sea), ("26/27", sea)):
                m = top & mk & sm; tee(f"R9T2SIDE|{lbl}|{sl}|K-top5 legs n={int(m.sum())}|mean won*mm={np.mean((won * mm)[m]):.4f}|hit={np.mean(won[m]):.4f}|mean hd={np.mean(hd[m]):.4f} mean p_hier={np.mean(php[m]):.4f} mean p_lcb={np.mean(plx[m]):.4f}")
    if grp == "t3":
        F = b.F; W = ["t3", "t5", "t10", "t20", "tsw"]; fin = np.all([np.isfinite(F[w]) for w in W], axis=0) & top
        for w in W:
            tee(f"R9T3AUC|{w}|K-top5 legs, eval days|" + " | ".join(f"{lbl}: AUC={R5.legauc(won[fin & mk], F[w][fin & mk]):.4f} n={int((fin & mk).sum())}" for lbl, mk in (("25/26", ~sea), ("26/27", sea))))
        # leg-level OOS covariance of the chosen signal with won-hd residual, per day blocks
        dn = b.df.dn.values; days = np.unique(dn[fin]); di = np.searchsorted(days, dn)
        def stat(sig):
            m = fin & np.isfinite(sig); x = sig[m] - .5; y = won[m] - hd[m]; ii = di[m]
            return [np.bincount(ii, weights=a, minlength=len(days)) for a in (np.ones(m.sum()), x, y, x * x, y * y, x * y)]
        def corr_boot(A, B=None, nb=2000):
            ib = R7.boot_idx(len(days), nb)
            def cr(S): n, sx, sy, sxx, syy, sxy = [s[ib].sum(1) for s in S]; return (sxy / n - sx / n * sy / n) / np.sqrt(np.maximum((sxx / n - (sx / n) ** 2) * (syy / n - (sy / n) ** 2), 1e-12))
            ca = cr(A); return ca if B is None else ca - cr(B)
        base_sig = {w: F[w] for w in W}; _, wf = window_choice(b.df, rkK, won, F, "fam"); _, wg = window_choice(b.df, rkK, won, F, "glob")
        sf = np.choose(np.minimum(wf, 4), [F[w] for w in W]); sg = np.choose(np.minimum(wg, 4), [F[w] for w in W])
        SA = {w: stat(base_sig[w]) for w in W}; SA["fam-chosen"] = stat(sf); SA["glob-chosen"] = stat(sg)
        for k, Sx in SA.items():
            c = corr_boot(Sx); tee(f"R9T3CORR|{k}|corr(signal-.5, won-hd) on K-top5 eval legs|mean={c.mean():+.4f} [{np.percentile(c, 5):+.4f},{np.percentile(c, 95):+.4f}]")
        for a_, b_ in (("fam-chosen", "glob-chosen"), ("fam-chosen", "tsw"), ("glob-chosen", "tsw"), ("fam-chosen", "t10")):
            c = corr_boot(SA[a_], SA[b_]); tee(f"R9T3PAIR|{a_} minus {b_}|dcorr={c.mean():+.4f} [{np.percentile(c, 5):+.4f},{np.percentile(c, 95):+.4f}] P>0={(c > 0).mean():.2f}")
        wn = np.array(W)
        fam = np.array([R7.fam_of(p) for p in b.df.prop.values]); side = b.df.side.values; ev = b.df.dn.values >= R5.EVD0
        T_ = pd.DataFrame({"cell": pd.Series(fam) + "|" + pd.Series(side), "w": wn[np.minimum(wf, 4)], "ev": ev, "top": top})
        T_ = T_[T_.ev & T_.top]; tab = T_.groupby(["cell", "w"]).size().unstack(fill_value=0)
        for cell, r in tab.iterrows(): tee(f"R9T3CHOICE|{cell}|" + " ".join(f"{w}={int(r.get(w, 0))}" for w in W))


def main(): {"run": mode_run, "agg": mode_agg, "diag": mode_diag}[MODE9]()


if __name__ == "__main__": main()
