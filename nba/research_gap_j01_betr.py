#!/usr/bin/env python3
"""GAP J01 - Betr / Pick6 graded history rebuild (read-only; nba_research.x_gap_j01_*). Payout tables UNCONFIRMED (pool-script Perfect table 2:3x 3:6x 4:10x)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_gap_common as C
from research_gap_common import *
STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"], "steals": ["stl"], "blocks": ["blk"], "stocks": ["stl", "blk"], "turnovers": ["tov"]}
BETR = {2: 3.0, 3: 6.0, 4: 10.0}; BE = {2: 3 ** -0.5, 3: 6 ** (-1 / 3), 4: 10 ** -0.25}
_orig = C.pay
def pay_betr(app, n, flex, legs):
    if app == "betr": return BETR[n] if all(l["won"] for l in legs) else 0.0
    return _orig(app, n, flex, legs)
C.pay = pay_betr
import research_gap_common
def grade_rows(c, books, since, until):
    R = q(c, f"""select game_date d, {SQL_NORM} pn, market_key mk, side, line::float line, bookmaker bk, (array_agg(price order by snapshot_ts desc))[1] price from nba_market.board_snapshots
        where snapshot_label='window' and bookmaker = any(%s) and game_date>=%s and game_date<%s and market_key = any(%s) and side in ('Over','Under') group by 1,2,3,4,5,6""", (books, since, until, list(MK.values())))
    R["d"] = pd.to_datetime(R["d"]).dt.date; return R
def main():
    c = conn(); out = {}
    nm = q(c, "select player_id pid, norm_name pn from nba_ref.player_name_map").drop_duplicates("pn")
    g = q(c, "select replace(player_id,'nba_','') pid, game_date d, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov from nba_stats.player_game_log where game_date>=date '2025-10-01' and coalesce(min,0)>0")
    g["d"] = pd.to_datetime(g["d"]).dt.date; glk = {(r.pid, r.d): r for r in g.itertuples(index=False)}
    HR = q(c, "select game_date d, replace(player_id,'nba_','') pid, prop, line::float line, side, avg(hit_rate_est)::float hre, avg(hit_rate_d)::float hd from nba_research.legs_graded where game_date>=date '2025-10-01' and hit_rate_est is not null group by 1,2,3,4,5"); HR["d"] = pd.to_datetime(HR["d"]).dt.date
    frames = []
    for books, lo, hi, tag in [(["betr_us_dfs"], "2025-11-01", "2026-04-13", "betr_us_dfs"), (["betr"], "2026-10-20", "2026-12-22", "betr"), (["pick6"], "2025-11-01", "2026-04-13", "pick6")]:
        R = grade_rows(c, books, lo, hi); R = R[R.d.map(in_reg)]
        P(tag, "rows", len(R), "days", R.d.nunique(), "player-markets/day", round(R.groupby("d").apply(lambda x: x[["pn", "mk"]].drop_duplicates().shape[0]).mean(), 1), "integer-line share", float((R.line % 1 == 0).mean()), "sides", R.side.value_counts().to_dict())
        R = R.merge(nm, on="pn", how="left"); R["prop"] = R.mk.map(MK_INV); R = R[R.pid.notna() & R.prop.notna()]; R["book"] = tag; frames.append(R)
    A = pd.concat(frames, ignore_index=True)
    stat = []
    for pid, d, prop in zip(A.pid, A.d, A.prop):
        r = glk.get((pid, d)); stat.append(np.nan if r is None else sum(getattr(r, k) for k in STAT[prop]))
    A["stat"] = stat; A = A[A.stat.notna()].copy(); isov = A.side == "Over"
    A["push"] = A.stat == A.line; A["won"] = np.where(isov, (A.stat > A.line), (A.stat < A.line)).astype(float); A["season"] = A.d.map(season)
    P("graded legs by book/season (incl push):", A.groupby(["book", "season"]).size().to_dict(), "push share", A.groupby("book").push.mean().round(4).to_dict())
    A = A.merge(HR, on=["d", "pid", "prop", "line", "side"], how="left"); P("hre coverage by book:", A.groupby("book").hre.apply(lambda s: float(s.notna().mean())).round(3).to_dict())
    # ---- G1: hit rate (excl push) vs break-even by prop x side, per book/season
    rows = []
    for (bk, prop, side), gg in A[~A.push].groupby(["book", "prop", "side"]):
        r = dict(book=bk, prop=prop, side=side)
        for s_ in ["25/26", "26/27"]:
            h = gg[gg.season == s_]
            if len(h) >= 150: b = day_boot(h.d.values, h.won.values); r[f"n_{s_}"] = len(h); r[f"hit_{s_}"] = 100 * b["mean"]; r[f"p5_{s_}"] = 100 * b["p5"]; r[f"p95_{s_}"] = 100 * b["p95"]
        rows.append(r)
    G = pd.DataFrame(rows); pr(G, "G1 hit rate % excl push by book x prop x side (break-even: 2P 57.7, 3P 55.0, 4P 56.2)", 1); out["g1"] = G
    tot = []
    for (bk, s_), gg in A[~A.push].groupby(["book", "season"]):
        for side in ["Over", "Under"]:
            h = gg[gg.side == side]; b = day_boot(h.d.values, h.won.values); tot.append(dict(book=bk, season=s_, side=side, n=len(h), hit=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"]))
    T = pd.DataFrame(tot); pr(T, "TOTAL hit rate by book/season/side", 2); out["tot"] = T
    # ---- slips for Betr with Perfect table (hre-covered legs only)
    B = A[(A.book.isin(["betr_us_dfs", "betr"])) & A.hre.notna() & ~A.push].copy(); B["lt"] = "regular"; B["mm"] = 1.0; B["v"] = B.won; B["mult"] = 1.0
    B = B.sort_values("d").reset_index(drop=True); B["rk"] = B.groupby(["d", "side", "prop"])["hre"].rank(ascending=False, method="first"); B["lt"] = "regular"
    P("Betr legs with hre", len(B), B.season.value_counts().to_dict())
    if len(B) > 500:
        tmm = team_map(c); B["qual"] = asof_qual(B, RK=5, T=0.56, k=150, min_n=30).values
        structs = [(2, False), (3, False), (4, False)]
        for lab, mask in [("qual_T.56", B.qual.values), ("all_rk<=5", (B.rk <= 5).values)]:
            res = run_slips(B, mask, "hre", tmm, "betr", structs); M = metrics_table({lab: res}); pr(M, f"BETR SLIPS {lab} (Perfect table 3/6/10, UNCONFIRMED)", 2); out["slips_" + lab.replace('.', '').replace('<=', 'le')] = M
            # all-under slips share (payout discount undocumented)
        P("note: all-under discount undocumented; no discount applied.")
    for k_, df in out.items():
        try: save_table(c, f"j01_{k_}", df.astype({k: str for k in df.columns if df[k].dtype == object}))
        except Exception as e: P("save fail", k_, e)
    P("DONE J01")
if __name__ == "__main__": main()
