#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 6 (front: slip strategy and structure), 2026-12-22.
Engine: exact replay of builder v3.5 (nba/final_slips_build.py) + r5 recommendations in ONE evaluator, strict monthly walk-forward
(qualification on days before the month only, n>=60, both seasons pooled, optional season veto), real DNP/void evaluator
(board_roi legs with no graded row AND no game-log row = voids, ranked inside the board like live), independent / chained / tier-disjoint pools.
Stages (env STAGE): SANITY  r5-compat check (graded-only, iid 3.5% voids, hre rank) ; G  grid + nested + paired diffs (tasks 1,5)
                    X  higher_payout pocket + fill keys incl. bucket shrinkage (task 2) ; T  disjoint tier shadow frontier (task 3)
                    M  Monte Carlo drawdown/drought (task 4) ; V  real void evaluator vs iid vs oracle (task 5)
Env: STAGE RUN PROCS NP LIMIT DEND DDU B"""
import os, sys, datetime as dt, collections, time, bisect, itertools
import numpy as np
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r4 as R4

try:
    import psycopg
except Exception:
    psycopg = None
STAGE = os.environ.get("STAGE", "G"); RUN = os.environ.get("RUN", "r6"); PROCS = int(os.environ.get("PROCS", "4")); NP = int(os.environ.get("NP", "8"))
LIMIT = int(os.environ.get("LIMIT", "0")); DDU = float(os.environ.get("DDU", "20")); BOOT = int(os.environ.get("B", "2000"))
D = dt.date.fromisoformat; SPLIT = R.SPLIT; WF0 = R.WF0; DEND = D(os.environ.get("DEND", "2026-12-12")); RKMAX = 7; CAP, SHARE = 2, 1; VOID = R.VOID
PO0, PO1 = D("2026-04-14"), D("2026-06-30"); RAW = None; DS = {}; GDAYS = []; PC = {}; _wc = None; TEAM = {}


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r6_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r6_lines(run,stage,line) values (%s,%s,%s)", (RUN, STAGE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


# ------------------------------------------------------------------ data
def load_raw(conn):
    """tuples (d, side, prop, lt, won|None, mult, hre, hd, pid, rf, sr, isvoid). void = board leg (same line) with no graded row and no game-log row that day."""
    g = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi from nba_research.legs_graded
        where app='underdog' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null""", (DEND,)).fetchall()
    raw = [(d, s, p, lt, float(w), float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False) for d, s, p, lt, w, m, h, hd, pid, rf, sr in g]
    v = conn.execute("""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi from nba_score.board_roi b
        where b.app='underdog' and b.game_date>=date '2025-07-01' and b.game_date<=%s and b.hit_rate_est is not null and b.mult is not null
          and not exists (select 1 from nba_research.legs_graded lg where lg.app='underdog' and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line, b.built_at desc""", (DEND,)).fetchall()
    nv = 0
    if os.environ.get("SKIPPO", "1") == "1":
        raw = [r for r in raw if not (PO0 <= r[0] <= PO1)]; v = [r for r in v if not (PO0 <= r[0] <= PO1)]
    for d, s, p, lt, m, h, hd, pid, rf, sr in v:
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); nv += 1
    return raw, nv


def load_team(conn):
    ex = {}; per = collections.defaultdict(list)
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-06-01' order by 1,2"):
        ex[(p_, g_)] = t_; per[p_].append((g_, t_))
    return ex, {p: ([x[0] for x in L], [x[1] for x in L]) for p, L in per.items()}


def team_of(pid, d, fb=True):
    ex, per = TEAM["ex"], TEAM["per"]
    t = ex.get((pid, d))
    if t is not None or not fb: return t
    if pid not in per: return None
    ds, ts = per[pid]; i = bisect.bisect_right(ds, d) - 1
    return ts[i] if i >= 0 else None


def make_legs(raw, rmode, void, teamfb=True):
    grp = collections.defaultdict(list)
    for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv) in raw:
        if isv and not void: continue
        mm = m / 1.7857; hq = hd if hd is not None else h
        if rmode == "builder": ka = hq * mm; kb = h * mm; ev = h * mm
        elif rmode == "clean_d": ka = kb = ev = hq * mm
        elif rmode == "clean_e": ka = kb = ev = h * mm
        elif rmode == "r5hre": ka = kb = h; ev = h * mm
        else: raise ValueError(rmode)
        grp[(d, s, p, lt)].append(dict(d=d, b=(s, p, lt), pid=pid, hre=h, won=0.0 if w is None else w, void=bool(isv), mm=mm, ev=ev, rf=h if rf is None else rf, sr=h if sr is None else sr, ka=ka, kb=kb, blk=2 if d >= SPLIT else 1))
    legs = []
    for L in grp.values():
        for i, c in enumerate(sorted(L, key=lambda c: (-c["ka"], c["pid"]))): c["rk"] = i + 1
        for i, c in enumerate(sorted(L, key=lambda c: (-c["kb"], c["pid"]))): c["rl"] = i + 1
        for c in L:
            if min(c["rk"], c["rl"]) > RKMAX: continue
            t = team_of(c["pid"], c["d"], teamfb)
            if t is None: continue
            c["team"] = t
            legs.append(c)
    return legs


def finalize(legs):
    legs = sorted(legs, key=lambda l: l["d"]); pk = lambda d: dt.date(d.year, d.month, 1)
    starts = sorted(set(pk(l["d"]) for l in legs if l["d"] >= WF0)); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    for s in starts:
        while i < len(legs) and legs[i]["d"] < s:
            l = legs[i]; i += 1
            if l["void"] or l["rk"] > RKMAX: continue
            v = l["won"] * l["mm"]
            for r in range(l["rk"], RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += v
        snaps[s] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, snaps=snaps, byday=byday, pk=pk)


