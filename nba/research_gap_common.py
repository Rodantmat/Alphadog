#!/usr/bin/env python3
"""Shared helpers for the GAP-AUDIT executor scripts research_gap_*.py (READ-ONLY on production; writes only nba_research.x_gap_* tables).
Pool-method slip evaluator (as-of qualification) = proxy of the builder primary, NOT builder v3.7 itself (documented deviation)."""
import os, re, math, json, datetime as dt, collections
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
S26 = D("2026-07-01")
MK = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
      "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
      "reb_ast": "player_rebounds_assists", "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals",
      "turnovers": "player_turnovers"}
MK_INV = {v: k for k, v in MK.items()}
SQL_NORM = "lower(regexp_replace(player,'[^A-Za-z]','','g'))"
def in_reg(d): return (D("2025-11-01") <= d <= D("2026-04-12")) or (D("2026-10-20") <= d <= D("2026-12-21"))
def season(d): return "26/27" if d >= S26 else ("25/26" if d >= D("2025-07-01") else "24/25")
def conn():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0"); return c
def q(c, sql, params=None):
    cur = c.execute(sql, params); cols = [x.name for x in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)
    for col in df.columns:
        if df[col].dtype == object and len(df) and df[col].map(lambda v: type(v).__name__ == "Decimal").any(): df[col] = df[col].astype(float)
    return df
def P(*a): print(*a, flush=True)

def load_legs(c, app="underdog", lts=("regular", "lower_payout"), flags=True, since="2025-11-01"):
    sql = """select d, pid, prop, line, side, lt, hre, hd, mult, won from (
      select game_date d, replace(player_id,'nba_','') pid, prop, line::float line, side, line_type lt, hit_rate_est hre, hit_rate_d hd, mult::float mult, won
        from nba_research.legs_graded where app=%s and game_date>=%s and won is not null and hit_rate_est is not null
      union all
      select game_date, replace(player_id,'nba_',''), prop, line::float, side, line_type, hit_rate_est, hit_rate_d, mult::float, won
        from nba_research.legs_graded_live where app=%s and game_date>=%s and coalesce(voided,false)=false and coalesce(is_playoff,false)=false
          and won is not null and hit_rate_est is not null and game_date>(select max(game_date) from nba_research.legs_graded)) z"""
    L = q(c, sql, (app, since, app, since))
    L["d"] = pd.to_datetime(L["d"]).dt.date
    L = L[L["d"].map(in_reg) & L["lt"].isin(lts)].drop_duplicates(["d", "pid", "prop", "line", "side", "lt"]).reset_index(drop=True)
    nm = q(c, "select player_id pid, norm_name pn from nba_ref.player_name_map").drop_duplicates("pid")
    L = L.merge(nm, on="pid", how="left")
    L["mm"] = L["mult"] / 1.7857 if app == "underdog" else 1.0
    L["mm"] = L["mm"].fillna(1.0)
    L["won"] = L["won"].astype(float)
    L["v"] = L["won"] * L["mm"]
    L["season"] = L["d"].map(season)
    L["unplace"] = False
    if flags and app == "underdog":
        F = q(c, f"select game_date d, {SQL_NORM} pn, base_market bm, line::float line, bool_or(coalesce(prediction_market,false) or coalesce(hide,false)) bad from nba_market.ud_line_flags group by 1,2,3,4")
        F["d"] = pd.to_datetime(F["d"]).dt.date; F["prop"] = F["bm"].map(MK_INV)
        F = F[F["bad"] & F["prop"].notna()][["d", "pn", "prop", "line"]].drop_duplicates(); F["unplace"] = True
        L = L.drop(columns=["unplace"]).merge(F, on=["d", "pn", "prop", "line"], how="left"); L["unplace"] = L["unplace"].fillna(False).astype(bool)
        L = L[~L["unplace"]].reset_index(drop=True)   # placeable-only BEFORE ranking
    L["rk"] = L.groupby(["d", "side", "prop", "lt"])["hre"].rank(ascending=False, method="first")
    return L

