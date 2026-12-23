#!/usr/bin/env python3
"""GAP round 2 - N02 app-line move morning -> window (26/27 only: app 'morning' snapshots exist only in 26/27). Also V01 follow-up: app window->close move as CLV proxy for qualified legs. Writes x_gap_r2_n02_*."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

def main():
    c = conn(); out = {}
    for app, bk in [("underdog", "underdog"), ("prizepicks", "prizepicks"), ("sleeper", "sleeper"), ("fliff", "fliff")]:
        lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
        L = load_legs(c, app=app, lts=lts, since="2026-10-01"); L = L[(L.rk <= 12) & L.hd.notna()].reset_index(drop=True); L["mk"] = L.prop.map(MK); L = L[L.mk.notna()].reset_index(drop=True)
        sql = f"""select game_date d, {SQL_NORM} pn, market_key mk, snapshot_label lab, avg(line)::float ln, count(distinct line) nl from nba_market.board_snapshots where bookmaker=%s and snapshot_label in ('morning','window','close') and game_date>=date '2026-10-01' and side='Over' group by 1,2,3,4"""
        B = q(c, sql, (bk,)); B["d"] = pd.to_datetime(B["d"]).dt.date
        W = B[B.lab == "window"].rename(columns={"ln": "lw"})[["d", "pn", "mk", "lw"]].merge(B[B.lab == "morning"].rename(columns={"ln": "lm"})[["d", "pn", "mk", "lm"]], on=["d", "pn", "mk"], how="inner").merge(B[B.lab == "close"].rename(columns={"ln": "lc"})[["d", "pn", "mk", "lc"]], on=["d", "pn", "mk"], how="left")
        X = L.merge(W, on=["d", "pn", "mk"], how="left"); sg = np.where(X.side.str.lower().str.startswith("o"), 1.0, -1.0)
        X["mv"] = -sg * (X.lw - X.lm); X["clvline"] = -sg * (X.lc - X.lw); X["res"] = X.won - X.hd.clip(.02, .98)
        P(app, "legs", len(X), "with morning->window", int(X.mv.notna().sum()), "moved share", float((X.mv.abs() > 1e-9).mean()), "with close", int(X.clvline.notna().sum()))
        rows = []
        for nm, m in [("all", X.mv.notna()), ("moved_against(mv<0)", X.mv < -1e-9), ("moved_for(mv>0)", X.mv > 1e-9), ("unmoved", X.mv.abs() <= 1e-9)]:
            S = X[m & X.res.notna()]
            if len(S) < 150: rows.append(dict(app=app, group=nm, n=len(S))); continue
            b = day_boot(S.d.values, S.res.values); b2 = day_boot(S.d.values, (S.won - 0.5 * 0).values)
            rows.append(dict(app=app, group=nm, n=len(S), days=b["ndays"], resid_pp=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], hit=float(S.won.mean()), hd=float(S.hd.mean())))
        S = X[X.mv.notna()]
        if len(S) > 300 and S.mv.std() > 0:
            z = (S.mv - S.mv.mean()) / S.mv.std(); b = day_boot(S.d.values, (S.res * z).values, (z * z).values); rows.append(dict(app=app, group="pooled_slope_per_sd", n=len(S), resid_pp=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"]))
        # window->close line move of qualified legs (line CLV proxy)
        X["qual"] = asof_qual(X).values if app == "underdog" else False
        for nm, m in [("clv_line_all", X.clvline.notna()), ("clv_line_qual", X.clvline.notna() & X.qual), ("clv_line_rk<=5_notqual", X.clvline.notna() & ~X.qual & (X.rk <= 5))]:
            S = X[m]
            if len(S) < 100: rows.append(dict(app=app, group=nm, n=len(S))); continue
            b = day_boot(S.d.values, S.clvline.values); rows.append(dict(app=app, group=nm, n=len(S), days=b["ndays"], resid_pp=b["mean"], p5=b["p5"], p95=b["p95"]))   # line units, not pp
        R = pd.DataFrame(rows); pr(R, f"N02 {app}", 3); out[app] = R
    save_table(c, "r2_n02_all", pd.concat(out.values(), ignore_index=True)); P("DONE N02")
if __name__ == "__main__": main()
