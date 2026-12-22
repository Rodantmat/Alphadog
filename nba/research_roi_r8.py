#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 8 (front: internal data analysis / ROI finding), 2026-12-22.
Builds on research_roi_r7.py / research_roi_r6.py / research_structure_r6.py (exact v3.5 replay, r5hre rank, strict monthly walk-forward qualification n>=60,
REAL void evaluator, placeable-only universe, postseason skipped). Output table nba_research.x_roi_r8_lines (read-only otherwise).
Data: nba_research.legs_graded UNION nba_research.legs_graded_live (history to DEND, default 2026-12-21). IN-SAMPLE = days <= 2026-12-12 (the r7 window),
HOLDOUT = days >= 2026-12-13 (never seen by any r7 selection; monthly calibration/qualification snapshots are as of Dec 1, so nothing is re-fitted inside the holdout).
MODE:
  T1  task 1: hier k in {50,100,150,300} x {no drop, fixed Over drop, as-of drop rules (scope side|fam x side|fam x side x line-bucket; window all|120d; thresholds)}; placebos (same-count random veto)
  T2  task 2: frozen sets C/D/E/F/G (+controls A/B) exactly as r7, in-sample vs holdout separately, per-day holdout table
  T3  task 3 + 5: exposure caps (leg-reuse budget/day, team/game/game-side/family-side daily totals), ROI vs slips/day, risk (losing days, runs, DD, bootstrap p95), stake table
  T4  task 4a/b/c: Under-only by family x line bucket, static family/bucket drops, UD Power vs Flex (Under-only), cross-app leg tables (UD/PP/Sleeper/Fliff, real graded rows)
  T4PP task 4: PP Power vs Flex Under-only
Env: MODE POS PLACE RUN PROCS NPLC B DEND KEYSET FILT8 ASOF STRUCTS8 TS3 RKS3 CAPS3 NS3"""
import os, sys, math, collections, datetime as dt, time, bisect
import numpy as np, psycopg
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r4 as R4
import research_structure_r6 as S
import research_roi_r6 as R6
import research_roi_r7 as R7

E = os.environ.get; D = dt.date.fromisoformat
MODE = E("MODE", "T1"); RUN = E("RUN", "r8"); PROCS = int(E("PROCS", "4")); NPLC = int(E("NPLC", "20")); BOOT = int(E("B", "3000")); POS = R6.POS; PLACE = R6.PLACE
WF0 = R.WF0; SPLIT = R.SPLIT; HOLD0 = D("2026-12-13"); VOIDP = R.VOID
FAMS = R7.FAMS; FIX = R7.FIX; FAM = R6.FAM; LTC = R7.LTC
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r8_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r8_lines(run,mode,line) values (%s,%s,%s)", (RUN + ("_po" if POS else "") + ("" if PLACE else "_np"), MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


# route every imported module's tee into the r8 table
for _m in (R7, R6, S): _m.tee = tee
R7.MODE = MODE; R6.MODE = MODE; R7.PROCS = PROCS
PN8 = ["cal", "hier50", "hier100", "hier", "hier300"]; HKS = {"hier50": 50.0, "hier100": 100.0, "hier": 150.0, "hier300": 300.0}
R7.PN = PN8


# ================================================================== data loader: legs_graded UNION legs_graded_live (graded rows + live voids)
def load_all8(conn):
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    FL = {}
    for d, p, bm, l, pr, h in conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx from nba_market.ud_line_flags) t
        where fetched_at=mx group by 1,2,3,4"""): FL[(d, R6.norm(p), bm, round(float(l), 2))] = bool(pr or h)
    cols = "game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line"
    g = conn.execute(f"select {cols} from nba_research.legs_graded where app='underdog' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null", (S.DEND,)).fetchall()
    gl = conn.execute(f"select {cols} from nba_research.legs_graded_live where app='underdog' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null and not coalesce(voided,false)", (S.DEND,)).fetchall()
    vl = conn.execute(f"select {cols} from nba_research.legs_graded_live where app='underdog' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and mult is not null and coalesce(voided,false)", (S.DEND,)).fetchall()
    v = conn.execute("""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi, b.line from nba_score.board_roi b
        where b.app='underdog' and b.game_date>=date '2025-07-01' and b.game_date<=%s and b.hit_rate_est is not null and b.mult is not null
          and not exists (select 1 from nba_research.legs_graded lg where lg.app='underdog' and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_research.legs_graded_live lg where lg.app='underdog' and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line, b.built_at desc""", (S.DEND,)).fetchall()
    raw = []; lines = []; nfl = 0

    def keep(d, pid, prop, ln):
        nonlocal nfl
        if not POS and S.PO0 <= d <= S.PO1: return False
        if PLACE and ln is not None and d >= D("2026-10-20"):
            bm = R6.PROP2MKT.get(prop); nm = names.get(pid)
            if bm and nm is not None and FL.get((d, R6.norm(nm), bm, round(float(ln), 2))):
                nfl += 1; return False
        return True
    seen = set()
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in list(g) + list(gl):
        if not keep(d, pid, p, ln): continue
        raw.append((d, s, p, lt, float(w), float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False)); lines.append(None if ln is None else float(ln))
    nv = 0
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in vl:
        if not keep(d, pid, p, ln): continue
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); lines.append(None if ln is None else float(ln)); nv += 1
    for d, s, p, lt, m, h, hd, pid, rf, sr, ln in v:
        if not keep(d, pid, p, ln): continue
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); lines.append(None if ln is None else float(ln)); nv += 1
    return raw, lines, nv, nfl


