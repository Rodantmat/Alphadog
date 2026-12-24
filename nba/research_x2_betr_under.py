#!/usr/bin/env python3
"""X2 Betr regular-line UNDER band: strict dev / validation / single final test (research only).
STAGE=dev   scores 2025-26 up to 2026-01-31 only; anatomy + rule grid.
STAGE=val   scores 2026-02-01..2026-06-30; the pre-written candidates.
STAGE=test  scores 2026-27; chosen rule + original, once; slips for all three periods.
Scoring = research_x2_final.py (imported, unchanged) with the stored monthly walk-forward params in x2_final_out.
Writes only nba_research.x2_betr_under_legs and nba_research.x2_betr_under_out."""
import os, sys, io, json, math, time
import numpy as np, pandas as pd
from scipy.special import expit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as F
import research_x2_pricing as PR

STAGE = os.environ.get("STAGE", "dev")
LEGT = "nba_research.x2_betr_under_legs"; OUTT = "nba_research.x2_betr_under_out"
PERIOD = {"dev": ("2025-10-01", "2026-01-31"), "val": ("2026-02-01", "2026-06-30"), "test": ("2026-10-01", "2026-12-31")}
BE_STD = 6 ** (-1 / 3); BE_RED = 5.5 ** (-1 / 3)
T0 = time.time(); OUT = []
def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (float, np.floating)): return None if v != v else round(float(v), 4)
    if isinstance(v, np.bool_): return bool(v)
    return v
def emit(sec, rows, show=True):
    for r in rows:
        r = {k: clean(v) for k, v in r.items()}
        OUT.append((STAGE, sec, len(OUT), json.dumps(r)))
        if show: print("R|" + sec + "|" + "|".join(f"{k}={v}" for k, v in r.items()), flush=True)

# ------------------------------------------------------------------ scoring (same code path as the final-HP study)
def medians(B, rows):
    """calibrated baseline median, mean and sd for Betr rows (d, pid, bp)."""
    pc = {p: i for i, p in enumerate(B["props"])}
    bt = pd.MultiIndex.from_arrays([B["t"].d.values, B["t"].pid.values.astype(float)])
    bi = bt.get_indexer(pd.MultiIndex.from_arrays([rows.d.values, rows.pid.values.astype(float)]))
    pi = rows.bp.map(pc).values.astype(float)
    ok = (bi >= 0) & np.isfinite(pi); n = len(rows)
    mu = np.full(n, np.nan); phi = np.full(n, np.nan); exp_min = np.full(n, np.nan)
    pii = np.where(np.isfinite(pi), pi, 0).astype(int)
    mu[ok] = B["mean"][bi[ok], pii[ok]]; phi[ok] = B["phi"][bi[ok], pii[ok]]
    exp_min[bi >= 0] = B["t"].exp_min.values[bi[bi >= 0]]
    ok &= np.isfinite(mu) & np.isfinite(phi)
    isg = np.array([d == "gamma" for d in B["dist"]])[pii]
    G = np.tile(np.linspace(0, 1, 51), (n, 1))
    cg = {k: (v.mu_from.values.astype(float), F.parse_arr(v.g, 51)) for k, v in B["cal"].groupby(["prop_id", "month"])}
    months = rows.d.str[:7].values; hidx = np.flatnonzero(ok)
    for (p, m), ix in pd.DataFrame({"p": pii[ok], "m": months[ok]}).groupby(["p", "m"]).indices.items():
        if (p, m) not in cg: continue
        fr, maps = cg[(p, m)]; r = hidx[ix]
        G[r] = maps[np.clip(np.searchsorted(fr, mu[r], side="right") - 1, 0, len(fr) - 1)]
    med = np.full(n, np.nan)
    if ok.any():
        r = np.flatnonzero(ok); lo = np.zeros(len(r)); hi = np.full(len(r), 150.)
        for _ in range(9):                      # smallest integer k with P(X > k) <= .5
            mid = np.floor((lo + hi) / 2)
            over = F.pover(isg[r], mu[r], phi[r], mid + .5, G[r]) > .5
            lo = np.where(over, mid + 1, lo); hi = np.where(over, hi, mid)
        med[r] = hi
    return med, mu, np.sqrt(np.maximum(mu, .05) * np.maximum(phi, 1.02)), exp_min

