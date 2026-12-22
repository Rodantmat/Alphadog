#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 7 (front: trailings & rankings): qualification-rule family honouring the owner rule (positive in 2025-26 AND 2026-27) with proper statistics,
walk-forward in the builder-faithful engine (research_rank_r6 -> r5 -> r3 -> pool). Writes only nba_research.x_rank_lines (tee) and nba_research.x_rank_r7_pool (plateau-pooled daily arrays).
RULE FAMILY (all walk-forward, daily requalification from legs strictly before the eval day; cell (bucket, rank<=r) as in the builder):
  refs   BLD  = builder v3.6 rule (pooled n>=60, v>=T, veto n2>=15&v2<T, >=1 leg in 25/26)      BLD0 = r5 pooled rule (admits 26/27-only props)      STR = strict n1>=30 & n2>=15 both v>=T
  EB rules (name W{wt}k{K}n{NM}d{DEL}D{DER}s{SEAS}):
     per-season shrunk value V_s = (S_s + K*prior_s)/(C_s + K), prior_s = leave-one-out mean of the bucket's family (side x line_type x prop family) in the same season (DER=1: the DONOR bucket's
     own shrunk value in that season if the prop has a donor, e.g. points_q1 -> points; fantasy_score -> pra; dreb/oreb -> rebounds).
     two-season weighted value V_w = (sum_g w_g S_g + K*prior_w)/(sum_g w_g C_g + K) with segment weights W_POST/W_PRE/W_LAST/W_OLD = 1/.25/.25/.1 (WT=1) or flat (WT=0); segments = season x (before/after Nov 7)
     qualify iff V_w >= T and pooled n >= 30 and
        current season: if it is the first evaluated season (25/26) require V_cur >= T-DEL and n_cur >= NM; else (26/27) veto only: n_cur<15 or V_cur >= T-DEL
        last season (25/26, required when evaluating 26/27): V_last >= T-DEL and (n_last >= NM or DER=1: no data -> donor prior)
     SEAS=0: no season checks (pooled shrink only, builder-style veto).
