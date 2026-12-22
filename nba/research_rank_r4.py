#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 4 (front: trailings & rankings). Reuses nba/research_rank_r3.py engine (walk-forward monthly cells, prior months only).
EXACT builder v3.4 logic: K = hit_rate(hd, else hre) x MM/1.7857 (UD) or hd (others) for BOTH bucket rank (rank-in-day within side|prop|line_type) and fill sort;
qualification = pooled n>=60 and v=avg(won*MM)>=T with 26/27 veto (n2>=15 and v2<T)  == r3 rule B60; fill: cap 2/player, <=1 shared player between slips, distinct team in slip;
deterministic tie-break (-hd, pid asc) as in the builder; 3.5% void Monte Carlo (honest numbers use XV).
MODE=sweep  STRUCT=UD2|UD4|PP5 : T .535-.56 x RK 3-5 (det tie-break and 3-seed random mean), ROI CI, losing days, run, DD, and UD2+UD4 combined with the shared-player rule
MODE=nested STRUCT=...        : nested walk-forward over rule (B60,A60,R30,EB50/100/200) x T x RK
MODE=tie    : tie statistics + secondary-key concordance + pipeline tie-break tests
MODE=norm   : UD multiplier normalisation by season/line type
MODE=flags  : live-vs-emulation: D vs F keys, mismatch scenario, calibration, power for a 2-week check
Env: MODE STRUCT TAG NP NSEED BOOT"""
import os, collections, datetime as dt, math
import numpy as np, pandas as pd
os.environ.setdefault("MODE", "sweep")
import research_rank_r3 as R3
RP = R3.RP; tee = RP.tee; D = R3.D
MODE = os.environ["MODE"]; STRUCT = os.environ.get("STRUCT", "UD2")
RP.TAG = os.environ.get("TAG", "r4_" + MODE + ("_" + STRUCT if MODE in ("sweep", "nested") else ""))
R3.NP = int(os.environ.get("NP", "6")); NSEED = int(os.environ.get("NSEED", "3")); BOOT = int(os.environ.get("BOOT", "1000"))
EVD0 = D("2025-12-01").toordinal(); SPLN = R3.SPL.toordinal()
ST = {"UD2": ("underdog", "UD", None, 2, False, 3), "UD4": ("underdog", "UD", None, 4, True, 3), "PP5": ("prizepicks", "PP", ["regular"], 5, True, 3)}
BASE = {"UD2": (.54, 5), "UD4": (.545, 4), "PP5": (.55, 5)}
B60 = R3.RULES["B60"]
RULESN = {"B60": B60, "A60": R3.RULES["A60"], "R30": R3.RULES["R30"], "EB50": dict(kind="eb", k=50, cmin=10), "EB100": dict(kind="eb", k=100, cmin=10), "EB200": dict(kind="eb", k=200, cmin=10)}


def load4(name, extra=True):
    app, price, lts, size, flex, ns = ST[name]
    conn, df0, _ = R3.load(app, price, lts)
    df = R3.add_live(conn, df0, app)
    if extra:
        rows = conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line, line_type, breakeven, sample_n from nba_research.legs_graded
            where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
        x = pd.DataFrame(rows, columns=["d", "pid", "prop", "side", "line", "ltp", "be", "sn"])
        for c in ("line", "be", "sn"): x[c] = x[c].astype(float)
        x = x.drop_duplicates(["d", "pid", "prop", "side", "line", "ltp"])
        n0 = len(df); df = df.merge(x, on=["d", "pid", "prop", "side", "line", "ltp"], how="left"); assert len(df) == n0
    df = df.reset_index(drop=True)
    df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values)
    return conn, df


def mkE(df):
    E = R3.Eng(df, df.team.values); return E


def ties_det(E):
    pr = pd.Series(E.pid).rank(method="dense").values
    o = np.lexsort((pr, -E.df.hdx.values)); t = np.empty(E.n); t[o] = np.arange(E.n); return t


def ties_rand(E, sd): return np.random.RandomState(100 + sd).rand(E.n)


def fill4(E, P, qb, sk, tbs, size, ns, RK, prior=None, CAP=2, SHARE=1):
    sel = (P["rk"] <= qb[E.mi, E.b]) & (P["rk"] <= RK) & E.team & (E.dn >= EVD0)
    ix = np.where(sel)[0]; sk = np.where(np.isfinite(sk), sk, -1e9)
    o = np.lexsort((tbs[ix], -sk[ix])); ix = ix[o]
    byday = collections.defaultdict(list)
    for i in ix: byday[E.dn[i]].append(i)
    res = {}
    for dn in E.days[E.days >= EVD0]:
        L = byday.get(dn, []); slips = []; sets = []; pc = {}
        if prior and dn in prior:
            for sl in prior[dn]:
                u = {E.pc[i] for i in sl}; sets.append(u)
                for p in u: pc[p] = pc.get(p, 0) + 1
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for i in L:
                if len(cur) == size: break
                p = E.pc[i]
                if E.teamv[i] in ts or p in ps or pc.get(p, 0) >= CAP: continue
                if any(len(ps & u) + (1 if p in u else 0) > SHARE for u in sets): continue
                cur.append(i); ts.add(E.teamv[i]); ps.add(p)
            if len(cur) < size: break
            slips.append(cur); sets.append(ps)
            for i in cur: pc[E.pc[i]] = pc.get(E.pc[i], 0) + 1
        res[dn] = slips
    return res


class Ctx:
    def __init__(s, E, K):
        s.E = E; s.K = K; s.cache = {}; s.det = ties_det(E); s.rnd = [("r%d" % i, ties_rand(E, i)) for i in range(NSEED)]

    def P(s, kname, key, tie_id, tbk):
        k = (kname, tie_id)
        if k not in s.cache: s.cache[k] = s.E.prep(key, tbk)
        return s.cache[k]

    def run(s, rule, T, RK, size, ns, flex, mode="det", kname="K", key=None, skey=None, prior=None, qkname=None, qkey=None, want_slips=False):
        """mode det | rand. returns X, C, XV (mean over seeds for rand). qkname/qkey: qualification cells from another ranking (mismatch scenario)."""
        key = s.K if key is None else key; skey = key if skey is None else skey
        ties = [("det", s.det)] if mode == "det" else list(s.rnd)
        Xs, Cs, XVs, SL = [], [], [], None
        for tid, tbk in ties:
            P = s.P(kname, key, tid, tbk)
            Pq = P if qkname is None else s.P(qkname, qkey, tid, tbk)
            qb = s.E.qual(Pq, rule, T, RK)
            sl = fill4(s.E, P, qb, skey, tbk, size, ns, RK, prior=prior)
            X, C, XV = s.E.settle(sl, EVD0, flex, True); Xs.append(X); Cs.append(C); XVs.append(XV); SL = sl
        r = (np.mean(Xs, 0), np.mean(Cs, 0), np.mean(XVs, 0))
        return r + (SL,) if want_slips else r


def S(E, XV, C):
    days = E.days[E.days >= EVD0]; return RP.stats(XV, C, days, days >= SPLN)


def F(s): return f"spd={s['spd']:.2f}|d={s['days']}|ROI={s['roi']:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}"


def mkK(E):
    return E.df.hdx.values * E.mm


def sweep():
    app, price, lts, size, flex, ns = ST[STRUCT]
    conn, df = load4(STRUCT, extra=False); E = mkE(df); C_ = Ctx(E, mkK(E))
    tee(f"R4SWEEP|{STRUCT}|legs={E.n}|days={len(E.days)}")
    bT, bRK = BASE[STRUCT]; Ts = sorted(set([float(x) for x in os.environ["TS"].split(",")] + [bT])) if os.environ.get("TS") else [.535, .54, .545, .55, .555, .56]; res = {}
    for T in Ts:
        for RK in (3, 4, 5):
            for mode in ("det", "rand"):
                X, C, XV = C_.run(B60, T, RK, size, ns, flex, mode); res[(T, RK, mode)] = (X, C, XV)
    for mode in ("det", "rand"):
        X0, C0, XV0 = res[(bT, bRK, mode)]
        for (T, RK, m), (X, C, XV) in res.items():
            if m != mode: continue
            s = S(E, XV, C); (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
            tee(f"R4SWEEP|{STRUCT}|{mode}|T={T}|RK={RK}|{F(s)}|ROI CI[{lo:+.0f},{hi:+.0f}]|vs base(T{bT},RK{bRK}) dROI CI[{dlo:+.0f},{dhi:+.0f}] P>0={pg:.2f}")
    # marginals
    for mode in ("det", "rand"):
        for T in Ts:
            rr = [S(E, res[(T, RK, mode)][2], res[(T, RK, mode)][1]) for RK in (3, 4, 5)]
            tee(f"R4SWEEP|{STRUCT}|{mode}|MARG_T|T={T}|meanROI={np.mean([r['roi'] for r in rr]):+.1f}|25/26={np.mean([r['r26'] for r in rr]):+.1f}|26/27={np.mean([r['r27'] for r in rr]):+.1f}|lose={np.mean([r['lose'] for r in rr]):.0f}%|DD={np.mean([r['dd'] for r in rr]):.1f}|minROI={min(r['roi'] for r in rr):+.1f}")
        for RK in (3, 4, 5):
            rr = [S(E, res[(T, RK, mode)][2], res[(T, RK, mode)][1]) for T in Ts]
            tee(f"R4SWEEP|{STRUCT}|{mode}|MARG_RK|RK={RK}|meanROI={np.mean([r['roi'] for r in rr]):+.1f}|25/26={np.mean([r['r26'] for r in rr]):+.1f}|26/27={np.mean([r['r27'] for r in rr]):+.1f}|lose={np.mean([r['lose'] for r in rr]):.0f}%")
    # three-season-ish stability: quarterly ROI of the base and T.55 cells (rand mean)
    days = E.days[E.days >= EVD0]; q = np.array([dt.date.fromordinal(int(d)).strftime("%Y-%m") for d in days])
    for T, RK in ((bT, bRK), (.55, bRK), (.55, 4)):
        X, C, XV = res[(T, RK, "rand")]; parts = []
        for ym in sorted(set(q)):
            m = q == ym
            if C[m].sum(): parts.append(f"{ym}:{100 * XV[m].sum() / C[m].sum():+.0f}({int(C[m].sum())})")
        tee(f"R4SWEEP|{STRUCT}|MONTHLY|T={T}|RK={RK}|" + " ".join(parts))
    if STRUCT == "UD2" and not os.environ.get("TS"):  # combined UD2 then UD4 with the shared-player rule across both (builder)
        conn2, df2 = load4("UD4", extra=False); E2 = mkE(df2); C2 = Ctx(E2, mkK(E2))
        for (T2, R2, T4, R4) in ([tuple(float(y) if "." in y else int(y) for y in c.split(":")) for c in os.environ["COMBOS"].split(",")] if os.environ.get("COMBOS") else ((.54, 5, .545, 4), (.55, 5, .55, 4), (.545, 5, .545, 4), (.55, 4, .55, 4), (.545, 4, .55, 4), (.55, 5, .545, 4), (.54, 5, .55, 4), (.55, 5, .55, 3))):
            allr = list(C2.rnd); outs = []
            for lab, ties in (("det", [("det", C2.det)]),) + tuple(("r%d" % i, [allr[i]]) for i in range(NSEED)):
                saved = C2.rnd; C2.rnd = ties
                md = "det" if lab == "det" else "rand"
                X2, Cc2, XV2, sl2 = C2.run(B60, T2, R2, 2, 3, False, md, want_slips=True)
                X4, Cc4, XV4, sl4 = C2.run(B60, T4, R4, 4, 3, True, md, prior=sl2, want_slips=True)
                C2.rnd = saved
                outs.append((XV2 * 0.5 + XV4 * 0.5, Cc2 * 0.5 + Cc4 * 0.5, Cc2 + Cc4))
            days = E2.days[E2.days >= EVD0]
            for lab, idxs in (("det", [0]), ("rand-mean", list(range(1, 1 + NSEED)))):
                XVt = np.mean([outs[i][0] for i in idxs], 0); Cs_ = np.mean([outs[i][1] for i in idxs], 0); Ct = np.mean([outs[i][2] for i in idxs], 0)
                s = RP.stats(XVt, Cs_, days, days >= SPLN)
                tee(f"R4SWEEP|COMBO UD2(T{T2},RK{R2})+UD4(T{T4},RK{R4}) shared-player stake .5/.5 {lab}|slips/day={Ct[Ct > 0].mean():.2f}|ROI={s['roi']:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD(units)={s['dd']:.1f}|days={s['days']}")


def configs():
    out = []
    for rn in RULESN:
        for T in (.535, .54, .545, .55, .555, .56):
            for RK in (3, 4, 5): out.append((rn, T, RK))
    return out


def sel_stats(E, sel_days_mask, XV, C):
    days = E.days[E.days >= EVD0]
    s = RP.stats(XV[sel_days_mask], C[sel_days_mask], days[sel_days_mask], days[sel_days_mask] >= SPLN); return s


def nested():
    app, price, lts, size, flex, ns = ST[STRUCT]
    conn, df = load4(STRUCT, extra=False); E = mkE(df); C_ = Ctx(E, mkK(E)); R3.NP = int(os.environ.get("NP", "4"))
    cfg = configs(); res = {}
    for c in cfg:
        X, C, XV = C_.run(RULESN[c[0]], c[1], c[2], size, ns, flex, "rand"); res[c] = (C, XV)
    days = E.days[E.days >= EVD0]; dm = {int(d): int(m) for d, m in zip(E.dn, E.mi)}; dmi = np.array([dm[int(d)] for d in days])
    tee(f"R4NEST|{STRUCT}|configs={len(cfg)}|eval days={len(days)}|months {dmi.min()}..{dmi.max()}")
    def crit(c, m, kind):
        Cc, XVc = res[c]; k = dmi < m; act = k & (Cc > 0)
        if act.sum() < 30: return None
        if kind == "roi": return XVc[k].sum() / Cc[k].sum()
        pd_ = XVc[act] / Cc[act]; return pd_.mean() / (pd_.std() / math.sqrt(len(pd_)) + 1e-9)
    for label, flt in (("ALL(rule,T,RK)", lambda c: True), ("B60 only (T,RK)", lambda c: c[0] == "B60"), ("B60 RK=builder (T only)", lambda c: c[0] == "B60" and c[2] == BASE[STRUCT][1]), ("rules only at base T/RK", lambda c: c[1] == BASE[STRUCT][0] and c[2] == BASE[STRUCT][1])):
        cs = [c for c in cfg if flt(c)]
        for kind in ("roi", "tstat"):
            for k in (1, 5, 10):
                if k > len(cs): continue
                XVn = np.zeros(len(days)); Cn = np.zeros(len(days)); picks = collections.Counter(); avail = np.zeros(len(days), bool)
                for m in sorted(set(dmi.tolist())):
                    sc = [(crit(c, m, kind), c) for c in cs]; sc = [(v, c) for v, c in sc if v is not None]
                    if not sc: continue
                    sc.sort(key=lambda x: -x[0]); top = [c for _, c in sc[:k]]; mk = dmi == m; avail |= mk
                    for c in top:
                        Cc, XVc = res[c]; XVn[mk] += XVc[mk] / len(top); Cn[mk] += Cc[mk] / len(top); picks[c] += 1
                if not avail.any(): continue
                s = RP.stats(XVn[avail], Cn[avail], days[avail], days[avail] >= SPLN)
                # null: mean of all configs in filter over the same days; and base config
                nullr = np.mean([res[c][1][avail].sum() / max(res[c][0][avail].sum(), 1e-9) for c in cs]) * 100
                bc = (("B60",) + BASE[STRUCT]); bX = res[bc][1][avail].sum() / max(res[bc][0][avail].sum(), 1e-9) * 100
                pk = ", ".join(f"{c[0]}/T{c[1]}/RK{c[2]}x{n}" for c, n in picks.most_common(3))
                tee(f"R4NEST|{STRUCT}|{label}|crit={kind}|k={k}|days={int(avail.sum())}|NESTED ROI={s['roi']:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}|mean-all-configs={nullr:+.1f}|builder base cfg={bX:+.1f}|top picks {pk}")
    # per-config table over the later part of the sample (same days as nested start): fixed cells for reference
    avail = dmi >= int(np.percentile(dmi, 40))
    rows = []
    for c in cfg:
        Cc, XVc = res[c]
        if Cc[avail].sum() > 0: rows.append((100 * XVc[avail].sum() / Cc[avail].sum(), c))
    rows.sort(reverse=True)
    tee(f"R4NEST|{STRUCT}|later-60%-days fixed cells top5: " + "; ".join(f"{c[0]}/T{c[1]}/RK{c[2]} {r:+.1f}" for r, c in rows[:5]) + " | bottom3: " + "; ".join(f"{c[0]}/T{c[1]}/RK{c[2]} {r:+.1f}" for r, c in rows[-3:]))
    # rule x T marginal mean over RK (full period)
    for rn in RULESN:
        tee(f"R4NEST|{STRUCT}|MARG rule={rn}|" + " ".join(f"T{T}:{np.mean([100 * res[(rn, T, RK)][1].sum() / max(res[(rn, T, RK)][0].sum(), 1e-9) for RK in (3, 4, 5)]):+.1f}" for T in (.535, .54, .545, .55, .555, .56)))


def tie():
    from collections import defaultdict
    for name in ("UD4", "PP5"):
        conn, df = load4(name); E = mkE(df); app = ST[name][0]; K = mkK(E)
        reg = (df.ltp.values == "regular")
        # --- tie statistics: days with a tie inside the top-5 of any bucket / of the day's regular top-5
        for kn, key in (("hre(F-fitted)", df.hre.values), ("hd(live D)", df.hdx.values), ("K=hd*mm", K)):
            o = np.lexsort((-np.nan_to_num(key, nan=-1e9), E.b, E.dn)); g = E.dn[o] * 10000 + E.b[o]; st = np.r_[True, g[1:] != g[:-1]]
            i0 = np.maximum.accumulate(np.where(st, np.arange(E.n), 0)); rk = np.empty(E.n, int); rk[o] = np.arange(E.n) - i0 + 1
            m = (rk <= 5) & (reg if name == "PP5" else np.ones(E.n, bool)); t = pd.DataFrame({"g": E.dn[m] * 10000 + E.b[m], "dn": E.dn[m], "k": np.round(key[m], 9)})
            tg = t.groupby("g").k.agg(lambda x: x.nunique() < len(x)).mean(); td = t.groupby("g").k.agg(lambda x: x.nunique() < len(x)).groupby(t.groupby("g").dn.first()).any().mean()
            tee(f"R4TIE|{name}|tie share|key={kn}|bucket-days with a tie in top5={tg:.3f}|days with such a tie={td:.3f}")
        # --- concordance of secondary keys inside groups (rank<=7 by K): group = same day,bucket and (a) same F-hre (b) K within bin .004
        conn_ = conn; P_, tm = RP.load_log(conn_); Ftr = RP.trailing(df, P_); vn = RP.VN
        ew10 = Ftr[:, vn.index("ew10")]; w10 = Ftr[:, vn.index("win10_30_60")]
        gl = conn_.execute("select replace(player_id,'nba_',''), game_date, coalesce(min,0) from nba_stats.player_game_log where coalesce(min,0)>0 and game_date>=date '2024-07-01' order by 1,2").fetchall()
        mp = defaultdict(lambda: ([], [])); [(mp[r[0]][0].append(r[1].toordinal()), mp[r[0]][1].append(float(r[2]))) for r in gl]
        min10 = np.full(E.n, np.nan)
        for i, (p, d) in enumerate(zip(df.pid.values, E.dn)):
            if p in mp:
                o_, m_ = mp[p]; k = np.searchsorted(o_, d, "left")
                if k >= 5: min10[i] = np.mean(m_[max(0, k - 10):k])
        sec = {"hd": df.hdx.values, "hit_prob": df.hp.values, "roi_floor": df.rfl.values, "cert": df.cert.values, "sample_n": df.sn.values, "breakeven": df.be.values, "mult": df.mult_x.values if "mult_x" in df else df.mult.values,
               "line": df.line.values, "trail_ew10": ew10, "trail_win10_30_60": w10, "minutes10": min10, "fitted_score_roi": df.sroi.values, "hre_F": df.hre.values}
        o = np.lexsort((np.random.RandomState(1).rand(E.n), -K, E.b, E.dn)); g = E.dn[o] * 10000 + E.b[o]; st = np.r_[True, g[1:] != g[:-1]]
        i0 = np.maximum.accumulate(np.where(st, np.arange(E.n), 0)); rkK = np.empty(E.n, int); rkK[o] = np.arange(E.n) - i0 + 1
        for gdef in ("sameF", "Kbin.004"):
            m = (rkK <= 7) & (reg if name == "PP5" else np.ones(E.n, bool))
            idx = np.where(m)[0]
            gk = (np.round(df.hre.values[idx], 6) if gdef == "sameF" else np.floor(K[idx] / .004))
            gid = pd.Series(list(zip(E.dn[idx], E.b[idx], gk))).factorize()[0]
            order = np.argsort(gid, kind="stable"); idx = idx[order]; gid = gid[order]
            bnd = np.r_[0, np.where(gid[1:] != gid[:-1])[0] + 1, len(gid)]
            tee(f"R4TIE|{name}|{gdef}|groups with >=2 legs={(np.diff(bnd) >= 2).sum()}|legs in them={int(np.diff(bnd)[np.diff(bnd) >= 2].sum())}")
            for kn, kv in sec.items():
                res = {0: [0, 0, collections.defaultdict(lambda: [0, 0])], 1: [0, 0, collections.defaultdict(lambda: [0, 0])]}
                for a, b in zip(bnd[:-1], bnd[1:]):
                    if b - a < 2: continue
                    ii = idx[a:b]; w = df.won.values[ii]; v = kv[ii]; blk = int(E.blk[ii[0]]); dn = E.dn[ii[0]]
                    for x in range(len(ii)):
                        for y in range(x + 1, len(ii)):
                            if w[x] == w[y] or not (np.isfinite(v[x]) and np.isfinite(v[y])) or v[x] == v[y]: continue
                            c = (v[x] > v[y]) == (w[x] > w[y]); res[blk][0 if c else 1] += 1; res[blk][2][dn][0 if c else 1] += 1
                out = []
                for blk, lab in ((0, "25/26"), (1, "26/27")):
                    cn, dn_, byd = res[blk]; n = cn + dn_
                    if n < 30: out.append(f"{lab}: n={n}"); continue
                    arr = np.array(list(byd.values())); rng = np.random.RandomState(3); bs = []
                    for _ in range(400):
                        s_ = arr[rng.randint(0, len(arr), len(arr))].sum(0); bs.append(s_[0] / max(s_.sum(), 1))
                    out.append(f"{lab}: AUC={cn / n:.3f} [{np.percentile(bs, 2.5):.3f},{np.percentile(bs, 97.5):.3f}] pairs={n}")
                tee(f"R4TIE|{name}|{gdef}|secondary={kn}|" + " | ".join(out))
        # --- pipeline tie-break tests (B60, T=.55, RK as builder, rand mean = null) on tie-heavy primary (F hre*mm) and on live primary K
        app, price, lts, size, flex, ns = ST[name]; bT, bRK = BASE[name]
        for pname, pkey in (("F hre*mm", df.hre.values * E.mm), ("live K=hd*mm", K)):
            Cx = Ctx(E, pkey)
            for T in (.545, .55):
                Xr, Cr, XVr, = Cx.run(B60, T, bRK, size, ns, flex, "rand", kname=pname)[:3]
                sr_ = S(E, XVr, Cr); tee(f"R4TIE|{name}|PIPE|primary={pname}|T={T}|RK={bRK}|random tie-break mean ({NSEED} seeds)|{F(sr_)}")
                for kn in ("hd", "hit_prob", "roi_floor", "cert", "trail_ew10", "trail_win10_30_60", "minutes10", "line", "fitted_score_roi"):
                    for sgn in (1, -1):
                        kv = np.nan_to_num(sec[kn], nan=-1e9 if sgn == 1 else 1e9) * sgn
                        o = np.lexsort((pd.Series(E.pid).rank(method="dense").values, -kv)); tb = np.empty(E.n); tb[o] = np.arange(E.n)
                        Cx.rnd_save = Cx.rnd; Cx.det = tb
                        X, C, XV = Cx.run(B60, T, bRK, size, ns, flex, "det", kname=pname + kn + str(sgn))
                        s2 = S(E, XV, C); tee(f"R4TIE|{name}|PIPE|primary={pname}|T={T}|tiebreak={'+' if sgn == 1 else '-'}{kn}|ROI={s2['roi']:+.1f}|25/26={s2['r26']:+.1f}|26/27={s2['r27']:+.1f}|lose={s2['lose']:.0f}%|dROI vs random-mean={s2['roi'] - sr_['roi']:+.1f}")


def norm():
    for name in ("UD2", "UD4"):
        conn, df = load4(name, extra=False); app, price, lts, size, flex, ns = ST[name]
        t = df.assign(blk=(df.d >= R3.SPL).astype(int)).groupby(["ltp", "blk"]).mult_x.agg(["mean", "std", "count"])
        tee(f"R4NORM|{name}|mean multiplier by line type and season (blk0=25/26, blk1=26/27): " + " ; ".join(f"{i}: {r['mean']:.3f} sd {r['std']:.3f} n={int(r['count'])}" for i, r in t.iterrows()))
        blk = (df.d >= R3.SPL).astype(int).values; m = df.mult_x.astype(float)
        ref = m[blk == 0].groupby(df.ltp[blk == 0]).mean(); cur = m[blk == 1].groupby(df.ltp[blk == 1]).mean()
        sc = (df.ltp.map(ref) / df.ltp.map(cur)).fillna(1.0).values; f = np.where(blk == 1, sc, 1.0)
        variants = {"raw": df.mm.values, "norm_to_25/26_regime": df.mm.values * f, "flat_mm=1 (hit-rate edge only)": np.ones(len(df))}
        # hit-rate facts: top-K legs real hit rate by season
        for vn, mmv in variants.items():
            d2 = df.copy(); d2["mm"] = mmv; E = mkE(d2); K = mkK(E); Cx = Ctx(E, K)
            for T, RK in ((.54, 5), (.545, 4), (.55, 4), (.55, 5)):
                X, C, XV = Cx.run(B60, T, RK, size, ns, flex, "rand", kname=vn); s = S(E, XV, C)
                tee(f"R4NORM|{name}|{vn}|T={T}|RK={RK}|{F(s)}")
        # leg-level: avg won, avg won*mult over top-4/day per bucket by K, per season (raw vs norm)
        E = mkE(df); K = mkK(E); P = E.prep(K, ties_rand(E, 0)); top = P["rk"] <= 4
        for lab, mk in (("25/26", E.blk == 0), ("26/27", E.blk == 1)):
            tt = top & mk
            tee(f"R4NORM|{name}|top4-by-K legs {lab}: n={int(tt.sum())} hit={E.won[tt].mean():.4f} mean hd={df.hdx.values[tt].mean():.4f} mean mm raw={E.mm[tt].mean():.3f} norm={(df.mm.values * f)[tt].mean():.3f} won*mm raw={(E.won * E.mm)[tt].mean():.4f} norm={(E.won * df.mm.values * f)[tt].mean():.4f}")


def flags():
    for name in ("UD2", "UD4", "PP5"):
        conn, df = load4(name, extra=False); app, price, lts, size, flex, ns = ST[name]; E = mkE(df); KEYS = R3.build_keys(E, df); Cx = Ctx(E, KEYS["hd_ev"])
        hdx = df.hdx.values; y = E.won; hre = df.hre.values
        # calibration D vs F (all legs and top-5 by own key), by season
        for lab, mk in (("25/26", E.blk == 0), ("26/27", E.blk == 1)):
            for sub, sm in (("all", np.ones(E.n, bool)), ("regular", df.ltp.values == "regular")):
                m = mk & sm & np.isfinite(hdx) & np.isfinite(hre)
                def ll(p): p = np.clip(p[m], 1e-4, 1 - 1e-4); return -np.mean(y[m] * np.log(p) + (1 - y[m]) * np.log(1 - p))
                def br(p): return np.mean((p[m] - y[m]) ** 2)
                tee(f"R4FLAGS|{name}|calib {lab} {sub}|n={int(m.sum())}|logloss D={ll(hdx):.5f} F={ll(hre):.5f}|brier D={br(hdx):.5f} F={br(hre):.5f}|mean pred D={hdx[m].mean():.4f} F={hre[m].mean():.4f} actual={y[m].mean():.4f}")
        for nm, key in (("D", hdx), ("F", hre)):
            P = E.prep(key * E.mm, ties_rand(E, 0)); top = P["rk"] <= 3
            for lab, mk in (("25/26", E.blk == 0), ("26/27", E.blk == 1)):
                t = top & mk & np.isfinite(key); tee(f"R4FLAGS|{name}|top3/bucket-day by {nm}*mm {lab}: n={int(t.sum())} pred={key[t].mean():.4f} actual={y[t].mean():.4f} won*mm={(y * E.mm)[t].mean():.4f}")
        # paired pipeline: D (live now), F (flags on, builder reads hit_rate_est), mismatch (qualify D cells, rank/sort F), hand (flags off, score key)
        keyF = hre * E.mm; keyD = hdx * E.mm
        for T, RK in (BASE[name], (.55, BASE[name][1])):
            res = {}
            for lab, kw in (("D_live_now", dict(key=keyD, kname="D")), ("F_flagsON_builder_reads_hre", dict(key=keyF, kname="F")), ("MISMATCH_F (qualify D cells, rank+sort F)", dict(key=keyF, kname="F", qkname="D", qkey=keyD)),
                            ("fitted score_roi (flags ON, builder on sr)", dict(key=KEYS["sr"], kname="sr")), ("hand score (flags OFF, builder on sr)", dict(key=KEYS["hand"], kname="hand"))):
                X, C, XV = Cx.run(B60, T, RK, size, ns, flex, "rand", **kw); res[lab] = (XV, C); s = S(E, XV, C)
                tee(f"R4FLAGS|{name}|T={T}|RK={RK}|{lab}|{F(s)}")
            XVd, Cd = res["D_live_now"]
            for lab, (XVx, Cx_) in res.items():
                if lab == "D_live_now": continue
                (lo, hi), (dlo, dhi), pg = RP.boot(XVx, Cx_, XVd, Cd, BOOT)
                dd_ = (XVx - XVd); act = (Cx_ > 0) | (Cd > 0); sd = dd_[act].std(); mu = dd_[act].mean(); spd = max(Cd[Cd > 0].mean(), 1e-9)
                eff = 0.05 * spd; nd = (2.8 * sd / eff) ** 2 if sd > 0 else float("nan")
                tee(f"R4FLAGS|{name}|T={T}|RK={RK}|PAIR {lab} vs D: dROI CI[{dlo:+.0f},{dhi:+.0f}] P>0={pg:.2f}|daily diff mean={mu:+.3f}u sd={sd:.3f}u|days for 80% power to see a 5-pt ROI gap={nd:.0f}")
        # leg-level overlap: how often the F-ranked qualified legs differ from D-ranked qualified legs (day level)
        PD = Cx.P("D", keyD, "det", Cx.det); PF = Cx.P("F", keyF, "det", Cx.det)
        a = (PD["rk"] <= 4) & (E.dn >= EVD0); b = (PF["rk"] <= 4) & (E.dn >= EVD0)
        tee(f"R4FLAGS|{name}|top-4 sets: D only={int((a & ~b).sum())} F only={int((b & ~a).sum())} both={int((a & b).sum())} -> overlap={int((a & b).sum()) / max(int((a | b).sum()), 1):.2f}")


if __name__ == "__main__":
    {"sweep": sweep, "nested": nested, "tie": tie, "norm": norm, "flags": flags}[MODE]()
