#!/usr/bin/env python3
"""X2 certified slip pricing: PrizePicks, Underdog, Sleeper, Fliff, Betr. Pure Python, no DB, no network.
Evidence, confirmation status and test results per rule: nba/research/X2_PRICING_CERT.md.

slip_payout(app, structure, legs, results, mode="conservative", opts=None) -> multiple of stake returned
  (0 = lost, 1.0 = refunded).
  legs: dicts {line_type: "standard"|"goblin"|"demon", mult, side: "more"|"less"|"over"|"under",
               game_id, team, player, kind: "fantasy"|"prediction", tier (Betr)}
        mult = PrizePicks leg factor | Underdog payout modifier (a prediction leg: its decimal price) |
               Sleeper side multiplier | Fliff decimal odds | ignored by Betr.
  results: per leg "hit" | "miss" | "void" (True / False / None also accepted). A push/tie is "void".
  structure: prizepicks power|flex; underdog standard|flex; sleeper max|flex; fliff max;
             betr perfect|dynamic ("power" and "flex" work everywhere as aliases).
  Raises NotAllowed (a ValueError) for a slip the app does not take as built, NotOffered for a structure it does not have
  (Fliff flex / superflex).
  Underdog team rules need leg["team"] AND leg["game_id"]; a same-game group with an unknown team counts as opposing teams.
  opts: ud4_one_miss (float); ud_sg_factor (float: flat same-game factor, 0.86 = the old v1 haircut);
        ud_same_team_2pick (True: price the same-team 2-pick "Prediction"); fliff_same_game (True: price same-game Fliff).
  mode "conservative" (backtests): wherever the rule is not proven, take the value that pays less.
  mode "central": the best measured estimate.
breakeven(app, structure, n=None, mult=None): per-leg hit rate for zero EV on independent regular legs
  ("power3", "flex5", or structure="flex", n=5).
"""
import itertools
import math
import re
import sys

E = 1e-6


class NotAllowed(ValueError):
    """the app does not take this slip as built (or its price is not mapped and no opts flag asked for a bound)."""


class NotOffered(NotAllowed):
    """the app has no such structure."""


def floor2(x):
    return math.floor(x * 100 + E) / 100


# ------------------------------------------------------------------ PrizePicks
PP_POWER = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}
PP_FLEX = {2: {2: 2.0, 1: 0.5}, 3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5},
           5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
PP_ALT_V3 = {3: (0.9868, 5.1492), 4: (1.0148, 9.5795), 5: (1.0348, 17.4639), 6: (1.0522, 32.5230)}
PP_ALT_CAP = 2000.0
# same-game all-standard, conservative mode only (most quotes pay the full table). 2, 3 and flex 4 are the lowest quoted;
# power 4-6 and flex 5-6 were never quoted below the full table and are MODELLED haircuts.
PP_SG_POWER = {2: 2.8, 3: 5.75, 4: 9.25, 5: 18.5, 6: 35.0}
PP_SG_FLEX = {2: {2: 1.8, 1: 0.5}, 3: {3: 3.0, 2: 0.75}, 4: {4: 5.0, 3: 1.25},
              5: {5: 9.0, 4: 1.75, 3: 0.4}, 6: {6: 22.5, 5: 1.75, 4: 0.4}}
