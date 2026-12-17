#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - THE DOCUMENTED SLIP SYSTEM REPLAYED ON THE ONE-FORMULA STORE (2026-12-17; owner 12:10 / 12:12 Bogota: "you are definitely
not granulating enough and varying composition enough ... research the slip building documentation, we already covered this").
What the documentation (NBA_HONEST_REBUILD.md passes 1-29, NBA_SLIP_BUILDING_STRATEGY.md) proves and v1-v5 of this phase left out:
  * the POOL is regular single-stat UNDERS (points rebounds assists threes steals blocks turnovers), one leg a player, gcap legs a game;
  * the RANK is the blend of model chance + sportsbook consensus chance at the exact line + price (honest_live_slip_engine.WEIGHTS), beside
    model-only, book-only, average, geometric mean, certified hit rate, score;
  * pools: no assists, rebounds, lines under 10, home, bench, in form, back-to-back / rested, trailing last-10 under share >= 60%;
  * composition: gcap 1/2, different props, skip the top-k, slip sizes 2-8, Standard/Power/Flex;
  * slip layers: spread skip (> 8 / > 7), rest skip (PP >= 2.8, UD >= 3.6);
  * the luck yardstick: random rankers run through the SAME grid (placebo) so a result is judged against what chance produces;
  * voided / DNP legs stay in the pool (pick-time honest; a void drops the slip a size, < 2 live legs refunds).