# ================================================================== calibration family (cal + hier k in 50/100/150/300), fitted on graded rows strictly before each month
def attach_cal8(raw, lines, legs):
    t0 = time.time(); gi = [i for i, r in enumerate(raw) if not r[11]]; N = len(gi)
    d_ = np.array([raw[i][0].toordinal() for i in gi]); side = np.array([1 if raw[i][1] == "Under" else 0 for i in gi]); prop = [raw[i][2] for i in gi]
    lt = np.array([LTC.get(raw[i][3], 0) for i in gi]); won = np.array([raw[i][4] for i in gi], float); hre = np.array([raw[i][6] for i in gi], float)
    ln = np.array([np.nan if lines[i] is None else lines[i] for i in gi], float); fam = np.array([FIX[FAM.get(p, "oth")] for p in prop]); pu = sorted(set(prop)); pix = {p: i for i, p in enumerate(pu)}; pc = np.array([pix[p] for p in prop])
    q = {}; pre = d_ < WF0.toordinal()
    for p in pu:
        m = pre & (pc == pix[p]) & ~np.isnan(ln)
        if m.sum() >= 200: q[p] = (np.quantile(ln[m], 1 / 3), np.quantile(ln[m], 2 / 3))

    def lbucket(props, lnv):
        out = np.ones(len(props), int)
        for i, (p, l) in enumerate(zip(props, lnv)):
            if p in q and not np.isnan(l): out[i] = 0 if l <= q[p][0] else (2 if l > q[p][1] else 1)
        return out
    lb = lbucket(prop, ln)
    LM = {}
    for r, l_ in zip(raw, lines):
        k = (r[0], r[8], r[2], r[1], r[3])
        if l_ is not None and (k not in LM or l_ < LM[k]): LM[k] = l_
    L = [l for l in legs if l["d"] >= WF0]; nL = len(L)
    lprop = [l["b"][1] for l in L]; lside = np.array([1 if l["b"][0] == "Under" else 0 for l in L]); llt = np.array([LTC.get(l["b"][2], 0) for l in L])
    lh = np.array([l["hre"] for l in L], float); lfam = np.array([FIX[FAM.get(p, "oth")] for p in lprop])
    lln = np.array([LM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in L], float); llb = lbucket(lprop, lln); ld = np.array([l["d"].toordinal() for l in L])
    NC = 7 * 2 * 3 * 3; cell = lambda f, s, t_, b_: ((f * 2 + s) * 3 + t_) * 3 + b_
    out = {k: np.array([l["hre"] for l in L], float) for k in PN8}
    months = sorted(set((l["d"].year, l["d"].month) for l in L))
    for (y, m) in months:
        st = dt.date(y, m, 1).toordinal(); tr = d_ < st; li = np.where((ld >= st) & (ld < dt.date(y + (m == 12), m % 12 + 1, 1).toordinal()))[0]
        if len(li) == 0: continue
        p1_tr = hre[tr].copy(); p1_L = lh[li].copy(); trix = np.where(tr)[0]
        for f in range(7):
            for s in (0, 1):
                mt = tr & (fam == f) & (side == s)
                if mt.sum() < 500: continue
                xs, ys = R6.fit_iso(hre[mt], won[mt]); pos = np.searchsorted(trix, np.where(mt)[0]); p1_tr[pos] = np.clip(np.interp(hre[mt], xs, ys), .02, .98)
                ml = (lfam[li] == f) & (lside[li] == s)
                if ml.any(): p1_L[ml] = np.clip(np.interp(lh[li][ml], xs, ys), .02, .98)
        res = won[tr] - p1_tr
        ft, st_, ltt, lbt = fam[tr], side[tr], lt[tr], lb[tr]
        ca_tr = (ft * 2 + st_) * 3 + ltt; ca_L = (lfam[li] * 2 + lside[li]) * 3 + llt[li]
        cc_tr = cell(ft, st_, ltt, lbt); cc_L = cell(lfam[li], lside[li], llt[li], llb[li])
        out["cal"][li] = p1_L
        n_a = np.bincount(ca_tr, minlength=42).astype(float); s_a = np.bincount(ca_tr, weights=res, minlength=42); n_c = np.bincount(cc_tr, minlength=NC).astype(float)
        for name, k in HKS.items():
            da_c = s_a / (n_a + k); r2 = res - da_c[ca_tr]; s_c = np.bincount(cc_tr, weights=r2, minlength=NC)
            out[name][li] = p1_L + da_c[ca_L] + (s_c / (n_c + k))[cc_L]
    for k in out: out[k] = np.clip(out[k], .02, .98)
    for j, l in enumerate(L):
        for k in out: l["p_" + k] = float(out[k][j])
        l["cal"] = l["p_cal"]; l["fam"] = FIX[FAM.get(l["b"][1], "oth")]; l["sd"] = 1 if l["b"][0] == "Under" else 0; l["lb"] = int(llb[j]); l["line"] = None if np.isnan(lln[j]) else float(lln[j])
    for l in legs:
        if l["d"] < WF0:
            for k in PN8: l["p_" + k] = l["hre"]
            l["cal"] = l["hre"]; l["fam"] = FIX[FAM.get(l["b"][1], "oth")]; l["sd"] = 1 if l["b"][0] == "Under" else 0; l["lb"] = 1; l["line"] = None
    tee(f"{MODE}|calibration family attached for {nL} legs, {len(months)} monthly fits, {N} graded rows in {time.time()-t0:.0f}s")


def setup():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per
    raw, lines, nv, nfl = load_all8(conn); S.RAW = raw
    tee(f"{MODE}|loaded {len(raw)} UD legs ({nv} void), placeable filter dropped {nfl}, postseason {'IN' if POS else 'OUT'}, placeable-only {PLACE}, DEND {S.DEND}, holdout from {HOLD0} in {time.time()-t0:.0f}s")
    S.build_datasets(["r5hre"], ["real"]); legs = S.DS[R7.UDK]["legs"]; tee(f"{MODE}|dataset legs {len(legs)} days {len(S.GDAYS)} {S.GDAYS[0]}..{S.GDAYS[-1]}; holdout days {sum(1 for d in S.GDAYS if d >= HOLD0)}")
    R7.load_game(conn); R7.attach_game(legs); attach_cal8(raw, lines, legs)
    return conn


# ================================================================== metrics helpers (in-sample / holdout split)
def dmasks():
    Dd = S.GDAYS; ho = np.array([d >= HOLD0 for d in Dd]); return ho, ~ho, np.array([d < SPLIT for d in Dd]), np.array([(d >= SPLIT) and (d < HOLD0) for d in Dd])


