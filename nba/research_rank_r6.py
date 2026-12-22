#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 6 (front: trailings & rankings): rav_hand_shr builder-readiness, live-vs-replay, fitted vs hand, PP/derived, playoff rule, forward test.
Imports the round-5 engine (research_rank_r5 -> r3 -> rank_pool). Writes only nba_research.x_rank_lines (tee) - nothing else.
MODE=ud    : UD2/UD4 matrix. RANKS (K=hd*mm | hd | Kre=hre*mm) x FILLS (base|hand|sr|rav_hand_shr|rav_sr_shr|rav_hd_shr|rav_k_shr) x VARS x T x RK.
             VARS: F0 = r5 replica (month-frozen qualification, flagged legs dropped AFTER rank), F1 = daily requalification (builder-like), F2 = F1 + flagged legs removed BEFORE selection rank
             (builder v3.6 hygiene: stats untouched, selection ranks among placeable), F3 = F1 with flagged legs removed from the whole universe (stats and ranks).
MODE=pp    : PP5/PP4 (regular lines) same family (rank K=hd, mm=1).
MODE=po    : playoff handling variants (ps skip | pa r5 | pf naive full | xs exclude playoff legs from stats | sep separate playoff buckets).
MODE=der   : Sleeper / Fliff derived sets from the UD rav pool (apps' own board line and result).
MODE=live  : pure-python builder-form (history equivalence vs numpy engine) + live board 2026-12-16.. forward test vs actual grades + actual final_slips.
Env: MODE TAG SETS RANKS FILLS VARS TS RKS NB(bootstrap draws)"""
import os, sys, collections, datetime as dt, json, math
import numpy as np, pandas as pd, psycopg
MODE = os.environ.get("MODE", "ud")
import research_rank_r5 as R5
R3 = R5.R3; RP = R5.RP; D = R3.D
RP.TAG = os.environ.get("TAG", "r6_" + MODE); tee = RP.tee
B60 = R3.RULES["B60"]; EVD0 = R5.EVD0; SPLN = R5.SPLN; PO0, PO1 = R5.PO0, R5.PO1
NBOOT = int(os.environ.get("NB", "3000"))
ST = {"UD2": (2, False, 3), "UD4": (4, True, 3), "PP5": (5, True, 3), "PP4": (4, True, 3), "SL5": (5, True, 3)}
DETG = [None]
REQ1 = int(os.environ.get("REQ1", "0"))   # 0 = r5 engine rule (pooled n>=60, v>=T, veto); 1 = builder v3.6 rule (also needs >=1 leg in 2025-26, i.e. 26/27-only props never qualify); 2 = strict owner rule (n1>=30 & v1>=T & n2>=15 & v2>=T & pooled)


def qual_req(E, P, T, RK, mode):
    qb = np.zeros((E.nm, E.nb), int); rr = np.arange(R3.RKM + 1); mx = np.maximum
    for m in range(E.nm):
        c1, c2 = P["cc"][:, :, 0, m], P["cc"][:, :, 1, m]; s1, s2 = P["ss"][:, :, 0, m], P["ss"][:, :, 1, m]; c = c1 + c2; sv = s1 + s2
        ok = (c >= 60) & (sv >= T * mx(c, 1)) & ((c2 < 15) | (s2 >= T * mx(c2, 1)))
        if mode == 1: ok &= (c1 >= 1)
        else: ok = ok & (c1 >= 30) & (s1 >= T * mx(c1, 1)) & (c2 >= 15) & (s2 >= T * mx(c2, 1))
        ok[:, 0] = False; ok[:, RK + 1:] = False
        qb[m] = (ok * rr[None, :]).max(1)
    return qb


# ------------------------------------------------------------------ stable, builder-expressible rank-average (ties -> det order = (-hd, pid))
def rav_stable(E, ix, a, b_, ev):
    kv = np.zeros(E.n); dn = E.dn[ix]; o = np.argsort(dn, kind="stable"); ixs = ix[o]; dns = dn[o]; det = DETG[0]
    cuts = np.r_[0, np.where(dns[1:] != dns[:-1])[0] + 1, len(ixs)]
    for u, v in zip(cuts[:-1], cuts[1:]):
        g = ixs[u:v]; n = len(g)
        oa = np.lexsort((det[g], -a[g])); ra = np.empty(n, int); ra[oa] = np.arange(n)
        ob = np.lexsort((det[g], -b_[g])); rb = np.empty(n, int); rb[ob] = np.arange(n)
        kv[g] = -(ra + rb) + 1e-6 * ev[g]
    return kv
R5.rav_sort_key = rav_stable


# ------------------------------------------------------------------ data prep
def prep_df(app, psm):
    if app == "underdog":
        conn, df = R5.load_ud()
    else:
        conn, df0, _ = R3.load("prizepicks", "PP", ["regular"])
        df = R3.add_live(conn, df0, "prizepicks").reset_index(drop=True)
        df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values)
    po = (df.d.values >= PO0) & (df.d.values <= PO1)
    tee(f"R6LOAD|app={app}|psm={psm}|legs={len(df)}|playoff-window legs={int(po.sum())}")
    if psm == "ps": df = df[~po].reset_index(drop=True)
    elif psm in ("pf", "xs", "sep"):
        df, nfb = R5.team_fallback(conn, df); tee(f"R6LOAD|team fallback {nfb}")
    df = df.reset_index(drop=True)
    df["po"] = ((df.d.values >= PO0) & (df.d.values <= PO1)).astype(int)
    df["oid"] = np.arange(len(df))
    return conn, df


class Bundle:
    def __init__(s, df, daily, drop=None, rl=True, sep=False):
        df = df.copy()
        if sep: df["b"] = pd.factorize(df.side + "|" + df.prop + "|" + df.ltp + "|" + df.po.astype(str))[0]
        if daily: df["mi"] = np.searchsorted(np.unique(df.dn.values), df.dn.values)
        s.cx = R5.Ctx(df); s.df = s.cx.df; s.E = E = s.cx.E
        hd = df.hdx.values; hre = df.hre.values; mm = E.mm
        mult = (df["mult_x"] if "mult_x" in df else df["mult"]).values.astype(float); s.mult = mult
        cert = df.cert.values.astype(float)
        roi = hd * mult - 1.0; fl = roi - mult * 0.0162
        hand = np.clip(.55 * np.where(np.isfinite(cert), cert, hd * 100) + .45 * np.clip(60 + 300 * (.7 * roi + .3 * fl), 0, 100), 0, 100)
        sr = np.where(np.isfinite(df.sroi.values), df.sroi.values, hre)
        s.hd = hd; s.K = hd * mm; s.hand = hand; s.sr = sr; s.mm = mm
        s.RANKK = {"K": hd * mm, "hd": hd, "Kre": hre * mm, "hre": hre}
        s.drop = np.zeros(len(df), bool) if drop is None else drop
        lt = df.ltp.values
        s.keep = ~s.drop & (np.isin(lt, ["regular", "lower_payout"]) if rl else np.ones(len(df), bool))
        s.pidstr = df.pid.values
        s.po = df.po.values if "po" in df else np.zeros(len(df), int)
        s.oid = df.oid.values
        s.statmask = None

    def stats_P(s, kname, key):
        cx = s.cx
        if s.statmask is None: return cx.P(kname, key, "det", cx.det)
        k = (kname, "det")
        if k not in cx.cache: cx.cache[k] = prep_mask(s.E, key, cx.det, s.statmask)
        return cx.cache[k]


def prep_mask(E, rs, tbk, statmask):
    """R3.Eng.prep with prior-month cell stats built ONLY from legs with statmask (e.g. exclude playoff legs); ranks still computed over all legs."""
    RKM = R3.RKM; rs = np.where(np.isfinite(rs), rs, -1e9); n = E.n
    order = np.lexsort((tbk, -rs, E.b, E.dn)); g = E.dn[order] * 10000 + E.b[order]
    st = np.r_[True, g[1:] != g[:-1]]; i0 = np.maximum.accumulate(np.where(st, np.arange(n), 0))
    rk = np.empty(n, np.int64); rk[order] = np.arange(n) - i0 + 1
    ix = np.where((rk <= RKM) & statmask)[0]; shp = (E.nb, RKM + 1, 2, E.nm)
    cnt = np.zeros(shp); sm = np.zeros(shp); sr = np.zeros(shp); bl = (E.blk[ix] >= 1).astype(int); v = (E.won * E.mm)[ix]
    np.add.at(cnt, (E.b[ix], rk[ix], bl, E.mi[ix]), 1.0); np.add.at(sm, (E.b[ix], rk[ix], bl, E.mi[ix]), v); np.add.at(sr, (E.b[ix], rk[ix], bl, E.mi[ix]), E.sr[ix])
    out = []
    for a in (cnt, sm, sr):
        a = np.cumsum(a, axis=1); out.append(np.cumsum(a, axis=3) - a)
    return dict(rk=rk, cc=out[0], ss=out[1], sr=out[2])


FILL_A = {"hand": "hand", "sr": "sr"}
def resolve(b, name, rank_name, Pst, rk_sel, qb):
    E = b.E
    if name == "base": return b.RANKK[rank_name]
    if name == "hand": return b.hand
    if name == "sr": return b.sr
    if name.startswith("rav_hand_n"):   # robustness: rav_hand_n01s1 = hand + N(0, .1) seed 1 ; n10 = sd 1.0
        sd = int(name[10:12]) / 10.0; seed = int(name.split("s")[-1]); a = b.hand + np.random.RandomState(seed).normal(0, sd, E.n)
    else: a = {"rav_hand_shr": b.hand, "rav_sr_shr": b.sr, "rav_hd_shr": b.hd, "rav_k_shr": b.K}[name]
    r = np.clip(np.minimum(rk_sel, np.maximum(qb[E.mi, E.b], 1)), 1, 7)
    c = Pst["cc"][E.b, r, 0, E.mi] + Pst["cc"][E.b, r, 1, E.mi]; sm = Pst["ss"][E.b, r, 0, E.mi] + Pst["ss"][E.b, r, 1, E.mi]
    pv = np.where(c > 0, sm / np.maximum(c, 1), 0.5)
    ev = b.K
    return ("rav", a, .4 * pv + .3 + 1e-4 * ev, ev)


def run(b, rank_name, fill_name, T, RK, size, ns, flex, pre=False, legmask=None):
    E = b.E; cx = b.cx; rkey = b.RANKK[rank_name]; DETG[0] = cx.det
    Pst = b.stats_P("R_" + rank_name, rkey)
    qb = E.qual(Pst, B60, T, RK) if REQ1 == 0 else qual_req(E, Pst, T, RK, REQ1)
    P2 = Pst
    if pre and b.drop.any():
        rk2 = np.where(b.drop, -1e9, rkey); Pp = cx.P("Rpl_" + rank_name, rk2, "det", cx.det); P2 = dict(Pst, rk=Pp["rk"])
    sk = resolve(b, fill_name, rank_name, Pst, P2["rk"], qb)
    keep = b.keep if legmask is None else (b.keep & legmask)
    sl = R5.fill(E, P2, qb, sk, cx.det, size, ns, RK, keep)
    XV, X0, C = R5.settle_exact(E, sl, flex)
    return XV, X0, C, sl


# ------------------------------------------------------------------ stats helpers
def pdiff(A, B, nb=None, blk=5, seed=3):
    """paired 5-day block bootstrap on pooled daily (XV, C) arrays: ROI(A)-ROI(B) in pts. returns mean, p5, p95, P(>0)"""
    nb = nb or NBOOT; n = len(A[0]); k = int(math.ceil(n / blk)); rng = np.random.RandomState(seed)
    st = rng.randint(0, max(n - blk + 1, 1), (nb, k)); idx = (st[:, :, None] + np.arange(blk)[None, None, :]).reshape(nb, -1)[:, :n]
    ra = 100 * A[0][idx].sum(1) / np.maximum(A[1][idx].sum(1), 1e-9); rb = 100 * B[0][idx].sum(1) / np.maximum(B[1][idx].sum(1), 1e-9); d = ra - rb
    return float(d.mean()), float(np.percentile(d, 5)), float(np.percentile(d, 95)), float((d > 0).mean())


def pooled(cells):
    return sum(c[0] for c in cells), sum(c[2] for c in cells)


def fmt_s(s):
    return (f"spd={s['spd']:.2f}|d={s['days']}|ROI={s['roi']:+.1f}[{s['lo']:+.0f},{s['hi']:+.0f}]|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}|u={s['units']:+.0f}")


def plateau_line(tag, E, cells):
    S = [R5.stats(E, c[0], c[2]) for c in cells]
    m = lambda k: float(np.mean([s[k] for s in S]))
    XVp, Cp = pooled(cells); sp = R5.stats(E, XVp, Cp)
    npos = sum(1 for s in S if s["r26"] > 0 and s["r27"] > 0)
    tee(f"R6P|{tag}|cells={len(cells)}|spd={m('spd'):.2f}|ROI={m('roi'):+.1f}|pooledCI=[{sp['lo']:+.0f},{sp['hi']:+.0f}]|25/26={m('r26'):+.1f}|26/27={m('r27'):+.1f}|both>0={npos}/{len(cells)}|lose={m('lose'):.0f}%|run={m('run'):.1f}|DD={m('dd'):.1f}|u/cell={m('units'):+.0f}")
    return XVp, Cp


def overlap(slA, slB, mapA=None, mapB=None):
    """leg-level Jaccard and identical-slip share over days where either side has slips (legs mapped to original row ids)"""
    la = set(); lb = set(); sa = set(); sb = set()
    for dn, L in slA.items():
        for s_ in L:
            t = tuple(sorted(int(mapA[i]) if mapA is not None else int(i) for i in s_)); sa.add((dn, t)); la.update((dn, x) for x in t)
    for dn, L in slB.items():
        for s_ in L:
            t = tuple(sorted(int(mapB[i]) if mapB is not None else int(i) for i in s_)); sb.add((dn, t)); lb.update((dn, x) for x in t)
    j = len(la & lb) / max(len(la | lb), 1); sj = len(sa & sb) / max(len(sa | sb), 1)
    return j, sj, len(sa), len(sb)


def umask(un, props, STDP, GLP):
    if un == "all": return None
    if un == "allnt": return props != "turnovers"
    S = {"gl": GLP, "std": STDP, "glnt": GLP - {"turnovers"}, "stdnt": STDP - {"turnovers"}}[un]
    return np.isin(props, list(S))


def parse_env():
    g = lambda k, d: os.environ.get(k, d).split(",")
    return (g("SETS", "UD2,UD4"), g("RANKS", "K,hd"), g("FILLS", "base,hand,sr,rav_hand_shr,rav_sr_shr,rav_hd_shr,rav_k_shr"), g("VARS", "F0,F1,F2"),
            [float(x) for x in g("TS", ".54,.55,.56")], [int(x) for x in g("RKS", "3,4,5")])


# ------------------------------------------------------------------ MODE ud / pp
def mode_matrix(app):
    SETS, RANKS, FILLS, VARS, TS, RKS = parse_env()
    conn, df = prep_df(app, "ps")
    if app == "underdog":
        drop, unver, inwin = R5.flag_mask(conn, df); df["drop"] = drop
    else:
        drop = np.zeros(len(df), bool)
    UNIV = os.environ.get("UNIV", "all")
    STDP = {"points", "rebounds", "assists", "threes_made", "steals", "blocks", "stocks", "pra", "pts_reb", "pts_ast", "reb_ast", "turnovers"}
    GLP = STDP | {"double_double", "triple_double", "fantasy_score"}   # game-log gradable props; the rest are period (q1/h1/h2) props needing player_period_log
    bundles = {}; daily_b = None
    for v in VARS:
        if v == "F0": bundles[v] = Bundle(df, False, drop)
        elif v in ("F1", "F2"):
            if daily_b is None: daily_b = Bundle(df, True, drop)
            bundles[v] = daily_b
        elif v == "F3":
            dfk = df[~drop].reset_index(drop=True); bundles[v] = Bundle(dfk, True, None)
    res = {}; slp = {}
    for st in SETS:
        size, flex, ns = ST[st]
        for rk in RANKS:
            for fl in FILLS:
                for v in VARS:
                    b = bundles[v]
                    if app != "underdog" and v == "F2": continue
                    pre = (v == "F2")
                    for T in TS:
                        for RK in RKS:
                            XV, X0, C, sl = run(b, rk, fl, T, RK, size, ns, flex, pre=pre, legmask=umask(UNIV, b.df.prop.values, STDP, GLP))
                            res[(st, rk, fl, v, T, RK)] = (XV, X0, C)
                            if T == .55 and RK == 4: slp[(st, rk, fl, v)] = (sl, b.oid)
                            if T == .55 and RK == 4 or os.environ.get("ALLCELLS"):
                                tee(f"R6CELL|{st}|rank={rk}|fill={fl}|var={v}|T{T}|RK{RK}|{fmt_s(dict(R5.stats(b.E, XV, C)))}")
                    cells = [res[(st, rk, fl, v, T, RK)] for T in TS for RK in RKS]
                    plateau_line(f"{app[:2].upper()}|{st}|rank={rk}|fill={fl}|var={v}", bundles[v].E, cells)
    # paired comparisons (plateau-pooled)
    for st in SETS:
        for rk in RANKS:
            for v in VARS:
                if (st, rk, "rav_hand_shr", v, TS[0], RKS[0]) not in res: continue
                E = bundles[v].E
                P = lambda fl: pooled([res[(st, rk, fl, v, T, RK)] for T in TS for RK in RKS])
                for other in FILLS:
                    if other in ("rav_hand_shr",) or (st, rk, other, v, TS[0], RKS[0]) not in res: continue
                    d = pdiff(P("rav_hand_shr"), P(other))
                    tee(f"R6PAIR|{app[:2].upper()}|{st}|rank={rk}|var={v}|rav_hand_shr minus {other}: dROI={d[0]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P(>0)={d[3]:.2f}")
    # prop mix of chosen legs (primary cell, F2/F1) and leg-level v by prop
    for (st, rk, fl, v), (sl, oid) in slp.items():
        if v not in ("F2", "F1") or rk != "K" or fl not in ("base", "rav_hand_shr", "rav_k_shr", "rav_hd_shr"): continue
        b = bundles[v]; E = b.E; cnt = collections.Counter(); sv = collections.defaultdict(float); sw = collections.defaultdict(float)
        for dn_, L in sl.items():
            for s_ in L:
                for i in s_:
                    p_ = b.df.prop.values[i]; cnt[p_] += 1; sv[p_] += E.won[i] * E.mm[i]; sw[p_] += E.won[i]
        tot_ = sum(cnt.values())
        exo = sum(c for p_, c in cnt.items() if p_ not in STDP)
        tee(f"R6MIX|{app[:2].upper()}|{st}|fill={fl}|var={v}|UNIV={UNIV}|T.55 RK4 legs={tot_}|non-standard-prop share={100 * exo / max(tot_, 1):.1f}%|" + "|".join(f"{p_}:{c}({100 * c / tot_:.0f}%,hit {100 * sw[p_] / c:.0f}%,v {sv[p_] / c:.3f})" for p_, c in cnt.most_common(12)))
    # cross-variant overlap on the primary cell
    for st in SETS:
        for rk in RANKS:
            for fl in FILLS:
                keys = [(st, rk, fl, v) for v in VARS if (st, rk, fl, v) in slp]
                for i in range(len(keys)):
                    for j in range(i + 1, len(keys)):
                        (sa, ma), (sb, mb) = slp[keys[i]], slp[keys[j]]
                        o = overlap(sa, sb, ma, mb)
                        tee(f"R6OVL|{st}|rank={rk}|fill={fl}|{keys[i][3]} vs {keys[j][3]}|T.55 RK4|leg Jaccard={o[0]:.3f}|identical slips={o[1]:.3f}|n slips {o[2]} / {o[3]}")
    # regime overlap: live-form (rank K, hand) vs fitted-replay (rank Kre, sr)
    if app == "underdog" and "Kre" in RANKS:
        for st in SETS:
            for v in VARS:
                a = slp.get((st, "K", "rav_hand_shr", v)); c = slp.get((st, "Kre", "rav_sr_shr", v))
                if a and c:
                    o = overlap(a[0], c[0], a[1], c[1])
                    tee(f"R6REGIME|{st}|var={v}|live-form (rank K, rav_hand_shr) vs fitted replay (rank hre*mm, rav_sr_shr)|leg Jaccard={o[0]:.3f}|identical slips={o[1]:.3f}")
                    E = bundles[v].E
                    Xa = pooled([res[(st, "K", "rav_hand_shr", v, T, RK)] for T in TS for RK in RKS]); Xc = pooled([res[(st, "Kre", "rav_sr_shr", v, T, RK)] for T in TS for RK in RKS])
                    d = pdiff(Xa, Xc); tee(f"R6REGIME|{st}|var={v}|ROI live-form minus fitted-replay = {d[0]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P(>0)={d[3]:.2f}")


# ------------------------------------------------------------------ MODE po
def mode_po():
    SETS = os.environ.get("SETS", "UD2,UD4").split(","); TS = [float(x) for x in os.environ.get("TS", ".54,.55,.56").split(",")]; RKS = [int(x) for x in os.environ.get("RKS", "3,4,5").split(",")]
    FILLS = os.environ.get("FILLS", "base,rav_hand_shr").split(","); PSMS = os.environ.get("PSMS", "ps,pa,pf,xs,sep").split(",")
    out = {}
    for psm in PSMS:
        conn, df = prep_df("underdog", {"pa": "pa", "ps": "ps"}.get(psm, "pf"))
        drop, unver, inwin = R5.flag_mask(conn, df); df["drop"] = drop
        b = Bundle(df, True, drop, sep=(psm == "sep"))
        if psm == "xs": b.statmask = (b.po == 0)
        E = b.E; days = E.days[E.days >= EVD0]; pod = np.array([PO0.toordinal() <= d <= PO1.toordinal() for d in days])
        tee(f"R6PO|{psm}|legs={len(df)}|po legs={int(b.po.sum())}|with team={int(E.team[b.po == 1].sum()) if b.po.sum() else 0}|eval days={len(days)}|playoff days in window={int(pod.sum())}")
        for st in SETS:
            size, flex, ns = ST[st]
            for fl in FILLS:
                cells = []
                for T in TS:
                    for RK in RKS:
                        XV, X0, C, sl = run(b, "K", fl, T, RK, size, ns, flex, pre=True); cells.append((XV, X0, C))
                XVp, Cp = pooled(cells)
                allr = 100 * XVp.sum() / max(Cp.sum(), 1e-9); por = 100 * XVp[pod].sum() / max(Cp[pod].sum(), 1e-9) if pod.any() and Cp[pod].sum() > 0 else float("nan")
                rr = 100 * XVp[~pod].sum() / max(Cp[~pod].sum(), 1e-9)
                tee(f"R6PO|{psm}|{st}|fill={fl}|all-days ROI={allr:+.1f}|regular-season days ROI={rr:+.1f}|playoff-window days ROI={por:+.1f} (slips/cell {Cp[pod].sum() / len(cells):.1f})|slips per active day={Cp.sum() / len(cells) / max((Cp > 0).sum(), 1):.2f}")
                out[(psm, st, fl)] = (XVp, Cp, days)
                plateau_line(f"PO|{psm}|{st}|fill={fl}", E, cells)
    # paired: each rule vs skip (ps) on the SAME regular-season days
    for st in SETS:
        for fl in FILLS:
            if ("ps", st, fl) not in out: continue
            xs, cs, dps = out[("ps", st, fl)]
            for psm in PSMS:
                if psm == "ps" or (psm, st, fl) not in out: continue
                xo, co, dpo = out[(psm, st, fl)]
                m = np.isin(dpo, dps)
                reg = np.array([not (PO0.toordinal() <= d <= PO1.toordinal()) for d in dpo])
                d = pdiff((xo[reg], co[reg]), (xs, cs)) if reg.sum() == len(xs) else (float("nan"),) * 4
                tee(f"R6PO|PAIR|{st}|fill={fl}|{psm} minus ps on regular-season days only: dROI={d[0]:+.1f} [{d[1]:+.1f},{d[2]:+.1f}] P(>0)={d[3]:.2f}")


# ------------------------------------------------------------------ MODE der (Sleeper / Fliff derived from UD rav pool)
def mode_der():
    conn, df = prep_df("underdog", "ps")
    drop, unver, inwin = R5.flag_mask(conn, df); df["drop"] = drop
    b = Bundle(df, True, drop); E = b.E; cx = b.cx
    ST_ = {"SL5": ("sleeper", 5), "FL5": ("fliff", 5), "SL4": ("sleeper", 4), "FL4": ("fliff", 4)}
    rl_reg = (df.ltp.values == "regular")
    for nm, (app, size) in ST_.items():
        rows = conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line, won, mult from nba_research.legs_graded where app=%s and line_type='regular' and won is not null""", (app,)).fetchall()
        x = pd.DataFrame(rows, columns=["d", "pid", "prop", "side", "aline", "awon", "amult"]).drop_duplicates(["d", "pid", "prop", "side"])
        m = df[["d", "pid", "prop", "side", "line"]].merge(x, on=["d", "pid", "prop", "side"], how="left")
        have = m.awon.notna().values; awon = np.where(have, m.awon.fillna(0).values, 0.0).astype(float)
        d0 = x.d.min(); tee(f"R6DER|{nm}|app board legs graded={len(x)} from {d0}|matched UD legs={int(have.sum())}|same line share={float((m.aline.values[have] == m.line.values[have]).mean()):.3f}")
        flex = True
        for rkn, fl in (("K", "base"), ("K", "rav_hand_shr"), ("K", "rav_hd_shr"), ("hd", "rav_hand_shr")):
            cells = []; cells_pw = []
            for T in (.54, .55, .56):
                for RK in (3, 4, 5):
                    rkey = b.RANKK[rkn]; DETG[0] = cx.det
                    Pst = b.stats_P("R_" + rkn, rkey); qb = E.qual(Pst, B60, T, RK) if REQ1 == 0 else qual_req(E, Pst, T, RK, REQ1)
                    P2 = dict(Pst, rk=cx.P("Rpl_" + rkn, np.where(b.drop, -1e9, rkey), "det", cx.det)["rk"])
                    sk = resolve(b, fl, rkn, Pst, P2["rk"], qb)
                    sl = R5.fill(E, P2, qb, sk, cx.det, size, 3, RK, b.keep & rl_reg & have)
                    won0, mm0 = E.won.copy(), E.mm.copy(); E.won = awon; E.mm = np.ones(E.n); price0 = RP.PRICE; RP.PRICE = "PP"
                    try: XV, X0, C = R5.settle_exact(E, sl, True)
                    finally: E.won, E.mm = won0, mm0; RP.PRICE = price0
                    cells.append((XV, X0, C))
            XVp, Cp = pooled(cells); days = E.days[E.days >= EVD0]; act = Cp > 0
            n_s = Cp.sum() / len(cells)
            roi = 100 * XVp.sum() / max(Cp.sum(), 1e-9)
            tee(f"R6DER|{nm}|rank={rkn}|fill={fl}|PP-flex proxy pay|mean over 9 cells: slips/cell={n_s:.1f} over {int(act.sum())} days with slips (first app day {d0})|ROI={roi:+.1f}|days>0={int((XVp[act] > 0).sum())}/{int(act.sum())}|NOTE only 26/27 data (app boards start 2026-10-20): 25/26 cannot be tested")


