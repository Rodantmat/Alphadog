#!/usr/bin/env python3
"""X2 MULT7: non-standard legs (PrizePicks goblin / demon / adjusted_odds, Underdog modifier and prediction legs,
Sleeper and Fliff multipliers, Betr tiers) as VALUE legs: fair probability minus the break-even of the leg's own price.
Research only. Reads x2_legs, x2_settle_legs, x2_final2_*, x2_strict_price, x2_baseline_v2_rows, x2_port2_legs and the
board files in git history. Writes ONLY nba_research.x2_mult7_out (aggregates).
Run: nba-research-run.yml script=research_x2_mult7.py   env: BOOT=2000
"""
import io, json, os, subprocess, sys, time, contextlib
from collections import defaultdict
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import psycopg

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_x2_settle as ST      # noqa: E402  settle_slip
import research_x2_pricing as PR     # noqa: E402  break-evens

T0 = time.time()
BOOT = int(os.environ.get("BOOT", "2000"))
OUT = "nba_research.x2_mult7_out"
END = "2026-12-23"                   # last settled date
STAKE = {"prizepicks": 5, "underdog": 2, "sleeper": 5, "fliff": 10, "betr": 2}
MODELS = ["base", "f21", "f21L", "mkt", "mktL"]
CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
CONN.execute("SET statement_timeout='1500s'")
EMITTED = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def q(sql, name=""):
    b = io.BytesIO()
    with CONN.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            b.write(bytes(c))
    b.seek(0)
    df = pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=["", "NaN"])
    if name:
        log("loaded", name, len(df))
    return df


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def emit(section, **r):
    EMITTED.append((section, json.dumps(clean(r))))


def save():
    CONN.execute(f"CREATE TABLE IF NOT EXISTS {OUT} (id serial, section text, data jsonb, at timestamptz default now())")
    CONN.execute(f"DELETE FROM {OUT} WHERE section = ANY(%s)", (list({s for s, _ in EMITTED}),))
    with CONN.cursor() as cur, cur.copy(f"COPY {OUT} (section, data) FROM STDIN") as cp:
        for r in EMITTED:
            cp.write_row(r)
    log("saved", len(EMITTED), CONN.execute(f"SELECT pg_total_relation_size('{OUT}')").fetchone()[0])


# ------------------------------------------------------------------ git board history (code of research_x2_play.py)
def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, check=True, cwd=os.path.dirname(HERE)).stdout


def fetch_blobs(oids):
    if oids:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags", "--no-write-fetch-head",
            "--recurse-submodules=no", "--filter=blob:none", "--stdin", inp=("\n".join(oids) + "\n").encode())


def blob(oid):
    return git("cat-file", "blob", oid)


def parse_ts(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def index_captures(app):
    m, b = f"boards/{app}_nba_current_meta.json", f"boards/{app}_nba_current.json"
    out = git("log", "--raw", "--no-abbrev", "--no-renames", "--format=C %H", "HEAD", "--", m, b).decode()
    cs, cur, row = [], None, {}
    for ln in out.splitlines() + ["C end"]:
        if ln.startswith("C "):
            if cur and (m in row):
                cs.append((cur, row[m], row.get(b)))
            cur, row = ln[2:], {}
        elif ln.startswith(":"):
            p = ln.split("\t")
            row[p[-1]] = p[0].split()[3]
    fetch_blobs(list({x[1] for x in cs if x[1] and set(x[1]) != {"0"}}))
    res = []
    for c, mo, bo in cs:
        try:
            meta = json.loads(blob(mo))
        except Exception:
            continue
        t = parse_ts(meta.get("fetched_at"))
        if t is None:
            continue
        if not bo:
            try:
                bo = git("rev-parse", f"{c}:{b}").decode().strip()
            except Exception:
                continue
        res.append((t.timestamp(), bo))
    res.sort()
    log(app, "board commits", len(res))
    return res


def board_side_facts(betr_keys):
    """(a) PrizePicks: odds_type x allowed_wager_types on the last capture of each date. (b) Betr tier of each stored alt leg."""
    git("fetch", "--filter=blob:none", "--shallow-since=2026-09-29", "origin", "main")
    # PrizePicks
    caps = index_captures("prizepicks")
    last = {}
    for t, bo in caps:
        d = datetime.fromtimestamp(t - 8 * 3600, tz=timezone.utc).date().isoformat()
        if "2026-10-20" <= d <= "2026-12-25":
            last[d] = bo
    fetch_blobs(sorted(set(last.values())))
    agg = defaultdict(int)
    for d, bo in sorted(last.items()):
        try:
            doc = json.loads(blob(bo))
        except Exception as e:
            log("pp blob", d, e)
            continue
        for p in doc.get("data") or []:
            a = p.get("attributes") or {}
            agg[(d[:7], str(a.get("odds_type")), str(a.get("allowed_wager_types")), bool(a.get("adjusted_odds")))] += 1
    for k, n in sorted(agg.items()):
        emit("pp_allowed", month=k[0], odds_type=k[1], allowed=k[2], adjusted=k[3], n=n)
    # Betr
    import archive_live_boards as AB
    import research_x2_legs_build as B
    import nba_names as NN
    caps = index_captures("betr")
    ts = np.array([c[0] for c in caps])
    want = {}
    for d, snap in betr_keys[["d", "snap"]].drop_duplicates().itertuples(index=False):
        i = np.searchsorted(ts, snap + 1, side="right") - 1
        if i >= 0 and snap - ts[i] <= 6 * 3600:
            want[(d, snap)] = caps[i][1]
    fetch_blobs(sorted(set(want.values())))
    cache, rows = {}, []
    for (d, snap), bo in sorted(want.items()):
        if bo not in cache:
            cache[bo] = json.loads(blob(bo))
        doc = cache[bo]
        for l in doc.get("legs") or []:
            if l.get("line") is None or not l.get("player"):
                continue
            tier = str(l.get("tier") or "REGULAR").upper()
            with contextlib.redirect_stdout(io.StringIO()):
                rr = AB.rows_betr({"legs": [dict(l, status="OPENED", over=True, under=True)], "meta": doc.get("meta") or {}}, d, "window")
            for r in rr:
                prop = B.prop_of(B.base_market(r[5]))
                rows.append((d, NN.norm_name(r[6]), prop, int(round(float(r[8]) * 100)), "O" if r[7] == "Over" else "U",
                             tier, snap))
        cache = {bo: cache[bo]}
    T = pd.DataFrame(rows, columns=["d", "nk", "prop", "lk", "side", "tier", "snap"]).drop_duplicates(["d", "nk", "prop", "lk", "side", "snap"])
    log("betr tier rows", len(T), T.tier.value_counts().to_dict())
    return T


# ------------------------------------------------------------------ load
def month_range(a, b):
    return [(str(p.start_time.date()), str(p.end_time.date())) for p in pd.period_range(a, b, freq="M")]


APPNO = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}