PP_SG_ALT = {"conservative": 0.78, "central": 0.90}   # same game + goblin/demon: observed 6/6.66 .. 7/9
# flex_alt_tiers (PrizePicks quote lower envelope) thinned to knots that never exceed the source, max 10% below.
# key "n|misses", "factor_product:payout" points, linear in ln(factor product), clamped.
# "2|m": 2-pick Flex with a goblin/demon, lower envelope of 3,374 PrizePicks quotes.
_KNOTS = {"2|0": "0.422:1.1 0.443:1.1 0.464:1.2 0.467:1.2 0.513:1.3 0.537:1.3 0.537:1.4 0.591:1.4 0.591:1.5 0.644:1.5 0.644:1.6 0.667:1.6 0.667:1.7 1.05:1.7 1.05:2.2 1.167:2.2 1.167:2.4 1.278:2.4 1.319:2.6 1.425:2.6 1.444:2.8 1.445:2.8 1.45:3 2.39:3 2.4:3.8 2.833:3.8 2.833:4 3.346:4 3.386:4.5 4.258:4.5 4.325:5 4.329:6 5.014:6 5.014:7 5.86:7 5.86:8 6.723:8 6.723:9 7.338:9 8.404:11 8.962:11 9.577:13 13.667:13 14.626:15 17.717:18 20.133:19 21.389:20 31.886:23 36.856:26 45.162:27",
          "2|1": "0.422:0.25 0.833:0.25 0.844:0.5 6.29:0.5 6.29:0.75 8.505:0.75 8.962:1 13.104:1 13.667:1.5 17.717:1.5 20.133:1.75 21.389:1.75 31.886:2.5 36.856:2.5 45.162:3",
          "3|0":"0.267:1.2 0.281:1.2 0.311:1.3 0.511:1.8 0.693:2.25 0.873:2.25 0.898:2.5 0.903:3 1.067:3 1.361:3.2 1.363:4 1.667:4 1.711:4.5 1.715:6 2.747:6 2.75:7 3.085:7 3.178:8 3.375:8 3.398:10 3.761:10 4.252:11 4.738:12 5.165:14 5.737:14 5.87:16 6.014:16 7.059:18 9.102:25 9.225:25 9.805:26 11.413:31 12.492:31 12.681:36 13.012:36 25.166:57 34.059:68 49.334:92 51.148:95 52.689:98 54.449:105 58.339:122 58.674:158 71.57:172 72.766:225 79.17:225 274.597:250",
          "3|1":"0.267:0.5 0.778:0.5 0.782:0.75 0.894:0.75 0.9:1 4.979:1 5:1.25 6.275:1.25 6.346:1.5 6.575:1.5 6.598:1.75 7.048:1.75 8.223:2 8.335:2.5 9.525:2.5 10.753:2.75 12.55:3.25 13.915:3.75 14.398:3.75 20.486:5 62.259:5 68.946:5.5 71.186:6 72.766:6.5 76.91:8 84.639:10 274.597:10",
          "4|0":"0.161:1.2 0.198:1.4 0.296:1.8 0.319:2.25 0.378:2.25 0.399:2.5 0.402:3 0.494:3 0.497:4 0.908:4 0.91:5 1.013:5 1.017:6 1.319:6 1.322:7 1.361:7 1.372:8 1.682:8 1.701:9 1.855:9 2.05:10 2.133:12 2.635:12 2.649:14 3.206:14 3.548:16 3.587:18 3.622:18 5.693:22 7.046:22 7.059:25 26.963:25 26.988:105 27.453:105 42.286:142 52.392:175 54.449:175 70.956:225 71.57:225 72.901:230 73.363:290 73.791:290 82.97:300 85.421:370 90.749:370 92.325:440 94.951:440 100.627:460 105.01:480 106.547:550 107.038:550 119.112:600 150.383:770 178.091:1000 1603.94:1000",
          "4|1":"0.161:0.5 0.908:0.5 0.915:1 1.007:1 1.02:1.25 1.13:1.25 1.14:1.5 3.856:1.5 3.896:1.75 4.005:1.75 4.894:2 26.963:2.25 26.988:12.5 35.594:12.5 36.046:15 99.811:15 102.247:17.5 124.4:17.5 124.636:20 175.615:20 194.88:25 1603.94:25",
          "5|0":"0.119:1.6 0.125:1.6 0.226:1.8 0.228:2.25 0.295:2.25 0.306:2.5 0.309:3 0.411:3 0.412:4 0.596:4 0.598:5 0.7:5 0.705:6 0.908:6 0.909:8 0.934:8 0.953:9 0.991:9 1.278:10 1.315:12 1.361:12 1.918:13 1.949:15 2.083:15 2.085:19 2.192:19 2.436:21 2.438:24 2.955:24 2.964:27 3.159:27 3.334:28 3.346:33 3.535:33 3.586:36 3.587:41 10.622:41 11.927:43 18.747:49 19.927:51 21.78:54 21.791:83 21.888:83 21.889:99 22.648:99 29.596:102 32.076:105 35.157:112 35.184:142 41.435:142 47.738:160 59.556:200 60.459:230 81.542:230 82.97:240 83.327:300 99.704:300 107.2:370 118.553:370 136.128:420 139.36:420 148.687:470 150.383:490 158.53:610 158.77:750 166.762:810 178.905:900 206.134:1200 209.107:1200 209.411:2000 5509.08:2000",
          "5|1":"0.119:0.5 0.588:0.5 0.589:1 0.79:1 0.794:1.25 0.921:1.25 0.936:1.5 1.02:1.5 1.04:1.75 1.068:1.75 11.716:2 11.751:4.25 13.464:4.25 13.587:5 14.03:5 14.04:6 18.747:6 21.78:7 21.791:9.5 24.54:9.5 31.944:10 32.013:12.5 34.055:12.5 34.059:15 45.202:15 45.498:20 59.122:20 59.863:25 71.57:25 82.97:27.5 99.704:32.5 127.551:40 241.745:40 250.19:45 255.25:45 5509.08:50",
          "5|2":"0.119:0.25 0.588:0.25 0.59:0.4 15.785:0.4 15.808:2 31.944:2 32.013:3 45.202:3 45.498:4 59.122:4 59.863:5 72.901:5 72.965:6 90.749:6 90.762:7 220.425:7 223.826:8 237.991:8 278.084:10 5509.08:10",
          "6|0":"0.075:1.7 0.115:1.8 0.116:2.25 0.152:2.25 0.165:2.5 0.168:3 0.234:3 0.235:4 0.293:4 0.295:5 0.359:5 0.361:6 0.415:6 0.418:7 0.451:7 0.457:8 0.502:8 0.522:9 0.57:9 0.572:11 0.663:11 0.908:12 0.909:19 0.935:19 1.1:20 1.101:26 1.25:26 1.663:33 2.333:33 2.841:37 3.224:41 3.249:45 5.557:50 6.658:56 6.873:60 6.884:67 7.286:67 8.158:69 10.619:74 10.63:89 16.806:89 16.808:125 18.911:125 20.839:132 26.73:178 26.836:178 28.31:185 31.532:210 34.059:250 34.157:250 40.919:280 54.449:350 54.719:390 62.577:390 67.449:410 67.686:500 76.251:500 76.4:880 82.97:880 90.781:930 90.942:1150 109.996:1150 110.041:2000 16894.5:2000",
          "6|1":"0.075:0.5 0.3:0.5 0.301:1 0.433:1 0.437:1.25 0.528:1.25 0.533:1.5 0.662:1.5 0.672:1.75 0.908:1.75 3.367:2 3.856:2.25 4.538:2.75 4.567:2.75 7.046:3 7.048:7.5 7.286:7.5 7.293:8.5 10.619:8.5 12.992:10 14.477:10 14.481:12.5 16.806:12.5 16.808:15 23.874:15 23.934:17.5 26.836:17.5 27.301:20 27.894:20 28.615:22.5 30.492:22.5 35.157:25 39.089:30 42.286:30 47.114:35 49.334:35 82.97:40 94.017:40 110.206:45 16894.5:50",
          "6|2":"0.075:0.25 0.3:0.25 0.302:0.4 7.046:0.4 7.048:2 14.477:2 14.481:3 23.874:3 23.934:4 27.894:4 27.951:5 35.157:5 35.164:6 42.286:6 43.011:7 97.344:7 97.702:8 101.135:9 110.206:9 16894.5:10"}
