#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 3 (front: slip strategy and structure), 2026-12-22.
Builds on research_structure_r2.py (imports its pool/qualification/payout machinery).
Stages (env STAGE=A|B|C, RUN=label, PROCS=3, NP=30):
  A  honest PP and SLX(Sleeper/Fliff PROXY: UD regular legs, PP payout table) hunt: sizes 2-6 Power/Flex x T x RK x ns x nmin x sort keys, strict walk-forward (WFA), then finalists with WFB + voids.
  B  UD: sort keys incl. rank-average of sr and rf; fixed pre-registered skip-weak-days rule cross-validated across windows (Jan-Jun vs Jul-Dec both ways), random-skip null, day-block bootstrap CIs.
  C  UD overlap-aware mixed portfolios optimised for low losing-day share and short droughts (with / without causal skip).
All evaluation is walk-forward (monthly requalification on prior days only, n>=nmin) unless stated. Pre-day sort keys only.
Sort keys: hre, rf, sr, ev(hre*mm), blt=(.8 hre+.2 trWinW)*mm (ranking agent trailing blend), trw=trWinW*mm, hg=(hre+.05 tanh(gap20))*mm,
  rk:a+b+.. = rank-average (percentile within the day's candidate pool) of the listed keys.
Day strength for skipping = mean of top-6 hre among the day's pool (pre-day)."""
import os, sys, json, datetime as dt, collections, time, itertools
import numpy as np, psycopg
from scipy.stats import rankdata
from multiprocessing import Pool
import research_structure_r2 as R

D = dt.date.fromisoformat
STAGE = os.environ.get("STAGE", "A"); RUN = os.environ.get("RUN", "r3"); PROCS = int(os.environ.get("PROCS", "3")); NP = int(os.environ.get("NP", "30")); LIMIT = int(os.environ.get("LIMIT", "0"))
SPLIT, WF0 = R.SPLIT, R.WF0
SRC3 = {"UD": ("underdog", None, "UD"), "PP": ("prizepicks", ["regular"], "PP"), "SLX": ("underdog", ["regular"], "PP")}
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r3_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r3_lines(run,stage,line) values (%s,%s,%s)", (RUN, STAGE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


def season_idx(d): return d.year if d.month >= 7 else d.year - 1


def load_gamelog(conn):
    gl = conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, pts, reb, ast, fg3m, stl, blk, dd2, td3
        from nba_stats.player_game_log where coalesce(min,0)>0 and game_date>=date '2024-07-01' order by 1,2""").fetchall()
    P = {}; tmp = collections.defaultdict(list)
    for r in gl: tmp[r[0]].append(r)
    for pid, rs in tmp.items():
        a = np.array([[float(x or 0) for x in r[3:]] for r in rs]); ords = np.array([r[1].toordinal() for r in rs]); seas = np.array([season_idx(r[1]) for r in rs])
        pts, reb, ast, fg3, stl, blk, dd, td = a.T
        P[pid] = (ords, seas, {"points": pts, "rebounds": reb, "assists": ast, "threes_made": fg3, "steals": stl, "blocks": blk, "pra": pts + reb + ast, "pts_reb": pts + reb,
                               "pts_ast": pts + ast, "reb_ast": reb + ast, "stocks": stl + blk, "double_double": dd, "triple_double": td})
    return P


def trail(P, pid, prop, line, d, side):
    pr = P.get(pid)
    if pr is None: return None
    s = pr[2].get(prop)
    if s is None: return None
    ords, seas, _ = pr; k = int(np.searchsorted(ords, d.toordinal(), "left"))
    if k < 8: return None
    x = s[:k]; ln = line
    h = np.where(x > ln, 1.0, np.where(x == ln, 0.5, 0.0)); ww = np.full(k, .1); ww[-60:] = .25; ww[-30:] = .25; ww[-10:] = 1.0
    sd = max(x[-20:].std(), 0.5); trw = float((h * ww).sum() / ww.sum()); gap = float((x[-20:].mean() - ln) / sd)
    return (trw, gap) if side == "Over" else (1 - trw, -gap)


def load3(conn, app, tmm, GL):
    src, lts, price = SRC3[app]
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), roi_floor, score_roi, line from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (src,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, rf, sr, ln in rows:
        if lts and lt not in lts: continue
        mmv = float(mm) if (src == "underdog" and price == "UD") else 1.0
        by[(d, s, p, lt)].append((float(h), float(w), mmv, pid, float(rf) if rf is not None else float(h), float(sr) if sr is not None else float(h), float(ln) if ln is not None else None))
    legs = []; cache = {}
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid, rf, sr, ln) in enumerate(L[:R.RKMAX]):
            t = tmm.get((pid, d))
            if t is None: continue
            tr = None
            if ln is not None:
                key = (pid, p, ln, d, s)
                if key not in cache: cache[key] = trail(GL, pid, p, ln, d, s)
                tr = cache[key]
            trw, gap = tr if tr else (h, 0.0)
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=t, blk=2 if d >= SPLIT else 1, ev=h * mm, rf=rf, sr=sr,
                             blt=(.8 * h + .2 * trw) * mm, trw=trw * mm, hg=(h + .05 * float(np.tanh(gap))) * mm))
    cache.clear()
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], R.RKMAX + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    legs.sort(key=lambda l: l["d"]); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    months = sorted(set((l["d"].year, l["d"].month) for l in legs if l["d"] >= WF0))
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


def sortkeys(C, sort):
    if sort.startswith("rk:"):
        comps = sort[3:].split("+"); r = np.zeros(len(C))
        for c in comps: r += rankdata([x[c] for x in C]) / len(C)
        return list(r / len(comps))
    return [x[sort] for x in C]


def build_day3(pools, ladder, sort):
    slips = []; sets = []; pc = {}
    for (size, kind, n, T, RK), C in zip(ladder, pools):
        if not C: continue
        kv = sortkeys(C, sort); order = sorted(range(len(C)), key=lambda i: -kv[i]); C = [C[i] for i in order]
        for _ in range(int(n)):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                pid = c["pid"]
                if c["team"] in ts or pid in ps or pc.get(pid, 0) >= R.CAP: continue
                bad = False
                for u in sets:
                    if len(ps & u) + (1 if pid in u else 0) > R.SHARE: bad = True; break
                if bad: continue
                cur.append(c); ts.add(c["team"]); ps.add(pid)
            if len(cur) < size: break
            slips.append((cur, size, kind)); sets.append(ps)
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def run3(cfg, mode, np_):
    """flat 1u per slip. returns dict(ds, X(nd x 1+np), SK, s_all{date: strength}, spd)"""
    app = cfg["app"]; price = R.DATA[app]["price"]; ladder = cfg["ladder"]; nmin = cfg.get("nmin", 60)
    pools = [R.pool(app, T, RK, mode, nmin) for (_, _, _, T, RK) in ladder]
    days = sorted(d for d in set().union(*[set(p) for p in pools]) if d >= WF0)
    if len(days) < 5: return None
    rec = []; s_all = {}
    for d in days:
        P = [p.get(d, []) for p in pools]; seen = {}
        for C in P:
            for c in C: seen[(c["pid"], c["b"])] = c["hre"]
        s_all[d] = float(np.mean(sorted(seen.values(), reverse=True)[:6])) if seen else 0.0
        for cur, size, kind in build_day3(P, ladder, cfg["sort"]): rec.append((d, size, kind, cur))
    if len(rec) < 20: return None
    rng = np.random.default_rng(12345); m = len(rec); prof = np.zeros((m, 1 + np_))
    for i, (d, size, kind, cur) in enumerate(rec):
        prof[i, 0] = R.pay(price, size, kind, cur) - 1.0
        if np_:
            al = rng.random((np_, size)) >= R.VOID
            for j in range(np_): prof[i, 1 + j] = R.pay_void(price, size, kind, cur, al[j]) - 1.0
    ds = sorted(set(r[0] for r in rec)); idx = {d: k for k, d in enumerate(ds)}
    X = np.zeros((len(ds), 1 + np_)); SK = np.zeros(len(ds))
    for i, r in enumerate(rec): k = idx[r[0]]; X[k] += prof[i]; SK[k] += 1
    return dict(ds=ds, X=X, SK=SK, s_all=s_all)


def summ(res, mask=None):
    """summary vector [roi, h1, h2, lose, run, dd, dry, units, worst, spd, ndays] using v35 mean (or v0 if no MC)"""
    ds = res["ds"]; X = res["X"]; SK = res["SK"]
    if mask is None: mask = np.ones(len(ds), bool)
    if mask.sum() < 5: return None
    x = X[mask]; sk = SK[mask]; is27 = np.array([d >= SPLIT for d in np.array(ds, dtype=object)[mask]])
    M = R.metrics(x, sk, is27)
    v = M[0] if X.shape[1] == 1 else np.nanmean(M[1:], axis=0)
    return list(v) + [float(sk.mean()), int(mask.sum())]


def causal_mask(res, q):
    """skip day if strength < expanding quantile q of prior pool-days' strengths (>=20 days hist), as in round 2"""
    hist = []; skipped = set()
    for d in sorted(res["s_all"]):
        s = res["s_all"][d]
        if len(hist) >= 20 and s < np.quantile(hist, q): skipped.add(d)
        if s > 0: hist.append(s)
    return np.array([d not in skipped for d in res["ds"]])


def fixed_mask(res, thr): return np.array([res["s_all"][d] >= thr for d in res["ds"]])


def window_days(res, d0, d1): return [d for d in res["s_all"] if d0 <= d <= d1]


def block_boot(res, mask, B=2000, blk=7, seed=1):
    x = res["X"][mask]; p = x[:, 1:].mean(1) if x.shape[1] > 1 else x[:, 0]; sk = res["SK"][mask]; n = len(p)
    rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); out = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + s) % n for s in st])[:n]
        out[b] = 100 * p[ix].sum() / sk[ix].sum()
    return np.percentile(out, [2.5, 5, 50, 95, 97.5]), float((out > 0).mean())


