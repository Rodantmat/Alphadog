"""X2 LATE (research only, read-only on every existing table): what is later information worth?
Writes only nba_research.x2_late_out and nba_research.x2_late_minutes. env: STAGE=sample|all
Availability walk, features and minutes/usage models are IMPORTED from nba/x2_daily_avail.py (not edited); only the cut-offs differ.
Projection: baseline v2.1 DAY rows (cut 15:20 ET / first tip - 85 min) x (availability stat projection at cut C / at that standard cut).

PRE-REGISTERED RULES (committed with this file, before any 2026-27 number of this study was produced). S = standard cut, L = 30 min before
the game's tip. dmin = availability minutes at L - at S. A rule bet needs the app line to have been captured BEFORE the report that carries
the news, and (when a later pre-tip capture exists) the line to be unchanged. "late scratch" = a teammate averaging >=20 min (5-game
half-life) who is Out/Doubtful at L and was not at S. All props points/rebounds/assists/pra/pts_reb/pts_ast/reb_ast, regular lines.
 R1 MORE: late scratch, dmin >= +2          R2 MORE: late scratch, dmin >= +4
 R3 LESS: dmin <= -2 (news after capture)   R4 LESS: dmin <= -4 (news after capture)
 R5 LESS: a >=20 min teammate who was Q/Doubtful/Out at S is available at L, dmin <= -1
 R6 MORE: late scratch, P(over) up >=.05 and >=.55       R7 LESS: P(under) up >=.05 and >=.55 (news after capture)
 R8 MORE: late scratch, dmin >= +2 and projected starter at L but not at S
Known beforehand (disclosure): X2_NEWS_R1 and X2_AVAIL_R1 had already reported 2026-27 numbers for related, not identical, rules."""
import io, os, sys, time
import numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2_daily_avail as A

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("set statement_timeout='900s'")
conn.execute("create table if not exists nba_research.x2_late_out (run text, ord int, section text, line text, at timestamptz default now())")
conn.execute("delete from nba_research.x2_late_out where run=%s", (STAGE,))
OUT, SEC, NEXT = [], "init", 0
def emit(s=""):
    print(s, flush=True); OUT.append((SEC, str(s)))
def flush():
    global NEXT
    with conn.cursor() as cur, cur.copy("copy nba_research.x2_late_out (run,ord,section,line) from stdin") as cp:
        for s, l in OUT:
            cp.write_row((STAGE, NEXT, s, l)); NEXT += 1
    OUT.clear()
def sec(s):
    global SEC
    flush(); SEC = s; emit("== " + s + f"   [t={time.time()-T0:.0f}s]")
def table(df, fmt="%.4f"):
    if df is None or len(df) == 0:
        emit("(empty)"); return
    for ln in df.to_csv(index=False, sep="|", float_format=fmt).strip().split("\n"):
        emit(ln)
def q(sql): return A.q(conn, sql)
rng = np.random.default_rng(11)

SAMPLE = STAGE == "sample"
D0, D1 = (pd.Timestamp("2025-11-01"), pd.Timestamp("2026-02-01")) if SAMPLE else (pd.Timestamp("2024-10-01"), pd.Timestamp("2026-12-24"))
CUTS = ["prev", "c1100", "c1330", "c1530", "std", "c1730", "t60", "t30", "perfect"]
def season(d):
    return np.where(d < pd.Timestamp("2025-07-01"), "2024-25", np.where(d < pd.Timestamp("2026-07-01"), "2025-26", "2026-27"))

# ---------------------------------------------------------------- context, targets
C = A.Ctx(conn, D1, need_atline=False)
games = C.gl[(C.gl.gd >= D0) & (C.gl.gd < D1)][["gd", "gid", "team"]].drop_duplicates()
TIP = {(r.gd, r.gid): C.tip_of(r.gd, r.gid) for r in games[["gd", "gid"]].drop_duplicates().itertuples()}
FIRST = {}
for (d, g), t in TIP.items():
    FIRST[d] = min(t, FIRST.get(d, t))
def cut_times(d, gid):
    tip = TIP[(d, gid)]; cap = tip - pd.Timedelta(minutes=30)
    T = {"prev": A.et(d, -3), "c1100": A.et(d, 11), "c1330": A.et(d, 13.5), "c1530": A.et(d, 15.5), "c1730": A.et(d, 17.5),
         "std": min(A.et(d, 15 + 20 / 60), FIRST[d] - pd.Timedelta(minutes=85)), "t60": tip - pd.Timedelta(minutes=60), "t30": cap}
    return {k: min(v, cap) for k, v in T.items()}
targets, vmap, seen, STAT = [], [], set(), {}
for r in games.itertuples():
    for c, T in cut_times(r.gd, r.gid).items():
        key = C.version(r.gd, r.gid, T)
        STAT[(r.gid, c, r.team)] = C.status_at(r.gd, r.team, T)[0]
        if (r.gid, r.team, key) not in seen:
            seen.add((r.gid, r.team, key))
            targets.append(dict(d=r.gd, gid=r.gid, team=r.team, key=key, cut=T, mode="strict"))
        vmap.append((r.gid, c, key))
vmap = pd.DataFrame(vmap, columns=["gid", "cut", "key"]).drop_duplicates()
A.log(f"games {len(TIP)}, targets {len(targets)}")
X, R, XS, RS, hbox = A.walk(C, targets)
o = ((R.cut == "oracle") & (R.gd >= D0) & (R.gd < D1)).values
XS = np.vstack([XS, X[o]]); RS = pd.concat([RS, R[o].assign(cut="perfect")], ignore_index=True)
P = A.predict(X, R, XS, RS, hbox)
# rates, raw feature columns per slate row
RS = RS.reset_index(drop=True)
rr = {s: np.vstack([x[A.BEST[i]] for x in RS.rates.values])[:, i] for i, s in enumerate(["pts", "reb", "ast"])}
keep = RS[["gd", "gid", "pid", "cut"]].copy()
for s in rr:
    keep["rate_" + s] = rr[s]
keep["row"] = np.arange(len(RS))
keep = keep.drop_duplicates(["gd", "pid", "cut"])
P = P.merge(keep, on=["gd", "gid", "pid", "cut"], how="left")
for s in ("pts", "reb", "ast"):
    P["r_" + s] = P["rate_" + s] * P.e_min * P["x_" + s]
