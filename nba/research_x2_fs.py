#!/usr/bin/env python3
"""X2 FS: independent attempt to BREAK the Fliff / Sleeper price-aware-EV slip results (X2_PORT_R1, X2_APPS3_R1).
Own pool loader, own strict sportsbook devig, own slip composer and statistics. research_x2_apps3 is imported ONLY to
recompute the published probability p_r1 (load + recal); research_x2_pricing for payouts. Research only.
Writes only nba_research.x2_fs_out / x2_fs_picks."""
import os, sys, re, json, time, unicodedata
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR
import research_x2_final as F
import research_x2_apps3 as A3
from scipy.special import expit

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
LO, HI = "2026-10-20", "2026-12-23"
PER = {"all": ("2026-10-27", "2026-12-22"), "octnov": ("2026-10-27", "2026-11-30"), "dec": ("2026-12-01", "2026-12-22"),
       "dec23": ("2026-12-01", "2026-12-23")}
APPS = ["fliff", "sleeper"]; STAKE = {"fliff": 10., "sleeper": 5.}
DRAWS = int(os.environ.get("DRAWS", "300")); BOOT = 4000
OUT = []
def emit(section, variant, app, **r):
    def cl(v):
        if isinstance(v, (np.floating, float)): return None if not np.isfinite(v) else round(float(v), 5)
        if isinstance(v, np.integer): return int(v)
        if isinstance(v, np.bool_): return bool(v)
        return v
    OUT.append((section, variant, app, json.dumps({k: cl(v) for k, v in r.items()}, default=str)))
    print("R|", section, variant, app, OUT[-1][3], flush=True)

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s))

c = F.conn()
def q(sql): return F.q(c, sql)

# ------------------------------------------------------------------ legs (own loader)
L = q(f"""SELECT game_date::text d, app, name_key nk, prop, line, side, line_type lt, mult, team, opp, game_id game, p_mkt,
  extract(epoch from snapshot_ts) ts, extract(epoch from commence_time) tip, late_capture, won, void::int void,
  hr10, hr20, hr_season, mean20, sd20, min5, min10, gp
  FROM nba_research.x2_legs WHERE app IN ('fliff','sleeper') AND playable AND line_type<>'promo' AND game_date BETWEEN '{LO}' AND '{HI}'""")
L["line"] = L.line.astype(float).round(2)
KEY = ["d", "app", "nk", "prop", "line", "side"]
L = L.sort_values(KEY, kind="stable").drop_duplicates(KEY).reset_index(drop=True)
log("legs", len(L))
S = q(f"""SELECT game_date::text d, app, name_key nk, prop, line, side, status, flags FROM nba_research.x2_settle_legs
  WHERE app IN ('fliff','sleeper') AND game_date BETWEEN '{LO}' AND '{HI}'""")
S["line"] = S.line.astype(float).round(2); S = S.drop_duplicates(KEY)
L = L.merge(S, on=KEY, how="left")
box = np.where(L.void == 1, "V", np.where(L.won == 1, "W", np.where(L.won == 0, "L", None)))
L["st"] = L.status.where(L.status.notna(), pd.Series(box, index=L.index))
emit("meta", "-", "-", legs=len(L), settle_missing=int(L.status.isna().sum()), status_differs_box=int(((L.status.notna()) & (L.status != box) & pd.notna(box)).sum()))

# ------------------------------------------------------------------ sportsbook rows: own devig, all vs strict (<= board snapshot)
MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "points_rebounds_assists": "pra",
      "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "double_double": "double_double",
      "steals": "steals", "blocks": "blocks", "blocks_steals": "stocks"}
B = q(f"""SELECT game_date::text d, bookmaker bk, market_key mk, side, line, price, player, extract(epoch from snapshot_ts) bts,
  length(event_id) el FROM nba_market.board_snapshots WHERE game_date BETWEEN '{LO}' AND '{HI}' AND snapshot_label='window'
  AND length(event_id) IN (16,32)""")
log("book rows", len(B))
B["alt"] = B.mk.str.endswith("_alternate")
B["prop"] = B.mk.str.replace("^player_", "", regex=True).str.replace("_alternate$", "", regex=True).map(MK)
nm = {p: norm(p) for p in B.player.unique()}; B["nk"] = B.player.map(nm)
B = B[B.prop.notna() & B.line.notna() & B.price.notna()].copy()
B["line"] = B.line.astype(float).round(2)
B = B[~((B.bk == "bovada") & (B.el == 16) & (B.d <= "2026-11-04") & B.prop.isin(["points", "rebounds", "assists"]))]
def decimal(pr):
    pr = np.asarray(pr, float)
    return np.where(pr >= 100, 1 + pr / 100, np.where(pr <= -100, 1 + 100 / np.where(pr == 0, 1, -pr), pr))