def m8(P, Sl):
    """P, Sl: 1-d daily series (profit at 1u/slip, slips). In-sample metrics on bet days <= 12-12, holdout separately."""
    ho, ins, h1, h2 = dmasks(); b = (Sl > 0) & ins
    if b.sum() < 5: return None
    x = P[b]; sk = Sl[b]; days = [d for d, k in zip(S.GDAYS, b) if k]; is27 = np.array([d >= SPLIT for d in days]); v = R.metrics(x[:, None], sk, is27)[0]; hb = (Sl > 0) & ho
    return dict(roi=v[0], h1=v[1], h2=v[2], lose=v[3], run=int(v[4]), dd=v[5], dry=int(v[6]), spd=float(sk.mean()), nd=int(b.sum()), x=x, sk=sk,
                ho_roi=(100 * P[hb].sum() / Sl[hb].sum()) if hb.any() else float("nan"), ho_n=int(Sl[hb].sum()), ho_d=int(hb.sum()), ho_u=float(P[hb].sum()), ho_lose=int((P[hb] < 0).sum()))


def fmt(v):
    if v is None: return "n/a"
    f = lambda z: "na" if z != z else "%+.1f" % z
    return "spd %.1f | ROI %+.1f (25/26 %s, 26/27 %s) | HO %s%% (%du, %d slips, %d days, %d losing) | lose %.0f%% run %d dd %.1fu dry %d | nd %d" % (
        v["spd"], v["roi"], f(v["h1"]), f(v["h2"]), f(v["ho_roi"]), round(v["ho_u"]), v["ho_n"], v["ho_d"], v["ho_lose"], v["lose"], v["run"], v["dd"], v["dry"], v["nd"])


def roi4(P, Sl):
    """P, Sl: cells x days -> pooled ROI: in-sample, H1, H2 (in-sample part), holdout, holdout slips per cell"""
    ho, ins, h1, h2 = dmasks(); f = lambda m: 100 * P[:, m].sum() / max(Sl[:, m].sum(), 1e-9)
    return f(ins), f(h1), f(h2), f(ho), float(Sl[:, ho].sum() / max(len(P), 1))


def pair8(Pa, Pb, B=BOOT, blk=7, seed=11):
    """paired u/day (pooled over cells), in-sample days only, 7-day block bootstrap"""
    ho, ins, h1, h2 = dmasks(); dd = (Pb - Pa).mean(0)[ins]; n = len(dd); rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb))
    ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]; bs = dd[ix].mean(1); pc = (Pb - Pa).mean(1)
    dh = (Pb - Pa).mean(0)[ho]
    return dict(m=float(dd.mean()), l90=float(np.percentile(bs, 5)), h90=float(np.percentile(bs, 95)), p=float((bs <= 0).mean()), cpos=int((pc > 0).sum()), nc=len(pc), ho=float(dh.mean()) if len(dh) else float("nan"))


def pl8(tag, name, q): tee(f"{MODE}|{tag}|{name}| du/day {q['m']:+.3f} CI90 [{q['l90']:+.3f},{q['h90']:+.3f}] P(<=0) {q['p']:.3f} | HO du/day {q['ho']:+.3f} | cells>0 {q['cpos']}/{q['nc']}")


def boot_risk(p, sl, B=1500, blk=7, seed=7):
    """block bootstrap over bet days of a daily profit series at 1u/slip: ROI CI, max DD, longest losing-day run, longest drought (days below peak) - medians and p95"""
    n = len(p)
    if n < 10: return None
    rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]
    X = p[ix]; Sx = sl[ix]; roi = 100 * X.sum(1) / np.maximum(Sx.sum(1), 1e-9); cs = np.cumsum(X, 1); pk = np.maximum.accumulate(np.maximum(cs, 0), 1); dd = (pk - cs).max(1)
    run = np.zeros(B); best = np.zeros(B); dry = np.zeros(B); dbest = np.zeros(B); peak = np.zeros(B); cur = np.zeros(B)
    for t in range(n):
        neg = X[:, t] < 0; run = (run + 1) * neg; best = np.maximum(best, run)
        up = cs[:, t] > peak; peak = np.where(up, cs[:, t], peak); cur = np.where(up, 0, cur + 1); dbest = np.maximum(dbest, cur)
    pc = lambda a, q: float(np.percentile(a, q))
    return dict(roi_lo=pc(roi, 5), roi_hi=pc(roi, 95), p_pos=float((roi > 0).mean()), dd50=pc(dd, 50), dd95=pc(dd, 95), run95=pc(best, 95), dry95=pc(dbest, 95))


# ================================================================== as-of drop rules (trailing shrunk leg value per cell, derived only from days strictly before the day)
class AsOf:
    def __init__(s, scope, win, kind, val, lam=40.0, nmin=50):
        s.scope, s.win, s.kind, s.val, s.lam, s.nmin = scope, win, kind, val, lam, nmin; s.nc = {"S": 2, "F": 14, "FL": 42}[scope]
        s.cd = []; s.cn = []; s.cs = []; s.tn = np.zeros(s.nc); s.ts = np.zeros(s.nc)

    def code(s, fam, sd, lb):
        if s.scope == "S": return sd
        if s.scope == "F": return fam * 2 + sd
        return (fam * 2 + sd) * 3 + lb

    def mask(s, d, fam, sd, lb):
        k = len(s.cd)
        if k == 0: return np.zeros(len(fam), bool)
        if s.win is None: n, sm = s.cn[-1], s.cs[-1]
        else:
            lo = bisect.bisect_left(s.cd, d - dt.timedelta(days=s.win)); n = s.cn[-1] - (s.cn[lo - 1] if lo > 0 else 0); sm = s.cs[-1] - (s.cs[lo - 1] if lo > 0 else 0)
        tn = n.sum()
        if tn < s.nmin: return np.zeros(len(fam), bool)
        prior = sm.sum() / tn; v = (sm + s.lam * prior) / (n + s.lam); thr = s.val if s.kind == "a" else prior + s.val
        drop = (n >= s.nmin) & (v < thr); return drop[s.code(fam, sd, lb)]

    def update(s, d, fam, sd, lb, val):
        if len(fam) == 0: return
        c = s.code(fam, sd, lb); s.tn = s.tn + np.bincount(c, minlength=s.nc); s.ts = s.ts + np.bincount(c, weights=val, minlength=s.nc)
        s.cd.append(d); s.cn.append(s.tn.copy()); s.cs.append(s.ts.copy())


RULES = {}
for _sc in ("S", "F", "FL"):
    for _w in (None, 120):
        for _tn, _tk, _tv in (("a50", "a", .50), ("a52", "a", .52), ("r0", "r", 0.0), ("rm2", "r", -.02)): RULES[f"{_sc}{'A' if _w is None else _w}_{_tn}"] = (_sc, _w, _tk, _tv)


