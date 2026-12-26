#!/usr/bin/env python3
"""X2 BANDS8: rank x every prop x side x line class x app, depths and value bands, pre-registered cells, slips from them.
Research only, paper only, NBA. Reads nba_research; writes only nba_research.x2_bands8_prereg / x2_bands8_out.
Order enforced inside one run: (1) dev+val (and, for 2026-only cells, the first half of 2026-27) -> lists stored and committed;
(2) only then are later legs scored against the lists. 2026-27 has been read many times in this project: not untouched data.
p_adj comes from research_x2_final.build; official settlement from research_x2_settle.settle_slip (both imported, not edited).
Run: nba-research-run.yml script=research_x2_bands8.py."""
import gc, json, math, os, sys, time, hashlib, resource
from functools import lru_cache
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_settle as SE  # noqa: E402

T0 = time.time()
END = "2026-12-23"                      # last settled date
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff"]
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
DEPTHS = [1, 2, 3, 5, 8, 10, 15, 20, 30, 10 ** 9]
DNAME = ["1", "2", "3", "5", "8", "10", "15", "20", "30", "all"]
PERIODS = [("2425", "2024-07-01", "2025-06-30"), ("2526", "2025-07-01", "2026-06-30"), ("dev", "2024-07-01", "2026-01-31"),
           ("val", "2026-02-01", "2026-06-30"), ("dv", "2024-07-01", "2026-06-30"), ("2627", "2026-07-01", END),
           ("26a", "2026-07-01", "2026-11-08"), ("26b", "2026-11-09", END), ("H1", "2026-07-01", "2026-11-21"),
           ("H2", "2026-11-22", END), ("H1a", "2026-07-01", "2026-11-06"), ("H1b", "2026-11-07", "2026-11-21")]
PI = {p[0]: i for i, p in enumerate(PERIODS)}
RANKERS = ["pbase", "pwin", "value", "pmkt", "padj", "bval", "mval", "aval"]   # last three: value forms (differ only where break-even varies)
EDGES = np.round(np.arange(-.10, .2001, .01), 2)     # value band edges
NNULL = int(os.environ.get("NNULL", "20"))
NBOOT = 2000
POOLMAX = 150            # best legs kept per app and day when slips are built

def log(*a):
    print(f"[{time.time()-T0:6.0f}s {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6:5.1f}GB]", *a, flush=True)

def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return round(v, 4) if math.isfinite(v) else None
    return v

class DB:
    """a fresh connection per write: idle sockets do not survive long compute on hosted runners."""
    def __init__(s):
        s.url = os.environ.get("DATABASE_URL")
        s.out, s.n = [], 0
        if s.url:
            with s.conn() as c:
                for t, cols in (("prereg", "made_at timestamptz DEFAULT now(), list text, data jsonb"), ("out", "section text, data jsonb"), ("res", "section text, data jsonb")):
                    c.execute(f"CREATE TABLE IF NOT EXISTS nba_research.x2_bands8_{t} ({cols})")
                    c.execute(f"TRUNCATE nba_research.x2_bands8_{t}")

    def conn(s):
        import psycopg
        c = psycopg.connect(s.url, autocommit=True)
        c.execute("SET statement_timeout='900s'")
        return c

    def prereg(s, name, data):
        txt = json.dumps(clean(data))
        h = hashlib.sha256(txt.encode()).hexdigest()[:16]
        if s.url:
            with s.conn() as c:
                c.execute("INSERT INTO nba_research.x2_bands8_prereg (list, data) VALUES (%s, %s)", (name, txt))
        log("PREREG", name, "entries", len(data), "bytes", len(txt), "sha", h)
        s.emit("prereg", list=name, entries=len(data), sha=h)

    def emit(s, section, **r):
        s.out.append((section, json.dumps(clean(r))))

    def flush(s):
        if s.url and s.out:
            with s.conn() as c:
                for tab, big in (("x2_bands8_out", True), ("x2_bands8_res", False)):
                    with c.cursor() as cur, cur.copy(f"COPY nba_research.{tab} (section, data) FROM STDIN") as cp:
                        for r in s.out:
                            if (r[0] in ("matrix", "bands")) == big:
                                cp.write_row(r)
        s.n += len(s.out); s.out = []

DISC = """WITH cons AS (SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM nba_research.x2_legs
 WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3),
 pp AS (SELECT game_date, name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM nba_research.x2_legs WHERE app='prizepicks'
 AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3,4),
 r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line-cons.c)) OVER w AS best FROM pp LEFT JOIN cons
 USING (game_date,name_key,prop) WINDOW w AS (PARTITION BY pp.game_date,pp.name_key,pp.prop))
 SELECT game_date::text d, name_key nk, prop, line::float8 line FROM r WHERE po>=0.62 OR line-c<=-3 OR (spread>=1.5 AND abs(line-c)>best+1e-9 AND abs(line-c)>1.0)"""

APPNUM = {0: "prizepicks", 1: "underdog", 2: "sleeper", 3: "betr", 4: "fliff"}
IN_APPS = "('prizepicks','underdog','sleeper','betr','fliff')"
KEY = ["d", "app", "nk", "prop", "lk", "side"]

def pull(F, c, a, b):
    """one month of legs, settlement, scores and strict price, each by its own indexed query, joined here (one SQL join timed out)."""
    between = f"game_date BETWEEN '{a}' AND '{b}'"
    def keyed(t):
        t["d"] = t.d.astype(str).str[:10]; t["side"] = t.side.astype(str).str.strip()
        t["lk"] = np.round(t.line.astype(float) * 100).astype("int64")
        return t
    raw = F.q(c, f"""SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books,
      team, game_id game_leg, side_status ss, special sp, prediction_market pm FROM nba_research.x2_legs
      WHERE app IN {IN_APPS} AND {between} AND playable IS NOT FALSE AND line>0 AND line_type<>'promo'""")
    if not len(raw):
        return raw
    st = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, status::text status FROM nba_research.x2_settle_legs WHERE app IN {IN_APPS} AND {between}")
    sc = F.q(c, f"""SELECT f.game_date d, f.app, n.name_key nk, pr.prop, f.line, f.side::text side, f.p_win pw, f.p_base pb, f.break_even be
      FROM nba_research.x2_final2_scores f JOIN nba_research.x2_final2_names n ON n.nk_id=f.nk_id JOIN nba_research.x2_final2_props pr ON pr.prop_id=f.prop_id
      WHERE f.app IN (0,1,2,3,4) AND f.{between}""")
    sx = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_strict, lost::int lost FROM nba_research.x2_strict_price WHERE {between}")
    if not len(st):
        return raw.iloc[0:0]
    raw, st = keyed(raw), keyed(st)
    raw = raw.merge(st[KEY + ["status"]].drop_duplicates(KEY), on=KEY, how="inner")
    if len(sc):
        sc = keyed(sc); sc["app"] = sc.app.map(APPNUM)
        raw = raw.merge(sc[KEY + ["pw", "pb", "be"]].drop_duplicates(KEY), on=KEY, how="left")
    else:
        raw["pw"] = raw["pb"] = raw["be"] = np.nan
    pmk = raw.p_mkt.astype(float)
    if len(sx):
        sx = keyed(sx).drop_duplicates(KEY)
        m = raw[KEY].merge(sx[KEY + ["p_strict", "lost"]], on=KEY, how="left")
        has = m.lost.notna().values
        strict = np.where(m.lost.values == 1, np.nan, m.p_strict.values.astype(float))
        pmk = np.where(has, strict, pmk.values)
    raw["pmk"] = np.asarray(pmk, dtype=float)
    log("pulled", a[:7], "legs", len(raw), "scored", int(raw.pw.notna().sum()))
    return raw.drop(columns="lk")