Env: MODE (ud|pp|sx|rk|agg) TAG SETS RULES FILLS TS RKS LT(rl|reg) START(YYYY-MM-DD) NB"""
import os, sys, math, json, collections, datetime as dt, itertools
os.environ.setdefault("MODE", "r7")
import numpy as np, pandas as pd, psycopg
import research_rank_r6 as R6
R5 = R6.R5; R3 = R6.R3; RP = R6.RP; tee = R6.tee
D = dt.date
RP.TAG = os.environ.get("TAG", "r7"); TAGV = RP.TAG
MODE7 = os.environ.get("MODE7", os.environ.get("R7MODE", "ud"))
RKM = R3.RKM
W_POST, W_PRE, W_LAST, W_OLD = 1.0, 0.25, 0.25, 0.1
PROPFAM = {}
for p in ("points", "rebounds", "assists"): PROPFAM[p] = "big3"
for p in ("pra", "pts_reb", "pts_ast", "reb_ast"): PROPFAM[p] = "combo"
for p in ("threes_made", "steals", "blocks", "stocks", "turnovers", "dreb", "oreb", "personal_fouls", "dunks"): PROPFAM[p] = "small"
for p in ("double_double", "triple_double", "fantasy_score"): PROPFAM[p] = "exotic"
for p in ("fga", "fgm", "fg3a", "fta", "ftm", "two_pointers_made", "two_pointers_attempted", "quarters_3p_points"): PROPFAM[p] = "attempts"
DONOR = {"fantasy_score": "pra", "dreb": "rebounds", "oreb": "rebounds", "fgm": "points", "fga": "points", "fg3a": "threes_made", "ftm": "points", "fta": "points",
         "two_pointers_made": "points", "two_pointers_attempted": "points", "dunks": "points", "personal_fouls": "blocks", "double_double": "pts_reb", "triple_double": "pra", "stocks": "steals"}
PERIOD_SFX = ("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")


def fam_of(p):
    for sfx in PERIOD_SFX:
        if p.endswith(sfx): return "period"
    return PROPFAM.get(p, "other")


def donor_of(p, have):
    for sfx in PERIOD_SFX:
        if p.endswith(sfx):
            base = p[: -len(sfx)]
            if base in have: return base
    d = DONOR.get(p)
    return d if d in have else None


def season_of(d):
    return 0 if d < D(2025, 7, 1) else (1 if d < D(2026, 7, 1) else 2)


def seg_of(d):
    s = season_of(d); y = 2024 + s
    return 2 * s + (1 if d >= D(y, 11, 7) else 0)


# ====================================================================================== qualification statistics
class QS:
    """segment-wise cumulative cell statistics (exclusive of the eval day) rebuilt from the engine's prior-month/day cumulative arrays."""
    def __init__(s, E, Pst, meta, ext_last=None):
        s.E = E; s.nb = E.nb; s.nm = E.nm; nb, nm = s.nb, s.nm
        cc = Pst["cc"].sum(2); ss = Pst["ss"].sum(2)                       # (nb, 8, nm) exclusive cumulative over time, cumulative over rank
        rc = np.zeros_like(cc); rs = np.zeros_like(ss)
        rc[:, :, :-1] = cc[:, :, 1:] - cc[:, :, :-1]; rs[:, :, :-1] = ss[:, :, 1:] - ss[:, :, :-1]
        s.dts = [D.fromordinal(int(x)) for x in E.days]
        s.seg = np.array([seg_of(d) for d in s.dts]); s.si = np.array([season_of(d) for d in s.dts])
        s.C = np.zeros((6, nb, RKM + 1, nm)); s.S = np.zeros((6, nb, RKM + 1, nm))
        for g in range(6):
            m = (s.seg == g)[None, None, :]
            x = rc * m; s.C[g] = np.cumsum(x, axis=2) - x
            x = rs * m; s.S[g] = np.cumsum(x, axis=2) - x
        gs = np.arange(6)[:, None] // 2; post = np.arange(6)[:, None] % 2; si = s.si[None, :]
        W = np.where(gs == si, np.where(post == 1, W_POST, W_PRE), np.where(gs == si - 1, W_LAST, np.where(gs < si - 1, W_OLD, 0.0)))
        s.Wm = {1: W, 0: (gs <= si).astype(float)}
        s.CurM = (gs == si).astype(float); s.LastM = (gs == si - 1).astype(float)
        # bucket meta
        s.side = meta["side"]; s.prop = meta["prop"]; s.ltp = meta["ltp"]
        have = collections.defaultdict(set)
        for sd, p, l in zip(s.side, s.prop, s.ltp): have[(sd, l)].add(p)
        key2b = {(sd, p, l): i for i, (sd, p, l) in enumerate(zip(s.side, s.prop, s.ltp))}
        s.dbk = np.array([key2b.get((sd, donor_of(p, have[(sd, l)]), l), -1) if donor_of(p, have[(sd, l)]) else -1 for sd, p, l in zip(s.side, s.prop, s.ltp)])
        fk = [(sd, l, fam_of(p)) for sd, p, l in zip(s.side, s.prop, s.ltp)]
        u = {k: i for i, k in enumerate(sorted(set(fk)))}; s.gid = np.array([u[k] for k in fk]); s.ng = len(u)
        s.ext_last = ext_last                                               # optional (nb, 8) donor value for the last season (cross-app donor)
        s.cache = {}
        s.Cp = s.C.sum(0)                                                   # pooled unweighted counts (nb,8,nm)
        s.Sp = s.S.sum(0)
        s.Cc = np.einsum("gi,gbri->bri", s.CurM, s.C); s.Sc = np.einsum("gi,gbri->bri", s.CurM, s.S)
        s.Cl = np.einsum("gi,gbri->bri", s.LastM, s.C); s.Sl = np.einsum("gi,gbri->bri", s.LastM, s.S)

    def loo(s, S, C, k0=100.0):
        mu = np.where(C.sum(0) > 0, S.sum(0) / np.maximum(C.sum(0), 1e-9), 0.5)          # (8,nm)
        Gc = np.zeros((s.ng,) + C.shape[1:]); Gs = np.zeros_like(Gc)
        np.add.at(Gc, s.gid, C); np.add.at(Gs, s.gid, S)
        return (Gs[s.gid] - S + k0 * mu[None]) / (Gc[s.gid] - C + k0)

    def prior(s, S, C, k, der, ext=None):
        muF = s.loo(S, C)
        if not der: return muF
        Vd = (S + k * muF) / (C + k)
        pr = muF.copy(); has = s.dbk >= 0
        if has.any(): pr[has] = Vd[s.dbk[has]]
        if ext is not None:
            ok = np.isfinite(ext)
            pr = np.where(ok[:, :, None], ext[:, :, None], pr)
        return pr

    def values(s, wt, k, der):
        der = 1 if der == 1 else 0
        key = (wt, k, der)
        if key in s.cache: return s.cache[key]
        Cw = np.einsum("gi,gbri->bri", s.Wm[wt], s.C); Sw = np.einsum("gi,gbri->bri", s.Wm[wt], s.S)
        Vw = (Sw + k * s.prior(Sw, Cw, k, der, s.ext_last)) / (Cw + k)
        Vc = (s.Sc + k * s.prior(s.Sc, s.Cc, k, der)) / (s.Cc + k)
        Vl = (s.Sl + k * s.prior(s.Sl, s.Cl, k, der, s.ext_last)) / (s.Cl + k)
        s.cache[key] = (Vw, Vc, Vl)
        return s.cache[key]

    def qb(s, T, RK, wt, k, nm_, dl, der, seas):
        Vw, Vc, Vl = s.values(wt, k, der)
        first = (s.si == 1)[None, None, :]; lastreq = (s.si >= 2)[None, None, :]
        ok = (Vw >= T) & (s.Cp >= 30)
        if seas and der == 2:        # DER=2: missing last season = no evidence against; prop must then stand on its own current-season evidence (n_cur>=NM, V_cur>=T-DEL)
            miss = lastreq & (s.Cl < nm_)
            cur = np.where(first | miss, (Vc >= T - dl) & (s.Cc >= nm_), (s.Cc < 15) | (Vc >= T - dl))
            last = np.where(lastreq & ~miss, Vl >= T - dl, True)
        elif seas:
            cur = np.where(first, (Vc >= T - dl) & ((s.Cc >= nm_) | bool(der)), (s.Cc < 15) | (Vc >= T - dl))
            last = np.where(lastreq, (Vl >= T - dl) & ((s.Cl >= nm_) | bool(der)), True)
        else:
            cur = (s.Cc < 15) | (Vc >= T - dl); last = True
        ok = ok & cur & last
        ok[:, 0, :] = False; ok[:, RK + 1:, :] = False
        rr = np.arange(RKM + 1)[None, :, None]
        return (ok * rr).max(1).T.astype(int)                           # (nm, nb)

    def vw_at(s, wt, k, der, b, r, mi):
        return s.values(wt, k, der)[0][b, r, mi]


