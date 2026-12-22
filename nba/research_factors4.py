#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 4. Reuses research_factors3/2 engine (honest monthly walk-forward qualification, ev=hre*mm key).
MODE=t1 : S1/S2 + total gradient on exact v3.5 sets (UD4x3 T.545 RK4, UD2x3 T.54 RK5, and T.55 regular+lower_payout variants), 20 placebos, paired day-bootstrap CI,
          threshold-grid placebo (permute game totals within season), pool-level table, morning-vs-window total drift and S1 with window (P3-time proxy) totals.
MODE=t3 : new-idea + referee-crew features, leg-level fit on 25/26 -> OOS 26/27, with identical-pipeline random-feature placebos; slip-level demote deltas.
MODE=t5 : layering (S1 + best X, interaction, nested monthly rule selection with placebo-selection null).
Env: APP(underdog) NPLAC(20) B(1000) RUNTAG CFGS(optional) """
import os
os.environ.setdefault("TOPN", "15"); os.environ.setdefault("B", "1000")
import bisect, collections, random, statistics as st
import numpy as np
import research_factors2 as f2
import research_factors3 as f3
from research_factors2 import D, blk, summarize
P = f2.print; APP = f2.APP; MODE = os.environ.get("MODE", "t1"); NPLAC = int(os.environ.get("NPLAC", "20"))
CFG4 = {"UD4x3": ("UD4x3", .545, 4, 4, 3, True, None), "UD2x3": ("UD2x3", .54, 5, 2, 3, False, None),
        "UD4x3RL55": ("UD4x3RL55", .55, 4, 4, 3, True, ("regular", "lower_payout")), "UD2x3RL55": ("UD2x3RL55", .55, 5, 2, 3, False, ("regular", "lower_payout"))}
PTS = f3.PTS
FAM = lambda p: "pts" if p in PTS else {"rebounds": "reb", "assists": "ast", "threes_made": "tpm", "reb_ast": "ra"}.get(p, "oth")

def load_lines2(conn, label):
    tot = collections.defaultdict(list); spr = collections.defaultdict(list)
    for d, h, m, o, p in conn.execute("select game_date,home_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label=%s and market in ('totals','spreads') and point is not null and game_date>=date '2024-10-01'", (label,)):
        c = f3.CANON.get(h)
        if not c: continue
        if m == "totals" and str(o).lower() == "over": tot[(d, c)].append(float(p))
        elif m == "spreads" and o == h: spr[(d, c)].append(float(p))
    return {k: st.median(v) for k, v in tot.items()}, {k: st.median(v) for k, v in spr.items()}

def gap(TLD, ab, d):
    tl = TLD.get(ab, []); i = bisect.bisect_left(tl, d)
    return (d - tl[i - 1]).days if i > 0 else None

def attach(legs, G, TOT, SPR, WIN, TL, TLD):
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    for l in legs:
        l["tot"] = l["sp"] = l["gk"] = l["own"] = None; l["tot_w"] = None
        gl = G.get(l["pid"])
        if not gl: continue
        i = bisect.bisect_left(GD[l["pid"]], l["d"])
        if i >= len(gl) or gl[i][0] != l["d"]: continue
        cur = gl[i]; team, opp, home = cur[3], cur[4], cur[5]
        hab = f3.ABB.get(team if home else opp); k = (l["d"], hab); l["gk"] = k
        l["tot"] = TOT.get(k); l["tot_w"] = WIN.get(k, l["tot"]); sp = SPR.get(k)
        l["sp"] = sp
        if sp is not None: l["own"] = sp if home else -sp   # negative = own team favoured (round-3 fav3 had this inverted)
        fe = l["fe"]
        if l["tot"] is not None:
            t = l["tot"]; fe["tb"] = "<222" if t < 222 else "222-226" if t < 226 else "226-230" if t < 230 else "230-234" if t < 234 else "234-238" if t < 238 else ">=238"
        if l["own"] is not None:
            o = l["own"]; fe["fav"] = "fav10" if o <= -10 else "fav6" if o <= -6 else "dog10" if o >= 10 else "dog6" if o >= 6 else "pick"
            r = fe.get("role")
            if r: fe["role_fav"] = r + "_" + fe["fav"]
            if r and "gt" in fe: fe["role_tot"] = r + "_" + fe["gt"]
        g1 = gap(TLD, opp, l["d"]); g0 = gap(TLD, team, l["d"])
        if g1 is not None: fe["opp_b2b"] = "yes" if g1 <= 1 else "no"
        if g1 is not None and g0 is not None:
            dd_ = min(g0, 4) - min(g1, 4); fe["radv"] = "adv" if dd_ >= 2 else ("dis" if dd_ <= -2 else "even")

def ref_features(legs, conn, G, TG, TOT):
    crew = collections.defaultdict(list)
    for gid, oid in conn.execute("select game_id, coalesce(nba_official_id::text, official_id::text) from nba_stats.game_officials"): crew[gid].append(oid)
    games = []
    for gid, c in crew.items():
        tt = TG.get(gid)
        if not tt: continue
        hab = next((ab for ab, t in tt.items() if t["home"]), None)
        if not hab: continue
        d = next(iter(tt.values()))["d"]
        pts = sum(t["tot"]["pts"] for t in tt.values()); pf = sum(t["tot"]["pf"] for t in tt.values()); fta = sum(t["tot"]["fta"] for t in tt.values()); pace = sum(t["tot"]["pace"] for t in tt.values())
        ln = TOT.get((d, f3.ABB.get(hab))); games.append((d, hab, c, pts, pf, fta, pace, None if ln is None else pts - ln))
    games.sort(key=lambda x: x[0])
    rs = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0, 0.0]); hist = {k: [] for k in ("pf", "fta", "res", "pace")}
    cf = {}; i = 0; trail = {k: collections.deque(maxlen=200) for k in ("pf", "fta", "pace")}
    while i < len(games):
        j = i
        while j < len(games) and games[j][0] == games[i][0]: j += 1
        day = games[i:j]; newvals = []
        lm = {k: (sum(q) / len(q) if len(q) >= 60 else None) for k, q in trail.items()}   # trailing league mean (trend removed)
        for d, hab, c, pts, pf, fta, pace, res in day:
            v = {}
            for k, ix in (("pf", 1), ("fta", 2), ("pace", 3)):
                xs = [r[ix] / r[0] for r in (rs[o] for o in c) if r[0] >= 20]
                if len(xs) >= 2: v[k] = sum(xs) / len(xs)
            xs = [r[5] / r[4] for r in (rs[o] for o in c) if r[4] >= 20]
            if len(xs) >= 2: v["res"] = sum(xs) / len(xs)
            bins = {}
            for k, x in v.items():
                h = hist[k]
                if len(h) >= 150: bins[k] = "low" if x < h[len(h) // 3] else ("high" if x > h[2 * len(h) // 3] else "mid")
            cf[(d, f3.ABB.get(hab))] = bins; newvals.append((v, c, pf, fta, pace, res))
        for v, c, pf, fta, pace, res in newvals:
            for k, x in v.items(): bisect.insort(hist[k], x)
        for d, hab, c, pts, pf, fta, pace, res in day:
            dv = {"pf": None if lm["pf"] is None else pf - lm["pf"], "fta": None if lm["fta"] is None else fta - lm["fta"], "pace": None if lm["pace"] is None else pace - lm["pace"]}
            for o in c:
                r = rs[o]
                if dv["pf"] is not None: r[0] += 1; r[1] += dv["pf"]; r[2] += dv["fta"]; r[3] += dv["pace"]
                if res is not None: r[4] += 1; r[5] += res
        for d, hab, c, pts, pf, fta, pace, res in day: trail["pf"].append(pf); trail["fta"].append(fta); trail["pace"].append(pace)
        i = j
    n = 0
    for l in legs:
        b = cf.get(l["gk"]) if l["gk"] else None
        if b:
            n += 1
            for k, x in b.items(): l["fe"]["r_" + k] = x
    P(f"INFO4|ref games={len(games)} legs with crew bins={n}/{len(legs)}", flush=True)

# ---------- slip engine with continuous adjustment
def run2(b2, cfg, qbm, key, veto=None, adj=None, CAP=2, SHARE=1):
    name, T, RK, size, ns, flex = cfg[:6]
    day = collections.defaultdict(list)
    for (d, b), L in b2.items():
        qb = qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is None or (veto and veto(l)): continue
            day[d].append(l)
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: (-(x[key] - (adj(x) if adj else 0.0)), x["pid"])); slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            slips.append(ps); dd[d] += f2.pay(size, flex, cur) - 1.0; cnt[d] += 1
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return dd, cnt

class Cfg:
    def __init__(self, legs, name):
        self.cfg = CFG4[name]; self.name = name; lts = self.cfg[6]
        self.legs = [l for l in legs if lts is None or l["b"][2] in lts]
        for l in self.legs: l["ev"] = l["hre"] * l["mm"]
        self.b2, self.qbm = f3.wf_qual(self.legs, self.cfg[:6], "ev")
        self.ddb, self.cntb = run2(self.b2, self.cfg, self.qbm, "ev")
        P(f"BASE4|{name}|{summarize(self.ddb, self.cntb)}", flush=True)
    def run(self, veto=None, adj=None): return run2(self.b2, self.cfg, self.qbm, "ev", veto, adj)
    def delta(self, dda, cnta): return f3.deltas(self.ddb, self.cntb, dda, cnta)

def plc_flags(legs, flag, elig, seed):
    rr = random.Random(seed); prev = {}
    for s in ("Over", "Under"):
        E = [l for l in legs if l["side"] == s and elig(l)]; prev[s] = (sum(1 for l in E if flag(l)) / len(E)) if E else 0
    return {id(l): (elig(l) and rr.random() < prev[l["side"]]) for l in legs}, prev

def rule_test(C, name, flag, elig, mods=("demote",), npl=None, rng=None):
    npl = NPLAC if npl is None else npl
    fl = {id(l): bool(flag(l)) for l in C.legs}; prev = np.mean([fl[id(l)] for l in C.legs])
    for mod in mods:
        run = (lambda f: C.run(veto=lambda l: f[id(l)])) if mod == "veto" else (lambda f: C.run(adj=lambda l: 10.0 if f[id(l)] else 0.0))
        dda, cnta = run(fl); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng)
        pds = [C.delta(*run(plc_flags(C.legs, flag, elig, 4000 + s)[0])) for s in range(npl)]; pd = np.array(pds)
        P(f"R4|{C.name}|{name}|{mod}|flag={100*prev:.1f}%|ADJ {summarize(dda, cnta)}|d 25/26 {dl[0]:+.1f} 26/27 {dl[1]:+.1f} all {dl[2]:+.1f}|plc all mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} beat {100*(pd[:,2]<dl[2]).mean():.0f}%|plc 26/27 mean {pd[:,1].mean():+.1f} p90 {np.percentile(pd[:,1],90):+.1f}|CI all [{lo:+.1f},{hi:+.1f}]|slips {sum(C.cntb.values())}->{sum(cnta.values())}", flush=True)
    return fl

def with_tot(legs, src):
    for l in legs: l["tc"] = l[src]

def shuffled(legs, seed):
    rr = random.Random(seed); ks = {}
    for l in legs:
        if l["gk"] is not None and l["tot"] is not None: ks[l["gk"]] = l["tot"]
    perm = {}
    for s in (1, 2):
        kk = [k for k in ks if blk(k[0]) == s]; vv = [ks[k] for k in kk]; rr.shuffle(vv); perm.update(dict(zip(kk, vv)))
    for l in legs: l["tc"] = perm.get(l["gk"]) if l["gk"] is not None else None

def pool_table(C):
    agg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["tot"] is None: continue
            t = l["tot"]; tb = "<224" if t < 224 else "224-228" if t < 228 else "228-232.5" if t < 232.5 else "232.5-236" if t < 236 else ">=236"
            a = agg[(l["side"], tb, l["blk"])]; a[0] += 1; a[1] += l["won"]; a[2] += l["hre"]; a[3] += l["won"] * l["mm"]
    for k in sorted(agg):
        a = agg[k]; P(f"POOL4|{C.name}|{k[0]}|tot {k[1]}|season {k[2]}|n={a[0]}|hit={a[1]/a[0]:.3f}|hre={a[2]/a[0]:.3f}|resid={(a[1]-a[2])/a[0]*100:+.1f}pt|v(won*mm)={a[3]/a[0]:.3f}", flush=True)

def mode_t1(legs, conn):
    rng = np.random.default_rng(41)
    tots = sorted(l["tot"] for l in legs if l["tot"] is not None); med = tots[len(tots) // 2]
    P(f"INFO4|median total over legs={med:.1f}|share legs total>232.5 = {100*np.mean([l['tot']>232.5 for l in legs if l['tot'] is not None]):.1f}%")
    # leg-level gradient (all top-15 legs): centred residual by total bin
    S = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        if l["tot"] is None: continue
        S[(l["side"], l["fe"]["tb"], l["blk"])][0] += 1; S[(l["side"], l["fe"]["tb"], l["blk"])][1] += l["res"]
    for s in ("Over", "Under"):
        for b in ("<222", "222-226", "226-230", "230-234", "234-238", ">=238"):
            a1 = S.get((s, b, 1), [0, 0]); a2 = S.get((s, b, 2), [0, 0])
            P(f"GRAD4|{s}|tot {b}|25/26 n={a1[0]} res={100*a1[1]/max(1,a1[0]):+.2f}pt|26/27 n={a2[0]} res={100*a2[1]/max(1,a2[0]):+.2f}pt", flush=True)
    for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
        C = Cfg(legs, name); pool_table(C) if name in ("UD4x3", "UD2x3") else None
        with_tot(C.legs, "tot")
        has = lambda l: l["tc"] is not None; hasboth = lambda l: l["tc"] is not None and l["sp"] is not None
        S1 = lambda c: (lambda l: l["side"] == "Under" and l["tc"] is not None and l["tc"] > c)
        S2 = lambda c, s: (lambda l: l["side"] == "Under" and l["tc"] is not None and l["sp"] is not None and l["tc"] > c and abs(l["sp"]) >= s)
        rule_test(C, "S1 U tot>232.5", S1(232.5), has, ("demote", "veto"), rng=rng)
        rule_test(C, "S2 U tot>232.5&|sp|>=9", S2(232.5, 9), hasboth, ("demote", "veto"), rng=rng)
        for c in (226.5, 228.5, 230.5, 234.5, 236.5): rule_test(C, f"S1grid U tot>{c}", S1(c), has, ("demote",), npl=5, rng=rng)
        for c, s in ((232.5, 7), (232.5, 11), (230.5, 9)): rule_test(C, f"S2var U tot>{c}&|sp|>={s}", S2(c, s), hasboth, ("demote",), npl=5, rng=rng)
        # continuous gradient
        grid = []
        for c in (228.0, 232.5):
            for lam in (.003, .01, .03): grid.append((f"Uclip c={c} lam={lam}", (lambda l, c=c, lam=lam: lam * max(0.0, l["tc"] - c) if (l["side"] == "Under" and l["tc"] is not None) else 0.0)))
        for lam in (.002, .005, .01): grid.append((f"signed c={med:.1f} lam={lam}", (lambda l, lam=lam: (lam * (l["tc"] - med) * (1 if l["side"] == "Under" else -1)) if l["tc"] is not None else 0.0)))
        real = {}
        for nm, ad in grid:
            dda, cnta = C.run(adj=ad); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng); real[nm] = (dl, ad)
            P(f"GRADSLIP4|{C.name}|{nm}|ADJ {summarize(dda, cnta)}|d 25/26 {dl[0]:+.1f} 26/27 {dl[1]:+.1f} all {dl[2]:+.1f}|CI all [{lo:+.1f},{hi:+.1f}]", flush=True)
        # placebo by permuting game totals within season: representative continuous rules + threshold grid max
        reps = ["Uclip c=232.5 lam=0.01", f"signed c={med:.1f} lam=0.005"]
        pl = collections.defaultdict(list); gmax = []; g232 = []
        for s in range(NPLAC):
            shuffled(C.legs, 6000 + s)
            for nm in reps:
                ad = dict(grid)[nm]; pl[nm].append(C.delta(*C.run(adj=ad)))
            ds = []
            for c in (226.5, 228.5, 230.5, 232.5, 234.5, 236.5):
                fl = {id(l): (l["side"] == "Under" and l["tc"] is not None and l["tc"] > c) for l in C.legs}
                ds.append(C.delta(*C.run(adj=lambda l, fl=fl: 10.0 if fl[id(l)] else 0.0))[2])
            gmax.append(max(ds)); g232.append(ds[3])
        for nm in reps:
            a = np.array(pl[nm]); dl = real[nm][0]
            P(f"GRADPLC4|{C.name}|{nm}|real all {dl[2]:+.1f} (25/26 {dl[0]:+.1f}, 26/27 {dl[1]:+.1f})|permuted-total plc all mean {a[:,2].mean():+.1f} p90 {np.percentile(a[:,2],90):+.1f} beat {100*(a[:,2]<dl[2]).mean():.0f}%", flush=True)
        P(f"GRIDPLC4|{C.name}|demote grid c=226.5..236.5: placebo (permuted totals) best-of-grid all-delta mean {np.mean(gmax):+.1f} p90 {np.percentile(gmax,90):+.1f} max {np.max(gmax):+.1f}; placebo at 232.5 mean {np.mean(g232):+.1f}", flush=True)
        # t2: morning vs window totals (P3-time proxy), 25/26 only has window
        with_tot(C.legs, "tot_w")
        fm = {id(l): (l["side"] == "Under" and l["tot"] is not None and l["tot"] > 232.5) for l in C.legs}
        fw = {id(l): (l["side"] == "Under" and l["tot_w"] is not None and l["tot_w"] > 232.5) for l in C.legs}
        flips = sum(1 for l in C.legs if fm[id(l)] != fw[id(l)] and l["blk"] == 1); nU = sum(1 for l in C.legs if l["side"] == "Under" and l["blk"] == 1 and l["tot"] is not None)
        dm = C.delta(*C.run(adj=lambda l: 10.0 if fm[id(l)] else 0.0)); dw = C.delta(*C.run(adj=lambda l: 10.0 if fw[id(l)] else 0.0))
        P(f"DRIFT4|{C.name}|S1 flag with morning total d25/26 {dm[0]:+.1f}| with WINDOW (~P3, 25/26 only; 26/27 falls back to morning) d25/26 {dw[0]:+.1f}|flag flips morning vs window on 25/26 Under legs {flips}/{nU}", flush=True)

def main():
    conn, tmm, rows, G, TG, refgames = f2.load()
    legs = f2.build(tmm, rows, G, TG, refgames)
    f3.add_feats(legs, G, TG, conn)
    TOT, SPR = load_lines2(conn, "morning"); WIN, WSPR = load_lines2(conn, "window")
    TL, TLD = f3.tl_build(TG)
    attach(legs, G, TOT, SPR, WIN, TL, TLD)
    if MODE in ("t3", "t5"): ref_features(legs, conn, G, TG, TOT)
    for l in legs: l["tc"] = l["tot"]
    if MODE == "t1": mode_t1(legs, conn)
    if MODE == "t3": import research_factors4b as b; b.mode_t3(legs, conn, sys_mod())
    if MODE == "t5": import research_factors4b as b; b.mode_t5(legs, conn, sys_mod())
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))
def sys_mod():
    import sys; return sys.modules[__name__]
if __name__ == "__main__": main()
