#!/usr/bin/env python3
"""X2 RERUN: re-run the published x2 studies on nba_research.x2_legs BEFORE and AFTER the 2026-12-24 p_mkt/team repair.
Study code is imported unchanged; no study save()/main write path is executed. Study connections are read-only.
Writes only nba_research.x2_rerun_out and nba_research.x2_rerun_params.
MODE old    = x2_legs overlaid with the before-images of x2_legs_repair_before (temp view)
     new    = x2_legs as it is now; stored final-HP params (the frozen definition)
     newfit = new, with the final-HP params of 2026-11 / 2026-12 refitted on the repaired table (PART=refit writes them)
env: PART=a,b,..  MODES=old,new"""
import os, sys, re, json, time, math, inspect, subprocess, traceback
import numpy as np, pandas as pd
import psycopg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

T0 = time.time()
def log(*a): print(f"[rerun {time.time()-T0:6.0f}s]", *a, flush=True)

_connect = psycopg.connect
_execute = psycopg.Cursor.execute
_copy = psycopg.Cursor.copy
MODE = os.environ.get("MODE", "new")
PART = os.environ.get("PART", "")

REPAIRED = ["p_mkt", "n_books", "p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px", "team", "opp", "is_home", "game_id",
            "commence_time", "mins_to_tip", "spread", "total", "gl_src", "b2b", "opp_b2b", "line_type"]
KEY = ["game_date", "app", "name_key", "prop", "line", "side"]

# ------------------------------------------------------------------ own writer (never patched)
_W = None
_N = 0
def writer():
    global _W
    if _W is None:
        _W = _connect(os.environ["DATABASE_URL"], autocommit=True)
        with _W.cursor() as cur:
            try:
                _execute(cur, "CREATE TABLE IF NOT EXISTS nba_research.x2_rerun_out (part text, mode text, section text, row_no int, data jsonb, run_ts timestamptz DEFAULT now())")
                _execute(cur, "CREATE TABLE IF NOT EXISTS nba_research.x2_rerun_params (section text, row_no int, data jsonb)")
            except psycopg.Error as ex:
                log("create race", ex)
            _execute(cur, "DELETE FROM nba_research.x2_rerun_out WHERE part=%s AND mode=%s", (PART, MODE))
    return _W

def clean(v):
    if isinstance(v, dict): return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [clean(x) for x in v]
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float) and not math.isfinite(v): return None
    return v

def put(rows):
    """rows = [(section, dict)]"""
    global _N
    if not rows: return
    w = writer()
    with w.cursor() as cur, _copy(cur, "COPY nba_research.x2_rerun_out (part,mode,section,row_no,data) FROM STDIN") as cp:
        for s, r in rows:
            cp.write_row((PART, MODE, s, _N, json.dumps(clean(r), default=str))); _N += 1
    log("saved", len(rows), "rows", sorted({s for s, _ in rows})[:8])

def emit(section, **r):
    print("RR|" + MODE + "|" + section + "|" + json.dumps(clean(r), default=str), flush=True)
    put([(section, r)])

# ------------------------------------------------------------------ redirect the studies
def _rewrite(sql):
    if not isinstance(sql, str): return sql
    if MODE == "old": sql = re.sub(r"nba_research\.x2_legs\b", "x2_legs_old", sql)
    if MODE == "newfit": sql = re.sub(r"nba_research\.x2_final_out\b", "x2_final_refit", sql)
    return sql

def _exec_patched(self, query, *a, **k): return _execute(self, _rewrite(query), *a, **k)
def _copy_patched(self, statement, *a, **k): return _copy(self, _rewrite(statement), *a, **k)

