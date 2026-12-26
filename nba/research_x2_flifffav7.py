#!/usr/bin/env python3
"""X2 FLIFFFAV7: independent attempt to break MULT7 candidate 2 (Fliff favourite Unders 2-pick).
Research only. Reads raw tables; writes ONLY nba_research.x2_flifffav7_out (aggregates).
Run: nba-research-run.yml script=research_x2_flifffav7.py"""
import io, json, os, sys, time, unicodedata
import numpy as np
import pandas as pd
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_x2_settle as ST      # noqa: E402
import research_x2_pricing as PR     # noqa: E402

T0 = time.time()
OUT = "nba_research.x2_flifffav7_out"
END = "2026-12-23"
B = 4000
NPERM = 500
STAKE = 10.0
CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
CONN.execute("SET statement_timeout='1200s'")
ROWS = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def q(sql):
    b = io.BytesIO()
    with CONN.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            b.write(bytes(c))
    b.seek(0)
    return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=["", "NaN"])


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 4)
    return v


def emit(section, **r):
    r = clean(r)
    ROWS.append((section, json.dumps(r, default=str)))
    print("R|" + section + "|" + json.dumps(r, default=str, separators=(",", ":")), flush=True)


def save():
    CONN.execute(f"DROP TABLE IF EXISTS {OUT}")
    CONN.execute(f"CREATE TABLE {OUT} (section text, data jsonb)")
    with CONN.cursor() as cur, cur.copy(f"COPY {OUT} (section, data) FROM STDIN") as cp:
        for r in ROWS:
            cp.write_row(r)
    log("saved", len(ROWS))


# ---------------------------------------------------------------- load
NAMES = q("SELECT nk_id, name_key nk FROM nba_research.x2_final2_names")
PROPS = q("SELECT prop_id, prop FROM nba_research.x2_final2_props")
K = ["d", "nk", "prop", "lk", "side"]


def norm(t):
    t["lk"] = np.round(t.line.astype(float) * 100).astype(np.int64)
    for c in ("d", "nk", "prop", "side"):
        t[c] = t[c].astype(str)
    return t


def load_app(app, appno):
    d = q(f"""SELECT game_date::text d, name_key nk, prop, line, side, mult, p_mkt, team, game_id game, player_id pid,
        side_status, COALESCE(special,0) sp, playable, stat_actual, extract(epoch FROM snapshot_ts) snap,
        extract(epoch FROM commence_time) tip FROM nba_research.x2_legs
        WHERE app='{app}' AND game_date BETWEEN '2026-10-20' AND '{END}' AND playable AND line_type<>'promo'""")
    S = norm(q(f"SELECT game_date::text d, name_key nk, prop, line, side, status::text status FROM nba_research.x2_settle_legs WHERE app='{app}' AND game_date<='{END}'"))
    F = q(f"""SELECT game_date::text d, nk_id, prop_id, line, side::text side, p_base, p_win FROM nba_research.x2_final2_scores
        WHERE app={appno} AND game_date BETWEEN '2026-10-20' AND '{END}'""").merge(NAMES, on="nk_id").merge(PROPS, on="prop_id")
    F = norm(F)
    d = norm(d)
    n0 = len(d)
    d = d.merge(S[K + ["status"]].drop_duplicates(K), on=K, how="left")
    d = d.merge(F[K + ["p_base", "p_win"]].drop_duplicates(K), on=K, how="left")
    d["mult"] = d["mult"].astype(float)
    d["p_mkt"] = pd.to_numeric(d.p_mkt, errors="coerce")
    d = d[np.isfinite(d["mult"])]
    emit("cover", app=app, legs=n0, no_settle=int(d.status.isna().sum()), no_base=int(d.p_base.isna().sum()),
         days=d.d.nunique(), no_settle_days=int(d[d.status.isna()].d.nunique()))
    return d[d.status.isin(["W", "L", "V", "T"])].reset_index(drop=True)


FL = load_app("fliff", 4)
ST_P = norm(q(f"SELECT game_date::text d, name_key nk, prop, line, side, p_strict, late_min, n_books FROM nba_research.x2_strict_price WHERE app='fliff' AND game_date<='{END}'"))
FL = FL.merge(ST_P[K + ["p_strict", "late_min"]].drop_duplicates(K), on=K, how="left")
# opposite side price -> Fliff's own de-vig
opp = FL[["d", "nk", "prop", "lk", "side", "mult"]].copy()
opp["side"] = opp.side.map({"O": "U", "U": "O"})
FL = FL.merge(opp.rename(columns={"mult": "mult_opp"}).drop_duplicates(K), on=K, how="left")
FL["q_app"] = (1 / FL["mult"]) / (1 / FL["mult"] + 1 / FL.mult_opp)
FL["y"] = np.where(FL.status == "W", 1.0, np.where(FL.status == "L", 0.0, np.nan))
ALLDAYS = sorted(FL.d.unique())
emit("meta", days=len(ALLDAYS), first=ALLDAYS[0], last=ALLDAYS[-1],
     side_status={str(k): int(v) for k, v in FL.side_status.value_counts().items()},
     sp={str(k): int(v) for k, v in FL.sp.value_counts().items()})