# ------------------------------------------------------------------ MODE live (pure python builder-form)
class QS:
    def __init__(s): s.agg = collections.defaultdict(lambda: [0, 0.0, 0, 0.0])
    def ingest(s, legs, blk):
        """legs: list of (bkey, K, hd, pid, v) ; stat rank by (-K, -hd, pid) inside bucket; cells (bucket, r) hold legs with rank <= r (r<=7); blk 1 = 25/26, 2 = 26/27"""
        by = collections.defaultdict(list)
        for l in legs: by[l[0]].append(l)
        for bk, L in by.items():
            L.sort(key=lambda x: (-x[1], -x[2], x[3]))
            for i, l in enumerate(L[:7]):
                for r in range(i + 1, 8):
                    a = s.agg[(bk, r)]; a[2 * (blk - 1)] += 1; a[2 * (blk - 1) + 1] += l[4]
    def qb(s, T, RK):
        out = {}
        for (bk, r), a in s.agg.items():
            if r > RK: continue
            n1, s1, n2, s2 = a; n = n1 + n2
            ok = n >= 60 and (s1 + s2) / n >= T and not (n2 >= 15 and s2 / n2 < T)
            if REQ1 == 1: ok = ok and n1 >= 1
            elif REQ1 == 2: ok = ok and n1 >= 30 and s1 / n1 >= T and n2 >= 15 and s2 / n2 >= T
            if ok: out[bk] = max(out.get(bk, 0), r)
        return out
    def pv(s, bk, r):
        a = s.agg.get((bk, r)); n = (a[0] + a[2]) if a else 0
        return (a[1] + a[3]) / n if n else 0.5


