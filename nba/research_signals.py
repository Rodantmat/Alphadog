#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 3 SIGNALS as FILTERS on pre-registered leads (owner directive 2026-12-17; season weights cur_post 1 / cur_pre .25 / last .25 / older .1).
Signals per leg (all as-of, no look-ahead):
  n_out   : teammates listed Out/Doubtful in the last injury snapshot taken at or before 21:00Z of game day (P3 builds after the injury report), same team
  rest    : days since the player's previous game (1 = back-to-back), capped at 4
  crew_pf : tercile of the as-of referee crew foul tendency (research_refcrew)
  mintr   : minutes trend = avg min last 3 games - avg min last 10 games before the game (tercile)
Leads (fixed, no searching): PP  Under|assists|tr20 top40 -> hit_rate_est top1 ; UD (EQUIV) Under|turnovers|rest top5 -> score_roi top1.
For each lead and each signal bucket the lead is re-run on ONLY the legs in that bucket (the filter is applied before ranking) and compared with the unfiltered lead and a matched placebo.
Env: APPS (prizepicks|underdog). Prints SG| lines.
"""
import os, sys, time, datetime as dt
from collections import defaultdict
import numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_rank_extra as RX
import research_refcrew as RC
APP = (os.environ.get("APPS") or "prizepicks").split(",")[0]
W = [1.0, 0.25, 0.25, 0.1]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d >= D("2026-07-01"): return 0 if d >= D("2026-11-07") else 1
    return 2 if d >= D("2025-07-01") else 3
def pos_in_day(v, idx, di):
    out = np.full(len(idx), 10**9); ok = np.where(~np.isnan(v[idx]))[0]
    if len(ok) == 0: return out
    o = ok[np.lexsort((-v[idx][ok], di[idx][ok]))]; dd = di[idx][o]
    first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
    out[o] = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
    return out
def tercile(v):
    ok = ~np.isnan(v); out = np.full(len(v), -1)
    if ok.sum() < 10: return out
    a, b = np.nanpercentile(v[ok], [33.3, 66.7]); out[ok] = np.where(v[ok] <= a, 0, np.where(v[ok] <= b, 1, 2)); return out
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("""SELECT game_date, line_type, side, prop, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi,
          breakeven, mult, sample_n, won, player_id, line FROM nba_research.legs_graded WHERE app=%s""", (APP,)).fetchall()
    f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
    dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
    hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
    won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0; pids = [str(r[15]) for r in rows]
    if APP == "underdog":
        old = np.array([d < D("2025-07-01") for d in dates]); lt = np.where(old & (lt == "lower_payout") & (mult >= 1.75), "regular", lt)
    udates = sorted(set(dates)); dix = {d: i for i, d in enumerate(udates)}; di = np.array([dix[d] for d in dates]); bl = np.array([blk(d) for d in dates])
    RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "score_roi": sroi, "roi": roi}
    RK.update(RX.trail_ranks(conn, dates, [r[15] for r in rows], list(pr), list(sd)))
    RK.update(RX.extra_ranks(conn, dates, pids, list(pr), list(sd), [r[16] for r in rows]))
    # team of each leg + player game history (as-of)
    tm = {}; hist = defaultdict(list)
    for pid, gd, team, mn in conn.execute("SELECT replace(player_id,'nba_',''), game_date, team_id, min FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01' ORDER BY game_date"):
        hist[pid].append((gd, team, float(mn) if mn is not None else np.nan))
    rest = np.full(len(rows), np.nan); mintr = np.full(len(rows), np.nan); team = [None] * len(rows)
    for i, (d, p) in enumerate(zip(dates, pids)):
        h = hist.get(p)
        if not h: continue
        prev = [x for x in h if x[0] < d]
        if not prev: continue
        rest[i] = min(4, (d - prev[-1][0]).days); team[i] = prev[-1][1]
        m3 = [x[2] for x in prev[-3:] if x[2] == x[2]]; m10 = [x[2] for x in prev[-10:] if x[2] == x[2]]
        if len(m3) == 3 and len(m10) >= 6: mintr[i] = np.mean(m3) - np.mean(m10)
    names = {r[0]: r[1] for r in conn.execute("SELECT team_id, full_name FROM nba_ref.team_roster_snapshot")}
    inj = defaultdict(dict)  # (date, team name) -> {player: status} from last snapshot <= 21:00Z of game day
    for gd, ts, tname, pl, st in conn.execute("""SELECT game_date, snapshot_ts, team, player_name, status FROM nba_daily.injury_report_snapshots
          WHERE snapshot_ts <= game_date::timestamptz + interval '21 hours' ORDER BY game_date, snapshot_ts"""):
        k = (gd, tname)
        if inj[k].get("_ts") != ts: inj[k] = {"_ts": ts}
        inj[k][pl] = st
    nout = np.full(len(rows), np.nan)
    for i, (d, t) in enumerate(zip(dates, team)):
        if t is None or t not in names: continue
        e = inj.get((d, names[t]))
        if e is None: continue
        nout[i] = sum(1 for k, v in e.items() if k != "_ts" and v in ("Out", "Doubtful"))
    rc = RC.build(conn); cpf = np.array([rc.get((d, p), (np.nan, np.nan))[0] for d, p in zip(dates, pids)])
    SIG = {"n_out": np.where(np.isnan(nout), -1, np.minimum(nout, 4)), "rest": np.where(np.isnan(rest), -1, rest), "crew_pf": tercile(cpf), "mintr": tercile(mintr)}
    print(f"SG|coverage|n_out={np.mean(~np.isnan(nout)):.2f} rest={np.mean(~np.isnan(rest)):.2f} crew={np.mean(~np.isnan(cpf)):.2f} mintr={np.mean(~np.isnan(mintr)):.2f}", flush=True)
    rng = np.random.default_rng(5)
    def rep(tag, sel):
        if len(sel) == 0: print(f"SG|{tag}|n=0"); return
        x = pnl[sel]; b = bl[sel]; num = den = 0.0; parts = []
        for k, nm in enumerate(["post", "pre", "last", "old"]):
            m = b == k; parts.append(f"{nm}={100*x[m].mean():+.0f}%/{int(m.sum())}" if m.sum() else f"{nm}=-"); num += W[k] * x[m].sum(); den += W[k] * m.sum()
        print(f"SG|{tag}|n={len(sel)}|w={100*num/max(den,1e-9):+.1f}%|unw={100*x.mean():+.1f}%|{' '.join(parts)}", flush=True)
    def lead(mask, S, P, a, N, b2, M):
        idx = np.where(mask & (lt == "regular") & (sd == S) & (pr == P))[0]
        s1 = idx[pos_in_day(RK[a], idx, di) <= N]; return idx, s1[pos_in_day(RK[b2], s1, di) <= M]
    LEADS = {"prizepicks": ("Under", "assists", "tr20", 40, "hit_rate_est", 1), "underdog": ("Under", "turnovers", "rest", 5, "score_roi", 1)}[APP]
    allm = np.ones(len(rows), bool); pool, base = lead(allm, *LEADS); rep(f"LEAD {LEADS}", base)
    for sname, sv in SIG.items():
        for val in sorted(set(sv.tolist())):
            if val < 0: continue
            pool, sel = lead(sv == val, *LEADS); 
            per = np.bincount(di[sel], minlength=len(udates)); pl = []
            for r in range(10):
                for dd in np.where(per > 0)[0]:
                    c = pool[di[pool] == dd]
                    if len(c): pl.extend(rng.choice(c, size=min(per[dd], len(c)), replace=False))
            rep(f"{sname}={val}", sel)
            if len(pl): rep(f"{sname}={val} PLACEBO10", np.array(pl))
if __name__ == "__main__": main()
