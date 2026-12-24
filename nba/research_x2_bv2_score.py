#!/usr/bin/env python3
"""X2 BASELINE V2 scorecard and data certification. Reads the finished tables only; writes nba_research.x2_baseline_v2_eval (section, row_no, data). Lines are used here for grading only.
env PART = score | cert | both"""
import json, os, subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd
import x2_bv2_core as X
PART = os.environ.get("PART", "both"); T = "nba_research.x2_baseline_v2"; c = X.conn(); EV = {}; q = lambda s: X.q(c, s); TOP = [1, 2, 3, 5, 7, 10, 15, 20]
def show(nm, df, n=300): print(f"\n### {nm}\n" + df.head(n).to_csv(index=False, sep="|", float_format="%.4g"), flush=True); EV[nm] = df
def lg(p): p = np.clip(p, .005, .995); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, .005, .995); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def auc(p, y): r = pd.Series(p).rank().values; a = y.sum(); b = len(y) - a; return np.nan if a == 0 or b == 0 else (r[y == 1].sum() - a * (a + 1) / 2) / (a * b)
def slope(p, y): return X.logit_fit(lg(p), y, 1e-6)[1] if len(y) > 60 and 0 < y.mean() < 1 else np.nan
def se(x, d): g = pd.DataFrame({"x": x - np.mean(x), "d": d}).groupby("d").x.sum(); return float(np.sqrt((g ** 2).sum()) / len(x))

