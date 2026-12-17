#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) v3 (= v2 + WALK-FORWARD: select on history only, test on the open season; and 26-27 first half -> second half)
RESEARCH v2 - SLIP STRATEGY REPLAY ON THE ONE-FORMULA STORE, WIDER GRID (2026-12-17; owner 11:07 Bogota: "you are not trying to kill
strategies, you are trying to find real positive ROI ... keep a high standard of reliability").
Adds to v1: every line type (PP regular/goblin/demon with factor = mult x 0.56; UD regular / higher_payout / lower_payout with modifier = mult x 0.56),
ranks by the board's own estimates (hit_rate_est, roi_floor, roi, score_roi, hit_prob), a floor on hit_rate_est, a positive-ROI gate on roi_floor
(the owner's "positive-ROI legs are what we look for"), game caps 1 and 3 (correlated same-game legs are paid as independent - research finding),
and a SOFT selection rule: mean > 0 in 2024-25, 2025-26 AND the open 2026-27 (>= 40/40/20 slip-days), ranked by the weakest period.
Env: DATABASE_URL, APP (PP|UD), MINA (40), MINC (20).
"""
import os, sys, time, math
from collections import defaultdict
import numpy as np
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
APP = (os.environ.get("APP") or "PP").upper()
MINA = int(os.environ.get("MINA") or 40); MINC = int(os.environ.get("MINC") or 20)
BK = {"PP": "prizepicks", "UD": "underdog", "SL": "sleeper", "FL": "fliff"}[APP]
if APP == "PP":
    import build_slip_engine as SE
    STRUCTS = [(n, "power") for n in range(2, 7)] + [(n, "flex") for n in range(3, 7)]
    REG = ("regular",); ALTT = ("goblin", "demon")
elif APP in ("SL", "FL"):
    REG = ("regular",); ALTT = ()
    STRUCTS = [(n, "max") for n in range(2, 7)] + ([(n, "flex") for n in range(3, 7)] if APP == "SL" else [])
    if APP == "SL":
        import sleeper_live_slip_engine as SLE
    PR = {}
else:
    import ud_live_slip_engine as UDL
    STRUCTS = [(n, "standard") for n in range(2, 9)] + [(n, "flex") for n in range(3, 9)]
    REG = ("regular",); ALTT = ("higher_payout", "lower_payout")
MAXSZ = max(n for n, _ in STRUCTS)
GRP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes", "pra": "combos", "pts_reb": "combos",
       "pts_ast": "combos", "reb_ast": "combos", "steals": "lowvol", "blocks": "lowvol", "turnovers": "lowvol", "stocks": "lowvol"}
PROPSETS = {"all": None, "points": {"points"}, "rebounds": {"rebounds"}, "assists": {"assists"}, "threes": {"threes"}, "combos": {"combos"},
            "noast": {"points", "rebounds", "threes", "combos", "lowvol"}, "core": {"points", "rebounds", "assists", "threes", "combos"}}
SIDES = {"O": ("Over",), "U": ("Under",), "B": ("Over", "Under")}
POOLS = {"R": REG, "ALT": ALTT, "ALL": REG + ALTT} if ALTT else {"R": REG}
RANKS = ("p", "est", "rf", "roi", "score")
ESTF = (0.0, 0.58, 0.62)
GATE = (None, 0.0, 0.05)
GCAPS = (1, 3)


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def load(conn):
    cur = conn.execute("""
      SELECT r.game_date, r.player_id::text, r.prop, r.side, r.line_type, r.hit_prob::float, r.hit_rate_est::float, r.roi::float, r.roi_floor::float,
             r.score_roi::float, r.mult::float, t.won, g.game_id, g.team_id
      FROM nba_score.board_roi r
      LEFT JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
      LEFT JOIN LATERAL (SELECT game_id, team_id FROM nba_stats.player_game_log g WHERE g.game_date=r.game_date AND g.nba_player_id::text=r.player_id::text LIMIT 1) g ON true
      WHERE r.app=%s AND r.hit_prob IS NOT NULL AND r.mult IS NOT NULL AND r.prop = ANY(%s)
        AND r.line_type = ANY(%s) AND (r.line_type='regular' OR r.roi_floor > -0.25)""", (BK, list(GRP), list(REG + ALTT)))
    days = defaultdict(list)
    for d, pid, prop, side, lt, p, est, roi, rf, sc, mu, won, gid, tid in cur.fetchall():
        if gid is None:
            continue
        days[d].append(dict(pid=pid, grp=GRP[prop], side=side, lt=lt, alt=lt not in REG, p=p, est=est if est is not None else p,
                            roi=roi if roi is not None else -9, rf=rf if rf is not None else -9, score=sc if sc is not None else -9,
                            f=mu if APP in ("SL", "FL") else ((mu * 0.56) if lt not in REG else 1.0), hit=None if won is None else int(won), gid=gid, team=tid))
    return days


def pay(slip, st):
    live = [l for l in slip if l["hit"] is not None]
    k = len(live)
    if k < 2:
        return 1.0
    h = sum(l["hit"] for l in live)
    alt = any(l["alt"] for l in live)
    fp = math.prod(l["f"] for l in live)
    if APP == "SL":
        v = SLE.payout([{"hit": l["hit"], "factor": l["f"], "team": l["team"]} for l in live], st, PR["pr"])
        return float(v)
    if APP == "FL":
        if not all(l["hit"] for l in live):
            return 0.0
        return float(int(math.prod(l["f"] for l in live) * 100 + 1e-6) / 100.0)
    if APP == "PP":
        return float(SE.pp_payout(k, h, st, fp, alt, False))
    v = UDL.payout(st, [{"hit": l["hit"], "factor": l["f"]} for l in live])
    return 1.0 if v is None else float(v)


def combos():
    return [(pool, side, ps, rk, ef, gt, gc, sk) for pool in POOLS for side in SIDES for ps in PROPSETS for rk in RANKS for ef in ESTF
            for gt in GATE for gc in GCAPS for sk in (0, 1)]


KF = {"p": lambda l: -l["p"], "est": lambda l: -l["est"], "rf": lambda l: -l["rf"], "roi": lambda l: -l["roi"], "score": lambda l: -l["score"]}


def day_row(legs, cb):
    out = np.full(len(cb) * len(STRUCTS), np.nan, np.float32)
    cache = {}
    for ci, (pool, side, ps, rk, ef, gt, gc, sk) in enumerate(cb):
        key = (pool, side, ps, rk)
        if key not in cache:
            ps_ = PROPSETS[ps]
            base = [l for l in legs if l["lt"] in POOLS[pool] and l["side"] in SIDES[side] and (ps_ is None or l["grp"] in ps_)]
            cache[key] = sorted(base, key=KF[rk])
        cand = [l for l in cache[key] if l["est"] >= ef and (gt is None or l["rf"] >= gt)][sk:]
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
    dd = float(np.max(np.maximum.accumulate(c) - c)); neg = int((x < 0).sum()); run = best = 0
    for v in x:
        run = run + 1 if v < 0 else 0; best = max(best, run)
    return dd, neg, best


def nm(c, n, st):
    pool, side, ps, rk, ef, gt, gc, sk = c
    return f"{pool}-{dict(O='More', U='Less', B='both')[side]}-{ps}-{rk}-e{ef:.2f}-g{'x' if gt is None else gt}-c{gc}{'-s1' if sk else ''} {n}{st[0].upper()}"


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    if APP == "SL":
        PR["pr"] = SLE.pricing(conn)
    days = load(conn); ds = sorted(days)
    log(f"{APP}: {len(ds)} slates, {sum(len(v) for v in days.values()):,} legs")
    cb = combos(); log(f"{len(cb):,} combos x {len(STRUCTS)} structures = {len(cb) * len(STRUCTS):,}")
    cols, seas = [], []
    for i, d in enumerate(ds):
        if len(days[d]) < 6:
            continue
        cols.append(day_row(days[d], cb)); seas.append(season_of(d))
        if i % 25 == 0:
            log(f"slate {i + 1}/{len(ds)} {d}")
    P = np.stack(cols, 1); seas = np.array(seas)
    A, B, C = seas == "2024-25", seas == "2025-26", seas == "2026-27"
    print(f"\nperiods: 2024-25 {int(A.sum())} slates | 2025-26 {int(B.sum())} | 2026-27 {int(C.sum())}")
    for j, (n, st) in enumerate(STRUCTS):
        X = P[np.arange(j, P.shape[0], len(STRUCTS))]
        na, ma, la = lbs(X[:, A]); nb, mb, lb = lbs(X[:, B]); nc, mc, lc = lbs(X[:, C])
        ok = (na >= MINA) & (nb >= MINA) & (nc >= MINC) & (ma > 0) & (mb > 0) & (mc > 0)
        idx = np.where(ok)[0]
        idx = idx[np.argsort(-np.minimum(np.minimum(ma[idx], mb[idx]), mc[idx]))][:8]
        print(f"\n== {n}{st[0].upper()}: {int(ok.sum())} positive in all three periods (of {X.shape[0]:,}); with lower bound>0 in both history seasons: {int(((la>0)&(lb>0)&ok).sum())}")
        for i in idx:
            x = X[i]; dd, neg, run = risk(x[C]); dda = risk(x[A | B])[0]
            print(f"  {nm(cb[i], n, st):<52} 24-25 {100*ma[i]:+.0f}% ({int(na[i])}d) | 25-26 {100*mb[i]:+.0f}% ({int(nb[i])}d) | 26-27 {100*mc[i]:+.0f}% ({int(nc[i])}d, lb {100*lc[i]:+.0f}%) | "
                  f"26-27 neg {neg} run {run} dd {dd:.1f}u | hist dd {dda:.1f}u")

    # ---- WALK-FORWARD (selection-bias check): pick on history, judge on what the pick never saw ----
    dates = [d for d in ds if len(days[d]) >= 6]
    dd_ = np.array(dates)
    c_idx = np.where(C)[0]
    half = len(c_idx) // 2
    C1 = np.zeros(len(seas), bool); C2 = np.zeros(len(seas), bool)
    C1[c_idx[:half]] = True; C2[c_idx[half:]] = True
    print(f"\n#### WALK-FORWARD: 26-27 first half {int(C1.sum())}d ({dates[c_idx[0]]}..{dates[c_idx[half-1]]}) | second half {int(C2.sum())}d ({dates[c_idx[half]]}..{dates[c_idx[-1]]})")
    for j, (n, st) in enumerate(STRUCTS):
        X = P[np.arange(j, P.shape[0], len(STRUCTS))]
        na, ma, la = lbs(X[:, A]); nb, mb, lb = lbs(X[:, B]); nh, mh, lh = lbs(X[:, A | B])
        n1, m1, l1 = lbs(X[:, C1]); n2, m2, l2 = lbs(X[:, C2]); nc, mc, lc = lbs(X[:, C])
        for tag, ok, sel, tst, tn, lab in (
            ("HIST->26-27", (na >= MINA) & (nb >= MINA) & (nc >= MINC), np.minimum(ma, mb), mc, nc, "26-27"),
            ("26-27 H1->H2", (n1 >= 12) & (n2 >= 12), m1, m2, n2, "H2")):
            idx = np.where(ok)[0]
            if not len(idx):
                continue
            # rank correlation selection-period vs test-period over ALL eligible combos
            a_, b_ = sel[idx], tst[idx]
            ra = np.argsort(np.argsort(a_)); rb = np.argsort(np.argsort(b_))
            rho = float(np.corrcoef(ra, rb)[0, 1]) if len(idx) > 3 else float("nan")
            top = idx[np.argsort(-sel[idx])][:25]
            pos = int((tst[top] > 0).sum())
            print(f"== {n}{st[0].upper()} {tag}: eligible {len(idx):,} | rank corr {rho:+.2f} | top25 by selection: {pos}/25 positive in {lab}, median {100*float(np.median(tst[top])):+.0f}%, mean {100*float(np.mean(tst[top])):+.0f}%")
            for i in top[:3]:
                print(f"    {nm(cb[i], n, st):<50} select {100*sel[i]:+.0f}% -> {lab} {100*tst[i]:+.0f}% ({int(tn[i])}d)")
    np.savez_compressed(f"/tmp/slips3_{APP}.npz", P=P, seas=seas)
    log("done")


if __name__ == "__main__":
    main()

