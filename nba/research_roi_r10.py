#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 10 (internal data analysis), 2026-12-22.
Self-contained engine (does NOT import the r6-r9 engines; its own as-of calibration, slip builder and void-aware evaluator) so that
every app (UD, PP, Sleeper, Fliff) and every line type (regular, PP goblin/demon) is handled by one code path.
Output table nba_research.x_roi_r10_lines (run, mode, ts, line). Read-only on every other table.
Data: nba_research.legs_graded UNION legs_graded_live (graded rows + live voids), 2025-10-21..DEND (default 2026-12-21), postseason (04-14..06-30) skipped.
IN-SAMPLE (IS) = eval days 2026-01-01..2026-12-12, HOLDOUT (HO) = 12-13..12-21; monthly as-of snapshots (training rows strictly before the 1st of each month), nothing re-fitted in HO.
UD universe is placeable-only (ud_line_flags prediction_market/hide dropped, as r8/r9).
Payouts (same conventions as research_structure_r2): UD Power2 = 3.5*prod(mm), UD Flex 3-6 tables; PP/Sleeper/Fliff = PP Power/Flex tables with mm=1 (Sleeper/Fliff payouts UNCONFIRMED = PP proxy);
PP goblin/demon: Power-k = PPP[k]*prod(mm), mm = leg mult/1.7857 (formula INFERRED, unconfirmed). Void: known void legs -> reduced slip; otherwise iid 3.5% void expectation (<=1 void exact, rest refund).
MODE: T1 depth | T2 derived lines | T3 weighting | T4 PP goblin/demon | CHK sanity (UD2 n10 reproduction vs r9)
Env: MODE RUN DEND SAMPLE(=1 for smoke test, restricts to Nov-Dec)"""
import os, sys, math, re, unicodedata, collections, datetime as dt, time
import numpy as np, psycopg

E = os.environ.get; D = dt.date.fromisoformat
MODE = E("MODE", "CHK"); RUN = E("RUN", "r10"); DEND = D(E("DEND", "2026-12-21")); SAMPLE = E("SAMPLE", "0") == "1"
WF0 = D("2026-01-01"); SPLIT = D("2026-07-01"); ISEND = D("2026-12-12"); HOLD0 = D("2026-12-13"); PO0 = D("2026-04-14"); PO1 = D("2026-06-30")
VOIDP = 0.035; BASEMM = 1.7857142857
APPS = {"underdog": 0, "prizepicks": 1, "sleeper": 2, "fliff": 3}; ANAME = ["UD", "PP", "SL", "FL"]
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r10_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r10_lines(run,mode,line) values (%s,%s,%s)", (RUN, MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


def norm(n):
    n = unicodedata.normalize("NFKD", str(n or "")).encode("ascii", "ignore").decode().lower(); n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", n); return re.sub(r"[^a-z0-9]", "", n)


PROP2MKT = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals",
            "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists", "points_q1": "player_points_q1",
            "rebounds_q1": "player_rebounds_q1", "assists_q1": "player_assists_q1", "points_h1": "player_points_h1", "pra_h1": "player_1h_pts_+_rebs_+_asts", "fantasy_score": "player_fantasy_points",
            "double_double": "player_to_record_a_double_double", "triple_double": "player_to_record_a_triple_double"}
FAMN = {"points": 0, "rebounds": 1, "assists": 2, "threes_made": 3, "pra": 4, "pts_reb": 4, "pts_ast": 4, "reb_ast": 4, "steals": 5, "blocks": 5, "stocks": 5}
LTS = ["regular", "goblin", "demon", "lower_payout", "higher_payout"]
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}


# ================================================================== payouts / evaluator
def pay(price, n, kind, mm, won):
    h = int(sum(won))
    if price == "PP": return PPF[n].get(h, 0.0) if kind == "F" else (PPP[n] if h == n else 0.0)
    if price == "GD": return PPP[n] * float(np.prod(mm)) if h == n else 0.0
    if price == "PM":
        mmall = float(np.prod(mm)); mmw = float(np.prod([m for m, w in zip(mm, won) if w]))
        if kind == "F": v = PPF[n].get(h, 0.0); return v * (mmall if h == n else mmw)
        return PPP[n] * mmall if h == n else 0.0
    mmall = float(np.prod(mm)); mmw = float(np.prod([m for m, w in zip(mm, won) if w]))
    if kind == "P": return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]; return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(h, 0.0) * (mmall if h == n else mmw)


def pay_void(price, size, kind, mm, won, alive):
    m2 = [m for m, a in zip(mm, alive) if a]; w2 = [w for w, a in zip(won, alive) if a]; n2 = len(m2)
    if n2 < 2: return 1.0
    if n2 == size: return pay(price, size, kind, m2, w2)
    k2 = "P" if (kind == "F" and n2 == 2) else kind
    if price == "UD" and k2 == "F" and n2 not in FLEX and n2 not in (5, 6): k2 = "P"
    return pay(price, n2, k2, m2, w2)


def slip_ev(price, k, kind, mm, won):
    """expected payout of one slip (won: 1/0/nan=void-known)"""
    alive = [not (w != w) for w in won]; w0 = [0 if w != w else int(w) for w in won]
    if not all(alive): return pay_void(price, k, kind, mm, w0, alive)
    a = pay(price, k, kind, mm, w0); q = 1 - VOIDP; e = a * q ** k; ps = VOIDP * q ** (k - 1)
    for i in range(k):
        al = [j != i for j in range(k)]; e += ps * pay_void(price, k, kind, mm, w0, al)
    return e + (1 - q ** k - k * ps) * 1.0


def pfor(app, price):
    if price in ("GD",): return price
    return "UD" if app == 0 else ("PP" if app == 1 else "PM")


def parse_struct(s):
    """'UD2P' 'UD4F' 'PP3F' 'SL5F' ... -> (price, k, kind)"""
    return ("UD" if s[:2] == "UD" else ("GD" if s[:2] == "GD" else "PP")), int(s[2]), s[3]


# ================================================================== data
class Data: pass


def load(conn, gd=False):
    t0 = time.time(); X = Data(); lts = "('regular','goblin','demon')" if gd else "('regular')"
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    FL = {}
    for d, p, bm, l, pr, h in conn.execute("""select game_date, player, base_market, line, bool_or(coalesce(prediction_market,false)), bool_or(coalesce(hide,false)) from (
        select game_date, player, base_market, line, prediction_market, hide, fetched_at, max(fetched_at) over (partition by game_date, player, base_market, line) mx from nba_market.ud_line_flags) t
        where fetched_at=mx group by 1,2,3,4"""): FL[(d, norm(p), bm, round(float(l), 2))] = bool(pr or h)
    cols = "game_date, app, replace(player_id,'nba_',''), prop, side, line_type, line, hit_rate_est, mult, won"
    ltsel = ("line_type in ('goblin','demon')" if gd else "(line_type='regular' or (app='underdog' and line_type='lower_payout'))")
    g = conn.execute(f"select {cols}, false from nba_research.legs_graded where game_date>=date '2025-10-01' and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null and {ltsel}", (DEND,)).fetchall()
    gl = conn.execute(f"select {cols}, coalesce(voided,false) from nba_research.legs_graded_live where game_date>=date '2025-10-01' and game_date<=%s and hit_rate_est is not null and mult is not null and {ltsel} and (won is not null or coalesce(voided,false))", (DEND,)).fetchall()
    rows = g + gl
    if SAMPLE: rows = [r for r in rows if r[0] >= D("2026-10-20")]
    n = len(rows); tee(f"LOAD|rows {n} (graded {len(g)}, live {len(gl)}) gd={gd} {time.time()-t0:.0f}s")
    pidmap = {}; propmap = {}
    D_ = np.zeros(n, np.int32); A = np.zeros(n, np.int8); PID = np.zeros(n, np.int32); PR = np.zeros(n, np.int16); SD = np.zeros(n, np.int8); LT = np.zeros(n, np.int8)
    LN = np.zeros(n); H = np.zeros(n); MM = np.zeros(n); W = np.zeros(n); VD = np.zeros(n, bool); PLC = np.ones(n, bool); keep = np.ones(n, bool)
    for i, (d, app, pid, prop, side, lt, ln, h, m, w, v) in enumerate(rows):
        D_[i] = d.toordinal(); A[i] = APPS[app]; PID[i] = pidmap.setdefault(pid, len(pidmap)); PR[i] = propmap.setdefault(prop, len(propmap)); SD[i] = 1 if side == "Under" else 0; LT[i] = LTS.index(lt)
        LN[i] = float(ln) if ln is not None else np.nan; H[i] = float(h); MM[i] = float(m) / BASEMM; W[i] = np.nan if (v or w is None) else float(w); VD[i] = bool(v)
        if PO0 <= d <= PO1: keep[i] = False
        if app == "underdog" and d >= D("2026-10-20") and ln is not None:
            bm = PROP2MKT.get(prop); nm = names.get(pid)
            if bm and nm is not None and FL.get((d, norm(nm), bm, round(float(ln), 2))): PLC[i] = False
    X.pidmap = pidmap; X.props = [None] * len(propmap)
    for k, v in propmap.items(): X.props[v] = k
    fam = np.array([FAMN.get(p, 6) for p in X.props], np.int8); X.fam_of_prop = fam
    # game ids
    gm = {}
    for pid, d, gid, tm in conn.execute("select replace(player_id,'nba_',''), game_date, game_id, team_id from nba_stats.player_game_log where game_date>=date '2025-10-01'"):
        if pid in pidmap: gm[(pidmap[pid], d.toordinal())] = (gid, tm)
    gidmap = {}; tmap = {}; GID = np.zeros(n, np.int64); TID = np.zeros(n, np.int64); nomap = 0
    for i in range(n):
        k = gm.get((int(PID[i]), int(D_[i])))
        if k is not None: GID[i] = gidmap.setdefault(k[0], len(gidmap)); TID[i] = tmap.setdefault(k[1], len(tmap))
        else: GID[i] = -1 - int(PID[i]); TID[i] = -1 - int(PID[i]); nomap += 1
    tee(f"LOAD|rows without game/team mapping {nomap}")
    ok = keep & PLC & (D_ >= 0)
    for nm_, arr in (("D", D_), ("A", A), ("PID", PID), ("PR", PR), ("SD", SD), ("LT", LT), ("LN", LN), ("H", H), ("MM", MM), ("W", W), ("VD", VD), ("GID", GID), ("TID", TID)): setattr(X, nm_, arr[ok])
    X.n = int(ok.sum()); X.FAM = fam[X.PR]
    o = np.argsort(X.D, kind="stable")
    for nm_ in ("D", "A", "PID", "PR", "SD", "LT", "LN", "H", "MM", "W", "VD", "GID", "TID", "FAM"): setattr(X, nm_, getattr(X, nm_)[o])
    X.days = sorted(set(int(d) for d in X.D)); X.dstart = {}
    ud = np.unique(X.D, return_index=True)
    for d, s in zip(*ud): X.dstart[int(d)] = int(s)
    ends = list(ud[1][1:]) + [X.n]
    X.dslice = {int(d): (int(s), int(e)) for d, s, e in zip(ud[0], ud[1], ends)}
    X.LB = np.ones(X.n, np.int8); pre = X.D < WF0.toordinal()
    for pi_ in range(len(X.props)):
        m_ = pre & (X.PR == pi_) & (X.LN == X.LN)
        if m_.sum() >= 200:
            q1, q2 = np.quantile(X.LN[m_], [1 / 3, 2 / 3]); a_ = (X.PR == pi_) & (X.LN == X.LN); X.LB[a_] = np.where(X.LN[a_] <= q1, 0, np.where(X.LN[a_] > q2, 2, 1))
    X.RANK = np.zeros(X.n, np.int16); X.CELL = (X.SD.astype(np.int64) * len(X.props) + X.PR) * 5 + X.LT
    for d, (a_, b_) in X.dslice.items():
        ix = np.arange(a_, b_); o2 = np.lexsort((X.PID[ix], -X.H[ix], X.CELL[ix], X.A[ix])); ix = ix[o2]; ck = X.CELL[ix] * 8 + X.A[ix]
        st = np.r_[True, ck[1:] != ck[:-1]]; grp = np.cumsum(st) - 1; first = np.flatnonzero(st); X.RANK[ix] = np.arange(len(ix)) - first[grp] + 1
    X.eval_days = [d for d in X.days if d >= WF0.toordinal() and not (PO0.toordinal() <= d <= PO1.toordinal())]
    tee(f"LOAD|usable {X.n}, eval days {len(X.eval_days)}, placeable-dropped {int((~PLC & keep).sum())}, {time.time()-t0:.0f}s")
    return X


def season_of(dordinal): return 0 if dordinal < SPLIT.toordinal() else 1


def seg_weights(Dtr, month_start):
    """owner mandate W_POST/W_PRE/W_LAST/W_OLD = 1/.25/.25/.1 by season x (before/after Nov 7)"""
    si = season_of(month_start); gs = (Dtr >= SPLIT.toordinal()).astype(int)
    nov7 = np.where(gs == 0, D("2025-11-07").toordinal(), D("2026-11-07").toordinal()); post = Dtr >= nov7
    return np.where(gs == si, np.where(post, 1.0, 0.25), np.where(gs == si - 1, 0.25, 0.1))


_CALC = {}


def pav_fit(x, y, w, nb=40):
    o = np.argsort(x); x, y, w = x[o], y[o], w[o]; edges = np.unique(np.quantile(x, np.linspace(0, 1, nb + 1)))
    g = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2); xs = []; ys = []; ws = []
    for b in range(len(edges) - 1):
        m = g == b
        if m.sum() == 0: continue
        ws.append(w[m].sum()); xs.append((x[m] * w[m]).sum() / ws[-1]); ys.append((y[m] * w[m]).sum() / ws[-1])
    st = []
    for xi, yi, wi in zip(xs, ys, ws):
        st.append([yi, wi, xi, xi])
        while len(st) > 1 and st[-2][0] > st[-1][0]:
            b = st.pop(); a = st.pop(); ww = a[1] + b[1]; st.append([(a[0] * a[1] + b[0] * b[1]) / ww, ww, a[2], b[3]])
    px = []; py = []
    for yv, wv, lo, hi in st: px += [lo, hi]; py += [yv, yv]
    return np.array(px), np.array(py)


def calibrate(X, app, wt, train, k1=150.0, k2=150.0, lt=0, iso=1):
    """as-of monthly hier calibration. p[i] for rows of `app` (lt filter) from WF0; elig[i] = prop/side cell has >= 60 graded training legs.
    wt: 0 flat, 1 owner weights. train: 'own' (the app's own rows), 'donor' (UD+PP rows only), 'all'."""
    lt = (0, 3) if (lt == 0 and app == 0) else ((lt,) if not isinstance(lt, tuple) else lt)
    key = (app, wt, train, lt, X.n, iso, k1, k2)
    if key in _CALC: return _CALC[key]
    p = np.full(X.n, np.nan); el = np.zeros(X.n, bool); ngr = X.W == X.W
    appmask = X.A == app; ltm = np.isin(X.LT, lt)
    months = sorted(set((dt.date.fromordinal(int(d)).year, dt.date.fromordinal(int(d)).month) for d in X.days if int(d) >= WF0.toordinal()))
    trapps = {"own": [app], "donor": [0, 1], "all": [0, 1, 2, 3]}[train]
    trm_base = ngr & np.isin(X.LT, (0, 3) if lt == (0, 3) or lt == (0,) else lt) & np.isin(X.A, trapps)
    for (y, m) in months:
        st = dt.date(y, m, 1).toordinal(); en = dt.date(y + (m == 12), m % 12 + 1, 1).toordinal()
        ev = np.where(appmask & ltm & (X.D >= st) & (X.D < en))[0]
        if len(ev) == 0: continue
        tr = np.where(trm_base & (X.D < st))[0]
        if len(tr) < 200:
            continue
        w = seg_weights(X.D[tr], st) if wt else np.ones(len(tr)); h_tr = X.H[tr].copy(); h_ev = X.H[ev].copy()
        if iso:
            for f in range(7):
                for sd_ in (0, 1):
                    mt = (X.FAM[tr] == f) & (X.SD[tr] == sd_)
                    if mt.sum() < 500: continue
                    xs, ys = pav_fit(X.H[tr][mt], X.W[tr][mt], w[mt]); h_tr[mt] = np.interp(X.H[tr][mt], xs, ys); me = (X.FAM[ev] == f) & (X.SD[ev] == sd_); h_ev[me] = np.interp(X.H[ev][me], xs, ys)
            h_tr = np.clip(h_tr, .02, .98); h_ev = np.clip(h_ev, .02, .98)
        res = X.W[tr] - h_tr
        k1i = (X.FAM[tr].astype(int) * 2 + X.SD[tr]) * 5 + X.LT[tr]; sw = np.bincount(k1i, weights=w * res, minlength=70); nw = np.bincount(k1i, weights=w, minlength=70); da1 = sw / (nw + k1)
        r2 = res - da1[k1i]; k2i = k1i * 3 + X.LB[tr]; npr = 70 * 3
        sw2 = np.bincount(k2i, weights=w * r2, minlength=npr); nw2 = np.bincount(k2i, weights=w, minlength=npr); da2 = sw2 / (nw2 + k2); cnt = np.bincount(k2i, minlength=npr)
        e1 = (X.FAM[ev].astype(int) * 2 + X.SD[ev]) * 5 + X.LT[ev]; e2 = e1 * 3 + X.LB[ev]; e2p = X.PR[ev].astype(int) * 2 + X.SD[ev]
        p[ev] = np.clip(h_ev + da1[e1] + da2[e2], 0.02, 0.98); el[ev] = np.bincount(X.PR[tr].astype(int) * 2 + X.SD[tr], minlength=len(X.props) * 2)[e2p] >= 60
    _CALC[key] = (p, el); return p, el


_QC = {}
QDEF = {"m": "cell", "wt": 0}


def cell_qual(X, app, wt, train, T, vm=1.0, RKM=7, nmin=60, lt_any=True):
    """builder-style qualification: per (side, prop, line_type) cell and cumulative rank r (by hre within day/cell), as-of monthly snapshot, weighted mean of won*mm*vm over
    graded training legs with rank<=r (n>=60 raw); the cell qualifies up to the largest r whose mean >= T. Returns per-row maxr (0 = not qualified).
    wt=1: owner weights W_POST/W_PRE/W_LAST/W_OLD = 1/.25/.25/.1 (season x before/after Nov 7); wt=0 flat."""
    key = (app, wt, train, round(T, 4), vm, X.n)
    if key in _QC: return _QC[key]
    qr = np.zeros(X.n, np.int8); ngr = X.W == X.W; appmask = X.A == app; trapps = {"own": [app], "donor": [0, 1], "all": [0, 1, 2, 3]}[train]; base = ngr & np.isin(X.A, trapps) & (X.RANK <= RKM)
    nc = int(X.CELL.max()) + 1
    months = sorted(set((dt.date.fromordinal(int(d)).year, dt.date.fromordinal(int(d)).month) for d in X.days if int(d) >= WF0.toordinal()))
    for (y, m) in months:
        st = dt.date(y, m, 1).toordinal(); en = dt.date(y + (m == 12), m % 12 + 1, 1).toordinal(); ev = np.where(appmask & (X.D >= st) & (X.D < en))[0]
        if len(ev) == 0: continue
        tr = np.where(base & (X.D < st))[0]
        if len(tr) < 200: continue
        w = seg_weights(X.D[tr], st) if wt else np.ones(len(tr)); v = X.W[tr] * X.MM[tr] * vm; rk = X.RANK[tr]; c = X.CELL[tr]; best = np.zeros(nc, np.int8)
        for r in range(1, RKM + 1):
            mk = rk <= r; nr = np.bincount(c[mk], minlength=nc); nw = np.bincount(c[mk], weights=w[mk], minlength=nc); sv = np.bincount(c[mk], weights=(w * v)[mk], minlength=nc)
            ok_ = (nr >= nmin) & (nw > 0) & (sv / np.maximum(nw, 1e-9) >= T); best[ok_] = r
        qr[ev] = best[X.CELL[ev]]
    _QC[key] = qr; return qr


# ================================================================== pool + slip builder
def day_pool(X, d, app, p, el, T, RK, side, lt=0, vmin=None, rankkey=None, rankby=None, qa=None):
    """qualified legs for the day: list of dict(i, p, pid, gid)"""
    s, e = X.dslice[d]; idx = np.arange(s, e); idx = idx[(X.A[idx] == app) & np.isin(X.LT[idx], (0, 3) if (app == 0 and lt == 0) else (lt,)) & (p[idx] == p[idx])]
    if qa is None and QDEF["m"] == "cell" and vmin is None and rankkey is None and lt == 0: qa = cell_qual(X, app, QDEF["wt"], "own" if app < 2 else "donor", T)
    if qa is None: idx = idx[el[idx]]
    if side == "U": idx = idx[X.SD[idx] == 1]
    elif side == "O": idx = idx[X.SD[idx] == 0]
    if len(idx) == 0: return []
    sc = p[idx] if rankkey is None else rankkey[idx]
    if qa is not None: q = (X.RANK[idx] <= np.minimum(qa[idx], RK))
    elif vmin is None: q = sc >= T
    else: q = sc >= vmin
    idx = idx[q]; sc = sc[q]
    if len(idx) == 0: return []
    o = np.argsort(-(sc if rankby is None else rankby[idx]), kind="stable"); cnt = collections.Counter(); out = []; seenp = set()
    for j in o:
        i = int(idx[j]); g = (int(X.PR[i]), int(X.SD[i]))
        if qa is None:
            if cnt[g] >= RK: continue
            cnt[g] += 1
        out.append(dict(i=i, p=float(sc[j]), pid=int(X.PID[i]), gid=int(X.GID[i]), tid=int(X.TID[i]), pr=int(X.PR[i]), sd=int(X.SD[i])))
    return out


def build(L, k, nmax, cap, share=1, gcap=2, team=True):
    """greedy slip builder: top-p first, per-leg use cap, <= `share` shared legs between any two slips, <= gcap legs from one game per slip, distinct players per slip"""
    if len(L) < k: return []
    uses = [0] * len(L); slips = []; seen = set()
    while len(slips) < nmax:
        found = None
        for first in range(len(L)):
            if uses[first] >= cap: continue
            cur = [first]
            for j in range(len(L)):
                if len(cur) == k: break
                if j == first or j in cur or uses[j] >= cap: continue
                if any(L[j]["pid"] == L[c]["pid"] for c in cur): continue
                if team and any(L[j].get("tid", -9) == L[c].get("tid", -8) for c in cur): continue
                if sum(1 for c in cur if L[c]["gid"] == L[j]["gid"]) >= gcap: continue
                cur.append(j)
            if len(cur) < k: continue
            ks = frozenset(cur)
            if ks in seen and share < k: continue
            if any(len(ks & s2) > share for s2 in slips): continue
            found = ks; break
        if found is None: break
        slips.append(found); seen.add(found)
        for c in found: uses[c] += 1
    return slips


def eval_day(X, L, slips, price, k, kind):
    x = 0.0
    for sl in slips:
        legs = [L[c]["i"] for c in sl]; mm = [1.0 if price == "PP" else float(X.MM[i]) for i in legs]; won = [float(X.W[i]) for i in legs]  # PM/UD/GD use leg mult
        x += slip_ev(price, k, kind, mm, won) - 1.0
    return x


# ================================================================== run a set over days
def run_set(X, app, struct, T, RK, n, cap, side="U", wt=0, train="own", share=1, lt=0, vmin_fn=None, rankkey=None, p=None, el=None, gcap=2, poolmod=None, days=None, iso=1, rankby=None, qm="cell", wtq=None, vm=1.0, sharecfg=None):
    price, k, kind = parse_struct(struct)
    if p is None: p, el = calibrate(X, app, wt, train, lt=lt, iso=iso)
    ED = days or X.eval_days; P = np.zeros(len(ED)); Sl = np.zeros(len(ED)); LS = np.zeros(len(ED)); qa = None
    if qm == "cell": qa = cell_qual(X, app, wt if wtq is None else wtq, train, T, vm=vm)
    for ii, d in enumerate(ED):
        if d not in X.dslice: continue
        L = day_pool(X, d, app, p, el, T, RK, side, lt=lt, vmin=(vmin_fn(d) if vmin_fn else None), rankkey=rankkey, rankby=rankby, qa=qa)
        if poolmod: L = poolmod(d, L)
        LS[ii] = len(L)
        if len(L) < k: continue
        pr_ = pfor(app, price)
        sl = build(L, k, n, cap, share=share, gcap=gcap)
        if not sl: continue
        P[ii] = eval_day(X, L, sl, pr_, k, kind); Sl[ii] = len(sl)
    return P, Sl, LS


def curve(x):
    if len(x) == 0: return 0.0, 0, 0, 0.0
    cs = np.cumsum(x); pk = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((pk - cs).max()); run = 0; br = 0
    for v in x:
        if v < 0: run += 1; br = max(br, run)
        else: run = 0
    return dd, br, float((x < 0).mean())


def gm(X, days=None):
    ED = days or X.eval_days; dd = [dt.date.fromordinal(d) for d in ED]
    return (np.array([d <= ISEND for d in dd]), np.array([d >= HOLD0 for d in dd]), np.array([d < SPLIT for d in dd]), np.array([d >= SPLIT for d in dd]))


def summ(P, Sl, mask):
    b = (Sl > 0) & mask
    if b.sum() == 0: return None
    dd, run, lose = curve(P[b]); return dict(roi=100 * P[b].sum() / Sl[b].sum(), u=float(P[b].sum()), n=float(Sl[b].sum()), nd=int(b.sum()), spd=float(Sl[b].mean()), dd=dd, run=run, lose=100 * lose)


def boot_ci(P, Sl, mask, B=1500, blk=7, seed=7):
    idx = np.where(mask)[0]; n = len(idx)
    if n < 15: return (np.nan, np.nan)
    x, s = P[idx], Sl[idx]; rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]
    r = 100 * x[ix].sum(1) / np.maximum(s[ix].sum(1), 1e-9); return float(np.percentile(r, 5)), float(np.percentile(r, 95))


