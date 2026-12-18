#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - STABILIZATION / SEASON WEIGHT FROM PLAYER GAME LOGS (owner directive 2026-12-17 20:59: weight current vs last vs older season).
For each stat and each target season (2025-26, 2026-27 up to now) and each checkpoint N (games played this season): predictor C = mean of the player's first N games this season,
P = mean of last season (full), O = season before. Target T = mean of the player's NEXT 10 games after game N. Players need >= 20 games last season (P) and >= N+10 this season.
Fits T ~ a + wC*C + wP*P (+ wO*O) by OLS; prints the share of weight on the current season = wC/(wC+wP+wO) and the R2. Also the same for PRE/POST Nov-07 checkpoints.
Prints ST| lines. Pure player_game_log, no board data (light on the DB).
"""
import os, sys, time, datetime as dt
import numpy as np, psycopg
STATS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "min"]
NS = [5, 10, 15, 20, 30, 40, 55]
def season_of(d): return (d.year if d.month >= 8 else d.year - 1)   # 2025 = 2025-26
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("SELECT player_id, game_date, " + ",".join(STATS) + " FROM nba_stats.player_game_log WHERE min IS NOT NULL AND min > 0 ORDER BY player_id, game_date").fetchall()
    print("games", len(rows), flush=True)
    by = {}
    for r in rows: by.setdefault(r[0], {}).setdefault(season_of(r[1]), []).append((r[1], [float(x) if x is not None else np.nan for x in r[2:]]))
    for si, st in enumerate(STATS):
        for tgt in (2025, 2026):
            for N in NS:
                C, P, O, T, nov = [], [], [], [], []
                for pid, ss in by.items():
                    cur = ss.get(tgt, []); pr = ss.get(tgt - 1, []); ol = ss.get(tgt - 2, [])
                    if len(pr) < 20 or len(cur) < N + 10: continue
                    v = lambda L: np.array([x[1][si] for x in L], float)
                    c = v(cur[:N]); t = v(cur[N:N + 10]); p = v(pr)
                    if np.isnan(c).all() or np.isnan(t).all() or np.isnan(p).all(): continue
                    C.append(np.nanmean(c)); T.append(np.nanmean(t)); P.append(np.nanmean(p))
                    O.append(np.nanmean(v(ol)) if len(ol) >= 20 else np.nan); nov.append(cur[N - 1][0] >= dt.date(tgt, 11, 7))
                if len(C) < 80: continue
                C, P, O, T, nov = map(np.array, (C, P, O, T, nov))
                for label, m in (("all", np.ones(len(C), bool)), ("cp_pre_nov7", ~nov), ("cp_post_nov7", nov)):
                    if m.sum() < 60: continue
                    X = np.c_[np.ones(m.sum()), C[m], P[m]]
                    beta, *_ = np.linalg.lstsq(X, T[m], rcond=None)
                    res = T[m] - X @ beta; r2 = 1 - res.var() / T[m].var()
                    wc = beta[1] / (beta[1] + beta[2]) if (beta[1] + beta[2]) > 0.05 else float("nan")
                    print(f"ST|{st}|season={tgt}|N={N}|{label}|players={int(m.sum())}|wC={beta[1]:.2f}|wP={beta[2]:.2f}|cur_share={wc:.2f}|r2={r2:.2f}", flush=True)
                ok = ~np.isnan(O)
                if ok.sum() >= 80:
                    X = np.c_[np.ones(ok.sum()), C[ok], P[ok], O[ok]]
                    beta, *_ = np.linalg.lstsq(X, T[ok], rcond=None)
                    print(f"ST3|{st}|season={tgt}|N={N}|players={int(ok.sum())}|wC={beta[1]:.2f}|wP={beta[2]:.2f}|wO={beta[3]:.2f}", flush=True)
if __name__ == "__main__": main()
