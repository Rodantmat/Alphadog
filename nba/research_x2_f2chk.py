#!/usr/bin/env python3
"""Independent check of final scoring v2 (nba_research.x2_final2_*). Imports nothing of the scoring code.
Reads only research/market tables. Writes ONLY nba_research.x2_f2chk_out (aggregates). Report: nba/research/X2_F2CHK_R1.md"""
import io, json, os, re, time, unicodedata
import numpy as np, pandas as pd, psycopg
from scipy.special import expit
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
NS = "nba_research."
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff", "fliff_sb", "pick6"]
BE0 = {"prizepicks": 6 ** (-1/3), "betr": 6 ** (-1/3), "underdog": 6.5 ** (-1/3), "sleeper": 1/1.86, "fliff": 1/1.85, "fliff_sb": 1/1.87, "pick6": .56}
RNG = np.random.default_rng(2024)
c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='900s'")
OUT = []
def emit(sec, rows):
    for r in rows:
        def d(x):
            if isinstance(x, np.ndarray): return x.tolist()
            return x.item() if hasattr(x, "item") else str(x)
        s = json.dumps(r, default=d).replace("NaN", "null").replace("-Infinity", "null").replace("Infinity", "null")
        OUT.append((sec, s)); print("OUT", sec, s, flush=True) if sec in PRINT else None
PRINT = {"models", "daily", "coverage_total", "strict", "raw_book", "dups", "fitwin"}
def q(sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])
def lg(p): p = np.clip(np.asarray(p, float), .002, .998); return np.log(p/(1-p))
def ll(p, y): p = np.clip(p, 1e-4, 1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p))
def slope(p, y):
    if len(y) < 200 or np.std(p) < 1e-6: return None
    X = np.column_stack([np.ones(len(p)), lg(p)]); b = np.array([0., 1.])
    for _ in range(30):
        m = expit(X@b); H = (X*(m*(1-m))[:, None]).T@X + 1e-8*np.eye(2); s = np.linalg.solve(H, X.T@(m-y)); b = b - s
        if np.abs(s).max() < 1e-8: break
    return float(b[1])
def boot(v, day, reps=2000):
    k = pd.factorize(day)[0]; s = np.bincount(k, v); n = np.bincount(k).astype(float); D = len(n)
    if D < 5: return [None, None]
    W = RNG.multinomial(D, np.full(D, 1/D), reps); r = (W@s)/np.maximum(W@n, 1); return [round(float(np.quantile(r, .025)), 5), round(float(np.quantile(r, .975)), 5)]
def r5(x): return None if x is None or x != x else round(float(x), 5)