def load():
    out = []
    NAMES = q("SELECT nk_id, name_key nk FROM nba_research.x2_final2_names")
    PROPS = q("SELECT prop_id, prop FROM nba_research.x2_final2_props")
    apps = {"prizepicks": "2024-10", "underdog": "2024-10", "sleeper": "2026-10", "fliff": "2026-10", "betr": "2026-10"}
    for app, start in apps.items():
        for a, b in month_range(start, "2026-12"):
            b = min(b, END)
            if b < a:
                continue
            hist = a < "2026-07-01"
            if hist:
                flt = ("l.line_type IN ('goblin','demon')" if app == "prizepicks" else "l.line_type IN ('higher_payout','lower_payout')")
            else:
                flt = "l.side_status=1 AND COALESCE(l.special,0)<>4"
                if app == "prizepicks":
                    flt += " AND (COALESCE(l.special,0) IN (1,2) OR l.special=3)"
                if app == "betr":
                    flt += " AND l.special=5"
            d = q(f"""SELECT l.game_date::text d, l.app, l.season, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt,
                COALESCE(l.special,0) sp, l.prediction_market pm, l.mult, l.mult_model, l.mult_src, l.p_mkt, l.n_books, l.team, l.game_id game,
                extract(epoch FROM l.snapshot_ts) snap
              FROM nba_research.x2_legs l WHERE l.app='{app}' AND l.game_date BETWEEN '{a}' AND '{b}' AND l.playable
                    AND l.line_type<>'promo' AND l.player_id IS NOT NULL AND {flt}""")
            if len(d):
                w = f"game_date BETWEEN '{a}' AND '{b}'"
                S = q(f"SELECT game_date::text d, name_key nk, prop, line, side, status::text status FROM nba_research.x2_settle_legs WHERE app='{app}' AND {w}")
                F = q(f"SELECT game_date::text d, nk_id, prop_id, line, side::text side, p_base, p_win, p_win_latest FROM nba_research.x2_final2_scores WHERE app={APPNO[app]} AND {w}")
                X = q(f"SELECT game_date::text d, name_key nk, prop, line, side, p_strict, 1 late FROM nba_research.x2_strict_price WHERE app='{app}' AND {w}")
                F = F.merge(NAMES, on="nk_id").merge(PROPS, on="prop_id")
                for t in (d, S, F, X):
                    t["lk"] = np.round(t.line.astype(float) * 100).astype(np.int64)
                    for c in ("d", "nk", "prop", "side"):
                        t[c] = t[c].astype(str).astype(object)
                K = ["d", "nk", "prop", "lk", "side"]
                d = d.merge(S.drop(columns="line").drop_duplicates(K), on=K, how="inner")
                d = d.merge(F.drop(columns=["line", "nk_id", "prop_id"]).drop_duplicates(K), on=K, how="left")
                d = d.merge(X.drop(columns="line").drop_duplicates(K), on=K, how="left").drop(columns="lk")
                d["late"] = d.late.notna()
            if len(d):
                out.append(d)
            log(app, a, len(d))
    L = pd.concat(out, ignore_index=True)
    L = L[L.status.isin(["W", "L", "V", "T"])].reset_index(drop=True)
    L["late"] = L.late.astype(bool)
    # empty joined frames give object-dtype columns after concat: force numeric
    for c in ("p_base", "p_win", "p_win_latest", "p_strict", "p_mkt", "mult", "mult_model", "line", "n_books", "snap"):
        if c in L.columns:
            L[c] = pd.to_numeric(L[c], errors="coerce").astype(float)
        else:
            L[c] = np.nan
    L["pm"] = L["pm"].astype(str).str.lower().isin(["t", "true"])
    # probabilities
    L["base"] = L.p_base
    L["f21"] = L.p_win
    L["f21L"] = L.p_win_latest
    L["mktL"] = L.p_mkt
    L["mkt"] = np.where(L.late, L.p_strict, L.p_mkt)
    # season / period
    L["per"] = np.where(L.d < "2025-07-01", "2425", np.where(L.d < "2026-02-01", "2526dev", np.where(L.d < "2026-07-01", "2526val", "2627")))
    return L.drop(columns=["p_base", "p_win", "p_win_latest", "p_strict"])


