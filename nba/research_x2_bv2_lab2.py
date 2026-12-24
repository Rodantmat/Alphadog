#!/usr/bin/env python3
"""X2 BASELINE V2 lab 2: is the centre honest? Walk-forward tests on the stored CORE/DAY means (nba_research.x2_baseline_v2_rows). READ-ONLY.
S0 as stored | S1 mean re-fitted against a long-run reference: log E[y] = a + b log(mean) + c log(reference), earlier months only | S2 S1 + dispersion refitted by size
Chosen on line-free numbers of 2024-25 and 2025-26; 2026-27 and the posted lines are printed, never used to choose."""
import os, subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd
import x2_bv2_core as X
T = "nba_research.x2_baseline_v2"; c = X.conn(); q = lambda s: X.q(c, s); LAY = os.environ.get("LAYER", "C")
def show(nm, df): print(f"\n### {nm}\n" + df.to_csv(index=False, sep="|", float_format="%.4f"), flush=True)
raw = X.load(c); h, t, rows, y, played, FX = X.assemble(raw); X.log("assembled"); D = rows.d; ym = D.dt.to_period("M"); SE = rows.season.values; F = FX["F"]
PS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "pra", "pr", "pa", "ra", "stocks", "fantasy", "dreb", "oreb", "pf"] + [f"{s}_{p}" for p in ("q1", "q4", "h1", "h2") for s in ("pts", "reb", "ast", "pra")]
ids = [X.PID[s] for s in PS]; z = pd.concat([q(f"SELECT player_id pid, game_id gid, exp_min mp, {','.join(f'mean[{i+1}] m{i}, phi[{i+1}] p{i}' for i in ids)} FROM {T}_rows WHERE layer='{LAY}' AND game_date BETWEEN '{m.start_time.date()}' AND '{m.end_time.date()}'") for m in pd.period_range("2024-10", "2026-12", freq="M")]); X.log("means", len(z)); z = z.apply(pd.to_numeric)      # empty summer months turn the columns into objects
k = rows[["pid", "gid"]].merge(z.astype({"pid": "int64", "gid": "int64"}), on=["pid", "gid"], how="left"); has = k.mp.notna().values; mp = k.mp.values.astype(float); months = [m for m in sorted(ym.unique()) if m >= pd.Period("2024-10", "M")]
# long-run reference: minutes expected x own 80-game rate shrunk hard to the position; periods: league quarter share of it
f_ = {s: j for j, s in enumerate(X.FULL)}; r80 = np.where(np.isfinite(FX["R"][:, 4]), FX["R"][:, 4] / 36, FX["rs"]); mref = .5 * np.nan_to_num(F.min_ew20.values, nan=12.) + .5 * np.nan_to_num(mp, nan=12.); base = {s: np.maximum(mref * (.7 * r80[:, f_[s]] + .3 * FX["rs"][:, f_[s]]), .01) for s in X.BASE}
def ref(s):
    a, _, p = s.partition("_"); w = X.CW.get(a, {a: 1}); o = 0
    for b, v in w.items(): sh = 1. if not p else {"h1": sum(np.nanmean(FX["SH"][f"{b}_q{i}"]) for i in "12"), "h2": sum(np.nanmean(FX["SH"][f"{b}_q{i}"]) for i in "34")}.get(p) or np.nanmean(FX["SH"][f"{b}_{p}"]); o = o + v * base[b] * sh
    return np.maximum(o, .01)
def pfit(Z, v, w, it=25):
    b = np.zeros(Z.shape[1]); b[1] = 1.
    for _ in range(it):
        m = np.exp(np.clip(Z @ b, -8, 6)); s = np.linalg.solve((Z.T * (w * m)) @ Z + 1e-6 * np.eye(len(b)), Z.T @ (w * (v - m))); b += s
        if np.abs(s).max() < 1e-8: break
    return b