def _connect_patched(*a, **k):
    c = _connect(*a, **k)
    with c.cursor() as cur:
        if MODE == "old":
            _execute(cur, "SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_legs' ORDER BY ordinal_position")
            cols = [r[0] for r in cur.fetchall()]
            sel = ", ".join(f'CASE WHEN b.game_date IS NOT NULL THEN b."{x}" ELSE l."{x}" END AS "{x}"' if x in REPAIRED else f'l."{x}"' for x in cols)
            on = " AND ".join(f"l.{x} = b.{x}" for x in KEY)
            _execute(cur, "SET enable_nestloop = off")        # the overlay join is mis-estimated as tiny and nested-loops otherwise
            _execute(cur, f"CREATE TEMP VIEW x2_legs_old AS SELECT {sel} FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_legs_repair_before b ON {on}")
        if MODE == "newfit":
            _execute(cur, "SELECT count(*) FROM nba_research.x2_rerun_params"); assert cur.fetchone()[0] == 2, "run PART=refit MODES=new first"
            _execute(cur, "CREATE TEMP VIEW x2_final_refit AS SELECT section, row_no, data FROM nba_research.x2_final_out WHERE NOT (section='params' AND data->>'month' IN "
                          "(SELECT data->>'month' FROM nba_research.x2_rerun_params)) UNION ALL SELECT section, row_no, data FROM nba_research.x2_rerun_params")
        _execute(cur, "SET default_transaction_read_only = on")
        _execute(cur, "SET statement_timeout = '900s'")
    if not c.autocommit: c.commit()
    return c

def install():
    psycopg.connect = _connect_patched
    psycopg.Cursor.execute = _exec_patched
    psycopg.Cursor.copy = _copy_patched

def check():
    """the overlay really is the old table: one view row per table row, every before-image row matched once."""
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    if MODE == "old":
        with c.cursor() as cur:
            def one(sql):                                   # not rewritten: the checks name their tables themselves
                _execute(cur, sql); return cur.fetchone()[0]
            n = one("SELECT count(*) FROM nba_research.x2_legs")
            nv = one("SELECT count(*) FROM x2_legs_old")
            m = one("SELECT count(*) FROM nba_research.x2_legs l JOIN nba_research.x2_legs_repair_before b USING (game_date, app, name_key, prop, line, side)")
            nb = one("SELECT count(*) FROM nba_research.x2_legs_repair_before")
            ch = one("SELECT count(*) FROM nba_research.x2_legs l JOIN nba_research.x2_legs_repair_before b USING (game_date, app, name_key, prop, line, side) WHERE l.p_mkt IS DISTINCT FROM b.p_mkt")
        emit("overlay", legs=n, view_rows=nv, matched=m, before_rows=nb, p_mkt_changed=ch)
        assert nv == n and m == nb
    c.close()

def day_boot(d, ret, n=4000, seed=1):
    g = pd.DataFrame(dict(d=d, r=ret)).groupby("d").r.agg(["sum", "size"]); s = g["sum"].values; k = g["size"].values
    if len(s) < 5: return None, None
    ix = np.random.default_rng(seed).integers(0, len(s), (n, len(s))); v = s[ix].sum(1) / k[ix].sum(1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))

# ================================================================== parts
def part_under():
    os.environ["STAGE"] = "final"
    import research_x2_under as U
    L = U.load()
    def st(S):
        U.RNG = np.random.default_rng(1)
        return U.stat(S)
    pools = [("prizepicks", "U", False), ("prizepicks", "O", False), ("underdog", "U", True), ("underdog", "U", False), ("betr", "U", True),
             ("sleeper", "U", True), ("fliff", "U", True)]
    for app, side, strict in pools:
        M = U.pool(L, app, side, strict)
        if side == "O": M = M.assign(p_u=M.p_o)
        rules = ["orig", "n10"] if side == "O" else ["orig", "n10", "agree50", "agree50+n10"]
        if app == "prizepicks" and side == "U":
            M = U.add_other(M, L, app); rules += ["priced50", "unpriced", "market", "blend+n10"]
        for name in rules:
            T = U.rule(M, name)
            tag = dict(app=app, side=side, strict=strict, rule=name)
            for s, g in T.groupby("season"):
                emit("under", **tag, window=s, **st(g))
                for lab, h in (("priced", g[g.mkt_u.notna()]), ("unpriced", g[g.mkt_u.isna()])):
                    if len(h): emit("under_split", **tag, window=s, split=lab, **st(h))
            d = T[(T.d >= "2026-12-01")]
            if len(d): emit("under", **tag, window="2026-12", **st(d))
            x = T[T.season == "2026-27"]
            if app == "prizepicks" or name == "orig":
                put([("under_picks", dict(**tag, picks=[f"{a}|{b}|{c}|{float(e)}" for a, b, c, e in zip(x.d, x.nk, x["prop"], x.line)]))])
        log("under pool done", app, side, strict)

