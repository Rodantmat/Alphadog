# X2 candidate pack: Underdog regular-line Unders (2026-12-23)

Research only. Nothing is wired, nothing is placed. Script `nba/research_x2_ud_shadow.py` (pack: env `MODE=pack`, run 51480187221; numbers also in `nba_research.x2_ud_shadow_out`). Data through 2026-12-21, window-snapshot (pre-tip) board, no simulated pulls. 1u per slip; the owner's Underdog stake is $2 = 1u.

## 0. Verdict
- Rule `ud_mixU_std2_k10_v1` (2-pick Standard): 2026-27 +10.0% on 266 slips, interval -6.5 to +26.8. **Unproven.** Positive in 2025-26 and 2026-27 at today's table (+8.6 / +10.0) and, barely, at the table then in force (+0.1); negative with the 1.7% haircut on top (-3.2).
- The **3-pick Standard rebound-Under** variants (owner-approved form) also meet "positive in 2025-26 and 2026-27", at all pricings (era + haircut +8.8..+14.6 / +17.9..+24.3). But: only 37-39 slips in 2026-27, 71% losing days, without the best 3 days -20%, interval about -30 to +76, 2024-25 negative. Treat as equally unproven, higher variance.
- Every Flex variant and every 4-leg variant fails the rule in 2026-27.
- Nothing reaches the 30% (to Nov 8) / 45% (from Nov 9) bar with a usable sample: the rule gives +11.8 / +9.1, short by about 18 and 36 points. 3-pick K10 chunk gives +32.5 / +14.7 (short 30 points on the second leg of the bar).

## a. The frozen rule
**Leg universe.** Underdog `window` board snapshot (captured about 2.5-3 h before the first tip), built by the rules of `research_x2_legs_build.py`: latest capture before the day's first tip (an event with none takes its latest pre-tip capture, flagged late); playable rows only (`ud_line_flags`); no promo; no default-priced lines (captured multiplier required; 2024-26 backfilled regular 1.0 lines admitted); player name must resolve. **Under side, regular line (multiplier 1.0).** All prop markets on the board (points, rebounds, assists, combos, fantasy points, quarter/half lines).

**Seven Under slots** (level, prop, rank number): rebounds #1, rebounds #2, assists #2, threes #1, pts+ast #2, all-props #1, all-props #2.

**Monthly re-pick** (on the 1st of each month; data = every graded day strictly before it, from 2024-25 on):
1. For each of 278 rank keys (form, trailing, market, context; both directions), rank each day's legs inside the group; positions 1-100.
2. For each group and rank, take the position band (edges from 1,2,..10,11,13,15,16,20,21,25,26,30,31,40,41,50,51,75,76,100) with the highest profit / sqrt(legs), requiring >=40 legs, >=20 days at the band's first position, positive profit.
3. Keep the group's top two ranks (of the best 12) whose legs overlap by 60% or less: #1 and #2. At most 60 bands per month overall.
4. A slot can be empty in a month (no band qualifies).

**Current picks (rank: positions)**

| month | reb #1 | reb #2 | assists #2 | threes #1 | pts+ast #2 | all #1 | all #2 |
|---|---|---|---|---|---|---|---|
| 2026-10 | trh_opp_10 4-6 | shr10_opp_10 5-6 | shr10_pside_10 20 | disagree_hi 1 | e_gbm 6 | total_side 2-20 | trh_opp_10 2-4 |
| 2026-11 | shr10_opp_10 5-6 | trh_opp_10 4-6 | shr10_pside_10 20 | disagree_hi 1 | e_gbm 6 | total_side 2-20 | trk_player 2-31 |
| 2026-12 | shr10_opp_10 5-6 | trh_opp_10 4-6 | (empty) | shr10_lt_20 10 | (empty) | total_side 2-9 | trk_player 2-31 |

