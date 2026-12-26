# X2 CORR7 R1 - correlation as a profit source, and an EV slip builder (2026-12-26)

## Verdict
- Nothing clears the bar: no combination that the owner's rules allow reaches >30% on 2026-27 while positive in 2025-26 with any reliability.
- Closest: Underdog Standard 2-pick, EV builder, top 3 a day: +5 / +20 / +14% by season, pooled +13% [+1,+24], 2.8 slips/day, max drawdown $100, losing run 7, drought 7, 46% losing days. Not elected: under the bar, 2026-27 interval [-15,+46], K picked after the fact (K=5 gives +1% on 2026-27, K=10 -2%, K=15 -1%).
- Correlation is large only for same-player pairs. Between different players |phi| <= 0.04, and pricing it adds no measurable ROI over independent EV.
- A data bug had been depressing Underdog and Betr, and promo lines had been inflating PrizePicks (section 1). Other studies that rank these legs should be re-checked.

Script `nba/research_x2_corr7.py` (v3, run 51908424885), table `nba_research.x2_corr7_out`. Fixed seeds, day-clustered bootstrap 2000.

## 1. Data defects (filtered in v3; no outcome used by any filter)
1. `x2_final2_v.p_win` is invalid for `double_double` stored with line -1 (Underdog 2024-26, Betr 2025-26): Over legs averaged p .62-.65 (397 at >= .62) and hit 46-49%. Removing line < 0 (1008 Underdog, 530 Betr legs, both sides) moved the Underdog development calibration slope from 0.41 to 1.17 and Betr from 0.55 to 1.16, and Underdog EV F4 K5 from -12% to +17%.
2. Discounted/promo lines stored as `line_type='regular'` in `x2_legs` (PrizePicks SGA points Over 0.5 on 2025-06-22; Giannis Over 25.5 next to a 31.5 market line on 2024-12-31). 104 PrizePicks legs removed, they hit 70%. PrizePicks EV P2 K5 went from +14% [-5,+34] to -5%.
3. Single discounted lines with no twin (p_mkt >= .62): 30 more PrizePicks legs removed in v3.
- To wire: treat scores on line < 0 as invalid; drop regular lines more than 1.0 from the consensus line when one player-prop-date has lines >= 1.5 apart (consensus = most books, then closest to mean20); drop regular PrizePicks lines with p_mkt >= .62. I did not check whether production does this.

## 2. Protocol
- Legs: side_status=1, playable, not alternate/goblin/demon/promo, not prediction market, combos excluded; PrizePicks specials 0 and 3, half-point lines only; Underdog 1.0x only. Official settlement by `settle_slip`, conservative mode.
- p = f2.1 p_win recalibrated on development (2024-25 and 2025-26 to 01-31). Sleeper/Fliff have no development season (pooled calibration) and stay overconfident on 2026-27: Sleeper p .49 vs hit .42, Fliff .47 vs .40. Underdog 2026-27 .56 vs .53.
- Pool: top 30 legs a day by p/break-even (14 for 5-6 legs, Sleeper Flex 10-14), max 2 per player; EV > 0; a leg in <= 2 slips, player <= 2, game <= ceil(0.4K); >= 2 teams; one leg per player per slip.
- 2026-27 has been read many times. About 1,200 builder cells and 190 stack cells over three runs, so isolated positive cells are expected by luck.
- Underdog 2024-26 boards store no modifiers: lines kept as 1.0x may include ones that were really adjusted, which would flatter those seasons. 2024-25 playability is unverified on all apps.

## 3. Pair correlation, Under-Under (Over-Over equal, Over-Under flips sign), excess in points over the product
| Pair type | PrizePicks | Underdog | Betr | Sleeper (26-27) | Fliff (26-27) |
|---|---|---|---|---|---|
| Same player, other prop: excess (phi, lift) | +10.5 (.42, 1.40) | +13.1 (.53, 1.49) | +10.7 (.43, 1.40) | +6.9 (.28, 1.25) | +7.3 (.29, 1.27) |
| Same team | -0.18 | -0.29 | -0.21 | -0.14 | -0.15 |
| Opponents | +0.05 | +0.14 | +0.18 | -0.08 | -0.06 |
| Teammates, favourite 12+ | -0.59 | -0.78 | -0.33 | -0.46 | -0.33 |
| Teammates, favourite 8-12 | -0.49 | -0.39 | -0.39 | -0.43 | -0.42 |
| Opponents, spread 8+ | +0.25 | +0.30 | +0.48 | +0.12 | +0.03 |
| Cross game (control) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

