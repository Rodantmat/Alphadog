#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 3 (front: trailings & rankings). Engine = research_rank_pool.py primitives + a unified pool engine with
 (a) pluggable qualification rule (hard A/B/R, empirical-Bayes shrink, mean-score_roi with v veto, none), (b) deterministic or random tie-break, (c) 3.5% void Monte Carlo,
 (d) slips returned per day. All qualification uses ONLY prior months (walk-forward). Raw lines -> nba_research.x_rank_lines (TAG).
MODE=recon  : reconcile ranking vs structure protocols (factorial: eval start x qualification rule x slips/day x T x ranker variant x voids), PP5F, UD4F, UD2P
MODE=smooth : task 2 (EB shrink / mean-score_roi qualification vs hard T)
MODE=shrink : task 3 (UD regular points/pra/pts_reb top-bin shrink, walk-forward)
MODE=leak   : task 4 (as-of audit: recompute roi layer + score_roi from stored columns with as-of vs latest coefficients)
MODE=leg5   : task 5 (PP goblin/demon and UD higher/lower payout leg-level rank keys)
Env: MODE TAG NP NSEED BOOT"""
import os, collections, datetime as dt, itertools, math
import numpy as np, pandas as pd, psycopg
os.environ.setdefault("MODE", "recon")
import research_rank_pool as RP
MODE = os.environ["MODE"]; TAG = os.environ.get("TAG", "r3_" + MODE); RP.TAG = TAG
NP = int(os.environ.get("NP", "8")); NSEED = int(os.environ.get("NSEED", "3")); BOOT = int(os.environ.get("BOOT", "1000"))
D = dt.date.fromisoformat; SPL = RP.SPLIT; RKM = 7; VOID = 0.035
tee = RP.tee


class Eng:
    def __init__(s, df, team):
        s.df = df; s.n = len(df); s.team = np.array([t is not None for t in team]); s.teamv = team
        s.dn = df.dn.values.astype(np.int64); s.b = df.b.values.astype(np.int64); s.mi = df.mi.values.astype(np.int64); s.blk = df.blk.values
        s.nb = int(s.b.max()) + 1; s.nm = int(s.mi.max()) + 1; s.pid = df.pid.values; s.pc = pd.factorize(df.pid)[0]
        s.won = df.won.values; s.mm = df.mm.values; s.hre = df.hre.values; s.sr = np.where(np.isfinite(df.sroi.values), df.sroi.values, 0.0)
        s.days = np.array(sorted(set(s.dn.tolist())))
        s.byday_all = None

    def prep(s, rs, tbk):
        """rank within (day,bucket) by rs (desc), tie-break tbk (asc). returns dict with rank and prior-month cumulative cell stats."""
        rs = np.where(np.isfinite(rs), rs, -1e9); n = s.n
        order = np.lexsort((tbk, -rs, s.b, s.dn)); g = s.dn[order] * 10000 + s.b[order]
        st = np.r_[True, g[1:] != g[:-1]]; i0 = np.maximum.accumulate(np.where(st, np.arange(n), 0))
        rk = np.empty(n, np.int64); rk[order] = np.arange(n) - i0 + 1
        ix = np.where(rk <= RKM)[0]; shp = (s.nb, RKM + 1, 2, s.nm)
        cnt = np.zeros(shp); sm = np.zeros(shp); sr = np.zeros(shp); bl = (s.blk[ix] >= 1).astype(int)
        v = (s.won * s.mm)[ix]
        np.add.at(cnt, (s.b[ix], rk[ix], bl, s.mi[ix]), 1.0); np.add.at(sm, (s.b[ix], rk[ix], bl, s.mi[ix]), v); np.add.at(sr, (s.b[ix], rk[ix], bl, s.mi[ix]), s.sr[ix])
        out = []
        for a in (cnt, sm, sr):
            a = np.cumsum(a, axis=1)                    # cumulative over rank
            out.append(np.cumsum(a, axis=3) - a)        # prior months only
        return dict(rk=rk, cc=out[0], ss=out[1], sr=out[2])

    def qual(s, P, rule, T, RK):
        kind = rule["kind"]; qb = np.zeros((s.nm, s.nb), int); rr = np.arange(RKM + 1)
        for m in range(s.nm):
            c1, c2 = P["cc"][:, :, 0, m], P["cc"][:, :, 1, m]; s1, s2 = P["ss"][:, :, 0, m], P["ss"][:, :, 1, m]
            c = c1 + c2; sv = s1 + s2; mx = np.maximum
            if kind == "none": ok = np.ones_like(c, bool)
            elif kind == "R":
                ok = (c1 >= rule.get("n1", 30)) & (s1 >= T * mx(c1, 1)) & ((c2 < 15) | (s2 >= T * mx(c2, 1)))
            elif kind == "hard":
                ok = (c >= rule["nmin"]) & (sv >= T * mx(c, 1))
                if rule.get("veto"): ok &= (c2 < 15) | (s2 >= T * mx(c2, 1))
            else:
                tot_c = c.sum(0); tot_s = sv.sum(0); mu = np.where(tot_c > 0, tot_s / mx(tot_c, 1), 0.5)
                k = rule.get("k", 100.0); veb = (sv + k * mu[None, :]) / (c + k)
                if kind == "eb":
                    ok = (c >= rule.get("cmin", 10)) & (veb >= T)
                    if rule.get("veto"): ok &= (c2 < 15) | (s2 >= (T - .03) * mx(c2, 1))
                elif kind == "msr":
                    ms = (P["sr"][:, :, 0, m] + P["sr"][:, :, 1, m]) / mx(c, 1)
                    ok = (c >= rule.get("nmin", 30)) & (ms >= rule["Q"]) & (veb >= rule["V"])
            ok[:, 0] = False; ok[:, RK + 1:] = False
            qb[m] = (ok * rr[None, :]).max(1)
        return qb

    def fill(s, P, qb, sk, tbs, size, ns, evd0, RK, CAP=2, SHARE=1, legmask=None):
        sel = (P["rk"] <= qb[s.mi, s.b]) & (P["rk"] <= RK) & s.team & (s.dn >= evd0)
        if legmask is not None: sel &= legmask
        ix = np.where(sel)[0]; sk = np.where(np.isfinite(sk), sk, -1e9)
        o = np.lexsort((tbs[ix], -sk[ix])); ix = ix[o]
        byday = collections.defaultdict(list)
        for i in ix: byday[s.dn[i]].append(i)
        res = {}
        for dn in s.days[s.days >= evd0]:
            L = byday.get(dn, []); slips = []; sets = []; pc = {}
            for _ in range(ns):
                cur = []; ts = set(); ps = set()
                for i in L:
                    if len(cur) == size: break
                    p = s.pc[i]
                    if s.teamv[i] in ts or p in ps or pc.get(p, 0) >= CAP: continue
                    if any(len(ps & u) + (1 if p in u else 0) > SHARE for u in sets): continue
                    cur.append(i); ts.add(s.teamv[i]); ps.add(p)
                if len(cur) < size: break
                slips.append(cur); sets.append(ps)
                for i in cur: pc[s.pc[i]] = pc.get(s.pc[i], 0) + 1
            res[dn] = slips
        return res

    def pay(s, idx, flex):
        return RP.pay(len(idx), flex, [s.won[i] for i in idx], [s.mm[i] for i in idx])

    def settle(s, slips, evd0, flex, voids=True, seed=11):
        days = s.days[s.days >= evd0]; X = np.zeros(len(days)); C = np.zeros(len(days)); XV = np.zeros(len(days))
        rng = np.random.RandomState(seed)
        for k, dn in enumerate(days):
            for idx in slips.get(dn, []):
                size = len(idx); X[k] += s.pay(idx, flex) - 1.0; C[k] += 1
                if voids:
                    acc = 0.0
                    for _ in range(NP):
                        al = rng.rand(size) >= VOID; sub = [i for i, a in zip(idx, al) if a]; n2 = len(sub)
                        if n2 < 2: acc += 0.0
                        elif n2 == size: acc += s.pay(sub, flex) - 1.0
                        else: acc += s.pay(sub, flex and n2 > 2) - 1.0
                    XV[k] += acc / NP
        return X, C, XV


def load(app, price, lts):
    RP.APP = app; RP.PRICE = price; RP.LTS = lts
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    P, tmm = RP.load_log(conn); df = RP.load_legs(conn)
    df["team"] = [tmm.get((p, d)) for p, d in zip(df.pid.values, df.d.values)]
    df = df.reset_index(drop=True)
    return conn, df, Eng(df, df.team.values)


def keyset(E, names):
    df = E.df; h = E.hre; out = {}
    for nm in names:
        if nm == "hre": out[nm] = h
        elif nm == "sr": out[nm] = df.sroi.values
        elif nm == "rf": out[nm] = df.rfl.values
        elif nm == "ev": out[nm] = h * E.mm
    return out


def run(E, rs_name, sk_name, rule, T, RK, size, ns, flex, evd0, KEYS, det=False, nseed=NSEED, voids=True, legmask=None, P_cache=None):
    """average over tie-break seeds (random) or one deterministic (-hre,pid). returns X, C, XV"""
    Xs = []; Cs = []; XVs = []
    seeds = [None] if det else list(range(nseed))
    for sd in seeds:
        if det: tb = np.lexsort((E.pc, -E.hre)); tbk = np.empty(E.n); tbk[tb] = np.arange(E.n)
        else: tbk = np.random.RandomState(100 + sd).rand(E.n)
        key = (rs_name, sd)
        if P_cache is not None and key in P_cache: P = P_cache[key]
        else:
            P = E.prep(KEYS[rs_name], tbk)
            if P_cache is not None: P_cache[key] = P
        qb = E.qual(P, rule, T, RK)
        sl = E.fill(P, qb, KEYS[sk_name], tbk, size, ns, evd0, RK, legmask=legmask)
        X, C, XV = E.settle(sl, evd0, flex, voids); Xs.append(X); Cs.append(C); XVs.append(XV)
    return np.mean(Xs, 0), np.mean(Cs, 0), np.mean(XVs, 0)


def summ(E, X, C, evd0):
    days = E.days[E.days >= evd0]; blkf = days >= SPL.toordinal(); return RP.stats(X, C, days, blkf)


def fmt(s): return f"spd={s['spd']:.1f}|d={s['days']}|ROI={s['roi']:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}"


RULES = {"A60": dict(kind="hard", nmin=60, veto=False), "B60": dict(kind="hard", nmin=60, veto=True), "R30": dict(kind="R", n1=30)}
VARS3 = {"base_hre": ("hre", "hre"), "SK_sr": ("hre", "sr"), "RSSK_sr": ("sr", "sr"), "SK_ev": ("hre", "ev")}


def recon():
    cfgs = [("PP5F", "prizepicks", "PP", ["regular"], 5, True, [.53, .55], 5, ["base_hre", "SK_sr", "RSSK_sr"]),
            ("UD4F", "underdog", "UD", None, 4, True, [.525, .545], 4, ["base_hre", "SK_sr", "RSSK_sr", "SK_ev"]),
            ("UD2P", "underdog", "UD", None, 2, False, [.54], 5, ["base_hre", "SK_sr", "RSSK_sr", "SK_ev"])]
    allrows = []
    for name, app, price, lts, size, flex, Ts, RK, vars_ in cfgs:
        conn, df, E = load(app, price, lts); KEYS = keyset(E, ["hre", "sr", "rf", "ev"]); cache = {}
        tee(f"R3RECON|LOAD|{name}|legs={len(df)}|days={len(E.days)}|{df.d.min()}..{df.d.max()}")
        for ev in ("2025-12-01", "2026-01-01"):
            evd0 = D(ev).toordinal()
            for rname, rule in RULES.items():
                for ns in (3, 6):
                    for T in Ts:
                        res = {}
                        for vn in vars_:
                            rs, sk = VARS3[vn]
                            X, C, XV = run(E, rs, sk, rule, T, RK, size, ns, flex, evd0, KEYS, P_cache=cache)
                            s0 = summ(E, X, C, evd0); s35 = summ(E, XV, C, evd0); res[vn] = (X, C, XV)
                            tee(f"R3RECON|{name}|ev={ev}|rule={rname}|ns={ns}|T={T}|{vn}|v0 {fmt(s0)}|v35 ROI={s35['roi']:+.1f} 25/26={s35['r26']:+.1f} 26/27={s35['r27']:+.1f}")
                            allrows.append(dict(app=name, ev=ev, rule=rname, ns=ns, T=T, var=vn, roi0=s0["roi"], roi35=s35["roi"], r26=s35["r26"], r27=s35["r27"], lose=s35["lose"]))
                        if "base_hre" in res:
                            X0, C0, XV0 = res["base_hre"]
                            for vn, (X, C, XV) in res.items():
                                if vn == "base_hre": continue
                                (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
                                tee(f"R3RECON|PAIR|{name}|ev={ev}|rule={rname}|ns={ns}|T={T}|{vn} vs base v35: dROI 95%CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")
    R = pd.DataFrame(allrows); R.to_csv("/tmp/r3_recon.csv", index=False)
    for app in R.app.unique():
        a = R[R.app == app]
        for fac in ("ev", "rule", "ns", "T", "var"):
            g = a.groupby(fac).agg(roi35=("roi35", "mean"), r26=("r26", "mean"), r27=("r27", "mean"), n=("roi35", "size"))
            tee(f"R3RECON|MARGINAL|{app}|{fac}|" + " ; ".join(f"{i}: {r.roi35:+.1f} (25/26 {r.r26:+.1f}, 26/27 {r.r27:+.1f}) n={int(r.n)}" for i, r in g.iterrows()))
        # variant x rule/ev interaction
        g = a.groupby(["var", "rule"]).roi35.mean().unstack(); tee(f"R3RECON|VARxRULE|{app}|" + g.round(1).to_string().replace("\n", " // "))
        g = a.groupby(["var", "ev"]).roi35.mean().unstack(); tee(f"R3RECON|VARxEVAL|{app}|" + g.round(1).to_string().replace("\n", " // "))
        g = a.groupby(["var", "ns"]).roi35.mean().unstack(); tee(f"R3RECON|VARxNS|{app}|" + g.round(1).to_string().replace("\n", " // "))
    # deterministic tie-break production-like check on UD4 / PP5
    for name, app, price, lts, size, flex, T, RK, rs, sk, ns in (("UD4F", "underdog", "UD", None, 4, True, .535, 4, "sr", "sr", 3), ("PP5F", "prizepicks", "PP", ["regular"], 5, True, .54, 5, "sr", "sr", 3)):
        conn, df, E = load(app, price, lts); KEYS = keyset(E, ["hre", "sr", "rf", "ev"])
        for ev in ("2025-12-01", "2026-01-01"):
            evd0 = D(ev).toordinal()
            for rname in ("B60", "R30"):
                X, C, XV = run(E, rs, sk, RULES[rname], T, RK, size, ns, flex, evd0, KEYS, det=True)
                tee(f"R3RECON|DET|{name}|ev={ev}|rule={rname}|ns={ns}|T={T}|sr RS+SK det tie-break|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")


SMOOTH_CFG = [("UD4F", "underdog", "UD", None, 4, True, [.525, .535, .545], 4, 3), ("UD2P", "underdog", "UD", None, 2, False, [.54], 5, 3), ("PP5F", "prizepicks", "PP", ["regular"], 5, True, [.54], 5, 3)]


def smooth():
    for name, app, price, lts, size, flex, Ts, RK, ns in SMOOTH_CFG:
        conn, df, E = load(app, price, lts); KEYS = keyset(E, ["hre", "sr", "rf", "ev"]); cache = {}
        evd0 = D("2025-12-01").toordinal(); tee(f"R3SMOOTH|LOAD|{name}|legs={len(df)}")
        base = None
        for T in Ts:
            variants = {"hard_B30": dict(kind="hard", nmin=30, veto=True), "hard_R30": RULES["R30"], "hard_B60": RULES["B60"]}
            for k in (25, 50, 100, 200, 400): variants[f"eb_k{k}"] = dict(kind="eb", k=k, cmin=10)
            for k in (100,): variants[f"eb_k{k}_veto"] = dict(kind="eb", k=k, cmin=10, veto=True)
            for Q in (50, 60, 70, 80, 90):
                for V in ((.50, .52, T) if app == "underdog" else (.49, .51, T)): variants[f"msr_Q{Q}_V{V}"] = dict(kind="msr", Q=Q, V=V, nmin=30, k=100)
            variants["none"] = dict(kind="none")
            res = {}
            for vn, rule in variants.items():
                X, C, XV = run(E, "sr", "sr", rule, T, RK, size, ns, flex, evd0, KEYS, P_cache=cache, voids=True)
                res[vn] = (X, C, XV); s0 = summ(E, X, C, evd0); s35 = summ(E, XV, C, evd0)
                tee(f"R3SMOOTH|{name}|T={T}|ns={ns}|{vn}|v0 {fmt(s0)}|v35 ROI={s35['roi']:+.1f} 25/26={s35['r26']:+.1f} 26/27={s35['r27']:+.1f}")
            X0, C0, XV0 = res["hard_B30"]
            for vn, (X, C, XV) in res.items():
                if vn == "hard_B30": continue
                (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
                tee(f"R3SMOOTH|PAIR|{name}|T={T}|{vn} vs hard_B30 v35: ROI CI [{lo:+.0f},{hi:+.0f}] dROI CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")
        # hre-based comparison (what the old builder would do with EB)
        for k in (50, 100):
            X, C, XV = run(E, "hre", "hre", dict(kind="eb", k=k, cmin=10), Ts[len(Ts) // 2], RK, size, ns, flex, evd0, KEYS, P_cache=cache)
            tee(f"R3SMOOTH|{name}|hre RS+SK eb_k{k} T={Ts[len(Ts)//2]}|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")


def shrink():
    SET = ("points", "pra", "pts_reb")
    for name, size, flex, Ts, RK, ns in (("UD4F", 4, True, [.525, .535, .545], 4, 3), ("UD2P", 2, False, [.54], 5, 3), ("UD4F_ns6", 4, True, [.535], 4, 6)):
        conn, df, E = load("underdog", "UD", None); KEYS = keyset(E, ["hre", "sr", "rf", "ev"]); cache = {}
        evd0 = D("2025-12-01").toordinal(); h = E.hre; sr = E.sr
        regmask = (df.ltp.values == "regular") & np.isin(df.prop.values, SET) & (h >= .52)
        # slope converting hre change into score_roi percentile points (descriptive, whole board of regular legs; not a performance fit)
        m = (df.ltp.values == "regular"); sl = np.polyfit(h[m], sr[m], 1)[0]
        tee(f"R3SHRINK|{name}|score_roi per unit hre slope={sl:.1f}|shrunk-set legs={int(regmask.sum())}")
        # walk-forward shrink: for month M fit won ~ a + b*(hre-.52) on prior legs of the set (hre>=.52), hre' = min(hre, a+b*(hre-.52)) ; need >=400 prior legs
        hp = h.copy(); slopes = {}
        for mth in range(E.nm):
            prior = regmask & (E.mi < mth); now = regmask & (E.mi == mth)
            if prior.sum() < 400 or now.sum() == 0: continue
            b, a = np.polyfit(h[prior] - .52, E.won[prior], 1); b = min(max(b, 0.0), 1.0)
            hp[now] = np.minimum(h[now], a + b * (h[now] - .52)); slopes[mth] = (a, b, int(prior.sum()))
        tee(f"R3SHRINK|{name}|WF fits (month idx: a,b,n)|" + " ; ".join(f"{k}:a={v[0]:.3f},b={v[1]:.2f},n={v[2]}" for k, v in sorted(slopes.items())))
        sr_sh = sr + sl * (hp - h)
        KEYS["sr_shr"] = sr_sh; KEYS["ev_shr"] = hp * E.mm
        # fixed alternative: constant -.025 shift on the set's top bin
        hp2 = np.where(regmask, h - .025, h); KEYS["sr_shr025"] = sr + sl * (hp2 - h)
        for T in Ts:
            rule = RULES["B60"]; res = {}
            for vn, (rs, skk) in {"base_sr": ("sr", "sr"), "shr_RSSK": ("sr_shr", "sr_shr"), "shr_SKonly": ("sr", "sr_shr"), "shr025_RSSK": ("sr_shr025", "sr_shr025"), "base_hre": ("hre", "hre"), "shr_ev_hre": ("ev_shr", "ev_shr")}.items():
                X, C, XV = run(E, rs, skk, rule, T, RK, size, ns, flex, evd0, KEYS, P_cache=cache)
                res[vn] = (X, C, XV); tee(f"R3SHRINK|{name}|T={T}|ns={ns}|{vn}|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")
            X0, C0, XV0 = res["base_sr"]
            for vn, (X, C, XV) in res.items():
                if vn == "base_sr": continue
                (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
                tee(f"R3SHRINK|PAIR|{name}|T={T}|{vn} vs base_sr v35: dROI CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")
        # leg-level check: set legs in top-4 per bucket-day by sr: hit rate with / without shrink
        P = E.prep(KEYS["sr"], np.random.RandomState(1).rand(E.n)); top = (P["rk"] <= 4) & regmask
        for lbl, mk in (("25/26", E.blk == 0), ("26/27", E.blk == 1)):
            t = top & mk
            if t.sum(): tee(f"R3SHRINK|{name}|top4-by-sr set legs {lbl}: n={int(t.sum())} mean hre={h[t].mean():.4f} mean hre'={hp[t].mean():.4f} real={E.won[t].mean():.4f}")
        break_ = None


def add_live(conn, df, app):
    rows = conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line, line_type, hit_rate_d, score_certified, mult from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    x = pd.DataFrame(rows, columns=["d", "pid", "prop", "side", "line", "ltp", "hd", "cert", "mult"])
    for c in ("line", "hd", "cert", "mult"): x[c] = x[c].astype(float)
    x = x.drop_duplicates(["d", "pid", "prop", "side", "line", "ltp"])
    m = df.merge(x, on=["d", "pid", "prop", "side", "line", "ltp"], how="left")
    assert len(m) == len(df)
    return m.reset_index(drop=True)


def live():
    """what the LIVE builder really sees: live worker has ROI_SCORE_FIT/ROI_F_FIT off -> score_roi = hand blend, hit_rate_est = layer D (no F map).
    History in legs_graded = replay with both fits ON. Emulate live ranking on history and evaluate (a) research-consistent fitted sr, (b) live hand blend, (c) mismatch = qualify on fitted cells, rank/sort by hand."""
    for name, app, price, lts, size, flex, Ts, RK, ns in (("UD4F", "underdog", "UD", None, 4, True, [.535], 4, 3), ("UD2P", "underdog", "UD", None, 2, False, [.54], 5, 3), ("PP5F", "prizepicks", "PP", ["regular"], 5, True, [.54, .55], 5, 3), ("UD4F_ns6", "underdog", "UD", None, 4, True, [.535], 4, 6)):
        conn, df0, _ = load(app, price, lts)
        df = add_live(conn, df0, app); E = Eng(df, df.team.values); KEYS = keyset(E, ["hre", "sr", "rf", "ev"])
        hd = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values); mult = df.mult_x.values if "mult_x" in df else df.mult.values
        roi = hd * mult - 1.0; fl = roi - mult * 0.0162
        hand = np.clip(.55 * np.nan_to_num(df.cert.values, nan=hd * 100) + .45 * np.clip(60 + 300 * (.7 * roi + .3 * fl), 0, 100), 0, 100)
        livedays = (df.d >= D("2026-12-16")).values
        hand = np.where(livedays & np.isfinite(df.sroi.values), df.sroi.values, hand)       # on real live days the stored value IS the live hand blend
        KEYS["hand"] = hand; KEYS["hd"] = hd; KEYS["hd_ev"] = hd * E.mm; KEYS["hd_roi"] = roi
        tee(f"R3LIVE|{name}|legs={len(df)}|corr(hand_emul, fitted sr)={np.corrcoef(hand[np.isfinite(KEYS['sr'])], KEYS['sr'][np.isfinite(KEYS['sr'])])[0,1]:.3f}|corr(hd,hre)={np.corrcoef(hd, E.hre)[0,1]:.4f}")
        # validate emulation on real live days: hand_emul vs stored
        ld = livedays & np.isfinite(df.sroi.values)
        if ld.any():
            hv = np.clip(.55 * np.nan_to_num(df.cert.values, nan=0) + .45 * np.clip(60 + 300 * (.7 * (E.hre * mult - 1) + .3 * ((E.hre * mult - 1) - mult * 0.0162)), 0, 100), 0, 100)
            tee(f"R3LIVE|{name}|emulation check on live days (stored hand vs emulated w/ floor const): mean|diff|={np.mean(np.abs(hv[ld] - df.sroi.values[ld])):.2f}")
        cache = {}; evd0 = D("2025-12-01").toordinal()
        for T in Ts:
            for rname in ("B60", "R30"):
                rule = RULES[rname]; res = {}
                for vn, (rs, sk) in {"fit_sr_RSSK": ("sr", "sr"), "hand_RSSK": ("hand", "hand"), "hd_hre_base": ("hd", "hd"), "hd_ev_RSSK": ("hd_ev", "hd_ev"), "fit_hre_base": ("hre", "hre")}.items():
                    X, C, XV = run(E, rs, sk, rule, T, RK, size, ns, flex, evd0, KEYS, P_cache=cache); res[vn] = (X, C, XV)
                    tee(f"R3LIVE|{name}|T={T}|ns={ns}|rule={rname}|{vn}|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")
                # mismatch: qualify on fitted-sr cells, rank by hand, sort by hand
                Xs = []; Cs = []; XVs = []
                for sd in range(NSEED):
                    tbk = np.random.RandomState(100 + sd).rand(E.n); Pf = cache[("sr", sd)]
                    Ph = cache.get(("hand", sd)) or E.prep(KEYS["hand"], tbk)
                    qb = E.qual(Pf, rule, T, RK); P2 = dict(Pf, rk=Ph["rk"])
                    sl = E.fill(P2, qb, KEYS["hand"], tbk, size, ns, evd0, RK); X, C, XV = E.settle(sl, evd0, flex, True); Xs.append(X); Cs.append(C); XVs.append(XV)
                X, C, XV = np.mean(Xs, 0), np.mean(Cs, 0), np.mean(XVs, 0); res["MISMATCH(qual fitted, rank+sort hand)"] = (X, C, XV)
                tee(f"R3LIVE|{name}|T={T}|ns={ns}|rule={rname}|MISMATCH qual-fitted rank-hand|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")
                X0, C0, XV0 = res["fit_sr_RSSK"]
                for vn, (X, C, XV) in res.items():
                    if vn == "fit_sr_RSSK": continue
                    (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
                    tee(f"R3LIVE|PAIR|{name}|T={T}|rule={rname}|{vn} vs fit_sr_RSSK v35: dROI CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")


def build_keys(E, df):
    KEYS = keyset(E, ["hre", "sr", "rf", "ev"])
    hd = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values); mult = df.mult_x.values if "mult_x" in df else df.mult.values
    roi = hd * mult - 1.0; fl = roi - mult * 0.0162
    hand = np.clip(.55 * np.nan_to_num(df.cert.values, nan=hd * 100) + .45 * np.clip(60 + 300 * (.7 * roi + .3 * fl), 0, 100), 0, 100)
    livedays = (df.d >= D("2026-12-16")).values; hand = np.where(livedays & np.isfinite(df.sroi.values), df.sroi.values, hand)
    KEYS["hand"] = hand; KEYS["hd"] = hd; KEYS["hd_ev"] = hd * E.mm
    SET = ("points", "pra", "pts_reb")
    reg = (df.ltp.values == "regular") & np.isin(df.prop.values, SET) & (hd >= .52); hp = hd.copy()
    for mth in range(E.nm):
        prior = reg & (E.mi < mth); now = reg & (E.mi == mth)
        if prior.sum() < 400 or now.sum() == 0: continue
        b, a = np.polyfit(hd[prior] - .52, E.won[prior], 1); b = min(max(b, 0.0), 1.0); hp[now] = np.minimum(hd[now], a + b * (hd[now] - .52))
    KEYS["hd_ev_shr"] = hp * E.mm
    return KEYS


def final():
    allrows = []
    for name, app, price, lts, size, flex, Ts, RK, nss in (("UD4F", "underdog", "UD", None, 4, True, [.525, .535, .545], 4, (3, 6)), ("UD2P", "underdog", "UD", None, 2, False, [.54], 5, (3, 6)),
                                                            ("PP5F", "prizepicks", "PP", ["regular"], 5, True, [.53, .55], 5, (3, 6))):
        conn, df0, _ = load(app, price, lts); df = add_live(conn, df0, app); E = Eng(df, df.team.values); KEYS = build_keys(E, df); cache = {}; evd0 = D("2025-12-01").toordinal()
        keys = {"fit_hre": ("hre", "hre"), "fit_sr": ("sr", "sr"), "hand_live": ("hand", "hand"), "hd_ev": ("hd_ev", "hd_ev"), "hd_ev_shr": ("hd_ev_shr", "hd_ev_shr")}
        rules = {"B60": RULES["B60"], "EB100": dict(kind="eb", k=100, cmin=10), "EB100v": dict(kind="eb", k=100, cmin=10, veto=True)}
        for ns in nss:
            for T in Ts:
                res = {}
                for rn, rule in rules.items():
                    for kn, (rs, sk) in keys.items():
                        if name == "PP5F" and kn in ("hd_ev_shr",): continue
                        X, C, XV = run(E, rs, sk, rule, T, RK, size, ns, flex, evd0, KEYS, P_cache=cache); res[(rn, kn)] = (X, C, XV)
                        s0 = summ(E, X, C, evd0); s35 = summ(E, XV, C, evd0)
                        tee(f"R3FINAL|{name}|ns={ns}|T={T}|{rn}|{kn}|v0 {fmt(s0)}|v35 ROI={s35['roi']:+.1f} 25/26={s35['r26']:+.1f} 26/27={s35['r27']:+.1f}")
                        allrows.append(dict(app=name, ns=ns, T=T, rule=rn, key=kn, roi=s35["roi"], r26=s35["r26"], r27=s35["r27"], lose=s0["lose"], dd=s0["dd"], run=s0["run"]))
                X0, C0, XV0 = res[("B60", "fit_hre")]
                for (rn, kn), (X, C, XV) in res.items():
                    if (rn, kn) == ("B60", "fit_hre"): continue
                    (lo, hi), (dlo, dhi), pg = RP.boot(XV, C, XV0, C0, BOOT)
                    tee(f"R3FINAL|PAIR|{name}|ns={ns}|T={T}|{rn}|{kn} vs B60/fit_hre v35: dROI CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")
    R = pd.DataFrame(allrows)
    for app in R.app.unique():
        a = R[R.app == app]; g = a.groupby(["rule", "key"]).agg(roi=("roi", "mean"), r26=("r26", "mean"), r27=("r27", "mean"), mn=("roi", "min"), pos=("roi", lambda x: (x > 0).mean()), lose=("lose", "mean"), dd=("dd", "mean"), n=("roi", "size"))
        for (rn, kn), r in g.iterrows():
            tee(f"R3FINAL|SUMMARY|{app}|{rn}|{kn}|mean ROI={r.roi:+.1f} (25/26 {r.r26:+.1f}, 26/27 {r.r27:+.1f})|worst cell {r.mn:+.1f}|share of cells >0={r.pos:.2f}|lose={r.lose:.0f}%|dd={r.dd:.0f}|cells={int(r.n)}")


def leak():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    def coefs(table, cols, asof, key):
        q = f"select {cols} from nba_score.{table} where asof = (select max(asof) from nba_score.{table} where asof <= %s::date)"
        return conn.execute(q, (asof,)).fetchall()
    latest = conn.execute("select max(asof) from nba_score.roi_score_coef").fetchone()[0]
    dates = [r[0] for r in conn.execute("""select game_date from (select distinct game_date from nba_score.board_roi where app='underdog' and game_date>='2025-11-03') t order by 1""").fetchall()]
    samp = dates[::14] + [d for d in dates if d >= D("2026-12-16")]; samp = sorted(set(samp))
    tee(f"R3LEAK|sample dates={len(samp)} latest score coef asof={latest}")
    def sig(x): return 1 / (1 + np.exp(-x))
    def lgt(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
    for d in samp:
        for app in ("underdog", "prizepicks"):
            rows = conn.execute("""select line_type, side, hit_prob, breakeven, hit_rate_d, hit_rate_est, roi, roi_floor, score_certified, score_roi, built_at::date from nba_score.board_roi
                where game_date=%s and app=%s and hit_rate_est is not null and score_roi is not null and score_certified is not null""", (d, app)).fetchall()
            if not rows: continue
            a = pd.DataFrame(rows, columns=["lt", "side", "hp", "be", "hd", "est", "roi", "fl", "cert", "sr", "bt"]).astype({"hp": float, "be": float, "hd": float, "est": float, "roi": float, "fl": float, "cert": float, "sr": float})
            out = {}
            for lab, asof in (("asof", d), ("latest", latest)):
                sc = {(r[0], r[1], r[2]): r[3:] for r in coefs("roi_score_coef", "app, lt, side, b0,b1,b2,b3,b4", asof, 0) if r[0] == app}
                cr = sorted([(r[1], r[2]) for r in coefs("roi_score_cdf", "app, pm, v", asof, 0) if r[0] == app]); v = np.array([x[1] for x in cr])
                pred = np.zeros(len(a))
                for i, r in enumerate(a.itertuples()):
                    b = sc.get((app, r.lt if r.lt is not None else "na", r.side)) or sc.get((app, "*", "*"))
                    pred[i] = b[0] + b[1] * (r.est - .5) + b[2] * r.roi + b[3] * (r.fl if np.isfinite(r.fl) else r.roi) + b[4] * (r.cert / 100) if b else np.nan
                sc_ = np.interp(pred, v, np.arange(len(v)) / 10.0) if len(v) else np.full(len(a), np.nan)
                out[lab] = sc_
                # layer-D check: hd = sigmoid(a + b*logit(hp) + c*logit(be)) with that week's roi_coef
                cf = {(r[1], r[2]): r[3:6] for r in coefs("roi_coef", "app, lt, side, a, b, c", asof, 0) if r[0] == app}
                pd_ = np.array([sig(cf[(r.lt, r.side)][0] + cf[(r.lt, r.side)][1] * lgt(r.hp) + cf[(r.lt, r.side)][2] * lgt(r.be)) if (r.lt, r.side) in cf else r.hp for r in a.itertuples()])
                out["hd_" + lab] = pd_
            ok = np.isfinite(out["asof"]) & np.isfinite(out["latest"])
            def top_overlap(x, y, k=200):
                ix = np.argsort(-x)[:k]; iy = np.argsort(-y)[:k]; return len(set(ix) & set(iy)) / k
            hd_a = np.nanmax(np.abs(out["hd_asof"] - a.hd.values)); hd_l = np.nanmax(np.abs(out["hd_latest"] - a.hd.values))
            tee(f"R3LEAK|{d}|{app}|n={len(a)}|built={a.bt.iloc[0]}|score_roi stored vs recompute: mean|diff| asof={np.nanmean(np.abs(out['asof']-a.sr.values)):.3f} latest={np.nanmean(np.abs(out['latest']-a.sr.values)):.3f}|"
                f"top200 overlap asof-vs-latest={top_overlap(out['asof'][ok], out['latest'][ok]):.2f}|stored-vs-asof={top_overlap(a.sr.values[ok], out['asof'][ok]):.2f}|layerD max|diff| asof={hd_a:.4f} latest={hd_l:.4f}")


def leg5():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for app in ("prizepicks", "underdog"):
        rows = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, score_roi, roi_floor, roi, replace(player_id,'nba_','') from nba_research.legs_graded
            where app=%s and game_date>='2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null""", (app,)).fetchall()
        a = pd.DataFrame(rows, columns=["d", "side", "prop", "lt", "won", "mult", "hre", "sr", "rf", "roi", "pid"])
        for c in ("won", "mult", "hre", "sr", "rf", "roi"): a[c] = a[c].astype(float)
        a["blk"] = (a.d >= SPL).astype(int); a["dn"] = [x.toordinal() for x in a.d]; a["ev"] = a.hre * a.mult; a["v"] = a.won * a.mult - 1
        a["pidc"] = pd.factorize(a.pid)[0]
        tee(f"R3LEG5|{app}|legs={len(a)}")
        for lt, g in a.groupby("lt"):
            g = g.reset_index(drop=True); rng = np.random.RandomState(3); g["tb"] = rng.rand(len(g))
            tee(f"R3LEG5|{app}|{lt}|n={len(g)}|mean mult={g.mult.mean():.3f}|hit={g.won.mean():.4f}|leg ROI whole={g.v.mean():+.4f}|tied-hre share in day top5 ~ see keys")
            for k in (3, 5, 10, 20):
                line = []
                for key in ("hre", "ev", "sr", "rf", "roi"):
                    o = g.sort_values(["dn", key, "tb"], ascending=[True, False, True]); o["r"] = o.groupby("dn").cumcount() + 1; t = o[o.r <= k]
                    s = []
                    for blk in (0, 1):
                        x = t[t.blk == blk]
                        s.append(f"{x.v.mean():+.3f}(hit {x.won.mean():.3f}, se {x.v.std() / math.sqrt(max(len(x), 1)):.3f})" if len(x) else "na")
                    line.append(f"{key}:{s[0]}|{s[1]}")
                tee(f"R3LEG5|{app}|{lt}|top{k}/day ALL buckets legROI 25/26|26/27 ; " + " ; ".join(line))
            # per (side,prop) bucket top-3 by key, pooled
            for k in (2,):
                line = []
                for key in ("hre", "ev", "sr", "rf"):
                    o = g.sort_values(["dn", "side", "prop", key, "tb"], ascending=[True, True, True, False, True]); o["r"] = o.groupby(["dn", "side", "prop"]).cumcount() + 1; t = o[o.r <= k]
                    s = []
                    for blk in (0, 1):
                        x = t[t.blk == blk]; s.append(f"{x.v.mean():+.3f}(n={len(x)})" if len(x) else "na")
                    line.append(f"{key}:{s[0]}|{s[1]}")
                tee(f"R3LEG5|{app}|{lt}|top{k} per (side,prop,day) legROI 25/26|26/27 ; " + " ; ".join(line))
            # tie share on hre in top-5
            o = g.sort_values(["dn", "hre"], ascending=[True, False]); o["r"] = o.groupby("dn").cumcount() + 1
            top = o[o.r <= 5]; tie = (top.groupby("dn").hre.nunique() < top.groupby("dn").hre.size()).mean()
            tee(f"R3LEG5|{app}|{lt}|days with a tie inside top5 hre={tie:.2f}")
    # pool method per UD line type (WF), keys hre / ev / sr
    for lt in ("higher_payout", "lower_payout", "regular"):
        conn2, df, E = load("underdog", "UD", [lt]); KEYS = keyset(E, ["hre", "sr", "rf", "ev"]); cache = {}; evd0 = D("2025-12-01").toordinal()
        for name, size, flex, T, RK, ns in (("UD4F", 4, True, .535, 4, 3), ("UD2P", 2, False, .54, 5, 3)):
            for rule_n in ("B60", "R30"):
                res = {}
                for vn, (rs, sk) in {"base_hre": ("hre", "hre"), "RSSK_ev": ("ev", "ev"), "RSSK_sr": ("sr", "sr"), "RSSK_rf": ("rf", "rf")}.items():
                    X, C, XV = run(E, rs, sk, RULES[rule_n], T, RK, size, ns, flex, evd0, KEYS, P_cache=cache); res[vn] = (X, C, XV)
                    tee(f"R3LEG5|POOL|UD {lt}|{name}|T={T}|rule={rule_n}|{vn}|v0 {fmt(summ(E, X, C, evd0))}|v35={summ(E, XV, C, evd0)['roi']:+.1f}")
    # PP goblin / demon pool-like (flat-payout PP ladder is NOT valid for them -> leg value only: qualify on prior-month mean won*mult with sr RS)
    for lt in ("goblin", "demon"):
        conn2, df, E = load("prizepicks", "PP", [lt]); KEYS = keyset(E, ["hre", "sr", "rf", "ev"])
        E.mm = df.mult.values.astype(float)       # leg value = won * mult (own multiplier), per-leg ROI, not a slip ladder
        cache = {}; evd0 = D("2025-12-01").toordinal()
        for vn, (rs, sk) in {"base_hre": ("hre", "hre"), "RSSK_ev": ("ev", "ev"), "RSSK_sr": ("sr", "sr"), "RSSK_rf": ("rf", "rf")}.items():
            P = E.prep(KEYS[rs], np.random.RandomState(5).rand(E.n))
            for T in (1.0, 1.05, 1.1):
                qb = E.qual(P, dict(kind="hard", nmin=60, veto=True), T, 3)
                sel = (P["rk"] <= qb[E.mi, E.b]) & (P["rk"] <= 3) & (E.dn >= evd0)
                v = E.won[sel] * E.mm[sel] - 1; b = E.blk[sel]
                tee(f"R3LEG5|PP {lt} WF-qualified legs (rank<=3, T={T}, n>=60 veto)|{vn}|n={int(sel.sum())}|legROI={v.mean() if len(v) else float('nan'):+.3f}|25/26={v[b==0].mean() if (b==0).any() else float('nan'):+.3f} (n={int((b==0).sum())})|26/27={v[b==1].mean() if (b==1).any() else float('nan'):+.3f} (n={int((b==1).sum())})")


if __name__ == "__main__":
    {"recon": recon, "smooth": smooth, "shrink": shrink, "leak": leak, "leg5": leg5, "live": live, "final": final}[MODE]()