Model chance = board_roi.hit_prob of the Under (the one-formula store), sportsbook chance = market_consensus 'window' (Under = 1 - p_over_mean),
price = the app's break-even in the blend. One slip per cell per slate (the documented 'one slip a slate' unit). Real PP / UD payout tables.
Part A: NAMED menu codes replayed (live-set composition, spread / rest skips, player cap / overlap). Part B: the grid, judged the documented way
(all three seasons, Nov 8+, without the 5 best days, against the random-ranker placebo, walk-forward).
Env: DATABASE_URL, APP (PP|UD), MINA (40), MINC (20).
"""
import os, sys, time, math, random
from collections import defaultdict
import numpy as np
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
APP = (os.environ.get("APP") or "UD").upper()
MINA = int(os.environ.get("MINA") or 40); MINC = int(os.environ.get("MINC") or 20)
BK = {"PP": "prizepicks", "UD": "underdog"}[APP]
if APP == "PP":
    import build_slip_engine as SE
    STRUCTS = [(n, "power") for n in range(2, 7)] + [(n, "flex") for n in range(3, 7)]
else:
    import ud_live_slip_engine as UDL
    STRUCTS = [(n, "standard") for n in range(2, 9)] + [(n, "flex") for n in range(3, 9)]
MAXSZ = max(n for n, _ in STRUCTS)
SINGLE = ("points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers")
GL = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "steals": "stl", "blocks": "blk", "turnovers": "tov"}
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_steals": "steals",
      "player_blocks": "blocks", "player_turnovers": "turnovers"}
WEIGHTS = {"underdog": [-0.174, 0.093, -0.148, 0.298, -0.054, 0.666, 0.085], "prizepicks": [-0.178, 0.105, -0.020, 0.205, -0.026, 0.923, 0.071]}
BE = {"underdog": 1 / 1.8708, "prizepicks": 0.542}
TEAM_NAME = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
             "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
             "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies", "MIA": "Miami Heat", "MIL": "Milwaukee Bucks",
             "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic",
             "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
             "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"}
SPREAD_CUTS = (None, 8.0, 7.0)
REST_CUT = {"PP": 2.8, "UD": 3.6}[APP]
REST_CUTS = (None, REST_CUT)
LAYERS = [(s, r) for s in SPREAD_CUTS for r in REST_CUTS]
NOV8 = None


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def load(conn):
    import datetime as dt
    rows = conn.execute("""
      SELECT r.game_date, r.player_id::text, r.prop, r.line::float8, r.hit_prob::float8, r.hit_rate_est::float8, r.roi_floor::float8, r.score_roi::float8, t.won
      FROM nba_score.board_roi r
      LEFT JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
      WHERE r.app=%s AND r.side='Under' AND r.line_type='regular' AND r.prop = ANY(%s) AND r.hit_prob IS NOT NULL""", (BK, list(SINGLE))).fetchall()
    log(f"board legs {len(rows):,}")
    pb = {}
    for d, pid, mk, ln, p in conn.execute("""
      SELECT mc.game_date, pm.player_id::text, mc.market_key, round(mc.line::numeric, 2)::float8, 1 - mc.p_over_mean::float8
      FROM nba_market.market_consensus mc JOIN nba_ref.player_name_map pm ON pm.norm_name = nba_ref.norm_name(mc.player)
      WHERE mc.snapshot_label = 'window' AND mc.p_over_mean IS NOT NULL AND mc.market_key = ANY(%s) AND mc.game_date >= '2024-10-01'""", (list(MK),)).fetchall():
        pb[(d, pid, MK[mk], ln)] = p
    log(f"book chances {len(pb):,}")
    pids = sorted({r[1] for r in rows})
    gl = defaultdict(list)
    for r in conn.execute("""SELECT nba_player_id::text, game_date, game_id, team_id, matchup, min::float8, pts::float8, reb::float8, ast::float8, fg3m::float8, stl::float8, blk::float8, tov::float8
                             FROM nba_stats.player_game_log WHERE nba_player_id::text = ANY(%s) AND game_date >= '2024-08-01' ORDER BY 1, 2""", (pids,)).fetchall():
        gl[r[0]].append(r[1:])
    log(f"game logs {sum(len(v) for v in gl.values()):,} rows")
    sp = {}
    for d, ht, v in conn.execute("""WITH l AS (SELECT game_date, home_team, max(snapshot_ts) ts FROM nba_market.game_lines_snapshots
                                              WHERE market='spreads' AND lower(outcome)=lower(home_team) GROUP BY 1,2)
                                    SELECT s.game_date, s.home_team, percentile_cont(0.5) WITHIN GROUP (ORDER BY s.point)::float8
                                    FROM nba_market.game_lines_snapshots s JOIN l ON s.game_date=l.game_date AND s.home_team=l.home_team AND s.snapshot_ts=l.ts
                                    WHERE s.market='spreads' AND lower(s.outcome)=lower(s.home_team) GROUP BY 1,2""").fetchall():
        sp[(d, ht)] = abs(float(v))
    log(f"spreads {len(sp):,}")
    inv = {v: k for k, v in TEAM_NAME.items()}
    w = WEIGHTS[BK]
    days = defaultdict(list)
    import bisect
    keys = {p: [g[0] for g in v] for p, v in gl.items()}
    for d, pid, prop, ln, ph, est, rf, sc, won in rows:
        g = gl.get(pid)
        if not g:
            continue
        i = bisect.bisect_left(keys[pid], d)       # games strictly before d are g[:i]
        played = i < len(g) and g[i][0] == d
        prev = g[:i]
        if not prev:
            continue
        last = prev[-1]
        rest = min((d - last[0]).days, 7)
        gid = g[i][1] if played else f"{d}:{last[2]}"
        team = g[i][2] if played else last[2]
        mt = g[i][3] if played else None
        home = bool(mt and "vs." in mt)
        spr = None
        if mt:
            toks = mt.replace("vs.", "@x").split()
            try:
                htri = toks[0] if "vs." in mt else mt.split()[-1]
                spr = sp.get((d, TEAM_NAME.get(htri)))
            except Exception:
                spr = None
        col = 4 + list(GL).index(prop) + 1       # index into tuple (date,gid,team,matchup,min,pts,...)
        stat_i = 5 + list(GL).index(prop)
        same = [x for x in prev if season_of(x[0]) == season_of(d)]
        sv = [x[stat_i] for x in same if x[stat_i] is not None]
        l5 = [x[stat_i] for x in same[-5:] if x[stat_i] is not None]
        hot = None
        if sv and len(l5) >= 3:
            sa = sum(sv) / len(sv); hot = (sum(l5) / len(l5) - sa) / max(1.0, sa)
        t10 = [x for x in prev if x[4] is not None and x[4] > 0][-10:]
        us10 = None; am = None
        if len(t10) == 10:
            us10 = sum(1 for x in t10 if x[stat_i] is not None and x[stat_i] < ln) / 10.0
            am = sum(x[4] for x in t10) / 10.0
        pbv = pb.get((d, pid, prop, round(ln, 2)))
        z = w[0] + w[1] * lg(ph) + w[3] * lg(pbv if pbv is not None else .5) + w[4] * (pbv is None) + w[5] * lg(BE[BK]) + w[6]
        blend = 1 / (1 + math.exp(-z))
        days[d].append(dict(pid=pid, prop=prop, line=ln, ph=ph, pb=pbv, est=est if est is not None else ph, rf=rf if rf is not None else -9, score=sc if sc is not None else -9,
                            blend=blend, avg=(blend + ph) / 2, geo=math.sqrt(ph * pbv) if pbv else None, gid=gid, team=team, home=home, spread=spr, rest=rest, hot=hot,
                            us10=us10, am=am, hit=None if won is None else int(won),
                            rnd1=random.Random(hash((d, pid, prop, 1)) & 0xffffffff).random(), rnd2=random.Random(hash((d, pid, prop, 2)) & 0xffffffff).random()))
    return days


def pay(slip, st):
    live = [l for l in slip if l["hit"] is not None]
    k = len(live)
    if k < 2:
        return 1.0
    h = sum(l["hit"] for l in live)
    if APP == "PP":
        return float(SE.pp_payout(k, h, st, 1.0, False, False))
    v = UDL.payout(st, [{"hit": l["hit"], "factor": 1.0} for l in live])
    return 1.0 if v is None else float(v)


def pick(rows, k, gcap=1, dp=False, skip=0, bad=()):
    out, pl, gm, pr = [], set(), defaultdict(int), set()
    n_skip = skip
    for l in rows:
        if l["pid"] in pl or l["pid"] in bad or gm[l["gid"]] >= gcap or (dp and l["prop"] in pr):
            continue
        if n_skip > 0:
            n_skip -= 1; pl.add(l["pid"]); gm[l["gid"]] += 1; pr.add(l["prop"])
            continue
        out.append(l); pl.add(l["pid"]); gm[l["gid"]] += 1; pr.add(l["prop"])
        if len(out) == k:
            return out
    return None if len(out) < k else out


# ------------------------------------------------------------------ pools and ranks
POOLS = {
    "all": lambda l: True, "noast": lambda l: l["prop"] != "assists", "reb": lambda l: l["prop"] == "rebounds", "pts": lambda l: l["prop"] == "points",
    "thr": lambda l: l["prop"] == "threes_made", "def": lambda l: l["prop"] in ("steals", "blocks", "turnovers"), "lt10": lambda l: l["line"] < 10,
    "lt10na": lambda l: l["line"] < 10 and l["prop"] != "assists", "home": lambda l: l["home"], "homena": lambda l: l["home"] and l["prop"] != "assists",
    "bench": lambda l: l["am"] is not None and l["am"] < 22, "starter": lambda l: l["am"] is not None and l["am"] >= 28,
    "us10": lambda l: l["us10"] is not None and l["us10"] >= .6, "us10na": lambda l: l["us10"] is not None and l["us10"] >= .6 and l["prop"] != "assists",
    "hot": lambda l: l["hot"] is not None and l["hot"] >= .10, "b2b": lambda l: l["rest"] == 1, "rest2": lambda l: l["rest"] >= 2,
}
RANKS = {"blend": lambda l: -l["blend"], "ph": lambda l: -l["ph"], "pb": lambda l: -(l["pb"] if l["pb"] is not None else -1), "avg": lambda l: -l["avg"],
         "geo": lambda l: -(l["geo"] if l["geo"] is not None else -1), "est": lambda l: -l["est"], "rf": lambda l: -l["rf"], "score": lambda l: -l["score"],
         "rnd1": lambda l: -l["rnd1"], "rnd2": lambda l: -l["rnd2"]}
HALFS = (False, True) if APP == "PP" else (False,)


def cells():
    return [(rk, pl, hf, gc, dp, sk) for rk in RANKS for pl in POOLS for hf in HALFS for gc in (1, 2) for dp in (False, True) for sk in (0, 1)]


def cname(c, n, st):
    rk, pl, hf, gc, dp, sk = c
    return f"{rk}-{pl}{'-half' if hf else ''}-g{gc}{'-dp' if dp else ''}{'-s1' if sk else ''} {n}{st[0].upper()}"


def day_grid(legs, cb):
    """-> array [cell, struct, layer]"""
    nS, nL = len(STRUCTS), len(LAYERS)
    out = np.full((len(cb), nS, nL), np.nan, np.float32)
    cache = {}
    for ci, (rk, pl, hf, gc, dp, sk) in enumerate(cb):
        key = (rk, pl, hf)
        if key not in cache:
            f = POOLS[pl]
            base = [l for l in legs if f(l) and (not hf or abs(l["line"] % 1) > 1e-9) and (rk not in ("pb", "geo") or l["pb"] is not None)]
            cache[key] = sorted(base, key=RANKS[rk])
        # one line a player and prop: best by the rank (documented)
        seen, cand = set(), []
        for l in cache[key]:
            k_ = (l["pid"], l["prop"])
            if k_ in seen:
                continue
            seen.add(k_); cand.append(l)
        pk = pick(cand, MAXSZ, gcap=gc, dp=dp, skip=sk)
        if pk is None:        # shorter lists still serve smaller sizes
            pk = []
            for n in range(MAXSZ - 1, 1, -1):
                pk = pick(cand, n, gcap=gc, dp=dp, skip=sk)
                if pk is not None:
                    break
            pk = pk or []
        for j, (n, st) in enumerate(STRUCTS):
            if len(pk) < n:
                continue
            s = pk[:n]
            # the first n of the MAXSZ list equal the list built for n only when the picking is greedy - it is
            v = pay(s, st) - 1.0
            sps = [l["spread"] for l in s if l["spread"] is not None]
            rs = [l["rest"] for l in s]
            asp = sum(sps) / len(sps) if sps else None; ars = sum(rs) / len(rs)
            for li, (sc, rc) in enumerate(LAYERS):
                if sc is not None and asp is not None and asp > sc:
                    continue
                if rc is not None and ars >= rc:
                    continue
                out[ci, j, li] = v
    return out


def risk(x):
    x = x[~np.isnan(x)]
    if not len(x):
        return 0.0, 0, 0
    c = np.concatenate([[0], np.cumsum(x)])
    dd = float(np.max(np.maximum.accumulate(c) - c)); neg = int((x < 0).sum()); run = best = 0
    for v in x:
        run = run + 1 if v < 0 else 0; best = max(best, run)
    return dd, neg, best


def stats(X):
    """X [cells, days] -> n, mean"""
    V = ~np.isnan(X); n = V.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mu = np.nansum(X, 1) / n
    return n, mu


def wo5(X):
    """mean ROI per cell without its 5 best days (as units / days)"""
    out = np.full(X.shape[0], np.nan)
    for i in range(X.shape[0]):
        x = X[i][~np.isnan(X[i])]
        if len(x) > 10:
            out[i] = np.sort(x)[:-5].mean()
    return out


# ------------------------------------------------------------------ part A: named codes
def named(days, ds):
    """live-set replay by name: standalone ROI per code, then the live-set composition (spread / rest skips, PP player cap 2, UD overlap 1)"""
    def byrank(L, key):
        L = sorted(L, key=key); seen = set(); o = []
        for l in L:
            if (l["pid"], l["prop"]) in seen:
                continue
            seen.add((l["pid"], l["prop"])); o.append(l)
        return o
    half = lambda L: [l for l in L if abs(l["line"] % 1) > 1e-9] if APP == "PP" else L
    avgk = lambda l: -l["avg"]
    codes = {}
    if APP == "UD":
        codes = {
            "U1 top2 blend 2S": (2, "standard", lambda L: byrank(L, RANKS["blend"]), {}),
            "U2 top2 model 2S": (2, "standard", lambda L: byrank(L, RANKS["ph"]), {}),
            "U4 top2 reb 2S": (2, "standard", lambda L: byrank([l for l in L if l["prop"] == "rebounds"], RANKS["blend"]), {}),
            "U5 top2 home 2S": (2, "standard", lambda L: byrank([l for l in L if l["home"]], RANKS["blend"]), {}),
            "U6 top3 reb 3S": (3, "standard", lambda L: byrank([l for l in L if l["prop"] == "rebounds"], RANKS["blend"]), {}),
            "U7 top4 reb 4F": (4, "flex", lambda L: byrank([l for l in L if l["prop"] == "rebounds"], RANKS["blend"]), {}),
            "U8 top4 noast g2 4F": (4, "flex", lambda L: byrank([l for l in L if l["prop"] != "assists"], RANKS["blend"]), dict(gcap=2)),
            "U9 top3 noast g2 3S": (3, "standard", lambda L: byrank([l for l in L if l["prop"] != "assists"], RANKS["blend"]), dict(gcap=2)),
            "U10 top3 blend g2 3S": (3, "standard", lambda L: byrank(L, RANKS["blend"]), dict(gcap=2)),
            "U11 top3 book hot 3S": (3, "standard", lambda L: byrank([l for l in L if l["pb"] is not None and l["hot"] is not None and l["hot"] >= .10], RANKS["pb"]), {}),
            "U12 top3 certified rate 3S": (3, "standard", lambda L: byrank(L, RANKS["est"]), {}),
            "U20 top4 avg noast us10 4F": (4, "flex", lambda L: byrank([l for l in L if l["prop"] != "assists" and l["us10"] is not None and l["us10"] >= .6], avgk), {}),
            "U21 top3 model 3F": (3, "flex", lambda L: byrank(L, RANKS["ph"]), {}),
            "U22 top4 model g2 4F": (4, "flex", lambda L: byrank(L, RANKS["ph"]), dict(gcap=2)),
        }
        daily = ["U9 top3 noast g2 3S", "U11 top3 book hot 3S", "U12 top3 certified rate 3S"]; fb = ["U2 top2 model 2S", "U1 top2 blend 2S"]; target = 2
    else:
        codes = {
            "P1 5F lt10 noast": (5, "flex", lambda L: byrank(half([l for l in L if l["line"] < 10 and l["prop"] != "assists"]), RANKS["blend"]), {}),
            "P2 5F lt10": (5, "flex", lambda L: byrank(half([l for l in L if l["line"] < 10]), RANKS["blend"]), {}),
            "P3 5F top5": (5, "flex", lambda L: byrank(half(L), RANKS["blend"]), {}),
            "P4 5F avg": (5, "flex", lambda L: byrank(half(L), avgk), {}),
            "P5 6F avg": (6, "flex", lambda L: byrank(half(L), avgk), {}),
            "P6 6F diffprop": (6, "flex", lambda L: byrank(half(L), RANKS["blend"]), dict(dp=True)),
            "P7 6F bench": (6, "flex", lambda L: byrank(half([l for l in L if l["am"] is not None and l["am"] < 22]), RANKS["blend"]), {}),
            "P9 4F top4": (4, "flex", lambda L: byrank(half(L), RANKS["blend"]), {}),
            "P10 3P top3": (3, "power", lambda L: byrank(half(L), RANKS["blend"]), {}),
            "P11 5F b2b score g2": (5, "flex", lambda L: byrank(half([l for l in L if l["rest"] == 1]), RANKS["score"]), dict(gcap=2)),
            "P21 5F reb geo": (5, "flex", lambda L: byrank(half([l for l in L if l["prop"] == "rebounds" and l["pb"] is not None]), RANKS["geo"]), {}),
            "P22 6F reb geo": (6, "flex", lambda L: byrank(half([l for l in L if l["prop"] == "rebounds" and l["pb"] is not None]), RANKS["geo"]), {}),
        }
        daily = ["P1 5F lt10 noast", "P3 5F top5", "P4 5F avg", "P10 3P top3", "P11 5F b2b score g2"]; fb = ["P9 4F top4"]; target = 4
    per = {c: [] for c in codes}      # (date, profit)
    live_set = []                      # (date, profit) with composition
    for d in ds:
        L = days[d]
        if len(L) < 6:
            continue
        built = {}
        for c, (k, st, fn, kw) in codes.items():
            cand = fn(L)
            s = pick(cand, k, **kw)
            built[c] = (k, st, s, cand, kw)
            per[c].append((d, None if s is None else pay(s, st) - 1.0))
        # live-set composition
        plan = []
        for c in daily + (fb if False else []):
            k, st, s, cand, kw = built.get(c, (0, 0, None, None, None)) if c in built else (0, 0, None, None, None)
            if s is not None:
                plan.append([c, k, st, s, cand, kw])
        if len(plan) < target:
            for c in fb:
                if c in built and built[c][2] is not None:
                    k, st, s, cand, kw = built[c]
                    if all(frozenset((x["pid"], x["prop"]) for x in s) != frozenset((x["pid"], x["prop"]) for x in p[3]) for p in plan):
                        plan.append([c, k, st, s, cand, kw])
                if len(plan) >= target:
                    break
        kept = []
        used = defaultdict(int)
        for c, k, st, s, cand, kw in plan:
            sps = [l["spread"] for l in s if l["spread"] is not None]
            if APP == "PP" and sps and sum(sps) / len(sps) > 8.0:
                continue
            if sum(l["rest"] for l in s) / len(s) >= REST_CUT:
                continue
            if APP == "PP":
                bad = {p for p, n_ in used.items() if n_ >= 2}
                if {x["pid"] for x in s} & bad:
                    s = pick(cand, k, bad=bad, **kw)
                    if s is None:
                        continue
                for x in s:
                    used[x["pid"]] += 1
            else:
                ps = {x["pid"] for x in s}
                if kept and max(len(ps & {x["pid"] for x in t[3]}) for t in kept) >= 2:
                    continue
            kept.append((c, k, st, s))
        live_set.append((d, sum(pay(s, st) - 1.0 for c, k, st, s in kept), len(kept)))
    return per, live_set


def fmt_period(v, ds_):
    return v


def report_named(per, live_set):
    periods = (("24-25", lambda d: season_of(d) == "2024-25"), ("25-26", lambda d: season_of(d) == "2025-26"), ("26-27", lambda d: season_of(d) == "2026-27"),
               ("Nov8+", lambda d: d.isoformat() >= "2026-11-08"))
    print("\n#### PART A - NAMED CODES on the one-formula store (one slip a slate each; ROI per period, 'days' = slates with a slip; w/o5 = ROI without 5 best days, pooled)")
    print(f"{'code':<30} " + " | ".join(f"{p:>14}" for p, _ in periods) + " | all: slips w/o5  negdays run   dd(u)  units")
    for c, v in per.items():
        row = []
        for p, f in periods:
            x = np.array([y for d, y in v if y is not None and f(d)])
            row.append(f"{100*x.mean():+5.0f}% ({len(x):3d}d)" if len(x) else "      -       ")
        xa = np.array([y for d, y in v if y is not None])
        if len(xa) < 5:
            print(f"{c:<30} " + " | ".join(row)); continue
        dd, neg, run = risk(xa)
        w5 = np.sort(xa)[:-5].mean() * 100
        print(f"{c:<30} " + " | ".join(row) + f" | {len(xa):4d} {w5:+5.0f}%  {neg:4d} {run:4d} {dd:6.1f} {xa.sum():+7.1f}")
    print("\nLIVE-SET COMPOSITION (daily codes + fallback to target, spread/rest skips, PP player cap 2 / UD overlap < 2), $1 a slip:")
    for p, f in periods:
        x = np.array([y for d, y, n in live_set if f(d)]); n_ = sum(n for d, y, n in live_set if f(d)); dys = [d for d, y, n in live_set if f(d)]
        if not len(x):
            continue
        dd, neg, run = risk(x)
        print(f"  {p}: {len(dys)} slates, {n_} slips ({n_/max(1,len(dys)):.1f}/day), units {x.sum():+.1f}, ROI {100*x.sum()/max(1,n_):+.0f}%, losing days {int((x<0).sum())}, longest losing run {run}, max DD {dd:.1f}u")


# ------------------------------------------------------------------ part B
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    days = load(conn); ds = sorted(days)
    log(f"{APP}: {len(ds)} slates, {sum(len(v) for v in days.values()):,} legs; pb coverage {sum(1 for d in ds for l in days[d] if l['pb'] is not None)/max(1,sum(len(v) for v in days.values())):.0%}")
    per, live_set = named(days, ds)
    report_named(per, live_set)
    log("part A done")
    cb = cells(); log(f"{len(cb):,} cells x {len(STRUCTS)} structures x {len(LAYERS)} layers")
    cols, dts = [], []
    for i, d in enumerate(ds):
        if len(days[d]) < 6:
            continue
        cols.append(day_grid(days[d], cb)); dts.append(d)
        if i % 25 == 0:
            log(f"slate {i + 1}/{len(ds)} {d}")
    G = np.stack(cols, -1)            # [cell, struct, layer, day]
    seas = np.array([season_of(d) for d in dts]); N8 = np.array([d.isoformat() >= "2026-11-08" for d in dts])
    A, B, C = seas == "2024-25", seas == "2025-26", seas == "2026-27"
    c_idx = np.where(C & ~N8)[0]
    pre = C & ~N8
    print(f"\n#### PART B - GRID. slates: 24-25 {int(A.sum())} | 25-26 {int(B.sum())} | 26-27 {int(C.sum())} (Nov8+ {int(N8.sum())}); {len(cb)} cells x {len(LAYERS)} layers per structure; layers = (spread skip, rest skip)")
    rnd = np.array([c[0].startswith("rnd") for c in cb])
    for j, (n, st) in enumerate(STRUCTS):
        for li, (sc, rc) in enumerate(LAYERS):
            X = G[:, j, li, :]
            na, ma = stats(X[:, A]); nb, mb = stats(X[:, B]); nc, mc = stats(X[:, C]); nn, mn = stats(X[:, N8]); npre, mpre = stats(X[:, pre])
            useA = (APP != "UD")      # UD 24-25 has no true regular lines (reconstructed ladder): judged on 25-26, 26-27, Nov8+ only
            elig = ((na >= MINA) | (not useA)) & (nb >= MINA) & (nc >= MINC)
            rob = elig & ((ma > 0) | (not useA)) & (mb > 0) & (mc > 0) & (mn >= 0)
            ir, ig = rob & rnd, rob & ~rnd
            print(f"\n== {n}{st[0].upper()} layer spread>{sc} rest>={rc}: eligible {int(elig.sum())} (random-rank cells {int((elig&rnd).sum())}) | robust (+24-25,+25-26,+26-27,Nov8+>=0): real {int(ig.sum())} of {int((elig&~rnd).sum())} = {100*ig.sum()/max(1,(elig&~rnd).sum()):.1f}% vs RANDOM {int(ir.sum())} of {int((elig&rnd).sum())} = {100*ir.sum()/max(1,(elig&rnd).sum()):.1f}%")
            # walk-forward: select on 24-25 + 25-26 -> judge 26-27 and Nov 8+
            sel = np.minimum(ma, mb) if useA else mb; ok = elig & ~rnd
            if ok.sum() > 10:
                idx = np.where(ok)[0]; top = idx[np.argsort(-sel[idx])][:25]
                rho = float(np.corrcoef(np.argsort(np.argsort(sel[idx])), np.argsort(np.argsort(mc[idx])))[0, 1])
                rho8 = float(np.corrcoef(np.argsort(np.argsort(sel[idx])), np.argsort(np.argsort(np.nan_to_num(mn[idx]))))[0, 1])
                print(f"   walk-forward: top25 by weaker history season -> 26-27 {int((mc[top]>0).sum())}/25 positive (median {100*np.median(mc[top]):+.0f}%), Nov8+ {int((mn[top]>0).sum())}/25 (median {100*np.median(np.nan_to_num(mn[top])):+.0f}%); rank corr {rho:+.2f} / Nov8+ {rho8:+.2f}")
            if ig.sum():
                w5all = wo5(X)
                hv = np.where(ig & (w5all >= 0))[0]
                print(f"   HARVEST {n}{st[0].upper()} layer {li}: robust real {int(ig.sum())}; also positive without 5 best days {len(hv)}; list: " + "; ".join(f"{cname(cb[i], n, st)} [{100*mb[i]:+.0f}/{100*mc[i]:+.0f}/{100*mn[i]:+.0f} w5 {100*w5all[i]:+.0f}]" for i in hv[np.argsort(-np.minimum(mb[hv], mc[hv]))][:12]))
            if ig.sum() and li in (0, 1, 2, 3):
                idx = np.where(ig)[0]
                order = idx[np.argsort(-np.minimum(np.minimum(ma[idx] if useA else mb[idx], mb[idx]), mc[idx]))][:6]
                for i in order:
                    x = X[i]; dd, neg, run = risk(x[C]); w = wo5(X[i:i + 1])[0]
                    print(f"   {cname(cb[i], n, st):<42} 24-25 {100*ma[i]:+4.0f}% ({int(na[i])}d) | 25-26 {100*mb[i]:+4.0f}% ({int(nb[i])}d) | 26-27 {100*mc[i]:+4.0f}% ({int(nc[i])}d) | Nov8+ {100*mn[i]:+4.0f}% ({int(nn[i])}d) | w/o5 {100*w:+4.0f}% | 26-27 neg {neg} run {run} dd {dd:.1f}u")
    np.savez_compressed(f"/tmp/slips_elected_{APP}.npz", G=G, seas=seas)
    log("done")


if __name__ == "__main__":
    main()