B["imp"] = 1 / decimal(B.price)
B["s"] = B.side.str[0].str.upper()
B = B[B.s.isin(["O", "U"]) & (B.imp > 0) & (B.imp < 1)]
k5 = ["d", "nk", "prop", "line", "bk"]
B = B.sort_values(k5 + ["s", "el", "alt", "bts"], ascending=[True] * 5 + [True, False, True, False], kind="stable")
B = B.drop_duplicates(k5 + ["el", "s"])
P = B.pivot_table(index=k5 + ["el"], columns="s", values=["imp", "bts"], aggfunc="first").dropna()
P.columns = [a + b for a, b in P.columns]; P = P.reset_index()
P = P.sort_values(k5 + ["el"], ascending=[True] * 5 + [False]).drop_duplicates(k5)     # Odds API (32) before ParlayAPI (16)
P["po"] = P.impO / (P.impO + P.impU); P["qts"] = np.maximum(P.btsO, P.btsU)
log("two-sided quotes", len(P))
J = L[["d", "nk", "prop", "line", "side", "app", "ts"]].reset_index().merge(P[["d", "nk", "prop", "line", "bk", "po", "qts"]], on=["d", "nk", "prop", "line"], how="inner")
J["p"] = np.where(J.side == "O", J.po, 1 - J.po)
L["p_all"] = J.groupby("index").p.mean().reindex(L.index)
Js = J[J.qts <= J.ts]
L["p_strict_own"] = Js.groupby("index").p.mean().reindex(L.index)
L["n_all"] = J.groupby("index").size().reindex(L.index).fillna(0)
L["n_strict"] = Js.groupby("index").size().reindex(L.index).fillna(0)
L["p_strict"] = np.where(L.p_mkt.isna(), np.nan, np.where(L.n_strict == 0, np.nan, np.where(L.n_strict == L.n_all, L.p_mkt, L.p_strict_own)))
L["lag_min"] = (J.groupby("index").qts.median().reindex(L.index) - L.ts) / 60
for a in APPS:
    s = L[L.app == a]
    both = s[s.p_mkt.notna() & s.p_all.notna()]
    emit("price_check", "-", a, legs=len(s), stored_priced=int(s.p_mkt.notna().sum()), own_priced=int(s.p_all.notna().sum()), both=len(both),
         mae=float((both.p_mkt - both.p_all).abs().mean()), within01=float(((both.p_mkt - both.p_all).abs() < .01).mean()),
         strict_priced=int(s.p_strict.notna().sum()), med_lag_min=float(s.lag_min.median()))
    for d0, d1, nmx in (("2026-10-20", "2026-11-21", "to1121"), ("2026-11-22", HI, "from1122")):
        z = s[(s.d >= d0) & (s.d <= d1)]
        emit("price_check_period", nmx, a, stored_priced=int(z.p_mkt.notna().sum()), strict_priced=int(z.p_strict.notna().sum()), med_lag_min=float(z.lag_min.median()))
mm = B[~B.alt].groupby(["d", "nk", "prop", "bk"]).line.median().groupby(level=[0, 1, 2]).median().rename("bk_main").reset_index()
L = L.merge(mm, on=["d", "nk", "prop"], how="left")
L["gap"] = np.where(L.side == "O", L.bk_main - L.line, L.line - L.bk_main)     # >0: app line easier than the books' main line
del B, J, Js

# ------------------------------------------------------------------ injury news around the board
I = q(f"""SELECT game_date::text d, team, player_name pn, status, extract(epoch from snapshot_ts) rts FROM nba_daily.injury_report_snapshots
  WHERE game_date BETWEEN '{LO}' AND '{HI}' AND player_name IS NOT NULL""")
I["nk"] = [norm(" ".join(reversed(x.split(", ", 1)))) if isinstance(x, str) else "" for x in I.pn]
tm = L[["d", "nk", "team"]].drop_duplicates().merge(I[["d", "nk", "team"]].drop_duplicates(), on=["d", "nk"], suffixes=("", "_full"))
tm = tm.dropna(subset=["team", "team_full"])
T2 = tm.groupby("team_full").team.agg(lambda x: x.value_counts().index[0]).to_dict()
I["ab"] = I.team.map(T2)
I = I.sort_values("rts")
pst = {k: (g.rts.values, g.status.values) for k, g in I.groupby(["d", "nk"])}
ev = {}
for (d, ab), g in I.groupby(["d", "ab"]):
    out = []
    for n, h in g.groupby("nk"):
        prev = None
        for t, s_ in zip(h.rts.values, h.status.values):
            if prev is not None and s_ != prev and ("Out" in (s_, prev)): out.append((t, n, s_))
            prev = s_
    ev[(d, ab)] = out
def at(k, t):
    v = pst.get(k)
    if v is None: return "none"
    i = np.searchsorted(v[0], t, side="right") - 1
    return "none" if i < 0 else v[1][i]
u = L[["d", "nk", "team", "ts", "tip"]].drop_duplicates(["d", "nk", "ts"])
rows = []
for r in u.itertuples():
    k = (r.d, r.nk); a, b = at(k, r.ts), at(k, r.tip)
    e = ev.get((r.d, r.team), [])
    rows.append((r.d, r.nk, r.ts, a, a != b, any(r.ts - 3600 <= t <= r.ts and n != r.nk for t, n, s_ in e),
                 any(r.ts < t <= r.tip and n != r.nk and s_ == "Out" for t, n, s_ in e), any(r.ts - 3600 <= t <= r.tip and n == r.nk for t, n, s_ in e)))
u = pd.DataFrame(rows, columns=["d", "nk", "ts", "inj_at_board", "inj_changed_after", "team_news_60m_before", "teammate_out_after", "own_news"])
L = L.merge(u, on=["d", "nk", "ts"], how="left")
for col in ("inj_changed_after", "team_news_60m_before", "teammate_out_after", "own_news"): L[col] = L[col].fillna(False).astype(bool)
log("injury flags done")

# ------------------------------------------------------------------ app's own morning / window / close captures
A = q(f"""SELECT game_date::text d, bookmaker app, snapshot_label lab, market_key mk, side, line, price, multiplier m, player,
  extract(epoch from snapshot_ts) ts FROM nba_market.board_snapshots WHERE game_date BETWEEN '{LO}' AND '{HI}'
  AND bookmaker IN ('fliff','sleeper') AND snapshot_label IN ('morning','window','close')""")
