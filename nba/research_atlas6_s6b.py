#!/usr/bin/env python3
"""RESEARCH stage-6b (READ-ONLY on production; writes ONLY nba_research.x_atlas6b_*_<app>). Imports stage-6 (unchanged) and stages 1-5.
Fix of stage-6 'rules': top-K truncation is identical to the first slips of the natural builder under exposure matching (prefix property), so it carries no information. Stage 6b replaces it with
  slipidx : ROI of the natural builder by slip index bucket (marginal depth profile) with day-block CI
  rules2  : hre-quantile filters and rank slices vs nat K=70 (as stage 6, K rules dropped), per app
  legrank : unchanged from stage 6 (per app)
Env: APP  STAGE6B=slipidx,rules2,legrank  BB  BLK  SYNTH
"""
import os, sys, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import research_atlas as ra
import research_atlas2 as r2
import research_atlas3_s3 as s3
import research_atlas4_s4 as a4
import research_atlas5_s5 as a5
import research_atlas6_s6 as m6

APP = m6.APP; AS = m6.AS; log = m6.log; emit = m6.emit; BB = m6.BB; BLK = m6.BLK; POOLS = m6.POOLS; STRS = m6.STRS
ST = os.environ.get("STAGE6B", "slipidx,rules2,legrank").split(",")

def task_slipidx(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 77); rows = []
    BK = [(1, 2), (3, 4), (5, 8), (9, 12), (13, 20)]
    for pk in POOLS:
        pl = s3.pool(ctx, *pk)
        for size, st, ns in STRS:
            H, MA, MW, SG = m6.build_rule(ctx, pl, size); pr = a4.payvec4(size, st, H, MA, MW, SG)
            if pr is None: continue
            pres = ~np.isnan(H); j = np.arange(H.shape[1])[None, :]
            for lo, hi in BK:
                msk = pres & (j >= lo - 1) & (j <= hi - 1)
                P = np.where(msk, pr, 0.0).sum(1)[TD]; C = msk.sum(1)[TD].astype(float)
                if C.sum() < 100: continue
                bs = cnt @ P / np.maximum(cnt @ C, 1e-9) * 100; pt = 100 * P.sum() / C.sum()
                s1 = (u.blk_day[TD] == 1); s2 = (u.blk_day[TD] >= 2)
                row = dict(app=APP, wset=pk[0], lts=pk[3], struct=f"{st}{size}", slip_lo=lo, slip_hi=hi, days=int((C > 0).sum()), slips=float(C.sum()), roi=pt, lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                           roi_s1=100 * P[s1].sum() / max(C[s1].sum(), 1e-9), roi_s2=100 * P[s2].sum() / max(C[s2].sum(), 1e-9), p_le0=float((bs <= 0).mean()))
                rows.append(row); emit(f"SLIPIDX|{APP}", **{k: v for k, v in row.items() if k != "app"})
        gc.collect()
    s3.tab_write(conn, f"x_atlas6b_slipidx_{AS}", rows)

def task_rules2(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 66); rows = []
    RULES = [("Q", f"hre_q{int(q*100)}", dict(lo=1, hi=70, hq=q)) for q in (0.5, 0.75)] + [("S", f"slice{lo}_{hi}", dict(lo=lo, hi=hi, hq=None)) for lo, hi in ((13, 24), (25, 40), (41, 70))]
    s1d = (u.blk_day[TD] == 1); s2d = (u.blk_day[TD] >= 2)
    for pk in POOLS:
        pl = s3.pool(ctx, *pk)
        for size, st, ns in STRS:
            H0, MA0, MW0, SG0 = m6.build_rule(ctx, pl, size); pr0 = a4.payvec4(size, st, H0, MA0, MW0, SG0)
            if pr0 is None: continue
            fam = []
            for kind, nm, kw in RULES:
                H, MA, MW, SG = m6.build_rule(ctx, pl, size, **kw); pr = a4.payvec4(size, st, H, MA, MW, SG)
                PA, PB, C = m6.matched_day(pr, H, pr0, H0, ns)
                if C[TD].sum() < 100: continue
                fam.append((kind, nm, PA[TD], PB[TD], C[TD]))
            if not fam: continue
            PA = np.array([f[2] for f in fam]).T; PB = np.array([f[3] for f in fam]).T; C = np.array([f[4] for f in fam]).T
            D, dobs = m6.boot_pair(PA, PB, C, TD, cnt); se = D.std(0, ddof=1); t = dobs / np.where(se > 1e-9, se, np.nan); p = np.array([a5.norm_sf(x) for x in t])
            ok = np.nonzero(np.isfinite(p))[0]; hm = np.full(len(fam), np.nan); wy = np.full(len(fam), np.nan)
            if len(ok): hm[ok] = a5.holm(p[ok]); wy[ok] = a5.wy_stepdown(D[:, ok], dobs[ok], se[ok])
            for i, f in enumerate(fam):
                r_ = lambda m_: 100 * f[2][m_].sum() / max(f[4][m_].sum(), 1e-9) if f[4][m_].sum() > 0 else np.nan
                rb = lambda m_: 100 * f[3][m_].sum() / max(f[4][m_].sum(), 1e-9) if f[4][m_].sum() > 0 else np.nan
                allm = np.ones(n, bool)
                row = dict(app=APP, wset=pk[0], lts=pk[3], struct=f"{st}{size}", ns=ns, kind=f[0], rule=f[1], days=int((f[4] > 0).sum()), slips=float(f[4].sum()), roi_rule=r_(allm), roi_nat70=rb(allm), d=float(dobs[i]), se=float(se[i]), p=float(p[i]),
                           lo=float(np.quantile(D[:, i], .025)), hi=float(np.quantile(D[:, i], .975)), holm=float(hm[i]), wy=float(wy[i]), d_s1=r_(s1d) - rb(s1d), d_s2=r_(s2d) - rb(s2d))
                rows.append(row); emit(f"RULE2|{APP}", **{k: v for k, v in row.items() if k != "app"})
        gc.collect()
    s3.tab_write(conn, f"x_atlas6b_rules2_{AS}", rows)

def main():
    conn = None
    if not m6.SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = r2.prep_versions(conn); df = versions["A"]
    g = r2.load_log2(conn); T, gm = r2.team_tables(g)
    u, F, team, A, agg, comp = r2.process(df, g, T, gm, None, do_rows=False, do_comp=True)
    ctx = s3.make_ctx(u, comp, F); s3.attach_games(ctx, gm)
    env = a4.load_env(conn); a4.attach_env(ctx, env); m6.attach_total(ctx, conn)
    log(f"ctx ready: days {u.ND}, app {APP}"); store = {}
    if "slipidx" in ST: task_slipidx(ctx, conn, store)
    if "rules2" in ST: task_rules2(ctx, conn, store)
    if "legrank" in ST: m6.task_legrank(ctx, conn, store)
    log("DONE")

if __name__ == "__main__":
    main()
