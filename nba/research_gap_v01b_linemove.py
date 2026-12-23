#!/usr/bin/env python3
"""GAP V01b - app-own LINE-move CLV proxy (window -> close), both seasons (app close snapshots exist since 2024-10). Correct sign: CLV_line = side * (close_line - window_line) (Over gains when the line rises after we bet). Writes x_gap_v01b_*."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
from scipy.stats import spearmanr

def main():
    c = conn(); out = {}; cellrows = []
    for app in ["underdog", "prizepicks", "sleeper", "fliff"]:
        lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
        L = load_legs(c, app=app, lts=lts); L = L[(L.rk <= 12)].reset_index(drop=True); L["mk"] = L.prop.map(MK); L = L[L.mk.notna()].reset_index(drop=True)
        B = q(c, f"select game_date d, {SQL_NORM} pn, market_key mk, snapshot_label lab, avg(line)::float ln from nba_market.board_snapshots where bookmaker=%s and snapshot_label in ('window','close') and game_date>=date '2025-11-01' and side='Over' group by 1,2,3,4", (app,)); B["d"] = pd.to_datetime(B["d"]).dt.date
        W = B[B.lab == "window"].rename(columns={"ln": "lw"})[["d", "pn", "mk", "lw"]].merge(B[B.lab == "close"].rename(columns={"ln": "lc"})[["d", "pn", "mk", "lc"]], on=["d", "pn", "mk"], how="inner")
        X = L.merge(W, on=["d", "pn", "mk"], how="inner"); sg = np.where(X.side.str.lower().str.startswith("o"), 1.0, -1.0); X["clv"] = sg * (X.lc - X.lw); X["lroi"] = X.v - 1.0
        X["qual"] = asof_qual(X).values if app == "underdog" else False
        rows = []
        for nm, m in [("rk<=12 all", X.rk <= 12), ("rk<=5", X.rk <= 5), ("rk<=3", X.rk <= 3), ("rk1", X.rk == 1), ("qual_asof", X.qual), ("rk<=5_notqual", (X.rk <= 5) & ~X.qual), ("rk6-12", X.rk > 5)]:
            for s in ["25/26", "26/27"]:
                S = X[m & (X.season == s)]
                if len(S) < 150: rows.append(dict(app=app, group=nm, season=s, n=len(S))); continue
                b = day_boot(S.d.values, S.clv.values); rows.append(dict(app=app, group=nm, season=s, n=len(S), days=b["ndays"], clv_lines=b["mean"], p5=b["p5"], p95=b["p95"], moved_share=float((S.clv.abs() > 1e-9).mean()), hit=float(S.won.mean()), hd=float(S.hd.mean())))
        for s in ["25/26", "26/27"]:   # CLV vs ROI at cell level (rk<=5 cells, n>=150)
            S = X[(X.rk <= 5) & (X.season == s)]; cell = S.groupby(["side", "prop", "lt"]).agg(n=("clv", "size"), clv=("clv", "mean"), roi=("lroi", "mean"), res=("won", "mean")).reset_index(); cell = cell[cell.n >= 150]
            if len(cell) >= 8: rho, pv = spearmanr(cell.clv, cell.roi); rows.append(dict(app=app, group="cell_corr_clv_vs_roi", season=s, n=len(cell), clv_lines=float(rho), p5=float(pv)))
        R = pd.DataFrame(rows); pr(R, f"V01b {app}", 4); out[app] = R
    save_table(c, "v01b_all", pd.concat(out.values(), ignore_index=True)); P("DONE V01b")
if __name__ == "__main__": main()