def parse_rule(name):
    """returns dict(kind=ref|eb, ...)"""
    if name in ("BLD", "BLD0", "STR"): return dict(kind="ref", ref=name)
    import re
    m = re.fullmatch(r"W(\d)k(\d+)n(\d+)d([0-9.]+)D(\d)s(\d)", name)
    assert m, name
    return dict(kind="eb", wt=int(m.group(1)), k=float(m.group(2)), nm=int(m.group(3)), dl=float(m.group(4)), der=int(m.group(5)), seas=int(m.group(6)))


def all_rules():
    out = ["BLD", "BLD0", "STR"]
    for wt, k, nm_, dl, der in itertools.product((0, 1), (40, 120), (12, 30), (.01, .03), (0, 1, 2)):
        out.append(f"W{wt}k{k}n{nm_}d{dl:g}D{der}s1")
    for wt, k in itertools.product((0, 1), (40, 120)):
        out.append(f"W{wt}k{k}n30d0.01D0s0")
    return out


# ====================================================================================== runner
def meta_of(b):
    df = b.df; E = b.E
    g = pd.DataFrame({"b": E.b, "side": df.side.values, "prop": df.prop.values, "ltp": df.ltp.values}).drop_duplicates("b").sort_values("b")
    assert len(g) == E.nb and (g.b.values == np.arange(E.nb)).all()
    return dict(side=list(g.side), prop=list(g.prop), ltp=list(g.ltp))


class Ctx7:
    def __init__(s, b, ext_last=None):
        s.b = b; s.cx = b.cx; s.E = b.E; s.meta = meta_of(b); s.ext_last = ext_last; s.qs = {}; s.refcache = {}

    def pst(s, rname, pre=False):
        b = s.b; cx = s.cx; rkey = b.RANKK[rname]; R6.DETG[0] = cx.det
        Pst = b.stats_P("R_" + rname, rkey)
        P2 = Pst
        if pre and b.drop.any():
            rk2 = np.where(b.drop, -1e9, rkey); Pp = cx.P("Rpl_" + rname, rk2, "det", cx.det); P2 = dict(Pst, rk=Pp["rk"])
        return Pst, P2

    def qbfun(s, rname, rule, T, RK):
        Pst, _ = s.pst(rname)
        pr = parse_rule(rule)
        if pr["kind"] == "ref":
            R6.REQ1 = {"BLD": 1, "BLD0": 0, "STR": 2}[pr["ref"]]
            key = (rname, pr["ref"], T, RK)
            if key not in s.refcache:
                s.refcache[key] = s.E.qual(Pst, R6.B60, T, RK) if pr["ref"] == "BLD0" else R6.qual_req(s.E, Pst, T, RK, R6.REQ1)
            return s.refcache[key]
        if rname not in s.qs: s.qs[rname] = QS(s.E, Pst, s.meta, s.ext_last)
        return s.qs[rname].qb(T, RK, pr["wt"], pr["k"], pr["nm"], pr["dl"], pr["der"], pr["seas"])

    def run(s, rname, fill, rule, T, RK, size, ns, flex, pre, lt):
        b = s.b; E = s.E; cx = s.cx
        Pst, P2 = s.pst(rname, pre)
        qb = s.qbfun(rname, rule, T, RK)
        R6.DETG[0] = cx.det
        sk = resolve7(b, fill, rname, Pst, P2["rk"], qb, s.qs.get(rname), parse_rule(rule))
        keep = b.keep if lt == "rl" else (b.keep & (b.df.ltp.values == "regular"))
        sl = R5.fill(E, P2, qb, sk, cx.det, size, ns, RK, keep)
        XV, X0, C = R5.settle_exact(E, sl, flex)
        return XV, X0, C, sl


