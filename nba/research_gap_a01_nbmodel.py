#!/usr/bin/env python3
"""GAP A01 - minutes x per-minute-rate negative-binomial model vs hd (read-only; nba_research.x_gap_a01_*). No P(play) stage, no injury inputs (as-of game-log only)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
from scipy.stats import nbinom
from scipy.optimize import minimize
from scipy.special import expit, logit
STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"], "steals": ["stl"], "blocks": ["blk"], "stocks": ["stl", "blk"], "turnovers": ["tov"]}
GH_X, GH_W = np.polynomial.hermite_e.hermegauss(7); GH_W = GH_W / GH_W.sum()
def auc(score, y):
    from scipy.stats import rankdata
    r = rankdata(score); n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 > 0 and n0 > 0 else float("nan")
def fit_logit(X, y, l2=1.0):
    def f(b):
        z = X @ b; p = expit(z); return -(y * np.log(p + 1e-9) + (1 - y) * np.log(1 - p + 1e-9)).sum() + l2 * (b[1:] ** 2).sum()
    b0 = np.zeros(X.shape[1]); return minimize(f, b0, method="BFGS").x

def main():
    c = conn(); L = load_legs(c, lts=("regular", "lower_payout", "higher_payout")).reset_index(drop=True)
    L = L[((L.line % 1) != 0) & L.hd.notna()].reset_index(drop=True); tmm = team_map(c)
    g = q(c, "select replace(player_id,'nba_','') pid, game_date d, min::float mn, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov from nba_stats.player_game_log where game_date>=date '2023-10-01' and coalesce(min,0)>0")
    g["d"] = pd.to_datetime(g["d"]).dt.date; g = g.sort_values(["pid", "d"]); ix = {p: (x.d.values, x) for p, x in g.groupby("pid")}
    # league priors fixed from games before the first test day
    pri = {}; old = g[(g.d < D("2025-10-21")) & (g.mn >= 10)]
    for prop, cols in STAT.items():
        x = old[cols].sum(axis=1).values; m = old.mn.values; r0 = x.sum() / m.sum(); a0 = float(np.clip((((x - r0 * m) ** 2 - r0 * m).sum()) / ((r0 * m) ** 2).sum(), 0.02, 1.5)); pri[prop] = (r0, a0)
    P("league priors (rate/min, alpha):", {k: (round(v[0], 4), round(v[1], 3)) for k, v in pri.items()})
    n = len(L); mm_ = np.full(n, np.nan); ms_ = np.full(n, np.nan); rr = np.full(n, np.nan); al = np.full(n, np.nan); cache = {}; W = 20; KR = 150.0
    ew = 0.5 ** (np.arange(W)[::-1] / 6.0)
    for j, (pid, prop, d) in enumerate(zip(L.pid.values, L.prop.values, L.d.values)):
        if prop not in STAT or pid not in ix: continue
        dates, x = ix[pid]; k = int(np.searchsorted(dates, d, side="left")); lo = max(0, k - W)
        if k - lo < 8: continue
        key = (pid, prop)
        if key not in cache: cache[key] = (x[STAT[prop]].sum(axis=1).values, x.mn.values)
        s, m = cache[key]; s = s[lo:k]; m = m[lo:k]; w = ew[-(k - lo):]; r0, a0 = pri[prop]
        mmean = (w * m).sum() / w.sum(); msd = max(3.0, float(np.sqrt((w * (m - mmean) ** 2).sum() / w.sum())))
        rp = (s.sum() + KR * r0) / (m.sum() + KR); lam = rp * m; den = (lam ** 2).sum(); ap = float(np.clip((((s - lam) ** 2 - lam).sum()) / den, 0.0, 1.5)) if den > 0 else a0
        nn = len(m); mm_[j] = mmean; ms_[j] = msd; rr[j] = rp; al[j] = (nn * ap + 10 * a0) / (nn + 10)
    ok = ~np.isnan(rr); L = L[ok].reset_index(drop=True); mm_, ms_, rr, al = mm_[ok], ms_[ok], rr[ok], np.clip(al[ok], 0.02, 1.5)
    P("legs with features", len(L), L.season.value_counts().to_dict())
    # P(over) at leg line
    po = np.zeros(len(L)); th = np.floor(L.line.values)
    for xi, wi in zip(GH_X, GH_W):
        m = np.clip(mm_ + ms_ * xi, 1.0, 46.0); lam = rr * m; nb = 1.0 / al; p = nb / (nb + lam); po += wi * (1 - nbinom.cdf(th, nb, p))
    isov = L.side.str.lower().str.startswith("o").values; L["pm"] = np.clip(np.where(isov, po, 1 - po), 0.02, 0.98); L["hdc"] = np.clip(L.hd.values, 0.02, 0.98); L["hrec"] = np.clip(L.hre.values, 0.02, 0.98)
    # market p at exact line (as-of window)
    CS = q(c, f"select game_date d, {SQL_NORM} pn, market_key mk, line::float line, p_over_mean::float po from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-11-01' and p_over_mean is not null"); CS["d"] = pd.to_datetime(CS["d"]).dt.date; CS = CS.drop_duplicates(["d", "pn", "mk", "line"])
    L["mk"] = L.prop.map(MK); L = L.merge(CS, on=["d", "pn", "mk", "line"], how="left"); L["pmk"] = np.clip(np.where(isov, L.po, 1 - L.po), 0.02, 0.98); L["month"] = L.d.map(lambda d: d.strftime("%Y-%m"))
    P("market p coverage", float(L.pmk.notna().mean()), L.groupby("season").pmk.apply(lambda s: float(s.notna().mean())).to_dict())
    y = L.won.values; rows = []
    for scope, sel in [("all", np.ones(len(L), bool)), ("rk<=12", (L.rk <= 12).values), ("rk<=5", (L.rk <= 5).values)]:
        for seas in ["25/26", "26/27"]:
            m = sel & (L.season == seas).values; S = L[m]
            if len(S) < 300: continue
            yy = S.won.values; llh = logloss(S.hdc, yy); llm = logloss(S.pm, yy); lle = logloss(S.hrec, yy); b = day_boot(S.d.values, llh - llm); b2 = day_boot(S.d.values, brier(S.hdc, yy) - brier(S.pm, yy))
            sl_h = fit_logit(np.c_[np.ones(len(S)), logit(S.hdc.values)], yy, 0)[1]; sl_m = fit_logit(np.c_[np.ones(len(S)), logit(S.pm.values)], yy, 0)[1]
            rows.append(dict(scope=scope, season=seas, n=len(S), ll_hd=float(llh.mean()), ll_hre=float(lle.mean()), ll_model=float(llm.mean()), dLL_hd_minus_model_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"], dBrier_x1e4=1e4 * b2["mean"], calib_slope_hd=float(sl_h), calib_slope_model=float(sl_m), auc_disagree=auc((S.pm - S.hdc).values, yy.astype(int))))
    G1 = pd.DataFrame(rows); pr(G1, "G1 model vs hd (positive dLL = model better). auc_disagree = AUC of (model - hd) for won", 4)
    # nested stacked blend: logit(won) ~ logit(hd) + logit(model) (+ market) fitted on prior months, applied to month M
    months = sorted(L.month.unique()); L["pb"] = np.nan; L["pb_m"] = np.nan; coefs = {}
    for i, mo in enumerate(months):
        prev = L[(L.month < mo) & (L.rk <= 12)]; ix_ = (L.month == mo).values
        if len(prev) < 3000: continue
        Xp = np.c_[np.ones(len(prev)), logit(prev.hdc.values), logit(prev.pm.values)]; b = fit_logit(Xp, prev.won.values, 5.0); coefs[mo] = np.round(b, 3).tolist()
        Xn = np.c_[np.ones(ix_.sum()), logit(L.hdc.values[ix_]), logit(L.pm.values[ix_])]; L.loc[ix_, "pb"] = expit(Xn @ b)
    P("blend coefs by month [a, b_hd, b_model]:", coefs)
    rows = []
    for scope, sel in [("all", np.ones(len(L), bool)), ("rk<=12", (L.rk <= 12).values)]:
        for seas in ["25/26", "26/27"]:
            m = sel & (L.season == seas).values & L.pb.notna().values; S = L[m]
            if len(S) < 300: continue
            d1 = logloss(S.hdc, S.won.values) - logloss(S.pb, S.won.values); b = day_boot(S.d.values, d1)
            r = dict(scope=scope, season=seas, n=len(S), dLL_hd_minus_blend_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"])
            mk_ = S.pmk.notna().values
            if mk_.sum() > 300:
                d2 = logloss(S.pmk[mk_], S.won.values[mk_]) - logloss(S.pb[mk_], S.won.values[mk_]); b3 = day_boot(S.d.values[mk_], d2); r.update(n_mkt=int(mk_.sum()), dLL_market_minus_blend_x1e4=1e4 * b3["mean"], mp5=1e4 * b3["p5"], mp95=1e4 * b3["p95"], ll_market=float(logloss(S.pmk[mk_], S.won.values[mk_]).mean()), ll_hd=float(logloss(S.hdc[mk_], S.won.values[mk_]).mean()), ll_model=float(logloss(S.pm[mk_], S.won.values[mk_]).mean()))
            rows.append(r)
    BL = pd.DataFrame(rows); pr(BL, "NESTED blend (hd + model) vs hd; and vs market where available", 4)
    # placebo: permute model p within day x prop; blend gain should vanish
    S = L[(L.rk <= 12) & L.pb.notna()]; real = float((logloss(S.hdc, S.won.values) - logloss(S.pb, S.won.values)).mean()); pl = []
    prev0 = L[(L.rk <= 12)]
    for it in range(10):
        Lp = L.copy(); Lp["pm"] = permute_within(Lp, "pm", by=("d", "prop"), seed=it); gain = []
        for mo in months:
            prev = Lp[(Lp.month < mo) & (Lp.rk <= 12)]; cur = Lp[(Lp.month == mo) & (Lp.rk <= 12)]
            if len(prev) < 3000 or len(cur) == 0: continue
            b = fit_logit(np.c_[np.ones(len(prev)), logit(prev.hdc.values), logit(prev.pm.values)], prev.won.values, 5.0); p = expit(np.c_[np.ones(len(cur)), logit(cur.hdc.values), logit(cur.pm.values)] @ b)
            gain.append(logloss(cur.hdc, cur.won.values) - logloss(p, cur.won.values))
        pl.append(float(np.concatenate(gain).mean()))
    P(f"PLACEBO blend gain (rk<=12): real={real*1e4:+.2f}e-4 placebo mean {np.mean(pl)*1e4:+.2f} p90 {np.percentile(pl,90)*1e4:+.2f} max {np.max(pl)*1e4:+.2f}")
    # slip level (UD regular+lower) only if blend gain is positive in both seasons with p5>0
    pass_g1 = bool(len(BL) and all((BL[(BL.scope == "rk<=12") & (BL.season == s_)].p5 > 0).any() for s_ in ["25/26", "26/27"]))
    P("G1 blend passes both seasons (rk<=12, p5>0):", pass_g1)
    PD = pd.DataFrame(); MT = pd.DataFrame()
    if pass_g1 or os.environ.get("FORCE_SLIPS"):
        U = L[L["lt"].isin(["regular", "lower_payout"])].reset_index(drop=True); U["qual"] = asof_qual(U).values; U["kb"] = U.pb.fillna(U.hre); U["dis"] = U.pm - U.hre
        V = {"mask_model_agree": (U.qual.values & (U.dis.fillna(0).values >= -0.02), "hre"), "mask_model_agree4": (U.qual.values & (U.dis.fillna(0).values >= -0.04), "hre"), "fill_blend": (U.qual.values, "kb"), "mask_and_fill": (U.qual.values & (U.dis.fillna(0).values >= -0.02), "kb")}
        MT, PD, _ = slip_family(U, tmm, (U.qual.values, "hre"), V, "underdog", tag="A01"); pr(PD, "A01 PAIRED vs BASE", 2); pr(MT[MT.variant.isin(["BASE", "mask_and_fill"])], "A01 slip metrics", 2)
    for nm, df in [("g1", G1), ("blend", BL), ("paired", PD), ("metrics", MT)]:
        if len(df): save_table(c, f"a01_{nm}", df)
    P("DONE A01")
if __name__ == "__main__": main()