def pair_ci(Pa, Sa, Pb, Sb, mask, B=1500, blk=7, seed=5):
    idx = np.where(mask)[0]; n = len(idx)
    if n < 15: return None
    xa, sa, xb, sb = Pa[idx], Sa[idx], Pb[idx], Sb[idx]; rng = np.random.default_rng(seed); nb = int(np.ceil(n / blk)); st = rng.integers(0, n, (B, nb)); ix = ((st[:, :, None] + np.arange(blk)[None, None, :]) % n).reshape(B, -1)[:, :n]
    ra = 100 * xa[ix].sum(1) / np.maximum(sa[ix].sum(1), 1e-9); rb = 100 * xb[ix].sum(1) / np.maximum(sb[ix].sum(1), 1e-9); d = rb - ra; du = (xb - xa)[ix].mean(1)
    return dict(d=float(100 * xb.sum() / max(sb.sum(), 1e-9) - 100 * xa.sum() / max(sa.sum(), 1e-9)), lo=float(np.percentile(d, 5)), hi=float(np.percentile(d, 95)), du=float((xb - xa).mean()), dulo=float(np.percentile(du, 5)), duhi=float(np.percentile(du, 95)))


def line(X, tag, P, Sl, days=None, ci=True):
    is_, ho, h1, h2 = gm(X, days); a = summ(P, Sl, is_); b = summ(P, Sl, is_ & h1); c = summ(P, Sl, is_ & h2); h = summ(P, Sl, ho)
    if a is None: return f"{tag} | no slips"
    f = lambda v: "na" if v is None else "%+.1f" % v["roi"]
    lo, hi = boot_ci(P, Sl, is_) if ci else (np.nan, np.nan)
    return (f"{tag} | spd {a['spd']:.1f} n {a['n']:.0f} nd {a['nd']} IS ROI {a['roi']:+.1f} [{lo:+.1f},{hi:+.1f}] 25/26 {f(b)} ({0 if b is None else int(b['n'])}) 26/27 {f(c)} ({0 if c is None else int(c['n'])}) | HO {f(h)} ({0 if h is None else int(h['n'])} slips) | lose {a['lose']:.0f}% run {a['run']} dd {a['dd']:.1f}u")