def fmt(v):
    return "roi %+.1f | H1 %s H2 %s | lose %.0f%% run %d dd %.1fu dry %d | spd %.1f d %d" % (v[0], "%+.1f" % v[1] if v[1] == v[1] else "na", "%+.1f" % v[2] if v[2] == v[2] else "na", v[3], v[4], v[5], v[6], v[9], v[10])


def worker(arg):
    cfg, mode, np_ = arg
    try:
        r = run3(cfg, mode, np_)
        if r is None: return (cfg, mode, None, None)
        return (cfg, mode, r, summ(r))
    except Exception as e:
        print("ERR", cfg.get("name"), repr(e), flush=True); return (cfg, mode, None, None)


def par(tasks, keep=False):
    out = []
    with Pool(PROCS) as pl:
        for i, (cfg, mode, r, s) in enumerate(pl.imap_unordered(worker, tasks, chunksize=4)):
            out.append((cfg, mode, r if keep else None, s))
            if (i + 1) % 200 == 0: print("PROG", i + 1, len(tasks), flush=True)
    return out


def save(conn, rows):
    conn.execute("""create table if not exists nba_research.x_structure_r3(run text, stage text, app text, name text, sort text, mode text, void text, nmin int, skip text, spd double precision, days int,
        roi double precision, h1 double precision, h2 double precision, lose double precision, lrun double precision, dd double precision, dry double precision, units double precision, worst double precision)""")
    conn.cursor().executemany("insert into nba_research.x_structure_r3 values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows); conn.commit()


def row(stage, cfg, mode, void, skip, v):
    f = lambda x: None if x != x else float(x)
    return (RUN, stage, cfg["app"], cfg["name"], cfg["sort"], mode, void, cfg.get("nmin", 60), skip, float(v[9]), int(v[10]), f(v[0]), f(v[1]), f(v[2]), f(v[3]), f(v[4]), f(v[5]), f(v[6]), f(v[7]), f(v[8]))


SORT_A = ["hre", "rf", "sr", "blt", "trw", "hg", "rk:sr+rf", "rk:hre+sr+rf"]


def stage_a(conn):
    S = [(2, "P"), (3, "P"), (3, "F"), (4, "P"), (4, "F"), (5, "P"), (5, "F"), (6, "P"), (6, "F")]
    cfgs = []
    for app in ("PP", "SLX"):
        for (sz, k) in S:
            for T in (.53, .55, .57):
                for RK in (3, 5):
                    for ns in (3, 6):
                        for nm in (60, 120):
                            for so in SORT_A:
                                cfgs.append(dict(app=app, name=f"{app}{sz}{k}x{ns} T{T} RK{RK}", ladder=[[sz, k, ns, T, RK]], sort=so, nmin=nm))
    if LIMIT: cfgs = cfgs[:LIMIT]
    tee(f"A|screen cfgs={len(cfgs)} (WFA, v0)")
    res = par([(c, "WFA", 0) for c in cfgs]); rows = []; ok = []
    for cfg, mode, _, s in res:
        if s is None: continue
        rows.append(row("A-screen", cfg, mode, "v0", "none", s)); ok.append((cfg, s))
    save(conn, rows)
    for app in ("PP", "SLX"):
        L = [(c, s) for c, s in ok if c["app"] == app]
        if not L: continue
        both = [(c, s) for c, s in L if s[1] == s[1] and s[2] == s[2] and s[1] > 0 and s[2] > 0 and s[0] > 0]
        rois = np.array([s[0] for _, s in L])
        tee(f"A|{app}: n={len(L)} configs; median ROI {np.median(rois):+.1f}, p90 {np.percentile(rois,90):+.1f}, share ROI>0 {100*(rois>0).mean():.0f}%, both halves >0: {len(both)} ({100*len(both)/len(L):.1f}%; coin-flip null ~25%)")
        h1 = np.array([s[1] for _, s in L]); h2 = np.array([s[2] for _, s in L])
        i1 = int(np.nanargmax(h1)); i2 = int(np.nanargmax(h2))
        tee(f"A|{app} select-by-H1 best ({L[i1][0]['name']} {L[i1][0]['sort']} nmin{L[i1][0]['nmin']}) H1 {h1[i1]:+.1f} -> H2 {h2[i1]:+.1f}; select-by-H2 best ({L[i2][0]['name']} {L[i2][0]['sort']}) H2 {h2[i2]:+.1f} -> H1 {h1[i2]:+.1f}")
        # correlation between halves across configs (persistence of config skill)
        mk = np.isfinite(h1) & np.isfinite(h2)
        tee(f"A|{app} corr(H1,H2) across configs = {np.corrcoef(h1[mk], h2[mk])[0,1]:+.2f}")
        for so in SORT_A:
            r = np.array([s[0] for c, s in L if c["sort"] == so]); b = sum(1 for c, s in both if c["sort"] == so)
            tee(f"A|{app} sort {so}: mean ROI {r.mean():+.1f} median {np.median(r):+.1f} both-pos {b}")
        for sz in (2, 3, 4, 5, 6):
            for k in ("P", "F"):
                r = np.array([s[0] for c, s in L if c["ladder"][0][0] == sz and c["ladder"][0][1] == k])
                if len(r): tee(f"A|{app} struct {sz}{k}: mean ROI {r.mean():+.1f} median {np.median(r):+.1f} max {r.max():+.1f}")
        both.sort(key=lambda t: -min(t[1][1], t[1][2]))
        fin = both[:25]; tee(f"A|{app} finalists (top 25 by min half) rerun with WFA+WFB and 3.5% voids")
        res2 = par([(c, m, NP) for c, s in fin for m in ("WFA", "WFB")]); rr = []
        for cfg, mode, _, s in sorted(res2, key=lambda t: (t[0]["name"], t[0]["sort"], t[0]["nmin"], t[1])):
            if s is None: continue
            rr.append(row("A-final", cfg, mode, "v35", "none", s)); tee(f"A|{app} FINAL {mode} {cfg['name']} {cfg['sort']} nmin{cfg['nmin']}: {fmt(s)}")
        save(conn, rr)


def ud_cfgs():
    return {"UD2Px3": [[2, "P", 3, .54, 5]], "UD4Fx3": [[4, "F", 3, .54, 3]], "UD3Fx3": [[3, "F", 3, .54, 3]], "UD5Fx3": [[5, "F", 3, .54, 3]]}


def stage_b(conn):
    SORT_B = ["hre", "rf", "sr", "ev", "blt", "rk:sr+rf", "rk:ev+sr", "rk:ev+sr+rf", "rk:blt+sr+rf"]
    cfgs = [dict(app="UD", name=nm, ladder=ld, sort=so, nmin=60) for nm, ld in ud_cfgs().items() for so in SORT_B]
    tee(f"B|part1 sorts cfgs={len(cfgs)}")
    res = par([(c, "WFA", NP) for c in cfgs] + [(c, "WFB", NP) for c in cfgs], keep=True); rows = []; base = {}
    for cfg, mode, r, s in sorted(res, key=lambda t: (t[0]["name"], t[0]["sort"], t[1])):
        if s is None: continue
        rows.append(row("B-sorts", cfg, mode, "v35", "none", s)); tee(f"B|SORT {mode} {cfg['name']} {cfg['sort']}: {fmt(s)}")
        if mode == "WFA": base[(cfg["name"], cfg["sort"])] = r
    save(conn, rows)
    # part 2: pre-registered skip rule, cross-window validation. strength thr = quantile q of strength over the TRAIN window, applied to TEST window
    W = {"H1": (D("2026-01-01"), D("2026-06-30")), "H2": (D("2026-07-01"), D("2026-12-31"))}
    rng = np.random.default_rng(7); rows = []
    for (nm, so) in [("UD2Px3", "ev"), ("UD2Px3", "sr"), ("UD2Px3", "rk:sr+rf"), ("UD4Fx3", "ev"), ("UD4Fx3", "sr"), ("UD4Fx3", "rk:sr+rf"), ("UD4Fx3", "rk:ev+sr+rf"), ("UD3Fx3", "ev"), ("UD5Fx3", "ev")]:
        r = base.get((nm, so))
        if r is None: continue
        ds = np.array(r["ds"], dtype=object)
        for q in (.10, .20, .33, .50):
            parts = {}
            for tr_w, te_w in (("H1", "H2"), ("H2", "H1")):
                strn = [r["s_all"][d] for d in window_days(r, *W[tr_w]) if r["s_all"][d] > 0]
                thr = float(np.quantile(strn, q)); te = np.array([(W[te_w][0] <= d <= W[te_w][1]) for d in ds])
                keep = te & fixed_mask(r, thr)
                if te.sum() < 5 or keep.sum() < 5: continue
                full = summ(r, te); sk = summ(r, keep)
                # random-skip null on same window: drop same number of days at random
                p = r["X"][:, 1:].mean(1); st = r["SK"]; idx = np.where(te)[0]; nk = int(keep.sum()); roi_k = 100 * p[keep].sum() / st[keep].sum()
                nulls = np.array([100 * p[c].sum() / st[c].sum() for c in (rng.choice(idx, nk, replace=False) for _ in range(1000))])
                pv = float((nulls >= roi_k).mean())
                parts[te_w] = keep
                tee(f"B|SKIP {nm} {so} q={q:.2f} thr from {tr_w} ({thr:.4f}) -> test {te_w}: none {fmt(full)} || skip {fmt(sk)} || kept {nk}/{te.sum()} days, random-skip null p={pv:.3f} (null mean {nulls.mean():+.1f})")
                rows.append(row("B-skipcv", dict(app="UD", name=f"{nm} q{q:.2f} {tr_w}->{te_w}", sort=so), "WFA", "v35", f"fixed:{thr:.4f}", sk))
            if len(parts) == 2:
                keep = parts["H1"] | parts["H2"]; allm = np.ones(len(ds), bool)
                a = summ(r, allm); b = summ(r, keep); ci, pp = block_boot(r, keep); ci0, pp0 = block_boot(r, allm)
                tee(f"B|SKIPCV-2FOLD {nm} {so} q={q:.2f}: none {fmt(a)} || cv-skip {fmt(b)} || bootstrap(7d blocks) ROI 90%CI [{ci[1]:+.1f},{ci[3]:+.1f}] P(ROI>0)={pp:.2f}; none-CI [{ci0[1]:+.1f},{ci0[3]:+.1f}] P>0={pp0:.2f}")
                rows.append(row("B-skipcv2", dict(app="UD", name=f"{nm} q{q:.2f} 2fold", sort=so), "WFA", "v35", "fixed-cv", b))
    # part 3: bootstrap CIs, no skip, plus causal skip
    for (nm, so) in [("UD4Fx3", "ev"), ("UD4Fx3", "sr"), ("UD4Fx3", "rk:sr+rf"), ("UD2Px3", "ev"), ("UD2Px3", "sr"), ("UD2Px3", "rk:sr+rf")]:
        r = base.get((nm, so))
        if r is None: continue
        for lab, mk in (("none", None), ("causal-lo20", causal_mask(r, .2))):
            m = np.ones(len(r["ds"]), bool) if mk is None else mk
            ci, pp = block_boot(r, m); s = summ(r, m)
            tee(f"B|BOOT {nm} {so} {lab}: {fmt(s)} || ROI 95%CI [{ci[0]:+.1f},{ci[4]:+.1f}] median {ci[2]:+.1f} P(ROI>0)={pp:.2f}")
            rows.append(row("B-boot", dict(app="UD", name=nm, sort=so), "WFA", "v35", lab, s))
    save(conn, rows)


def stage_c(conn):
    comps = {"2P": (2, "P"), "3F": (3, "F"), "4F": (4, "F"), "5F": (5, "F")}; rk = {"2P": 5, "3F": 3, "4F": 3, "5F": 3}
    cfgs = []; names = list(comps)
    SO = ["ev", "sr", "rk:sr+rf", "rk:ev+sr+rf"]
    lads = []
    for a in names:
        for n in (1, 2, 3): lads.append(((a, n),))
    for a in names:
        for b in names:
            if a == b: continue
            for na in (1, 2, 3):
                for nb in (1, 2, 3): lads.append(((a, na), (b, nb)))
    for lad in lads:
        nm = "+".join(f"{a}x{n}" for a, n in lad)
        ld = [[comps[a][0], comps[a][1], n, .54, rk[a]] for a, n in lad]
        for so in SO: cfgs.append(dict(app="UD", name=nm, ladder=ld, sort=so, nmin=60))
    if LIMIT: cfgs = cfgs[:LIMIT]
    tee(f"C|screen cfgs={len(cfgs)} (WFA v0)")
    res = par([(c, "WFA", 0) for c in cfgs], keep=True); rows = []; L = []
    for cfg, mode, r, s in res:
        if r is None: continue
        for lab, mk in (("none", None), ("lo20", causal_mask(r, .2)), ("lo33", causal_mask(r, 1 / 3))):
            m = np.ones(len(r["ds"]), bool) if mk is None else mk
            v = summ(r, m)
            if v is None: continue
            L.append((cfg, lab, v)); rows.append(row("C-screen", cfg, "WFA", "v0", lab, v))
    save(conn, rows)
    good = [(c, lab, v) for c, lab, v in L if v[0] > 3 and v[1] == v[1] and v[2] == v[2] and v[1] > 0 and v[2] > 0 and v[9] >= 2]
    tee(f"C|candidates ROI>3 both halves>0 spd>=2: {len(good)} of {len(L)}")
    pick = {}
    for key, nm_ in ((lambda t: t[2][3], "lowest losing share"), (lambda t: t[2][6], "shortest drought"), (lambda t: t[2][5], "smallest DD"), (lambda t: -t[2][0], "best ROI")):
        for t in sorted(good, key=key)[:12]: pick[(t[0]["name"], t[0]["sort"], t[1])] = t
    tee(f"C|rerunning {len(pick)} finalists with voids")
    fin = {}
    for t in pick.values(): fin[(t[0]["name"], t[0]["sort"])] = t[0]
    res2 = par([(c, "WFA", NP) for c in fin.values()], keep=True); rows = []; out = []
    for cfg, mode, r, s in res2:
        if r is None: continue
        for (n_, so_, lab), t in pick.items():
            if n_ != cfg["name"] or so_ != cfg["sort"]: continue
            m = np.ones(len(r["ds"]), bool) if lab == "none" else causal_mask(r, .2 if lab == "lo20" else 1 / 3)
            v = summ(r, m); ci, pp = block_boot(r, m)
            out.append((v[3], v[6], cfg, lab, v, ci, pp)); rows.append(row("C-final", cfg, "WFA", "v35", lab, v))
    for lose, dry, cfg, lab, v, ci, pp in sorted(out, key=lambda t: (t[0] + t[1] / 5)):
        tee(f"C|FINAL {cfg['name']} {cfg['sort']} skip={lab}: {fmt(v)} || boot90 [{ci[1]:+.1f},{ci[3]:+.1f}] P>0 {pp:.2f}")
    save(conn, rows)


def jack(res, mask=None):
    x = res["X"]; p = x[:, 1:].mean(1) if x.shape[1] > 1 else x[:, 0]; sk = res["SK"]
    if mask is not None: p = p[mask]; sk = sk[mask]
    o = np.argsort(-p); out = []
    for k in (1, 3, 5):
        keep = np.ones(len(p), bool); keep[o[:k]] = False
        out.append(100 * p[keep].sum() / sk[keep].sum())
    big = int((p > 5).sum())
    return out, big


def stage_d(conn):
    cfgs = []
    def add(app, nm, ld, so, nmin=60): cfgs.append(dict(app=app, name=nm, ladder=ld, sort=so, nmin=nmin))
    U = lambda *e: [[sz, k, n, .54, rk] for sz, k, n, rk in e]
    for so in ("sr", "rf", "ev", "rk:ev+sr+rf", "rk:sr+rf"):
        add("UD", "UD4Fx3", U((4, "F", 3, 3)), so)
    for so in ("sr", "blt", "ev"): add("UD", "UD2Px3", U((2, "P", 3, 5)), so)
    for so in ("sr", "ev", "rk:ev+sr+rf"): add("UD", "UD5Fx3", U((5, "F", 3, 3)), so)
    for so in ("rk:ev+sr+rf", "sr", "ev"):
        add("UD", "UD4Fx3+2Px2", U((4, "F", 3, 3), (2, "P", 2, 5)), so)
        add("UD", "UD4Fx3+2Px1", U((4, "F", 3, 3), (2, "P", 1, 5)), so)
        add("UD", "UD4Fx2+2Px1", U((4, "F", 2, 3), (2, "P", 1, 5)), so)
        add("UD", "UD5Fx3+4Fx3", U((5, "F", 3, 3), (4, "F", 3, 3)), so)
        add("UD", "UD2Px3+4Fx3", U((2, "P", 3, 5), (4, "F", 3, 3)), so)
        add("UD", "UD4Fx3+5Fx1", U((4, "F", 3, 3), (5, "F", 1, 3)), so)
    for app in ("PP", "SLX"):
        for (sz, k, n, T, RK) in ((6, "P", 3, .55, 5), (6, "F", 3, .55, 5), (6, "F", 6, .55, 3), (6, "P", 6, .55, 3), (5, "F", 3, .55, 5), (5, "P", 3, .55, 5), (4, "P", 3, .55, 3), (4, "F", 3, .55, 3), (3, "P", 3, .55, 3)):
            for so in ("hre", "sr", "rk:sr+rf"): add(app, f"{app}{sz}{k}x{n} T{T} RK{RK}", [[sz, k, n, T, RK]], so)
    res = par([(c, m, NP) for c in cfgs for m in ("WFA", "WFB")], keep=True); rows = []
    for cfg, mode, r, s in sorted(res, key=lambda t: (t[0]["app"], t[0]["name"], t[0]["sort"], t[1])):
        if r is None: continue
        ci, pp = block_boot(r, np.ones(len(r["ds"]), bool)); j, big = jack(r)
        rows.append(row("D", cfg, mode, "v35", "none", s))
        tee(f"D|{cfg['app']} {mode} {cfg['name']} {cfg['sort']}: {fmt(s)} || boot90 [{ci[1]:+.1f},{ci[3]:+.1f}] P>0 {pp:.2f} || ROI ex-best1/3/5 days {j[0]:+.1f}/{j[1]:+.1f}/{j[2]:+.1f}, days>+5u {big}")
    save(conn, rows)


def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    GL = load_gamelog(conn); tee(f"LOG players={len(GL)} {time.time()-t0:.0f}s")
    apps = {"A": ("PP", "SLX"), "B": ("UD",), "C": ("UD",), "D": ("UD", "PP", "SLX")}[STAGE]
    for app in apps:
        R.DATA[app] = load3(conn, app, tmm, GL); tee(f"LOAD {app} legs={len(R.DATA[app]['legs'])} {time.time()-t0:.0f}s")
    {"A": stage_a, "B": stage_b, "C": stage_c, "D": stage_d}[STAGE](conn)
    tee(f"DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