def pick_day(legs, qs, T, RK, size, ns, fill, afield="hand"):
    """THE BUILDER SPEC (pure python). legs: dicts bkey,pid,K,hd,hand,sr,team,... already filtered to placeable (flag drop BEFORE rank), line types regular+lower_payout.
    returns list of slips (lists of leg dicts)"""
    by = collections.defaultdict(list)
    for l in legs: by[l["bkey"]].append(l)
    qb = qs.qb(T, RK); cands = []
    for bk, L in by.items():
        L.sort(key=lambda x: (-x["K"], -x["hd"], x["pid"]))
        for i, l in enumerate(L):
            l["rank"] = i + 1
            if bk in qb and l["rank"] <= min(RK, qb[bk]) and l["team"] is not None: cands.append(l)
    for l in cands:
        r = min(l["rank"], qb[l["bkey"]]); l["shr"] = .4 * qs.pv(l["bkey"], r) + .3 + 1e-4 * l["K"]
    tie = lambda x: (-x["hd"], x["pid"])
    if fill == "base": order = sorted(cands, key=lambda x: (-x["K"],) + tie(x))
    elif fill == "hand": order = sorted(cands, key=lambda x: (-x["hand"],) + tie(x))
    else:
        a_f = {"rav_hand_shr": "hand", "rav_sr_shr": "sr", "rav_hd_shr": "hd", "rav_k_shr": "K"}[fill]
        ra = {id(l): i for i, l in enumerate(sorted(cands, key=lambda x: (-x[a_f],) + tie(x)))}
        rb = {id(l): i for i, l in enumerate(sorted(cands, key=lambda x: (-x["shr"],) + tie(x)))}
        for l in cands: l["rav"] = -(ra[id(l)] + rb[id(l)]) + 1e-6 * l["K"]
        order = sorted(cands, key=lambda x: (-x["rav"],) + tie(x))
    slips = []; sets = []; pc = {}
    for _ in range(ns):
        cur = []; ts = set(); ps = set()
        for l in order:
            if len(cur) == size: break
            p = l["pid"]
            if l["team"] in ts or p in ps or pc.get(p, 0) >= 2: continue
            if any(len(ps & u) + (1 if p in u else 0) > 1 for u in sets): continue
            cur.append(l); ts.add(l["team"]); ps.add(p)
        if len(cur) < size: break
        slips.append(cur); sets.append(ps)
        for l in cur: pc[l["pid"]] = pc.get(l["pid"], 0) + 1
    return slips