XSf = np.nan_to_num(XS)
perf = P[P.cut == "perfect"]
vk = P[P.cut != "perfect"].rename(columns={"cut": "key"}).merge(vmap, on=["gid", "key"], how="inner")
L = pd.concat([vk.drop(columns="key"), perf], ignore_index=True)
L = L[["gd", "gid", "team", "pid", "cut", "e_min", "r_pts", "r_reb", "r_ast", "row"]]
del X, R
A.log(f"long rows {len(L):,}")

# ---------------------------------------------------------------- baseline v2.1 DAY rows
PID = {r.prop: int(r.prop_id) for r in q("select prop, prop_id from nba_research.x2_baseline_v2_props where period='full'").itertuples()}
PROPS = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"],
         "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"]}
V2N = {"points": "pts", "rebounds": "reb", "assists": "ast", "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra"}
emit("v2 prop ids: " + str({k: PID.get(v) for k, v in V2N.items()}))
sel = ",".join(f"mean[{PID[v]+1}]::float8 m_{k}, phi[{PID[v]+1}]/1000.0::float8 h_{k}" for k, v in V2N.items())
v2 = []
for a in pd.date_range(D0, D1, freq="MS"):
    b = min(a + pd.offsets.MonthBegin(1), D1)
    if a < D1:
        v2.append(q(f"select game_date gd, game_id::text gid, player_id::text pid, exp_min::float8 v2min, {sel} from nba_research.x2_baseline_v2_rows where layer='D' and game_date>='{a.date()}' and game_date<'{b.date()}'"))
v2 = pd.concat([x for x in v2 if len(x)], ignore_index=True)
v2["gd"] = pd.to_datetime(v2.gd); v2["gid"] = v2.gid.str.zfill(10)
v2 = v2.drop_duplicates(["gd", "pid"])
MAPS = {}
mp = q("select to_char(month,'YYYY-MM') mo, prop_id, array_to_string(cuts,',') cuts, array_to_string(g,',') g from nba_research.x2_baseline_v2_maps where layer='D'")
for r in mp.itertuples():
    MAPS[(r.mo, int(r.prop_id))] = (np.fromstring(r.cuts, sep=","), np.fromstring(r.g, sep=",").reshape(-1, 51))
A.log(f"v2 rows {len(v2):,}, maps {len(MAPS)}")

def gsel(prop, mo, mu):
    G = np.tile(np.linspace(0, 1, 51), (len(mu), 1))
    pid = PID[V2N[prop]]
    for m in np.unique(mo):
        if (m, pid) in MAPS:
            cuts, g = MAPS[(m, pid)]; w = mo == m
            G[w] = g[np.minimum((mu[w][:, None] > cuts[None, :]).sum(1), len(g) - 1)]
    return G
