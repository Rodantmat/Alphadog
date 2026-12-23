#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 17 (front: slip strategy and structure), 2026-12-22.
Imports research_structure_r16 (-> r15 -> ... r6): same evaluator, legs_graded UNION legs_graded_live (DEND env), monthly as-of qualification (n>=60), void-aware pricing, deflation (8 pts), 7-day block paired CIs.
Stages (env STG17, default ALL): POS (task 1 nested position admission vs count caps), GMUL (task 2 gate as stake multiplier, nested), TIER (task 3 stake tiers by as-of quality, 6-30 slips/day, 1.5u cap),
 FRONTIER (task 4 low-frustration frontier by ROI band; needs POS/GMUL/TIER to run in the same process, so ALL), FWD (task 5 forward accrual of frozen sets since the freeze).
Env: STG17 RUN17 PROCS DEND FREEZE. Writes only nba_research.x_structure_r17_lines / x_structure_r17_cells / x_structure_r17_series."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r16 as X
R15 = X.R15; R14 = X.R14; R13 = X.R13; R12 = X.R12; R11 = X.R11; R10 = X.R10; R9 = X.R9; R8 = X.R8; R7 = X.R7; R6 = X.R6; B13 = X.B13
S_, mk8 = X.S_, X.mk8; M = X.M; fx = X.fx; arr_w = X.arr_w; cap_select = X.cap_select; neff_cap = X.neff_cap; PW = X.PW; WSCH = X.WSCH
evm = X.evm; drought_is = X.drought_is; fl = X.fl; daily_stats = X.daily_stats; nested = X.nested; eval_mask = X.eval_mask
RUN = os.environ.get("RUN17", "r17"); STG = os.environ.get("STG17", "ALL"); FREEZE = dt.date.fromisoformat(os.environ.get("FREEZE", "2026-12-22")); NAN = float("nan")
_wc = [None]


def tee(*a):
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc[0] is None:
            _wc[0] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc[0].execute("create table if not exists nba_research.x_structure_r17_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc[0].execute("insert into nba_research.x_structure_r17_lines(run,stage,line) values (%s,%s,%s)", (RUN, STG, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r17_cells(run text, stage text, name text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r17_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN, stage, name, r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s, n=None):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r17_series(run text, name text, d date, profit double precision, staked double precision, n double precision)")
        c.execute("delete from nba_research.x_structure_r17_series where run=%s and name=%s", (RUN, name))
        nn = n if n is not None else s
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r17_series values (%s,%s,%s,%s,%s,%s)", [(RUN, name, d, float(a), float(b), float(z)) for d, a, b, z in zip(R6.GDAYS, p, s, nn) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (X, R15, R14, B13, R13, R12, R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (X, R15, R14, R13, R12, R11, R10, R9, R8, R7): m_.save_series = save_series
X.save_cell = save_cell; R13.save_cell = save_cell; R14.save_cell = save_cell; R15.save_cell = save_cell
R11.save_cell = lambda *a, **k: None

CTX = {}; CAND = []
K_SHR = 50.0
BK = [(1, 3), (4, 6), (7, 9), (10, 12), (13, 15), (16, 20), (21, 30), (31, 999)]


def bk(pos):
    for i, (a, b) in enumerate(BK):
        if a <= pos <= b: return i
    return len(BK) - 1


# ------------------------------------------------------------------ setup
def setup():
    rawu, rawp = R12.prep(True, False); R12.finish_prep()
    ds = "ud_rank"; nonpo = M["nonpo"]; G = R6.GDAYS
    X.TR, X.TRV = X.build_tr(rawu)
    byn, slips, order, fixed = X.build_port16(ds); av = set(order)
    em = eval_mask(nonpo, G)
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    p0e, s0e, n0e = evm(p0, s0, n0, em)
    CTX.update(dict(rawu=rawu, rawp=rawp, ds=ds, nonpo=nonpo, G=G, byn=byn, slips=slips, order=order, fixed=fixed, av=av, em=em, p0e=p0e, s0e=s0e, n0e=n0e, p0=p0, s0=s0, n0=n0, kept0=kept0))
    ned = int(em.sum())
    tee(f"R17|SETUP data to {G[-1]} (DEND {R6.DEND}); regular days {int(nonpo.sum())}, eval days {ned} (25/26 {int((em & M['H1']).sum())}, 26/27 {int((em & M['H2']).sum())}, HO {int((em & M['HO']).sum())}); sources {len(order)}")
    for x in slips: x["mo"] = G[x["di"]].year * 12 + G[x["di"]].month