From the first run (unchanged by the filters beyond rounding): starter + bench teammates -0.4 to -0.6, two starters about 0; opponents in low-total games 0.0 to +0.2 (no support for "both Under in slow games"). Same-player lift is stable by season (PrizePicks 11.4 / 11.0 / 8.8 points, Underdog 13.5 / 12.5 / 10.0).

## 4. What the apps block or price down (X2_APP_RULES_OFFICIAL, X2_PAYQ_R1, pricing code)
- PrizePicks: 2+ teams; same player once except Stacks, whose page lists NFL/CFB/MLB/WNBA with "NBA coming soon". Same-game Power 2-pick modelled 2.8x.
- Underdog: opponents Standard x0.963; a same-team 2-pick becomes a prediction contract (not modelled); prediction legs not flex-enabled (159/159), prediction + fantasy 2-pick refused (28/28).
- Sleeper: 2+ teams; same-side same-game Max x0.85, Flex x0.95. Fliff: 2+ teams; same game 0.89^(k-1). Betr: 2+ teams; all-Less pays a lower table.
- A 2-pick of two teammates is therefore not playable, and same-player stacks are not confirmed for NBA.

## 5. Every app and structure
ROI %; maxDD in $ at stakes PrizePicks 5, Underdog 2, Betr 2, Sleeper 5, Fliff 10; LR longest losing-day run; DR longest run of days with no winning slip; LD% losing days. Fliff Flex is not offered. 4-6 pick slips are thin (about 2 a day), so their intervals are very wide.

### EV builder, K=5 slips a day