def placebo(X, app, struct, T, RK, n, cap, side, wt, train, reps=20, seed=11, lt=0):
    """random legs: same per-day count as the real pool, drawn from the day's eligible regular legs of the same side"""
    p, el = calibrate(X, app, wt, train, lt=lt); rng = np.random.default_rng(seed); price, k, kind = parse_struct(struct); out = []
    ED = X.eval_days
    real = {}
    for d in ED:
        if d in X.dslice: real[d] = len(day_pool(X, d, app, p, el, T, RK, side, lt=lt, qa=(cell_qual(X, app, wt, train, T) if lt == 0 else None)))
    for r in range(reps):
        P = np.zeros(len(ED)); Sl = np.zeros(len(ED))
        for ii, d in enumerate(ED):
            nq = real.get(d, 0)
            if nq < k: continue
            s, e = X.dslice[d]; idx = np.arange(s, e); idx = idx[(X.A[idx] == app) & np.isin(X.LT[idx], (0, 3) if (app == 0 and lt == 0) else (lt,)) & el[idx] & (p[idx] == p[idx])]
            if side == "U": idx = idx[X.SD[idx] == 1]
            if len(idx) < nq: continue
            ch = rng.choice(idx, nq, replace=False); L = [dict(i=int(i), p=float(p[i]), pid=int(X.PID[i]), gid=int(X.GID[i])) for i in ch]; L.sort(key=lambda z: -z["p"])
            sl = build(L, k, n, cap)
            if not sl: continue
            pr_ = pfor(app, price)
            P[ii] = eval_day(X, L, sl, pr_, k, kind); Sl[ii] = len(sl)
        is_ = gm(X)[0]; b = Sl > 0
        out.append(100 * P[is_ & b].sum() / max(Sl[is_ & b].sum(), 1))
    return np.array(out)