PP_FLEX_ALT = {tuple(map(int, k.split("|"))): [tuple(map(float, p.split(":"))) for p in v.split()]
               for k, v in _KNOTS.items()}


def load_flex_tiers(tiers):
    """Replace the embedded envelope with pp_slip_rules['flex_alt_tiers'].tiers (exact DB table)."""
    PP_FLEX_ALT.clear()
    for n, by_miss in tiers.items():
        for m, pts in by_miss.items():
            PP_FLEX_ALT[(int(n), int(m))] = [(float(x), float(y)) for x, y in pts]


def _interp_ln(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return min(y0, y1)
            w = (math.log(x) - math.log(x0)) / (math.log(x1) - math.log(x0))
            return y0 + w * (y1 - y0)
    return 0.0


def _compress(p):
    return p if p <= 9.1 else 9.1 * (p / 9.1) ** 0.857


def _grid_down(x):
    s = 0.1 if x < 3 else 0.25
    return math.floor(x / s + 1e-9) * s


def _is_alt(leg):
    return str(leg.get("line_type") or "standard").lower() in ("goblin", "demon")


def _same_game(legs):
    g = [l.get("game_id") for l in legs if l.get("game_id") not in (None, "")]
    return len(set(g)) < len(g)


def _mult(leg, default=None):
    v = leg.get("mult")
    if v is None:
        v = default
    if v is None or not float(v) > 0:
        raise ValueError("leg has no multiplier: %r" % (leg,))
    return float(v)


def pp_all_hit_power(legs, mode="conservative"):
    n = len(legs)
    if n not in PP_POWER:
        raise ValueError("PrizePicks size %d" % n)
    sg = _same_game(legs)
    if not any(_is_alt(l) for l in legs):
        return (PP_SG_POWER if (sg and mode == "conservative") else PP_POWER)[n]
    fp = math.prod(_mult(l, 1.0) for l in legs)
    if n == 2:
        v = _compress(3.0 * fp) * (0.93 if mode == "conservative" else 1.0)
    else:
        a, b = PP_ALT_V3[n]
        v = min(PP_ALT_CAP, _grid_down(b * fp ** a))
        if mode == "conservative" and fp > 5:
            # the law over-pays big demon stacks (380 vs 250, 2694 vs 1500): bend it above fp 5
            v = min(v, _grid_down(b * 5 ** a * (fp / 5) ** 0.60))
    return v * PP_SG_ALT[mode] if sg else v


def _pp(structure, legs, res, mode):
    live = [(l, r) for l, r in zip(legs, res) if r != "void"]
    n0, r = len(legs), len(live)
    if r == 0:
        return 1.0
    hits = sum(x == "hit" for _, x in live)
    L = [l for l, _ in live]
    if r == 1:   # single survivor after voids: MODELLED as compress(1.5 x factor)
        return _compress(1.5 * _mult(L[0], 1.0 if not _is_alt(L[0]) else None)) if hits else 0.0
    flex = structure == "flex" and not (r < 3 <= n0)   # Flex cut to 2 legs pays as 2-pick Power
    if not flex:
        return pp_all_hit_power(L, mode) if hits == r else 0.0
    miss = r - hits
    alt = any(_is_alt(l) for l in L)
    sg = _same_game(L)
    if not alt:
        return float((PP_SG_FLEX if (sg and mode == "conservative") else PP_FLEX)[r].get(hits, 0.0))
    fp = math.prod(_mult(l, 1.0) for l in L)
    pts = PP_FLEX_ALT.get((r, miss))
    v = _interp_ln(pts, fp * (0.998 if r == 2 else 1.0)) if pts else 0.0
    return v * PP_SG_ALT[mode] if (sg and miss == 0) else v


# ------------------------------------------------------------------ Underdog
UD_STD = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0, 6: 35.0, 7: 65.0, 8: 120.0}
UD_FLEX = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25),
           7: (40.0, 2.75, 0.5), 8: (80.0, 3.0, 1.0)}   # index = misses