| App, structure | slips/day | ROI [95%] | 24-25 / 25-26 / 26-27 | maxDD $ | LR | DR | LD% |
|---|---|---|---|---|---|---|---|
| PrizePicks P2 | 2.5 | -10 [-39,+21] | +62/+46/-39 | 200 | 9 | 4 | 58 |
| PrizePicks P3 | 2.7 | +11 [-10,+31] | -13/+29/-17 | 210 | 14 | 16 | 64 |
| PrizePicks P4 | 2.3 | +12 [-42,+72] | +100/+103/-65 | 330 | 13 | 13 | 82 |
| PrizePicks P5 | 2.0 | +12 [-35,+68] | +40/+32/-51 | 360 | 31 | 31 | 91 |
| PrizePicks P6 | 2.0 | +15 [-48,+87] | +45/+25/-27 | 372 | 30 | 30 | 94 |
| PrizePicks F3 | 2.4 | -12 [-45,+23] | +20/+55/-39 | 135 | 15 | 15 | 68 |
| PrizePicks F4 | 2.4 | +5 [-14,+24] | +15/+14/-19 | 168 | 11 | 6 | 63 |
| PrizePicks F5 | 2.0 | +8 [-16,+33] | +6/+21/-23 | 314 | 12 | 10 | 67 |
| PrizePicks F6 | 2.0 | +19 [-22,+66] | +5/+40/-14 | 282 | 19 | 19 | 75 |
| Underdog P2 | 4.2 | +10 [+2,+19] | +4/+20/+1 | 122 | 8 | 5 | 53 |
| Underdog P3 (not allowed) | 4.1 | +10 [-3,+22] | +12/+15/-17 | 139 | 10 | 9 | 59 |
| Underdog P4 (not allowed) | 3.7 | +23 [+5,+42] | +31/+33/-36 | 186 | 19 | 19 | 69 |
| Underdog P5 (not allowed) | 2.2 | +46 [+5,+90] | +67/+63/-57 | 192 | 37 | 37 | 87 |
| Underdog P6 (not allowed) | 2.0 | +46 [-17,+116] | +76/+66/-66 | 208 | 42 | 42 | 93 |
| Underdog F3 | 2.8 | +3 [-7,+13] | +7/+4/-8 | 58 | 7 | 4 | 51 |
| Underdog F4 | 3.5 | +17 [+4,+30] | +22/+19/-6 | 144 | 13 | 6 | 62 |
| Underdog F5 | 2.2 | +7 [-13,+29] | +16/+11/-24 | 125 | 18 | 14 | 66 |
| Underdog F6 | 2.0 | +26 [-9,+67] | +45/+36/-57 | 151 | 24 | 17 | 76 |
| Betr P2 | 2.7 | +2 [-25,+28] | -/+22/-3 | 28 | 4 | 4 | 48 |
| Betr P3 | 3.1 | -12 [-29,+5] | -/-15/-8 | 195 | 9 | 9 | 67 |
| Betr P4 | 2.4 | +10 [-25,+47] | -/+1/+22 | 68 | 12 | 12 | 77 |
| Betr P5 | 2.2 | -3 [-42,+43] | -/+8/-34 | 189 | 21 | 21 | 89 |
| Betr P6 | 2.0 | -20 [-67,+35] | -/-12/-39 | 207 | 40 | 40 | 95 |
| Betr F3 | 2.5 | -5 [-25,+14] | -/-5/-5 | 32 | 4 | 8 | 52 |
| Betr F4 | 2.5 | -6 [-22,+12] | -/-12/+8 | 105 | 6 | 6 | 62 |
| Betr F5 | 2.2 | +2 [-19,+27] | -/+7/-10 | 74 | 13 | 6 | 66 |
| Betr F6 | 2.1 | -0 [-26,+32] | -/+6/-21 | 91 | 12 | 9 | 66 |
| Sleeper P2 | 4.5 | +5 [-27,+42] | -/-/+5 | 212 | 6 | 5 | 57 |
| Sleeper P3 | 4.3 | -18 [-68,+49] | -/-/-18 | 373 | 10 | 10 | 84 |
| Sleeper P4 | 3.9 | -42 [-99,+30] | -/-/-42 | 580 | 23 | 23 | 95 |
| Sleeper P5 | 2.4 | +50 [-100,+309] | -/-/+50 | 255 | 22 | 22 | 97 |
| Sleeper P6 | 2.1 | +21 [-100,+271] | -/-/+21 | 435 | 42 | 42 | 98 |
| Sleeper F3 | 3.8 | -10 [-36,+19] | -/-/-10 | 260 | 6 | 3 | 66 |
| Sleeper F4 | 3.0 | -17 [-57,+32] | -/-/-17 | 277 | 11 | 6 | 75 |
| Sleeper F5 | 2.1 | +23 [-54,+127] | -/-/+23 | 168 | 10 | 5 | 80 |
| Sleeper F6 | 2.0 | +37 [-79,+256] | -/-/+37 | 353 | 23 | 7 | 87 |
| Fliff P2 | 4.5 | -8 [-37,+29] | -/-/-8 | 325 | 9 | 9 | 56 |
| Fliff P3 | 3.9 | -41 [-79,+4] | -/-/-41 | 887 | 16 | 21 | 84 |
| Fliff P4 | 3.5 | -28 [-99,+94] | -/-/-28 | 840 | 24 | 24 | 94 |
| Fliff P5 | 2.1 | +17 [-100,+266] | -/-/+17 | 580 | 28 | 28 | 98 |
| Fliff P6 | 2.0 | +211 [-100,+841] | -/-/+211 | 560 | 28 | 28 | 98 |

### Current construction (top-10 legs by p/break-even, grouped at random)