# ================================================================== MODE CHK
def mode_chk(X):
    t0 = time.time()
    for qm in ("cell", None):
        for cap, share, tag in ((10, 3, "r9-convention cap10 share3 (duplicates allowed)"), (5, 1, "owner rule cap5 share<=1"), (10, 1, "cap10 share<=1"), (3, 1, "cap3 share<=1")):
            for team in (True,):
                P, Sl, LS = run_set(X, 0, "UD2P", .545, 3, 10, cap, side="U", wt=0, share=share, iso=1, qm=qm)
                tee(line(X, f"CHK|UD2 Under T.545 RK3 n10 qual={'cell(builder-style)' if qm else 'leg p>=T'} {tag} (r9 target: +19.7 / 22.1 / 9.0 / HO -5.0 spd 8.0)", P, Sl))
    P, Sl, LS = run_set(X, 0, "UD2P", .545, 3, 10, 10, side="B", wt=0, share=3, iso=1, qm="cell")
    tee(line(X, "CHK|UD2 both sides cell qual cap10 share3 (r9 no-drop ~ +6)", P, Sl))
    tee(f"CHK|{time.time()-t0:.0f}s")


# ================================================================== MODE T1 : board depth
def mode_t1(X, conn):
    """a) legs per day and qualified pool per app and period, b) max honest slips/day by structure and cap, c) pool-size-aware rules, d) regular-board depth by app from graded rows"""
    per = [("Oct20-Nov15", D("2026-10-20"), D("2026-11-15")), ("Nov16-Dec12", D("2026-11-16"), D("2026-12-12")), ("Dec13-21 (HO)", D("2026-12-13"), DEND), ("last 14d", DEND - dt.timedelta(days=13), DEND)]
    for app in range(4):
        p, el = calibrate(X, app, 0, "own" if app < 2 else "donor")
        for sd_ in ("U", "B"):
            for (T, RK) in ((.545, 3), (.545, 5), (.535, 5), (.52, 5)):
                row = []
                for nm, a, b in per:
                    ds = [d for d in X.eval_days if a.toordinal() <= d <= b.toordinal()]
                    reg = []; q = []
                    for d in ds:
                        s, e = X.dslice[d]; ix = np.arange(s, e); ix = ix[(X.A[ix] == app) & np.isin(X.LT[ix], (0, 3))]
                        reg.append(len(ix) / max(1, 1)); q.append(len(day_pool(X, d, app, p, el, T, RK, sd_)))
                    row.append(f"{nm}: reg legs/day {np.mean(reg) if reg else 0:.0f} qual/day {np.mean(q) if q else 0:.1f} (days {len(ds)}, pool<6 on {sum(1 for z in q if z < 6)})")
                tee(f"T1|POOL {ANAME[app]} side {sd_} T{T} RK{RK} | " + " | ".join(row))
    # max honest slips/day by structure and cap (n unlimited = 60)
    tee("T1|MAXSPD (slips/day built with n=60, share<=1 owner rule, game cap 2) mean over days of the period; T.545 RK3 Under (UD also RK5)")
    for app in range(4):
        p, el = calibrate(X, app, 0, "own" if app < 2 else "donor")
        for cfg in ((.545, 3), (.545, 5)):
            for cap in (2, 3, 5):
                for st in (pfor(app, "X") + "2P", pfor(app, "X") + "3F", pfor(app, "X") + "4F", pfor(app, "X") + "5F", pfor(app, "X") + "6F"):
                    price, k, kind = parse_struct(st); row = []
                    for nm, a, b in per[:3]:
                        ds = [d for d in X.eval_days if a.toordinal() <= d <= b.toordinal()]; cnts = []
                        for d in ds:
                            L = day_pool(X, d, app, p, el, cfg[0], cfg[1], "U"); cnts.append(len(build(L, k, 60, cap)) if len(L) >= k else 0)
                        row.append(f"{nm} {np.mean(cnts) if cnts else 0:.1f}")
                    tee(f"T1|MAXSPD {ANAME[app]} T{cfg[0]} RK{cfg[1]} cap{cap} {st} | " + " | ".join(row))
    # pool-size-aware strategies on UD (and PP/SL/FL)
    tee("T1|POOLAWARE rules (as-of: the rule at day d uses only L_d = today's qualified pool size, no outcome info)")
    for app in range(4):
        tr = "own" if app < 2 else "donor"; p, el = calibrate(X, app, 0, tr); pre = "UD" if app == 0 else "PP"
        for st, n0 in ((pre + "2P", 10), (pre + "4F", 6)):
            price, k, kind = parse_struct(st)
            base = run_set(X, app, st, .545, 3, n0, 5, "U", 0, tr); tee(line(X, f"T1|AWARE {ANAME[app]} {st} A fixed n{n0} T.545 RK3 c5", *base[:2]))
            # B: n = ceil(cap * L / k * f) with f 0.6 (use fewer slips when the pool is thin)
            ED = X.eval_days
            for name, fn in (("B n=min(n0, round(0.8*cap*L/k))", lambda L_: min(n0, int(round(.8 * 5 * L_ / k)))), ("C n=min(n0, round(0.5*cap*L/k))", lambda L_: min(n0, int(round(.5 * 5 * L_ / k)))), ("D skip if L<k+2", lambda L_: 0 if L_ < k + 2 else n0), ("E skip if L<8", lambda L_: 0 if L_ < 8 else n0)):
                P2 = np.zeros(len(ED)); S2 = np.zeros(len(ED))
                for ii, d in enumerate(ED):
                    if d not in X.dslice: continue
                    L = day_pool(X, d, app, p, el, .545, 3, "U")
                    if len(L) < k: continue
                    nn = fn(len(L))
                    if nn <= 0: continue
                    sl = build(L, k, nn, 5)
                    if sl: P2[ii] = eval_day(X, L, sl, pfor(app, price), k, kind); S2[ii] = len(sl)
                tee(line(X, f"T1|AWARE {ANAME[app]} {st} {name}", P2, S2))
                q = pair_ci(base[0], base[1], P2, S2, gm(X)[0]); tee(f"T1|AWARE   paired vs A (IS): " + ("na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] du/day {q['du']:+.3f} [{q['dulo']:+.3f},{q['duhi']:+.3f}]"))
            # F: relax T by .005 steps (down to .52) as-of when pool < 8, then n0
            ordT = [.545, .54, .535, .53, .525, .52]; P2 = np.zeros(len(ED)); S2 = np.zeros(len(ED)); usedT = []
            for ii, d in enumerate(ED):
                if d not in X.dslice: continue
                for Tt in ordT:
                    L = day_pool(X, d, app, p, el, Tt, 3, "U")
                    if len(L) >= 8: break
                usedT.append(Tt)
                if len(L) < k: continue
                sl = build(L, k, n0, 5)
                if sl: P2[ii] = eval_day(X, L, sl, pfor(app, price), k, kind); S2[ii] = len(sl)
            tee(line(X, f"T1|AWARE {ANAME[app]} {st} F relax T down to .52 until pool>=8 (mean T used {np.mean(usedT):.3f})", P2, S2))
            q = pair_ci(base[0], base[1], P2, S2, gm(X)[0]); tee(f"T1|AWARE   paired vs A (IS): " + ("na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] du/day {q['du']:+.3f} [{q['dulo']:+.3f},{q['duhi']:+.3f}]"))
            # ROI by pool-size bucket for A (n unlimited marginal)
            LSb = base[2]; is_ = gm(X)[0]
            for lo_, hi_ in ((0, 5), (6, 8), (9, 12), (13, 99)):
                mk = is_ & (LSb >= lo_) & (LSb <= hi_) & (base[1] > 0)
                tee(f"T1|AWARE   {ANAME[app]} {st} A by pool size {lo_}-{hi_}: days {int(mk.sum())} slips {base[1][mk].sum():.0f} ROI {100*base[0][mk].sum()/max(base[1][mk].sum(),1):+.1f}")
    # d) whole-board depth by app (regular legs / players / props per day, by week) from X
    tee("T1|BOARD weekly regular legs per game day by app (graded rows, Under side hre>=.55 count too)")
    for app in range(4):
        wk = collections.defaultdict(lambda: [0, 0, 0, 0])
        for d in X.days:
            if d < D("2026-10-19").toordinal(): continue
            s, e = X.dslice[d]; ix = np.arange(s, e); ix = ix[(X.A[ix] == app) & np.isin(X.LT[ix], (0, 3))]
            if len(ix) == 0: continue
            w = dt.date.fromordinal(d); w = (w - dt.timedelta(days=w.weekday())).isoformat(); r = wk[w]; r[0] += len(ix); r[1] += 1; r[2] += int(((X.SD[ix] == 1) & (X.H[ix] >= .55)).sum()); r[3] += len(set(X.PID[ix].tolist()))
        tee(f"T1|BOARD {ANAME[app]} " + " ".join(f"{w[5:]}:{v[0]/v[1]:.0f}/{v[2]/v[1]:.0f}/{v[3]/v[1]:.0f}" for w, v in sorted(wk.items())) + "  (legs/day / Under hre>=.55 legs/day / players/day)")
    # UD non-regular depth (lower/higher payout) from the DB
    for r in conn.execute("""select date_trunc('week',game_date)::date w, line_type, count(*)/count(distinct game_date) per_day from nba_research.legs_graded where app='underdog' and game_date>=date '2026-10-19' group by 1,2 order by 1,2"""):
        tee(f"T1|UDLT {r[0]} {r[1]} legs/day {float(r[2]):.0f}")