def parse_rule(spec):
    """'F:A:r0' -> AsOf"""
    sc, w, t = spec.split(":"); w = None if w == "A" else int(w); name = f"{sc}{'A' if w is None else w}_{t}"; a = RULES[name]; return AsOf(a[0], a[1], a[2], a[3]), name


# ================================================================== cells (r7 12-cell grid) with extra arrays
def prep_cell8(sname, T, rkv):
    sets = S.structure(sname, T, rkv, "sr", "none", "hi"); dk = ("r5hre", "real"); pre = []
    for st in sets:
        pl = S.pool(dk, st["T"], st["RK"], st["veto"], st["excl"]); pd = {}
        for d, C in pl.items():
            if not C: continue
            pd[d] = dict(C=C, sr=np.array([c["sr"] for c in C]), hre=np.array([c["hre"] for c in C]), mm=np.array([c["mm"] for c in C]), pid=[c["pid"] for c in C],
                         P={k: np.array([c["p_" + k] for c in C]) for k in PN8}, fam=np.array([c["fam"] for c in C]), sd=np.array([c["sd"] for c in C]), lb=np.array([c["lb"] for c in C]),
                         won=np.array([c["won"] for c in C]), void=np.array([c["void"] for c in C]), drop={})
        pre.append(pd)
    return dict(name=f"{sname}|T{T:.3f}|rk{rkv}", sets=sets, pre=pre)


def build_cells8():
    R7.CELLS.clear()
    for sname in ("2Px2+4Fx1", "4Fx3"):
        for T in (.545, .55, .555):
            for rkv in (0, 1): R7.CELLS.append(prep_cell8(sname, T, rkv))
    return [i for i, c in enumerate(R7.CELLS) if c["name"] == "2Px2+4Fx1|T0.550|rk0"][0]


def add_asof(cells, rules):
    t0 = time.time()
    for c in cells:
        days = sorted(set(d for pd in c["pre"] for d in pd))
        for rn in rules:
            sc, w, tk, tv = RULES[rn]; ao = AsOf(sc, w, tk, tv)
            for d in days:
                As = [pd[d] for pd in c["pre"] if d in pd]; dedup = {}
                for a in As:
                    a["drop"][rn] = ao.mask(d, a["fam"], a["sd"], a["lb"])
                    for j, cc in enumerate(a["C"]):
                        if not a["void"][j]: dedup[(cc["pid"], cc["b"])] = (a["fam"][j], a["sd"][j], a["lb"][j], a["won"][j] * a["mm"][j])
                if dedup:
                    z = list(dedup.values()); ao.update(d, np.array([x[0] for x in z]), np.array([x[1] for x in z]), np.array([x[2] for x in z]), np.array([x[3] for x in z], float))
    tee(f"{MODE}|as-of rules ({len(rules)}) precomputed on {len(cells)} cells in {time.time()-t0:.0f}s")


def mkkey8(base, rule):
    def f(a, perm=None):
        sc = np.array(R7.rankpct(a["sr"]) if base == "sr" else a["P"][base], float)
        if rule is None: return sc
        m = (a["sd"] == 0) if rule == "fixed" else a["drop"][rule]
        if perm is not None: m = m[perm]
        return np.where(m, -1e9, sc)
    return f


# ================================================================== MODE T1
def mode_t1():
    prim = build_cells8(); rl = list(RULES); add_asof(R7.CELLS, rl); nc = len(R7.CELLS)
    bases = ["sr", "cal", "hier50", "hier100", "hier", "hier300"]
    for b in bases:
        for rule in [None, "fixed"] + rl: R7.KEYS[f"{b}|{rule or 'none'}"] = mkkey8(b, rule)
    kl = list(R7.KEYS); tee(f"{MODE}|{nc} cells x {len(kl)} keys; frame postseason {'IN' if POS else 'OUT'} placeable {PLACE}; hier = k150; IS<= {HOLD0 - dt.timedelta(days=1)}, HO >= {HOLD0}")
    res = R7.run_all([(ci, k, None) for ci in range(nc) for k in kl]); PB = {k: np.array([res[(c, k, None)][0] for c in range(nc)]) for k in kl}; SB = {k: np.array([res[(c, k, None)][1] for c in range(nc)]) for k in kl}
    for k in kl:
        r = roi4(PB[k], SB[k]); v = m8(res[(prim, k, None)][0], res[(prim, k, None)][1])
        tee(f"{MODE}|KEY {k}| pooled12 IS {r[0]:+.1f} (25/26 {r[1]:+.1f} 26/27 {r[2]:+.1f}) HO {r[3]:+.1f} | slips/day/cell {SB[k][:, dmasks()[1]].sum(0).mean()/nc:.2f} | rec cell: {fmt(v)}")
    for b in bases:
        for rule in ["fixed"] + rl: pl8("PAIR vs none", f"{b}|{rule}", pair8(PB[f"{b}|none"], PB[f"{b}|{rule}"]))
    for b in bases:
        for rule in rl: pl8("PAIR asof vs fixed", f"{b}|{rule}", pair8(PB[f"{b}|fixed"], PB[f"{b}|{rule}"]))
    for b in bases:
        if b != "sr":
            for rule in ("none", "fixed"): pl8("PAIR vs sr|none", f"{b}|{rule}", pair8(PB["sr|none"], PB[f"{b}|{rule}"]))
    pk = [f"hier|{r}" for r in ["fixed"] + rl] + [f"{b}|fixed" for b in bases if b not in ("hier",)] + ["sr|fixed"]
    pres = R7.run_all([(ci, k, s) for ci in range(nc) for k in pk for s in range(1, NPLC + 1)])
    for k in pk:
        b = k.split("|")[0]; act = pair8(PB[f"{b}|none"], PB[k])["m"]; ho, ins, _, _ = dmasks()
        ps = np.array([float((np.array([pres[(ci, k, s)][0] for ci in range(nc)]) - PB[f"{b}|none"]).mean(0)[ins].mean()) for s in range(1, NPLC + 1)])
        tee(f"{MODE}|PLACEBO {k} minus {b}|none| actual {act:+.3f} u/day | same-count random veto mean {ps.mean():+.3f} sd {ps.std():.3f} max {ps.max():+.3f} | actual beats {int((ps < act).sum())}/{NPLC}")
    top = sorted([(roi4(PB[f"hier|{r}"], SB[f"hier|{r}"])[0], r) for r in rl], reverse=True)[:8]
    tee(f"{MODE}|TOP as-of rules on hier(k150) by pooled12 IS ROI: " + "; ".join(f"{r} {x:+.1f} (H1 {roi4(PB[f'hier|{r}'], SB[f'hier|{r}'])[1]:+.1f}/H2 {roi4(PB[f'hier|{r}'], SB[f'hier|{r}'])[2]:+.1f}/HO {roi4(PB[f'hier|{r}'], SB[f'hier|{r}'])[3]:+.1f})" for x, r in top))
    tee(f"{MODE}|KSTAB (pooled12 IS H1/H2 HO per hier k, no drop / fixed drop): " + "; ".join(f"{b}: none {roi4(PB[b+'|none'], SB[b+'|none'])[0]:+.1f} ({roi4(PB[b+'|none'], SB[b+'|none'])[1]:+.1f}/{roi4(PB[b+'|none'], SB[b+'|none'])[2]:+.1f}/HO {roi4(PB[b+'|none'], SB[b+'|none'])[3]:+.1f}) fixed {roi4(PB[b+'|fixed'], SB[b+'|fixed'])[0]:+.1f} ({roi4(PB[b+'|fixed'], SB[b+'|fixed'])[1]:+.1f}/{roi4(PB[b+'|fixed'], SB[b+'|fixed'])[2]:+.1f}/HO {roi4(PB[b+'|fixed'], SB[b+'|fixed'])[3]:+.1f})" for b in bases))