# Same game, app reads of 2026-12-23 (X2_APP_QUOTES_READ). OPPOSING teams, Standard: 3.37x and 3.5x on 2 picks, 6.27x on one
# 3-pick; Flex unchanged. ONE READING, UNCONFIRMED: machine quotes in nba_market.ud_payout_quotes go down to 0.86 (cert v2).
UD_SG_OPP_STD = {"conservative": 0.963, "central": 0.975}
# SAME team: a 2-pick becomes a "Prediction" (2.87x / 3.55x / 3.35x / 3.33x, no Flex); the price is per pair and NOT MAPPED,
# 2.87/3.5 is the lowest read. Inside 3-4 picks Standard is unchanged and every Flex tier is x0.90.
UD_SAME_TEAM_2 = 2.87 / 3.5
UD_SAME_TEAM_FLEX = 0.90
UD_PRED = {"conservative": 0.89, "central": 0.94}   # 43 quotes: 0.90-0.99 x STD[n-1] x mods x price
UD_CAP = 5000.0


def _ud_teams(legs):
    """{(game, team): number of legs} for legs whose team is known."""
    out = {}
    for l in legs:
        if l.get("team") not in (None, ""):
            k = (l.get("game_id"), l["team"])
            out[k] = out.get(k, 0) + 1
    return out


def _ud_same_game(legs, mode):
    """(Standard factor, Flex factor) for the live legs."""
    games = {}
    for l in legs:
        if l.get("game_id") not in (None, ""):
            games.setdefault(l["game_id"], []).append(l.get("team"))
    std = flex = 1.0
    for teams in games.values():
        if len(teams) > 1 and (any(t in (None, "") for t in teams) or len(set(teams)) > 1):
            std *= UD_SG_OPP_STD[mode]
    for m in _ud_teams(legs).values():
        if m > 1:       # one pair read; each further team-mate is MODELLED as another x0.90 in conservative
            flex *= UD_SAME_TEAM_FLEX ** (m - 1 if mode == "conservative" else 1)
    return std, flex


def _ud(structure, legs, res, mode, opts):
    opts = opts or {}
    if not 2 <= len(legs) <= 8:
        raise ValueError("Underdog size %d" % len(legs))
    pred = [l for l in legs if str(l.get("kind") or "").lower() == "prediction"]
    if structure == "flex":
        if pred:
            raise ValueError("Underdog: Prediction legs cannot be in a Flex entry")
        if len(legs) < 3:
            raise ValueError("Underdog Flex needs 3+ legs")
    if len(legs) == 2 and max(_ud_teams(legs).values(), default=0) > 1 and not opts.get("ud_same_team_2pick"):
        raise NotAllowed("Underdog: two picks of one team make a 'Prediction' whose price is not mapped "
                         "(opts ud_same_team_2pick prices a conservative bound)")
    live = [(l, r) for l, r in zip(legs, res) if r != "void"]
    r = len(live)
    if r < 2:
        return 1.0
    miss = sum(x == "miss" for _, x in live)
    L = [l for l, _ in live]
    stdf, flexf = _ud_same_game(L, mode)
    flat = opts.get("ud_sg_factor")
    if flat is not None:
        stdf = flexf = float(flat) if _same_game(L) else 1.0
    if r == 2 and max(_ud_teams(L).values(), default=0) > 1:      # as built, or what a void left (UNCONFIRMED)
        stdf = min(stdf, UD_SAME_TEAM_2)
    if structure == "flex" and r >= 3:
        table = UD_FLEX[r]
        if miss >= len(table):
            return 0.0
        base = table[miss]
        if r == 4 and miss == 1 and opts.get("ud4_one_miss"):
            base = float(opts["ud4_one_miss"])
        v = base * math.prod(_mult(l, 1.0) for l, x in live if x == "hit")
        if flat is not None and miss and mode == "central":
            flexf = 1.0
        return min(UD_CAP, floor2(v * flexf))
    if miss:
        return 0.0
    lp = [l for l, _ in live if str(l.get("kind") or "").lower() == "prediction"]
    fan = math.prod(_mult(l, 1.0) for l, _ in live if str(l.get("kind") or "").lower() != "prediction")
    if not lp:
        v = UD_STD[r] * fan
    elif len(lp) == 1:
        v = (UD_STD[r - 1] if r > 2 else 1.0) * fan * _mult(lp[0]) * UD_PRED[mode]
        if r == 2:
            raise ValueError("Underdog 2-pick with a prediction leg is not mapped")
    else:
        raise ValueError("Underdog slips with 2+ prediction legs are not mapped")
    return min(UD_CAP, floor2(v * stdf))


# ------------------------------------------------------------------ Sleeper
SL_MAX_BONUS = {2: 1.0, 3: 1.0797, 4: 1.04, 5: 1.123, 6: 1.12}
SL_FLEX_EV = {3: 1.0011, 4: 1.0801, 5: 1.1461, 6: 1.1969}
SL_FLEX_SHARE = {3: (0.3341, 0.0), 4: (0.2698, 0.0), 5: (0.3266, 0.0723), 6: (0.1995, 0.0402)}
SL_SG_SAME_SIDE = {"conservative": 0.85, "central": 0.95}   # Max
SL_SG_FLEX = {"conservative": 0.95, "central": 1.0}          # Flex: same-game entries sit on the share model
# conservative Flex = share model x (size, misses) factor, set near the 5th percentile of app tier / model (174 entries)
SL_SHARE_SAFE = {(3, 0): 0.96, (3, 1): 0.97, (4, 0): 0.99, (4, 1): 0.99, (5, 0): 0.96, (5, 1): 0.97, (5, 2): 0.97,
                 (6, 0): 0.94, (6, 1): 0.95, (6, 2): 0.95}