# ================================================================== MODE T3 : weighting
def mode_t3(X):
    tee("T3|PRE-REG: grid app {UD,PP,SL,FL} x struct {2P,3F,4F,5F,6F} x T {.545,.55} x RK {3,5} x n {3,6,10} Under-only, weights flat (builder-equivalent hier k150) vs W 1/.25/.25/.1 (owner mandate), share<=1, c5. Paired 7d-block bootstrap on IS days; calibration diagnostics first.")
    # diagnostics: mean residual of qualified Under legs (won - p), HO and last 14 days, flat vs W
    for app in range(4):
        tr = "own" if app < 2 else "donor"
        for wt in (0, 1):
            p, el = calibrate(X, app, wt, tr); QDEF["wt"] = wt
            for nm, a, b in (("IS26 Oct20-Nov15", D("2026-10-20"), D("2026-11-15")), ("Nov16-Dec12", D("2026-11-16"), D("2026-12-12")), ("HO Dec13-21", D("2026-12-13"), DEND)):
                tot = 0; hit = 0; ps = 0; hr = 0; nn = 0
                for d in X.eval_days:
                    if not (a.toordinal() <= d <= b.toordinal()): continue
                    L = day_pool(X, d, app, p, el, .545, 3, "U")
                    for c in L:
                        w = X.W[c["i"]]
                        if w != w: continue
                        nn += 1; hit += w; ps += c["p"]; hr += X.H[c["i"]]
                tee(f"T3|DIAG {ANAME[app]} wt{wt} {nm}: qualified Under legs {nn} hit {hit/max(nn,1):.3f} p_cal {ps/max(nn,1):.3f} raw hre {hr/max(nn,1):.3f} gap(hit-p) {100*(hit-ps)/max(nn,1):+.1f} pts")
    res = {}; QDEF["wt"] = 0
    for app in range(4):
        tr = "own" if app < 2 else "donor"; pre = "UD" if app == 0 else "PP"
        for sk in ("2P", "3F", "4F", "5F", "6F"):
            st = pre + sk
            for T in (.545, .55):
                for RK in (3, 5):
                    for n in (3, 6, 10):
                        a = run_set(X, app, st, T, RK, n, 5, "U", 0, tr); b = run_set(X, app, st, T, RK, n, 5, "U", 1, tr); res[(app, st, T, RK, n)] = (a, b)
    ishl = gm(X)
    for app in range(4):
        pre = "UD" if app == 0 else "PP"
        for sk in ("2P", "3F", "4F", "5F", "6F"):
            st = pre + sk; ws = []
            for T in (.545, .55):
                for RK in (3, 5):
                    for n in (3, 6, 10):
                        (a, b) = res[(app, st, T, RK, n)]
                        ws.append((a, b))
            # cell means (ROI pooled over cells for IS, 25/26, 26/27, HO)
            def pooled(idx, mask):
                x = sum(w[idx][0][mask & (w[idx][1] > 0)].sum() for w in ws); s = sum(w[idx][1][mask & (w[idx][1] > 0)].sum() for w in ws); return 100 * x / max(s, 1e-9), s
            for idx, nm in ((0, "flat"), (1, "W")):
                parts = []
                for mk, lb in ((ishl[0], "IS"), (ishl[0] & ishl[2], "25/26"), (ishl[0] & ishl[3], "26/27"), (ishl[1], "HO")):
                    r, s = pooled(idx, mk); parts.append(f"{lb} {r:+.1f} ({s:.0f})")
                tee(f"T3|POOLED {ANAME[app]} {st} {nm} over 12 cells: " + " | ".join(parts))
            # paired pooled
            Pa = sum(w[0][0] for w in ws); Sa = sum(w[0][1] for w in ws); Pb = sum(w[1][0] for w in ws); Sb = sum(w[1][1] for w in ws); q = pair_ci(Pa, Sa, Pb, Sb, ishl[0])
            tee(f"T3|PAIRED {ANAME[app]} {st} W minus flat (pooled 12 cells, IS): " + ("na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] du/day {q['du']:+.3f} [{q['dulo']:+.3f},{q['duhi']:+.3f}]"))
    # headline sets in full
    for app, st, T, RK, n in ((0, "UD2P", .545, 3, 10), (0, "UD2P", .545, 3, 6), (0, "UD4F", .55, 5, 6), (0, "UD5F", .545, 5, 6), (1, "PP2P", .545, 3, 6), (1, "PP5F", .545, 5, 6), (2, "PP2P", .545, 3, 6), (3, "PP2P", .545, 3, 6)):
        (a, b) = res[(app, st, T, RK, n)]
        tee(line(X, f"T3|SET {ANAME[app]} {st} T{T} RK{RK} n{n} flat", *a[:2])); tee(line(X, f"T3|SET {ANAME[app]} {st} T{T} RK{RK} n{n} W   ", *b[:2]))
        q = pair_ci(a[0], a[1], b[0], b[1], ishl[0]); tee(f"T3|SET   paired W-flat IS: " + ("na" if q is None else f"dROI {q['d']:+.1f} CI90 [{q['lo']:+.1f},{q['hi']:+.1f}] du/day {q['du']:+.3f} [{q['dulo']:+.3f},{q['duhi']:+.3f}]"))
        pl = placebo(X, app, st, T, RK, n, 5, "U", 1, "own" if app < 2 else "donor", reps=15)
        tee(f"T3|SET   placebo random legs (W) IS ROI mean {pl.mean():+.1f} sd {pl.std():.1f} max {pl.max():+.1f}; W set beats {(summ(b[0], b[1], ishl[0])['roi'] > pl).sum()}/15")