def build_datasets(rmodes, voids, teamfb=True):
    for rm in rmodes:
        for vd in voids:
            DS[(rm, vd)] = finalize(make_legs(RAW, rm, vd == "real", teamfb and not vd.endswith("_nofb")))
    global GDAYS
    GDAYS = sorted(set(d for A in DS.values() for d in A["byday"] if WF0 <= d <= DEND))


# ------------------------------------------------------------------ qualification / pools
EXCL = {"none": lambda b: False, "hi": lambda b: b[2] == "higher_payout", "unhi": lambda b: b[0] == "Under" and b[2] == "higher_payout",
        "ovhi": lambda b: b[0] == "Over" and b[2] == "higher_payout", "lo": lambda b: b[2] == "lower_payout"}


def qualify(snap, T, RK, veto, excl, nmin=60):
    P = collections.defaultdict(lambda: [0, 0.0, 0, 0.0]); ex = EXCL[excl]
    for (b, r, k), a in snap.items():
        if r > RK or ex(b): continue
        p = P[(b, r)]
        if k == 1: p[0] += a[0]; p[1] += a[1]
        else: p[2] += a[0]; p[3] += a[1]
    qb = {}; pv = {}
    for (b, r), (n1, s1, n2, s2) in P.items():
        n = n1 + n2
        if n < nmin or (s1 + s2) / n < T: continue
        if veto in ("b2", "both") and n2 >= 15 and s2 / n2 < T: continue
        if veto == "both" and n1 >= 15 and s1 / n1 < T: continue
        if r > qb.get(b, 0): qb[b] = r
        pv[(b, r)] = (s1 + s2) / n
    return qb, pv


def pool(dk, T, RK, veto, excl):
    key = (dk, T, RK, veto, excl)
    if key in PC: return PC[key]
    A = DS[dk]; day = collections.defaultdict(list); qc = {}
    for d in GDAYS:
        L = A["byday"].get(d)
        if not L: continue
        pk = A["pk"](d)
        if pk not in qc: qc[pk] = qualify(A["snaps"][pk], T, RK, veto, excl)
        qb, pv = qc[pk]
        for l in L:
            r = qb.get(l["b"], 0)
            if r and l["rl"] <= r: day[d].append(dict(l, pv=pv.get((l["b"], min(l["rl"], r)), pv.get((l["b"], r), .5))))
    if len(PC) > 80: PC.clear()
    PC[key] = day
    return day


def fill_order(C, key):
    if key in ("ev", "sr", "rf", "hre"): kv = [c[key] for c in C]
    elif key == "shr": kv = [.4 * c["pv"] + .3 + 1e-4 * c["ev"] for c in C]
    elif key.startswith("rav_"):
        a, b = key[4:].split("_"); f = lambda c, k: (.4 * c["pv"] + .3 + 1e-4 * c["ev"]) if k == "shr" else c[k]
        def rk(xs): o = np.argsort(np.argsort(-np.array(xs))); return o
        ra = rk([f(c, a) for c in C]); rb = rk([f(c, b) for c in C]); kv = list(-(ra + rb) + 1e-6 * np.array([c["ev"] for c in C]))
    else: raise ValueError(key)
    return [C[i] for i in sorted(range(len(C)), key=lambda i: (-kv[i], -C[i]["hre"], C[i]["pid"]))]


def build_set(C, size, n, excl_p, pc, sets):
    slips = []
    for _ in range(n):
        cur = []; ts = set(); ps = set()
        for c in C:
            if len(cur) == size: break
            pid = c["pid"]
            if pid in excl_p or c["team"] in ts or pid in ps or pc.get(pid, 0) >= CAP: continue
            if any(len(ps & u) + (1 if pid in u else 0) > SHARE for u in sets): continue
            cur.append(c); ts.add(c["team"]); ps.add(pid)
        if len(cur) < size: break
        slips.append(cur); sets.append(ps)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def eval_cfg(cfg):
    """cfg: name, rmode, void(real|iid|none), mode(indep|chain|disjoint), sets=[dict(size,kind,n,T,RK,veto,excl,key,tier)]
    returns dict(P[nset x nd], S[nset x nd], stats)"""
    vm = cfg["void"].split("_")[0]; dk = (cfg["rmode"], "real" if vm == "real" else ("graded_nofb" if cfg["void"].endswith("_nofb") else "graded")); sets = cfg["sets"]; nd = len(GDAYS); ix = {d: i for i, d in enumerate(GDAYS)}
    pools = [pool(dk, s["T"], s["RK"], s["veto"], s["excl"]) for s in sets]
    P = np.zeros((len(sets), nd)); S = np.zeros((len(sets), nd)); st = np.zeros((len(sets), 4)); rng = np.random.default_rng(12345)
    for d in GDAYS:
        pcs = {}; shs = {}; tier_p = collections.defaultdict(set); gpc = {}; gsets = []
        for si, s in enumerate(sets):
            C = pools[si].get(d)
            if not C: continue
            Cs = fill_order(C, s["key"]); tier = s.get("tier", 0)
            if cfg["mode"] == "chain": pc, ss, ex = gpc, gsets, set()
            elif cfg["mode"] == "disjoint":
                pc, ss = {}, []; ex = set().union(*[tier_p[t] for t in tier_p if t < tier]) if tier_p else set()
            else: pc, ss, ex = {}, [], set()
            for cur in build_set(Cs, s["size"], s["n"], ex, pc, ss):
                size = s["size"]; kind = s["kind"]
                if vm == "real":
                    al = [not l["void"] for l in cur]; pr = (R.pay("UD", size, kind, cur) if all(al) else R.pay_void("UD", size, kind, cur, al)) - 1.0
                    st[si, 2] += size; st[si, 3] += size - sum(al); st[si, 0] += 1; st[si, 1] += (not all(al))
                elif vm == "iid":
                    a = rng.random((NP, size)) >= VOID; pr = float(np.mean([R.pay_void("UD", size, kind, cur, a[j]) - 1.0 for j in range(NP)])); st[si, 0] += 1
                else: pr = R.pay("UD", size, kind, cur) - 1.0; st[si, 0] += 1
                P[si, ix[d]] += pr; S[si, ix[d]] += 1
                tier_p[tier] |= {l["pid"] for l in cur}
    return dict(P=P, S=S, st=st)