def resolve7(b, name, rname, Pst, rk_sel, qb, qs, pr):
    E = b.E; key = b.RANKK[rname]
    if name == "base": return key
    if name in ("rav_hand_shr", "rav_hand_shv"):
        r = np.clip(np.minimum(rk_sel, np.maximum(qb[E.mi, E.b], 1)), 1, 7)
        if name.endswith("shv") and qs is not None and pr["kind"] == "eb":
            pv = qs.vw_at(pr["wt"], pr["k"], 1 if pr["der"] == 1 else 0, E.b, r, E.mi)
        else:
            c = Pst["cc"][E.b, r, 0, E.mi] + Pst["cc"][E.b, r, 1, E.mi]; sm = Pst["ss"][E.b, r, 0, E.mi] + Pst["ss"][E.b, r, 1, E.mi]
            pv = np.where(c > 0, sm / np.maximum(c, 1), 0.5)
        return ("rav", b.hand, .4 * pv + .3 + 1e-4 * key, key)
    if name == "hand": return b.hand
    raise ValueError(name)


_pw = None
def store_pool(key, days, XV, C):
    global _pw
    if _pw is None:
        _pw = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw.execute("create table if not exists nba_research.x_rank_r7_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw.execute("delete from nba_research.x_rank_r7_pool where tag=%s and key=%s", (TAGV, key))
    _pw.execute("insert into nba_research.x_rank_r7_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                (TAGV, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))


def plateau7(tag, E, cells, days):
    XVp, Cp = R6.plateau_line(tag, E, cells)
    store_pool(tag, days, XVp, Cp)
    return XVp, Cp


def grid_env():
    g = lambda k, d: os.environ.get(k, d).split(",")
    return ([float(x) for x in g("TS", ".54,.55,.56")], [int(x) for x in g("RKS", "3,4,5")], g("FILLS", "base,rav_hand_shr"), g("LT", "rl"))


def sel_rules():
    r = os.environ.get("RULES", "BLD")
    if r == "ALL": return all_rules()
    if r.startswith("SLICE"):                       # SLICE:i:n -> every n-th rule starting at i, plus refs
        _, i, n = r.split(":"); L = all_rules(); return L[:3] + [x for j, x in enumerate(L[3:]) if j % int(n) == int(i)]
    return r.split(",")


def matrix7(c7, app_tag, sets, rules, ranks=("K",), pre=False):
    E = c7.E; TS, RKS, FILLS, LTS = grid_env(); days = E.days[E.days >= R5.EVD0]
    res = {}
    for st in sets:
        size, flex, ns = R6.ST[st]
        for rname in ranks:
            for lt in LTS:
                for fl in FILLS:
                    for rule in rules:
                        cells = []
                        for T in TS:
                            for RK in RKS:
                                XV, X0, C, sl = c7.run(rname, fl, rule, T, RK, size, ns, flex, pre, lt)
                                cells.append((XV, X0, C))
                        tag = f"R7P|{app_tag}|{st}|rank={rname}|fill={fl}|lt={lt}|rule={rule}"
                        res[(st, rname, fl, lt, rule)] = plateau7(tag, E, cells, days)
                        # primary cell line (T.55 RK4)
                        if .55 in TS and 4 in RKS:
                            i = [(T, RK) for T in TS for RK in RKS].index((.55, 4)); XV, X0, C = cells[i]
                            tee(f"R7CELL|{app_tag}|{st}|rank={rname}|fill={fl}|lt={lt}|rule={rule}|T.55 RK4|{R6.fmt_s(dict(R5.stats(E, XV, C)))}")
    # paired vs BLD (same set/rank/fill/lt)
    for (st, rname, fl, lt, rule), A in res.items():
        B = res.get((st, rname, fl, lt, "BLD"))
        if B is None or rule == "BLD": continue
        d = R6.pdiff(A, B)
        tee(f"R7PAIR|{app_tag}|{st}|rank={rname}|fill={fl}|lt={lt}|{rule} minus BLD: dROI={d[0]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P(>0)={d[3]:.2f}")
    # rav vs base within rule
    for (st, rname, fl, lt, rule), A in res.items():
        B = res.get((st, rname, "base", lt, rule))
        if B is None or fl == "base": continue
        d = R6.pdiff(A, B)
        tee(f"R7FILL|{app_tag}|{st}|rank={rname}|lt={lt}|rule={rule}|{fl} minus base: dROI={d[0]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P(>0)={d[3]:.2f}")
    return res


# ====================================================================================== MODE ud / pp
def build_bundle_ud():
    conn, df = R6.prep_df("underdog", "ps")
    drop, unver, inwin = R5.flag_mask(conn, df); df["drop"] = drop
    b = R6.Bundle(df, True, drop)
    return conn, df, b


def mode_ud():
    conn, df, b = build_bundle_ud()
    c7 = Ctx7(b)
    sets = os.environ.get("SETS", "UD2,UD4").split(",")
    matrix7(c7, "UD", sets, sel_rules(), ("K",), pre=True)
    qual_diag(c7, "K", sel_rules())


def qual_diag(c7, rname, rules):
    """which buckets are admitted at T.55 RK4 on the last eval day and by season: prop mix of qualified buckets per rule (count of (side,prop,lt) with qb>0) on 3 sample dates"""
    E = c7.E; days = E.days; meta = c7.meta
    idx = {d: int(np.searchsorted(days, D.fromisoformat(d).toordinal())) for d in ("2026-02-15", "2026-08-01", "2026-12-15")}
    for rule in rules:
        qb = c7.qbfun(rname, rule, .55, 4)
        for d, i in idx.items():
            i = min(i, E.nm - 1); q = qb[i]
            ps = collections.Counter(meta["prop"][b_] for b_ in np.where(q > 0)[0])
            tee(f"R7QUAL|{rule}|{d}|qualified buckets={int((q > 0).sum())}|" + ",".join(f"{p}:{n}" for p, n in ps.most_common(12)))


def mode_pp():
    conn, df = R6.prep_df("prizepicks", "ps")
    b = R6.Bundle(df, True, None)
    c7 = Ctx7(b)
    sets = os.environ.get("SETS", "PP5,PP4").split(",")
    matrix7(c7, "PP", sets, sel_rules(), ("hd",), pre=False)
    qual_diag(c7, "hd", sel_rules())


# ====================================================================================== MODE sx (Sleeper / Fliff own boards with cross-app donor priors)
def donor_ext_last(conn, tdf, tb, donor="PP"):
    """(nb_target, 8) donor value of 25/26 full-season cell stats for the same (side, prop) from PP regular (rank by hd, v=won). shrunk to the PP family mean by k=60."""
    cdf = R6.prep_df("prizepicks", "ps")[1]
    db = R6.Bundle(cdf, True, None); db.E.mm = np.ones(db.E.n)
    P = db.stats_P("R_hd", db.RANKK["hd"]); cc = P["cc"].sum(2); ss = P["ss"].sum(2)
    # total over 25/26 days = value at first day of 26/27 (exclusive cumulative at last 25/26 day + that day's raw is tiny): use index of first day >= 2026-07-01
    days = db.E.days; i = int(np.searchsorted(days, D(2026, 7, 1).toordinal())); i = min(i, len(days) - 1)
    C = cc[:, :, i]; S = ss[:, :, i]; meta = meta_of(db)
    k = {(sd, p): j for j, (sd, p, l) in enumerate(zip(meta["side"], meta["prop"], meta["ltp"]))}
    mu = np.where(C.sum(0) > 0, S.sum(0) / np.maximum(C.sum(0), 1), .5)
    out = np.full((tb.E.nb, RKM + 1), np.nan); tm = meta_of(tb)
    for j, (sd, p, l) in enumerate(zip(tm["side"], tm["prop"], tm["ltp"])):
        d = k.get((sd, p)) if (sd, p) in k else None
        if d is None:
            pb = donor_of(p, {pp for (s_, pp) in k if s_ == sd})
            d = k.get((sd, pb)) if pb else None
        if d is None: continue
        out[j] = (S[d] + 60 * mu) / (C[d] + 60)
    tee(f"R7SXD|donor ext prior filled for {int(np.isfinite(out[:, 4]).sum())}/{tb.E.nb} target buckets (rank cell 4)")
    return out


def mode_sx():
    app = os.environ.get("APP7", "sleeper")
    conn, df0, _ = R3.load(app, "PP", ["regular"])
    df = R3.add_live(conn, df0, app).reset_index(drop=True)
    mt = float(os.environ.get("MTOL", "0.15")); mcol = "mult_x" if "mult_x" in df else "mult"
    n0 = len(df); df = df[(df[mcol].astype(float) - 1.7857).abs() < mt].reset_index(drop=True)       # standard-odds legs only: the PP-flex proxy pay ignores per-leg multipliers
    df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values); df["po"] = 0; df["oid"] = np.arange(len(df))
    tee(f"R7SX|app={app}|legs={len(df)} (standard-odds |mult-1.7857|<{mt}, of {n0})|days={df.d.nunique()}|{df.d.min()}..{df.d.max()}|hit={df.won.mean():.4f}")
    b = R6.Bundle(df, True, None)
    ext = donor_ext_last(conn, df, b) if os.environ.get("DONOR", "1") == "1" else None
    c7 = Ctx7(b, ext)
    sets = os.environ.get("SETS", "SL5,SL4").split(",")
    for st in sets:
        if st not in R6.ST: R6.ST[st] = (int(st[2:]), True, 3)
    matrix7(c7, app[:2].upper(), sets, sel_rules(), ("hd",), pre=False)


# ====================================================================================== MODE rk (new ranking keys)
def pav(y, w):
    n = len(y); v = list(map(float, y)); ww = list(map(float, w)); cnt = [1] * n; i = 0
    st_v = []; st_w = []; st_c = []
    for j in range(n):
        st_v.append(v[j]); st_w.append(ww[j]); st_c.append(1)
        while len(st_v) > 1 and st_v[-2] > st_v[-1]:
            w2 = st_w[-2] + st_w[-1]; v2 = (st_v[-2] * st_w[-2] + st_v[-1] * st_w[-1]) / w2; c2 = st_c[-2] + st_c[-1]
            st_v[-2:] = [v2]; st_w[-2:] = [w2]; st_c[-2:] = [c2]
    out = []
    for vv, c in zip(st_v, st_c): out += [vv] * c
    return np.array(out)


def iso_keys(df, hd, won):
    """walk-forward isotonic calibration of hd by (family x side): refit at each month start on legs strictly before it (min 3000 legs, else identity). returns calibrated hd"""
    fam = np.array([fam_of(p) for p in df.prop.values]); side = df.side.values; d = df.d.values
    mo = np.array([x.year * 12 + x.month for x in d]); out = hd.copy()
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1)
        cur = mo == m
        for f in set(fam[cur]):
            for sd in ("Over", "Under"):
                tgt = cur & (fam == f) & (side == sd)
                if not tgt.any(): continue
                tr = (d < ms) & (fam == f) & (side == sd) & np.isfinite(hd)
                if tr.sum() < 3000: continue
                x = hd[tr]; y = won[tr].astype(float); o = np.argsort(x); x = x[o]; y = y[o]
                nbn = 80; edges = np.linspace(0, len(x), nbn + 1).astype(int)
                bx = np.array([x[a:c].mean() for a, c in zip(edges[:-1], edges[1:])]); by = np.array([y[a:c].mean() for a, c in zip(edges[:-1], edges[1:])]); bw = np.diff(edges).astype(float)
                fit = pav(by, bw); out[tgt] = np.interp(hd[tgt], bx, fit)
    return out