def score(c, lo, hi):
    dates = F.q(c, f"SELECT DISTINCT game_date d FROM {F.LEGS} WHERE game_date BETWEEN '{lo}' AND '{hi}' AND app='betr' ORDER BY 1").d.tolist()
    months = sorted({d[:7] for d in dates}); out = []
    for m in months:
        md = [d for d in dates if d[:7] == m]
        where = f"game_date BETWEEN '{md[0]}' AND '{md[-1]}'"
        with c.cursor() as cur:
            cur.execute(f"SELECT data FROM nba_research.x2_final_out WHERE section='params' AND data->>'month'=%s", (m,))
            r = cur.fetchone()
        if r is None: log("NO PARAMS", m); continue
        P = r[0]
        B = F.load_base(c, where)
        L = F.build(F.load_legs(c, where), B, P["phid"])
        hp, be, sc = F.final_of(L, F.deser(P["c"]), F.deser(P["r"]), P["design"])
        L["hp"] = hp
        o = L.side.values == "O"
        pm = expit(L.xm.values.astype(float)); L["p_mktonly"] = np.where(L["at"].values == 3, np.nan, np.where(o, pm, 1 - pm))
        pb = expit(L.xa.values.astype(float)); L["p_base"] = np.where(L.has.values, np.where(o, pb, 1 - pb), np.nan)
        # other apps' MAIN lines for the same player-prop-day
        k = ["d", "nk", "prop"]
        main = L[L.ltype.isin(["regular", "higher", "lower"])]
        X = L[(L.app == "betr") & (L.ltype == "regular")].copy()
        for a, col in (("prizepicks", "pp_line"), ("underdog", "ud_line"), ("sleeper", "sl_line"), ("fliff", "fl_line"), ("pick6", "p6_line")):
            g = main[main.app == a].drop_duplicates(k + ["line"]).groupby(k).line.median().rename(col).reset_index()
            X = X.merge(g, on=k, how="left")
        T = pd.DataFrame({"d": L.d, "nk": L.nk, "prop": L["prop"], "line": L.line, "po": np.where(o, L.p_mkt, 1 - L.p_mkt)})
        pl = T[np.isfinite(T.po.astype(float))].groupby(k + ["line"]).po.mean().reset_index()
        pl["dist"] = (pl.po - .5).abs().round(6)
        anc = pl.sort_values(k + ["dist", "line"], kind="stable").drop_duplicates(k)
        X = X.merge(anc[k + ["line"]].rename(columns={"line": "sharp_line"}), on=k, how="left")
        # context columns
        E = F.q(c, f"SELECT game_date d, name_key nk, prop, line, side, team, game_id::text gid, stat_actual, void, mins_to_tip, snapshot_ts "
                   f"FROM {F.LEGS} WHERE {where} AND app='betr' AND line_type='regular' AND playable")
        E = E.drop_duplicates(["d", "nk", "prop", "line", "side"])
        X = X.merge(E, on=["d", "nk", "prop", "line", "side"], how="left")
        med, mu, sd, exm = medians(B, X)
        X["med"] = med; X["mu"] = mu; X["sd"] = sd; X["exp_min"] = exm
        ng = X.groupby("d").gid.nunique(); X["n_games"] = X.d.map(ng)
        X["atype"] = X["at"].astype(int)
        out.append(X[["d", "nk", "pid", "team", "gid", "prop", "line", "side", "won", "void", "stat_actual", "hp", "p_mktonly", "p_base", "atype",
                      "exp_min", "med", "mu", "sd", "pp_line", "ud_line", "sl_line", "fl_line", "p6_line", "sharp_line", "n_games", "mins_to_tip", "snapshot_ts"]])
        log("scored", m, "betr regular legs", len(out[-1]))
    return pd.concat(out, ignore_index=True)

COLS = ("d date, nk text, pid int, team text, gid text, prop text, line real, side text, won real, void text, stat_actual real, hp real, p_mktonly real, "
        "p_base real, atype int, exp_min real, med real, mu real, sd real, pp_line real, ud_line real, sl_line real, fl_line real, p6_line real, "
        "sharp_line real, n_games int, mins_to_tip real, snapshot_ts text")