def team_map(c):
    t = q(c, "select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_','') pid, game_date d, team_id team from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2")
    t["d"] = pd.to_datetime(t["d"]).dt.date
    return {(a, b): cc for a, b, cc in zip(t.pid, t.d, t.team)}

# ---------- scores ----------
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def brier(p, y): return (np.asarray(p, float) - np.asarray(y, float)) ** 2

# ---------- day-block bootstrap ----------
def day_boot(days, x, w=None, B=3000, size=5, seed=1):
    """ratio estimator sum(x)/sum(w) (w default count) over day blocks. returns dict mean,p5,p95,pgt0 (share of boot<=0)"""
    df = pd.DataFrame({"d": list(days), "x": np.asarray(x, float), "w": 1.0 if w is None else np.asarray(w, float)})
    g = df.groupby("d").agg(x=("x", "sum"), w=("w", "sum")).sort_index()
    X, W = g["x"].values, g["w"].values; nb = int(math.ceil(len(X) / size))
    BX = np.array([X[i * size:(i + 1) * size].sum() for i in range(nb)]); BW = np.array([W[i * size:(i + 1) * size].sum() for i in range(nb)])
    rng = np.random.default_rng(seed); idx = rng.integers(0, nb, (B, nb))
    r = BX[idx].sum(1) / np.maximum(BW[idx].sum(1), 1e-12)
    return dict(mean=float(X.sum() / max(W.sum(), 1e-12)), p5=float(np.percentile(r, 5)), p95=float(np.percentile(r, 95)), p_le0=float((r <= 0).mean()), ndays=len(X))
def paired_boot_series(days, delta, B=3000, size=5, seed=1):
    """bootstrap of mean per-day delta (days, delta aligned); returns boot draws too for RC."""
    g = pd.Series(np.asarray(delta, float), index=list(days)).groupby(level=0).sum().sort_index(); X = g.values
    nb = int(math.ceil(len(X) / size)); BX = np.array([X[i * size:(i + 1) * size].sum() for i in range(nb)]); BN = np.array([len(X[i * size:(i + 1) * size]) for i in range(nb)])
    rng = np.random.default_rng(seed); idx = rng.integers(0, nb, (B, nb))
    return BX[idx].sum(1) / BN[idx].sum(1)

def permute_within(df, col, by=("d", "prop"), seed=0):
    rng = np.random.default_rng(seed); out = df[col].values.copy()
    for _, ix in df.groupby(list(by)).indices.items():
        out[ix] = rng.permutation(out[ix])
    return out

# ---------- as-of qualification (pool-method proxy of builder primary) ----------
def asof_qual(L, RK=5, T=0.55, k=150, min_n=30, valcol="v"):
    """flag legs whose (side,prop,lt,rank<=RK) cell, EB-shrunk using strictly earlier days only, has value >= T."""
    L2 = L.sort_values("d", kind="stable"); qual = pd.Series(False, index=L2.index)
    S = collections.defaultdict(lambda: [0.0, 0]); G = collections.defaultdict(lambda: [0.0, 0])
    for d, g in L2.groupby("d", sort=True):
        sub = g[g["rk"] <= RK]; hit = []
        for i, s, p, lt, rk, v in zip(sub.index, sub["side"], sub["prop"], sub["lt"], sub["rk"], sub[valcol]):
            a = S[(s, p, lt, int(rk))]; gg = G[(lt, int(rk))]
            if a[1] >= min_n and gg[1] > 0 and (a[0] + k * gg[0] / gg[1]) / (a[1] + k) >= T: hit.append(i)
        qual[hit] = True
        for s, p, lt, rk, v in zip(sub["side"], sub["prop"], sub["lt"], sub["rk"], sub[valcol]):
            a = S[(s, p, lt, int(rk))]; a[0] += v; a[1] += 1; gg = G[(lt, int(rk))]; gg[0] += v; gg[1] += 1
    return qual.reindex(L.index)