# ------------------------------------------------------------------ categories, prices, break-even
def pp_be(f, n, mode):
    """break-even of one goblin/demon leg of factor f inside an n-pick Power whose other legs are standard at break-even."""
    legs = [{"line_type": "goblin", "mult": float(f), "game_id": "a", "player": "a"}] + \
           [{"line_type": "standard", "mult": 1.0, "game_id": "g%d" % i, "player": "p%d" % i} for i in range(n - 1)]
    p0 = PR.PP_POWER[n] ** (-1 / n)
    pay = PR.pp_all_hit_power(legs, mode)
    return 1.0 / (pay * p0 ** (n - 1))


def categorise(L, tiers):
    cat = np.array([""] * len(L), dtype=object)
    f = np.full(len(L), np.nan)      # price used (PP factor, UD modifier, decimal odds, Betr tier factor)
    meas = np.ones(len(L), bool)     # price captured (not modelled)
    app, sp, lt, side = L.app.to_numpy(object), L.sp.values, L["lt"].to_numpy(object), L.side.to_numpy(object)
    mult = L.mult.values.astype(float)
    mm = L.mult_model.values.astype(float)
    pp = app == "prizepicks"
    dem_lab = lt == "demon"
    gob_lab = lt == "goblin"
    alt_lab = lt == "alternate"
    for lab, mask in (("goblin", gob_lab), ("demon", dem_lab), ("altU", alt_lab)):
        for s, sn in (("O", "more"), ("U", "less")):
            ix = pp & mask & (side == s)
            cat[ix] = f"{lab}_{sn}"
    ix = pp & (sp == 3) & (lt == "regular")
    cat[ix] = np.where(side[ix] == "U", "adj_less", "adj_more")
    ix = pp & (cat != "") & ~pd.Series(cat).astype(str).str.startswith("adj").to_numpy()
    cap = np.isfinite(mult) & (mult > 0)
    f[ix] = np.where(cap[ix], mult[ix], mm[ix])
    meas[ix] = cap[ix]
    f[pp & (sp == 3) & (lt == "regular")] = 1.0
    ud = app == "underdog"
    for t, tn in (("higher_payout", "higher"), ("lower_payout", "lower"), ("regular", "main")):
        for s, sn in (("O", "more"), ("U", "less")):
            ix = ud & (lt == t) & (side == s)
            cat[ix] = np.where(L["pm"].to_numpy(bool)[ix], f"pm_{tn}_{sn}", f"{tn}_{sn}")
    f[ud] = mult[ud]
    meas[ud] = (L.mult_src.values[ud] == "captured")
    cat[ud & np.isin(cat, ["main_more", "main_less"])] = ""   # regular UD main lines are not "special" (pm main lines stay)
    for a in ("sleeper", "fliff"):
        ix = app == a
        f[ix] = mult[ix]
        b = pd.cut(mult[ix], [0, 1.5, 1.7, 2.0, 2.5, 4, 1e9], labels=["x<1.5", "x1.5-1.7", "x1.7-2.0", "x2.0-2.5", "x2.5-4", "x4+"], right=False).astype(str)
        cat[ix] = [u + "_" + ("less" if v == "U" else "more") for u, v in zip(b, side[ix])]
    # Betr tiers
    bt = app == "betr"
    if bt.any() and tiers is not None and len(tiers):
        B = L.loc[bt, ["d", "nk", "prop", "line", "side", "snap"]].copy()
        B["lk"] = np.round(B.line * 100).astype(np.int64)
        B["_i"] = B.index
        M = B.merge(tiers, on=["d", "nk", "prop", "lk", "side", "snap"], how="left")
        tier = M.set_index("_i").tier.fillna("UNKNOWN")
        cat[tier.index.to_numpy()] = [t + ("_less" if v == "U" else "_more") for t, v in zip(tier, side[tier.index.to_numpy()])]
        fac = {k: v[0] for k, v in PR.BT_EDGE.items()}
        fac["REGULAR"] = 1.0
        f[tier.index.to_numpy()] = tier.map(fac).to_numpy(float)
    L["cat"] = cat
    L["f"] = f
    L["meas"] = meas
    L = L[L.cat != ""].reset_index(drop=True)
    # two-pick-equivalent break-even per leg
    be = np.full(len(L), np.nan)
    be3 = np.full(len(L), np.nan)
    app, cat, f = L.app.to_numpy(object), L["cat"].to_numpy(object), L["f"].to_numpy(float)
    pp = app == "prizepicks"
    adj = pp & pd.Series(cat).astype(str).str.startswith("adj").to_numpy()
    be[adj] = 3 ** -0.5
    be3[adj] = 6 ** (-1 / 3)
    ix = pp & ~adj & np.isfinite(f) & (f > 0)
    uf = {v: (pp_be(v, 2, "central"), pp_be(v, 3, "conservative")) for v in np.unique(np.round(f[ix], 4))}
    be[ix] = [uf[v][0] for v in np.round(f[ix], 4)]
    be3[ix] = [uf[v][1] for v in np.round(f[ix], 4)]
    ix = (app == "underdog") & np.isfinite(f) & (f > 0)
    be[ix] = 3.5 ** -0.5 / f[ix]
    be3[ix] = 6.5 ** (-1 / 3) / f[ix]
    for a in ("sleeper", "fliff"):
        ix = (app == a) & np.isfinite(f) & (f > 0)
        be[ix] = 1 / f[ix]
        be3[ix] = 1 / f[ix]
    ix = (app == "betr") & np.isfinite(f)
    be[ix] = 3 ** -0.5 / f[ix]
    be3[ix] = 6 ** (-1 / 3) / f[ix]
    L["be"] = be
    L["be3"] = be3
    L["half"] = np.abs((L.line % 1) - 0.5) < 1e-6
    L["y"] = np.where(L.status == "W", 1.0, np.where(L.status == "L", 0.0, np.nan))
    return L


