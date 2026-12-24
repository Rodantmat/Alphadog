#!/usr/bin/env python3
"""X2 BASELINE V2 lab: walk-forward tests of single changes against the prototype (x2_base2). READ-ONLY. Choices use 2024-25 and 2025-26 only; 2026-27 is printed as hold-out.
env EXP = comma list of min,rate,period,full,mix"""
import os, subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd
import x2_bv2_core as X
EXP = os.environ.get("EXP", "min,rate,period").split(",")
def show(nm, df): print(f"\n### {nm}\n" + df.to_csv(index=False, sep="|", float_format="%.4f"), flush=True)
c = X.conn(); raw = X.load(c); X.log("loaded", {k: len(v) for k, v in raw.items()}); h, t, rows, y, played, FX = X.assemble(raw)
X.log("assembled", len(rows), rows.groupby(["season", "src"]).size().to_dict())
D = rows.d; ym = D.dt.to_period("M"); months = [m for m in sorted(ym.unique()) if m >= pd.Period("2023-12", "M")]; SE = rows.season.values; seas = ["2024-25", "2025-26", "2026-27"]
b2 = X.q(c, "SELECT game_date d, player_id pid, game_id gid, exp_min b2min, abs_exp_min b2amin, array_to_string(mean,',') m, array_to_string(phi,',') f, array_to_string(abs_mean,',') a FROM nba_research.x2_base2"); pn = X.q(c, "SELECT prop_id, prop FROM nba_research.x2_base2_props ORDER BY 1").prop.tolist()
k = rows[["pid", "gid"]].merge(b2, on=["pid", "gid"], how="left"); ym_ = y["min"].values; hb = k.b2min.notna().values
def arr(col): z = np.full((len(k), len(pn)), np.nan); ok = k[col].notna().values; z[ok] = np.array([np.fromstring(x, sep=",") for x in k.loc[ok, col]]); return z
BM, BA = arr("m"), arr("a"); X.log("prototype rows matched", int(hb.sum()), "of", len(b2))
P0 = lambda s: BM[:, pn.index(s)]

def folds(fn, sel): 
    out = np.full(len(rows), np.nan)
    for m in months:
        m0 = m.start_time; te = (ym == m).values; tr = played & (D < m0).values & sel; out[te] = fn(tr, te, X.age(D, m0))
    return out
def tab(cols, keys, loss, base):
    o = []
    for s in seas:
        g = played & hb & (SE == s)
        for nm in cols: v = keys[nm]; q = g & np.isfinite(v); o.append((s, nm, int(q.sum()), loss(q, v)))
    return pd.DataFrame(o, columns=["season", "model", "n", "loss"]).pivot(index="model", columns="season", values="loss").reindex(cols).reset_index()

if "min" in EXP:
    K = {"prototype": k.b2min.values}; F = FX["F"]
    for nm, ft in (("set0", X.MINF0), ("ext", X.MINF1)):
        Z = F[ft].values
        for r in (300, 600):
            for ob in ("regression", "l1"): K[f"{nm}_{ob}_{r}"] = folds(lambda tr, te, w: X.pred(X.fit(Z[tr], ym_[tr], {"objective": ob}, r, w[tr]), Z[te]), np.ones(len(rows), bool)); X._BC.clear(); X.log(nm, r, ob)
    for nm in ("set0", "ext"):
        for r in (300, 600): K[f"{nm}_avg_{r}"] = .5 * (K[f"{nm}_regression_{r}"] + K[f"{nm}_l1_{r}"])
    show("minutes MAE", tab(list(K), K, lambda q, v: np.abs(ym_[q] - v[q]).mean(), "prototype")); show("minutes bias", tab(list(K), K, lambda q, v: (v[q] - ym_[q]).mean(), "prototype")); mp = K["ext_avg_300"]
    show("minutes MAE, exp>=20", tab(list(K), {a: np.where(K["prototype"] >= 20, b, np.nan) for a, b in K.items()}, lambda q, v: np.abs(ym_[q] - v[q]).mean(), "prototype"))
