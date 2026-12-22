#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 9 (front: internal data analysis / ROI finding), 2026-12-22.
Builds on research_roi_r8.py (-> r7 / r6 / structure_r6): exact v3.5 replay, hier(k150) calibrated key, as-of side drop SA_r0, strict monthly walk-forward qualification,
REAL void evaluator, placeable-only UD universe, postseason skipped. Output table nba_research.x_roi_r9_lines (+ nba_research.x_roi_r9_slips for slip dumps).
IN-SAMPLE (IS) = days <= 2026-12-12, HOLDOUT (HO) = 2026-12-13..12-21 (9 game days; calibration/qualification snapshots are as of Dec 1, nothing is re-fitted in the HO).
MODE:
  D1  task 1: weekly Under gap on the qualified pool, 9-day window percentile/bootstrap, regime detectors (rolling calibration gap, as-of, lag 1 day) used as stake throttles / day filters,
      placebo (same-count random throttle) and paired CI
  D2  task 2: 'oth' family leg tables (prop, month, prop age), standalone oth sets, placebo random subsets, per-prop sets
  D3  task 3: Flex vs Power Under-only grid, nested monthly walk-forward structure selection (+ random-selection placebo), slip dump of Under-only sets to x_roi_r9_slips
  D3C task 3: composition of dumped Under-only sets with the adopted UDBR/UDHR slips (dump by research_roi_r9_dump.py) under exposure caps, paired CI
  D4  task 4: refresh of nba_research.x_roi_calib_daily (+ view x_roi_calib_roll20) from legs_graded/legs_graded_live, drift flags for the latest day
