#!/usr/bin/env python3
"""GAP round 2 - feature-tilt G1 harness for A13, A17, M01, A18, N01, A20 + 10 new ideas (N01..N10 in the log). Env: APP (underdog|prizepicks|sleeper|fliff), SETS (comma list or all), FORCE (1 = run slip stage regardless), TAG."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_r2lib import *

def main():
    app = os.environ.get("APP", "underdog"); sets = os.environ.get("SETS", "all").split(","); force = os.environ.get("FORCE") == "1"; tag = os.environ.get("TAG", app)
    c = conn(); lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
    L = load_legs(c, app=app, lts=lts); L = L[(L.rk <= 12) & L.hd.notna()].reset_index(drop=True); tmm = team_map(c) if app == "underdog" else None
    P("APP", app, "legs rk<=12", len(L), L.season.value_counts().to_dict())
    ctx = Ctx(c); F = build_features(ctx, L); M = market_feats(c, L); L["hdc"] = np.clip(L.hd.values, 0.02, 0.98)
    sg = np.where(L.side.str.lower().str.startswith("o"), 1.0, -1.0); Z = pd.DataFrame(index=L.index)
    for k in ["min_tr", "min_sd", "b2b", "g3in4", "ret", "pace", "oppdef"]: Z[k + "_sa"] = sg * F[k].values
    Z["rest_sa"] = sg * (F["rest"].values - 2.0); Z["home_sa"] = sg * (F["home"].values - 0.5)
    for k in ["homesp_sa", "form_sa", "emp_sa", "td_sa", "tdteam_sa", "bl_sa", "bl_st_sa", "q4_sa", "wowy_sa", "def_sa", "crew_pf_sa", "crew_pts_sa"]: Z[k] = F[k].values
    Z["gap_sa"] = M.gap_sa.values; Z["mdis_sa"] = logit(M.pmk.values) - logit(L.hdc.values); L["pmk"] = M.pmk.values
    Z["move_sa"] = board_move(c, L).values if app == "underdog" else np.nan
    P("feature coverage (non-null share):", {k: round(float(Z[k].notna().mean()), 3) for k in Z.columns})
    SPEC = {"A13": (["min_tr_sa", "rest_sa", "homesp_sa", "pace_sa", "oppdef_sa", "form_sa"], "hdc", None), "A13_anch": (["min_tr_sa", "rest_sa", "homesp_sa", "pace_sa", "oppdef_sa", "form_sa"], "pmk", None),
            "A17": (["wowy_sa"], "hdc", None), "M01": (["bl_sa", "bl_st_sa", "q4_sa"], "hdc", None), "A18": (["td_sa", "tdteam_sa"], "hdc", None), "N01def": (["def_sa"], "hdc", None),
            "A20": (["mdis_sa"], "hdc", True), "N01gap": (["gap_sa"], "hdc", None), "N02move": (["move_sa"], "hdc", None), "N03mdis": (["mdis_sa"], "hdc", None),
            "N04minsd": (["min_sd_sa", "min_tr_sa"], "hdc", None), "N05rest": (["b2b_sa", "g3in4_sa", "rest_sa"], "hdc", None), "N06ret": (["ret_sa"], "hdc", None), "N07homesp": (["homesp_sa", "home_sa"], "hdc", None),
            "N08matchup": (["pace_sa", "oppdef_sa"], "hdc", None), "N09ref": (["crew_pf_sa", "crew_pts_sa"], "hdc", None), "N10form": (["form_sa", "emp_sa"], "hdc", None)}
    L["pmk"] = M.pmk.values
    if os.environ.get("POOLED") == "1":
        rr = []
        for col in Z.columns:
            for seas in ["25/26", "26/27"]:
                m = (L.season.values == seas) & Z[col].notna().values
                if m.sum() < 300: rr.append(dict(app=app, feat=col, season=seas, n=int(m.sum()))); continue
                z = Z[col].values[m]; z = (z - z.mean()) / max(z.std(), 1e-9); res = (L.won.values[m] - L.hdc.values[m]); d = L.d.values[m]
                b = day_boot(d, res * z, z * z); rr.append(dict(app=app, feat=col, season=seas, n=int(m.sum()), slope_pp_per_sd=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"]))
        R = pd.DataFrame(rr); pr(R, f"POOLED residual slope (won-hd on standardised side-aligned feature), {app}", 3); save_table(c, f"r2_pooled_{tag}", R); P("DONE POOLED"); return
    rows = []; coefrows = []; slip_MT = []; slip_PD = []; plac = []
    for nm, (cols, base, cellflag) in SPEC.items():
        if sets != ["all"] and nm not in sets: continue
        Zs = Z[cols]
        if Zs.notna().all(axis=1).sum() < 2500: P(nm, "skipped: usable rows", int(Zs.notna().all(axis=1).sum())); rows.append(dict(app=app, feat=nm, scope="n/a", season="all", n=int(Zs.notna().all(axis=1).sum()))); continue
        pb, pt, coefs = nested_tilt(L, Zs, base_col=base, cell_cols=cellflag); r = g1_report(L, pb, pt, nm, app); rows += r
        cm = pd.DataFrame(coefs).T if coefs else pd.DataFrame()
        if len(cm): cm.columns = cols; cm["month"] = cm.index; cm["feat"] = nm; cm["app"] = app; coefrows.append(cm.reset_index(drop=True))
        R = pd.DataFrame(r); pr(R[R.scope == "rk<=12"].drop(columns=["scope"]), f"G1 {app} {nm} (positive dLL = feature tilt better than nested recalibrated {base})", 2)
        g_ok = bool(len(R[(R.scope == "rk<=12") & (R.p5 > 0)]) == 2) if "p5" in R.columns else False
        if g_ok or force:
            pl = placebo_gain(L, Zs, reps=5, base_col=base, cell_cols=cellflag); m = ~np.isnan(pt) & (L.rk.values <= 12); real = float((logloss(pb[m], L.won.values[m]) - logloss(pt[m], L.won.values[m])).mean())
            P(f"PLACEBO {app} {nm}: real={real*1e4:+.2f}e-4 placebo mean {np.nanmean(pl)*1e4:+.2f} p90 {np.nanpercentile(pl,90)*1e4:+.2f}"); plac.append(dict(app=app, feat=nm, real_x1e4=real * 1e4, placebo_mean=np.nanmean(pl) * 1e4, placebo_p90=np.nanpercentile(pl, 90) * 1e4))
        if app == "underdog" and (g_ok or force) and base == "hdc":
            U = L.copy(); adj = np.nan_to_num(pt - pb, nan=0.0); U["kb"] = U.hre + adj; U["adj"] = adj; U["qual"] = asof_qual(U).values
            V = {"fill_tilt": (U.qual.values, "kb"), "mask_tilt": (U.qual.values & (adj >= -0.02), "hre"), "both_tilt": (U.qual.values & (adj >= -0.02), "kb")}
            MT, PD, _ = slip_family(U, tmm, (U.qual.values, "hre"), V, "underdog", tag=nm); PD["feat"] = nm; MT["feat"] = nm; slip_MT.append(MT); slip_PD.append(PD); pr(PD, f"SLIP {nm} paired vs BASE (G2 flags)", 2)
    G = pd.DataFrame(rows); save_table(c, f"r2_g1_{tag}", G)
    if coefrows: save_table(c, f"r2_coef_{tag}", pd.concat(coefrows, ignore_index=True).astype({"month": str}))
    if plac: save_table(c, f"r2_placebo_{tag}", pd.DataFrame(plac))
    if slip_PD: save_table(c, f"r2_slip_{tag}", pd.concat(slip_PD, ignore_index=True)); save_table(c, f"r2_slipm_{tag}", pd.concat(slip_MT, ignore_index=True))
    P("DONE R2 FEAT", app)
if __name__ == "__main__": main()