# ================================================================== MODE T4 : PP goblin / demon
def mode_t4(X):
    tee("T4|PRE-REG: leg table lt{goblin,demon} x side x family x as-of rank band; v = won*mm*sqrt(PPP[2]) per leg (Power-2 equivalent), positive both seasons n>=100 each; then walk-forward Power-k sets on legs with calibrated v_hat>=1+theta, lt/side kept apart (never mixed with regular lines), + placebo")
    pp = X.A == 1; SQ = math.sqrt(3.0)
    # as-of rank by hre inside (day, prop, side, lt)
    rk = np.zeros(X.n, int)
    for d in X.days:
        s, e = X.dslice[d]; ix = np.arange(s, e); ix = ix[pp[ix]]
        if len(ix) == 0: continue
        key = {}
        for i in ix: key.setdefault((int(X.PR[i]), int(X.SD[i]), int(X.LT[i])), []).append(i)
        for k_, L in key.items():
            L.sort(key=lambda i: -X.H[i])
            for r, i in enumerate(L): rk[i] = r + 1
    ok = pp & (X.W == X.W) & (X.LT > 0); v = np.where(ok, X.W * X.MM * SQ - 1.0, np.nan)
    d_ = np.array([dt.date.fromordinal(int(z)) for z in X.D]); s0 = d_ < SPLIT; poset = (d_ < PO0) | (d_ > PO1)
    FN = ["pts", "reb", "ast", "tpm", "combo", "def", "oth"]; rows = []
    for lt in (1, 2):
        for sd in (0, 1):
            for fam in range(7):
                for lo, hi, nm in ((1, 3, "r1-3"), (4, 10, "r4-10"), (11, 30, "r11-30"), (1, 999, "all")):
                    m = ok & (X.LT == lt) & (X.SD == sd) & (X.FAM == fam) & (rk >= lo) & (rk <= hi)
                    a = m & s0; b = m & ~s0
                    if a.sum() < 100 or b.sum() < 100: continue
                    va, vb = np.nanmean(v[a]), np.nanmean(v[b])
                    rows.append((LTS[lt], "Under" if sd else "Over", FN[fam], nm, int(a.sum()), va, int(b.sum()), vb, float(np.nanmean(X.W[m])), float(np.nanmean(X.MM[m] * BASEMM))))
    pos = [r for r in rows if r[5] > 0 and r[7] > 0]
    tee(f"T4|LEGTABLE cells with n>=100 both seasons: {len(rows)}; positive (per-leg Power-2-equivalent EV > 0) in both seasons: {len(pos)} (chance expectation ~ {len(rows)/4:.0f} if independent coin flips, more because of correlated cells)")
    for r in sorted(rows, key=lambda r: -min(r[5], r[7]))[:40]:
        tee(f"T4|LEG {r[0]} {r[1]} {r[2]} {r[3]}: 25/26 EV/leg {100*r[5]:+.1f}% (n {r[4]}), 26/27 {100*r[7]:+.1f}% (n {r[6]}), hit {r[8]:.3f} mult {r[9]:.2f}")
    for lt in (1, 2):
        for sd in (0, 1):
            m = ok & (X.LT == lt) & (X.SD == sd)
            tee(f"T4|LEGALL {LTS[lt]} {'Under' if sd else 'Over'}: 25/26 EV/leg {100*np.nanmean(v[m & s0]):+.1f}% (n {int((m&s0).sum())}) 26/27 {100*np.nanmean(v[m & ~s0]):+.1f}% (n {int((m&~s0).sum())})")
    # walk-forward sets: calibrate per lt (hier key family x side), qualification by v_hat
    for lt in (1, 2):
        p, el = calibrate(X, 1, 0, "own", lt=lt); p1, el1 = calibrate(X, 1, 1, "own", lt=lt)
        for sd in ("O", "U"):
            for wt_, (pp_, ee_) in (("flat", (p, el)), ("W", (p1, el1))):
                vh = np.where(pp_ == pp_, pp_ * X.MM * SQ, np.nan)
                for theta in (0.0, 0.05, 0.10):
                    for k in (2, 3, 4, 5, 6):
                        for RK in (3, 5):
                            st = f"GD{k}P"
                            P, Sl, LS = run_set(X, 1, st, None, RK, 10, 5, sd, 0, "own", lt=lt, vmin_fn=lambda d, th=theta: 1 + th, rankkey=vh, p=pp_, el=ee_, qm=None)
                            is_ = gm(X)[0]; a = summ(P, Sl, is_)
                            if a is None or a["n"] < 40: continue
                            tee(line(X, f"T4|SET {LTS[lt]} {'Under' if sd=='U' else 'Over'} Power-{k} theta{theta:.2f} RK{RK} n10 {wt_}", P, Sl))


# ================================================================== MODE T2 : derived lines
NEWP = {"points_q1": "points", "rebounds_q1": "rebounds", "assists_q1": "assists", "points_h1": "points", "pra_h1": "pra", "fantasy_score": "pra", "pra_q1": "pra", "rebounds_h1": "rebounds", "threes_made_h1": "threes_made"}


def mode_t2(X):
    tee("T2|PRE-REG: new props (Q1/H1/fantasy) qualified from the SAME player's full-game donor leg (same side, donor = same app, else UD, else PP): donor p (as-of hier calibrated) -> 6 bins (+ line-ratio terciles in V2); table of realised hit rate by (prop, side, bin) fitted daily on rows of the training apps strictly before the day (training = UD+PP rows = 'UD/PP history', or all apps), shrunk k=30 to the (prop, side) mean, n>=40; qualification derived p>=T. Own-hre qualification (hier) as comparator; leg-level EV per leg = won*mm*sqrt(base)-1; placebo random same-count legs of the same prop/side/day.")
    pidx = {p: i for i, p in enumerate(X.props)}; donor_p = {}
    pcal = {a: calibrate(X, a, 0, "own" if a < 2 else "donor")[0] for a in range(4)}
    # donor lookup: (day, pid, side, donor prop idx) -> (p, line, app-priority)
    for a in (2, 3, 1, 0):  # lower priority first so higher overwrite: ud (0) last wins
        pc = pcal[a]
        for d in X.eval_days:
            if d < D("2026-10-25").toordinal(): continue
            s, e = X.dslice[d]
            for i in range(s, e):
                if X.A[i] != a or X.LT[i] != 0 or pc[i] != pc[i]: continue
                pr = X.props[X.PR[i]]
                if pr in ("points", "rebounds", "assists", "pra", "threes_made"): donor_p[(d, int(X.PID[i]), int(X.SD[i]), pr, a)] = (float(pc[i]), float(X.LN[i]))
    tee(f"T2|donor legs {len(donor_p)}")
    edges = np.array([.40, .45, .50, .55, .60])
    def donor(d, pid, sd, dprop, app):
        for a in (app, 0, 1, 2, 3):
            z = donor_p.get((d, pid, sd, dprop, a))
            if z: return z
        return None
    tgt = []
    for d in X.eval_days:
        if d < D("2026-10-30").toordinal(): continue
        s, e = X.dslice[d]
        for i in range(s, e):
            pr = X.props[X.PR[i]]
            if X.LT[i] != 0 or pr not in NEWP: continue
            z = donor(d, int(X.PID[i]), int(X.SD[i]), NEWP[pr], int(X.A[i]))
            if z is None: continue
            ratio = (X.LN[i] / z[1]) if z[1] and z[1] > 0 else np.nan
            tgt.append((d, i, pr, int(X.SD[i]), int(X.A[i]), z[0], ratio, float(X.W[i]), float(X.MM[i]), float(X.H[i])))
    tee(f"T2|target legs with donor {len(tgt)} (days >= 10-30)")
    import pandas as pd
    df = pd.DataFrame(tgt, columns=["d", "i", "prop", "side", "app", "dp", "ratio", "won", "mm", "hre"]); df["bin"] = np.digitize(df.dp, edges)
    q = df.groupby("prop").ratio.quantile([1 / 3, 2 / 3]).unstack(); df["rb"] = [0 if (r != r or pr not in q.index) else int(r > q.loc[pr].iloc[0]) + int(r > q.loc[pr].iloc[1]) for r, pr in zip(df.ratio, df.prop)]
    for trn in ("udpp", "all"):
        for ver in ("V1", "V2"):
            pd_ = np.full(len(df), np.nan); keys = ["prop", "side", "bin"] + (["rb"] if ver == "V2" else [])
            for d in sorted(df.d.unique()):
                tr = df[(df.d < d) & (df.won == df.won) & ((df.app <= 1) if trn == "udpp" else True)]
                if len(tr) < 100: continue
                base = tr.groupby(["prop", "side"]).won.agg(["mean", "count"]); g = tr.groupby(keys).won.agg(["sum", "count"]); gd_ = {k_: (r_["sum"], r_["count"]) for k_, r_ in g.iterrows()}; bd = {k_: (r_["mean"], r_["count"]) for k_, r_ in base.iterrows()}
                for j in np.where(df.d.values == d)[0]:
                    r = df.iloc[j]; key = (r.prop, r.side)
                    if key not in bd or bd[key][1] < 40: continue
                    s_, c_ = gd_.get(tuple(r[k_] for k_ in keys), (0.0, 0)); pd_[j] = (s_ + 30 * bd[key][0]) / (c_ + 30)
            df[f"pd_{trn}_{ver}"] = pd_
    # leg-level results
    SQ = {0: math.sqrt(3.5), 1: math.sqrt(3.0), 2: math.sqrt(3.0), 3: math.sqrt(3.0)}
    sqv = np.where(df.app == 0, math.sqrt(3.5), math.sqrt(3.0)); mmv = df.mm.values; df["v"] = df.won * mmv * sqv - 1.0
    rng = np.random.default_rng(3)
    def stat(m):
        x = df[m & df.v.notna()]
        if len(x) < 15: return None
        dayv = x.groupby("d").v.agg(["sum", "count"]); ds = dayv.index.values; B = []
        for _ in range(600):
            ch = rng.choice(len(ds), len(ds)); B.append(dayv["sum"].values[ch].sum() / dayv["count"].values[ch].sum())
        return len(x), float(x.won.mean()), float(x.v.mean()), float(np.percentile(B, 5)), float(np.percentile(B, 95)), float(x.hre.mean())
    for trn in ("udpp", "all"):
        for ver in ("V1", "V2"):
            col = f"pd_{trn}_{ver}"
            for T in (.53, .545, .56):
                for app in range(4):
                    for sd in (1, 0):
                        for pr in ("ALL", "points_q1", "rebounds_q1", "assists_q1", "points_h1", "pra_h1", "fantasy_score"):
                            m = (df.app == app) & (df.side == sd) & (df[col] >= T)
                            if pr != "ALL": m = m & (df.prop == pr)
                            r = stat(m)
                            if r is None: continue
                            tee(f"T2|LEG {trn} {ver} T{T} {ANAME[app]} {'Under' if sd else 'Over'} {pr}: n {r[0]} hit {r[1]:.3f} EV/leg(P2-equiv) {100*r[2]:+.1f}% CI90 [{100*r[3]:+.1f},{100*r[4]:+.1f}] raw hre {r[5]:.3f}")
    # comparator: own-hre calibrated qualification (hier) on the same target legs
    for app in range(4):
        pc = pcal[app]; df["own_p"] = [pc[i] for i in df.i]
        for T in (.53, .545, .56):
            for sd in (1, 0):
                m = (df.app == app) & (df.side == sd) & (df.own_p >= T); r = stat(m)
                if r: tee(f"T2|LEG own-hre-hier T{T} {ANAME[app]} {'Under' if sd else 'Over'} ALL: n {r[0]} hit {r[1]:.3f} EV/leg {100*r[2]:+.1f}% CI90 [{100*r[3]:+.1f},{100*r[4]:+.1f}]")
    # placebo: random same-count legs of same prop/side/app
    for trn, ver in (("udpp", "V1"), ("all", "V1")):
        col = f"pd_{trn}_{ver}"
        for app in (0, 2, 3):
            m = (df.app == app) & (df.side == 1) & (df[col] >= .545); x = df[m & df.v.notna()]
            if len(x) < 30: continue
            pool = df[(df.app == app) & (df.side == 1) & df.v.notna()]; sims = [pool.sample(len(x), random_state=s).v.mean() for s in range(200)]
            tee(f"T2|PLACEBO {trn} {ver} {ANAME[app]} Under T.545: real EV/leg {100*x.v.mean():+.1f}% (n {len(x)}) vs random same-count mean {100*np.mean(sims):+.1f}% sd {100*np.std(sims):.1f} beats {np.mean(x.v.mean()>np.array(sims))*100:.0f}%")
    # slips from derived pools (Power-2 n10 c5) per app
    for app in range(4):
        pre = "UD2P" if app == 0 else "PP2P"; price, k, kind = parse_struct(pre)
        for trn in ("udpp", "all"):
            col = f"pd_{trn}_V1"; ED = X.eval_days; P = np.zeros(len(ED)); Sl = np.zeros(len(ED))
            for ii, d in enumerate(ED):
                x = df[(df.d == d) & (df.app == app) & (df.side == 1) & (df[col] >= .545)]
                if len(x) < 2: continue
                x = x.sort_values(col, ascending=False).head(10)
                L = [dict(i=int(i), p=float(p_), pid=int(X.PID[i]), gid=int(X.GID[i])) for i, p_ in zip(x.i, x[col])]; sl = build(L, 2, 10, 5)
                if sl: P[ii] = eval_day(X, L, sl, pfor(app, "X"), 2, "P"); Sl[ii] = len(sl)
            tee(line(X, f"T2|SLIPS derived Under pool {trn} V1 T.545 {ANAME[app]} {pre} n10 c5 (evaluable 26/27 only)", P, Sl, ci=False))