| App, structure | slips/day | ROI [95%] | 24-25 / 25-26 / 26-27 | maxDD $ | LR | DR | LD% |
|---|---|---|---|---|---|---|---|
| PrizePicks P2 | 4.8 | -10 [-14,-6] | -12/-8/-8 | 1187 | 10 | 1 | 60 |
| PrizePicks P3 | 3.0 | -4 [-12,+4] | -7/-2/+0 | 586 | 12 | 3 | 64 |
| PrizePicks P4 | 2.0 | -15 [-26,-4] | -16/-11/-23 | 761 | 12 | 7 | 73 |
| PrizePicks P5 | 2.0 | -12 [-27,+5] | -21/+4/-34 | 782 | 17 | 8 | 77 |
| PrizePicks P6 | 1.0 | -15 [-39,+12] | -4/-28/-7 | 551 | 27 | 27 | 86 |
| PrizePicks F3 | 3.0 | -15 [-19,-10] | -18/-12/-12 | 1078 | 11 | 4 | 66 |
| PrizePicks F4 | 2.0 | -13 [-20,-5] | -14/-12/-13 | 647 | 9 | 2 | 65 |
| PrizePicks F5 | 2.0 | -6 [-16,+3] | -9/-2/-12 | 420 | 12 | 4 | 66 |
| PrizePicks F6 | 1.0 | -5 [-23,+14] | -3/-7/-3 | 433 | 19 | 8 | 80 |
| Underdog P2 | 4.8 | +5 [+0,+11] | +7/+7/-4 | 65 | 8 | 1 | 53 |
| Underdog P3 (not allowed) | 3.0 | +8 [-1,+17] | +6/+15/-11 | 76 | 15 | 3 | 59 |
| Underdog P4 (not allowed) | 2.0 | +6 [-6,+19] | +4/+16/-21 | 80 | 10 | 8 | 64 |
| Underdog P5 (not allowed) | 2.0 | +2 [-16,+20] | -2/+16/-34 | 119 | 14 | 9 | 73 |
| Underdog P6 (not allowed) | 1.0 | -5 [-27,+21] | -4/+6/-48 | 114 | 24 | 24 | 83 |
| Underdog F3 | 3.0 | -2 [-7,+2] | -3/+1/-10 | 105 | 9 | 1 | 57 |
| Underdog F4 | 2.0 | +1 [-8,+9] | +1/+4/-11 | 74 | 14 | 2 | 63 |
| Underdog F5 | 2.0 | -8 [-17,+3] | -11/+2/-29 | 164 | 15 | 3 | 69 |
| Underdog F6 | 1.0 | -4 [-21,+14] | -14/+13/-26 | 89 | 27 | 8 | 79 |
| Betr P2 | 4.8 | -8 [-15,-3] | -/-9/-6 | 210 | 10 | 1 | 61 |
| Betr P3 | 3.0 | -1 [-11,+10] | -/+0/-4 | 93 | 8 | 2 | 62 |
| Betr P4 | 2.0 | -1 [-18,+15] | -/+2/-13 | 96 | 18 | 5 | 65 |
| Betr P5 | 2.0 | -7 [-28,+15] | -/-8/-7 | 145 | 11 | 10 | 75 |
| Betr P6 | 1.0 | +7 [-21,+38] | -/+4/+14 | 84 | 19 | 19 | 76 |
| Betr F3 | 3.0 | -10 [-16,-3] | -/-10/-8 | 145 | 15 | 3 | 60 |
| Betr F4 | 2.0 | -2 [-13,+8] | -/-4/+1 | 80 | 11 | 2 | 61 |
| Betr F5 | 2.0 | +5 [-10,+20] | -/+7/-2 | 87 | 18 | 3 | 64 |
| Betr F6 | 1.0 | +4 [-16,+25] | -/+7/-5 | 47 | 11 | 6 | 74 |
| Sleeper P2 | 4.9 | -11 [-30,+10] | -/-/-11 | 297 | 6 | 1 | 66 |
| Sleeper P3 | 3.0 | -20 [-48,+11] | -/-/-20 | 301 | 20 | 4 | 79 |
| Sleeper P4 | 2.0 | -27 [-68,+22] | -/-/-27 | 282 | 21 | 21 | 82 |
| Sleeper P5 | 2.0 | -22 [-70,+45] | -/-/-22 | 324 | 22 | 22 | 84 |
| Sleeper P6 | 1.0 | -38 [-100,+65] | -/-/-38 | 215 | 43 | 43 | 97 |
| Sleeper F3 | 3.0 | -17 [-35,+4] | -/-/-17 | 208 | 5 | 2 | 70 |
| Sleeper F4 | 2.0 | -8 [-38,+25] | -/-/-8 | 170 | 5 | 4 | 67 |
| Sleeper F5 | 2.0 | -19 [-52,+21] | -/-/-19 | 231 | 13 | 3 | 77 |
| Sleeper F6 | 1.0 | +11 [-72,+143] | -/-/+11 | 154 | 17 | 6 | 84 |
| Fliff P2 | 4.9 | -12 [-30,+7] | -/-/-12 | 324 | 5 | 2 | 58 |
| Fliff P3 | 3.0 | -20 [-44,+10] | -/-/-20 | 361 | 5 | 4 | 67 |
| Fliff P4 | 2.0 | -55 [-79,-27] | -/-/-55 | 610 | 15 | 15 | 85 |
| Fliff P5 | 2.0 | -59 [-91,-7] | -/-/-59 | 648 | 17 | 17 | 93 |
| Fliff P6 | 1.0 | -94 [-100,-85] | -/-/-94 | 520 | 29 | 29 | 98 |