def worker(cfg):
    try: return (cfg, eval_cfg(cfg))
    except Exception as e:
        import traceback; print("ERR", cfg["name"], repr(e), traceback.format_exc()[-600:], flush=True); return (cfg, None)


def par(cfgs):
    out = []
    with Pool(PROCS) as pl:
        for i, r in enumerate(pl.imap_unordered(worker, cfgs, chunksize=2)):
            if r[1] is not None: out.append(r)
            if (i + 1) % 100 == 0: tee(f"PROG {i+1}/{len(cfgs)}")
    return out


def tot(res, sel=None):
    """total daily series over sets (optionally subset by tier)"""
    P, S = res["P"], res["S"]
    return P.sum(0), S.sum(0)


def fm(v): return R4.fm(v)


def met(p, s, mask=None):
    if mask is None: return R4.met(p, s, GDAYS)
    ix = np.where(mask)[0]; return R4.met(p[ix], s[ix], [GDAYS[i] for i in ix])


def boot_ci(p, s, B=2000, blk=7, seed=3, hc=0.0):
    m = np.arange(len(p)); n = len(p); rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); roi = np.zeros(B); dd = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:n]
        roi[b] = 100 * (p[ix].sum() - hc * s[ix].sum()) / max(s[ix].sum(), 1e-9); cs = np.cumsum(p[ix] - hc * s[ix]); dd[b] = (np.maximum.accumulate(cs) - cs).max()
    return float(np.percentile(roi, 5)), float(np.percentile(roi, 95)), float(np.percentile(dd, 95))


def paired(pa, sa, pb, sb, mask, B=4000, blk=7, seed=5):
    """B minus A on shared days (mask): delta ROI, delta flat-1u profit/day (per calendar day), P(delta>0)."""
    ix = np.where(mask)[0]; pa, sa, pb, sb = pa[ix], sa[ix], pb[ix], sb[ix]; n = len(ix); rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk))
    d_roi = np.zeros(B); d_pd = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); q = np.concatenate([(np.arange(blk) + z) % n for z in st])[:n]
        ra = 100 * pa[q].sum() / max(sa[q].sum(), 1e-9); rb = 100 * pb[q].sum() / max(sb[q].sum(), 1e-9); d_roi[b] = rb - ra; d_pd[b] = pb[q].mean() - pa[q].mean()
    ra0 = 100 * pa.sum() / max(sa.sum(), 1e-9); rb0 = 100 * pb.sum() / max(sb.sum(), 1e-9)
    return dict(d_roi=rb0 - ra0, lo=float(np.percentile(d_roi, 5)), hi=float(np.percentile(d_roi, 95)), p=float((d_roi > 0).mean()), d_pd=float(pb.mean() - pa.mean()), pd_lo=float(np.percentile(d_pd, 5)), pd_hi=float(np.percentile(d_pd, 95)), n=n)


def mk(name, rmode, void, mode, sets): return dict(name=name, rmode=rmode, void=void, mode=mode, sets=sets)
def S_(size, kind, n, T, RK, key, veto="none", excl="none", tier=0): return dict(size=size, kind=kind, n=n, T=T, RK=RK, key=key, veto=veto, excl=excl, tier=tier)


# ------------------------------------------------------------------ helpers
def mat(res):
    C = [c for c, _ in res]; P = np.array([r["P"].sum(0) for _, r in res]); Sx = np.array([r["S"].sum(0) for _, r in res]); return C, P, Sx


def line(tag, name, p, s, mask=None):
    v = met(p, s, mask)
    tee(f"R6|{tag} {name}: {fm(v)}" if v else f"R6|{tag} {name}: n/a")
    return v


def rkpair(rkv): return {0: (5, 3), 1: (4, 4)}[rkv]


def structure(sname, T, rkv, key, veto, excl):
    r2, r4 = rkpair(rkv)
    if sname == "4Fx3": return [S_(4, "F", 3, T, r4, key, veto, excl)]
    if sname == "2Px3": return [S_(2, "P", 3, T, r2, key, veto, excl)]
    if sname == "2Px2+4Fx1": return [S_(2, "P", 2, T, r2, key, veto, excl), S_(4, "F", 1, T, r4, key, veto, excl)]
    if sname == "2Px3+4Fx3": return [S_(2, "P", 3, T, r2, key, veto, excl), S_(4, "F", 3, T, r4, key, veto, excl)]
    raise ValueError(sname)


SNAMES = ("4Fx3", "2Px3", "2Px2+4Fx1", "2Px3+4Fx3")


def cname(sname, T, rkv, key, veto, excl, rmode): return f"{sname}|T{T:.3f}|rk{rkv}|{key}|{veto}|{excl}|{rmode}"


def cfg_of(sname, T, rkv, key, veto, excl, rmode, void="real", mode="indep"):
    return mk(cname(sname, T, rkv, key, veto, excl, rmode), rmode, void, mode, structure(sname, T, rkv, key, veto, excl))