def walk_cdf(mu, phi, G, K):
    """yields k, calibrated F(k) of the v2.1 negative binomial (same arithmetic as x2_bv2_px)"""
    mu = np.maximum(mu, .003); ph = np.maximum(phi, 1.02); r = mu / (ph - 1); t = np.exp(-r * np.log(ph)); F = np.zeros(len(mu)); i0 = np.arange(len(mu))
    for k in range(K + 1):
        F = F + t; t = t * (k + r) / (k + 1) * (1 - 1 / ph)
        x = np.clip(F, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i
        yield k, G[i0, i] * (1 - f) + G[i0, i + 1] * f
KMAX = {"points": 85, "rebounds": 40, "assists": 32, "pra": 120, "pts_reb": 105, "pts_ast": 100, "reb_ast": 55}
def crps_med(prop, mo, mu, phi, y):
    cr = np.full(len(mu), np.nan); md = np.full(len(mu), np.nan)
    for a in range(0, len(mu), 40000):
        s = slice(a, a + 40000); G = gsel(prop, mo[s], mu[s]); acc = 0.0; prev = np.zeros(len(mu[s])); med = np.full(len(mu[s]), np.nan)
        for k, F in walk_cdf(mu[s], phi[s], G, KMAX[prop]):
            acc = acc + (F - (y[s] <= k)) ** 2
            hit = np.isnan(med) & (F >= .5)
            med[hit] = k - .5 + (.5 - prev[hit]) / np.maximum(F[hit] - prev[hit], 1e-9)
            prev = F
        cr[s] = acc; md[s] = np.where(np.isnan(med), KMAX[prop], med)
    return cr, md
def probs(prop, mo, mu, phi, line):
    """P(over), P(under) conditional on no push"""
    n = len(mu); po = np.full(n, np.nan); pu = np.full(n, np.nan)
    for a in range(0, n, 40000):
        s = slice(a, a + 40000); ln = line[s]; G = gsel(prop, mo[s], mu[s])
        hi = np.floor(ln + 1e-6); lo = np.where(np.abs(ln - np.round(ln)) < 1e-6, hi - 1, hi); Fh = np.zeros(len(ln)); Fl = np.zeros(len(ln))
        for k, F in walk_cdf(mu[s], phi[s], G, int(np.nanmax(hi)) if len(ln) else 0):
            Fh = np.where(hi == k, F, Fh); Fl = np.where(lo == k, F, Fl)
        over = 1 - Fh; under = Fl; tot = np.maximum(over + under, 1e-9)
        po[s] = over / tot; pu[s] = under / tot
    return po, pu

# ---------------------------------------------------------------- wide frame: one row per player-game with standard availability and a v2 row
std = L[L.cut == "std"].drop_duplicates(["gd", "pid"]).copy()
W = std.merge(v2, on=["gd", "gid", "pid"], how="inner")
act = C.gl[["gd", "gid", "pid", "mn", "pts", "reb", "ast", "starter"]]
W = W.merge(act, on=["gd", "gid", "pid"], how="left")
W = W.rename(columns={"e_min": "e_std", "r_pts": "rp_std", "r_reb": "rr_std", "r_ast": "ra_std", "row": "row_std", "pts": "a_pts", "reb": "a_reb", "ast": "a_ast"})
for c in CUTS:
    if c == "std":
        continue
    x = L[L.cut == c].drop_duplicates(["gd", "pid"])[["gd", "pid", "e_min", "r_pts", "r_reb", "r_ast", "row"]]
    x.columns = ["gd", "pid", f"e_{c}", f"rp_{c}", f"rr_{c}", f"ra_{c}", f"row_{c}"]
    W = W.merge(x, on=["gd", "pid"], how="left")
W = W.reset_index(drop=True)
W["mo"] = W.gd.dt.strftime("%Y-%m"); W["season"] = season(W.gd.values)
W["played"] = W.mn.notna()
emit(f"player-games with std availability + v2 row: {len(W):,}; played {int(W.played.sum()):,}; share of played box rows covered {W.played.sum()/max(((C.gl.gd>=D0)&(C.gl.gd<D1)).sum(),1):.3f}")
emit("rows missing at a cut (ruled out there but played, or not a candidate) filled with std: " + "; ".join(f"{c} {int((W[f'e_{c}'].isna() & W.played).sum())}" for c in CUTS if c != "std"))
# status changes
def wts(gid, c, team):
    return {p: s for p, s in STAT.get((gid, c, team), {}).items() if s in ("Out", "Doubtful", "Questionable")}
# recent minutes per player, strictly before a date (5-game half-life)
g_ = C.gl[["pid", "gd", "mn"]].sort_values(["pid", "gd"])
g_["n5"] = g_.groupby("pid").mn.transform(lambda s: s.ewm(halflife=5).mean())
g_ = g_.sort_values("gd")
NORM = {p: (x.gd.values, x.n5.values) for p, x in g_.groupby("pid")}
def norm(p, d):
    v = NORM.get(p)
    if v is None:
        return 0.0
    i = np.searchsorted(v[0], np.datetime64(d), side="left") - 1
    return float(v[1][i]) if i >= 0 else 0.0

# ---------------------------------------------------------------- D. starters and rotations
sec("D: starter and rotation features")
pl = q("select player_id::text pid, game_id::text gid, period, min::float8 m from nba_stats.player_period_log where game_date>='2023-10-01'")
pl = pl.pivot_table(index=["gid", "pid"], columns="period", values="m", aggfunc="sum").reset_index()
pl.columns = ["gid", "pid"] + [f"q{int(c)}" for c in pl.columns[2:]]
g2 = C.gl[["gd", "gid", "team", "pid", "mn", "starter"]].merge(pl, on=["gid", "pid"], how="left").sort_values(["pid", "gd"])
emit(f"period-log coverage of box rows: {g2.q1.notna().mean():.3f}; last date {C.gl[C.gl.gid.isin(set(pl.gid))].gd.max().date()}")
for c in ("q1", "q2", "q3", "q4"):
    g2[c] = np.where(g2.q1.notna() | g2.q2.notna() | g2.q3.notna() | g2.q4.notna(), g2[c].fillna(0), np.nan)
PH = {}
for p, x in g2.groupby("pid"):
    PH[p] = (x.gd.values, x[["q1", "q2", "q3", "q4"]].values.astype(float))
TH = {}
for (t, d, gid), x in g2.groupby(["team", "gd", "gid"]):
    TH.setdefault(t, []).append((np.datetime64(d), set(x.pid), frozenset(x.pid[x.starter == 1])))
TD = {t: np.array([a[0] for a in v]) for t, v in TH.items()}
ROT = ["q1_l10", "q1_sd", "q2_l10", "q2_sd", "q3_l10", "q4_l10", "q4_sd", "same5", "n_start5", "chg10", "n_out_st", "st_wo", "n_wo", "st_with", "team_st_last"]
def rot_features(frame, cut):
    Z = np.full((len(frame), len(ROT)), np.nan)
    tcache = {}
    for n, r in enumerate(frame[["gd", "gid", "team", "pid"]].itertuples(index=False)):
        d = np.datetime64(r.gd)
        v = PH.get(r.pid)
        if v is not None:
            i = np.searchsorted(v[0], d, side="left")
            Q = v[1][max(0, i - 10):i]
            Q = Q[~np.isnan(Q[:, 0])] if len(Q) else Q
            if len(Q):
                Z[n, 0], Z[n, 1], Z[n, 2], Z[n, 3], Z[n, 4], Z[n, 5], Z[n, 6] = (Q[:, 0].mean(), Q[:, 0].std(), Q[:, 1].mean(), Q[:, 1].std(),
                                                                          Q[:, 2].mean(), Q[:, 3].mean(), Q[:, 3].std())
        k = (r.gid, r.team)
        if k not in tcache:
            H = TH.get(r.team, []); i = np.searchsorted(TD[r.team], d, side="left") if H else 0
            H = H[max(0, i - 40):i]
            outs = {p for p, s in STAT.get((r.gid, cut, r.team), {}).items() if s in ("Out", "Doubtful")} if cut != "perfect" else set()
            last10 = H[-10:]
            usual = {}
            for _, _, st in last10:
                for p in st:
                    usual[p] = usual.get(p, 0) + 1
            gone = [p for p in outs if usual.get(p, 0) >= max(3, len(last10) // 2)]
            same5 = np.mean([a[2] == last10[-1][2] for a in last10]) if last10 else np.nan
            n5 = len(set().union(*[a[2] for a in last10])) if last10 else np.nan
            chg = np.mean([len(last10[j][2] - last10[j - 1][2]) for j in range(1, len(last10))]) if len(last10) > 1 else np.nan
            tcache[k] = (H, gone, same5, n5, chg, last10[-1][2] if last10 else frozenset())
        H, gone, same5, n5, chg, lastst = tcache[k]
        Z[n, 7], Z[n, 8], Z[n, 9], Z[n, 10] = same5, n5, chg, len(gone)
        mine = [(p, st) for _, p, st in H if r.pid in p]
        if gone and mine:
            wo = [r.pid in st for p, st in mine if not (set(gone) & p)]
            wi = [r.pid in st for p, st in mine if (set(gone) <= p)]
            Z[n, 11] = np.mean(wo) if wo else np.nan; Z[n, 12] = len(wo); Z[n, 13] = np.mean(wi) if wi else np.nan
        else:
            Z[n, 12] = 0
        Z[n, 14] = float(r.pid in lastst)
    return Z

MOS = sorted(W.mo.unique())
WARM = 2 if SAMPLE else 3
DRES, DPS = [], []
for cut in ("std", "t30"):
    rows = W[f"row_{cut}"].fillna(W.row_std).astype(int).values
    ec = W[f"e_{cut}"].fillna(W.e_std).values
    Z = rot_features(W, cut); Zf = np.nan_to_num(Z, nan=-1.0)
    XB = np.c_[XSf[rows], ec]
    i_ = A.col
    pst = np.full(len(W), np.nan)
    base_p = XB[:, i_["proj_st"]]
    Xp = np.c_[np.ones(len(W)), base_p, XB[:, i_["st10"]], XB[:, i_["st5"]], XB[:, i_["st_last"]], XB[:, i_["ew5"]] / 30, XB[:, i_["own_q"]],
               XB[:, i_["missed"]] == 0, XB[:, i_["newteam"]], np.nan_to_num(Z[:, 11], nan=0), ~np.isnan(Z[:, 11]), np.nan_to_num(Z[:, 13], nan=0),
               Z[:, 10], np.nan_to_num(Z[:, 7]), Z[:, 14], ec / 30]
    Xp = np.nan_to_num(np.asarray(Xp, float))
    y_st = W.starter.values.astype(float); pl_ = W.played.values
    for mo in MOS[1:]:
        tr = (W.mo < mo).values & pl_; te = (W.mo == mo).values
        pst[te] = 1 / (1 + np.exp(-np.clip(Xp[te] @ A.irls(Xp[tr], np.nan_to_num(y_st[tr])), -30, 30)))
    preds = {v: np.full(len(W), np.nan) for v in ("ctrl", "rot", "lineup")}
    resid = (W.mn - ec).values
    feats = {"ctrl": XB, "rot": np.c_[XB, Zf, np.nan_to_num(pst, nan=-1)], "lineup": np.c_[XB, Zf, np.nan_to_num(y_st), np.nan_to_num(y_st) - XB[:, i_["st10"]]]}
    model = {}
    for j, mo in enumerate(MOS[WARM:]):
        te = np.where(W.mo == mo)[0]
        if j % 3 == 0:
            tr = np.where((W.mo < mo).values & pl_ & (W.mo >= MOS[1]).values)[0]
            if len(tr) > 70000:
                tr = np.sort(rng.choice(tr, 70000, replace=False))
            for v, F in feats.items():
                model[v] = A.fit_gbm(F[tr], resid[tr], np.zeros(len(tr)), n_trees=70, lr=0.09, depth=4, min_leaf=200)
            A.log(f"D {cut} {mo} train {len(tr):,}")
        for v, F in feats.items():
            preds[v][te] = np.clip(ec[te] + A.pred_gbm(model[v], F[te], np.zeros(len(te))), 1, 44)
    preds["lineup"] = np.where(pl_, preds["lineup"], preds["ctrl"])   # a DNP's "did not start" is hindsight: no lineup effect for him
    for v in preds:
        W[f"e_{cut}_{v}"] = preds[v]
    m = pl_ & ~np.isnan(preds["ctrl"])
    for s, g in [("all", m)] + [(s, m & (W.season == s).values) for s in ("2024-25", "2025-26", "2026-27")]:
        if g.sum() < 200:
            continue
        DPS.append(dict(cut=cut, season=s, n=int(g.sum()), start_rate=y_st[g].mean(), acc_proj=np.mean((base_p[g] > .5) == (y_st[g] > .5)),
                        acc_last=np.mean((XB[g, i_["st_last"]] > .5) == (y_st[g] > .5)), acc_model=np.mean((pst[g] > .5) == (y_st[g] > .5)),
                        brier_model=np.mean((pst[g] - y_st[g]) ** 2)))
        chg = (base_p > .5) != (y_st > .5)
        for lbl, h in [("all", g), ("starter differs from projection", g & chg), ("no surprise", g & ~chg)]:
            if h.sum() < 50:
                continue
            e2 = lambda a: np.abs(a[h] - W.mn.values[h]).mean()
            row = dict(cut=cut, season=s, set=lbl, n=int(h.sum()), avail=e2(ec), ctrl=e2(preds["ctrl"]), rot=e2(preds["rot"]), lineup=e2(preds["lineup"]))
            for v in ("rot", "lineup"):
                d_ = pd.DataFrame({"g": W.gd.values[h], "d": np.abs(preds[v][h] - W.mn.values[h]) - np.abs(preds["ctrl"][h] - W.mn.values[h])}).groupby("g").d.agg(["sum", "size"])
                ix = rng.integers(0, len(d_), (600, len(d_)))
                b = d_["sum"].values[ix].sum(1) / d_["size"].values[ix].sum(1)
                row[f"{v}_minus_ctrl_lo"], row[f"{v}_minus_ctrl_hi"] = np.percentile(b, [2.5, 97.5])
            DRES.append(row)
sec("D1: starter prediction accuracy (played rows, walk-forward)")
table(pd.DataFrame(DPS))
sec("D2: minutes MAE; ctrl = same booster without new features, rot = +rotation +P(start), lineup = +actual starting flag (perfect lineup feed)")
table(pd.DataFrame(DRES), "%.3f")

# ---------------------------------------------------------------- projections at every cut (v2.1 x availability ratio)
VAR = CUTS + ["std_rot", "t30_rot", "t30_lineup"]
base_of = {v: v for v in CUTS}; base_of.update({"std_rot": "std", "t30_rot": "t30", "t30_lineup": "t30"})
adj = {"std_rot": W.e_std_rot / W.e_std_ctrl, "t30_rot": W.e_t30_rot / W.e_t30_ctrl, "t30_lineup": W.e_t30_lineup / W.e_t30_ctrl}
EM, MU, OWN = {}, {}, {}
SH = {"pts": "rp", "reb": "rr", "ast": "ra"}
for v in VAR:
    c = base_of[v]
    k = adj[v].fillna(1.0).clip(.6, 1.6).values if v in adj else 1.0
    ec = W[f"e_{c}"].fillna(W.e_std).values
    ratio_m = np.clip(ec / W.e_std.values, .4, 2.0)
    EM[v] = ("x", W.v2min.values * ratio_m * k, ec * k)
    for prop, parts in PROPS.items():
        num = sum(W[f"{SH[s]}_{c}"].fillna(W[f"{SH[s]}_std"]).values for s in parts)
        den = sum(W[f"{SH[s]}_std"].values for s in parts)
        rat = np.clip(np.where(den > 0, num / np.maximum(den, 1e-9), 1.0), .5, 1.8)
        MU[(v, prop)] = W[f"m_{prop}"].values * rat * k
        OWN[(v, prop)] = num * k

# ---------------------------------------------------------------- A. accuracy by cut-off
sec("A1: minutes MAE (players who played). own = availability layer; v2x = v2.1 expected minutes x availability ratio")
pm = W.played.values
starter = (XSf[W.row_std.astype(int).values, A.col["st10"]] >= .5)
tips = np.array([(TIP[(d, g)].tz_convert("America/New_York").hour + TIP[(d, g)].tz_convert("America/New_York").minute / 60) for d, g in zip(W.gd, W.gid)])
def change_flag(c1, c2):
    cache = {}
    out = np.zeros(len(W), bool)
    for n, (d, gid, team, pid) in enumerate(zip(W.gd, W.gid, W.team, W.pid)):
        k = (gid, team)
        if k not in cache:
            a, b = wts(gid, c1, team), wts(gid, c2, team)
            cache[k] = {p for p in set(a) | set(b) if a.get(p) != b.get(p) and norm(p, d) >= 15}
        out[n] = bool(cache[k] - {pid})
    return out
CH_prev = change_flag("prev", "std"); CH_late = change_flag("std", "t30")
emit(f"share of player rows with a rotation teammate status change prev->std {CH_prev[pm].mean():.3f}; std->t30 {CH_late[pm].mean():.3f}")
SPL = [("all", np.ones(len(W), bool)), ("teammate change prev->std", CH_prev), ("no change prev->std", ~CH_prev), ("teammate change std->t30", CH_late),
       ("no change std->t30", ~CH_late), ("starters", starter), ("bench", ~starter), ("early tip <=19:30 ET", tips <= 19.5), ("late tip >=20:00 ET", tips > 19.5)]
SEAS = ["2024-25", "2025-26", "2026-27"]
def boot_diff(a, b, days):
    d_ = pd.DataFrame({"g": days, "d": a - b}).groupby("g").d.agg(["sum", "size"])
    if len(d_) < 3:
        return np.nan, np.nan
    ix = rng.integers(0, len(d_), (400, len(d_)))
    return tuple(np.percentile(d_["sum"].values[ix].sum(1) / d_["size"].values[ix].sum(1), [2.5, 97.5]))
MR = []
for s in SEAS + ["all"]:
    for lbl, f in SPL:
        g = pm & f & ((W.season == s).values if s != "all" else True)
        if g.sum() < 200 or (s == "all" and lbl != "all"):
            continue
        for kind, ix in (("own", 2), ("v2x", 1)):
            err = {v: np.abs(EM[v][ix][g] - W.mn.values[g]) for v in VAR}
            row = dict(season=s, set=lbl, proj=kind, n=int(g.sum()))
            row.update({v: e.mean() for v, e in err.items()})
            den = err["std"].mean() - err["perfect"].mean()
            row["share_t60"] = (err["std"].mean() - err["t60"].mean()) / den if abs(den) > 1e-9 else np.nan
            row["share_t30"] = (err["std"].mean() - err["t30"].mean()) / den if abs(den) > 1e-9 else np.nan
            row["t30_std_lo"], row["t30_std_hi"] = boot_diff(err["t30"], err["std"], W.gd.values[g])
            MR.append(row)
table(pd.DataFrame(MR), "%.3f")

sec("A2: stat MAE (median of v2x distribution) and CRPS on box scores, by cut")
CRPS, MED, AR = {}, {}, []
actual = {"points": W.a_pts.values, "rebounds": W.a_reb.values, "assists": W.a_ast.values, "pra": (W.a_pts + W.a_reb + W.a_ast).values}
idx = np.where(pm)[0]
for prop in actual:
    for v in VAR:
        cr = np.full(len(W), np.nan); md = np.full(len(W), np.nan)
        cr[idx], md[idx] = crps_med(prop, W.mo.values[idx], MU[(v, prop)][idx], W[f"h_{prop}"].values[idx], actual[prop][idx])
        CRPS[(v, prop)] = cr; MED[(v, prop)] = md
    A.log("crps " + prop)
# own availability projection: walk-forward median offset (fitted on earlier months' box scores)
for prop in actual:
    for v in VAR:
        o_ = np.zeros(len(W))
        for mo in MOS[1:]:
            tr = (W.mo < mo).values & pm
            o_[(W.mo == mo).values] = np.median(actual[prop][tr] - OWN[(v, prop)][tr])
        OWN[(v, prop)] = OWN[(v, prop)] + o_
if STAGE == "own":      # second engine: the availability layer's own projection at every cut, mean level-fixed on earlier months (rules unchanged)
    for prop, parts in PROPS.items():
        y_ = sum(W["a_" + s].values for s in parts)
        for v in VAR:
            raw = OWN[(v, prop)]; o_ = np.zeros(len(W))
            for mo in MOS[1:]:
                tr = (W.mo < mo).values & pm
                o_[(W.mo == mo).values] = np.mean(y_[tr] - raw[tr])
            MU[(v, prop)] = np.maximum(raw + o_, .05)
for s in SEAS + ["all"]:
    for lbl, f in SPL:
        g = pm & f & ((W.season == s).values if s != "all" else True)
        if g.sum() < 200 or (s == "all" and lbl != "all"):
            continue
        for prop in actual:
            y = actual[prop][g]
            for met in ("mae_v2x", "crps_v2x", "mae_own"):
                err = {v: (np.abs(MED[(v, prop)][g] - y) if met == "mae_v2x" else CRPS[(v, prop)][g] if met == "crps_v2x" else np.abs(OWN[(v, prop)][g] - y)) for v in VAR}
                row = dict(season=s, set=lbl, prop=prop, metric=met, n=int(g.sum()))
                row.update({v: e.mean() for v, e in err.items()})
                den = err["std"].mean() - err["perfect"].mean()
                row["share_t60"] = (err["std"].mean() - err["t60"].mean()) / den if abs(den) > 1e-9 else np.nan
                row["share_t30"] = (err["std"].mean() - err["t30"].mean()) / den if abs(den) > 1e-9 else np.nan
                row["t30_std_lo"], row["t30_std_hi"] = boot_diff(err["t30"], err["std"], W.gd.values[g])
                AR.append(row)
table(pd.DataFrame(AR), "%.4f")

# ---------------------------------------------------------------- legs
legs = []
APPS = "('prizepicks','underdog','betr','sleeper','fliff')"
PR = "('" + "','".join(PROPS) + "')"
for a in pd.date_range(D0, D1, freq="MS"):
    b = min(a + pd.offsets.MonthBegin(1), D1)
    if a < D1:
        legs.append(q(f"""select game_date gd, app, player_id::text pid, prop, line::float8 line, left(upper(side),1) side, won, mult::float8 mult, stat_actual::float8 actual,
          snapshot_ts::text snap, commence_time::text tip from nba_research.x2_legs where app in {APPS} and prop in {PR} and line_type='regular' and playable is not false
          and player_id is not null and line is not null and snapshot_ts<commence_time and game_date>='{a.date()}' and game_date<'{b.date()}'"""))
legs = pd.concat([x for x in legs if len(x)], ignore_index=True)
legs["gd"] = pd.to_datetime(legs.gd); legs["snap"] = pd.to_datetime(legs.snap, utc=True, format="ISO8601"); legs["ltip"] = pd.to_datetime(legs.tip, utc=True, format="ISO8601")
legs["won"] = pd.to_numeric(legs.won, errors="coerce")
legs = legs.sort_values(["gd", "app", "pid", "prop", "side", "snap", "line"], kind="mergesort").drop_duplicates(["gd", "app", "pid", "prop", "side", "snap"])
allcap = legs
legs = legs.drop_duplicates(["gd", "app", "pid", "prop", "side"], keep="last")
A.log(f"legs {len(legs):,} (captures {len(allcap):,})")
W["w"] = np.arange(len(W))
legs = legs.merge(W[["gd", "pid", "w", "gid", "team", "mo", "season"]], on=["gd", "pid"], how="inner").reset_index(drop=True)
emit(f"legs matched to a player-game: {len(legs):,}")

sec("A3: gap to the posted line on half-point main lines (PrizePicks else Underdog, latest capture). MAE; gap = line - ours (positive = we beat the line)")
m = legs[(legs.app.isin(["prizepicks", "underdog"])) & (legs.line % 1 == .5) & legs.prop.isin(list(actual))].copy()
m["pref"] = (m.app != "prizepicks").astype(int)
m = m.sort_values(["gd", "pid", "prop", "pref"], kind="mergesort").drop_duplicates(["gd", "pid", "prop"])
m = m[W.played.values[m.w.values]]
GR = []
for s in SEAS:
    for lbl, f in SPL:
        for prop in list(actual) + ["all4"]:
            g = (m.season == s).values & f[m.w.values] & ((m.prop == prop).values if prop != "all4" else True)
            if g.sum() < 200:
                continue
            w = m.w.values[g]; y = np.zeros(len(w)); ln = m.line.values[g]; pr_ = m.prop.values[g]
            for pp_ in actual:
                y[pr_ == pp_] = actual[pp_][w[pr_ == pp_]]
            le = np.abs(ln - y)
            row = dict(season=s, set=lbl, prop=prop, n=int(g.sum()), line_mae=le.mean())
            errs = {}
            for v in VAR:
                pv = np.zeros(len(w))
                for pp_ in actual:
                    pv[pr_ == pp_] = MED[(v, pp_)][w[pr_ == pp_]]
                errs[v] = np.abs(pv - y)
                row["gap_" + v] = le.mean() - errs[v].mean()
            row["std_lo"], row["std_hi"] = boot_diff(le, errs["std"], m.gd.values[g])
            row["t30_lo"], row["t30_hi"] = boot_diff(le, errs["t30"], m.gd.values[g])
            GR.append(row)
table(pd.DataFrame(GR), "%.3f")

# ---------------------------------------------------------------- B. board timing
sec("B1: how late are the boards (latest capture per leg, one row per app/player/prop). open_X = share of legs whose game had not tipped at X")
u = legs.drop_duplicates(["gd", "app", "pid", "prop"]).copy()
u["cap_et"] = (u.snap.dt.tz_convert("America/New_York").dt.hour + u.snap.dt.tz_convert("America/New_York").dt.minute / 60)
u["mtt"] = (u.ltip - u.snap).dt.total_seconds() / 60
for c, h in (("1100", 11), ("1330", 13.5), ("1530", 15.5), ("1730", 17.5), ("1900", 19), ("2000", 20)):
    T = (u.gd + pd.Timedelta(hours=h)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    u["open_" + c] = (u.ltip > T).astype(float); u["captured_by_" + c] = (u.snap <= T).astype(float)
    u["usable_" + c] = u["open_" + c] * u["captured_by_" + c]
u["std_after_cap"] = [float(min(A.et(d, 15 + 20 / 60), FIRST[d] - pd.Timedelta(minutes=85)) > s) for d, s in zip(u.gd, u.snap)]
for mins in (60, 30):
    u[f"cap_before_t{mins}"] = (u.mtt > mins).astype(float)
cache = {}; own_new, tm_new = np.zeros(len(u)), np.zeros(len(u))
for n, (d, gid, team, pid, s) in enumerate(zip(u.gd, u.gid, u.team, u.pid, u.snap)):
    k = (gid, team, s)
    if k not in cache:
        a = {p for p, x in C.status_at(d, team, s)[0].items() if x in ("Out", "Doubtful")}
        b = {p for p, x in STAT.get((gid, "t30", team), {}).items() if x in ("Out", "Doubtful")}
        cache[k] = {p for p in b - a if norm(p, d) >= 20}
    own_new[n] = pid in cache[k]; tm_new[n] = bool(cache[k] - {pid})
u["teammate_scratch_after_capture"] = tm_new; u["own_scratch_after_capture"] = own_new
cols = [c for c in u.columns if c.startswith(("open_", "captured_by_", "usable_", "cap_before", "std_after", "teammate_scr", "own_scr"))]
B = u.groupby(["season", "app"]).agg(legs=("pid", "size"), days=("gd", "nunique"), cap_et_med=("cap_et", "median"), mtt_p10=("mtt", lambda s: s.quantile(.1)),
                                     mtt_med=("mtt", "median"), **{c: (c, "mean") for c in cols}).reset_index()
table(B, "%.3f")

# ---------------------------------------------------------------- C. selection
SELV = ["std", "c1730", "t60", "t30", "t30_lineup", "perfect"]
for v in SELV:
    legs[f"po_{v}"] = np.nan; legs[f"pu_{v}"] = np.nan
for prop in PROPS:
    j = np.where(legs.prop.values == prop)[0]
    w = legs.w.values[j]
    for v in SELV:
        po, pu = probs(prop, legs.mo.values[j], MU[(v, prop)][w], W[f"h_{prop}"].values[w], legs.line.values[j])
        legs.loc[j, f"po_{v}"] = po; legs.loc[j, f"pu_{v}"] = pu
    A.log("probs " + prop)
BE = {"prizepicks": .5503, "underdog": .5345, "betr": .5425}
def payout(z):
    dec = np.full(len(z), np.nan)
    for a, b in BE.items():
        dec[z.app.values == a] = 1 / b
    for a in ("sleeper", "fliff"):
        k = z.app.values == a
        dec[k] = z.mult.values[k]
    k = (z.app.values == "underdog") & (z.mult.fillna(1).values != 1)
    dec[k] = dec[k] * z.mult.values[k]
    return dec
legs["ret"] = legs.won * payout(legs) - 1
legs["whole"] = legs.line % 1 == 0
# status at each cut: a player listed Out/Doubtful there is not selectable
OUTAT = {}
for (gid, c, team), s in STAT.items():
    for p, x in s.items():
        if x in ("Out", "Doubtful"):
            OUTAT.setdefault(c, set()).add((gid, p))
for v in SELV:
    c = base_of[v]
    if c == "perfect":
        legs[f"ok_{v}"] = legs.won.notna() | (legs.line % 1 == 0)
    else:
        S_ = OUTAT.get(c, set())
        legs[f"ok_{v}"] = np.array([(g, p) not in S_ for g, p in zip(legs.gid, legs.pid)], bool)
clock = (legs.gd + pd.Timedelta(hours=17.5)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
ELIG = {"c1730": (legs.ltip > clock).values, "t60": np.ones(len(legs), bool), "t30": np.ones(len(legs), bool),
        "t30_lineup": np.ones(len(legs), bool), "perfect": np.ones(len(legs), bool)}

def topn(df, v, side, n):
    pcol = ("po_" if side == "O" else "pu_") + v
    x = df[(df.side == side) & df[f"ok_{v}"] & df[pcol].notna()]
    x = x.sort_values(["gd", "app", pcol, "pid", "prop"], ascending=[True, True, False, True, True], kind="mergesort").drop_duplicates(["gd", "app", "pid"])
    return x[x.groupby(["gd", "app"]).cumcount() < n]

def ratio_boot(a, b):
    """a, b: per-day (sum,size) frames; CI of mean(b) - mean(a)"""
    z = a.join(b, how="outer", lsuffix="_a", rsuffix="_b").fillna(0.0)
    if len(z) < 5:
        return np.nan, np.nan
    ix = rng.integers(0, len(z), (800, len(z)))
    va = z["sum_a"].values[ix].sum(1) / np.maximum(z["size_a"].values[ix].sum(1), 1)
    vb = z["sum_b"].values[ix].sum(1) / np.maximum(z["size_b"].values[ix].sum(1), 1)
    return tuple(np.percentile(vb - va, [2.5, 97.5]))

sec("C1: top-N per app-day, one per player. standard vs later cut on the SAME eligible legs (c1730: tip after 17:30 ET). hit on settled, ROI flat per leg")
SR = []
for lt in ("all", "half", "whole"):
    d0 = legs if lt == "all" else legs[legs.whole == (lt == "whole")]
    for v in ("c1730", "t60", "t30", "t30_lineup", "perfect"):
        d1 = d0[ELIG[v][d0.index.values]]
        for side in ("O", "U"):
            for n in (10, 20):
                a_, b_ = topn(d1, "std", side, n), topn(d1, v, side, n)
                a_, b_ = a_[a_.won.notna() & a_.ret.notna()], b_[b_.won.notna() & b_.ret.notna()]
                for (app, s), bb in b_.groupby(["app", "season"]):
                    aa = a_[(a_.app == app) & (a_.season == s)]
                    if len(bb) < 100 or len(aa) < 100:
                        continue
                    row = dict(lines=lt, cut=v, side="MORE" if side == "O" else "LESS", top=n, app=app, season=s, n=len(bb), hit_std=aa.won.mean(), hit_cut=bb.won.mean())
                    row["d_lo"], row["d_hi"] = ratio_boot(aa.groupby("gd").won.agg(["sum", "size"]), bb.groupby("gd").won.agg(["sum", "size"]))
                    row["roi_std"], row["roi_cut"] = aa.ret.mean(), bb.ret.mean()
                    z = bb.groupby("gd").ret.agg(["sum", "size"])
                    ix = rng.integers(0, len(z), (800, len(z)))
                    row["roi_lo"], row["roi_hi"] = np.percentile(z["sum"].values[ix].sum(1) / z["size"].values[ix].sum(1), [2.5, 97.5])
                    row["changed"] = 1 - len(aa.merge(bb, on=["gd", "app", "pid", "prop"])) / len(bb)
                    SR.append(row)
table(pd.DataFrame(SR), "%.3f")

sec("C2: pre-registered rules (file header). hit, flat ROI with day-clustered 95% interval; base = all legs of that side, app, season")
def first_report(d, team, p, lo, hi, want_out=True):
    keys, snaps = C.TSNAP.get((d, team), ([], {}))
    for k in keys:
        if lo < k <= hi and ((snaps[k].get(p) in ("Out", "Doubtful")) == want_out):
            return k
    return None
NEWS = {}
for (gid, team), x in W.groupby(["gid", "team"]):
    d = x.gd.iloc[0]; T = cut_times(d, gid)
    a, b = STAT.get((gid, "std", team), {}), STAT.get((gid, "t30", team), {})
    bad = lambda s: s in ("Out", "Doubtful")
    scr = [p for p, s in b.items() if bad(s) and not bad(a.get(p)) and norm(p, d) >= 20]
    ret = [p for p, s in a.items() if s in ("Out", "Doubtful", "Questionable") and b.get(p) in (None, "Available", "Probable") and norm(p, d) >= 20]
    keys, snaps = C.TSNAP.get((d, team), ([], {}))
    ts_s = [first_report(d, team, p, T["std"], T["t30"], True) for p in scr]
    ts_r = [first_report(d, team, p, T["std"], T["t30"], False) for p in ret]
    first_any = next((k for k in keys if T["std"] < k <= T["t30"] and snaps[k] != a), None)
    NEWS[(gid, team)] = (scr, ret, min([t for t in ts_s if t is not None], default=None), min([t for t in ts_r if t is not None], default=None), first_any)
news = [NEWS[(g, t)] for g, t in zip(W.gid, W.team)]
dmin = (W.e_t30.fillna(W.e_std) - W.e_std).values
pj_s = XSf[W.row_std.astype(int).values, A.col["proj_st"]]
pj_l = XSf[W.row_t30.fillna(W.row_std).astype(int).values, A.col["proj_st"]]
scr_o = np.array([bool(set(n[0]) - {p}) for n, p in zip(news, W.pid)])
ret_o = np.array([bool(set(n[1]) - {p}) for n, p in zip(news, W.pid)])
# pre-news line per rule: the latest capture before the news time; dropped if a later pre-tip capture shows a different line
ac = allcap.merge(W[["gd", "pid", "w", "gid", "season", "mo"]], on=["gd", "pid"], how="inner").reset_index(drop=True)
last = ac.drop_duplicates(["gd", "app", "pid", "prop", "side"], keep="last")[["gd", "app", "pid", "prop", "side", "line"]].rename(columns={"line": "last_line"})
def pre_news(which):
    nt = [news[w][which] for w in ac.w.values]
    keep_ = np.array([t is not None and s < t for t, s in zip(nt, ac.snap)], bool)
    z = ac[keep_].drop_duplicates(["gd", "app", "pid", "prop", "side"], keep="last").merge(last, on=["gd", "app", "pid", "prop", "side"])
    z = z[np.abs(z.line - z.last_line) < 1e-9].reset_index(drop=True)
    for v in ("std", "t30"):
        z[f"po_{v}"] = np.nan; z[f"pu_{v}"] = np.nan
    for prop in PROPS:
        j = np.where(z.prop.values == prop)[0]; w = z.w.values[j]
        if not len(j):
            continue
        for v in ("std", "t30"):
            po, pu = probs(prop, z.mo.values[j], MU[(v, prop)][w], W[f"h_{prop}"].values[w], z.line.values[j])
            z.loc[j, f"po_{v}"] = po; z.loc[j, f"pu_{v}"] = pu
    z["ret"] = z.won * payout(z) - 1
    own = np.array([(g, p) in OUTAT.get("t30", set()) for g, p in zip(z.gid, z.pid)], bool)
    emit(f"news type {which}: legs with line captured before the news {len(z):,} (player himself out at t-30 removed: {int(own.sum())})")
    return z[~own]
Zs, Zr, Za = pre_news(2), pre_news(3), pre_news(4)
def rule(z, side, cond):
    w = z.w.values
    return z[(z.side == side) & cond(z, w)]
RULES = {
    "R1": (Zs, "O", lambda z, w: scr_o[w] & (dmin[w] >= 2)),
    "R2": (Zs, "O", lambda z, w: scr_o[w] & (dmin[w] >= 4)),
    "R3": (Za, "U", lambda z, w: dmin[w] <= -2),
    "R4": (Za, "U", lambda z, w: dmin[w] <= -4),
    "R5": (Zr, "U", lambda z, w: ret_o[w] & (dmin[w] <= -1)),
    "R6": (Zs, "O", lambda z, w: scr_o[w] & ((z.po_t30 - z.po_std).values >= .05) & (z.po_t30.values >= .55)),
    "R7": (Za, "U", lambda z, w: ((z.pu_t30 - z.pu_std).values >= .05) & (z.pu_t30.values >= .55)),
    "R8": (Zs, "O", lambda z, w: scr_o[w] & (dmin[w] >= 2) & (pj_l[w] > .5) & (pj_s[w] < .5)),
}
allbase = legs[legs.won.notna()].groupby(["app", "season", "side"]).won.mean()
RR = []
for name, (z, side, cond) in RULES.items():
    hit = rule(z, side, cond)
    hit = hit[hit.won.notna() & hit.ret.notna()]
    for (app, s), x in list(hit.groupby(["app", "season"])) + [(("ALL", s), x) for s, x in hit.groupby("season")]:
        for lt, y in (("all", x), ("half", x[x.line % 1 != 0]), ("whole", x[x.line % 1 == 0])):
            if len(y) < 20:
                continue
            h = y.groupby("gd").won.agg(["sum", "size"]); r_ = y.groupby("gd").ret.agg(["sum", "size"])
            ix = rng.integers(0, len(h), (1000, len(h)))
            hb = np.percentile(h["sum"].values[ix].sum(1) / h["size"].values[ix].sum(1), [2.5, 97.5])
            rb = np.percentile(r_["sum"].values[ix].sum(1) / r_["size"].values[ix].sum(1), [2.5, 97.5])
            RR.append(dict(rule=name, app=app, season=s, lines=lt, n=len(y), days=len(h), per_day=len(y) / len(h), hit=y.won.mean(), hit_lo=hb[0], hit_hi=hb[1],
                           base=allbase.get((app, s, side), np.nan), roi=y.ret.mean(), roi_lo=rb[0], roi_hi=rb[1]))
table(pd.DataFrame(RR), "%.3f")

# ---------------------------------------------------------------- store minutes
sec("store")
if not SAMPLE:
    S = L[["gd", "gid", "pid", "cut", "e_min"]].drop_duplicates(["gd", "pid", "cut"])
    stat_of = {}
    for (gid, c, team), s in STAT.items():
        for p, x in s.items():
            stat_of[(gid, c, p)] = x[0]
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("create table if not exists nba_research.x2_late_minutes (game_date date, game_id text, player_id bigint, cut text, e_min real, status char(1))")
        cur.execute("truncate nba_research.x2_late_minutes")
        with cur.copy("copy nba_research.x2_late_minutes from stdin") as cp:
            for r in S.itertuples(index=False):
                cp.write_row((r.gd.date(), r.gid, int(r.pid), r.cut, None if r.e_min != r.e_min else float(r.e_min), stat_of.get((r.gid, r.cut, r.pid))))
    emit(f"x2_late_minutes rows {len(S):,}")
emit(f"done t={time.time()-T0:.0f}s")
flush()
