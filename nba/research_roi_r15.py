#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 15 (2026-12-22). Output table nba_research.x_roi_r15_lines (run, mode, ts, line).
Imports research_roi_r14 (-> r14f features, r13 attach13, r12 canonical builder replica, r11 exact builder replica). Builder, production tables, other workflows untouched.
Env: APP (underdog|prizepicks|sleeper|fliff) QUAL (own|pp) TRAIL (own|pp) MODES (ONE of NOHIST,FROZEN,FAM) RUN NPL FAMSET (new|old|keep|all) FROZEN_AFTER (date)
PRE-REGISTRATION (written before any r15 number was produced; r14 results were read):
 Task 1 NOHIST: classes of legs (as-of, strictly earlier days): KNOWN (tr10 defined: cold <.4, mid .4-.6, hot >=.6) vs NOHIST (tr10 NaN) split NEWPLAYER (<6 prior board days of the player),
   RETURN (>=10 prior days but last board day >14 calendar days ago), NEWPROP (>=10 player days, <6 days on this prop), SIDETHIN (prop days>=6, same-side days<6), plus cross cuts on minutes ratio mr and on
   board COVERAGE cov10 = share of the player's last 10 NBA games (player_game_log) on which the board carried ANY line for that player/prop (low coverage = lines posted only sometimes = availability artifact candidate).
   Statistic: residual won - p_hier, pools T.535 RK7 and T.545 RK3, by season, side, class; contrast NOHIST vs KNOWN-MID with SE; permutation null (200 shuffles of the flag within month x prop). Verdict rule: real edge only if the contrast is positive in BOTH seasons and does not vanish within the high-coverage stratum.
 Task 2 FROZEN: UD2 n10 T.535 RK5 caps o10 key p_hier as-of side drop S:A:r0 + veto vebA_k8_w10>=.6 (identical to r14 FT14-1) and its ungated twin; score every day graded after FROZEN_AFTER (default 2026-12-21). No tuning.
 Task 3 FAM new (5 families, all VETO form: no-history legs pass; high = good): vcrun = signed run of leg-side outcomes on the player/prop (both sides pooled, oriented; negative = cold run), thr {-1,-2,-3};
   vhrun = -run (regression to the line: veto hot runs), thr {-3,-4,-5}; vmvA = -mvh5 (line moved AGAINST the bettor vs mean of last 5 lines, relative), thr {-.03,-.06,-.10}; vtrLM = tr10 only for low-minutes legs (m5<=28) else pass, thr {.5,.6,.65};
   vtrb3 = L3 oriented momentum (both sides pooled, last 3), thr {.3,.5}. HEADLINE (frozen now): vcrun>=-2, vhrun>=-5, vmvA>=-.06, vtrLM>=.6, vtrb3>=.3. Cells T{.535,.545} x RK{3,5,7}, o10, UD2 n10 / UD4 n6 (PP2P,PP3P n10; PP4F,PP5F n6), nested rule r12, placebo NPL sweeps (shuffle within month x bucket).
 Task 4 FAM old (r14 veto families on PP/Sleeper, which r14 never ran in veto form) and FAM keep: as-of keep lists (R11 keepwf analogue, re-implemented in this chain: cell = prop x side x line type [x opponent-allowed tertile], kept iff
   prior shrunk mean payoff sum/(n+30) > 0 with n>=40, payoff = won*1.7857-1; keepA drops unknown cells, keepV (veto) drops only known-negative cells). Re-implementation, not the R11 object: opponent index = as-of over-rate allowed by the opposing team per prop, side-signed, tertiles.
