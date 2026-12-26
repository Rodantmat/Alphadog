# X2 UDFLEX8 R1 - trying to break "Underdog Flex on the value pool" (2026-12-26)

Script nba/research_x2_udflex8.py (own slip builder, own settlement, raw rows; outputs quoted here come from a local run on saved query results, END=2026-12-22).
Pool: Underdog Lower main lines, best leg per player, rank = p_win x board multiplier, top 10, distinct teams and games, a game in at most max(1,floor(0.34 x intended slips)) slips on 3+ game days, ranks 11-20 only when the cap blocks, each leg once (meets the player-once rule). ROI [95%] is day-bootstrap. "Random" = 200 random pairings (the expectation); "rank" = rank-adjacent.
Variants looked at: 180 grid cells x 2 tables, plus about 90 control, payout-rule, filter and re-rank variants, all on data already read many times. Treat 2026-27 as in-sample.

## 0. Verdict first
- The ranking has skill: it beats random legs of the same day and multiplier band (family-wise p < 0.01).
- Profit above zero is NOT established after correcting for the grid (as paid: best-cell max-t p = 0.07 pooled; Flex-4 top-10 own p = 0.02, family p = 0.38; 2026-27 family p = 0.19).
- The 2024-26 numbers quoted earlier (+16 / +18) used today's table. At the tables in force then, Flex-4 is +5 / +8 (random), +16 / +21 (rank).
- 2026-27 Flex-4 clears both owner bars on point estimates (+116 to Nov 8, +53 from Nov 9), but it rests on multiplier legs (1.0x only: +31 / -11) and it is +7 [-45,+58] since Nov 24.
- Only Flex-4 is worth electing, small. Everything else: shadow or reject.

## 1. New defect found: first-half combo legs were never graded
x2_settle_legs marks Underdog "1h_pts_+_rebs_+_asts" Lower legs N or V (616 board rows 10-20 to 12-22, none W/L), plus some 1q and full-game legs. N legs were about 10% of the legs the value rank picked in 2026-27. I graded 454 from nba_stats.player_period_log; 263 stay ungraded (the period log stops at 2026-12-10; three fully ungraded days are dropped).
Flex-4 2026-27 (random, as paid) by treatment of the rest: dropped +73 (used below), void +66, all win +77, all loss +56.
Before grading, the same cell was +51 (N as void) and about -6 to +75 with all N as loss or win. f2val8 and sig8 dropped N legs; their figures should be re-run with these legs graded.

## 2. Payout truth for Flex
| item | status | evidence |
|---|---|---|
| Multiplier legs are allowed in Flex | PROVEN | stored builder quotes 10-21 to 12-23 carry multiplier legs with Flex offered |
| Full hit = base x product of all leg multipliers, floored to cents | PROVEN as displayed | 3/4/5/6-pick quotes match, except one 10-21 quote |
| Miss tiers displayed = base x product of the LARGEST (n - misses) multipliers | PROVEN as displayed | same; "full product" and "fixed table" both fail |
| Miss tiers PAID = base x product of the multipliers of the legs that HIT | official help page (article 13161362), not observed on a settled entry | IN-APP READ |
| Bases 3: 3.25/1.09, 4: 7.2/1.4, 5: 10/2.5, 6: 25/2.6/0.25 | PROVEN for 10-21 to 12-23 | quotes |
| Blog claims (4-flex 6x top; 1.2 on 3 of 4; no boost on miss tiers) | the last two contradicted by quotes; all reported as stress | IN-APP READ |
| Prediction legs cannot be in Flex | PROVEN earlier | X2_PAYQ |

Tables used "as paid": before 2026-02-20: 2-pick 3x, 3-flex 3/1, 4-flex 6/1.5; 02-20 to 10-19: 3.5x, 3.25/1.09, 6/1.5; from 10-20: 3.5x, 3.25/1.09, 7.2/1.4. 5- and 6-flex unchanged. The 02-20 2-pick change is dated; the day of the 3-flex change is UNPROVEN (between Dec 2025 and Mar 2026); 4-flex went to 7.2 between 07-30 and 08-18, and 1.5 to 1.4 in late September.

