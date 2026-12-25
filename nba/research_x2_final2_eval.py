#!/usr/bin/env python3
"""X2 FINAL SCORING v2: build, choice, certification, scorecard. Formula = nba/x2_final2.py. Docs: nba/research/X2_FINAL2.md
STAGE=dev      reads nothing dated 2026-07-01 or later: fits designs S / M / R walk-forward, compares, stores the choice by the fixed rule
STAGE=history  rebuilds every date into nba_research.x2_final2_scores with the stored choice (monthly walk-forward)
STAGE=cert     coverage, duplicates, replay of DATES through the daily entry point, refit of MONTHS with the future removed, price function check
STAGE=score    scorecard from the stored table; SEASONS=dev,val (default) or test for the single 2026-27 read
STAGE=refit    MONTH=YYYY-MM: size of the difference between a refit baseline bundle and the stored one (read only)"""
import os, subprocess, sys
STAGE = os.environ.get("STAGE", "dev")
PIN = ["psycopg[binary]==3.2.3", "numpy==2.1.3", "pandas==2.2.3", "scipy==1.14.1", "lightgbm==4.5.0", "numba==0.61.0"] if STAGE == "refit" else ["psycopg[binary]==3.3.11", "numpy==2.4.6", "pandas==3.1.2", "scipy==1.17.1", "lightgbm==4.5.0"]
if os.environ.get("GITHUB_ACTIONS") and not os.environ.get("F2_PINNED"):      # the package versions of the workflow that scores daily (refit: of the baseline workflow)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *PIN]); os.environ["F2_PINNED"] = "1"; os.execv(sys.executable, [sys.executable, "-u", *sys.argv])
import json, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import x2_final2 as Z
from x2_final2 import log, T, NS
F = Z.F; OUT = []; RUN = os.environ.get("GITHUB_RUN_ID", "local"); DEVEND = os.environ.get("DEVEND", "2026-01-31"); HOLD = "2026-07-01"
def emit(section, rows):
    for r in rows: OUT.append((section, len(OUT), json.dumps({**r, "run": RUN}, default=lambda x: None if x != x else x.item() if hasattr(x, "item") else str(x)).replace("NaN", "null").replace("-Infinity", "null").replace("Infinity", "null")))