def _sl_same_side_pair(legs):
    for a, b in itertools.combinations(legs, 2):
        if a.get("game_id") not in (None, "") and a.get("game_id") == b.get("game_id") \
                and str(a.get("side")).lower() == str(b.get("side")).lower():
            return True
    return False


def _sl_roundrobin(f, hit):
    n = len(f)
    miss = n - sum(hit)
    if miss == 0:
        return sum(math.prod(f) / x for x in f) / n
    if miss == 1:
        return math.prod(x for x, h in zip(f, hit) if h) / n
    return 0.0


def _sl_share(f, miss):
    """measured share model (owner entries, sizes 3-6); None if it does not apply."""
    n = len(f)
    if n not in SL_FLEX_SHARE:
        return None
    q = [1 / x for x in f]
    pall = math.prod(q)
    pairs = list(itertools.combinations(range(n), 2))
    e1 = sum(1 - x for x in q)
    d1 = sum(x - 1 for x in f)
    e2 = sum((1 - q[i]) * (1 - q[k]) for i, k in pairs)
    d2 = sum((f[i] - 1) * (f[k] - 1) for i, k in pairs)
    a, b = SL_FLEX_SHARE[n]
    s2 = b * e2
    s1 = a * e1 - 2 * b * e2
    s0 = SL_FLEX_EV[n] - s1 - s2
    if not (s0 > 0 and s1 > 0 and d1 > 0):
        return None
    if miss == 0:
        return s0 / pall
    if miss == 1:
        return s1 / (pall * d1)
    return s2 / (pall * d2) if (miss == 2 and b > 0 and d2 > 0) else 0.0


def _sl(structure, legs, res, mode):
    if not 2 <= len(legs) <= 8:
        raise ValueError("Sleeper size %d" % len(legs))
    if structure == "flex" and len(legs) < 3:
        raise ValueError("Sleeper Flex needs 3+ legs")
    live = [(l, r) for l, r in zip(legs, res) if r != "void"]
    n = len(live)
    if n < 2:
        return 1.0
    f = [_mult(l) for l, _ in live]
    hit = [x == "hit" for _, x in live]
    miss = n - sum(hit)
    L = [l for l, _ in live]
    sg = SL_SG_SAME_SIDE[mode] if _sl_same_side_pair(L) else 1.0
    if structure != "flex" or n < 3:
        if miss:
            return 0.0
        # conservative: plain product (the app pays product x size bonus, never less, across different games)
        bonus = SL_MAX_BONUS.get(n, 1.0) if (mode == "central" and not _same_game(L)) else 1.0
        return floor2(math.prod(f) * bonus * sg)
    sh = _sl_share(f, miss)
    if sh is None:          # sizes 7-8 are unmapped: plain round robin (a lower figure on large slips' full hit)
        v = _sl_roundrobin(f, hit)
    else:
        k = SL_SHARE_SAFE.get((n, miss), 1.0) if mode == "conservative" else 1.0
        if mode == "conservative" and n == 5 and miss == 0:
            # the app cuts the 5-pick full hit as the slip multiplier grows (to ~0.76 of the model near 60x)
            k = min(0.96, max(0.75, 0.96 - 0.15 * math.log(math.prod(f) / 12.0)))
        v = sh * k
    return floor2(v * (SL_SG_FLEX[mode] if _sl_same_side_pair(L) else 1.0))


# ------------------------------------------------------------------ Fliff
# App read 2026-12-23: Max is the only structure; different games pay floor2(product) (5 of 5 exact). Same game pays 0.72-0.91
# of the product (8 quotes, one game each, 2-4 picks). 0.89^(k-1) for k picks of a game is under every one of them
# (0.89 / 0.792 / 0.705 at k = 2 / 3 / 4; the tightest quote allows 0.8947). Beyond 4 picks it is extrapolation.
FL_SG_STEP = 0.89


def _fliff(structure, legs, res, mode, opts):
    if structure != "max":
        raise NotOffered("Fliff has no %s structure (Max only)" % structure)
    built = [l.get("game_id") for l in legs if l.get("game_id") not in (None, "")]
    if len(set(built)) < len(built) and not (opts or {}).get("fliff_same_game"):
        raise NotAllowed("Fliff: same-game picks are priced per pair and not mapped (opts fliff_same_game prices a bound)")
    voided = {l.get("game_id") for l, r in zip(legs, res) if r == "void" and l.get("game_id") not in (None, "")}
    # contest rules: one voided pick of a same-game group voids every pick of that game
    res = ["void" if (l.get("game_id") in voided) else r for l, r in zip(legs, res)]
    live = [(l, r) for l, r in zip(legs, res) if r != "void"]
    if len(live) < 2:
        return 1.0
    if any(x == "miss" for _, x in live):
        return 0.0
    games = [l.get("game_id") for l, _ in live if l.get("game_id") not in (None, "")]
    sg = FL_SG_STEP ** (len(games) - len(set(games)))
    return floor2(math.prod(_mult(l) for l, _ in live) * sg)


# ------------------------------------------------------------------ Betr
BT_PERFECT = {2: 3, 3: 6, 4: 10, 5: 20, 6: 35, 7: 50, 8: 100, 9: 200, 10: 300}
BT_DYN = {2: {2: 2, 1: .5}, 3: {3: 3, 2: 1}, 4: {4: 6, 3: 1.5}, 5: {5: 10, 4: 2, 3: .4},
          6: {6: 20, 5: 1.5, 4: 1}, 7: {7: 35, 6: 2, 5: 1.25}, 8: {8: 50, 7: 2, 6: 1.5, 5: 1.25},
          9: {9: 100, 8: 2, 7: 1.5, 6: 1.25}, 10: {10: 200, 9: 2, 8: 1.5, 7: 1.25, 6: 1}}