def uscale(pe, se):
    em = CTX["em"]; p0e, s0e = CTX["p0e"], CTX["s0e"]; bm = em & (se > 0); bmk = em & (s0e > 0)
    if bm.sum() < 10: return NAN
    a = .3 * p0e[bmk].std() / max(pe[bm].std(), 1e-9)
    ms = [mk for mk in (M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20]
    b = min([.3 * p0e[bmk & mk].std() / max(pe[bm & mk].std(), 1e-9) for mk in ms] or [a])
    ms2 = [mk for mk in (em, M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20]
    c = min([.3 * abs(np.percentile(p0e[bmk & mk], 5)) / max(abs(np.percentile(pe[bm & mk], 5)), 1e-9) for mk in ms2] or [a])
    return min(a, b, c)


def mkrow(label, p, s, n, stage, cand=True, nested_=False, ref=None, ref2=None, extra="", pcap=1.5, u_fix=None):
    """evaluate on eval days; SAFE core unit u = min(SD/tail parity vs live primary at .3u, pcap/p95 daily stake per unit) -> profit/day, stake, DD in actual units. returns dict"""
    em = CTX["em"]; pe, se, ne = evm(p, s, n, em); r = R13.full(pe, se, label, stage, n=ne, save=False)
    if r is None: tee(f"R17|{stage} {label}: too few slips"); return None
    bm = em & (se > 0); us = uscale(pe, se); p95 = float(np.percentile(se[bm], 95)); u = min(us, pcap / p95) if us == us else NAN
    if u_fix is not None: u = u_fix
    st = u * se[bm]; ned = int(em.sum()); pday = float(u * pe[em].sum() / ned); dr = drought_is(pe, se); mst = float(se[bm].mean())
    r["drought"] = dr
    pl = ""
    if ref is not None: pl += " | " + R13.pair("vs " + ref[0], ref[1], ref[2], pe, se)
    if ref2 is not None: pl += " | " + R13.pair("vs " + ref2[0], ref2[1], ref2[2], pe, se)
    tee(f"R17|{stage} {label}: spd {r['spd']:.2f} slips {r['nsl']} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) boot90 [{fx(r['lo'])},{fx(r['hi'])}] 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} (n {r['ho_n']}) | lose {r['lose']:.0f}% run {r['run']} drought {dr}d dd1u {r['dd']:.1f}u"
        f" | core unit {u:.3f}u (SD/tail {us:.3f}) daily stake mean {st.mean():.2f} p95 {np.percentile(st,95):.2f} max {st.max():.2f}u | profit/day {pday:+.3f}u dd {u*r['dd']:.1f}u | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'}{pl}{extra}")
    save_cell(stage, label, r, json.dumps(dict(u=u, pday=pday, stake_mean=float(st.mean()), stake_p95=float(np.percentile(st, 95)))))
    d = dict(label=label, p=pe, s=se, n=ne, r=r, u=u, pday=pday, nested=nested_, stage=stage, ddn=r["dd"] / max(mst, 1e-9), stake_mean=float(st.mean()), dd_u=float(u * r["dd"]))
    if cand: CAND.append(d)
    return d


def by_day(kept):
    byd = collections.defaultdict(list)
    for x in kept: byd[x["di"]].append(x)
    return byd


def month_tables(base, keyfn):
    """as-of tables: out[mo] = {key: [sum_pr, n, sum_w_pr, sum_w]} from slips of months strictly before mo (all regular days)"""
    bym = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0, 0.0, 0.0]))
    for x in base:
        a = bym[x["mo"]][keyfn(x)]; w = PW[x["set"]]; a[0] += x["pr"]; a[1] += 1; a[2] += w * x["pr"]; a[3] += w
    cum = collections.defaultdict(lambda: [0.0, 0, 0.0, 0.0]); out = {}
    for mo in sorted(bym):
        out[mo] = {k: list(v) for k, v in cum.items()}
        for k, v in bym[mo].items():
            c = cum[k]
            for i in range(4): c[i] += v[i]
    return out


def q_roi(a, k=K_SHR):
    return 100.0 * a[0] / (a[1] + k) if a else 0.0


def prepare_base(cap=(30, 24, 60)):
    slips = CTX["slips"]; nonpo = CTX["nonpo"]; av = CTX["av"]; order = CTX["order"]
    base = [x for x in cap_select(slips, set(order), cap) if nonpo[x["di"]]]
    byd = by_day(base)
    for di, L in byd.items():
        for j, x in enumerate(sorted(L, key=lambda z: (z["prio"], z["seq"]))): x["spos"] = j + 1
    st = month_tables(base, lambda x: x["set"])
    for x in base: x["qs"] = q_roi(st.get(x["mo"], {}).get(x["set"]))
    for di, L in byd.items():
        for j, x in enumerate(sorted(L, key=lambda z: (-z["qs"], z["prio"], z["seq"]))): x["apos"] = j + 1
    for rk in ("spos", "apos"):
        tb = month_tables(base, lambda x, rk=rk: bk(x[rk]))
        tc = month_tables(base, lambda x, rk=rk: (x["set"], bk(x[rk])))
        for x in base:
            x["tb_" + rk] = tb.get(x["mo"], {}); x["qc_" + rk] = q_roi(tc.get(x["mo"], {}).get((x["set"], bk(x[rk]))))
        CTX["TB_" + rk] = tb
    CTX["base"] = base; CTX["base_byd"] = byd
    tee(f"R17|BASE list cap {cap}: {len(base)} slips on {len(byd)} regular days, mean {len(base)/max(1,len(byd)):.1f}/day, max/day {max(len(L) for L in byd.values())}")
    return base