def gl_feats(conn, df):
    from scipy.special import ndtr
    P, _ = RP.load_log(conn); n = len(df); N = 20
    zmed = np.zeros(n); ps = np.full(n, np.nan); pl = np.full(n, np.nan); w = 0.5 ** (np.arange(N) / 10.0)
    Dm = np.random.RandomState(7).dirichlet(np.ones(N), size=100); cache = {}
    pid_, prop_, d_, line_, side_ = df.pid.values, df.prop.values, df.d.values, df.line.values, df.side.values
    for i in range(n):
        pr = P.get(pid_[i])
        if pr is None: continue
        s_ = pr[1].get(prop_[i])
        if s_ is None: continue
        key = (pid_[i], prop_[i], d_[i]); win = cache.get(key)
        if win is None:
            k = np.searchsorted(pr[0], d_[i].toordinal(), "left")
            if k < 8: win = False
            else:
                x = s_[max(0, k - N):k][::-1]; med = float(np.median(x)); mad = 1.4826 * float(np.median(np.abs(x - med))); sd = float(x.std())
                win = (x, med, max(mad, .7 * sd, .5))
            cache[key] = win
        if win is False: continue
        x, med, scale = win; m = len(x); ln = float(line_[i]); zo = (med - ln) / scale
        phi = ndtr((x - ln) / (.35 * scale + .05)); ww = w[:m]; po = float((ww * phi).sum() / ww.sum())
        Dd = Dm[:, :m] * ww; Dd = Dd / Dd.sum(1, keepdims=True); pb = Dd @ phi
        if side_[i] == "Over": zmed[i] = zo; ps[i] = po; pl[i] = float(np.percentile(pb, 20))
        else: zmed[i] = -zo; ps[i] = 1 - po; pl[i] = 1 - float(np.percentile(pb, 80))
    tee(f"R7RK|game-log feature coverage: p_smooth finite {np.isfinite(ps).mean():.3f}")
    return zmed, ps, pl