# ------------------------------------------------------------------ calibration
def calibration(L):
    G = L[np.isfinite(L.y)]
    G = G.assign(seas=np.where(G.per.str.startswith("2526"), "2526", G.per))
    for keys, lab in ((["app", "cat", "seas"], "cal_cat"), (["app", "cat", "seas", "prop"], "cal_prop")):
        for k, g in G.groupby(keys, sort=False):
            if len(g) < (40 if lab == "cal_prop" else 20):
                continue
            r = dict(zip(keys, k), n=len(g), days=g.d.nunique(), hit=g.y.mean(), be=np.nanmean(g.be), meas=g.meas.mean())
            for m in MODELS:
                v = g[m].notna()
                if v.sum() >= 20:
                    p = g.loc[v, m].clip(1e-4, 1 - 1e-4).values
                    y = g.loc[v, "y"].values
                    r[m] = [int(v.sum()), p.mean(), y.mean(), float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())]
            w = g.be.notna()
            if w.any():
                r["flat_roi"] = float((g.y[w] / g.be[w]).mean() - 1)
            emit(lab, **r)
    bins = [0, .05, .1, .2, .3, .4, .5, .55, .6, .65, .7, .8, .9, 1.01]
    for m in MODELS:
        g = G[G[m].notna() & (G.seas == "2627")]
        b = pd.cut(g[m], bins, right=False).astype(str)
        for k, v in g.groupby([g.app, g.cat, b], sort=False):
            if len(v) >= 30:
                emit("reliab", app=k[0], cat=k[1], seas="2627", model=m, bin=k[2], n=len(v), pred=v[m].mean(), hit=v.y.mean())
    # reliability pooled per app and season
    for m in MODELS:
        g = G[G[m].notna()]
        b = pd.cut(g[m], bins, right=False).astype(str)
        for k, v in g.groupby([g.app, g.seas, b], sort=False):
            if len(v) >= 30:
                emit("reliab_app", app=k[0], seas=k[1], model=m, bin=k[2], n=len(v), pred=v[m].mean(), hit=v.y.mean(), be=np.nanmean(v.be))


# ------------------------------------------------------------------ rules
def boot(dsum, dn, seed=7):
    if dn.sum() == 0:
        return [np.nan, np.nan]
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(dn), (BOOT, len(dn)))
    with np.errstate(invalid="ignore", divide="ignore"):
        r = dsum[ix].sum(1) / dn[ix].sum(1) - 1
    return [float(np.nanquantile(r, .025)), float(np.nanquantile(r, .975))]


def flat_stats(sel, pool_exp, ci=False):
    """sel: graded selected legs (y, be, d). pool_exp: {d: mean return multiple of a random pool leg}."""
    ret = (sel.y / sel.be).values
    g = pd.DataFrame({"d": sel.d.values, "r": ret}).groupby("d").r.agg(["sum", "size"])
    ctl = float(np.dot(g["size"].values, [pool_exp.get(d, np.nan) for d in g.index]) / g["size"].sum() - 1)
    r = dict(n=int(g["size"].sum()), days=len(g), hit=float(sel.y.mean()), be=float(sel.be.mean()), roi=float(ret.mean() - 1), ctl=ctl,
             f=float(np.nanmean(sel.f)))
    if ci:
        r["ci"] = boot(g["sum"].values, g["size"].values.astype(float))
    return r