A["prop"] = A.mk.str.replace("^player_", "", regex=True).str.replace("_alternate$", "", regex=True).map(lambda x: MK.get(x, x))
A["nk"] = A.player.map({p: norm(p) for p in A.player.unique()}); A["side"] = A.side.str[0].str.upper(); A["line"] = A.line.astype(float).round(2)
A["m"] = np.where(A.m.notna(), A.m.astype(float), decimal(A.price.astype(float)))
emit("meta", "appcap", "-", rows=len(A), mult_missing=int(A.m.isna().sum()))
for lab in ("morning", "window", "close"):
    z = A[A.lab == lab].sort_values("ts").drop_duplicates(KEY, keep="last")
    zz = z[KEY + ["m"]].rename(columns={"m": "m_" + lab})
    L = L.merge(zz, on=KEY, how="left")
    have = z[["d", "app"]].drop_duplicates(); have["has_" + lab] = 1
    L = L.merge(have, on=["d", "app"], how="left")
    anyl = z[["d", "app", "nk", "prop", "side"]].drop_duplicates(); anyl["any_" + lab] = 1
    L = L.merge(anyl, on=["d", "app", "nk", "prop", "side"], how="left")

L["inv"] = 1 / L["mult"]
grpk = L.groupby(["d", "app", "nk", "prop", "line"]).inv
tot = grpk.transform("sum"); cnt = grpk.transform("size")
medv = {a: float(tot[(L.app == a) & (cnt == 2)].median()) for a in APPS}
L["q_fair"] = np.where(cnt == 2, L.inv / tot, L.inv / L.app.map(medv))
for a in APPS: emit("meta", "vig", a, two_sided_overround=medv[a], share_two_sided=float((cnt[L.app == a] == 2).mean()))

# ------------------------------------------------------------------ probabilities
with c.cursor() as cur:
    cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
    PARAMS = {r[0]["month"]: r[0] for r in cur.fetchall()}
PHID = PARAMS[max(PARAMS)]["phid"]
def published(strict):
    orig = F.q
    if strict:
        sm = L[KEY + ["p_strict"]].rename(columns={"line": "_l"})
        def patched(cc, sql):
            df = orig(cc, sql)
            if "p_mkt" in df.columns and "nk" in df.columns:
                z = df.copy(); z["_l"] = z.line.astype(float).round(2)
                z = z.merge(sm, on=["d", "app", "nk", "prop", "_l", "side"], how="left")
                # other apps' prices (cross-app market anchor of the HP) are dropped: they are not strict-checked
                z["p_mkt"] = np.where(z.app.isin(APPS), z.p_strict, np.nan)
                return z.drop(columns=["p_strict", "_l"])
            return df
        F.q = patched
    try:
        K = A3.load(c, LO, HI, PHID, PARAMS, APPS)
    finally:
        F.q = orig
    K["p_r1"] = A3.recal(K, "r1")
    K["line"] = K.line.astype(float).round(2)
    return K[KEY + ["p_r1", "base", "hp"]].drop_duplicates(KEY)
K = published(False); L = L.merge(K, on=KEY, how="left"); log("published p done")
K = published(True)[KEY + ["p_r1", "hp"]].rename(columns={"p_r1": "p_r1s", "hp": "hps"}); L = L.merge(K, on=KEY, how="left"); log("strict p done")
del K, A