def legs():
    al = dict(c.execute(f"SELECT app_prop, prop FROM {T}_alias").fetchall()); al.update({p: p for p in X.PROPS}); props = dict(c.execute(f"SELECT prop, prop_id FROM {T}_props").fetchall()); L = []; V = []; O = []; P = []
    for m in pd.period_range("2024-10", "2026-12", freq="M"):
        a, b = m.start_time.date(), m.end_time.date(); z = q(f"""SELECT game_date d, app, season, player_id pid, prop app_prop, line, side, line_type lt, is_alt alt, won, stat_actual sa, p_mkt FROM nba_research.x2_legs WHERE game_date BETWEEN '{a}' AND '{b}'
            AND app IN ('prizepicks','underdog','sleeper','betr','pick6','fliff') AND won IS NOT NULL AND player_id IS NOT NULL AND playable AND line_type<>'promo' AND (app IN ('prizepicks','underdog') OR NOT is_alt)""")
        if not len(z): continue
        L.append(z); V.append(q(f"""SELECT b.game_date d, b.player_id pid, b.layer::text l, x.prop_id, b.mean[x.prop_id+1] mu, b.phi[x.prop_id+1] ph, b.src FROM {T}_rows b JOIN (SELECT DISTINCT g.game_date, g.player_id, p.prop_id FROM nba_research.x2_legs g LEFT JOIN {T}_alias a ON a.app_prop=g.prop
            JOIN {T}_props p ON p.prop=coalesce(a.prop,g.prop) WHERE g.game_date BETWEEN '{a}' AND '{b}' AND g.won IS NOT NULL) x ON x.game_date=b.game_date AND x.player_id=b.player_id WHERE b.game_date BETWEEN '{a}' AND '{b}' ORDER BY coalesce(b.status::text,'')='X'"""))
        O.append(q(f"SELECT game_date d, player_id::bigint pid, prop app_prop, line::real line, max(baseline_hp)::real old FROM nba_score.final_hp WHERE game_date BETWEEN '{a}' AND '{b}' AND side='Over' AND player_id ~ '^[0-9]+$' AND baseline_hp IS NOT NULL GROUP BY 1,2,3,4"))
        P.append(q(f"SELECT DISTINCT ON (game_date, player_id, prop) game_date d, replace(player_id,'nba_','') pid, prop app_prop, (proj_min*rate36/36)::real oproj FROM nba_score.baseline_history_h WHERE game_date BETWEEN '{a}' AND '{b}' ORDER BY game_date, player_id, prop"))
        X.log(m, len(L[-1]), len(V[-1]), len(O[-1]))
    cat = lambda z: pd.concat([x for x in z if len(x)], ignore_index=True); L, V, O, P = map(cat, (L, V, O, P))
    for k in ("line", "won", "sa", "p_mkt", "pid"): L[k] = pd.to_numeric(L[k])
    for f in (L, V, O, P): f["d"] = pd.to_datetime(f.d)
    un = L[~L.app_prop.isin(al)].groupby(["app", "app_prop"]).size().reset_index(name="legs"); show("app props without a baseline v2 prop", un); cov = L.assign(mapped=L.app_prop.isin(al)).groupby("app").mapped.agg(["size", "mean"]).reset_index(); show("share of graded legs whose prop is covered", cov)
    L["prop"] = L.app_prop.map(al); L = L[L.prop.notna()].copy(); L["prop_id"] = L.prop.map(props); O["prop"] = O.app_prop.map(al); O = O[O.prop.notna()].drop_duplicates(["d", "pid", "prop", "line"]); P["prop"] = P.app_prop.map(al); P["pid"] = pd.to_numeric(P.pid, errors="coerce"); P = P.dropna(subset=["pid", "prop"]).drop_duplicates(["d", "pid", "prop"]); P["pid"] = P.pid.astype("int64")
    L["alt"] = L.alt.isin([True, "t"]); L = L.merge(O[["d", "pid", "prop", "line", "old"]], on=["d", "pid", "prop", "line"], how="left").merge(P[["d", "pid", "prop", "oproj"]], on=["d", "pid", "prop"], how="left")
    cal = {(str(m)[:7], l, i): (np.array(a), np.array(g).reshape(5, 51)) for m, l, i, a, g in c.execute(f"SELECT month, layer::text, prop_id, cuts, g FROM {T}_maps").fetchall()}; mo = L.d.dt.strftime("%Y-%m")
    for l in "CD":
        v = V[V.l == l].drop_duplicates(["d", "pid", "prop_id"]).rename(columns={"mu": "mu" + l, "ph": "ph" + l, "src": "src" + l}); L = L.merge(v[["d", "pid", "prop_id", "mu" + l, "ph" + l] + (["srcC"] if l == "C" else [])], on=["d", "pid", "prop_id"], how="left"); p = np.full(len(L), np.nan); md = p.copy()
        for (m, i, s), ix in L.assign(mo=mo.values)[L["mu" + l].notna().values].groupby(["mo", "prop_id", "prop"]):
            j = ix.index.values; mu = X.f32(ix["mu" + l].values); ph = ix["ph" + l].values / 1000.; k = cal.get((m, l, i)); G = k[1][X.binof(mu, k[0])] if k else np.tile(X.UG, (len(j), 1)); o, u, _ = X.price(s, mu, ph, ix.line.values, G); p[j] = o / np.maximum(o + u, 1e-9)
            step = .5 if s.startswith("fantasy") else 1.; x = np.maximum(np.floor(mu * .4), 0.); done = np.zeros(len(j), bool); res = x.copy()      # calibrated median
            for _ in range(130):
                f = 1 - X.price(s, mu, ph, x, G)[0]; h = ~done & (f >= .5); res[h] = x[h]; done |= h
                if done.all(): break
                x = x + step
            md[j] = res
        L["p" + l] = p; L["med" + l] = md
    L["over"] = np.where(L.side == "O", L.won, 1 - L.won); L["pu"] = np.where(L.side == "O", L.p_mkt, 1 - L.p_mkt); show("legs priced", L.groupby(["app", "season"]).agg(legs=("won", "size"), priced=("pC", lambda x: x.notna().mean()), asof_universe=("srcC", lambda x: (x.dropna() != 3).mean()), old=("old", lambda x: x.notna().mean()), market=("p_mkt", lambda x: x.notna().mean())).reset_index()); return L[L.pC.notna() & L.pD.notna()].reset_index(drop=True)