# ---------------------------------------------------------------- selection + slips
def select(P, value="base", cut=1.5, thr=0.0, N=30, side="U"):
    m = P["mult"].values
    v = P[value].values - 1 / m
    ok = (P.side.values == side) & (m < cut - 1e-9) & (np.isfinite(v))
    if thr is not None:
        ok &= v > thr + 1e-12
    S = P[ok].assign(v=v[ok])
    S = S.sort_values(["d", "v", "nk", "prop", "lk"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    S["rk"] = S.groupby("d").cumcount()
    if N:
        S = S[S.rk < N]
    return S


def group(day, k, game_diff=True, team_diff=True):
    games, teams = day[0], day[1]
    free = list(range(len(games)))
    out = []
    while len(free) >= k:
        g = [free[0]]
        for i in free[1:]:
            if len(g) == k:
                break
            if game_diff and any(games[i] == games[j] for j in g):
                continue
            if team_diff and len(g) == k - 1 and len({teams[j] for j in g} | {teams[i]}) < 2:
                continue
            g.append(i)
        if len(g) == k:
            out.append(g)
            s = set(g)
            free = [i for i in free if i not in s]
        else:
            free = free[1:]
    return out


def make_slips(S, k=2, order="rank", rng=None, game_diff=True, team_diff=True, app="fliff", void_loses=False):
    """returns DataFrame d, v (return multiple), legs(index tuple)"""
    rows = []
    for d, g in S.sort_values(["d", "rk"], kind="stable").groupby("d", sort=True):
        if order == "random":
            g = g.iloc[rng.permutation(len(g))]
        a = (g.game.astype(str).values, g.team.astype(str).values)
        m, st, nk, ix = g["mult"].values, g.status.values, g.nk.values, g.index.values
        for grp in group(a, k, game_diff, team_diff):
            legs = [{"status": st[i], "team": a[1][i], "game_id": a[0][i], "side": "less", "player": nk[i], "mult": float(m[i]),
                     "line_type": "standard"} for i in grp]
            try:
                v = ST.settle_slip(app, "max", legs, opts={"fliff_same_game": True})
            except ValueError:
                continue
            if void_loses and any(st[i] == "L" for i in grp):
                v = 0.0
            rows.append((d, v, tuple(int(ix[i]) for i in grp)))
    return pd.DataFrame(rows, columns=["d", "v", "legs"])


RNG = np.random.default_rng(11)


def bootci(g_sum, g_n, seed=7):
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(g_n), (B, len(g_n)))
    r = g_sum[ix].sum(1) / g_n[ix].sum(1) - 1
    return [float(np.quantile(r, .025)), float(np.quantile(r, .975))]


def maxdd(x):
    eq = np.concatenate([[0.0], np.cumsum(x)])
    return float((np.maximum.accumulate(eq) - eq).max())


def streak(flags):
    b = c = 0
    for f in flags:
        c = c + 1 if f else 0
        b = max(b, c)
    return b


def stats(R, slate=None, stake=STAKE, full=True):
    if not len(R):
        return {"slips": 0}
    g = R.groupby("d").v.agg(["sum", "size", "max"])
    profit = (g["sum"] - g["size"]) * stake
    slate = slate or ALLDAYS
    slate = [d for d in slate if g.index[0] <= d <= g.index[-1]]
    wins = set(g.index[g["max"] > 1])
    out = dict(slips=len(R), days=len(g), spd=len(R) / len(g), roi=float(R.v.mean() - 1), win=float((R.v > 1).mean()),
               profit=float(profit.sum()), dd_day=maxdd(profit.values))
    if not full:
        return out
    worst = []
    for d, x in R.groupby("d"):
        worst.extend(sorted((x.v.values - 1) * stake))
    rng = np.random.default_rng(5)
    rnd = []
    arrs = [(x.v.values - 1) * stake for _, x in R.groupby("d")]
    for _ in range(400):
        rnd.append(maxdd(np.concatenate([rng.permutation(a) for a in arrs])))
    pv = profit.values
    ddb = [maxdd(pv[rng.integers(0, len(pv), len(pv))]) for _ in range(4000)]
    out.update(ci=bootci(g["sum"].values, g["size"].values.astype(float)), dd_slip_med=float(np.median(rnd)), dd_slip_p95=float(np.quantile(rnd, .95)),
               dd_slip_worst=maxdd(np.array(worst)), dd_boot95=float(np.quantile(ddb, .95)), lose_run=streak(pv < -1e-9),
               drought=streak([d not in wins for d in slate]), lose_days=float((pv < -1e-9).mean()), no_slip_days=len(slate) - len(g),
               bank25=4 * maxdd(pv), bank25_boot95=4 * float(np.quantile(ddb, .95)), worst_day=float(pv.min()), staked=float(len(R) * stake))
    out["months"] = {m: [len(x), float(x.v.mean() - 1)] for m, x in R.groupby(R.d.str[:7])}
    return out


def flat(S):
    g = S[np.isfinite(S.y)]
    if not len(g):
        return {"n": 0}
    r = g.y * g["mult"]
    a = pd.DataFrame({"d": g.d, "r": r}).groupby("d").r.agg(["sum", "size"])
    return dict(n=len(g), void=int(len(S) - len(g)), hit=float(g.y.mean()), imp=float((1 / g["mult"]).mean()), base=float(g.p_base.mean()),
                roi=float(r.mean() - 1), ci=bootci(a["sum"].values, a["size"].values.astype(float)), mult=float(g["mult"].mean()))


FL["base"] = FL.p_base
FL["f21"] = FL.p_win
FL["mkt"] = FL.p_strict.astype(float)

# ---------------------------------------------------------------- 1. reproduction + playability
SEL = select(FL)
R2 = make_slips(SEL, 2)
emit("repro", structure="2-pick", **stats(R2))
emit("repro_void_loses", structure="2-pick L+V=loss (stricter than published)", **stats(make_slips(SEL, 2, void_loses=True), full=False))
exact = R2.v.values
prod = []
for legs, v in zip(R2.legs, R2.v):
    s = FL.status.values[list(legs)]
    prod.append(float(np.prod(FL["mult"].values[list(legs)])) - v if (s == "W").all() else 0)
emit("payout_round", winners=int((exact > 1).sum()), mean_floor_loss=float(np.mean([p for p, v in zip(prod, exact) if v > 1] or [0])),
     void_slips=int(sum(any(FL.status.values[i] in "VT" for i in l) for l in R2.legs)),
     min_slip_mult=float(R2[R2.v > 1].v.min()), med_win_mult=float(R2[R2.v > 1].v.median()), max_slip_mult=float(R2.v.max()),
     legs_sel=len(SEL), voids=int((~np.isfinite(SEL.y)).sum()), mult_dist={str(k): int(v) for k, v in SEL["mult"].round(2).value_counts().sort_index().items()},
     prop_line={f"{k[0]}_{k[1]}": int(v) for k, v in SEL.groupby(["prop", "line"]).size().sort_values(ascending=False).head(14).items()},
     mins_to_tip_med=float(np.median((SEL.tip - SEL.snap) / 60)), mins_to_tip_min=float(np.min((SEL.tip - SEL.snap) / 60)),
     book_priced=float(SEL.p_strict.notna().mean()), late_min_max=float(SEL.late_min.max()))
# raw board check
RAW = q(f"""SELECT game_date::text d, player, prop, line, multiplier, extract(epoch FROM snapshot_ts) snap,
    option_type FROM nba_market.fliff_pickem_board WHERE game_date<='{END}'""")
RAW["pk"] = RAW.player.map(lambda z: "".join(c for c in unicodedata.normalize("NFKD", str(z)).encode("ascii", "ignore").decode().lower() if c.isalpha()))
RAW["lk"] = np.round(RAW.line * 100).astype(np.int64)
x = SEL.assign(pk=SEL.nk.str.replace(r"[^a-z]", "", regex=True)).merge(RAW[RAW.option_type == 1], on=["d", "pk", "prop", "lk"], how="left", suffixes=("", "_raw"))
mm_ = x.multiplier.notna()
emit("raw_check", selected=len(SEL), matched=int(x[mm_].drop_duplicates(["d", "nk"]).shape[0]), mult_equal=float((np.abs(x[mm_]["mult"] - x[mm_].multiplier) < 1e-4).mean()),
     snap_equal=float((np.abs(x[mm_].snap - x[mm_].snap_raw) < 5).mean()), captures_per_day=float(RAW.drop_duplicates(["d", "snap"]).groupby("d").size().mean()))
spot = R2.iloc[[0, len(R2) // 2, len(R2) - 1]]
for _, r in spot.iterrows():
    emit("spot", d=r.d, ret=r.v, legs=[dict(nk=FL.nk[i], prop=FL["prop"][i], line=FL.line[i], mult=round(float(FL["mult"][i]), 3), st=FL.status[i],
                                            actual=float(FL.stat_actual[i]), base=float(FL.p_base[i])) for i in r.legs])

# ---------------------------------------------------------------- 2. calibration
FAV = FL[(FL.side == "U") & (FL["mult"] < 1.5 - 1e-9)]
FAV = FAV.assign(edge=np.where(FAV.p_base - 1 / FAV["mult"] > 0, "edge+", "edge-"), bucket=pd.cut(FAV["mult"], [1, 1.3, 1.35, 1.4, 1.45, 1.5], right=False).astype(str),
                 pl=FAV["prop"] + "_" + FAV.line.astype(str))


def cal(g, **k):
    g = g[np.isfinite(g.y)]
    if len(g) < 15:
        return
    h = g[g.p_strict.notna()]
    emit("cal", n=len(g), hit=g.y.mean(), imp=(1 / g["mult"]).mean(), q_fliff=g.q_app.mean(), base=g.p_base.mean(),
         f21=g.p_win.mean(), roi=(g.y * g["mult"]).mean() - 1, n_book=len(h), book=h.p_strict.mean() if len(h) else None,
         hit_book=h.y.mean() if len(h) else None, **k)


cal(FAV, grp="all_fav_U")
for c in ("edge", "bucket", "prop", "pl"):
    for k, g in FAV.groupby(c):
        cal(g, grp=c + "=" + str(k))
for k, g in FAV.groupby(["edge", "prop"]):
    cal(g, grp="edge_prop=" + "|".join(k))
for k, g in FAV.groupby(["edge", "bucket"]):
    cal(g, grp="edge_bucket=" + "|".join(k))
for k, g in FAV.groupby(["edge", FAV.d.str[:7]]):
    cal(g, grp="edge_month=" + "|".join(k))
FO = FL[(FL.side == "O") & (FL["mult"] < 1.5 - 1e-9)]
cal(FO, grp="control_fav_O_all")
emit("flat", grp="selected_top30", **flat(SEL))
emit("flat", grp="all_fav_U_blind", **flat(FAV))
emit("flat", grp="all_fav_U_edge_no_cap", **flat(select(FL, N=None)))
emit("flat", grp="fav_U_edge_negative", **flat(FAV[FAV.edge == "edge-"].drop_duplicates(["d", "nk"])))
for mdl in ("f21", "mkt"):
    s = select(FL, value=mdl)
    emit("alt_model", model=mdl, flat=flat(s), slips=stats(make_slips(s, 2), full=False) if len(s) else None)

# random favourite-Under control with same legs per day
cnt = SEL.groupby("d").size()
pool = FAV.drop_duplicates(["d", "nk", "prop", "lk"])
groups = {d: g for d, g in pool.groupby("d")}
vals = []
for it in range(500):
    parts = []
    for d, c in cnt.items():
        g = groups[d]
        g = g.iloc[RNG.permutation(len(g))].drop_duplicates("nk").head(c)
        parts.append(g.assign(rk=np.arange(len(g))))
    rr = make_slips(pd.concat(parts), 2)
    vals.append(rr.v.mean() - 1)
vals = np.array(vals)
emit("control_random_fav", draws=len(vals), mean=vals.mean(), p05=np.quantile(vals, .05), p95=np.quantile(vals, .95),
     p_ge=float((vals >= R2.v.mean() - 1).mean()), observed=R2.v.mean() - 1)
log("cal done")

# ---------------------------------------------------------------- 5. neighbours
for cut in (1.3, 1.4, 1.45, 1.5, 1.6, 1.7):
    for thr in (None, 0.0, .01, .02, .03, .04, .05):
        for N in (10, 20, 30, None):
            s = select(FL, cut=cut, thr=thr, N=N)
            if not len(s):
                continue
            rr = make_slips(s, 2)
            if not len(rr):
                continue
            st = stats(rr, full=False)
            st["flat_roi"] = flat(s).get("roi")
            if (thr == 0.0 and N == 30) or (cut == 1.5 and N == 30):
                st["ci"] = stats(rr).get("ci")
            emit("grid", cut=cut, thr=thr, N=N or "all", **st)
for k in (2, 3, 4, 5, 6):
    emit("structure", k=k, **stats(make_slips(SEL, k)))
# different teams but games may repeat: same-game cut is unmapped (quotes 0.72-0.91), so report the share affected
rr = make_slips(SEL, 2, game_diff=False)
sg = np.array([len({FL.game[i] for i in l}) < len(l) for l in rr.legs])
adj = rr.v.values.copy()
adj[sg & (adj > 1)] *= 0.85
emit("pairing", name="diff_team_only", order="rank", same_game_share=float(sg.mean()), roi_as_product=float(rr.v.mean() - 1), roi_same_game_cut85=float(adj.mean() - 1), slips=len(rr))
rng = np.random.default_rng(21)
acc = [stats(make_slips(SEL, 2, order="random", rng=rng), full=True) for _ in range(200)]
emit("pairing", name="diff_game", order="random200",
     **{f: float(np.median([a[f] for a in acc])) for f in ("roi", "spd", "dd_day", "lose_run", "drought", "lose_days", "slips", "profit")},
     roi_p05=float(np.quantile([a["roi"] for a in acc], .05)), roi_p95=float(np.quantile([a["roi"] for a in acc], .95)),
     dd_p95=float(np.quantile([a["dd_day"] for a in acc], .95)))
# remove best days / players
day_p = R2.assign(p=R2.v - 1).groupby("d").p.sum().sort_values(ascending=False)
for n in (1, 3, 5, 8):
    emit("drop_days", n=n, **stats(R2[~R2.d.isin(day_p.index[:n])], full=False))
pp = SEL[np.isfinite(SEL.y)].assign(p=lambda z: z.y * z["mult"] - 1).groupby("nk").p.sum().sort_values(ascending=False)
for n in (3, 5, 10):
    s = select(FL[~FL.nk.isin(pp.index[:n])])
    emit("drop_players", n=n, **stats(make_slips(s, 2), full=False))
emit("player_exposure", players=SEL.nk.nunique(), top5_share=float(SEL.nk.value_counts().head(5).sum() / len(SEL)), max_slips_one_leg=1)
for fam in ("steals", "threes_made", "blocks", "stocks", "assists"):
    s = select(FL[FL["prop"] == fam])
    emit("prop_only", prop=fam, legs=len(s), flat=flat(s), slips=stats(make_slips(s, 2), full=False))
    s = select(FL[FL["prop"] != fam])
    emit("prop_without", prop=fam, legs=len(s), flat=flat(s), slips=stats(make_slips(s, 2), full=False))

# ---------------------------------------------------------------- 3b. halves and walk-forward
days = sorted(SEL.d.unique())
half = days[len(days) // 2]
for name, mk in (("first_half", R2.d < half), ("second_half", R2.d >= half), ("before_1120", R2.d < "2026-11-20"), ("from_1120", R2.d >= "2026-11-20"), ("from_1201", R2.d >= "2026-12-01")):
    s = SEL[SEL.d < half] if name == "first_half" else SEL[SEL.d >= half] if name == "second_half" else None
    emit("half", part=name, split=half, flat=flat(s) if s is not None else None, **stats(R2[mk]))


def week(d):
    t = pd.Timestamp(d)
    return str((t - pd.Timedelta(days=t.dayofweek)).date())


for w, x in R2.groupby(R2.d.map(week)):
    emit("week", week=w, slips=len(x), roi=x.v.mean() - 1, profit=float((x.v - 1).sum() * STAKE))
# walk-forward choice of the rule inside the neighbourhood (only prior weeks used)
family = {}
for cut in (1.4, 1.5, 1.6, 1.7, 2.0):
    for thr in (0.0, .02, .04):
        for N in (10, 20, 30):
            family[(cut, thr, N)] = make_slips(select(FL, cut=cut, thr=thr, N=N), 2)
weeks = sorted({week(d) for d in ALLDAYS})
chosen, acc = [], []
for i, w in enumerate(weeks):
    if i < 2:
        continue
    best, bv = None, -9
    for k_, rr in family.items():
        pr = rr[rr.d.map(week) < w]
        if len(pr) >= 30:
            v = pr.v.mean() - 1
            if v > bv:
                best, bv = k_, v
    if best:
        rr = family[best]
        acc.append(rr[rr.d.map(week) == w])
        chosen.append(best)
if acc:
    emit("walkforward", weeks=len(acc), choices={str(k_): chosen.count(k_) for k_ in set(chosen)}, **stats(pd.concat(acc)))
    emit("walkforward_frozen_same_weeks", **stats(R2[R2.d.map(week) >= weeks[2]]))
log("neighbours done")

# ---------------------------------------------------------------- 3a. permutation null of the Fliff search
BANDS = [("x<1.5", 0, 1.5), ("x1.5-1.7", 1.5, 1.7), ("x1.7-2.0", 1.7, 2.0), ("x2.0-2.5", 2.0, 2.5), ("x2.5-4", 2.5, 4), ("x4+", 4, 1e9)]
m = FL["mult"].values
side = FL.side.values
band = np.array([next(b[0] for b in BANDS if b[1] <= v < b[2]) for v in m])
masks = {}
for b in BANDS:
    for s in ("U", "O"):
        masks[(b[0], s)] = (band == b[0]) & (side == s)
masks[("ALL", "")] = np.ones(len(FL), bool)
masks[("2x+", "U")] = (m >= 2) & (side == "U")
masks[("2x+", "O")] = (m >= 2) & (side == "O")
FL["mktL"] = FL.p_mkt
SPEC = [("diff", 1, None), ("diff", 3, None), ("diff", 5, None), ("diff", 10, None), ("ratio", 1, None), ("ratio", 3, None), ("ratio", 5, None), ("ratio", 10, None),
        ("diff", 10, 0.0), ("diff", 10, .03), ("diff", 10, .06), ("diff", 30, 0.0), ("prob", 1, None), ("prob", 3, None), ("prob", 5, None), ("prob", 10, None)]
dix = pd.factorize(FL.d, sort=True)[0]
nkx = pd.factorize(FL.nk)[0]
game = FL.game.astype(str).values
team = FL.team.astype(str).values
rules = []
for gname, mask in masks.items():
    ids = np.flatnonzero(mask)
    for model in ("base", "f21", "mkt", "mktL"):
        p = FL[model].values.astype(float)[ids]
        v = p - 1 / m[ids]
        full = {}
        for rank in ("diff", "ratio", "prob"):
            key = {"diff": v, "ratio": p * m[ids] - 1, "prob": p}[rank]
            ok = np.isfinite(key)
            i_, k_ = ids[ok], key[ok]
            o = np.lexsort((nkx[i_], -k_, dix[i_]))
            full[rank] = pd.DataFrame({"i": i_[o], "d": dix[i_][o], "n": nkx[i_][o], "v": v[ok][o]}).drop_duplicates(["d", "n"])
        for rank, N, thr in SPEC:
            s = full[rank]
            if thr is not None:
                s = s[s.v > thr]
            s = s[s.groupby("d").cumcount() < N]
            if len(s) < 50:
                continue
            pairs = []
            for _, gg in s.groupby("d", sort=True):
                ii = gg.i.values
                for grp in group((game[ii], team[ii]), 2):
                    pairs.append((ii[grp[0]], ii[grp[1]]))
            if len(pairs) < 25:
                continue
            rules.append(dict(g=gname, model=model, rank=rank, N=N, thr=thr, legs=s.i.values, pairs=np.array(pairs)))
emit("search_size", rules=len(rules), models="base,f21,strict,latest (Fliff only; MULT7 searched 4,378 rules over 5 apps)")
cand = next(i for i, r in enumerate(rules) if r["g"] == ("x<1.5", "U") and r["model"] == "base" and r["rank"] == "diff" and r["N"] == 30 and r["thr"] == 0.0)
ndays = len(ALLDAYS)
pre = (FL.d.values < "2026-11-20")
W = (FL.status.values == "W")
L_ = (FL.status.values == "L")
VT = ~(W | L_)


def evaluate(won, lost, vt):
    roi2 = np.full(len(rules), np.nan)
    t2 = np.full(len(rules), np.nan)
    elig = np.zeros(len(rules), bool)
    for j, r in enumerate(rules):
        a, c = r["pairs"][:, 0], r["pairs"][:, 1]
        pay = np.where(won[a] & won[c], np.floor(m[a] * m[c] * 100 + 1e-6) / 100, 0.0)
        va, vc = vt[a], vt[c]
        pay = np.where(va & won[c], m[c], pay)
        pay = np.where(vc & won[a], m[a], pay)
        pay = np.where((va & vc) | (va & lost[c]) | (vc & lost[a]), 1.0, pay)
        x = pay - 1
        roi2[j] = x.mean()
        ds = np.bincount(dix[a], weights=x, minlength=ndays)
        dn = np.bincount(dix[a], minlength=ndays)
        res = ds - x.mean() * dn
        nd = (dn > 0).sum()
        se = np.sqrt((res ** 2).sum() * nd / max(nd - 1, 1)) / len(x)
        t2[j] = x.mean() / se if se > 0 else 0
        lg_ = r["legs"]
        g = lg_[~vt[lg_]]
        ra = won[g] * m[g] - 1
        h = pre[g]
        elig[j] = len(g) >= 50 and h.sum() >= 10 and (~h).sum() >= 10 and ra.mean() > 0 and ra[h].mean() > 0 and ra[~h].mean() > 0
    return roi2, t2, elig


o_roi, o_t, o_el = evaluate(W, L_, VT)
nbig = np.array([len(r["pairs"]) for r in rules]) >= 100
top = sorted(np.flatnonzero(o_el), key=lambda j: -o_roi[j])[:8]
emit("search_observed", eligible=int(o_el.sum()), cand_roi=o_roi[cand], cand_t=o_t[cand], cand_elig=bool(o_el[cand]),
     rank_roi_among_eligible=int((o_roi[o_el] > o_roi[cand]).sum() + 1), rank_t_among_eligible=int((o_t[o_el] > o_t[cand]).sum() + 1),
     rank_roi_eligible_100slips=int((o_roi[o_el & nbig] > o_roi[cand]).sum() + 1), eligible_100=int((o_el & nbig).sum()),
     top=[dict(g=rules[j]["g"], model=rules[j]["model"], rank=rules[j]["rank"], N=rules[j]["N"], thr=rules[j]["thr"], slips=len(rules[j]["pairs"]), roi=float(o_roi[j]), t=float(o_t[j])) for j in top])
cell_cat = pd.factorize(pd.Series(dix.astype(str)) + "|" + pd.Series(band) + "|" + pd.Series(side))[0]
qa = FL.q_app.values.astype(float)
qa = np.where(np.isfinite(qa), qa, 1 / m / 1.099)


def perm_within(cells, rng):
    o1 = np.lexsort((rng.random(len(cells)), cells))
    o0 = np.argsort(cells, kind="stable")
    ix = np.empty(len(cells), np.int64)
    ix[o0] = o1
    return ix


rng = np.random.default_rng(31)
for null in ("within_day_category", "within_day_all", "fair_price_fliff_devig"):
    mx_roi, mx_t, mx_roi_big, cand_null, nsurv = [], [], [], [], []
    for it in range(NPERM):
        if null == "fair_price_fliff_devig":
            won = (rng.random(len(FL)) < qa) & ~VT
            lost = ~won & ~VT
            vt = VT
        else:
            ix = perm_within(cell_cat if null == "within_day_category" else dix, rng)
            won, lost, vt = W[ix], L_[ix], VT[ix]
        r_, t_, el = evaluate(won, lost, vt)
        nsurv.append(int(el.sum()))
        mx_roi.append(r_[el].max() if el.any() else -1)
        mx_t.append(t_[el].max() if el.any() else -9)
        mx_roi_big.append(r_[el & nbig].max() if (el & nbig).any() else -1)
        cand_null.append(r_[cand])
    mx_roi, mx_t, mx_roi_big, cand_null = map(np.array, (mx_roi, mx_t, mx_roi_big, cand_null))
    emit("perm", null=null, n=NPERM, survivors_mean=np.mean(nsurv), survivors_obs=int(o_el.sum()),
         best_roi_med=np.median(mx_roi), best_roi_p95=np.quantile(mx_roi, .95), p_best_roi_ge_cand=(mx_roi >= o_roi[cand]).mean(),
         best_roi100_med=np.median(mx_roi_big), best_roi100_p95=np.quantile(mx_roi_big, .95), p_best_roi100_ge_cand=(mx_roi_big >= o_roi[cand]).mean(),
         best_t_med=np.median(mx_t), best_t_p95=np.quantile(mx_t, .95), p_best_t_ge_cand=(mx_t >= o_t[cand]).mean(),
         cand_alone_null_mean=cand_null.mean(), cand_alone_p=(cand_null >= o_roi[cand]).mean())
    log("perm", null)
save()

# ---------------------------------------------------------------- 6. mix with regular top-10 sets
P2 = q(f"SELECT d::text d, rank rk, nk, prop, line, mult, p, status, team, game, side FROM nba_research.x2_port2_legs WHERE app='fliff' AND d<='{END}' AND status IN ('W','L','V','T')")
P2 = P2.sort_values(["d", "rk", "p"], ascending=[True, True, False], kind="stable").drop_duplicates(["d", "nk"])
P2["rk"] = P2.groupby("d").cumcount()
P2 = P2[P2.rk < 10]
FS = q(f"""SELECT variant, d::text d, rk, name_key nk, prop, line, mult, status, game_id game FROM nba_research.x2_fs_picks
    WHERE app='fliff' AND d<='{END}' AND variant IN ('A_pub','A_pub_strict')""")
if len(FS):
    FS = FS.merge(FL[["d", "nk", "team"]].drop_duplicates(["d", "nk"]), on=["d", "nk"], how="left")
    FS = FS[FS.status.isin(["W", "L", "V", "T"])]
emit("fs_variants", rows=len(FS))
regs = {"port2": P2}
for v in ("A_pub", "A_pub_strict"):
    z = FS[FS.variant == v] if len(FS) else FS
    if len(z):
        z = z.sort_values(["d", "rk"]).drop_duplicates(["d", "nk"]).copy()
        z["rk"] = z.groupby("d").cumcount()
        regs[v] = z[z.rk < 10]
COLS = ["d", "rk", "nk", "mult", "status", "team", "game"]


def rs(z):
    return z[COLS].assign(game=[str(int(float(g))) for g in z.game]).reset_index(drop=True)


emit("mix", set="specials_only", base="-", **stats(R2))
for name, Ra in regs.items():
    slate = sorted(set(Ra.d) | set(SEL.d))
    Sa = SEL[SEL.d.isin(set(Ra.d))]
    r_reg = make_slips(rs(Ra), 2)
    emit("mix", set="regular_only", base=name, **stats(r_reg, slate))
    emit("mix", set="specials_on_regular_days", base=name, **stats(make_slips(rs(Sa), 2), slate))
    S2 = Sa[~(Sa.d + "|" + Sa.nk).isin(Ra.d + "|" + Ra.nk)]
    U = pd.concat([Ra[COLS].assign(o=Ra.rk * 2), S2[COLS].assign(o=S2.rk * 2 + 1)]).sort_values(["d", "o"], kind="stable")
    U["rk"] = U.groupby("d").cumcount()
    emit("mix", set="merged_pool_interleaved", base=name, **stats(make_slips(rs(U), 2), slate))
    S3 = S2.copy()
    S3["rk"] = S3.sort_values(["d", "rk"]).groupby("d").cumcount()
    r_s = make_slips(rs(S3), 2)
    emit("mix", set="separate_sets_cap1", base=name, specials_slips=len(r_s), specials_roi=float(r_s.v.mean() - 1) if len(r_s) else None,
         **stats(pd.concat([r_reg, r_s]).sort_values("d", kind="stable"), slate))
    emit("overlap", base=name, regular_legs=len(Ra), special_legs=len(Sa), same_player_day=int(len(Sa) - len(S2)))
save()

# ---------------------------------------------------------------- 4a. same rule on fliff sportsbook legs and Sleeper (real, 2026-27)
for app, appno in (("fliff_sb", 5), ("sleeper", 2)):
    A = load_app(app, appno)
    A["base"] = A.p_base
    A["y"] = np.where(A.status == "W", 1.0, np.where(A.status == "L", 0.0, np.nan))
    for thr in (0.0, .03):
        for N in (10, 30):
            s = select(A, thr=thr, N=N)
            if len(s):
                emit("other_app", app=app, thr=thr, N=N, flat=flat(s), **stats(make_slips(s, 2, app=app), slate=sorted(A.d.unique())))
    blind = A[(A.side == "U") & (A["mult"] < 1.5) & np.isfinite(A.y)]
    if len(blind):
        emit("other_blind", app=app, n=len(blind), hit=blind.y.mean(), imp=(1 / blind["mult"]).mean(), base=blind.p_base.mean(), roi=(blind.y * blind["mult"]).mean() - 1,
             props={k: int(v) for k, v in blind["prop"].value_counts().head(8).items()})
    del A
save()
log("other apps done")

# ---------------------------------------------------------------- 4b. derived history
TR = FL[FL.p_mkt.notna() & (FL.p_mkt > .03) & (FL.p_mkt < .97)]
PL = sorted(FL["prop"].unique())


def lg(p):
    p = np.clip(p, .005, .995)
    return np.log(p / (1 - p))


def Xm(p, s, prop):
    z = lg(np.asarray(p, float))
    o = (np.asarray(s) == "O").astype(float)
    cols = [np.ones(len(z)), z, z ** 2, z ** 3, o, o * z] + [(np.asarray(prop) == k).astype(float) for k in PL[1:]]
    return np.column_stack(cols)


beta = np.linalg.lstsq(Xm(TR.p_mkt, TR.side, TR["prop"]), np.log(TR["mult"]), rcond=None)[0]
res = np.log(TR["mult"].values) - Xm(TR.p_mkt, TR.side, TR["prop"]) @ beta
reg = (TR.side.values == "U") & (TR.p_mkt.values > .55)
pools = {k: res[reg & (TR["prop"].values == k)] for k in PL}
allpool = res[reg]
fav_ = TR[(TR.side == "U") & (TR["mult"] < 1.5)]
emit("pricefit", n=len(TR), resid_sd=float(res.std()), fav_resid_sd=float(allpool.std()), fav_resid_mean=float(allpool.mean()),
     fav_real_vs_fair=float((fav_["mult"] * fav_.p_mkt).mean() - 1),
     steps=sorted(np.round(FL[(FL["mult"] < 1.8)]["mult"], 3).unique().tolist())[:30])


def price(Q, rng, noise=True):
    e = np.zeros(len(Q))
    if noise:
        for k in PL:
            ix = np.flatnonzero(Q["prop"].values == k)
            pool_ = pools[k] if len(pools[k]) >= 30 else allpool
            e[ix] = rng.choice(pool_, len(ix))
    mm = np.exp(Xm(Q.p_mkt, np.repeat("U", len(Q)), Q["prop"]) @ beta + e)
    return np.round(mm * 20) / 20


SEASONS = [(s, a, b, md) for s, a, b in (("2024-25", "2024-10-01", "2025-06-30"), ("2025-26", "2025-10-01", "2026-06-30"), ("2026-27", "2026-10-20", END))
           for md in ("main", "menu")]
pl_sql = ",".join("'%s'" % p for p in PL)
ids = dict(zip(PROPS["prop"], PROPS.prop_id))
pid_sql = ",".join(str(ids[p]) for p in PL if p in ids)
# "menu": the (prop, line) pairs on which Fliff really offers favourite Unders, from any priced PP/UD line type
_c = FL[(FL.side == "U") & (FL["mult"] < 1.5 - 1e-9)].groupby(["prop", "lk"]).size()
MENU = set(_c[_c >= 20].index)
emit("menu", pairs=[f"{p}_{l / 100}" for p, l in sorted(MENU)])
for season, a, b, mode in SEASONS:
    parts = []
    for per in pd.period_range(a[:7], b[:7], freq="M"):
        lo, hi = max(a, str(per.start_time.date())), min(b, str(per.end_time.date()))
        if hi < lo:
            continue
        lt_sql = "line_type IN ('regular','standard')" if mode == "main" else "line_type<>'promo'"
        Lh = q(f"""SELECT game_date::text d, app, name_key nk, prop, line, side, p_mkt, team, game_id game, line_type lt, won, void, stat_actual
            FROM nba_research.x2_legs WHERE app IN ('underdog','prizepicks') AND game_date BETWEEN '{lo}' AND '{hi}' AND playable
            AND {lt_sql} AND p_mkt IS NOT NULL AND prop IN ({pl_sql})""")
        if not len(Lh):
            continue
        Fh = q(f"""SELECT game_date::text d, nk_id, prop_id, line, side::text side, p_base FROM nba_research.x2_final2_scores
            WHERE app IN (0,1) AND game_date BETWEEN '{lo}' AND '{hi}' AND prop_id IN ({pid_sql}) AND p_base IS NOT NULL""")
        Fh = norm(Fh.merge(NAMES, on="nk_id").merge(PROPS, on="prop_id")).drop_duplicates(K)
        Lh = norm(Lh)
        half_ = (Lh.lk % 100 == 50)
        o_ = Lh[(Lh.side == "O") & half_].copy()
        o_["p_mkt"] = 1 - o_.p_mkt
        o_["won"] = 1 - o_.won
        o_["side"] = "U"
        Uh = pd.concat([Lh[Lh.side == "U"], o_])
        Uh["o"] = np.where(Uh.app == "underdog", 0, 1)
        Uh = Uh.sort_values(["d", "nk", "prop", "lk", "o"]).drop_duplicates(["d", "nk", "prop", "lk"])
        # Fliff lists one main line: take the line closest to a coin flip
        Uh["gap"] = np.abs(Uh.p_mkt - .5)
        Uh = Uh.sort_values(["d", "nk", "prop", "gap", "o", "lk"]).drop_duplicates(["d", "nk", "prop"])
        Uh = Uh.merge(Fh[Fh.side == "U"][["d", "nk", "prop", "lk", "p_base"]], on=["d", "nk", "prop", "lk"], how="left")
        FoO = Fh[Fh.side == "O"][["d", "nk", "prop", "lk", "p_base"]].rename(columns={"p_base": "p_over"})
        Uh = Uh.merge(FoO, on=["d", "nk", "prop", "lk"], how="left")
        Uh["p_base"] = Uh.p_base.where(Uh.p_base.notna(), np.where(Uh.lk % 100 == 50, 1 - Uh.p_over, np.nan))
        parts.append(Uh)
    H = pd.concat(parts, ignore_index=True)
    H["void"] = H["void"].astype(str).str.lower().isin(["t", "true"])
    H["won"] = pd.to_numeric(H.won, errors="coerce")
    H["status"] = np.where(H["void"], "V", np.where(H.won == 1, "W", np.where(H.won == 0, "L", "T")))
    H = H[H.p_base.notna()].reset_index(drop=True)
    H["base"] = H.p_base
    H["y"] = np.where(H.status == "W", 1.0, np.where(H.status == "L", 0.0, np.nan))
    emit("derived_meta", season=season, legs=len(H), days=H.d.nunique(), under_hit=H.y.mean(), under_fair=H.p_mkt.mean(), under_base=H.p_base.mean())
    # real-data test (no pricing model): book-fair favourite Unders
    for name, lo_, hi_ in (("q.58-.62", .58, .62), ("q.62-.66", .62, .66), ("q.66-.72", .66, .72), ("q.72+", .72, .99)):
        g = H[(H.p_mkt >= lo_) & (H.p_mkt < hi_) & np.isfinite(H.y)]
        emit("hist_fair", season=season, band=name, grp="all", n=len(g), fair=g.p_mkt.mean(), hit=g.y.mean(), base=g.p_base.mean())
        for k, z in g.groupby("prop"):
            if len(z) >= 100:
                emit("hist_fair", season=season, band=name, grp=k, n=len(z), fair=z.p_mkt.mean(), hit=z.y.mean(), base=z.p_base.mean())
    rng = np.random.default_rng(41)
    out = {}
    nd = 200
    for it in range(nd + 1):
        mm = price(H, rng, noise=(it < nd))
        Hd = H.assign(mult=mm, side="U")
        Hd = Hd[Hd["mult"] < 1.5 - 1e-9]
        variants = [("rule", dict())]
        if it < 40 or it == nd:
            variants += [("thr.03", dict(thr=.03)), ("blind_top30", dict(thr=None)), ("top10", dict(N=10)), ("cut1.4", dict(cut=1.4))]
        for vn, kw in variants:
            s = select(Hd, **kw)
            if not len(s):
                continue
            rr = make_slips(s, 2)
            st = stats(rr, slate=sorted(H.d.unique()), full=False)
            st["flat"] = float((s.y * s["mult"])[np.isfinite(s.y)].mean() - 1)
            st["hit"] = float(s.y.mean())
            st["base"] = float(s.p_base.mean())
            st["imp"] = float((1 / s["mult"]).mean())
            if it == nd:
                if vn == "rule":
                    emit("derived_nonoise", season=season, **stats(rr, slate=sorted(H.d.unique())), flat=st["flat"], legs=len(s),
                         props={k: int(v) for k, v in s["prop"].value_counts().head(8).items()})
                    for k, z in s[np.isfinite(s.y)].groupby("prop"):
                        emit("derived_prop", season=season, prop=k, n=len(z), hit=z.y.mean(), imp=(1 / z["mult"]).mean(), base=z.p_base.mean(), roi=(z.y * z["mult"]).mean() - 1)
            else:
                out.setdefault(vn, []).append(st)
    for vn, lst in out.items():
        emit("derived", season=season, variant=vn, draws=len(lst),
             **{f: float(np.median([x[f] for x in lst])) for f in ("roi", "spd", "slips", "days", "dd_day", "profit", "flat", "hit", "base", "imp")},
             roi_p05=float(np.quantile([x["roi"] for x in lst], .05)), roi_p95=float(np.quantile([x["roi"] for x in lst], .95)))
    rng = np.random.default_rng(99)
    Hd = H.assign(mult=price(H, rng), side="U")
    s = select(Hd[Hd["mult"] < 1.5 - 1e-9])
    emit("derived_onedraw", season=season, **stats(make_slips(s, 2), slate=sorted(H.d.unique())))
    log("derived", season)
    save()
save()
log("done")