else: mp = k.b2min.values
if "rate" in EXP:
    mpx = np.where(np.isfinite(mp), mp, np.nan_to_num(FX["F"].min_ew10.values, nan=10.)); R = []
    for s in ("pts", "reb", "ast", "fg3m", "fga", "tov"):
        ys = y[s].values; mu0 = X.mu_formula(FX, s, mpx); K = {"prototype": P0(s), "formula": mu0}
        for nm in ("base", "ext"):
            for r in (150, 300):
                X.OPT["ratefeat"] = nm; Z = X.xrate(FX, s, mu0, mpx); K[f"{nm}_{r}"] = mu0 * np.exp(folds(lambda tr, te, w: X.pred(X.fit(Z[tr], ys[tr], {"objective": "poisson"}, r, w[tr], np.log(mu0[tr])), Z[te], True), ~np.isnan(ys))); X._BC.clear()
        K["prototype_x_newmin"] = P0(s) * mpx / k.b2min.values
        a = tab(list(K), K, lambda q, v: X.dev(ys[q], v[q]).mean(), "prototype"); b = tab(list(K), K, lambda q, v: np.abs(ys[q] - v[q]).mean(), "prototype"); cc = tab(list(K), K, lambda q, v: (v[q] - ys[q]).mean(), ""); R.append(a.merge(b, on="model", suffixes=("_dev", "_mae")).merge(cc, on="model").assign(stat=s)); X.log(s)
    show("rate deviance / MAE of the mean / bias", pd.concat(R)); X.OPT["ratefeat"] = "ext"