# ------------------------------------------------------------------ load
NAMES = dict(c.execute(f"SELECT nk_id, name_key FROM {NS}x2_final2_names").fetchall())
PROPS = dict(c.execute(f"SELECT prop_id, prop FROM {NS}x2_final2_props").fetchall())
K = ["d", "app", "nk", "prop", "line", "side"]
months = [str(p) for p in pd.period_range("2024-10", "2026-12", freq="M") if not (p.month in (7, 8, 9))]
ALL = []; COV = []; DUP = {"legs_univ": 0, "scores": 0, "settle": 0, "orphan_scores": 0, "legs_without_score_row": 0}
for mon in months:
    a = mon + "-01"; b = str(pd.Period(mon, "M").end_time.date()); w = f"game_date BETWEEN '{a}' AND '{b}'"
    L = q(f"SELECT game_date d, app, name_key nk, player_id pid, prop, line::float8 line, side, line_type lt, is_alt, playable, mult::float8 mult, mult_src, extract(epoch from snapshot_ts)::float8 ts, extract(epoch from commence_time)::float8 tip, mins_to_tip, late_capture, p_mkt::float8 p_mkt, won, void FROM {NS}x2_legs WHERE {w}")
    if not len(L): continue
    L["univ"] = L.playable.astype(str).isin(["t", "True"]) & (L["lt"] != "promo")
    COV.append(L.groupby(["app", "lt", "playable", "univ"]).size().reset_index(name="n").assign(mon=mon))
    L = L[L.univ].copy(); L["line"] = L.line.round(3)
    S = q(f"SELECT game_date d, app app_i, nk_id, prop_id, line::float8 line, side::text side, p_win::float8 pw, p_win_latest::float8 pl, p_tie::float8 pt, p_base::float8 pb, break_even::float8 be, anchor::text an, anchor_latest::text al, fv FROM {NS}x2_final2_scores WHERE {w}")
    S["app"] = np.array(APPS)[S.app_i.values]; S["nk"] = S.nk_id.map(NAMES); S["prop"] = S.prop_id.map(PROPS); S["line"] = S.line.round(3)
    DUP["scores"] += int(S.duplicated(K).sum()); DUP["legs_univ"] += int(L.duplicated(K).sum())
    T = q(f"SELECT game_date d, app, name_key nk, prop, line::float8 line, side, status::text st FROM {NS}x2_settle_legs WHERE {w}")
    T["line"] = T.line.round(3); DUP["settle"] += int(T.duplicated(K).sum()); T = T.drop_duplicates(K)
    SP = q(f"SELECT game_date d, app, name_key nk, prop, line::float8 line, side, p_strict::float8 sp, 1 has_sp FROM {NS}x2_strict_price WHERE {w}"); SP["line"] = SP.line.round(3); SP = SP.drop_duplicates(K)
    Z = q(f"SELECT game_date d, app, name_key nk, prop, line::float8 line, side, p_strict::float8 zp, 1 has_z FROM {NS}x2_final2_price WHERE {w}"); Z["line"] = Z.line.round(3); Z = Z.drop_duplicates(K)
    P = q(f"SELECT game_date d, app, name_key nk, prop, line::float8 line, side, status::text play, reason FROM {NS}x2_play_v WHERE {w}"); P["line"] = P.line.round(3); P = P.drop_duplicates(K)
    m = L.merge(S.drop(columns=["app_i", "nk_id", "prop_id"]), on=K, how="outer", indicator=True)
    DUP["orphan_scores"] += int((m._merge == "right_only").sum()); DUP["legs_without_score_row"] += int((m._merge == "left_only").sum())
    m = m[m._merge != "right_only"].drop(columns="_merge")
    m = m.merge(T, on=K, how="left").merge(SP, on=K, how="left").merge(Z, on=K, how="left").merge(P, on=K, how="left")
    m["ps"] = np.where(m.has_sp == 1, m.sp, np.where(m.has_z == 1, m.zp, m.p_mkt))
    B = q(f"SELECT DISTINCT ON (game_date, player_id) game_date d, player_id pid, extract(epoch from cut_at)::float8 cut, p_play FROM {NS}x2_baseline_v2_rows WHERE layer='D' AND {w} ORDER BY game_date, player_id, (coalesce(status::text,'')='X'), game_id")
    m = m.merge(B[["d", "pid", "cut"]], on=["d", "pid"], how="left")
    ALL.append(m.drop(columns=["univ", "playable", "has_sp", "sp", "has_z", "zp", "late_capture"]).assign(late=m.late_capture.astype(str).isin(["t", "True"])))
    log(mon, len(m))
E = pd.concat(ALL, ignore_index=True); del ALL
for col in ("app", "prop", "side", "lt", "st", "play", "reason", "an", "al", "mult_src"): E[col] = E[col].astype("category")
E["season"] = np.where(E.d < "2025-07-01", "2024-25", np.where(E.d < "2026-07-01", "2025-26", "2026-27"))
E["split"] = np.where(E.d < "2024-12-01", "warm", np.where(E.d <= "2026-01-31", "dev", np.where(E.d < "2026-07-01", "val", "test")))
alt = E.is_alt.astype(str).isin(["t", "True"]).values; lts = E["lt"].astype(str).values
E["grp"] = np.where(np.isin(lts, ["goblin", "demon"]), lts, np.where(alt | (lts == "alternate"), "alt", "main"))
E["y"] = np.where(E.st == "W", 1., np.where(E.st == "L", 0., np.nan))
E["nk"] = E.nk.astype("category")
for col in ("pid", "mult", "ts", "tip", "mins_to_tip", "p_mkt", "pw", "pl", "pt", "pb", "be", "ps", "cut", "fv"):
    E[col] = pd.to_numeric(E[col], errors="coerce").astype(float)
def flush():
    c.execute(f"CREATE TABLE IF NOT EXISTS {NS}x2_f2chk_out (section text, row_no int, data jsonb)")
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"TRUNCATE {NS}x2_f2chk_out")
        with cur.copy(f"COPY {NS}x2_f2chk_out (section,row_no,data) FROM STDIN") as cp:
            for i, (sec, d_) in enumerate(OUT): cp.write_row((sec, i, d_))
    log("flushed", len(OUT))
log("rows", len(E))

# ------------------------------------------------------------------ 3 coverage and keys
emit("dups", [dict(**DUP, universe_rows=len(E), score_rows_matched=int(E.fv.notna().sum()), versions=sorted(E.fv.dropna().unique().tolist()), no_settle_row=int(E.st.isna().sum()), no_settle_row_dates=sorted(E.d[E.st.isna()].astype(str).unique().tolist())[-8:])])
C = pd.concat(COV); C["season"] = np.where(C.mon < "2025-07", "2024-25", np.where(C.mon < "2026-07", "2025-26", "2026-27"))
emit("coverage_legs", C.groupby(["season", "app", "lt", "playable", "univ"]).n.sum().reset_index().to_dict("records"))
for (s, a), g in E.groupby(["season", "app"], observed=True):
    un = g[g.pw.isna()]
    emit("coverage_total", [dict(season=s, app=a, legs=len(g), scored=int(g.pw.notna().sum()), scored_latest=int(g.pl.notna().sum()), unscored=len(un), unscored_with_base=int(un.pb.notna().sum()), unscored_no_pid=int(un.pid.isna().sum()), top_props=un["prop"].astype(str).value_counts().head(6).to_dict(), no_base_share=r5(g.pb.isna().mean()), late_capture=int(g.late.sum()), post_tip=int((g.mins_to_tip < 0).sum()))])
