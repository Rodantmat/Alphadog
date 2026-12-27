#!/usr/bin/env python3
"""X2 MKT9: markets / leg types / structural pricing never covered. Research only, read-only except nba_research.x2_mkt9_out.
Sections: grid (model-free structural bias + price/model EV buckets, shuffle nulls), ladder (app's own main line prices its other lines),
combo (PrizePicks two-player combos), dunks/dd, injury (void rules), mix (structures). Run: nba-research-run.yml script=research_x2_mkt9.py"""
import os, sys, json, math, time
from collections import defaultdict
import numpy as np, pandas as pd, psycopg
from scipy.stats import norm, nbinom, poisson
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_settle as SE
pd.DataFrame.lt = property(lambda self: self["lt"])  # the column "lt" (line type), not the less-than method

T0 = time.time()
NNULL = int(os.environ.get("NNULL", "5"))
END = "2026-12-23"
BPP, BUD = 6 ** (1 / 3), 3.5 ** .5
OUT = []
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, dict): return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [clean(x) for x in v]
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return round(v, 4) if math.isfinite(v) else None
    return v
def emit(sec, **r):
    r = clean(r); OUT.append((sec, json.dumps(r, default=str)))
def show(title, rows, n=60):
    print("\n## " + title)
    for r in rows[:n]: print(json.dumps(clean(r), default=str))
    sys.stdout.flush()
def conn():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='600s'"); c.execute("SET max_parallel_workers_per_gather=0")
    return c
def q(sql):
    for i in range(3):
        try:
            with conn() as c:
                cur = c.execute(sql)
                return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
        except Exception as e:
            log("query retry", str(e)[:150]); time.sleep(120)
    raise RuntimeError("query failed")

def season_of(d): return np.where(d < "2025-07-01", "24", np.where(d < "2026-07-01", "25", "26"))
def period_of(d):   # 0 dev, 1 validation, 2 2026-27 to 11-21, 3 from 11-22
    return np.where(d <= "2026-01-31", 0, np.where(d < "2026-07-01", 1, np.where(d <= "2026-11-21", 2, 3)))

def months():
    return [str(p) for p in pd.period_range("2024-10", "2026-12", freq="M") if not (p.month in (7, 8, 9))]

COLS = """game_date::text d, app, name_key nk, player_id pid, prop, line::float8 line, side, line_type lt, is_alt, mult::float8 mult, p_mkt::float8 pmk,
 team, game_id gm, side_status ss, special sp, prediction_market pm, is_home, spread::float8 spread, total::float8 total, min10::float8 min10,
 b2b, rest_days rest, gp, hr10::float8 hr10, mean10::float8 mean10, sd20::float8 sd20, mean20::float8 mean20"""

def load():
    parts = []
    for m in months():
        a, b = m + "-01", str((pd.Period(m, "M") + 1)) + "-01"
        w = f"game_date>='{a}' AND game_date<'{b}' AND game_date<='{END}'"
        L = q(f"""SELECT {COLS} FROM nba_research.x2_legs WHERE {w} AND app IN ('prizepicks','underdog','sleeper','betr','fliff')
          AND playable IS NOT FALSE AND line>0 AND line_type<>'promo' AND coalesce(defect,0)=0""")
        if not len(L): continue
        S = q(f"SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, status::text st FROM nba_research.x2_settle_legs WHERE {w}")
        if not len(S): continue
        for t in (L, S):
            t["side"] = t.side.astype(str).str.strip(); t["lk"] = np.round(t.line.astype(float) * 100).astype("int64")
        key = ["d", "app", "nk", "prop", "lk", "side"]
        L = L.merge(S[key + ["st"]].drop_duplicates(key), on=key, how="left")
        B = q(f"""SELECT game_date::text d, player_id pid, status inj, p_play::float8 pplay, missed, exp_min::float8 emin
          FROM nba_research.x2_baseline_v2_rows WHERE {w} AND layer='D'""").drop_duplicates(["d", "pid"])
        B["pid"] = B.pid.astype(float); L["pid"] = L.pid.astype(float)
        L = L.merge(B, on=["d", "pid"], how="left")
        fw = f"f.game_date>='{a}' AND f.game_date<'{b}' AND f.game_date<='{END}'"
        F = q(f"""SELECT f.game_date::text d, f.app a, n.name_key nk, pr.prop, f.line::float8 line, f.side::text side, f.p_base::float8 pb, f.p_win::float8 pw
          FROM nba_research.x2_final2_scores f JOIN nba_research.x2_final2_names n ON n.nk_id=f.nk_id JOIN nba_research.x2_final2_props pr ON pr.prop_id=f.prop_id
          WHERE f.app IN (0,1,2,3,4) AND {fw}""")
        if len(F):
            F["app"] = F.a.map({0: "prizepicks", 1: "underdog", 2: "sleeper", 3: "betr", 4: "fliff"})
            F["side"] = F.side.str.strip(); F["lk"] = np.round(F.line.astype(float) * 100).astype("int64")
            L = L.merge(F[key + ["pb", "pw"]].drop_duplicates(key), on=key, how="left")
        else:
            L["pb"] = np.nan; L["pw"] = np.nan
        X = q(f"SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, p_strict::float8 ps, lost::int lost FROM nba_research.x2_strict_price WHERE {w}")
        if len(X):
            X["side"] = X.side.astype(str).str.strip(); X["lk"] = np.round(X.line.astype(float) * 100).astype("int64")
            L = L.merge(X[key + ["ps", "lost"]].drop_duplicates(key), on=key, how="left")
            has = L.lost.notna()
            L.loc[has, "pmk"] = np.where(L.loc[has, "lost"] == 1, np.nan, L.loc[has, "ps"].astype(float))
            L = L.drop(columns=["ps", "lost"])
        parts.append(L.drop(columns="lk"))
        log(m, len(L))
    L = pd.concat(parts, ignore_index=True)
    for c in ("mult", "pmk", "spread", "total", "min10", "hr10", "mean10", "sd20", "mean20", "pb", "pw", "pplay", "missed", "rest", "gp", "emin"):
        L[c] = pd.to_numeric(L[c], errors="coerce").astype("float32")
    return L