if "full" in EXP or "period" in EXP or "mix" in EXP:
    dts = [d for d in sorted(D.unique()) if d >= pd.Timestamp("2024-10-01")]; cuts = X.cutoffs(raw, dts); rep = X.load_reports(c, dts[0], dts[-1]); X.log("reports", len(rep)); st, used = X.statuses(rows, rep, cuts, X.load_names(c))
    old = (D < "2024-10-01").values; st[old] = np.where(~played[old] & (rows.src.values[old] == 1), "O", "")
    show("status by season (share of candidates) and share that played", pd.DataFrame({"s": SE, "st": st, "p": played}).groupby(["s", "st"]).p.agg(["size", "mean"]).reset_index())
    bun = {}; C, Y = X.walk(rows, y, played, FX, st, months, bun); X.log("walk done")
    K = {"prototype": k.b2min.values, "core": C["mp"], "proto_abs": k.b2amin.values, "day": Y["mp"]}; show("minutes MAE", tab(list(K), K, lambda q, v: np.abs(ym_[q] - v[q]).mean(), "")); show("minutes bias", tab(list(K), K, lambda q, v: (v[q] - ym_[q]).mean(), ""))
    R = []
    for s in pn:
        if s not in X.PID: continue
        ys = y[s].values; K = {"prototype": P0(s), "core": C["MU"][s], "proto_abs": BA[:, pn.index(s)], "day": Y["MU"][s]}; ls = (lambda q, v: X.dev(ys[q], v[q]).mean()) if s != "fantasy" else (lambda q, v: ((ys[q] - v[q]) ** 2).mean())
        a = tab(list(K), K, ls, ""); b = tab(list(K), K, lambda q, v: np.abs(ys[q] - v[q]).mean(), ""); cc = tab(list(K), K, lambda q, v: (v[q] - ys[q]).mean(), ""); R.append(a.merge(b, on="model", suffixes=("_dev", "_mae")).merge(cc, on="model").assign(stat=s))
    show("means: deviance / MAE / bias", pd.concat(R))
    # line-free calibration: lines at the player's own recent level and around the model's centre; slope 1 = honest
    o = []
    for lay, P, dk in (("core", C, "Cd"), ("day", Y, "Dd")):
        for s in ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "pra", "fantasy", "pts_q1", "pts_h1", "dunks"):
            ys = y[s].values; own = np.nan_to_num(FX["mg"][s]) if s in FX["mg"] else P["MU"][s]; pn_ = np.full(len(rows), np.nan); pc_ = pn_.copy(); L1 = np.floor(own) + .5; L2 = np.floor(P["MU"][s]) + .5
            for m in months[3:]:
                te = (ym == m).values
                for L, a in ((L1, pn_), (L2, pc_)): a[te] = X.price(s, X.f32(P["MU"][s][te]), X.q3(P["PH"][s][te]), L[te], X.calrows(bun[m][dk], s, P["MU"][s][te]))[0]
            for se in seas:
                g = played & (SE == se) & ~np.isnan(ys) & (P["mp"] >= 12)
                if not g.any(): continue
                r = [lay, s, se, int(g.sum())]
                for L, a in ((L1, pn_), (L2, pc_)): v = (ys[g] > L[g]) * 1.; p = np.clip(a[g], .005, .995); r += [X.logit_fit(X.lgt(p), v, 1e-6)[1], -(v * np.log(p) + (1 - v) * np.log(1 - p)).mean(), p.mean() - v.mean()]
                o.append(r)
    show("line-free calibration (own last-3 level; model centre)", pd.DataFrame(o, columns=["layer", "stat", "season", "n", "slope_own", "ll_own", "gap_own", "slope_ctr", "ll_ctr", "gap_ctr"]))
    if "mix" in EXP:
        # minutes mixture: 9 quantiles of actual / expected minutes from earlier months by size of role and volatility; within-game dispersion by variance matching
        o = []; sdv = np.nan_to_num(FX["F"].min_sd.values, nan=6.); b_ = np.searchsorted([10, 16, 22, 28, 33], C["mp"]) * 3 + np.searchsorted([5, 7.5], sdv); QQ = (np.arange(9) + .5) / 9; W = np.ones((len(rows), 9))
        for m in months[2:]:
            te = (ym == m).values; past = played & C["oof"] & (D < m.start_time).values; rt = ym_ / C["mp"]
            for j in range(18):
                z = rt[past & (b_ == j)]
                if len(z) > 200: qn = np.quantile(z, QQ); W[te & (b_ == j)] = qn / qn.mean()
        for s in ("pts", "reb", "ast", "fg3m", "stl", "pra", "fga"):
            ys = y[s].values; mu, ph = C["MU"][s], C["PH"][s]; vr = W.var(1) * mu; pin = np.maximum(ph - vr, 1.02)
            def mc(kv): return np.mean([X.cdf("nb", mu * W[:, j], pin, kv) for j in range(9)], axis=0)
            U = {}; rng = np.random.default_rng(3).random(len(rows))
            for nm, f in (("nb", lambda kv: X.cdf("nb", mu, ph, kv)), ("mix", mc)): hi, lo = f(ys), f(ys - 1); U[nm] = (f, lo + rng * (hi - lo))
            for se in seas:
                acc = {n_: [0, 0, 0.] for n_ in ("nb", "nb+pit", "mix", "mix+pit")}
                for off in (-3, -2, -1, 0, 1, 2, 3) if s in ("pts", "pra", "fga", "reb") else (-1, 0, 1):
                    kv = np.maximum(np.floor(mu) + off * (2 if s in ("pts", "pra") else 1), 0.); v = (ys > kv) * 1.
                    for nm, (f, u) in U.items():
                        F_ = f(kv); G_ = F_.copy()
                        for m in months[3:]:
                            te = (ym == m).values & (SE == se)
                            if not te.any(): continue
                            past = played & C["oof"] & (D < m.start_time).values & (C["mp"] >= 8) & ~np.isnan(u); ct = np.quantile(mu[past], [.25, .5, .75, .9]); bb = X.binof(mu, ct)
                            for j in range(5): z = np.sort(u[past & (bb == j)]); q = te & (bb == j); G_[q] = np.interp(F_[q], X.UG, (np.searchsorted(z, X.UG, "right") + 150 * X.UG) / (len(z) + 150))
                        g = played & (SE == se) & ~np.isnan(ys) & (C["mp"] >= 12) & C["oof"]
                        for n_, q in ((nm, F_), (nm + "+pit", G_)): p = np.clip(1 - q[g], .003, .997); acc[n_][2] += -(v[g] * np.log(p) + (1 - v[g]) * np.log(1 - p)).sum(); acc[n_][0] += g.sum()
                o += [(s, se, n_, a[0], a[2] / a[0]) for n_, a in acc.items()]
            X.log("mix", s)
        show("minutes mixture vs negative binomial: log loss over a grid of lines around the centre", pd.DataFrame(o, columns=["stat", "season", "model", "n", "ll"]).pivot(index=["stat", "model"], columns="season", values="ll").reset_index())
X.log("DONE")