Break-even leg hit rate (1.0x): 2-pick 3x 57.7%, 3.5x 53.5%; 3-flex 57.7% / 55.4%; 4-flex 55.0% (6/1.5), 53.7% (7.2/1.4), 54.7% (7.2/1.2); 5-flex 54.8%; 6-flex 53.8%.

### 2026-27 under each rule (top 10, random; season / to Nov 8 / from Nov 9)
| structure | H (help page) | M (as displayed) | N (no boost on miss) | flat miss tier | 1.0x legs only |
|---|---|---|---|---|---|
| Flex3 | +22 / +23 / +21 | +27 / +32 / +25 | +15 / +12 / +17 | +18 / +16 / +20 | +1 / +7 / -1 |
| Flex4 | +73 / +116 / +53 | +82 / +129 / +59 | +63 / +97 / +46 | +67 / +102 / +50 | +2 / +31 / -11 |
| Flex5 | +67 / +7 / +92 | +80 / +29 / +101 | +50 / -20 / +79 | +57 / -12 / +86 | +13 / +52 / -6 |
| Flex6 | +105 / +23 / +136 | +116 / +31 / +147 | +85 / -11 / +121 | +94 / -9 / +131 | -4 / +56 / -38 |

Flex4 stress, rule H (season / to Nov 8 / from Nov 9): 6/1.5 +58/+95/+41; 6/1.4 +55/+91/+38; 7.2/1.2 +67/+107/+47; 7.2/1.5 +76/+120/+55. A 6x top tier would miss the 45% bar after Nov 9.

## 3. What is real in 2024-26
Multipliers are 1.0x there, so the rule is plain p_win rank on main lines.
| Flex4 | 2024-25 | 2025-26 |
|---|---|---|
| today's table (the earlier +16/+18) | +14 | +17 |
| as paid, random | +5 [-11,+23] | +8 [-10,+28] |
| as paid, rank-adjacent | +16 [-8,+41] | +21 [-4,+47] |
| as paid, random, late-injury-cut legs removed | +0 | +7 |
- Walk-forward: nba/x2_final2.py fits both the gap model and the final parameters of month M on rows dated before M. Confirmed in code. Design choices were made on these seasons.
- Baseline injury cut later than the board: 9% of legs in 2024-25, 32% in 2025-26, 0% in 2026-27.

## 4. Selection
### Neighbourhood (as paid, random, uses once; pooled / 2026-27)
| top N | Std2 | Flex3 | Flex4 | Flex5 | Flex6 |
|---|---|---|---|---|---|
| 5 | +1 / +33 | -3 / +24 | +6 / +52 | +37 / +122 (tiny n) | no slips |
| 8 | +2 / +29 | -0 / +24 | +14 / +66 | +19 / +105 | +136 / +238 (tiny n) |
| 10 | +2 / +26 | -2 / +22 | +16 / +73 | +13 / +67 | +44 / +105 |
| 12 | +0 / +25 | -1 / +23 | +16 / +66 | +18 / +65 | +43 / +93 |
| 15 | -1 / +17 | -3 / +15 | +14 / +53 | +12 / +26 | +35 / +62 |
| 20 | -3 / +12 | -5 / +8 | +8 / +35 | +6 / +15 | +19 / +44 |
- Flex4 is a smooth hump peaking at N = 10-12: it behaves like a ranking effect, not one lucky cell.
- Across structures it is not smooth (Flex3 loses, Flex4 wins): the 3-flex table is worse (break-even 55.4-57.7%).
- Rank-adjacent is favourable against random for Flex4 (+26 vs +16 pooled). Snake +18. Quote random as the expectation.
- Using legs twice changes nothing for Flex4 up to N = 10 (the game cap blocks the extra slips). Flex4 top 10 averages 1.03 slips a day, not 2.
- Full 180-cell grid as paid: appendix A.

### Family-wise tests (168 cells with 100+ slips)
| test | result |
|---|---|
| shuffle within day x multiplier band, 500 times: Flex4 top 10 pooled | obs +14 (10 seeds) vs null -16; family p < 0.002 |
| same, worst-season ROI | obs +3 vs null -24; family p 0.02 |
| same, 2026-27 | obs +74 vs null -7; family p 0.01 |
| bootstrap max-t against ROI <= 0, as paid | pooled best cell p 0.07; 24-25 0.75; 25-26 0.32; 26-27 0.08; Flex4 top 10 family p 0.38 (pooled), 0.19 (26-27) |
| same at today's table | pooled best cell p 0.004; Flex4 top 10 family p 0.10 |