def select(P, model, rank, N, thr, cache=None):
    """one leg per player a day, top N by value. rank diff = p - be ; ratio = p/be - 1 ; prob = p."""
    if cache is not None:
        if (model, rank) not in cache:
            cache[(model, rank)] = select(P, model, rank, 30, None)
        T = cache[(model, rank)]
        if thr is not None:
            T = T[(T[model] - T.be) > thr]
        T = T[T.rk < N]
        return T
    p = P[model].values
    be = P.be.values
    v = p - be
    key = {"diff": v, "ratio": p / be - 1, "prob": p}[rank]
    ok = np.isfinite(key) & (np.ones(len(P), bool) if thr is None else v > thr)
    S = P.loc[ok, ["d", "nk"]].assign(k=key[ok], i=P.index[ok])
    S = S.sort_values(["d", "k", "nk"], ascending=[True, False, True], kind="stable").drop_duplicates(["d", "nk"])
    S["rk"] = S.groupby("d").cumcount()
    S = S[S.rk < N]
    T = P.loc[S.i.values]
    return T.assign(rk=S.rk.values)


def rules(L, main_only=False):
    res = []
    SPEC = [("diff", 1, None), ("diff", 3, None), ("diff", 5, None), ("diff", 10, None), ("ratio", 1, None), ("ratio", 3, None),
            ("ratio", 5, None), ("ratio", 10, None), ("diff", 10, 0.0), ("diff", 10, .03), ("diff", 10, .06), ("diff", 30, 0.0),
            ("prob", 1, None), ("prob", 3, None), ("prob", 5, None), ("prob", 10, None)]
    # groups: each app x category, plus pooled families
    fam = {"prizepicks": ["ALL_special", "ALL_more", "ALL_less_special"], "underdog": ["ALL_alt", "ALL_alt_less", "ALL_pm"],
           "sleeper": ["ALL", "ALL_2x_less", "ALL_2x_more"], "fliff": ["ALL", "ALL_2x_less", "ALL_2x_more"], "betr": ["ALL_edge"]}
    for app, A in L.groupby("app"):
        for cat in sorted(A["cat"].unique()) + fam[app]:
            G = A[FAM(A, app, cat) & A.be.notna()]
            if app == "prizepicks":
                variants = [("half", G[G.half & G.meas]), ("whole", G[~G.half & G.meas]), ("half_modelled", G[G.half])]
            else:
                variants = [("", G)]
            for var, P in variants:
                if main_only and var in ("whole", "half_modelled"):
                    continue
                P = P.reset_index(drop=True)
                if len(P) < 100:
                    continue
                g = P[np.isfinite(P.y)]
                pool = (g.y / g.be).groupby(g.d).mean().to_dict()
                cache = {}
                for model in MODELS:
                    for rank, N, thr in SPEC:
                        S = select(P, model, rank, N, thr, cache)
                        S = S[np.isfinite(S.y)]
                        if len(S) < 20:
                            continue
                        row = dict(app=app, cat=cat, var=var, model=model, rank=rank, N=N, thr=thr)
                        for per, grp in (("2425", S.per == "2425"), ("2526dev", S.per == "2526dev"), ("2526val", S.per == "2526val"),
                                         ("2526", S.per.str.startswith("2526")), ("2627", S.per == "2627"),
                                         ("27a", (S.per == "2627") & (S.d < "2026-11-20")), ("27b", (S.per == "2627") & (S.d >= "2026-11-20"))):
                            s = S[grp]
                            if len(s) >= 10:
                                row[per] = flat_stats(s, pool, ci=per in ("2627", "2526"))
                        for mo, s in S[S.per == "2627"].groupby(S.d.str[:7]):
                            if len(s) >= 5:
                                row["m" + mo[5:]] = [len(s), float((s.y / s.be).mean() - 1), float(s.y.mean())]
                        res.append(row)
        log("rules", app, len(res))
    return res


# ------------------------------------------------------------------ chance level: same search on shuffled outcomes
def survivors(res):
    out = []
    for r in res:
        a, b = r.get("27a"), r.get("27b")
        t = r.get("2627")
        if not (a and b and t) or t["n"] < 50 or r["var"] in ("half_modelled", "whole"):
            continue
        ok = t["roi"] > 0 and a["roi"] > 0 and b["roi"] > 0 and t["roi"] > t["ctl"]
        if r["app"] == "underdog":
            h = r.get("2526")
            ok = ok and bool(h) and h["roi"] > 0 and h["roi"] > h["ctl"]
        if ok:
            out.append(r)
    return out


# ------------------------------------------------------------------ slips
STRUCTS = [(k, n) for n in (2, 3, 4, 5, 6) for k in ("power", "flex")]


def leg_dict(app, x):
    d = {"status": x.status, "team": x.team, "game_id": str(x.game), "side": "less" if x.side == "U" else "more", "player": x.nk,
         "mult": 1.0, "line_type": "standard"}
    cat = x.cat
    if app == "prizepicks" and not cat.startswith("adj") and cat != "regular":
        d["line_type"] = "demon" if x.f > 1 else "goblin"
        d["mult"] = float(x.f)
    elif app in ("underdog", "sleeper", "fliff"):
        d["mult"] = float(x.f) if np.isfinite(x.f) else 1.0
    if app == "underdog":
        d["kind"] = "prediction" if cat.startswith("pm_") else "fantasy"
    if app == "betr" and cat.startswith("EDGE"):
        d["tier"] = cat.rsplit("_", 1)[0]
    return d