def score():
    L = legs(); M = {"CORE": "pC", "DAY": "pD", "OLD": "old", "MKT": "pu"}; one = L[~L.alt & L["lt"].isin(["regular"])].sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"])
    rk = {"prizepicks": 0, "underdog": 1}; u = one.assign(k=one.app.map(rk).fillna(2)).sort_values("k").drop_duplicates(["d", "pid", "prop"]); o = []
    for (s, z), g in [((s, z), g) for (s, z), g in u.groupby(["prop", "season"])] + [(("ALL", z), g) for z, g in u.groupby("season")]:
        w = g[g.oproj.notna() & (g["prop"] != "fg3m")]      # the old store's rate36 for threes is in another unit (MAE 3.5 against 1.2), so threes are left out of the old comparison
        e = lambda f, k: float(np.abs(f.sa - f[k]).mean()) if len(f) else np.nan
        o.append((s, z, len(g), e(g, "line"), e(g, "medC"), e(g, "medD"), len(w), e(w, "line"), e(w, "oproj"), e(w, "medC"), e(w, "medD"), float((g.muC - g.sa).mean()), float((g.muD - g.sa).mean()), float((g.line - g.sa).mean())))
    show("projection MAE on regular lines (median forecast; right block = rows with an old projection)", pd.DataFrame(o, columns=["prop", "season", "n", "line", "core", "day", "n_old", "line_o", "old_o", "core_o", "day_o", "bias_core", "bias_day", "bias_line"]))
    def tab(z, keys, nm):
        o = []
        for k, g in z.groupby(keys):
            k = k if isinstance(k, tuple) else (k,); b = g[g.old.notna() & g.pu.notna()]; r = [*k, len(g)]
            for m in ("pC", "pD"): r += [slope(g[m].values, g.over.values), auc(g[m].values, g.over.values), ll(g[m].values, g.over.values).mean()]
            r.append(len(b)); r += [ll(b[m].values, b.over.values).mean() if len(b) else np.nan for m in M.values()] + [auc(b[m].values, b.over.values) if len(b) > 60 else np.nan for m in M.values()] + [slope(b[m].values, b.over.values) if len(b) > 60 else np.nan for m in ("old", "pu")]; o.append(r)
        show(nm, pd.DataFrame(o, columns=[*(keys if isinstance(keys, list) else [keys]), "n", "slope_core", "auc_core", "ll_core", "slope_day", "auc_day", "ll_day", "n_common", "ll3_core", "ll3_day", "ll3_old", "ll3_mkt", "auc3_core", "auc3_day", "auc3_old", "auc3_mkt", "slope_old", "slope_mkt"]))
    tab(one, ["app", "season"], "regular lines by app"); 
    for a in ("prizepicks", "underdog"): tab(one[one.app == a], ["prop", "season"], f"regular lines {a} by prop")
    alt = L[L.alt & L["lt"].isin(["goblin", "demon", "higher_payout", "lower_payout", "alternate"])].sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"]); tab(alt, ["app", "lt", "season"], "alternate lines (goblin, demon, ...) by app")
    o = []
    for (a, z), g in one.groupby(["app", "season"]):
        for n1, n2 in (("CORE", "OLD"), ("DAY", "OLD"), ("DAY", "CORE"), ("CORE", "MKT"), ("DAY", "MKT")):
            b = g[g[M[n2]].notna()]
            if len(b) > 200: x = ll(b[M[n1]].values, b.over.values) - ll(b[M[n2]].values, b.over.values); o.append((a, z, f"{n1}-{n2}", len(b), x.mean(), se(x, b.d.values)))
        for n1 in ("CORE", "DAY"): x = ll(g[M[n1]].values, g.over.values) - np.log(2); o.append((a, z, n1 + "-coin", len(g), x.mean(), se(x, g.d.values)))
    show("paired log loss, day-clustered standard error (negative = first is better)", pd.DataFrame(o, columns=["app", "season", "pair", "n", "diff", "se"])); o = []
    for m in ("pC", "pD"):       # what an honest user of these numbers must do against a posted line: shrink. Fitted on earlier seasons only
        for a in ("prizepicks", "underdog"):
            z = one[(one.app == a)]
            for te in ("2025-26", "2026-27"):
                tr, tt = z[z.season < te], z[z.season == te]; b = X.logit_fit(lg(tr[m].values), tr.over.values, 1e-6); p = X.sig(b[0] + b[1] * lg(tt[m].values)); r = [m, a, te, len(tt), b[1], ll(p, tt.over.values).mean() - np.log(2)]
                tr, tt = tr[tr.pu.notna()], tt[tt.pu.notna()]; b1 = X.logit_fit(lg(tr.pu.values), tr.over.values, 1e-6); b2 = X.logit_fit(np.column_stack([lg(tr.pu.values), lg(tr[m].values)]), tr.over.values, 1e-6); x = ll(X.sig(b2[0] + b2[1] * lg(tt.pu.values) + b2[2] * lg(tt[m].values)), tt.over.values) - ll(X.sig(b1[0] + b1[1] * lg(tt.pu.values)), tt.over.values); o.append(r + [b2[2], x.mean(), se(x, tt.d.values)])
    show("shrunk to the line (fitted on earlier seasons) and added to the market", pd.DataFrame(o, columns=["model", "app", "test", "n", "shrink_slope", "ll_vs_coin", "weight_next_to_market", "ll_gain_over_market", "se"])); matrix(L[~L.alt & L["lt"].isin(["regular"])])