def py_history(b, T, RK, size, ns, fill, pre=True):
    """independent pure-python replay over the engine frame (daily requalification); returns sl dict dn -> list of lists of row ids (b-frame indices)"""
    df = b.df; dn = df.dn.values; order = np.argsort(dn, kind="stable"); qs = QS(); sl = {}
    pid = df.pid.values; side = df.side.values; prop = df.prop.values; ltp = df.ltp.values; won = df.won.values; mm = b.mm; K = b.K; hd = b.hd; teamv = b.E.teamv
    bs = np.unique(dn[order]); pos = 0; n = len(order)
    for d_ in bs:
        j = pos
        while j < n and dn[order[j]] == d_: j += 1
        idx = order[pos:j]; pos = j
        blk = 2 if d_ >= SPLN else 1
        if d_ >= EVD0:
            legs = []
            for i in idx:
                if not b.keep[i]: continue
                legs.append(dict(i=int(i), bkey=(side[i], prop[i], ltp[i]), pid=pid[i], K=K[i], hd=hd[i], hand=b.hand[i], sr=b.sr[i], team=teamv[i]))
            if not pre:  # post-rank drop semantics are not expressible in the spec; only pre is
                raise SystemExit("pre only")
            sl[int(d_)] = [[l["i"] for l in s_] for s_ in pick_day(legs, qs, T, RK, size, ns, fill)]
        qs.ingest([((side[i], prop[i], ltp[i]), K[i], hd[i], pid[i], float(won[i] * mm[i])) for i in idx], blk)
    return sl