def load():
    import research_x2_final as F
    c = F.conn()
    c.execute("SET max_parallel_workers_per_gather=0")       # parallel hash hit the server's shared-memory limit in another run
    disc = F.q(c, DISC)
    log("discounted PP lines", len(disc))
    B = F.load_base(c, f"game_date BETWEEN '2024-10-01' AND '{END}'")
    PHID = F.phi_defaults(B)
    games = F.q(c, f"SELECT game_date d, player_id pid, game_id gid FROM nba_research.x2_base2 WHERE game_date<='{END}'").drop_duplicates(["d", "pid"])
    games["d"] = games.d.astype(str).str[:10]; games["pid"] = games.pid.astype(float)
    parts, months = [], pd.period_range("2024-10", END[:7], freq="M")
    for m in months:
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), END)
        raw = pull(F, c, a, b)
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        raw = raw.drop_duplicates(["d", "app", "nk", "prop", "line", "side", "lt"]).reset_index(drop=True)
        L = F.build(raw, B, PHID)
        L["pa"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
        new = L.d >= "2026-10-01"
        pmflag = L.pm.astype(str).isin(["t", "True", "true", "1"])
        keep = (~new | (L.ss == 1)) & ~pmflag & (L.status != "N") & L.be.notna()
        L = L[keep].copy()
        L["sp"] = np.where(L.d >= "2026-10-01", L.sp.fillna(0), -1).astype(np.int8)
        L["alt"] = L.is_alt.astype(str).isin(["t", "True", "true"])
        mm = L.mult.astype(float)
        mm = mm.where(mm > 0, L.mult_model.astype(float))
        L["m"] = mm.fillna(1.0)
        L["pid"] = L.pid.astype(float)
        L = L.merge(games, on=["d", "pid"], how="left")
        L["game"] = L.gid.where(L.gid.notna(), L.game_leg)
        parts.append(L[["d", "app", "nk", "prop", "line", "side", "lt", "alt", "sp", "m", "team", "game", "status", "pb", "pw", "pmk", "pa", "be"]])
        log("month", str(m), len(raw), "kept", len(L))
    X = pd.concat(parts, ignore_index=True)
    c.close()
    dk = set(zip(disc.d.astype(str).str[:10], disc.nk, disc.prop, disc.line.astype(float)))
    pp = (X.app == "prizepicks") & (X["lt"] == "regular") & ~X.alt
    idx = np.flatnonzero(pp.values)
    bad = np.zeros(len(X), bool)
    for i, k in zip(idx, zip(X.d.values[idx], X.nk.values[idx], X.prop.values[idx], X.line.values[idx].astype(float))):
        bad[i] = k in dk
    X["disc"] = bad
    log("legs", len(X), "discounted flagged", int(bad.sum()))
    return X

def class_masks(X):
    lt, alt, sp, app = X["lt"].values, X.alt.values, X.sp.values, X.app.values
    half = np.abs(X.line.values - np.round(X.line.values)) > 1e-6
    reg = (lt == "regular") & ~alt
    mlt = ((lt == "higher_payout") | (lt == "lower_payout")) & ~alt
    pp, ud, sl = app == "prizepicks", app == "underdog", app == "sleeper"
    ok = np.isin(sp, (-1, 0, 3))
    ok0 = np.isin(sp, (-1, 0))
    d = X.disc.values
    out = [("prizepicks", "main", pp & reg & ok & half & ~d), ("prizepicks", "whole", pp & reg & ok & ~half & ~d),
           ("prizepicks", "adj", pp & reg & (sp == 3) & half & ~d), ("prizepicks", "std", pp & reg & (sp == 0) & half & ~d),
           ("prizepicks", "goblin", pp & (lt == "goblin")), ("prizepicks", "demon", pp & (lt == "demon")),
           ("underdog", "main", ud & reg & ok0), ("underdog", "mult", ud & mlt & ok0), ("underdog", "allmain", ud & (reg | mlt) & ok0),
           ("underdog", "alt", ud & alt & ok0), ("underdog", "all", ud & ok0),
           ("sleeper", "main", sl & reg & ok0), ("sleeper", "alt", sl & alt & ok0), ("sleeper", "all", sl & ok0),
           ("fliff", "main", (app == "fliff") & reg & ok0), ("betr", "main", (app == "betr") & reg & ok0)]
    return out

class Frame:
    """expanded (leg, cell) table. cells: (app, class, prop, side); prop 'ALL' pools every prop of the class."""

    def __init__(s, X):
        s.days = np.array(sorted(X.d.unique())); s.ND = len(s.days)
        day = np.searchsorted(s.days, X.d.values).astype(np.int32)
        prop = pd.Categorical(X.prop); side = (X.side.values == "O").astype(np.int8)
        s.player = pd.factorize(X.nk)[0].astype(np.int64); s.NP = int(s.player.max()) + 1
        s.cells, legi, cell = [], [], []
        for app, cls, mask in class_masks(X):
            ix = np.flatnonzero(mask)
            if not len(ix):
                continue
            for pooled in (False, True):
                key = (np.zeros(len(ix), int) if pooled else prop.codes[ix].astype(int)) * 2 + side[ix]
                u, inv = np.unique(key, return_inverse=True)
                base = len(s.cells)
                for k in u:
                    s.cells.append((app, cls, "ALL" if pooled else str(prop.categories[k // 2]), "O" if k % 2 else "U"))
                legi.append(ix.astype(np.int32)); cell.append((base + inv).astype(np.int32))
        s.leg = np.concatenate(legi); s.cell = np.concatenate(cell); s.NC = len(s.cells)
        s.day = day[s.leg]; s.cd = s.cell.astype(np.int64) * s.ND + s.day; s.pl = s.player[s.leg]
        st = X.status.values[s.leg]
        be = X.be.values.astype(float)[s.leg]
        be = be.astype(np.float32); s.be = be
        s.n = np.isin(st, ("W", "L")).astype(np.float32)
        s.w = (st == "W").astype(np.float32)
        s.ret = np.where(st == "W", 1 / be - 1, np.where(st == "L", -1.0, 0.0)).astype(np.float32)
        s.tie = pd.util.hash_array(s.leg.astype(np.int64) * 7919 + 13)
        pb, pw, pm, pa = (X[c].values.astype(np.float32)[s.leg] for c in ("pb", "pw", "pmk", "pa"))
        s.score = dict(pbase=pb, pwin=pw, value=pw - be, pmkt=pm, padj=pa, bval=pb - be, mval=pm - be, aval=pa - be)
        lo = np.full(s.NC, np.inf); hi = np.full(s.NC, -np.inf)
        np.minimum.at(lo, s.cell, be); np.maximum.at(hi, s.cell, be)
        s.const_be = (hi - lo) < 1e-4
        s.per = np.array([(s.days >= a) & (s.days <= b) for _, a, b in PERIODS])     # nper x ND
        log("frame: days", s.ND, "cells", s.NC, "expanded rows", len(s.leg))

    def rank(s, score):
        """-> (expanded row ids kept: one per player per cell-day, best first), their 1-based rank."""
        v = np.flatnonzero(np.isfinite(score))
        o = v[np.lexsort((s.tie[v], -score[v], s.cd[v]))]
        key = s.cd[o] * s.NP + s.pl[o]
        _, first = np.unique(key, return_index=True)
        first.sort(); o = o[first]
        cd = s.cd[o]
        start = np.flatnonzero(np.r_[True, cd[1:] != cd[:-1]])
        rank = np.arange(len(o)) - np.repeat(start, np.diff(np.r_[start, len(o)])) + 1
        return o.astype(np.int32), rank.astype(np.int32)

    def daily(s, o, rank):
        """(3, cells, depth, days) cumulative over depth: n, wins, return."""
        b = np.searchsorted(DEPTHS, rank, side="left")
        nd = len(DEPTHS)
        key = (s.cell[o].astype(np.int64) * nd + b) * s.ND + s.day[o]
        size = s.NC * nd * s.ND
        out = np.empty((3, s.NC, nd, s.ND), np.float32)
        for k, a in enumerate((s.n, s.w, s.ret)):
            out[k] = np.bincount(key, weights=a[o], minlength=size).reshape(s.NC, nd, s.ND)
            np.cumsum(out[k], axis=1, out=out[k])
        return out

    def by_period(s, A):
        """(3, cells, depth, nper)"""
        P = s.per.T.astype(np.float32)
        return np.stack([(A[k].reshape(-1, s.ND) @ P).reshape(s.NC, len(DEPTHS), len(PERIODS)) for k in range(3)])

    def ci(s, A, pname, cells_depths):
        """day-clustered bootstrap 95% of ROI for the (cell, depth) columns in period pname."""
        m = s.per[PI[pname]]
        if not m.any() or not len(cells_depths):
            return np.full((len(cells_depths), 2), np.nan)
        D = int(m.sum())
        W = np.random.default_rng(5).multinomial(D, np.full(D, 1 / D), size=NBOOT).astype(np.float32)
        c, d = cells_depths[:, 0], cells_depths[:, 1]
        out = np.empty((len(c), 2))
        for a in range(0, len(c), 3000):
            N = A[0][c[a:a + 3000], d[a:a + 3000]][:, m].T
            R = A[2][c[a:a + 3000], d[a:a + 3000]][:, m].T
            num, den = W @ R, W @ N
            with np.errstate(all="ignore"):
                q = np.where(den > 0, num / den, np.nan)
            out[a:a + 3000] = np.nanquantile(q, [.025, .975], axis=0).T if len(c[a:a + 3000]) else 0
        return out

def roi_of(T):
    with np.errstate(all="ignore"):
        return np.where(T[0] > 0, T[2] / T[0], np.nan), np.where(T[0] > 0, T[1] / T[0], np.nan)

def distinct(T):
    """depth d adds legs over depth d-1 (otherwise it is the same bet list)."""
    n = T[0][:, :, PI["dv"]] + T[0][:, :, PI["2627"]]
    d = np.ones(n.shape, bool); d[:, 1:] = n[:, 1:] > n[:, :-1] + .5
    return d & (n > 0)

def survivors(T):
    """boolean (cells, depth) lists. A: positive dev and val. B: cells without dev/val history: both parts of the first half.
    Weighted (w321 / w421): first half 2026-27 : 2025-26 : 2024-25, positive weighted ROI and positive in H1 and 25-26 where present."""
    roi, _ = roi_of(T)
    n = T[0]
    g = lambda p: (n[:, :, PI[p]], np.nan_to_num(roi[:, :, PI[p]], nan=-9))
    dn, dr = g("dev"); vn, vr = g("val"); an, ar = g("H1a"); bn, br = g("H1b"); hn, hr = g("H1"); s6n, s6r = g("2526"); s5n, s5r = g("2425")
    dist = distinct(T)
    A = dist & (dn >= 30) & (vn >= 20) & (dr > 0) & (vr > 0)
    nohist = (dn + vn) < 30
    B = dist & nohist & (an >= 12) & (bn >= 10) & (ar > 0) & (br > 0)
    out = dict(A=A, B=B)
    for nm, (w1, w2, w3) in (("w111", (1, 1, 1)), ("w321", (3, 2, 1)), ("w421", (4, 2, 1))):
        num = den = 0
        for w, (cn, cr) in zip((w1, w2, w3), ((hn, hr), (s6n, s6r), (s5n, s5r))):
            have = cn >= 20
            num = num + np.where(have, w * cr, 0); den = den + np.where(have, w, 0)
        with np.errstate(all="ignore"):
            wr = np.where(den > 0, num / np.where(den == 0, 1, den), -9)
        out[nm] = dist & (hn >= 22) & (hr > 0) & ((s6n < 20) | (s6r > 0)) & (wr > 0)
    return out

def phase_matrix(F, X, db, dv_only):
    """dv_only: the arrays passed in hold only the selection data. Returns per ranker totals, survivors, and leg membership."""
    res = {}
    for rk in RANKERS:
        o, rank = F.rank(F.score[rk])
        A = F.daily(o, rank)
        T = F.by_period(A)
        S = survivors(T)
        if rk in ("value", "bval", "mval", "aval"):     # identical to the probability ranking where break-even is constant in the cell
            for k in S:
                S[k] &= ~F.const_be[:, None]
        res[rk] = dict(T=T, S=S)
        log(rk, {k: int(v.sum()) for k, v in S.items()})
    return res

def nulls(F_sel, F_all, db):
    """random ranking through the same selection; then how the random survivors do out of sample."""
    rows = []
    rand_T = None
    for i in range(NNULL):
        rng = np.random.default_rng(1000 + i)
        sc = rng.random(len(F_all.leg))
        o, r = F_all.rank(sc)
        T = F_all.by_period(F_all.daily(o, r))
        S = survivors(T)
        roi, _ = roi_of(T)
        rec = {}
        for k, mask in S.items():
            test = "2627" if k == "A" else "H2"
            sel = mask & (T[0][:, :, PI[test]] >= 10)
            v = roi[:, :, PI[test]][sel]
            vu = v[~F_all.const_be[np.nonzero(sel)[0]]]
            rec[k] = dict(n=int(mask.sum()), n_varbe=int(mask[~F_all.const_be].sum()), tested=int(sel.sum()), pos=float((v > 0).mean()) if len(v) else None,
                          mean=float(v.mean()) if len(v) else None, mean_varbe=float(vu.mean()) if len(vu) else None)
        rows.append(rec)
        rand_T = np.nan_to_num(roi) if rand_T is None else rand_T + np.nan_to_num(roi)
    for k in rows[0]:
        db.emit("null", list=k, reps=NNULL, **{f: float(np.mean([r[k][f] for r in rows if r[k][f] is not None] or [np.nan])) for f in rows[0][k]},
                n_max=int(max(r[k]["n"] for r in rows)))
    return rand_T / NNULL

def bands(F, res, db, stage_lists):
    """value = probability - break-even in 1-point bins; cumulative (value >= t) survivors are a pre-registered list too."""
    nb = len(EDGES) + 1
    out = {}
    for rk, base in (("pbase", "bval"), ("pwin", "value"), ("pmkt", "mval"), ("padj", "aval")):
        o, _ = F.rank(F.score[base])
        val = F.score[base][o]
        b = np.searchsorted(EDGES, val, side="right")
        key = (F.cell[o].astype(np.int64) * nb + b) * F.ND + F.day[o]
        size = F.NC * nb * F.ND
        T = np.empty((3, F.NC, nb, len(PERIODS)))
        P = F.per.T.astype(np.float32)
        for k, a in enumerate((F.n, F.w, F.ret)):
            D = np.bincount(key, weights=a[o], minlength=size).astype(np.float32).reshape(-1, F.ND)
            T[k] = (D @ P).reshape(F.NC, nb, len(PERIODS))
        out[rk] = T
    return out

def band_cum(T):
    return np.cumsum(T[:, :, ::-1], axis=2)[:, :, ::-1]      # value >= lower edge of bin

class Leg:
    __slots__ = ("nk", "prop", "line", "side", "m", "team", "game", "st", "lt", "val", "be", "p")

SIZES = [2, 3, 4, 5, 6]

def structures(app):
    if app == "prizepicks":
        return [(s, k) for k in SIZES for s in ("power", "flex")]
    if app == "underdog":
        return [("standard", 2)] + [("flex", k) for k in SIZES if k >= 3] + [("standard", k) for k in SIZES if k >= 3]
    if app == "sleeper":
        return [("max", k) for k in SIZES] + [("flex", k) for k in SIZES if k >= 3]
    if app == "fliff":
        return [("max", k) for k in SIZES]
    return [(s, k) for k in SIZES for s in ("perfect", "dynamic")]

@lru_cache(maxsize=None)
def settle_c(app, structure, sig):
    legs = [dict(status=st, team="t%d" % i, game_id="g%d" % i, mult=m, side=side, player=i, line_type=lt)
            for i, (st, m, side, lt) in enumerate(sig)]
    try:
        return float(SE.settle_slip(app, structure, legs, mode="conservative"))
    except Exception as e:                       # not offered by the app, or unpriceable: left out and counted in meta
        k = "%s %s %s: %s" % (app, structure, type(e).__name__, str(e)[:80])
        ERRS[k] = ERRS.get(k, 0) + 1
        return float("nan")

ERRS = {}

def settle(app, structure, legs, d, paid=False):
    sig = tuple((l.st, round(l.m, 3), "more" if l.side == "O" else "less", l.lt) for l in legs)
    v = settle_c(app, structure, sig)
    if paid and app == "underdog" and len(legs) == 2 and d < "2026-02-20" and v > 1 + 1e-9:
        v = math.floor(v * 3.0 / 3.5 * 100 + .5) / 100
    return v

def build_day(legs, k, games, K, share=.34):
    """legs best first, one per player. Greedy: each leg once, different games and teams, game in <= 34% of the slips."""
    target = min(K, len(legs) // k)
    if target < 1:
        return []
    cap = max(1, int(share * target)) if games >= 3 else 10 ** 9
    while True:
        used, gn, out = set(), {}, []
        for i, a in enumerate(legs):
            if len(out) >= target:
                break
            if i in used or gn.get(a.game, 0) >= cap:
                continue
            slip, ids, gs, ts = [a], [i], {a.game}, {a.team}
            for j in range(i + 1, len(legs)):
                if len(slip) == k:
                    break
                c = legs[j]
                if j in used or c.game in gs or c.team in ts or gn.get(c.game, 0) >= cap:
                    continue
                slip.append(c); ids.append(j); gs.add(c.game); ts.add(c.team)
            if len(slip) < k:
                continue
            used.update(ids)
            for g in gs:
                gn[g] = gn.get(g, 0) + 1
            out.append(slip)
        if cap == 10 ** 9 or not out:
            return out
        want = max(1, int(share * len(out)))
        if want >= cap:
            return out
        cap = want

def runs(flag):
    if not len(flag):
        return np.array([0])
    x = np.diff(np.concatenate([[0], np.asarray(flag).astype(np.int8), [0]]))
    a, b = np.flatnonzero(x == 1), np.flatnonzero(x == -1)
    return b - a if len(a) else np.array([0])

def boot_dd95(S_, N_, L=170, blk=7, B=2000):
    rng = np.random.default_rng(11)
    D = len(N_)
    st = rng.integers(0, D, (B, L // blk + 1))
    idx = ((st[:, :, None] + np.arange(blk)) % D).reshape(B, -1)[:, :L]
    eq = np.cumsum(N_[idx], 1)
    return float(np.quantile((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1), .95))

def risk(days, S_, N_, C, W, full=True):
    pl = S_ > 0
    if pl.sum() < 3:
        return None
    s, n = S_[pl], N_[pl]
    rng = np.random.default_rng(3)
    ix = rng.integers(0, len(s), (NBOOT, len(s)))
    bs = n[ix].sum(1) / s[ix].sum(1)
    r = dict(days=int(pl.sum()), spd=float(C.sum() / pl.sum()), stake_day=float(S_.sum() / pl.sum()), roi=float(n.sum() / s.sum()),
             lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), profit=float(N_.sum()))
    if full:
        eq = np.cumsum(N_)
        mdd = float((np.maximum.accumulate(np.maximum(eq, 0)) - eq).max())
        lr = np.concatenate([np.sort(runs(n < -1e-9))[::-1], [0, 0]])
        dd95 = boot_dd95(S_, N_)
        r.update(mdd=mdd, l1=int(lr[0]), l2=int(lr[1]), lose_day=float((n < -1e-9).mean()), drought=int(runs(W[pl] == 0).max()),
                 worst=float(N_.min()), bank=float(max(mdd, dd95) / .25))
    return r

def day_vectors(days, slips, app_of):
    """slips: {day index: [(app, legs, ret_today, ret_paid)]} -> S, N, C, W, Npaid."""
    n = len(days)
    S_, N_, C, W, Np = (np.zeros(n) for _ in range(5))
    for j, lst in slips.items():
        for app, _, v, vp in lst:
            st = STAKE[app]
            S_[j] += st; N_[j] += st * (v - 1); Np[j] += st * (vp - 1); C[j] += 1; W[j] += v > 1 + 1e-9
    return S_, N_, C, W, Np

def rows_for(days, slips, periods, first=None, full=True):
    S_, N_, C, W, Np = day_vectors(days, slips, None)
    out = {}
    for per, a, b in periods:
        m = (days >= a) & (days <= b)
        if first is not None:
            m &= days >= first
        if not (S_[m] > 0).any():
            continue
        r = risk(days[m], S_[m], N_[m], C[m], W[m], full)
        if r:
            if per in ("2425", "2526", "dv"):
                r["roi_paid"] = float(Np[m].sum() / S_[m].sum())
            out[per] = r
    return out

SLIP_PER = [p for p in PERIODS if p[0] in ("2425", "2526", "dv", "2627", "26a", "26b", "H1", "H2")]

def eligible(F, X, cellid):
    app, cls, prop, side = F.cells[cellid]
    if app == "prizepicks" and (cls == "whole" or (cls in ("goblin", "demon") and side == "U")):
        return False
    return True

def members(F, res, lists, key):
    """boolean over expanded rows of F: row is inside any selected (cell, ranker, depth) of list `key`; and its best cell ROI."""
    inside = np.zeros(len(F.leg), bool); croi = np.full(len(F.leg), -9.0)
    for rk in RANKERS:
        sel = lists[rk][key]                      # (cells, depth) bool + roi
        if sel is None or not sel[0].any():
            continue
        mask, roi = sel
        deepest = np.where(mask.any(1), mask.shape[1] - 1 - np.argmax(mask[:, ::-1], 1), -1)
        o, rank = res[rk]["order"], res[rk]["rank"]
        b = np.searchsorted(DEPTHS, rank, side="left")
        dp = deepest[F.cell[o]]
        hit = b <= dp
        rows = o[hit]
        r = roi[F.cell[rows], dp[hit]]
        inside[rows] = True
        np.maximum.at(croi, rows, r)
    return inside, croi

def pool_days(F, X, legrows, rows, value, first=None):
    """rows: expanded-row ids; value: array aligned to rows. -> {(app, day index): [Leg]} best value first, one per player."""
    li = F.leg[rows]
    ok = np.isfinite(value)
    li, value = li[ok], value[ok]
    o = np.argsort(-value, kind="stable")
    li, value = li[o], value[o]
    _, f = np.unique(li, return_index=True)
    f.sort(); li, value = li[f], value[f]
    df = pd.DataFrame({"i": li, "v": value, "app": X.app.values[li], "day": np.searchsorted(F.days, X.d.values[li]), "nk": X.nk.values[li]})
    df = df.drop_duplicates(["app", "day", "nk"])
    cols = {c: X[c].values for c in ("nk", "prop", "line", "side", "m", "team", "game", "status", "lt", "be", "pw")}
    out = {}
    for app, day, i, v in zip(df.app.values, df.day.values, df.i.values, df.v.values):
        l = Leg()
        l.nk, l.prop, l.line, l.side = cols["nk"][i], cols["prop"][i], float(cols["line"][i]), cols["side"][i]
        l.m = float(cols["m"][i]); l.st = cols["status"][i]; l.be = float(cols["be"][i]); l.p = float(cols["pw"][i])
        t = cols["team"][i]; l.team = t if isinstance(t, str) and t else "solo~" + l.nk
        g = cols["game"][i]; l.game = str(g).split(".")[0].lstrip("0") if g == g and g not in (None, "") else "solo~" + l.team
        lt = cols["lt"][i]; l.lt = lt if (app == "prizepicks" and lt in ("goblin", "demon")) else "standard"
        l.val = float(v)
        lst = out.setdefault((app, int(day)), [])
        if len(lst) < POOLMAX:
            lst.append(l)
    return out

def slips_for(pool, app, k, structs, games, K):
    """one build per size; settle under each structure of that size. -> {structure: {day: [(app, legs, v, vpaid)]}}"""
    out = {s: {} for s in structs}
    for (a, day), legs in pool.items():
        if a != app:
            continue
        built = build_day(legs, k, games[day], K)
        for s in structs:
            lst = []
            for sl in built:
                v = settle(app, s, sl, G_DAYS[day])
                if v == v:
                    lst.append((app, sl, v, settle(app, s, sl, G_DAYS[day], True)))
            if lst:
                out[s][day] = lst
    return out

G_DAYS = None
KS = [1, 3, 5, 10, 999]

def shrink(X):
    """same values, shared string objects and 32-bit numbers: the full frame must fit a small runner."""
    for c in ("lt", "nk", "prop", "side", "status", "app", "d", "team", "game"):
        v = X[c].values
        codes, u = pd.factorize(np.asarray(v, dtype=object), use_na_sentinel=False)
        X[c] = pd.Series(np.asarray(u, dtype=object)[codes], index=X.index, dtype=object)
    for c in ("m", "pb", "pw", "pmk", "pa", "be"):
        X[c] = X[c].astype(np.float32)
    X["sp"] = X["sp"].astype(np.int8)
    return X

def main():
    global G_DAYS
    db = DB()
    X = load()
    X = X.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
    X = shrink(X)
    gc.collect()

    sel_end = {"A": "2026-06-30", "B": "2026-11-21"}
    cols = ["app", "d", "nk", "prop", "line", "side", "lt", "alt", "sp", "status", "pb", "pw", "pmk", "pa", "be", "disc"]
    Xs = X.loc[X.d <= sel_end["B"], cols].reset_index(drop=True)       # nothing after 11-21 is visible to any list
    Fs = Frame(Xs)
    del Xs
    sres = phase_matrix(Fs, None, db, True)
    Xa = X.loc[X.d <= sel_end["A"], cols].reset_index(drop=True)
    Fa = Frame(Xa)
    del Xa
    ares = phase_matrix(Fa, None, db, True)

    def entries(Fr, res, key, per1, per2):
        out = []
        for rk in RANKERS:
            T = res[rk]["T"]; roi, hit = roi_of(T)
            for c, d in zip(*np.nonzero(res[rk]["S"][key])):
                out.append([*Fr.cells[c], rk, DNAME[d], int(T[0][c, d, PI[per1]]), float(roi[c, d, PI[per1]]),
                            int(T[0][c, d, PI[per2]]), float(roi[c, d, PI[per2]])])
        return out

    db.prereg("A_dev_val", entries(Fa, ares, "A", "dev", "val"))
    db.prereg("B_2026_first_half", entries(Fs, sres, "B", "H1a", "H1b"))
    for w in ("w111", "w321", "w421"):
        db.prereg(w, entries(Fs, sres, w, "H1", "2526"))

    bsel = bands(Fa, ares, db, None)
    blist = []
    bmask = {}
    for rk, T in bsel.items():
        C = band_cum(T); roi, _ = roi_of(C)
        d = np.ones(C[0].shape[:2], bool); d[:, :-1] = (C[0][:, :-1, PI["dv"]] > C[0][:, 1:, PI["dv"]] + .5)
        m = d & (C[0][:, :, PI["dev"]] >= 30) & (C[0][:, :, PI["val"]] >= 20) & (np.nan_to_num(roi[:, :, PI["dev"]], nan=-9) > 0) & (np.nan_to_num(roi[:, :, PI["val"]], nan=-9) > 0)
        bmask[(rk, "A")] = m
        for c, b in zip(*np.nonzero(m)):
            blist.append([*Fa.cells[c], rk, float(EDGES[b - 1]) if b > 0 else -1.0, int(C[0][c, b, PI["dev"]]), float(roi[c, b, PI["dev"]]),
                          int(C[0][c, b, PI["val"]]), float(roi[c, b, PI["val"]])])
    db.prereg("BAND_dev_val", blist)

    for Fr in (Fa, Fs):                                              # only cell names are needed from here on
        Fr.score = Fr.leg = Fr.cell = Fr.day = Fr.cd = Fr.pl = Fr.n = Fr.w = Fr.ret = Fr.be = Fr.tie = None
    gc.collect()
    F = Frame(X)
    G_DAYS = F.days
    games = X.groupby("d").game.nunique().reindex(F.days).values
    for app, cls, m in class_masks(X):
        s = X.d.values < "2026-07-01"
        h2m = m & (X.d.values >= "2026-11-22")
        db.emit("coverage", app=app, cls=cls, legs_dv=int((m & s).sum()), legs_2627=int((m & ~s).sum()), pmkt=float(X.pmk[m].notna().mean()) if m.any() else None,
                pmkt_H2=float(X.pmk[h2m].notna().mean()) if h2m.any() else None, padj=float(X.pa[m].notna().mean()) if m.any() else None)
    fid = {c: i for i, c in enumerate(F.cells)}

    def remap(Fr, mask, roi):
        M = np.zeros((F.NC, mask.shape[1]), bool); R = np.full((F.NC, mask.shape[1]), np.nan)
        ix = np.array([fid[c] for c in Fr.cells])
        M[ix] = mask; R[ix] = roi
        return M, R

    lists = {rk: {} for rk in RANKERS}
    for rk in RANKERS:
        Ta, Ts = ares[rk]["T"], sres[rk]["T"]
        ra, _ = roi_of(Ta); rs, _ = roi_of(Ts)
        ok_a = np.array([eligible(Fa, None, i) for i in range(Fa.NC)])[:, None]
        ok_s = np.array([eligible(Fs, None, i) for i in range(Fs.NC)])[:, None]
        S, B = ares[rk]["S"]["A"] & ok_a, sres[rk]["S"]["B"] & ok_s
        n = Ta[0]
        roiA = np.nan_to_num(ra)
        T2 = S & (roiA[:, :, PI["dev"]] >= .05) & (roiA[:, :, PI["val"]] >= .05) & (n[:, :, PI["dev"]] >= 100) & (n[:, :, PI["val"]] >= 50)
        cont = np.logical_and.accumulate(ares[rk]["S"]["A"] | ~distinct(Ta), axis=1)
        T3 = T2 & cont
        rb = np.nan_to_num(rs)
        B2 = B & (rb[:, :, PI["H1a"]] >= .05) & (rb[:, :, PI["H1b"]] >= .05) & (Ts[0][:, :, PI["H1a"]] >= 40) & (Ts[0][:, :, PI["H1b"]] >= 30)
        B3 = B2 & np.logical_and.accumulate(sres[rk]["S"]["B"] | ~distinct(Ts), axis=1)
        lists[rk]["T1"] = remap(Fa, S, ra[:, :, PI["dv"]])
        lists[rk]["T2"] = remap(Fa, T2, ra[:, :, PI["dv"]])
        lists[rk]["T3"] = remap(Fa, T3, ra[:, :, PI["dv"]])
        lists[rk]["B1"] = remap(Fs, B, rs[:, :, PI["H1"]])
        lists[rk]["B2"] = remap(Fs, B2, rs[:, :, PI["H1"]])
        lists[rk]["B3"] = remap(Fs, B3, rs[:, :, PI["H1"]])
        for w in ("w111", "w321", "w421"):
            lists[rk][w] = remap(Fs, sres[rk]["S"][w] & ok_s, rs[:, :, PI["H1"]])
        D = np.zeros((F.NC, len(DEPTHS)), bool); DR = np.full((F.NC, len(DEPTHS)), np.nan)
        src = {}
        for i, (app, cls, prop, side) in enumerate(Fa.cells):
            if app in ("prizepicks", "underdog") and cls == "main":
                for d in np.flatnonzero(S[i]):
                    src.setdefault((prop, side, d), {})[app] = ra[i, d, PI["dv"]]
        for i, (app, cls, prop, side) in enumerate(F.cells):
            if app in ("sleeper", "fliff", "betr") and cls == "main":
                for d in range(len(DEPTHS)):
                    v = src.get((prop, side, d))
                    if v and len(v) == 2:
                        D[i, d] = True; DR[i, d] = np.mean(list(v.values()))
        lists[rk]["DER"] = (D, DR)

    Fa_cells = list(Fa.cells)
    BL = {}                                          # value bands as slip pools: lowest surviving "value >= t" per cell
    nb = len(EDGES) + 1
    ix = np.array([fid[c] for c in Fa_cells])
    okc = np.array([eligible(Fa, None, i) for i in range(Fa.NC)])[:, None]
    for rk, T in bsel.items():
        C = band_cum(T); roi, _ = roi_of(C)
        m1 = bmask[(rk, "A")] & okc
        m2 = m1 & (np.nan_to_num(roi[:, :, PI["dev"]]) >= .05) & (np.nan_to_num(roi[:, :, PI["val"]]) >= .05) & (C[0][:, :, PI["dev"]] >= 100) & (C[0][:, :, PI["val"]] >= 50)
        for nm, m in (("BD1", m1), ("BD2", m2)):
            M = np.zeros((F.NC, nb), bool); R = np.full((F.NC, nb), np.nan); M[ix] = m; R[ix] = roi[:, :, PI["dv"]]
            BL[(nm, rk)] = (M, R)
    del Fs, Fa, sres, ares, bsel
    gc.collect()
    full = {}
    for rk in RANKERS:
        o, rank = F.rank(F.score[rk])
        full[rk] = dict(order=o, rank=rank)

    MEM = {k: members(F, full, lists, k) for k in ("T1", "T2", "T3", "B1", "B2", "B3", "w111", "w321", "w421", "DER")}
    for nm in ("BD1", "BD2"):
        inside = np.zeros(len(F.leg), bool); croi = np.full(len(F.leg), -9.0)
        for rk, base in (("pbase", "bval"), ("pwin", "value"), ("pmkt", "mval"), ("padj", "aval")):
            M, R = BL[(nm, rk)]
            o, _ = F.rank(F.score[base])
            b = np.searchsorted(EDGES, F.score[base][o], side="right")
            low = np.where(M.any(1), np.argmax(M, 1), 99)
            hit = b >= low[F.cell[o]]
            rows = o[hit]
            inside[rows] = True
            np.maximum.at(croi, rows, R[F.cell[rows], low[F.cell[rows]]])
        MEM[nm] = (inside, croi)
    day_str = F.days[F.day]
    h2 = day_str >= "2026-11-22"
    new = day_str >= "2026-07-01"
    TIERS = {"T1": (("T1", "B1"),), "T2": (("T2", "B2"),), "T3": (("T3", "B3"),), "DER": (("DER", None),), "BD1": (("BD1", None),), "BD2": (("BD2", None),),
             "w111": ((None, "w111"),), "w321": ((None, "w321"),), "w421": ((None, "w421"),)}
    pwv = F.score["value"]

    def tier_rows(tier, phase):
        """phase 'in' = selection data, 'out' = data the list has not seen."""
        a, b = TIERS[tier][0]
        rows = np.zeros(len(F.leg), bool); cv = np.full(len(F.leg), -9.0)
        for key, kind in ((a, "A"), (b, "B")):
            if key is None:
                continue
            inside, croi = MEM[key]
            if kind == "A":
                when = ~new if phase == "in" else new
            elif tier.startswith("w"):
                when = (day_str <= "2026-11-21") if phase == "in" else h2
            else:
                when = (new & ~h2) if phase == "in" else h2
            m = inside & when
            rows |= m; cv[m] = np.maximum(cv[m], croi[m])
        ids = np.flatnonzero(rows)
        return ids, cv[ids]

    def pool_of(tier, phase, valkind):
        ids, cv = tier_rows(tier, phase)
        if not len(ids):
            return {}
        if valkind == "f21":
            return pool_days(F, X, None, ids, pwv[ids])
        return pool_days(F, X, None, ids, cv)

    def run_tier(tier, phase, valkind, Ks, emit_full, emit=True):
        pool = pool_of(tier, phase, valkind)
        summary = []
        store = {}
        for app in APPS:
            for k in SIZES:
                structs = [s for s, kk in structures(app) if kk == k]
                if not structs:
                    continue
                for K in Ks:
                    sl = slips_for(pool, app, k, structs, games, K)
                    for s in structs:
                        if not sl[s]:
                            continue
                        rr = rows_for(F.days, sl[s], SLIP_PER, full=emit_full)
                        for per, r in (rr.items() if emit else []):
                            db.emit("slips_in" if phase == "in" else "slips_out", tier=tier, val=valkind, app=app, st=s, k=k, K=K, period=per, **r)
                        summary.append((app, s, k, K, rr))
                        if K == 999:
                            store[(app, s, k)] = sl[s]
        return summary, store

    elect = {}
    cand = {}
    for tier in ("T1", "T2", "T3", "DER", "w111", "w321", "w421", "BD1", "BD2"):
        for valkind in ("f21", "cell"):
            summ, _ = run_tier(tier, "in", valkind, [999], False, emit=False)
            for app, s, k, K, rr in summ:
                if K != 999 or tier.startswith("w"):
                    continue
                preferred = (s in ("power", "standard", "max", "perfect") and k in (2, 3)) or (s in ("flex", "dynamic") and k in (2, 3, 4))
                if app == "underdog" and s == "standard" and k > 2:
                    preferred = False
                if not preferred:
                    continue
                r = rr.get("dv") if (app in ("prizepicks", "underdog", "betr") and "dv" in rr) else rr.get("H1")
                if r is None or r["days"] < 20:
                    continue
                if "2526" in rr and rr["2526"]["roi"] <= 0:
                    continue
                if r["roi"] > 0:
                    key = (app, valkind, tier)
                    score = r["roi"] * math.sqrt(r["spd"] * r["days"])      # return x sqrt(number of slips)
                    cand.setdefault(app, []).append(dict(score=score, tier=tier, val=valkind, st=s, k=k, insample_roi=r["roi"], spd=r["spd"]))
                    if app not in elect or score > elect[app]["score"]:
                        elect[app] = dict(score=score, tier=tier, val=valkind, st=s, k=k, insample_roi=r["roi"], spd=r["spd"])
        log("phase 1 slips", tier)
    wide = {}
    for a, lst in cand.items():                       # widest honest set: the best candidate of each of up to three structures per app
        seen = []
        for v in sorted(lst, key=lambda v: -v["score"]):
            if (v["st"], v["k"]) not in [(x["st"], x["k"]) for x in seen]:
                seen.append(v)
            if len(seen) == 3:
                break
        wide[a] = seen
    db.prereg("ELECT", [dict(app=a, **v) for a, v in elect.items()])
    db.prereg("ELECT_WIDE", [dict(app=a, **v) for a, l in wide.items() for v in l])
    db.flush()

    log("PHASE 2: reading 2026-27 for the stored lists")
    rand = nulls(None, F, db)
    log("nulls done")
    keep_p = ["2425", "2526", "dev", "val", "dv", "2627", "26a", "26b", "H1", "H2"]
    mat_p = ["2425", "2526", "dev", "val", "2627", "26a", "26b"]
    cl = np.array([eligible(F, X, i) for i in range(F.NC)])
    n_tests = 0
    for rk in RANKERS:
        A = F.daily(full[rk]["order"], full[rk]["rank"])
        T = F.by_period(A)
        roi, hit = roi_of(T)
        vform = rk in ("value", "bval", "mval", "aval")
        dist = distinct(T)
        if vform:
            dist &= ~F.const_be[:, None]
        n_tests += int(dist.sum())
        tot = T[0][:, -1, PI["dv"]] + T[0][:, -1, PI["2627"]]
        has_surv = lists[rk]["T1"][0].any(1) | lists[rk]["B1"][0].any(1)
        keep = (tot >= 200) & ~(F.const_be & vform)
        if rk in ("bval", "mval", "aval"):
            keep &= has_surv
        cells = np.flatnonzero(keep)
        cd = np.array([(c, d) for c in cells for d in range(len(DEPTHS))]) if len(cells) else np.zeros((0, 2), int)
        cis = {p: F.ci(A, p, cd) for p in ("dv", "2627")}
        cipos = {int(c): n_ for n_, c in enumerate(cells)}
        for n_, c in enumerate(cells):
            sa = lists[rk]["T1"][0][c]; sb = lists[rk]["B1"][0][c]
            sel = sa if sa.any() else sb
            data = {}
            for p in mat_p:
                i = PI[p]
                if T[0][c, -1, i] > 0:
                    data[p] = [[int(T[0][c, d, i]), None if not T[0][c, d, i] else round(float(hit[c, d, i]), 3),
                                None if not T[0][c, d, i] else round(float(roi[c, d, i]), 3)] for d in range(len(DEPTHS))]
            ci = {p: [[round(float(x), 2) if x == x else None for x in cis[p][n_ * len(DEPTHS) + d]] for d in range(len(DEPTHS))] for p in cis}
            db.emit("matrix", cell=list(F.cells[c]), rk=rk, d=data, ci=ci, pre="A" if sa.any() else ("B" if sb.any() else ""),
                    top=DNAME[int(np.flatnonzero(sel).max())] if sel.any() else None)
        for key in ("T1", "T2", "T3", "B1", "B2", "B3", "w111", "w321", "w421", "DER"):
            M = lists[rk][key][0]
            test = "2627" if key in ("T1", "T2", "T3", "DER") else "H2"
            for app in APPS:
                sel = M & np.array([c[0] == app for c in F.cells])[:, None]
                tested = sel & (T[0][:, :, PI[test]] >= 10)
                v = roi[:, :, PI[test]][tested]
                if sel.any():
                    db.emit("listsum", list=key, app=app, rk=rk, n=int(sel.sum()), cells=int(sel.any(1).sum()), tested=len(v),
                            pos=float((v > 0).mean()) if len(v) else None, mean=float(v.mean()) if len(v) else None,
                            n26a=float((roi[:, :, PI["26a"]][tested] > .30).mean()) if len(v) else None,
                            n26b=float((roi[:, :, PI["26b"]][tested] > .45).mean()) if len(v) else None,
                            rand=float(rand[:, :, PI[test]][tested].mean()) if len(v) else None)
            if key not in ("T1", "B1", "DER"):
                continue
            for c, d in zip(*np.nonzero(M)):
                n_ = cipos.get(int(c))
                per = {p: [int(T[0][c, d, PI[p]]), float(roi[c, d, PI[p]]), float(hit[c, d, PI[p]])] for p in keep_p if T[0][c, d, PI[p]] > 0}
                db.emit("surv", list=key, app=F.cells[c][0], cls=F.cells[c][1], prop=F.cells[c][2], side=F.cells[c][3], rk=rk, depth=DNAME[d],
                        per=per if key in ("T1", "B1") else {p: per[p] for p in ("2627", "26a", "26b") if p in per},
                        rand={p: float(rand[c, d, PI[p]]) for p in ("dv", "2627", "H2")},
                        ci2627=None if n_ is None else list(cis["2627"][n_ * len(DEPTHS) + d]), elig=bool(cl[c]))
        db.flush()
        del A, T, roi, hit, cis
        log("matrix + survivors", rk)
    for key in ("T1", "T2", "T3", "B1", "B2", "B3", "w111", "w321", "w421", "DER", "BD1", "BD2"):
        inside = MEM[key][0]
        for app in APPS:
            for per in ("2627", "26a", "26b", "H2"):
                a, b = [(p[1], p[2]) for p in PERIODS if p[0] == per][0]
                if key.startswith(("B", "w")) and per != "H2":
                    continue
                m = inside & (day_str >= a) & (day_str <= b) & (X.app.values[F.leg] == app) & (F.n > 0)
                ids = np.flatnonzero(m)
                if not len(ids):
                    continue
                _, f = np.unique(F.leg[ids], return_index=True); ids = ids[f]
                S_ = np.bincount(F.day[ids], minlength=F.ND).astype(float); N_ = np.bincount(F.day[ids], weights=F.ret[ids], minlength=F.ND)
                pl = S_ > 0
                if pl.sum() < 3:
                    continue
                ix = np.random.default_rng(3).integers(0, pl.sum(), (NBOOT, pl.sum()))
                bs = N_[pl][ix].sum(1) / S_[pl][ix].sum(1)
                db.emit("union", list=key, app=app, period=per, legs=int(S_.sum()), per_day=float(S_.sum() / pl.sum()), hit=float(F.w[ids].mean()),
                        roi=float(N_.sum() / S_.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)))
    db.flush()
    log("unions written")

    btest = bands(F, None, db, None)
    for rk, T in btest.items():
        C = band_cum(T); roi, _ = roi_of(T); croi, _ = roi_of(C)
        ix = np.array([fid[c] for c in Fa_cells])
        M = np.zeros((F.NC, len(EDGES) + 1), bool); M[ix] = bmask[(rk, "A")]
        tot = C[0][:, 0, PI["dv"]] + C[0][:, 0, PI["2627"]]
        for c in np.flatnonzero(tot >= 100):
            rows = []
            for b in range(len(EDGES) + 1):
                if T[0][c, b].sum() == 0:
                    continue
                rows.append([b] + [v for p in ("dev", "val", "2627") for v in (int(T[0][c, b, PI[p]]), float(roi[c, b, PI[p]]))]
                            + [v for p in ("dev", "val", "2627") for v in (int(C[0][c, b, PI[p]]), float(croi[c, b, PI[p]]))] + [int(M[c, b])])
            if M[c].any() or F.cells[c][2] == "ALL":
                db.emit("bands", cell=list(F.cells[c]), rk=rk, rows=rows)
        lows = [(c, int(np.flatnonzero(M[c]).min())) for c in np.flatnonzero(M.any(1))]
        v = np.array([croi[c, b, PI["2627"]] for c, b in lows if C[0][c, b, PI["2627"]] >= 20])
        db.emit("band_summary", rk=rk, cells=len(lows), tested=len(v), pos=float((v > 0).mean()) if len(v) else None, mean=float(v.mean()) if len(v) else None)
    db.flush()
    log("bands written")

    stores = {}
    for tier in ("T1", "T2", "T3", "DER", "w111", "w321", "w421", "BD1", "BD2"):
        for valkind in ("f21", "cell"):
            summ, store = run_tier(tier, "out", valkind, KS, True)
            stores[(tier, valkind)] = store
        log("phase 2 slips", tier)
        db.flush()
    for tier in ("T1", "T2"):
        run_tier(tier, "in", "f21", [10, 999], True)
    ids, _ = tier_rows("T2", "out")
    n_day = pd.DataFrame({"app": X.app.values[F.leg[ids]], "day": F.day[ids], "leg": F.leg[ids]}).drop_duplicates().groupby(["app", "day"]).size()
    main_ok = np.flatnonzero(new & np.array([eligible(F, X, i) and F.cells[i][1] == "main" and F.cells[i][2] == "ALL" for i in range(F.NC)])[F.cell])
    for rep in range(3):
        rv = np.random.default_rng(50 + rep).random(len(main_ok))
        pool = pool_days(F, X, None, main_ok, rv)
        pool = {k: v[:int(n_day.get(k, 0))] for k, v in pool.items() if n_day.get(k, 0)}
        for app in APPS:
            for s, k in structures(app):
                for K in (10, 999):
                    sl = slips_for(pool, app, k, [s], games, K)[s]
                    if sl:
                        for per, r in rows_for(F.days, sl, SLIP_PER, full=False).items():
                            db.emit("slips_rnd", rep=rep, app=app, st=s, k=k, K=K, period=per, **r)
    log("random control done")

    port_expo = []
    eapps = sorted(elect, key=lambda a: -elect[a]["insample_roi"])
    INS = {}

    def app_slips(a, e):
        """one app structure: test-side slips, plus in-sample slips of 2024-26 (apps with history)."""
        out = dict(stores.get((e["tier"], e["val"]), {}).get((a, e["st"], e["k"]), {}))
        if a in ("prizepicks", "underdog", "betr"):
            key = (e["tier"], e["val"])
            if key not in INS:
                INS[key] = run_tier(e["tier"], "in", e["val"], [999], False, emit=False)[1]
            for j, l in INS[key].get((a, e["st"], e["k"]), {}).items():
                if F.days[j] < "2026-07-01":
                    out.setdefault(j, l)
        return out

    for name, chosen_of in (("elected", {a: [elect[a]] for a in eapps}), ("wide", {a: wide[a] for a in eapps})):
        chosen = {a: [app_slips(a, e) for e in chosen_of[a]] for a in eapps}
        for N in (10, 20, 30, 999):
            port = {}
            for j in range(F.ND):
                cand_ = [(rank, si, a, sl) for a in eapps for si, st in enumerate(chosen[a]) for rank, sl in enumerate(st.get(j, []))]
                cand_.sort(key=lambda t: (t[0], t[1], -elect[t[2]]["insample_roi"]))      # round robin: best slip of each app first
                pc, gcnt, out = {}, {}, []
                for _, _, a, sl in cand_:
                    if len(out) >= N:
                        break
                    if any(pc.get(l.nk, 0) >= 2 for l in sl[1]):
                        continue
                    for l in sl[1]:
                        pc[l.nk] = pc.get(l.nk, 0) + 1
                    for g in {l.game for l in sl[1]}:
                        gcnt[g] = gcnt.get(g, 0) + 1
                    out.append(sl)
                if out:
                    port[j] = out
                    mx = max(gcnt.values()) / len(out)
                    port_expo.append((name, N, F.days[j], mx, max(gcnt.values())))
            for per, r in rows_for(F.days, port, SLIP_PER).items():
                db.emit("port", name=name, N=N, period=per, apps=eapps, **r)
            e = [x for x in port_expo if x[0] == name and x[1] == N and x[2] >= "2026-07-01"]
            if e:
                db.emit("expo", name=name, N=N, game_share=float(np.mean([x[3] for x in e])), game_slips_max=int(max(x[4] for x in e)))
    done = 0
    for key, sl in stores.get(("T2", "f21"), {}).items():
        if done >= 3:
            break
        j = sorted(sl)[len(sl) // 2]
        a, legs, v, _ = sl[j][0]
        db.emit("spot", app=a, structure=key[1], k=key[2], date=str(F.days[j]), returned=v,
                legs=[dict(player=l.nk, prop=l.prop, line=l.line, side=l.side, mult=l.m, status=l.st, p_win=l.p, be=l.be) for l in legs])
        done += 1
    db.emit("meta", end=END, legs=len(X), cells=F.NC, rankers=len(RANKERS), depths=len(DEPTHS), periods=[p[0] for p in PERIODS], nnull=NNULL,
            cells_x_rankers_x_depths=n_tests,
            seconds=time.time() - T0, settle_errors=ERRS)
    db.flush()
    log("done, rows", db.n)

if __name__ == "__main__":
    main()
