#!/usr/bin/env python3
"""X2 BASELINE V2 lab 3: paired walk-forward tests of candidates against the stored CORE forecasts. READ-ONLY.
A quarter means corrected by a boosted model of period features (halves = sums, second half = full minus first half) | B spread of Q1/H1 props as a*mu^(b-1)
C makes rebuilt from attempts x shrunk percentage, corrected, averaged 50/50 with the stored mean. Decision seasons 2024-25 and 2025-26; 2026-27 is the check. No posted line is read."""
import subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd
import x2_bv2_core as X, x2_bv2_run as RUN
c = X.conn(); T = RUN.T; raw = X.load(c); lst, _ = RUN.get_listings(c, raw, raw["t"].d.max() + pd.Timedelta(days=1), store=False); h, t, rows, y, played, FX = X.assemble(raw, lst); X.log("assembled", len(rows))
def show(nm, df): print(f"\n### {nm}\n" + df.to_csv(index=False, sep="|", float_format="%.5f"), flush=True)
D = rows.d; ym = D.dt.to_period("M"); SE = rows.season.values; SS = ("2024-25", "2025-26", "2026-27"); months = [m for m in sorted(ym.unique()) if m >= pd.Period("2024-10", "M")]; F = FX["F"]; day = X.dn(D)
QS = ["pts", "reb", "ast", "fg3m"]; MK = {"fg3m": "fg3a", "fg2m": "fg2a", "ftm": "fta", "fgm": None}; NEED = sorted({*X.BASE, *[f"{s}_{p}" for s in QS for p in X.PERIODS]}); ids = [X.PID[s] for s in NEED]
z = pd.concat([X.q(c, f"SELECT player_id pid, game_id gid, exp_min mp, {','.join(f'mean[{i+1}] m{i}, phi[{i+1}] p{i}' for i in ids)} FROM {T}_rows WHERE layer='C' AND game_date BETWEEN '{m.start_time.date()}' AND '{m.end_time.date()}'") for m in months]).apply(pd.to_numeric).astype({"pid": "int64", "gid": "int64"})
k = rows[["pid", "gid"]].merge(z, on=["pid", "gid"], how="left"); mp = k.mp.values.astype(float); has = np.isfinite(mp); lab = played & has & ~np.isnan(y.min_q1.values); M = lambda s: k[f"m{X.PID[s]}"].values.astype(float); PH = lambda s: k[f"p{X.PID[s]}"].values / 1000.; X.log("stored means", int(has.sum()))
refit = [m for m in months[2:] if m.month in (10, 12, 2)]; blocks = [(a, b) for a, b in zip(refit, refit[1:] + [pd.Period("2099-01", "M")])]
def gbm(Zf, ys, mu0, sel, rounds):
    out = np.full(len(rows), np.nan)
    for a, b in blocks:
        tr = sel & (D < a.start_time).values; te = has & (ym >= a).values & (ym < b).values
        if te.any(): out[te] = mu0[te] * np.exp(X.pred(X.fit(Zf[tr], ys[tr], {"objective": "poisson"}, rounds, X.age(D, a.start_time)[tr], np.log(mu0[tr])), Zf[te], True))
    X._BC.clear(); return out
def paired(nm, s, ys, old, new, f):
    o = []
    for se in SS:
        g = lab & (SE == se) & np.isfinite(new) & (mp >= 8); a, b = f(ys[g], old[g]), f(ys[g], new[g]); x = b - a; dd = pd.DataFrame({"x": x - x.mean(), "d": day[g]}).groupby("d").x.sum(); o.append((nm, s, se, int(g.sum()), a.mean(), b.mean(), 100 * (b.mean() / a.mean() - 1), x.mean() / max(np.sqrt((dd ** 2).sum()) / g.sum(), 1e-12)))
    return o
mae = lambda v, m: np.abs(v - m); O = []; NEW = {}
base = F[X.CTX + ["v_tot", "v_same_d", "min_ew2"]].values; sm = np.column_stack([FX["SH"][f"min_q{i}"] for i in "1234"])
for s in QS:
    j = X.FULL.index(s); sh = np.column_stack([FX["SH"][f"{s}_q{i}"] for i in "1234"]); full = M(s)
    for i in "1234":
        p = f"{s}_q{i}"; mu0 = np.maximum(M(p), .003); Zf = np.column_stack([np.log(mu0), mp, np.log(np.maximum(full, .003)), sh, sm, sh[:, int(i) - 1] / np.maximum(FX["LS"][p], 1e-3), np.log(X.qref(FX, s, i, np.nan_to_num(mp, nan=12.))), FX["R"][:, :, j], FX["of"][:, j], base])
        NEW[p] = np.maximum(gbm(Zf, y[p].values, mu0, lab, 120), .003)
    r = sum(NEW[f"{s}_q{i}"] for i in "1234"); sc = np.where(r > full, full / r, 1.)
    for i in "1234": NEW[f"{s}_q{i}"] = NEW[f"{s}_q{i}"] * sc
    NEW[s + "_h1"] = NEW[s + "_q1"] + NEW[s + "_q2"]; NEW[s + "_h2"] = np.maximum(full - NEW[s + "_h1"], .003)
    for p in X.PERIODS: v = y[f"{s}_{p}"].values; O += paired("A dev", f"{s}_{p}", v, M(f"{s}_{p}"), NEW[f"{s}_{p}"], X.dev) + paired("A mae", f"{s}_{p}", v, M(f"{s}_{p}"), NEW[f"{s}_{p}"], mae)
    X.log(s)