# ---------- slip evaluator ----------
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def pay(app, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if app == "prizepicks": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
UD_STRUCT = [(2, False), (3, True), (4, True), (5, True), (6, True)]
PP_STRUCT = [(2, False), (3, False), (4, False), (5, False), (6, False), (3, True), (4, True), (5, True), (6, True)]
def ns_for(app, n, flex):
    if app == "underdog": return 6 if (n == 4 and flex) else 3
    return 6 if (n == 5 and flex) else 3
def build_day_slips(day_legs, size, ns, cap=2, share=1, keycol="hre"):
    C = sorted(day_legs, key=lambda x: -x[keycol]); slips = []; pc = {}; sets = []
    for _ in range(ns):
        cur = []; ts = set(); ps = set()
        for c in C:
            if len(cur) == size: break
            if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= cap: continue
            if any(len((ps | {c["pid"]}) & u) > share for u in sets): continue
            cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
        if len(cur) < size: break
        sets.append(ps); slips.append(cur)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips
def run_slips(L, pool_mask, keycol, tmm, app="underdog", structs=None, cap=2, share=1):
    """L: legs df (needs d,pid,won,mm,hre,keycol); pool_mask boolean aligned to L. returns {struct: DataFrame(d,pnl,n)}"""
    structs = structs or (UD_STRUCT if app == "underdog" else PP_STRUCT)
    sub = L[pool_mask]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is None: continue
        byday[r.d].append(dict(pid=r.pid, won=r.won, mm=r.mm, hre=r.hre, team=t, **({keycol: getattr(r, keycol)} if keycol != "hre" else {})))
    out = {}
    for (n, flex) in structs:
        rows = []
        for d in sorted(byday):
            for s in build_day_slips(byday[d], n, ns_for(app, n, flex), cap, share, keycol): rows.append((d, pay(app, n, flex, s) - 1.0))
        out[(n, flex)] = pd.DataFrame(rows, columns=["d", "pnl"])
    return out
def summarize(res):
    """res: DataFrame(d,pnl) one row per slip -> dict of metrics"""
    if len(res) < 20: return dict(n=len(res))
    g = res.groupby("d")["pnl"].agg(["sum", "count"]).sort_index(); x = g["sum"].values; n = g["count"].values
    s27 = np.array([d >= S26 for d in g.index]); roi = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(g), slips_day=float(n.mean()), roi=roi(np.ones(len(x), bool)), roi2526=roi(~s27), roi2627=roi(s27), losedays=100 * float((x < 0).mean()), lose_run=bst, maxdd=mdd, units=float(x.sum()))
def paired(res_base, res_var):
    """per-day paired delta units & base slips"""
    a = res_base.groupby("d")["pnl"].agg(["sum", "count"]); b = res_var.groupby("d")["pnl"].agg(["sum", "count"])
    j = a.join(b, how="outer", lsuffix="_b", rsuffix="_v").fillna(0.0).sort_index()
    return j
def paired_report(res_base, res_var, B=3000):
    j = paired(res_base, res_var); days = list(j.index); dlt = (j["sum_v"] - j["sum_b"]).values; nb = j["count_b"].values
    bs = day_boot(days, dlt, nb, B=B); s27 = np.array([d >= S26 for d in days]); ho = np.array([d >= D("2026-12-10") for d in days])
    r = lambda m: 100 * dlt[m].sum() / max(nb[m].sum(), 1e-9)
    return dict(dROI=100 * bs["mean"], p5=100 * bs["p5"], p95=100 * bs["p95"], d2526=r(~s27), d2627=r(s27), dhold=r(ho), slips_b=float(nb.sum()), slips_v=float(j["count_v"].sum()))

def save_table(c, name, df):
    t = f"nba_research.x_gap_{name}"
    c.execute(f"drop table if exists {t}")
    cols = ", ".join(f'"{k}" ' + ("double precision" if pd.api.types.is_float_dtype(df[k]) else ("bigint" if pd.api.types.is_integer_dtype(df[k]) else "text")) for k in df.columns)
    c.execute(f"create table {t} ({cols})")
    with c.cursor() as cur:
        with cur.copy(f"copy {t} from stdin") as cp:
            for row in df.itertuples(index=False): cp.write_row([None if (isinstance(v, float) and math.isnan(v)) else v for v in row])
    P(f"SAVED {t} rows={len(df)}")
