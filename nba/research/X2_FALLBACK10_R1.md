# X2 FALLBACK10 R1: leg-gone plan per strategy (NBA, research only)

Code: nba/research_x2_fallback10.py. Table: nba_research.x2_fallback10_out. Run 52205179142, G=20 seeds.
Method: each leg (and each pair) of each historical slip is removed and every plan is re-settled. Removal is random; real pulls are news-driven.
ROI = % of stake on the affected slips. "c" = 2026-27 to 12-22; H1 before 11-20, H2 after. UD sets also have dev/val.
Variants: 427 set x plan x criterion x rank-band cells (102 set x plan x criterion). 2026-27 has been read many times.

## Common rules
- Bank = the strategy's own ranked list, next ranks, player not used in that strategy's slips that day, different game and team from every remaining leg, no value floor, no same-stat/side requirement.
- Bank empty: drop the slip (no singles). A started game counts as gone.
- Jessi (PrizePicks, Sleeper, Fliff) and Jon (+ Underdog) get the same slips, so the same plan.
- Cross-strategy exposure limits were not tested.
- Floors raised ROI in places but mostly left no substitute. Same-game, same-stat, same-side gave no consistent gain.

## Plans (ROI: original -> plan, on the same removal events)

| Strategy | Gone / locked / started / out | Bank depth | Other choices | Verdict |
|---|---|---|---|---|
| UD UV 2-pick | SUB. all 11.8 -> 9.0 (rank 1); c 28.5 -> 16.2; H1 34.5, H2 -1.4 | 10 (6-10: all 6.0, c 10.0) | drop 0; two gone: sub both 5.9 | ADOPT |
| UD Flex-4 | SUB. all 36.2 -> 24.9; c 64.5 -> 59.7; H1 73, H2 45 | 10 (positive to 30) | 3-Flex 9.4 (c 28.2); drop 0; two gone: sub both 22.6, shrink to 2-pick 15.0 | ADOPT |
| Fliff top-10 2-pick | SUB. 28.0 -> 44.8 [13,78]; H1 21, H2 58 | 5 by H1; 6-10 +27 all but H1 -9 | drop 0; two gone: sub both 52.0 | ADOPT |
| Fliff favourites 2-pick | SUB. 25.4 -> 4.7 (rank 1), 33.7 (rank 2); H1 -1.9, H2 10.3 | whole list (rank 2 exists 57%, rank 3 29%) | drop 0; two gone: sub both 9.5 | ADOPT sub, weak evidence |
| PP 3-Power | SUB. 30.8 -> 30.6 [2,60]; H1 23, H2 39 | 10 (all positive to 30) | 2-Power 10.8; drop 0; two gone: sub both 27.3, sub one + 2-Power 7.9 | ADOPT |
| PP 4-Flex | SUB. 39.8 -> 42.2 [5,86]; H1 28, H2 59 | 10 (all positive to 30) | 3-Power 40.0 (tie; H2 67); 3-Flex 14.2; drop 0; two gone: sub one + 3-Power 48.4, sub both 31.6 | ADOPT; no sub -> 3-Power, never 3-Flex |
| Sleeper S1 2-pick | SUB. 4.9 -> 6.2 [-13,27]; H1 -16, H2 23 | 10 (rank 11-20 -9) | drop 0; random sub -1.5 | NO GAIN proven (sub ~ drop) |

UD Flex two gone with only one substitute: not tested. The script priced "sub one + shrink" as a 3-pick Power, which is not allowed; ignore that row (19.8). Use 3-Flex.

## Line / price moves (keep or swap), PAPER-TRACK: one season, indirect test
| App | Keep | Swap |
|---|---|---|
| Underdog | any multiplier move; better line | line worse by any step (ranked worse <=1: -34.7 vs -1.4 unmoved, n48) |
| Fliff | better line | worse line (-44 [-61,-29] vs +4, n97) |
| Sleeper | multiplier drift; better line; worse <=1 (-1.4 vs -3.2, n102) | worse >1 (-27.7, n15) |
| PrizePicks | better line (readjust); worse by 0.5; demon at same line (owner rule, not priceable) | worse >=1; goblin unless still priced positive (goblin multiplier unknown); prop gone |

## Expected effect vs "no events" (points of slip-population ROI, c; one-leg events only)
| Strategy | Assumed leg-gone rate | With plan | If dropped instead |
|---|---|---|---|
| UV2 | 3.8% | -0.9 | -2.2 |
| UD Flex-4 | 7% (incl. prediction) | -1.3 (3-Flex -10) | -18 |
| Fliff top-10 | 5.9% | +2 (noise, read as 0) | -3.3 |
| Fliff favourites | 5.9% | -2.4 | -3.0 |
| PP 3-Power | 6.5% (gone + goblin) | 0 | -6.0 |
| PP 4-Flex | 6.5% | +0.6 | -10 |
| Sleeper S1 | 6.4% | +0.2 | -0.6 |

## Dollar risk at $1 a slip (original slips, X2_SLATE8_R1 section 2 divided by stake)
| Strategy | ROI c | $ staked/day | Max drawdown | Worst day |
|---|---|---|---|---|
| UV2 | +25.4 | 2.9 | $15 | -$5 |
| UD Flex-4 | +64.5 | 1.5 | $6.5 | -$2 |
| Fliff top-10 | +31.0 | 2.8 | $11.7 | -$4 |
| Fliff favourites | +25.4 | 1.7 | $3.1 | -$3 |
| PP 3-Power | +29.7 | 1.8 | $18 | -$3 |
| PP 4-Flex | +43.8 | 1.6 | $9.4 | -$2 |
| Sleeper S1 | +8.8 | 2.9 | $16 | -$4 |
Underdog averages 4.4 slips a day against the cap of 7. These ROI figures are backtest; expect much less live.

## Event rates (elected top-10 legs, 2026-27, build board -> later capture)
| Event | UD (600) | Fliff (677) | Sleeper (530) | PP (600; intraday 586) |
|---|---|---|---|---|
| Unmoved | 62% | 84% | 37% same line+price | 80% still standard |
| Multiplier/price moved only | 27% (>10%: 3%) | - | 47% (>10%: 1.5%) | - |
| Line better | 4% | 4% | 4% | 0.2% |
| Line worse | 3% | 7% | 6% | 2% |
| Gone / side gone | 2.5% | 3.1% | 4.5% | 1% |
| Player absent (pulled/started) | 1.3% | 2.8% | 1.9% | - |
| Prediction market | 3.2% | - | - | - |
| Goblin / demon same line | - | - | - | 5.5% / 10.8% |
| DNP/void at settle | 3.3% | 3.5% | 3.6% | 1.8% |
Median minutes between captures: UD 138, Fliff 127, Sleeper 140, PP intraday 12.

## Limits
- No board exists at tip. Close capture is a median 82 min before tip (UD, Fliff).
- Fliff pick'em has one daily capture; the Fliff sportsbook close is the proxy.
- PP board_snapshots timestamps are historical line times, so PP rates use pp_board_row intraday.
