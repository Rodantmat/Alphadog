#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 1A RANKINGS: every rank x every app x line_type x side x prop line, TOP DEPTH BANDS on REAL board legs (owner directive 2026-12-17 15:58 Bogota).
Legs = nba_score.board_roi (real daily board, real mult), graded by nba_score.cal_truth (no row = void, excluded). Leg metric = won*mult-1 (hit rate vs the leg's real multiplier).
Per day, legs of the (app, line_type, side, prop|ALL) set are ordered by each rank; cumulative tops (1..50) and slices (1-3, 4-6, ...) are measured per season
(24-25, 25-26, 26-27) and without the 5 best days. Prints TB| lines for every band with >=40 legs that is positive or near break-even (>= -3%) in the total.
Ranks: hit_prob (final HP), score_certified (final score), hit_rate_est, hit_rate_d, roi, roi_floor, score_roi, edge=hit_prob-breakeven, hp*mult, hre-breakeven, sample_n.
Env: DATABASE_URL, APPS (default all), MINN, TRAIL=1, EXTRA=1 (internal form/minutes/rest ranks), CONS=1 (sportsbook consensus ranks), DERIVED_AS.
"""
import os, sys, time
from collections import defaultdict
import numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
APPS = (os.environ.get("APPS") or "underdog,prizepicks,sleeper,fliff").split(",")
MINN = int(os.environ.get("MINN") or 40)
TRAIL = os.environ.get("TRAIL") == "1"
EXTRA = os.environ.get("EXTRA") == "1"
CONS = os.environ.get("CONS") == "1"
DER = (os.environ.get("DERIVED_AS") or "").lower()      # sleeper|fliff|betr: PP/UD prior-season legs re-priced at that app's per-leg multiplier
BETR_EQ = {"Under": 6 ** (1 / 3) * 0 + 5.5 ** (1 / 3), "Over": 6 ** (1 / 3)}   # Betr Perfect 3-pick per-leg equivalent (all-LESS table when every pick is Under)
CUM = [1, 2, 3, 5, 8, 10, 15, 20, 30, 50, 10**6]
SL = [(1, 3), (4, 6), (7, 10), (11, 15), (16, 25), (26, 40), (41, 70)]

def trail_ranks(conn, dates, pids, props, sides):
    """Phase 1B: trailing features as-of each leg's day (strictly before), keyed by (player, prop, side), from ALL real graded board legs (cal_truth, any app/line)."""
    from bisect import bisect_left
    prior = {}; hist = defaultdict(list)
    for d, pid, prop, side, w in conn.execute("SELECT game_date, player_id::text, prop, side, avg(won::int)::float8 FROM nba_score.cal_truth WHERE won IS NOT NULL GROUP BY 1,2,3,4 ORDER BY 1").fetchall():
        hist[(pid, prop, side)].append((d, w))
    tot = defaultdict(lambda: [0.0, 0])
    for k, v in hist.items():
        for d, w in v: tot[(k[1], k[2])][0] += w; tot[(k[1], k[2])][1] += 1
    prior = {k: s / n for k, (s, n) in tot.items()}
    idx = {k: (np.array([x[0].toordinal() for x in v]), np.concatenate([[0.0], np.cumsum([x[1] for x in v])]), np.array([x[1] for x in v])) for k, v in hist.items()}
    out = {n: np.full(len(dates), np.nan) for n in ["tr5", "tr10", "tr20", "tr40", "trAll", "shr10", "shr30", "shr60", "streak", "n_on_board", "tr10_min", "tr20_min"]}
    for i, (d, pid, prop, side) in enumerate(zip(dates, pids, props, sides)):
        h = idx.get((pid, prop, side))
        if h is None: continue
        o, cs, ws = h; p = int(np.searchsorted(o, d.toordinal(), side="left"))
        if p == 0: continue
        out["n_on_board"][i] = p
        for N, nm in ((5, "tr5"), (10, "tr10"), (20, "tr20"), (40, "tr40")):
            if p >= N: out[nm][i] = (cs[p] - cs[p - N]) / N
        if p >= 10: out["trAll"][i] = cs[p] / p
        pr = prior.get((prop, side), 0.5)
        for k_, nm in ((10, "shr10"), (30, "shr30"), (60, "shr60")): out[nm][i] = (cs[p] + k_ * pr) / (p + k_)
        s_ = 0
        for j in range(p - 1, -1, -1):
            if ws[j] >= 0.999: s_ += 1
            else: break
        out["streak"][i] = s_ if p >= 5 else np.nan
        if p >= 10: out["tr10_min"][i] = float(np.min(ws[p - 10:p]))
        if p >= 20: out["tr20_min"][i] = float(np.min(ws[p - 20:p]))
    return out


STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",), "blocks": ("blk",), "turnovers": ("tov",),
        "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "stocks": ("stl", "blk"),
        "fantasy_score": ("nba_fantasy_pts",), "ftm": ("ftm",), "fga": ("fga",), "fta": ("fta",), "fgm": ("fgm",), "fg3a": ("fg3a",), "oreb": ("oreb",), "dreb": ("dreb",), "personal_fouls": ("pf",)}