def matrix(R):
    rng = np.random.default_rng(11); out = []; NS = 200
    for (a, s, sd, z), g in R[R.app.isin(["prizepicks", "underdog"])].groupby(["app", "prop", "side", "season"]):
        if len(g) < 60: continue
        dd = pd.factorize(g.d.values)[0]; w = g.won.values.astype(float)
        def rank(v, dd): o = np.lexsort((v, dd)); d2 = dd[o]; st = np.r_[0, np.flatnonzero(np.diff(d2)) + 1]; r = np.empty(len(o), int); r[o] = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)])); return r
        sm = np.zeros((NS, len(TOP)))
        for i in range(NS): r = rank(rng.random(len(w)), dd); sm[i] = [w[r < n].mean() for n in TOP]
        for m, k in (("CORE", "pC"), ("DAY", "pD"), ("OLD", "old")):
            p = g[k].values if sd == "O" else 1 - g[k].values; ok = ~np.isnan(p)
            if ok.sum() < 60: continue
            r = rank(-p[ok], dd[ok])
            for j, n in enumerate(TOP): e = r < n; out.append((a, s, sd, z, m, n, int(e.sum()), w[ok][e].mean(), p[ok][e].mean(), sm[:, j].mean(), np.quantile(sm[:, j], .95)))
    K = pd.DataFrame(out, columns=["app", "prop", "side", "season", "model", "top", "legs", "hit", "pred", "placebo", "placebo_p95"]); EV["matrix"] = K
    f = lambda g: pd.Series({"legs": g.legs.sum(), "hit": np.average(g.hit, weights=g.legs), "placebo": np.average(g.placebo, weights=g.legs), "pred": np.average(g.pred, weights=g.legs)}); z = K.groupby(["app", "model", "side", "top", "season"])[["legs", "hit", "placebo", "pred"]].apply(f).reset_index(); show("matrix pooled over props", z, 400)
    b = K.assign(beat=K.hit > K.placebo_p95); w = b.pivot_table(index=["app", "model", "prop", "side", "top"], columns="season", values=["hit", "beat", "legs"], aggfunc="first"); ss = ["2024-25", "2025-26", "2026-27"]
    n3 = w["beat"].reindex(columns=ss).fillna(False).astype(bool); both = n3["2025-26"] & n3["2026-27"]; tot = w["beat"].reindex(columns=ss)[["2025-26", "2026-27"]].notna().all(axis=1); show("matrix cells beating the 95% placebo mark in both 2025-26 and 2026-27", pd.DataFrame({"cells": tot, "both": both, "all3": both & n3["2024-25"]}).groupby(level=["app", "model"]).sum().reset_index())
    h = w[both]; h = pd.DataFrame({**{f"hit_{x}": h["hit"].reindex(columns=ss)[x] for x in ss}, **{f"n_{x}": h["legs"].reindex(columns=ss)[x] for x in ss}}).reset_index(); show("those cells", h[h.model != "OLD"].sort_values("hit_2025-26", ascending=False), 200)