def lg(p): p = np.clip(np.nan_to_num(np.asarray(p, float), nan=.5), .005, .995); return np.log(p / (1 - p))
L["y"] = np.where(L.st == "W", 1.0, np.where(L.st == "L", 0.0, np.nan))
def own_model(kind, pm=None):
    """own walk-forward weekly ridge logistic per app, trained on earlier dates only."""
    o = (L.side == "O").values.astype(float); sg = np.where(o == 1, 1., -1.)
    xq = lg(1 / L["mult"].values); cols = [np.ones(len(L)), xq, np.maximum(0, -xq - 1), np.maximum(0, xq - .4), o, o * xq]
    if kind == "own":
        m = L[pm].values.astype(float); has = np.isfinite(m).astype(float)
        gp = np.nan_to_num(L.gp.values.astype(float)); hr = L.hr_season.values.astype(float)
        hr = np.where(o == 1, hr, 1 - hr); hr = np.where(np.isfinite(hr), (np.nan_to_num(hr) * gp + 2) / (gp + 4), .5)
        h10 = L.hr10.values.astype(float); h10 = np.where(o == 1, h10, 1 - h10); h10 = np.where(np.isfinite(h10), (np.nan_to_num(h10) * 10 + 2) / 14, .5)
        z = sg * (L.mean20.values.astype(float) - L.line.values) / np.maximum(np.nan_to_num(L.sd20.values.astype(float), nan=1.), .8)
        dm = sg * (L.min5.values.astype(float) - L.min10.values.astype(float)) / 5
        cols += [np.where(has > 0, lg(m) - xq, 0.), has, lg(hr), lg(h10), np.clip(np.nan_to_num(z), -3, 3), np.clip(np.nan_to_num(dm), -2, 2)]
    X = np.column_stack(cols); pri = np.zeros(X.shape[1]); pri[1] = 1
    y = L.y.values; out = np.full(len(L), np.nan)
    dd = pd.to_datetime(L.d); wk = (dd - pd.to_timedelta(dd.dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d").values
    d = L.d.values.astype(str)
    for a in APPS:
        ia = np.flatnonzero((L.app == a).values); w_ = None
        for w in sorted(set(wk[ia])):
            tr = ia[(d[ia] < w) & np.isfinite(y[ia])]; te = ia[wk[ia] == w]
            if len(tr) < 2000: continue
            b = pri.copy() if w_ is None else w_
            for it in range(30):
                p = expit(X[tr] @ b); g = X[tr].T @ (p - y[tr]) + 30 * (b - pri)
                H = (X[tr] * (p * (1 - p))[:, None]).T @ X[tr] + 30 * np.eye(X.shape[1])
                step = np.linalg.solve(H, g); b = b - step
                if np.abs(step).max() < 1e-6: break
            w_ = b; out[te] = expit(X[te] @ b)
    return out
L["p_own"] = own_model("own", "p_mkt"); L["p_owns"] = own_model("own", "p_strict"); L["p_price"] = own_model("price")
L = L[L.st.notna()].reset_index(drop=True)
M = L["mult"].values
SC = {"A_pub": L.p_r1 * M - 1, "A_pub_strict": L.p_r1s * M - 1, "B_own": L.p_own * M - 1, "B_own_strict": L.p_owns * M - 1,
      "C_book": L.p_mkt * M - 1, "C_book_strict": L.p_strict * M - 1, "D_priceonly": L.p_price * M - 1, "D_maxmult": M,
      "D_minmult": -M, "E_baseline": L.base * M - 1, "F_hp": L.hp * M - 1, "G_random": np.random.default_rng(5).random(len(L))}
for k, v in SC.items(): L["s_" + k] = np.asarray(v, float)

def ranked(app, var, d0, d1, pool=None):
    z = L[(L.app == app) & (L.d >= d0) & (L.d <= d1)] if pool is None else pool
    z = z[np.isfinite(z["s_" + var])]
    z = z.sort_values(["d", "s_" + var, "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    z = z.drop_duplicates(["d", "nk"]).copy()
    z["rk"] = z.groupby("d").cumcount() + 1
    return z

# ------------------------------------------------------------------ slips (own composer)
CACHE = {}
def payout(app, legs):
    games = [l[1] for l in legs]
    key = (app, tuple((l[0], l[2]) for l in legs), tuple(games.index(g) for g in games))
    v = CACHE.get(key)
    if v is None:
        res = ["void" if l[2] in ("V", "T") else ("hit" if l[2] == "W" else "miss") for l in legs]
        v = PR.slip_payout(app, "max", [{"mult": float(l[0]), "game_id": l[1], "player": str(i), "side": "over" if l[3] == "O" else "under",
                                         "team": str(l[4]), "line_type": "standard"} for i, l in enumerate(legs)], res, mode="conservative",
                           opts={"fliff_same_game": True})
        CACHE[key] = v
    return v
def days_of(z): return {d: list(zip(g["mult"].values, g.game.astype(str).values, g.st.values, g.side.values, g.team.values, g.nk.values)) for d, g in z.groupby("d", sort=True)}
def compose(pool, k, order, per_game=1):
    left = list(order); slips = []
    while len(left) >= k:
        cur = []; cnt = {}
        for i in left:
            gm = pool[i][1]
            if cnt.get(gm, 0) >= per_game: continue
            if per_game > 1 and len(cur) == k - 1 and len({pool[j][4] for j in cur} | {pool[i][4]}) < 2: continue
            cur.append(i); cnt[gm] = cnt.get(gm, 0) + 1
            if len(cur) == k: break
        if len(cur) < k:
            left.pop(0); continue
        for i in cur: left.remove(i)
        slips.append(cur)
    return slips
def sim(app, z, k, draws=DRAWS, per_game=1, seed=1, rankorder=False, one=False):
    D = days_of(z); days = list(D)
    rng = np.random.default_rng(seed); nd = len(days)
    prof = np.zeros((draws, nd)); ns = np.zeros((draws, nd))
    for r in range(draws):
        for j, d in enumerate(days):
            p = D[d]
            order = range(len(p)) if rankorder else rng.permutation(len(p)).tolist()
            sl = compose(p, k, order, per_game)
            if one: sl = sl[:1]
            for s_ in sl:
                prof[r, j] += payout(app, [p[i] for i in s_]) - 1; ns[r, j] += 1
    return days, prof, ns
def summ(app, days, prof, ns, seed=3):
    st = STAKE[app]; n = ns.mean(0); p = prof.mean(0)
    if n.sum() == 0: return None
    rng = np.random.default_rng(seed); bi = rng.integers(0, len(days), (BOOT, len(days)))
    bs = p[bi].sum(1) / np.maximum(n[bi].sum(1), 1e-9)
    roi_r = prof.sum(1) / np.maximum(ns.sum(1), 1)
    ld, sk, dd = [], [], []
    for r in range(prof.shape[0]):
        have = ns[r] > 0
        x = prof[r][have]
        ld.append(float((x < 0).mean())); b = cur = 0
        for v in x:
            cur = cur + 1 if v < 0 else 0; b = max(b, cur)
        sk.append(b)
        eq = np.concatenate([[0], np.cumsum(prof[r] * st)]); dd.append(float((np.maximum.accumulate(eq) - eq).max()))
    return dict(days=int((n > 0).sum()), slips=float(n.sum()), spd=float(n.sum() / (n > 0).sum()), roi=float(p.sum() / n.sum()),
                lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), p_le0=float((bs <= 0).mean()),
                grp_p5=float(np.quantile(roi_r, .05)), grp_p95=float(np.quantile(roi_r, .95)), profit=float(p.sum() * st),
                losing_day_share=float(np.mean(ld)), streak=float(np.median(sk)), maxdd=float(np.median(dd)), maxdd_p95=float(np.quantile(dd, .95)))
def flat(z):
    g = z[z.st.isin(["W", "L"])]
    if not len(g): return {}
    ret = np.where(g.st == "W", g["mult"], 0) - 1
    a = pd.DataFrame({"d": g.d.values, "r": ret}).groupby("d").r.agg(["sum", "size"])
    rng = np.random.default_rng(4); bi = rng.integers(0, len(a), (BOOT, len(a)))
    bs = a["sum"].values[bi].sum(1) / a["size"].values[bi].sum(1)
    return dict(legs=len(g), void=int(len(z) - len(g)), hit=float((g.st == "W").mean()), mult=float(g["mult"].mean()), flat_roi=float(ret.mean()),
                flat_lo=float(np.quantile(bs, .025)), flat_hi=float(np.quantile(bs, .975)), app_fair=float(g.q_fair.mean()),
                book_p=float(g.p_mkt.mean()), book_share=float(g.p_mkt.notna().mean()), book_ev=float((g.p_mkt * g["mult"] - 1).mean()),
                base_p=float(g.base.mean()), base_ev=float((g.base * g["mult"] - 1).mean()), model_p=float(g.p_r1.mean()))

emit("unit", "-", "fliff", two_one_void=payout("fliff", [(1.8, "a", "V", "O", "x"), (1.9, "b", "W", "O", "y")]),
     three_two_void=payout("fliff", [(1.8, "a", "V", "O", "x"), (1.9, "b", "V", "O", "y"), (1.9, "c", "W", "O", "z")]))

# ------------------------------------------------------------------ 1/3: all variants, all periods
for app in APPS:
    for var in SC:
        for per, (d0, d1) in PER.items():
            z = ranked(app, var, d0, d1); z = z[z.rk <= 10]
            for k in (2, 3):
                m = summ(app, *sim(app, z, k, draws=DRAWS if var.startswith(("A_", "B_")) else 150))
                if m: emit("main", var, app, per=per, k=k, **m, **(flat(z) if k == 2 else {}))
        log(app, var)

def save():
    with c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_fs_out")
        cur.execute("CREATE TABLE nba_research.x2_fs_out (section text, variant text, app text, data jsonb)")
        with cur.copy("COPY nba_research.x2_fs_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
save()

# ------------------------------------------------------------------ 6: chance: price-matched random control and fair-price null
L["mb"] = L.groupby("app")["mult"].transform(lambda s: pd.qcut(s, 10, labels=False, duplicates="drop"))
NSIM = 2000
for app in APPS:
    for var in ("A_pub", "A_pub_strict", "B_own_strict"):
        for per in ("all", "dec"):
            d0, d1 = PER[per]; R = ranked(app, var, d0, d1); z = R[R.rk <= 10]
            base = L[(L.app == app) & (L.d >= d0) & (L.d <= d1)]
            need = z.groupby(["d", "side", "mb"]).size()
            arrs = {}
            for key, g in base.groupby(["d", "side", "mb"]):
                if key in need.index:
                    arrs[key] = list(zip(g["mult"].values, g.game.astype(str).values, g.st.values, g.side.values, g.team.values, g.nk.values))
            obs2 = summ(app, *sim(app, z, 2, draws=200)); obs3 = summ(app, *sim(app, z, 3, draws=200))
            rng = np.random.default_rng(17)
            D = days_of(z)
            qf = {(r.d, r.nk): r.q_fair for r in z.itertuples()}
            res_c = {2: [], 3: []}; res_n = {2: [], 3: []}
            dayk = {}
            for (d, s_, b), n in need.items(): dayk.setdefault(d, []).append(((d, s_, b), n))
            for it in range(NSIM):
                acc = {2: [0., 0], 3: [0., 0]}; accn = {2: [0., 0], 3: [0., 0]}
                for d, p in D.items():
                    rp = []
                    for key, n in dayk[d]:
                        a = arrs[key]
                        rp += [a[i] for i in rng.choice(len(a), size=min(n, len(a)), replace=False)]
                    draws_ = rng.random(len(p))
                    np_ = [(x[0], x[1], x[2] if x[2] in ("V", "T") else ("W" if draws_[i] < qf[(d, x[5])] else "L"), x[3], x[4], x[5]) for i, x in enumerate(p)]
                    for k in (2, 3):
                        for pool, ac in ((rp, acc), (np_, accn)):
                            for s_ in compose(pool, k, rng.permutation(len(pool)).tolist()):
                                ac[k][0] += payout(app, [pool[i] for i in s_]) - 1; ac[k][1] += 1
                for k in (2, 3):
                    res_c[k].append(acc[k][0] / max(acc[k][1], 1)); res_n[k].append(accn[k][0] / max(accn[k][1], 1))
            for k, obs in ((2, obs2), (3, obs3)):
                a, b = np.array(res_c[k]), np.array(res_n[k])
                emit("chance", var, app, per=per, k=k, obs=obs["roi"], rand_mean=a.mean(), rand_p95=np.quantile(a, .95),
                     p_random=(1 + (a >= obs["roi"]).sum()) / (NSIM + 1), null_mean=b.mean(), null_p95=np.quantile(b, .95),
                     p_null=(1 + (b >= obs["roi"]).sum()) / (NSIM + 1), boot_p_le0=obs["p_le0"])
        log("chance", app, var)
save()

# ------------------------------------------------------------------ 7: practicality
for app in APPS:
    z = L[(L.app == app) & (L.d >= "2026-10-27") & (L.d <= "2026-12-22")]
    g = z.groupby("d")
    a = ranked(app, "A_pub", "2026-10-27", "2026-12-22")
    emit("volume", "-", app, days=g.ngroups, legs=float(g.size().median()), players=float(g.nk.nunique().median()), games=float(g.game.nunique().median()),
         ev_pos_players=float(z[z["s_A_pub"] > 0].groupby("d").nk.nunique().median()), ev_pos_players_strict=float(z[z["s_A_pub_strict"] > 0].groupby("d").nk.nunique().median()),
         min_tip_h=float(((z.tip - z.ts) / 3600).median()), days_under10_players=int((a.groupby("d").size() < 10).sum()))
    a = a[a.rk <= 10]
    b = ranked(app, "A_pub_strict", "2026-10-27", "2026-12-22"); b = b[b.rk <= 10]
    o = ranked(app, "B_own", "2026-10-27", "2026-12-22"); o = o[o.rk <= 10]
    key = ["d", "nk", "prop", "line", "side"]
    emit("overlap", "-", app, pub_vs_strict=len(a.merge(b[key], on=key)) / len(a), pub_vs_own=len(a.merge(o[key], on=key)) / len(a))

picks = []
for app in APPS:
    for var in ("A_pub", "A_pub_strict"):
        x = ranked(app, var, *PER["all"]); x = x[x.rk <= 30].copy(); x["variant"] = var; picks.append(x)
X = pd.concat(picks, ignore_index=True)
cols = ["variant", "app", "d", "rk", "nk", "prop", "line", "side", "mult", "st", "p_r1", "p_r1s", "p_mkt", "p_strict", "base", "q_fair", "gap", "game", "m_morning", "m_close", "inj_changed_after", "team_news_60m_before", "flags"]
with c.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS nba_research.x2_fs_picks")
    cur.execute("""CREATE TABLE nba_research.x2_fs_picks (variant text, app text, d date, rk int, name_key text, prop text, line real, side text, mult real, status text,
      p_pub real, p_pub_strict real, p_mkt real, p_mkt_strict real, p_base real, q_fair real, line_gap real, game_id text, mult_morning real, mult_close real,
      inj_changed_after boolean, team_news_before boolean, settle_flags int)""")
    with cur.copy("COPY nba_research.x2_fs_picks FROM STDIN") as cp:
        for r in X[cols].itertuples(index=False):
            v = [None if (isinstance(x, float) and not np.isfinite(x)) else (x.item() if isinstance(x, np.generic) else x) for x in r]
            v[3] = int(v[3]); v[-1] = None if v[-1] is None else int(v[-1])
            cp.write_row(v)
log("picks saved", len(X))

# ------------------------------------------------------------------ 4: stale line / news / later-limited
def grp(app, var, per, label, z):
    if len(z) < 8: return
    m = summ(app, *sim(app, z, 2, draws=80))
    fl = z["flags"].fillna(0).astype(int)
    emit("stale", var, app, per=per, group=label, roi2=m["roi"] if m else None, **flat(z), gap_mean=float(z.gap.mean()),
         early_exit=float(((fl & 2) > 0).mean()), dnp=float(((fl & 1) > 0).mean()))

# ---- Fliff official 2-pick void rule: the survivor pays if it won (the pricing module refunds)
_payout_mod = payout
def payout(app, legs):
    if app == "fliff" and len(legs) == 2:
        v = [l[2] in ("V", "T") for l in legs]
        if sum(v) == 1 and legs[0][1] != legs[1][1]:
            o = legs[0] if v[1] else legs[1]
            return float(np.floor(float(o[0]) * 100 + 1e-6) / 100) if o[2] == "W" else 0.0
    return _payout_mod(app, legs)

def run_main(section, app, var, pers=("all", "octnov", "dec", "dec23"), ks=(2, 3), N=10):
    for per in pers:
        d0, d1 = PER[per]; z = ranked(app, var, d0, d1); z = z[z.rk <= N]
        for k in ks:
            m = summ(app, *sim(app, z, k, draws=200))
            if m: emit(section, var, app, per=per, k=k, **m, **(flat(z) if k == ks[0] else {}))
for var in SC: run_main("main_fix", "fliff", var, ks=(2,))
save(); log("main_fix")

# ---- ablations of the published probability (which input carries the edge)
Kf = A3.load(c, LO, HI, PHID, PARAMS, APPS)
Kf["line"] = Kf.line.astype(float).round(2)
def abl(name, col=None, lam=30., ver="r1"):
    Z = Kf.copy()
    if col == "hp": Z["hp"] = np.nan
    elif col is not None: Z[col] = np.nan
    Z["p_x"] = A3.recal(Z, ver, lam=lam)
    return Z[KEY + ["p_x"]].drop_duplicates(KEY).rename(columns={"p_x": "p_" + name})
ABL = {"A_lam5": dict(lam=5.), "A_lam300": dict(lam=300.), "A_noHP": dict(col="hp"), "A_noBase": dict(col="base"),
       "A_noMkt": dict(col="mk"), "A_mkt_price_only": dict(ver="r3")}
for name, kw in ABL.items():
    L = L.merge(abl(name, **kw), on=KEY, how="left")
    L["s_" + name] = L["p_" + name] * L["mult"] - 1
del Kf
def fit(X, pri, lam=30.):
    y = L.y.values; out = np.full(len(L), np.nan)
    dd = pd.to_datetime(L.d); wk = (dd - pd.to_timedelta(dd.dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d").values
    d = L.d.values.astype(str)
    for a in APPS:
        ia = np.flatnonzero((L.app == a).values); w_ = None
        for w in sorted(set(wk[ia])):
            tr = ia[(d[ia] < w) & np.isfinite(y[ia])]; te = ia[wk[ia] == w]
            if len(tr) < 2000: continue
            b = pri.copy() if w_ is None else w_
            for it in range(30):
                p = expit(X[tr] @ b); g = X[tr].T @ (p - y[tr]) + lam * (b - pri)
                H = (X[tr] * (p * (1 - p))[:, None]).T @ X[tr] + lam * np.eye(X.shape[1])
                step = np.linalg.solve(H, g); b = b - step
                if np.abs(step).max() < 1e-6: break
            w_ = b; out[te] = expit(X[te] @ b)
    return out
def own_plus(cols_extra):
    o = (L.side == "O").values.astype(float); xq = lg(1 / L["mult"].values)
    m = L.p_mkt.values.astype(float); has = np.isfinite(m).astype(float)
    X = [np.ones(len(L)), xq, np.maximum(0, -xq - 1), np.maximum(0, xq - .4), o, o * xq, np.where(has > 0, lg(m) - xq, 0.), has]
    for col in cols_extra:
        v = L[col].values.astype(float); X.append(np.where(np.isfinite(v), lg(v) - xq, 0.))
    X = np.column_stack(X); pri = np.zeros(X.shape[1]); pri[1] = 1
    return fit(X, pri)
for name, ex in (("H_own_base", ["base"]), ("H_own_hp", ["hp"]), ("H_own_base_hp", ["base", "hp"])):
    L["p_" + name] = own_plus(ex); L["s_" + name] = L["p_" + name] * L["mult"] - 1
for app in APPS:
    ref = ranked(app, "A_pub", *PER["all"]); ref = ref[ref.rk <= 10][["d", "nk", "prop", "line", "side"]]
    for name in list(ABL) + ["H_own_base", "H_own_hp", "H_own_base_hp"]:
        run_main("ablation", app, name)
        x = ranked(app, name, *PER["all"]); x = x[x.rk <= 10]
        emit("overlap_abl", name, app, share_of_pub_top10=len(ref.merge(x[["d", "nk", "prop", "line", "side"]], on=["d", "nk", "prop", "line", "side"])) / len(ref))
    save(); log("ablation", app)

# ---- S5: Sleeper fantasy-points Under, middle price third, top 5 a day, flat
sd = L[(L.app == "sleeper") & (L.d >= "2026-10-27") & (L.d <= "2026-11-30")]["mult"]
t0_, t1_ = np.round(np.quantile(sd, [1 / 3, 2 / 3]), 3)
base_cell = (L.app == "sleeper") & (L.side == "U") & (L["prop"] == "fantasy_points")
cell = base_cell & (L["mult"] > t0_) & (L["mult"] <= t1_)
for per, (d0, d1) in PER.items():
    inper = (L.d >= d0) & (L.d <= d1)
    emit("s5", "all_cell", "sleeper", per=per, t0=float(t0_), t1=float(t1_), **flat(L[cell & inper]))
    emit("s5", "all_fantasy_under", "sleeper", per=per, **flat(L[base_cell & inper]))
    emit("s5", "all_fantasy_over", "sleeper", per=per, **flat(L[(L.app == "sleeper") & (L["prop"] == "fantasy_points") & (L.side == "O") & inper]))
    for var in ("A_pub", "A_pub_strict", "A_noHP", "A_noBase", "B_own", "D_priceonly", "E_baseline", "F_hp", "D_maxmult", "D_minmult"):
        z = ranked("sleeper", var, d0, d1, pool=L[cell & inper]); z = z[z.rk <= 5]
        m = summ("sleeper", *sim("sleeper", z, 2, draws=200))
        zc = z[z.has_close == 1]
        emit("s5", var, "sleeper", per=per, roi2=None if not m else m["roi"], lo2=None if not m else m["lo"], hi2=None if not m else m["hi"], **flat(z),
             close_same_line=float(zc.m_close.notna().mean()), close_cut=float((zc.m_close < zc.m_window - .005).mean()),
             book_priced=float(z.p_mkt.notna().mean()), dnp=float(((z["flags"].fillna(0).astype(int) & 1) > 0).mean()),
             void_share=float(z.st.isin(["V", "T"]).mean()))
    z = ranked("sleeper", "A_pub", d0, d1, pool=L[cell & inper]); z = z[z.rk <= 5]
    need = z.groupby("d").size(); pool = {d: g for d, g in L[cell & inper & L.st.isin(["W", "L"])].groupby("d")}
    rng = np.random.default_rng(23); g_ = z[z.st.isin(["W", "L"])]
    obs = float((np.where(g_.st == "W", g_["mult"], 0) - 1).mean())
    arr = {d: np.where(g.st == "W", g["mult"], 0) - 1 for d, g in pool.items()}
    sims = np.array([np.concatenate([rng.choice(arr[d], size=min(n, len(arr[d])), replace=False) for d, n in need.items() if d in arr]).mean() for it in range(4000)])
    emit("s5", "random_in_cell", "sleeper", per=per, obs=obs, rand_mean=float(sims.mean()), p=float((1 + (sims >= obs).sum()) / 4001))
save(); log("s5 done")
for app in APPS:
    for var in ("A_pub", "A_pub_strict"):
        for per in ("all", "dec"):
            d0, d1 = PER[per]; R = ranked(app, var, d0, d1); z = R[R.rk <= 10]
            grp(app, var, per, "ALL_top10", z)
            grp(app, var, per, "nobook_main", z[z.gap.isna()]); grp(app, var, per, "line_same", z[z.gap == 0])
            grp(app, var, per, "line_easier_than_books", z[z.gap > 0]); grp(app, var, per, "line_harder_than_books", z[z.gap < 0])
            grp(app, var, per, "has_book_at_line", z[z.p_mkt.notna()]); grp(app, var, per, "no_book_at_line", z[z.p_mkt.isna()])
            for col in ("inj_changed_after", "team_news_60m_before", "teammate_out_after", "own_news"):
                grp(app, var, per, col + "=yes", z[z[col]]); grp(app, var, per, col + "=no", z[~z[col]])
            grp(app, var, per, "inj_listed_at_board", z[~z.inj_at_board.isin(["none", "Available"])])
            grp(app, var, per, "late_capture", z[z.late_capture.astype(str).str.lower().str.startswith("t")])
            grp(app, var, per, "within60m_of_tip", z[(z.tip - z.ts) < 3600])
            fl = z["flags"].fillna(0).astype(int)
            grp(app, var, per, "no_dnp_no_earlyexit(hindsight)", z[(fl & 3) == 0])
            P0 = L[(L.app == app) & (L.d >= d0) & (L.d <= d1) & (~L.inj_changed_after) & (~L.team_news_60m_before)]
            X_ = ranked(app, var, d0, d1, pool=P0); grp(app, var, per, "rerank_without_news_legs", X_[X_.rk <= 10])
            P1 = L[(L.app == app) & (L.d >= d0) & (L.d <= d1) & (L.gap == 0)]
            X_ = ranked(app, var, d0, d1, pool=P1); grp(app, var, per, "rerank_same_line_only", X_[X_.rk <= 10])
            if app == "sleeper":
                P2 = L[(L.app == app) & (L.d >= d0) & (L.d <= d1) & (L.lt == "regular")]
                X_ = ranked(app, var, d0, d1, pool=P2); grp(app, var, per, "rerank_regular_lines_only", X_[X_.rk <= 10])
                grp(app, var, per, "alt_legs", z[z.lt != "regular"]); grp(app, var, per, "regular_legs", z[z.lt == "regular"])
            z2 = z[(z.has_close == 1) & z.m_window.notna()]
            z3 = z[(z.has_morning == 1) & z.m_window.notna()]
            al = R[(R.has_close == 1) & (R.rk > 10) & R.m_window.notna()]
            emit("persist", var, app, per=per, n=len(z2), still_listed_same_line=float(z2.m_close.notna().mean()), prop_still_listed=float((z2.any_close == 1).mean()),
                 mult_same=float(((z2.m_close - z2.m_window).abs() < .005).mean()), mult_cut=float((z2.m_close < z2.m_window - .005).mean()),
                 mult_up=float((z2.m_close > z2.m_window + .005).mean()), mean_ratio=float((z2.m_close / z2.m_window).mean()),
                 n_morn=len(z3), in_morning_same_line=float(z3.m_morning.notna().mean()), same_mult_as_morning=float(((z3.m_morning - z3.m_window).abs() < .005).mean()),
                 rest_same_line=float(al.m_close.notna().mean()), rest_mean_ratio=float((al.m_close / al.m_window).mean()),
                 rest_mult_cut=float((al.m_close < al.m_window - .005).mean()), rest_mult_up=float((al.m_close > al.m_window + .005).mean()))
            for lab, zz in (("close_same_line_same_mult", z2[(z2.m_close - z2.m_window).abs() < .005]), ("close_mult_cut", z2[z2.m_close < z2.m_window - .005]),
                            ("close_mult_up", z2[z2.m_close > z2.m_window + .005]), ("close_line_gone", z2[z2.m_close.isna()])):
                grp(app, var, per, lab, zz)
    log("stale", app)
save()

# ------------------------------------------------------------------ 5: robustness
for app in APPS:
    for var in ("A_pub", "A_pub_strict", "B_own", "B_own_strict", "C_book_strict"):
        for per in ("all", "octnov", "dec"):
            d0, d1 = PER[per]; R = ranked(app, var, d0, d1); z = R[R.rk <= 10].copy()
            def two(zz, label, **kw):
                m = summ(app, *sim(app, zz, 2, draws=80, **kw)); m3 = summ(app, *sim(app, zz, 3, draws=80, **kw))
                if m: emit("robust", var, app, per=per, test=label, roi2=m["roi"], lo2=m["lo"], hi2=m["hi"], slips2=m["slips"],
                           roi3=None if not m3 else m3["roi"], lo3=None if not m3 else m3["lo"], hi3=None if not m3 else m3["hi"], **flat(zz))
            for N in (3, 5, 10, 20): two(R[R.rk <= N], f"top{N}")
            two(z, "rankorder", rankorder=True); two(z, "one_slip_day", one=True)
            two(z, "two_per_game_allowed", per_game=2)
            for s_ in ("O", "U"): two(z[z.side == s_], "side_" + s_)
            fs = z[z.st.isin(["W", "L"])].copy(); fs["ret"] = np.where(fs.st == "W", fs["mult"], 0) - 1
            top_pl = fs.groupby("nk").ret.sum().sort_values(ascending=False).head(5).index
            two(z[~z.nk.isin(top_pl)], "drop_top5_profit_players")
            two(z[~z.nk.isin(z.nk.value_counts().head(5).index)], "drop_top5_frequent_players")
            days, pf, ns = sim(app, z, 2, draws=100); best = np.argsort(pf.mean(0))[::-1]
            for nb in (3, 5):
                drop = {days[j] for j in best[:nb]}
                two(z[~z.d.isin(drop)], f"drop_best{nb}days")
            if per in ("all", "dec"):
                for pn in z["prop"].value_counts().index:
                    zz = z[z["prop"] == pn]
                    if len(zz) >= 25: emit("prop", var, app, per=per, prop=pn, **flat(zz))
                for pn in z["prop"].value_counts().head(4).index: two(z[z["prop"] != pn], "drop_prop_" + pn)
                for lo_, hi_ in ((0, 1.6), (1.6, 1.8), (1.8, 1.9), (1.9, 2.0), (2.0, 2.3), (2.3, 3.0), (3.0, 99)):
                    zz = z[(z["mult"] >= lo_) & (z["mult"] < hi_)]
                    if len(zz): emit("multbkt", var, app, per=per, bucket=f"{lo_}-{hi_}", **flat(zz))
                two(z[z["mult"] < 2.3], "mult_lt2.3"); two(z[z["mult"] >= 2.3], "mult_ge2.3")
            if per == "all":
                wk = pd.to_datetime(z.d); z["wk"] = (wk - pd.to_timedelta(wk.dt.dayofweek, unit="D")).dt.strftime("%m-%d")
                for w, zz in z.groupby("wk"):
                    m = summ(app, *sim(app, zz, 2, draws=60)); m3 = summ(app, *sim(app, zz, 3, draws=60))
                    emit("week", var, app, week=w, roi2=m["roi"] if m else None, roi3=m3["roi"] if m3 else None, **flat(zz))
        log("robust", app, var)
        save()
log("saved", len(OUT), "done")