for k, g in E.groupby(["season", "app", "grp"], observed=True): emit("coverage_grp", [dict(season=k[0], app=k[1], grp=k[2], n=len(g), scored=int(g.pw.notna().sum()))])
for k, g in E.groupby(["season", "app", "play", "reason"], observed=True, dropna=False): emit("play", [dict(season=k[0], app=k[1], play=str(k[2]), reason=str(k[3]), n=len(g), scored=int(g.pw.notna().sum()))])
log("coverage")

# ------------------------------------------------------------------ 1 sign and direction
def viol(tab):
    h = tab.hit.values; n = tab.n.values; d = np.diff(h); se = np.sqrt(h[1:]*(1-h[1:])/n[1:] + h[:-1]*(1-h[:-1])/n[:-1])
    return int((d < 0).sum()), int((d < -2*se).sum())
for k, g in E[E.pw.notna()].groupby(["season", "app", "side"], observed=True):
    for scope, G in (("main", g[g.grp == "main"]), ("all", g)):
        G = G[G.y.notna()]
        if len(G) < 500: continue
        bins = pd.qcut(G.pw.rank(method="first"), 10, labels=False); t = G.groupby(bins).agg(n=("y", "size"), pred=("pw", "mean"), hit=("y", "mean"))
        v, v2 = viol(t); emit("decile", [dict(season=k[0], app=k[1], side=k[2], scope=scope, n=len(G), pred=np.round(t.pred.values, 4), hit=np.round(t.hit.values, 4), drops=v, drops_2se=v2)])
    G = g[(g.grp == "main") & g.pb.notna()]
    if len(G) >= 500:
        bins = pd.qcut(G.pb.rank(method="first"), 10, labels=False); t = G.groupby(bins).agg(n=("pw", "size"), pb=("pb", "mean"), pw=("pw", "mean"))
        r = dict(season=k[0], app=k[1], side=k[2], n=len(G), base=np.round(t.pb.values, 4), final=np.round(t.pw.values, 4), drops=int((np.diff(t.pw.values) < 0).sum()), corr=r5(np.corrcoef(lg(G.pb), lg(G.pw))[0, 1]))
        # baseline pull given the market: anchor P legs with an own strict price
        H = G[(G.an == "P") & G.ps.notna()]
        if len(H) > 500:
            X = np.column_stack([np.ones(len(H)), lg(H.ps), lg(H.pb) - lg(H.ps)]); coef = np.linalg.lstsq(X, lg(H.pw), rcond=None)[0]; r.update(nP=len(H), coef_price=r5(coef[1]), coef_base_minus_price=r5(coef[2]))
            yy = H[H.y.notna()]; dis = lg(yy.pb) - lg(yy.ps); lo, hi = np.quantile(dis, [.2, .8])
            r.update(res_when_base_low=r5((yy.y - yy.ps)[dis <= lo].mean()), res_when_base_high=r5((yy.y - yy.ps)[dis >= hi].mean()))
        N = G[G.an == "N"]
        if len(N) > 200: r.update(nN=len(N), corr_noanchor=r5(np.corrcoef(lg(N.pb), lg(N.pw))[0, 1]))
        emit("direction", [r])
# complements
P2 = E[E.pw.notna()][["season", "d", "app", "nk", "prop", "line", "side", "grp", "pw", "pb", "pl", "pt"]]
O = P2[P2.side == "O"]; U = P2[P2.side == "U"]; J = O.merge(U, on=["season", "d", "app", "nk", "prop", "line"], suffixes=("_o", "_u"))
for k, g in J.groupby(["season", "app"], observed=True):
    r = dict(season=k[0], app=k[1], pairs=len(g))
    for col in ("pw", "pl", "pb"):
        s = (g[col+"_o"] + g[col+"_u"]).dropna(); dev = (s-1).abs(); r[col] = dict(mean=r5(s.mean()), mad=r5(dev.mean()), p99=r5(dev.quantile(.99)), max=r5(dev.max()), share_gt05=r5((dev > .05).mean()))
    r["pt_diff_max"] = r5((g.pt_o - g.pt_u).abs().max()); emit("complement", [r])