# ================================================================== REFERENCE-STACK MODES (exact builder replica, UD only): R1 depth, R3 weighting
WTM = [0]; _PW = {}


def seg_code(d):
    s_ = 0 if d < SPLIT else 1; n7 = D("2025-11-07") if s_ == 0 else D("2026-11-07"); return 2 * s_ + (1 if d >= n7 else 0)


def wvec_for(pk):
    si = 0 if pk < SPLIT else 1; w = []
    for g in range(4):
        gs, post = g // 2, g % 2; w.append((1.0 if post else .25) if gs == si else (.25 if gs == si - 1 else .1))
    return w


def install_weights(S):
    def finalize_w(legs):
        legs = sorted(legs, key=lambda l: l["d"]); pk = lambda d: dt.date(d.year, d.month, 1)
        starts = sorted(set(pk(l["d"]) for l in legs if l["d"] >= S.WF0)); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
        for s_ in starts:
            while i < len(legs) and legs[i]["d"] < s_:
                l = legs[i]; i += 1
                if l["void"] or l["rk"] > S.RKMAX: continue
                v = l["won"] * l["mm"]; g = seg_code(l["d"])
                for r in range(l["rk"], S.RKMAX + 1):
                    a = cur[(l["b"], r, g)]; a[0] += 1; a[1] += v
            snaps[s_] = {k: list(v) for k, v in cur.items()}
        byday = collections.defaultdict(list)
        for l in legs: byday[l["d"]].append(l)
        return dict(legs=legs, snaps=snaps, byday=byday, pk=pk)

    def qualify_w(snap, T, RK, excl, wvec, nmin=60):
        P = collections.defaultdict(lambda: [0, 0.0, 0.0]); ex = S.EXCL[excl]
        for (b, r, g), a in snap.items():
            if r > RK or ex(b): continue
            w = 1.0 if wvec is None else wvec[g]; p = P[(b, r)]; p[0] += a[0]; p[1] += w * a[1]; p[2] += w * a[0]
        qb = {}; pv = {}
        for (b, r), (n, sw, nw) in P.items():
            if n < nmin or nw <= 0 or sw / nw < T: continue
            if r > qb.get(b, 0): qb[b] = r
            pv[(b, r)] = sw / nw
        return qb, pv

    def pool_w(dk, T, RK, veto, excl):
        key = (dk, T, RK, veto, excl, WTM[0])
        if key in _PW: return _PW[key]
        A = S.DS[dk]; day = collections.defaultdict(list); qc = {}
        for d in S.GDAYS:
            L = A["byday"].get(d)
            if not L: continue
            pk = A["pk"](d)
            if pk not in qc: qc[pk] = qualify_w(A["snaps"][pk], T, RK, excl, wvec_for(pk) if WTM[0] else None)
            qb, pv = qc[pk]
            for l in L:
                r = qb.get(l["b"], 0)
                if r and l["rl"] <= r: day[d].append(dict(l, pv=pv.get((l["b"], min(l["rl"], r)), pv.get((l["b"], r), .5))))
        if len(_PW) > 60: _PW.clear()
        _PW[key] = day; return day
    S.finalize = finalize_w; S.pool = pool_w


def ref_setup():
    import research_roi_r9 as R9
    for m in (R9, R9.R8, R9.R7, R9.R6, R9.S): m.tee = tee
    R9.R8.MODE = MODE; install_weights(R9.S)
    R9.R8.CAPS8.update({"o3": (3, 1, 2, {}), "o10": (10, 1, 2, {}), "o5": (5, 1, 2, {})})
    conn = R9.R8.setup(); return R9


def mode_r3():
    R9 = ref_setup(); S = R9.S; R8 = R9.R8; R7 = R9.R7; G = S.GDAYS; is_, ho, h1, h2, m3 = R9.gmasks()
    tee("R3|PRE-REG: builder replica (exact r9 stack, hier k150 + as-of side drop S:A:r0, c5), qualification statistic = flat (builder) vs owner weights W_POST/W_PRE/W_LAST/W_OLD 1/.25/.25/.1 (segments season x before/after Nov 7; weights relative to the snapshot month's season; n>=60 raw); grid UD2/UD3F/UD4/UD5F/UD6F x T{.545,.55} x RK{3,5} x n{3,6,10}; calibration p_hier unweighted in both arms.")
    SN = ["UD2", "UD3F", "UD4", "UD5F", "UD6F"]; jobs = [(sn, T, RK, "p_hier", "c5", "", "S:A:r0") for sn in SN for T in (.545, .55) for RK in (3, 5)]
    out = {}
    for wt in (0, 1):
        WTM[0] = wt; out[wt] = R8.erun(jobs)
        pl = S.pool(R7.SRCDK["UD"], .545, 3, "none", "hi"); nU = []; hit = collections.defaultdict(lambda: [0, 0.0, 0.0])
        for d in G:
            C = pl.get(d) or []; nU.append(sum(1 for c in C if c["sd"] == 1 and not c["void"]))
            for c in C:
                if c["sd"] == 1 and not c["void"]:
                    w = "HO" if d >= R9.HOLD0 else ("Nov16-Dec12" if d >= D("2026-11-16") else ("Oct20-Nov15" if d >= D("2026-10-20") else "pre"))
                    hit[w][0] += 1; hit[w][1] += c["won"]; hit[w][2] += c.get("p_hier", 0.0)
        nU = np.array(nU, float)
        tee(f"R3|DEPTH wt{wt} T.545 RK3 qualified Under legs/day: IS mean {nU[is_].mean():.2f}, 26/27 IS days {nU[is_ & h2].mean():.2f}, HO {nU[ho].mean():.2f}")
        for w, v in sorted(hit.items()): tee(f"R3|CALGAP wt{wt} qualified Under legs {w}: n {v[0]} hit {v[1]/max(v[0],1):.3f} p_hier {v[2]/max(v[0],1):.3f} gap {100*(v[1]-v[2])/max(v[0],1):+.1f} pts")
    for sn in SN:
        for n in (3, 6, 10):
            for T in (.545, .55):
                for RK in (3, 5):
                    t = (sn, T, RK, "p_hier", "c5", "", "S:A:r0")
                    if t not in out[0] or t not in out[1]: continue
                    Pa, Sa = out[0][t][n]; Pb, Sb = out[1][t][n]
                    tee(f"R3|CELL {sn} T{T} RK{RK} n{n} flat: {R9.season_line(Pa, Sa)}"); tee(f"R3|CELL {sn} T{T} RK{RK} n{n} W   : {R9.season_line(Pb, Sb)}")
                    tee(f"R3|CELLPAIR {sn} T{T} RK{RK} n{n} W-flat IS: {R9.pf(R9.pair_days(Pa, Sa, Pb, Sb, is_ & ((Sa > 0) | (Sb > 0))))}")
    for n in (3, 6, 10):
        for sn in SN:
            rr = {0: [], 1: []}; Pp = {0: 0, 1: 0}; Sp = {0: 0, 1: 0}
            for wt in (0, 1):
                for T in (.545, .55):
                    for RK in (3, 5):
                        t = (sn, T, RK, "p_hier", "c5", "", "S:A:r0")
                        if t not in out[wt]: continue
                        P, Sl = out[wt][t][n]; Pp[wt] = Pp[wt] + P; Sp[wt] = Sp[wt] + Sl
                        a = R9.summ(P, Sl, is_); b = R9.summ(P, Sl, is_ & h1); c = R9.summ(P, Sl, is_ & h2); h = R9.summ(P, Sl, ho); rr[wt].append((a["roi"] if a else np.nan, b["roi"] if b else np.nan, c["roi"] if c else np.nan, h["roi"] if h else np.nan, a["spd"] if a else 0))
            for wt in (0, 1):
                if rr[wt]:
                    z = np.array(rr[wt]); tee(f"R3|STRUCT n{n} {sn} {'W   ' if wt else 'flat'}: mean IS {np.nanmean(z[:,0]):+.1f} (25/26 {np.nanmean(z[:,1]):+.1f}, 26/27 {np.nanmean(z[:,2]):+.1f}) HO mean {np.nanmean(z[:,3]):+.1f} spd {np.nanmean(z[:,4]):.1f} both-seasons-positive cells {int(np.sum((z[:,1]>0)&(z[:,2]>0)))}/{len(z)}")
            if not np.isscalar(Pp[0]) and not np.isscalar(Pp[1]):
                tee(f"R3|STRUCTPAIR n{n} {sn} W-flat pooled 4 cells IS: {R9.pf(R9.pair_days(Pp[0], Sp[0], Pp[1], Sp[1], is_ & ((Sp[0] > 0) | (Sp[1] > 0))))}")
    tee("R3|DONE")