def extra_ranks(conn, dates, pids, props, sides, lines):
    """Phase 1A.3: INTERNAL numbers as-of strictly before the leg's day from nba_stats.player_game_log: form vs the ACTUAL line (gap, z-gap, over/under rate vs line), minutes trend/level/volatility, rest days."""
    cols = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "nba_fantasy_pts", "ftm", "fga", "fta", "fgm", "fg3a", "oreb", "dreb", "pf"]
    G = defaultdict(list)
    for r in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, min, " + ",".join(cols) + " FROM nba_stats.player_game_log WHERE game_date IS NOT NULL ORDER BY game_date").fetchall():
        G[r[0]].append(r)
    IDX = {}
    for pid, v in G.items():
        o = np.array([x[1].toordinal() for x in v]); mn = np.array([float(x[2]) if x[2] is not None else np.nan for x in v])
        st = {c: np.array([float(x[3 + i]) if x[3 + i] is not None else np.nan for x in v]) for i, c in enumerate(cols)}
        IDX[pid] = (o, mn, st)
    names = ["gap10", "gapz10", "gap5", "gap_sea", "rate10", "rate20", "rate40", "min_delta", "min_l10", "min_stab", "rest", "rest_short"]
    out = {n: np.full(len(dates), np.nan) for n in names}
    for i, (d, pid, prop, side, line) in enumerate(zip(dates, pids, props, sides, lines)):
        h = IDX.get(pid)
        if h is None: continue
        o, mn, st = h; p = int(np.searchsorted(o, d.toordinal(), side="left"))
        if p < 5: continue
        sg = 1.0 if side == "Over" else -1.0
        m10 = mn[max(0, p - 10):p]; m3 = mn[p - 3:p]
        if not np.isnan(m10).all():
            out["min_l10"][i] = np.nanmean(m10); out["min_delta"][i] = sg * (np.nanmean(m3) - np.nanmean(m10)); out["min_stab"][i] = -np.nanstd(m10)
        rd = d.toordinal() - o[p - 1]; out["rest"][i] = min(rd, 7); out["rest_short"][i] = -min(rd, 7)
        cs = STAT.get(prop)
        if cs is None or line is None: continue
        x = sum(st[c] for c in cs); line = float(line)
        for N, nm in ((10, "rate10"), (20, "rate20"), (40, "rate40")):
            w = x[max(0, p - N):p]; w = w[~np.isnan(w)]
            if len(w) >= min(N, 8): out[nm][i] = float(np.mean(w > line) if sg > 0 else np.mean(w < line))
        w10 = x[max(0, p - 10):p]; w10 = w10[~np.isnan(w10)]
        if len(w10) >= 8:
            out["gap10"][i] = sg * (w10.mean() - line); out["gapz10"][i] = sg * (w10.mean() - line) / (w10.std() + 0.5)
        w5 = x[p - 5:p]; w5 = w5[~np.isnan(w5)]
        if len(w5) >= 4: out["gap5"][i] = sg * (w5.mean() - line)
        sea = x[max(0, p - 60):p]; sea = sea[~np.isnan(sea)]
        if len(sea) >= 15: out["gap_sea"][i] = sg * (sea.mean() - line)
    return out

CMAP = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_blocks": "blocks", "player_steals": "steals",
        "player_turnovers": "turnovers", "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast",
        "player_rebounds_assists": "reb_ast", "player_blocks_steals": "stocks"}
def cons_ranks(conn, dates, pids, props, sides, lines, hp, be):
    """Phase 1A.3: sportsbook CONSENSUS at the P3 'window' snapshot (as the live pipeline sees it), exact-line match, side-adjusted: cons_p, cons_edge (vs break-even), cons_gap (vs our final HP), cons_books."""
    nm = {pid: n.lower() for pid, n in conn.execute("SELECT replace(player_id::text,'nba_',''), full_name FROM nba_ref.players").fetchall() if n}
    C = {}
    for d, pl, mk, ln, p, b in conn.execute("SELECT game_date, lower(player), regexp_replace(market_key,'_alternate$',''), line, p_over_mean, books FROM nba_market.market_consensus WHERE snapshot_label='window' AND p_over_mean IS NOT NULL").fetchall():
        pr_ = CMAP.get(mk)
        if pr_ is None: continue
        k = (d, pl, pr_, float(ln))
        if k not in C or (b or 0) > C[k][1]: C[k] = (float(p), b or 0)
    n = len(dates); out = {k: np.full(n, np.nan) for k in ["cons_p", "cons_edge", "cons_gap", "cons_books"]}
    for i, (d, pid, prop, side, line) in enumerate(zip(dates, pids, props, sides, lines)):
        if line is None: continue
        v = C.get((d, nm.get(pid), prop, float(line)))
        if v is None: continue
        p = v[0] if side == "Over" else 1.0 - v[0]
        out["cons_p"][i] = p; out["cons_edge"][i] = p - be[i]; out["cons_gap"][i] = p - hp[i]; out["cons_books"][i] = v[1]
    return out

