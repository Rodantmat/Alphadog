#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - SLIP STRATEGY REPLAY ON THE ONE-FORMULA STORE (2026-12-17; owner order: all strategies rerun on the new data).
Legs = nba_score.board_roi (one-formula final_hp -> hit_prob, real app multipliers, score_roi) x nba_score.cal_truth (graded truth; no row = void/push).
Day-by-day greedy slip per strategy (as live: best-ranked legs, distinct players, game cap), graded on real outcomes, paid by the app's real structure.
APP=PP : regular lines (factor 1), Power 2-6 / Flex 3-6 via build_slip_engine.pp_payout (same-game ignored = optimistic by <1pt on caps 2; cap 1 exact).
APP=UD : regular lines (modifier 1), Standard 2-8 / Flex 3-8 via ud_live_slip_engine.payout. One pick per game.
Periods: A 2024-25, B 2025-26, C 2026-27 (open season). Reads: robust (lower bound > 0 in A and B), walk-forward, C for leaders, with drawdown / droughts.
Env: DATABASE_URL, APP (PP|UD), MINN (default 60).
"""
import os, sys, time, math
from collections import defaultdict
import numpy as np
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
APP = (os.environ.get("APP") or "PP").upper()
MINN = int(os.environ.get("MINN") or 60)
BK = {"PP": "prizepicks", "UD": "underdog", "SL": "sleeper", "FL": "fliff", "BT": "betr"}[APP]
BR = None
if APP in ("SL", "FL"):
    STRUCTS = [(n, "prod") for n in range(2, 7)]
elif APP == "BT":
    STRUCTS = [(n, "perfect") for n in range(2, 7)] + [(n, "dynamic") for n in range(2, 7)]
elif APP == "PP":
    import build_slip_engine as SE
    STRUCTS = [(n, "power") for n in range(2, 7)] + [(n, "flex") for n in range(3, 7)]
if APP == "UD":
    import ud_live_slip_engine as UDL
    STRUCTS = [(n, "standard") for n in range(2, 9)] + [(n, "flex") for n in range(3, 9)]
MAXSZ = max(n for n, _ in STRUCTS)
GRP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes", "pra": "combos", "pts_reb": "combos",
       "pts_ast": "combos", "reb_ast": "combos", "steals": "lowvol", "blocks": "lowvol", "turnovers": "lowvol", "stocks": "lowvol"}
PROPSETS = {"all": None, "points": {"points"}, "rebounds": {"rebounds"}, "assists": {"assists"}, "threes": {"threes"}, "combos": {"combos"},
            "lowvol": {"lowvol"}, "core": {"points", "rebounds", "assists", "threes", "combos"}, "single": {"points", "rebounds", "assists", "threes"}}
SIDES = {"O": ("Over",), "U": ("Under",), "B": ("Over", "Under")}
RANKS = ("p", "roi", "score")
FLOORS = (0.0, 0.55, 0.60, 0.65, 0.70)
GCAPS = (1, 2) if APP in ("PP", "BT", "SL", "FL") else (1,)


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def load(conn):
    if APP == "BT":
        cur = conn.execute("""
      SELECT r.game_date, r.player_id::text, r.prop, r.line::float, r.side, r.final_hp::float, r.final_hp::float, r.score::float, t.won, g.game_id
      FROM nba_score.board_scored r
      LEFT JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
      LEFT JOIN LATERAL (SELECT game_id FROM nba_stats.player_game_log g WHERE g.game_date=r.game_date AND g.nba_player_id::text=r.player_id::text LIMIT 1) g ON true
      WHERE r.app='betr' AND r.final_hp IS NOT NULL AND r.prop = ANY(%s)""", (list(GRP),))
        days = defaultdict(list)
        for d, pid, prop, line, side, p, roi, sc, won, gid in cur.fetchall():
            if gid is None:
                continue
            days[d].append(dict(pid=pid, prop=prop, grp=GRP[prop], side=side, p=p, roi=p, score=sc if sc is not None else -9,
                                hit=None if won is None else int(won), gid=gid, mult=1.0))
        return days
    cur = conn.execute("""
      SELECT r.game_date, r.player_id::text, r.prop, r.line::float, r.side, r.hit_prob::float, r.roi::float, r.score_roi::float, t.won, g.game_id, r.mult::float
      FROM nba_score.board_roi r
      LEFT JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
      LEFT JOIN LATERAL (SELECT game_id FROM nba_stats.player_game_log g WHERE g.game_date=r.game_date AND g.nba_player_id::text=r.player_id::text LIMIT 1) g ON true
      WHERE r.app=%s AND r.line_type='regular' AND r.hit_prob IS NOT NULL
        AND r.prop = ANY(%s)""", (BK, list(GRP)))
    days = defaultdict(list)
    for d, pid, prop, line, side, p, roi, sc, won, gid, mu in cur.fetchall():
        if gid is None:
            continue
        days[d].append(dict(pid=pid, prop=prop, grp=GRP[prop], side=side, p=p, roi=roi if roi is not None else -9, score=sc if sc is not None else -9,
                            hit=None if won is None else int(won), gid=gid, mult=mu or 1.0))
    return days


def pay(slip, st):
    live = [l for l in slip if l["hit"] is not None]
    k = len(live)
    if k < 2:
        return 1.0
    h = sum(l["hit"] for l in live)
    if APP in ("SL", "FL"):
        return math.prod(l["mult"] for l in live) if h == k else 0.0
    if APP == "BT":
        allless = all(l["side"] == "Under" for l in live)
        if st == "perfect":
            return float(BR["perfect_all_less" if allless else "perfect_regular"][str(k)]) if h == k else 0.0
        return float(BR["dynamic_all_less" if allless else "dynamic_regular"][str(k)].get(str(h), 0.0))
    if APP == "PP":
        v = SE.pp_payout(k, h, st, 1.0, False, False)
        return float(v)
    v = UDL.payout(st, [{"hit": l["hit"], "factor": 1.0} for l in live])
    return 1.0 if v is None else float(v)


def combos():
    return [(side, ps, rk, fl, gc, sk) for side in SIDES for ps in PROPSETS for rk in RANKS for fl in FLOORS for gc in GCAPS for sk in (0, 1)]


def day_row(legs, cb):
    out = np.full(len(cb) * len(STRUCTS), np.nan, np.float32)
    cache = {}
    for ci, (side, ps, rk, fl, gc, sk) in enumerate(cb):
        key = (side, ps, rk)
        if key not in cache:
            ps_ = PROPSETS[ps]
            base = [l for l in legs if l["side"] in SIDES[side] and (ps_ is None or l["grp"] in ps_)]
            kf = {"p": lambda l: -l["p"], "roi": lambda l: -l["roi"], "score": lambda l: -l["score"]}[rk]
            cache[key] = sorted(base, key=kf)
        cand = [l for l in cache[key] if l["p"] >= fl][sk:]
        pick, pl, gm = [], set(), defaultdict(int)
        for l in cand:
            if l["pid"] in pl or gm[l["gid"]] >= gc:
                continue
            pick.append(l); pl.add(l["pid"]); gm[l["gid"]] += 1
            if len(pick) == MAXSZ:
                break
        for j, (n, st) in enumerate(STRUCTS):
            if len(pick) >= n:
                out[ci * len(STRUCTS) + j] = pay(pick[:n], st) - 1.0
    return out


def lbs(X):
    V = ~np.isnan(X); n = V.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mu = np.nansum(X, 1) / n
        sd = np.sqrt(np.maximum(np.nansum(X ** 2, 1) / n - mu ** 2, 0))
        return n, mu, mu - sd / np.sqrt(np.maximum(n, 1))


def risk(x):
    x = x[~np.isnan(x)]
    if not len(x):
        return 0, 0, 0
    c = np.concatenate([[0], np.cumsum(x)])
    dd = float(np.max(np.maximum.accumulate(c) - c))
    neg = int((x < 0).sum())
    run = best = 0
    for v in x:
        run = run + 1 if v < 0 else 0
        best = max(best, run)
    return dd, neg, best


def nm(c, n, st):
    side, ps, rk, fl, gc, sk = c
    return f"{dict(O='More', U='Less', B='both')[side]}-{ps}-{rk}-p{fl:.2f}-gc{gc}{'-skip1' if sk else ''} {n}{st[0].upper()}"


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    global BR
    if APP == "BT":
        BR = conn.execute("SELECT rule_json FROM nba_config.pp_slip_rules WHERE rule_key='betr_payout_v1'").fetchone()[0]
        BR = BR if isinstance(BR, dict) else __import__("json").loads(BR)
    days = load(conn)
    ds = sorted(days)
    log(f"{APP}: {len(ds)} slates, {sum(len(v) for v in days.values()):,} regular legs")
    cb = combos()
    log(f"{len(cb):,} combos x {len(STRUCTS)} structures = {len(cb) * len(STRUCTS):,} strategies")
    cols, seas = [], []
    for i, d in enumerate(ds):
        if len(days[d]) < 6:
            continue
        cols.append(day_row(days[d], cb)); seas.append(season_of(d))
        if i % 40 == 0:
            log(f"slate {i + 1}/{len(ds)} {d}")
    P = np.stack(cols, 1); seas = np.array(seas)
    A, B, C = seas == "2024-25", seas == "2025-26", seas == "2026-27"
    print(f"\nperiods: 2024-25 {int(A.sum())} slates | 2025-26 {int(B.sum())} | 2026-27 {int(C.sum())}")
    for j, (n, st) in enumerate(STRUCTS):
        rows = np.arange(j, P.shape[0], len(STRUCTS))
        X = P[rows]
        if A.sum() < 20 or B.sum() < 20:
            # short history (apps with only this season): halves of the open season
            ix = np.where(C)[0]; A = np.zeros(len(seas), bool); B = np.zeros(len(seas), bool); A[ix[:len(ix)//2]] = True; B[ix[len(ix)//2:]] = True
        na, ma, la = lbs(X[:, A]); nb, mb, lb = lbs(X[:, B]); nc, mc, _ = lbs(X[:, C])
        ok = (na >= MINN) & (nb >= MINN) & (la > 0) & (lb > 0)
        idx = np.where(ok)[0]
        idx = idx[np.argsort(-np.minimum(ma[idx], mb[idx]))][:6]
        print(f"\n== {n}{st[0].upper()} robust (lower bound>0 in 24-25 and 25-26): {int(ok.sum())}")
        for i in idx:
            x = X[i]; dd, neg, run = risk(x[C]); ddc = risk(x)[0]
            print(f"  {nm(cb[i], n, st):<46} 24-25 {100*ma[i]:+.0f}% ({int(na[i])}d) | 25-26 {100*mb[i]:+.0f}% ({int(nb[i])}d) | 26-27 {100*mc[i]:+.0f}% ({int(nc[i])}d) | "
                  f"26-27 neg days {neg} longest losing run {run} dd {dd:.1f}u | full dd {ddc:.1f}u")
    # best on the open season among strategies with >=0 in both history periods
    print("\n== OPEN SEASON LEADERS (mean>0 in both history periods, ranked on 2026-27)")
    for j, (n, st) in enumerate(STRUCTS):
        rows = np.arange(j, P.shape[0], len(STRUCTS)); X = P[rows]
        na, ma, _ = lbs(X[:, A]); nb, mb, _ = lbs(X[:, B]); nc, mc, _ = lbs(X[:, C])
        ok = (na >= MINN) & (nb >= MINN) & (ma > 0) & (mb > 0) & (nc >= 20)
        idx = np.where(ok)[0]
        idx = idx[np.argsort(-mc[idx])][:2]
        for i in idx:
            print(f"  {nm(cb[i], n, st):<46} 24-25 {100*ma[i]:+.0f}% | 25-26 {100*mb[i]:+.0f}% | 26-27 {100*mc[i]:+.0f}% ({int(nc[i])}d)")
    np.savez_compressed(f"/tmp/slips_{APP}.npz", P=P, seas=seas)
    log("done")


if __name__ == "__main__":
    main()