# ================================================================== structure evaluator with exposure budgets (T3/T4)
STRUCTS8 = {"UD2": [("UD", 2, "P", 1.0)], "UD4": [("UD", 4, "F", 1.0)], "UD24": [("UD", 2, "P", 1.0), ("UD", 4, "F", .34)], "UD3F": [("UD", 3, "F", 1.0)], "UD5F": [("UD", 5, "F", 1.0)], "UD6F": [("UD", 6, "F", 1.0)],
            "PP2P": [("PP", 2, "P", 1.0)], "PP3P": [("PP", 3, "P", 1.0)], "PP4P": [("PP", 4, "P", 1.0)], "PP5P": [("PP", 5, "P", 1.0)], "PP6P": [("PP", 6, "P", 1.0)],
            "PP3F": [("PP", 3, "F", 1.0)], "PP4F": [("PP", 4, "F", 1.0)], "PP5F": [("PP", 5, "F", 1.0)], "PP6F": [("PP", 6, "F", 1.0)]}
# caps: (player-leg reuse cap per day, shared players between slips, legs per game per slip, budgets)
CAPS8 = {"c1": (2, 1, 2, {}), "c3": (4, 2, 2, {}), "c5": (10, 3, 2, {}),
         "K1": (10, 3, 2, dict(LB=20)), "K2": (10, 3, 2, dict(LB=10)), "K3": (10, 3, 2, dict(LB=5)), "K4": (10, 3, 2, dict(LB=0)),
         "K5": (10, 3, 2, dict(TC=4)), "K6": (10, 3, 2, dict(GC=4)), "K7": (10, 3, 2, dict(CG1=3)), "K8": (10, 3, 2, dict(CG2=6)),
         "K9": (10, 3, 2, dict(LB=10, TC=4, GC=4)), "K10": (10, 3, 2, dict(LB=5, TC=3, GC=3, CG1=2)), "K11": (10, 3, 2, dict(LB=10, CG1=3, CG2=8))}
NMAX = 30; NS3 = [int(x) for x in E("NS3", "3,6,8,10,15,20,30").split(",")]
SRCDK = R7.SRCDK


def keep_leg8(c, toks):
    side, prop = c["b"][0], c["b"][1]; f = FAM.get(prop, "oth")
    for t in toks:
        if t == "noover" and side == "Over": return False
        if t == "nounder" and side == "Under": return False
        if t.startswith("dropfam:") and f == t[8:]: return False
        if t.startswith("onlyfam:") and f != t[8:]: return False
        if t.startswith("droplb:") and c.get("lb") == int(t[7:]): return False
        if t.startswith("onlylb:") and c.get("lb") != int(t[7:]): return False
    return True


def day_slips8(Cs, size, nmax, pcap, share, gcap, Bd):
    slips = []; sets = []; pc = {}; sh = min(share, size - 1); reuse = 0; tc = {}; gt = {}; g1 = {}; g2 = {}
    LB, TC, GC, CG1, CG2 = (Bd.get(k) for k in ("LB", "TC", "GC", "CG1", "CG2"))
    for _ in range(nmax):
        cur = []; ts = set(); ps = set(); gc = {}; cr = 0; tcc = {}; gtc = {}; g1c = {}; g2c = {}
        for c in Cs:
            if len(cur) == size: break
            pid = c["pid"]; team = c["team"]; g = c["game"]
            if team in ts or pid in ps or pc.get(pid, 0) >= pcap or gc.get(g, 0) >= gcap: continue
            if any(len(ps & u) + (1 if pid in u else 0) > sh for u in sets): continue
            isre = pc.get(pid, 0) > 0
            if LB is not None and isre and reuse + cr >= LB: continue
            if TC is not None and tc.get(team, 0) + tcc.get(team, 0) >= TC: continue
            if GC is not None and gt.get(g, 0) + gtc.get(g, 0) >= GC: continue
            k1 = (g, c.get("sd", 0)); k2 = (c.get("fam", 0), c.get("sd", 0))
            if CG1 is not None and g1.get(k1, 0) + g1c.get(k1, 0) >= CG1: continue
            if CG2 is not None and g2.get(k2, 0) + g2c.get(k2, 0) >= CG2: continue
            cur.append(c); ts.add(team); ps.add(pid); gc[g] = gc.get(g, 0) + 1; cr += isre
            tcc[team] = tcc.get(team, 0) + 1; gtc[g] = gtc.get(g, 0) + 1; g1c[k1] = g1c.get(k1, 0) + 1; g2c[k2] = g2c.get(k2, 0) + 1
        if len(cur) < size: break
        slips.append(cur); sets.append(ps); reuse += cr
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
        for d_, add in ((tc, tcc), (gt, gtc), (g1, g1c), (g2, g2c)):
            for k, v in add.items(): d_[k] = d_.get(k, 0) + v
    return slips