def mode_live_hist():
    conn, df = prep_df("underdog", "ps")
    drop, unver, inwin = R5.flag_mask(conn, df); df["drop"] = drop
    b = Bundle(df, True, drop); E = b.E
    for st, (size, flex, ns) in (("UD2", ST["UD2"]), ("UD4", ST["UD4"])):
        for T, RK in ((.55, 4), (.54, 5)):
            for fill in ("rav_hand_shr", "base"):
                XV, X0, C, sl = run(b, "K", fill, T, RK, size, ns, flex, pre=True)
                sp = py_history(b, T, RK, size, ns, fill)
                XVp, X0p, Cp = R5.settle_exact(E, sp, flex)
                o = overlap(sl, sp)
                same_days = sum(1 for dn_ in set(sl) | set(sp) if sorted(map(sorted, sl.get(dn_, []))) == sorted(map(sorted, sp.get(dn_, []))))
                alld = len(set(sl) | set(sp))
                tee(f"R6EQ|{st}|T{T}|RK{RK}|fill={fill}|numpy engine {fmt_s(R5.stats(E, XV, C))}")
                tee(f"R6EQ|{st}|T{T}|RK{RK}|fill={fill}|pure-python builder spec {fmt_s(R5.stats(E, XVp, Cp))}|leg Jaccard={o[0]:.4f}|identical slips={o[1]:.4f}|identical days={same_days}/{alld}")


