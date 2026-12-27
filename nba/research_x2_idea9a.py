#!/usr/bin/env python3
"""X2 IDEA9A: five ideas from the online pass. Research only, paper only, NBA. Reads nba_research / nba_market; writes only
nba_research.x2_idea9a_out (aggregates). Loader, slip builder, settlement: research_x2_f2val8; elected sets: research_x2_slate8 (imported).
 (1) uncertainty-penalised top-N, shrink to market, drop-top; (2) market width; (3) online-learned blends; (4) window vs latest price by
 prop movement rate; (5) follow / fade line jumps on the full board.
Choose on dev, confirm val, read 2026-27. One-season apps (Sleeper, Fliff): dev = to 2026-11-23, test = after.
p_mkt in x2_legs is SIDE-oriented; where no on-time strict price exists the stored price is used.
env: NPERM (100), SKIP=elected,online"""
import json, math, os, sys, time, warnings
import multiprocessing as mp
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_f2val8 as FV  # noqa: E402

FV.END = END = "2026-12-25"
NS = "nba_research."
T0 = time.time()
NPERM = int(os.environ.get("NPERM", "100"))
SKIP = os.environ.get("SKIP", "").split(",")
OUT = []
APPS = {"PP": ("prizepicks", "PPH", "power"), "UD": ("underdog", "UD", "std"), "SL": ("sleeper", "SL", "max"),
        "FL": ("fliff", "FL", "max"), "BE": ("betr", "BE", "power")}
ONE = ("SL", "FL")
BOOKS = ("draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "betonlineag", "bovada", "fanatics", "circasports",
         "pointsbetus", "espnbet", "hardrockbet", "betparx", "ballybet", "fliff_sb", "pinnacle")
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made",
      "player_steals": "steals", "player_blocks": "blocks", "player_blocks_steals": "stocks", "player_points_assists": "pts_ast",
      "player_points_rebounds": "pts_reb", "player_rebounds_assists": "reb_ast", "player_points_rebounds_assists": "pra",
      "player_turnovers": "turnovers"}
BK = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
XC = ["n_books", "gp", "sd10", "mean10", "min5", "min10", "hr10", "hr_season"] + BK
NVAR = {}


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    def cl(v):
        if isinstance(v, dict):
            return {str(k): cl(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [cl(x) for x in v]
        if isinstance(v, (np.floating, float)):
            return None if not np.isfinite(v) else round(float(v), 5)
        if isinstance(v, np.integer):
            return int(v)
        return v
    s = json.dumps(cl(r), default=str)
    OUT.append((section, s))
    print("OUT|" + section + "|" + s, flush=True)


# ================================================================== load
def load():
    import research_x2_final as F
    c, L, slate, disc, fs = FV.load()
    d0 = L.d.min()
    ex, lat, wd = [], [], []
    books = ",".join(f"'{b}'" for b in BOOKS)
    mks = ",".join(f"'{m}'" for m in MK)
    for m in pd.period_range(d0[:7], END[:7], freq="M"):
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), END)
        x = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, {', '.join(XC)} FROM {NS}x2_legs WHERE game_date BETWEEN '{a}' AND '{b}' "
                   "AND app IN ('underdog','prizepicks','betr','sleeper','fliff') AND playable IS NOT FALSE AND is_alt IS NOT TRUE "
                   "AND line_type IN ('regular','lower_payout','higher_payout') AND line>0")
        if len(x):
            ex.append(x)
        y = F.q(c, f"SELECT s.game_date d, s.app appid, n.name_key nk, p.prop, s.line, s.side::text side, s.p_base pb, s.p_win_latest pl "
                   f"FROM {NS}x2_final2_scores s JOIN {NS}x2_final2_names n USING (nk_id) JOIN {NS}x2_final2_props p USING (prop_id) "
                   f"WHERE s.game_date BETWEEN '{a}' AND '{b}'")
        if len(y):
            y["app"] = y.appid.map({v: k for k, v in FV.APPID.items()})
            lat.append(y.drop(columns="appid").dropna(subset=["app"]))
        w = F.q(c, f"""WITH r AS (SELECT game_date, bookmaker, market_key, player, line,
              max(CASE WHEN lower(side)='over' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) o,
              max(CASE WHEN lower(side)='under' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) u
            FROM nba_market.board_snapshots WHERE game_date BETWEEN '{a}' AND '{b}' AND snapshot_label='window'
              AND bookmaker IN ({books}) AND market_key IN ({mks}) AND price IS NOT NULL AND line IS NOT NULL GROUP BY 1,2,3,4,5),
          m AS (SELECT DISTINCT ON (game_date, bookmaker, market_key, player) game_date, bookmaker, market_key, player, line, o+u-1 AS vig
            FROM r WHERE o IS NOT NULL AND u IS NOT NULL ORDER BY game_date, bookmaker, market_key, player, abs(o-u), line)
          SELECT game_date d, market_key mk, nba_ref.norm_name(player) nk, percentile_cont(0.5) WITHIN GROUP (ORDER BY vig) width,
                 count(*) nb2, max(line)-min(line) lrange FROM m GROUP BY 1,2,3""")
        if len(w):
            wd.append(w)
        log("extra", m, len(x), len(y), len(w))
    E, Y, W = (pd.concat(v, ignore_index=True) for v in (ex, lat, wd))
    for X in (E, Y, W):
        X["d"] = X.d.astype(str).str[:10]
    W["prop"] = W.mk.map(MK)
    W = W.drop(columns="mk").drop_duplicates(["d", "nk", "prop"])
    return c, L, slate, disc, fs, E, Y, W


def features(CL, E, Y, W):
    """one frame R of all class legs (global row id = rid) with every feature."""
    parts = []
    for key, (app, cls, _) in APPS.items():
        if cls not in CL:
            continue
        T = CL[cls][1].copy()
        T["k"] = key
        parts.append(T)
    R = pd.concat(parts, ignore_index=True)
    pks = R.pks.astype(float) if "pks" in R.columns else np.nan
    R["pk"] = R.p_mkt.astype(float).fillna(pks)                            # side-oriented; stored price where no on-time strict price
    K = ["d", "app", "nk", "prop", "l2", "side"]
    for X in (R, E, Y):
        X["l2"] = X.line.astype(float).round(2)
    n0 = len(R)
    R = R.merge(E.drop(columns="line").drop_duplicates(K), on=K, how="left")
    R = R.merge(Y.drop(columns="line").drop_duplicates(K), on=K, how="left")
    R = R.merge(W, on=["d", "nk", "prop"], how="left")
    assert len(R) == n0
    R["rid"] = np.arange(n0)
    bk = R[BK].astype(float).values
    cnt = np.isfinite(bk).sum(1)
    R["disp"] = np.where(cnt >= 2, np.nanstd(bk, 1), np.nan)
    emit("coverage", rows=n0, by_app={k: int((R.k == k).sum()) for k in APPS}, width=round(float(R.width.notna().mean()), 3),
         disp=round(float(R.disp.notna().mean()), 3), pw=round(float(R.pw.notna().mean()), 3), pb=round(float(R.pb.notna().mean()), 3),
         gp=round(float(R.gp.notna().mean()), 3))
    return R


def jumps(R):
    """line - previous main line of the same app/player/prop (within 14 days); and - median of the last up to 5."""
    T = R[["d", "app", "nk", "prop", "line", "pk"]].copy()
    T["dist"] = (T.pk - .5).abs()
    T = T.sort_values(["app", "nk", "prop", "d", "dist", "line"]).drop_duplicates(["app", "nk", "prop", "d"])
    g = T.groupby(["app", "nk", "prop"], sort=False)
    T["prev"] = g.line.shift(1)
    T["prevd"] = g.d.shift(1)
    lags = np.column_stack([g.line.shift(i).values for i in range(1, 6)])
    T["med5"] = np.where(np.isfinite(lags).sum(1) >= 3, np.nanmedian(lags, 1), np.nan)
    gap = (pd.to_datetime(T.d) - pd.to_datetime(T.prevd)).dt.days
    T.loc[~(gap <= 14), ["prev", "med5"]] = np.nan
    X = R[["d", "app", "nk", "prop", "line"]].merge(T[["d", "app", "nk", "prop", "prev", "med5"]], on=["d", "app", "nk", "prop"], how="left")
    R["jp"] = R.line.values - X.prev.values
    R["jm"] = R.line.values - X.med5.values
    R["jrel"] = R.jp / np.maximum(X.prev.values, .5)
    return R