def bucket_roi_w(tab, b, kw=40.0):
    a = tab.get(b)
    return 100.0 * a[2] / (a[3] + kw) if a else 0.0


# ================================================================================ TASK 1: nested position admission
def stage_POS():
    base = CTX["base"]; wf0 = lambda x: PW[x["set"]]; p0e, s0e, n0e = CTX["p0e"], CTX["s0e"], CTX["n0e"]
    tee("R17|PREREG POS (frozen before any run): base list = all 16 UD sources, exposure caps (30,24,60), W0 stakes. Position = rank within day, STATIC (source priority, build sequence) or ASOF (sources re-ranked each month by shrunk as-of source ROI sum(pr)/(n+50), prior months only). Buckets of positions 1-3,4-6,7-9,10-12,13-15,16-20,21-30,31+. Admission of month m: bucket admitted iff as-of stake-weighted ROI of that bucket from months < m, shrunk sum(w pr)/(sum w + 40 stake units), exceeds thr in {0,4,8} points (8 = deflation); mode ANY (each admitted bucket) or PREFIX (buckets until the first rejected). Compared with explicit count caps N (first N by static / as-of rank) on the same eval days (month walk-forward, first month with >=40 prior regular days). Core unit = min(SD parity, worst-season SD parity, 5%-tail parity vs live primary at .3u, and p95 daily stake <= 1.5u). Profit/day = core unit x pnl per eval day.")
    ref = ("T.55 primary", p0e, s0e)
    out = {}
    for N in (6, 8, 10, 12, 15, 20, 30):
        kept = [x for x in base if x["spos"] <= N]; p, s, n = arr_w(kept, wf0); out[("cap", "spos", N)] = mkrow(f"COUNTCAP static N{N}", p, s, n, "POSCAP", ref=ref)
    for N in (6, 10, 15):
        kept = [x for x in base if x["apos"] <= N]; p, s, n = arr_w(kept, wf0); out[("cap", "apos", N)] = mkrow(f"COUNTCAP asof-rank N{N}", p, s, n, "POSCAP", ref=ref, ref2=("static N10", out[("cap", "spos", 10)]["p"], out[("cap", "spos", 10)]["s"]))
    n10 = out[("cap", "spos", 10)]; n15 = out[("cap", "spos", 15)]
    adm_log = {}
    for rk in ("spos", "apos"):
        for thr in (0.0, 4.0, 8.0):
            for mode in ("ANY", "PREFIX"):
                kept = []; mlog = collections.defaultdict(set)
                for x in base:
                    tb = x["tb_" + rk]; b = bk(x[rk]); ok = False
                    if mode == "ANY": ok = bucket_roi_w(tb, b) > thr
                    else: ok = all(bucket_roi_w(tb, j) > thr for j in range(b + 1))
                    if ok: kept.append(x)
                    # log which buckets admitted this month
                for mo in sorted(set(x["mo"] for x in base)):
                    xs = next(x for x in base if x["mo"] == mo); tb = xs["tb_" + rk]
                    adm = [j for j in range(len(BK)) if bucket_roi_w(tb, j) > thr] if mode == "ANY" else [j for j in range(len(BK)) if all(bucket_roi_w(tb, i) > thr for i in range(j + 1))]
                    mlog[mo] = adm
                lab = f"POSADMIT {rk} thr{thr:g} {mode}"; p, s, n = arr_w(kept, wf0)
                d = mkrow(lab, p, s, n, "POSADMIT", nested_=True, ref=ref, ref2=("static N10", n10["p"], n10["s"]))
                if d: out[(rk, thr, mode)] = d
                tee(f"R17|POSLOG {lab} admitted buckets by month (bucket idx -> positions {[f'{a}-{b}' for a,b in BK]}): " + " ".join(f"{(mo-1)//12}-{(mo-1)%12+1:02d}:{''.join(str(j) for j in adm_)}" for mo, adm_ in sorted(mlog.items())[-8:]))
    # placebo: random admitted-bucket set with the same expected count per month
    em = CTX["em"]; G = CTX["G"]; rng = np.random.default_rng(17)
    tee("R17|POSPLACEBO skipped (admission uses only as-of data; compare with count caps above)")
    # verdict table
    tee("R17|POSVERDICT best nested position rule vs count caps (profit/day at SAFE unit, same eval days): " + " ; ".join(f"{k}: ROI {fx(v['r']['roi'])} defl {fx(v['r']['defl'])} spd {v['r']['spd']:.1f} pday {v['pday']:+.3f}u" for k, v in sorted(out.items(), key=lambda kv: -kv[1]["pday"])[:6]))
    CTX["POS"] = out