def pr(df, title=None, floatfmt=3):
    if title: P("==", title)
    P(df.to_string(float_format=lambda v: f"{v:.{floatfmt}f}"))

def rc_family(M, NB, B=3000, size=5, seed=3):
    """White reality check. M: days x K per-day delta units; NB: days x K base slips per day for each column (same columns).
    obs dROI(%) per column, RC p of the best, deflated = obs - E[max centered bootstrap]."""
    M = M.sort_index().fillna(0.0); NB = NB.reindex(index=M.index, columns=M.columns).fillna(0.0)
    X = M.values; N = NB.values; n = len(X); nblk = int(math.ceil(n / size))
    obs = X.sum(0) / np.maximum(N.sum(0), 1e-9); Xc = X - (X.sum(0) / np.maximum(N.sum(0), 1e-9))[None, :] * N     # center so dROI=0 under null
    BX = np.array([Xc[i * size:(i + 1) * size].sum(0) for i in range(nblk)]); BN = np.array([N[i * size:(i + 1) * size].sum(0) for i in range(nblk)])
    rng = np.random.default_rng(seed); idx = rng.integers(0, nblk, (B, nblk))
    boot = BX[idx].sum(1) / np.maximum(BN[idx].sum(1), 1e-9)
    mx = boot.max(1); p = float((mx >= obs.max()).mean())
    return dict(obs=pd.Series(100 * obs, index=M.columns), p_rc=p, defl=pd.Series(100 * (obs - mx.mean()), index=M.columns), emax=100 * float(mx.mean()))
def delta_matrix(base_res, var_res_map):
    """-> (M days x (name,struct) delta units, NB days x (name,struct) base slips)"""
    cols = {}; nbc = {}
    for st, b in base_res.items():
        bg = b.groupby("d")["pnl"].agg(["sum", "count"])
        for nm, vr in var_res_map.items():
            vg = vr[st].groupby("d")["pnl"].sum(); ix = bg.index.union(vg.index)
            cols[(nm, st)] = vg.reindex(ix).fillna(0) - bg["sum"].reindex(ix).fillna(0); nbc[(nm, st)] = bg["count"].reindex(ix).fillna(0)
    return pd.DataFrame(cols), pd.DataFrame(nbc)
def struct_label(st): return f"{st[0]}{'F' if st[1] else 'P'}"
def metrics_table(res_by_variant):
    rows = []
    for nm, res in res_by_variant.items():
        for st, r in res.items():
            m = summarize(r); m.update(variant=nm, struct=struct_label(st)); rows.append(m)
    return pd.DataFrame(rows)

def slip_family(L, tmm, base, variants, app="underdog", structs=None, tag=""):
    """base=(mask,keycol); variants={name:(mask,keycol)}. Returns (metrics DataFrame, paired DataFrame with G2 flags, results dict)."""
    structs = structs or (UD_STRUCT if app == "underdog" else PP_STRUCT)
    bres = run_slips(L, base[0], base[1], tmm, app, structs); vres = {nm: run_slips(L, m, k, tmm, app, structs) for nm, (m, k) in variants.items()}
    allr = {"BASE": bres}; allr.update(vres); MT = metrics_table(allr)
    Md, NB = delta_matrix(bres, vres); rc = rc_family(Md, NB)
    rows = []
    for nm in vres:
        for st in structs:
            pr_ = paired_report(bres[st], vres[nm][st]); k = (nm, st)
            pr_.update(variant=nm, struct=struct_label(st), p_rc_family=rc["p_rc"], deflated=float(rc["defl"][k]))
            pr_["G2"] = bool(pr_["p5"] > 0 and pr_["d2526"] > 0 and pr_["d2627"] > 0 and pr_["dhold"] >= 0 and rc["p_rc"] < 0.20 and pr_["deflated"] >= 2)
            rows.append(pr_)
    PD = pd.DataFrame(rows)
    P(f"[{tag}] family size={Md.shape[1]} RC p(best)={rc['p_rc']:.3f} E[max null dROI]={rc['emax']:.2f}")
    return MT, PD, allr