Env: MODE RUN PROCS NPLC B DEND (use DEND=2026-12-21) D4FROM"""
import os, sys, math, collections, datetime as dt, time, json, zlib
import numpy as np, psycopg
os.environ.setdefault("DEND", "2026-12-21")
import research_roi_r8 as R8
import research_roi_r7 as R7
import research_roi_r6 as R6
import research_structure_r6 as S
import research_structure_r2 as R

E = os.environ.get; D = dt.date.fromisoformat
MODE = E("MODE", "D1"); RUN = E("RUN", "r9"); NPLC = int(E("NPLC", "30")); BOOT = int(E("B", "2000")); HOLD0 = D("2026-12-13"); ISEND = D("2026-12-12"); SPLIT = R.SPLIT
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r9_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r9_lines(run,mode,line) values (%s,%s,%s)", (RUN, MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (R8, R7, R6, S): _m.tee = tee
R8.MODE = MODE


# ================================================================== generic helpers
def gmasks():
    G = S.GDAYS; return (np.array([d <= ISEND for d in G]), np.array([d >= HOLD0 for d in G]), np.array([d < SPLIT for d in G]), np.array([d >= SPLIT for d in G]), np.array([d >= D("2026-03-01") for d in G]))


def curve(x, bet):
    """x per bet day (profit), returns max drawdown, longest drought (bet days under high-water mark), longest losing-day run, losing-day share"""
    if len(x) == 0: return 0.0, 0, 0, 0.0
    cs = np.cumsum(x); pk = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((pk - cs).max()); cur = 0; best = 0; peak = 0.0
    for v in cs:
        if v > peak: peak = v; cur = 0
        else: cur += 1
        best = max(best, cur)
    run = 0; br = 0
    for v in x:
        if v < 0: run += 1; br = max(br, run)
        else: run = 0
    return dd, best, br, float((x < 0).mean())


def summ(P, Sl, mask):
    b = (Sl > 0) & mask
    if b.sum() == 0: return None
    x = P[b]; s = Sl[b]; dd, dry, run, lose = curve(x, b)
    return dict(roi=100 * x.sum() / s.sum(), u=float(x.sum()), n=float(s.sum()), nd=int(b.sum()), spd=float(s.mean()), dd=dd, dry=dry, run=run, lose=100 * lose)


def fm(v):
    return "na" if v is None else f"spd {v['spd']:.1f} n {v['n']:.0f} nd {v['nd']} ROI {v['roi']:+.1f} u {v['u']:+.1f} lose {v['lose']:.0f}% run {v['run']} dd {v['dd']:.1f} dry {v['dry']}"


def season_line(P, Sl):
    is_, ho, h1, h2, m3 = gmasks(); a = summ(P, Sl, is_); b = summ(P, Sl, is_ & h1); c = summ(P, Sl, is_ & h2); h = summ(P, Sl, ho)
    f = lambda v: "na" if v is None else "%+.1f" % v["roi"]
    return f"IS {fm(a)} | 25/26 {f(b)} 26/27 {f(c)} | HO {f(h)} ({0 if h is None else int(h['n'])} slips {0 if h is None else h['nd']}d, {0 if h is None else h['u']:+.1f}u)"


def pair_days(Pa, Sa, Pb, Sb, mask, B=BOOT, blk=7, seed=5):
    """paired ROI difference (b - a) with day-block bootstrap on the mask days; also du/day at 1u per slip"""
    idx = np.where(mask)[0]; n = len(idx)
    if n < 10: return None
    xa, sa, xb, sb = Pa[idx], Sa[idx], Pb[idx], Sb[idx]; rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]
    ra = 100 * xa[ix].sum(1) / np.maximum(sa[ix].sum(1), 1e-9); rb = 100 * xb[ix].sum(1) / np.maximum(sb[ix].sum(1), 1e-9); d = rb - ra; dd = (xb - xa)[ix].mean(1)
    return dict(d=float(100 * xb.sum() / max(sb.sum(), 1e-9) - 100 * xa.sum() / max(sa.sum(), 1e-9)), lo=float(np.percentile(d, 5)), hi=float(np.percentile(d, 95)), p=float((d <= 0).mean()), du=float((xb - xa).mean()), dulo=float(np.percentile(dd, 5)), duhi=float(np.percentile(dd, 95)))


def pf(q): return "na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] P(<=0) {q['p']:.2f} | du/day {q['du']:+.3f} [{q['dulo']:+.3f},{q['duhi']:+.3f}]"


def monday(d): return d - dt.timedelta(days=d.weekday())


# ================================================================== MODE D1
def day_arrays(T=.545, RK=3):
    """per game day aggregates of the qualified UD pool (hier key available), Under legs and all legs"""
    pl = S.pool(R7.SRCDK["UD"], T, RK, "none", "hi"); G = S.GDAYS; nd = len(G); ks = ("nU", "gH", "gR", "gHm", "v", "hit", "hre", "pH", "mm", "nO", "depth", "nvoid", "oU", "gHo", "nUo")
    A = {k: np.zeros(nd) for k in ks}
    for i, d in enumerate(G):
        C = pl.get(d) or []; A["depth"][i] = len(C)
        for c in C:
            if c["void"]: A["nvoid"][i] += 1; continue
            if c["sd"] == 1:
                A["nU"][i] += 1; A["gH"][i] += c["won"] - c["p_hier"]; A["gR"][i] += c["won"] - c["hre"]; A["gHm"][i] += c["mm"] * (c["won"] - c["p_hier"]); A["v"][i] += c["won"] * c["mm"] - 1; A["hit"][i] += c["won"]; A["hre"][i] += c["hre"]; A["pH"][i] += c["p_hier"]; A["mm"][i] += c["mm"]
                if c["fam"] == R7.FIX["oth"]: A["oU"][i] += 1
            else: A["nO"][i] += 1
    return A


def roll_asof(A, key, win, nmin=40):
    """rolling per-leg mean of A[key]/A['nU'] over the `win` calendar days strictly before each day; (stat, n)"""
    G = S.GDAYS; nd = len(G); ords = np.array([d.toordinal() for d in G]); cx = np.concatenate([[0], np.cumsum(A[key])]); cn = np.concatenate([[0], np.cumsum(A["nU"])]); st = np.full(nd, np.nan); nn = np.zeros(nd)
    for i in range(nd):
        lo = int(np.searchsorted(ords, ords[i] - win, side="left")); hi = i
        if hi <= lo: continue
        n = cn[hi] - cn[lo]; nn[i] = n
        if n >= nmin: st[i] = (cx[hi] - cx[lo]) / n
    return st, nn


def thr_metrics(P, Sl, m):
    is_, ho, h1, h2, m3 = gmasks(); x = P * m; s = Sl * m; b = (Sl > 0) & is_; xb = x[b]; sb = s[b]
    if sb.sum() <= 0: return None
    dd, dry, run, lose = curve(xb, b); expo = sb.sum() / b.sum(); hb = (Sl > 0) & ho
    return dict(roi=100 * xb.sum() / sb.sum(), u=float(xb.sum()), expo=float(expo), ddn=dd / max(expo, 1e-9), dd=dd, dryn=dry, run=run, thr=float(((m < 1) & b).sum() / max(b.sum(), 1)),
                ho_roi=(100 * x[hb].sum() / s[hb].sum()) if s[hb].sum() > 0 else float("nan"), ho_u=float(x[hb].sum()), ho_expo=float(s[hb].sum()))


def sr_(P, Sl, m, mask):
    b = (Sl > 0) & mask & gmasks()[0]; s_ = (Sl * m)[b].sum()
    return "na" if s_ <= 0 else "%+.1f" % (100 * (P * m)[b].sum() / s_)


def dn_(P, Sl, m, mask):
    b = (Sl > 0) & mask & gmasks()[0]; x = (P * m)[b]; s_ = (Sl * m)[b]
    if len(x) == 0 or s_.sum() <= 0: return float("nan")
    return curve(x, b)[0] / (s_.sum() / len(x))


def mode_d1(conn):
    G = S.GDAYS; is_, ho, h1, h2, m3 = gmasks(); A = day_arrays(); wk0 = D("2026-01-01")
    # ---- weekly table of the qualified pool (UD, T.545 RK3, Under)
    wk = collections.OrderedDict()
    for i, d in enumerate(G):
        if d < D("2026-10-19") or A["depth"][i] == 0: continue
        w = monday(d); z = wk.setdefault(w, collections.defaultdict(float)); z["days"] += 1
        for k in ("nU", "gH", "gR", "v", "hit", "hre", "pH", "mm", "depth", "nO", "oU"): z[k] += A[k][i]
    for w, z in wk.items():
        n = max(z["nU"], 1)
        tee(f"D1|WEEKLY UD qualified pool Under (T.545 RK3, hier) wk {w}: days {int(z['days'])} legs/day {z['depth']/z['days']:.1f} (Under {z['nU']:.0f}, Over {z['nO']:.0f}, oth-Under {z['oU']:.0f}) hit {z['hit']/n:.3f} hre {z['hre']/n:.3f} p_hier {z['pH']/n:.3f} gap vs hre {z['gR']/n:+.3f} gap vs p_hier {z['gH']/n:+.3f} value v=won*mm {1+z['v']/n:.3f} mean mm {z['mm']/n:.3f}")
    # ---- 9-day window test: is the HO gap unusual vs every 9-day window since Jan (IS days only)? and block-bootstrap z
    bi = np.where(A["nU"] > 0)[0]; nU = A["nU"]
    for key, nm in (("gH", "gap vs p_hier"), ("gR", "gap vs hre"), ("gHm", "mult x gap vs p_hier")):
        hoi = np.where(ho & (nU > 0))[0]
        if len(hoi) == 0: continue
        hov = A[key][hoi].sum() / nU[hoi].sum(); isi = np.where(is_ & (nU > 0))[0]; n9 = 9; vals = []
        for j in range(len(isi) - n9 + 1):
            ii = isi[j:j + n9]; vals.append(A[key][ii].sum() / max(nU[ii].sum(), 1))
        vals = np.array(vals); rng = np.random.default_rng(3); m_is = A[key][isi].sum() / nU[isi].sum(); bs = []
        for _ in range(3000):
            ii = rng.choice(isi, n9, replace=True); bs.append(A[key][ii].sum() / max(nU[ii].sum(), 1))
        bs = np.array(bs)
        tee(f"D1|WIN9 UD Under {nm}: IS mean {m_is:+.4f} (n {nU[isi].sum():.0f}); HO 9d {hov:+.4f} (n {nU[hoi].sum():.0f}); percentile of HO among {len(vals)} overlapping IS 9-day windows {100*np.mean(vals<=hov):.1f}%; day-bootstrap 9-day sd {bs.std():.4f}, z {(hov-m_is)/bs.std():+.2f}, P(random 9 IS days <= HO) {np.mean(bs<=hov):.3f}")
    # ---- series to throttle
    jobs = [("UD2", .545, 3, "p_hier", "c5", "", "S:A:r0"), ("UD2", .545, 3, "p_hier", "c5", "noover", ""), ("UD24", .545, 3, "p_hier", "c5", "", "S:A:r0"), ("UD2", .545, 3, "sr", "c5", "noover", "")]
    er = R8.erun(jobs); series = {}
    series["S1 UD2 n10 hier+asof"] = er[jobs[0]][10]; series["S2 UD2 n30 hier+asof"] = er[jobs[0]][30]; series["S3 UD2 n10 hier+fixed drop"] = er[jobs[1]][10]; series["S4 UD24 n10 hier+asof"] = er[jobs[2]][10]; series["S5 UD2 n10 sr+fixed drop (control)"] = er[jobs[3]][10]
    for nm, (P, Sl) in series.items(): tee(f"D1|BASE {nm}: {season_line(P, Sl)}")
    # ---- throttle grid (pre-registered): metric x window x threshold x action; as-of: statistic from days strictly before; min 40 Under legs in the window
    metrics = {"gH": ("gap vs p_hier", (-.02, -.04, -.06)), "gR": ("gap vs hre", (-.02, -.04, -.06)), "gHm": ("mult x gap vs p_hier", (-.02, -.04, -.06))}; wins = (10, 20, 30); acts = (0.0, 0.5)
    cfgs = [(k, w, t, a) for k in metrics for w in wins for t in metrics[k][1] for a in acts]; stat = {}
    for k in metrics:
        for w in wins: stat[(k, w)] = roll_asof(A, k, w)
    tee(f"D1|THRGRID {len(cfgs)} configs; metric stat = mean over Under qualified-pool legs of the prior w calendar days (as-of, lag 1 day); throttle m=a if stat<thr (a=0 skip day, a=.5 half stake); n>=40 legs else m=1")
    rng0 = np.random.default_rng(99); res_all = {}
    for nm, (P, Sl) in series.items():
        base = thr_metrics(P, Sl, np.ones(len(G))); rows = []
        for cf in cfgs:
            k, w, t, a = cf; st, nn = stat[(k, w)]; m = np.where((~np.isnan(st)) & (st < t), a, 1.0); r = thr_metrics(P, Sl, m)
            if r is None: continue
            rows.append((cf, r, m))
        res_all[nm] = (base, rows)
        pos = sum(1 for _, r, _ in rows if r["roi"] > base["roi"]); dd_better = sum(1 for _, r, _ in rows if r["ddn"] < base["ddn"] * 0.97); dry_better = sum(1 for _, r, _ in rows if r["dryn"] < base["dryn"])
        active = [(cf, r) for cf, r, m in rows if r["thr"] > 0]
        tee(f"D1|THRSUM {nm}: baseline IS ROI {base['roi']:+.1f} DD/exposure {base['ddn']:.1f} dry {base['dryn']} run {base['run']} HO ROI {base['ho_roi']:+.1f} ({base['ho_u']:+.1f}u) | configs that ever throttle {len(active)}/{len(rows)}; ROI up in {pos}, DD-per-exposure down >3% in {dd_better}, drought shorter in {dry_better} (of {len(rows)})")
        if nm.startswith("S1"):
            for cf, r, m in rows:
                tee(f"D1|THR {nm} {cf[0]} w{cf[1]} thr{cf[2]:+.2f} act{cf[3]}: throttled days {100*r['thr']:.0f}% | IS ROI {r['roi']:+.1f} (base {base['roi']:+.1f}) DD/expo {r['ddn']:.1f} (base {base['ddn']:.1f}) dry {r['dryn']} (base {base['dryn']}) run {r['run']} | HO ROI {r['ho_roi']:+.1f} ({r['ho_u']:+.1f}u vs base {base['ho_u']:+.1f}u)")
    # ---- placebo + paired CI for the best three configs by IS ddn reduction subject to ROI not lower (series S1, S2)
    for nm in ("S1 UD2 n10 hier+asof", "S2 UD2 n30 hier+asof", "S4 UD24 n10 hier+asof"):
        P, Sl = series[nm]; base, rows = res_all[nm]; ok = [(cf, r, m) for cf, r, m in rows if r["thr"] > 0 and r["roi"] >= base["roi"] - 0.5]
        ok.sort(key=lambda z: z[1]["ddn"] / base["ddn"])
        if not ok: tee(f"D1|THRBEST {nm}: no active config keeps ROI within 0.5 pt"); continue
        for cf, r, m in ok[:3]:
            b = (Sl > 0) & is_; idx = np.where(b)[0]; nthr = int(((m < 1) & b).sum()); act = cf[3]; pr = []; pd_ = []
            for s_ in range(NPLC):
                rr = np.random.default_rng(1000 + s_); mm_ = np.ones(len(G)); mm_[rr.choice(idx, nthr, replace=False)] = act; q = thr_metrics(P, Sl, mm_); pr.append(q["roi"] - base["roi"]); pd_.append(q["ddn"] / base["ddn"])
            ex = 100 * (P * m)[is_ & (Sl > 0)].sum() / max((Sl * m)[is_ & (Sl > 0)].sum(), 1e-9)
            pq = pair_days(P, Sl, P * m, Sl * m, is_ & (Sl > 0))
            tee(f"D1|THRBEST {nm} {cf}: throttled {nthr}/{len(idx)} days | dROI {r['roi']-base['roi']:+.2f} vs placebo mean {np.mean(pr):+.2f} sd {np.std(pr):.2f} (actual beats {int(np.sum(np.array(pr)<r['roi']-base['roi']))}/{NPLC}) | DD/expo ratio {r['ddn']/base['ddn']:.2f} vs placebo mean {np.mean(pd_):.2f} (actual lower than {int(np.sum(np.array(pd_)>r['ddn']/base['ddn']))}/{NPLC}) | paired {pf(pq)} | seasons thr/base 25/26 {sr_(P, Sl, m, h1)}/{sr_(P, Sl, np.ones(len(G)), h1)} 26/27 {sr_(P, Sl, m, h2)}/{sr_(P, Sl, np.ones(len(G)), h2)} DD/expo by season thr/base 25/26 {dn_(P, Sl, m, h1):.1f}/{dn_(P, Sl, np.ones(len(G)), h1):.1f} 26/27 {dn_(P, Sl, m, h2):.1f}/{dn_(P, Sl, np.ones(len(G)), h2):.1f} | HO {r['ho_roi']:+.1f}% ({r['ho_u']:+.1f}u) vs base {base['ho_roi']:+.1f}% ({base['ho_u']:+.1f}u)")
    # ---- exposure-normalised bootstrap DD p95 for best config on S1 (is the drawdown tail shortened?)
    P, Sl = series["S1 UD2 n10 hier+asof"]; base, rows = res_all["S1 UD2 n10 hier+asof"]
    act = [z for z in rows if z[1]["thr"] > 0]
    if act:
        cf, r, m = min(act, key=lambda z: z[1]["ddn"]); b = (Sl > 0) & is_; x0 = P[b]; s0 = Sl[b]; x1 = (P * m)[b]; s1 = (Sl * m)[b]
        b0 = R8.boot_risk(x0, s0); b1 = R8.boot_risk(x1, s1); e = s1.sum() / s0.sum()
        tee(f"D1|BOOTDD S1 base: DD p95 {b0['dd95']:.1f}u dry95 {b0['dry95']:.0f} run95 {b0['run95']:.0f} | best-DD config {cf}: DD p95 {b1['dd95']:.1f}u (base scaled by exposure {e:.2f}: {b0['dd95']*e:.1f}u) dry95 {b1['dry95']:.0f} run95 {b1['run95']:.0f}")
    # ---- detector skill: does the rolling gap predict the next 5-day leg value? (as-of correlation)
    for k in ("gH", "gR", "gHm"):
        for w in (10, 20, 30):
            st, nn = stat[(k, w)]; fut = np.full(len(G), np.nan)
            for i in range(len(G)):
                j = [q for q in range(i, min(i + 5, len(G)))]; nj = sum(A["nU"][q] for q in j)
                if nj >= 20: fut[i] = sum(A[k][q] for q in j) / nj
            ok = (~np.isnan(st)) & (~np.isnan(fut)) & is_
            if ok.sum() > 20: tee(f"D1|DETSKILL {k} w{w}: corr(trailing stat, next-5-day per-leg {k}) = {np.corrcoef(st[ok], fut[ok])[0,1]:+.3f} over {int(ok.sum())} days (positive = persistence)")


# ================================================================== MODE D2 : the 'oth' family
FIRST = {}
_orig_keep = R8.keep_leg8


def keep_leg9(c, toks):
    base = [t for t in toks if not t.startswith(("onlynew", "onlyold", "rand:", "onlyprop:", "dropprop:"))]
    if base and not _orig_keep(c, base): return False
    prop = c["b"][1]
    for t in toks:
        if t == "onlynew" and not (FIRST.get(prop, D("2000-01-01")) >= D("2026-07-01")): return False
        if t == "onlyold" and (FIRST.get(prop, D("2000-01-01")) >= D("2026-07-01")): return False
        if t.startswith("onlyprop:") and prop != t[9:]: return False
        if t.startswith("dropprop:") and prop == t[9:]: return False
        if t.startswith("rand:"):
            _, sd, fr = t.split(":"); h = zlib.crc32(f"{sd}|{c['pid']}|{c['d']}|{prop}".encode()) % 1000
            if h >= float(fr) * 1000: return False
    return True


R8.keep_leg8 = keep_leg9


def month_table(P, Sl, tag):
    G = S.GDAYS; out = collections.OrderedDict()
    for i, d in enumerate(G):
        if Sl[i] > 0 and d <= ISEND:
            z = out.setdefault((d.year, d.month), [0.0, 0.0, 0]); z[0] += P[i]; z[1] += Sl[i]; z[2] += 1
    tee(f"D2|MONTHS {tag}: " + " | ".join(f"{y}-{m:02d} n {int(z[1])} ROI {100*z[0]/z[1]:+.0f}" for (y, m), z in out.items()))


def mode_d2(conn):
    G = S.GDAYS
    for r in S.RAW:
        if r[0] is not None:
            p = r[2]
            if p not in FIRST or r[0] < FIRST[p]: FIRST[p] = r[0]
    tee("D2|PROPFIRST oth props first listed (UD raw rows): " + "; ".join(f"{p} {FIRST[p]}" for p in sorted(FIRST) if R6.FAM.get(p, "oth") == "oth"))
    # ---- leg tables on a wide qualified pool (T.52 RK5), dedup by (day, pid, bucket)
    pl = S.pool(R7.SRCDK["UD"], .52, 5, "none", "hi"); seen = set(); L = []
    for d in G:
        for c in pl.get(d) or []:
            k = (d, c["pid"], c["b"])
            if k in seen or c["void"]: continue
            seen.add(k); L.append(c)
    tee(f"D2|LEGS wide qualified pool T.52 RK5 deduped legs {len(L)} (void excluded), oth share {100*np.mean([c['fam']==R7.FIX['oth'] for c in L]):.1f}%")
    agg = collections.defaultdict(lambda: np.zeros(6))   # n, hit, hre, p_hier, v, mm
    ag_m = collections.defaultdict(lambda: np.zeros(3)); ag_a = collections.defaultdict(lambda: np.zeros(3))
    for c in L:
        f = "oth" if c["fam"] == R7.FIX["oth"] else "non-oth"; sd = "Under" if c["sd"] else "Over"; prop = c["b"][1]; d = c["d"]
        z = agg[(f, prop if f == "oth" else "*", sd)]; z += [1, c["won"], c["hre"], c["p_hier"], c["won"] * c["mm"], c["mm"]]
        mo = (d.year, d.month); w = ag_m[(f, sd, mo)]; w += [1, c["won"], c["won"] * c["mm"]]
        if f == "oth":
            age = (d - FIRST.get(prop, d)).days; ab = "age0-14" if age <= 14 else ("age15-30" if age <= 30 else "age31+"); old = "old-prop(25/26 listed)" if FIRST.get(prop, d) < D("2026-07-01") else "new-prop"
            w2 = ag_a[(old, ab, sd)]; w2 += [1, c["won"], c["won"] * c["mm"]]
    for (f, p, sd), z in sorted(agg.items(), key=lambda kv: -kv[1][0]):
        if z[0] >= 25: tee(f"D2|LEGTAB {f}/{p}/{sd}: n {int(z[0])} hit {z[1]/z[0]:.3f} hre {z[2]/z[0]:.3f} p_hier {z[3]/z[0]:.3f} v {z[4]/z[0]:.3f} mean mult {z[5]/z[0]:.3f} first listed {FIRST.get(p, '-')}")
    for (f, sd, mo), z in sorted(ag_m.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2])):
        if z[0] >= 10: tee(f"D2|MONTHLEG {f}/{sd} {mo[0]}-{mo[1]:02d}: n {int(z[0])} hit {z[1]/z[0]:.3f} v {z[2]/z[0]:.3f}")
    for (o, ab, sd), z in sorted(ag_a.items()):
        tee(f"D2|AGE oth {o} {ab} {sd}: n {int(z[0])} hit {z[1]/z[0]:.3f} v {z[2]/z[0]:.3f}")
    # ---- standalone sets
    jobs = []
    for sn in ("UD2", "UD4"):
        for T in (.52, .535, .545, .55):
            for RK in (3, 5):
                for filt in ("noover,onlyfam:oth", "noover,onlyfam:oth,onlynew", "noover,dropfam:oth", "noover", "onlyfam:oth"): jobs.append((sn, T, RK, "p_hier", "c5", filt, ""))
    for T in (.535, .545):
        for RK in (3, 5):
            for ao in ("S:A:r0", "F:A:r0"): jobs.append(("UD2", T, RK, "p_hier", "c5", "onlyfam:oth", ao))
    for s in range(NPLC): jobs.append(("UD2", .545, 3, "p_hier", "c5", f"noover,rand:{s}:0.2", ""))
    props = [p for (f, p, sd), z in sorted(agg.items(), key=lambda kv: -kv[1][0]) if f == "oth" and sd == "Under" and z[0] >= 60][:8]
    for p in props: jobs.append(("UD2", .545, 5, "p_hier", "c5", f"noover,onlyprop:{p}", ""))
    er = R8.erun(jobs); out = {}
    for t in jobs:
        if t not in er or "rand:" in t[5]: continue
        for n in (3, 6, 10, 30):
            P, Sl = er[t][n]; tee(f"D2|SET {t[0]} T{t[1]:.3f} RK{t[2]} [{t[5]}|asof {t[6] or '-'}] n{n}: {season_line(P, Sl)}"); out[(t, n)] = (P, Sl)
    ref = er[("UD2", .545, 3, "p_hier", "c5", "noover", "")][10]; tee(f"D2|REF UD2 T.545 RK3 noover n10 (all fams): {season_line(*ref)}")
    for t, n in (("noover,onlyfam:oth", 10), ("noover,dropfam:oth", 10), ("noover,onlyfam:oth,onlynew", 10)):
        k = ("UD2", .545, 3, "p_hier", "c5", t, "")
        if k in er:
            P, Sl = er[k][n]; month_table(P, Sl, f"UD2 T.545 RK3 [{t}] n{n}"); tee(f"D2|PAIR [{t}] minus all-fams n{n}: {pf(pair_days(ref[0], ref[1], P, Sl, gmasks()[0] & ((Sl > 0) | (ref[1] > 0))))}")
    # placebo: same set built on a random 20% of legs (oth ~ share of legs) -> distribution of ROI at n10
    pr = []; prh = []
    for t in jobs:
        if "rand:" in t[5] and t in er:
            P, Sl = er[t][10]; v = summ(P, Sl, gmasks()[0]); h = summ(P, Sl, gmasks()[1])
            if v: pr.append(v["roi"]); prh.append(v["spd"])
    k = ("UD2", .545, 3, "p_hier", "c5", "noover,onlyfam:oth", "")
    if pr and k in er:
        a = summ(*er[k][10], gmasks()[0]); tee(f"D2|PLACEBO random 20% of legs UD2 n10 IS ROI: mean {np.mean(pr):+.1f} sd {np.std(pr):.1f} min {np.min(pr):+.1f} max {np.max(pr):+.1f} (spd mean {np.mean(prh):.1f}) vs oth-only actual {a['roi']:+.1f} -> actual beats {int(np.sum(np.array(pr)<a['roi']))}/{len(pr)}")


# ================================================================== MODE D3 : Flex vs Power Under-only, nested selection, slip dump
SNAMES = ["UD2", "UD3F", "UD4", "UD5F", "UD6F"]


def eval9_rec(sname, T, RK, key, cap, filt, asof, n):
    """like R8.eval8 for ONE n, additionally returning slip records for composition: (d, pr, legs, games)"""
    pcap, share, gcap, Bd = R8.CAPS8[cap]; nd = len(S.GDAYS); toks = [t for t in filt.split(",") if t]; (src, size, kind, frac), = R8.STRUCTS8[sname]
    pl = S.pool(R7.SRCDK[src], T, RK, "none", "hi" if src == "UD" else "none"); ao = R8.parse_rule(asof)[0] if asof else None; P = np.zeros(nd); Sl = np.zeros(nd); recs = []
    for di, d in enumerate(S.GDAYS):
        C = pl.get(d)
        if not C: continue
        Cuse = C
        if ao is not None:
            fam = np.array([c["fam"] for c in C]); sd = np.array([c["sd"] for c in C]); lb = np.array([c["lb"] for c in C]); m = ao.mask(d, fam, sd, lb); Cuse = [c for c, mm_ in zip(C, m) if not mm_]
            nv_ = [(c["fam"], c["sd"], c["lb"], c["won"] * c["mm"]) for c in C if not c["void"]]
            if nv_: ao.update(d, np.array([x[0] for x in nv_]), np.array([x[1] for x in nv_]), np.array([x[2] for x in nv_]), np.array([x[3] for x in nv_], float))
        if toks: Cuse = [c for c in Cuse if keep_leg9(c, toks)]
        if not Cuse: continue
        Cs = sorted(Cuse, key=lambda c: (-c[key], -c["hre"], c["pid"])); sl = R8.day_slips8(Cs, size, n, pcap, share, gcap, Bd)
        for cur in sl:
            pr = R7.slip_profit(src, size, kind, cur); P[di] += pr; Sl[di] += 1
            recs.append((d, pr, [[c["pid"], c["b"][1], c["b"][0], float(c.get("line") or 0.0), c["team"], bool(c["void"])] for c in cur], ["|".join(str(x) for x in c["game"]) for c in cur]))
    return P, Sl, recs


def save_slips(setname, recs):
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("create table if not exists nba_research.x_roi_r9_slips(run text, setname text, d date, pr double precision, legs text, games text)")
    c.execute("delete from nba_research.x_roi_r9_slips where run=%s and setname=%s", (RUN, setname))
    with c.cursor() as cur: cur.executemany("insert into nba_research.x_roi_r9_slips values (%s,%s,%s,%s,%s,%s)", [(RUN, setname, d, float(pr), json.dumps(lg), json.dumps(gm)) for d, pr, lg, gm in recs])
    c.close()


def mode_d3(conn):
    G = S.GDAYS; is_, ho, h1, h2, m3 = gmasks()
    Ts = (.545, .55); RKs = (3, 5); jobs = [(sn, T, RK, "p_hier", "c5", "", "S:A:r0") for sn in SNAMES for T in Ts for RK in RKs]; er = R8.erun(jobs)
    for n in (3, 6, 10):
        ref = {}
        for sn in SNAMES:
            for T in Ts:
                for RK in RKs:
                    t = (sn, T, RK, "p_hier", "c5", "", "S:A:r0")
                    if t not in er: continue
                    P, Sl = er[t][n]; tee(f"D3|GRID {sn} T{T:.3f} RK{RK} n{n} (hier + as-of side drop): {season_line(P, Sl)}")
                    if sn == "UD2": ref[(T, RK)] = (P, Sl)
                    elif (T, RK) in ref: tee(f"D3|PAIRVSUD2 {sn} T{T:.3f} RK{RK} n{n}: {pf(pair_days(ref[(T, RK)][0], ref[(T, RK)][1], P, Sl, is_ & ((Sl > 0) | (ref[(T, RK)][1] > 0))))}")
    # per-structure summary across the 4 (T,RK) cells: IS ROI mean, # of cells positive in both seasons, HO mean
    for n in (3, 6, 10):
        for sn in SNAMES:
            rr = []
            for T in Ts:
                for RK in RKs:
                    t = (sn, T, RK, "p_hier", "c5", "", "S:A:r0")
                    if t not in er: continue
                    P, Sl = er[t][n]; a = summ(P, Sl, is_); b = summ(P, Sl, is_ & h1); c = summ(P, Sl, is_ & h2); h = summ(P, Sl, ho)
                    rr.append((a["roi"] if a else np.nan, b["roi"] if b else np.nan, c["roi"] if c else np.nan, h["roi"] if h else np.nan, a["spd"] if a else 0))
            if rr:
                z = np.array(rr); both = int(np.sum((z[:, 1] > 0) & (z[:, 2] > 0)))
                tee(f"D3|STRUCTSUM n{n} {sn}: mean IS ROI {np.nanmean(z[:,0]):+.1f} (25/26 {np.nanmean(z[:,1]):+.1f}, 26/27 {np.nanmean(z[:,2]):+.1f}), HO mean {np.nanmean(z[:,3]):+.1f}, positive in both seasons {both}/{len(rr)} cells, spd {np.nanmean(z[:,4]):.1f}")
    # ---- nested monthly walk-forward selection of (structure,T,RK) at n6 (select on days strictly before the month, from 2026-01-01)
    for nsel in (6, 10):
        cf = [(t, er[t][nsel]) for t in jobs if t in er]; nd = len(G); months = sorted(set((d.year, d.month) for d in G if d >= D("2026-03-01")))
        for label, subset in (("structure x T x RK (20 configs)", cf), ("structure only at T.545 RK3 (5 configs)", [x for x in cf if x[0][1] == .545 and x[0][2] == 3]), ("Power vs Flex only: UD2 vs UD4/UD5F at T.545 RK3", [x for x in cf if x[0][1] == .545 and x[0][2] == 3 and x[0][0] in ("UD2", "UD4", "UD5F")])):
            def nested(choose):
                Pn = np.zeros(nd); Sn = np.zeros(nd); picks = []
                for (y, m) in months:
                    st = D(f"{y}-{m:02d}-01"); tr = np.array([D("2026-01-01") <= d < st for d in G]); mo = np.array([(d.year, d.month) == (y, m) for d in G]); best = None; bi = None
                    sc = []
                    for i, (t, (P, Sl)) in enumerate(subset):
                        n_ = Sl[tr].sum(); sc.append((P[tr].sum() / n_) if n_ >= 80 else None)
                    j = choose(sc)
                    t, (P, Sl) = subset[j]; Pn[mo] = P[mo]; Sn[mo] = Sl[mo]; picks.append((y, m, t[0], t[1], t[2]))
                return Pn, Sn, picks
            def pick_best(sc):
                v = [(s if s is not None else -9, i) for i, s in enumerate(sc)]
                if all(s is None for s in sc): return 0
                return max(v)[1]
            Pn, Sn, picks = nested(pick_best)
            ref = [x for x in subset if x[0][0] == "UD2" and x[0][1] == .545 and x[0][2] == 3]; mk = m3 & (is_ | ho)
            tee(f"D3|NESTED n{nsel} [{label}]: nested {season_line(Pn, Sn)} | picks " + " ".join(f"{y%100}-{m:02d}:{s}/{T:.3f}/{rk}" for y, m, s, T, rk in picks))
            if ref:
                Pr, Sr = ref[0][1]; Pr = np.where(m3, Pr, 0); Sr = np.where(m3, Sr, 0); tee(f"D3|NESTED ref fixed UD2 T.545 RK3 from 2026-03 n{nsel}: {season_line(Pr, Sr)}"); tee(f"D3|NESTED paired nested - fixed UD2 (days >= 03-01, IS): {pf(pair_days(Pr, Sr, Pn, Sn, is_ & m3 & ((Sn > 0) | (Sr > 0))))}")
            rs = []
            for s_ in range(300):
                rr = np.random.default_rng(s_); Pq, Sq, _ = nested(lambda sc: int(rr.integers(0, len(sc)))); a = summ(Pq, Sq, is_ & m3); rs.append(a["roi"] if a else np.nan)
            a = summ(Pn, Sn, is_ & m3); tee(f"D3|NESTPLACEBO n{nsel} [{label}]: random monthly selection IS ROI mean {np.nanmean(rs):+.1f} sd {np.nanstd(rs):.1f} max {np.nanmax(rs):+.1f}; nested best-trailing {a['roi']:+.1f} beats {int(np.sum(np.array(rs)<a['roi']))}/300")
    # ---- slip dump for composition (hier + as-of side drop, no hindsight) - candidate Under-only sets
    cand = {"OU2": ("UD2", .545, 3, 10), "OU2n6": ("UD2", .545, 3, 6), "OU4F": ("UD4", .55, 5, 6), "OU5F": ("UD5F", .545, 5, 6), "OU2RK5": ("UD2", .55, 5, 10)}
    for nm, (sn, T, RK, n) in cand.items():
        P, Sl, recs = eval9_rec(sn, T, RK, "p_hier", "c5", "", "S:A:r0", n); save_slips(nm, recs); tee(f"D3|DUMP {nm} ({sn} T{T} RK{RK} n{n} hier+asof): {len(recs)} slips saved; {season_line(P, Sl)}")


# ================================================================== MODE D3C : composition with UDBR / UDHR under exposure caps
def caps_series9(slips, sub, cap, order, days):
    ix = {d: i for i, d in enumerate(days)}; byday = collections.defaultdict(list)
    for k_ in slips:
        if k_["set"] in sub: byday[k_["d"]].append(k_)
    pcap, lcap, gcap = cap; P = np.zeros(len(days)); Sl = np.zeros(len(days)); pr_ = {n: i for i, n in enumerate(order)}
    for d, L in byday.items():
        pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
        for k_ in sorted(L, key=lambda k_: pr_[k_["set"]]):
            pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"])
            if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lk) or any(gc[x] + 1 > gcap for x in gm): continue
            for x in pids: pc[x] += 1
            for x in lk: lc[x] += 1
            for x in gm: gc[x] += 1
            P[ix[d]] += k_["pr"]; Sl[ix[d]] += 1
    return P, Sl


def mode_d3c(conn):
    rows = conn.execute("select setname, d, pr, legs, games from nba_research.x_roi_r9_slips where run in (%s, 'r9dump') and d<=%s", (RUN, D(E("DEND", "2026-12-21")))).fetchall()
    gm = {}
    for pid, d, mt in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, matchup from nba_stats.player_game_log where game_date>=date '2026-01-01' and matchup is not null order by 1,2"):
        tk = mt.replace(" vs. ", " @ ").split(" @ "); gm[(pid, d)] = "|".join(sorted((tk[0].strip(), tk[-1].strip())))
    slips = []; sets = collections.Counter()
    for sn, d, pr, lg, gms in rows:
        if D("2026-04-14") <= d <= D("2026-06-30"): continue
        legs = json.loads(lg); sets[sn] += 1; slips.append(dict(d=d, set=sn, pr=pr, legs=legs, game=[gm.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    tee(f"D3C|LOADED slips per set: {dict(sets)}")
    days = sorted(set(s_["d"] for s_ in slips)); G = [d for d in days]; ix = {d: i for i, d in enumerate(G)}
    msk = lambda f: np.array([f(d) for d in G]); is_ = msk(lambda d: d <= ISEND); ho = msk(lambda d: d >= HOLD0); h1 = msk(lambda d: d < SPLIT); h2 = msk(lambda d: d >= SPLIT)

    def line(P, Sl):
        a = summ(P, Sl, is_); b = summ(P, Sl, is_ & h1); c = summ(P, Sl, is_ & h2); h = summ(P, Sl, ho); f = lambda v: "na" if v is None else "%+.1f" % v["roi"]
        return f"IS {fm(a)} | 25/26 {f(b)} 26/27 {f(c)} | HO {f(h)} ({0 if h is None else int(h['n'])} slips, {0 if h is None else h['u']:+.1f}u)"
    mine = [s for s in sets if s.startswith("OU")]; order = ["UDBR", "UDHR"] + mine
    for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
        base = caps_series9(slips, {"UDBR", "UDHR"}, cap, order, G); tee(f"D3C|BASE UDBR+UDHR {capn}: {line(*base)}")
        for s_ in mine:
            alone = caps_series9(slips, {s_}, cap, order, G); tee(f"D3C|ALONE {s_} {capn}: {line(*alone)}")
            comb = caps_series9(slips, {"UDBR", "UDHR", s_}, cap, order, G); tee(f"D3C|COMB UDBR+UDHR+{s_} {capn}: {line(*comb)}")
            added_P = comb[0] - base[0]; added_S = comb[1] - base[1]; tee(f"D3C|ADDED slips {s_} {capn}: {line(added_P, added_S)} | paired vs base {pf(pair_days(base[0], base[1], comb[0], comb[1], is_ & ((comb[1] > 0) | (base[1] > 0))))}")
        for combo in (["OU2", "OU4F"], ["OU2", "OU5F"], ["OU2", "OU4F", "OU5F"], ["OU2n6", "OU4F"]):
            if all(c in sets for c in combo):
                comb = caps_series9(slips, {"UDBR", "UDHR"} | set(combo), cap, order, G); tee(f"D3C|COMB UDBR+UDHR+{'+'.join(combo)} {capn}: {line(*comb)} | paired vs base {pf(pair_days(base[0], base[1], comb[0], comb[1], is_ & ((comb[1] > 0) | (base[1] > 0))))}")
                b = R8.boot_risk(comb[0][is_ & (comb[1] > 0)], comb[1][is_ & (comb[1] > 0)]); b0 = R8.boot_risk(base[0][is_ & (base[1] > 0)], base[1][is_ & (base[1] > 0)])
                if b and b0: tee(f"D3C|RISK {'+'.join(combo)} {capn}: boot DD p95 {b['dd95']:.1f}u run95 {b['run95']:.0f} dry95 {b['dry95']:.0f} | base DD p95 {b0['dd95']:.1f}u run95 {b0['run95']:.0f} dry95 {b0['dry95']:.0f}")
    # independence: day-level profit correlation of added slips vs base
    base = caps_series9(slips, {"UDBR", "UDHR"}, (3, 2, 6), order, G)
    for s_ in mine:
        a = caps_series9(slips, {s_}, (3, 2, 6), order, G); ok = is_ & (a[1] > 0) & (base[1] > 0)
        if ok.sum() > 20: tee(f"D3C|CORR day ROI {s_} vs UDBR+UDHR over {int(ok.sum())} common days: {np.corrcoef(a[0][ok] / a[1][ok], base[0][ok] / base[1][ok])[0,1]:+.2f}")


# ================================================================== MODE D4 : calibration table refresh
D4SQL = """
with firstseen as (select app, prop, min(game_date) f from nba_research.legs_graded group by 1,2),
u as (
 select game_date, app, player_id, prop, side, line, won::float w, mult::float m, hit_rate_est::float h, false voided from nba_research.legs_graded where line_type='regular' and game_date>=%(d0)s and hit_rate_est is not null and mult is not null
 union all
 select game_date, app, player_id, prop, side, line, won::float, mult::float, hit_rate_est::float, coalesce(voided,false) from nba_research.legs_graded_live where line_type='regular' and game_date>=%(d0)s and hit_rate_est is not null and mult is not null),