# ================================================================================ TASK 3: stake tiers by as-of quality
def tier_w(kind, q):
    if kind == "A": return 1.0 if q >= 20 else (.6 if q >= 10 else (.3 if q >= 0 else .1))
    if kind == "A0": return 1.0 if q >= 20 else (.6 if q >= 10 else (.3 if q >= 0 else 0.0))
    if kind == "B": return float(np.clip(q / 25.0, 0.05, 1.0))
    if kind == "C": return 1.0 if q >= 15 else (.5 if q >= 5 else .2)
    raise ValueError


def cap_by_stake(kept, wf, scale, cap, posk):
    byd = by_day(kept); out = []
    for di, L in byd.items():
        used = 0.0
        for j, x in enumerate(sorted(L, key=lambda z: z[posk])):
            w = scale * wf(x)
            if w <= 0: continue
            if j == 0 or used + w <= cap + 1e-9: out.append(x); used += w
    return out


def stage_TIER():
    base = CTX["base"]; wf0 = lambda x: PW[x["set"]]; p0e, s0e = CTX["p0e"], CTX["s0e"]; ref = ("T.55 primary", p0e, s0e)
    tee("R17|PREREG TIER (frozen before any run): lists = first N slips per day, N in 6,10,15,20,30, by STATIC or ASOF rank. Stake tiers by as-of quality q = shrunk as-of ROI sum(pr)/(n+50) of the slip's (source, position bucket) cell from months before (rank type of the list): flat W0; A: q>=20 -> 1, 10-20 -> .6, 0-10 -> .3, <0 -> .1; A0 same with 0 under q<0 (drops); C: q>=15 1, 5-15 .5, else .2; B: clip(q/25,.05,1). Core unit = SAFE unit with p95 daily stake <= 1.5u, then the hard 1.5u/day cap is enforced by admission in rank order (first slip always) and the capped series is evaluated. Goal: profit/day vs N.")
    rows = {}
    for rk in ("spos", "apos"):
        for N in (6, 10, 15, 20, 30):
            L0 = [x for x in base if x[rk] <= N]
            for kind in ("W0", "A", "A0", "C", "B"):
                if kind == "W0": wf = wf0
                else: wf = lambda x, kind=kind, rk=rk: tier_w(kind, x["qc_" + rk]) * PW[x["set"]] ** 0  # tier replaces source weight
                L = [x for x in L0 if wf(x) > 0]; p, s, n = arr_w(L, wf); pe, se, ne = evm(p, s, n, CTX["em"]); bm = CTX["em"] & (se > 0)
                if bm.sum() < 20: continue
                us = uscale(pe, se); p95 = float(np.percentile(se[bm], 95)); u = min(us, 1.5 / p95)
                kc = cap_by_stake(L, wf, u, 1.5, rk); p2, s2, n2 = arr_w(kc, wf)
                lab = f"TIER {'static' if rk=='spos' else 'asof'} N{N} {kind}"; d = mkrow(lab, p2, s2, n2, "TIER", ref=ref, u_fix=u)
                if d: rows[(rk, N, kind)] = d
    for rk in ("spos", "apos"):
        for kind in ("W0", "A", "A0", "C", "B"):
            tee(f"R17|TIERPDAY {'static' if rk=='spos' else 'asof'} {kind}: profit/day by N (6/10/15/20/30): " + " ".join(f"N{N}:{rows[(rk,N,kind)]['pday']:+.3f}u(ROI {fx(rows[(rk,N,kind)]['r']['roi'])},defl {fx(rows[(rk,N,kind)]['r']['defl'])},mean stake {rows[(rk,N,kind)]['stake_mean']:.2f})" for N in (6, 10, 15, 20, 30) if (rk, N, kind) in rows))
    CTX["TIER"] = rows


# ================================================================================ TASK 2: gate as stake multiplier
GRID = [("m111", (1, 1, 1)), ("m1.25_1_1", (1.25, 1, 1)), ("m1.5_1_1", (1.5, 1, 1)), ("m1.5_.75_1", (1.5, .75, 1)), ("m1.5_.5_1", (1.5, .5, 1)), ("m2_.5_1", (2, .5, 1)), ("m1.5_.5_.75", (1.5, .5, .75)),
        ("m1.25_.75_1", (1.25, .75, 1)), ("m1_.5_1", (1, .5, 1)), ("m1_.5_.5", (1, .5, .5)), ("m2_.25_1", (2, .25, 1)), ("m1.5_.25_.75", (1.5, .25, .75)), ("m1_.75_1", (1, .75, 1)), ("m1_.25_.5", (1, .25, .5))]