**Leg score** = max over the slots containing the leg of (-position + 0.001 x the band's training ROI, clipped to -1..5). Ties: fixed hash of date/player/prop/line/side.

**K and slips.** Top K = 10 legs of the day by score. 2-pick Standard. Chunk: walk the list, first legs that fit form slip 1, then the next unused form slip 2, until no full slip can be made. No single-leg slip.

**Exposure.** Per slip: one leg per game, one per team, one player once. A leg is used once a day. Two slips share at most one player, so **a player can appear in more than one slip with a different prop** (seen on 12-17, 12-18, 12-19, 12-20, 12-21). Legs with unknown team are unused.

**Entry time.** The moment of the window snapshot. The backtest and the shadow tracker price and grade exactly that board.

**Leg gone or moved at entry** (tested with the `close` snapshot, median 34 min before tip, as the latest possible placing time). Rule's legs, 2026-27: 84.6% same line, 11.7% moved to a better (higher) line, 2.1% worse, 1.7% gone. 2024-25: 79.2 / 3.1 / 3.1 / 14.6. 2025-26: 70.2 / 4.2 / 9.8 / 15.8.

| policy | pricing | slips 26-27 / all | ROI % 24-25 / 25-26 / 26A / 26B / 2026-27 | 26-27 u | losing days | streak | max DD | drought d |
|---|---|---|---|---|---|---|---|---|
| enter at window as built | today | 266 / 1653 | +5.9 / +8.6 / +11.8 / +9.1 / +10.0 | +26.5 | 31/59 | 5 | 15.5 | 17 |
| enter at window as built | era+hc | 266 / 1653 | -11.1 / -3.2 / +11.8 / +9.1 / +10.0 | +26.5 | 31/59 | 5 | 15.5 | 17 |
| drop the slip | today | 197 / 952 | +5.5 / +7.0 / -6.8 / +6.1 / +1.8 | +3.5 | 29/57 | 5 | 14.5 | 40 |
| drop the slip | era+hc | 197 / 952 | -12.8 / -4.7 / -6.8 / +6.1 / +1.8 | +3.5 | 29/57 | 5 | 14.5 | 40 |
| substitute next ranked leg, else drop | today | 263 / 1540 | +8.2 / +9.4 / -10.0 / +8.7 / +2.7 | +7.0 | 32/59 | 5 | 16.0 | 51 |
| substitute next ranked leg, else drop | era+hc | 263 / 1540 | -10.5 / -3.3 / -10.0 / +8.7 / +2.7 | +7.0 | 32/59 | 5 | 16.0 | 51 |
| keep at better line, else drop | today | 246 / 1082 | +4.8 / +6.7 / +3.7 / +8.8 / +7.3 | +17.9 | 30/59 | 4 | 14.5 | 15 |
| keep at better line, else drop | era+hc | 246 / 1082 | -13.3 / -4.7 / +3.7 / +8.8 / +7.3 | +17.9 | 30/59 | 4 | 14.5 | 15 |
| keep at better line, else substitute | today | 265 / 1560 | +5.3 / +5.0 / +0.9 / +10.4 / +7.4 | +19.5 | 29/59 | 4 | 15.5 | 16 |
| keep at better line, else substitute | era+hc | 265 / 1560 | -12.9 / -7.1 / +0.9 / +10.4 / +7.4 | +19.5 | 29/59 | 4 | 15.5 | 16 |

Frozen: enter at the snapshot time. If placing later, "keep at the closest better line, else substitute" lost least in 2026-27 (+7.4 vs +10.0), in line with the standing "adjust to the closest better line" rule; every late policy did worse in 2026-27 than entering at the snapshot.

## b. Rule by period
today = today's payout table (2-pick 3.5x); era = table then in force (3x before 2026-02-20); hc = 1.7% haircut on default 1.0 modifiers (2024-26 only). 2026-27 is identical under all four.

| pricing | period | slips | /playing day | units | $ at $2 | ROI % [95% day-block] | losing days | streak | max DD u | drought d | worst wk u | worst mo u | ROI w/o best 3 / 5 days | placebo p | random-leg p (mean ROI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| today | 2024-25 | 572 | 4.1 | +34.0 | +68 | +5.9 [-4.9, +17.3] | 74/141 (52%) | 5 | 25.5 | 37 | -11.0 | -12.0 | +2.2 / -0.2 | 0.204 | 0.014 (-6.2) |
| today | 2025-26 | 815 | 4.3 | +70.0 | +140 | +8.6 [-3.7, +21.4] | 99/189 (52%) | 6 | 49.0 | 105 | -19.5 | -41.5 | +5.2 / +3.4 | 0.025 | 0.002 (-11.2) |
| today | 26-27 to 11-08 | 85 | 4.5 | +10.0 | +20 | +11.8 [-24.7, +48.9] | 11/19 (58%) | 4 | 15.5 | 11 | -8.5 | -0.5 | -15.5 / -32.0 | 0.134 | 0.038 (-15.1) |
| today | 26-27 from 11-09 | 181 | 4.5 | +16.5 | +33 | +9.1 [-5.7, +22.9] | 20/40 (50%) | 5 | 11.0 | 17 | -1.5 | +7.0 | +0.0 / -5.1 | 0.184 | 0.002 (-20.3) |
| today | 2026-27 | 266 | 4.5 | +26.5 | +53 | +10.0 [-6.5, +26.8] | 31/59 (53%) | 5 | 15.5 | 17 | -8.5 | -0.5 | +2.2 / -2.3 | 0.114 | 0.002 (-18.6) |
| today | all | 1653 | 4.2 | +130.5 | +261 | +7.9 [+0.3, +16.0] | 204/389 (52%) | 6 | 49.0 | 178 | -19.5 | -41.5 | +6.3 / +5.2 | 0.015 | 0.002 (-10.7) |
| today+hc | 2024-25 | 572 | 4.1 | +14.8 | +30 | +2.6 [-7.9, +13.5] | 74/141 | 5 | 27.1 | 81 | -11.7 | -15.1 | -1.1 / -3.3 | - | - |
| today+hc | 2025-26 | 815 | 4.3 | +41.7 | +83 | +5.1 [-6.7, +17.4] | 99/189 | 6 | 53.3 | 123 | -19.9 | -44.0 | +1.9 / +0.1 | - | - |
| today+hc | all | 1653 | 4.2 | +83.0 | +166 | +5.0 [-2.3, +12.9] | 204/389 | 6 | 53.3 | 178 | -19.9 | -44.0 | +3.4 / +2.4 | - | - |
| era | 2024-25 | 572 | 4.1 | -46.0 | -92 | -8.0 [-17.3, +1.6] | 74/141 | 5 | 56.0 | 162 | -14.0 | -25.0 | -11.3 / -13.3 | - | - |
| era | 2025-26 | 815 | 4.3 | +0.5 | +1 | +0.1 [-11.5, +12.0] | 99/189 | 6 | 89.0 | 198 | -21.0 | -52.0 | -2.9 / -4.6 | - | - |
| era | all | 1653 | 4.2 | -19.0 | -38 | -1.1 [-8.4, +6.4] | 204/389 | 6 | 123.0 | 748 | -21.0 | -52.0 | -2.7 / -3.6 | - | - |
| era+hc | 2024-25 | 572 | 4.1 | -63.6 | -127 | -11.1 [-20.0, -1.8] | 85/141 | 6 | 70.6 | 162 | -14.7 | -27.9 | -14.2 / -16.2 | 0.199 | 0.014 (-21.2) |
| era+hc | 2025-26 | 815 | 4.3 | -26.4 | -53 | -3.2 [-14.4, +8.3] | 106/189 | 11 | 99.6 | 198 | -21.3 | -54.3 | -6.1 / -7.8 | 0.025 | 0.002 (-19.3) |
| era+hc | all | 1653 | 4.2 | -63.5 | -127 | -3.8 [-10.9, +3.5] | 222/389 | 11 | 152.8 | 748 | -21.3 | -54.3 | -5.4 / -6.2 | 0.015 | 0.002 (-19.8) |

(Era rows for 2026-27 equal the today rows.) Placebo: 200 shuffles of outcomes within day x prop x side x line type x multiplier. Random-leg: 500 seeds of regular Unders from the same day, same counts and structure.

2026-27 by month:

| month | slips | /day | units | ROI % [95%] | losing days | streak | max DD | ROI w/o best 3 |
|---|---|---|---|---|---|---|---|---|
| 2026-10 | 55 | 4.6 | -0.5 | -0.9 [-32.7, +45.8] | 7/12 | 4 | 15.5 | -37.8 |
| 2026-11 | 129 | 4.6 | +20.0 | +15.5 [-6.1, +41.2] | 14/28 | 4 | 5.0 | +1.3 |
| 2026-12 (to 21) | 82 | 4.3 | +7.0 | +8.5 [-44.3, +35.3] | 10/19 | 3 | 8.0 | -14.2 |

## c. Variants from the same pool
Q = positive in BOTH 2025-26 and 2026-27. ROI today: 24-25 / 25-26 / 26A / 26B / 2026-27. "K full" = the whole day's pool (about 30-40 legs). "No model ranks" drops the model scores from the rank keys (buildable live without a model refit).

| variant | slips all | /day 26-27 | ROI % today | today+hc 24-25 / 25-26 | era 24-25 / 25-26 | era+hc 24-25 / 25-26 | 26-27 u / $ | 26-27 95% | Q today | Q era | Q era+hc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2-pick K10 (RULE) | 1653 | 4.5 | +5.9 / +8.6 / +11.8 / +9.1 / +10.0 | +2.6 / +5.1 | -8.0 / +0.1 | -11.1 / -3.2 | +26.5 / +53 | -6.5, +26.8 | yes | yes | no |
| 2-pick K6 | 1015 | 2.7 | +6.0 / +2.4 / +29.8 / +6.9 / +14.6 | +2.7 / -0.9 | -7.8 / -6.3 | -10.8 / -9.4 | +22.5 / +45 | -1.7, +31.2 | yes | no | no |
| 2-pick K8 | 1346 | 3.6 | +9.2 / +5.0 / +17.6 / +9.9 / +12.5 | +5.7 / +1.6 | -5.2 / -3.5 | -8.3 / -6.7 | +26.5 / +53 | -0.9, +26.0 | yes | no | no |
| 2-pick K12 | 1906 | 5.4 | +3.5 / +7.4 / +6.4 / +15.1 / +12.3 | +0.2 / +3.9 | -10.2 / -1.0 | -13.2 / -4.3 | +39.0 / +78 | -4.3, +27.9 | yes | no | no |
| 2-pick K16 | 2401 | 7.1 | +4.3 / +5.9 / +11.1 / +11.5 / +11.4 | +1.0 / +2.5 | -9.5 / -2.6 | -12.5 / -5.9 | +47.5 / +95 | -0.9, +22.7 | yes | no | no |
| 2-pick K20 | 2850 | 8.6 | +3.3 / +4.6 / +7.4 / +8.9 / +8.5 | +0.1 / +1.2 | -10.3 / -4.3 | -13.3 / -7.5 | +43.0 / +86 | -4.5, +21.1 | yes | no | no |
| 2-pick K30 | 3488 | 12.4 | +2.2 / +2.4 / +9.8 / +5.9 / +6.9 | -1.0 / -0.8 | -11.2 / -6.3 | -14.2 / -9.4 | +50.5 / +101 | -2.7, +15.9 | yes | no | no |
| 2-pick K full | 4044 | 16.9 | +2.2 / +2.3 / +16.2 / +4.0 / +6.9 | -1.0 / -1.0 | -11.2 / -6.8 | -14.2 / -9.8 | +68.5 / +137 | -3.5, +17.0 | yes | no | no |
| 3-pick Std rebU K10 chunk | 284 | 1.3 | -2.7 / +21.9 / +32.5 / +14.7 / +24.3 | -7.5 / +16.3 | -10.6 / +15.7 | -15.2 / +10.3 | +9.0 / +18 | -29.7, +75.7 | yes | yes | yes |
| 3-pick Std rebU K16 chunk | 296 | 1.3 | -4.7 / +20.6 / +32.5 / +14.7 / +24.3 | -9.4 / +15.0 | -12.5 / +14.1 | -16.9 / +8.8 | +9.0 / +18 | -29.7, +75.7 | yes | yes | yes |
| 3-pick Std rebU K10 wheel | 332 | 1.4 | -9.1 / +27.0 / +26.2 / +8.3 / +17.9 | -13.6 / +21.1 | -16.5 / +20.2 | -20.8 / +14.6 | +7.0 / +14 | -34.3, +70.0 | yes | yes | yes |
| 3-pick Std rebU K16 wheel | 350 | 1.4 | -11.4 / +23.8 / +26.2 / +8.3 / +17.9 | -15.8 / +18.1 | -18.6 / +17.1 | -22.8 / +11.6 | +7.0 / +14 | -34.3, +70.0 | yes | yes | yes |
| 3 Flex K10 | 798 | 2.5 | +4.7 / -0.2 / -2.7 / -4.2 / -3.6 | +0.0 / -4.6 | -4.2 / -5.6 | -8.7 / -9.8 | -4.5 / -9 | -21.2, +12.3 | no | no | no |
| 3 Flex K12 | 930 | 2.9 | +4.2 / +3.8 / -9.3 / -4.2 / -6.0 | -0.4 / -0.7 | -4.7 / -1.5 | -9.1 / -5.9 | -8.9 / -18 | -19.6, +9.4 | no | no | no |
| 3 Flex K16 | 1184 | 3.8 | +0.8 / +5.2 / -1.2 / -13.9 / -9.8 | -3.6 / +0.6 | -7.8 / -0.2 | -12.0 / -4.7 | -19.6 / -39 | -21.8, +2.9 | no | no | no |
| 3 Flex K20 | 1377 | 4.7 | +1.8 / +5.0 / -7.6 / -9.3 / -8.8 | -2.7 / +0.4 | -6.9 / -0.7 | -11.2 / -5.2 | -21.8 / -44 | -20.9, +4.4 | no | no | no |
| 3 Flex K full | 2002 | 10.0 | +0.7 / +5.0 / -5.2 / -9.8 / -8.7 | -3.7 / +0.4 | -8.0 / -1.2 | -12.2 / -5.7 | -46.2 / -92 | -19.4, +1.8 | no | no | no |
| 4 Flex K12 | 473 | 1.6 | -4.5 / -7.9 / -2.2 / -11.0 / -8.0 | -10.2 / -13.4 | -10.5 / -14.4 | -15.7 / -19.3 | -5.4 / -11 | -41.1, +29.2 | no | no | no |
| 4 Flex K16 | 634 | 2.2 | -2.1 / -2.5 / +9.3 / -29.9 / -17.7 | -7.9 / -8.3 | -8.7 / -9.3 | -14.0 / -14.6 | -18.3 / -37 | -40.1, +8.0 | no | no | no |
| 4 Flex K20 | 754 | 2.7 | -1.1 / -3.2 / +12.3 / -23.5 / -13.8 | -7.0 / -9.0 | -7.6 / -9.2 | -13.0 / -14.5 | -17.8 / -36 | -35.1, +7.1 | no | no | no |
| 4 Flex K full | 1133 | 6.4 | -4.7 / +1.9 / +25.1 / -32.0 / -18.6 | -10.4 / -4.1 | -10.8 / -4.8 | -15.9 / -10.3 | -57.2 / -114 | -41.7, +5.7 | no | no | no |
| 2-pick K10 no model ranks | 1583 | 4.5 | -1.6 / +7.9 / +11.8 / +7.8 / +9.1 | -4.8 / +4.5 | -14.8 / -0.6 | -17.7 / -3.8 | +24.0 / +48 | -7.1, +25.9 | yes | no | no |
| 2-pick K10 no late captures | 1533 | 4.5 | +7.3 / +8.6 / +11.8 / +10.2 / +10.7 | +3.9 / +5.1 | -6.8 / +0.1 | -9.9 / -3.2 | +28.0 / +56 | -6.2, +28.0 | yes | yes | no |

K = 10 is the only 2-pick K with no model change that is not negative in 2025-26 at the table then in force, and only by 0.1 point: that is what a chosen-after-the-fact cell looks like.

### Risk, 2026-27 (same under every pricing)
| variant | slips | /day | ROI % | losing days | streak | DD u | drought d | worst wk / mo | w/o best 3 / 5 | placebo p | random p (mean) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2-pick K10 (RULE) | 266 | 4.5 | +10.0 | 31/59 (53%) | 5 | 15.5 | 17 | -8.5 / -0.5 | +2.2 / -2.3 | 0.114 | 0.002 (-18.6) |
| 2-pick K6 | 154 | 2.7 | +14.6 | 22/58 (38%) | 3 | 8.5 | 22 | -7.5 / +0.0 | +1.7 / -4.6 | 0.090 | 0.004 (-19.2) |
| 2-pick K8 | 212 | 3.6 | +12.5 | 28/59 (47%) | 4 | 11.5 | 25 | -4.5 / +4.0 | +3.5 / -1.0 | 0.109 | 0.002 (-19.0) |
| 2-pick K12 | 316 | 5.4 | +12.3 | 28/59 (47%) | 5 | 18.5 | 11 | -12.5 / -3.5 | +6.0 / +2.4 | 0.075 | 0.002 (-18.7) |
| 2-pick K16 | 417 | 7.1 | +11.4 | 22/59 (37%) | 4 | 13.5 | 10 | -10.0 / +2.5 | +5.9 / +2.8 | 0.050 | 0.002 (-18.9) |
| 2-pick K20 | 507 | 8.6 | +8.5 | 29/59 (49%) | 5 | 25.0 | 32 | -12.0 / -1.5 | +2.7 / -0.5 | 0.040 | 0.002 (-19.0) |
| 2-pick K30 | 733 | 12.4 | +6.9 | 26/59 (44%) | 4 | 29.5 | 26 | -4.5 / +4.0 | +1.6 / -1.3 | 0.020 | 0.002 (-19.0) |
| 2-pick K full | 1000 | 16.9 | +6.9 | 27/59 (46%) | 5 | 40.0 | 38 | -8.0 / +4.0 | +1.3 / -1.5 | 0.005 | 0.002 (-18.8) |
| 3-pick Std rebU K10 chunk | 37 | 1.3 | +24.3 | 20/28 (71%) | 6 | 8.0 | 26 | -1.0 / -3.0 | -19.7 / -53.4 | 0.323 | 0.040 (-29.2) |
| 3-pick Std rebU K16 chunk | 37 | 1.3 | +24.3 | 20/28 (71%) | 6 | 8.0 | 26 | -1.0 / -3.0 | -19.7 / -53.4 | 0.323 | 0.052 (-26.8) |
| 3-pick Std rebU K10 wheel | 39 | 1.4 | +17.9 | 20/28 (71%) | 6 | 8.0 | 26 | -2.0 / -4.0 | -24.3 / -56.5 | 0.353 | 0.068 (-27.2) |
| 3-pick Std rebU K16 wheel | 39 | 1.4 | +17.9 | 20/28 (71%) | 6 | 8.0 | 26 | -2.0 / -4.0 | -24.3 / -56.5 | 0.353 | 0.084 (-26.5) |
| 3 Flex K10 | 125 | 2.5 | -3.6 | 25/51 (49%) | 3 | 12.2 | 30 | -6.5 / -6.9 | -15.0 / -20.0 | 0.323 | 0.002 (-30.4) |
| 3 Flex K12 | 149 | 2.9 | -6.0 | 29/52 (56%) | 5 | 13.1 | 30 | -5.2 / -4.3 | -14.4 / -18.7 | 0.418 | 0.002 (-30.5) |
| 3 Flex K16 | 199 | 3.8 | -9.8 | 31/53 (58%) | 5 | 26.6 | 45 | -8.7 / -12.2 | -17.2 / -21.0 | 0.632 | 0.002 (-30.3) |
| 3 Flex K20 | 247 | 4.7 | -8.8 | 30/53 (57%) | 5 | 26.5 | 45 | -10.4 / -14.4 | -15.3 / -19.3 | 0.537 | 0.002 (-30.1) |
| 3 Flex K full | 529 | 10.0 | -8.7 | 33/53 (62%) | 9 | 64.6 | 38 | -24.3 / -37.5 | -15.2 / -18.7 | 0.443 | 0.002 (-30.3) |
| 4 Flex K12 | 68 | 1.6 | -8.0 | 30/42 (71%) | 6 | 14.4 | 38 | -7.0 / -4.9 | -39.4 / -52.3 | 0.522 | 0.028 (-34.5) |
| 4 Flex K16 | 103 | 2.2 | -17.7 | 37/47 (79%) | 7 | 27.2 | 47 | -9.8 / -17.0 | -38.0 / -51.5 | 0.741 | 0.060 (-34.5) |
| 4 Flex K20 | 129 | 2.7 | -13.8 | 35/47 (74%) | 12 | 27.9 | 38 | -10.9 / -11.1 | -30.0 / -40.4 | 0.721 | 0.018 (-34.0) |
| 4 Flex K full | 307 | 6.4 | -18.6 | 36/48 (75%) | 12 | 88.4 | 38 | -24.4 / -28.9 | -32.6 / -38.5 | 0.891 | 0.008 (-34.3) |
| 2-pick K10 no model ranks | 265 | 4.5 | +9.1 | 31/59 (53%) | 5 | 15.5 | 13 | -8.5 / -0.5 | +1.2 / -3.3 | 0.134 | 0.002 (-18.7) |
| 2-pick K10 no late captures | 261 | 4.5 | +10.7 | 30/58 (52%) | 5 | 15.5 | 17 | -8.5 / -0.5 | +2.8 / -1.7 | 0.090 | 0.002 (-19.2) |

### Risk, 2025-26, today's table
| variant | slips | /day | ROI % | losing days | streak | DD u | drought d | worst wk / mo | w/o best 3 / 5 | placebo p | random p (mean) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2-pick K10 (RULE) | 815 | 4.3 | +8.6 | 99/189 (52%) | 6 | 49.0 | 105 | -19.5 / -41.5 | +5.2 / +3.4 | 0.025 | 0.002 (-11.2) |
| 2-pick K6 | 489 | 2.6 | +2.4 | 86/186 (46%) | 9 | 26.0 | 81 | -14.5 / -15.5 | -2.3 / -4.4 | 0.224 | 0.022 (-10.9) |
| 2-pick K8 | 650 | 3.4 | +5.0 | 105/189 (56%) | 10 | 33.5 | 105 | -15.5 / -24.5 | +1.6 / -0.5 | 0.114 | 0.002 (-11.6) |
| 2-pick K12 | 971 | 5.1 | +7.4 | 91/189 (48%) | 6 | 51.5 | 105 | -22.0 / -40.5 | +4.3 / +2.7 | 0.015 | 0.002 (-11.3) |
| 2-pick K16 | 1286 | 6.8 | +5.9 | 86/189 (46%) | 6 | 53.5 | 105 | -24.0 / -36.5 | +3.5 / +2.0 | 0.015 | 0.002 (-11.3) |
| 2-pick K20 | 1593 | 8.4 | +4.6 | 92/189 (49%) | 9 | 47.5 | 56 | -25.0 / -27.5 | +2.3 / +0.9 | 0.015 | 0.002 (-11.4) |
| 2-pick K30 | 1972 | 10.4 | +2.4 | 97/189 (51%) | 9 | 61.5 | 66 | -27.5 / -38.5 | +0.0 / -1.3 | 0.040 | 0.002 (-11.2) |
| 2-pick K full | 2261 | 12.0 | +2.3 | 101/189 (53%) | 9 | 60.5 | 96 | -25.5 / -22.5 | -0.0 / -1.3 | 0.010 | 0.002 (-11.6) |
| 3-pick Std rebU K10 chunk | 153 | 1.4 | +21.9 | 86/113 (76%) | 9 | 29.5 | 155 | -5.5 / -8.5 | +1.7 / -9.2 | 0.030 | 0.006 (-20.2) |
| 3-pick Std rebU K16 chunk | 163 | 1.4 | +20.6 | 85/113 (75%) | 9 | 28.5 | 155 | -5.5 / -8.5 | +1.6 / -8.0 | 0.030 | 0.002 (-20.9) |
| 3-pick Std rebU K10 wheel | 178 | 1.6 | +27.0 | 84/113 (74%) | 9 | 24.5 | 123 | -6.0 / -8.0 | +1.5 / -10.2 | 0.015 | 0.002 (-20.7) |
| 3-pick Std rebU K16 wheel | 193 | 1.7 | +23.8 | 84/113 (74%) | 9 | 27.0 | 148 | -6.0 / -8.0 | +1.4 / -9.5 | 0.010 | 0.002 (-21.5) |
| 3 Flex K10 | 364 | 2.2 | -0.2 | 77/163 (47%) | 7 | 17.3 | 105 | -7.1 / -10.2 | -4.2 / -6.9 | 0.050 | 0.002 (-19.0) |
| 3 Flex K12 | 439 | 2.6 | +3.8 | 80/166 (48%) | 8 | 16.2 | 82 | -7.0 / -11.4 | +0.0 / -2.2 | 0.020 | 0.002 (-19.1) |
| 3 Flex K16 | 598 | 3.6 | +5.2 | 83/167 (50%) | 8 | 18.0 | 44 | -9.0 / -13.0 | +1.5 / -0.5 | 0.005 | 0.002 (-19.0) |
| 3 Flex K20 | 710 | 4.3 | +5.0 | 81/167 (49%) | 8 | 20.3 | 39 | -11.4 / -14.4 | +1.9 / +0.2 | 0.005 | 0.002 (-19.3) |
| 3 Flex K full | 1024 | 6.1 | +5.0 | 82/167 (49%) | 5 | 23.1 | 38 | -13.7 / -9.6 | +1.9 / +0.3 | 0.005 | 0.002 (-19.3) |
| 4 Flex K12 | 200 | 1.5 | -7.9 | 93/130 (72%) | 8 | 24.6 | 186 | -7.9 / -15.1 | -19.5 / -26.7 | 0.393 | 0.072 (-20.5) |
| 4 Flex K16 | 296 | 2.1 | -2.5 | 107/143 (75%) | 13 | 25.5 | 105 | -8.4 / -18.3 | -16.3 / -22.3 | 0.338 | 0.008 (-21.0) |
| 4 Flex K20 | 362 | 2.4 | -3.2 | 110/148 (74%) | 12 | 30.5 | 106 | -9.7 / -22.9 | -14.5 / -20.7 | 0.328 | 0.004 (-20.7) |
| 4 Flex K full | 543 | 3.6 | +1.9 | 104/150 (69%) | 8 | 42.4 | 106 | -19.8 / -21.3 | -6.9 / -11.9 | 0.080 | 0.002 (-20.9) |
| 2-pick K10 no model ranks | 817 | 4.3 | +7.9 | 99/189 (52%) | 6 | 54.5 | 106 | -19.5 / -41.5 | +4.6 / +2.7 | 0.030 | 0.002 (-11.3) |
| 2-pick K10 no late captures | 815 | 4.3 | +8.6 | 99/189 (52%) | 6 | 49.0 | 105 | -19.5 / -41.5 | +5.2 / +3.4 | 0.025 | 0.002 (-11.4) |

### Risk, 2024-25, today's table
| variant | slips | /day | ROI % | losing days | streak | DD u | drought d | worst wk / mo | w/o best 3 / 5 | placebo p | random p (mean) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2-pick K10 (RULE) | 572 | 4.1 | +5.9 | 74/141 (52%) | 5 | 25.5 | 37 | -11.0 / -12.0 | +2.2 / -0.2 | 0.204 | 0.014 (-6.2) |
| 2-pick K6 | 372 | 2.6 | +6.0 | 61/141 (43%) | 5 | 18.0 | 59 | -7.5 / -9.0 | +0.7 / -2.1 | 0.338 | 0.070 (-6.0) |
| 2-pick K8 | 484 | 3.4 | +9.2 | 73/141 (52%) | 5 | 18.0 | 45 | -7.0 / -3.5 | +4.6 / +1.8 | 0.129 | 0.024 (-5.8) |
| 2-pick K12 | 619 | 4.4 | +3.5 | 75/141 (53%) | 5 | 26.0 | 41 | -11.0 / -11.5 | -0.1 / -2.1 | 0.229 | 0.046 (-6.5) |
| 2-pick K16 | 698 | 5.0 | +4.3 | 71/141 (50%) | 5 | 26.5 | 58 | -11.0 / -15.0 | +1.1 / -0.8 | 0.209 | 0.026 (-6.9) |
| 2-pick K20 | 750 | 5.3 | +3.3 | 71/141 (50%) | 5 | 26.5 | 58 | -11.0 / -15.0 | +0.1 / -1.7 | 0.214 | 0.030 (-6.9) |
| 2-pick K30 | 783 | 5.6 | +2.2 | 72/141 (51%) | 5 | 28.5 | 71 | -11.0 / -15.0 | -1.2 / -2.9 | 0.264 | 0.024 (-7.1) |
| 2-pick K full | 783 | 5.6 | +2.2 | 72/141 (51%) | 5 | 28.5 | 71 | -11.0 / -15.0 | -1.2 / -2.9 | 0.264 | 0.030 (-7.4) |
| 3-pick Std rebU K10 chunk | 94 | 1.3 | -2.7 | 57/72 (79%) | 13 | 20.5 | 95 | -8.5 / -7.5 | -20.9 / -33.7 | 0.582 | 0.563 (+2.7) |
| 3-pick Std rebU K16 chunk | 96 | 1.3 | -4.7 | 57/72 (79%) | 13 | 20.5 | 95 | -8.5 / -7.5 | -22.6 / -35.2 | 0.597 | 0.609 (+1.5) |
| 3-pick Std rebU K10 wheel | 115 | 1.6 | -9.1 | 56/72 (78%) | 13 | 21.0 | 95 | -8.0 / -9.0 | -28.0 / -38.8 | 0.672 | 0.647 (+0.2) |
| 3-pick Std rebU K16 wheel | 118 | 1.6 | -11.4 | 56/72 (78%) | 13 | 23.0 | 95 | -9.0 / -9.0 | -29.9 / -40.5 | 0.692 | 0.701 (-0.7) |
| 3 Flex K10 | 309 | 2.6 | +4.7 | 55/121 (45%) | 4 | 11.5 | 51 | -5.0 / -6.7 | +0.2 / -2.8 | 0.075 | 0.006 (-13.8) |
| 3 Flex K12 | 342 | 2.8 | +4.2 | 55/121 (45%) | 4 | 13.1 | 45 | -4.9 / -6.3 | +0.2 / -2.3 | 0.065 | 0.006 (-13.2) |
| 3 Flex K16 | 387 | 3.2 | +0.8 | 59/121 (49%) | 4 | 16.4 | 51 | -6.3 / -13.2 | -2.8 / -4.9 | 0.104 | 0.002 (-13.8) |
| 3 Flex K20 | 420 | 3.5 | +1.8 | 58/121 (48%) | 4 | 16.1 | 82 | -5.3 / -8.8 | -1.9 / -4.0 | 0.055 | 0.002 (-13.5) |
| 3 Flex K full | 449 | 3.7 | +0.7 | 59/121 (49%) | 4 | 16.1 | 88 | -7.8 / -13.4 | -2.8 / -4.8 | 0.065 | 0.006 (-13.7) |
| 4 Flex K12 | 205 | 1.9 | -4.5 | 80/110 (73%) | 8 | 27.2 | 99 | -9.9 / -12.7 | -17.5 / -23.9 | 0.532 | 0.192 (-13.8) |
| 4 Flex K16 | 235 | 2.1 | -2.1 | 80/111 (72%) | 9 | 20.6 | 51 | -10.8 / -8.6 | -13.1 / -18.5 | 0.428 | 0.138 (-13.8) |
| 4 Flex K20 | 263 | 2.4 | -1.1 | 76/111 (68%) | 9 | 18.2 | 51 | -12.8 / -8.6 | -10.9 / -16.0 | 0.418 | 0.114 (-14.1) |
| 4 Flex K full | 283 | 2.5 | -4.7 | 78/111 (70%) | 9 | 26.3 | 51 | -12.8 / -8.6 | -13.9 / -18.6 | 0.527 | 0.160 (-14.9) |
| 2-pick K10 no model ranks | 501 | 3.6 | -1.6 | 80/141 (57%) | 9 | 28.0 | 162 | -15.5 / -12.0 | -6.1 / -9.0 | 0.562 | 0.267 (-5.8) |
| 2-pick K10 no late captures | 457 | 3.7 | +7.3 | 64/122 (52%) | 5 | 21.5 | 59 | -11.5 / -10.0 | +2.6 / -0.1 | 0.234 | 0.028 (-5.6) |

### Table then in force + haircut: ROI % / losing days / streak / max DD / drought
| variant | 2025-26 | 2024-25 |
|---|---|---|
| 2-pick K10 (RULE) | -3.2 / 106/189 / 11 / 99.6 / 198 | -11.1 / 85/141 / 6 / 70.6 / 162 |
| 2-pick K6 | -9.4 / 117/186 / 10 / 54.0 / 199 | -10.8 / 94/141 / 6 / 40.3 / 162 |
| 2-pick K8 | -6.7 / 117/189 / 11 / 74.7 / 199 | -8.3 / 94/141 / 12 / 42.1 / 162 |
| 2-pick K12 | -4.3 / 105/189 / 11 / 109.2 / 199 | -13.2 / 89/141 / 6 / 84.6 / 162 |
| 2-pick K16 | -5.9 / 113/189 / 9 / 129.4 / 202 | -12.5 / 90/141 / 12 / 90.1 / 162 |
| 2-pick K20 | -7.5 / 110/189 / 9 / 137.8 / 202 | -13.3 / 89/141 / 12 / 102.5 / 162 |
| 2-pick K30 | -9.4 / 112/189 / 9 / 209.5 / 202 | -14.2 / 90/141 / 12 / 114.2 / 162 |
| 2-pick K full | -9.8 / 113/189 / 9 / 242.6 / 202 | -14.2 / 90/141 / 12 / 114.2 / 162 |
| 3-pick Std rebU K10 chunk | +10.3 / 86/113 / 9 / 37.5 / 176 | -15.2 / 57/72 / 13 / 22.7 / 95 |
| 3-pick Std rebU K16 chunk | +8.8 / 85/113 / 9 / 37.9 / 176 | -16.9 / 57/72 / 13 / 24.3 / 95 |
| 3-pick Std rebU K10 wheel | +14.6 / 85/113 / 9 / 34.9 / 176 | -20.8 / 56/72 / 13 / 27.9 / 127 |
| 3-pick Std rebU K16 wheel | +11.6 / 84/113 / 9 / 38.1 / 174 | -22.8 / 56/72 / 13 / 30.9 / 127 |
| 3 Flex K10 | -9.8 / 99/163 / 8 / 39.3 / 188 | -8.7 / 80/121 / 6 / 32.4 / 144 |
| 3 Flex K12 | -5.9 / 99/166 / 8 / 34.0 / 188 | -9.1 / 78/121 / 6 / 36.9 / 147 |
| 3 Flex K16 | -4.7 / 101/167 / 10 / 46.0 / 188 | -12.0 / 80/121 / 7 / 52.2 / 147 |
| 3 Flex K20 | -5.2 / 99/167 / 16 / 46.7 / 188 | -11.2 / 79/121 / 7 / 52.8 / 147 |
| 3 Flex K full | -5.7 / 96/167 / 8 / 62.9 / 191 | -12.2 / 79/121 / 8 / 60.7 / 147 |
| 4 Flex K12 | -19.3 / 96/130 / 11 / 39.4 / 186 | -15.7 / 81/110 / 8 / 38.3 / 107 |
| 4 Flex K16 | -14.6 / 109/143 / 13 / 43.7 / 183 | -14.0 / 81/111 / 9 / 37.0 / 147 |
| 4 Flex K20 | -14.5 / 111/148 / 12 / 52.3 / 186 | -13.0 / 78/111 / 10 / 38.1 / 147 |
| 4 Flex K full | -10.3 / 106/150 / 12 / 63.0 / 186 | -15.9 / 79/111 / 10 / 49.1 / 147 |
| 2-pick K10 no model ranks | -3.8 / 106/189 / 11 / 104.5 / 198 | -17.7 / 98/141 / 9 / 92.2 / 162 |
| 2-pick K10 no late captures | -3.2 / 106/189 / 11 / 99.6 / 198 | -9.9 / 76/122 / 6 / 48.9 / 162 |

## d. Strength of evidence and distance from the bar
- The 2026-27 interval includes zero (-6.5 to +26.8). Without the best 3 days +2.2%, without the best 5 -2.3%.
- The cell (pool, K, size, chunk) was chosen after seeing every period. Only the monthly slot picks are walk-forward.
- Choosing the cell month by month from earlier results only, within this pool, lost 6.7% (X2_UD_MODEL_CHECK.md section 5).
- Confirming a true +10% needs about 1,460 NEW slips (about 325 playing days); +5% about 5,850 (about 1,300 days).
- Beats random Unders and outcome shuffles over all periods (p 0.002 / 0.015), before any allowance for thousands of cells tried. In 2026-27 alone the shuffle test is p 0.11.
- Bar: 30% to Nov 8 and 45% from Nov 9. Rule: 11.8 and 9.1.
- 2026-10-20..11-04 had mislinked Bovada lines; dropping every possibly affected slip gives 2026-27 +7.3 (X2_UD_MODEL_CHECK.md).

## e. What wiring would require (nothing changed here)
| input | table / source | pre-tip at P3 time? |
|---|---|---|
| Underdog board | nba_market.board_snapshots, label window | yes: P3's own capture (Dec slates: about 21:20 UTC, 1-4 h before first tip) |
| hidden rungs | nba_market.ud_line_flags, window | yes, written with the capture |
| book prices (p_mkt) | board_snapshots, book rows, window | yes |
| game total / spread (slot all #1 uses the total) | nba_market.game_lines_snapshots | yes, from the MORNING label; no usable window game lines in 2026-27 |
| form and trailing | nba_stats.player_game_log(+postseason), repo quarter files | yes, through yesterday (needs the previous day ingested) |
| names, teams, calendar | nba_ref.player_name_map, nba_ref.teams, nba_calendar.games | yes |
| graded board history | nba_research.x2_legs (ends 12-21; the script reads newer days from the boards) | a maintained daily history table would be needed |
| model scores | nba_research.x2_model_p | not produced live. 11 of 131 slot-months used a model rank (2026-10/11 pts+ast; none in 2026-12). A later month may pick one again |

Runtime about 2-3 minutes in GitHub Actions. A live version would need: the monthly pick stored, a board-to-slips step after P3's capture, Underdog 2-pick Standard rows for the screen, and the same grading. That is a change to production and needs the owner's go-ahead.