x as (select u.*, case when u.prop='points' then 'pts' when u.prop='rebounds' then 'reb' when u.prop='assists' then 'ast' when u.prop='threes_made' then 'tpm' when u.prop in ('pra','pts_reb','pts_ast','reb_ast') then 'combo' when u.prop in ('steals','blocks','stocks') then 'def' else 'oth' end fam,
  (fs.f is null or fs.f >= date '2026-07-01') newprop,
  row_number() over (partition by u.game_date, u.app, u.prop, u.side order by u.h desc) rk from u left join firstseen fs on fs.app=u.app and fs.prop=u.prop)
insert into nba_research.x_roi_calib_daily
select game_date, app, side, fam, newprop, 'top3'::text pool, count(*) filter (where not voided and w is not null) n, count(*) filter (where voided) nvoid,
  avg(w) filter (where not voided) hit, avg(h) filter (where not voided and w is not null) hre, avg(w*m) filter (where not voided and w is not null) v, avg(m) filter (where not voided and w is not null) mm
from x where rk<=3 group by 1,2,3,4,5
union all
select game_date, app, side, fam, newprop, 'all', count(*) filter (where not voided and w is not null), count(*) filter (where voided), avg(w) filter (where not voided), avg(h) filter (where not voided and w is not null), avg(w*m) filter (where not voided and w is not null), avg(m) filter (where not voided and w is not null)
from x group by 1,2,3,4,5"""


def mode_d4(conn):
    d0 = D(E("D4FROM", "2026-12-10")); c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("delete from nba_research.x_roi_calib_daily where game_date>=%s", (d0,)); c.execute(D4SQL, {"d0": d0})
    tee(f"D4|refreshed x_roi_calib_daily from {d0}")
    for r in c.execute("select app, side, n20, round(hit20::numeric,3), round(hre20::numeric,3), round(gap20::numeric,3), round(z20::numeric,2), flag from nba_research.x_roi_calib_roll20 where pool='top3' and fam='ALL' and game_date=(select max(game_date) from nba_research.x_roi_calib_daily) order by 1,2").fetchall():
        tee(f"D4|LATEST roll20 {r}")


def main():
    t0 = time.time()
    if MODE == "D4": mode_d4(None)
    elif MODE == "D3C": mode_d3c(psycopg.connect(os.environ["DATABASE_URL"], autocommit=True))
    else:
        conn = R8.setup()
        {"D1": mode_d1, "D2": mode_d2, "D3": mode_d3, "D3C": mode_d3c}[MODE](conn)
    tee(f"{MODE}|DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