for s, at in MK.items():
    if at: ja = X.FULL.index(at); mu0 = np.maximum(M(at) * FX["comp"][s] / np.maximum(FX["rs"][:, ja], 1e-6), .003)
    else: mu0 = np.maximum(M("fg2a") * FX["comp"]["fg2m"] / np.maximum(FX["rs"][:, X.FULL.index("fg2a")], 1e-6) + M("fg3a") * FX["comp"]["fg3m"] / np.maximum(FX["rs"][:, X.FULL.index("fg3a")], 1e-6), .003)
    new = .5 * M(s) + .5 * gbm(X.xrate(FX, s, mu0, np.nan_to_num(mp, nan=12.)), y[s].values, mu0, played & has, 150); O += paired("C dev", s, y[s].values, M(s), new, X.dev) + paired("C mae", s, y[s].values, M(s), new, mae); X.log("makes", s)
show("means: old, new, change %, day-clustered z (negative = better)", pd.DataFrame(O, columns=["test", "prop", "season", "n", "old", "new", "pct", "z"]))
rng = np.random.default_rng(5).random(len(rows)); O = []
def score(s, mu, ph, ys, ln):
    """log loss at three lines around the stored centre, after a calibration map fitted on earlier months"""
    u = np.full(len(mu), np.nan); g0 = lab & np.isfinite(mu) & np.isfinite(ph); hi = X.cdf("nb", mu[g0], ph[g0], ys[g0]); lo = X.cdf("nb", mu[g0], ph[g0], ys[g0] - 1); u[g0] = lo + rng[g0] * (hi - lo); out = np.full((len(mu), 3), np.nan)
    for m in months[4:]:
        past = g0 & (D < m.start_time).values & (mp >= 8); te = g0 & (ym == m).values
        if not te.any() or past.sum() < 3000: continue
        ct = np.quantile(mu[past], [.25, .5, .75, .9]); bb = X.binof(mu[past], ct); G = np.array([(np.searchsorted(np.sort(u[past][bb == q]), X.UG, "right") + 150 * X.UG) / ((bb == q).sum() + 150) for q in range(5)]); G[:, 0] = 0; G[:, -1] = 1
        for a in range(3): p = np.clip(X.price(s, mu[te], ph[te], ln[te, a], G[X.binof(mu[te], ct)])[0], .003, .997); v = ys[te] > ln[te, a]; out[te, a] = -np.where(v, np.log(p), np.log(1 - p))
    return out.mean(1)
def power(mu, ys):
    ph = np.full(len(mu), np.nan)
    for m in months[3:]:
        past = lab & np.isfinite(mu) & (D < m.start_time).values & (mp >= 8); te = has & (ym == m).values
        if past.sum() < 3000 or not te.any(): continue
        r2 = (ys[past] - mu[past]) ** 2; r2 = np.minimum(r2, np.quantile(r2, .999)); e = np.quantile(mu[past], np.linspace(0, 1, 13)[1:-1]); b = X.binof(mu[past], e); g = np.array([[np.log(mu[past][b == q].mean()), np.log(r2[b == q].mean())] for q in range(12)]); B = np.polyfit(g[:, 0], g[:, 1], 1); ph[te] = np.maximum(np.exp(B[1]) * mu[te] ** (B[0] - 1), 1.02)
    return ph
for s in QS:
    for p in X.PERIODS:
        n = f"{s}_{p}"; ys = y[n].values; m0, p0 = M(n), PH(n); w = 1.; ln = np.maximum(np.floor(np.nan_to_num(m0))[:, None] + np.array([-1, 0, 1]) * w, 0) + .5; s0 = score(n, m0, p0, ys, ln)
        for nm, mu, ph in (("B power spread", m0, power(m0, ys)), ("A means, stored spread", NEW[n], p0), ("A+B", NEW[n], power(NEW[n], ys))):
            s1 = score(n, mu, ph, ys, ln)
            for se in SS: g = (SE == se) & np.isfinite(s0) & np.isfinite(s1) & (mp >= 12); x = (s1 - s0)[g]; dd = pd.DataFrame({"x": x - x.mean(), "d": day[g]}).groupby("d").x.sum(); O.append((nm, n, se, int(g.sum()), s0[g].mean(), x.mean(), x.mean() / max(np.sqrt((dd ** 2).sum()) / g.sum(), 1e-12)))
    X.log("spread", s)
O = pd.DataFrame(O, columns=["test", "prop", "season", "n", "ll_old", "ll_change", "z"]); show("log loss around the centre", O); show("average", O.groupby(["test", "season"])[["ll_old", "ll_change", "z"]].mean().reset_index()); X.log("DONE")