## 5. Why Flex-4 beats the 2-pick on the same legs
| as paid, top 10 | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| leg hit rate | 55.2% | 56.1% | 56.6% |
| different-game correlation [95%] | .013 [-.013,.039] | -.002 [-.027,.024] | .025 [-.021,.073] |
| 2-pick: realised / independence | -6 / -8 | +2 / +1 | +28 / +20 |
| Flex4: realised / independence | +6 / -0 | +8 / +5 | +77 / +37 |
- Mostly leverage: at 7.2/1.4 and 3.5x the two break-evens are nearly equal (53.7% vs 53.5%); Flex4 has a steeper slope (at h = 56.5%: +18 vs +12).
- Correlation is small and not distinguishable from zero. At the point values it adds about 3 (24-25), 0 (25-26), 6-8 (26-27) points to Flex4.
- The rest of the excess is luck: pooled Flex4 +16 falls to +11 / +7 / +4 without the best 3 / 5 / 8 days; the best 5 days carry 55% of the profit. Without its best 5 days each season reads -5 / -8 / +27.
- Slip return standard deviation (stake units): 2-pick 1.45, Flex4 1.95.

## 6. 2026-27 detail (top 10, random)
| structure | to Nov 8 | from Nov 9 | to Nov 23 | from Nov 24 | 1.0x only (to Nov 8 / from Nov 9) | multiplier legs only (same) |
|---|---|---|---|---|---|---|
| Std2 | +31 | +23 | +43 | +3 [-24,+29] | +5 / +6 | +32 / +24 |
| Flex3 | +23 | +21 | +40 | -4 | +7 / -1 | +32 / +8 |
| Flex4 | +116 [13,244] | +53 [4,109] | +119 | +7 [-45,+58] | +31 / -11 | +113 / +53 |
| Flex5 | +7 | +92 | +90 | +37 | +52 / -6 | +33 / +44 |
| Flex6 | +23 | +136 | +138 | +67 | +56 / -38 | +23 / +66 |
- Flex4 by week (Monday): 10-19 +48, 10-26 +173, 11-02 +103, 11-09 +79, 11-16 +85, 11-23 +91, 11-30 -4, 12-07 -59, 12-14 +56, 12-21 +67 (2 slips).
- The pool is already playable-only (side open, not prediction, main line); no defect or late-cut legs in 2026-27.
- 1.0x legs hit only about 48% in the 2026-27 top 10. A p_win-only rank is -19 on Flex4 there: the 2026-27 result is a price rule, the 2024-26 result is a p_win rule. They are not the same strategy.