BT_PERFECT_LESS = {2: 2.75, 3: 5.5, 4: 9, 5: 18, 6: 31.5, 7: 45, 8: 90, 9: 180, 10: 270}
BT_DYN_LESS = {2: {2: 1.75, 1: .5}, 3: {3: 2.75, 2: 1}, 4: {4: 5.5, 3: 1.25}, 5: {5: 9, 4: 1.75, 3: .25},
               6: {6: 18, 5: 1.25, 4: 1}, 7: {7: 31.5, 6: 1.75, 5: 1.25}, 8: {8: 45, 7: 1.75, 6: 1.25, 5: 1.25},
               9: {9: 90, 8: 1.75, 7: 1.25, 6: 1.25}, 10: {10: 180, 9: 1.75, 8: 1.25, 7: 1.25, 6: 1}}
# EDGE legs are priced per entry by Betr: multiply the table once per EDGE leg.
# conservative = smallest per-leg ratio quoted (all hit / partial tier); central = least-squares fit.
BT_EDGE = {"EDGE_1": (0.708, 0.40), "EDGE_2": (0.625, 0.40), "EDGE_3": (0.583, 0.40), "EDGE_4": (0.525, 0.40)}
BT_EDGE_MID = {"EDGE_1": (0.875, 0.83), "EDGE_2": (0.72, 0.84), "EDGE_3": (0.656, 0.82), "EDGE_4": (0.588, 0.84)}


def _is_less(leg):
    return str(leg.get("side") or "").lower() in ("less", "under")


def _betr(structure, legs, res, mode):
    if not 2 <= len(legs) <= 10:
        raise ValueError("Betr size %d" % len(legs))
    live = [(l, r) for l, r in zip(legs, res) if r != "void"]   # void rule UNCONFIRMED: modelled as reduce
    n = len(live)
    if n < 2:
        return 1.0
    hits = sum(x == "hit" for _, x in live)
    # all-LESS table: in Betr's pricing query on 2026-10-19 and 10-27, NOT shown by the app on 2026-12-23 (3 and 5 picks).
    # conservative keeps the lower table; central pays the normal one.
    less = mode == "conservative" and (all(_is_less(l) for l in legs) or all(_is_less(l) for l, _ in live))
    if structure == "perfect":
        v = (BT_PERFECT_LESS if less else BT_PERFECT)[n] if hits == n else 0.0
    else:
        v = (BT_DYN_LESS if less else BT_DYN)[n].get(hits, 0.0)
    for l, _ in live:
        t = str(l.get("tier") or "REGULAR").upper()
        if t in BT_EDGE and v:
            v *= (BT_EDGE if mode == "conservative" else BT_EDGE_MID)[t][0 if hits == n else 1]
    return floor2(v)


# ------------------------------------------------------------------ public
APPS = ("prizepicks", "underdog", "sleeper", "fliff", "betr")
_APP = {"pp": "prizepicks", "ud": "underdog", "sl": "sleeper"}


def _norm(app, structure):
    app = str(app).lower().strip()
    app = _APP.get(app, app)
    if app not in APPS:
        raise ValueError("unknown app %r" % app)
    s = re.sub(r"[^a-z]", "", str(structure).lower())
    table = {"prizepicks": {"power": "power", "flex": "flex"},
             "underdog": {"standard": "standard", "power": "standard", "flex": "flex"},
             "sleeper": {"max": "max", "power": "max", "flex": "flex"},
             "fliff": {"max": "max", "power": "max", "flex": "flex", "superflex": "superflex"},
             "betr": {"perfect": "perfect", "power": "perfect", "dynamic": "dynamic", "flex": "dynamic"}}[app]
    if s not in table:
        raise ValueError("unknown %s structure %r" % (app, structure))
    return app, table[s]


def _res(r):
    if r is None:
        return "void"
    if r is True:
        return "hit"
    if r is False:
        return "miss"
    r = str(r).lower()
    r = {"won": "hit", "win": "hit", "lost": "miss", "loss": "miss", "push": "void", "tie": "void", "dnp": "void"}.get(r, r)
    if r not in ("hit", "miss", "void"):
        raise ValueError("bad result %r" % r)
    return r


def slip_payout(app, structure, legs, results, mode="conservative", opts=None):
    app, s = _norm(app, structure)
    if mode not in ("conservative", "central"):
        raise ValueError("mode")
    if len(legs) != len(results):
        raise ValueError("legs / results length")
    res = [_res(x) for x in results]
    if app == "prizepicks":
        if not 2 <= len(legs) <= 6:
            raise ValueError("PrizePicks size")
        return float(_pp(s, legs, res, mode))
    if app == "underdog":
        return float(_ud(s, legs, res, mode, opts))
    if app == "sleeper":
        return float(_sl(s, legs, res, mode))
    if app == "fliff":
        return float(_fliff(s, legs, res, mode, opts))
    return float(_betr(s, legs, res, mode))