del J, O, U, P2
log("direction")
# score map
V = q(f"SELECT app, p_win::float8 p, p_win_latest::float8 pl, score::float8 s, score_latest::float8 sl, ev::float8 ev, p_tie::float8 t, break_even::float8 be FROM {NS}x2_final2_v WHERE game_date BETWEEN '2026-12-01' AND '2026-12-23'")
for a, g in V[V.p.notna()].groupby("app"):
    g = g.sort_values("p"); p = np.clip(g.p, 1e-6, 1-1e-6); mine = 100*expit(4*(np.log(p/(1-p)) - np.log(BE0[a]/(1-BE0[a]))))
    emit("scoremap", [dict(app=a, n=len(g), max_abs_vs_formula=float(np.abs(mine-g.s).max()), decreasing_steps=int((np.diff(g.s.values) < -1e-9).sum()), ev_max_diff=float(np.nanmax(np.abs((1-g.t.fillna(0))*(g.p/g.be-1)-g.ev))))])

# ------------------------------------------------------------------ 2 leakage and fit windows
M = c.execute(f"SELECT kind, month, data, fitted_at::text FROM {NS}x2_final2_models WHERE kind IN ('final','hist') ORDER BY kind, month").fetchall()
lab_box = np.where(E.void.astype(str).isin(["t", "True"]), np.nan, pd.to_numeric(E.won, errors="coerce"))
lab = np.where(E.st.isna(), lab_box, E.y); usable = E.d.astype(str).values[np.isfinite(lab) & E.pw.notna().values]
usable = np.sort(usable.astype(str))
al = dict(c.execute(f"SELECT app_prop, prop FROM {NS}x2_baseline_v2_alias").fetchall())
raw = q(f"SELECT DISTINCT game_date d, player_id pid, prop FROM {NS}x2_legs WHERE app IN ('prizepicks','underdog','sleeper','betr','fliff','pick6') AND line_type='regular' AND NOT coalesce(is_alt,false) AND playable AND player_id IS NOT NULL")
MAIN = {"pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fantasy", "fga", "fgm", "fg3a", "fg2a", "fg2m", "fta", "ftm"}
raw["bp"] = raw["prop"].map(lambda p: al.get(p, p)); raw = raw[raw.bp.isin(MAIN)].drop_duplicates(["d", "pid", "bp"]); ld = np.sort(raw.d.astype(str).values)
for kind, month, data, at in M:
    first = month + "-01"
    if kind == "final":
        mine = int(np.searchsorted(usable, first, "left")); A = data.get("A", {}); b = data.get("0", {})
        emit("fitwin", [dict(month=month, stored_n=data.get("n"), legs_labelled_before_month=mine, diff=data.get("n") - mine, fitted_at=at)])
        for k_, v in b.items(): emit("models", [dict(month=month, anchor="PLCN"[int(k_)], b=np.round(v, 3))])
        if A: emit("models", [dict(month=month, A_slope_min=r5(min(v[1] for v in A.values())), A_int={f"{APPS[int(k_)//2]}_{'O' if int(k_)%2 else 'U'}": [round(v[0], 3), round(v[1], 3)] for k_, v in A.items()})])
    else:
        emit("fitwin_hist", [dict(month=month, stored_rows=data.get("rows"), upper_bound_lines_before_month=int(np.searchsorted(ld, first, "left")))])
# baseline cut versus the leg's board
G = E[E.cut.notna() & E.ts.notna() & E.pw.notna()]
late_base = (G.cut > G.ts)
for k, g in G.assign(lb=late_base, at=(G.cut > G.tip)).groupby(["season", "app"], observed=True):
    emit("basecut", [dict(season=k[0], app=k[1], n=len(g), share_cut_after_board=r5(g.lb.mean()), share_cut_after_tip=r5(g["at"].mean()), median_min_after=r5(((g.cut-g.ts)[g.lb]/60).median()) if g.lb.any() else 0)])
# strict / latest anchor audit
key = ["d", "nk", "prop", "line"]
E["_k"] = E.groupby(key, observed=True, sort=False).ngroup()
mins = E.loc[E.ps.notna()].groupby("_k").ts.min(); E["first_ps"] = E._k.map(mins)
anyl = E.loc[E.p_mkt.notna()].groupby("_k").ts.size(); hasl = E._k.map(anyl).notna().values
exists = (E.first_ps <= E.ts).values
for k, i in E.groupby(["season", "app"], observed=True).indices.items():
    g = E.iloc[i]; ex = exists[i]; sc = g.pw.notna().values; isP = (g.an == "P").values
    post = g.p_mkt.notna().values & g.ps.isna().values
    emit("strict", [dict(season=k[0], app=k[1], n=len(g), strict_P=int(isP.sum()), P_without_earlier_price=int((isP & ~ex).sum()), earlier_price_but_not_P=int((~isP & ex & sc).sum()),
        latest_P_mismatch=int((((g.al == "P").values) != hasl[i])[g.pl.notna().values].sum()), own_price_after_board=int(post.sum()), own_price_changed=int((g.p_mkt.notna() & g.ps.notna() & ((g.p_mkt-g.ps).abs() > 1e-6)).sum()),
        share_latest_differs_001=r5(((g.pw-g.pl).abs() > .001).mean()), share_latest_differs_02=r5(((g.pw-g.pl).abs() > .02).mean()))])