"""
import os, sys, math, collections, datetime as dt, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import research_roi_r14 as R14
import research_roi_r14f as FT
R13 = R14.R13; Y = R14.Y; X = R14.X; R9 = R14.R9; S = R14.S; R7 = R14.R7; R8 = R14.R8; R6 = R14.R6
E = os.environ.get; D = dt.date.fromisoformat
RUN = E("RUN", "r15"); NPL = int(E("NPL", "40")); MODES = E("MODES", "NOHIST").split(","); TRAIL = E("TRAIL", "own"); FAMSET = E("FAMSET", "new")
FROZEN_AFTER = D(E("FROZEN_AFTER", "2026-12-21"))
TA = Y.TA; APPN = Y.APPN; EX = Y.EX; STR = Y.STR
_wc = None; T0 = time.time()


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r15_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r15_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_" + TA, "R15", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (X, R9, R8, R7, R6, S, Y, R13, R14): _m.tee = tee
R14.VETO = True


# ================================================================== extra features
def build_extra(cr, cl, legs, conn):
    """run-length features, L3 momentum, low-minute veto, line-move veto, keep lists. returns dict name->array (also written into legs)."""
    idx = [i for i, r in enumerate(cr) if not r[11]]
    src = pd.DataFrame({"pid": [cr[i][8] for i in idx], "prop": [cr[i][2] for i in idx], "side": [cr[i][1] for i in idx], "d": [cr[i][0].toordinal() for i in idx], "v": [float(cr[i][4]) for i in idx]})
    leg = pd.DataFrame({"pid": [l["pid"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs], "d": [l["d"].toordinal() for l in legs]})
    ov = (leg.side.values == "Over"); out = {}
    sb = src.copy(); sb["v"] = np.where(sb.side == "Over", sb.v, 1.0 - sb.v)
    t2 = FT.Tr(sb[["pid", "prop", "d", "v"]], ["pid", "prop"]); loc = t2.locate(leg)
    ob = (t2.v >= .5).astype(int); gc = t2.gc; rl = np.ones(len(ob), int)
    for i in range(1, len(ob)):
        if gc[i] == gc[i - 1] and ob[i] == ob[i - 1]: rl[i] = rl[i - 1] + 1
    hi = loc["hi"]; st = loc["st"]; n = hi - st; j = np.maximum(hi - 1, 0); okk = loc["ok"] & (n >= 3)
    last_over = ob[j] == 1; run = rl[j].astype(float); srun = np.where(last_over == ov, run, -run)
    srun = np.where(okk, np.minimum(srun, n), np.nan)       # run cannot exceed the as-of history length
    srun = np.where(okk, np.clip(srun, -12, 12), np.nan)
    out["srun"] = srun
    out["vcrun"] = np.where(np.isfinite(srun), srun, 99.0)
    out["vhrun"] = np.where(np.isfinite(srun), -srun, 99.0)
    p3 = t2.last(loc, 3, 3); trb3 = np.where(ov, p3, 1.0 - p3); out["trb3"] = trb3; out["vtrb3"] = np.where(np.isfinite(trb3), trb3, 1.0)
    mv = np.array([l.get("mvh5", np.nan) for l in legs], float); out["vmvA"] = np.where(np.isfinite(mv), -mv, 1.0)
    m5 = np.array([l.get("m5", np.nan) for l in legs], float); tr10 = np.array([l.get("tr10", np.nan) for l in legs], float); trE = np.array([l.get("trE", np.nan) for l in legs], float)
    low = np.isfinite(m5) & (m5 <= 28.0)
    out["vtrLM"] = np.where(low & np.isfinite(tr10), tr10, 1.0); out["vtrELM"] = np.where(low & np.isfinite(trE), trE, 1.0)
    trav_ = np.array([l.get("trav", np.nan) for l in legs], float); tr5_ = np.array([l.get("tr5", np.nan) for l in legs], float)
    out["vtravLM"] = np.where(low & np.isfinite(trav_), trav_, 1.0); out["vtr5LM"] = np.where(low & np.isfinite(tr5_), tr5_, 1.0)
    for cut in (22, 24, 26, 30, 32, 36):          # robustness of the minutes cut (r15 sweep, not a selection)
        lw = np.isfinite(m5) & (m5 <= cut); out[f"vtrLM{cut}"] = np.where(lw & np.isfinite(tr10), tr10, 1.0)
    hi_m = np.isfinite(m5) & (m5 > 28.0); out["vtrHM"] = np.where(hi_m & np.isfinite(tr10), tr10, 1.0)      # control: same veto on HIGH-minutes legs only
    for k, a in out.items():
        for i, l in enumerate(legs): l[k] = float(a[i]) if a[i] == a[i] else float("nan")
    return out


def build_keep(legs, cr, conn=None):
    """as-of keep lists (R11 keepwf analogue). cell = (prop, side, line type [, opp tertile]); payoff v = won*1.7857-1 (flat PP proxy)."""
    n = len(legs); d = np.array([l["d"].toordinal() for l in legs]); won = np.array([float(l.get("won", np.nan)) if l.get("won") is not None else np.nan for l in legs])
    ok = np.isfinite(won); v = np.where(ok, won * 1.7857 - 1.0, 0.0)
    prop = pd.factorize(np.array([l["b"][1] for l in legs]))[0]; side = np.array([1 if l["b"][0] == "Over" else 0 for l in legs]); lt = pd.factorize(np.array([str(l["b"][2]) for l in legs]))[0]
    # opponent-allowed index: over-rate allowed by the opposing team on this prop, as-of (K=60 toward .5)
    tmap = {}
    if conn is not None:
        best = {}
        for tid, ab, c in conn.execute("select team_id, split_part(matchup,' ',1), count(*) from nba_stats.player_game_log where game_date>='2025-10-01' group by 1,2").fetchall():
            if tid not in best or c > best[tid][1]: best[tid] = (ab, c)
        tmap = {k: v[0] for k, v in best.items()}
    team = [tmap.get(l.get("team"), l.get("team")) for l in legs]; game = [l.get("game") for l in legs]; opp = []
    for t, g in zip(team, game):
        o = "?"
        try:
            if g is not None and len(g) == 2 and g[0] != "T" and t in g: o = g[1] if g[0] == t else g[0]
        except Exception: o = "?"
        opp.append(o)
    opp_unknown = np.array([o == "?" for o in opp], bool); opp = pd.factorize(np.array(opp))[0]
    overout = np.where(side == 1, won, 1.0 - won)
    key = opp.astype(np.int64) * 1000 + prop; order = np.lexsort((np.arange(n), d, key)); oi = np.full(n, np.nan)
    ks = key[order]; ds = d[order]; os_ = np.where(ok, overout, 0.0)[order]; oks = ok[order]
    i = 0
    while i < n:
        j = i
        while j < n and ks[j] == ks[i]: j += 1
        s = 0.0; c = 0.0; a = i
        while a < j:                                     # process day groups: value uses strictly earlier days
            b_ = a
            while b_ < j and ds[b_] == ds[a]: b_ += 1
            for q in range(a, b_): oi[order[q]] = (s + 60 * .5) / (c + 60) - .5
            for q in range(a, b_):
                if oks[q]: s += os_[q]; c += 1
            a = b_
        i = j
    sg = np.where(side == 1, 1.0, -1.0); oi = oi * sg; oi[opp_unknown] = np.nan; fin = np.isfinite(oi)
    tee(f"KEEP|opp index known for {fin.sum()} of {n} legs; sample team/game {[(team[k], game[k]) for k in range(0, n, max(1, n // 4))][:4]}")
    if fin.sum() >= 1000:
        q1, q2 = np.nanquantile(oi[fin], [1 / 3, 2 / 3]); lvl = np.where(~fin, 3, np.where(oi <= q1, 0, np.where(oi <= q2, 1, 2)))
    else: lvl = np.full(n, 3)
    res = {}
    for nm, cell in (("keep", (prop * 2 + side) * 4 + lt), ("keepd", ((prop * 2 + side) * 4 + lt) * 4 + lvl)):
        cell = pd.factorize(cell)[0]; order = np.lexsort((np.arange(n), d, cell)); cs = cell[order]; dsx = d[order]; vs = v[order]; oks = ok[order]
        sm = np.zeros(n); cn = np.zeros(n); i = 0
        while i < n:
            j = i
            while j < n and cs[j] == cs[i]: j += 1
            s = 0.0; c = 0.0; a = i
            while a < j:
                b_ = a
                while b_ < j and dsx[b_] == dsx[a]: b_ += 1
                for q in range(a, b_): sm[order[q]] = s; cn[order[q]] = c
                for q in range(a, b_):
                    if oks[q]: s += vs[q]; c += 1
                a = b_
            i = j
        shr = sm / (cn + 30.0); known = cn >= 40
        kA = np.where(known & (shr > 0), 1.0, 0.0); kV = np.where(known & (shr <= 0), 0.0, 1.0)
        res[nm + "A"] = kA; res[nm + "V"] = kV
        tee(f"KEEP|{nm}: share kept (A) {kA.mean():.3f}, share known {known.mean():.3f}, veto share (V) {1 - kV.mean():.3f}")
    for k, a in res.items():
        for i, l in enumerate(legs): l[k] = float(a[i])
    return res


def grid_new():
    return {"vcrun": (-1, -2, -3), "vhrun": (-3, -4, -5), "vmvA": (-.03, -.06, -.10), "vtrLM": (.5, .6, .65), "vtrb3": (.3, .5)}


def grid_old():
    sp = {"vtr10": (.5, .55, .6, .65), "vtrE": (.5, .55, .6, .65), "vtrav": (.5, .55, .6, .65), "vtrb10": (.5, .6)}
    for K in (4, 8, 16): sp[f"vebX_k{K}_w10"] = (0.0, .03, .06)
    sp["vebA_k8_w10"] = (.55, .6, .65); sp["vebA_k4_w10"] = (.55, .6)
    return sp


def grid_lm():
    sp = {f"vtrLM{c}": (.55, .6, .65) for c in (22, 24, 26, 30, 32, 36)}
    sp.update({"vtrLM": (.5, .55, .6, .65, .7), "vtrELM": (.55, .6, .65), "vtravLM": (.55, .6, .65), "vtr5LM": (.5, .6), "vtrHM": (.55, .6, .65)}); return sp


def grid_keep(): return {"keepA": (.5,), "keepV": (.5,), "keepdA": (.5,), "keepdV": (.5,)}


HEAD_NEW = {"vcrun": ("vcrun", -2), "vhrun": ("vhrun", -5), "vmvA": ("vmvA", -.06), "vtrLM": ("vtrLM", .6), "vtrb3": ("vtrb3", .3)}
HEAD_LM = {k: (k, .6) for k in ("vtrLM22", "vtrLM24", "vtrLM26", "vtrLM30", "vtrLM32", "vtrLM36", "vtrLM", "vtrELM", "vtravLM", "vtr5LM", "vtrHM")}
HEAD_KEEP = {k: (k, .5) for k in ("keepA", "keepV", "keepdA", "keepdV")}
HEAD_OLD = {"vtr10": ("vtr10", .6), "vtrE": ("vtrE", .6), "vtrav": ("vtrav", .6), "vtrb10": ("vtrb10", .6), "vebX": ("vebX_k8_w10", .03), "vebA": ("vebA_k8_w10", .6)}


def attach_all(conn, cr, cl, legs, want_keep=False):
    src_r = src_l = None
    if TRAIL == "pp" and APPN != "prizepicks":
        rp, lp, _, _ = X.ld(conn, "prizepicks"); src_r, src_l = Y.canon(rp, lp)
    F13 = R13.attach13(cr, cl, legs, conn, src_r, src_l, tag=f"[{TRAIL}]")
    F = FT.build(src_r if src_r is not None else cr, src_l if src_l is not None else cl, legs); F.update(FT.add_veto(F, legs))
    EXF = build_extra(cr, cl, legs, conn)
    if want_keep: build_keep(legs, cr, conn)
    tee("FEATS15|" + " ".join(f"{k}:{np.isfinite(np.array([l.get(k, np.nan) for l in legs], float)).mean():.2f}" for k in list(EXF) + ["mvh5", "m5", "mr", "tr10"]))
    return F13, F, EXF


# ================================================================== NOHIST (task 1)
def arr(cs, k): return np.array([c.get(k, np.nan) for c in cs], float)


def board_context(cr, legs, conn):
    """per-leg as-of context: pid prior board days, last gap, prop days, same-side days, cov10 (share of last-10 NBA games with a board line for pid/prop)."""
    import research_atlas as ra
    pd_days = collections.defaultdict(set); pp_days = collections.defaultdict(set); ps_days = collections.defaultdict(set)
    for r in cr:
        o = r[0].toordinal(); pd_days[r[8]].add(o); pp_days[(r[8], r[2])].add(o); ps_days[(r[8], r[2], r[1])].add(o)
    pdA = {k: np.array(sorted(v)) for k, v in pd_days.items()}; ppA = {k: np.array(sorted(v)) for k, v in pp_days.items()}; psA = {k: np.array(sorted(v)) for k, v in ps_days.items()}
    g = ra.load_gamelog(conn); gd = collections.defaultdict(list)
    for p, dte in zip(g.pid.values, g.game_date.values): gd[p].append(pd.Timestamp(dte).toordinal() if not hasattr(dte, "toordinal") else dte.toordinal())
    gA = {k: np.array(sorted(set(v))) for k, v in gd.items()}
    n = len(legs); npid = np.zeros(n); gap = np.full(n, np.nan); nprop = np.zeros(n); nside = np.zeros(n); cov = np.full(n, np.nan); ngl = np.zeros(n)
    for i, l in enumerate(legs):
        p = l["pid"]; d = l["d"].toordinal(); a = pdA.get(p)
        if a is not None:
            h = np.searchsorted(a, d, "left"); npid[i] = h
            if h > 0: gap[i] = d - a[h - 1]
        b = ppA.get((p, l["b"][1])); nprop[i] = 0 if b is None else np.searchsorted(b, d, "left")
        c = psA.get((p, l["b"][1], l["b"][0])); nside[i] = 0 if c is None else np.searchsorted(c, d, "left")
        ga = gA.get(p)
        if ga is not None:
            h = np.searchsorted(ga, d, "left"); ngl[i] = h
            if h >= 5:
                last = ga[max(0, h - 10):h]; cov[i] = np.isin(last, b).mean() if b is not None else 0.0
    return npid, gap, nprop, nside, cov, ngl


def mech15(legs, cr, conn):
    G = S.GDAYS; npid, gap, nprop, nside, cov, ngl = board_context(cr, legs, conn)
    bidx = {id(l): i for i, l in enumerate(legs)}
    rng = np.random.default_rng(15)
    for (T, RK) in ((.535, 7), (.545, 3)):
        pool = S.pool(X.UDK, T, RK, "none", EX); cs = [c for d in G for c in (pool.get(d) or []) if not c["void"]]
        ii = np.array([bidx.get(id(c), -1) for c in cs])
        if (ii < 0).any():
            # pool legs are copies: map by (d,pid,b)
            key = {(l["d"], l["pid"], l["b"]): i for i, l in enumerate(legs)}; ii = np.array([key.get((c["d"], c["pid"], c["b"]), -1) for c in cs])
        okm = ii >= 0; tee(f"NOHIST|{TA} pool T{T} RK{RK}: {len(cs)} legs, mapped to leg state {int(okm.sum())}")
        cs = [c for c, o in zip(cs, okm) if o]; ii = ii[okm]
        won = arr(cs, "won"); ph = arr(cs, "p_hier"); res = won - ph; tr10 = arr(cs, "tr10"); mr = arr(cs, "mr")
        s2 = np.array([c["d"] >= R9.SPLIT for c in cs]); over = np.array([c["b"][0] == "Over" for c in cs]); mon = np.array([c["d"].year * 12 + c["d"].month for c in cs]); prp = pd.factorize(np.array([c["b"][1] for c in cs]))[0]
        a_pid = npid[ii]; a_gap = gap[ii]; a_prop = nprop[ii]; a_side = nside[ii]; a_cov = cov[ii]; a_ngl = ngl[ii]
        known = np.isfinite(tr10); nh = ~known
        cls = np.full(len(cs), "KNOWN", dtype=object)
        cls[known & (tr10 < .4)] = "K_cold"; cls[known & (tr10 >= .4) & (tr10 < .6)] = "K_mid"; cls[known & (tr10 >= .6)] = "K_hot"
        c_np = nh & (a_pid < 6); c_ret = nh & ~c_np & (a_pid >= 10) & (a_gap > 14); c_prop = nh & ~c_np & ~c_ret & (a_pid >= 10) & (a_prop < 6)
        c_side = nh & ~c_np & ~c_ret & ~c_prop & (a_prop >= 6)
        cls[nh] = "NH_other"; cls[c_side] = "NH_sidethin"; cls[c_prop] = "NH_newprop"; cls[c_ret] = "NH_return"; cls[c_np] = "NH_newplayer"
        def row(m):
            n = int(m.sum())
            if n < 15: return f"n {n}"
            r = res[m]; return f"n {n} won {won[m].mean():.3f} resid {r.mean():+.4f} +-{r.std() / math.sqrt(n):.4f}"
        tee(f"NOHIST|{TA} T{T} RK{RK} POOL: {row(np.ones(len(cs), bool))}")
        for c in ("K_cold", "K_mid", "K_hot", "NH_newplayer", "NH_return", "NH_newprop", "NH_sidethin", "NH_other"):
            m = cls == c
            tee(f"NOHIST|{TA} T{T} RK{RK} CLASS {c}: ALL {row(m)} | 25/26 {row(m & ~s2)} | 26/27 {row(m & s2)} | Over {row(m & over)} | Under {row(m & ~over)}")
        for nm, m in (("NOHIST all", nh), ("KNOWN all", known)):
            tee(f"NOHIST|{TA} T{T} RK{RK} GROUP {nm}: ALL {row(m)} | 25/26 {row(m & ~s2)} | 26/27 {row(m & s2)} | Over {row(m & over)} | Under {row(m & ~over)}")
        # contrast NOHIST vs K_mid (and vs KNOWN), by season, with SE and permutation null
        def contrast(a, b, mask=None):
            mk = np.ones(len(cs), bool) if mask is None else mask; ma = a & mk; mb = b & mk
            if ma.sum() < 30 or mb.sum() < 30: return None
            d_ = res[ma].mean() - res[mb].mean(); se = math.sqrt(res[ma].var() / ma.sum() + res[mb].var() / mb.sum()); return d_, se, int(ma.sum()), int(mb.sum())
        fm = lambda q: "na" if q is None else "%+.4f +-%.4f (n %d vs %d, t %+.1f)" % (q[0], q[1], q[2], q[3], q[0] / q[1])
        mid = cls == "K_mid"
        for nm, b in (("K_mid", mid), ("KNOWN", known)):
            tee(f"NOHIST|{TA} T{T} RK{RK} CONTRAST NOHIST - {nm}: ALL {fm(contrast(nh, b))} | 25/26 {fm(contrast(nh, b, ~s2))} | 26/27 {fm(contrast(nh, b, s2))} | Under {fm(contrast(nh, b, ~over))} | Over {fm(contrast(nh, b, over))}")
        for c in ("NH_newplayer", "NH_return", "NH_newprop", "NH_sidethin"):
            tee(f"NOHIST|{TA} T{T} RK{RK} CONTRAST {c} - K_mid: ALL {fm(contrast(cls == c, mid))} | 25/26 {fm(contrast(cls == c, mid, ~s2))} | 26/27 {fm(contrast(cls == c, mid, s2))}")
        # permutation null of the NOHIST - K_mid contrast (shuffle flag within month x prop among nohist+mid)
        pool_m = nh | mid; g = mon * 1000 + prp; obs = contrast(nh, mid)
        if obs is not None:
            idxs = np.where(pool_m)[0]; gg = g[idxs]; flag = nh[idxs]; nulls = []
            o1 = np.lexsort((np.arange(len(idxs)), gg))
            for _ in range(200):
                o2 = np.lexsort((rng.random(len(idxs)), gg)); f2 = np.empty(len(idxs), bool); f2[o1] = flag[o2]
                a_ = res[idxs][f2]; b_ = res[idxs][~f2]; nulls.append(a_.mean() - b_.mean())
            nulls = np.array(nulls); tee(f"NOHIST|{TA} T{T} RK{RK} PERM NOHIST-K_mid: obs {obs[0]:+.4f} null mean {nulls.mean():+.4f} sd {nulls.std():.4f} P(null>=obs) {np.mean(nulls >= obs[0]):.3f}")
        # availability / coverage artifact: board coverage of the player's last 10 NBA games
        tee(f"NOHIST|{TA} T{T} RK{RK} COVERAGE cov10 (share of last-10 NBA games with a board line for the pid/prop): nohist median {np.nanmedian(a_cov[nh]) if np.isfinite(a_cov[nh]).any() else float('nan'):.2f} known median {np.nanmedian(a_cov[known]) if np.isfinite(a_cov[known]).any() else float('nan'):.2f}; nohist with cov NaN (<5 prior games in log) {100 * np.mean(~np.isfinite(a_cov[nh])):.0f}%")
        for nm, mk in (("cov10<.5", np.isfinite(a_cov) & (a_cov < .5)), ("cov10 .5-.8", np.isfinite(a_cov) & (a_cov >= .5) & (a_cov < .8)), ("cov10>=.8", np.isfinite(a_cov) & (a_cov >= .8)), ("cov NaN (new to NBA log)", ~np.isfinite(a_cov))):
            tee(f"NOHIST|{TA} T{T} RK{RK} COV {nm}: NOHIST {row(nh & mk)} | K_mid {row(mid & mk)} | contrast {fm(contrast(nh, mid, mk))} | 25/26 {fm(contrast(nh, mid, mk & ~s2))} | 26/27 {fm(contrast(nh, mid, mk & s2))}")
        # minutes-ratio role-change cross cut inside NOHIST
        for nm, mk in (("mr<.85 (minutes falling)", np.isfinite(mr) & (mr < .85)), ("mr .85-1.15 (stable)", np.isfinite(mr) & (mr >= .85) & (mr <= 1.15)), ("mr>1.15 (minutes rising)", np.isfinite(mr) & (mr > 1.15)), ("mr NaN", ~np.isfinite(mr))):
            tee(f"NOHIST|{TA} T{T} RK{RK} ROLE {nm}: NOHIST {row(nh & mk)} | K_mid {row(mid & mk)} | contrast {fm(contrast(nh, mid, mk))}")
        # first-K board appearances of the player (new on the board), as-of count of prior days
        for lo, hi_ in ((0, 2), (3, 5), (6, 9), (10, 19), (20, 999)):
            mk = (a_pid >= lo) & (a_pid <= hi_); tee(f"NOHIST|{TA} T{T} RK{RK} PRIOR-DAYS {lo}-{hi_}: {row(mk)} | 25/26 {row(mk & ~s2)} | 26/27 {row(mk & s2)}")
        # leg payoff in UD pool if available
        mm = arr(cs, "mm")
        if np.isfinite(mm).any():
            pay = won * np.where(np.isfinite(mm), mm, 1.0) - 1.0
            for c in ("K_cold", "K_mid", "K_hot", "NH_newplayer", "NH_return", "NH_newprop", "NH_sidethin"):
                m = cls == c
                if m.sum() > 15: tee(f"NOHIST|{TA} T{T} RK{RK} PAYOFF {c}: n {int(m.sum())} mean {pay[m].mean():+.3f}")


# ================================================================== FROZEN (task 2)
def frozen(legs):
    G, is_, ho9, oos5, hox, h1, h2 = M = R14.masks14(); cells = [(.535, 5)]
    spec = {"vebA_k8_w10": (.6,), "vebX_k8_w10": (.03,)}
    tee("FROZEN|SPEC UD2 n10 T.535 RK5 caps o10 key p_hier as-of side drop S:A:r0; gate vebA_k8_w10>=.6 (veto: NaN passes); alt vebX_k8_w10>=.03; twin = ungated same cell; after " + str(FROZEN_AFTER))
    tasks = []
    for sn, n in STR:
        if sn != "UD2": continue
        tasks.append((sn, Y.sp0(.535, 5), "p_hier", "o10", "S:A:r0", Y.NL, ""))
        for f, ths in spec.items():
            for th in ths: tasks.append((sn, Y.sp0(.535, 5), "p_hier", "o10", "S:A:r0", Y.NL, f"g:{f}:{th:g}"))
    res = X.prun(tasks); C = R13.collect13(res)["UD2"]
    P0, S0 = C[(.535, 5, "", 0.0)][10]
    newm = np.array([d > FROZEN_AFTER for d in G]); tee(f"FROZEN|graded days in state {len(G)}, last {G[-1]}, NEW days after {FROZEN_AFTER}: {int(newm.sum())}")
    for nm, key in (("vebA>=.6 (FROZEN)", (.535, 5, "vebA_k8_w10", .6)), ("vebX>=.03 (alt)", (.535, 5, "vebX_k8_w10", .03))):
        Pg, Sg = C[key][10]
        R14.series_report("FROZEN|UD2", nm, Pg, Sg, P0, S0, M)
        tee(f"FROZEN|REPRO {nm}: ALL {R14.risk(Pg, Sg, np.ones(len(G), bool))}")
        if newm.sum() == 0: tee(f"FROZEN|NEW {nm}: NO NEW GRADED DAYS (n=0 slips); cannot score. Re-run with the same spec after legs_graded_live refreshes.")
        else:
            mk = newm & ((S0 > 0) | (Sg > 0)); nsl = float(Sg[newm].sum()); tee(f"FROZEN|NEW {nm}: {R14.win_txt(Pg, Sg, newm)} | twin {R14.win_txt(P0, S0, newm)} | PAIR {R9.pf(R9.pair_days(P0, S0, Pg, Sg, mk))}")
            r = Y.pbs(P0, S0, Pg, Sg, mk, 2); tee(f"FROZEN|NEW-BOOT {nm}: {Y.pf2(r)}")
            ds = [(str(d)[5:], int(Sg[i]), round(float(Pg[i]), 1), int(S0[i]), round(float(P0[i]), 1)) for i, d in enumerate(G) if newm[i]]; tee(f"FROZEN|NEWDAYS {nm}: {ds}")
    # last-days detail for context
    ix = [i for i, d in enumerate(G) if d >= D("2026-12-13")]
    Pg, Sg = C[(.535, 5, "vebA_k8_w10", .6)][10]
    tee("FROZEN|HODAY vebA: " + " ".join(f"{str(G[i])[5:]}:{int(Sg[i])}sl/{Pg[i]:+.1f}u(twin {int(S0[i])}sl/{P0[i]:+.1f}u)" for i in ix if Sg[i] > 0 or S0[i] > 0))


def main():
    conn, raw, lines, ppraw = Y.setup12(); tee(f"START15|APP {APPN} QUAL {Y.QUAL} TRAIL {TRAIL} modes {MODES} NPL {NPL} FAMSET {FAMSET}")
    cr, cl = Y.canon(raw, lines); legs = Y.build_state(cr, cl, ppraw); G = S.GDAYS
    tee(f"DIAG|leg keys {sorted(legs[0].keys())[:40]}; raw row sample {cr[0]}")
    FS = set(FAMSET.replace("+", ",").split(",")); want_keep = bool(FS & {"keep", "all"})
    F13, F, EXF = attach_all(conn, cr, cl, legs, want_keep)
    tee(f"DATA|last graded day in state {max(G)}; days {len(G)}; OOS5 days {sum(1 for d in G if d >= D('2026-12-17'))}; HO9 days {sum(1 for d in G if d >= D('2026-12-13'))}")
    cells = [(T, RK) for T in (.535, .545) for RK in (3, 5, 7)]
    for m in MODES:
        t1 = time.time()
        if m == "NOHIST": mech15(legs, cr, conn)
        elif m == "FROZEN": frozen(legs)
        elif m == "FAM":
            spec = {}; head = {}
            if FS & {"new", "all"}: spec.update(grid_new()); head.update(HEAD_NEW)
            if FS & {"old", "all"}: spec.update(grid_old()); head.update(HEAD_OLD)
            if FS & {"keep", "all"}: spec.update(grid_keep()); head.update(HEAD_KEEP)
            if FS & {"lm", "all"}: spec.update(grid_lm()); head.update(HEAD_LM)
            R14.HEAD = head; R14.VETO = True
            R14.grid_spec = lambda: spec
            R14.study(legs, spec, cells, NPL)
        tee(f"{m}|DONE {time.time()-t1:.0f}s")
    tee(f"ALL15|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