def part_newmkt():
    os.environ["STAGE"] = "final"
    import research_x2_newmkt as N
    c, L, hist = N.load("2026-10-20", "2026-12-31")
    E = N.cell_means(N.prepare(L, hist))
    for r in N.RULES:
        for window, W in (("dev", E[E.d <= N.DEV[1]]), ("final", E[E.d >= N.FIN[0]])):
            nd = (W if r["app"] == "pooled" else W[W.app == r["app"]]).d.nunique()
            S, T = N.apply_rule(W, r); N.RNG = np.random.default_rng(1)
            emit("newmkt", rule=r["name"], window=window, **N.stat(T, ci=True, days=nd))
            g = T[T.y.notna()]
            for k, h in g.groupby(g.u1):
                emit("newmkt_split", rule=r["name"], window=window, unpriced=bool(k), n=len(h), hit=h.y.mean(), roi=h.ret.mean())
            if window == "final":
                N.RNG = np.random.default_rng(1)
                emit("newmkt_ctrl", rule=r["name"], cell=N.draws(S, T, ["app", "d", "bp", "side"]), price=N.draws(S.assign(bb=S.be.round(2)), T.assign(bb=T.be.round(2)), ["app", "d", "bb"]))
            put([("newmkt_picks", dict(rule=r["name"], window=window, picks=[f"{a}|{b}|{c}|{float(e)}|{f}" for a, b, c, e, f in zip(T.d, T.nk, T.bp, T.line, T.app)]))])
    log("newmkt done")

