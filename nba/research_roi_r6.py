#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 6 (front: internal data analysis / ROI finding), 2026-12-22.
Engine: structure-r6 engine (nba/research_structure_r6.py: exact v3.5 replay, r5hre rank, strict monthly walk-forward qualification, REAL void evaluator) with
 (a) PLACEABLE-ONLY universe (nba_market.ud_line_flags prediction/hide legs dropped BEFORE ranking, from 2026-10-20 when flags exist),
 (b) postseason in/out switch (POS=1 keeps 2026-04-14..06-30), (c) custom fill-sort evaluator (keys on top of the same qualified pools), 20 within-day placebos.
Cells (pooled): {2Px2+4Fx1, 4Fx3} x T {.545,.55,.555} x RK-pair {0:(5,3), 1:(4,4)}, regular+lower_payout, independent pools, key replaced here. Recommended set = 2Px2+4Fx1 T.55 rk0.
MODE: M1 (task1+2 trailing fill sorts, evtr5 + new trailing methods + placebos) | M3 (calibration / payout-aware keys, slip-EV builder) | M5 (daily adaptivity: stake scaling) | M4 (Sleeper/Fliff own-board break-even thresholds)
Env: MODE POS RUN PROCS NPLC B DEND LAM"""
import os, sys, math, re, unicodedata, collections, datetime as dt, time, bisect, itertools
import numpy as np, psycopg
from multiprocessing import Pool
import research_structure_r2 as R
import research_structure_r4 as R4
import research_structure_r6 as S

E = os.environ.get; D = dt.date.fromisoformat
MODE = E("MODE", "M1"); POS = E("POS", "0") == "1"; RUN = E("RUN", "roi6"); PROCS = int(E("PROCS", "4")); NPLC = int(E("NPLC", "20")); BOOT = int(E("B", "3000")); LAM = float(E("LAM", "1.5")); PLACE = E("PLACE", "1") == "1"
PO0, PO1 = S.PO0, S.PO1; WF0 = R.WF0; SPLIT = R.SPLIT
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r6_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r6_lines(run,mode,line) values (%s,%s,%s)", (RUN + ("_po" if POS else "") + ("" if PLACE else "_np"), MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


# ------------------------------------------------------------------ data (own loader: + line, placeable filter, postseason switch)
def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower(); n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n); return re.sub(r"[^a-z0-9]", "", n)


PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals",
            "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists", "points_q1": "player_points_q1",
            "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1", "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}


def load_all(conn):
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    FL = {}
    for d, p, bm, l, pr, h in conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx from nba_market.ud_line_flags) t
        where fetched_at=mx group by 1,2,3,4"""): FL[(d, norm(p), bm, round(float(l), 2))] = bool(pr or h)
    g = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line from nba_research.legs_graded
        where app='underdog' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null""", (S.DEND,)).fetchall()
    v = conn.execute("""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi, b.line from nba_score.board_roi b
        where b.app='underdog' and b.game_date>=date '2025-07-01' and b.game_date<=%s and b.hit_rate_est is not null and b.mult is not null
          and not exists (select 1 from nba_research.legs_graded lg where lg.app='underdog' and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line, b.built_at desc""", (S.DEND,)).fetchall()
    raw = []; lines = []; nfl = 0
    def keep(d, pid, prop, ln):
        nonlocal nfl
        if not POS and PO0 <= d <= PO1: return False
        if PLACE and ln is not None and d >= D("2026-10-20"):
            bm = PROP2MKT.get(prop); nm = names.get(pid)
            if bm and nm is not None and FL.get((d, norm(nm), bm, round(float(ln), 2))):
                nfl += 1; return False
        return True
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in g:
        if not keep(d, pid, p, ln): continue
        raw.append((d, s, p, lt, float(w), float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False)); lines.append(None if ln is None else float(ln))
    nv = 0
    for d, s, p, lt, m, h, hd, pid, rf, sr, ln in v:
        if not keep(d, pid, p, ln): continue
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); lines.append(None if ln is None else float(ln)); nv += 1
    return raw, lines, nv, nfl


# ------------------------------------------------------------------ trailing features (strictly earlier board-days only)
def build_feats(conn, raw, lines, legs):
    t0 = time.time()
    OPPM = {}
    for p_, d_, mt in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, matchup from nba_stats.player_game_log where game_date>=date '2025-06-01' and matchup is not null order by 1,2"):
        OPPM[(p_, d_)] = mt.replace(" vs. ", " @ ").split(" @ ")[-1].strip()
    gr = [(r, ln) for r, ln in zip(raw, lines) if not r[11]]
    LR0 = {}; acc = collections.defaultdict(lambda: [0.0, 0])
    for r, ln in gr:
        if r[0] < WF0: a = acc[(r[1], r[2])]; a[0] += r[4]; a[1] += 1
    for k, (s, n) in acc.items(): LR0[k] = s / n if n else .5
    OS = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0]))
    for r, ln in gr:
        o = OPPM.get((r[8], r[0]))
        if o: a = OS[(o, r[1], r[2])][r[0]]; a[0] += r[4]; a[1] += 1
    ORC = {}
    def orate(o, s, p, d):
        k = (o, s, p, d)
        if k in ORC: return ORC[k]
        dd = OS.get((o, s, p)); sm = 0.0; n = 0
        if dd:
            for i in range(1, 31):
                a = dd.get(d - dt.timedelta(days=i))
                if a: sm += a[0]; n += a[1]
        lr = LR0.get((s, p), .5); v = (sm + 40 * lr) / (n + 40) - lr; ORC[k] = v; return v
    KD = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0]))   # key(pid,prop,side,lt) -> date -> [won, hre, won-opp adj, n]
    KS = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0]))              # (pid,prop,side) -> date -> [won, n]
    KR = collections.defaultdict(list)                                                           # (pid,prop,side) -> [(d, line, won)]
    for r, ln in gr:
        d, s, p, lt, w, pid, h = r[0], r[1], r[2], r[3], r[4], r[8], r[6]
        o = OPPM.get((pid, d)); adj = orate(o, s, p, d) if o else 0.0
        a = KD[(pid, p, s, lt)][d]; a[0] += w; a[1] += h; a[2] += w - adj; a[3] += 1
        b = KS[(pid, p, s)][d]; b[0] += w; b[1] += 1
        if ln is not None: KR[(pid, p, s)].append((d, ln, w))
    KDA = {}
    for k, dd in KD.items():
        ds = sorted(dd); KDA[k] = (ds, np.array([dd[x][0] / dd[x][3] for x in ds]), np.array([dd[x][1] / dd[x][3] for x in ds]), np.array([dd[x][2] / dd[x][3] for x in ds]))
    KSA = {}
    for k, dd in KS.items():
        ds = sorted(dd); w = np.array([dd[x][0] / dd[x][1] for x in ds]); KSA[k] = (ds, np.concatenate([[0.0], np.cumsum(w)]))
    for k in KR: KR[k].sort(key=lambda t: t[0])
    KRD = {k: [t[0] for t in v] for k, v in KR.items()}
    LINEMAP = {}
    for r, ln in zip(raw, lines):
        if ln is not None:
            k = (r[0], r[8], r[2], r[1], r[3])
            if k not in LINEMAP or ln < LINEMAP[k]: LINEMAP[k] = ln
    nf = 0
    for l in legs:
        d = l["d"]; s, p, lt = l["b"]; pid = l["pid"]; F = {}
        z = KDA.get((pid, p, s, lt))
        if z is None: i = 0
        else: i = bisect.bisect_left(z[0], d)
        if i == 0:
            for nm in ("bl10", "ed2", "ed4", "ed8", "res", "opp"): F[nm] = 0.0
        else:
            w10 = z[1][max(0, i - 10):i]; n10 = len(w10); F["bl10"] = (w10.sum() + 1.5) / (n10 + 3) - .5
            h10 = z[2][max(0, i - 10):i]; F["res"] = (w10.sum() - h10.sum()) / (n10 + 3)
            a10 = z[3][max(0, i - 10):i]; F["opp"] = (a10.sum() + 1.5) / (n10 + 3) - .5
            w30 = z[1][max(0, i - 30):i][::-1]; ag = np.arange(len(w30))
            for nm, hl in (("ed2", 2.0), ("ed4", 4.0), ("ed8", 8.0)):
                ww = 0.5 ** (ag / hl); F[nm] = (float((ww * w30).sum()) + 1.5) / (float(ww.sum()) + 3) - .5
        # line-relative: same player/prop/side, any line type, last 60 days, |line diff| <= max(10% of line, .5)
        L = LINEMAP.get((d, pid, p, s, lt)); F["lr"] = 0.0
        kr = KR.get((pid, p, s))
        if kr is not None and L is not None:
            j = bisect.bisect_left(KRD[(pid, p, s)], d); lo = bisect.bisect_left(KRD[(pid, p, s)], d - dt.timedelta(days=60)); tol = max(.1 * L, .5)
            dm = collections.defaultdict(lambda: [0.0, 0])
            for dd_, ln_, w_ in kr[lo:j]:
                if abs(ln_ - L) <= tol: a = dm[dd_]; a[0] += w_; a[1] += 1
            ds = sorted(dm)[-10:]
            if ds: F["lr"] = (sum(dm[x][0] / dm[x][1] for x in ds) + 1.5) / (len(ds) + 3) - .5
        # beta posterior (full history, league prior p0 per prop/side)
        p0 = LR0.get((s, p), .5); ks = KSA.get((pid, p, s)); F["beta8"] = F["beta16"] = 0.0
        if ks is not None:
            j = bisect.bisect_left(ks[0], d)
            if j > 0:
                sm = ks[1][j]
                F["beta8"] = (sm + 8 * p0) / (j + 8) - p0; F["beta16"] = (sm + 16 * p0) / (j + 16) - p0
        l["F"] = F
    tee(f"{MODE}|features built for {len(legs)} legs in {time.time()-t0:.0f}s; hist keys {len(KDA)}")


# ------------------------------------------------------------------ isotonic calibration of hre by prop family x side, as of each month
FAM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "tpm", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo", "steals": "def", "blocks": "def", "stocks": "def"}


def pav(y, w):
    st = []   # blocks [mean, weight, count]
    for yi, wi in zip(y, w):
        st.append([yi, wi, 1])
        while len(st) > 1 and st[-2][0] > st[-1][0]:
            b = st.pop(); a = st[-1]; tw = a[1] + b[1]; a[0] = (a[0] * a[1] + b[0] * b[1]) / tw; a[1] = tw; a[2] += b[2]
    out = []
    for m, wt, c in st: out += [m] * c
    return np.array(out)


def fit_iso(h, won, nb=40):
    o = np.argsort(h); h = h[o]; won = won[o]; ch = np.array_split(np.arange(len(h)), nb)
    xs = np.array([h[c].mean() for c in ch if len(c)]); ys = np.array([won[c].mean() for c in ch if len(c)]); ws = np.array([len(c) for c in ch if len(c)], float)
    return xs, pav(ys, ws)


def attach_cal(raw, legs):
    t0 = time.time(); rows = collections.defaultdict(list)
    for r in raw:
        if r[11]: continue
        rows[(FAM.get(r[2], "oth"), r[1])].append((r[0], r[6], r[4]))
    for k in rows: rows[k].sort(key=lambda t: t[0])
    cache = {}
    def cal(fam, side, d, h):
        mo = dt.date(d.year, d.month, 1); k = (fam, side, mo)
        if k not in cache:
            L = rows.get((fam, side), []); ds = [t[0] for t in L]; j = bisect.bisect_left(ds, mo)
            if j < 500: cache[k] = None
            else:
                a = np.array([(t[1], t[2]) for t in L[:j]]); cache[k] = fit_iso(a[:, 0], a[:, 1])
        c = cache[k]
        return h if c is None else float(np.clip(np.interp(h, c[0], c[1]), .02, .98))
    for l in legs:
        l["cal"] = cal(FAM.get(l["b"][1], "oth"), l["b"][0], l["d"], l["hre"]); l["pe"] = l["cal"] * l["mm"]
    tee(f"{MODE}|calibration attached in {time.time()-t0:.0f}s (families x side, isotonic 40 bins, fitted on days before each month)")


# ------------------------------------------------------------------ slip expected value
def slip_ev(kind, legs, ps):
    n = len(legs); mm = [l["mm"] for l in legs]; mall = float(np.prod(mm)); pall = float(np.prod(ps))
    if kind == "P": return 3.5 * mall * pall
    top, sec = R.FLEX[n] if n in R.FLEX else (None, None)
    if top is None:
        tab = R.FLEX5 if n == 5 else R.FLEX6; top = tab[n]; sec = tab.get(n - 1, 0.0)
    ev = top * mall * pall
    for i in range(n):
        pm = float(np.prod([ps[j] for j in range(n) if j != i])); mw = float(np.prod([mm[j] for j in range(n) if j != i]))
        ev += sec * (1 - ps[i]) * pm * mw
    return ev


def build_ev(C, size, kind, n, pkey, K=10):
    """slip-level EV maximisation among the top-K legs by pkey*mm (distinct team, cap 2, share<=1)."""
    cand = sorted(C, key=lambda c: (-c[pkey] * c["mm"], -c["hre"], c["pid"]))[:K + 4 * n]; slips = []; sets = []; pc = {}
    for _ in range(n):
        best = None
        for combo in itertools.combinations(cand, size):
            ts = {c["team"] for c in combo}; ps = {c["pid"] for c in combo}
            if len(ts) < size or len(ps) < size: continue
            if any(pc.get(c["pid"], 0) >= 2 for c in combo): continue
            if any(len(ps & u) > 1 for u in sets): continue
            ev = slip_ev(kind, combo, [c[pkey] for c in combo])
            if best is None or ev > best[0]: best = (ev, combo, ps)
        if best is None: break
        slips.append(list(best[1])); sets.append(best[2])
        for c in best[1]: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


# ------------------------------------------------------------------ cells and evaluator
CELLS = []; KEYS = {}


def rankpct(x):
    o = np.argsort(np.argsort(x)); return o / max(len(x) - 1, 1)


def mkkey(base, feat=None, A=5.0, lam=None):
    lam = LAM if lam is None else lam
    def f(a, perm=None):
        dev = 0.0
        if feat is not None: dev = a["F"][feat]; dev = dev[perm] if perm is not None else dev
        if base == "sr": return rankpct(a["sr"]) + lam * dev
        return a[base] * np.exp(A * dev)
    return f


def prep_cell(sname, T, rkv):
    sets = S.structure(sname, T, rkv, "sr", "none", "hi"); dk = ("r5hre", "real"); pre = []
    for st in sets:
        pl = S.pool(dk, st["T"], st["RK"], st["veto"], st["excl"]); pd = {}
        for d, C in pl.items():
            if not C: continue
            fe = {nm: np.array([c["F"][nm] for c in C]) for nm in C[0]["F"]}
            pd[d] = dict(C=C, sr=np.array([c["sr"] for c in C]), hre=np.array([c["hre"] for c in C]), ev=np.array([c["ev"] for c in C]), cal=np.array([c["cal"] for c in C]),
                         pe=np.array([c["pe"] for c in C]), pid=[c["pid"] for c in C], F=fe)
        pre.append(pd)
    return dict(name=f"{sname}|T{T:.3f}|rk{rkv}", sets=sets, pre=pre)


def run_cell(ci, kname, seed=None, extras=False):
    cell = CELLS[ci]; spec = KEYS[kname]; nd = len(S.GDAYS); P = np.zeros(nd); Sl = np.zeros(nd)
    ex = dict(nq=np.zeros(nd), mh=np.zeros(nd), ms=np.zeros(nd), pev=np.zeros(nd), pevh=np.zeros(nd)) if extras else None
    for di, d in enumerate(S.GDAYS):
        chosen = []; slips_all = []
        for si, st in enumerate(cell["sets"]):
            a = cell["pre"][si].get(d)
            if a is None: continue
            C = a["C"]
            if extras: ex["nq"][di] += len(C)
            if isinstance(spec, tuple) and spec[0] == "slipev":
                slips = build_ev(C, st["size"], st["kind"], st["n"], spec[1])
            else:
                perm = None
                if seed is not None: perm = np.random.default_rng(seed * 1000003 + di * 31 + si).permutation(len(C))
                sc = spec(a, perm); idx = sorted(range(len(C)), key=lambda i: (-sc[i], -a["hre"][i], a["pid"][i])); Cs = [C[i] for i in idx]
                slips = S.build_set(Cs, st["size"], st["n"], set(), {}, [])
            for cur in slips:
                size = st["size"]; kind = st["kind"]; al = [not l["void"] for l in cur]
                pr = (R.pay("UD", size, kind, cur) if all(al) else R.pay_void("UD", size, kind, cur, al)) - 1.0
                P[di] += pr; Sl[di] += 1; slips_all.append((kind, cur))
        if extras and slips_all:
            ls = [l for _, cur in slips_all for l in cur]; ex["mh"][di] = np.mean([l["hre"] for l in ls]); ex["ms"][di] = np.mean([l["sr"] for l in ls]) / 100.0
            ex["pev"][di] = np.mean([slip_ev(k, cur, [l["cal"] for l in cur]) - 1 for k, cur in slips_all]); ex["pevh"][di] = np.mean([slip_ev(k, cur, [l["hre"] for l in cur]) - 1 for k, cur in slips_all])
    return (P, Sl, ex) if extras else (P, Sl)


def _task(t):
    ci, k, seed, extras = t
    try: return (ci, k, seed, run_cell(ci, k, seed, extras))
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (ci, k, seed, None)


def run_all(tasks):
    out = {}
    with Pool(PROCS) as pl:
        for i, (ci, k, seed, res) in enumerate(pl.imap_unordered(_task, tasks, chunksize=3)):
            out[(ci, k, seed)] = res
            if (i + 1) % 200 == 0: tee(f"{MODE}|PROG {i+1}/{len(tasks)}")
    return out


# ------------------------------------------------------------------ statistics
def masks():
    gd = S.GDAYS; return np.array([d >= SPLIT for d in gd])


def pooled(res, k, seed=None, cells=None):
    cells = range(len(CELLS)) if cells is None else cells
    P = np.array([res[(c, k, seed)][0] for c in cells]); Sl = np.array([res[(c, k, seed)][1] for c in cells]); return P, Sl


def roi_line(P, Sl):
    h2 = masks(); r = lambda m: 100 * P[:, m].sum() / max(Sl[:, m].sum(), 1e-9)
    return 100 * P.sum() / max(Sl.sum(), 1e-9), r(~h2), r(h2)


def pair_stat(Pa, Pb, B=BOOT, blk=7, seed=11):
    """b minus a, units/day averaged over cells; block bootstrap over days. returns mean, ci90, ci95, P(<=0), h1, h2, cells>0"""
    dif = (Pb - Pa); dd = dif.mean(0); n = len(dd); rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]; bs = dd[ix].mean(1)
    h2 = masks(); pc = dif.mean(1)
    return dict(m=float(dd.mean()), l90=float(np.percentile(bs, 5)), h90=float(np.percentile(bs, 95)), l95=float(np.percentile(bs, 2.5)), h95=float(np.percentile(bs, 97.5)), p=float((bs <= 0).mean()), h1=float(dd[~h2].mean()), h2=float(dd[h2].mean()), cpos=int((pc > 0).sum()), nc=len(pc))


def pline(tag, name, q):
    tee(f"{MODE}|{tag}|{name}| du/day {q['m']:+.3f} CI90 [{q['l90']:+.3f},{q['h90']:+.3f}] CI95 [{q['l95']:+.3f},{q['h95']:+.3f}] P(<=0) {q['p']:.3f} | H1 {q['h1']:+.3f} H2 {q['h2']:+.3f} | cells>0 {q['cpos']}/{q['nc']}")


def cell_met(res, ci, k, seed=None):
    P, Sl = res[(ci, k, seed)][:2]; return R4.met(P, Sl, S.GDAYS)


# ------------------------------------------------------------------ MODE M1: trailing keys (task 1 + 2)
def mode_m1():
    base = {"sr": mkkey("sr"), "hre": mkkey("hre"), "ev": mkkey("ev")}
    meths = ["bl10", "ed2", "ed4", "ed8", "res", "opp", "lr", "beta8", "beta16"]
    KEYS.update(base); KEYS["rand"] = lambda a, perm=None: (np.arange(len(a["sr"]), dtype=float) if perm is None else perm.astype(float))
    for b in ("sr", "ev", "hre"):
        for m in meths: KEYS[f"{b}+{m}"] = mkkey(b, m)
    for A in (3.0, 8.0): KEYS[f"ev+bl10_A{int(A)}"] = mkkey("ev", "bl10", A)
    for lam in (1.0, 3.0): KEYS[f"sr+bl10_L{int(lam)}"] = mkkey("sr", "bl10", lam=lam)
    tasks = [(ci, k, None, False) for ci in range(len(CELLS)) for k in KEYS]
    tee(f"{MODE}|{len(CELLS)} cells x {len(KEYS)} keys = {len(tasks)} evals"); res = run_all(tasks)
    prim = [i for i, c in enumerate(CELLS) if c["name"] == "2Px2+4Fx1|T0.550|rk0"][0]
    PB = {k: pooled(res, k)[0] for k in KEYS}; SB = {k: pooled(res, k)[1] for k in KEYS}
    tee(f"{MODE}|=== POOLED over {len(CELLS)} cells (postseason {'IN' if POS else 'OUT'}, placeable-only, real voids) ===")
    for k in KEYS:
        r = roi_line(PB[k], SB[k]); tee(f"{MODE}|KEY {k}| pooled ROI {r[0]:+.1f} (H1 {r[1]:+.1f} H2 {r[2]:+.1f}) slips/day/cell {SB[k].sum(0).mean()/len(CELLS):.2f} | recommended cell: {R4.fm(cell_met(res, prim, k))}")
    for k in KEYS:
        if k in ("sr", "hre", "ev"): continue
        b = k.split("+")[0]
        pline("PAIR", f"{k} minus {b}", pair_stat(PB[b], PB[k]))
        if b != "sr": pline("PAIR", f"{k} minus sr (recommended fill key)", pair_stat(PB["sr"], PB[k]))
    # placebos on trailing keys
    pk = [k for k in KEYS if "+" in k and not k.endswith(("_A3", "_A8", "_L1", "_L3"))]
    ptasks = [(ci, k, s, False) for ci in range(len(CELLS)) for k in pk for s in range(1, NPLC + 1)]
    tee(f"{MODE}|placebo evals {len(ptasks)}"); pres = run_all(ptasks)
    for k in pk:
        ref = k.split("+")[0]; act = pair_stat(PB[ref], PB[k])["m"]; ps = []
        for s in range(1, NPLC + 1):
            Pp = np.array([pres[(ci, k, s)][0] for ci in range(len(CELLS))]); ps.append(float((Pp - PB[ref]).mean()))
        ps = np.array(ps); tee(f"{MODE}|PLACEBO {k} vs {ref}| actual {act:+.3f} | placebo mean {ps.mean():+.3f} sd {ps.std():.3f} max {ps.max():+.3f} | actual beats {int((ps < act).sum())}/{NPLC}")
    rtasks = [(ci, "rand", s, False) for ci in range(len(CELLS)) for s in range(1, NPLC + 1)]; rres = run_all(rtasks)
    for ref in ("sr", "hre", "ev"):
        ds = []; rr = []
        for s in range(1, NPLC + 1):
            Pp = np.array([rres[(ci, "rand", s)][0] for ci in range(len(CELLS))]); Sp = np.array([rres[(ci, "rand", s)][1] for ci in range(len(CELLS))]); ds.append(float((Pp - PB[ref]).mean())); rr.append(roi_line(Pp, Sp)[0])
        tee(f"{MODE}|RANDOM fill order (20 seeds) minus {ref}: du/day mean {np.mean(ds):+.3f} sd {np.std(ds):.3f} min {np.min(ds):+.3f} max {np.max(ds):+.3f} | random pooled ROI mean {np.mean(rr):+.1f} [{np.min(rr):+.1f},{np.max(rr):+.1f}] vs {ref} {roi_line(PB[ref], SB[ref])[0]:+.1f}")
    # key comparisons between methods (best new vs bl10)
    for b in ("ev", "sr"):
        for m in meths[1:]: pline("PAIR-vs-bl10", f"{b}+{m} minus {b}+bl10", pair_stat(PB[f"{b}+bl10"], PB[f"{b}+{m}"]))
    # per-cell primary table lines
    for k in ("sr", "hre", "ev", "sr+bl10", "ev+bl10", "hre+bl10"):
        for ci, c in enumerate(CELLS):
            tee(f"{MODE}|CELL {c['name']}|{k}| {R4.fm(cell_met(res, ci, k))}")


# ------------------------------------------------------------------ MODE M3: calibration and payout-aware keys (task 3)
def mode_m3(legs):
    KEYS.update({"sr": mkkey("sr"), "hre": mkkey("hre"), "ev": mkkey("ev"), "cal": mkkey("cal", A=0.0), "pe": mkkey("pe", A=0.0), "pe+bl10": mkkey("pe", "bl10"), "ev+bl10": mkkey("ev", "bl10"),
                 "slipev_cal": ("slipev", "cal"), "slipev_hre": ("slipev", "hre")})
    tasks = [(ci, k, None, False) for ci in range(len(CELLS)) for k in KEYS]; res = run_all(tasks); PB = {k: pooled(res, k)[0] for k in KEYS}; SB = {k: pooled(res, k)[1] for k in KEYS}
    prim = [i for i, c in enumerate(CELLS) if c["name"] == "2Px2+4Fx1|T0.550|rk0"][0]
    for k in KEYS:
        r = roi_line(PB[k], SB[k]); tee(f"{MODE}|KEY {k}| pooled ROI {r[0]:+.1f} (H1 {r[1]:+.1f} H2 {r[2]:+.1f}) | recommended cell: {R4.fm(cell_met(res, prim, k))}")
    for k in KEYS:
        for ref in ("sr", "hre", "ev"):
            if k != ref: pline("PAIR", f"{k} minus {ref}", pair_stat(PB[ref], PB[k]))
    for k in ("slipev_cal", "slipev_hre", "pe", "pe+bl10"): pline("PAIR", f"{k} minus ev+bl10", pair_stat(PB["ev+bl10"], PB[k]))
    pline("PAIR", "slipev_cal minus slipev_hre (does calibration help the builder)", pair_stat(PB["slipev_hre"], PB["slipev_cal"]))
    pline("PAIR", "cal minus hre (does calibration help the key)", pair_stat(PB["hre"], PB["cal"]))
    pline("PAIR", "pe minus ev (calibrated vs raw expected profit per leg)", pair_stat(PB["ev"], PB["pe"]))
    # calibration diagnostics on pool legs in test window
    seen = set(); ls = []
    for c in CELLS:
        for pd in c["pre"]:
            for d, a in pd.items():
                for l in a["C"]:
                    k = (l["d"], l["pid"], l["b"])
                    if k not in seen: seen.add(k); ls.append(l)
    h = np.array([l["hre"] for l in ls]); cl = np.array([l["cal"] for l in ls]); w = np.array([l["won"] for l in ls]); mm = np.array([l["mm"] for l in ls])
    tee(f"{MODE}|CALDIAG qualified-pool legs n={len(ls)}: mean hre {h.mean():.4f} mean cal {cl.mean():.4f} realised win {w.mean():.4f} | Brier hre {np.mean((h-w)**2):.5f} cal {np.mean((cl-w)**2):.5f} | realised v=won*mm {np.mean(w*mm):.4f} vs hre*mm {np.mean(h*mm):.4f} vs cal*mm {np.mean(cl*mm):.4f}")
    qs = np.quantile(h, np.linspace(0, 1, 6))
    for i in range(5):
        m = (h >= qs[i]) & (h <= qs[i + 1]); tee(f"{MODE}|CALBIN hre quintile {i+1} [{qs[i]:.3f},{qs[i+1]:.3f}] n={int(m.sum())}: hre {h[m].mean():.4f} cal {cl[m].mean():.4f} won {w[m].mean():.4f}")
    fam = collections.defaultdict(list)
    for l in ls: fam[FAM.get(l["b"][1], "oth")].append(l)
    for f, L in sorted(fam.items()):
        tee(f"{MODE}|CALFAM {f} n={len(L)}: hre {np.mean([l['hre'] for l in L]):.4f} cal {np.mean([l['cal'] for l in L]):.4f} won {np.mean([l['won'] for l in L]):.4f}")
    # flat-v regime check: realised v by rank inside qualified pools
    byr = collections.defaultdict(list)
    for l in ls: byr[min(l["rk"], 5)].append(l["won"] * l["mm"])
    for r_ in sorted(byr): tee(f"{MODE}|VBYRANK rk{r_} n={len(byr[r_])} realised v {np.mean(byr[r_]):.4f}")


# ------------------------------------------------------------------ MODE M5: daily adaptivity (task 5)
def rankcorr(x, y):
    if len(x) < 10: return float("nan")
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y)); return float(np.corrcoef(rx, ry)[0, 1])


def stake_vec(feat, bet, g, lo, hi=1.5, warm=30):
    s = np.ones(len(feat)); hist = []
    for i in range(len(feat)):
        if not bet[i]: continue
        if len(hist) >= warm:
            m = np.mean(hist); sd = np.std(hist) + 1e-9; s[i] = min(hi, max(lo, 1 + g * (feat[i] - m) / sd))
        hist.append(feat[i])
    return s


def mode_m5():
    KEYS.update({"sr": mkkey("sr"), "ev": mkkey("ev"), "hre": mkkey("hre"), "sr+bl10": mkkey("sr", "bl10"), "ev+bl10": mkkey("ev", "bl10")})
    if E("KEYSET", "1") == "2": KEYS.clear(); KEYS.update({"cal": mkkey("cal", A=0.0), "pe": mkkey("pe", A=0.0), "cal+bl10": mkkey("cal", "bl10"), "sr+lr": mkkey("sr", "lr")})
    tasks = [(ci, k, None, True) for ci in range(len(CELLS)) for k in KEYS]; res = run_all(tasks); h2 = masks(); rng = np.random.default_rng(77)
    for k in KEYS:
        for ci, c in enumerate(CELLS):
            if c["name"] not in ("2Px2+4Fx1|T0.550|rk0", "4Fx3|T0.550|rk0"): continue
            P, Sl, ex = res[(ci, k, None)]; bet = Sl > 0
            if bet.sum() < 60: continue
            prof_slip = np.where(bet, P / np.maximum(Sl, 1), 0.0)
            for fn in ("nq", "mh", "ms", "pev", "pevh"):
                tee(f"{MODE}|CORR {c['name']}|{k}| feat {fn}: spearman with realised profit/slip: all {rankcorr(ex[fn][bet], prof_slip[bet]):+.3f} H1 {rankcorr(ex[fn][bet & ~h2], prof_slip[bet & ~h2]):+.3f} H2 {rankcorr(ex[fn][bet & h2], prof_slip[bet & h2]):+.3f}")
    # stake rules: pooled over the 12 cells (stake per cell-day by that cell's own feature)
    for k in KEYS:
        for fn in ("pev", "pevh", "mh", "ms", "nq"):
            for g in (0.25, 0.5, 1.0):
                for lo in (0.5, 0.0):
                    dif = []; flat = []; sc = []; cnt = 0; ssum = 0; sw = 0
                    for ci in range(len(CELLS)):
                        P, Sl, ex = res[(ci, k, None)]; bet = Sl > 0
                        if bet.sum() < 60: continue
                        s = stake_vec(ex[fn], bet, g, lo); mean_s = s[bet].mean(); sn = s / mean_s
                        dif.append((sn - 1) * P); flat.append(P); sc.append((s * P, s * Sl, P, Sl))
                    if not dif: continue
                    dif = np.array(dif); dd = dif.mean(0); n = len(dd); nb = int(np.ceil(n / 7)); st = rng.integers(0, n, (BOOT, nb)); ix = ((st[:, :, None] + np.arange(7)[None, None, :]) % n).reshape(BOOT, -1)[:, :n]; bs = dd[ix].mean(1)
                    wroi = 100 * sum(x[0].sum() for x in sc) / max(sum(x[1].sum() for x in sc), 1e-9); froi = 100 * sum(x[2].sum() for x in sc) / max(sum(x[3].sum() for x in sc), 1e-9)
                    # placebo: shuffle the stake path across bet days (same cell), 100 draws
                    pl = []
                    for _ in range(100):
                        tot = 0.0
                        for ci in range(len(CELLS)):
                            P, Sl, ex = res[(ci, k, None)]; bet = Sl > 0
                            if bet.sum() < 60: continue
                            s = stake_vec(ex[fn], bet, g, lo); mean_s = s[bet].mean(); sn = s / mean_s; idx = np.where(bet)[0]; sp = sn.copy(); sp[idx] = sn[rng.permutation(idx)]; tot += ((sp - 1) * P).mean()
                        pl.append(tot / len(CELLS))
                    pl = np.array(pl)
                    tee(f"{MODE}|STAKE key {k} feat {fn} g={g} lo={lo} cap1.5| flat ROI {froi:+.1f} stake-weighted ROI {wroi:+.1f} | extra u/day at equal mean stake {dd.mean():+.3f} CI90 [{np.percentile(bs,5):+.3f},{np.percentile(bs,95):+.3f}] P(<=0) {(bs<=0).mean():.3f} | H1 {dd[~h2].mean():+.3f} H2 {dd[h2].mean():+.3f} | placebo mean {pl.mean():+.3f} max {pl.max():+.3f} beats {int((pl<dd.mean()).sum())}/100")
    # scaled-series metrics for the recommended cell and pooled (stake normalised to mean 1 over bet days; cap 1.5 before normalisation)
    for k in KEYS:
        for fn in ("mh", "pevh", "ms", "pev"):
            for g, lo in ((0.5, 0.5), (1.0, 0.5)):
                for ci, c in enumerate(CELLS):
                    if c["name"] not in ("2Px2+4Fx1|T0.550|rk0", "4Fx3|T0.550|rk0"): continue
                    P, Sl, ex = res[(ci, k, None)]; bet = Sl > 0; sv = stake_vec(ex[fn], bet, g, lo); sn = sv / sv[bet].mean()
                    tee(f"{MODE}|SCALED {c['name']}|{k}|feat {fn} g={g} lo={lo}| flat: {R4.fm(R4.met(P, Sl, S.GDAYS))} || scaled: {R4.fm(R4.met(sn * P, sn * Sl, S.GDAYS))} | max/mean stake {sn.max():.2f}")
    # skip-weak-days for reference (bottom 20% by feature, as-of)
    for fn in ("pev", "mh"):
        dif = []
        for ci in range(len(CELLS)):
            P, Sl, ex = res[(ci, "sr", None)]; bet = Sl > 0; s = np.ones(len(P)); hist = []
            for i in range(len(P)):
                if not bet[i]: continue
                if len(hist) >= 30 and ex[fn][i] <= np.quantile(hist, .2): s[i] = 0.0
                hist.append(ex[fn][i])
            dif.append((s / s[bet].mean() - 1) * P)
        dd = np.array(dif).mean(0); tee(f"{MODE}|SKIP20 feat {fn} (sr key): extra u/day at equal mean stake {dd.mean():+.3f}")


# ------------------------------------------------------------------ MODE M4: Sleeper / Fliff own-board break-even thresholds (task 4)
def wilson(k, n, z=1.645):
    if n == 0: return (float("nan"), float("nan"))
    p = k / n; den = 1 + z * z / n; c = p + z * z / (2 * n); a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return ((c - a) / den, (c + a) / den)


def mode_m4(conn):
    FR = {3: 1 / 3, 4: .25, 5: .2, 6: .08}   # PrizePicks-like second-tier / top ratio for Flex
    for app in ("sleeper", "fliff"):
        rows = conn.execute("""select game_date, side, prop, line_type, won, mult, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded where app=%s and hit_rate_est is not null and won is not null and mult is not null and line_type='regular' and game_date<=%s""", (app, S.DEND)).fetchall()
        by = collections.defaultdict(list)
        for d, s, p, lt, w, m, h, pid in rows: by[(d, s, p)].append(dict(d=d, pid=pid, hre=float(h), won=float(w), mult=float(m), mm=float(m), void=False, b=(s, p, lt), sr=float(h), ev=float(h) * float(m)))
        tee(f"{MODE}|{app}: {len(rows)} regular graded legs, {len({r[0] for r in rows})} days, mean mult {np.mean([r[5] for r in rows]):.3f}")
        for pn, (RKP, HT) in {"P1 rk<=5 hre>=.55": (5, .55), "P2 rk<=3 hre>=.58": (3, .58), "P3 rk<=7 hre>=.53": (7, .53)}.items():
            for kn in ("hre", "ev"):
                day = collections.defaultdict(list)
                for (d, s, p), L in by.items():
                    L.sort(key=lambda c: (-c["hre"], c["pid"]))
                    for i, c in enumerate(L[:RKP]):
                        if c["hre"] >= HT:
                            t = S.team_of(c["pid"], d)
                            if t is not None: day[d].append(dict(c, team=t))
                for size in (2, 3, 4, 5, 6):
                    NS = 3; res = []
                    for d, C in day.items():
                        Cs = sorted(C, key=lambda c: (-c[kn], -c["hre"], c["pid"]))
                        for cur in S.build_set(Cs, size, NS, set(), {}, []): res.append(cur)
                    N = len(res)
                    if N < 30: tee(f"{MODE}|M4 {app} {pn} key {kn} {size}-pick: only {N} slips"); continue
                    hits = np.array([sum(l["won"] for l in cur) for cur in res]); allh = int((hits == size).sum()); nm1 = int((hits == size - 1).sum()); f = allh / N; g1 = nm1 / N
                    lo, hi = wilson(allh, N); pm = np.array([np.prod([l["mult"] for l in cur]) for cur in res]); pw = pm * (hits == size)
                    cstar = N / max(pw.sum(), 1e-9); roi1 = 100 * (pw.sum() / N - 1); pbar = np.mean([l["hre"] for cur in res for l in cur]); vbar = np.mean([l["won"] * l["mult"] for cur in res for l in cur]); mbar = np.mean([l["mult"] for cur in res for l in cur])
                    flat = f"flat Power break-even X* {1/f:.2f}x [{1/hi:.2f},{1/lo:.2f}]" if allh else "no all-hit slip"
                    flex = ""
                    if size in FR: flex = f" | Flex top* (2nd tier = {FR[size]:.2f} x top, exactly {size-1} hits freq {g1:.3f}) {1/(f+FR[size]*g1):.2f}x"
                    tee(f"{MODE}|M4 {app}|{pn}|key {kn}|{size}-pick: slips {N} ({N/len(day):.1f}/day, {len(day)} days) mean p {pbar:.3f} realised hit {np.mean(hits)/size:.3f} all-hit {f:.4f} [{lo:.4f},{hi:.4f}] | {flat}{flex} | product-of-mult payout: ROI@c=1 {roi1:+.1f}% break-even fraction c* {cstar:.3f} (mean leg mult {mbar:.2f}, realised leg v {vbar:.3f})")
        # per-leg thresholds: required leg hit prob vs payout multiple
    tee(f"{MODE}|M4 REQUIRED p per leg (equal legs) for flat Power payout X: " + "; ".join(f"{n}-pick X=" + "/".join(f"{x}x:{(1/x)**(1/n):.3f}" for x in ({2: (2.5, 3, 3.5), 3: (5, 6, 7), 4: (8, 10, 12), 5: (15, 20, 25), 6: (25, 37.5, 50)}[n])) for n in (2, 3, 4, 5, 6)))


# ------------------------------------------------------------------ main
def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per
    if MODE == "M4":
        tee(f"{MODE}|start"); mode_m4(conn); tee(f"{MODE}|DONE {time.time()-t0:.0f}s"); return
    raw, lines, nv, nfl = load_all(conn); S.RAW = raw
    tee(f"{MODE}|loaded {len(raw)} UD legs ({nv} void), placeable filter dropped {nfl}, postseason {'IN' if POS else 'OUT'}, placeable-only {PLACE}, DEND {S.DEND} in {time.time()-t0:.0f}s")
    S.build_datasets(["r5hre"], ["real"]); legs = S.DS[("r5hre", "real")]["legs"]; tee(f"{MODE}|dataset legs {len(legs)} days {len(S.GDAYS)} {S.GDAYS[0]}..{S.GDAYS[-1]}")
    build_feats(conn, raw, lines, legs); attach_cal(raw, legs)
    for sname in ("2Px2+4Fx1", "4Fx3"):
        for T in (.545, .55, .555):
            for rkv in (0, 1): CELLS.append(prep_cell(sname, T, rkv))
    tee(f"{MODE}|cells ready {len(CELLS)} in {time.time()-t0:.0f}s")
    {"M1": mode_m1, "M3": lambda: mode_m3(legs), "M5": mode_m5}[MODE]()
    tee(f"{MODE}|DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