def prep(L):
    L["season"] = season_of(L.d.values); L["per"] = period_of(L.d.values).astype("int8")
    app, lt = L.app.values, L.lt.values
    m = L.mult.values.astype(float)
    B = np.full(len(L), np.nan)
    pp = np.asarray(app == "prizepicks"); ud = np.asarray(app == "underdog"); bt = np.asarray(app == "betr")
    reg = np.asarray(lt == "regular")
    B[pp & reg] = BPP
    B[ud] = m[ud] * BUD
    B[bt & reg] = BPP
    for a in ("sleeper", "fliff"):
        k = np.asarray(app == a); B[k] = m[k]
    L["B"] = B
    new = np.asarray(L.season.values == "26")
    sp = L.sp.fillna(0).astype(int).values
    ok_sp = np.where(pp, np.isin(sp, (0, 3)), sp == 0)
    play = (~new | (np.asarray(L.ss.values == 1) & ok_sp)) & ~(L.pm.fillna(False).astype(bool).values) & np.isfinite(B) & (B > 1.01)
    L = L[play].copy()
    L = L[L.st.isin(["W", "L", "V", "T"])].copy()
    L["ret"] = np.where(L.st == "W", L.B, 0.0)
    L["live"] = L.st.isin(["W", "L"])
    return L.reset_index(drop=True)

LOWC = {"threes_made", "steals", "blocks", "stocks", "turnovers", "personal_fouls", "oreb", "ftm", "double_double", "triple_double", "to_record_a_double_double", "to_record_a_triple_double"}
def family(p):
    if "combo" in p: return "F_combo2p"
    if "_q1" in p or "_h1" in p or p.startswith("1"): return "F_period"
    if p in LOWC: return "F_lowcount"
    if p in ("pra", "pts_reb", "pts_ast", "reb_ast"): return "F_combo"
    if p in ("fga", "fgm", "fta", "threes_attempted", "two_pointers_made", "two_pointers_attempted", "two_pointers_attempts"): return "F_shotvol"
    if p == "fantasy_points": return "F_fantasy"
    return "F_core"

def cut(x, edges, miss=-1):
    x = np.asarray(x, float)
    return np.where(np.isfinite(x), np.searchsorted(edges, x, side="right"), miss).astype("int8")

EDG = {"line": [1, 2, 3, 4.6, 8, 13, 20, 28], "px": [1.4, 1.6, 1.72, 1.80, 1.84, 1.9, 2.2, 3.0], "min": [18, 24, 29, 33], "spr": [-10, -4, 4, 10],
       "tot": [218, 226, 234], "evm": [-.08, -.04, 0, .03, .06, .1], "evb": [-.08, -.03, 0, .04, .08, .15], "hr": [.2, .35, .5, .65, .8],
       "mom": [-1.0, -.5, -.15, .15, .5, 1.0], "miss": [.5, 2.5, 6.5], "rest": [1.5, 2.5, 4.5], "gp": [5, 15, 40], "pplay": [.5, .75, .9, .98], "emin": [18, 24, 29, 33]}

def features(L):
    B = L.B.values.astype(float)
    F = {}
    F["line"] = cut(L.line, EDG["line"]); F["px"] = cut(B, EDG["px"]); F["min"] = cut(L.min10, EDG["min"]); F["emin"] = cut(L.emin, EDG["emin"])
    F["spr"] = cut(L.spread, EDG["spr"]); F["tot"] = cut(L.total, EDG["tot"])
    F["par"] = np.where(np.abs(L.line.values % 1 - .5) < .01, 1, 0).astype("int8")
    F["home"] = L.is_home.map({True: 1, False: 0}).astype(float).fillna(-1).astype("int8").values
    F["b2b"] = L.b2b.map({True: 1, False: 0}).astype(float).fillna(-1).astype("int8").values
    st = L.inj.fillna("none").astype(str)
    F["stat"] = st.map({"-": 0, "N": 1, "A": 2, "P": 3, "Q": 4, "D": 5, "O": 6, "X": 7, "none": -1}).fillna(8).astype("int8").values
    F["pplay"] = cut(L.pplay, EDG["pplay"]); F["miss"] = cut(L.missed, EDG["miss"]); F["rest"] = cut(L.rest, EDG["rest"]); F["gp"] = cut(L.gp, EDG["gp"])
    F["evm"] = cut(L.pmk.values * B - 1, EDG["evm"]); F["evb"] = cut(L.pb.values * B - 1, EDG["evb"])
    F["hr"] = cut(L.hr10, EDG["hr"])
    with np.errstate(all="ignore"):
        F["mom"] = cut((L.line.values - L.mean10.values) / np.where(L.sd20.values > 0, L.sd20.values, np.nan), EDG["mom"])
    F["none"] = np.zeros(len(L), "int8")
    return F

SINGLE = ["none", "line", "px", "par", "min", "emin", "spr", "tot", "home", "b2b", "stat", "pplay", "miss", "rest", "gp", "evm", "evb", "hr", "mom"]
PAIRS = [("min", "spr"), ("line", "min"), ("home", "spr"), ("stat", "min"), ("px", "min"), ("line", "par"), ("mom", "min"), ("evb", "min"), ("evm", "stat"), ("miss", "min"),
         ("px", "home"), ("line", "home"), ("mom", "px"), ("hr", "px"), ("evb", "evm"), ("spr", "tot"), ("px", "line")]

