#!/usr/bin/env python3
"""GAP V01 - CLV-proxy evaluation harness (read-only; writes nba_research.x_gap_v01_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

SB = ["betmgm", "betonlineag", "betrivers", "bovada", "draftkings", "fanatics", "fanduel", "williamhill_us"]
MKS = sorted(set(MK.values()))

def cons(c, books, since, until="2027-01-01", by_book=False):
    bk = "bk," if by_book else ""
    sql = f"""with b as (select game_date d, lower(regexp_replace(player,'[^A-Za-z]','','g')) pn, market_key mk, line::float line, bookmaker bk, snapshot_label lab,
        (array_agg(price order by snapshot_ts desc) filter (where side='Over' and price is not null))[1] po,
        (array_agg(price order by snapshot_ts desc) filter (where side='Under' and price is not null))[1] pu
      from nba_market.board_snapshots where snapshot_label in ('window','close') and bookmaker = any(%s) and game_date>=%s and game_date<%s and market_key = any(%s)
      group by 1,2,3,4,5,6),
      n as (select *, case when po<0 then -po/(-po+100.0) else 100.0/(po+100) end io, case when pu<0 then -pu/(-pu+100.0) else 100.0/(pu+100) end iu from b where po is not null and pu is not null)
      select d, pn, mk, line, {bk} lab, avg(io/(io+iu))::float p, count(*) nb from n group by d, pn, mk, line, {bk} lab"""
    r = q(c, sql, (books, since, until, MKS)); r["d"] = pd.to_datetime(r["d"]).dt.date
    return r

def widen(r, extra=()):
    keys = ["d", "pn", "mk", "line"] + list(extra)
    w = r[r.lab == "window"].rename(columns={"p": "pw", "nb": "nbw"}).drop(columns="lab")
    cl = r[r.lab == "close"].rename(columns={"p": "pc", "nb": "nbc"}).drop(columns="lab")
    return w.merge(cl, on=keys, how="outer")

def main():
    c = conn(); out = {}
    L = load_legs(c); L["mk"] = L["prop"].map(MK); L = L[L["mk"].notna()].reset_index(drop=True)
    P("LEGS", len(L), "pn-missing", int(L.pn.isna().sum()), "by season", L.season.value_counts().to_dict())
    # ---------- 1. sportsbook consensus rebuild (25/26 only; 26/27 closes do not exist for sportsbooks)
    cov = q(c, "select case when game_date>=date '2026-07-01' then '26/27' else '25/26' end s, snapshot_label lab, count(distinct bookmaker) filter (where bookmaker = any(%s)) sb_books, count(*) filter (where bookmaker = any(%s)) sb_rows, count(distinct game_date) filter (where bookmaker = any(%s)) sb_days from nba_market.board_snapshots where game_date>=date '2025-11-01' and snapshot_label in ('window','close') group by 1,2 order by 1,2", (SB, SB, SB))
    pr(cov, "COVERAGE sportsbook rows by season/label (26/27 close must be 0 -> sportsbook CLV not rebuildable for 26/27)"); out["cov"] = cov
    R = cons(c, SB, "2025-11-01"); W = widen(R); P("consensus rows", len(R), "wide", len(W))
    # ---------- 2. validation vs ud_leg_clv (25/26)
    V = q(c, "select game_date d, pn, mk, line::float line, nv_over_window::float vw, nv_over_close::float vc, nb_window, nb_close from nba_score.ud_leg_clv where game_date>=date '2025-11-01'")
    V["d"] = pd.to_datetime(V["d"]).dt.date
    M = V.merge(W, on=["d", "pn", "mk", "line"], how="inner"); P("ud_leg_clv rows 25/26", len(V), "matched", len(M))
    rows = []
    for nm, a, b in [("window", "vw", "pw"), ("close", "vc", "pc")]:
        m = M.dropna(subset=[a, b]); df = (m[a] - m[b]).abs()
        rows.append(dict(what=nm, n=len(m), corr=float(np.corrcoef(m[a], m[b])[0, 1]), mad=float(df.mean()), within_0001=float((df < 1e-3).mean()), within_005=float((df < 5e-3).mean()), within_02=float((df < 2e-2).mean())))
    m = M.dropna(subset=["vw", "vc", "pw", "pc"]); cl_u = m.vc - m.vw; cl_m = m.pc - m.pw
    rows.append(dict(what="clv_delta", n=len(m), corr=float(np.corrcoef(cl_u, cl_m)[0, 1]), mad=float((cl_u - cl_m).abs().mean()), within_0001=float(((cl_u - cl_m).abs() < 1e-3).mean()), within_005=float(((cl_u - cl_m).abs() < 5e-3).mean()), within_02=float(((cl_u - cl_m).abs() < 2e-2).mean())))
    VAL = pd.DataFrame(rows); pr(VAL, "VALIDATION rebuilt 8-sportsbook consensus vs ud_leg_clv (25/26)"); out["val"] = VAL
    P("nb_window dist ud_leg_clv:", V.nb_window.value_counts().head(6).to_dict(), "| mine nbw:", M.nbw.value_counts().head(6).to_dict())
    # which source did ud_leg_clv use? per-book match on January 2026
    PB = cons(c, SB + ["underdog", "prizepicks", "pick6", "betr_us_dfs"], "2026-01-01", "2026-02-01", by_book=True); PBw = PB[PB.lab == "window"].rename(columns={"p": "pb"})
    MM = V[(V.d >= D("2026-01-01")) & (V.d < D("2026-02-01"))].merge(PBw, on=["d", "pn", "mk", "line"], how="inner")
    bk = MM.groupby("bk").apply(lambda g: pd.Series(dict(n=len(g), exact=float(((g.vw - g.pb).abs() < 1e-3).mean()), mad=float((g.vw - g.pb).abs().mean())))).reset_index()
    pr(bk, "PER-BOOK window match vs ud_leg_clv.nv_over_window (Jan 2026) -> identifies the source"); out["bk"] = bk
    # ---------- 3. CLV of legs (25/26 sportsbook)
    X = L.merge(W, on=["d", "pn", "mk", "line"], how="left")
    sg = np.where(X.side.str.lower().str.startswith("o"), 1.0, -1.0); X["clv"] = sg * (X.pc - X.pw)
    X["qual"] = asof_qual(L).values; X["leg_roi"] = X.v - 1.0
    XS = X[X.season == "25/26"]; P("25/26 legs", len(XS), "with sportsbook window+close", int(XS.clv.notna().sum()))
    def grp(df, name):
        d = df[df.clv.notna()]
        if len(d) < 50: return dict(group=name, n=len(d))
        b = day_boot(d.d, d.clv.values); sd_c = d.clv.std(); sd_r = d.leg_roi.std()
        return dict(group=name, n=len(d), days=b["ndays"], clv_pp=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], sd_clv=100 * sd_c, sd_roi=100 * sd_r, var_ratio=(sd_r / sd_c) ** 2, leg_roi_pct=100 * d.leg_roi.mean(), hit=d.won.mean())
    G = [grp(XS, "pool_all_25/26")]
    for nm, m in [("rk<=5", XS.rk <= 5), ("rk<=3", XS.rk <= 3), ("rk1", XS.rk == 1), ("qual_asof", XS.qual), ("not_qual_rk<=5", (XS.rk <= 5) & ~XS.qual), ("Over", XS.side.str.lower().str.startswith("o")), ("Under", ~XS.side.str.lower().str.startswith("o")), ("lower_payout", XS["lt"] == "lower_payout"), ("regular", XS["lt"] == "regular"), ("qual&lower", XS.qual & (XS["lt"] == "lower_payout")), ("qual&regular", XS.qual & (XS["lt"] == "regular"))]:
        G.append(grp(XS[m], nm))
    for p in sorted(XS.prop.unique()):
        G.append(grp(XS[XS.prop == p], "prop:" + p))
    GT = pd.DataFrame(G); pr(GT, "CLV (close-p minus window-p of the leg side, percentage points) 25/26 sportsbook consensus"); out["groups"] = GT
    # paired: qualified vs pool, per day
    dd = XS[XS.clv.notna()].groupby("d").apply(lambda g: pd.Series(dict(q=g.loc[g.qual, "clv"].mean(), a=g.clv.mean(), nq=int(g.qual.sum())))).dropna()
    if len(dd) > 20:
        b = day_boot(dd.index, (dd.q - dd.a).values); P(f"PAIRED qualified minus pool CLV (pp): {100*b['mean']:+.3f} CI90 [{100*b['p5']:+.3f},{100*b['p95']:+.3f}] days={b['ndays']}")
    # ---------- 4. per-cell correlation CLV vs ROI (substitute for the 58 families)
    XS2 = XS[(XS.rk <= 5) & XS.clv.notna()].copy(); XS2["rkb"] = pd.cut(XS2.rk, [0, 1, 2, 5], labels=["1", "2", "3-5"]).astype(str)
    cell = XS2.groupby(["side", "prop", "lt", "rkb"]).agg(n=("clv", "size"), clv=("clv", "mean"), roi=("leg_roi", "mean"), hre=("hre", "mean")).reset_index(); cell = cell[cell.n >= 200]
    from scipy.stats import spearmanr
    rho, pv = spearmanr(cell.clv, cell.roi); P(f"CELL corr CLV vs realised leg ROI: spearman={rho:.3f} p={pv:.3g} cells={len(cell)}")
    # split-half: first half CLV -> second half ROI
    days = sorted(XS2.d.unique()); mid = days[len(days) // 2]; A = XS2[XS2.d < mid]; B2 = XS2[XS2.d >= mid]
    ca = A.groupby(["side", "prop", "lt", "rkb"]).agg(n=("clv", "size"), clv=("clv", "mean"), roi=("leg_roi", "mean")); cb = B2.groupby(["side", "prop", "lt", "rkb"]).agg(n2=("clv", "size"), roi2=("leg_roi", "mean"), clv2=("clv", "mean"))
    j = ca.join(cb, how="inner"); j = j[(j.n >= 100) & (j.n2 >= 100)]
    r1 = spearmanr(j.clv, j.roi2); r2 = spearmanr(j.roi, j.roi2); r3 = spearmanr(j.clv, j.clv2)
    P(f"SPLIT-HALF cells={len(j)}: corr(CLV_h1, ROI_h2)={r1[0]:.3f} (p={r1[1]:.3g}) | corr(ROI_h1, ROI_h2)={r2[0]:.3f} (p={r2[1]:.3g}) | corr(CLV_h1, CLV_h2)={r3[0]:.3f}")
    out["cell"] = cell
    # ---------- 5. 26/27 proxy: app-own price move (UD/Fliff/Sleeper/PP window->close), validated on 25/26 against sportsbook CLV
    A = cons(c, ["underdog", "fliff", "prizepicks"], "2025-11-01", by_book=True); res = []
    for b_ in ["underdog", "fliff", "prizepicks"]:
        a = A[A.bk == b_]; a = widen(a.drop(columns="bk")); a["app_move"] = a.pc - a.pw
        Y = X.merge(a[["d", "pn", "mk", "line", "pw", "pc", "app_move"]].rename(columns={"pw": "apw", "pc": "apc"}), on=["d", "pn", "mk", "line"], how="left")
        sg2 = np.where(Y.side.str.lower().str.startswith("o"), 1.0, -1.0); Y["clv_app"] = sg2 * Y.app_move
        for s in ["25/26", "26/27"]:
            Z = Y[(Y.season == s) & Y.clv_app.notna()]
            if len(Z) < 200: res.append(dict(book=b_, season=s, n=len(Z))); continue
            r = dict(book=b_, season=s, n=len(Z), clv_app_pp=100 * Z.clv_app.mean())
            bb = day_boot(Z.d, Z.clv_app.values); r.update(p5=100 * bb["p5"], p95=100 * bb["p95"])
            if s == "25/26" and Z.clv.notna().sum() > 200: r["corr_with_sb_clv"] = float(np.corrcoef(Z.dropna(subset=["clv"]).clv, Z.dropna(subset=["clv"]).clv_app)[0, 1])
            for nm, m in [("qual", Z.qual), ("rk<=5_notqual", (Z.rk <= 5) & ~Z.qual)]:
                zz = Z[m]
                if len(zz) > 100: bq = day_boot(zz.d, zz.clv_app.values); r[nm + "_pp"] = 100 * bq["mean"]; r[nm + "_p5"] = 100 * bq["p5"]; r[nm + "_n"] = len(zz)
            res.append(r)
    PRX = pd.DataFrame(res); pr(PRX, "APP-OWN price-move CLV proxy (validated vs sportsbook CLV in 25/26; the only 26/27 option)"); out["proxy"] = PRX
    for k, v in out.items():
        try: save_table(c, f"v01_{k}", v.astype({col: str for col in v.columns if v[col].dtype == object}))
        except Exception as e: P("save fail", k, e)
    P("DONE V01")
if __name__ == "__main__": main()