def mode_rk():
    conn, df, b = build_bundle_ud()
    E = b.E; hd = b.hd; mm = b.mm; won = E.won
    zmed, ps, pl = gl_feats(conn, b.df)
    psx = np.where(np.isfinite(ps), ps, hd); plx = np.where(np.isfinite(pl), pl, hd)
    hdi = iso_keys(b.df, hd, won)
    tee(f"R7RK|iso: mean|hd-hd_iso|={np.mean(np.abs(hd - hdi)):.4f} corr={np.corrcoef(hd, hdi)[0, 1]:.4f}")
    K = hd * mm; b.RANKK["K"] = K
    cand = {"Kiso": (hdi + 1e-6 * hd) * mm}
    for a in (.01, .03): cand[f"Kz{a:g}"] = K * np.exp(a * np.clip(zmed, -3, 3))
    for a in (1.0, 3.0): cand[f"Kps{a:g}"] = K * np.exp(a * (psx - .5))
    for a in (1.0, 3.0): cand[f"Kpl{a:g}"] = K * np.exp(a * (plx - .5))
    for lam in (.15, .3): cand[f"Kbl{lam:g}"] = ((1 - lam) * hd + lam * psx) * mm
    cand["Kiso_ps1"] = (hdi + 1e-6 * hd) * mm * np.exp(1.0 * (psx - .5))
    # diagnostics: leg-level AUC / slope of won on the extra signal inside rank<=5 legs by K
    rk = b.cx.P("R_K0", K, "det", b.cx.det)["rk"] if False else b.stats_P("R_K", K)["rk"]
    v = won * mm; top = rk <= 5; sea = (b.df.d.values >= D(2026, 7, 1))
    for nm_, f in (("hd", hd), ("hd_iso", hdi), ("z_med", zmed), ("p_smooth", psx), ("p_lcb", plx), ("K", K)):
        parts = []
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            m = top & mk & np.isfinite(f)
            parts.append(f"{lbl}: AUC={R5.legauc(won[m].astype(float), f[m]):.4f} n={int(m.sum())}")
        tee(f"R7RKAUC|{nm_}|top5-by-K legs|" + " | ".join(parts))
    for nm_, key in cand.items(): b.RANKK[nm_] = key
    c7 = Ctx7(b)
    sets = os.environ.get("SETS", "UD2,UD4").split(","); rules = sel_rules(); names = ["K"] + list(cand)
    only = os.environ.get("KEYS")
    if only: names = only.split(",")
    matrix7(c7, "UDRK", sets, rules, tuple(names), pre=True)
    # paired vs base key within each (set, fill, rule)
    # (done below from pooled arrays stored in R7P lines: see agg)


