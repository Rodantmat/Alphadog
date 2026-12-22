#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 4 (front: slip strategy and structure), 2026-12-22.
Builds on research_structure_r3.py / r2.py (pool qualification, strict monthly WFA, overlap-aware slip builder, void MC).
Tasks: (1) NESTED walk-forward of the config-choice step (choose structure/T/RK/sort on PRIOR days only, evaluate next month),
(2) wide UD structure grid, (3) PP / SLX(proxy) payout-aware keys, Over/Under splits, prop-group pools, (4) stake plan for DD <= DDU.
Env: STAGE=UD|PP|SLX  RUN=label  PROCS=4  NP=8  LIMIT=n  DDU=20
Every per-config daily series is already causal (WFA: qualification from days before the month only); the nested step then chooses
among those series using days before each month only. All profits = mean over NP void paths (3.5% void model) = 'v' numbers.
H1/H2 in tables = Jan-Jun / Jul-Dec 2026 (25/26 / 26/27 part)."""
import os, sys, datetime as dt, collections, time
import numpy as np, psycopg
from scipy.stats import spearmanr
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r3 as R3

STAGE = os.environ.get("STAGE", "UD"); RUN = os.environ.get("RUN", "r4"); PROCS = int(os.environ.get("PROCS", "4")); NP = int(os.environ.get("NP", "8"))
LIMIT = int(os.environ.get("LIMIT", "0")); DDU = float(os.environ.get("DDU", "20"))
SPLIT = R.SPLIT
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r4_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r4_lines(run,stage,line) values (%s,%s,%s)", (RUN, STAGE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


# ---------------------------------------------------------------- data variants
def finalize(legs, price):
    legs = sorted(legs, key=lambda l: l["d"]); agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], R.RKMAX + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    months = sorted(set((l["d"].year, l["d"].month) for l in legs if l["d"] >= R.WF0))
    for (y, m) in months:
        start = dt.date(y, m, 1)
        while i < len(legs) and legs[i]["d"] < start:
            l = legs[i]
            for r in range(l["rk"], R.RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
            i += 1
        snaps[(y, m)] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, agg=agg, price=price, snaps=snaps, byday=byday)


GRP = {"scoring": {"points", "pra", "pts_reb", "pts_ast"}, "rebast": {"rebounds", "assists", "reb_ast"}, "small": {"threes_made", "steals", "blocks", "stocks"}}
VARIANTS = {"": lambda b: True, "ov": lambda b: b[0] == "Over", "un": lambda b: b[0] == "Under",
            "sc": lambda b: b[1] in GRP["scoring"], "ra": lambda b: b[1] in GRP["rebast"], "sm": lambda b: b[1] in GRP["small"],
            "pts": lambda b: b[1] == "points", "reb": lambda b: b[1] == "rebounds", "ast": lambda b: b[1] == "assists", "pra": lambda b: b[1] == "pra", "3pm": lambda b: b[1] == "threes_made"}


def add_variants(base, names):
    A = R.DATA[base]
    for v in names:
        if v == "": continue
        f = VARIANTS[v]; R.DATA[base + "_" + v] = finalize([l for l in A["legs"] if f(l["b"])], A["price"])
        R3.tee = tee
        tee(f"LOADV {base}_{v} legs={len(R.DATA[base+'_'+v]['legs'])}")


# ---------------------------------------------------------------- config grids
def lname(ld): return "+".join(f"{sz}{k}x{n}" for sz, k, n, T, RK in ld)


def mk(app, ld, so, extra=""):
    return dict(app=app, ladder=ld, sort=so, nmin=60, fam=lname(ld), T=ld[0][3], RK=ld[0][4], name=f"{app}|{lname(ld)}|T{ld[0][3]}|RK{ld[0][4]}{extra}")


def grid_ud():
    C = []; comps = {"2P": (2, "P"), "3F": (3, "F"), "4F": (4, "F"), "5F": (5, "F"), "6F": (6, "F")}
    for a, (sz, k) in comps.items():
        for T in (.53, .54, .55, .56):
            for RK in (2, 3, 4, 5):
                for ns in (2, 3, 4, 6):
                    for so in ("ev", "sr", "rf", "rk:ev+sr+rf"): C.append(mk("UD", [[sz, k, ns, T, RK]], so))
    names = list(comps)
    for a in names:
        for b in names:
            if a == b: continue
            for (na, nb) in ((1, 1), (2, 2), (3, 3), (2, 1), (1, 2)):
                for T in (.54, .55):
                    for RK in (3, 5):
                        for so in ("sr", "rk:ev+sr+rf"):
                            C.append(mk("UD", [[comps[a][0], comps[a][1], na, T, RK], [comps[b][0], comps[b][1], nb, T, RK]], so))
    for tri in (("2P", "4F", "5F"), ("2P", "3F", "4F"), ("4F", "5F", "6F"), ("2P", "4F", "6F"), ("3F", "4F", "5F"), ("4F", "2P", "5F")):
        for ns in ((2, 2, 1), (1, 2, 1), (1, 1, 1), (2, 1, 1)):
            for T in (.54, .55):
                for so in ("sr", "rk:ev+sr+rf"):
                    C.append(mk("UD", [[comps[a][0], comps[a][1], n, T, 3 if a != "2P" else 5] for a, n in zip(tri, ns)], so))
    # deployed / named references with mixed RK
    for so in ("sr", "ev", "rk:ev+sr+rf"):
        C.append(mk("UD", [[2, "P", 3, .54, 5], [4, "F", 3, .54, 3]], so, "|dep"))
        C.append(mk("UD", [[5, "F", 3, .54, 3], [4, "F", 3, .54, 3]], so, "|dep"))
    return C


def grid_pp(app):
    C = []; S = [(2, "P"), (3, "P"), (3, "F"), (4, "P"), (4, "F"), (5, "P"), (5, "F"), (6, "P"), (6, "F")]
    main_v = ("", "ov", "un", "sc", "ra", "sm") if app == "PP" else ("", "ov", "un")
    sorts = ("hre", "sr", "rk:sr+rf", "v") if app == "PP" else ("hre", "sr", "rk:sr+rf", "v")
    for v in main_v:
        ap = app if v == "" else app + "_" + v
        for (sz, k) in S:
            for T in (.53, .55, .57):
                for RK in (3, 5):
                    for ns in (3, 6):
                        for so in sorts: C.append(mk(ap, [[sz, k, ns, T, RK]], so))
    if app == "PP":
        for v in ("pts", "reb", "ast", "pra", "3pm"):
            for (sz, k) in ((3, "P"), (4, "F"), (5, "F")):
                for so in ("hre", "sr"): C.append(mk(app + "_" + v, [[sz, k, 3, .55, 5]], so))
    # mixed PP/SLX ladders
    for (a, b) in (((3, "P"), (5, "F")), ((5, "F"), (3, "P")), ((4, "F"), (5, "F")), ((3, "F"), (5, "F"))):
        for T in (.55,):
            for so in ("hre", "sr", "rk:sr+rf"):
                C.append(mk(app, [[a[0], a[1], 3, T, 5], [b[0], b[1], 3, T, 5]], so))
    return C


# ---------------------------------------------------------------- parallel series
def worker(cfg):
    try:
        r = R3.run3(cfg, "WFA", NP)
        if len(R.CACHE) > 40: R.CACHE.clear()
        if r is None: return (cfg, None)
        X = r["X"]; p = X[:, 1:].mean(1) if X.shape[1] > 1 else X[:, 0]
        return (cfg, (r["ds"], p, r["SK"]))
    except Exception as e:
        print("ERR", cfg["name"], repr(e), flush=True); return (cfg, None)


def par_series(cfgs):
    cfgs = sorted(cfgs, key=lambda c: (c["app"], c["T"], c["RK"], c["name"])); out = []
    with Pool(PROCS) as pl:
        for i, res in enumerate(pl.imap_unordered(worker, cfgs, chunksize=6)):
            if res[1] is not None: out.append(res)
            if (i + 1) % 250 == 0: tee(f"PROG {i+1}/{len(cfgs)}")
    return out


# ---------------------------------------------------------------- metrics, nested selection
def met(prof, sl, days):
    m = sl > 0
    if m.sum() < 5: return None
    x = prof[m][:, None]; sk = sl[m]; d = np.array(days, dtype=object)[m]; is27 = np.array([q >= SPLIT for q in d])
    v = R.metrics(x, sk, is27)[0]
    return dict(roi=v[0], h1=v[1], h2=v[2], lose=v[3], run=v[4], dd=v[5], dry=v[6], units=v[7], spd=float(sk.mean()), nd=int(m.sum()))


def fm(v):
    if v is None: return "n/a"
    f = lambda z: "na" if z != z else "%+.1f" % z
    return "roi %+.1f | H1 %s H2 %s | lose %.0f%% run %d dd %.1fu dry %d | spd %.1f d %d" % (v["roi"], f(v["h1"]), f(v["h2"]), v["lose"], v["run"], v["dd"], v["dry"], v["spd"], v["nd"])


def boot(prof, sl, B=2000, blk=7, seed=3):
    m = sl > 0; p = prof[m]; s = sl[m]; n = len(p)
    if n < 10: return None
    rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); roi = np.zeros(B); dd = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:n]
        roi[b] = 100 * p[ix].sum() / s[ix].sum(); cs = np.cumsum(p[ix]); dd[b] = (np.maximum.accumulate(cs) - cs).max()
    return np.percentile(roi, [5, 95]), float((roi > 0).mean()), float(np.percentile(dd, 95))


def stake(prof, sl, tag):
    b = boot(prof, sl)
    if b is None: return ""
    (lo, hi), pp, dd95 = b; v = met(prof, sl, [dt.date(2026, 1, 1)] * len(prof))
    mult = DDU / max(dd95, 1e-9); mean_day = prof[sl > 0].mean()
    return f"{tag}: boot90 ROI [{lo:+.1f},{hi:+.1f}] P>0 {pp:.2f} | 1u/slip DD95 {dd95:.1f}u -> stake {mult:.2f}u/slip keeps DD95<={DDU:.0f}u (hist DD at that stake {v['dd']*mult:.1f}u) | exp profit {mean_day*mult:+.2f}u/bet-day"


def crit_vec(Ph, Sh, crit):
    n = Ph.shape[1]; tot_s = Sh.sum(1); tot_p = Ph.sum(1); bad = tot_s < 60
    with np.errstate(all="ignore"):
        if crit == "roi": v = tot_p / tot_s
        elif crit == "tstat": v = Ph.mean(1) / (Ph.std(1) / np.sqrt(n) + 1e-9)
        elif crit == "minhalf":
            h = n // 2; a = Ph[:, :h].sum(1) / Sh[:, :h].sum(1); b2 = Ph[:, h:].sum(1) / Sh[:, h:].sum(1); v = np.minimum(a, b2); bad |= (Sh[:, :h].sum(1) < 20) | (Sh[:, h:].sum(1) < 20)
        elif crit == "roll60":
            v = Ph[:, -60:].sum(1) / Sh[:, -60:].sum(1); bad |= Sh[:, -60:].sum(1) < 30
        else: raise ValueError(crit)
    v = np.where(bad | ~np.isfinite(v), -np.inf, v); return v


def nested(P, S, days, cidx, crit, k=1, minhist=45):
    """choose top-k configs of cidx by crit on days BEFORE each month; return eval arrays + monthly diagnostics."""
    mon = [(d.year, d.month) for d in days]; firsts = {}
    for i, m in enumerate(mon): firsts.setdefault(m, i)
    ms = sorted(firsts); prof = np.zeros(len(days)); sl = np.zeros(len(days)); ev = np.zeros(len(days), bool); picks = []; rhos = []
    for j, m in enumerate(ms):
        i0 = firsts[m]; i1 = firsts[ms[j + 1]] if j + 1 < len(ms) else len(days)
        if i0 < minhist: continue
        v = crit_vec(P[cidx, :i0], S[cidx, :i0], crit); ok = np.isfinite(v)
        if ok.sum() < 3: continue
        top = np.argsort(-v)[:k]; top = [t for t in top if ok[t]]
        sel = [cidx[t] for t in top]
        prof[i0:i1] = P[sel, i0:i1].mean(0); sl[i0:i1] = S[sel, i0:i1].mean(0); ev[i0:i1] = True; picks.append((m, sel[0]))
        ms_ = S[cidx, i0:i1].sum(1); mp = P[cidx, i0:i1].sum(1); g = ok & (ms_ >= 10)
        if g.sum() > 20:
            r = spearmanr(v[g], (mp[g] / ms_[g]))[0]
            if r == r: rhos.append(r)
    return prof, sl, ev, picks, (float(np.mean(rhos)) if rhos else float("nan"))


def config_stats(P, S, ev, cidx):
    s = S[cidx][:, ev].sum(1); p = P[cidx][:, ev].sum(1); ok = s >= 30; r = 100 * p[ok] / s[ok]
    return float(r.mean()), float(r.max()), float((r > 0).mean()), int(ok.sum())


def analyze_group(label, P, S, days, cidx, cfgs, crits=("roi", "tstat", "minhalf", "roll60"), ks=(1, 10), detail=False):
    if len(cidx) < 5: return {}
    out = {}
    for crit in crits:
        for k in ks:
            prof, sl, ev, picks, rho = nested(P, S, days, cidx, crit, k)
            if ev.sum() < 20: continue
            e = np.where(ev)[0]; v = met(prof[e], sl[e], [days[i] for i in e])
            out[(crit, k)] = (v, prof[e], sl[e], picks, rho)
    if not out: return out
    # eval-window context
    anyk = next(iter(out.values())); ev = nested(P, S, days, cidx, "roi", 1)[2]
    mean_r, best_r, share, nok = config_stats(P, S, ev, cidx)
    tee(f"R4|NEST {label}: {len(cidx)} cfgs; eval-window ({int(ev.sum())} days) context: mean cfg ROI {mean_r:+.1f} (random pick), best cfg in hindsight {best_r:+.1f} (IN-SAMPLE), share cfgs>0 {100*share:.0f}%")
    for (crit, k), (v, pr, sl_, picks, rho) in out.items():
        tee(f"R4|NEST {label} crit={crit} k={k}: {fm(v)} | mean monthly rank-corr(crit, next-month ROI) {rho:+.2f}")
    if detail:
        best = max(out.items(), key=lambda t: (t[1][0]["roi"] if t[1][0] else -1e9))
        tee("R4|NEST " + label + " best-nested picks by month (k=1, crit=%s): " % best[0][0] + "; ".join(f"{m[0]}-{m[1]:02d} {cfgs[i]['name']} {cfgs[i]['sort']}" for m, i in out[(best[0][0], 1)][3]) if (best[0][0], 1) in out else "")
    return out


def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    GL = R3.load_gamelog(conn); tee(f"LOG players={len(GL)} {time.time()-t0:.0f}s")
    R3.tee = tee
    base = {"UD": "UD", "PP": "PP", "SLX": "SLX"}[STAGE]
    R.DATA[base] = R3.load3(conn, base, tmm, GL); tee(f"LOAD {base} legs={len(R.DATA[base]['legs'])} {time.time()-t0:.0f}s")
    if STAGE == "UD": cfgs = grid_ud()
    else:
        cfgs = grid_pp(STAGE)
        add_variants(STAGE, sorted(set(c["app"].split("_", 1)[1] for c in cfgs if "_" in c["app"])))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R4|{STAGE} grid cfgs={len(cfgs)} NP={NP} {time.time()-t0:.0f}s")
    res = par_series(cfgs); tee(f"R4|series done {len(res)} cfgs {time.time()-t0:.0f}s")
    days = sorted(set(d for _, (ds, _, _) in res for d in ds)); ix = {d: i for i, d in enumerate(days)}
    C = [c for c, _ in res]; P = np.zeros((len(C), len(days))); S = np.zeros((len(C), len(days)))
    for j, (c, (ds, p, sk)) in enumerate(res):
        for d, a, b in zip(ds, p, sk): P[j, ix[d]] = a; S[j, ix[d]] = b
    fullm = [met(P[j], S[j], days) for j in range(len(C))]
    # save per-config summary
    rows = []
    for c, v in zip(C, fullm):
        if v is None: continue
        f = lambda z: None if z != z else float(z)
        rows.append((RUN, STAGE, c["app"], c["name"], c["sort"], "WFA", "v%d" % NP, 60, "none", v["spd"], v["nd"], f(v["roi"]), f(v["h1"]), f(v["h2"]), f(v["lose"]), f(v["run"]), f(v["dd"]), f(v["dry"]), f(v["units"]), None))
    R3.save(conn, rows)
    # ---- overview
    ok = [(c, v) for c, v in zip(C, fullm) if v is not None]
    rois = np.array([v["roi"] for _, v in ok])
    both = [(c, v) for c, v in ok if v["h1"] == v["h1"] and v["h2"] == v["h2"] and v["h1"] > 0 and v["h2"] > 0]
    tee(f"R4|OVERVIEW {STAGE}: {len(ok)} cfgs, mean ROI {rois.mean():+.1f}, median {np.median(rois):+.1f}, share>0 {100*(rois>0).mean():.0f}%, both-halves>0 {len(both)} ({100*len(both)/len(ok):.0f}%)")
    h1 = np.array([v["h1"] for _, v in ok]); h2 = np.array([v["h2"] for _, v in ok]); mk_ = np.isfinite(h1) & np.isfinite(h2)
    tee(f"R4|OVERVIEW corr(H1,H2 ROI) across configs {np.corrcoef(h1[mk_], h2[mk_])[0,1]:+.2f}")
    def marg(key, name):
        g = collections.defaultdict(list)
        for c, v in ok: g[key(c)].append(v["roi"])
        for k_, L in sorted(g.items(), key=lambda t: -np.mean(t[1])):
            if len(L) >= 6: tee(f"R4|MARG {name} {k_}: n={len(L)} mean ROI {np.mean(L):+.1f} median {np.median(L):+.1f} share>0 {100*np.mean(np.array(L)>0):.0f}% max {max(L):+.1f}")
    marg(lambda c: c["fam"] if len(c["ladder"]) == 1 else "mixed:" + c["fam"], "family")
    marg(lambda c: c["sort"], "sort"); marg(lambda c: c["T"], "T"); marg(lambda c: c["RK"], "RK"); marg(lambda c: c["ladder"][0][2] if len(c["ladder"]) == 1 else -1, "ns(single)")
    if STAGE != "UD": marg(lambda c: c["app"], "pool")
    marg(lambda c: lname(c["ladder"]) if len(c["ladder"]) > 1 else "single", "mixed-vs-single")
    # ---- top lists (IN-SAMPLE selection, flagged)
    def top(lst, key, nm, n=8, rev=False):
        for c, v in sorted(lst, key=key)[:n]: tee(f"R4|TOP[{nm}] (IN-SAMPLE pick) {c['name']} {c['sort']}: {fm(v)}")
    cand = [(c, v) for c, v in both if v["spd"] >= 2 and v["roi"] > 5]
    top(cand, lambda t: -t[1]["roi"], "best ROI, both halves>0")
    top(cand, lambda t: t[1]["lose"], "lowest losing days")
    top(cand, lambda t: t[1]["dry"], "shortest drought")
    top(cand, lambda t: t[1]["dd"], "smallest DD")
    top(cand, lambda t: t[1]["run"] * 100 + t[1]["dry"], "shortest losing run then drought")
    # ---- nested walk-forward
    allidx = list(range(len(C))); groups = [("ALL", allidx)]
    if STAGE == "UD":
        groups += [("SINGLE-structure", [i for i in allidx if len(C[i]["ladder"]) == 1]), ("MIXED-ladders", [i for i in allidx if len(C[i]["ladder"]) > 1])]
        fams = collections.defaultdict(list)
        for i in allidx: fams[C[i]["fam"]].append(i)
        for f_, L in sorted(fams.items()):
            if len(L) >= 12 and (f_ in ("2Px3", "3Fx3", "4Fx3", "5Fx3", "6Fx3", "2Px3+4Fx3", "4Fx3+2Px2", "5Fx3+4Fx3", "4Fx3+5Fx3", "2Px2+4Fx2") or len(L) >= 16): groups.append((f"fam {f_}", L))
        groups.append(("sorts sr+rk only", [i for i in allidx if C[i]["sort"] in ("sr", "rk:ev+sr+rf")]))
    else:
        for v_ in sorted(set(c["app"] for c in C)): groups.append((f"pool {v_}", [i for i in allidx if C[i]["app"] == v_]))
        for sz, k_ in [(2, "P"), (3, "P"), (3, "F"), (4, "P"), (4, "F"), (5, "P"), (5, "F"), (6, "P"), (6, "F")]:
            groups.append((f"struct {sz}{k_}", [i for i in allidx if len(C[i]["ladder"]) == 1 and C[i]["ladder"][0][:2] == [sz, k_]]))
        groups.append(("keys sr+rk only", [i for i in allidx if C[i]["sort"] in ("sr", "rk:sr+rf")]))
    store = {}
    for lab, L in groups:
        store[lab] = analyze_group(lab, P, S, days, L, C, detail=(lab in ("ALL", "SINGLE-structure")))
    # ---- reference fixed configs (no selection)
    refs = {"UD": [("UD2Px3+4Fx3 sr RK5/3 (deployed)", "UD|2Px3+4Fx3|T0.54|RK5|dep", "sr"), ("UD4Fx3 sr T.54 RK3", "UD|4Fx3|T0.54|RK3", "sr"), ("UD5Fx3+4Fx3 rk:ev+sr+rf", "UD|5Fx3+4Fx3|T0.54|RK3|dep", "rk:ev+sr+rf"),
                   ("UD2Px3+4Fx3 rk:ev+sr+rf RK5/3", "UD|2Px3+4Fx3|T0.54|RK5|dep", "rk:ev+sr+rf")],
            "PP": [("PP5Fx3 T.55 RK5 hre (shadow)", "PP|5Fx3|T0.55|RK5", "hre")], "SLX": [("SLX5Fx3 T.55 RK5 sr (shadow)", "SLX|5Fx3|T0.55|RK5", "sr")]}[STAGE]
    ev_all = nested(P, S, days, allidx, "roi", 1)[2]; e = np.where(ev_all)[0]
    for lab, nm, so in refs:
        for j, c in enumerate(C):
            if c["name"] == nm and c["sort"] == so:
                tee(f"R4|REF {lab}: full-window {fm(fullm[j])} || nested-eval-window {fm(met(P[j][e], S[j][e], [days[i] for i in e]))}")
                tee("R4|STAKE " + stake(P[j], S[j], lab))
    if STAGE == "UD":
        extra = [("UD2Px3+4Fx3 sr T.55 RK5", "UD|2Px3+4Fx3|T0.55|RK5", "sr"), ("UD2Px3+4Fx3 rk T.55 RK5", "UD|2Px3+4Fx3|T0.55|RK5", "rk:ev+sr+rf"), ("UD2Px3+4Fx3 sr T.55 RK3", "UD|2Px3+4Fx3|T0.55|RK3", "sr"),
                 ("UD4Fx1+2Px2 sr T.55 RK5", "UD|4Fx1+2Px2|T0.55|RK5", "sr"), ("UD4Fx1+2Px2 rk T.55 RK5", "UD|4Fx1+2Px2|T0.55|RK5", "rk:ev+sr+rf"), ("UD2Px3 sr T.55 RK5", "UD|2Px3|T0.55|RK5", "sr"),
                 ("UD4Fx3 sr T.55 RK3", "UD|4Fx3|T0.55|RK3", "sr"), ("UD5Fx3+4Fx3 sr T.55 RK5", "UD|5Fx3+4Fx3|T0.55|RK5", "sr"), ("UD5Fx3 sr T.55 RK5", "UD|5Fx3|T0.55|RK5", "sr")]
        for lab, nm, so in extra:
            for j, c in enumerate(C):
                if c["name"] == nm and c["sort"] == so:
                    tee(f"R4|REF {lab}: full-window {fm(fullm[j])} || nested-eval-window {fm(met(P[j][e], S[j][e], [days[i] for i in e]))}")
                    tee("R4|STAKE " + stake(P[j], S[j], lab))
        for fam_ in ("2Px3+4Fx3", "4Fx1+2Px2", "2Px3", "4Fx3", "5Fx3+4Fx3", "4Fx2+2Px1", "2Px2+4Fx1"):
            for TT in (.54, .55):
                idx = [j for j, c in enumerate(C) if c["fam"] == fam_ and abs(c["T"] - TT) < 1e-9 and c["sort"] in ("sr", "rk:ev+sr+rf") and "dep" not in c["name"]]
                if len(idx) < 2: continue
                pr = P[idx].mean(0); sl2 = S[idx].mean(0); tag = f"ENSEMBLE {fam_} T{TT} (mean of {len(idx)} cfgs: RK x sr/rk)"
                tee(f"R4|REF {tag}: full-window {fm(met(pr, sl2, days))}"); tee("R4|STAKE " + stake(pr, sl2, tag))
    # ---- best nested procedure stake plans
    for lab in ("ALL", "SINGLE-structure", "MIXED-ladders") if STAGE == "UD" else ("ALL", "keys sr+rk only"):
        o = store.get(lab) or {}
        for (crit, k), (v, pr, sl_, picks, rho) in o.items():
            if k == 10 and crit in ("roi", "tstat"):
                tee("R4|STAKE " + stake(pr, sl_, f"NESTED {lab} crit={crit} k={k} ({fm(v)})"))
                b = boot(pr, sl_)
                if b: tee(f"R4|NESTCI {lab} crit={crit} k={k}: boot90 [{b[0][0]:+.1f},{b[0][1]:+.1f}] P>0 {b[1]:.2f}")
    tee(f"R4|DONE {STAGE} {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