log("leak")
# raw sportsbook rows on sample dates
def nm(s): s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower(); s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s); return re.sub(r"[^a-z]", "", s)
PM = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
for d in ["2025-01-15", "2025-11-20", "2026-01-15", "2026-03-11", "2026-10-28", "2026-11-15", "2026-12-10", "2026-12-20"]:
    R = q(f"SELECT player, market_key, line::float8 line, extract(epoch from CASE WHEN event_id LIKE 'live-%' THEN fetched_at ELSE snapshot_ts END)::float8 cap FROM nba_market.board_snapshots WHERE game_date='{d}' AND snapshot_label='window' AND line IS NOT NULL AND bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','betonlineag','fanatics','pinnacle','novig','prophetx')")
    if not len(R): continue
    R["n"] = R.player.map(nm); R["prop"] = R.market_key.map(lambda s: PM.get(re.sub(r"^player_|_alternate$", "", s))); R["line"] = R.line.round(3)
    first = R.dropna(subset=["prop"]).groupby(["n", "prop", "line"]).cap.min().reset_index()
    g = E[E.d == d][["nk", "prop", "line", "ts", "ps", "p_mkt"]].copy(); g["n"] = g.nk.astype(str).map(nm); g["prop"] = g["prop"].astype(str)
    g = g.merge(first, on=["n", "prop", "line"], how="left")
    a_ = g[g.ps.notna() & g.cap.notna()]; b_ = g[g.ps.isna() & g.p_mkt.notna() & g.cap.notna()]
    emit("raw_book", [dict(date=d, strict_priced=int(g.ps.notna().sum()), matched_raw=len(a_), with_quote_at_or_before_board=int((a_.cap <= a_.ts+1).sum()), price_dropped_as_late=int((g.ps.isna() & g.p_mkt.notna()).sum()), late_matched=len(b_), late_all_quotes_after_board=int((b_.cap > b_.ts).sum()))])
log("raw"); flush()

# ------------------------------------------------------------------ 4 scorecard
def quality(E_, by, sec):
    for k, g in E_.groupby(by, observed=True):
        k = k if isinstance(k, tuple) else (k,); g = g[g.y.notna() & g.pw.notna()]
        for pop, h in (("base", g[g.pb.notna()]), ("base_price", g[g.pb.notna() & g.ps.notna()])):
            if len(h) < 300: continue
            y = h.y.values; r = dict(zip(by, k)); r.update(pop=pop, n=len(h), hit=r5(y.mean()), ll_coin=.69315)
            L_b = ll(h.pb.values, y); day = h.d.astype(str).values
            for nm_, p in (("final", h.pw.values), ("latest", h.pl.values), ("base", h.pb.values), ("price", h.ps.values)):
                if np.isfinite(p).mean() < .999: continue
                L_ = ll(p, y); r["ll_"+nm_] = r5(L_.mean()); r["sl_"+nm_] = r5(slope(p, y))
            d_ = ll(h.pw.values, y) - L_b; r["d_base"] = r5(d_.mean()); r["d_base_ci"] = boot(d_, day)
            if "ll_price" in r: d_ = ll(h.pw.values, y) - ll(h.ps.values, y); r["d_price"] = r5(d_.mean()); r["d_price_ci"] = boot(d_, day)
            emit(sec, [r])