def flags(x):
    d = CTX["G"][x["di"]]; t = [X.TR.get((l[0], l[1], l[2], d), NAN) for l in x["legs"]]
    gp = all(v >= .6 for v in t); gf = any(v < .6 for v in t); gn = any(v != v for v in t)
    return 0 if gp else (1 if gf else 2)   # 0 allpass, 1 hasfail, 2 nanonly


def stage_GMUL():
    nonpo = CTX["nonpo"]; slips = CTX["slips"]; em = CTX["em"]; p0e, s0e = CTX["p0e"], CTX["s0e"]; ref = ("T.55 primary", p0e, s0e)
    tee("R17|PREREG GMUL (frozen before any run): books = P4 k.5 W0 P6L5G12 (8 core+fill sources) and CORE4 (BD,HD,B57,H57 W0 k.5 P6L5G12). Slip gate flag from as-of tr10 (>=.6, >=6 prior days, same as R16): allpass / hasfail / nanonly. Stake multiplier by flag from a frozen 14-config grid; all slips kept (slip count preserved). Multipliers are normalised outcome-free so the total stake over eval days equals the ungated book (equal stake). Nested: config of month m chosen from regular days before m (rules ROI and LOWDD, R15 nested), eval days = R15 eval days. Paired vs the ungated book at equal stake.")
    wfW0 = lambda x: PW[x["set"]]
    books = []
    fullk = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]; p4k, _ = neff_cap(fullk, wfW0, .5); books.append(("P4 k.5", p4k))
    ck = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57"}, (6, 5, 12)) if nonpo[x["di"]]]; c4, _ = neff_cap(ck, wfW0, .5); books.append(("CORE4 k.5", c4))
    for bn, kept in books:
        for x in kept: x["gfl"] = flags(x)
        cnt = collections.Counter(x["gfl"] for x in kept)
        for fi, nm in enumerate(("allpass", "hasfail", "nanonly")):
            L = [x for x in kept if x["gfl"] == fi]
            if L: tee(f"R17|GFLAG {bn} {nm}: n {len(L)} ({100*len(L)/len(kept):.0f}%) ROI(1u) {fx(100*float(np.mean([x['pr'] for x in L])))} | 25/26 {fx(100*float(np.mean([x['pr'] for x in L if M['H1'][x['di']]] or [NAN])))} 26/27 {fx(100*float(np.mean([x['pr'] for x in L if M['H2'][x['di']]] or [NAN])))}")
        pb, sb, nb = arr_w(kept, wfW0); base_d = mkrow(f"GMUL {bn} ungated", pb, sb, nb, "GMUL", cand=True, ref=ref)
        evk = [x for x in kept if em[x["di"]]]; swm = sum(wfW0(x) for x in evk)
        SER = {}; mult = {}
        for gn_, (a, f, z) in GRID:
            mm = (a, f, z); norm = swm / sum(wfW0(x) * mm[x["gfl"]] for x in evk)
            wf = lambda x, mm=mm, norm=norm: wfW0(x) * mm[x["gfl"]] * norm
            p, s, n = arr_w(kept, wf); SER[gn_] = (p, s, n); mult[gn_] = norm
        keys = [g for g, _ in GRID]
        for gn_ in keys:
            if gn_ == "m111": continue
            p, s, n = SER[gn_]; mkrow(f"GMUL {bn} fixed {gn_} (norm {mult[gn_]:.2f})", p, s, n, "GMULFIX", cand=True, ref=("ungated same stake", base_d["p"], base_d["s"]))
        for rule in ("ROI", "LOWDD"):
            po, so, no, ch = nested(SER, keys, rule, em)
            d = mkrow(f"GMUL {bn} NESTED {rule}", po, so, no, "GMULNEST", cand=True, nested_=True, ref=("ungated same stake", base_d["p"], base_d["s"]), ref2=ref)
            tee(f"R17|GMULCHOICE {bn} {rule}: " + " ".join(f"{mo[0]%100}-{mo[1]:02d}:{k}" for mo, k in ch))
        # equal-stake pooled paired stats for the best fixed ROI (hindsight)
    tee("R17|GMUL done")


