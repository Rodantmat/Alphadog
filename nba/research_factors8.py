#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 8: change WHERE the leg-level factor effects are applied (pool entry boundary, lower-hre zones, other apps, new props)
and WHAT is measured (admission lift, slips/day, interactions with FDR, referee-crew, calendar-window tiredness/travel).
Pre-registration: nba/research/AGENT_FACTORS_LOG_ENTRY8.md (rule list RULES8 + verdict rules fixed BEFORE any round-8 result was seen).
Reuses round 2-7 engine (honest monthly WF qualification, ev=hre*mm, UD placeable-only, playoff days skipped, test window 2026-01..12).
MODE=screen   : leg-level screen of the 24 new pre-registered hypotheses (+TI3/OD3 as known references) in the universe, by season, by zone (pool/edge/far vs qualified pool),
                rank band, prop group (main/new), with stratified-control residual, day-bootstrap CI, one-sided p, BH-FDR (q=.10), placebo percentile.
MODE=boundary : slip-level ADMISSION tests: base pool + flagged legs at positions qb+1..qb+k (ext k) or in buckets/ranks admitted at a looser threshold T-d (lowT d); placebo flags
                (same prevalence), paired day-bootstrap on incremental profit, slips/day, DD; plus POOLSIZE8 table (all-leg extension at ns base/10/30).