def store(c, X, lo, hi):
    with c.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {LEGT} ({COLS})")
        cur.execute(f"DELETE FROM {LEGT} WHERE d BETWEEN %s AND %s", (lo, hi))
        names = ",".join(x.split()[0] for x in COLS.split(", "))
        Y = X.copy(); Y["pid"] = Y.pid.astype("Int64"); Y["n_games"] = Y.n_games.astype("Int64")
        with cur.copy(f"COPY {LEGT} ({names}) FROM STDIN (FORMAT csv)") as cp:
            cp.write(Y[names.split(",")].to_csv(index=False, header=False))
        cur.execute(f"SELECT pg_total_relation_size('{LEGT}')/1048576"); log("legs table MB", cur.fetchone()[0])

def load(c, lo, hi):
    X = F.q(c, f"SELECT * FROM {LEGT} WHERE d BETWEEN '{lo}' AND '{hi}' ORDER BY d, nk, prop, line, side")
    X["y"] = pd.to_numeric(X.won, errors="coerce")
    cons = X[["pp_line", "ud_line"]].astype(float).median(axis=1)
    X["cline"] = cons
    X["gap_c"] = X.line - cons
    X["gap_pp"] = X.line - X.pp_line; X["gap_ud"] = X.line - X.ud_line; X["gap_sh"] = X.line - X.sharp_line
    X["gap_med"] = X.line - X.med; X["z_base"] = (X.line - X.mu) / X.sd
    X["shop"] = X.gap_c / X.sd
    g = X.groupby(["d", "prop", "side"]).hp
    X["hp_zprop"] = (X.hp - g.transform("mean")) / g.transform("std").replace(0, np.nan)
    X["period"] = X["prop"].str.contains("_q1|_h1|1h_", regex=True)
    X["month"] = X.d.str[:7]
    first = {"2025": "2025-10-21", "2026": "2026-10-20"}
    season_start = np.where(X.d < "2026-07-01", pd.Timestamp(first["2025"]), pd.Timestamp(first["2026"]))
    X["day_in"] = (pd.to_datetime(X.d) - pd.to_datetime(season_start)).dt.days
    return X

# ------------------------------------------------------------------ rules
def R(name, key="hp", n=5, f=None, cap_game=None, cap_team=None):
    return dict(name=name, key=key, n=n, f=f, cap_game=cap_game, cap_team=cap_team)

def ranked(X, rule, side="U"):
    S = X[(X.side == side) & np.isfinite(X.hp)]
    if rule["f"] is not None: S = S[rule["f"](S)]
    S = S[np.isfinite(S[rule["key"]])]
    S = S.sort_values(["d", rule["key"], "hp", "nk", "line"], ascending=[True, False, False, True, True], kind="stable")
    S = S.drop_duplicates(["d", "nk"])
    if rule["cap_game"]: S = S[S.groupby(["d", "gid"]).cumcount() < rule["cap_game"]]
    if rule["cap_team"]: S = S[S.groupby(["d", "team"]).cumcount() < rule["cap_team"]]
    return S

def pick(X, rule, side="U"):
    S = ranked(X, rule, side); return S[S.groupby("d").cumcount() < rule["n"]]

RNG = np.random.default_rng(20261224)
def boot(S, ret, n=4000):
    g = pd.DataFrame(dict(d=S.d.values, r=ret)).groupby("d").r.agg(["sum", "size"])
    s = g["sum"].values; k = g["size"].values
    ix = RNG.integers(0, len(s), (n, len(s))); v = s[ix].sum(1) / k[ix].sum(1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975)), float(v.std())

def stat(S, extra, ci=True, days_all=None):
    G = S[S.y.notna()]
    d = dict(extra, n=len(G), days=G.d.nunique(), per_day=len(S) / max(days_all or S.d.nunique(), 1), void_share=1 - len(G) / max(len(S), 1))
    if not len(G): return d
    ret = G.y.values / BE_STD - 1
    d.update(hit=G.y.mean(), roi_pct=100 * ret.mean(), roi_red_pct=100 * (G.y.mean() / BE_RED - 1))
    if ci and G.d.nunique() > 5:
        lo, hi, sd = boot(G, ret); d.update(lo=100 * lo, hi=100 * hi, boot_sd=100 * sd)
    return d