# ------------------------------------------------------------------ MODE live: board_roi live rows, forward test vs actual grades
PROPS_OK = {"points": lambda r: r[0], "rebounds": lambda r: r[1], "assists": lambda r: r[2], "reb_ast": lambda r: (r[1] or 0) + (r[2] or 0), "oreb": lambda r: r[3],
            "threes_made": lambda r: r[4], "pra": lambda r: (r[0] or 0) + (r[1] or 0) + (r[2] or 0), "pts_reb": lambda r: (r[0] or 0) + (r[1] or 0), "pts_ast": lambda r: (r[0] or 0) + (r[2] or 0),
            "stocks": lambda r: (r[5] or 0) + (r[6] or 0), "steals": lambda r: r[5], "blocks": lambda r: r[6], "turnovers": lambda r: r[7],
            "double_double": lambda r: r[9], "triple_double": lambda r: r[10], "fantasy_score": lambda r: r[11]}
STDP_L = {"points", "rebounds", "assists", "threes_made", "steals", "blocks", "stocks", "pra", "pts_reb", "pts_ast", "reb_ast", "turnovers"}
GLP_L = STDP_L | {"double_double", "triple_double", "fantasy_score"}
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}}


def hand_emul(hd, cert, mult):
    roi = hd * mult - 1.0; fl = roi - mult * 0.0162
    c = cert if cert is not None and not (isinstance(cert, float) and math.isnan(cert)) else hd * 100
    return float(min(100, max(0, .55 * c + .45 * min(100, max(0, 60 + 300 * (.7 * roi + .3 * fl))))))


def day_flags(conn, d):
    rows = conn.execute("""select player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by player, base_market, line) mx
        from nba_market.ud_line_flags where game_date=%s) t where fetched_at=mx group by 1,2,3""", (d,)).fetchall()
    return {(R5.norm(p), bm, round(float(l), 2)): (bool(pr), bool(h)) for p, bm, l, pr, h in rows}