## 6. Comparisons (K=5)
- EV with correlation minus independent EV: 0.0 on PrizePicks P2/F3/F4, Underdog P2/F3, Fliff P2/P3; elsewhere within a few points and spanning zero, except Underdog P3 -10 [-19,-2]. No gain.
- EV builder minus current construction, pooled: Underdog F4 +16 [+5,+27], PrizePicks F4 +18 [+1,+35]; on 2026-27 +5 [-19,+31] and -6 [-26,+17]; PrizePicks P2 -31 [-60,+1] on 2026-27. Not a reliable upgrade.
- Against random slips from the same pool: Underdog F4 +22 [+10,+32], P2 +9 [+1,+17] pooled; on 2026-27 +2 [-23,+29] and +6 [-16,+26].
- Underdog by K (pooled / 2026-27): P2 K3 +13/+14, K10 +9/-2, K15 +9/-1; F4 K3 +18/-8, K10 +14/-15, K15 +9/-18; F3 K3 +4/-4, K10 +2/-10.
- Anti-correlated or no-same-game variants pass the screen only on 26-28 days (Betr F4/P3 K10 +34/+36%, PrizePicks P6/F6 +52/+41%), with intervals spanning zero: rejected.

## 7. Combined, all five apps (same structure everywhere; Fliff Flex not offered)
| Portfolio | slips/day | $ staked/day | ROI pooled [95%] | 24-25 / 25-26 / 26-27 | maxDD $ | LR | DR | LD% |
|---|---|---|---|---|---|---|---|---|
| P2 EV K5 | 5.9 | 19 | +3 [-9,+17] | +5/+22/-6 | 476 | 8 | 5 | 54 |
| P3 EV K5 | 7.8 | 25 | -4 [-19,+11] | +6/+16/-26 | 1426 | 11 | 7 | 62 |
| F3 EV K5 | 4.2 | 11 | -4 [-13,+6] | +7/+9/-14 | 385 | 7 | 4 | 54 |
| F4 EV K5 | 6.0 | 17 | +6 [-5,+16] | +20/+11/-12 | 392 | 11 | 3 | 62 |
| P4 EV K5 | 5.7 | 17 | -1 [-28,+41] | +34/+39/-33 | 1445 | 24 | 13 | 71 |
| P5 EV K5 | 4.7 | 16 | +23 [-19,+80] | +58/+33/+1 | 858 | 26 | 26 | 81 |
| P6 EV K5 | 4.6 | 16 | +53 [-33,+190] | +62/+24/+75 [-89,+358] | 1005 | 26 | 26 | 89 |
| F5 EV K5 | 4.7 | 14 | +8 [-8,+26] | +10/+15/-4 | 297 | 17 | 10 | 67 |
| F6 EV K5 | 4.4 | 13 | +20 [-9,+55] | +24/+30/-1 | 475 | 18 | 11 | 76 |
| P2 current | 13.1 | 47 | -7 [-11,-3] | -7/-5/-10 | 1671 | 10 | 0 | 58 |
| P3 current | 8.1 | 29 | -4 [-11,+3] | -4/+2/-14 | 740 | 10 | 1 | 60 |
| F3 current | 7.8 | 26 | -11 [-15,-8] | -14/-9/-13 | 1487 | 10 | 1 | 65 |
| F4 current | 5.2 | 17 | -8 [-14,-2] | -10/-7/-9 | 799 | 10 | 1 | 64 |
| Dev-selected mix (PP F4 K10, UD F4 K3, Betr F4 K15, Sleeper F4 K10, Fliff P2 K10) | 7.3 | 30 | +3 [-9,+16] | +22/+9/-3 | 596 | 10 | 3 | 61 |

