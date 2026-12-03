"""READ-ONLY variants test of the cmap1 map. For each as-of Monday: fit every variant ONLY on labels < as_of (production training query), then score the next
BV_WIN days of board legs (battery loader, per app) with that single set. No caps; variants are granularity / basis changes only.
Variants: V0 cmap1 | V1 + tail knots +-2.25 | V2 + d-hinges (relu(d-1), relu(-d-1), and x z) | V3 V1+V2 | V4 deepest K 75 | V5 deepest K 600 |
V6 chain side>fam,side>fam,side,lt>prop,side,lt.
Env: BV_ASOF comma list (Mondays), BV_WIN (28), BV_VARIANTS (default all). Prints BV| lines."""
import os, sys, time as _time, datetime as _dt, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v1 as C
ASOF = [d for d in os.environ.get("BV_ASOF", "2025-12-01,2026-02-02,2026-03-02,2026-11-02,2026-11-16").split(",") if d]
WIN = int(os.environ.get("BV_WIN", "28"))
VARS = os.environ.get("BV_VARIANTS", "V9,V14,V15").split(",")
conn = psycopg.connect(os.environ["DATABASE_URL"])
BASE_K = list(C.KS); BASE_KN = C.KNOTS.copy(); BASE_CHAIN = list(C.CHAIN)
TR_SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won,
 (SELECT h.role_tier FROM nba_score.baseline_history h WHERE h.game_date=b.game_date AND h.player_id=b.player_id AND h.prop=b.prop AND h.line=b.line AND h.period='FULL' LIMIT 1) AS role
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
EV_SQL = """SELECT DISTINCT ON (b.game_date, b.app, b.player_id, b.prop, b.line, b.side) b.game_date, b.app, b.prop, b.side, b.baseline_hp::float8 hp,
 b.line::float8 line, sl.line::float8 l0, t.won,
 (SELECT h.role_tier FROM nba_score.baseline_history h WHERE h.game_date=b.game_date AND h.player_id=b.player_id AND h.prop=b.prop AND h.line=b.line AND h.period='FULL' LIMIT 1) AS role
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) AND b.baseline_hp IS NOT NULL
ORDER BY b.game_date, b.app, b.player_id, b.prop, b.line, b.side"""
def load(sql, a, b):
    global conn
    parts = []; lo = pd.Timestamp(a).date(); end = pd.Timestamp(b).date()
    while lo <= end:
        hi = min(end, lo + _dt.timedelta(days=9))
        for _try in range(4):
            try:
                p_ = pd.read_sql(sql, conn, params=(lo, hi, list(C.FAM))); break
            except (psycopg.errors.AdminShutdown, psycopg.OperationalError) as e:
                print(f"BV|retry|{lo}|{_try}", flush=True); _time.sleep(20 * (_try + 1)); conn = psycopg.connect(os.environ["DATABASE_URL"])
        else:
            raise SystemExit(f"BV|FAILED load {lo}")
        if len(p_): parts.append(p_)
        lo = hi + _dt.timedelta(days=1)
    return pd.concat(parts, ignore_index=True)
def setup(v):
    C.KS = list(BASE_K); C.KNOTS = BASE_KN.copy(); C.CHAIN = list(BASE_CHAIN)
    dh = v in ("V2", "V3", "V7", "V8", "V9", "V10", "V11", "V12", "V13", "V14", "V15", "V16", "V17")
    if v in ("V16", "V17"): C.KS = [k * 2 for k in C.KS]
    if v == "V14":
        C.CHAIN = [("side",), ("fam", "side"), ("prop", "side"), ("prop", "side", "role"), ("prop", "side", "role", "lt")]
        C.KS = [6000.0, 3000.0, 1200.0, 600.0, 450.0, 300.0]
    if v == "V15":
        C.CHAIN = [("side",), ("fam", "side"), ("fam", "side", "role"), ("prop", "side", "role"), ("prop", "side", "role", "lt")]
        C.KS = [6000.0, 3000.0, 1500.0, 900.0, 450.0, 300.0]
    if v == "V11": C.KS = [k * 3 for k in C.KS]
    if v == "V12": C.KS = [k * 4 for k in C.KS]
    if v == "V13":
        C.CHAIN = [("side",), ("fam", "side"), ("prop", "side"), ("prop", "side", "lb"), ("prop", "side", "lb", "lt")]
        C.KS = [6000.0, 3000.0, 1200.0, 600.0, 450.0, 300.0]
    if v == "V7": C.KS[-1] = 600.0
    if v == "V8": C.KS[3] = 600.0; C.KS[4] = 600.0
    if v == "V9": C.KS = [k * 2 for k in C.KS]
    if v == "V10": C.KS[-1] = 1200.0
    if v in ("V1", "V3"): C.KNOTS = np.array([-3.0, -2.25, -1.5, -0.6, 0.0, 0.6, 1.5, 2.25, 3.0])
    if v == "V4": C.KS[-1] = 75.0
    if v == "V5": C.KS[-1] = 600.0
    if v == "V6": C.CHAIN = [("side",), ("fam", "side"), ("fam", "side", "lt"), ("prop", "side", "lt")]
    nk = len(C.KNOTS); extra = 4 if dh else 0
    C.NPAR = 4 + nk + extra
    def basis(z, d, _dh=dh):
        cols = [np.ones(len(z)), z] + [np.maximum(z - k, 0) for k in C.KNOTS] + [d, d * z]
        if _dh:
            a = np.maximum(d - 1.0, 0); b = np.maximum(-d - 1.0, 0); cols += [a, b, a * z, b * z]
        return np.column_stack(cols)
    C.basis = basis
    C.IDENTITY = np.zeros(C.NPAR); C.IDENTITY[1] = 1.0