def make_groups(day, k, app):
    """greedy consecutive grouping of the day's ranked legs: 2+ teams (Fliff: distinct games), each leg once."""
    free = list(day)
    out = []
    while len(free) >= k:
        g = [free[0]]
        for x in free[1:]:
            if len(g) == k:
                break
            if app == "fliff" and any(x.game == z.game for z in g):
                continue
            if len(g) == k - 1 and len({z.team for z in g} | {x.team}) < 2:
                continue
            g.append(x)
        if len(g) == k:
            out.append(g)
            ids = {id(z) for z in g}
            free = [z for z in free if id(z) not in ids]
        else:
            free = free[1:]
    return out


def slip_rows(app, S, k, kind):
    """S: ranked legs with columns d, rk. returns [(d, return multiple)] and one winning slip for spot checks."""
    name = kind
    if app == "underdog":
        name = "standard" if kind == "power" else "flex"
    if app == "sleeper":
        name = "max" if kind == "power" else "flex"
    if app == "betr":
        name = "perfect" if kind == "power" else "dynamic"
    if app == "fliff":
        if kind == "flex":
            return [], None
        name = "max"
    if kind == "flex" and app != "prizepicks" and app != "betr" and k < 3:
        return [], None
    rows, sample = [], None
    for d, g in S.sort_values(["d", "rk"], kind="stable").groupby("d", sort=True):
        for grp in make_groups(list(g.itertuples(index=False)), k, app):
            try:
                v = ST.settle_slip(app, name, [leg_dict(app, x) for x in grp], opts={"fliff_same_game": True})
            except ValueError:
                continue
            rows.append((d, v))
            if sample is None and v > 1:
                sample = dict(app=app, structure=name, d=d, ret=v, legs=[dict(nk=x.nk, prop=x.prop, line=x.line, side=x.side, cat=x.cat, f=x.f, status=x.status) for x in grp])
    return rows, sample


def slip_stats(rows, stake, slate):
    """slate: sorted dates the app had a board of this kind (for drought)."""
    if not rows:
        return None
    R = pd.DataFrame(rows, columns=["d", "v"])
    g = R.groupby("d").v.agg(["sum", "size", "max"])
    ret = R.v.values
    profit = (g["sum"] - g["size"]) * stake
    eq = profit.cumsum().values
    peak = np.maximum.accumulate(np.concatenate([[0], eq]))[1:]
    dd = float(np.max(peak - eq)) if len(eq) else 0.0
    streak = mx = 0
    for v in profit.values:
        streak = streak + 1 if v < 0 else 0
        mx = max(mx, streak)
    dr = mdr = 0
    wins = set(g.index[g["max"] > 1])
    for d in [d for d in slate if g.index[0] <= d <= g.index[-1]]:
        dr = 0 if d in wins else dr + 1
        mdr = max(mdr, dr)
    return dict(slips=len(R), days=len(g), spd=len(R) / len(g), roi=float(ret.mean() - 1), ci=boot(g["sum"].values, g["size"].values.astype(float)),
                profit=float(profit.sum()), maxdd=dd, losing_streak=mx, drought=mdr, losing_share=float((profit < 0).mean()),
                win_share=float((ret > 1).mean()))


def slips_for(L, app, cat, var, model, rank, N, thr, tag, rng, controls=True):
    A = L[L.app == app]
    P = A[FAM(A, app, cat) & A.be.notna()]
    if app == "prizepicks":
        P = P[P.half & P.meas] if var == "half" else (P[P.half] if var == "half_modelled" else P[~P.half & P.meas])
    P = P.reset_index(drop=True)
    S = select(P, model, rank, N, thr)
    if not len(S):
        return
    pers = [("2627", S.per == "2627"), ("2526", S.per.str.startswith("2526")), ("2425", S.per == "2425")]
    for per, m in pers:
        s = S[m]
        if not len(s):
            continue
        slate = sorted(P[(P.per == "2627") if per == "2627" else (P.per.str.startswith("2526") if per == "2526" else P.per == "2425")].d.unique())
        for kind, k in STRUCTS:
            rows, sample = slip_rows(app, s, k, kind)
            st = slip_stats(rows, STAKE[app], slate)
            if st is None:
                continue
            if controls and per == "2627":
                pool = P[P.per == "2627"]
                cnt = s.groupby("d").size()
                vals = []
                groups = {d: g for d, g in pool.groupby("d")}
                for _ in range(5):
                    parts = []
                    for d, c in cnt.items():
                        g = groups[d]
                        g = g.iloc[rng.choice(len(g), min(len(g), 6 * c), replace=False)].drop_duplicates("nk").head(c)
                        parts.append(g.assign(rk=np.arange(len(g))))
                    rr, _s = slip_rows(app, pd.concat(parts), k, kind)
                    if rr:
                        vals.append(np.mean([v for _, v in rr]) - 1)
                st["ctl"] = float(np.mean(vals)) if vals else None
            emit("slips", tag=tag, app=app, cat=cat, var=var, model=model, rank=rank, N=N, thr=thr, per=per, structure=kind, k=k, **st)
            if sample and per == "2627" and k in (2, 3):
                emit("sample_slip", tag=tag, **sample)