def stake_line(p, s, tag, name, hc=.08):
    m = s > 0; lo, hi, dd = boot_ci(p[m], s[m]); lo2, hi2, dd2 = boot_ci(p[m], s[m], hc=hc)
    tee(f"R6|{tag} {name}: boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95@1u {dd:.1f}u -> stake {DDU/dd:.2f}u | 8pt haircut boot90 [{lo2:+.1f},{hi2:+.1f}] DD95 {dd2:.1f}u -> stake {DDU/dd2:.2f}u")
    return dd, dd2


# ------------------------------------------------------------------ SANITY
def stage_sanity():
    build_datasets(["r5hre"], ["graded"], teamfb=False)
    cfgs = []
    for RK in (3, 5):
        for key in ("sr", "rav_ev_sr"):
            for nm, st in (("2Px3+4Fx3", [(2, "P", 3), (4, "F", 3)]), ("4Fx1+2Px2", [(4, "F", 1), (2, "P", 2)]), ("2Px2+4Fx1", [(2, "P", 2), (4, "F", 1)])):
                cfgs.append(mk(f"r5compat|{nm}|RK{RK}|{key}", "r5hre", "iid", "chain", [S_(z, k, n, .55, RK, key) for z, k, n in st]))
    res = par(cfgs); acc = collections.defaultdict(list)
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        p, s = tot(r); v = line("SANITY", c["name"], p, s); acc[c["name"].split("|")[1]].append(v["roi"])
    for k, L in acc.items(): tee(f"R6|SANITY mean ROI over RK{{3,5}} x key{{sr,rav_ev_sr}} {k}: {np.mean(L):+.1f}  (r5 ENS: 2Px3+4Fx3 +14.8, 4Fx1+2Px2 / 2Px2+4Fx1 +21.9..+22.4)")


# ------------------------------------------------------------------ G: grid, nested, paired
RMS = os.environ.get("RMS", "r5hre,clean_e,builder").split(",")


def fixed_refs():
    refs = {}
    for rm in RMS:
        refs[f"A v35 params [{rm}]"] = mk(f"A_{rm}", rm, "real", "indep", [S_(4, "F", 3, .545, 4, "ev", "b2", "none")])
        refs[f"B r5reco 2Px2+4Fx1 T.55 sr reg+lo [{rm}]"] = mk(f"B_{rm}", rm, "real", "indep", [S_(2, "P", 2, .55, 5, "sr", "none", "hi"), S_(4, "F", 1, .55, 3, "sr", "none", "hi")])
        refs[f"B2 r5reco ev key [{rm}]"] = mk(f"B2_{rm}", rm, "real", "indep", [S_(2, "P", 2, .55, 5, "ev", "none", "hi"), S_(4, "F", 1, .55, 3, "ev", "none", "hi")])
        refs[f"C 4Fx3 alone T.55 RK3 sr reg+lo [{rm}]"] = mk(f"C_{rm}", rm, "real", "indep", [S_(4, "F", 3, .55, 3, "sr", "none", "hi")])
        refs[f"D old v3.3 2Px3+4Fx3 chain T.55 sr all-lt [{rm}]"] = mk(f"D_{rm}", rm, "real", "chain", [S_(2, "P", 3, .55, 5, "sr", "none", "none"), S_(4, "F", 3, .55, 5, "sr", "none", "none")])
        refs[f"H 2Px2+4Fx1 T.55 rav_sr_shr reg+lo [{rm}]"] = mk(f"H_{rm}", rm, "real", "indep", [S_(2, "P", 2, .55, 5, "rav_sr_shr", "none", "hi"), S_(4, "F", 1, .55, 3, "rav_sr_shr", "none", "hi")])
        refs[f"H4 4Fx3 T.55 rav_sr_shr reg+lo RK3 [{rm}]"] = mk(f"H4_{rm}", rm, "real", "indep", [S_(4, "F", 3, .55, 3, "rav_sr_shr", "none", "hi")])
        refs[f"A2 v35 + shadow UD2x3 T.54 [{rm}]"] = mk(f"A2_{rm}", rm, "real", "indep", [S_(4, "F", 3, .545, 4, "ev", "b2", "none"), S_(2, "P", 3, .54, 5, "ev", "b2", "none")])
    return refs