P6 combined +75% on 2026-27 rests on rare jackpots (interval -89 to +358): not evidence.

## 8. Named stacks (frozen rules; pair + best other-game filler)
Definitions: starter = min10 >= 26; heavy favourite = team spread <= -8/-10/-12; low/high total = bottom/top development quartile (222.5 / 234); star = team's top mean10 points; secondary = other player with min10 >= 15. (a) and (c) pair teammates, so they exist only as 3-picks.

| PrizePicks stack | n (P3) | P3 pooled [95%] | P3 24-25 / 25-26 / 26-27 | F3 pooled |
|---|---|---|---|---|
| (a) two starter Unders, favourite 8+ | 1106 | 0 [-15,+16] | -16/+6/+31 | -16 |
| (a) favourite 10+ | 724 | -7 [-24,+12] | -36/+7/+39 | -19 |
| (a) favourite 12+ | 440 | +6 [-18,+30] | -33/+24/+71 (45 slips) | -14 |
| (b) both Under, low total | 843 | +3 [-14,+21] | -5/+6/+21 | -14 |
| (b) both Over, high total | 735 | -18 [-35,+1] | -3/-31/+2 | -26 |
| (c) star Under + secondary Over, questionable | 395 | +3 [-15,+22] | +9/-4/none | -9 |
| (c) same, back-to-back | 1000 | 0 [-15,+15] | -13/-3/+47 | -16 |

- (a) 8+, 10+, 12+ and (c) back-to-back have a +30% cell on 2026-27. Not elected: pooled intervals span zero, 2024-25 is negative, (c) b2b is negative in 2025-26, the teammate correlation is negative (no mechanism), Flex on the same legs loses.
- Underdog F3: (a) -11 to -12, (c) -4 questionable, -6 b2b. Betr F3: (a) -11 to -17. (b) on 2026-27: Underdog P3 -19 (low Under), -34 (high Over).
- (d) same-player Unders: not confirmed playable for NBA. (e) anti-correlated Flex: does not reliably cut losing days at equal ROI.

## 9. Worth wiring
1. The three data filters in section 1, then recalibrate.
2. No correlation bonus in slip ranking; do not add teammate Unders for correlation.
3. Nothing else from this study is elected. If the owner wants the closest candidate anyway: Underdog Standard 2-pick, 1.0x legs; p' from logit(p') = logit(be) + 0.018 + 1.167*(logit(p_win) - logit(be)); top 30 legs by p'/be (max 2 per player); all 2-team pairs with EV > 0 ranked by EV; take 3 a day, a leg in <= 2 slips, a player in <= 2, a game in <= 2.
4. If PrizePicks confirms NBA Stacks, reopen (d): joint rate 37% vs 27% independent; read the stack payout first.

## 10. Not done, limits
- Underdog same-team 2-pick contract not priced; Fliff same-game price is a bound; Sleeper/Fliff have one season.
- K = 3/10/15 computed for all cells but shown only where relevant (all in the output table).
- Goblin/demon and whole-line PrizePicks slips are outside this study.
- Pushes used: 4 of the 4 allowed (3 code versions, this report).
- Hand check (run v2, same settlement code): PP 2024-11-06 SGA O23.5 (28, W) + F.Wagner O9.5 reb_ast (14, W) paid 3.0; UD 2024-12-02 two double_double legs W+L paid 0; Sleeper 2026-11-02 two double_double legs L+L paid 0. All matched raw rows. (The UD pair is from the line -1 data since removed.)