def FAM(A, app, cat):
    c = A["cat"]
    pat = {"ALL_special": lambda: ~c.str.startswith("adj") & (c != "regular"), "ALL_more": lambda: c.isin(["goblin_more", "demon_more"]),
           "ALL_less_special": lambda: c.isin(["goblin_less", "demon_less", "altU_less"]), "ALL_alt": lambda: c.str.match(r"^(higher|lower)_"),
           "ALL_alt_less": lambda: c.isin(["higher_less", "lower_less"]), "ALL_pm": lambda: c.str.startswith("pm_"),
           "ALL": lambda: c.notna(), "ALL_2x_less": lambda: c.str.match(r"^x(2\.0|2\.5|4).*_less$"),
           "ALL_2x_more": lambda: c.str.match(r"^x(2\.0|2\.5|4).*_more$"), "ALL_edge": lambda: c.str.startswith("EDGE")}
    return pat[cat]() if cat in pat else (c == cat)


# ------------------------------------------------------------------ public claims
def claims(L):
    # demons on low-minute-variance stars
    B = q("""SELECT game_date::text d, player_id pid, max(exp_min) exp_min, max(min_sd) min_sd FROM nba_research.x2_baseline_v2_rows
             WHERE layer='D' AND game_date>='2024-10-01' GROUP BY 1,2""", "minutes")
    M = L[(L.app == "prizepicks") & L["cat"].isin(["demon_more", "goblin_more"]) & L.be.notna() & np.isfinite(L.y)].merge(B, on=["d", "pid"], how="left")
    cut = B[B.exp_min >= 28].min_sd.quantile(.33)
    for k, g in M.groupby(["cat", "per", "meas"]):
        for name, m in (("star_lowvar", (g.exp_min >= 30) & (g.min_sd <= cut)), ("star_othervar", (g.exp_min >= 30) & (g.min_sd > cut)),
                        ("non_star", g.exp_min < 30), ("all", g["cat"].notna())):
            s = g[m]
            if len(s) >= 50:
                pool = (g.y / g.be).groupby(g.d).mean().to_dict()
                emit("claim_stars", cat=k[0], per=k[1], meas=bool(k[2]), group=name, sd_cut=cut, **flat_stats(s, pool, ci=True))
    # mismatch buckets of the app price against each probability (multiplier above 2x is in the rule families)
    G = L[L.be.notna() & np.isfinite(L.y)]
    for model in ("mkt", "mktL", "base", "f21"):
        g = G[G[model].notna()]
        v = g[model] - g.be
        b = pd.cut(v, [-9, -.15, -.1, -.06, -.03, 0, .03, .06, .1, 9]).astype(str)
        for k, s in g.groupby([g.app, g.per, g.meas, b], sort=False):
            if len(s) >= 40:
                d = (s.y / s.be).groupby(s.d).agg(["sum", "size"])
                emit("mismatch", model=model, app=k[0], per=k[1], meas=bool(k[2]), bucket=k[3], n=len(s), hit=s.y.mean(), p=s[model].mean(),
                     be=s.be.mean(), roi=(s.y / s.be).mean() - 1, ci=boot(d["sum"].values, d["size"].values.astype(float)))
    # Betr tiers: hit rate and the factor each tier must pay
    A = L[(L.app == "betr") & np.isfinite(L.y)]
    for k, s in A.groupby("cat"):
        emit("betr_tier", cat=k, n=len(s), days=s.d.nunique(), hit=s.y.mean(), base=s.base.mean(), f21=s.f21.mean(), mkt=s.mkt.mean(),
             factor_quoted=s.f.mean(), factor_needed=3 ** -0.5 / s.y.mean() if s.y.mean() > 0 else None)


# ------------------------------------------------------------------ combined with the regular top-10 sets
def regulars():
    R = q(f"""SELECT app, side, d::text d, rank rk, nk, prop, line, mult, p, status, team, game FROM nba_research.x2_port2_legs
              WHERE d<='{END}' AND d>='2026-10-20'""", "port2")
    R = R[R.status.isin(["W", "L", "V", "T"])]
    R = R.sort_values(["app", "d", "rk", "p"], ascending=[True, True, True, False], kind="stable").drop_duplicates(["app", "d", "nk"])
    R["rk"] = R.groupby(["app", "d"]).cumcount()
    R = R[R.rk < 10].copy()
    R["cat"] = "regular"
    R["f"] = np.where(R.app.isin(["sleeper", "fliff", "underdog"]), R.mult, 1.0)
    return R