def flush(c, sections):
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"DELETE FROM {T}out WHERE section = ANY(%s)", (sections,))
        with cur.copy(f"COPY {T}out (section,row_no,data) FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
    OUT.clear()
def split_of(dn): a, b = Z.dnum([DEVEND, HOLD]); return np.where(dn <= a, "dev", np.where(dn < b, "val", "test"))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def slope(p, y, w=None):
    if len(y) < 200 or np.std(p) < 1e-6: return None
    return float(F.newton(np.column_stack([np.ones(len(p)), Z.logit(p)]), y, np.ones(len(y)) if w is None else w, np.array([0., 1.]), 1e-6, it=25)[1])
def day_ci(v, w, day):
    """day-clustered mean and standard error"""
    k = pd.factorize(day)[0]; s = np.bincount(k, v * w); n = np.bincount(k, w); m = s.sum() / n.sum(); D = len(n); return float(m), float(np.sqrt(((s - m * n) ** 2).sum() * D / max(D - 1, 1)) / n.sum())
RNG = np.random.default_rng(11)
def boot(num, day, reps=1000):
    """day-clustered bootstrap 95% interval of a mean"""
    k = pd.factorize(day)[0]; s = np.bincount(k, num); n = np.bincount(k).astype(float); D = len(n)
    if D < 5: return None, None
    W = RNG.multinomial(D, np.full(D, 1 / D), reps); r = (W @ s) / np.maximum(W @ n, 1); return float(np.quantile(r, .025)), float(np.quantile(r, .975))

# ------------------------------------------------------------------ dev: choose the form
def walk(TR, months, design):
    p = np.full(len(TR), np.nan); PAR = {}; o = Z.dnum([m + "-01" for m in months] + [str((pd.Period(months[-1], "M") + 1).start_time.date())]); dn = TR.dn.values; j = np.searchsorted(dn, o)
    for i, m in enumerate(months):
        t = TR.iloc[:j[i]]; PAR[m] = Z.fit(t, t.y.values, t.w.values, design); s = slice(j[i], j[i + 1]); p[s] = Z.apply(TR.iloc[s], PAR[m]) if j[i + 1] > j[i] else p[s]
    return p, PAR
def dev(c):
    Z.setup(c); TR = []; PB = []; a, b = "2024-10-01", "2026-06-30"
    for d, L, E in Z.history(c, a, b):
        t = Z.training(d, L, E); TR.append(t); PB.append(E.loc[t.index, ["p_base", "p_corr", "has"]].assign(ps=E.p_mkt_strict))
    TR = pd.concat(TR, ignore_index=True); PB = pd.concat(PB, ignore_index=True); log("settled legs", len(TR)); assert TR.dn.max() < Z.dnum([HOLD])[0]; months = Z.month_list(a, b); y, w, dn = TR.y.values, TR.w.values, TR.dn.values; sp = split_of(dn)
    PR = {"market_only": Z.apply(TR, {"design": "S", "0": {}, "1": {}, "2": {}, "A": {}})}
    for g in ("S", "M", "R"): PR[g], _ = walk(TR, months, g); log("walked", g)
    PR["baseline"] = PB.p_base.values; PR["baseline_corrected"] = PB.p_corr.values; ev = dn >= Z.dnum(["2024-12-01"])[0]; al = np.array(Z.APPS)[TR.app_i.values]
    for s in ("dev", "val"):
        m0 = ev & (sp == s)
        for k, p in PR.items():
            for scope, m in [("all", m0)] + [(x, m0 & (al == x)) for x in Z.APPS]:
                hb = m & PB.has.values.astype(bool) & np.isfinite(p)
                if hb.sum() > 500: emit("dev_ll", [dict(split=s, scope=scope, model=k, n=int(hb.sum()), logloss=np.average(ll(p[hb], y[hb]), weights=w[hb]), slope=slope(p[hb], y[hb], w[hb]))])
        mn = np.isin(TR.fam_i.values, [0, 1, 2, 3, 4, 6]) & m0 & PB.has.values.astype(bool) & (TR.lt_i.values == 0)
        for k in ("baseline", "baseline_corrected"): emit("dev_corr", [dict(split=s, model=k, n=int(mn.sum()), logloss=np.average(ll(PR[k][mn], y[mn]), weights=w[mn]), slope=slope(PR[k][mn], y[mn], w[mn]))])
        dc, se = day_ci(ll(PR["baseline_corrected"][mn], y[mn]) - ll(PR["baseline"][mn], y[mn]), w[mn], dn[mn]); emit("dev_corr", [dict(split=s, model="difference", d=dc, se=se)])
    pick = "S"; steps = []
    for lo, hi in (("S", "M"), ("M", "R"), ("S", "R")):
        ok = True; r = dict(simple=lo, complex=hi)
        for s in ("dev", "val"):
            m = ev & (sp == s); d, se = day_ci(ll(PR[lo][m], y[m]) - ll(PR[hi][m], y[m]), w[m], dn[m]); r[f"gain_{s}"] = d; r[f"se_{s}"] = se; ok &= d >= .0003 and d >= 2 * se
        r["passes"] = bool(ok); steps.append(r)
        if ok and lo == pick: pick = hi
    emit("dev_rule", steps + [dict(chosen=pick, rule="move to a more complex form only if log loss improves by at least .0003 and 2 day-clustered standard errors on development AND on validation")])
    _, cfg, _ = Z.get_model(c, "config", "all"); cfg["design"] = pick; Z.save_model(c, "config", "all", cfg); flush(c, ["dev_ll", "dev_corr", "dev_rule"]); log("CHOSEN", pick, steps)

# ------------------------------------------------------------------ history
def history(c):
    Z.setup(c); _, cfg, _ = Z.get_model(c, "config", "all"); design = cfg["design"]; a = "2024-10-01"; b = str(c.execute(f"SELECT max(game_date) FROM {F.LEGS} WHERE won IS NOT NULL").fetchone()[0]); log("design", design, "to", b)
    c.execute(f"DROP VIEW IF EXISTS {T}v"); c.execute(f"DROP TABLE IF EXISTS {T}scores"); c.execute(Z.SCORES_DDL); TR = []; cur = None; P = None; tot = 0; buf = []
    def put():
        nonlocal tot
        if not buf: return
        D = pd.concat(buf, ignore_index=True); Z.copy_csv(c, T + "scores", D); tot += len(D); buf.clear()
    N = Q = {}
    for d, L, E in Z.history(c, a, b, only_new=False):
        if d[:7] != cur:
            put(); cur = d[:7]
            t = pd.concat(TR, ignore_index=True) if TR else None
            if t is not None: TR = [t]
            P = Z.fit_final(t, cur, design) if t is not None else Z.fit(E.iloc[:0], None, None, design); Z.save_model(c, "final", cur, P); log("month", cur, "training legs", P["n"], "stored", tot)
        R = pd.concat([E, Z.score_frame(E, P)], axis=1)
        if set(L.nk) - set(N): N = Z.ids(c, "names", "nk_id", "name_key", L.nk.unique())
        if set(L["prop"]) - set(Q): Q = Z.ids(c, "props", "prop_id", "prop", L["prop"].unique())
        at = np.array(list(Z.ATY)); f4 = Z.f4
        buf.append(pd.DataFrame(dict(game_date=d, nk_id=L.nk.map(N).values, line=L.line.values, p_win=f4(R.p_win), p_win_latest=f4(R.p_win_latest), p_tie=f4(R.p_tie), p_base=f4(R.p_base), break_even=f4(R.be), app=R.app_i.values, prop_id=L["prop"].map(Q).values, fv=Z.FV, side=L.side.values, anchor=at[R["at"].values], anchor_latest=at[R.at_latest.values])))
        TR.append(Z.training(d, L, E))
    put(); Z.setup(c); c.execute(f"ANALYZE {T}scores"); emit("history", [dict(rows=tot, design=design, to=b, seconds=time.time() - Z.T0, mb=c.execute(f"SELECT pg_total_relation_size('{T}scores')/1048576.0").fetchone()[0])]); flush(c, ["history"]); log("stored", tot)

# ------------------------------------------------------------------ certification
def cert(c):
    import x2_daily_final as DF
    sea = "CASE WHEN game_date<'2025-07-01' THEN '2024-25' WHEN game_date<'2026-07-01' THEN '2025-26' ELSE '2026-27' END"; apps = "(ARRAY[" + ",".join(f"'{a}'" for a in Z.APPS) + "])"
    A = Z.q(c, f"SELECT {sea} season, app, count(*) legs, count(DISTINCT game_date) dates FROM {F.LEGS} WHERE playable AND line_type<>'promo' GROUP BY 1,2"); S = Z.q(c, f"SELECT {sea} season, {apps}[app+1] app, count(*) n, count(p_win) scored, count(p_win_latest) scored_latest, count(DISTINCT game_date) sdates, count(DISTINCT fv) versions, count(*) FILTER (WHERE p_base IS NOT NULL) with_baseline FROM {T}scores GROUP BY 1,2")
    emit("coverage", A.merge(S, on=["season", "app"], how="outer").to_dict("records")); dup = c.execute(f"SELECT coalesce(sum(n-1),0), count(*) FROM (SELECT count(*) n FROM {T}scores GROUP BY game_date, app, nk_id, prop_id, line, side HAVING count(*)>1) z").fetchone(); emit("duplicates", [dict(extra_rows=int(dup[0]), keys=int(dup[1]), versions=[r[0] for r in c.execute(f"SELECT DISTINCT fv FROM {T}scores").fetchall()])]); log("coverage done", dup)
    # live = history: the daily entry point (one date, no result column, the daily strict-price function) against the stored rows
    DATES = os.environ.get("DATES", "2024-10-25,2024-11-20,2024-12-15,2025-01-15,2025-02-10,2025-03-12,2025-04-10,2025-10-25,2025-11-20,2025-12-10,2026-01-15,2026-02-07,2026-03-11,2026-04-15,2026-10-21,2026-10-28,2026-11-10,2026-11-21,2026-11-27,2026-12-05,2026-12-15,2026-12-20,2026-12-22,2026-12-23").split(",")
    for d in DATES:
        t = time.time(); L = Z.load_legs(c, d, d)
        if not len(L): emit("replay", [dict(date=d, legs=0)]); continue
        K = DF.load_legs(c, d); first = DF.A.schedule(c, [d]); first = first.tip.min() if len(first) else pd.to_datetime(K.ct, utc=True, format="ISO8601").min(); ps, pst = DF.strict_price(c, d, K, first); k = ["app", "nk", "prop", "line", "side"]; J = L[k].merge(K[k].assign(ps=ps), on=k, how="left"); st_ = L.p_strict.values.astype(float); pn = J.ps.values.astype(float)
        R, info = Z.run_day(c, d, L, pn); H = Z.q(c, f"SELECT app, name_key nk, prop, line, side, p_win, p_win_latest, p_tie, p_base, break_even, ev, ev_latest, score, score_latest, anchor::text an, anchor_latest::text al FROM {T}v WHERE game_date='{d}'")
        at = np.array(list(Z.ATY)); mine = L[k].assign(p_win=R.p_win.values, p_win_latest=R.p_win_latest.values, p_tie=R.p_tie.values, p_base=R.p_base.values, break_even=R.be.values, an=at[R["at"].values], al=at[R.at_latest.values]); M = mine.merge(H, on=k, how="outer", suffixes=("", "_h"), indicator=True); b = M._merge == "both"; num = ["p_win", "p_win_latest", "p_tie", "p_base", "break_even"]; x = M.loc[b, num].values.astype(float); h = M.loc[b, [n + "_h" for n in num]].values.astype(float); x4 = x.astype(np.float32); h4 = h.astype(np.float32)
        r = dict(date=d, legs=len(L), stored=len(H), matched=int(b.sum()), only_live=int((M._merge == "left_only").sum()), only_stored=int((M._merge == "right_only").sum()), numbers=int(np.isfinite(h).sum()), max_abs_diff=float(np.nanmax(np.abs(x4.astype(float) - h4))), rows_any_diff=int(((x4 != h4) & ~(np.isnan(x4) & np.isnan(h4))).any(axis=1).sum()), null_mismatch=int((np.isnan(x) != np.isnan(h)).sum()), anchor_diff=int(((M.an != M.an_h) | (M.al != M.al_h))[b].sum()),
                 strict_price_max_diff=float(np.nanmax(np.abs(st_ - pn))) if np.isfinite(st_ - pn).any() else None, strict_null_mismatch=int((np.isnan(st_) != np.isnan(pn)).sum()), seconds=round(time.time() - t, 1), **{q_: info[q_] for q_ in ("status", "params_month", "hist_month")}); emit("replay", [r]); log("replay", r)
    # the probability at the line against the baseline's SQL function
    d = "2026-12-20"; P = Z.q(c, f"SELECT s.app, s.name_key, s.prop, s.line, s.side, s.p_base, b.p_over, b.p_under FROM (SELECT * FROM {T}v WHERE game_date='{d}' AND p_base IS NOT NULL ORDER BY md5(name_key||prop||line::text||side||app) LIMIT 1500) s JOIN LATERAL (SELECT player_id FROM {F.LEGS} l WHERE l.app=s.app AND l.game_date='{d}' AND l.name_key=s.name_key AND l.player_id IS NOT NULL LIMIT 1) l ON true CROSS JOIN LATERAL {NS}x2_bv2_price('{d}','D',l.player_id,s.prop,s.line::float8) b")
    v = np.where(P.side == "O", P.p_over, P.p_under) / (P.p_over + P.p_under); emit("price_function", [dict(date=d, legs=len(P), max_abs_diff=float(np.max(np.abs(v - P.p_base))))]); log(OUT[-1])
    # leak test: everything that is fitted, fitted again from inputs that end the day before the month
    _, cfg, _ = Z.get_model(c, "config", "all")
    for m in [x for x in os.environ.get("MONTHS", "2025-03,2026-11").split(",") if x]:
        end = str((pd.Timestamp(m + "-01") - pd.Timedelta(days=1)).date()); TR = pd.concat([Z.training(d, L, E) for d, L, E in Z.history(c, "2024-10-01", end)], ignore_index=True); P = Z.fit_final(TR, m, cfg["design"]); _, S0, _ = Z.get_model(c, "final", m); mx = 0.; miss = 0; k_ = 0
        for g in "012A":
            miss += len(set(P[g]) ^ set(S0[g]))
            for a in set(P[g]) & set(S0[g]): mx = max(mx, float(np.abs(np.array(P[g][a]) - np.array(S0[g][a])).max())); k_ += len(P[g][a])
        B = Z.Base(c, f"game_date<='{end}'"); LN = Z.Lines(Z.load_lines(c, m + "-01"), B, Z.load_maps(c), Z.load_alias(c)); txt = Z.ensure_hist(c, LN, B, [m], save=False, only_new=False)[m]; _, _, bl = Z.get_model(c, "hist", m); old = None if bl is None else Z.zlib.decompress(bytes(bl)).decode(); A = LN.own_feats(B)[-20000:]; dg = 0. if txt == old else float(np.abs(Z.booster(txt).predict(A) - Z.booster(old).predict(A)).max())
        emit("leak", [dict(month=m, last_input_date=end, training_legs=len(TR), stored_training_legs=S0["n"], parameters=k_, max_abs_param_diff=mx, cells_only_one_side=miss, gap_model_identical_text=bool(txt == old), gap_model_max_pred_diff=dg)]); log(OUT[-1])
    flush(c, ["coverage", "duplicates", "replay", "price_function", "leak"])

# ------------------------------------------------------------------ scorecard
def frame(c, a, b):
    out = []
    for mon in Z.month_list(a, b):
        lo, hi = mon + "-01", min(b, str(pd.Period(mon, "M").end_time.date())); L = Z.load_legs(c, lo, hi, True)
        if not len(L): continue
        S = Z.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_win ps, p_win_latest pl, p_tie, p_base pb, break_even be, ev evs, ev_latest evl, anchor::text an FROM {T}v WHERE game_date BETWEEN '{lo}' AND '{hi}'"); k = ["d", "app", "nk", "prop", "line", "side"]; m = L[k + ["pid", "lt", "is_alt", "p_strict", "p_mkt"]].assign(y=Z.label(L)).merge(S, on=k, how="inner"); assert len(m) == len(L) == len(S), (mon, len(m), len(L), len(S)); out.append(m)
    E = pd.concat(out, ignore_index=True); E["dn"] = Z.dnum(E.d); E["split"] = split_of(E.dn.values); E["season"] = F.season(E.d.values.astype(str)); alt = E.is_alt.astype(str).isin(["t", "True"]); E["grp"] = np.where(E["lt"].isin(["goblin", "demon"]), E["lt"], np.where(alt | (E["lt"] == "alternate"), "alt", "main")); E["whole"] = E.line == E.line.round(); E["pm"] = E.p_strict
    E["rk_base"] = E.pb; return E
def quality(E, by, section, models):
    for k, i in E.groupby(by, sort=True).indices.items():
        k = k if isinstance(k, tuple) else (k,); S = E.iloc[i]; S = S[np.isfinite(S.y) & np.isfinite(S.ps)]
        for pop, G in (("with_baseline", S[S.pb.notna()]), ("with_baseline_and_price", S[S.pb.notna() & S.pm.notna()])):
            if len(G) < 300: continue
            y = G.y.values.astype(float); one = np.ones(len(G)); base = ll(G.pb.values.astype(float), y); r = dict(zip(by, k)); r.update(pop=pop, n=len(G), hit=float(y.mean()), coin=float(np.log(2)))
            for nm, col in models:
                p = G[col].values.astype(float); okp = np.isfinite(p)
                if okp.mean() < .999: continue
                r["ll_" + nm] = float(ll(p, y).mean()); r["slope_" + nm] = slope(p, y)
                if nm != "base": d, se = day_ci(ll(p, y) - base, one, G.dn.values); r["d_" + nm] = d; r["se_" + nm] = se
            if "ll_price" in r: d, se = day_ci(ll(G.ps.values.astype(float), y) - ll(G.pm.values.astype(float), y), one, G.dn.values); r["final_minus_price"] = d; r["se_fp"] = se
            emit(section, [r])
def cell(G, base):
    G = G[np.isfinite(G.y)]
    if len(G) < 20: return None
    y = G.y.values.astype(float); r = dict(base, n=len(G), days=int(G.dn.nunique()), hit=float(y.mean()), pred=float(G.ps.mean())); r["hit_lo"], r["hit_hi"] = boot(y, G.dn.values); R = G[np.isfinite(G.be)]
    if len(R) >= 20: ret = R.y.values / R.be.values - 1; r["n_roi"] = len(R); r["be"] = float(R.be.mean()); r["roi"] = float(ret.mean()); r["roi_lo"], r["roi_hi"] = boot(ret, R.dn.values)
    return r
RANK = {"final": "ps", "ev": "evs", "final_latest": "pl", "ev_latest": "evl", "baseline": "rk_base", "price": "pm"}
def tops(E, spl):
    """top N legs a day per app, one leg per player. Whole rows (ties, voids) take a slot but do not count in hit or ROI"""
    for app in Z.APPS:
        A = E[(E.app == app) & np.isfinite(E.ps)]
        if not len(A): continue
        for scope in ("main", "all"):
            B = A if scope == "all" else A[A.grp == "main"]
            for side in ("both", "U", "O"):
                C = B if side == "both" else B[B.side == side]
                for rk, col in RANK.items():
                    S = C[np.isfinite(C[col])]
                    if scope == "all" and rk in ("final", "final_latest", "baseline", "price"): continue      # ranking alternate rungs by probability only picks the lowest payouts
                    S = S.sort_values(["dn", col, "nk", "prop", "line", "side"], ascending=[True, False, True, True, True, True], kind="stable").drop_duplicates(["dn", "nk"]); S = S.assign(r=S.groupby("dn").cumcount())
                    for N in (5, 10, 20):
                        X_ = S[S.r < N]
                        for s in spl:
                            G = X_[X_[s[0]] == s[1]]; b = dict(app=app, scope=scope, side=side, rank=rk, top=N, split=s[1]); r = cell(G, dict(b, part="all"))
                            if r: emit("top", [r])
                            if rk in ("final", "ev") and N in (10, 20) and r:
                                for part, g in (("MORE", G[G.side == "O"]), ("LESS", G[G.side == "U"]), ("whole", G[G.whole]), ("half", G[~G.whole]), ("priced", G[G.pm.notna()]), ("unpriced", G[G.pm.isna()])):
                                    if side != "both" and part in ("MORE", "LESS"): continue
                                    v = cell(g, dict(b, part=part))
                                    if v: emit("top", [v])
def paired(E, spl):
    """final score against the baseline alone: difference of the day's top-N hit rate and ROI, day bootstrap"""
    for app in Z.APPS:
        A = E[(E.app == app) & (E.grp == "main") & np.isfinite(E.ps) & E.pb.notna()]
        for side in ("both", "U", "O"):
            C = A if side == "both" else A[A.side == side]
            if not len(C): continue
            for N in (5, 10, 20):
                P = {}
                for rk, col in (("final", "ps"), ("ev", "evs"), ("baseline", "rk_base")):
                    S = C[np.isfinite(C[col])].sort_values(["dn", col, "nk", "prop", "line", "side"], ascending=[True, False, True, True, True, True], kind="stable").drop_duplicates(["dn", "nk"]); S = S[S.groupby("dn").cumcount() < N]; S = S[np.isfinite(S.y)]; P[rk] = S.assign(ret=S.y / S.be - 1)
                for s in spl:
                    b = P["baseline"][P["baseline"][s[0]] == s[1]]
                    for rk in ("final", "ev"):
                        f = P[rk][P[rk][s[0]] == s[1]]; days = np.union1d(b.dn, f.dn); D = len(days)
                        if D < 10: continue
                        g = lambda x, col: (np.bincount(np.searchsorted(days, x.dn), x[col].fillna(0), D), np.bincount(np.searchsorted(days, x.dn), x[col].notna().astype(float), D)); W = RNG.multinomial(D, np.full(D, 1 / D), 1000); r = dict(app=app, side=side, top=N, rank=rk, split=s[1], days=D, n_final=len(f), n_base=len(b))
                        for col in ("y", "ret"):
                            (a1, a2), (b1, b2) = g(f, col), g(b, col)
                            if a2.sum() and b2.sum(): z = (W @ a1) / np.maximum(W @ a2, 1) - (W @ b1) / np.maximum(W @ b2, 1); r["d_" + col] = float(a1.sum() / a2.sum() - b1.sum() / b2.sum()); r[f"d_{col}_lo"], r[f"d_{col}_hi"] = float(np.quantile(z, .025)), float(np.quantile(z, .975))
                        emit("paired", [r])
DEPTH = [(1, 1), (2, 3), (4, 5), (6, 10), (11, 20), (21, 40), (41, 999)]; BANDS = [0, .46, .48, .5, .52, .54, .55, .56, .57, .58, .6, .62, .65, .7, 1.01]
def matrix(E, spl):
    """per app, prop and side on the main lines: hit rate by depth of the day's ranking and by band of the final probability"""
    M = E[np.isin(E.grp, ["main"]) & np.isfinite(E.ps)]
    for grp in (["app", "prop", "side"], ["app", "side"]):
        S = M.sort_values(grp + ["dn", "ps", "nk", "line"], ascending=[True] * len(grp) + [True, False, True, True], kind="stable").drop_duplicates(grp + ["dn", "nk"]); S = S.assign(r=S.groupby(grp + ["dn"]).cumcount() + 1); S = S[np.isfinite(S.y)]; S["ret"] = S.y / S.be - 1; W = M[np.isfinite(M.y)].assign(ret=lambda z: z.y / z.be - 1); W["band"] = np.searchsorted(BANDS, W.ps.values, side="right") - 1
        for s in spl:
            for lab, lo, hi in [(f"{a}-{b}", a, b) for a, b in DEPTH] + [(f"top{n}", 1, n) for n in (1, 2, 3, 5, 7, 10, 15, 20)]:
                g = S[(S[s[0]] == s[1]) & (S.r >= lo) & (S.r <= hi)].groupby(grp).agg(n=("y", "size"), hit=("y", "mean"), pred=("ps", "mean"), be=("be", "mean"), roi=("ret", "mean"), days=("dn", "nunique")).reset_index(); g = g[g.n >= 25]; emit("matrix", g.assign(split=s[1], kind="depth", band=lab, **({} if "prop" in grp else {"prop": "ALL"})).to_dict("records"))
            g = W[W[s[0]] == s[1]].groupby(grp + ["band"]).agg(n=("y", "size"), hit=("y", "mean"), pred=("ps", "mean"), be=("be", "mean"), roi=("ret", "mean"), days=("dn", "nunique")).reset_index(); g = g[g.n >= 25]; g["band"] = [f"{BANDS[b]:.2f}-{BANDS[b+1]:.2f}" for b in g.band]; emit("matrix", g.assign(split=s[1], kind="prob", **({} if "prop" in grp else {"prop": "ALL"})).to_dict("records"))
def old_hp(c, E, splits):
    """the pipeline's stored final_hp on sampled dates (read by its date index, one date at a time)"""
    nm = {"threes_attempted": "fg3a", "fantasy_points": "fantasy_score", "quarters_with_3+_points": "quarters_3p_points", "quarters_with_5+_points": "quarters_5p_points", "two_pointers_attempts": "two_pointers_attempted", "to_record_a_double_double": "double_double", "to_record_a_triple_double": "triple_double", "1h_pts_+_rebs_+_asts": "pra_h1"}; R = []
    for s in splits:
        ds = np.array(sorted(E.d[E.split == s].unique())); ds = ds[np.unique(np.linspace(0, len(ds) - 1, 20).astype(int))] if len(ds) else ds
        for d in ds:
            H = Z.q(c, f"SELECT player_id::bigint pid, prop hprop, line::float8 line, left(side,1) hs, final_hp::float8 old, baseline_hp::float8 oldb FROM nba_score.final_hp WHERE game_date='{d}' AND player_id ~ '^[0-9]+$'"); G = E[(E.d == d) & E.pid.notna()].copy(); G["pid"] = G.pid.astype("int64"); G["hprop"] = G["prop"].map(nm).fillna(G["prop"]); G["line"] = G.line.astype(float); G["hs"] = G.side; R.append(G.merge(H, on=["pid", "hprop", "line", "hs"], how="inner"))
        log("old hp", s, len(ds), "dates")
    R = pd.concat(R, ignore_index=True); R = R[R.old.notna()]; models = [("base", "pb"), ("final", "ps"), ("old_final_hp", "old"), ("old_baseline_hp", "oldb")]; quality(R, ["split", "app"], "old_hp", models); quality(R.assign(app="ALL"), ["split", "app"], "old_hp", models); quality(R, ["split", "app", "grp"], "old_hp_grp", models)
def score(c):
    want = os.environ.get("SEASONS", "dev,val").split(","); test = "test" in want; a, b = ("2026-10-01", os.environ.get("END", "2026-12-23")) if test else ("2024-12-01", "2026-06-30"); E = frame(c, a, b); log("frame", len(E)); spl = [("split", s) for s in want] + ([] if test else [("season", "2024-25"), ("season", "2025-26")]); models = [("base", "pb"), ("final", "ps"), ("final_latest", "pl"), ("price", "pm")]; suf = "_test" if test else "_devval"
    for by, sec in ((["split", "app"], "quality"), (["split", "app", "grp"], "quality_grp"), (["split", "app", "grp", "side"], "quality_side"), (["season", "app", "grp"], "quality_season"), (["split", "app", "grp", "an"], "quality_anchor")): quality(E, by, sec, models)
    log("quality"); tops(E, spl); log("tops"); paired(E, spl); log("paired"); matrix(E, spl); log("matrix"); old_hp(c, E, want); G = E[np.isfinite(E.y) & np.isfinite(E.ps)]; G = G.assign(bin=np.clip((G.ps * 20).astype(int), 0, 19) / 20)
    for k, g in G.groupby(["split", "app", "bin"]): emit("calibration", [dict(split=k[0], app=k[1], bin=k[2], n=len(g), pred=g.ps.mean(), hit=g.y.mean())])
    for i, r in enumerate(OUT): OUT[i] = (r[0] + suf, i, r[2])
    flush(c, sorted({r[0] for r in OUT})); log("done")

# ------------------------------------------------------------------ size of the baseline's refit differences (report only)
def refit(c):
    import x2_bv2_run as R2
    X = Z.X; m = pd.Period(os.environ.get("MONTH", "2026-11"), "M"); cpu = [l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0]; raw = X.load(c); lst, _ = R2.get_listings(c, raw, m.end_time.normalize() + pd.Timedelta(days=1), store=False); h, t, rows, y, played, FX = X.assemble(raw, lst); stt = R2.day_status(rows, played, lst); B = R2.bundles(c); old = B.pop(m); past = [x for x in sorted(rows.d.dt.to_period("M").unique()) if R2.M0 <= x <= m]; X.walk(rows, y, played, FX, stt, past, B); new = B[m]; parts = {}
    def cmp(a, b, p):
        if isinstance(a, dict): [cmp(a[k], b.get(k), p + "/" + k) for k in a]; return
        if isinstance(a, list): [cmp(x, z, p) for x, z in zip(a, b)]; return
        r = parts.setdefault("/".join(p.split("/")[:2]), dict(numbers=0, differ=0, max_abs=0., max_rel=0., model_texts=0, model_texts_differ=0))
        if isinstance(a, (int, float)) and not isinstance(a, bool):
            r["numbers"] += 1
            if a != b: d = abs(a - b); r["differ"] += 1; r["max_abs"] = max(r["max_abs"], d); r["max_rel"] = max(r["max_rel"], d / max(abs(a), 1e-300))
        elif isinstance(a, str):
            r["model_texts"] += 1; r["model_texts_differ"] += int(a != b)
    for k in ("C", "qs", "Cd", "D", "Dd"): cmp(old[k], new[k], k)
    emit("refit_parts", [dict(month=str(m), cpu=cpu, part=k, **v) for k, v in parts.items()]); te = (rows.d.dt.to_period("M") == m).values; fx = X.sub(FX, te); r_ = rows[te].reset_index(drop=True); O = X.month_predict(old, r_, fx, stt[te]); N = X.month_predict(new, r_, fx, stt[te]); al = Z.load_alias(c)
    L = Z.q(c, f"SELECT DISTINCT game_date d, player_id pid, prop, line::float8 line FROM {F.LEGS} WHERE app = ANY(ARRAY[{','.join(repr(a) for a in Z.APPS)}]) AND game_date BETWEEN '{m.start_time.date()}' AND '{m.end_time.date()}' AND playable AND player_id IS NOT NULL"); L["d"] = pd.to_datetime(L.d); L["bp"] = L["prop"].map(al); L = L[L.bp.notna()]; ix = pd.Series(np.arange(len(r_)), index=pd.MultiIndex.from_arrays([r_.d, r_.pid])); ix = ix[~ix.index.duplicated()]; i = ix.reindex(pd.MultiIndex.from_arrays([L.d, L.pid.astype("int64")])).values; L = L[np.isfinite(i)]; i = i[np.isfinite(i)].astype(int)
    for lay, a, b, dk in (("CORE", 0, 1, "Cd"), ("DAY", 2, 3, "Dd")):
        mx = raw_mx = 0.; big = {e: 0 for e in (1e-12, 1e-9, 1e-6, 1e-4)}; n = 0
        for p, g in L.assign(i=i).groupby("bp"):
            v = []
            for bun, Q in ((old, O), (new, N)): mu = Q[a]["MU"][p][g.i.values]; ph = X.q3(Q[b][p][g.i.values]); v.append((X.price(p, X.f32(mu), ph, g.line.values, X.calrows(bun[dk], p, mu))[0], X.price(p, mu, Q[b][p][g.i.values], g.line.values, X.calrows(bun[dk], p, mu))[0]))
            d = np.abs(v[0][0] - v[1][0]); mx = max(mx, float(d.max())); raw_mx = max(raw_mx, float(np.abs(v[0][1] - v[1][1]).max())); n += len(d)
            for e in big: big[e] += int((d > e).sum())
        emit("refit_prices", [dict(month=str(m), cpu=cpu, layer=lay, prices=n, max_abs_prob_diff_as_stored=mx, max_abs_prob_diff_before_rounding=raw_mx, over={str(k): v for k, v in big.items()})])
    log([o for o in OUT]); 
    with c.cursor() as cur, cur.copy(f"COPY {T}out (section,row_no,data) FROM STDIN") as cp:
        for r in OUT: cp.write_row(r)

if __name__ == "__main__":
    c = F.conn(); log("stage", STAGE, sys.version.split()[0], np.__version__, pd.__version__); {"dev": dev, "history": history, "cert": cert, "score": score, "refit": refit}[STAGE](c); log("DONE")