def stability(S, extra):
    G = S[S.y.notna()].assign(ret=lambda t: t.y / BE_STD - 1)
    day = G.groupby("d").ret.sum().sort_values(ascending=False)
    out = dict(extra)
    for k in (3, 5):
        H = G[~G.d.isin(day.index[:k])]; out[f"roi_wo_best{k}"] = 100 * H.ret.mean()
    out["months"] = " ".join(f"{m}:{len(t)}:{100*t.ret.mean():+.1f}" for m, t in G.groupby(G.d.str[:7]))
    return out

def controls(X, S, extra, reps=2000):
    """random Betr regular Unders on the same days (same count); random Under of the same prop and day."""
    U = X[(X.side == "U") & np.isfinite(X.hp)]
    obs = S[S.y.notna()]; o = obs.y.mean()
    out = []
    for label, keys in (("random_under_same_day", ["d"]), ("random_under_same_day_prop", ["d", "prop"])):
        pools = {k: v.y.dropna().values for k, v in U.groupby(keys)}
        cnt = obs.groupby(keys).size()
        sims = np.zeros(reps); tot = 0
        for k, m in cnt.items():
            kk = k if isinstance(k, tuple) else (k,)
            p = pools.get(kk if kk in pools else k)
            if p is None or not len(p): continue
            m = min(m, len(p))
            # without replacement: hypergeometric on the pool's wins
            w = int(p.sum()); sims += RNG.hypergeometric(w, len(p) - w, m, reps); tot += m
        sims /= max(tot, 1)
        out.append(dict(extra, control=label, hit=sims.mean(), roi_pct=100 * (sims.mean() / BE_STD - 1), p95_roi=100 * (np.quantile(sims, .95) / BE_STD - 1),
                        p_value=float((1 + (sims >= o).sum()) / (reps + 1))))
    return out