quality(E[E.split != "warm"], ["split", "app"], "quality_all")
quality(E[(E.split != "warm") & (E.grp == "main")], ["split", "app"], "quality_main")
quality(E[(E.grp == "main")], ["season", "app"], "quality_season")
quality(E[(E.grp == "main") & (E.split != "warm")], ["split", "app", "side"], "quality_side")
log("quality"); flush()
RANK = {"final": "pw", "latest": "pl", "base": "pb"}
def pick(A, col):
    S = A[A[col].notna()].sort_values(["d", col, "nk", "prop", "line", "side"], ascending=[True, False, True, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    S = S.assign(r=S.groupby("d", observed=True).cumcount()); return S[S.r < 20]
def cell(g):
    g = g[g.y.notna()]
    if len(g) < 20: return None
    day = g.d.astype(str).values; r = dict(n=len(g), days=g.d.nunique(), hit=r5(g.y.mean()), hit_ci=boot(g.y.values, day), pred=r5(g.pw.mean()))
    h = g[g.be.notna()]
    if len(h) >= 20: ret = h.y.values/h.be.values - 1; r.update(roi=r5(ret.mean()), roi_ci=boot(ret, h.d.astype(str).values), be=r5(h.be.mean()))
    return r
SPL = {"dev": lambda x: x.split == "dev", "val": lambda x: x.split == "val", "test": lambda x: x.split == "test", "2024-25": lambda x: (x.season == "2024-25") & (x.split != "warm"), "2025-26": lambda x: x.season == "2025-26"}
def paired(a, b, days_of):
    def agg(x, col, days):
        x = x[x[col].notna()]; i = np.searchsorted(days, x.d.astype(str).values); return np.bincount(i, x[col].values, len(days)), np.bincount(i, minlength=len(days)).astype(float)
    a = a.assign(ret=a.y/a.be-1); b = b.assign(ret=b.y/b.be-1); days = np.union1d(a.d.astype(str).values, b.d.astype(str).values); D = len(days)
    if D < 10: return {}
    W = RNG.multinomial(D, np.full(D, 1/D), 2000); r = {}
    for col, nmx in (("y", "hit"), ("ret", "roi")):
        a1, a2 = agg(a, col, days); b1, b2 = agg(b, col, days)
        z = (W@a1)/np.maximum(W@a2, 1) - (W@b1)/np.maximum(W@b2, 1); r["d_"+nmx] = r5(a1.sum()/a2.sum() - b1.sum()/b2.sum()); r["d_"+nmx+"_ci"] = [r5(np.quantile(z, .025)), r5(np.quantile(z, .975))]
    return r
def topn(A, app, scope, sides, variants, tag):
    for side in sides:
        C_ = A if side == "both" else A[A.side == side]
        if not len(C_): continue
        S = {v: pick(C_, RANK[v]) for v in variants}
        for N in (5, 10, 20):
            for sp, f in SPL.items():
                cut = {v: S[v][(S[v].r < N)] for v in S}; cut = {v: x[f(x)] for v, x in cut.items()}
                if not len(cut[variants[0]]): continue
                for v in variants:
                    r = cell(cut[v])
                    if r: emit("top", [dict(tag=tag, app=app, side=side, rank=v, top=N, split=sp, **r)])
                if "base" in cut:
                    for v in variants:
                        if v != "base": emit("paired", [dict(tag=tag, app=app, side=side, top=N, split=sp, vs="base", rank=v, **paired(cut[v], cut["base"], None))])
                if "latest" in cut and "final" in cut: emit("paired", [dict(tag=tag, app=app, side=side, top=N, split=sp, vs="final", rank="latest", **paired(cut["latest"], cut["final"], None))])
cols = ["d", "split", "season", "app", "nk", "prop", "line", "side", "grp", "pw", "pl", "pb", "ps", "p_mkt", "be", "y", "play", "reason", "cut", "ts", "an", "al"]
for app in APPS:
    A = E.loc[(E.app == app) & (E.grp == "main") & E.pw.notna(), cols]
    if not len(A): continue
    # same pool for both rankings: legs with a baseline
    B_ = A[A.pb.notna()]
    topn(B_, app, "main", ["both", "U", "O"], ["final", "latest", "base"], "main")
    T_ = B_[B_.split == "test"]
    if len(T_):
        topn(T_[T_.play == "P"], app, "main", ["both", "U"], ["final", "latest", "base"], "open_only")
        topn(T_[T_.play.astype(str).isin(["P", "U"])], app, "main", ["both", "U"], ["final", "latest", "base"], "open_or_unknown")
    topn(B_[B_.cut.notna() & (B_.cut <= B_.ts)], app, "main", ["both"], ["final", "base"], "base_cut_before_board")
    # where the latest-price top 20 comes from
    S = pick(B_, "pl"); S = S[S.y.notna()]
    for sp, f in SPL.items():
        x = S[f(S)]
        if not len(x): continue
        moved = (x.pl - x.pw) > .02; post = x.p_mkt.notna() & x.ps.isna()
        emit("latest_src", [dict(app=app, split=sp, n=len(x), share_up_gt02=r5(moved.mean()), hit_up=r5(x.y[moved].mean()), hit_rest=r5(x.y[~moved].mean()), share_own_price_post_board=r5(post.mean()), hit_post=r5(x.y[post].mean()) if post.any() else None, P_latest_not_strict=r5(((x.al == "P") & (x.an != "P")).mean()))])
    log("top", app)
# calibration by score side
# ------------------------------------------------------------------ 5 owner matrix, PrizePicks regular lines
A = E.loc[(E.app == "prizepicks") & (E["lt"] == "regular") & (E.grp == "main") & E.pw.notna() & (E.split != "warm"), ["d", "season", "nk", "prop", "line", "side", "pw", "y", "be", "play"]].copy()
A["prop"] = A["prop"].astype(str); A["side"] = A.side.astype(str); A["d"] = A.d.astype(str); A["nk"] = A.nk.astype(str)
def ranked(X, grp):
    S = X.sort_values(grp + ["d", "pw", "nk", "line"], ascending=[True]*len(grp)+[True, False, True, True], kind="stable").drop_duplicates(grp + ["d", "nk"])
    S = S.assign(r=S.groupby(grp + ["d"]).cumcount()+1); return S[S.y.notna()]
S = pd.concat([ranked(A, ["prop", "side"]), ranked(A, ["side"]).assign(prop="ALL")], ignore_index=True)
BANDS = [("top3", 1, 3), ("top5", 1, 5), ("top7", 1, 7), ("top10", 1, 10), ("top20", 1, 20), ("r21-40", 21, 40)]
BE = 6 ** (-1/3); SE = ["2024-25", "2025-26", "2026-27"]
S["si"] = S.season.map({s: i for i, s in enumerate(SE)}); S["c"] = S.groupby(["prop", "side"]).ngroup(); nc = S.c.max()+1
masks = [((S.r >= lo) & (S.r <= hi)).values for _, lo, hi in BANDS]; idx = (S.c.values*3 + S.si.values)
def table(y):
    H = []; Nn = []
    for m in masks:
        n = np.bincount(idx[m], minlength=nc*3).reshape(nc, 3); h = np.bincount(idx[m], y[m], minlength=nc*3).reshape(nc, 3); Nn.append(n); H.append(h/np.maximum(n, 1))
    return np.stack(H, 1), np.stack(Nn, 1)   # cell x band x season
H, N = table(S.y.values); exam = (N >= 25).all(2); win = exam & (H > BE).all(2)
names = S.drop_duplicates("c").sort_values("c")[["prop", "side"]].values
for i in range(nc):
    for j, (b, _, _) in enumerate(BANDS):
        if exam[i, j]: emit("matrix", [dict(prop=names[i][0], side=names[i][1], band=b, n=N[i, j].tolist(), hit=np.round(H[i, j], 4).tolist(), all3=bool(win[i, j]))])
# chance level: shuffle outcomes among the candidates of the same prop, side and day (rank then carries no information)
g = S.groupby(["prop", "side", "d"]).ngroup().values; base_order = np.lexsort((np.arange(len(S)), g)); y = S.y.values; sims = []
for it in range(500):
    perm = np.lexsort((RNG.random(len(S)), g)); yy = np.empty(len(S)); yy[base_order] = y[perm]; h2, n2 = table(yy); sims.append(int((exam & (h2 > BE).all(2)).sum()))
sims = np.array(sims)
emit("matrix_sum", [dict(cells_examined=int(exam.sum()), cells_possible=int(exam.size), all_three=int(win.sum()), all_three_LESS=int(sum(win[i].sum() for i in range(nc) if names[i][1] == "U")), shuffle_mean=float(sims.mean()), shuffle_p95=float(np.quantile(sims, .95)), shuffle_p_ge_observed=float((sims >= win.sum()).mean()), pooled_base_rate_LESS=r5(S.y[(S.side == "U") & (S["prop"] == "ALL")].mean()), pooled_base_rate_MORE=r5(S.y[(S.side == "O") & (S["prop"] == "ALL")].mean()))])
for (side, se), x in S[S["prop"] == "ALL"].groupby(["side", "season"]): emit("matrix_base", [dict(side=side, season=se, hit_all_ranks=r5(x.y.mean()), n=len(x), open_share_top20=r5((x[x.r <= 20].play == "P").mean()))])
log("matrix"); flush()
# ------------------------------------------------------------------ 6 daily = history, and the formula recomputed independently
D = q(f"SELECT game_date d, app, name_key nk, prop, line::float8 line, side::text side, mult::float8 mult, break_even::float8 be, p_base::float8 pb, p_corr::float8 pc, p_tie::float8 pt, p_mkt_strict::float8 ps, p_mkt_latest::float8 pm, anchor::text an, anchor_latest::text al, p_win::float8 pw, ev::float8 ev, score::float8 sc, p_win_latest::float8 pl, score_latest::float8 scl, params_month, formula_version, pre_tip, extract(epoch from snapshot_ts)::float8 ts FROM {NS}x2_daily_final2 WHERE game_date='2026-12-23'")
D["line"] = D.line.round(3)
H_ = E[E.d == "2026-12-23"][K + ["pw", "pl", "pt", "pb", "be", "an", "al", "mult_src", "fv"]].copy()
for col in ("app", "prop", "side", "nk", "d", "an", "al", "mult_src"): H_[col] = H_[col].astype(str)
J = D.merge(H_, on=K, how="outer", suffixes=("", "_h"), indicator=True); b = J[J._merge == "both"]
r = dict(daily=len(D), history=len(H_), matched=len(b), only_daily=int((J._merge == "left_only").sum()), only_history=int((J._merge == "right_only").sum()), pre_tip=D.pre_tip.astype(str).value_counts().to_dict(), params=D.params_month.unique().tolist(), version=D.formula_version.unique().tolist())
for col in ("pw", "pl", "pt", "pb", "be"): r["max_"+col] = float((b[col]-b[col+"_h"]).abs().max()); r["nullmis_"+col] = int((b[col].isna() != b[col+"_h"].isna()).sum())
r["anchor_diff"] = int(((b.an.astype(str) != b.an_h) | (b.al.astype(str) != b.al_h)).sum())
emit("daily", [r])
P_ = c.execute(f"SELECT data FROM {NS}x2_final2_models WHERE kind='final' AND month='2026-12'").fetchone()[0]
J = b.reset_index(drop=True); s = np.where(J.side == "O", 1., -1.)
us = J.mult_src.isin(["captured", "price_derived"]) & (J.mult > 0) & J.app.isin(["underdog", "sleeper", "fliff", "fliff_sb"])
qq = np.where(us, np.clip(np.where(J.app == "underdog", .5, 1.)/J.mult.where(us, 1.), .01, .98), np.nan)
J["qo"] = np.where(J.side == "O", qq, np.nan); J["qu"] = np.where(J.side == "U", qq, np.nan)
mx = J.groupby(["app", "nk", "prop", "line"])[["qo", "qu"]].transform("max"); pair = us & mx.qo.notna() & mx.qu.notna()
me = np.where(J.side == "O", mx.qo, mx.qu); xp = np.where(pair, lg(np.where(pair, me/(mx.qo+mx.qu), .5)), 0.); xu = np.where(us & ~pair, lg(np.nan_to_num(qq, nan=.5)), 0.); unp = (us & ~pair).astype(float)
for tag, pcol, ancol, wcol in (("strict", "ps", "an", "pw"), ("latest", "pm", "al", "pl")):
    J["po"] = np.where(J.side == "O", J[pcol], 1-J[pcol])
    Q = J[J.po.notna()].groupby(["nk", "prop", "line", "ts"]).po.mean().reset_index()
    jj = J[["nk", "prop", "line", "ts"]].reset_index().merge(Q, on=["nk", "prop", "line"], suffixes=("", "_q"))
    if tag == "strict": jj = jj[jj.ts_q <= jj.ts]
    ex = jj.sort_values(["index", "ts_q"]).drop_duplicates("index", keep="last").set_index("index").po.reindex(J.index).values
    for at, code in ((0, "P"), (3, "N")):
        i = np.flatnonzero((J[ancol] == code).values & J[wcol].notna().values)
        if not len(i): continue
        zm = np.zeros(len(i)) if code == "N" else s[i]*lg(np.where(np.isfinite(ex[i]), ex[i], np.nan))
        if code == "P": zm = np.where(s[i] > 0, lg(ex[i]), -lg(ex[i]))
        zd = np.where(J.pb.notna().values[i], lg(J.pc.fillna(.5).values[i]) - zm, 0.)
        X = np.column_stack([np.ones(len(i)), zm, zd, xp[i], pair.values[i].astype(float), xu[i], unp.values[i]])
        bb = np.array(P_["0"][str(at)]); e = X@bb; ak = np.array([APPS.index(a)*2 + int(sd == "O") for a, sd in zip(J.app.values[i], J.side.values[i])])
        AA = np.array([P_["A"].get(str(k_), [0., 1.]) for k_ in ak]); mine = expit(AA[:, 0] + AA[:, 1]*e); d_ = np.abs(mine - J[wcol].values[i])
        emit("daily", [dict(variant=tag, anchor=code, legs=len(i), max_abs=float(np.nanmax(d_)), p999=float(np.nanquantile(d_, .999)), share_gt_1e4=float((d_ > 1e-4).mean()), LESS=int((s[i] < 0).sum()))])
for sd, g in b.groupby("side"):
    g = g[g.pb.notna()]; emit("daily", [dict(side=sd, n=len(g), corr_pc_pb=r5(np.corrcoef(g.pc, g.pb)[0, 1]), mean_pc_minus_pb=r5((g.pc-g.pb).mean()))])
pr = D.pivot_table(index=["app", "nk", "prop", "line"], columns="side", values=["pc", "pb"]).dropna()
emit("daily", [dict(pairs=len(pr), pc_sum_mad=float((pr["pc"]["O"]+pr["pc"]["U"]-1).abs().max()), pb_sum_max=float((pr["pb"]["O"]+pr["pb"]["U"]-1).abs().max()))])
log("daily")
# ------------------------------------------------------------------ store
flush()
log("stored", len(OUT), c.execute(f"SELECT pg_total_relation_size('{NS}x2_f2chk_out')").fetchone()[0])
