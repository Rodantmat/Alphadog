#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 5 (front: slip strategy and structure), 2026-12-22.
Stages (env STAGE): Q = UD qualification study (why T.55 > T.54; plain T .54-.60, LCB, empirical Bayes; nested rule choice)
                    LT = UD line types (regular / lower_payout / higher_payout) in the ladder at T.55
                    S = slips/day x stake optimisation for DD95 <= DDU
                    PP = PrizePicks honest hunt (leak-free key hre only, Under/Over pools, 2-4 pick P/F, T .55-.60, LCB)
                    SL = Sleeper / Fliff own boards (weekly walk-forward, small n)
Strict walk-forward: qualification uses ONLY days before the period start (monthly for UD/PP, weekly for SL), n>=nmin, both seasons pooled.
Profits = mean of NP void paths (3.5% iid voids).  ENS = equal-weight mean of the cfgs RK{3,5} x sort{sr, rk:ev+sr+rf} (selection-free neighbourhood).
Env: STAGE RUN PROCS NP LIMIT DDU"""
import os, sys, datetime as dt, collections, time
import numpy as np, psycopg
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r3 as R3
import research_structure_r4 as R4

STAGE = os.environ.get("STAGE", "Q"); RUN = os.environ.get("RUN", "r5"); PROCS = int(os.environ.get("PROCS", "4")); NP = int(os.environ.get("NP", "8"))
LIMIT = int(os.environ.get("LIMIT", "0")); DDU = float(os.environ.get("DDU", "20")); SPLIT = R.SPLIT
D5 = {}; PC = {}; _wc = None
FAM = {"2Px3+4Fx3": [(2, "P", 3), (4, "F", 3)], "4Fx1+2Px2": [(4, "F", 1), (2, "P", 2)], "2Px2+4Fx1": [(2, "P", 2), (4, "F", 1)], "2Px3": [(2, "P", 3)], "4Fx3": [(4, "F", 3)]}
SORTS = ("sr", "rk:ev+sr+rf")


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r5_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r5_lines(run,stage,line) values (%s,%s,%s)", (RUN, STAGE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


R4.tee = tee


# ------------------------------------------------------------------ data
def load5(conn, src, lts, price, tmm, multrange=None):
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, replace(player_id,'nba_',''), roi_floor, score_roi from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (src,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mult, h, pid, rf, sr in rows:
        if lts and lt not in lts: continue
        mult = float(mult)
        if multrange and not (multrange[0] <= mult <= multrange[1]): continue
        mm = mult / 1.7857 if price == "UD" else 1.0
        by[(d, s, p, lt)].append((float(h), float(w), mm, pid, float(rf) if rf is not None else float(h), float(sr) if sr is not None else float(h)))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid, rf, sr) in enumerate(L[:R.RKMAX]):
            t = tmm.get((pid, d))
            if t is None: continue
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=t, blk=2 if d >= SPLIT else 1, ev=h * mm, rf=rf, sr=sr))
    return legs


def finalize5(legs, price, per="m", wf0=R.WF0):
    legs = sorted(legs, key=lambda l: l["d"])
    pk = (lambda d: dt.date(d.year, d.month, 1)) if per == "m" else (lambda d: d - dt.timedelta(days=d.weekday()))
    starts = sorted(set(pk(l["d"]) for l in legs if l["d"] >= wf0)); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0, 0.0]); i = 0
    for s in starts:
        while i < len(legs) and legs[i]["d"] < s:
            l = legs[i]; v = l["won"] * l["mm"]
            for r in range(l["rk"], R.RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += v; a[2] += v * v
            i += 1
        snaps[s] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, price=price, snaps=snaps, byday=byday, pk=pk, wf0=wf0)


def sub5(base, f):
    A = D5[base]; return finalize5([l for l in A["legs"] if f(l)], A["price"], "m" if A["pk"](dt.date(2026, 3, 9)) == dt.date(2026, 3, 1) else "w", A["wf0"])


def pairs_of(snap, RK):
    P = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for (b, r, k), a in snap.items():
        if r > RK: continue
        p = P[(b, r)]; p[0] += a[0]; p[1] += a[1]; p[2] += a[2]
    return P


def qualify5(snap, rule, RK, nmin):
    kind = rule[0]; qb = {}; P = pairs_of(snap, RK); m0 = .5
    if kind == "eb":
        n = s = 0
        for (b, r), a in P.items():
            if r == RK: n += a[0]; s += a[1]
        m0 = s / n if n else .5
    for (b, r), (n, s, q) in P.items():
        if n < nmin: continue
        mean = s / n
        if kind == "T": sc = mean
        elif kind == "lcb": var = max(q / n - mean * mean, 1e-6) * n / (n - 1); sc = mean - rule[2] * (var / n) ** .5
        elif kind == "eb": sc = (s + rule[2] * m0) / (n + rule[2])
        else: raise ValueError(kind)
        if sc >= rule[1]: qb[b] = max(qb.get(b, 0), r)
    return qb


def pool5(base, rule, RK, nmin):
    key = (base, rule, RK, nmin)
    if key in PC: return PC[key]
    A = D5[base]; day = collections.defaultdict(list); qc = {}
    for d, L in A["byday"].items():
        if d < A["wf0"]: continue
        pk = A["pk"](d)
        if pk not in qc: qc[pk] = qualify5(A["snaps"][pk], rule, RK, nmin)
        qb = qc[pk]
        for l in L:
            if l["b"] in qb and l["rk"] <= qb[l["b"]]: day[d].append(l)
    PC[key] = day
    return day


def run5(cfg):
    A = D5[cfg["base"]]; price = A["price"]; lad = cfg["ladder"]; rule = cfg["rule"]; nmin = cfg.get("nmin", 60)
    pools = [pool5(cfg["base"], rule, RK, nmin) for (_, _, _, RK) in lad]
    days = sorted(set().union(*[set(p) for p in pools]))
    if len(days) < 5: return None
    lad2 = [(s, k, n, 0, RK) for (s, k, n, RK) in lad]; rec = []
    for d in days:
        P = [p.get(d, []) for p in pools]
        for cur, size, kind in R3.build_day3(P, lad2, cfg["sort"]): rec.append((d, size, kind, cur))
    if len(rec) < 10: return None
    rng = np.random.default_rng(12345); m = len(rec); prof = np.zeros((m, 1 + NP))
    for i, (d, size, kind, cur) in enumerate(rec):
        prof[i, 0] = R.pay(price, size, kind, cur) - 1.0
        al = rng.random((NP, size)) >= R.VOID
        for j in range(NP): prof[i, 1 + j] = R.pay_void(price, size, kind, cur, al[j]) - 1.0
    ds = sorted(set(r[0] for r in rec)); ix = {d: k for k, d in enumerate(ds)}
    X = np.zeros((len(ds), 1 + NP)); SK = np.zeros(len(ds))
    for i, r in enumerate(rec): k = ix[r[0]]; X[k] += prof[i]; SK[k] += 1
    if len(PC) > 40: PC.clear()
    return (ds, X[:, 1:].mean(1), SK)


def worker(cfg):
    try: return (cfg, run5(cfg))
    except Exception as e:
        print("ERR", cfg["name"], repr(e), flush=True); return (cfg, None)


def par(cfgs):
    cfgs = sorted(cfgs, key=lambda c: (c["base"], str(c["rule"]), c["ladder"][0][3], c["name"])); out = []
    with Pool(PROCS) as pl:
        for i, res in enumerate(pl.imap_unordered(worker, cfgs, chunksize=4)):
            if res[1] is not None: out.append(res)
            if (i + 1) % 100 == 0: tee(f"PROG {i+1}/{len(cfgs)}")
    return out


def mat(res):
    days = sorted(set(d for _, (ds, _, _) in res for d in ds)); ix = {d: i for i, d in enumerate(days)}
    C = [c for c, _ in res]; P = np.zeros((len(C), len(days))); S = np.zeros((len(C), len(days)))
    for j, (c, (ds, p, sk)) in enumerate(res):
        for d, a, b in zip(ds, p, sk): P[j, ix[d]] = a; S[j, ix[d]] = b
    return days, C, P, S


def ens_series(P, S, C, key):
    """group configs by key(c) -> equal-weight mean series"""
    g = collections.defaultdict(list)
    for j, c in enumerate(C): g[key(c)].append(j)
    return {k: (P[v].mean(0), S[v].mean(0), len(v)) for k, v in g.items()}


def ladder_of(fam, RK): return [(s, k, n, RK) for (s, k, n) in FAM[fam]]
def rname(r): return "T%.2f" % r[1] if r[0] == "T" else ("LCB T%.2f z%.1f" % (r[1], r[2]) if r[0] == "lcb" else "EB T%.2f k%d" % (r[1], r[2]))


def ens_cfgs(base, rule, fams, tag=""):
    return [dict(base=base, rule=rule, ladder=ladder_of(f, RK), sort=so, fam=f, RK=RK, name=f"{base}|{f}|{rname(rule)}|RK{RK}|{so}{tag}", ens=f"{base}|{f}|{rname(rule)}{tag}")
            for f in fams for RK in (3, 5) for so in SORTS]


def boot2(prof, sl, hc=0.0, B=2000, blk=7, seed=3, horizon=None):
    m = sl > 0; p = prof[m] - hc * sl[m]; s = sl[m]; n = len(p); H = horizon or n
    rng = np.random.default_rng(seed); nb = int(np.ceil(H / blk)); roi = np.zeros(B); dd = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:H]
        roi[b] = 100 * p[ix].sum() / s[ix].sum(); cs = np.cumsum(p[ix]); dd[b] = (np.maximum.accumulate(cs) - cs).max()
    return float(np.percentile(roi, 5)), float(np.percentile(roi, 95)), float(np.percentile(dd, 95))


def get_tmm(conn):
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    return tmm


# ------------------------------------------------------------------ Q diagnostics
def diag_q(base="UD", RK=5):
    A = D5[base]; bins = [(-9, .50), (.50, .52), (.52, .54), (.54, .55), (.55, .56), (.56, .58), (.58, .62), (.62, 9)]
    acc = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0]); nacc = collections.defaultdict(lambda: [0, 0.0]); marg = collections.defaultdict(lambda: [0, 0.0])
    sx = collections.defaultdict(lambda: [0, 0.0, 0.0]); pts = []
    for d, L in A["byday"].items():
        if d < A["wf0"]: continue
        snap = A["snaps"][A["pk"](d)]; P = pairs_of(snap, RK)
        for l in L:
            if l["rk"] > RK: continue
            a = P.get((l["b"], l["rk"]))
            if not a or a[0] < 60: continue
            pv = a[1] / a[0]; v = l["won"] * l["mm"]
            for i, (lo, hi) in enumerate(bins):
                if lo <= pv < hi:
                    x = acc[i]; x[0] += 1; x[1] += v; x[2] += pv; x[3] += l["hre"]; break
            nb = 0 if a[0] < 120 else (1 if a[0] < 250 else (2 if a[0] < 500 else 3))
            y = nacc[(nb, pv >= .55)]; y[0] += 1; y[1] += v
            if .54 <= pv < .55: z = marg[l["b"]]; z[0] += 1; z[1] += v
            pts.append((pv, v))
    tee("R5|DIAG1 prior bucket value v(b,rank) [prior days only, n>=60] vs REALIZED leg value next month (legs rank<=5; WFA; UD all line types):")
    for i, (lo, hi) in enumerate(bins):
        n, s, pv, h = acc[i]
        if n: tee(f"R5|DIAG1 prior v in [{lo:.2f},{hi:.2f}): legs {n} prior-mean {pv/n:.4f} realized-mean {s/n:.4f} (shrink gap {s/n-pv/n:+.4f}) mean hre {h/n:.4f}")
    arr = np.array(pts); b1 = np.polyfit(arr[:, 0], arr[:, 1], 1); tee(f"R5|DIAG1 OLS realized = {b1[1]:+.3f} + {b1[0]:.3f} x prior-v  (slope<1 = regression to the mean; n={len(arr)})")
    for (nb, hi_), (n, s) in sorted(nacc.items()): tee(f"R5|DIAG2 prior-n bin {['<120','120-250','250-500','500+'][nb]} prior v>=.55 {hi_}: legs {n} realized {s/n:.4f}")
    rows = sorted(marg.items(), key=lambda t: t[1][1] - .54 * t[1][0])[:14]
    tee("R5|DIAG3 buckets entering ONLY at T.54 (prior v in [.54,.55)): worst contributors (legs, realized mean, shortfall units vs .54 x legs):")
    for b, (n, s) in rows: tee(f"R5|DIAG3 {b} legs {n} realized {s/n:.3f} shortfall {s-.54*n:+.1f}")
    tot_n = sum(v[0] for v in marg.values()); tot_s = sum(v[1] for v in marg.values())
    tee(f"R5|DIAG3 all marginal [.54,.55) legs {tot_n}: realized mean {tot_s/max(tot_n,1):.4f} vs >=.55 legs: " + ", ".join(f"{acc[i][1]/acc[i][0]:.4f}" for i in (4, 5, 6, 7) if acc[i][0]))


# ------------------------------------------------------------------ stages
def stage_Q(conn):
    diag_q("UD", 5); diag_q("UD", 3)
    rules = [("T", t) for t in (.54, .55, .56, .57, .58, .60)] + [("lcb", t, z) for t in (.50, .52, .53, .54) for z in (.5, 1.0, 1.5)] + [("lcb", .55, .5), ("lcb", .55, 1.0)] \
        + [("eb", t, k) for t in (.53, .54, .55) for k in (50, 150, 400)]
    cfgs = []
    for r in rules: cfgs += ens_cfgs("UD", r, list(FAM))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R5|Q grid cfgs={len(cfgs)} rules={len(rules)}")
    res = par(cfgs); days, C, P, S = mat(res); E = ens_series(P, S, C, lambda c: c["ens"])
    allk = sorted(E); out = {}
    for k in allk:
        p, s, nn = E[k]; v = R4.met(p, s, days)
        if v: out[k] = v; tee(f"R5|ENS {k} (n={nn}): {fm(v)}")
    # summary per rule over families
    tee("R5|RULE summary: mean over 5 families of ENS ROI | share of families with H1>0 and H2>0 | mean spd | mean lose% | mean DD1u")
    summ = []
    for r in rules:
        ks = [f"UD|{f}|{rname(r)}" for f in FAM]; vs = [out[k] for k in ks if k in out]
        if not vs: continue
        both = np.mean([(v["h1"] > 0 and v["h2"] > 0) for v in vs if v["h1"] == v["h1"] and v["h2"] == v["h2"]])
        summ.append((np.mean([v["roi"] for v in vs]), rname(r), both, np.mean([v["spd"] for v in vs]), np.mean([v["lose"] for v in vs]), np.mean([v["dd"] for v in vs]), np.mean([v["h1"] for v in vs]), np.mean([v["h2"] for v in vs])))
    for t in sorted(summ, reverse=True): tee(f"R5|RULE {t[1]}: mean ROI {t[0]:+.1f} (H1 {t[6]:+.1f} / H2 {t[7]:+.1f}) both-halves share {t[2]:.2f} spd {t[3]:.2f} lose {t[4]:.0f}% DD {t[5]:.1f}u")
    # nested rule choice (config = (rule,family) ENS series), choose on prior months
    keys = [k for k in allk if k in out]; PP = np.array([E[k][0] for k in keys]); SS = np.array([E[k][1] for k in keys])
    for fam in FAM:
        idx = [i for i, k in enumerate(keys) if k.split("|")[1] == fam]
        for crit in ("roi", "tstat"):
            for kk in (1, 5):
                pr, sl, ev, picks, rho = R4.nested(PP, SS, days, idx, crit, kk)
                if ev.sum() < 20: continue
                e = np.where(ev)[0]; v = R4.met(pr[e], sl[e], [days[i] for i in e])
                ctx = [PP[i][e].sum() / max(SS[i][e].sum(), 1e-9) * 100 for i in idx if SS[i][e].sum() > 20]
                base = [PP[i][e].sum() / max(SS[i][e].sum(), 1e-9) * 100 for i in idx if keys[i].endswith("T0.54") or keys[i].endswith("T0.55") or keys[i].endswith("T0.56")]
                tee(f"R5|NESTRULE fam {fam} crit {crit} k{kk}: {fm(v)} | rank-corr {rho:+.2f} | window mean over all rules {np.mean(ctx):+.1f}; plain T.54/.55/.56 in window {', '.join('%+.1f' % x for x in base)}")
    # stake / boot for the best rules on the two lead families
    for fam in ("2Px3+4Fx3", "4Fx1+2Px2"):
        for r in [("T", .54), ("T", .55), ("T", .56), ("T", .57), ("T", .58), ("lcb", .52, 1.0), ("lcb", .53, 1.0), ("lcb", .50, 1.5), ("eb", .54, 150), ("eb", .55, 150)]:
            k = f"UD|{fam}|{rname(r)}"
            if k in E:
                p, s, _ = E[k]; lo, hi, dd = boot2(p, s); lo2, hi2, dd2 = boot2(p, s, hc=.08)
                tee(f"R5|BOOT {k}: boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95@1u {dd:.1f}u -> stake {DDU/dd:.2f}u | with 8pt ROI haircut: boot90 [{lo2:+.1f},{hi2:+.1f}] DD95 {dd2:.1f}u -> stake {DDU/dd2:.2f}u")


def fm(v): return R4.fm(v)


def stage_LT(conn):
    A = D5["UD"]; V = {"all": lambda l: True, "reg": lambda l: l["b"][2] == "regular", "reg_lo": lambda l: l["b"][2] in ("regular", "lower_payout"), "reg_hi": lambda l: l["b"][2] in ("regular", "higher_payout"),
                       "lo": lambda l: l["b"][2] == "lower_payout", "hi": lambda l: l["b"][2] == "higher_payout"}
    for n, f in V.items():
        if n != "all": D5["UD_" + n] = sub5("UD", f)
        tee(f"R5|LT variant {n}: legs {len(D5['UD' if n=='all' else 'UD_'+n]['legs'])}")
    # leg-level decomposition of the qualified pool at T.55 RK5
    pl = pool5("UD", ("T", .55), 5, 60); acc = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    for d, L in pl.items():
        for l in L:
            for key in (("lt", l["b"][2]), ("side", l["b"][0]), ("prop", l["b"][1]), ("lt+side", l["b"][2] + "/" + l["b"][0])):
                a = acc[key]; a[0] += 1; a[1] += l["won"] * l["mm"]; a[2] += l["won"]; a[3] += l["mm"]
    for k, (n, s, w, m) in sorted(acc.items()): tee(f"R5|LTLEG qualified pool T.55 RK5 {k}: legs {n} mean value {s/n:.4f} hit {w/n:.3f} mean MM {m/n:.3f}")
    cfgs = []
    for n in V:
        for T in (.55, .56): cfgs += ens_cfgs("UD" if n == "all" else "UD_" + n, ("T", T), list(FAM))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = par(cfgs); days, C, P, S = mat(res); E = ens_series(P, S, C, lambda c: c["ens"])
    for k in sorted(E):
        p, s, nn = E[k]; v = R4.met(p, s, days)
        if v: tee(f"R5|LTENS {k} (n={nn}): {fm(v)}")
    # summary by variant
    for T in (.55, .56):
        for n in V:
            ks = [f"{'UD' if n=='all' else 'UD_'+n}|{f}|T{T:.2f}" for f in FAM]; vs = [R4.met(E[k][0], E[k][1], days) for k in ks if k in E]; vs = [v for v in vs if v]
            if vs: tee(f"R5|LTSUM T{T:.2f} variant {n}: mean ENS ROI over families {np.mean([v['roi'] for v in vs]):+.1f} (H1 {np.nanmean([v['h1'] for v in vs]):+.1f} / H2 {np.nanmean([v['h2'] for v in vs]):+.1f}) spd {np.mean([v['spd'] for v in vs]):.2f} lose {np.mean([v['lose'] for v in vs]):.0f}% DD {np.mean([v['dd'] for v in vs]):.1f}u n_fam {len(vs)}")


def stage_S(conn):
    lad = {}
    for n in range(1, 7): lad[f"2Px{n}"] = [(2, "P", n)]; lad[f"4Fx{n}"] = [(4, "F", n)]
    for n in range(1, 5): lad[f"5Fx{n}"] = [(5, "F", n)]
    for a in range(1, 5):
        for b in range(1, 5): lad[f"2Px{a}+4Fx{b}"] = [(2, "P", a), (4, "F", b)]
    cfgs = []
    for nm, L in lad.items():
        for RK in (3, 5):
            for so in SORTS: cfgs.append(dict(base="UD", rule=("T", .55), ladder=[(s, k, n, RK) for (s, k, n) in L], sort=so, fam=nm, RK=RK, name=f"UD|{nm}|RK{RK}|{so}", ens=f"UD|{nm}"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = par(cfgs); days, C, P, S = mat(res); E = ens_series(P, S, C, lambda c: c["ens"]); rows = []
    for k, (p, s, nn) in E.items():
        v = R4.met(p, s, days)
        if not v: continue
        lo, hi, dd = boot2(p, s); lo2, hi2, dd2 = boot2(p, s, hc=.08); md = p[s > 0].mean(); ms = s[s > 0].mean()
        st = DDU / dd; st2 = DDU / dd2
        rows.append((k, v, dd, dd2, st, st2, md * st, md * st2 - .08 * ms * st2 * 0 , (v["roi"] - 8) / 100 * ms * st2, (lo, hi)))
    rows.sort(key=lambda t: -t[8])
    tee(f"R5|STAKE all ENS ladders at T.55, DD95<={DDU:.0f}u. cols: spd, ROI, H1/H2, lose, DD@1u (hist), boot DD95@1u, stake(raw), stake(8pt haircut), exp profit/day at raw stake, exp profit/day at haircut stake with ROI-8pts")
    for t in rows[:40]:
        k, v, dd, dd2, st, st2, ep, _, ep2, ci = t
        tee(f"R5|STAKE {k}: spd {v['spd']:.1f} ROI {v['roi']:+.1f} [{ci[0]:+.1f},{ci[1]:+.1f}] H1 {v['h1']:+.1f}/H2 {v['h2']:+.1f} lose {v['lose']:.0f}% dd {v['dd']:.1f} bootDD95 {dd:.1f} -> stake {st:.2f} / hc {st2:.2f} u/slip | exp {ep:+.2f}u/day raw, {ep2:+.2f}u/day hc | units/day {st2*v['spd']:.1f}")
    tee("R5|STAKE singles curve (slips per day vs profit at DD95<=20u, haircut stake):")
    for fam in ("2P", "4F", "5F"):
        for t in sorted([r for r in rows if r[0].startswith(f"UD|{fam}x")], key=lambda r: r[1]["spd"]):
            tee(f"R5|CURVE {t[0]}: spd {t[1]['spd']:.2f} ROI {t[1]['roi']:+.1f} stake_hc {t[5]:.2f} exp_hc {t[8]:+.3f}u/day")


def stage_PP(conn):
    legs = D5["PP"]["legs"]
    for n, f in (("un", lambda l: l["b"][0] == "Under"), ("ov", lambda l: l["b"][0] == "Over")): D5["PP_" + n] = finalize5([l for l in legs if f(l)], "PP")
    S_ = [(2, "P"), (3, "P"), (4, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]
    rules = [("T", t) for t in (.55, .56, .57, .58, .60)] + [("lcb", .52, 1.0), ("lcb", .54, 1.0), ("lcb", .50, 1.5)]
    cfgs = []
    for base in ("PP", "PP_un", "PP_ov"):
        for r in rules:
            for (sz, k) in S_:
                for RK in (3, 5):
                    for ns in (3, 6):
                        for so in ("hre", "sr"):
                            cfgs.append(dict(base=base, rule=r, ladder=[(sz, k, ns, RK)], sort=so, fam=f"{sz}{k}", RK=RK, name=f"{base}|{sz}{k}x{ns}|{rname(r)}|RK{RK}|{so}", ens=f"{base}|{sz}{k}x{ns}|{rname(r)}"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R5|PP grid cfgs={len(cfgs)}")
    res = par(cfgs); days, C, P, S = mat(res); fullm = [R4.met(P[j], S[j], days) for j in range(len(C))]
    ok = [(c, v) for c, v in zip(C, fullm) if v]; rois = np.array([v["roi"] for _, v in ok])
    tee(f"R5|PPOV {len(ok)} cfgs mean ROI {rois.mean():+.1f} median {np.median(rois):+.1f} share>0 {100*(rois>0).mean():.0f}%")
    def marg(key, nm):
        g = collections.defaultdict(list)
        for c, v in ok: g[key(c)].append(v)
        for k_, L in sorted(g.items(), key=lambda t: -np.mean([x["roi"] for x in t[1]])):
            if len(L) >= 6:
                both = np.mean([(x["h1"] > 0 and x["h2"] > 0) for x in L if x["h1"] == x["h1"] and x["h2"] == x["h2"]])
                tee(f"R5|PPMARG {nm} {k_}: n={len(L)} mean ROI {np.mean([x['roi'] for x in L]):+.1f} share>0 {100*np.mean([x['roi']>0 for x in L]):.0f}% both-halves>0 {100*both:.0f}% spd {np.mean([x['spd'] for x in L]):.1f}")
    marg(lambda c: c["base"], "pool"); marg(lambda c: c["fam"], "struct"); marg(lambda c: rname(c["rule"]), "rule"); marg(lambda c: c["sort"], "sort"); marg(lambda c: (c["base"], c["fam"]), "pool x struct")
    marg(lambda c: (c["base"], rname(c["rule"])), "pool x rule"); marg(lambda c: c["ladder"][0][2], "ns"); marg(lambda c: c["RK"], "RK")
    both = [(c, v) for c, v in ok if v["h1"] == v["h1"] and v["h2"] == v["h2"] and v["h1"] > 0 and v["h2"] > 0 and v["spd"] >= 2]
    tee(f"R5|PPBOTH configs with both halves >0 and spd>=2: {len(both)} of {len(ok)}")
    for c, v in sorted(both, key=lambda t: -t[1]["roi"])[:15]: tee(f"R5|PPTOP (IN-SAMPLE pick) {c['name']}: {fm(v)}")
    # neighbourhood (ens) means: pool x struct x ns x rule averaged over RK and key
    E = ens_series(P, S, C, lambda c: c["ens"]); en = []
    for k, (p, s, nn) in E.items():
        v = R4.met(p, s, days)
        if v: en.append((k, v))
    tee("R5|PPENS neighbourhood (mean of RK x key) top 15 by ROI with both halves >0:")
    for k, v in sorted([t for t in en if t[1]["h1"] == t[1]["h1"] and t[1]["h2"] == t[1]["h2"] and t[1]["h1"] > 0 and t[1]["h2"] > 0], key=lambda t: -t[1]["roi"])[:15]: tee(f"R5|PPENS {k}: {fm(v)}")
    # nested
    for lab, f in (("ALL", lambda c: True), ("hre only", lambda c: c["sort"] == "hre"), ("Under pool", lambda c: c["base"] == "PP_un"), ("Over pool", lambda c: c["base"] == "PP_ov"),
                   ("all-pool", lambda c: c["base"] == "PP"), ("Power only", lambda c: c["fam"].endswith("P")), ("Flex only", lambda c: c["fam"].endswith("F")),
                   ("2-4 pick", lambda c: c["fam"][0] in "234"), ("T>=.57", lambda c: c["rule"][0] == "T" and c["rule"][1] >= .57)):
        idx = [j for j, c in enumerate(C) if f(c)]
        R4.analyze_group("PP " + lab, P, S, days, idx, C, crits=("roi", "tstat", "minhalf"), ks=(1, 10))
    # best both-half set boot
    for c, v in sorted(both, key=lambda t: -t[1]["roi"])[:3]:
        j = C.index(c); lo, hi, dd = boot2(P[j], S[j]); tee(f"R5|PPBOOT {c['name']}: boot90 [{lo:+.1f},{hi:+.1f}] DD95 {dd:.1f}u")


def stage_SL(conn, tmm):
    for app in ("sleeper", "fliff"):
        for nm, mr in (("std", (1.7, 2.1)), ("all", None)):
            legs = load5(conn, app, ["regular"], "PP", tmm, mr); D5[f"{app}_{nm}"] = finalize5(legs, "PP", "w", dt.date(2026, 11, 16))
            ds = sorted(set(l["d"] for l in legs)); tee(f"R5|SL {app}_{nm}: legs {len(legs)} days {len(ds)} {ds[0]}..{ds[-1]}")
    S_ = [(2, "P"), (3, "P"), (3, "F"), (4, "F"), (5, "F")]; cfgs = []
    for base in D5:
        if not (base.startswith("sleeper") or base.startswith("fliff")): continue
        for T in (.53, .55, .57):
            for (sz, k) in S_:
                for RK in (3, 5):
                    cfgs.append(dict(base=base, rule=("T", T), ladder=[(sz, k, 3, RK)], sort="hre", nmin=30, name=f"{base}|{sz}{k}x3|T{T:.2f}|RK{RK}", fam=f"{sz}{k}"))
    res = par(cfgs); days, C, P, S = mat(res); fullm = [R4.met(P[j], S[j], days) for j in range(len(C))]
    ok = [(c, v) for c, v in zip(C, fullm) if v]
    tee(f"R5|SLOV {len(ok)} cfgs, eval window {days[0]}..{days[-1]} ({len(days)} cal days)")
    g = collections.defaultdict(list)
    for c, v in ok: g[c["base"]].append(v["roi"])
    for k, L in g.items(): tee(f"R5|SLMARG {k}: n={len(L)} mean ROI {np.mean(L):+.1f} share>0 {100*np.mean(np.array(L)>0):.0f}%")
    for c, v in sorted(ok, key=lambda t: -t[1]["roi"])[:12]: tee(f"R5|SLTOP (IN-SAMPLE pick, tiny n) {c['name']}: {fm(v)}")
    for c, v in sorted(ok, key=lambda t: t[1]["roi"])[:4]: tee(f"R5|SLBOT {c['name']}: {fm(v)}")


def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); tmm = get_tmm(conn)
    if STAGE in ("Q", "LT", "S"): D5["UD"] = finalize5(load5(conn, "underdog", None, "UD", tmm), "UD")
    if STAGE == "PP": D5["PP"] = finalize5(load5(conn, "prizepicks", ["regular"], "PP", tmm), "PP")
    tee(f"R5|{STAGE} loaded {time.time()-t0:.0f}s " + ", ".join(f"{k}:{len(v['legs'])}" for k, v in D5.items()))
    if STAGE == "Q": stage_Q(conn)
    elif STAGE == "LT": stage_LT(conn)
    elif STAGE == "S": stage_S(conn)
    elif STAGE == "PP": stage_PP(conn)
    elif STAGE == "SL": stage_SL(conn, tmm)
    tee(f"R5|DONE {STAGE} {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