# ================================================================================ TASK 4: low frustration frontier
def stage_FRONTIER():
    slips = CTX["slips"]; nonpo = CTX["nonpo"]; em = CTX["em"]; wfW0 = lambda x: PW[x["set"]]
    # extra static grid (R15 P4/P5 books x caps x tiers x kappa), hindsight
    t0 = time.time(); k0 = len(CAND)
    for bn, srcs in R15.BOOKS:
        srcs = [k for k in srcs if k in CTX["av"]]
        for cn, cap in R15.CAPSN:
            kept = [x for x in cap_select(slips, set(srcs), cap) if nonpo[x["di"]]]
            for wn, W in WSCH.items():
                wf = lambda x, W=W: W[x["set"]]
                for kap in R15.KAPS:
                    k2, _ = neff_cap(kept, wf, kap); p, s, n = arr_w(k2, wf)
                    pe, se, ne = evm(p, s, n, em); r = R13.full(pe, se, "x", "FR", n=ne, save=False)
                    if r is None: continue
                    bm = em & (se > 0); mst = float(se[bm].mean()); us = uscale(pe, se); p95 = float(np.percentile(se[bm], 95)); u = min(us, 1.5 / p95); r["drought"] = drought_is(pe, se)
                    CAND.append(dict(label=f"GRID {bn} {cn} {wn} k{kap}", p=pe, s=se, n=ne, r=r, u=u, pday=float(u * pe[em].sum() / int(em.sum())), nested=False, stage="GRID", ddn=r["dd"] / max(mst, 1e-9), stake_mean=u * mst, dd_u=u * r["dd"]))
    tee(f"R17|FRONTGRID added {len(CAND)-k0} static R15 grid candidates in {time.time()-t0:.0f}s")
    # reference gated series (as-of gate rebuilt in this process)
    try:
        byn_g = X.gate_build(CTX["ds"], CTX["fixed"], (.6,), "a"); SER, _ = X.gate_series(byn_g, CTX["byn"], .6, "", nonpo, phis=(0.0, .25), kappas=(.3, .5))
        for k, nm in (((.6, 0.0, "Wa", .5), "GA Wa k.5"), ((.6, 0.0, "Wb", .3), "GA Wb k.3"), ((.6, .25, "Wa", .5), "GB25 Wa k.5")):
            if k in SER:
                p, s, n = SER[k]; CTX.setdefault("GATED", {})[nm] = (p, s, n); mkrow(f"REF gated {nm}", p, s, n, "FRONTREF", cand=True)
    except Exception as e: tee("R17|FRONT gate rebuild failed", repr(e))
    ncand = len(CAND); tee(f"R17|PREREG FRONTIER (frozen before any run): candidates = every config evaluated in this run on the R15 eval days ({ncand}: position-admission (nested), tiers, gate multipliers (fixed + nested), R15 P4/P5 static grid, gated references). Frustration metrics on eval days: losing-day share, longest losing-day run, longest drought (in-season days), max DD per 1u of mean daily stake (ddn; scale-free). Band filter: deflated ROI >= 15/20/25, positive in 25/26 and 26/27, >= 250 slips. Within a band report the minimum of each frustration metric and the Pareto set on (lose%, drought, ddn). Multiplicity warning: {ncand} candidates, hindsight selection except entries marked [nested].")
    for band in (15, 20, 25):
        cs = [c for c in CAND if c["r"]["defl"] >= band and c["r"]["h1"] > 0 and c["r"]["h2"] > 0 and c["r"]["nsl"] >= 250]
        tee(f"R17|FRONTBAND defl>={band}: {len(cs)} of {len(CAND)} candidates qualify ({sum(1 for c in cs if c['nested'])} nested)")
        if not cs:
            top = sorted(CAND, key=lambda c: -c["r"]["defl"])[:3]
            tee(f"R17|FRONTBAND defl>={band}: NONE; top defl: " + " ; ".join(f"{c['label']} defl {fx(c['r']['defl'])} h1 {fx(c['r']['h1'])} h2 {fx(c['r']['h2'])} nsl {c['r']['nsl']}" for c in top)); continue
        def desc(c): r = c["r"]; return f"{c['label']}{' [nested]' if c['nested'] else ''}: spd {r['spd']:.1f} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} | lose {r['lose']:.0f}% run {r['run']} drought {r['drought']}d ddn {c['ddn']:.1f}u per 1u mean stake | core unit {c['u']:.3f}u dd {c['dd_u']:.1f}u profit/day {c['pday']:+.3f}u"
        for nm, key in (("min lose%", lambda c: (c["r"]["lose"], c["r"]["run"])), ("min run", lambda c: (c["r"]["run"], c["r"]["lose"])), ("min drought", lambda c: (c["r"]["drought"], c["r"]["lose"])), ("min ddn", lambda c: (c["ddn"], c["r"]["lose"])), ("max profit/day", lambda c: -c["pday"])):
            tee(f"R17|FRONTMIN band {band} {nm}: " + desc(min(cs, key=key)))
        pf = []
        for c in cs:
            a = (c["r"]["lose"], c["r"]["drought"], c["ddn"])
            if not any((o["r"]["lose"] <= a[0] and o["r"]["drought"] <= a[1] and o["ddn"] <= a[2]) and (o["r"]["lose"], o["r"]["drought"], o["ddn"]) != a for o in cs): pf.append(c)
        for c in sorted(pf, key=lambda c: c["r"]["lose"])[:8]: tee(f"R17|FRONTPARETO band {band}: " + desc(c))
    CTX["NCAND"] = ncand