def eval8(sname, T, RK, key, cap, filt="", asof="", nl=None):
    """returns dict n -> (P[nd], S[nd]) (prefix property) plus 'pi': per part (P[nd,NMAX], S[nd,NMAX]) per slip index"""
    pcap, share, gcap, Bd = CAPS8[cap]; nd = len(S.GDAYS); ix = {d: i for i, d in enumerate(S.GDAYS)}; nl = nl or NS3; toks = [t for t in filt.split(",") if t]
    out = {n: (np.zeros(nd), np.zeros(nd)) for n in nl}; parts = STRUCTS8[sname]
    pools = [S.pool(SRCDK[src], T, RK, "none", "hi" if src == "UD" else "none") for src, _, _, _ in parts]
    pi = [(np.zeros((nd, NMAX)), np.zeros((nd, NMAX))) for _ in parts]; aos = [parse_rule(asof)[0] if asof else None for _ in parts]
    for d in S.GDAYS:
        di = ix[d]
        for pj, ((src, size, kind, frac), pl) in enumerate(zip(parts, pools)):
            C = pl.get(d)
            if not C: continue
            ao = aos[pj]; Cuse = C
            if ao is not None:
                fam = np.array([c["fam"] for c in C]); sd = np.array([c["sd"] for c in C]); lb = np.array([c["lb"] for c in C]); m = ao.mask(d, fam, sd, lb); Cuse = [c for c, mm_ in zip(C, m) if not mm_]
                nv_ = [(c["fam"], c["sd"], c["lb"], c["won"] * c["mm"]) for c in C if not c["void"]]
                if nv_: ao.update(d, np.array([x[0] for x in nv_]), np.array([x[1] for x in nv_]), np.array([x[2] for x in nv_]), np.array([x[3] for x in nv_], float))
            if toks: Cuse = [c for c in Cuse if keep_leg8(c, toks)]
            if not Cuse: continue
            Cs = sorted(Cuse, key=lambda c: (-c[key], -c["hre"], c["pid"]))
            sl = day_slips8(Cs, size, NMAX, pcap, share, gcap, Bd); pr = [R7.slip_profit(src, size, kind, cur) for cur in sl]; cs = np.concatenate([[0.0], np.cumsum(pr)])
            for k_, p_ in enumerate(pr): pi[pj][0][di, k_] = p_; pi[pj][1][di, k_] = 1
            for n in nl:
                nn = min(len(sl), int(math.ceil(n * frac))); out[n][0][di] += cs[nn]; out[n][1][di] += nn
    out["pi"] = pi; return out


def _etask(t):
    try: return (t, eval8(*t))
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (t, None)


def erun(tasks):
    out = {}
    with Pool(PROCS) as pl:
        for i, (t, r) in enumerate(pl.imap_unordered(_etask, tasks, chunksize=1)):
            if r is not None: out[t] = r
            if (i + 1) % 10 == 0: tee(f"{MODE}|PROG {i+1}/{len(tasks)}")
    return out


def cfg_line(tag, t, n, P, Sl):
    v = m8(P, Sl); b = boot_risk(v["x"], v["sk"]) if v else None
    if v is None: tee(f"{MODE}|{tag} {t} n{n}: n/a"); return None
    tee(f"{MODE}|{tag} {t[0]} T{t[1]:.3f} RK{t[2]} {t[4]} n{n}: {fmt(v)} | boot90 ROI [{b['roi_lo']:+.1f},{b['roi_hi']:+.1f}] P>0 {b['p_pos']:.2f} | DD p50 {b['dd50']:.1f}u p95 {b['dd95']:.1f}u run95 {b['run95']:.0f} dry95 {b['dry95']:.0f} | "
        f"p95 DD @0.1/0.2/0.3u stake {0.1*b['dd95']:.1f}/{0.2*b['dd95']:.1f}/{0.3*b['dd95']:.1f}u")
    return v, b


# ================================================================== MODE T2: frozen sets, in-sample vs holdout
def mode_t2():
    prim = build_cells8(); R7.KEYS["sr|none"] = mkkey8("sr", None); R7.KEYS["hier|none"] = mkkey8("hier", None); R7.KEYS["hier|fixed"] = mkkey8("hier", "fixed")
    res = R7.run_all([(prim, k, None) for k in ("sr|none", "hier|none", "hier|fixed")]); nd = len(S.GDAYS); ho, ins, _, _ = dmasks()
    tee(f"{MODE}|IS window {S.GDAYS[0]}..{HOLD0 - dt.timedelta(days=1)}; HO days: " + ", ".join(str(d) for d in S.GDAYS if d >= HOLD0))
    series = {}
    for nm, k in (("A rec cell sr", "sr|none"), ("B rec cell hier:p", "hier|none"), ("C rec cell hier:p+drop Over", "hier|fixed")): series[nm] = res[(prim, k, None)]
    jobs = [("UD2", .545, 3, "p_hier", "c5", "noover", ""), ("UD24", .545, 3, "p_hier", "c5", "noover", ""), ("UD24", .55, 3, "p_hier", "c5", "noover", ""), ("UD4", .55, 3, "p_hier", "c5", "noover", "")]
    er = erun(jobs)
    series["D UD2 n10 T.545 RK3 c5 hier+noOver"] = er[jobs[0]][10]; series["E UD2 n30 same"] = er[jobs[0]][30]; series["F UD2+UD4 n10 T.545 same"] = er[jobs[1]][10]; series["G UD2+UD4 n30 T.55 RK3 c5"] = er[jobs[2]][30]; series["H UD4 n10 T.55 RK3 c5"] = er[jobs[3]][10]
    for nm, (P, Sl) in series.items():
        v = m8(P, Sl); b = boot_risk(v["x"], v["sk"]) if v else None
        tee(f"{MODE}|SET {nm}: IN-SAMPLE {fmt(v).split(' | HO')[0]} | HOLDOUT ROI {v['ho_roi']:+.1f}% on {v['ho_n']} slips / {v['ho_d']} bet days, profit {v['ho_u']:+.1f}u, losing days {v['ho_lose']}/{v['ho_d']}" + (f" | IS boot90 ROI [{b['roi_lo']:+.1f},{b['roi_hi']:+.1f}] DD95 {b['dd95']:.1f}u" if b else ""))
        tee(f"{MODE}|HOLDAY {nm}: " + " ".join(f"{d.strftime('%m-%d')}:{P[i]:+.1f}u/{int(Sl[i])}" for i, d in enumerate(S.GDAYS) if d >= HOLD0))
    # HO bootstrap of ROI for the pooled holdout (sets D..G) is not meaningful with ~9 days: report binomial-style day counts only
    tee(f"{MODE}|NOTE HO is {int(ho.sum())} game days (partially graded days at the end are included only for graded legs); CIs omitted on purpose, treat as a direction check only")