def stage_G():
    build_datasets(RMS, ["real"])
    refs = fixed_refs(); cfgs = list(refs.values())
    for rm in RMS:
        for sn in SNAMES:
            for T in (.54, .545, .55, .555, .56):
                for rkv in (0, 1):
                    for key in ("ev", "sr", "rav_sr_shr"):
                        for veto in ("none", "b2"):
                            for ex in ("none", "hi"): cfgs.append(cfg_of(sn, T, rkv, key, veto, ex, rm))
    seen = set(); cu = []
    for c in cfgs:
        if c["name"] in seen: continue
        seen.add(c["name"]); cu.append(c)
    cfgs = sorted(cu, key=lambda c: (c["rmode"], c["sets"][0]["T"], c["sets"][0]["RK"], c["sets"][0]["veto"], c["sets"][0]["excl"], c["name"]))
    if LIMIT:
        rn = {c["name"] for c in refs.values()}; rest = [c for c in cfgs if c["name"] not in rn]; cfgs = [c for c in cfgs if c["name"] in rn] + rest[::max(1, len(rest) // LIMIT)][:LIMIT]
    tee(f"R6|G cfgs={len(cfgs)} days={len(GDAYS)} {GDAYS[0]}..{GDAYS[-1]}")
    res = par(cfgs); byname = {c["name"]: r for c, r in res}; C, P, Sx = mat(res)
    days = GDAYS; grid = [i for i, c in enumerate(C) if c["name"] not in {r["name"] for r in refs.values()} or "|" in c["name"]]
    grid = [i for i, c in enumerate(C) if "|T0." in c["name"]]
    tee("R6|G FIXED references over full WF window (Jan-Dec 2026, real voids, H1=Jan-Jun 25/26, H2=Jul-Dec 26/27):")
    for lab, c in refs.items():
        r = byname.get(c["name"])
        if r is None: continue
        p, s = tot(r); line("FIXED", lab, p, s); st = r["st"].sum(0)
        tee(f"R6|FIXEDVOID {lab}: slips {int(st[0])} slips-with-void {int(st[1])} ({100*st[1]/max(st[0],1):.1f}%), void legs {100*st[3]/max(st[2],1):.2f}%")
    # nested over several universes
    uni = {"ALL": grid, "r5hre rank only": [i for i in grid if C[i]["rmode"] == "r5hre"], "no rav key": [i for i in grid if "|rav_" not in C[i]["name"]], "2Px2+4Fx1 only": [i for i in grid if C[i]["name"].startswith("2Px2+4Fx1")], "4Fx3 only": [i for i in grid if C[i]["name"].startswith("4Fx3")],
           "builder rank only": [i for i in grid if C[i]["rmode"] == "builder"], "clean_e rank only": [i for i in grid if C[i]["rmode"] == "clean_e"], "T.55 only": [i for i in grid if "|T0.550|" in C[i]["name"]]}
    nres = {}
    for ul, idx in uni.items():
        for crit in ("roi", "tstat"):
            for kk in (1, 5, 10):
                pr, sl, ev, picks, rho = R4.nested(P, Sx, days, idx, crit, kk)
                if ev.sum() < 20: continue
                e = np.where(ev)[0]; v = R4.met(pr[e], sl[e], [days[i] for i in e]); nres[(ul, crit, kk)] = (pr, sl, ev)
                lastp = picks[-1][1] if picks else None
                tee(f"R6|NEST universe {ul} crit {crit} k{kk}: {fm(v)} | rank-corr {rho:+.2f} | last pick {C[lastp]['name'] if lastp is not None else '-'}")
    key0 = ("ALL", "roi", 5); pr0, sl0, ev0 = nres.get(key0, nres[next(iter(nres))])
    tee(f"R6|G nested window: {int(ev0.sum())} calendar days from {days[int(np.argmax(ev0))]}")
    tee("R6|G FIXED references on the NESTED window (same days as nested rows):")
    for lab, c in refs.items():
        r = byname.get(c["name"])
        if r is None: continue
        p, s = tot(r); line("FIXEDNW", lab, p, s, ev0)
    # paired differences
    def pr_(a, b, mask, tag):
        ra, rb = byname[refs[a]["name"]], byname[refs[b]["name"]]; pa, sa = tot(ra); pb, sb = tot(rb); q = paired(pa, sa, pb, sb, mask)
        tee(f"R6|PAIRED {tag}: {b} MINUS {a}: dROI {q['d_roi']:+.1f} pts [90% {q['lo']:+.1f},{q['hi']:+.1f}] P(>0)={q['p']:.2f} | d flat-1u profit/cal-day {q['d_pd']:+.3f} [{q['pd_lo']:+.3f},{q['pd_hi']:+.3f}] n={q['n']} days")
    full = np.ones(len(days), bool)
    keys = list(refs); A = [k for k in keys if k.startswith("A v35 params [builder]")][0] if any(k.startswith("A v35 params [builder]") for k in keys) else keys[0]
    for b in keys:
        if b == A: continue
        pr_(A, b, full, "full"); pr_(A, b, ev0, "nestwin")
    for rm in RMS:   # same-rank-mode: recommendation vs v3.5 parameters
        a_ = [k for k in keys if k.startswith("A v35 params") and k.endswith(f"[{rm}]")][0]
        for pre in ("B r5reco", "B2 r5reco", "C 4Fx3", "H 2Px2", "H4 4Fx3", "A2 v35", "D old"):
            b_ = [k for k in keys if k.startswith(pre) and k.endswith(f"[{rm}]")]
            if b_: pr_(a_, b_[0], full, f"samerank {rm}"); pr_(a_, b_[0], ev0, f"samerank-nestwin {rm}")
    for lab in keys:
        r = byname[refs[lab]["name"]]; pa, sa = tot(r); q = paired(pa, sa, pr0, sl0, ev0)
        tee(f"R6|PAIRED nested(ALL roi k5) MINUS {lab}: dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P(>0)={q['p']:.2f} dprofit/day {q['d_pd']:+.3f}")
    for lab in keys:
        r = byname[refs[lab]["name"]]; p, s = tot(r); stake_line(p, s, "STAKE", lab)
    # grid marginals (both seasons)
    ok = [(i, R4.met(P[i], Sx[i], days)) for i in grid]; ok = [(i, v) for i, v in ok if v]
    def marg(f, nm):
        g = collections.defaultdict(list)
        for i, v in ok: g[f(C[i]["name"].split("|"))].append(v)
        for k, L in sorted(g.items()): tee(f"R6|MARG {nm} {k}: n={len(L)} mean ROI {np.mean([x['roi'] for x in L]):+.1f} H1 {np.nanmean([x['h1'] for x in L]):+.1f} H2 {np.nanmean([x['h2'] for x in L]):+.1f} both>0 {100*np.mean([(x['h1']>0 and x['h2']>0) for x in L]):.0f}% spd {np.mean([x['spd'] for x in L]):.2f} lose {np.mean([x['lose'] for x in L]):.0f}% dd {np.mean([x['dd'] for x in L]):.1f}")
    for nm, f in (("struct", lambda t: t[0]), ("T", lambda t: t[1]), ("rk", lambda t: t[2]), ("key", lambda t: t[3]), ("veto", lambda t: t[4]), ("excl", lambda t: t[5]), ("rank mode", lambda t: t[6]), ("struct x excl", lambda t: (t[0], t[5])),
                  ("struct x T", lambda t: (t[0], t[1])), ("struct x key", lambda t: (t[0], t[3])), ("struct x rank mode", lambda t: (t[0], t[6]))): marg(f, nm)


# ------------------------------------------------------------------ X: pocket exclusion + fill keys
def stage_X():
    build_datasets(RMS, ["real"]); cfgs = []
    for rm in RMS:
        for sn in ("2Px2+4Fx1", "4Fx3"):
            for T in (.545, .55):
                for key in ("ev", "sr", "shr", "rav_ev_shr", "rav_sr_shr"):
                    for ex in ("none", "hi", "unhi", "ovhi", "lo"): cfgs.append(cfg_of(sn, T, 0, key, "none", ex, rm))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = par(cfgs); byname = {c["name"]: r for c, r in res}; C, P, Sx = mat(res); days = GDAYS
    ok = [(i, R4.met(P[i], Sx[i], days)) for i in range(len(C))]; ok = [(i, v) for i, v in ok if v]
    def agg(f, nm):
        g = collections.defaultdict(list)
        for i, v in ok: g[f(C[i]["name"].split("|"))].append(v)
        for k, L in sorted(g.items()): tee(f"R6|XMARG {nm} {k}: n={len(L)} mean ROI {np.mean([x['roi'] for x in L]):+.1f} H1 {np.nanmean([x['h1'] for x in L]):+.1f} H2 {np.nanmean([x['h2'] for x in L]):+.1f} spd {np.mean([x['spd'] for x in L]):.2f} lose {np.mean([x['lose'] for x in L]):.0f}% dd {np.mean([x['dd'] for x in L]):.1f}")
    for nm, f in (("excl", lambda t: t[5]), ("struct x excl", lambda t: (t[0], t[5])), ("key", lambda t: t[3]), ("struct x key", lambda t: (t[0], t[3])), ("rank mode x excl", lambda t: (t[6], t[5])), ("rank mode x key", lambda t: (t[6], t[3]))): agg(f, nm)
    # paired exclusion tests, averaged over keys: use mean series of key group
    def mean_series(f):
        ix = [i for i, c in enumerate(C) if f(c["name"].split("|"))]
        if not ix: return np.zeros(len(days)), np.zeros(len(days))
        return P[ix].mean(0), Sx[ix].mean(0)
    full = np.ones(len(days), bool)
    for sn in ("2Px2+4Fx1", "4Fx3"):
        for rm in RMS:
            base = lambda t, e: t[0] == sn and t[6] == rm and t[5] == e and t[3] in ("ev", "sr")
            for e1, e2 in (("none", "hi"), ("none", "unhi"), ("hi", "unhi"), ("none", "ovhi"), ("none", "lo")):
                pa, sa = mean_series(lambda t: base(t, e1)); pb, sb = mean_series(lambda t: base(t, e2))
                if sa.sum() == 0 or sb.sum() == 0: continue
                q = paired(pa, sa, pb, sb, full)
                tee(f"R6|XPAIR {sn} {rm} [mean over keys ev,sr x T.545/.55]: excl {e2} MINUS excl {e1}: dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P(>0)={q['p']:.2f}")
    for sn in ("2Px2+4Fx1", "4Fx3"):
        for rm in RMS:
            for ex in ("hi", "unhi"):
                base = lambda t, k: t[0] == sn and t[6] == rm and t[5] == ex and t[3] == k
                for k1, k2 in (("sr", "shr"), ("ev", "shr"), ("sr", "rav_sr_shr"), ("ev", "rav_ev_shr"), ("sr", "ev"), ("sr", "rav_ev_shr")):
                    pa, sa = mean_series(lambda t: base(t, k1)); pb, sb = mean_series(lambda t: base(t, k2))
                    if sa.sum() == 0 or sb.sum() == 0: continue
                    q = paired(pa, sa, pb, sb, full)
                    tee(f"R6|XKEY {sn} {rm} excl {ex} [mean over T.545/.55]: key {k2} MINUS key {k1}: dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P(>0)={q['p']:.2f}")
    # pocket leg-level
    A = DS[(RMS[0], "real")]; acc = collections.defaultdict(lambda: [0, 0.0, 0.0, 0])
    pl = pool((RMS[0], "real"), .55, 5, "none", "none")
    for d, L in pl.items():
        for l in L:
            if l["void"]: acc[(l["b"][0], l["b"][2], "void")][3] += 1; continue
            a = acc[(l["b"][0], l["b"][2], "all")]; a[0] += 1; a[1] += l["won"] * l["mm"]; a[2] += l["won"]
    for k, a in sorted(acc.items()):
        if k[2] == "all": tee(f"R6|XLEG qualified pool T.55 RK5 {k[0]}/{k[1]}: legs {a[0]} mean value {a[1]/a[0]:.4f} hit {a[2]/a[0]:.3f}")


# ------------------------------------------------------------------ T: disjoint tiers
MENUS = {"m1": [(2, "P", 2, 5), (4, "F", 1, 3)], "m2": [(2, "P", 2, 5), (3, "F", 1, 4), (4, "F", 1, 3)], "m3": [(4, "F", 2, 3)], "m4": [(2, "P", 3, 5)], "m5": [(2, "P", 2, 5), (4, "F", 2, 3), (5, "F", 1, 3)]}
TL = {"L1": [.55, .54, .53, .52, .51], "L2": [.55, .545, .54, .535, .53, .525, .52]}


def plan(menu, tl, key, mode, veto="both", rmode="r5hre"):
    sets = []
    for t, T in enumerate(TL[tl]):
        for (z, k, n, rk) in MENUS[menu]: sets.append(S_(z, k, n, T, rk, key, veto if t else "b2", "hi", t))
    return mk(f"plan|{menu}|{tl}|{key}|{mode}|{veto}|{rmode}", rmode, "real", mode, sets)


def stage_T():
    build_datasets(["r5hre"], ["real"]); cfgs = []
    for m in MENUS:
        for tl in TL:
            for key in ("ev", "sr", "rav_sr_shr"): cfgs.append(plan(m, tl, key, "disjoint"))
    for m in ("m1", "m3"): cfgs.append(plan(m, "L1", "ev", "chain")); cfgs.append(plan(m, "L1", "ev", "indep")); cfgs.append(plan(m, "L1", "ev", "disjoint", "none"))
    if LIMIT: cfgs = cfgs[:LIMIT]
    res = par(cfgs); days = GDAYS
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        nt = max(s["tier"] for s in c["sets"]) + 1; tee(f"R6|TPLAN {c['name']} tiers={nt}")
        cp = np.zeros(len(days)); cs = np.zeros(len(days))
        for t in range(nt):
            ix = [i for i, s in enumerate(c["sets"]) if s["tier"] == t]; p = r["P"][ix].sum(0); s_ = r["S"][ix].sum(0); cp += p; cs += s_
            T = [s["T"] for s in c["sets"] if s["tier"] == t][0]; vm = met(p, s_); vc = met(cp, cs)
            tee(f"R6|TMARG {c['name']} tier{t} T{T:.3f}: marginal {fm(vm) if vm else 'n/a'}")
            tee(f"R6|TCUM {c['name']} through tier{t}: {fm(vc) if vc else 'n/a'}" + (f" | boot90 ROI [{boot_ci(cp[cs>0], cs[cs>0])[0]:+.1f},{boot_ci(cp[cs>0], cs[cs>0])[1]:+.1f}]" if vc else ""))


# ------------------------------------------------------------------ M: Monte Carlo
def mc_paths(p, s, H, B, blk, hc, seed):
    m = s > 0; x = (p[m] - hc * s[m]); n = len(x); rng = np.random.default_rng(seed); nb = int(np.ceil(H / blk)); out = []
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:H]; y = x[ix]; cs = np.cumsum(y)
        hw = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((hw - cs).max())
        lr = cur = 0
        for v in y:
            cur = cur + 1 if v < 0 else 0; lr = max(lr, cur)
        dr = cur = 0
        for c_, h_ in zip(cs, hw):
            cur = cur + 1 if c_ < h_ else 0; dr = max(dr, cur)
        out.append((dd, lr, dr, float(cs[-1])))
    return np.array(out)


def mc_report(tag, name, p, s):
    for hc in (0.0, 0.08):
        for H, blk in ((60, 7), (100, 7), (150, 7), (150, 1)):
            o = mc_paths(p, s, H, BOOT, blk, hc, 11 + H + blk); dd, lr, dr, fin = o.T
            for stake in (.3, .5, .7):
                q = lambda a, z: float(np.percentile(a, z))
                tee(f"R6|MC {tag} {name} hc{int(hc*100)} H{H} blk{blk} stake {stake}u: DD med {q(dd,50)*stake:.1f} p90 {q(dd,90)*stake:.1f} p95 {q(dd,95)*stake:.1f} p99 {q(dd,99)*stake:.1f}u | P(DD>10u) {100*np.mean(dd*stake>10):.0f}% P(>20u) {100*np.mean(dd*stake>20):.0f}% P(>30u) {100*np.mean(dd*stake>30):.0f}% | "
                    f"final med {q(fin,50)*stake:+.1f}u p5 {q(fin,5)*stake:+.1f}u P(final<0) {100*np.mean(fin<0):.0f}% | losing-run med {q(lr,50):.0f} p95 {q(lr,95):.0f} p99 {q(lr,99):.0f} d | drought(days below high) med {q(dr,50):.0f} p95 {q(dr,95):.0f} p99 {q(dr,99):.0f} d")


def stage_M():
    build_datasets(RMS, ["real"]); refs = fixed_refs()
    want = os.environ.get("MCPICK", "A v35 params [builder],A v35 params [r5hre],B r5reco 2Px2+4Fx1 T.55 sr reg+lo [r5hre],B2 r5reco ev key [r5hre],H 2Px2+4Fx1 T.55 rav_sr_shr reg+lo [r5hre],C 4Fx3 alone T.55 RK3 sr reg+lo [r5hre],H4 4Fx3 T.55 rav_sr_shr reg+lo RK3 [r5hre],D old v3.3 2Px3+4Fx3 chain T.55 sr all-lt [r5hre]").split(",")
    pick = [k for k in refs if k in want]; res = par([refs[k] for k in pick])
    for c, r in res:
        lab = [k for k in pick if refs[k]["name"] == c["name"]][0]; p, s = tot(r); line("MCBASE", lab, p, s); mc_report("mc", lab, p, s)


# ------------------------------------------------------------------ V: void evaluator
def stage_V():
    build_datasets(["r5hre", "builder"], ["real", "graded"]); refs = fixed_refs(); cfgs = []; labs = [k for k in refs if k.endswith("[r5hre]") or k.endswith("[builder]")]
    labs = [k for k in labs if k.split(" ")[0] in ("A", "B", "C", "H", "H4", "D")]
    for k in labs:
        for vd in ("none", "iid", "real"):
            c = dict(refs[k]); c["void"] = vd; c["name"] = f"{refs[k]['name']}|{vd}"; cfgs.append(c)
    res = par(cfgs); byname = {c["name"]: r for c, r in res}
    for k in labs:
        for vd in ("none", "iid", "real"):
            r = byname.get(f"{refs[k]['name']}|{vd}")
            if r is None: continue
            p, s = tot(r); v = line("VOIDEV", f"{k} void={vd}", p, s)
            if vd == "real":
                st = r["st"].sum(0); tee(f"R6|VOIDSTAT {k}: slips {int(st[0])}, with >=1 void leg {int(st[1])} ({100*st[1]/max(st[0],1):.1f}%), void legs {int(st[3])}/{int(st[2])} = {100*st[3]/max(st[2],1):.2f}% (iid model: 3.5%)")
    # whole-board and qualified-pool void rates
    A = DS[("r5hre", "real")]; acc = collections.defaultdict(lambda: [0, 0])
    for d, L in A["byday"].items():
        if d < WF0: continue
        for l in L:
            if l["rk"] <= 5:
                a = acc[("board rank<=5", "all")]; a[0] += 1; a[1] += l["void"]
                a = acc[("board rank<=5", l["b"][0])]; a[0] += 1; a[1] += l["void"]
                a = acc[("board rank<=5", l["b"][2])]; a[0] += 1; a[1] += l["void"]
                a = acc[("board rank<=5", "rank%d" % l["rk"])]; a[0] += 1; a[1] += l["void"]
    for T, RK, ex in ((.55, 5, "hi"), (.545, 4, "none")):
        pl = pool(("r5hre", "real"), T, RK, "none", ex)
        for d, L in pl.items():
            for l in L:
                for key in ("all", l["b"][0], l["b"][2], l["b"][1], "rank%d" % l["rl"]):
                    a = acc[(f"qualified T{T} RK{RK} excl-{ex}", key)]; a[0] += 1; a[1] += l["void"]
    for k, (n, v) in sorted(acc.items()):
        if n >= 100: tee(f"R6|VOIDRATE {k[0]} {k[1]}: legs {n} void {100*v/n:.2f}%")
    # monthly void rate of the board (graded-lag check)
    mo = collections.defaultdict(lambda: [0, 0])
    for l in A["legs"]:
        if l["rk"] <= 7 and l["d"] >= WF0: a = mo[(l["d"].year, l["d"].month)]; a[0] += 1; a[1] += l["void"]
    tee("R6|VOIDMONTH " + ", ".join(f"{k[0]}-{k[1]:02d}:{100*v[1]/v[0]:.1f}%" for k, v in sorted(mo.items())))


# ------------------------------------------------------------------ DEC: why does the realistic evaluator differ from r5?
def stage_DEC():
    rms = os.environ.get("RM", "r5hre,builder,clean_d,clean_e").split(","); build_datasets(rms, ["real", "graded", "graded_nofb"]); cfgs = []
    base = {"d1 2Px3+4Fx3 chain T.55 sr RK5": ("chain", [S_(2, "P", 3, .55, 5, "sr"), S_(4, "F", 3, .55, 5, "sr")]),
            "d2 4Fx1+2Px2 chain T.55 sr RK3": ("chain", [S_(4, "F", 1, .55, 3, "sr"), S_(2, "P", 2, .55, 3, "sr")]),
            "d3 2Px2+4Fx1 indep T.55 sr reg+lo": ("indep", [S_(2, "P", 2, .55, 5, "sr", "none", "hi"), S_(4, "F", 1, .55, 3, "sr", "none", "hi")]),
            "d4 4Fx3 T.55 sr RK3": ("indep", [S_(4, "F", 3, .55, 3, "sr")]),
            "d5 4Fx3 T.545 RK4 ev b2 (v35)": ("indep", [S_(4, "F", 3, .545, 4, "ev", "b2")]),
            "d6 4Fx3 T.55 RK3 ev": ("indep", [S_(4, "F", 3, .55, 3, "ev")]),
            "d7 2Px3 T.55 RK5 sr": ("indep", [S_(2, "P", 3, .55, 5, "sr")])}
    for rm in rms:
        for lab, (mode, sets) in base.items():
            for vd in ("none", "iid", "real", "none_nofb", "iid_nofb"): cfgs.append(mk(f"{lab}|{rm}|{vd}", rm, vd, mode, sets))
    res = par(cfgs); acc = collections.defaultdict(list)
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        p, s = tot(r); lab, rm, vd = c["name"].split("|"); v = line("DEC", c["name"], p, s)
        if v: acc[(rm, vd)].append(v["roi"])
    for k, L in sorted(acc.items()): tee(f"R6|DECMEAN rank-mode {k[0]} universe {k[1]}: mean ROI over 7 reference sets {np.mean(L):+.1f} (n={len(L)})")


def main():
    global RAW
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = load_team(conn); TEAM["ex"], TEAM["per"] = ex, per
    RAW, nv = load_raw(conn); tee(f"R6|{STAGE} loaded raw {len(RAW)} legs of which {nv} void (board legs, same line, no graded row, no game-log row) in {time.time()-t0:.0f}s DEND {DEND}")
    {"SANITY": stage_sanity, "G": stage_G, "X": stage_X, "T": stage_T, "M": stage_M, "V": stage_V, "DEC": stage_DEC}[STAGE]()
    tee(f"R6|DONE {STAGE} {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