# ================================================================== periods, value
def periods(d, key):
    if key in ONE:
        return {"dev": d <= "2026-11-23", "val": np.zeros(len(d), bool), "test": d >= "2026-11-24"}
    return {"dev": d <= "2026-01-31", "val": (d >= "2026-02-01") & (d < "2026-07-01"), "test": d >= "2026-07-01"}


SEASONS = {"24-25": ("2024-07-01", "2025-06-30"), "25-26": ("2025-07-01", "2026-06-30"), "26-27": ("2026-07-01", "2027-06-30")}


def add_value(R, C):
    m = R.m.values
    c = np.array([C[(APPS[k][0], APPS[k][2], 2)] for k in R.k])
    R["c"] = c
    R["val"] = np.where(R.status == "W", m / c - 1, np.where(R.status == "L", -1.0, 0.0))
    R["hit"] = np.where(R.status == "W", 1.0, np.where(R.status == "L", 0.0, np.nan))
    return R


# ================================================================== uncertainty recipes
SE_NAMES = ["nb", "gp", "cv10", "minsw", "mm", "mb", "disp", "width", "lrange", "all", "price", "player"]


def se_matrix(R):
    """z-scored (per app, on dev rows) uncertainty measures; missing = dev median."""
    raw = pd.DataFrame({
        "nb": 1 / np.sqrt(np.maximum(R.n_books.astype(float), 1)), "gp": 1 / np.sqrt(R.gp.astype(float) + 1),
        "cv10": R.sd10.astype(float) / (R.mean10.astype(float) + .5),
        "minsw": (R.min5.astype(float) - R.min10.astype(float)).abs() / (R.min10.astype(float) + 1),
        "mm": (R.pw - R.pk).abs(), "mb": (R.pb - R.pk).abs(), "disp": R.disp, "width": R.width.astype(float),
        "lrange": R.lrange.astype(float) / (R.line.astype(float) + 1)}).astype(float)
    Z = np.zeros((len(R), len(SE_NAMES)))
    for k in APPS:
        i = (R.k == k).values
        if not i.any():
            continue
        dv = periods(R.d.values[i], k)["dev"]
        for j, n in enumerate(SE_NAMES[:9]):
            x = raw[n].values[i]
            ref = x[dv & np.isfinite(x)]
            if len(ref) < 50:
                continue
            med, mu, sd = np.median(ref), ref.mean(), ref.std() + 1e-9
            Z[i, j] = np.clip((np.where(np.isfinite(x), x, med) - mu) / sd, -3, 3)
    ix = {n: j for j, n in enumerate(SE_NAMES)}
    Z[:, ix["all"]] = Z[:, :8].mean(1) * 2
    Z[:, ix["price"]] = Z[:, [ix["nb"], ix["disp"], ix["width"]]].mean(1) * 1.5
    Z[:, ix["player"]] = Z[:, [ix["gp"], ix["cv10"], ix["minsw"]]].mean(1) * 1.5
    return Z


def width_rank(R):
    """width percentile within (app, prop) on dev quantiles (0 narrow .. 1 wide); nan if no width."""
    out = np.full(len(R), np.nan)
    for (k, prop), g in R.groupby(["k", "prop"], sort=False):
        x = g.width.values.astype(float)
        dv = periods(g.d.values, k)["dev"] & np.isfinite(x)
        if dv.sum() < 60:
            continue
        q = np.sort(x[dv])
        out[g.index.values] = np.where(np.isfinite(x), (np.searchsorted(q, x, "left") + np.searchsorted(q, x, "right")) / 2 / len(q), np.nan)
    return out


def move_rate(R):
    """prop movement rate = mean |latest - window| of p_win on dev; returns percentile rank among props (0 slow .. 1 fast)."""
    x = (R.pl - R.pw).abs()
    dv = ((R.d <= "2026-01-31") & R.pl.notna()).values
    rate = x[dv].groupby(R["prop"][dv]).mean()
    emit("move_rate", rate={k: float(v) for k, v in rate.sort_values().items()})
    rk = rate.rank(pct=True)
    return R["prop"].map(rk).fillna(.5).values