# ================================================================== MODE T3 (+ task 5): exposure caps, ROI vs slips/day, risk, stake table
def mode_t3():
    keyset = E("KEYSET", "p_hier"); filt = E("FILT8", "noover"); asof = E("ASOF", ""); structs = E("STRUCTS8", "UD2,UD24").split(","); Ts = [float(x) for x in E("TS3", ".545").split(",")]; RKs = [int(x) for x in E("RKS3", "3").split(",")]
    caps = E("CAPS3", "c1,c3,c5,K1,K2,K3,K4,K5,K6,K7,K8,K9,K10,K11").split(",")
    tasks = [(sn, T, RK, keyset, cap, filt, asof) for sn in structs for T in Ts for RK in RKs for cap in caps]
    tee(f"{MODE}|T3 tasks {len(tasks)} key {keyset} filt '{filt}' asof '{asof}' structs {structs} T {Ts} RK {RKs} caps {caps} n {NS3}")
    er = erun(tasks); rows = {}
    for t in tasks:
        if t not in er: continue
        for n in NS3:
            P, Sl = er[t][n]; r = cfg_line("CFG", t, n, P, Sl)
            if r: rows[(t, n)] = r
    # marginal ROI by slip index block
    blocks = [(1, 3), (4, 6), (7, 10), (11, 15), (16, 20), (21, 30)]; ho, ins, h1, h2 = dmasks()
    for t in tasks:
        if t not in er or t[4] not in E("POLCAPS", "c5,K9,K10,K2").split(","): continue
        for pj, (PI, SI) in enumerate(er[t]["pi"]):
            segs = []
            for a, b in blocks:
                p = PI[:, a - 1:b]; s = SI[:, a - 1:b]; f = lambda m: 100 * p[m].sum() / max(s[m].sum(), 1e-9)
                if s[ins].sum() < 20: continue
                segs.append(f"{a}-{b}: n {int(s[ins].sum())} ROI {f(ins):+.1f} ({f(h1):+.1f}/{f(h2):+.1f}) HO {f(ho):+.1f}")
            tee(f"{MODE}|MARGINAL {t[0]} T{t[1]:.3f} {t[4]} part{pj}: " + " | ".join(segs))
    # stake / drawdown policy (task 5): per n, flat per-slip stake as % of bankroll so that bootstrap p95 max drawdown <= cap, under edge haircuts
    for (t, n), (v, b) in rows.items():
        if t[4] not in E("POLCAPS", "c5,K9,K10,K2").split(",") or n < 6: continue
        x = v["x"]; sk = v["sk"]; out = []
        for hc in (0.0, 0.5, 1.0):
            xh = x - hc * x.mean() * (sk / sk.mean()) if hc > 0 else x
            bb = boot_risk(xh, sk, B=1500, seed=17)
            if bb: out.append((hc, bb["dd95"], bb["run95"], bb["dry95"]))
        pol = " | ".join(f"haircut {int(100*hc)}% edge: DD95 {dd:.1f}u/1u, run95 {rn:.0f} dry95 {dr:.0f}, stake/slip for DD95<=15% {15.0/dd:.2f}% 25% {25.0/dd:.2f}%, daily exposure@15% {15.0/dd*v['spd']:.1f}% of bankroll" for hc, dd, rn, dr in out)
        tee(f"{MODE}|POLICY {t[0]} {t[4]} T{t[1]:.3f} n{n} spd {v['spd']:.1f}: {pol}")


# ================================================================== MODE T4: Under-only deepening on UD
def mode_t4(conn):
    prim = build_cells8(); seen = set(); tab = collections.defaultdict(lambda: np.zeros(9))   # [n,v,hit] x (H1, H2, HO)
    for c in R7.CELLS:
        for pd in c["pre"]:
            for d, a in pd.items():
                for j, l in enumerate(a["C"]):
                    kk = (l["d"], l["pid"], l["b"])
                    if kk in seen or l["void"]: continue
                    seen.add(kk); h = 0 if l["d"] < SPLIT else (2 if l["d"] >= HOLD0 else 1); z = tab[(FAMS[l["fam"]], "Under" if l["sd"] else "Over", l["lb"])]
                    z[h * 3] += 1; z[h * 3 + 1] += l["won"] * l["mm"]; z[h * 3 + 2] += l["won"]
    for k, z in sorted(tab.items()):
        f = lambda i: f"n={int(z[i*3])} v={z[i*3+1]/max(z[i*3],1):.3f} hit={z[i*3+2]/max(z[i*3],1):.3f}"
        tee(f"{MODE}|LEGTAB {k[0]}/{k[1]}/lb{k[2]}: H1 {f(0)} | H2 {f(1)} | HO {f(2)}")
    # static family / line-bucket restrictions on UD2 and UD24 (key p_hier + noover): hindsight diagnostics only
    jobs = []
    for sn, T, n in (("UD2", .545, 10), ("UD24", .545, 10)):
        for filt in ["noover", "noover,dropfam:pts", "noover,dropfam:reb", "noover,dropfam:ast", "noover,dropfam:tpm", "noover,dropfam:combo", "noover,dropfam:def", "noover,dropfam:oth",
                     "noover,droplb:0", "noover,droplb:1", "noover,droplb:2", "noover,onlylb:0", "noover,onlylb:2"]: jobs.append((sn, T, 3, "p_hier", "c5", filt, ""))
    for sn in ("UD2", "UD24"):
        for asof in ("S:A:r0", "F:A:r0", "FL:A:r0", "FL:120:r0", "FL:A:a52", "F:120:a52"): jobs.append((sn, .545, 3, "p_hier", "c5", "", asof))
    er = erun(jobs)
    for t in jobs:
        if t not in er: continue
        for n in (10, 30): cfg_line(f"UNDERVAR[{t[5] or 'nofilt'}|asof {t[6] or '-'}]", t, n, *er[t][n])
    # UD Power vs Flex, Under-only (hier + noover): UD2 P vs UD3F..UD6F
    fj = [(sn, T, RK, "p_hier", "c3", "noover", "") for sn in ("UD2", "UD3F", "UD4", "UD5F", "UD6F") for T in (.545, .55) for RK in (3, 5)]
    fr = erun(fj)
    for t in fj:
        if t in fr:
            for n in (3, 6, 10): cfg_line("FLEXVSPOWER UD under-only", t, n, *fr[t][n])
    cross_app(conn)