class Grid:
    def __init__(s, L):
        s.F = features(L)
        app = pd.Categorical(L.app); s.apps = list(app.categories)
        side = np.asarray(L.side.values == "U").astype("int64")
        sp3 = L.sp.fillna(0).astype(int).values == 3
        alt = np.asarray(L.lt.values == "alternate") | L.is_alt.fillna(False).astype(bool).values
        mu = L.mult.values
        cls = np.where(np.asarray(L.app.values == "prizepicks"), np.where(sp3, "adj", "std"),
                       np.where(np.asarray(L.app.values == "underdog"), np.where(mu < .999, "low", np.where(mu > 1.001, "high", "one")),
                                np.where(alt, "alt", "main")))
        fam = L.prop.map(family)
        pg = [("prop", pd.Categorical(L.prop)), ("fam", pd.Categorical(fam)), ("all", pd.Categorical(np.full(len(L), "ALL")))]
        cl = [("cls", pd.Categorical(cls)), ("allc", pd.Categorical(np.full(len(L), "ALL")))]
        days = pd.Categorical(L.d); s.days = np.asarray(days.categories, dtype=object).astype(str); s.dayi = np.asarray(days.codes).astype("int64")
        s.perday = period_of(s.days)
        s.groupings = []
        a = np.asarray(app.codes).astype("int64")
        for pn, pc in pg:
            for cn, cc in cl:
                base = ((a * 2 + side) * 200 + np.asarray(pc.codes)) * 10 + np.asarray(cc.codes)
                feats = [(f,) for f in SINGLE] + (PAIRS if pn != "prop" else [])
                for fs in feats:
                    k = base.astype("int64")
                    for f in fs: k = k * 16 + (s.F[f].astype("int64") + 1)
                    s.groupings.append((pn, cn, fs, k, list(pc.categories), list(cc.categories)))
        s.live = L.live.values.astype(bool)
        log("groupings", len(s.groupings))

    def run(s, ret):
        live = s.live
        res = []
        per = s.perday[s.dayi[live]]
        w = ret[live] - 1
        for gi, (pn, cn, fs, k, pcats, ccats) in enumerate(s.groupings):
            u, inv = np.unique(k[live], return_inverse=True)
            C = len(u)
            ix = inv * 4 + per
            N = np.bincount(ix, minlength=C * 4).reshape(C, 4).astype(float)
            R = np.bincount(ix, weights=w, minlength=C * 4).reshape(C, 4)
            dev_n, val_n = N[:, 0], N[:, 1]; t1n, t2n = N[:, 2], N[:, 3]
            with np.errstate(all="ignore"):
                roi = R / N
            H = (dev_n >= 200) & (roi[:, 0] >= .02) & (val_n >= 50) & (roi[:, 1] > 0) & (t1n + t2n >= 50)
            Nn = (dev_n + val_n < 30) & (t1n >= 150) & (roi[:, 2] >= .02) & (t2n >= 50)
            for c in np.flatnonzero(H | Nn):
                kind = "H" if H[c] else "N"
                tn = t1n[c] + t2n[c] if kind == "H" else t2n[c]
                tr = R[c, 2] + R[c, 3] if kind == "H" else R[c, 3]
                res.append((gi, int(u[c]), kind, N[c].tolist(), R[c].tolist(), float(tn), float(tr)))
        return res

    def app_of(s, gi, key):
        return s.apps[int(key // (10 * 200 * 2 * 16 ** len(s.groupings[gi][2])))]

    def decode(s, gi, key):
        pn, cn, fs, k, pcats, ccats = s.groupings[gi]
        vals = []
        for f in reversed(fs):
            vals.append((f, int(key % 16) - 1)); key //= 16
        c = int(key % 10); key //= 10; p = int(key % 200); key //= 200
        side = "U" if key % 2 else "O"; a = int(key // 2)
        d = dict(app=s.apps[a], side=side, prop=pcats[p], cls=ccats[c])
        for f, v in reversed(vals):
            if f == "none": continue
            e = EDG.get(f)
            if e is not None and v >= 0:
                lo = e[v - 1] if v > 0 else None; hi = e[v] if v < len(e) else None
                d[f] = f"[{lo},{hi})"
            else:
                d[f] = v
        return d

    def ci(s, gi, key, ret, periods):
        k = s.groupings[gi][3]
        m = (k == key) & s.live
        m &= np.isin(s.perday[s.dayi], periods)
        if m.sum() < 2: return None
        d = s.dayi[m]; r = ret[m] - 1
        u, inv = np.unique(d, return_inverse=True)
        S = np.bincount(inv, weights=r); n = np.bincount(inv).astype(float)
        R = S.sum() / n.sum(); D = len(u)
        se = math.sqrt(D / max(D - 1, 1) * ((S - R * n) ** 2).sum()) / n.sum()
        return dict(n=int(n.sum()), days=int(D), roi=float(R * 100), lo=float((R - 1.96 * se) * 100), hi=float((R + 1.96 * se) * 100))

def dedupe(res):
    seen, out = set(), []
    for r in res:
        sig = (r[2], tuple(r[3]), round(sum(r[4]), 3))
        if sig in seen: continue
        seen.add(sig); out.append(r)
    return out

def summarise(res):
    out = {}
    for kind in ("H", "N"):
        x = [r for r in dedupe(res) if r[2] == kind]
        tn = sum(r[5] for r in x); tr = sum(r[6] for r in x)
        big = [r for r in x if r[5] >= 100]
        out[kind] = dict(selected=len(x), test_pos=sum(r[6] > 0 for r in x), test_roi_nw=float(tr / tn * 100) if tn else None,
                         big=len(big), big_pos=sum(r[6] > 0 for r in big), test_gt10=sum(r[6] / r[5] > .10 for r in big),
                         max_t=float(max([(r[6] / r[5]) * math.sqrt(r[5]) for r in big], default=0)))
    return out

def shuffle_ret(L, F, rng, coarse=False):
    """permute outcomes among legs of the same app-side-price bucket-period (and prop, line type unless coarse): keeps price/prop level, kills the feature."""
    keys = [np.asarray(L.app.values, dtype=object), np.asarray(L.side.values, dtype=object), F["px"], L.per.values]
    if not coarse: keys += [np.asarray(L.prop.values, dtype=object), np.asarray(L.lt.values, dtype=object)]
    g = pd.MultiIndex.from_arrays(keys).factorize()[0]
    idx = np.flatnonzero(L.live.values)
    order = idx[np.lexsort((rng.random(len(idx)), g[idx]))]
    orig = idx[np.lexsort((idx, g[idx]))]
    win = np.asarray(L.st.values == "W").copy()
    win[orig] = win[order]
    return np.where(win, L.B.values, 0.0)

def grid_section(L):
    G = Grid(L)
    ret = L.ret.values.astype(float)
    res = G.run(ret)
    real = summarise(res)
    emit("grid_summary", run="real", **real); log("real", real)
    rng = np.random.default_rng(7)
    for i in range(NNULL):
        coarse = i >= (NNULL + 1) // 2
        s = summarise(G.run(shuffle_ret(L, G.F, rng, coarse)))
        emit("grid_summary", run=f"null{i}{'_coarse' if coarse else ''}", **s); log("null", i, coarse, s)
    rows = []
    for gi, key, kind, N, R, tn, tr in dedupe(res):
        if tn < 60 or tr <= 0: continue
        c = G.ci(gi, key, ret, [2, 3] if kind == "H" else [3])
        if not c: continue
        d = G.decode(gi, key)
        d.update(kind=kind, test=c, dev=[int(N[0]), round(R[0] / max(N[0], 1) * 100, 1)], val=[int(N[1]), round(R[1] / max(N[1], 1) * 100, 1)],
                 t1=[int(N[2]), round(R[2] / max(N[2], 1) * 100, 1)], t2=[int(N[3]), round(R[3] / max(N[3], 1) * 100, 1)])
        rows.append(d)
    rows.sort(key=lambda d: -d["test"]["lo"])
    for d in rows[:400]: emit("grid_cells", **d)
    log("confirmed rows", len(rows), "lo>0", sum(d["test"]["lo"] > 0 for d in rows))
    show("grid: confirmed cells by test lower bound", rows, 45)
    for a in G.apps:
        for kind in ("H", "N"):
            x = [d for d in rows if d["app"] == a and d["kind"] == kind and d["test"]["n"] >= 150]
            x.sort(key=lambda d: -d["test"]["roi"])
            show(f"grid best test ROI {a} {kind} n>=150 (lo>0: {sum(d['test']['lo']>0 for d in x)} of {len(x)})", x, 8)
    T = L[L.live].assign(fam=L.prop.map(family), r=L.ret - 1)
    bt = T.groupby(["app", "side", "fam", "season"], observed=True).r.agg(["size", "mean"]).reset_index()
    show("flat ROI by app side family season", [dict(app=r.app, side=r.side, fam=r.fam, s=r.season, n=int(r["size"]), roi=r["mean"] * 100) for _, r in bt.iterrows()], 300)
    for _, r in bt.iterrows(): emit("base", app=r.app, side=r.side, fam=r.fam, season=r.season, n=int(r["size"]), roi=r["mean"] * 100)
    return G, res

def ci_frame(T, ret):
    d = np.asarray(T.d.values, dtype=object).astype(str); r = np.asarray(ret, float) - 1
    u, inv = np.unique(d, return_inverse=True)
    S = np.bincount(inv, weights=r); n = np.bincount(inv).astype(float); R = S.sum() / n.sum(); D = len(u)
    se = math.sqrt(D / max(D - 1, 1) * ((S - R * n) ** 2).sum()) / n.sum()
    return dict(n=int(n.sum()), days=int(D), roi=R * 100, lo=(R - 1.96 * se) * 100, hi=(R + 1.96 * se) * 100)

# ---------------------------------------------------------------- D: app's own main line prices its other lines
def ladder_section(L):
    T = L[L.app.isin(["sleeper", "underdog"])].copy()
    T["alt"] = T.is_alt.fillna(False).astype(bool) | (T.lt == "alternate")
    key = ["d", "app", "nk", "prop"]
    two = T.groupby(key + ["line"], observed=True).agg(ns=("side", "nunique"), alt=("alt", "min")).reset_index()
    piv = T.pivot_table(index=key + ["line"], columns="side", values="B", aggfunc="first").dropna().reset_index()
    over = 1 / piv.O.astype(float) + 1 / piv.U.astype(float)
    for a, g in pd.DataFrame(dict(app=piv.app, o=over)).groupby("app"):
        emit("overround", app=a, n=len(g), q01=g.o.quantile(.01), med=g.o.median(), q99=g.o.quantile(.99), arbs=int((g.o < 1).sum()), min=g.o.min())
        print("overround", a, len(g), g.o.min(), g.o.median(), int((g.o < 1).sum()))
    main = two[(two.ns == 2) & (~two.alt.astype(bool))]
    main = main.merge(piv[key + ["line", "O", "U"]], on=key + ["line"])
    main["po"] = (1 / main.O.astype(float)) / (1 / main.O.astype(float) + 1 / main.U.astype(float))
    main = main.assign(dist=(main.po - .5).abs()).sort_values("dist").drop_duplicates(key)
    X = T.merge(main[key + ["line", "po"]].rename(columns={"line": "ml"}), on=key)
    X = X[(np.abs(X.line - X.ml) > .01) & X.live].copy()
    mu_base = X.mean20.fillna(X.ml).clip(lower=.2).values.astype(float)
    sd = X.sd20.values.astype(float)
    sd = np.where(np.isfinite(sd) & (sd > 0), sd, np.sqrt(np.maximum(mu_base, .5)) * 1.2)
    ml, line, po = X.ml.values.astype(float), X.line.values.astype(float), np.clip(X.po.values.astype(float), .05, .95)
    disp = np.clip((sd ** 2 - mu_base) / np.maximum(mu_base ** 2, .04), 0, 1.5)
    big = mu_base >= 9
    a_ = np.maximum(disp, 1e-4)
    def pover(mu, L_):
        k = np.floor(L_)
        with np.errstate(all="ignore"):
            pn = np.where(disp > 1e-4, nbinom.sf(k, 1 / a_, 1 / (1 + a_ * mu)), poisson.sf(k, mu))
        return np.where(big, norm.sf((np.floor(L_) + .5 - mu) / sd), pn)
    lo, hi = np.full(len(X), .02), np.full(len(X), 90.0)
    for _ in range(28):
        mid = (lo + hi) / 2
        up = pover(mid, ml) < po
        lo = np.where(up, mid, lo); hi = np.where(up, hi, mid)
    p_o = pover((lo + hi) / 2, line)
    X["pf"] = np.where(X.side == "O", p_o, 1 - p_o)
    X["ev"] = X.pf * X.B - 1
    d = np.asarray(X.d.values, dtype=object).astype(str)
    X["per2"] = np.where(d <= "2026-01-31", "dev", np.where(d < "2026-07-01", "val", np.where(d <= "2026-11-21", "t1", "t2")))
    nvar = 0
    for (a, side), g in X.groupby(["app", "side"]):
        for thr in (-9, 0, .03, .06, .1, .2):
            for per, h in g[g.ev > thr].groupby("per2"):
                if len(h) < 30: continue
                nvar += 1
                r = dict(app=a, side=side, thr=thr, per=per, exp_hit=h.pf.mean(), hit=(h.st == "W").mean(), **ci_frame(h, h.ret))
                emit("ladder", **r); print("ladder", json.dumps(clean(r), default=str))
        for N in (3, 10):
            top = g[g.ev > 0].sort_values("ev", ascending=False).drop_duplicates(["d", "nk"]).groupby("d").head(N)
            for per, h in top.groupby("per2"):
                if len(h) < 30: continue
                nvar += 1
                r = dict(app=a, side=side, top=N, per=per, **ci_frame(h, h.ret))
                emit("ladder_top", **r); print("ladder_top", json.dumps(clean(r), default=str))
    log("ladder done", len(X), "variants", nvar)

# ---------------------------------------------------------------- C: two-player combos, dunks, double-double
def nbsf(mu, v, line):
    mu = np.maximum(mu, .05); v = np.maximum(v, mu * 1.0001)
    r = mu ** 2 / (v - mu); p = r / (r + mu)
    return np.where(v / mu > 1.001, nbinom.sf(np.floor(line), np.clip(r, .01, 1e6), np.clip(p, 1e-6, 1 - 1e-9)), poisson.sf(np.floor(line), mu))

def combo_section(L):
    C = L[L.prop.str.contains("combo") & L.live].copy()
    if not len(C): return
    names = q("""SELECT DISTINCT nba_ref.norm_name(player) nk, nba_ref.norm_name(split_part(player,' + ',1)) a, nba_ref.norm_name(split_part(player,' + ',2)) b
       FROM nba_market.board_snapshots WHERE game_date>='2026-10-20' AND game_date<='2026-12-23' AND bookmaker='prizepicks' AND market_key LIKE '%(combo%'""")
    C = C.merge(names.drop_duplicates("nk"), on="nk", how="left")
    ids = q("""SELECT DISTINCT game_date::text d, name_key nk, player_id pid FROM nba_research.x2_legs WHERE game_date>='2026-10-20' AND player_id IS NOT NULL""").drop_duplicates(["d", "nk"])
    ids["pid"] = ids.pid.astype(float)
    for s in ("a", "b"):
        C = C.merge(ids.rename(columns={"nk": s, "pid": "pid_" + s}), on=["d", s], how="left")
    pm = {"points_(combo)": "pts", "rebounds_(combo)": "reb", "rebound_(combos)": "reb", "assists_(combo)": "ast", "3-pt_made_(combo)": "fg3m"}
    C["bp"] = C.prop.map(pm)
    M = q("""SELECT game_date::text d, player_id pid, prop bp, mean::float8 mean, coalesce(status,'') st FROM nba_research.x2_baseline_v2_v
       WHERE game_date>='2026-10-20' AND game_date<='2026-12-23' AND layer='D' AND prop IN ('pts','reb','ast','fg3m')""").drop_duplicates(["d", "pid", "bp"])
    M["pid"] = M.pid.astype(float)
    X = q("""SELECT DISTINCT game_date::text d, name_key nk, prop, sd20::float8 sd FROM nba_research.x2_legs WHERE game_date>='2026-10-20' AND sd20 IS NOT NULL
       AND prop IN ('points','rebounds','assists','threes_made')""").drop_duplicates(["d", "nk", "prop"])
    X["bp"] = X.prop.map({"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m"})
    for s in ("a", "b"):
        C = C.merge(M.rename(columns={"pid": "pid_" + s, "mean": "mu_" + s, "st": "st_" + s}), on=["d", "pid_" + s, "bp"], how="left")
        C = C.merge(X.rename(columns={"nk": s, "sd": "sd_" + s})[["d", s, "bp", "sd_" + s]], on=["d", s, "bp"], how="left")
    C = C.reset_index(drop=True)
    have = C.mu_a.notna() & C.mu_b.notna()
    emit("combo_cov", legs=len(C), mapped=int(C.a.notna().sum()), projected=int(have.sum()))
    print("combo coverage", len(C), int(C.a.notna().sum()), int(have.sum()))
    mu = (C.mu_a + C.mu_b).values.astype(float)
    v = (C.sd_a.fillna(np.sqrt(C.mu_a.clip(lower=.5)) * 1.4) ** 2 + C.sd_b.fillna(np.sqrt(C.mu_b.clip(lower=.5)) * 1.4) ** 2).values.astype(float)
    v = np.maximum(v, mu)
    line = C.line.values.astype(float)
    po = nbsf(mu, v, line)
    push = np.where(np.abs(line % 1) < .01, nbsf(mu, v, line - 1) - po, 0)
    C["p"] = np.where(np.asarray(C.side.values == "O"), po, 1 - po - push) / np.maximum(1 - push, .2)
    C.loc[~have, "p"] = np.nan
    C["gap"] = np.where(np.asarray(C.side.values == "U"), line - mu, mu - line) / np.sqrt(v)
    C["half"] = np.where(np.asarray(C.d.values, dtype=object).astype(str) <= "2026-11-21", "H1", "H2")
    nvar = 0
    def rep(label, h):
        nonlocal nvar
        for half, g in [("all", h)] + list(h.groupby("half")):
            if len(g) < 30: continue
            nvar += 1
            r = dict(cell=label, half=half, hit=(g.st == "W").mean(), **ci_frame(g, g.ret))
            emit("combo", **r); print("combo", json.dumps(clean(r), default=str))
    hl = lambda g: g[np.abs(g.line % 1 - .5) < .01]
    for side, g in C.groupby("side"):
        rep(f"{side} blind", g)
        rep(f"{side} half-line", hl(g))
        for pr, h in g.groupby("prop"): rep(f"{side} {pr}", hl(h))
        g2 = hl(g); g2 = g2[g2.p.notna()]
        for thr in (.55, .57, .6, .63, .66):
            rep(f"{side} p>={thr}", g2[g2.p >= thr])
        for N in (1, 3, 5, 10):
            out = []
            for d, h in g2.sort_values(["d", "p"], ascending=[True, False]).groupby("d"):
                used, k = set(), 0
                for r in h.itertuples():
                    if k >= N: break
                    if r.a in used or r.b in used: continue
                    used |= {r.a, r.b}; out.append(r.Index); k += 1
            rep(f"{side} top{N}/day model", g2.loc[out])
        for lo_, hi_ in ((-9, 0), (0, .15), (.15, .35), (.35, 9)):
            rep(f"{side} gap[{lo_},{hi_})", g2[(g2.gap >= lo_) & (g2.gap < hi_)])
    emit("combo_variants", n=nvar)
    for label, P in (("combo_under_all", hl(C[C.side == "U"])), ("combo_under_p57", hl(C[(C.side == "U") & (C.p >= .57)]))):
        P = P.copy()
        if len(P) < 60: continue
        pool_slips(label, "prizepicks", P, seeds=20, players=("a", "b"))

def price_dd_dunks():
    out = []
    for m in ("2026-10", "2026-11", "2026-12"):
        a, b = m + "-01", str(pd.Period(m, "M") + 1) + "-01"
        out.append(q(f"""WITH l AS (SELECT x.game_date, x.app, x.name_key, x.player_id, x.prop, x.line, x.side, x.line_type, x.mult, x.side_status, x.special
            FROM nba_research.x2_legs x WHERE x.game_date>='{a}' AND x.game_date<'{b}' AND x.game_date<='{END}' AND x.player_id IS NOT NULL
             AND x.prop IN ('dunks','double_double','to_record_a_double_double','triple_double','to_record_a_triple_double'))
          SELECT l.game_date::text d, l.app, l.name_key nk, l.prop, l.line::float8 line, l.side, l.line_type lt, l.mult::float8 mult, l.side_status ss, l.special sp,
             pr.p_over, pr.p_under, g.min::float8 mins, g.pts, g.reb, g.ast, k.dunks_made, EXISTS(SELECT 1 FROM nba_stats.player_dunks z WHERE z.game_id=g.game_id) dk_game,
             g.team_id::text team, g.game_id::text gm
          FROM l LEFT JOIN LATERAL nba_research.x2_bv2_price(l.game_date,'D',l.player_id::int,
                 CASE WHEN l.prop='dunks' THEN 'dunks' WHEN l.prop LIKE '%triple%' THEN 'td' ELSE 'dd' END, l.line::float8) pr ON true
          LEFT JOIN nba_stats.player_game_log g ON g.player_id=l.player_id AND g.game_date=l.game_date
          LEFT JOIN nba_stats.player_dunks k ON k.player_id=l.player_id AND k.game_id=g.game_id"""))
    return pd.concat(out, ignore_index=True)

def dd_section():
    T = price_dd_dunks()
    T["side"] = T.side.str.strip()
    T = T[pd.to_numeric(T.mins, errors="coerce") > 0].copy()
    for c in ("pts", "reb", "ast", "dunks_made", "mult", "p_over", "p_under"): T[c] = pd.to_numeric(T[c], errors="coerce")
    dk = T.prop == "dunks"
    T = T[~dk | T.dk_game.astype(bool)].copy(); dk = np.asarray(T.prop == "dunks")
    nten = (T.pts >= 10).astype(int) + (T.reb >= 10).astype(int) + (T.ast >= 10).astype(int)
    actual = np.where(dk, T.dunks_made.fillna(0), np.where(T.prop.str.contains("triple"), (nten >= 3).astype(int), (nten >= 2).astype(int)))
    side_o = np.asarray(T.side == "O")
    T["won"] = np.where(side_o, actual > T.line.values, actual < T.line.values)
    T["push"] = actual == T.line.values
    T["p"] = np.where(side_o, T.p_over, T.p_under)
    T["B"] = np.where(T.app == "prizepicks", np.where(T.lt == "regular", BPP, np.nan), np.where(T.app == "underdog", T.mult * BUD, np.where(T.app == "betr", np.nan, T.mult)))
    T["ret"] = np.where(T.won, T.B, 0.0)
    T = T[~T.push].copy()
    T["st"] = np.where(T.won, "W", "L")
    T["half"] = np.where(np.asarray(T.d.values, dtype=object).astype(str) <= "2026-11-21", "H1", "H2")
    emit("dd_cov", rows=len(T), priced=int(T.p.notna().sum()), dunk_rows=int((T.prop == "dunks").sum()))
    print("dd coverage", len(T), int(T.p.notna().sum()), int((T.prop == "dunks").sum()), T.groupby(["app", "prop", "lt", "side"]).size().to_dict())
    cal = T[T.p.notna()].assign(pb=lambda z: (z.p * 10).astype(int))
    for (pr, side, b), g in cal.groupby(["prop", "side", "pb"]):
        if len(g) >= 50: emit("dd_cal", prop=pr, side=side, bin=int(b), n=len(g), pred=g.p.mean(), hit=g.won.mean()); print("dd_cal", pr, side, b, len(g), round(float(g.p.mean()), 3), round(float(g.won.mean()), 3))
    nvar = 0
    G = T[T.B.notna() & (T.ss == 1)]
    for (a, pr, side), g in G.groupby(["app", "prop", "side"]):
        g2 = g[g.p.notna()].assign(ev=lambda z: z.p * z.B - 1)
        cells = [("blind", g)] + [(f"ev>{t}", g2[g2.ev > t]) for t in (0, .05, .1, .2)] + \
                [(f"top{n}", g2.sort_values("ev", ascending=False).drop_duplicates(["d", "nk"]).groupby("d").head(n)) for n in (1, 3, 5)] + \
                [(f"p>={t}", g2[g2.p >= t]) for t in (.6, .7, .8)]
        for lab, h in cells:
            for half, z in [("all", h)] + list(h.groupby("half")):
                if len(z) < 30: continue
                nvar += 1
                r = dict(app=a, prop=pr, side=side, cell=lab, half=half, hit=z.won.mean(), B=z.B.mean(), **ci_frame(z, z.ret))
                emit("dd", **r); print("dd", json.dumps(clean(r), default=str))
    emit("dd_variants", n=nvar)

# ---------------------------------------------------------------- D: injury status / void rule
def injury_section(L):
    T = L.copy()
    T["inj2"] = T.inj.fillna("none")
    T["void"] = T.st.isin(["V", "T"])
    for (a, side, inj, s), g in T.groupby(["app", "side", "inj2", "season"], observed=True):
        h = g[g.live]
        if inj == "-" or len(h) < 30: continue
        r = dict(app=a, side=side, status=inj, season=s, void_rate=g["void"].mean(), hit=(h.st == "W").mean(), **ci_frame(h, h.ret))
        emit("injury", **r); print("injury", json.dumps(clean(r), default=str))
    pool = T[T.inj2.isin(["Q", "P"]) & T.live]
    for (side, s), h in pool.groupby(["side", "season"]):
        r = dict(side=side, season=s, **ci_frame(h, h.ret)); emit("injury_pool", **r); print("injury_pool", json.dumps(clean(r), default=str))
    for app in ("prizepicks", "underdog", "sleeper", "betr", "fliff"):
        P = pool[(pool.app == app) & (pool.side == "U") & pool.gm.notna() & pool.team.notna()]
        if len(P) >= 100: pool_slips("questionable_under", app, P, seeds=10)

# ---------------------------------------------------------------- slips, structures, risk
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
def structures(app):
    if app == "prizepicks": return [(s, k) for k in range(2, 7) for s in ("power", "flex")]
    if app == "underdog": return [("standard", 2)] + [("flex", k) for k in range(3, 7)]
    if app == "sleeper": return [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)]
    if app == "fliff": return [("max", k) for k in range(2, 7)]
    return [(s, k) for k in range(2, 7) for s in ("perfect", "dynamic")]

SC = {}
def settle(app, structure, legs):
    sig = tuple((l.st, round(float(l.mult), 3) if l.mult == l.mult else 1.0, "more" if l.side == "O" else "less", l.lt) for l in legs)
    k = (app, structure, sig)
    if k not in SC:
        d = [dict(status=st, team="t%d" % i, game_id="g%d" % i, mult=m, side=sd, player=i, line_type=lt) for i, (st, m, sd, lt) in enumerate(sig)]
        try: SC[k] = float(SE.settle_slip(app, structure, d, mode="conservative"))
        except Exception: SC[k] = float("nan")
    return SC[k]

def runs(flag):
    best = cur = 0
    for f in flag:
        cur = cur + 1 if f else 0; best = max(best, cur)
    return best

def risk(app, daily, days):
    st = STAKE[app]; acc = defaultdict(list)
    early = np.array([d <= "2026-11-08" for d in days])
    for dd in daily:
        S = np.array([st * len(dd.get(d, [])) for d in days]); N = np.array([st * sum(v - 1 for v in dd.get(d, [])) for d in days])
        W = np.array([any(v > 1.0001 for v in dd.get(d, [])) for d in days])
        m = S > 0
        if m.sum() < 5: return None
        eq = np.cumsum(N)
        acc["days"].append(m.sum()); acc["spd"].append(S[m].sum() / st / m.sum()); acc["roi"].append(N.sum() / S.sum() * 100)
        acc["dd"].append((np.maximum.accumulate(np.maximum(eq, 0)) - eq).max())
        acc["lose_run"].append(runs(N[m] < -1e-9)); acc["lose_pct"].append((N[m] < -1e-9).mean() * 100); acc["drought"].append(runs(~W[m]))
        rng = np.random.default_rng(1); ix = rng.integers(0, m.sum(), (2000, m.sum()))
        bs = N[m][ix].sum(1) / S[m][ix].sum(1) * 100
        acc["lo"].append(np.quantile(bs, .025)); acc["hi"].append(np.quantile(bs, .975))
        for lab, mm in (("to_nov8", early & m), ("from_nov9", ~early & m)):
            if mm.any(): acc[lab].append(N[mm].sum() / S[mm].sum() * 100)
        for lab, lo_, hi_ in (("y2425", "2024-07-01", "2025-07-01"), ("y2526", "2025-07-01", "2026-07-01"), ("y2627", "2026-07-01", "2027-07-01")):
            mm = m & np.array([lo_ <= d < hi_ for d in days])
            if mm.any(): acc[lab].append(N[mm].sum() / S[mm].sum() * 100)
    return {k: float(np.median(v)) for k, v in acc.items()}

def day_slips(legs, k, players=None, maxn=99):
    """legs in order; one per player, different games and teams, each leg once"""
    who = (lambda l: {l.nk}) if players is None else (lambda l: {getattr(l, players[0]), getattr(l, players[1])})
    used, out, taken = set(), [], set()
    for i, a in enumerate(legs):
        if len(out) >= maxn: break
        if i in used or who(a) & taken: continue
        slip, ids, gs, ts, ps = [a], [i], {a.gm}, {a.team}, set(who(a))
        for j in range(i + 1, len(legs)):
            if len(slip) == k: break
            c = legs[j]
            if j in used or who(c) & (taken | ps) or c.gm in gs or c.team in ts: continue
            slip.append(c); ids.append(j); gs.add(c.gm); ts.add(c.team); ps |= who(c)
        if len(slip) == k:
            used.update(ids); taken |= ps; out.append(slip)
    return out

def pool_slips(label, app, P, seeds=20, players=None):
    if players:   # combo legs have no single game/team: each leg its own
        P = P.copy(); P["gm"] = P.nk; P["team"] = P.nk
    if not len(P): return
    bydays = {str(d): list(g.itertuples()) for d, g in P.groupby("d")}
    days = sorted(bydays)
    for s, k in structures(app):
        daily = []
        for seed in range(seeds):
            rng = np.random.default_rng(seed); dd = {}
            for d, legs in bydays.items():
                lg = [legs[i] for i in rng.permutation(len(legs))]
                v = [settle(app, s, sl) for sl in day_slips(lg, k, players, maxn=15)]
                v = [x for x in v if x == x]
                if v: dd[d] = v
            daily.append(dd)
        r = risk(app, daily, days)
        if r:
            emit("slips", pool=label, app=app, structure=s, k=k, **r); print("slips", label, app, s, k, json.dumps(clean(r)))

def slips_section(L, G, res):
    """union pools: per app, legs in grid cells ranked by selection-period evidence only; slips on test periods only"""
    for app in G.apps:
        for kind, tp in (("H", [2, 3]), ("N", [3])):
            sel = []
            for gi, key, kd, N, R, tn, tr in dedupe(res):
                if kd != kind or G.app_of(gi, key) != app: continue
                sc = min(R[0] / N[0], R[1] / N[1]) * math.sqrt(N[1]) if kind == "H" else R[2] / N[2] * math.sqrt(N[2])
                sel.append((sc, gi, key))
            sel.sort(key=lambda x: -x[0])
            for topc in (10, 40, 150):
                if not sel: continue
                m = np.zeros(len(L), bool)
                for _, gi, key in sel[:topc]: m |= G.groupings[gi][3] == key
                m &= np.isin(G.perday[G.dayi], tp)
                P = L[m]
                if len(P) < 60: continue
                live = P[P.live]
                c = ci_frame(live, live.ret)
                lab = f"grid_{kind}_top{topc}cells"
                r = dict(pool=lab, app=app, legs_day=len(P) / P.d.nunique(), **c); emit("pool", **r); print("pool", json.dumps(clean(r), default=str))
                if c["roi"] > 0:
                    pool_slips(lab, app, P[P.gm.notna() & P.team.notna()], seeds=10)

def mix_section(L):
    """E: one high-paying leg anchored by safe legs; all-Under vs one Over; 2026-27 only, legs chosen on probability and price only"""
    T = L[(L.season == "26") & L.gm.notna() & L.team.notna()].copy()
    T["ev"] = T.pw.astype(float) * T.B.astype(float) - 1
    T["evb"] = T.pb.astype(float) * T.B.astype(float) - 1
    nvar = 0
    for app in ("underdog", "sleeper", "fliff"):
        A = T[T.app == app]
        if app == "underdog": A = A[~A.is_alt.fillna(False).astype(bool)]
        for rank in ("ev", "evb"):
            X = A[A[rank] > 0].sort_values(rank, ascending=False).drop_duplicates(["d", "nk"])
            safe = X[(X.B <= 1.95) & (X.side == "U")].groupby("d").head(15)
            high = X[X.B >= 2.2].groupby("d").head(5)
            allhigh = X[X.B >= 2.2].groupby("d").head(15)
            over = X[(X.side == "O") & (X.B <= 2.2)].groupby("d").head(5)
            und = X[X.side == "U"].groupby("d").head(15)
            for mix, anchor, base in (("all_safe_under", None, safe), ("high1+safe", high, safe), ("over1+under", over, und), ("all_under", None, und), ("all_high", None, allhigh)):
                if not len(base): continue
                bd = {str(d): list(g.itertuples()) for d, g in base.groupby("d")}
                ad = {str(d): list(g.itertuples()) for d, g in anchor.groupby("d")} if anchor is not None else {}
                for s, k in structures(app):
                    if k > 4: continue
                    daily = []
                    for seed in range(20):
                        rng = np.random.default_rng(seed); dd = {}
                        for d, g in bd.items():
                            lg = [g[i] for i in rng.permutation(len(g))]
                            if anchor is None:
                                sl = day_slips(lg, k, maxn=5)
                            else:
                                sl, used = [], set()
                                for h in ad.get(d, []):
                                    if h.nk in used: continue
                                    one, gs, ts, ps = [h], {h.gm}, {h.team}, {h.nk}
                                    for c in lg:
                                        if len(one) == k: break
                                        if c.nk in used or c.nk in ps or c.gm in gs or c.team in ts: continue
                                        one.append(c); gs.add(c.gm); ts.add(c.team); ps.add(c.nk)
                                    if len(one) == k: sl.append(one); used |= ps
                            v = [settle(app, s, z) for z in sl]; v = [x for x in v if x == x]
                            if v: dd[d] = v
                        daily.append(dd)
                    r = risk(app, daily, sorted(bd))
                    nvar += 1
                    if r:
                        emit("mix", app=app, rank=rank, mix=mix, structure=s, k=k, **r)
                        print("mix", app, rank, mix, s, k, json.dumps(clean(r)))
    emit("mix_variants", n=nvar)

def save():
    with conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_mkt9_out (section text, data jsonb)")
        secs = sorted({s for s, _ in OUT})
        c.execute("DELETE FROM nba_research.x2_mkt9_out WHERE section = ANY(%s)", (secs,))
        with c.cursor() as cur, cur.copy("COPY nba_research.x2_mkt9_out (section, data) FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
    log("saved", len(OUT))

def guard(name, f):
    try:
        out = f()
        log(name, "done"); save()
        return out
    except Exception as e:
        import traceback; traceback.print_exc(); emit("error", section=name, err=str(e)[:300]); save()

def main():
    L = prep(load())
    log("legs", len(L), L.app.value_counts().to_dict())
    emit("legs", n=len(L), by=L.groupby(["app", "season"]).size().reset_index().values.tolist())
    guard("injury", lambda: injury_section(L))
    guard("ladder", lambda: ladder_section(L))
    guard("combo", lambda: combo_section(L))
    guard("dd", dd_section)
    guard("mix", lambda: mix_section(L))
    g = guard("grid", lambda: grid_section(L))
    if g: guard("slips", lambda: slips_section(L, g[0], g[1]))

if __name__ == "__main__":
    main()