# ================================================================== vectorised screen
class Screen:
    """candidates: best base leg per player-day, top DEPTH per day. a variant is (score over all rows, keep mask)."""
    DEPTH = 150

    def __init__(s, R, idx, base, key):
        ok = np.isfinite(base[idx])
        idx = idx[ok]
        X = pd.DataFrame({"i": idx, "d": R.d.values[idx], "nk": R.nk.values[idx], "b": base[idx]})
        X = X.sort_values(["d", "b", "nk", "i"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
        X["r"] = X.groupby("d").cumcount()
        X = X[X.r < s.DEPTH]
        s.days = np.array(sorted(X.d.unique()))
        di = np.searchsorted(s.days, X.d.values)
        s.M = np.full((len(s.days), s.DEPTH), -1, np.int64)
        s.M[di, X.r.values] = X.i.values
        s.val = np.where(s.M >= 0, R.val.values[s.M], 0.)
        s.per = periods(s.days, key)

    def pick(s, score, keep, N, skip=0):
        x = np.where(s.M >= 0, score[s.M], np.nan)
        if keep is not None:
            x = np.where(keep[s.M], x, np.nan)
        x = np.where(np.isfinite(x), x, -np.inf)
        o = np.argsort(-x, axis=1, kind="stable")[:, skip:skip + N]
        good = np.isfinite(np.take_along_axis(x, o, 1))
        num = (np.take_along_axis(s.val, o, 1) * good).sum(1)
        return num, good.sum(1)

    def stats(s, num, den):
        out = {}
        for p, m in s.per.items():
            n = den[m].sum()
            out[p] = (float(num[m].sum() / n) if n else np.nan, int(n))
        return out


def boot_diff(a_num, a_den, b_num, b_den, m, B=2000):
    rng = np.random.default_rng(5)
    i = np.flatnonzero(m & ((a_den + b_den) > 0))
    if len(i) < 5:
        return [np.nan] * 3
    ix = i[rng.integers(0, len(i), (B, len(i)))]
    d = a_num[ix].sum(1) / np.maximum(a_den[ix].sum(1), 1) - b_num[ix].sum(1) / np.maximum(b_den[ix].sum(1), 1)
    pt = a_num[i].sum() / max(a_den[i].sum(), 1) - b_num[i].sum() / max(b_den[i].sum(), 1)
    return [100 * float(pt), 100 * float(np.quantile(d, .025)), 100 * float(np.quantile(d, .975))]


KS = (.003, .006, .01, .02, .03, .05)


def variants(R, p, ranker, Z, wr, mr, th):
    """yield (family, name, score, keep, skip). p = probability array of the ranker; ranker in pw,val,edge,pk,pkv."""
    m, c, pk = R.m.values, R.c.values, R.pk.values

    def sc(q):
        if ranker in ("val", "pkv"):
            return q * m
        if ranker == "edge":
            return q - c / m
        return q
    yield "base", "base", sc(p), None, 0
    for j, n in enumerate(SE_NAMES):
        for k in KS:
            yield "penalty", f"{n}:{k}", sc(p - k * Z[:, j]), None, 0
    if not ranker.startswith("pk"):
        for tau in (3, 10, 30, 80):
            w = R.gp.fillna(0).values / (R.gp.fillna(0).values + tau)
            yield "shrink_mkt", f"gp:{tau}", sc(w * p + (1 - w) * pk), None, 0
        for tau in (.5, 1, 3):
            w = R.n_books.fillna(1).values / (R.n_books.fillna(1).values + tau)
            yield "shrink_mkt", f"nb:{tau}", sc(w * p + (1 - w) * pk), None, 0
        for w in (.25, .5, .75):
            yield "shrink_mkt", f"w:{w}", sc(w * p + (1 - w) * pk), None, 0
        for a in (.5, 1.):
            w = 1 - a * np.nan_to_num(wr, nan=.5)
            yield "width_weight", f"shrink:{a}", sc(pk + (p - pk) * w), None, 0
    for s in (1, 2, 3, 5):
        yield "drop_top", f"skip:{s}", sc(p), None, s
    base = sc(p)
    for j, n in enumerate(SE_NAMES):
        yield "filter_se", f"drop_hi_third:{n}", base, Z[:, j] <= th[j], 0
    have = np.isfinite(wr)
    for n, mask in (("narrow", wr <= 1 / 3), ("mid", (wr > 1 / 3) & (wr <= 2 / 3)), ("wide", wr > 2 / 3), ("narrow_mid", wr <= 2 / 3),
                    ("narrow_half", wr <= .5), ("narrow_q", wr <= .25)):
        yield "width_filter", n, base, have & mask, 0
    w = R.width.values.astype(float)
    for t in (.05, .065, .075):
        yield "width_filter", f"abs<={t}", base, w <= t, 0
        yield "width_filter", f"abs>{t}", base, w > t, 0
    for t in (3, 5):
        yield "filter_n", f"nb>={t}", base, R.n_books.values >= t, 0
    for t in (5, 10, 20, 40):
        yield "filter_n", f"gp>={t}", base, R.gp.values >= t, 0
    for t in (.01, .02, .04, .08):
        yield "filter_n", f"mm<={t}", base, np.abs(R.pw.values - pk) <= t, 0
    # line jumps as a change to the ranker: sign +1 = leg follows the jump, -1 = leg fades it
    for col in ("jp", "jm"):
        j = R[col].values
        sgn = np.sign(np.nan_to_num(j)) * np.where(R.side.values == "O", 1, -1)
        for t in (1., 2., 3.):
            big = np.abs(np.nan_to_num(j)) >= t
            yield "jump_filter", f"{col}>={t}:drop_any", base, ~big, 0
            yield "jump_filter", f"{col}>={t}:drop_follow", base, ~(big & (sgn > 0)), 0
            yield "jump_filter", f"{col}>={t}:drop_fade", base, ~(big & (sgn < 0)), 0
            for k in (-.04, -.02, -.01, .01, .02, .04):
                yield "jump_tilt", f"{col}>={t}:{k:+}", sc(p + k * sgn * big), None, 0
    if not ranker.startswith("pk"):
        pl = np.where(np.isfinite(R.pl.values), R.pl.values, p)
        yield "timing", "latest_all", sc(pl), None, 0
        for t in (.33, .5, .67):
            yield "timing", f"latest_fast>{t}", sc(np.where(mr > t, pl, p)), None, 0
            yield "timing", f"latest_slow<={t}", sc(np.where(mr <= t, pl, p)), None, 0
        for a in (.5, 1.):
            yield "timing", f"blend_by_rate:{a}", sc(p + a * mr * (pl - p)), None, 0
        for k in (.005, .01, .02, .03):
            yield "timing", f"fast_penalty:{k}", sc(p - k * (mr - .5) * 2), None, 0
            yield "timing", f"slow_penalty:{k}", sc(p + k * (mr - .5) * 2), None, 0


def combos(R):
    for key in APPS:
        i = np.flatnonzero((R.k == key).values)
        if not len(i):
            continue
        flat = key in ("PP", "BE")
        rankers = ["pw", "pk"] if flat else ["pw", "val", "edge", "pk", "pkv"]
        for side in ("both", "U", "O"):
            j = i if side == "both" else i[R.side.values[i] == side]
            for rk in rankers:
                p = (R.pk if rk.startswith("pk") else R.pw).values.astype(float)
                base = p * R.m.values if rk in ("val", "pkv") else (p - R.c.values / R.m.values if rk == "edge" else p)
                yield key, side, rk, j, p, base


G = {}


def screen_one(job):
    key, side, rk, j, p, base = job
    R, Z, wr, mr = G["R"], G["Z"], G["wr"], G["mr"]
    S = Screen(R, j, base, key)
    if len(S.days) < 20:
        return []
    cand = S.M[S.per["dev"]][:, :40]
    th = np.quantile(Z[cand[cand >= 0]], .667, axis=0) if (cand >= 0).any() else np.zeros(Z.shape[1])
    rows = []
    for fam, name, score, keep, skip in variants(R, p, rk, Z, wr, mr, th):
        for N in (5, 10, 20):
            num, den = S.pick(score, keep, N, skip)
            st = S.stats(num, den)
            sea = {}
            for s, (a, b) in SEASONS.items():
                mm = (S.days >= a) & (S.days <= b)
                sea[s] = float(num[mm].sum() / den[mm].sum()) if den[mm].sum() else np.nan
            rows.append(dict(app=key, side=side, ranker=rk, fam=fam, var=name, N=N, dev=st["dev"][0], ndev=st["dev"][1], val=st["val"][0],
                             test=st["test"][0], ntest=st["test"][1], **sea))
    return rows


def screen_all(R):
    jobs = list(combos(R))
    with mp.get_context("fork").Pool(4) as pool:
        rows = sum(pool.map(screen_one, jobs, chunksize=1), [])
    D = pd.DataFrame(rows)
    NVAR["screen"] = len(D)
    log("screen cells", len(D))
    b = D[D["var"] == "base"]
    D = D.merge(b[["app", "side", "ranker", "N", "dev", "ndev", "val", "test"]].rename(
        columns={"dev": "bdev", "ndev": "bn", "val": "bval", "test": "btest"}), on=["app", "side", "ranker", "N"], how="left")
    for c in ("dev", "val", "test"):
        D["u_" + c] = 100 * (D[c] - D["b" + c])
    return D


def family_report(D):
    """robustness: average uplift (points of leg value) of each variant over every app/side/ranker/N cell."""
    X = D[(D["var"] != "base") & (D.ndev >= .5 * D.bn)]
    for app, g in X.groupby("app"):
        a = g.groupby(["fam", "var"])[["u_dev", "u_val", "u_test"]].mean().reset_index()
        keep = a[(a.u_dev > 0) & (a.u_test > 0) & ((a.u_val > 0) | a.u_val.isna())]
        keep = keep.assign(s=keep[["u_dev", "u_val", "u_test"]].min(axis=1)).sort_values("s", ascending=False)
        emit("family_robust", app=app, n=len(a), n_pos_all=len(keep), expected_by_chance=round(len(a) / (4 if app in ONE else 8)),
             top=[[r.fam, r["var"], round(r.u_dev, 2), round(r.u_val, 2) if r.u_val == r.u_val else None, round(r.u_test, 2)]
                  for _, r in keep.head(8).iterrows()])
    for fam, g in X.groupby("fam"):
        h = g.groupby("app")[["u_dev", "u_val", "u_test"]].mean()
        best = g.sort_values("u_dev", ascending=False).drop_duplicates(["app", "side", "ranker", "N"])   # dev-chosen per cell
        emit("family_mean", fam=fam, cells=len(g), mean_uplift={a: [r.u_dev, r.u_val, r.u_test] for a, r in h.iterrows()},
             devbest_mean={a: [float(v.u_dev.mean()), float(v.u_val.mean()), float(v.u_test.mean()), float((v.u_test > 0).mean())]
                           for a, v in best.groupby("app")})


def find(R, row, Z, wr, mr):
    for job in combos(R):
        key, side, rk, j, p, base = job
        if (key, side, rk) == (row.app, row.side, row.ranker):
            S = Screen(R, j, base, key)
            cand = S.M[S.per["dev"]][:, :40]
            th = np.quantile(Z[cand[cand >= 0]], .667, axis=0)
            for fam, name, score, keep, skip in variants(R, p, rk, Z, wr, mr, th):
                if fam == row.fam and name == row["var"]:
                    return job, S, (score, keep, skip), (base, None, 0)
    raise KeyError(row["var"])


def best_report(R, D, Z, wr, mr):
    """per app and idea group: the variant with the highest DEV leg value (needs >= 60% of the base legs); then val / test vs its base."""
    groups = {"idea1": ["penalty", "shrink_mkt", "drop_top", "filter_se", "filter_n"], "idea2": ["width_filter", "width_weight"],
              "idea4": ["timing"], "idea5": ["jump_filter", "jump_tilt"]}
    chosen = []
    for app in APPS:
        for gname, fams in groups.items():
            X = D[(D.app == app) & D.fam.isin(fams) & (D.ndev >= .6 * D.bn) & D.dev.notna()]
            if not len(X):
                continue
            row = X.sort_values("dev", ascending=False).iloc[0]
            job, S, v, b = find(R, row, Z, wr, mr)
            a_num, a_den = S.pick(v[0], v[1], row.N, v[2])
            b_num, b_den = S.pick(b[0], b[1], row.N, 0)
            res = dict(app=app, idea=gname, side=row.side, ranker=row.ranker, fam=row.fam, var=row["var"], N=int(row.N), tried=len(X),
                       dev=100 * row.dev, val=100 * row.val, test=100 * row.test, base_dev=100 * row.bdev, base_val=100 * row.bval,
                       base_test=100 * row.btest, uplift_val=boot_diff(a_num, a_den, b_num, b_den, S.per["val"]),
                       uplift_test=boot_diff(a_num, a_den, b_num, b_den, S.per["test"]))
            emit("best", **res)
            chosen.append((row, job, S, v, b, gname))
    return chosen


def null_penalty(R, D, Z):
    """shuffle the uncertainty columns within (app, day); redo the dev selection; compare the dev-chosen cell's dev and test uplift."""
    rng = np.random.default_rng(9)
    grp = pd.factorize(R.k + "|" + R.d)[0]
    order = np.lexsort((np.arange(len(R)), grp))
    for app in APPS:
        jobs = [j for j in combos(R) if j[0] == app and j[1] in ("both", "U")]
        if not jobs:
            continue
        scr = [(job, Screen(R, job[3], job[5], app)) for job in jobs]
        base = [S.stats(*S.pick(job[5], None, 10)) for job, S in scr]

        def search(Zs):
            best = (-9, 0, 0)
            for (job, S), bs in zip(scr, base):
                key, side, rk, j, p, b = job
                for jj in range(Zs.shape[1]):
                    for k in KS:
                        q = p - k * Zs[:, jj]
                        sc = q * R.m.values if rk in ("val", "pkv") else (q - R.c.values / R.m.values if rk == "edge" else q)
                        st = S.stats(*S.pick(sc, None, 10))
                        u = st["dev"][0] - bs["dev"][0]
                        if u > best[0]:
                            best = (u, st["test"][0] - bs["test"][0], st["val"][0] - bs["val"][0])
            return best
        real = search(Z)
        n = max(10, NPERM // 5)
        null = []
        for t in range(n):
            perm = np.lexsort((rng.random(len(R)), grp))
            Zs = np.empty_like(Z)
            Zs[order] = Z[perm]
            null.append(search(Zs))
        null = np.array(null)
        NVAR["null"] = NVAR.get("null", 0) + n
        emit("null_penalty", app=app, perms=n, real_dev=100 * real[0], real_val=100 * real[2], real_test=100 * real[1],
             null_dev_p50=100 * np.median(null[:, 0]), null_dev_p95=100 * np.quantile(null[:, 0], .95),
             p_dev=float((null[:, 0] >= real[0]).mean()), null_test_p95=100 * np.quantile(null[:, 1], .95), p_test=float((null[:, 1] >= real[1]).mean()))


# ================================================================== slips
def slips_stats(R, key, T, score, keep, N, skip, slate, G=40, full=True):
    app, cls, two = APPS[key]
    X = T.copy()
    s = score[X.rid.values].astype(float)
    if keep is not None:
        s = np.where(keep[X.rid.values], s, np.nan)
    days = sorted(X.d.unique())
    pool = FV.make_pool(X, s, days, slate)
    if skip:
        off, rows = pool["off"], pool["rows"]
        sel = np.ones(len(rows), bool)
        for i in range(len(off) - 1):
            sel[off[i]:off[i] + skip] = False
        cnt = np.array([sel[off[i]:off[i + 1]].sum() for i in range(len(off) - 1)])
        for k in ("rows", "pl", "tm", "gm"):
            pool[k] = pool[k][sel]
        pool["off"] = np.concatenate([[0], np.cumsum(cnt)]).astype(np.int64)
    days_a = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    status = R.status.values
    code_all = np.where(status == "W", 1, np.where(status == "L", 0, 2)).astype(np.int8)
    less_all = (R.side.values == "U")
    m_all = R.m.values
    out = {}
    ss = FV.STRUCTS[app] if full else [(two, 2), ("flex" if app != "fliff" else "max", 4)]
    for st, k in ss:
        g, d, legs = FV.build(pool, N, k, 1, G, False)
        if not len(g):
            continue
        v = FV.pay(app, st, code_all[legs], m_all[legs], less_all[legs])
        stake = FV.STAKE[app]
        Zs = [np.zeros((G, len(days))) for _ in range(4)]
        np.add.at(Zs[0], (g, d), stake)
        np.add.at(Zs[1], (g, d), stake * (v - 1))
        np.add.at(Zs[2], (g, d), 1)
        np.add.at(Zs[3], (g, d), (v > 1 + 1e-9).astype(float))
        r = FV.per_summaries(days_a, onegame, tuple(Zs))
        out[f"{st}{k}"] = (r, Zs, days_a)
    return out


def roi_diff(a, b, lo, hi, B=2000):
    """paired day-bootstrap of ROI(a) - ROI(b) (both = (rows, Zs, days))."""
    days = np.union1d(a[2], b[2])
    days = days[(days >= lo) & (days <= hi)]
    if len(days) < 5:
        return None

    def vec(x, i):
        v = np.zeros(len(days))
        pos = {d: j for j, d in enumerate(x[2])}
        col = x[1][i].mean(0)
        for t, d in enumerate(days):
            if d in pos:
                v[t] = col[pos[d]]
        return v
    Sa, Na, Sb, Nb = vec(a, 0), vec(a, 1), vec(b, 0), vec(b, 1)
    ix = np.random.default_rng(4).integers(0, len(days), (B, len(days)))
    d = Na[ix].sum(1) / np.maximum(Sa[ix].sum(1), 1e-9) - Nb[ix].sum(1) / np.maximum(Sb[ix].sum(1), 1e-9)
    return [100 * float(Na.sum() / max(Sa.sum(), 1e-9) - Nb.sum() / max(Sb.sum(), 1e-9)),
            100 * float(np.quantile(d, .025)), 100 * float(np.quantile(d, .975))]


def periods_slip(key):
    if key in ONE:
        return [("dev", "2026-07-01", "2026-11-23"), ("test", "2026-11-24", "2027-06-30")]
    return [("val", "2026-02-01", "2026-06-30"), ("test", "2026-07-01", "2027-06-30")]


def emit_slips(section, label, key, out, base, **tag):
    for st, x in out.items():
        r = x[0]
        rows = {p: r[p] for p in ("24-25", "25-26", "26-27", "dev", "val", "h1", "h2", "26a", "26b", "pooled") if p in r}
        diff = {p: roi_diff(x, base[st], lo, hi) for p, lo, hi in periods_slip(key)} if base and st in base else {}
        emit(section, name=label, app=key, struct=st, diff=diff, **tag, **rows)


def best_slips(R, CL, chosen, slate):
    cache = {}
    for row, job, S, v, b, gname in chosen:
        key = row.app
        T = R.loc[job[3], ["rid", "d", "nk", "prop", "line", "team", "game"]]
        ck = (key, row.side, row.ranker, int(row.N))
        if ck not in cache:
            cache[ck] = slips_stats(R, key, T, b[0], None, int(row.N), 0, slate)
            emit_slips("slip_base", f"{key} {row.side} {row.ranker} N{row.N}", key, cache[ck], None)
        out = slips_stats(R, key, T, v[0], v[1], int(row.N), v[2], slate)
        emit_slips("slip_var", f"{key} {row.side} {row.ranker} N{row.N} {row.fam} {row['var']}", key, out, cache[ck], idea=gname)
        NVAR["slips"] = NVAR.get("slips", 0) + len(out)


# ================================================================== idea 2 calibration, idea 5 cells, idea 4 calibration
def width_cells(R, wr):
    for app in APPS:
        i = (R.k == app).values & np.isfinite(wr) & R.hit.notna().values & R.pk.notna().values
        for t, lo, hi in (("narrow", -1, 1 / 3), ("mid", 1 / 3, 2 / 3), ("wide", 2 / 3, 2)):
            j = i & (wr > lo) & (wr <= hi)
            res = {}
            for p, m in periods(R.d.values, app).items():
                s = j & m
                if s.sum() < 100:
                    continue
                pk, pw, y = R.pk.values[s], np.nan_to_num(R.pw.values[s], nan=.5), R.hit.values[s]
                big = (pw - R.c.values[s] / R.m.values[s]) > 0
                res[p] = dict(n=int(s.sum()), width=float(R.width.values[s].mean()), hit_minus_mkt=100 * float((y - pk).mean()),
                              edge_legs=int(big.sum()), edge_value=100 * float(R.val.values[s][big].mean()) if big.sum() else None,
                              edge_hit_minus_p=100 * float((y - pw)[big].mean()) if big.sum() else None,
                              ll_win=float(-(y * np.log(np.clip(pw, .01, .99)) + (1 - y) * np.log(np.clip(1 - pw, .01, .99))).mean()))
            emit("width_cell", app=app, tercile=t, **res)


def timing_cells(R, mr):
    y = R.hit.values
    for app in APPS:
        for t, lo, hi in (("slow", -1, 1 / 3), ("mid", 1 / 3, 2 / 3), ("fast", 2 / 3, 2)):
            i = (R.k == app).values & (mr > lo) & (mr <= hi) & np.isfinite(y) & R.pl.notna().values & R.pw.notna().values
            res = {}
            for p, m in periods(R.d.values, app).items():
                s = i & m
                if s.sum() < 100:
                    continue
                out = dict(n=int(s.sum()), moved=float(np.abs(R.pl - R.pw)[s].mean()))
                for nm, col in (("win", R.pw), ("late", R.pl)):
                    q = np.clip(col.values[s], .01, .99)
                    edge = col.values[s] - R.c.values[s] / R.m.values[s] > 0
                    out["ll_" + nm] = float(-(y[s] * np.log(q) + (1 - y[s]) * np.log(1 - q)).mean())
                    out["edge_" + nm] = [int(edge.sum()), 100 * float(R.val.values[s][edge].mean()) if edge.sum() else None]
                res[p] = out
            emit("timing_cell", app=app, speed=t, **res)


PG = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "3pm", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
      "reb_ast": "combo", "stocks": "other"}


def jump_cells(R):
    rng = np.random.default_rng(12)
    pg = R["prop"].map(PG).fillna("other").values
    side = np.where(R.side.values == "O", 1, -1)
    val, hit, pk = R.val.values, R.hit.values, R.pk.values
    for app in APPS:
        ia = np.flatnonzero((R.k == app).values & np.isfinite(hit))
        if not len(ia):
            continue
        per = periods(R.d.values[ia], app)
        groups = {"all": np.ones(len(ia), bool), **{g: pg[ia] == g for g in ("pts", "reb", "ast", "3pm", "combo", "other")}}
        cols = {c: R[c].values[ia] for c in ("jp", "jm", "jrel")}
        thr = {"jp": (1, 1.5, 2, 2.5, 3, 4, 5), "jm": (1, 1.5, 2, 2.5, 3, 4, 5), "jrel": (.1, .15, .25, .4, .6)}
        grp = pd.factorize(R.d.values[ia] + "|" + R["prop"].values[ia])[0]
        order = np.argsort(grp, kind="stable")

        def cells(cols):
            for c, ts in thr.items():
                j = np.nan_to_num(cols[c])
                for t in ts:
                    big = np.abs(j) >= t - 1e-9
                    sg = np.sign(j) * side[ia]
                    for dirn, dm in (("up", j > 0), ("down", j < 0), ("any", np.ones(len(j), bool))):
                        for act, am in (("follow", sg > 0), ("fade", sg < 0)):
                            base = big & dm & am
                            for gn, gm in groups.items():
                                yield (c, t, dirn, act, gn), base & gm

        def search(cols, keep_all):
            rows = []
            for key, s in cells(cols):
                d = s & per["dev"]
                if d.sum() < (150 if app not in ONE else 100):
                    continue
                dv = val[ia[d]].mean()
                rows.append((dv, key, s))
            rows.sort(key=lambda x: -x[0])
            return rows if keep_all else rows[:1]
        rows = search(cols, True)
        NVAR["jump_cells"] = NVAR.get("jump_cells", 0) + len(rows)

        def desc(s):
            out = {}
            for p, m in per.items():
                x = ia[s & m]
                if len(x) >= 30:
                    day = R.d.values[x]
                    u, inv = np.unique(day, return_inverse=True)
                    S, N = np.bincount(inv, val[x]), np.bincount(inv).astype(float)
                    ix = rng.integers(0, len(u), (1000, len(u)))
                    b = S[ix].sum(1) / N[ix].sum(1)
                    out[p] = [len(x), 100 * float(val[x].mean()), 100 * float(np.quantile(b, .025)), 100 * float(np.quantile(b, .975)),
                              100 * float(hit[x].mean()), 100 * float(np.nanmean(pk[x]))]
            return out
        ctl = {p: [int(m.sum()), 100 * float(val[ia[m]].mean()), 100 * float(hit[ia[m]].mean())] for p, m in per.items() if m.any()}
        both = []
        for dv, key, s in rows:
            tv = val[ia[s & per["test"]]]
            vv = val[ia[s & per["val"]]]
            if dv > 0 and len(tv) >= 30 and tv.mean() > 0 and (app in ONE or (len(vv) >= 30 and vv.mean() > 0)):
                both.append((min(dv, tv.mean(), vv.mean() if len(vv) else dv), key, s))
        both.sort(key=lambda x: -x[0])
        emit("jump_summary", app=app, cells=len(rows), dev_positive=sum(1 for r in rows if r[0] > 0), pos_all_periods=len(both), control=ctl)
        for dv, key, s in rows[:5]:
            emit("jump_devtop", app=app, cell=list(key), **desc(s))
        for _, key, s in both[:4]:
            emit("jump_allpos", app=app, cell=list(key), **desc(s))
        for key in (("jp", 2, "up", "fade", "all"), ("jp", 2, "down", "fade", "all"), ("jp", 2, "any", "fade", "all"),
                    ("jp", 2, "any", "follow", "all"), ("jm", 2, "any", "fade", "all"), ("jm", 2, "any", "follow", "all")):
            for k2, s in cells(cols):
                if k2 == key:
                    emit("jump_ref", app=app, cell=list(key), **desc(s))
                    break
        if rows:
            real = rows[0][0]
            null = []
            for t in range(max(20, NPERM // 2)):
                perm = np.lexsort((rng.random(len(ia)), grp))
                sh = {}
                for c, x in cols.items():
                    y = np.empty_like(x)
                    y[order] = x[perm]
                    sh[c] = y
                r = search(sh, False)
                null.append(r[0][0] if r else -1)
            emit("jump_null", app=app, perms=len(null), real_dev_best=100 * real, null_p50=100 * float(np.median(null)),
                 null_p95=100 * float(np.quantile(null, .95)), p=float(np.mean(np.array(null) >= real)))


# ================================================================== idea 3: online blends
def lg(p):
    p = np.clip(p, .02, .98)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def online(R):
    """experts' probabilities (side-oriented). day-forward: the blend of day d uses only days < d."""
    X = R[R.hit.notna() & R.pw.notna() & R.pk.notna()].sort_values(["d", "k", "nk", "prop", "line", "side"]).copy()
    pw, pk = X.pw.values.astype(float), X.pk.values.astype(float)
    po = np.where(X.side.values == "O", X.p_adj.values, 1 - X.p_adj.values).astype(float)
    E = {"pw": pw, "pk": pk, "pa": np.where(np.isfinite(po), po, pw), "pb": np.where(X.pb.notna(), X.pb.values, pw),
         "hr10": (np.nan_to_num(X.hr10.values.astype(float), nan=.5) * 10 + 5) / 20,
         "hrs": np.where(X.hr_season.notna(), X.hr_season.values, .5).astype(float),
         "pin": np.where(X.p_pin.notna(), X.p_pin.values, pk).astype(float), "dk": np.where(X.p_dk.notna(), X.p_dk.values, pk).astype(float),
         "fd": np.where(X.p_fd.notna(), X.p_fd.values, pk).astype(float)}
    sets = {"core": ["pw", "pk"], "full": ["pw", "pk", "pa", "pb", "hr10", "hrs"], "books": ["pw", "pk", "pin", "dk", "fd"]}
    y = X.hit.values
    day = pd.factorize(X.d)[0]
    nd = day.max() + 1
    st = X["prop"].map(PG).fillna("other").values
    groupings = {"global": np.zeros(len(X), int), "app": pd.factorize(X.k)[0], "app_stat": pd.factorize(X.k + "|" + st)[0],
                 "app_side": pd.factorize(X.k + "|" + X.side)[0]}
    methods = [("hedge_p", eta, 1.) for eta in (.001, .003, .01, .03, .1, .3, 1.)]
    methods += [("hedge_l", eta, 1.) for eta in (.003, .01, .03, .1, .3)]
    methods += [("hedge_p", eta, g) for eta in (.01, .1, .3) for g in (.99, .97)]
    methods += [("ons", lam, g) for lam in (10., 100., 1000., 10000.) for g in (1., .99, .97)]
    jobs = [(sn, gn, mt) for sn in sets for gn in groupings for mt in methods]
    G.update(E=E, y=y, day=day, nd=nd, sets=sets, groupings=groupings)
    keys = X.k.values
    dstr = X.d.values
    per = {"dev": np.zeros(len(X), bool), "val": np.zeros(len(X), bool), "test": np.zeros(len(X), bool)}
    for k in APPS:
        i = keys == k
        for p, m in periods(dstr[i], k).items():
            per[p][i] = m
    G.update(per=per, keys=keys)
    with mp.get_context("fork").Pool(4) as pool:
        preds = pool.map(online_one, jobs, chunksize=4)
    NVAR["online"] = len(jobs)

    def ll(q):
        q = np.clip(q, .01, .99)
        return -(y * np.log(q) + (1 - y) * np.log(1 - q))
    base = {"pw": ll(pw), "pk": ll(pk), "half": ll((pw + pk) / 2)}
    for sn, cols in sets.items():            # static logistic blend fitted once on dev, per app
        q = pw.copy()
        A = np.column_stack([np.ones(len(X))] + [lg(E[c]) for c in cols])
        for k in APPS:
            i = keys == k
            tr = i & per["dev"]
            if tr.sum() < 500:
                continue
            w = np.zeros(A.shape[1]); w[1] = 1
            for _ in range(15):
                p = sig(A[tr] @ w)
                H = (A[tr] * (p * (1 - p))[:, None]).T @ A[tr] + 10 * np.eye(len(w))
                w -= np.linalg.solve(H, A[tr].T @ (p - y[tr]) + 10 * (w - np.eye(len(w))[1]))
            q[i] = sig(A[i] @ w)
        base["static_" + sn] = ll(q)
        G.setdefault("static", {})["static_" + sn] = q
    L = [ll(q) for q in preds]
    for k in APPS:
        i = keys == k
        if not i.any():
            continue
        m = {p: i & v for p, v in per.items()}
        ref = {n: {p: float(v[mm].mean()) for p, mm in m.items() if mm.any()} for n, v in base.items()}
        best = min(range(len(jobs)), key=lambda t: L[t][m["dev"]].mean())
        best_fixed = min(base, key=lambda n: ref[n]["dev"])

        def paired(a, b, mm):
            u, inv = np.unique(dstr[mm], return_inverse=True)
            if len(u) < 5:
                return None
            A, N = np.bincount(inv, (a - b)[mm]), np.bincount(inv).astype(float)
            ix = np.random.default_rng(2).integers(0, len(u), (2000, len(u)))
            z = A[ix].sum(1) / N[ix].sum(1)
            return [1000 * float(A.sum() / N.sum()), 1000 * float(np.quantile(z, .025)), 1000 * float(np.quantile(z, .975))]
        beat = {p: sum(1 for t in range(len(jobs)) if L[t][mm].mean() < ref[best_fixed][p]) for p, mm in m.items() if mm.any()}
        emit("online_ll", app=k, n={p: int(mm.sum()) for p, mm in m.items()}, fixed=ref, best_fixed=best_fixed, best_online=list(map(str, jobs[best])),
             best_online_ll={p: float(L[best][mm].mean()) for p, mm in m.items() if mm.any()},
             x1000_online_minus_fixed={p: paired(L[best], base[best_fixed], m[p]) for p in m if m[p].any()},
             x1000_online_minus_pw={p: paired(L[best], base["pw"], m[p]) for p in m if m[p].any()}, n_beating_fixed=beat)
        G.setdefault("best_online", {})[k] = (best, best_fixed)
    for gn in groupings:
        t = [j for j, job in enumerate(jobs) if job[1] == gn]
        b = min(t, key=lambda j: L[j][per["dev"]].mean())
        emit("online_group", grouping=gn, best=list(map(str, jobs[b])), ll={p: float(L[b][v].mean()) for p, v in per.items() if v.any()})
    # as rankers: top-10 value screen with dev-chosen online blend and best fixed blend, then slips for the app
    for k, (b, bf) in G["best_online"].items():
        q = np.full(len(R), np.nan)
        q[X.index.values] = preds[b]
        fx = np.full(len(R), np.nan)
        fx[X.index.values] = {"pw": pw, "pk": pk, "half": (pw + pk) / 2}.get(bf, G["static"].get(bf))
        yield k, q, fx


def online_one(job):
    sn, gn, (kind, a, gam) = job
    E, y, day, nd = G["E"], G["y"], G["day"], G["nd"]
    cols = G["sets"][sn]
    P = np.column_stack([E[c] for c in cols])
    grp = G["groupings"][gn]
    ng = grp.max() + 1
    out = np.empty(len(y))
    order = np.lexsort((grp, day))
    key = day[order] * ng + grp[order]
    cut = np.flatnonzero(np.r_[True, key[1:] != key[:-1], True])
    ne = len(cols)
    if kind.startswith("hedge"):
        Q = np.clip(P, .02, .98)
        loss = -(y[:, None] * np.log(Q) + (1 - y[:, None]) * np.log(1 - Q))
        loss = loss - loss[:, :1]
        cum = np.zeros((ng, ne))
    else:
        A = lg(P)
        w0 = np.zeros(ne); w0[0] = 1
        W = np.tile(w0, (ng, 1))
        H = np.zeros((ng, ne, ne))
        I = np.eye(ne)
    for s, e in zip(cut[:-1], cut[1:]):
        i = order[s:e]
        g = grp[i[0]]
        if kind.startswith("hedge"):
            z = -a * cum[g]
            w = np.exp(z - z.max()); w /= w.sum()
            out[i] = P[i] @ w if kind == "hedge_p" else sig(lg(P[i]) @ w)
            cum[g] = gam * cum[g] + loss[i].sum(0)
        else:
            x = A[i]
            p = sig(x @ W[g])
            out[i] = p
            H[g] = gam * H[g] + (x * (p * (1 - p))[:, None]).T @ x
            W[g] -= np.linalg.solve(H[g] + a * I, x.T @ (p - y[i]) + (1 - gam) * a * (W[g] - w0))
    return out


def online_rankers(R, blends, slate):
    for k, q, fx in blends:
        for side in ("both", "U"):
            i = np.flatnonzero((R.k == k).values & np.isfinite(q))
            if side != "both":
                i = i[R.side.values[i] == side]
            flat = k in ("PP", "BE")
            m = np.ones(len(R)) if flat else R.m.values
            sc = {"online": q * m, "fixed": fx * m, "pw": R.pw.values * m}
            S = Screen(R, i, sc["pw"], k)
            picks = {n: S.pick(v, None, 10) for n, v in sc.items()}
            res = {n: {p: 100 * s[0] for p, s in S.stats(*pk).items() if s[1]} for n, pk in picks.items()}
            emit("online_top10", app=k, side=side, value=res,
                 online_minus_fixed={p: boot_diff(*picks["online"], *picks["fixed"], mm) for p, mm in S.per.items() if mm.any()},
                 online_minus_pw={p: boot_diff(*picks["online"], *picks["pw"], mm) for p, mm in S.per.items() if mm.any()})
            T = R.loc[i, ["rid", "d", "nk", "prop", "line", "team", "game"]]
            a = slips_stats(R, k, T, sc["online"], None, 10, 0, slate, full=False)
            b = slips_stats(R, k, T, sc["fixed"], None, 10, 0, slate, full=False)
            emit_slips("online_slips", f"{k} {side} online", k, a, b)


# ================================================================== elected sets
def elected(R, Z, wr, conn_url):
    import psycopg
    import research_x2_slate8 as E8
    S7 = E8.S7
    conn = psycopg.connect(conn_url, autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    conn.execute("SET max_parallel_workers_per_gather = 0")
    W_ = "app{} AND side='U' AND game_date>='{{a}}' AND game_date<'{{b}}'"
    E8.SQL_UDV = ("WITH l AS MATERIALIZED (SELECT game_date,name_key,prop,line,side,mult,team,game_id FROM nba_research.x2_legs WHERE "
                  + W_.format("='underdog'") + " AND playable IS NOT FALSE AND is_alt IS NOT TRUE AND line_type IN ('regular','lower_payout','higher_payout')"
                  " AND line>0 AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE))),"
                  " s AS MATERIALIZED (SELECT game_date,name_key,prop,line,side,status,combo_status FROM nba_research.x2_settle_legs WHERE " + W_.format("='underdog'") + "),"
                  " f AS MATERIALIZED (SELECT game_date,nk_id,prop_id,line,side,p_win FROM nba_research.x2_final2_scores WHERE " + W_.format("=1") + ")"
                  " SELECT concat_ws('|',l.game_date,l.name_key,l.prop,l.line,coalesce(l.mult,1),coalesce(l.team,''),coalesce(l.game_id,''),coalesce(s.combo_status,s.status),coalesce(round(f.p_win::numeric,6)::text,''))"
                  " FROM l JOIN s ON s.game_date=l.game_date AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side"
                  " JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key JOIN nba_research.x2_final2_props p ON p.prop=l.prop"
                  " JOIN f ON f.game_date=l.game_date AND f.nk_id=n.nk_id AND f.prop_id=p.prop_id AND f.line=l.line AND f.side=l.side")
    udv = E8.raw_udv(conn)
    E8.GR.update(E8.raw_grades(conn))
    pools, slate = E8.load("drop", conn, udv)
    days = S7.season_days(slate)
    D = E8.sets()
    names = {"UV2": "UV 2-pick", "UVF4r": "UV Flex-4", "F2": "Fliff top10", "F3": "Fliff favourites", "P5a": "PP anchor 3P",
             "P5b": "PP anchor 4F", "S1": "Sleeper S1"}
    short = {"prizepicks": "PP", "underdog": "UD", "sleeper": "SL", "fliff": "FL", "betr": "BE"}
    ix = {}
    for i, t in enumerate(zip(R.d.values, R.app.values, R.nk.values, R["prop"].values, R.l2.values, R.side.values)):
        ix[t] = i
    pkey = {D[k].pool for k in names}
    emit("elected_match", pools={p: round(float(np.mean([(d, l.app, l.nk, l.prop, round(l.line, 2), l.side) in ix
                                                        for d, v in pools[p].items() for l in v[:15]])), 3) for p in pkey})
    raw = {"width": R.width.values, "wr": wr, "nb": R.n_books.values.astype(float), "gp": R.gp.values.astype(float),
           "disp": R.disp.values, "pw": R.pw.values.astype(float), "pk": R.pk.values, "jp": R.jp.values, "jm": R.jm.values,
           "minsw": (np.abs(R.min5 - R.min10) / (R.min10 + 1)).values.astype(float)}
    cols = {n: j for j, n in enumerate(SE_NAMES)}

    def row(d, l):
        return ix.get((d, l.app, l.nk, l.prop, round(l.line, 2), l.side))

    def filt(pool, f):
        out = {}
        for d, v in pool.items():
            out[d] = [l for l in v if (lambda i: i is None or f(i, l))(row(d, l))]
        return out

    def reorder(pool, col, lam, zz):
        out = {}
        for d, v in pool.items():
            key = [r + lam * (zz[i, col] if (i := row(d, l)) is not None else 0.0) for r, l in enumerate(v)]
            out[d] = [v[j] for j in np.argsort(key, kind="stable")]
        return out

    def uvz(pool, col, k, zz):
        out = {}
        for d, v in pool.items():
            key = []
            for l in v:
                i = row(d, l)
                p = raw["pw"][i] if i is not None else 0.0
                key.append(-(p - k * (zz[i, col] if i is not None else 0.0)) * l.m)
            out[d] = [v[j] for j in np.argsort(key, kind="stable")]
        return out

    def pool_variants(nm, pool):
        for s in (1, 2, 3):
            yield "drop_top", f"skip:{s}", {d: v[s:] for d, v in pool.items()}
        sj = lambda i, l: (np.sign(np.nan_to_num(raw["jp"][i])) * (1 if l.side == "O" else -1)) if abs(np.nan_to_num(raw["jp"][i])) >= 2 else 0
        fl = [("width_narrow_mid", lambda i, l: not (raw["wr"][i] > 2 / 3)), ("width_narrow_half", lambda i, l: not (raw["wr"][i] > .5)),
              ("width_wide", lambda i, l: raw["wr"][i] > 1 / 3), ("width<=.07", lambda i, l: not (raw["width"][i] > .07)),
              ("disp<=.02", lambda i, l: not (raw["disp"][i] > .02)), ("disp<=.012", lambda i, l: not (raw["disp"][i] > .012)),
              ("nb>=3", lambda i, l: not (raw["nb"][i] < 3)), ("nb>=4", lambda i, l: not (raw["nb"][i] < 4)),
              ("gp>=10", lambda i, l: not (raw["gp"][i] < 10)), ("gp>=20", lambda i, l: not (raw["gp"][i] < 20)),
              ("minsw<=.15", lambda i, l: not (raw["minsw"][i] > .15)), ("mm<=.02", lambda i, l: not (abs(raw["pw"][i] - raw["pk"][i]) > .02)),
              ("mm<=.05", lambda i, l: not (abs(raw["pw"][i] - raw["pk"][i]) > .05)),
              ("jump2_drop_any", lambda i, l: sj(i, l) == 0), ("jump2_drop_follow", lambda i, l: sj(i, l) <= 0),
              ("jump2_drop_fade", lambda i, l: sj(i, l) >= 0)]
        for n, f in fl:
            yield "filter", n, filt(pool, f)
        for n, j in cols.items():
            for lam in (1, 2, 4, 8, 16):
                yield "reorder", f"{n}:{lam}", reorder(pool, j, lam, Z)
            if nm.startswith("UV"):
                for k in KS:
                    yield "uv_penalty", f"{n}:{k}", uvz(pool, j, k, Z)

    def run_one(job):
        sk, pool, G = job
        sd = D[sk].but(pool="_v")
        nm, Zs, _ = E8.run([(sk, sd)], {"_v": pool}, slate, G, days)
        z = Zs["today"]
        return [z[k][0] for k in "SNCW"], [Zs["paid"][k][0] for k in "SNCW"]

    days_a = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])

    def roi(z, lo, hi):
        m = (days_a >= lo) & (days_a <= hi)
        s = z[0][:, m].sum()
        return float(z[1][:, m].sum() / s) if s else np.nan
    global _ELECT
    for sk, label in names.items():
        sd = D[sk]
        pool = pools[sd.pool]
        one = sk not in ("UV2", "UVF4r")
        dev = ("2026-07-01", "2026-11-23") if one else ("2024-07-01", "2026-01-31")
        val = None if one else ("2026-02-01", "2026-06-30")
        test = ("2026-11-24", "2027-06-30") if one else ("2026-07-01", "2027-06-30")
        jobs = [("base", "base", pool)] + list(pool_variants(sk, pool))
        _ELECT = (run_one, [(sk, p, 15) for _, _, p in jobs])
        with mp.get_context("fork").Pool(4) as mpool:
            res = mpool.map(_elect_call, range(len(jobs)), chunksize=2)
        NVAR["elected"] = NVAR.get("elected", 0) + len(jobs)
        base_slips = res[0][0][2].sum()
        rows = []
        for (fam, n, p), r in zip(jobs, res):
            z = r[0]
            rows.append(dict(fam=fam, var=n, dev=roi(z, *dev), val=roi(z, *val) if val else np.nan, test=roi(z, *test),
                             slips=float(z[2].sum() / max(base_slips, 1))))
        T = pd.DataFrame(rows)
        b = T.iloc[0]
        c = T[(T.index > 0) & (T.slips >= .6) & T.dev.notna()]
        pos = c[(c.dev > b.dev) & (c.test > b.test) & ((c.val > b.val) | c.val.isna())]
        emit("elected_summary", set=label, tried=len(c), better_all_periods=len(pos), expected_by_chance=round(len(c) / (4 if one else 8)),
             base={"dev": 100 * b.dev, "val": 100 * b.val, "test": 100 * b.test},
             family_mean_uplift={f: [100 * float((g.dev - b.dev).mean()), 100 * float((g.val - b.val).mean()), 100 * float((g.test - b.test).mean())]
                                 for f, g in c.groupby("fam")})
        winners = c.sort_values("dev", ascending=False).drop_duplicates("fam")
        for t, w in winners.iterrows():
            _ELECT = (run_one, [(sk, jobs[0][2], 60), (sk, jobs[t][2], 60)])
            rb, rv = _elect_call(0), _elect_call(1)
            a, bb = (None, rv[0], days_a), (None, rb[0], days_a)
            diff = {p: roi_diff(a, bb, *rng_) for p, rng_ in (("dev", dev), ("val", val), ("test", test)) if rng_}
            full = {}
            for tab, z in (("today", rv[0]), ("paid", rv[1])):
                if tab == "paid" and np.allclose(rv[0][1], rv[1][1]):
                    continue
                for p, lo, hi in FV.PER:
                    mm = (days_a >= lo) & (days_a <= hi)
                    act = np.flatnonzero((z[0] > 0).any(0))
                    mm &= (np.arange(len(days)) >= act[0]) & (np.arange(len(days)) <= act[-1])
                    if p in ("24-25", "25-26", "26-27", "26a", "26b", "h1", "h2", "pooled") and mm.any() and (z[0][:, mm] > 0).any():
                        r = FV.summarize(days_a[mm], onegame[mm], z[0][:, mm], z[1][:, mm], z[2][:, mm], z[3][:, mm])
                        if r:
                            full[f"{tab}:{p}"] = r
            emit("elected_best", set=label, fam=w.fam, var=w["var"], slips_ratio=w.slips, diff=diff, **full)
        # null for the best reorder / penalty: shuffle the uncertainty within each day
        cr = c[c.fam.isin(["reorder", "uv_penalty"])]
        if len(cr):
            w = cr.sort_values("dev", ascending=False).iloc[0]
            col, amt = w["var"].split(":")
            rng = np.random.default_rng(17)
            grp = pd.factorize(R.k + "|" + R.d)[0]
            order = np.lexsort((np.arange(len(R)), grp))
            sj_ = []
            for t in range(40):
                perm = np.lexsort((rng.random(len(R)), grp))
                Zs = np.empty_like(Z)
                Zs[order] = Z[perm]
                p = uvz(pool, cols[col], float(amt), Zs) if w.fam == "uv_penalty" else reorder(pool, cols[col], float(amt), Zs)
                sj_.append((sk, p, 15))
            _ELECT = (run_one, sj_)
            with mp.get_context("fork").Pool(4) as mpool:
                nr = mpool.map(_elect_call, range(len(sj_)))
            nd_ = np.array([roi(r[0], *dev) - b.dev for r in nr])
            nt = np.array([roi(r[0], *test) - b.test for r in nr])
            emit("elected_null", set=label, var=w["var"], real_dev=100 * (w.dev - b.dev), null_dev_p95=100 * float(np.quantile(nd_, .95)),
                 p_single_dev=float((nd_ >= w.dev - b.dev).mean()), real_test=100 * (w.test - b.test),
                 null_test_p95=100 * float(np.quantile(nt, .95)), p_test=float((nt >= w.test - b.test).mean()), searched=len(cr))
        log("elected", sk, len(jobs))


_ELECT = None


def _elect_call(i):
    f, a = _ELECT
    return f(a[i])


def save(c, t="x2_idea9a_out"):
    if os.environ.get("ONLY") == "elected":
        t = "x2_idea9a_el"
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {NS}{t}")
        cur.execute(f"CREATE TABLE {NS}{t} (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {NS}{t} (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    log("saved", len(OUT))


def analyse(c, L, slate, disc, fs, E, Y, W):
    FV.check_settlement(300)
    C = FV.breakevens()
    _, CL = FV.prep(L, disc, fs)
    R = features(CL, E, Y, W)
    R = add_value(R, C)
    R = jumps(R)
    Z = se_matrix(R)
    wr = width_rank(R)
    mr = move_rate(R)
    G.update(R=R, Z=Z, wr=wr, mr=mr)
    log("features done", len(R))
    D = screen_all(R)
    family_report(D)
    chosen = best_report(R, D, Z, wr, mr)
    log("best done")
    width_cells(R, wr)
    timing_cells(R, mr)
    jump_cells(R)
    log("cells done")
    emit("nvar", **NVAR)
    save(c)
    best_slips(R, CL, chosen, slate)
    log("slips done")
    save(c)
    if "online" not in SKIP:
        online_rankers(R, list(online(R)), slate)
        log("online done")
        save(c)
    null_penalty(R, D, Z)
    log("null done")
    save(c)
    return R, Z, wr


def main():
    import research_x2_final as F
    c, L, slate, disc, fs, E, Y, W = load()
    if os.environ.get("ONLY") == "elected":
        _, CL = FV.prep(L, disc, fs)
        R = jumps(add_value(features(CL, E, Y, W), FV.breakevens()))
        Z, wr = se_matrix(R), width_rank(R)
    else:
        R, Z, wr = analyse(c, L, slate, disc, fs, E, Y, W)
    if "elected" not in SKIP:
        elected(R, Z, wr, os.environ["DATABASE_URL"])
    emit("nvar", **NVAR)
    c2 = F.conn()
    save(c2)
    log("DONE")


if __name__ == "__main__":
    main()