def cross_app(conn):
    fam_case = "case when prop='points' then 'pts' when prop='rebounds' then 'reb' when prop='assists' then 'ast' when prop='threes_made' then 'tpm' when prop in ('pra','pts_reb','pts_ast','reb_ast') then 'combo' when prop in ('steals','blocks','stocks') then 'def' else 'oth' end"
    base = f"""with u as (
     select game_date, app, side, prop, won::float w, mult::float m, hit_rate_est::float h from nba_research.legs_graded where game_date>=date '2026-10-20' and line_type='regular' and won is not null and hit_rate_est is not null and mult is not null
     union all
     select game_date, app, side, prop, won::float, mult::float, hit_rate_est::float from nba_research.legs_graded_live where game_date>=date '2026-10-20' and line_type='regular' and won is not null and hit_rate_est is not null and mult is not null and not coalesce(voided,false)
    ), r as (select *, {fam_case} fam, row_number() over (partition by game_date, app, prop, side order by h desc) rk from u)"""
    for rk in (3, 5):
        for row in conn.execute(base + f" select app, side, case when game_date<date '2026-12-13' then 'IS' else 'HO' end per, count(*), avg(w), avg(h), avg(w*m), avg(m) from r where rk<={rk} group by 1,2,3 order by 1,3,2").fetchall():
            tee(f"{MODE}|XAPP top{rk}/day/prop/side {row[0]}/{row[1]}/{row[2]}: n {row[3]} hit {float(row[4]):.4f} hre {float(row[5]):.4f} gap {float(row[4])-float(row[5]):+.4f} won*mult {float(row[6]):.4f} mean mult {float(row[7]):.3f}")
    for row in conn.execute(base + " select app, fam, side, count(*), avg(w), avg(h), avg(w*m) from r where rk<=3 and game_date<date '2026-12-13' group by 1,2,3 having count(*)>=150 order by 1,2,3").fetchall():
        tee(f"{MODE}|XAPPFAM top3 IS {row[0]}/{row[1]}/{row[2]}: n {row[3]} hit {float(row[4]):.4f} hre {float(row[5]):.4f} gap {float(row[4])-float(row[5]):+.4f} won*mult {float(row[6]):.4f}")
    # break-even per-leg win prob (iid, no voids) for structures, to compare with the hit rates above
    for (sz, kind) in ((2, "P"), (3, "P"), (3, "F"), (4, "P"), (4, "F"), (5, "P"), (5, "F"), (6, "P"), (6, "F")):
        lo, hi = .3, .9
        for _ in range(50):
            p = (lo + hi) / 2; ev = sum(math.comb(sz, k) * p ** k * (1 - p) ** (sz - k) * (R.PPF[sz].get(k, 0.0) if kind == "F" else (R.PPP[sz] if k == sz else 0.0)) for k in range(sz + 1))
            lo, hi = (p, hi) if ev < 1 else (lo, p)
        tee(f"{MODE}|BREAKEVEN PP {sz}{kind}: per-leg p* {p:.4f}")


# ================================================================== MODE T4PP: PP Power vs Flex Under-only
def mode_t4pp(conn):
    q = lambda tbl: conn.execute(f"""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi from nba_research.{tbl}
        where app='prizepicks' and line_type='regular' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null""" + ("" if tbl == "legs_graded" else " and not coalesce(voided,false)"), (S.DEND,)).fetchall()
    raw_pp = []
    for d, s, p, lt, w, m, h, hd, pid, rf, sr in q("legs_graded") + q("legs_graded_live"):
        if not POS and S.PO0 <= d <= S.PO1: continue
        raw_pp.append((d, s, p, lt, float(w), 1.7857, float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False))
    PPK = R7.PPK; S.DS[PPK] = S.finalize(S.make_legs(raw_pp, "r5hre", False)); R7.attach_game(S.DS[PPK]["legs"]); S.GDAYS = sorted(d for d in S.DS[PPK]["byday"] if WF0 <= d <= S.DEND)
    tee(f"{MODE}|PP raw {len(raw_pp)} rows legs {len(S.DS[PPK]['legs'])} days {len(S.GDAYS)} holdout days {sum(1 for d in S.GDAYS if d >= HOLD0)}")
    jobs = [(sn, T, RK, key, "c1", filt, "") for sn in ("PP2P", "PP3P", "PP3F", "PP4P", "PP4F", "PP5P", "PP5F", "PP6P", "PP6F") for T in (.52, .535, .55) for RK in (3, 5) for key in ("sr",) for filt in ("noover", "")]
    er = erun(jobs)
    for t in jobs:
        if t not in er: continue
        for n in (3, 6, 10): cfg_line(f"PPFLEXPOWER[{t[5] or 'both sides'}]", t, n, *er[t][n])
    for sn in ("PP5F", "PP3P"):
        P0 = [(sn, T, RK, "hre", "c1", "noover", "") for T in (.535, .55) for RK in (3, 5)]
        e2 = erun(P0)
        for t in P0:
            if t in e2: cfg_line("PPHRE", t, 3, *e2[t][3])


# ================================================================== main
def main():
    t0 = time.time()
    if MODE == "T4PP":
        conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per; R7.load_game(conn); mode_t4pp(conn)
    else:
        conn = setup()
        if MODE == "T1": mode_t1()
        elif MODE == "T2": mode_t2()
        elif MODE == "T3": mode_t3()
        elif MODE == "T4": mode_t4(conn)
        else: raise ValueError(MODE)
    tee(f"{MODE}|DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