def combined(L, best, rng):
    R = regulars()
    cols = ["d", "nk", "prop", "line", "side", "cat", "f", "status", "team", "game", "rk"]
    for app in R.app.unique():
        Ra = R[R.app == app][cols]
        slate = sorted(Ra.d.unique())
        sets = {"regular_only": Ra}
        for i, b in enumerate(best.get(app, [])):
            A = L[L.app == app]
            P = A[FAM(A, app, b["cat"]) & A.be.notna()]
            if app == "prizepicks":
                P = P[P.half & P.meas]
            S = select(P.reset_index(drop=True), b["model"], b["rank"], b["N"], b["thr"])
            S = S[(S.per == "2627") & S.d.isin(slate)][cols]
            tag = f"add{i}:{b['cat']}|{b['model']}|{b['rank']}|{b['N']}|{b['thr']}"
            sets["special_only_" + tag] = S
            # union: regulars keep priority for a player; specials interleaved after them by rank
            S2 = S[~(S.d + "|" + S.nk).isin(Ra.d + "|" + Ra.nk)]
            U = pd.concat([Ra.assign(o=Ra.rk * 2), S2.assign(o=S2.rk * 2 + 1)]).sort_values(["d", "o"], kind="stable")
            U["rk"] = U.groupby("d").cumcount()
            sets["union_" + tag] = U[cols]
        for tag, S in sets.items():
            if not len(S):
                continue
            for kind, k in (("power", 2), ("power", 3), ("flex", 2), ("flex", 3), ("flex", 4)):
                rows, _ = slip_rows(app, S, k, kind)
                st = slip_stats(rows, STAKE[app], slate)
                if st:
                    emit("combined", app=app, set=tag, structure=kind, k=k, **st)


def main():
    CONN.execute("SELECT 1")
    L = load()
    bk = L[L.app == "betr"][["d", "snap"]]
    try:
        tiers = board_side_facts(bk)
    except Exception as e:
        log("board history failed:", repr(e)[:400])
        emit("error", where="board", msg=repr(e)[:400])
        tiers = None
    L = categorise(L, tiers)
    log("categorised", len(L), L.groupby(["app", "cat"]).size().to_dict())
    for k, g in L.groupby(["app", "cat", "per"]):
        emit("coverage", app=k[0], cat=k[1], per=k[2], n=len(g), days=g.d.nunique(), priced=int(g.be.notna().sum()), captured=int((g.meas & g.f.notna()).sum()),
             captured_half=int((g.meas & g.f.notna() & g.half).sum()), f_med=float(np.nanmedian(g.f)) if g.f.notna().any() else None,
             n_base=int(g.base.notna().sum()), n_f21=int(g.f21.notna().sum()), n_mkt=int(g.mkt.notna().sum()), per_day=len(g) / g.d.nunique())
    calibration(L)
    log("calibration done")
    claims(L)
    log("claims done")
    res = rules(L)
    for r in res:
        emit("rule", **r)
    surv = survivors(res)
    emit("search", rules_tested=len(res), eligible=sum(1 for r in res if r.get("27a") and r.get("27b") and r.get("2627", {}).get("n", 0) >= 50 and r["var"] in ("", "half")),
         survivors=len(surv), survivors_by_app=pd.Series([r["app"] for r in surv]).value_counts().to_dict() if surv else {},
         ci_above_zero=sum(1 for r in surv if r["2627"].get("ci", [-1])[0] > 0))
    log("rules", len(res), "survivors", len(surv))
    save()
    # chance level: the same search with outcomes shuffled inside app x category x day
    rng = np.random.default_rng(3)
    for it in range(3):
        L2 = L.copy()
        L2["y"] = L2.groupby(["app", "cat", "d"], sort=False).y.transform(lambda s: rng.permutation(s.values))
        s2 = survivors(rules(L2, main_only=True))
        emit("chance", it=it, survivors=len(s2), by_app=pd.Series([r["app"] for r in s2]).value_counts().to_dict() if s2 else {},
             ci_above_zero=sum(1 for r in s2 if r["2627"].get("ci", [-1])[0] > 0))
        log("chance", it, len(s2))
    save()
    # slips: survivors (best per app x cat by lower bound), plus the frozen claim sets
    pick = {}
    for r in sorted(surv, key=lambda r: -r["2627"].get("ci", [-9])[0]):
        pick.setdefault((r["app"], r["cat"]), r)
    chosen = sorted(pick.values(), key=lambda r: -r["2627"]["ci"][0])
    for r in chosen[:45]:
        slips_for(L, r["app"], r["cat"], r["var"], r["model"], r["rank"], r["N"], r["thr"], "survivor", rng)
    log("slips survivors", len(chosen))
    # public claims as slips: goblins by probability, demons by value, both probabilities
    for model in ("base", "f21", "mkt"):
        for cat in ("goblin_more", "demon_more"):
            for var in ("half", "half_modelled"):
                slips_for(L, "prizepicks", cat, var, model, "prob" if cat == "goblin_more" else "diff", 10, None, "claim", rng, controls=(var == "half"))
        slips_for(L, "prizepicks", "adj_less", "half", model, "diff", 10, None, "claim", rng)
    for cat in ("goblin_less", "demon_less"):
        slips_for(L, "prizepicks", cat, "half", "base", "diff", 10, None, "claim", rng)
    for app, cat in (("underdog", "ALL_alt_less"), ("underdog", "ALL_alt"), ("sleeper", "ALL_2x_less"), ("fliff", "ALL_2x_less"), ("betr", "ALL_edge")):
        for model in ("base", "f21", "mkt"):
            slips_for(L, app, cat, "", model, "diff", 10, None, "claim", rng)
    save()
    best = {}
    for r in chosen:
        if len(best.setdefault(r["app"], [])) < 4:
            best[r["app"]].append(r)
    combined(L, best, rng)
    save()
    log("done")


if __name__ == "__main__":
    main()