# ================================================================================ TASK 5: forward accrual
TH = {  # PASS ROI, FAIL ROI, DD alarm (u), run alarm  per checkpoint (SPEC_STRUCTURE_R16_FORWARD)
    "T.55 primary": {100: (29.4, -19.9, 9.2, 8), 200: (19.7, -11.9, 12.2, 9), 300: (17.2, -7.1, 14.4, 9)},
    "P4 k.5": {100: (30.1, -11.5, 7.2, 7), 200: (21.9, -3.3, 9.2, 8), 300: (16.7, .5, 10.1, 8)},
    "P5 W2 k.3": {100: (27.3, -12.2, 4.4, 7), 200: (19.4, -3.1, 5.6, 8), 300: (15.5, .4, 6.2, 9)},
    "N_emp<=3.0 wide": {100: (40.9, -28.3, 6.2, 8), 200: (28.4, -14.4, 8.1, 9), 300: (24.1, -8.0, 9.3, 10)},
    "gated GA Wa k.5": {100: (43.7, -22.5, 8.0, 6), 200: (31.9, -10.9, 10.5, 6), 300: (26.0, -5.9, 12.3, 7)},
    "gated GA Wb k.3": {100: (27.5, -9.6, 11.9, 10), 200: (20.1, -.6, 15.2, 12), 300: (16.7, 1.9, 17.2, 12)},
    "PP core": {100: (42.4, -37.4, 2.6, 13), 200: (28.9, -22.0, 3.6, 16), 300: (23.1, -17.2, 4.2, 17)}}
UNIT = {"T.55 primary": .300, "P4 k.5": .289, "P5 W2 k.3": .195, "N_emp<=3.0 wide": .200, "gated GA Wa k.5": .300, "gated GA Wb k.3": .514, "PP core": .100}


def seg_stats(p, s, n, mask):
    bm = mask & (s > 0); ns = int(n[mask].sum())
    if bm.sum() == 0: return dict(ns=0, days=0)
    pp = p[mask].sum(); ss = s[mask].sum(); cum = np.cumsum(np.where(mask, p, 0.0)); dd = float(np.max(np.maximum.accumulate(np.maximum(cum, 0)) - cum))
    idx = np.where(bm)[0]; run = best = 0
    for i in idx:
        run = run + 1 if p[i] < 0 else 0; best = max(best, run)
    return dict(ns=ns, days=int(bm.sum()), roi=100 * pp / max(ss, 1e-9), lose=100 * float(((p < 0) & bm).sum()) / bm.sum(), run=best, dd=dd)