## 7. sig8 re-rank add_top8_w1
Rebuilt: value + (sum of dev-row tercile effects of pw_minus_base, fg3a_l10, slate_games, crew_homew_vs_lg, crew_x_fouls, venue_alt_ft, usg_trend, last2weeks) / sqrt(8), re-rank inside the top 40. Reproduces sig8 closely (Flex4 pooled +33 at today's table vs their +32). Top-10 overlap with plain value 76%.
| paired gain, as paid | 24-25 | 25-26 | 26-27 | pooled | 26-27 to Nov 8 / from Nov 9 |
|---|---|---|---|---|---|
| Std2 | +7 [0,14] | +9 [2,16] | -1 [-12,8] | +7 [2,11] | -5 / +0 |
| Flex3 | +7 [-1,16] | +6 [-2,14] | -6 [-17,5] | +5 [-1,10] | -3 / -7 |
| Flex4 | +8 [-8,23] | +11 [-5,27] | -0 [-32,31] | +9 [-1,20] | -19 / +9 |
| Flex5 | +13 | +24 | -5 | +16 [-1,33] | +63 / -33 |
Confirmed: no gain on 2026-27. The earlier-season gain is in-sample (effects learned on those rows, survivors chosen using validation). Shadow; do not wire.

## 8. Risk rows ($2 a slip, top 10, random, as paid)
| structure | slips/day | 24-25 | 25-26 | 26-27 [95%] | to Nov 8 | from Nov 9 | pooled [95%] | max DD 3 seasons / 25-26 / 26-27 | losing-day run, 2nd | losing days | drought | bankroll | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Std2 | 2.60 | -6 | +1 | +26 [5,48] | +31 | +23 | +2 [-5,8] | $138 / 90 / 28 | 7, 7 | 46% | 6 | $755 | shadow (misses 45% after Nov 9) |
| Flex3 | 1.44 | -10 | -3 | +22 [-1,45] | +23 | +21 | -2 [-9,4] | $109 / 69 / 18 | 8, 7 | 50% | 12 | $647 | reject |
| Flex4 | 1.03 | +5 | +8 | +73 [26,129] | +116 | +53 | +16 [3,29] | $62 / 60 / 20 | 10, 9 | 60% | 8 | $356 | ELECT SMALL |
| Flex5 | 0.62 | +0 | +7 | +67 [7,134] | +7 | +92 | +13 [-5,32] | $62 / 50 / 16 | 13, 10 | 69% | 13 | $448 | shadow (misses to Nov 8) |
| Flex6 | 0.37 | +0 | +61 | +105 [-21,264] | +23 | +136 | +44 [2,92] | $60 / 50 / 12 | 16, 13 | 78% | 16 | $407 | shadow (lottery shape, misses to Nov 8) |
Today's table applied to all seasons (pooled): Std2 +12, Flex3 +4, Flex4 +24, Flex5 +15, Flex6 +44. Std3-6 are not allowed on Underdog and are not proposed.
Rank-adjacent Flex4 as paid: +16 / +21 / +67, pooled +26 [8,44], max DD $70, losing-day run 15, drought 7.

## 9. If Flex-4 is wired
- Underdog, NBA, at lock: Lower only; main lines (regular, lower_payout, higher_payout; no alternates); side open, not special, not prediction.
- Score f2.1; rank by p_win x board multiplier; best leg per player; top 10.
- 4-pick Flex, four different teams and games, rank-adjacent order; on 3+ game days a game in at most one of the day's slips; at most 2 slips; ranks 11-20 only when the cap blocks; each player once.
- $2 a slip. Plan on about +16 (three seasons, as paid), not the 2026-27 +73.
- Read in the app first:
  1. 4-pick Flex, four 1.0x legs: both tiers (7.2 / 1.4 expected). If the top is 6x, do not elect (misses the 45% bar).
  2. A settled Flex with a multiplier leg that missed: paid tier = 1.4 x the hit legs' multipliers.
  3. The builder's per-leg multiplier equals the board multiplier used for ranking.
  4. First-half and first-quarter combo legs can go in a Flex, and how they settle.
- Demote if the next 100 slips are below zero.

## 10. Hand check
Three slips (2025-01-15, 2026-01-12, 2026-12-01), 12 legs, re-graded from period box scores: all leg statuses and the three payouts match (1.0, 0, 0).

## 11. Not done / limits
- No settled Flex entry with a missed multiplier leg was available.
- 263 legs stay ungraded; the period log needs filling after 2026-12-10 and x2_settle_legs needs first-half combo grading.
- The sig8 survivor screen itself was not re-run; only its chosen rule was rebuilt.
- The database path of the script has not been executed end to end; results come from the saved-query path.

## Appendix A. Full grid, as paid, rule H
Line: structure and top N | pairing (R random, K rank, S snake) with uses (1, 2): 2024-25 2025-26 2026-27[95%] pooled[95%]. Identical cells are merged. "-" = no slips.
```
std2 5 | R1: -11 1 33[6,64] 1[-7,9] | K1: -2 -3 26[-11,65] 2[-9,12] | S1: -12 -0 36[-3,76] -1[-11,10] | R2: -12 2 30[5,58] 0[-8,8] | K2: -2 -1 25[-7,60] 2[-7,12] | S2: -11 1 34[0,70] 0[-10,10]
std2 8 | R1: -6 0 29[6,56] 2[-5,8] | K1: 5 0 18[-12,51] 5[-4,13] | S1: -7 -4 48[19,80] 2[-7,10] | R2: -6 1 30[7,55] 2[-5,8] | K2: -6 -1 32[6,60] 1[-6,9] | S2: -7 -6 39[13,67] -0[-8,8]
std2 10 | R1: -6 1 26[5,48] 2[-5,8] | K1: 3 2 18[-9,47] 5[-4,13] | S1: -5 -3 37[6,70] 2[-7,10] | R2: -7 -0 27[8,47] 1[-5,6] | K2: -4 -0 27[5,49] 2[-5,8] | S2: -8 -6 27[5,50] -2[-8,5]
std2 12 | R1: -7 -0 25[7,43] 0[-5,6] | K1: 0 2 20[-3,43] 4[-3,10] | S1: -7 3 33[11,55] 3[-4,10] | R2: -7 -0 26[8,44] 1[-5,6] | K2: -7 -0 29[9,52] 1[-5,7] | S2: -6 -0 27[6,48] 1[-5,7]
std2 15 | R1: -9 0 17[3,33] -1[-6,3] | K1: -0 1 18[-2,39] 3[-3,9] | S1: -15 3 14[-3,32] -3[-9,3] | R2: -10 0 16[1,31] -2[-6,3] | K2: -9 -1 25[7,43] -1[-6,5] | S2: -10 1 13[-0,28] -2[-7,3]
std2 20 | R1: -11 1 12[-1,25] -3[-7,1] | K1: -3 1 15[-2,31] 1[-4,6] | S1: -13 7 18[2,35] 0[-5,5] | R2: -11 1 12[-1,25] -3[-6,1] | K2: -7 2 21[5,37] 1[-4,5] | S2: -12 4 13[-2,27] -2[-6,3]
flex3 5 | R1: -16 1 24[-8,58] -3[-13,6] | K1,S1: -16 -1 31[-14,81] -3[-16,10] | R2: -18 3 32[1,65] -2[-11,8] | K2,S2: -12 2 41[5,80] 2[-9,13]
flex3 8 | R1: -9 0 24[-0,50] -0[-8,8] | K1: -7 1 29[0,61] 2[-8,11] | S1: -14 6 18[-11,49] -1[-10,9] | R2: -9 1 25[0,51] 0[-7,8] | K2: -7 2 26[-3,58] 2[-7,12] | S2: -14 7 15[-14,46] -0[-10,9]
flex3 10 | R1: -10 -3 22[-1,45] -2[-9,4] | K1: -9 -0 25[-2,55] -0[-9,9] | S1: -8 -8 27[-1,58] -3[-12,6] | R2: -8 -4 23[0,47] -2[-8,5] | K2: -8 2 17[-10,45] -0[-8,8] | S2: -5 -9 16[-10,45] -4[-12,5]
flex3 12 | R1: -6 -4 23[3,45] -1[-8,5] | K1: -6 -1 25[-1,52] 1[-8,9] | S1: -2 -6 29[2,57] 0[-8,9] | R2: -6 -3 28[7,50] -0[-6,6] | K2: -7 2 20[-5,46] 1[-7,9] | S2: -2 -7 35[7,65] 1[-7,10]
flex3 15 | R1: -9 -3 15[-4,34] -3[-9,3] | K1: -8 -2 28[1,58] -0[-9,8] | S1: -3 -10 26[-5,60] -2[-10,7] | R2: -10 -3 15[-2,33] -3[-8,2] | K2: -8 -1 27[5,50] 0[-6,7] | S2: -7 -5 19[-1,41] -2[-8,4]
flex3 20 | R1: -14 -1 8[-7,23] -5[-10,-1] | K1: -11 -3 22[2,44] -3[-8,3] | S1: -14 -0 5[-14,25] -5[-11,0] | R2: -13 -2 8[-7,23] -5[-9,-1] | K2: -7 -0 19[-1,39] -0[-6,5] | S2: -15 1 7[-10,25] -5[-10,1]
flex4 5 | R1: -13 11 52[-29,149] 6[-15,29] | K1,S1: 6 18 67[-36,188] 19[-7,48] | R2: -14 13 48[-28,137] 7[-15,29] | K2,S2: 5 21 53[-37,159] 19[-7,46]
flex4 8 | R1: 1 10 66[14,125] 14[-0,29] | K1: 16 26 60[-15,150] 27[7,47] | S1: -1 26 59[-6,134] 20[1,37] | R2: 1 10 65[14,124] 14[-0,29] | K2: 14 26 60[-15,148] 26[6,46] | S2: -0 26 54[-7,124] 19[1,37]
flex4 10 | R1,R2: 5 8 73[26,129] 16[3,29] | K1: 16 21 67[-1,148] 26[8,44] | S1,S2: 1 18 66[9,134] 18[2,34] | K2: 16 21 67[-1,148] 25[8,43]
flex4 12 | R1: 3 11 66[25,112] 16[4,27] | K1: 14 22 61[-3,138] 24[7,41] | S1: -9 5 50[-5,110] 6[-9,22] | R2: 3 9 61[23,104] 14[3,25] | K2: 2 15 71[8,149] 18[2,34] | S2: -6 6 42[2,86] 6[-8,21]
flex4 15 | R1: 5 11 53[16,93] 14[4,26] | K1: 14 20 63[-1,137] 24[7,40] | S1: 0 4 65[8,129] 11[-4,28] | R2: 1 10 42[9,77] 11[1,21] | K2: 8 16 74[13,147] 21[5,36] | S2: -2 5 58[11,112] 10[-4,25]
flex4 20 | R1: -4 10 35[6,64] 8[-1,17] | K1: 14 21 57[-5,129] 23[7,40] | S1: 6 -9 40[-16,108] 4[-11,20] | R2: -8 7 25[1,50] 3[-4,11] | K2: -1 11 52[9,102] 12[0,23] | S2: -3 -4 31[-6,75] 2[-9,13]
flex5 5 | R1,K1,S1,R2,K2,S2: -57 94 122[-100,420] 37[-38,128]
flex5 8 | R1: -13 23 105[4,215] 19[-8,48] | K1,S1: -7 43 161[8,336] 39[-1,79] | R2: -13 21 99[4,206] 19[-8,48] | K2,S2: -9 41 146[7,311] 36[-2,75]
flex5 10 | R1: 0 7 67[7,134] 13[-5,32] | K1,K2: 4 29 124[2,260] 33[1,66] | S1,S2: 3 5 63[-29,168] 12[-13,40] | R2: 0 7 66[6,133] 13[-5,32]
flex5 12 | R1,R2: 11 9 65[15,122] 18[1,36] | K1,K2: 10 27 113[10,234] 32[3,63] | S1,S2: 4 11 56[-22,152] 15[-10,40]
flex5 15 | R1: 2 16 26[-10,64] 12[-3,27] | K1: 10 32 98[6,204] 32[5,61] | S1: -3 25 39[-25,122] 15[-9,42] | R2: 2 16 32[-4,71] 12[-1,26] | K2: 4 26 88[11,171] 25[2,50] | S2: -8 28 45[-15,119] 15[-6,39]
flex5 20 | R1: -5 13 15[-14,43] 6[-6,19] | K1: 15 30 91[3,188] 32[6,59] | S1: 11 -3 13[-36,71] 6[-14,27] | R2: -6 12 19[-10,48] 5[-6,17] | K2: 8 23 77[5,154] 24[2,48] | S2: 5 -9 23[-25,76] 2[-16,21]
flex6 5 | R1,K1,S1,R2,K2,S2: -
flex6 8 | R1: 52 172 238[-44,581] 136[38,251] | K1,S1: 74 247 274[-68,853] 183[46,347] | R2: 53 172 238[-44,581] 135[39,250] | K2,S2: 76 247 274[-68,853] 182[47,346]
flex6 10 | R1: 0 61 105[-21,264] 44[2,92] | K1,S1: 11 106 206[-37,607] 84[6,178] | R2: 0 61 95[-23,246] 43[1,89] | K2,S2: 11 106 184[-42,573] 82[6,173]
flex6 12 | R1,R2: 14 49 93[-3,222] 43[8,81] | K1,K2: 10 84 118[-46,395] 61[-1,132] | S1,S2: -6 19 41[-55,187] 13[-24,57]
flex6 15 | R1,R2: 17 41 62[-14,155] 35[10,63] | K1,K2: 38 67 115[-42,365] 63[6,128] | S1,S2: 26 14 77[-46,242] 29[-14,77]
flex6 20 | R1: -4 32 44[-5,96] 19[1,40] | K1: 25 70 110[-44,357] 57[3,119] | S1: -1 93 44[-74,280] 46[-4,107] | R2: -4 31 39[-7,89] 18[-0,38] | K2: 6 62 82[-31,232] 41[-2,89] | S2: 15 91 56[-65,255] 54[9,108]
```