def regular_legs(app, n, mult=None):
    """independent regular legs, all different games, mixed sides."""
    d = {"sleeper": 1.78, "fliff": 1.80}.get(_APP.get(app, app), 1.0)
    return [{"line_type": "standard", "mult": mult or d, "side": "more" if i % 2 else "less",
             "game_id": "g%d" % i, "player": "p%d" % i} for i in range(n)]


def payout_table(app, structure, n, mult=None, mode="conservative"):
    """{hits: multiple} for n regular legs."""
    legs = regular_legs(app, n, mult)
    out = {}
    for h in range(n, -1, -1):
        v = slip_payout(app, structure, legs, ["hit"] * h + ["miss"] * (n - h), mode)
        if v > 0:
            out[h] = round(v, 4)
    return out


def breakeven(app, structure, n=None, mult=None, mode="conservative"):
    if n is None:
        m = re.search(r"\d+", str(structure))
        if not m:
            raise ValueError("give the size: 'power3' or n=3")
        n = int(m.group())
    t = payout_table(app, structure, n, mult, mode)

    def ev(p):
        return sum(math.comb(n, h) * p ** h * (1 - p) ** (n - h) * v for h, v in t.items())

    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ev(mid) < 1 else (lo, mid)
    return hi


# ------------------------------------------------------------------ unit tests
def _legs(n, mult=1.0, **kw):
    return [dict({"line_type": "standard", "mult": mult, "side": "more", "game_id": i, "player": i}, **kw)
            for i in range(n)]


def run_tests():
    H, M, V = "hit", "miss", "void"

    def eq(a, b):
        assert abs(a - b) < 1e-6, (a, b)

    def raises(*a):
        try:
            slip_payout(*a)
        except ValueError:
            return
        raise AssertionError("no error: %r" % (a,))

    P = slip_payout
    for n, v in PP_POWER.items():
        eq(P("pp", "power", _legs(n), [H] * n), v)
        eq(P("pp", "power", _legs(n), [H] * (n - 1) + [M]), 0)
    eq(P("pp", "flex", _legs(6), [H] * 4 + [M] * 2), 0.4)
    eq(P("pp", "flex", _legs(5), [H] * 4 + [V]), 6.0)
    eq(P("pp", "flex", _legs(3), [H, H, V]), 3.0)
    eq(P("pp", "power", _legs(3), [H, V, V]), 1.5)
    eq(P("pp", "power", _legs(3), [V, V, V]), 1.0)
    sg = _legs(2)
    sg[1]["game_id"] = 0
    eq(P("pp", "power", sg, [H, H]), 2.8)
    gob = _legs(3, 0.8, line_type="goblin")
    assert 0 < P("pp", "power", gob, [H] * 3) < 6
    assert P("pp", "flex", gob, [H, H, M]) <= 1.0
    for k, pts in PP_FLEX_ALT.items():
        assert all(a[0] <= b[0] and a[1] <= b[1] for a, b in zip(pts, pts[1:])), k
    dem = _legs(6, 2.0, line_type="demon")
    assert P("pp", "power", dem, [H] * 6) <= P("pp", "power", dem, [H] * 6, "central") <= 2000

    eq(P("ud", "standard", _legs(2), [H, H]), 3.5)
    eq(P("ud", "standard", _legs(3, 0.71), [H] * 3), floor2(6.5 * 0.71 ** 3))
    eq(P("ud", "flex", _legs(4), [H, H, H, M]), 1.4)
    eq(slip_payout("ud", "flex", _legs(4), [H, H, H, M], opts={"ud4_one_miss": 1.2}), 1.2)
    eq(P("ud", "flex", _legs(6), [H] * 4 + [M] * 2), 0.25)
    eq(P("ud", "flex", _legs(3), [H, H, V]), 3.5)
    eq(P("ud", "flex", _legs(3), [H, M, V]), 0)
    eq(P("ud", "standard", _legs(2), [H, V]), 1.0)
    bad = _legs(3)
    bad[0]["kind"] = "prediction"
    raises("ud", "flex", bad, [H] * 3)
    raises("ud", "flex", _legs(2), [H] * 2)

    s = _legs(3, 1.78)
    eq(P("sleeper", "max", s, [H] * 3), floor2(1.78 ** 3))
    eq(P("sleeper", "max", s, [H] * 3, "central"), floor2(1.78 ** 3 * 1.0797))
    assert 3.0 < P("sleeper", "flex", s, [H] * 3, "central") < 3.3
    eq(P("sleeper", "flex", s, [H, H, V]), floor2(1.78 ** 2))
    eq(P("sleeper", "flex", s, [H, M, M]), 0)
    eq(P("sleeper", "max", s, [H, V, V]), 1.0)

    f = _legs(2)
    f[0]["mult"], f[1]["mult"] = 1.75, 1.85
    eq(P("fliff", "max", f, [H, H]), 3.23)
    eq(P("fliff", "max", f, [H, V]), 1.0)

    b = _legs(3)
    b[0]["side"] = "less"
    eq(P("betr", "perfect", b, [H] * 3), 6)
    eq(P("betr", "perfect", _legs(3, side="less"), [H] * 3), 5.5)
    eq(P("betr", "dynamic", b, [H, H, M]), 1)
    b[1]["tier"] = "EDGE_1"
    eq(P("betr", "perfect", b, [H] * 3), floor2(6 * 0.708))

    assert abs(breakeven("pp", "power2") - 3 ** -0.5) < 1e-4
    assert abs(breakeven("ud", "standard", 3) - 6.5 ** (-1 / 3)) < 1e-4
    assert abs(breakeven("betr", "perfect4") - 10 ** -0.25) < 1e-4
    app_read_tests()
    print("X2 pricing: all unit tests passed")