def stage_FWD():
    slips = CTX["slips"]; nonpo = CTX["nonpo"]; em = CTX["em"]; G = CTX["G"]; wfW0 = lambda x: PW[x["set"]]; ds = CTX["ds"]
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        a = c.execute("select count(*), count(distinct game_date), max(game_date) from nba_research.legs_graded_live where game_date >= %s", (FREEZE,)).fetchone()
        b = c.execute("select max(game_date) from nba_research.legs_graded_live").fetchone(); c.close()
        tee(f"R17|FWDDATA freeze {FREEZE}: legs_graded_live rows on/after freeze {a[0]} (days {a[1]}); latest graded day in legs_graded_live {b[0]}; evaluator last day {G[-1]} (DEND {R6.DEND})")
    except Exception as e: tee("R17|FWDDATA query failed", repr(e))
    tee("R17|PREREG FWD (frozen before any run): rebuild every R16 SPEC set with the frozen R16 recipes in this process (no re-tuning): T.55 primary P3L2G6; P4 k.5 W0 P6L5G12; P5 W2 k.3 P6L5G12; N_emp<=3.0 wide P12L10G24 (R15 realised rho); gated GA Wa k.5 / Wb k.3 (tr10>=.6 as-of); PP core P6L5G12. Score on (a) forward days = regular days >= freeze date, (b) clean-ness windows for context: HO 12-10..12-21 and last 30 data days (both overlap the hindsight selection, NOT forward). Compare with SPEC pass/fail thresholds at 100/200/300 slips; before 100 slips the status is CONTINUE; DD alarm in actual units at the set's core unit.")
    fk = [x for x in cap_select(slips, set(CTX["order"]), (6, 5, 12)) if nonpo[x["di"]]]
    SETS = collections.OrderedDict()
    SETS["T.55 primary"] = arr_w(CTX["kept0"])
    fullk = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]; p4k, _ = neff_cap(fullk, wfW0, .5); SETS["P4 k.5"] = arr_w(p4k, wfW0)
    W2 = WSCH["W2"]; wf2 = lambda x: W2[x["set"]]; k2, _ = neff_cap(fk, wf2, .3); SETS["P5 W2 k.3"] = arr_w(k2, wf2)
    poolk = [x for x in cap_select(slips, set(CTX["order"]), (12, 10, 24)) if nonpo[x["di"]]]; rt, v = R15.pair_corr_table(poolk); rho = {c_: rt[c_][0] for c_ in rt}
    nk, ne, rk = R15.risk_cap(poolk, wfW0, rho, "N", 3.0); SETS["N_emp<=3.0 wide"] = arr_w(nk, wfW0)
    G_ = CTX.get("GATED")
    if G_ is None:
        byn_g = X.gate_build(ds, CTX["fixed"], (.6,), "a"); SER, _ = X.gate_series(byn_g, CTX["byn"], .6, "", nonpo, phis=(0.0,), kappas=(.3, .5))
        G_ = {"GA Wa k.5": SER[(.6, 0.0, "Wa", .5)], "GA Wb k.3": SER[(.6, 0.0, "Wb", .3)]}
    SETS["gated GA Wa k.5"] = G_["GA Wa k.5"]; SETS["gated GA Wb k.3"] = G_["GA Wb k.3"]
    try:
        CPP = collections.OrderedDict([("PP4F59", (4, "F", 3, .59, 5, 1.0)), ("PP4F57", (4, "F", 3, .57, 5, .5)), ("PP5F57", (5, "F", 3, .57, 5, .5)), ("PP5F59", (5, "F", 3, .59, 5, .5))])
        ALL = collections.OrderedDict((k, ("pp_excl", [S_(sz, kd, n_, T, RK, "hre", "b2", "none")], "chain", "PP")) for k, (sz, kd, n_, T, RK, w) in CPP.items())
        res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in ALL]); bn2 = {c_["name"]: r_ for c_, r_ in res}; W = {k: v_[5] for k, v_ in CPP.items()}
        srcs = [k for k in CPP if k in bn2]; slp = R14.collect2(bn2, {k: ALL[k] for k in srcs}, srcs, R14.pr_scale("PP", 1.0)); kept = [x for x in cap_select(slp, set(srcs), (6, 5, 12)) if nonpo[x["di"]]]
        SETS["PP core"] = arr_w(kept, lambda x: W[x["set"]])
    except Exception as e: tee("R17|FWD PP core build failed", repr(e))
    fwd = np.array([d >= FREEZE for d in G]) & nonpo; ho = M["HO"] & nonpo; last30 = np.zeros(len(G), bool); last30[-30:] = True; last30 &= nonpo
    tee(f"R17|FWDWINDOWS forward days (>= {FREEZE}, regular): {int(fwd.sum())}; HO days {int(ho.sum())}; last-30 data days {int(last30.sum())} ({G[-30]}..{G[-1]})")
    pp0 = SETS["T.55 primary"]
    for nm, (p, s, n) in SETS.items():
        u = UNIT[nm]; th = TH[nm]
        for wn, mk in (("FORWARD since freeze", fwd), ("HO 12-10..12-21 (hindsight-visible)", ho), ("last 30 data days (hindsight-visible)", last30)):
            st = seg_stats(p, s, n, mk)
            if st["ns"] == 0: tee(f"R17|FWDROW {nm} | {wn}: n 0 slips, 0 graded days -> status NO DATA (0/100 to first checkpoint)"); continue
            stat = "CONTINUE (below 100 slips)"
            for N in (300, 200, 100):
                if st["ns"] >= N:
                    pa, fa, dda, ra = th[N]
                    stat = f"checkpoint {N}: " + ("PASS-ROI" if st["roi"] >= pa else ("FAIL-ROI" if st["roi"] < fa else "CONTINUE")) + (" | DD ALARM" if st["dd"] * u > dda else "") + (" | RUN ALARM" if st["run"] >= ra else "") + f" (PASS>={pa:+.1f}, FAIL<{fa:+.1f}, DD alarm {dda}u, run alarm {ra})"; break
            pl = ""
            if nm != "T.55 primary" and wn != "FORWARD since freeze": pl = " | " + R13.pair("vs primary same days", evm(*pp0, mk)[0], evm(*pp0, mk)[1], p * mk, s * mk)
            tee(f"R17|FWDROW {nm} | {wn}: n {st['ns']} slips, {st['days']} bet days, ROI {st['roi']:+.1f}% (defl {st['roi']-8:+.1f}), losing days {st['lose']:.0f}%, longest losing run {st['run']}, DD {st['dd']:.1f}u at 1u -> {st['dd']*u:.2f}u at core unit {u}u | {stat}{pl}")
    tee("R17|FWD done")


STAGES = {"POS": [stage_POS], "TIER": [stage_TIER], "GMUL": [stage_GMUL], "FRONTIER": [stage_POS, stage_TIER, stage_GMUL, stage_FRONTIER], "FWD": [stage_FWD],
          "ALL": [stage_POS, stage_TIER, stage_GMUL, stage_FRONTIER, stage_FWD]}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R17|START stage {STG} run {RUN} DEND {R6.DEND} freeze {FREEZE} procs {R8.PROCS}")
    setup()
    if STG != "FWD": prepare_base()
    for f in STAGES[STG]:
        t1 = time.time(); f(); tee(f"R17|STAGEDONE {f.__name__} in {time.time()-t1:.0f}s")
    tee(f"R17|DONE stage {STG} in {time.time()-t0:.0f}s")