# ====================================================================================== MODE agg (reality check over stored plateau arrays)
def boot_idx(n, nb=3000, blk=5, seed=3):
    k = int(math.ceil(n / blk)); rng = np.random.RandomState(seed)
    st = rng.randint(0, max(n - blk + 1, 1), (nb, k)); return (st[:, :, None] + np.arange(blk)[None, None, :]).reshape(nb, -1)[:, :n]


def reality_check(arrs, base, nb=3000):
    """arrs: dict name -> (XV, C) ; base: (XV, C). Studentized White/Hansen reality check of max ROI improvement vs base (5-day block bootstrap). returns table"""
    n = len(base[0]); idx = boot_idx(n, nb)
    rb = 100 * base[0][idx].sum(1) / np.maximum(base[1][idx].sum(1), 1e-9); r0 = 100 * base[0].sum() / max(base[1].sum(), 1e-9)
    D0 = {}; DB = {}
    for k, (xv, c) in arrs.items():
        rk = 100 * xv[idx].sum(1) / np.maximum(c[idx].sum(1), 1e-9); D0[k] = 100 * xv.sum() / max(c.sum(), 1e-9) - r0; DB[k] = rk - rb
    names = list(arrs); Dobs = np.array([D0[k] for k in names]); sd = np.array([max(DB[k].std(), 1e-6) for k in names])
    Z = np.stack([(DB[k] - D0[k]) / s for k, s in zip(names, sd)], 1)          # centred studentised draws (nb, K)
    mx = Z.max(1); tobs = (Dobs / sd)
    p_each = {k: float((mx >= tobs[i]).mean()) for i, k in enumerate(names)}
    sel_bias = float(np.mean(np.max(np.stack([(DB[k] - D0[k]) for k in names], 1), 1)))
    return names, Dobs, sd, p_each, sel_bias