a0 = pd.Timestamp(min(ASOF)) - pd.Timedelta(days=1)
tr_all = C.prepare(load(TR_SQL, "2024-10-22", max(ASOF)))
tr_all["role"] = tr_all["role"].fillna("NA").astype(str)
tr_all["lb"] = np.clip(np.floor(tr_all.l0.values), 0, 4).astype(int).astype(str)
print(f"BV|train_rows={len(tr_all):,}", flush=True)
tr_all["gd"] = pd.to_datetime(tr_all.game_date)
ev = {}
for a in ASOF:
    e = load(EV_SQL, a, str((pd.Timestamp(a) + pd.Timedelta(days=WIN - 1)).date()))
    ev[a] = C.prepare(e) if len(e) else None
    if ev[a] is not None: ev[a]["role"] = ev[a]["role"].fillna("NA").astype(str)
    if ev[a] is not None: ev[a]["lb"] = np.clip(np.floor(ev[a].l0.values), 0, 4).astype(int).astype(str)
    print(f"BV|eval|{a}|legs={0 if ev[a] is None else len(ev[a]):,}", flush=True)
def fitw(X, y, w, prior, k):
    th = prior.copy()
    for _ in range(C.MAX_ITER):
        p = C.sig(X @ th)
        g = X.T @ (w * (y - p)) - k * (th - prior)
        H = -(X.T * (w * p * (1 - p))) @ X - k * np.eye(X.shape[1])
        s = np.linalg.solve(H, g); th = th - s
        if np.abs(s).max() < C.TOL: break
    return th
def fit_set_w(tr, asof, hl):
    """Same hierarchy/order as calib_map_v2.fit_set, each leg weighted 0.5**(age_days/hl) (age relative to the as-of date)."""
    tr = tr.sort_values(["game_date", "prop", "side", "line", "hp", "d", "won"], kind="mergesort").reset_index(drop=True)
    X = C.basis(tr.z.values, tr.d.values); y = tr.won.values.astype("float64")
    w = 0.5 ** ((pd.Timestamp(asof) - pd.to_datetime(tr.game_date)).dt.days.values / float(hl))
    out = {(0, ()): (fitw(X, y, w, C.IDENTITY, C.KS[0]), len(tr))}
    prev_cols, prev_map = None, None
    for li, cols in enumerate(C.CHAIN, start=1):
        grp = tr.groupby(list(cols), sort=True).indices; cur = {}
        for key, idx in grp.items():
            key = key if isinstance(key, tuple) else (key,)
            par = out[(0, ())][0] if prev_cols is None else prev_map.get(tuple(tr[c].values[idx[0]] for c in prev_cols), out[(0, ())][0])
            cur[key] = fitw(X[idx], y[idx], w[idx], par, C.KS[li]); out[(li, key)] = (cur[key], len(idx))
        prev_cols, prev_map = cols, cur
    return out
E = 1e-6
def ll(p, y): p = np.clip(p, E, 1 - E); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
res = {v: [] for v in VARS}
for a in ASOF:
    if ev[a] is None: continue
    tr = tr_all[tr_all.gd < pd.Timestamp(a)]
    for v in VARS:
        setup(v); t0 = _time.time()
        cells = fit_set_w(tr, a, 180 if v == "V16" else 90) if v in ("V16", "V17") else C.fit_set(tr)
        e = ev[a].copy(); e["pc"] = C.apply_set(cells, e); e["y"] = e.won.astype(float); e["asof"] = a; e["v"] = v
        res[v].append(e[["asof", "app", "prop", "side", "pc", "hp", "y", "d", "lt"]])
        print(f"BV|fit|{a}|{v}|cells={len(cells)}|{_time.time()-t0:.0f}s", flush=True)
def gap(g): return 100 * (g.y.mean() - g.pc.mean()) if len(g) else float("nan")
print("BV|SUMMARY", flush=True)
for v in VARS:
    if not res[v]: continue
    df = pd.concat(res[v], ignore_index=True); bp = df[df.pc >= .65]
    un = bp[bp.side == "Under"]; ov = bp[bp.side == "Over"]
    ps = [(abs(gap(g)), k, len(g)) for k, g in bp.groupby(["prop", "side"]) if len(g) >= 1000]
    ap = [(gap(g), k, len(g)) for k, g in un.groupby("app") if len(g) >= 1000]
    worst = max(ps) if ps else (0, "-", 0)
    print(f"BV|{v}|propside|" + ";".join(f"{k[0]}/{k[1]}:{gap(g):+.1f}(n={len(g):,})" for k, g in bp.groupby(["prop", "side"]) if len(g) >= 500 and (abs(gap(g)) > 2 or k[0] in ("steals", "blocks", "turnovers", "stocks"))), flush=True)
    print(f"BV|{v}|ll={ll(df.pc, df.y):.5f}|brier={np.mean((df.pc-df.y)**2):.5f}|Over_gap={gap(ov):+.2f}|Under_gap={gap(un):+.2f}|Under_pc>.9={gap(un[un.pc>.9]):+.2f}(n={int((un.pc>.9).sum()):,})"
          f"|Under_d>1={gap(un[un.d>1]):+.2f}|worst_prop_side={worst[0]:.2f}{worst[1]}n={worst[2]:,}|app_Under=" + ",".join(f"{k}:{g:+.1f}" for g, k, n in ap), flush=True)
print("BV|done", flush=True)