def season(d):
    s = d.isoformat()
    return 0 if s < "2025-07-01" else (1 if s < "2026-07-01" else 2)
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for app in APPS:
        log(f"load {app}")
        tm = {}
        if DER and DER != "betr":
            tm = {(p_, lt_): m_ for p_, lt_, m_ in conn.execute("SELECT prop, line_type, percentile_cont(0.5) WITHIN GROUP (ORDER BY mult) FROM nba_score.board_roi WHERE app=%s AND side='Under' AND mult IS NOT NULL GROUP BY 1,2", (DER,)).fetchall()}
        rows = conn.execute("""SELECT r.game_date, r.line_type, r.side, r.prop, r.hit_prob, r.score_certified, r.hit_rate_est, r.hit_rate_d, r.roi, r.roi_floor, r.score_roi,
              r.breakeven, r.mult, r.sample_n, t.won, r.player_id, r.line
              FROM nba_score.board_roi r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
              WHERE r.app=%s AND r.mult IS NOT NULL AND t.won IS NOT NULL""", (app,)).fetchall()
        if DER:
            rows = [r for r in rows if r[0].isoformat() < ("2026-10-20" if DER != "betr" else "2026-10-20")]   # prior seasons only (target app has its own real rows since Oct 2026)
            if DER == "betr":
                rows = [r[:12] + (BETR_EQ.get(r[2], 1.8),) + r[13:] for r in rows]
            else:
                rows = [r[:12] + (tm.get((r[3], r[1]), tm.get((r[3], "regular"))),) + r[13:] for r in rows]
            rows = [r[:11] + (1.0 / r[12],) + r[12:] for r in rows if r[12] is not None]
            app = f"{app}->{DER}"
        log(f"{app}: {len(rows)} graded real legs")
        f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
        dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
        hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
        won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0
        ssn = np.array([season(d) for d in dates]); dix = {d: i for i, d in enumerate(sorted(set(dates)))}; di = np.array([dix[d] for d in dates]); nd = len(dix)
        if CONS:
            RK = cons_ranks(conn, dates, [str(r[15]) for r in rows], list(pr), list(sd), [r[16] for r in rows], hp, be)
        elif EXTRA:
            RK = extra_ranks(conn, dates, [str(r[15]) for r in rows], list(pr), list(sd), [r[16] for r in rows])
        elif TRAIL:
            TF = trail_ranks(conn, dates, [r[15] for r in rows], list(pr), list(sd))
            RK = {k: v for k, v in TF.items()}
        else:
          RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "hit_rate_d": hrd, "roi": roi, "roi_floor": rf, "score_roi": sroi,
                "edge_hp_be": hp - be, "hp_x_mult": hp * mult, "edge_hre_be": hre - be, "sample_n": sn}
        for L in sorted(set(lt)):
            for S in sorted(set(sd)):
                base = (lt == L) & (sd == S)
                if base.sum() < MINN: continue
                for P in ["ALL"] + sorted(set(pr[base])):
                    m = base if P == "ALL" else base & (pr == P)
                    idx = np.where(m)[0]
                    if len(idx) < MINN: continue
                    for rn, v in RK.items():
                        ok = idx[~np.isnan(v[idx])]
                        if len(ok) < MINN: continue
                        o = ok[np.lexsort((-v[ok], di[ok]))]          # by day, value desc
                        dd = di[o]; first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
                        pos = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
                        bands = [(f"top{n if n < 10**6 else 'all'}", pos <= n) for n in CUM] + [(f"r{a}-{b}", (pos >= a) & (pos <= b)) for a, b in SL]
                        for bn, bm in bands:
                            sel = o[bm]
                            if len(sel) < MINN: continue
                            x = pnl[sel]; roi_t = x.mean()
                            if roi_t < -0.03: continue
                            per = []
                            for s_ in (0, 1, 2):
                                k = sel[ssn[sel] == s_]
                                per.append(f"{100*pnl[k].mean():+.0f}%/{len(k)}" if len(k) >= 15 else "-")
                            dday = np.bincount(di[sel], weights=pnl[sel], minlength=nd); dn = np.bincount(di[sel], minlength=nd); act = dn > 0
                            ds = np.sort(dday[act]); w5 = (ds[:-5].sum() / max(1, (dn[act].sum() - 0))) if act.sum() > 10 else float("nan")
                            print(f"TB|{app}|{L}|{S}|{P}|{rn}|{bn}|n={len(sel)}|days={int(act.sum())}|hit={100*won[sel].mean():.1f}%|mult={mult[sel].mean():.2f}|roi={100*roi_t:+.1f}%|s24={per[0]}|s25={per[1]}|s26={per[2]}|w5={100*w5:+.1f}%", flush=True)
    log("done")
if __name__ == "__main__": main()