def board_day(conn, d, names, flags, team):
    rows = conn.execute("""select replace(player_id,'nba_',''), prop, side, line_type, line, mult, hit_rate_est, hit_rate_d, score_roi, score_certified from nba_score.board_roi
        where game_date=%s and app='underdog' and hit_rate_est is not null and mult is not null""", (d,)).fetchall()
    out = []; nd = nu = 0
    for pid, prop, side, lt, line, mult, hre, hdv, sroi, cert in rows:
        mult = float(mult); hd = float(hdv) if hdv is not None else float(hre); mm = mult / 1.7857
        bm = PROP2 .get(prop); f = flags.get((R5.norm(names.get(pid)), bm, round(float(line), 2))) if bm else None
        flagged = bool(f and (f[0] or f[1])); nu += (f is None)
        out.append(dict(pid=pid, prop=prop, side=side, lt=lt, line=float(line), mult=mult, mm=mm, hre=float(hre), hd=hd, hand=float(sroi) if sroi is not None else None,
                        hand_e=hand_emul(hd, None if cert is None else float(cert), mult), cert=cert, K=hd * mm, bkey=(side, prop, lt), team=team.get(pid), flagged=flagged))
        nd += flagged
    return out, nd, nu


PROP2 = R5.PROP2MKT


def grade_legs(conn, d, legs):
    gl = {}
    for r in conn.execute("""select replace(player_id,'nba_',''), pts, reb, ast, oreb, fg3m, stl, blk, tov, min, dd2, td3, nba_fantasy_pts from nba_stats.player_game_log where game_date=%s and coalesce(min,0)>0""", (d,)):
        gl[r[0]] = r[1:]
    for l in legs:
        f = PROPS_OK.get(l["prop"])
        if f is None: l["res"] = "U"; continue
        r = gl.get(l["pid"])
        if r is None: l["res"] = "V"; continue
        v = f(r)
        if v is None: l["res"] = "U"; continue
        if float(v) == l["line"]: l["res"] = "V"; continue
        l["res"] = "W" if ((v > l["line"]) == (l["side"] == "Over")) else "L"


def slip_profit(size, legs):
    if any(l["res"] == "U" for l in legs): return None
    rem = [l for l in legs if l["res"] != "V"]; n = len(rem)
    if n < 2: return 0.0
    hits = sum(1 for l in rem if l["res"] == "W"); mm_all = float(np.prod([l["mm"] for l in rem])); mm_w = float(np.prod([l["mm"] for l in rem if l["res"] == "W"])) if hits else 0.0
    if size == 2 or n == 2: return (3.5 * mm_all - 1.0) if hits == n else -1.0
    tab = UDF.get(n, {}); return tab.get(hits, 0.0) * (mm_all if hits == n else mm_w) - 1.0


