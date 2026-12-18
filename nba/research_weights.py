#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - SEASON WEIGHTING TUNER (owner directive 2026-12-17 20:59).
Question: how much should the current season (before / after Nov 07), the last season and the older season count when judging a band?
Method (chronological only): single-rank bands (rank, top N per day) per (app, line_type, side, prop). For each cut date, every band is scored on legs BEFORE the cut with a weight scheme
(block weights per season/Nov-07 block, or exponential decay with a half-life). The 50 best bands (n>=MINN, weighted ROI>=0) are then measured on the NEXT 14 days, plain unweighted ROI, pooled.
Compare schemes by pooled out-of-sample ROI; PLACEBO=1 swaps ranks for noise to see the false-positive floor.
Prints WT| lines: scheme, mean OOS ROI, pooled n, cuts. Env: APPS, LTS, SIDES, PROPS, MINN, TOPK, PLACEBO, EXTRA, CONS, TRAIL.
"""
import os, sys, time, datetime as dt, itertools
import numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_rank_extra as RX
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
APPS = (os.environ.get("APPS") or "underdog").split(",")
LTS = (os.environ.get("LTS") or "regular").split(",")
SIDES = (os.environ.get("SIDES") or "Under,Over").split(",")
MINN = int(os.environ.get("MINN") or 80)
TOPK = int(os.environ.get("TOPK") or 50)
PLACEBO = os.environ.get("PLACEBO") == "1"
PROPS = (os.environ.get("PROPS") or "points,rebounds,assists,threes_made,pra,pts_reb,pts_ast,reb_ast,steals,blocks,stocks,turnovers,fantasy_score").split(",")
NS = [1, 2, 3, 5, 10, 20]
D = lambda s: dt.date.fromisoformat(s)
# season starts (approx. first game days)
SSTART = [D("2024-10-22"), D("2025-10-21"), D("2026-10-20")]
def sidx(d): return 0 if d < D("2025-07-01") else (1 if d < D("2026-07-01") else 2)
def pos_in_day(v, idx, di):
    out = np.full(len(idx), 10**9); ok = np.where(~np.isnan(v[idx]))[0]
    if len(ok) == 0: return out
    o = ok[np.lexsort((-v[idx][ok], di[idx][ok]))]; dd = di[idx][o]
    first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
    out[o] = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
    return out
def cuts():
    c = []
    d = D("2025-11-21")
    while d <= D("2026-04-03"): c.append(d); d += dt.timedelta(days=14)
    d = D("2026-11-21")
    while d <= D("2026-12-11"): c.append(d); d += dt.timedelta(days=7)
    return c
def block(d, cut):
    """0=current post Nov07, 1=current pre Nov07, 2=last season, 3=older; relative to the season containing cut."""
    cs = sidx(cut); s = sidx(d)
    if s == cs: return 0 if d >= D(f"{SSTART[cs].year}-11-07") else 1
    return 2 if s == cs - 1 else 3
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    CUTS = cuts()
    for app in APPS:
        log(f"load {app}")
        rows = conn.execute("""SELECT r.game_date, r.line_type, r.side, r.prop, r.hit_prob, r.score_certified, r.hit_rate_est, r.hit_rate_d, r.roi, r.roi_floor, r.score_roi,
              r.breakeven, r.mult, r.sample_n, t.won, r.player_id, r.line
              FROM nba_score.board_roi r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
              WHERE r.app=%s AND r.mult IS NOT NULL AND t.won IS NOT NULL""", (app,)).fetchall()
        log(f"{app}: {len(rows)} graded legs")
        f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
        dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
        hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
        won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0
        udates = sorted(set(dates)); dix = {d: i for i, d in enumerate(udates)}; di = np.array([dix[d] for d in dates]); dord = np.array([d.toordinal() for d in dates])
        RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "hit_rate_d": hrd, "roi": roi, "roi_floor": rf, "score_roi": sroi,
              "edge_hp_be": hp - be, "hp_x_mult": hp * mult, "edge_hre_be": hre - be, "sample_n": sn}
        pids = [str(r[15]) for r in rows]; lines = [r[16] for r in rows]
        if os.environ.get("TRAIL", "1") == "1": RK.update(RX.trail_ranks(conn, dates, [r[15] for r in rows], list(pr), list(sd)))
        if os.environ.get("EXTRA") == "1": RK.update(RX.extra_ranks(conn, dates, pids, list(pr), list(sd), lines))
        if os.environ.get("CONS") == "1": RK.update(RX.cons_ranks(conn, dates, pids, list(pr), list(sd), lines, hp, be))
        if PLACEBO:
            rng = np.random.default_rng(7); RK = {k: rng.random(len(v)) for k, v in RK.items()}
        names = [k for k, v in RK.items() if np.isfinite(v).sum() > 0.05 * len(v)]
        log(f"{app}: {len(names)} ranks")
        # bands: store per band the leg arrays (date ordinal, pnl)
        bands = []
        for L in LTS:
            for S in SIDES:
                base = (lt == L) & (sd == S)
                for P in PROPS:
                    idx = np.where(base & (pr == P))[0]
                    if len(idx) < MINN * 3: continue
                    for a in names:
                        pos = pos_in_day(RK[a], idx, di)
                        for N in NS:
                            sel = idx[pos <= N]
                            if len(sel) < MINN: continue
                            bands.append(((L, S, P, a, N), dord[sel], pnl[sel]))
        log(f"{app}: {len(bands)} bands")
        W = 14
        omin = int(dord.min()); BL = np.zeros((nC0 := len(CUTS), int(dord.max()) - omin + 1), dtype=int)
        for ci, cut in enumerate(CUTS):
            for o in range(BL.shape[1]): BL[ci, o] = block(dt.date.fromordinal(omin + o), cut)
        # per band per cut: block sums (S, n) before cut and test sum/count; decay sums per half-life
        HL = [14, 30, 60, 120, 240, 480]
        nB, nC = len(bands), len(CUTS)
        S = np.zeros((nB, nC, 4)); Nn = np.zeros((nB, nC, 4)); TS = np.zeros((nB, nC)); TN = np.zeros((nB, nC))
        DS = np.zeros((nB, nC, len(HL))); DN = np.zeros((nB, nC, len(HL)))
        for bi, (_, od, pp) in enumerate(bands):
            for ci, cut in enumerate(CUTS):
                co = cut.toordinal(); m = od < co
                if m.any():
                    od_m, pp_m = od[m], pp[m]
                    b = BL[ci, od_m - omin]
                    for k in range(4):
                        mk = b == k; S[bi, ci, k] = pp_m[mk].sum(); Nn[bi, ci, k] = mk.sum()
                    age = co - od_m
                    for hi, h in enumerate(HL):
                        w = 0.5 ** (age / h); DS[bi, ci, hi] = (w * pp_m).sum(); DN[bi, ci, hi] = w.sum()
                t = (od >= co) & (od < co + W); TS[bi, ci] = pp[t].sum(); TN[bi, ci] = t.sum()
        log("sums done")
        res = []
        def evaluate(name, score, nmin):
            tot_s = tot_n = 0.0; per = []
            for ci in range(nC):
                ok = np.where((nmin[:, ci] >= MINN) & (score[:, ci] > 0) & (TN[:, ci] > 0))[0]
                if len(ok) == 0: continue
                top = ok[np.argsort(-score[ok, ci])[:TOPK]]
                s, n = TS[top, ci].sum(), TN[top, ci].sum()
                if n > 0: tot_s += s; tot_n += n; per.append(s / n)
            if tot_n > 0: res.append((tot_s / tot_n, name, tot_n, len(per), float(np.mean(per)) if per else float('nan')))
        # block-weight schemes (post-Nov07 weight 1)
        for wpre, wl, wo in itertools.product([0, 0.25, 0.5, 1], [0, 0.25, 0.5, 1], [0, 0.1, 0.25, 0.5, 1]):
            w = np.array([1.0, wpre, wl, wo])
            num = (S * w).sum(2); den = (Nn * w).sum(2)
            score = np.where(den > 0, num / np.maximum(den, 1e-9), -1)
            evaluate(f"blocks cur_post=1 cur_pre={wpre} last={wl} older={wo}", score, Nn.sum(2) * ((Nn * (w > 0)).sum(2) > 0))
        for hi, h in enumerate(HL):
            score = np.where(DN[:, :, hi] > 0, DS[:, :, hi] / np.maximum(DN[:, :, hi], 1e-9), -1)
            evaluate(f"decay half_life={h}d", score, Nn.sum(2))
        allq = np.where(Nn.sum(2) > 0, S.sum(2) / np.maximum(Nn.sum(2), 1e-9), -1)
        evaluate("equal weights (all seasons)", allq, Nn.sum(2))
        res.sort(reverse=True)
        for r in res:
            print(f"WT|{app}|{'PLACEBO' if PLACEBO else 'REAL'}|oos_roi={100*r[0]:+.2f}%|n={int(r[2])}|cuts={r[3]}|mean_of_cuts={100*r[4]:+.2f}%|{r[1]}", flush=True)
    log("done")
if __name__ == "__main__": main()