def part_betr():
    os.environ["STAGE"] = "test"
    import research_x2_betr_under as BU
    lo, hi = BU.PERIOD["test"]
    c = BU.F.conn()
    X = BU.score(c, lo, hi)
    for col, typ in (x.split()[:2] for x in BU.COLS.split(", ")):
        if typ == "real" and col in X:                 # the study reads these back from a real column
            X[col] = pd.to_numeric(X[col], errors="coerce").astype(np.float32).astype(str).astype(float)
    Y = X.sort_values(["d", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    real_q = BU.F.q
    BU.F.q = lambda conn, sql: Y.copy() if sql.startswith(f"SELECT * FROM {BU.LEGT}") else real_q(conn, sql)
    D = BU.load(c, lo, hi); BU.F.q = real_q
    days = D.d.nunique()
    rules = [BU.ORIG] + BU.CANDS + [BU.R("market_only_top5", key="p_mktonly"), BU.R("baseline_only_top5", key="p_base")]
    for r in rules:
        S = BU.pick(D, r)
        for window, T in (("2026-27", S), ("2026-12", S[S.d >= "2026-12-01"])):
            BU.RNG = np.random.default_rng(1)
            emit("betr", rule=r["name"], window=window, **{k: BU.clean(v) for k, v in BU.stat(T, {}, days_all=days if window == "2026-27" else T.d.nunique()).items()})
        for k, h in S[S.y.notna()].groupby(S.atype == 0):
            emit("betr_split", rule=r["name"], priced_exact=bool(k), n=len(h), hit=h.y.mean(), roi_pct=100 * (h.y.mean() / BU.BE_STD - 1))
        put([("betr_picks", dict(rule=r["name"], picks=[f"{a}|{b}|{c}|{float(e)}" for a, b, c, e in zip(S.d, S.nk, S["prop"], S.line)]))])
    S = BU.pick(D[D.y.notna()], BU.ORIG)
    emit("betr", rule="orig_voids_dropped_first", window="2026-27", **{k: BU.clean(v) for k, v in BU.stat(S, {}, days_all=days).items()})

def part_apps3():
    os.environ["STAGE"] = "final"
    import research_x2_apps3 as A
    A.slip_sim = lambda *a: []
    c = A.F.conn()
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
        PARAMS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    PHID = PARAMS[max(PARAMS)]["phid"]
    D = A.load(c, "2026-10-20", A.FIN1, PHID, PARAMS, A.APPS)
    edges = A.price_edges(D[D["d"] <= A.DEV1])
    for v in ("r1", "r2", "r3"):
        D["p_" + v] = A.recal(D, v); log("recal", v)
    D = A.add_scores(A.prep(D, edges))
    E = D[(D["d"] >= A.DEV0) & (D["d"] <= A.DEV1)]; Fn = D[(D["d"] >= A.FIN0) & (D["d"] <= A.FIN1)]
    put([("apps3_logloss", r) for r in A.logloss_tab(Fn, ["base", "hp", "p_r1", "p_r2", "p_r3"], "final")])
    for rule in A.RULES:
        for per, S in (("dev", E), ("final", Fn)):
            st, _ = A.rule_eval(S, rule, per)
            if st: emit("apps3", **st)
        log("rule", rule["id"])

def part_slipsim():
    os.environ["FROM"] = "2025-07-01"; os.environ["WRITE"] = "0"
    import research_x2_slipsim as S
    A = S.prepare(S.load_scored())
    for name, spec in S.BANDS.items():
        key = spec[5] if len(spec) > 5 else "score"
        pool = S.band_pool(A, spec).reset_index(drop=True)
        if not len(pool): continue
        x = S.ranked(pool, key); x = x[x.groupby("d").cumcount() < spec[2]]
        for pn, lo, hi in S.PERIODS + [("2026-12", "2026-12-01", "2026-12-31")]:
            y = x[(x.d >= lo) & (x.d <= hi) & (x.res >= 0)]
            if not len(y): continue
            ret = (y.res / y.be - 1).values
            lo95, hi95 = day_boot(y.d.values, ret)
            emit("legs", band=name, window=pn, n=len(y), days=y.d.nunique(), hit=y.res.mean(), roi=ret.mean(), lo95=lo95, hi95=hi95)

def part_gates():
    os.environ["STAGE"] = "final"
    import research_x2_gates as GT
    c, D, M = GT.load(GT.LY.months("2026-10", "2026-12"), "test")
    hist = GT.FN.q(c, f"SELECT DISTINCT app, prop FROM {GT.FN.LEGS} WHERE game_date<'2026-07-01'")
    G = {v: GT.gate_mask(M, D, v) for v in GT.VARS}
    done = [0]
    def flush():
        put([("gates_" + r[1], json.loads(r[3])) for r in GT.OUT[done[0]:]]); done[0] = len(GT.OUT)
    GT.population(D, M, G); flush()
    GT.select_tests(D, M, G, GT.selections(D, hist)); flush()
    GT.volume(D, G); flush()

def part_layer2():
    os.environ["STAGE"] = "test"
    import research_x2_layer2 as LY
    src = inspect.getsource(LY.run_test); marker = "    with c.cursor() as cur:\n"
    assert src.count(marker) == 1
    ns = LY.__dict__
    exec(src.replace(marker, "    return out\n" + marker), ns)
    put([("layer2", r) for r in LY.main()])

def part_resid():
    os.environ.update(STAGE="all", POP=os.environ.get("POP", "reg"), WRITE="1")
    import research_x2_resid as RS
    def save(run):
        put([("resid_" + s, dict(r, resid_run=run)) for s, r in RS.OUT]); RS.OUT = []
    RS.save = save
    RS.main()

def part_fwd():
    """registry R1-R3 (score = p_mkt): the frozen selector of the forward tracker applied to stored legs."""
    import research_x2_forward as FW
    legs = FW.stored_legs("2024-10-01", "2026-12-31")
    legs["won"] = legs.won.map(lambda v: {"t": 1., "true": 1., "1": 1., "1.0": 1., "f": 0., "false": 0., "0": 0., "0.0": 0.}.get(str(v).lower(), np.nan))
    for rid in ("R1", "R2", "R3"):
        r = FW.RULES[rid]
        S = FW.select(FW.pool_of(legs, r), r, None)
        S = S[S.won.notna()]
        season = np.where(S.game_date < "2025-07-01", "2024-25", np.where(S.game_date < "2026-07-01", "2025-26", "2026-27"))
        for w, g in list(S.groupby(season)) + [("2026-12", S[S.game_date >= "2026-12-01"])]:
            if not len(g): continue
            ret = np.where(g.won == 1, 1 / g.breakeven - 1, -1.0)
            lo, hi = day_boot(g.game_date.values, ret)
            emit("fwd", rule=rid, window=w, n=len(g), hit=g.won.mean(), roi=ret.mean(), lo95=lo, hi95=hi)

def part_refit():
    """final HP (design c): refit months 2026-10..12 on this mode's table and compare with the stored parameters."""
    import research_x2_final as F
    from scipy.special import expit
    c = F.conn()
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
        P = {r[0]["month"]: r[0] for r in cur.fetchall()}
    where = "game_date BETWEEN '2024-10-01' AND '2026-12-31'"
    B = F.load_base(c, where); PHID = P[max(P)]["phid"]
    L = F.build(F.load_legs(c, where), B, PHID); log("built", len(L))
    E = L[L.hp_ok & L.won.notna()].sort_values("d", kind="stable").reset_index(drop=True); del L, B
    y = E.won.astype(float).values; o = (E.side == "O").values; yo = np.where(o, y, 1 - y)
    w = 1 / E.groupby("ui").ui.transform("size").values
    X, pri = F.design_X(E, "c"); g1, g2 = F.cell_keys(E, "c"); day = E.d.values
    lam = float(P["2026-12"]["lam"]); assert P["2026-12"]["design"] == "c" and P["2026-12"]["r"] is None
    mk = np.where(E["at"].values == 3, .5, expit(np.nan_to_num(E.xm.values.astype(float))))
    pred = {"stored": np.full(len(E), np.nan), "refit": np.full(len(E), np.nan)}
    keys = sorted(P); params = []
    for m in ("2026-10", "2026-11", "2026-12"):
        s = int(np.searchsorted(day, m + "-01")); e = int(np.searchsorted(day, m + "-32"))
        warm = F.deser(P[keys[keys.index(m) - 1]]["c"])
        par = F.fit_design(X[:s], pri, yo[:s], w[:s], g1[:s], g2[:s], lam, warm)
        st = F.deser(P[m]["c"])
        pred["stored"][s:e] = F.apply_design(X[s:e], pri, g1[s:e], g2[s:e], st)
        pred["refit"][s:e] = F.apply_design(X[s:e], pri, g1[s:e], g2[s:e], par)
        emit("refit_coef", month=m, train_rows=s, max_coef_diff=max(float(np.abs(st["g"] - par["g"]).max()), max(float(np.abs(v - par["2"][k]).max()) for k, v in st["2"].items() if k in par["2"])),
             max_hp_diff=float(np.abs(pred["stored"][s:e] - pred["refit"][s:e]).max()), mean_hp_diff=float(np.abs(pred["stored"][s:e] - pred["refit"][s:e]).mean()),
             legs_moved_1pt=int((np.abs(pred["stored"][s:e] - pred["refit"][s:e]) > .01).sum()), month_rows=e - s)
        params.append(dict(month=m, design="c", lam=lam, phid=PHID, base=P[m].get("base"), c=F.ser(par), r=None))
    pred["market"] = np.where(np.isfinite(pred["stored"]), mk, np.nan)
    for win, m_ in (("2026-27", E.d >= "2026-10-01"), ("2026-12", E.d >= "2026-12-01"), ("2026-10..11", (E.d >= "2026-10-01") & (E.d < "2026-12-01"))):
        for nm, p in pred.items():
            z = m_.values & np.isfinite(p)
            emit("refit_metrics", window=win, model=nm, n=int(z.sum()), logloss=float(F.ll(p[z], yo[z]).mean()), auc=float(F.auc(p[z], yo[z])))
    if MODE == "new":
        w_ = writer()
        with w_.cursor() as cur:
            _execute(cur, "DELETE FROM nba_research.x2_rerun_params")
            for i, d in enumerate(params[1:]):
                _execute(cur, "INSERT INTO nba_research.x2_rerun_params VALUES ('params', %s, %s)", (i, json.dumps(d)))
        log("saved refit params 2026-11, 2026-12")

PARTS = {"under": part_under, "newmkt": part_newmkt, "betr": part_betr, "apps3": part_apps3, "slipsim": part_slipsim, "gates": part_gates,
         "layer2": part_layer2, "resid": part_resid, "fwd": part_fwd, "refit": part_refit}

def child():
    install()
    writer()
    check()
    PARTS[PART]()
    emit("done", seconds=round(time.time() - T0))

def main():
    failed = []
    for part in os.environ["PART"].split(","):
        for mode in os.environ.get("MODES", "old,new").split(","):
            log("=== start", part, mode)
            r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__)], env=dict(os.environ, CHILD="1", PART=part, MODE=mode, MAX_MIN="200"))
            log("=== end", part, mode, "rc", r.returncode)
            if r.returncode: failed.append((part, mode))
    log("failed", failed)
    if failed: sys.exit(1)

if __name__ == "__main__":
    child() if os.environ.get("CHILD") == "1" else main()