al = dict(c.execute(f"SELECT app_prop, prop FROM {T}_alias").fetchall()); al.update({p: p for p in X.PROPS}); L = pd.concat([q(f"SELECT DISTINCT ON (game_date,app,player_id,prop,line) game_date d, app, player_id pid, prop, line, line_type lt, is_alt alt, (won=1)=(side='O') ov FROM nba_research.x2_legs WHERE game_date BETWEEN '{m.start_time.date()}' AND '{m.end_time.date()}' AND won IS NOT NULL AND player_id IS NOT NULL AND playable AND app IN ('prizepicks','underdog','sleeper','betr') ORDER BY 1,2,3,4,5") for m in months]); L["prop"] = L.prop.map(al); L = L[L.prop.isin(PS)].copy(); L["d"] = pd.to_datetime(L.d); L["ov"] = L.ov.isin([True, "t"]) * 1.; L["alt"] = L.alt.isin([True, "t"])
key = pd.Series(np.flatnonzero(played), index=pd.MultiIndex.from_arrays([D[played], rows.pid[played]])); key = key[~key.index.duplicated()]; L["i"] = key.reindex(pd.MultiIndex.from_arrays([L.d, L.pid])).values; L = L[L.i.notna()]; L["i"] = L.i.astype(int); L = L[has[L.i.values]]; X.log("lines", len(L))
rng = np.random.default_rng(5).random(len(rows)); A = []; Bq = []; C_ = []
for s in PS:
    ys = y[s].values; mu = k[f"m{X.PID[s]}"].values; ph = k[f"p{X.PID[s]}"].values / 1000.; rf = ref(s); lab = played & has & ~np.isnan(ys); kd = X.DIST[s]; M = {"S0": mu.copy(), "S1": mu.copy(), "S2": mu.copy()}; P = {"S0": ph.copy(), "S1": ph.copy(), "S2": ph.copy()}
    Z = np.column_stack([np.ones(len(mu)), np.log(np.maximum(mu, .003)), np.log(rf)]); co = []
    for m in months[2:]:
        te = (ym == m).values & has; tr = lab & (D < m.start_time).values & (mp >= 8); w = X.age(D, m.start_time)
        b = pfit(Z[tr], np.maximum(ys[tr], 0), w[tr]); co.append(b); M["S1"][te] = M["S2"][te] = np.exp(np.clip(Z[te] @ b, -8, 6))
        m1 = np.exp(np.clip(Z[tr] @ b, -8, 6)); r2 = (ys[tr] - m1) ** 2 / np.maximum(m1, .01); rat = np.minimum(r2, np.quantile(r2, .999)); e = np.quantile(m1, [.2, .4, .6, .8, .93]); bb = X.binof(m1, e); v = np.array([rat[bb == j].sum() / max(ph[tr][bb == j].sum(), 1e-9) for j in range(6)]); P["S2"][te] = np.maximum(ph[te] * v[X.binof(M["S1"][te], e)], 1.02 if kd == "nb" else .3)
    Bq.append((s, *np.mean(co[-9:], axis=0)))
    own = np.floor(np.nan_to_num(FX["mg"][s] if s in FX["mg"] else rf)) + .5; ctr = np.floor(np.nan_to_num(mu)) + .5
    for nm in M:
        u = np.full(len(mu), np.nan); hi = X.cdf(kd, M[nm][lab], P[nm][lab], ys[lab]); lo = hi if kd == "gamma" else X.cdf(kd, M[nm][lab], P[nm][lab], ys[lab] - 1); u[lab] = lo + rng[lab] * (hi - lo); G = {}
        for m in months[2:]:
            past = lab & (D < m.start_time).values & (mp >= 8); ct = np.quantile(M[nm][past], [.25, .5, .75, .9]); bb = X.binof(M[nm][past], ct); g = np.array([(np.searchsorted(np.sort(u[past][bb == j]), X.UG, "right") + 150 * X.UG) / ((bb == j).sum() + 150) for j in range(5)]); g[:, 0] = 0; g[:, -1] = 1; G[m] = (ct, g)
        def pr(ix, ln):
            o = np.full(len(ix), np.nan); mo = ym.values[ix]
            for m in months[2:]:
                j = mo == m
                if j.any(): a, b_, _ = X.price(s, M[nm][ix[j]], P[nm][ix[j]], ln[j], G[m][1][X.binof(M[nm][ix[j]], G[m][0])]); o[j] = a / np.maximum(a + b_, 1e-9)
            return o
        for se in ("2024-25", "2025-26", "2026-27"):
            ix = np.flatnonzero(lab & (SE == se) & (mp >= 12) & (D >= months[2].start_time).values); r = [s, nm, se, len(ix), X.dev(np.maximum(ys[ix], 0), M[nm][ix]).mean(), np.abs(ys[ix] - M[nm][ix]).mean()]
            for ln in (own, ctr): p = np.clip(pr(ix, ln[ix]), .005, .995); v = (ys[ix] > ln[ix]) * 1.; r += [X.logit_fit(X.lgt(p), v, 1e-6)[1], -(v * np.log(p) + (1 - v) * np.log(1 - p)).mean()]
            A.append(r)
        g = L[L.prop == s]
        if len(g):
            p = np.clip(pr(g.i.values, g.line.values.astype(float)), .005, .995); g = g.assign(p=p, se=SE[g.i.values]); g = g[g.p.notna()]
            for (se, ty), w_ in g.assign(ty=np.where(g.alt, "alt:" + g["lt"], "regular")).groupby(["se", "ty"]):
                if len(w_) > 300: C_.append((s, nm, se, ty, len(w_), X.logit_fit(X.lgt(w_.p.values), w_.ov.values, 1e-6)[1], -(w_.ov * np.log(w_.p) + (1 - w_.ov) * np.log(1 - w_.p)).mean()))
    X.log(s)
A = pd.DataFrame(A, columns=["prop", "model", "season", "n", "dev", "mae", "slope_own", "ll_own", "slope_ctr", "ll_ctr"]); show("line-free", A); show("weights (last 9 months): intercept, own forecast, reference", pd.DataFrame(Bq, columns=["prop", "a", "b_mean", "c_ref"])); C_ = pd.DataFrame(C_, columns=["prop", "model", "season", "type", "n", "slope", "ll"])
A["per"] = np.where(A.prop.str.contains("_"), "period", "full"); show("line-free, average over props", A.groupby(["per", "season", "model"])[["dev", "mae", "slope_own", "ll_own", "slope_ctr", "ll_ctr"]].mean().reset_index()); C_["per"] = np.where(C_.prop.str.contains("_"), "period", "full")
show("posted lines, weighted over props (grading only)", C_.groupby(["per", "season", "type", "model"])[["n", "slope", "ll"]].apply(lambda g: pd.Series({"n": g.n.sum(), "slope": np.average(g.slope, weights=g.n), "ll": np.average(g.ll, weights=g.n)})).reset_index()); X.log("DONE")