def cert():
    show("rows, dates, versions, duplicates by season and layer", q(f"SELECT CASE WHEN game_date<'2025-10-01' THEN '2024-25' WHEN game_date<'2026-10-01' THEN '2025-26' ELSE '2026-27' END season, layer::text l, count(*) n_rows, count(DISTINCT game_date) dates, count(DISTINCT game_id) games, count(DISTINCT formula_version) versions, min(formula_version) version, min(game_date) d0, max(game_date) d1, count(*)-count(DISTINCT (game_date,player_id,game_id)) dup, count(*) FILTER (WHERE array_length(mean,1)<>{len(X.PROPS)} OR array_length(phi,1)<>{len(X.PROPS)} OR array_position(mean,NULL) IS NOT NULL) incomplete, count(*) FILTER (WHERE src=1) src1, count(*) FILTER (WHERE src=2) src2, count(*) FILTER (WHERE src=3) src3, count(*) FILTER (WHERE exp_out) exp_out FROM {T}_rows GROUP BY 1,2 ORDER BY 1,2"))
    show("dates with games in the team log and no baseline rows", q(f"SELECT t.game_date, t.n FROM (SELECT game_date, count(*) n FROM (SELECT game_date FROM nba_team.team_game_log UNION ALL SELECT game_date FROM nba_team.team_game_log_postseason) z WHERE game_date>='2024-10-01' GROUP BY 1) t LEFT JOIN (SELECT DISTINCT game_date FROM {T}_rows WHERE layer='D') b USING (game_date) WHERE b.game_date IS NULL ORDER BY 1"))
    show("games per season: player log, team log, schedule table", q("SELECT coalesce(a.season,b.season) season, a.n player_log, b.n team_log, s.n schedule FROM (SELECT season, count(DISTINCT game_id) n FROM nba_stats.player_game_log GROUP BY 1) a FULL JOIN (SELECT season, count(DISTINCT game_id) n FROM nba_team.team_game_log GROUP BY 1) b USING (season) LEFT JOIN (SELECT '20'||substr(game_id,4,2)||'-'||lpad(((substr(game_id,4,2))::int+1)::text,2,'0') season, count(DISTINCT game_id) n FROM nba_market.schedule_norm WHERE game_id LIKE '002%' AND game_date<=(SELECT max(game_date) FROM nba_team.team_game_log) GROUP BY 1) s ON s.season=coalesce(a.season,b.season) ORDER BY 1"))
    raw = X.load(c); h, t, S = X.prep(raw); y = X.outcomes(h); y["d"] = h.d; y["season"] = h.season; y["starter"] = h.starter; o = []
    b = q(f"SELECT game_date d, player_id pid, game_id gid, src, exp_min FROM {T}_rows WHERE layer='C'"); z = y[y.d >= "2024-10-01"][["pid", "gid", "min", "season"]].merge(b, on=["pid", "gid"], how="left")
    for (s, k), g in z.groupby(["season", pd.cut(z["min"], [0, 8, 15, 24, 30, 99])], observed=True): o.append((s, str(k), len(g), g.exp_min.notna().mean(), (g.src.isin([1, 2])).mean()))
    show("coverage of players who played, by minutes (as-of = without box-score membership)", pd.DataFrame(o, columns=["season", "minutes", "played", "covered", "covered_as_of"])); o = []
    ot = (h.groupby("gid")["min"].sum() / 5 > 97); gid_ot = set(ot.index[ot])
    for s, g in h[h.min_q1.notna()].groupby("season"):
        reg = ~g.gid.isin(gid_ot); r = [s, int(reg.sum()), int((~reg).sum()), g[~reg].gid.nunique()]
        for k in ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov"): r.append(int((np.abs(sum(g[f"{k}_q{i}"] for i in "1234") - g[k])[reg] > .01).sum()))
        o.append(r)
    show("quarter sum vs full game, regulation games: player-games that differ", pd.DataFrame(o, columns=["season", "reg_player_games", "ot_player_games", "ot_games", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]))
    show("player log vs quarter log coverage", h.groupby("season").agg(player_games=("pid", "size"), with_quarters=("min_q1", lambda x: x.notna().mean()), with_starter=("starter", lambda x: x.notna().mean()), with_dunks=("dunks", lambda x: x.notna().mean())).reset_index()); o = []
    al = dict(c.execute(f"SELECT app_prop, prop FROM {T}_alias").fetchall()); al.update({p: p for p in X.PROPS})
    G = pd.concat([q(f"SELECT DISTINCT game_date d, player_id pid, prop app_prop, stat_actual sa FROM nba_research.x2_legs WHERE game_date BETWEEN '{m.start_time.date()}' AND '{m.end_time.date()}' AND won IS NOT NULL AND player_id IS NOT NULL AND app IN ('prizepicks','underdog','sleeper','betr','pick6','fliff')") for m in pd.period_range("2024-10", "2026-12", freq="M")]); G["d"] = pd.to_datetime(G.d); G["prop"] = G.app_prop.map(al); G = G[G.prop.notna()]; yy = y.drop_duplicates(["d", "pid"]).set_index(["d", "pid"])
    for s, g in G.groupby("prop"): v = yy[s].reindex(pd.MultiIndex.from_frame(g[["d", "pid"]])).values.astype(float); e = np.abs(v - g.sa.values.astype(float)); o.append((s, len(g), float(np.isnan(v).mean()), int((e > .06).sum())))
    show("graded legs vs the box scores the baseline is trained on (distinct player-day-props)", pd.DataFrame(o, columns=["prop", "n", "no_box_value", "mismatch"])); show("table sizes", q(f"SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) size, pg_total_relation_size(oid) bytes FROM pg_class WHERE relname LIKE 'x2\\_baseline\\_v2%' AND relkind='r' ORDER BY 3 DESC"))

if PART in ("score", "both"): score()
if PART in ("cert", "both"): cert()
c.execute(f"CREATE TABLE IF NOT EXISTS {T}_eval (section text, row_no int, data jsonb, formula_version text)")
with c.transaction(), c.cursor() as cur:
    cur.execute(f"DELETE FROM {T}_eval WHERE section=ANY(%s) AND formula_version=%s", (list(EV), X.VERSION))      # earlier versions stay for comparison
    with cur.copy(f"COPY {T}_eval FROM STDIN") as cp:
        for k, df in EV.items():
            for i, z in enumerate(json.loads(df.to_json(orient="records", date_format="iso"))): cp.write_row((k, i, json.dumps(z), X.VERSION))
X.log("DONE", {k: len(v) for k, v in EV.items()})