def mode_live():
    conn0, df = prep_df("underdog", "ps")
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    hist_max = df.d.max(); tee(f"R6LIVE|legs_graded (UD, ex-playoff) last date={hist_max} - qualification history is frozen at this date unless fresh live results are ingested")
    live_days = [r[0] for r in conn.execute("select distinct game_date from nba_score.board_roi where app='underdog' and game_date>=date '2026-12-16' order by 1")]
    # per-day tuples of history, ascending
    dn = df.dn.values; order = np.argsort(dn, kind="stable"); mm = (df.mult_x if "mult_x" in df else df.mult).values / 1.7857
    K = df.hdx.values * mm; hd = df.hdx.values; won = df.won.values
    side = df.side.values; prop = df.prop.values; ltp = df.ltp.values; pid = df.pid.values; dd = df.d.values
    byday = collections.OrderedDict()
    for i in order: byday.setdefault(dd[i], []).append(i)
    qs_stale = QS(); qs_fresh = QS(); fed = set()
    def feed(qs, d_, rows_):
        qs.ingest(rows_, 2 if d_ >= D("2026-07-01") else 1)
    hist_rows = {d_: [((side[i], prop[i], ltp[i]), K[i], hd[i], pid[i], float(won[i] * mm[i])) for i in ix] for d_, ix in byday.items()}
    graded_live = {}
    tot = collections.defaultdict(lambda: [0, 0.0, 0, 0])   # (set,fill,qs) -> slips, units, graded days, days
    picks_store = {}
    SPECS = [("UD2", 2, False, 3, .55, 4), ("UD4", 4, True, 3, .55, 4)]
    FILLS = [("base", "hand"), ("rav_hand_shr", "hand"), ("rav_hand_shr", "hand_e"), ("rav_hd_shr", "hand"), ("hand", "hand")]
    for d in live_days:
        for d_, rows_ in hist_rows.items():
            if d_ < d and d_ not in fed: feed(qs_stale, d_, rows_); feed(qs_fresh, d_, rows_); fed.add(d_)
        for d_, rows_ in graded_live.items():
            if d_ < d and ("g", d_) not in fed: feed(qs_fresh, d_, rows_); fed.add(("g", d_))
        team = {}
        for p_, t_ in conn.execute("""select distinct on (replace(player_id,'nba_','')) replace(player_id,'nba_',''), team_id from nba_stats.player_game_log where game_date<=%s order by 1, game_date desc""", (d,)): team[p_] = t_
        flags = day_flags(conn, d)
        legs, ndrop, nunv = board_day(conn, d, names, flags, team)
        rl = [l for l in legs if l["lt"] in ("regular", "lower_payout") and not l["flagged"]]
        graded = d <= conn.execute("select max(game_date) from nba_stats.player_game_log").fetchone()[0]
        if graded: grade_legs(conn, d, legs)
        emu = [abs(l["hand"] - l["hand_e"]) for l in legs if l["hand"] is not None]
        tee(f"R6LIVE|{d}|board legs={len(legs)}|rl placeable={len(rl)}|flag-dropped={ndrop}|unverifiable={nunv}|graded={graded}|hand stored vs emulated mean|d|={np.mean(emu):.3f} max={np.max(emu):.3f}|hist days fed stale={len([x for x in fed if not isinstance(x, tuple)])}")
        if graded:
            graded_live[d] = [(l["bkey"], l["K"], l["hd"], l["pid"], (1.0 if l["res"] == "W" else 0.0) * l["mm"]) for l in legs if l["res"] in ("W", "L")]
        for qn, qs in (("stale", qs_stale), ("fresh", qs_fresh)):
            for un in ("all", "gl", "std"):
                pool = rl if un == "all" else [l for l in rl if l["prop"] in (GLP_L if un == "gl" else STDP_L)]
                for st, size, flex, ns, T, RK in SPECS:
                    for fill, hf in FILLS:
                        if qn == "fresh" and (fill, hf) not in (("rav_hand_shr", "hand"), ("base", "hand")): continue
                        L2 = [dict(l, hand=(l["hand"] if hf == "hand" else l["hand_e"]), sr=l["hand"] if l["hand"] is not None else l["hand_e"]) for l in pool]
                        for l in L2:
                            if l["hand"] is None: l["hand"] = l["hand_e"]
                        sl = pick_day(L2, qs, T, RK, size, ns, fill)
                        picks_store[(d, qn, un, st, fill, hf)] = sl
                        res = []
                        for k, s_ in enumerate(sl, 1):
                            pr = slip_profit(size, s_) if graded else None
                            res.append(pr)
                            if qn == "stale" and fill in ("rav_hand_shr", "base") and hf == "hand":
                                tee(f"R6LIVE|{d}|{un}|{st}|{fill}|slip{k}|" + ",".join(f"{l['side'][0]}.{l['prop']}.{l['lt'][0]}:{names.get(l['pid'])}@{l['line']}:{l.get('res', '?')}" for l in s_) + f"|profit={pr if pr is None else round(pr, 2)}")
                        t = tot[(un, st, fill, hf, qn)]; t[3] += 1
                        t[0] += len(sl)
                        if graded:
                            okp = [x for x in res if x is not None]; t[1] += sum(okp); t[2] += len(okp)
    # totals
    for (un, st, fill, hf, qn), t in sorted(tot.items()):
        tee(f"R6LIVETOT|univ={un}|{st}|fill={fill}|hand={hf}|qual={qn}|days={t[3]}|slips built={t[0]}|slips gradable={t[2]}|units={t[1]:+.2f}|ROI={100 * t[1] / max(t[2], 1):+.1f}% (1u/slip over gradable slips; tiny sample)")
    # overlaps
    def legset(sl): return {(l["pid"], l["prop"], l["side"]) for s_ in sl for l in s_}
    for st, size, flex, ns, T, RK in SPECS:
        for (fa, ha), (fb, hb), lab in ((("rav_hand_shr", "hand"), ("rav_hand_shr", "hand_e"), "stored hand vs emulated hand"), (("rav_hand_shr", "hand"), ("base", "hand"), "rav_hand_shr vs base K"), (("rav_hand_shr", "hand"), ("rav_hd_shr", "hand"), "rav_hand_shr vs rav_hd_shr (no score)")):
            js = []; ids = 0; nn = 0
            for d in live_days:
                a = picks_store.get((d, "stale", "all", st, fa, ha)); b_ = picks_store.get((d, "stale", "all", st, fb, hb))
                if a is None or b_ is None: continue
                A, B = legset(a), legset(b_)
                if A or B: js.append(len(A & B) / max(len(A | B), 1))
                ids += sorted(map(lambda s_: tuple(sorted(l["pid"] for l in s_)), a)) == sorted(map(lambda s_: tuple(sorted(l["pid"] for l in s_)), b_)); nn += 1
            tee(f"R6LIVEOVL|{st}|{lab}|mean leg Jaccard over days={np.mean(js) if js else float('nan'):.3f}|identical-slip days={ids}/{nn}")
        for d in live_days:
            a = picks_store.get((d, "stale", "all", st, "rav_hand_shr", "hand")); c = picks_store.get((d, "fresh", "all", st, "rav_hand_shr", "hand"))
            if a is not None and c is not None:
                A, B = legset(a), legset(c); tee(f"R6LIVEOVL|{st}|{d}|stale-vs-fresh qualification (rav_hand_shr)|Jaccard={len(A & B) / max(len(A | B), 1):.3f}|legs {len(A)} / {len(B)}")
    # actual v3.6 final_slips for the same days, graded here with the same grader (their own status stays 'pending' in the table)
    fs = collections.defaultdict(list)
    for r in conn.execute("""select game_date, cand, structure, status, profit, stake, legs from nba_score.final_slips where app='underdog' and game_date>=date '2026-12-16' order by 1,2"""):
        legsj = r[6] if isinstance(r[6], list) else json.loads(r[6])
        fs[r[0]].append((r[1], r[2], r[3], r[4], r[5], legsj))
    glmax = conn.execute("select max(game_date) from nba_stats.player_game_log").fetchone()[0]; agg = collections.defaultdict(lambda: [0, 0, 0.0])
    for d, L in fs.items():
        for cand, struct, status, prof, stake, legsj in L:
            ll = [dict(pid=x["pid"], prop=x["prop"], side=x["side"], line=float(x["line"]), mm=(float(x["mult"]) / 1.7857 if x.get("mult") else float(x.get("factor") or 1.7857) / 1.7857)) for x in legsj]
            if d <= glmax: grade_legs(conn, d, ll)
            size = len(ll); pr = slip_profit(size, ll) if d <= glmax else None
            key = ("2" if size == 2 else "4")
            a = agg[key]; a[0] += 1
            if pr is not None: a[1] += 1; a[2] += pr
            tee(f"R6FINAL|{d}|{cand}|{struct}|table status={status}|table profit={prof}|stake={stake}|our grade: " + ",".join(f"{x['side'][0]}.{x['prop']}@{x['line']}:{x.get('res', '?')}" for x in ll) + f"|profit={pr if pr is None else round(pr, 2)}")
    for k, a in agg.items(): tee(f"R6FINALTOT|actual v3.6 {k}-pick slips 12-16..12-21: slips={a[0]} gradable={a[1]} units={a[2]:+.2f} ROI={100 * a[2] / max(a[1], 1):+.1f}%")


def main():
    if MODE == "ud": mode_matrix("underdog")
    elif MODE == "pp": mode_matrix("prizepicks")
    elif MODE == "po": mode_po()
    elif MODE == "der": mode_der()
    elif MODE == "eq": mode_live_hist()
    elif MODE == "live": mode_live()
    else: raise SystemExit("bad MODE")


if __name__ == "__main__": main()