def mode_r1():
    R9 = ref_setup(); S = R9.S; R8 = R9.R8; R7 = R9.R7; G = S.GDAYS; is_, ho, h1, h2, m3 = R9.gmasks(); WTM[0] = 0
    per = [("Oct20-Nov15", D("2026-10-20"), D("2026-11-15")), ("Nov16-Dec12", D("2026-11-16"), D("2026-12-12")), ("Dec13-21", D("2026-12-13"), DEND), ("Jan-Mar26", D("2026-01-01"), D("2026-03-31"))]
    pm = {nm: np.array([a <= d <= b for d in G]) for nm, a, b in per}
    tee("R1|PRE-REG: builder replica pools (hier + as-of side drop, c5/o10 owner share<=1), periods " + ", ".join(f"{n} ({int(m.sum())} days)" for n, m in pm.items()))
    for (T, RK) in ((.545, 3), (.545, 5), (.535, 5), (.52, 5)):
        pl = S.pool(R7.SRCDK["UD"], T, RK, "none", "hi")
        for nm, m in pm.items():
            allc = []; und = []; reg = []; low = []
            for d, mk in zip(G, m):
                if not mk: continue
                C = [c for c in (pl.get(d) or []) if not c["void"]]; allc.append(len(C)); U = [c for c in C if c["sd"] == 1]; und.append(len(U)); reg.append(sum(1 for c in U if c["b"][2] == "regular")); low.append(sum(1 for c in U if c["b"][2] == "lower_payout"))
            if allc: tee(f"R1|POOL T{T} RK{RK} {nm}: pool legs/day {np.mean(allc):.1f}, Under legs/day {np.mean(und):.1f} (regular {np.mean(reg):.1f}, lower_payout {np.mean(low):.1f}), days with Under pool <6: {sum(1 for z in und if z < 6)}/{len(und)}, <4: {sum(1 for z in und if z < 4)}")
    SN = ["UD2", "UD3F", "UD4", "UD5F", "UD6F"]; NL = tuple(range(1, 31)); jobs = [(sn, T, RK, "p_hier", cap, "", "S:A:r0", NL) for sn in SN for (T, RK) in ((.545, 3), (.545, 5), (.535, 5)) for cap in ("c5", "o10", "o3")]
    er = R8.erun(jobs)
    for (T, RK) in ((.545, 3), (.545, 5), (.535, 5)):
        for cap in ("c5", "o10", "o3"):
            for sn in SN:
                t = (sn, T, RK, "p_hier", cap, "", "S:A:r0", NL)
                if t not in er: continue
                P, Sl = er[t][30]; row = []
                for nm, m in pm.items(): row.append(f"{nm} {Sl[m].mean():.1f}")
                tee(f"R1|MAXSPD {sn} T{T} RK{RK} {cap} n=30 slips/day (mean over all game days): " + " | ".join(row))
    # pool-aware rules (UD2 n0=10, UD4 n0=6; caps c5 and o10)
    for sn, n0, k in (("UD2", 10, 2), ("UD4", 6, 4)):
        for cap, pcap in (("c5", 10), ("o10", 10)):
            t = (sn, .545, 3, "p_hier", cap, "", "S:A:r0", NL)
            if t not in er: continue
            dd = R9.day_arrays(.545, 3); L = np.array(dd["nU"], float); base = er[t][n0]
            tee(R9.season_line(*base).replace("IS ", f"R1|AWARE {sn} {cap} A fixed n{n0} IS ", 1))
            def pick(nfun, tag):
                P = np.zeros(len(G)); Sl = np.zeros(len(G))
                for i in range(len(G)):
                    nn = int(nfun(L[i]))
                    if nn <= 0: continue
                    nn = min(nn, 30); P[i] = er[t][nn][0][i]; Sl[i] = er[t][nn][1][i]
                tee(R9.season_line(P, Sl).replace("IS ", f"R1|AWARE {sn} {cap} {tag} IS ", 1)); tee(f"R1|AWAREPAIR {sn} {cap} {tag} vs A: {R9.pf(R9.pair_days(base[0], base[1], P, Sl, is_ & ((Sl > 0) | (base[1] > 0))))}")
            pick(lambda l_: min(n0, round(.8 * pcap * l_ / k)), "B n=min(n0,.8*cap*L/k)"); pick(lambda l_: min(n0, round(.5 * pcap * l_ / k)), "C n=min(n0,.5*cap*L/k)")
            pick(lambda l_: 0 if l_ < k + 2 else n0, "D skip if L<k+2"); pick(lambda l_: 0 if l_ < 8 else n0, "E skip if L<8"); pick(lambda l_: min(n0, max(0, int(l_ - 1))), "G n=min(n0,L-1)")
            for lo_, hi_ in ((0, 3), (4, 6), (7, 9), (10, 13), (14, 99)):
                mk = is_ & (L >= lo_) & (L <= hi_) & (base[1] > 0)
                tee(f"R1|AWARE {sn} {cap} A by Under pool size {lo_}-{hi_}: days {int(mk.sum())} slips {base[1][mk].sum():.0f} ROI {100*base[0][mk].sum()/max(base[1][mk].sum(),1):+.1f}")
    # relax T when pool thin (as-of: uses today's own pool size only)
    for sn, n0 in (("UD2", 10), ("UD4", 6)):
        Ts = [.545, .54, .535, .53, .525, .52]; jobsT = [(sn, T, 3, "p_hier", "c5", "", "S:A:r0", (n0,)) for T in Ts]; erT = R8.erun(jobsT); P = np.zeros(len(G)); Sl = np.zeros(len(G)); used = []
        Ls = {T: np.array(R9.day_arrays(T, 3)["nU"], float) for T in Ts}
        for i in range(len(G)):
            ch = Ts[-1]
            for T in Ts:
                if Ls[T][i] >= 8: ch = T; break
            used.append(ch); r = erT[(sn, ch, 3, "p_hier", "c5", "", "S:A:r0", (n0,))][n0]; P[i] = r[0][i]; Sl[i] = r[1][i]
        base = erT[(sn, .545, 3, "p_hier", "c5", "", "S:A:r0", (n0,))][n0]
        tee(R9.season_line(P, Sl).replace("IS ", f"R1|AWARE {sn} c5 F relax T to .52 until Under pool>=8 (mean T {np.mean(used):.3f}) IS ", 1)); tee(f"R1|AWAREPAIR {sn} c5 F vs A: {R9.pf(R9.pair_days(base[0], base[1], P, Sl, is_ & ((Sl > 0) | (base[1] > 0))))}")
    tee("R1|DONE")



def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    if MODE == "R3": mode_r3(); tee(f"{MODE}|DONE {time.time()-t0:.0f}s"); return
    if MODE == "R1": mode_r1(); tee(f"{MODE}|DONE {time.time()-t0:.0f}s"); return
    X = load(conn, gd=(MODE == "T4"))
    {"CHK": lambda: mode_chk(X), "T1": lambda: mode_t1(X, conn), "T2": lambda: mode_t2(X), "T3": lambda: mode_t3(X), "T4": lambda: mode_t4(X)}[MODE]()
    tee(f"{MODE}|DONE {time.time()-t0:.0f}s")


if __name__ == "__main__": main()