def app_read_tests():
    """the exact readings of 2026-12-23 (X2_APP_QUOTES_READ, X2_FLIFF_PAYOUT_READ)."""
    H, M = "hit", "miss"
    P = slip_payout

    def eq(a, b):
        assert abs(a - b) < 1e-6, (a, b)

    def raises(err, *a, **kw):
        try:
            P(*a, **kw)
        except err:
            return
        raise AssertionError("no %s: %r" % (err.__name__, a))

    def leg(team, game, mult=1.0):
        return {"team": team, "game_id": game, "mult": mult, "side": "more"}

    def reading(legs, std, flex=None, one_miss=None, miss_at=-1):
        n = len(legs)
        res = [H] * n
        eq(P("ud", "standard", legs, res), std)
        if flex is not None:
            eq(P("ud", "flex", legs, res), flex)
        if one_miss is not None:
            res[miss_at] = M
            eq(P("ud", "flex", legs, res), one_miss)

    brunson, towns, george = leg("NYK", "g1"), leg("NYK", "g1"), leg("UTA", "g1")
    mitchell, mobley = leg("CLE", "g2"), leg("CLE", "g2")
    wemby = leg("SAS", "g3")
    # same-team 2-pick
    raises(NotAllowed, "ud", "standard", [brunson, towns], [H, H])
    eq(P("ud", "standard", [brunson, towns], [H, H], opts={"ud_same_team_2pick": True}), 2.87)
    raises(ValueError, "ud", "flex", [brunson, towns], [H, H])
    # same-team pair inside 3 and 4 picks
    reading([brunson, towns, mitchell], 6.5, 2.92, 0.98)
    reading([mitchell, mobley, brunson], 6.5, 2.92, 0.98)
    reading([brunson, towns, mitchell, wemby], 12, 6.48, 1.26)
    # opposing teams, same game: 2-pick 3.37x (the Over/Under reading was 3.5x), 3-pick 6.27x (conservative 6.25 is under it)
    reading([brunson, george], 3.37)
    reading([brunson, george, mitchell], 6.25, 3.25, 1.09)
    eq(P("ud", "standard", [brunson, george], [H, H], opts={"ud_sg_factor": 0.86}), 3.01)
    eq(P("ud", "flex", [brunson, george, mitchell], [H, H, H], opts={"ud_sg_factor": 0.86}), floor2(3.25 * 0.86))
    eq(P("ud", "standard", [leg(None, "g1"), leg(None, "g1")], [H, H]), 3.37)
    # modifiers: table x product
    a, b, c = leg("CLE", "g1"), leg("DEN", "g2", 1.05), leg("PHX", "g3", 0.91)
    reading([a, b, c], 6.21, 3.10, 1.14)
    low = leg("MIL", "g4", 0.91)
    plain = [a, leg("NYK", "g5"), leg("BOS", "g6"), leg("SAS", "g7")]
    for n, v in zip(range(2, 6), (3.18, 5.91, 10.92, 18.2)):
        eq(P("ud", "standard", [low] + plain[:n - 1], [H] * n), v)
    for m, v in ((1.05, 3.67), (1.04, 3.64)):
        eq(P("ud", "standard", [a, leg("DEN", "g2", m)], [H, H]), v)

    # Betr all-LESS: app 2026-12-23 = normal tables (central); conservative keeps the lower ones
    for n, perfect, dyn, low_p in ((3, 6, (3, 1), 5.5), (5, 20, (10, 2, 0.4), 18)):
        legs = _legs(n, side="less")
        eq(P("betr", "perfect", legs, [H] * n, "central"), perfect)
        eq(P("betr", "perfect", legs, [H] * n), low_p)
        for k, v in enumerate(dyn):
            eq(P("betr", "flex", legs, [H] * (n - k) + [M] * k, "central"), v)

    # Fliff: 5 of 5 different-game quotes
    ms = (1.90, 1.75, 1.75, 1.85, 1.90, 1.80)
    for n, v in zip(range(2, 7), (3.32, 5.81, 10.76, 20.45, 36.81)):
        eq(P("fliff", "max", [leg("t", i, ms[i]) for i in range(n)], [H] * n), v)
    for st in ("flex", "superflex"):
        raises(NotOffered, "fliff", st, [leg("t", i, 1.8) for i in range(3)], [H] * 3)
    # same game: refused by default; the flagged bound never exceeds a quote
    for ms_, quotes in (((1.75, 1.75, 1.75, 1.80), {2: 2.76, 3: 4.31, 4: 6.91}),
                        ((1.75, 1.80, 1.80, 1.85), {3: 5.17, 4: 9.44}),
                        ((1.75, 1.80, 1.75, 1.90), {2: 2.82, 3: 4.90, 4: 8.47})):
        for n, quote in quotes.items():
            legs = [leg("t", "g", m) for m in ms_[:n]]
            raises(NotAllowed, "fliff", "max", legs, [H] * n)
            got = P("fliff", "max", legs, [H] * n, opts={"fliff_same_game": True})
            assert 0 < got <= quote, (n, got, quote)


if __name__ == "__main__":
    run_tests()
