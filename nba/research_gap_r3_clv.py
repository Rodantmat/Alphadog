#!/usr/bin/env python3
"""GAP round 3 task 1: why do top-ranked UD legs have adverse CLV yet positive ROI? Decompose by line-move direction (window->LAST close snapshot), side, hours-to-tip, and re-grade legs at the close line.
READ-ONLY on production; writes nba_research.x_gap_r3_clv_*."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"],
        "reb_ast": ["reb", "ast"], "steals": ["stl"], "blocks": ["blk"], "stocks": ["stl", "blk"], "turnovers": ["tov"]}
def main():
    c = conn(); L = load_legs(c); L = L[L.rk <= 12].reset_index(drop=True); L["mk"] = L.prop.map(MK); L = L[L.mk.notna() & L.hd.notna()].reset_index(drop=True)
    L["qual"] = asof_qual(L.assign(rk=L.rk)).values
    B = q(c, f"""with w as (select game_date d, {SQL_NORM} pn, market_key mk, avg(line)::float lw, min(snapshot_ts) wts, min(commence_time) ct from nba_market.board_snapshots where bookmaker='underdog' and snapshot_label='window' and side='Over' and game_date>=date '2025-11-01' group by 1,2,3),
      cl as (select distinct on (game_date, {SQL_NORM}, market_key) game_date d, {SQL_NORM} pn, market_key mk, line::float lc, snapshot_ts cts from nba_market.board_snapshots where bookmaker='underdog' and snapshot_label='close' and side='Over' and game_date>=date '2025-11-01' order by game_date, {SQL_NORM}, market_key, snapshot_ts desc)
      select w.d, w.pn, w.mk, w.lw, w.ct, w.wts, cl.lc, cl.cts from w left join cl using (d, pn, mk)""")
    B["d"] = pd.to_datetime(B["d"]).dt.date
    X = L.merge(B, on=["d", "pn", "mk"], how="left"); P("legs", len(X), "with window row", int(X.lw.notna().sum()), "with close", int(X.lc.notna().sum()))
    X["pulled"] = X.lw.notna() & X.lc.isna()
    sg = np.where(X.side.str.lower().str.startswith("o"), 1.0, -1.0); X["sg"] = sg
    X["clv"] = sg * (X.lc - X.lw)          # + = MAIN-market line moved in our favour after the window (Over: line rose; Under: line fell). v2: uses the board WINDOW main line, not the graded rung line (alt rungs live in *_alternate keys: v1 compared a rung with the main line = artefact)
    X["line_eq_close"] = X.line + (X.lc - X.lw)   # same rung re-centred on the close move
    X["tip_h"] = (pd.to_datetime(X.ct, utc=True) - pd.to_datetime(X.wts, utc=True)).dt.total_seconds() / 3600
    X["close_gap_h"] = (pd.to_datetime(X.ct, utc=True) - pd.to_datetime(X.cts, utc=True)).dt.total_seconds() / 3600
    # actual stats
    g = q(c, "select replace(player_id,'nba_','') pid, game_date d, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov from nba_stats.player_game_log where game_date>=date '2025-10-01'")
    g["d"] = pd.to_datetime(g.d).dt.date; g = g.drop_duplicates(["pid", "d"]); X = X.merge(g, on=["pid", "d"], how="left")
    X["stat"] = [float(sum(r[s] for s in STAT[p])) if p in STAT else np.nan for r, p in zip(X[["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]].to_dict("records"), X.prop)]
    X["won_close"] = np.where(X.lc.notna() & X.stat.notna(), np.where(X.sg > 0, (X.stat > X.line_eq_close), (X.stat < X.line_eq_close)).astype(float), np.nan)
    X["won_chk"] = np.where(X.stat.notna(), np.where(X.sg > 0, (X.stat > X.line), (X.stat < X.line)).astype(float), np.nan)
    chk = X[X.won_chk.notna()]; P("won reproduces from game log: agree", float((chk.won_chk == chk.won).mean()), "n", len(chk))
    X["res"] = X.won - X.hd.clip(.02, .98); X["lv"] = X.v - 1.0; X["vc"] = X.won_close * X.mm - 1.0
    X["grp"] = np.where(X.clv.isna(), "no_close", np.where(X.clv < -1e-9, "adverse", np.where(X.clv > 1e-9, "favour", "flat")))
    X["thb"] = pd.cut(X.tip_h, [-1, 3, 5, 7, 99], labels=["<3h", "3-5h", "5-7h", ">7h"])
    X["scope"] = np.where(X.qual, "qual", np.where(X.rk <= 5, "rk<=5_notqual", "rk6-12"))
    rows = []
    def add(tag, S, **kw):
        if len(S) < 80: rows.append(dict(tag=tag, n=len(S), **kw)); return
        b = day_boot(S.d.values, S.res.values); bv = day_boot(S.d.values, S.lv.values); r = dict(tag=tag, n=len(S), days=b["ndays"], hit=float(S.won.mean()), hd=float(S.hd.clip(.02, .98).mean()),
            resid_pp=100 * b["mean"], r_p5=100 * b["p5"], r_p95=100 * b["p95"], legvalue=100 * bv["mean"], lv_p5=100 * bv["p5"], lv_p95=100 * bv["p95"], clv_mean=float(S.clv.mean()) if S.clv.notna().any() else np.nan, **kw)
        W = S[S.won_close.notna()]
        if len(W) >= 80: r.update(n_close=len(W), hit_win_same=float(W.won.mean()), hit_at_close=float(W.won_close.mean()), roi_win_same=100 * float((W.v - 1).mean()), roi_at_close=100 * float(W.vc.mean()))
        rows.append(r)
    for seas in ["25/26", "26/27"]:
        for sc in ["qual", "rk<=5_notqual", "rk6-12", "rk<=5_all"]:
            S0 = X[(X.season == seas) & ((X.scope == sc) if sc != "rk<=5_all" else (X.rk <= 5))]
            add(f"{seas}|{sc}|ALL", S0, season=seas, scope=sc, grp="all")
            for gname in ["adverse", "flat", "favour", "no_close"]: add(f"{seas}|{sc}|{gname}", S0[S0.grp == gname], season=seas, scope=sc, grp=gname)
            for sd_ in ["Over", "Under"]:
                S1 = S0[S0.side.str.lower() == sd_.lower()]; add(f"{seas}|{sc}|{sd_}|ALL", S1, season=seas, scope=sc, grp="all", side=sd_)
                for gname in ["adverse", "flat", "favour"]: add(f"{seas}|{sc}|{sd_}|{gname}", S1[S1.grp == gname], season=seas, scope=sc, grp=gname, side=sd_)
            for tb in ["<3h", "3-5h", "5-7h", ">7h"]:
                S1 = S0[S0.thb == tb]; add(f"{seas}|{sc}|tip{tb}|ALL", S1, season=seas, scope=sc, grp="all", tipbin=tb)
                for gname in ["adverse", "favour"]: add(f"{seas}|{sc}|tip{tb}|{gname}", S1[S1.grp == gname], season=seas, scope=sc, grp=gname, tipbin=tb)
    for seas in ["25/26", "26/27"]:
        for lt_ in ["regular", "lower_payout"]:
            for sc, m in [("rk<=5", X.rk <= 5), ("qual", X.qual), ("rk6-12", X.rk > 5)]:
                S0 = X[(X.season == seas) & (X.lt == lt_) & m]
                add(f"LT|{seas}|{lt_}|{sc}|ALL", S0, season=seas, scope=sc, grp="all", lt=lt_)
                for gname in ["adverse", "flat", "favour", "no_close"]: add(f"LT|{seas}|{lt_}|{sc}|{gname}", S0[S0.grp == gname], season=seas, scope=sc, grp=gname, lt=lt_)
                for sd_ in ["Over", "Under"]:
                    S1 = S0[S0.side.str.lower() == sd_.lower()]
                    for gname in ["adverse", "favour"]: add(f"LT|{seas}|{lt_}|{sc}|{sd_}|{gname}", S1[S1.grp == gname], season=seas, scope=sc, grp=gname, lt=lt_, side=sd_)
    R = pd.DataFrame(rows); pr(R.drop(columns=[c_ for c_ in ["days"] if c_ in R.columns]), "DECOMP", 2)
    # slope of residual on CLV (informativeness of the later move), rk<=5, per season, per scope
    sl = []
    for seas in ["25/26", "26/27"]:
        for sc, m in [("rk<=5", X.rk <= 5), ("qual", X.qual), ("rk<=12", X.rk <= 12), ("rk<=5_regular", (X.rk <= 5) & (X.lt == "regular")), ("rk<=5_lower", (X.rk <= 5) & (X.lt == "lower_payout"))]:
            S = X[(X.season == seas) & m & X.clv.notna()]
            if len(S) < 300 or S.clv.std() == 0: continue
            z = (S.clv - S.clv.mean()) / S.clv.std(); b = day_boot(S.d.values, (S.res * z).values, (z * z).values)
            sl.append(dict(season=seas, scope=sc, n=len(S), clv_mean=float(S.clv.mean()), clv_sd=float(S.clv.std()), slope_pp_per_sd=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], moved_share=float((S.clv.abs() > 1e-9).mean())))
    SL = pd.DataFrame(sl); pr(SL, "residual (won-hd) slope on later close move (side aligned; + = move in our favour)", 3)
    # hours-to-tip / close gap quality
    Q = X.groupby("season").agg(tip_h_mean=("tip_h", "mean"), close_gap_h=("close_gap_h", "mean"), pulled_share=("pulled", "mean")).reset_index(); pr(Q, "timing quality (close_gap_h = hours between last close snapshot and tip)", 2)
    for nm, df in [("decomp", R), ("slope", SL), ("timing", Q)]: save_table(c, f"r3_clv_{nm}", df.astype({k: "float64" for k in df.columns if str(df[k].dtype) == "category"}) if False else df.assign(**{k: df[k].astype(str) for k in df.columns if str(df[k].dtype) == "category"}))
    P("DONE R3 CLV")
if __name__ == "__main__": main()