def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ge = os.environ.get
    app, st, fl, lt, rk = ge("AAPP", "UD"), ge("ASET", "UD2"), ge("AFILL", "base"), ge("ALT", "rl"), ge("ARANK", "K")
    pat = f"R7P|{app}|{st}|rank={rk}|fill={fl}|lt={lt}|%"; tags = ge("TAGS", "")
    q = "select tag, key, days, xv, c from nba_research.x_rank_r7_pool where key like %s" + (" and tag = any(%s)" if tags else "")
    rows = conn.execute(q, (pat, tags.split(",")) if tags else (pat,)).fetchall()
    A = {}
    for tg, k, d, xv, c in rows: A[k] = (np.array(json.loads(xv)), np.array(json.loads(c)))
    brule = ge("ABASE", "BLD")
    base_key = [k for k in A if k.endswith("rule=" + brule)]
    tee(f"R7AGG|{app} {st} {fl} {lt} rank={rk}|{len(A)} arrays|base={brule}")
    if not base_key: return
    base = A[base_key[0]]
    skip = {"BLD", "STR", brule}
    cand = {k: v for k, v in A.items() if k.split("rule=")[-1] not in skip}
    names, Dobs, sd, pe, sb = reality_check(cand, base)
    tee(f"R7RC|{app} {st} {fl} {lt}|vs {brule}|k={len(names)} candidates|best raw dROI={Dobs.max():+.1f} -> selection bias E[max centred]={sb:+.1f} => deflated best={Dobs.max() - sb:+.1f}")
    o = np.argsort(-Dobs)
    for i in o[:8]:
        xv, c = cand[names[i]]; d = R6.pdiff((xv, c), base)
        tee(f"R7RC|{app} {st} {fl} {lt}|{names[i].split('rule=')[-1]}|dROI vs {brule}={Dobs[i]:+.1f} paired CI [{d[1]:+.1f},{d[2]:+.1f}] P>0={d[3]:.2f}|RC p={pe[names[i]]:.3f}|ROI={100 * xv.sum() / max(c.sum(), 1e-9):+.1f}|slips/active day={c.sum() / max((c > 0).sum(), 1):.2f}")


def mode_aggk():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); ge = os.environ.get
    st, fl, rule, lt = ge("ASET", "UD2"), ge("AFILL", "base"), ge("ARULE", "BLD"), ge("ALT", "rl")
    pat = f"R7P|UDRK|{st}|rank=%|fill={fl}|lt={lt}|rule={rule}"; tags = ge("TAGS", "r7rk")
    rows = conn.execute("select key, xv, c from nba_research.x_rank_r7_pool where key like %s and tag = any(%s)", (pat, tags.split(","))).fetchall()
    A = {k.split("rank=")[1].split("|")[0]: (np.array(json.loads(xv)), np.array(json.loads(c))) for k, xv, c in rows}
    if "K" not in A: return
    base = A["K"]; cand = {k: v for k, v in A.items() if k != "K"}
    names, Dobs, sd, pe, sb = reality_check(cand, base)
    tee(f"R7RK-RC|{st} {fl} {rule}|k={len(names)} keys|best raw dROI={Dobs.max():+.1f}, selection bias {sb:+.1f} => deflated {Dobs.max() - sb:+.1f}")
    for i in np.argsort(-Dobs):
        xv, c = cand[names[i]]; d = R6.pdiff((xv, c), base)
        tee(f"R7RK-RC|{st} {fl} {rule}|{names[i]}|dROI vs K={Dobs[i]:+.1f} paired CI [{d[1]:+.1f},{d[2]:+.1f}] P>0={d[3]:.2f}|RC p={pe[names[i]]:.3f}")


def main():
    {"ud": mode_ud, "pp": mode_pp, "sx": mode_sx, "rk": mode_rk, "agg": mode_agg, "aggk": mode_aggk}[MODE7]()


if __name__ == "__main__": main()