# ------------------------------------------------------------------ slips
def build_slips(X, rule, k, one_more=False):
    """disjoint slips from the rule's ranked list: <=max(1, n//k) a day, one leg per player a day, <=1 leg per game per slip, >=2 teams."""
    S = ranked(X, rule)
    over = ranked(X, R("o", n=1), side="O") if one_more else None
    OD = {d: t.to_dict("records") for d, t in over.groupby("d")} if one_more else {}
    slips = []
    for d, t in S.groupby("d", sort=True):
        pool = t.to_dict("records"); used = set()
        for _ in range(max(1, rule["n"] // k)):
            legs = []; games = set()
            if one_more:
                o = next((r for r in OD.get(d, []) if r["nk"] not in used), None)
                if o is None: break
                legs.append(o); games.add(o["gid"])
            for r in pool:
                if len(legs) == k: break
                if r["nk"] in used or r["gid"] in games or any(r["nk"] == x["nk"] for x in legs): continue
                legs.append(r); games.add(r["gid"])
            if len(legs) < k or len({x["team"] for x in legs}) < 2: break
            used |= {x["nk"] for x in legs}; slips.append((d, legs))
    return slips

def price(slips, structure, mode):
    out = []
    for d, legs in slips:
        L = [dict(side="less" if x["side"] == "U" else "more", player=x["nk"], game_id=x["gid"], team=x["team"]) for x in legs]
        res = ["void" if (x["y"] != x["y"]) else ("hit" if x["y"] == 1 else "miss") for x in legs]
        out.append((d, PR.slip_payout("betr", structure, L, res, mode)))
    return out

def slip_stats(res, days_all, extra, stake=2.0):
    if not res: return dict(extra, slips=0)
    T = pd.DataFrame(res, columns=["d", "m"]); T["net"] = stake * (T.m - 1); T["win"] = T.m > 1
    day = T.groupby("d").agg(net=("net", "sum"), win=("win", "max")).reindex(days_all)
    played = day.net.notna(); net = day.net.fillna(0).values
    def run(flags):
        best = cur = 0
        for f in flags:
            cur = cur + 1 if f else 0; best = max(best, cur)
        return best
    eq = np.concatenate([[0], np.cumsum(net)])
    return dict(extra, slips=len(T), per_day=len(T) / len(days_all), days_played=int(played.sum()), roi_pct=100 * T.net.sum() / (stake * len(T)), net_usd=T.net.sum(),
                losing_days=int((net < 0).sum()), losing_streak=run([n < 0 for n in net[played.values]]), max_dd_usd=float((np.maximum.accumulate(eq) - eq).max()),
                drought_days=run([not bool(w) for w in day.win.fillna(False).values[played.values]]), slip_cash_pct=100 * (T.m > 0).mean())

def slips_table(X, rules, period):
    days = sorted(X.d.unique())
    for rule in rules:
        for one_more in (False, True):
            for k in (2, 3, 4, 5, 6):
                s = build_slips(X, rule, k, one_more)
                for structure in ("perfect", "dynamic"):
                    for table, mode in (("standard", "central"), ("reduced", "conservative")):
                        if one_more and table == "reduced": continue
                        emit("slips", [slip_stats(price(s, structure, mode), days,
                             dict(period=period, rule=rule["name"], variant="one_more" if one_more else "all_under", k=k, structure=structure, table=table))], show=False)
                        r = json.loads(OUT[-1][3])
                        print("S|" + "|".join(str(r.get(x, "")) for x in ("period", "rule", "variant", "k", "structure", "table", "slips", "per_day", "roi_pct", "net_usd",
                              "days_played", "losing_days", "losing_streak", "max_dd_usd", "drought_days")), flush=True)

# ------------------------------------------------------------------ anatomy (development only)
def cut(s, edges, labels): return pd.cut(s, edges, labels=labels, right=True).astype(object).where(s.notna(), "none")

def anatomy(X):
    U = X[(X.side == "U") & np.isfinite(X.hp)].copy()
    ORIG = R("orig_top5")
    T5 = pick(X, ORIG); T15 = pick(X, R("top15", n=15))
    sets = (("all_unders", U), ("top5", T5), ("top15", T15))
    for name, S in sets:
        S = S.copy()
        S["b_min"] = cut(S.exp_min, [-1, 20, 26, 30, 34, 99], ["<=20", "20-26", "26-30", "30-34", "34+"])
        S["b_med"] = cut(S.gap_med, [-999, -.75, .25, .75, 1.75, 999], ["line<=med-1", "line~med", "line=med+.5", "med+1..1.5", "med+2+"])
        S["b_z"] = cut(S.z_base, [-99, -.25, 0, .15, .3, .5, 99], ["<-.25", "-.25..0", "0..15", ".15..3", ".3..5", ".5+"])
        for col, gc in (("b_vs_cons", "gap_c"), ("b_vs_pp", "gap_pp"), ("b_vs_ud", "gap_ud"), ("b_vs_sharp", "gap_sh")):
            S[col] = cut(S[gc], [-999, -.01, .01, .51, 999], ["betr_lower", "same", "betr_+0.5", "betr_+1+"])
        S["b_priced"] = S.atype.map({0: "priced", 1: "ladder", 2: "consensus", 3: "none"})
        S["b_daysin"] = cut(S.day_in, [-1, 45, 60, 75, 90, 999], ["<=45", "46-60", "61-75", "76-90", "90+"])
        S["b_slate"] = cut(S.n_games, [0, 4, 7, 9, 99], ["<=4", "5-7", "8-9", "10+"])
        S["b_mtt"] = cut(S.mins_to_tip, [-9999, 60, 180, 300, 480, 9999], ["<=1h", "1-3h", "3-5h", "5-8h", "8h+"])
        S["b_period"] = np.where(S.period, "1h/1q", "full")
        dims = ["prop", "b_period", "b_min", "b_med", "b_z", "b_vs_cons", "b_vs_pp", "b_vs_ud", "b_vs_sharp", "b_priced", "b_daysin", "b_slate", "b_mtt"]
        for dim in dims:
            G = S[S.y.notna()]
            for v, t in G.groupby(dim):
                if len(t) < 8: continue
                emit("anat_" + dim, [dict(set=name, v=str(v), n=len(t), share=len(t) / len(G), hit=t.y.mean(), roi_pct=100 * (t.y.mean() / BE_STD - 1))], show=name != "top15")
    # is Betr simply posting higher lines? (one row per Betr player-prop-day line, Under side)
    for gc in ("gap_pp", "gap_ud", "gap_sh", "gap_c"):
        for name, S in (("all", U), ("top5", T5)):
            g = S[gc].dropna()
            emit("line_gap", [dict(vs=gc, set=name, compared=len(g), cover=len(g) / len(S), mean_gap=g.mean(), betr_higher=(g > .01).mean(), same=(g.abs() <= .01).mean(), betr_lower=(g < -.01).mean(),
                                   mean_gap_sd=(S[gc] / S.sd).mean())])
    # decomposition: the SAME picks graded at the other line
    for gl in ("cline", "pp_line", "ud_line", "sharp_line"):
        for name, S in (("top5", T5), ("top15", T15), ("all_unders", U)):
            G = S[S.y.notna() & S[gl].notna() & S.stat_actual.notna()]
            G = G[G.stat_actual != G[gl]]
            alt = (G.stat_actual < G[gl]).astype(float)
            emit("same_picks_other_line", [dict(line=gl, set=name, n=len(G), hit_at_betr=G.y.mean(), hit_at_other=alt.mean(), shopping_pts=100 * (G.y.mean() - alt.mean()),
                                                roi_betr_pct=100 * (G.y.mean() / BE_STD - 1), roi_other_pct=100 * (alt.mean() / BE_STD - 1))])
    # pure line shopping, no projection
    emit("pure_shop", [stat(U[U.gap_c >= .5], dict(set="all Unders betr>=cons+0.5"), days_all=X.d.nunique())])
    emit("pure_shop", [stat(U[U.gap_c >= 1], dict(set="all Unders betr>=cons+1"), days_all=X.d.nunique())])
    emit("pure_shop", [stat(U[U.gap_c.abs() < .01], dict(set="all Unders betr==cons"), days_all=X.d.nunique())])
    emit("pure_shop", [stat(pick(X, R("s", key="shop", f=lambda s: s.gap_c > 0)), dict(set="top5 by (betr-cons)/sd"), days_all=X.d.nunique())])
    # inside the picks: model on equal lines vs softer lines
    for label, m in (("picks betr>cons", T5.gap_c > .01), ("picks betr==cons", T5.gap_c.abs() <= .01), ("picks betr<cons", T5.gap_c < -.01), ("picks no other line", T5.gap_c.isna())):
        emit("picks_split", [stat(T5[m], dict(set=label), days_all=X.d.nunique())])
    emit("picks_split", [stat(pick(X, R("e", f=lambda s: s.gap_c.abs() <= .01)), dict(set="top5 ranked only among equal lines"), days_all=X.d.nunique())])
    emit("picks_split", [stat(pick(X, R("g", f=lambda s: s.gap_c > .01)), dict(set="top5 ranked only among softer lines"), days_all=X.d.nunique())])

# ------------------------------------------------------------------ rule grid (development only)
def grid():
    G = [R("orig_top5")]
    G += [R(f"top{n}", n=n) for n in (1, 2, 3, 7, 10, 12, 15)]
    G += [R(f"hp>={t}_cap{n}", n=n, f=lambda s, t=t: s.hp >= t) for t in (.55, .57, .58, .59, .60) for n in (5, 10, 15)]
    for n in (3, 5, 7, 10, 15):
        G += [R(f"ge_cons_top{n}", n=n, f=lambda s: s.gap_c >= -.01), R(f"gt_cons_top{n}", n=n, f=lambda s: s.gap_c > .01),
              R(f"not_below_cons_top{n}", n=n, f=lambda s: ~(s.gap_c < -.01)),
              R(f"agree_top{n}", n=n, f=lambda s: (s.p_base >= BE_STD) & (s.p_mktonly >= .5)),
              R(f"zprop_top{n}", key="hp_zprop", n=n), R(f"shop_top{n}", key="shop", n=n, f=lambda s: (s.gap_c > 0) & (s.hp >= .5)),
              R(f"min26_top{n}", n=n, f=lambda s: s.exp_min >= 26), R(f"full_game_top{n}", n=n, f=lambda s: ~s.period),
              R(f"game1_top{n}", n=n, cap_game=1), R(f"team1_top{n}", n=n, cap_team=1), R(f"game2_top{n}", n=n, cap_game=2),
              R(f"mktonly_top{n}", key="p_mktonly", n=n), R(f"baseonly_top{n}", key="p_base", n=n)]
    return G

# ------------------------------------------------------------------ PRE-WRITTEN CANDIDATES (filled after STAGE=dev, committed before STAGE=val)
ORIG = R("orig_top5")
_agree = lambda s: (s.p_base >= BE_STD) & (s.p_mktonly >= .5)
CANDS = [R("C1_agree_top5", f=_agree), R("C2_agree_top15", n=15, f=_agree), R("C3_top3", n=3),
         R("C4_ge_cons_top5", f=lambda s: s.gap_c >= -.01), R("C5_min26_top10", n=10, f=lambda s: s.exp_min >= 26)]
CHOSEN = {c["name"]: c for c in CANDS + [ORIG]}.get(os.environ.get("CHOSEN", ""))

def evaluate(X, rules, period):
    days = X.d.nunique()
    for r in rules:
        S = pick(X, r)
        emit("eval", [stat(S, dict(period=period, rule=r["name"]), days_all=days)])
        emit("stab", [stability(S, dict(period=period, rule=r["name"]))])
        emit("ctl", controls(X, S, dict(period=period, rule=r["name"])))
    for r in (R("market_only_top5", key="p_mktonly"), R("baseline_only_top5", key="p_base")):
        S = pick(X, r); emit("eval", [stat(S, dict(period=period, rule=r["name"]), days_all=days)])
    emit("eval", [stat(X[(X.side == "U") & np.isfinite(X.hp)], dict(period=period, rule="all_unders"), days_all=days)])
    # the study's own definition of the original rule (voids removed before ranking)
    emit("eval", [stat(pick(X[X.y.notna()], ORIG), dict(period=period, rule="orig_top5_voids_dropped_first"), days_all=days)])

def capture(X, period):
    S = pick(X, ORIG)
    q = lambda s: f"p10={s.quantile(.1):.0f} p50={s.quantile(.5):.0f} p90={s.quantile(.9):.0f}"
    emit("capture", [dict(period=period, picks_mins_to_tip=q(S.mins_to_tip.dropna()), all_mins_to_tip=q(X.mins_to_tip.dropna()),
                          snapshot_utc_hour=str(pd.to_datetime(X.snapshot_ts, utc=True, format="mixed").dt.hour.value_counts().head(4).to_dict()),
                          games_per_day=X.groupby("d").gid.nunique().median(), pp_cover=S.pp_line.notna().mean(), ud_cover=S.ud_line.notna().mean(), sharp_cover=S.sharp_line.notna().mean())])

def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "16")) * 60)
    c = F.conn()
    lo, hi = PERIOD[STAGE]
    if os.environ.get("RESCORE", "1") == "1":
        store(c, score(c, lo, hi), lo, hi)
    X = load(c, lo, hi); days = X.d.nunique()
    log("period", STAGE, "days", days, "first", X.d.min(), "last", X.d.max(), "rows", len(X))
    if STAGE == "dev":
        anatomy(X)
        for r in grid():
            S = pick(X, r); d = stat(S, dict(rule=r["name"]), ci=False, days_all=days)
            G = S[S.y.notna()]
            d["months"] = " ".join(f"{100*(t.y.mean()/BE_STD-1):+.0f}" for _, t in G.groupby("month"))
            emit("grid", [d])
        S = pick(X, ORIG); emit("eval", [stat(S, dict(period="dev", rule="orig_top5"), days_all=days)])
        emit("eval", [stat(pick(X[X.y.notna()], ORIG), dict(period="dev", rule="orig_top5_voids_dropped_first"), days_all=days)])
        capture(X, "dev")
    elif STAGE == "val":
        evaluate(X, [ORIG] + CANDS, "val")
        evaluate(load(c, *PERIOD["dev"]), [ORIG] + CANDS, "dev")
    else:
        assert CHOSEN is not None, "choice must be committed before the final test"
        rules = [ORIG] + ([CHOSEN] if CHOSEN["name"] != ORIG["name"] else [])
        evaluate(X, rules, "test"); capture(X, "test")
        P = {"test": X, "dev": load(c, *PERIOD["dev"]), "val": load(c, *PERIOD["val"])}
        A = pd.concat([P["val"], P["test"]])
        for name, Y in (("val", P["val"]), ("val+test", A), ("all", pd.concat([P["dev"], A]))):
            if name != "val":
                for r in rules: emit("pooled", [stat(pick(Y, r), dict(period=name, rule=r["name"]), days_all=Y.d.nunique())])
        for name in ("dev", "val", "test"): slips_table(P[name], rules, name)
    with c.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {OUTT} (stage text, section text, row_no int, data jsonb)")
        cur.execute(f"DELETE FROM {OUTT} WHERE stage=%s", (STAGE,))
        with cur.copy(f"COPY {OUTT} FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
    log("done, rows", len(OUT))

if __name__ == "__main__":
    main()