Env: APP(underdog|prizepicks|sleeper|fliff) MODE RULES CFGS NPLAC(15) NSL(10) SMOKE RUNTAG B(1000) PLACEABLE(1)
Writes only nba_research.x_factors_out, x_factors_rules_r8, x_factors_flags_r8 (shadow flags; nothing alters live slips)."""
import os
os.environ.setdefault("TOPN", "15"); os.environ.setdefault("B", "1000")
import bisect, collections, math, random, statistics as st, itertools
import numpy as np
import research_factors2 as f2
import research_factors3 as f3
import research_factors4 as f4
import research_factors5 as f5
import research_factors6 as f6
import research_factors7 as f7
P = f2.print; APP = f2.APP
MODE = os.environ.get("MODE", "screen"); NPL = int(os.environ.get("NPLAC", "15")); SMOKE = os.environ.get("SMOKE", "0") == "1"
BB = int(os.environ.get("B", "1000")); TEST_FROM = f3.TEST_FROM; SEAS2 = f5.SEAS2
NSL = [int(x) for x in os.environ.get("NSL", "10").split(",") if x]
EXTS = (1, 2, 3, 5); LOWT = (0.01, 0.02, 0.03)
if SMOKE: NPL = 2; EXTS = (2,); LOWT = (0.02,); NSL = [10]
PTSF = f7.ptsf
mean = lambda v: sum(v) / len(v)

# ------------------------------------------------------------------ extra as-of features
def add8(legs, G):
    GD = {p: [x[0] for x in L] for p, L in G.items()}; n = 0
    for l in legs:
        x8 = {}; l["x8"] = x8; L = G.get(l["pid"])
        if not L or l["team"] is None: continue
        i = bisect.bisect_left(GD[l["pid"]], l["d"])
        if i >= len(L) or L[i][0] != l["d"] or i < 10: continue
        d = l["d"]; m7 = 0.0; m3 = 0.0; n7 = 0
        for y in L[max(0, i - 8):i]:
            dd_ = (d - y[0]).days
            if dd_ <= 7: m7 += y[1]["min"]; n7 += 1
            if dd_ <= 3: m3 += y[1]["min"]
        x8["m7"] = m7; x8["m3d"] = m3; x8["n7"] = n7; n += 1
    P(f"INFO8|add8 legs={len(legs)} with calendar-window minutes={n} crew-bins pf={sum(1 for l in legs if 'r_pf' in l['fe'])} fta={sum(1 for l in legs if 'r_fta' in l['fe'])} pace={sum(1 for l in legs if 'r_pace' in l['fe'])} res={sum(1 for l in legs if 'r_res' in l['fe'])} tz={sum(1 for l in legs if 'tz' in l['fe'])}", flush=True)

# ------------------------------------------------------------------ pre-registered rules (24 new + TI3/OD3 references). Every rule = hypothesis that FLAGGED legs outperform hre (action boost / admit).
O = lambda l: l["side"] == "Over"; U = lambda l: l["side"] == "Under"
def X(l, k): return l.get("x7", {}).get(k)
def X8(l, k): return l.get("x8", {}).get(k)
def FE(l, k): return l["fe"].get(k)
def d_(*ks, **kw):
    """eligibility: all x7 keys in ks defined; kw: fe=[...], x8=[...]"""
    fk = kw.get("fe", []); xk = kw.get("x8", [])
    return lambda l: all(X(l, k) is not None for k in ks) and all(FE(l, k) is not None for k in fk) and all(X8(l, k) is not None for k in xk)
soft = lambda l: X(l, "oppr") >= X(l, "oppn") - 4
tough = lambda l: X(l, "oppr") <= 5
b2b = lambda l: X(l, "gap") <= 1
g7h = lambda l: X(l, "g7") >= 4
mtD = lambda l: X(l, "m10") >= 20 and X(l, "m3") <= .85 * X(l, "m10")
mtU = lambda l: X(l, "m10") >= 20 and X(l, "m3") >= 1.15 * X(l, "m10")
uo = lambda l: X(l, "lift_z") >= .30
heavy = lambda l: X(l, "m10") >= 30
tothi = lambda l: l.get("tot") is not None and l["tot"] >= 232
REBF = ("rebounds", "pra", "reb_ast", "pts_reb")
def AND(*fs): return lambda l: all(f(l) for f in fs)
def el(side, base): return lambda l: side(l) and base(l)
def mk(rid, fam, text, side, flag, base, comps=None): return (rid, fam, text, "boost", AND(side, flag), el(side, base), comps)
def pe(rid, text, side, fa, fb, base): return (rid, "interaction", text, "boost", AND(side, fa, fb), el(side, base), (AND(side, fa), AND(side, fb)))
def both_elig(*bs): return lambda l: all(b(l) for b in bs)
RULES8 = [
 # ---- referee crew (crew bins = as-of prior-games shrunk per-ref deviation vs trailing league mean, terciles of expanding history)
 mk("CR1", "referee", "Over points-family, high-FTA crew (r_fta high)", O, lambda l: PTSF(l) and FE(l, "r_fta") == "high", d_(fe=["r_fta"])),
 mk("CR2", "referee", "Under points-family, low-FTA crew", U, lambda l: PTSF(l) and FE(l, "r_fta") == "low", d_(fe=["r_fta"])),
 mk("CR3", "referee", "Over rebounds/PRA/PR/RA, high-pace crew (r_pace high)", O, lambda l: l["prop"] in REBF and FE(l, "r_pace") == "high", d_(fe=["r_pace"])),
 mk("CR4", "referee", "Under rebounds/PRA/PR/RA, low-pace crew", U, lambda l: l["prop"] in REBF and FE(l, "r_pace") == "low", d_(fe=["r_pace"])),
 mk("CR5", "referee", "Over points-family, crew whose games historically exceed the total (r_res high)", O, lambda l: PTSF(l) and FE(l, "r_res") == "high", d_(fe=["r_res"])),
 mk("CR6", "referee", "Under points-family, crew whose games historically fall under the total (r_res low)", U, lambda l: PTSF(l) and FE(l, "r_res") == "low", d_(fe=["r_res"])),
 mk("CR7", "referee", "Over personal_fouls, high-PF crew (26/27 PP only)", O, lambda l: l["prop"] == "personal_fouls" and FE(l, "r_pf") == "high", d_(fe=["r_pf"])),
 # ---- calendar-window tiredness / travel
 mk("TC1", "tired8", "Under, >=150 minutes in prior 7 calendar days", U, lambda l: X8(l, "m7") >= 150, d_(x8=["m7"])),
 mk("TC2", "tired8", "Under, >=70 minutes in prior 3 calendar days", U, lambda l: X8(l, "m3d") >= 70, d_(x8=["m3d"])),
 mk("TC3", "tired8", "Over, fresh: <=100 minutes in prior 7 days and L10 minutes >=26", O, lambda l: X8(l, "m7") <= 100 and X(l, "m10") >= 26, d_("m10", x8=["m7"])),
 mk("TC4", "tired8", "Under, travelled east (tz shift <=-1) on <=2 days rest", U, lambda l: FE(l, "tz") == "east" and X(l, "gap") <= 2, d_("gap", fe=["tz"])),
 mk("TC5", "tired8", "Over, >=4 days rest and L10 minutes >=26", O, lambda l: X(l, "gap") >= 4 and X(l, "m10") >= 26, d_("gap", "m10")),
 # ---- interaction pairs (max 12)
 pe("P1", "Over: softest-5 defence AND opponent on b2b", O, soft, lambda l: FE(l, "opp_b2b") == "yes", d_("oppr", fe=["opp_b2b"])),
 pe("P2", "Over: softest-5 defence AND minutes trend up", O, soft, mtU, d_("oppr", "m3", "m10")),
 pe("P3", "Over: softest-5 defence AND decayed usage-out lift >=.30sd", O, soft, uo, d_("oppr", "lift_z")),
 pe("P4", "Over: minutes trend up AND usage-out lift", O, mtU, uo, d_("m3", "m10", "lift_z")),
 pe("P5", "Under: b2b AND toughest-5 defence", U, b2b, tough, d_("gap", "oppr")),
 pe("P6", "Under: b2b AND minutes trend down", U, b2b, mtD, d_("gap", "m3", "m10")),
 pe("P7", "Under: >=4 games in 7d AND toughest-5 defence", U, g7h, tough, d_("g7", "oppr")),
 pe("P8", "Under: b2b AND heavy-minutes player (L10>=30)", U, b2b, heavy, d_("gap", "m10")),
 pe("P9", "Over: usage-out lift AND game total >=232", O, uo, tothi, d_("lift_z")),
 pe("P10", "Over: softest-5 defence AND game total >=232", O, soft, tothi, d_("oppr")),
 pe("P11", "Under points-family: b2b AND low-FTA crew", U, b2b, lambda l: PTSF(l) and FE(l, "r_fta") == "low", d_("gap", fe=["r_fta"])),
 pe("P12", "Under: toughest-5 defence AND minutes trend down", U, tough, mtD, d_("oppr", "m3", "m10")),
]
RD = {r[0]: r for r in RULES8}
# known references (round 7 leg-level survivors), definitions reused from round 7
for rid in ("TI3", "OD3"):
    r7 = next(r for r in f7.RULES if r[0] == rid); RD[rid] = (rid, "known_r7", r7[2], "boost", r7[4], r7[5], None)
NEW_IDS = [r[0] for r in RULES8]; KNOWN = ["TI3", "OD3"]
MAIN_PROPS = {"points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "steals", "blocks", "stocks", "turnovers"}

# ------------------------------------------------------------------ pool/zone helpers
def zones(C):
    z = {}
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if qb is None: continue
        q = qb.get(b, 0)
        for j, l in enumerate(L): z[id(l)] = "pool" if j < q else ("edge" if (q and j < q + 5) else ("unq" if not q else "far"))
    return z

def bh(ps, q=.10):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); adj = [None] * m; prev = 1.0
    for rk in range(m, 0, -1):
        i = order[rk - 1]; prev = min(prev, ps[i] * m / rk); adj[i] = prev
    return adj

# ------------------------------------------------------------------ MODE screen
def mode_screen(legs, C0, rng):
    base = [l for l in legs if l["team"] is not None and l.get("x7")]
    days = sorted({l["d"] for l in base}); di = {d: i for i, d in enumerate(days)}; nd = len(days)
    didx = np.array([di[l["d"]] for l in base]); blkarr = np.array([l["blk"] for l in base]); res = np.array([l["won"] - l["hre"] for l in base]); val = np.array([l["won"] * l["mm"] - l["ev"] for l in base])
    won = np.array([l["won"] for l in base], float); hre = np.array([l["hre"] for l in base])
    rkb = np.array([0 if l["rk"] <= 3 else 1 if l["rk"] <= 8 else 2 for l in base]); newp = np.array([l["prop"] not in MAIN_PROPS for l in base])
    grp = [(l["side"], f4.FAM(l["prop"]), 0 if l["rk"] <= 3 else 1 if l["rk"] <= 8 else 2, l["blk"], l["b"][2]) for l in base]
    gk = {g: i for i, g in enumerate(sorted(set(grp)))}; inv = np.array([gk[g] for g in grp]); ng = len(gk)
    side = np.array([l["side"] == "Over" for l in base])
    zmap = zones(C0) if C0 is not None else {}; zarr = np.array([zmap.get(id(l), "pre") for l in base])
    rr = np.random.default_rng(88); BBS = 300 if SMOKE else 1000
    def eff(a, mask, B_=None):
        n = int(mask.sum())
        if n < 20: return n, None, None, None, None
        s_ = np.bincount(didx[mask], weights=a[mask], minlength=nd); c_ = np.bincount(didx[mask], minlength=nd).astype(float); ix_ = np.where(c_ > 0)[0]; bt = []
        for _ in range(B_ or BBS):
            w = np.bincount(rr.integers(0, len(ix_), len(ix_)), minlength=len(ix_)); bt.append((w @ s_[ix_]) / max(w @ c_[ix_], 1))
        bt = np.array(bt); lo, hi = np.percentile(bt, [5, 95]); return n, a[mask].mean(), lo, hi, (1 + (bt <= 0).sum()) / (len(bt) + 1)
    def fm(e, sc=100):
        return f"n {e[0]}" if e[1] is None else f"n {e[0]} {sc*e[1]:+.2f}pt [{sc*e[2]:+.2f},{sc*e[3]:+.2f}]"
    rows = []; ids = (NEW_IDS + KNOWN) if not os.environ.get("RULES") else os.environ["RULES"].split(",")
    if SMOKE: ids = ids[:3]
    for rid in ids:
        _, famly, text, action, flag, elig, comps = RD[rid]
        elm = np.array([bool(elig(l)) for l in base]); fl = np.array([bool(flag(l)) if e else False for l, e in zip(base, elm)]); ctrl = elm & ~fl
        cm = np.bincount(inv[ctrl], weights=res[ctrl], minlength=ng) / np.maximum(np.bincount(inv[ctrl], minlength=ng), 1)
        cv = np.bincount(inv[ctrl], weights=val[ctrl], minlength=ng) / np.maximum(np.bincount(inv[ctrl], minlength=ng), 1)
        a = res - cm[inv]; av = val - cv[inv]
        e_all = eff(a, fl); e1 = eff(a, fl & (blkarr == 1)); e2 = eff(a, fl & (blkarr == 2))
        # placebo percentile (same per-side prevalence among eligible)
        pl = []
        for _ in range(60 if SMOKE else 200):
            pm_ = np.zeros(len(base), bool)
            for sd_ in (True, False):
                e2_ = elm & (side == sd_); pv = fl[e2_].mean() if e2_.sum() else 0.0; pm_ |= e2_ & (rr.random(len(base)) < pv)
            if pm_.sum() >= 20: pl.append(a[pm_].mean())
        pct = 100 * (np.array(pl) < e_all[1]).mean() if (pl and e_all[1] is not None) else float("nan")
        lv = 100 * av[fl].mean() if fl.sum() else float("nan")
        P(f"LEGSCR8|{APP}|{rid}|{famly}|{text}|elig {int(elm.sum())} flagged {int(fl.sum())} ({100*fl.sum()/max(elm.sum(),1):.1f}%)|ALL {fm(e_all)} p1={e_all[4] if e_all[4] is not None else float('nan'):.4f}|25/26 {fm(e1)}|26/27 {fm(e2)}|placebo-pctile {pct:.0f}|dLegValue {lv:+.2f}pt", flush=True)
        zs = " || ".join(f"{z} {fm(eff(a, fl & (zarr == z), 400))}" for z in ("pool", "edge", "far", "unq"))
        P(f"LEGZONE8|{APP}|{rid}|{zs}", flush=True)
        rb = " || ".join(f"rk-band{b} {fm(eff(a, fl & (rkb == b), 400))}" for b in (0, 1, 2)); pg = " || ".join(f"{nm} {fm(eff(a, fl & (newp == v), 400))}" for nm, v in (("main-props", False), ("new-props(q1/h1/fantasy/dd/pf)", True)))
        P(f"LEGBAND8|{APP}|{rid}|{rb} || {pg}", flush=True)
        if comps:
            ca = np.array([bool(comps[0](l)) if e else False for l, e in zip(base, elm)]); cb = np.array([bool(comps[1](l)) if e else False for l, e in zip(base, elm)])
            sy = " || ".join(f"{nm} {fm(eff(a, m, 400))}" for nm, m in (("A-only", ca & ~cb), ("B-only", cb & ~ca)))
            P(f"SYNERGY8|{APP}|{rid}|pair {fm(e_all)}|{sy}", flush=True)
        both = e1[1] is not None and e2[1] is not None and e1[1] > 0 and e2[1] > 0
        rows.append((rid, famly, text, action, e_all, e1, e2, both, fl, pct, elm))
    # BH over the NEW hypotheses (known references are not part of the family)
    newr = [r for r in rows if r[0] in NEW_IDS and r[4][4] is not None]; ps = [r[4][4] for r in newr]; adj = bh(ps) if ps else []
    amap = {r[0]: a_ for r, a_ in zip(newr, adj)}; summary = []; flagstore = {}
    for rid, famly, text, action, e_all, e1, e2, both, fl, pct, elm in rows:
        n1 = e1[0]; n2 = e2[0]
        if rid in KNOWN: v = "KNOWN-REF"
        else:
            ba = amap.get(rid)
            if ba is None: v = "LEG-KILL (too rare)"
            elif ba <= .10 and both and n1 >= 100 and n2 >= 100: v = "LEG-PASS"
            elif ba <= .10 and e_all[1] is not None and e_all[1] > 0 and (e1[1] or 0) > 0: v = "LEG-WATCH (FDR ok, 26/27 n<100 or sign)"
            else: v = "LEG-KILL"
        P(f"VERDICT8|{APP}|screen|{rid}|{famly}|p1 {e_all[4] if e_all[4] is not None else float('nan'):.4f}|BH-adj {amap.get(rid, float('nan')):.4f}|sign both seasons {both}|n 25/26 {n1} 26/27 {n2}|{v}", flush=True)
        summary.append((rid, famly, text, "screen", v, f"all {fm(e_all)} | 25/26 {fm(e1)} | 26/27 {fm(e2)} | bh {amap.get(rid)} | plc {pct:.0f}"))
        if v.startswith("LEG-PASS") or v.startswith("LEG-WATCH"): flagstore[rid] = (dict(zip([id(l) for l in base], [bool(x) for x in fl])), v)
    P(f"MULT8|{APP}|screen|new hypotheses {len(newr)}|BH q.10 survivors {sum(1 for a_ in adj if a_ <= .10)}|LEG-PASS {sum(1 for s in summary if s[4]=='LEG-PASS')}", flush=True)
    write8(base, summary, flagstore)

# ------------------------------------------------------------------ MODE boundary
class Ctx:
    def __init__(self, C):
        self.C = C; self.cfg = C.cfg; name, T, RK, size, ns, flex = C.cfg[:6]
        out = f3.qual_tables(C.b2, RK); months = f3.months_of(C.legs)
        ql = {dl: {ms: f3.qualify(out, ms, T - dl, RK) for ms in months} for dl in LOWT}
        self.days = {}
        for (d, b), L in C.b2.items():
            m = d.replace(day=1); qbm = C.qbm.get(m)
            if qbm is None: continue
            qb = qbm.get(b, 0); lo = {dl: ql[dl].get(m, {}).get(b, 0) for dl in LOWT}
            if qb or any(lo.values()): self.days.setdefault(d, []).append((b, L, qb, lo))
        self.DL = sorted(self.days); self.nd = len(self.DL); self.m2 = np.array([d >= SEAS2 for d in self.DL]); self._b = {}
        self.test_days = len({d for (d, b) in C.b2 if d >= TEST_FROM})
    def pool(self, kind, par, fl):
        dm = {}; adm = []
        for d, lst in self.days.items():
            cur = []
            for b, L, qb, lo in lst:
                if kind == "base": hi = qb
                elif kind == "ext": hi = min(len(L), qb + par) if qb else 0
                else: hi = max(qb, lo[par])
                for j, l in enumerate(L[:hi]):
                    if l["team"] is None: continue
                    if j < qb: cur.append(l)
                    elif fl is None or fl.get(id(l)): cur.append(l); adm.append(l)
            if cur: dm[d] = cur
        return dm, adm
    def arr(self, dd): return np.array([dd.get(d, 0.0) for d in self.DL])
    def base(self, ns):
        if ns not in self._b:
            dm, _ = self.pool("base", 0, None); dd, cnt = greedy(dm, self.cfg, ns); self._b[ns] = (dd, cnt)
        return self._b[ns]

def greedy(daymap, cfg, ns, key="ev"):
    name, T, RK, size, _, flex = cfg[:6]; dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d in sorted(daymap):
        Cn = sorted(daymap[d], key=lambda x: (-x[key], x["pid"])); slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in Cn:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= 2: continue
                if any(len((ps | {c["pid"]}) & u) > 1 for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            slips.append(ps); dd[d] += f2.pay(size, flex, cur) - 1.0; cnt[d] += 1
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return dd, cnt

def adm_diag(adm):
    out = {}
    for s, sm in (("25/26", 1), ("26/27", 2)):
        a = [l for l in adm if l["blk"] == sm]
        out[s] = (len(a), mean([l["won"] for l in a]) if a else float("nan"), mean([l["hre"] for l in a]) if a else float("nan"), mean([l["won"] * l["mm"] for l in a]) if a else float("nan"))
    return out

def cell_eval(ctx, kind, par, fl, plcs, ns, rng, label):
    dm, adm = ctx.pool(kind, par, fl); dda, cnta = greedy(dm, ctx.cfg, ns); ddb, cntb = ctx.base(ns)
    sb = f5.stats(ddb, cntb); sa = f5.stats(dda, cnta); xa = ctx.arr(dda); xb = ctx.arr(ddb); nb = max(1, sum(cntb.values())); inc = xa - xb
    ip = 100 * inc.sum() / nb; i1 = 100 * inc[~ctx.m2].sum() / nb; i2 = 100 * inc[ctx.m2].sum() / nb
    bs = []
    for _ in range(BB): ix = rng.integers(0, ctx.nd, ctx.nd); bs.append(100 * inc[ix].sum() / nb)
    lo, hi = np.percentile(bs, [5, 95]); pl = []; padm = []
    for pf in plcs:
        dmp, admp = ctx.pool(kind, par, pf); ddp, cntp = greedy(dmp, ctx.cfg, ns); pl.append(ctx.arr(ddp)); padm.append(adm_diag(admp))
    pinc = np.array([100 * (x - xb).sum() / nb for x in pl]) if pl else np.array([0.0]); beat = 100 * (pinc < ip).mean()
    if pl:
        dx = xa - np.mean(pl, axis=0); rb = []
        for _ in range(BB): ix = rng.integers(0, ctx.nd, ctx.nd); rb.append(100 * dx[ix].sum() / nb)
        vp = (100 * dx.sum() / nb, *np.percentile(rb, [5, 95]))
    else: vp = (0.0, 0.0, 0.0)
    ad = adm_diag(adm); pm = {s: np.nanmean([p[s][3] for p in padm]) if padm else float("nan") for s in ("25/26", "26/27")}
    nact_b = sum(1 for d in cntb if cntb[d] > 0); nact_a = sum(1 for d in cnta if cnta[d] > 0)
    spd = lambda c, n_: sum(c.values()) / max(n_, 1)
    r = dict(sb=sb, sa=sa, ip=ip, i1=i1, i2=i2, ci=(lo, hi), beat=beat, vp=vp, nadm=ad["25/26"][0] + ad["26/27"][0], adm=ad, pm=pm, pinc=pinc,
             spd_b=(spd(cntb, nact_b), spd(cntb, ctx.test_days)), spd_a=(spd(cnta, nact_a), spd(cnta, ctx.test_days)))
    P(f"CELL8|{APP}|{label}|{ctx.C.name}|{kind}{par}|ns {ns}|admitted legs {ad['25/26'][0]}/{ad['26/27'][0]} (25/26 / 26/27) hit {100*ad['25/26'][1]:.1f}/{100*ad['26/27'][1]:.1f}% vs hre {100*ad['25/26'][2]:.1f}/{100*ad['26/27'][2]:.1f}% leg won*mm {ad['25/26'][3]:.3f}/{ad['26/27'][3]:.3f} (plc {pm['25/26']:.3f}/{pm['26/27']:.3f})"
      f"|ROI {sb['roi']:+.1f}->{sa['roi']:+.1f} 25/26 {sb['r1']:+.1f}->{sa['r1']:+.1f} 26/27 {sb['r2']:+.1f}->{sa['r2']:+.1f} lose {sb['lose']:.0f}->{sa['lose']:.0f}% run {sb['run']}->{sa['run']} DD {sb['dd']:.1f}->{sa['dd']:.1f}u"
      f"|slips {sb['n']}->{sa['n']} per active day {r['spd_b'][0]:.2f}->{r['spd_a'][0]:.2f} per game-day {r['spd_b'][1]:.2f}->{r['spd_a'][1]:.2f}"
      f"|incr profit/base-slip {ip:+.1f} [{lo:+.1f},{hi:+.1f}] (25/26 {i1:+.1f}, 26/27 {i2:+.1f})|plc mean {pinc.mean():+.1f} p90 {np.percentile(pinc,90):+.1f} beat {beat:.0f}%|real-minus-plc {vp[0]:+.1f} [{vp[1]:+.1f},{vp[2]:+.1f}]", flush=True)
    return r

def cell_pass(r): return r["i1"] > 0 and r["i2"] > 0 and r["ci"][0] > 0 and r["beat"] >= 90 and r["vp"][1] > 0 and r["nadm"] >= 100 and r["sa"]["r1"] > 0 and r["sa"]["r2"] > 0 and r["sa"]["roi"] >= r["sb"]["roi"] - 2.0

def mode_boundary(legs, Cs, rng):
    ids = os.environ.get("RULES", "TI3,OD3").split(","); nreq = 3 if APP == "underdog" else 2
    prim = "UD4x3" if APP == "underdog" else "PP5x6T55"; ctxs = {n: Ctx(C) for n, C in Cs.items()}
    # reproduction check + POOLSIZE8
    for n, cx in ctxs.items():
        db, cb = cx.base(cx.cfg[4]); same = all(abs(db.get(d, 0) - cx.C.ddb.get(d, 0)) < 1e-9 for d in set(db) | set(cx.C.ddb)) and sum(cb.values()) == sum(cx.C.cntb.values())
        P(f"REPRO8|{APP}|{n}|base pool reproduces engine baseline: {same}|{f2.summarize(cx.C.ddb, cx.C.cntb)}", flush=True)
        for ns in sorted(set([cx.cfg[4]] + NSL + ([30] if not SMOKE else []))):
            for kind, par in [("base", 0)] + [("ext", k) for k in EXTS]:
                dm, adm = cx.pool(kind, par, None); dd, cnt = greedy(dm, cx.cfg, ns); s = f5.stats(dd, cnt); na = sum(1 for d in cnt if cnt[d] > 0)
                P(f"POOLSIZE8|{APP}|{n}|ns {ns}|{kind}{par} all-leg boundary|slips {s['n']} per active day {sum(cnt.values())/max(na,1):.2f} per game-day {sum(cnt.values())/max(cx.test_days,1):.2f}|ROI {s['roi']:+.1f} 25/26 {s['r1']:+.1f} 26/27 {s['r2']:+.1f}|lose {s['lose']:.0f}% run {s['run']} DD {s['dd']:.1f}u|extra legs {len(adm)}", flush=True)
    summary = []; flagstore = {}
    for rid in ids:
        _, famly, text, action, flag, elig, comps = RD[rid]; fl = {id(l): bool(flag(l)) if elig(l) else False for l in legs}
        P(f"RULE8|{APP}|{rid}|{famly}|{text}|flagged {sum(fl.values())}", flush=True); res = collections.defaultdict(dict); npass = 0
        for n, cx in ctxs.items():
            plcs = {s: f4.plc_flags(cx.C.legs, flag, elig, 7000 + s)[0] for s in range(NPL)}
            for ns in sorted(set([cx.cfg[4]] + NSL)):
                for kind, par in [("ext", k) for k in EXTS] + [("lowT", dl) for dl in LOWT]:
                    r = cell_eval(cx, kind, par, fl, list(plcs.values()), ns, rng, rid); res[(kind, par, ns)][n] = r
                    if cell_pass(r): npass += 1
        # verdict: variant-level, per base ns only
        best = None
        for (kind, par, ns), cm in res.items():
            if prim not in cm: continue
            npos = sum(1 for r in cm.values() if r["i1"] > 0 and r["i2"] > 0); mb = np.mean([r["beat"] for r in cm.values()]); pr = cm[prim]
            v = "PASS" if (cell_pass(pr) and npos >= nreq) else ("SHADOW" if (pr["i1"] > 0 and pr["i2"] > 0 and npos >= nreq and mb >= 80 and pr["nadm"] >= 100) else "KILL")
            P(f"VARIANT8|{APP}|{rid}|{kind}{par}|ns {ns}|primary {prim} inc {pr['ip']:+.1f} (25/26 {pr['i1']:+.1f}, 26/27 {pr['i2']:+.1f}) CI [{pr['ci'][0]:+.1f},{pr['ci'][1]:+.1f}] beat {pr['beat']:.0f}% rmp [{pr['vp'][1]:+.1f},{pr['vp'][2]:+.1f}]|structures inc>0 both seasons {npos}/{len(cm)}|mean beat {mb:.0f}%|{v}", flush=True)
            rank = {"PASS": 2, "SHADOW": 1, "KILL": 0}[v]
            if best is None or rank > best[0] or (rank == best[0] and pr["ip"] > best[2]): best = (rank, v, pr["ip"], f"{kind}{par} ns {ns}")
        v = best[1] if best else "KILL"
        nvar = len(res); P(f"VERDICT8|{APP}|boundary|{rid}|best variant {best[3] if best else None}|{v}|PASS cells {npass} of {sum(len(c) for c in res.values())} (chance ~10%)", flush=True)
        summary.append((rid, famly, text, "boundary", v, f"best {best[3] if best else None}; PASS cells {npass}"))
        if v in ("PASS", "SHADOW"): flagstore[rid] = (fl, v)
    write8(legs, summary, flagstore)

# ------------------------------------------------------------------ output tables
def write8(legs, summary, flagstore):
    if SMOKE: return
    import psycopg
    try:
        conn = psycopg.connect(os.environ["DATABASE_URL"]); tag = os.environ.get("RUNTAG", "f8")
        conn.execute("""create table if not exists nba_research.x_factors_rules_r8(run_tag text, app text, rule_id text, family text, definition text, stage text, verdict text, detail text, created_at timestamptz default now())""")
        conn.execute("""create table if not exists nba_research.x_factors_flags_r8(run_tag text, app text, game_date date, player_id text, prop text, side text, line numeric, line_type text, rule_id text, status text, created_at timestamptz default now())""")
        for rid, famly, text, stage, v, det in summary:
            conn.execute("insert into nba_research.x_factors_rules_r8(run_tag,app,rule_id,family,definition,stage,verdict,detail) values (%s,%s,%s,%s,%s,%s,%s,%s)", (tag, APP, rid, famly, text, stage, v, det[:3000]))
        n = 0
        for rid, (fl, v) in flagstore.items():
            rows = [(tag, APP, l["d"], l["pid"], l["prop"], l["side"], l.get("line"), l["b"][2], rid, v) for l in legs if fl.get(id(l)) and l["d"] >= TEST_FROM]
            with conn.cursor() as cur: cur.executemany("insert into nba_research.x_factors_flags_r8(run_tag,app,game_date,player_id,prop,side,line,line_type,rule_id,status) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
            n += len(rows)
        conn.commit(); P(f"INFO8|wrote rules={len(summary)} flag rows={n}", flush=True)
    except Exception as e: P(f"SAVEFAIL8 {e}", flush=True)

def main():
    conn, G, TG, TL, TLD, TOT, WIN, legs = f7.prep7(); f7.add7(legs, G, TG, TL, TLD, TOT, WIN, conn); add8(legs, G)
    rng = np.random.default_rng(808); P(f"INFO8|app={APP} mode={MODE} nplac={NPL} placeable={f6.PLACE} legs={len(legs)}", flush=True)
    if MODE == "screen":
        C0 = None
        if APP in ("underdog", "prizepicks"): C0 = f4.Cfg(legs, "UD4x3" if APP == "underdog" else "PP5x6T55")
        mode_screen(legs, C0, rng)
    elif MODE == "boundary":
        names = os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55" if APP == "underdog" else "PP5x6T54,PP5x6T55,PP5x6T56").split(",")
        if SMOKE: names = names[:1] if APP == "underdog" else ["PP5x6T55"]
        Cs = {n: f4.Cfg(legs, n) for n in names}; mode_boundary(legs, Cs, rng)
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))

if __name__ == "__main__": main()
