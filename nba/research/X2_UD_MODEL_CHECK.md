# X2: independent check of the Underdog "p3model" result (2026-12-23)

Script `nba/research_x2_udmodel_check.py` (workflow run 51330570118, WRITE=1). All numbers are in `nba_research.x2_udcheck_out`. Research only.

## Verdict

| rule | verdict |
|---|---|
| mix:under~L0, K10, 2-pick Standard, chunk | **Undetermined.** A small edge at today's payout table is possible. It is not proven, and it is negative for 2024-25 / 2025-26 at the tables then in force |
| 3-pick rebound-Under wheel, K10 and K16 | **Not supported.** "Positive in every period" depends on simulated pulls; without them 2024-25 is -9% to -11% even at today's table |
| fixed:edge\|unders, K16, 2-pick | **Not supported.** 2024-25 and 2026-27 B are negative without pulls |
| owner's bar (2026-27 > +30% to Nov 8, > +45% from Nov 9) | **Not met.** The 2-pick rule gives +11.8% (85 slips) and +9.1% (181 slips): short by about 18 and 36 points |

## 1. What the strategy is
- "mix:under~L0" is not one model. It is an ensemble of walk-forward base-band slots (no layer filters). The 7 Under slots are sl|ALL #1 and #2, rebounds #1 and #2, assists #2, threes #1, pts+ast #2. Each slot picks its rank key and position band again every month from 278 ranks.
- Leg score = best over slots of (-position + 0.001 x training ROI). Regular lines only. p_mkt not required.
- It is barely a model result: 0.6% of the 2-pick rule's legs come from a slot ranked by a plain model score (0% for the wheel). About 9% come from inverted ("neg_") ranks, not split by model vs other.
- K, size and composition: top K legs a day; chunk = consecutive disjoint slips; wheel = top leg in every slip; one leg per game, one per team; slips share at most one player. 3-pick Standard = rebound Unders only.
- Slot selection is walk-forward. The choice of pool, K, size and composition as "the result" was made after seeing all periods.
- In the brief, +10.1% / +12.1% are no-pull ROI, but the period figures +10/+28/+19/+13 include simulated pulls.

## 2. Reproduction (ROI %, today's table; periods 2024-25 / 2025-26 / 26-27 A / B)

| rule | version | slips | all | periods |
|---|---|---|---|---|
| 2-pick K10 chunk | stored (with pulls) | 1502 | 6.6 | 8.1 / 6.9 / 3.3 / 2.7 |
| | stored, no pulls | - | 5.8 | - |
| | mine, with pulls | 1525 | 9.1 | 8.1 / 6.9 / 0.0 / 25.4 |
| | mine, no pulls | 1653 | 7.9 | 5.9 / 8.6 / 11.8 / 9.1 |
| 3-reb wheel K16 | stored (with pulls) | 316 | 20.6 | 10.3 / 27.6 / 19.4 / 13.3 |
| | stored, no pulls | - | 10.1 | - |
| | mine, no pulls | 350 | 11.3 | -11.4 / 23.8 / 26.2 / 8.3 |
| 3-reb wheel K10 | stored (with pulls) | 305 | 19.7 | 10.3 / 26.4 / 19.4 / 13.3 |
| | mine, no pulls | 332 | 13.4 | -9.1 / 27.0 / 26.2 / 8.3 |
| edge Unders K16 2-pick | stored (with pulls) | 2987 | 4.0 | 2.9 / 4.3 / 15.6 / 1.0 |
| | mine, with pulls | 2993 | 4.0 | 2.9 / 4.3 / 15.7 / 1.0 |
| | mine, no pulls | 2993 | 2.2 | -0.6 / 4.1 / 23.0 / -7.1 |

- Grading: my grader re-grades the stored slips to the stored ROI in all four rules (0 unmatched slips, 0 mismatches against the pricing module).
- 2-pick rule: 1402 of 1502 slips identical; 2024-25 and 2025-26 match exactly. The 2026-27 differences are most likely the p_mkt fix (about 12:05 UTC), which came after the stored run (11:32-11:56). Not proven.
- Wheel: my "with pulls" run is wrong (25-28% ROI, not shown): its replacement leg did not enforce "rebound Under only". A local test on 4,000 random days shows no-pull construction identical to the engine (18,869 slips, 0 differences), and pull handling identical once that restriction is added. The pushed script was not changed.

## 3. Honest grading (no pulls, ROI %)
Past tables are those of X2_STRESS_R1 section 2: 2-pick 3x and 3-pick 6x before 2026-02-20, then 3.5x and 6.5x. Change dates are as assumed there. "hc" = 1.7% haircut on default 1.0 modifiers (83-87% of 2024-26 legs).

| rule | grading | all | 2024-25 | 2025-26 | 26-27 A | 26-27 B | 95% interval, all |
|---|---|---|---|---|---|---|---|
| 2-pick | today | 7.9 | 5.9 | 8.6 | 11.8 | 9.1 | 0.3 to 16.0 |
| | today + hc | 5.0 | 2.6 | 5.1 | 11.8 | 9.1 | -2.3 to 12.9 |
| | era | -1.2 | -8.0 | 0.1 | 11.8 | 9.1 | -8.4 to 6.4 |
| | **era + hc** | **-3.8** | -11.1 | -3.2 | 11.8 | 9.1 | -10.9 to 3.5 |
| wheel K16 | today | 11.3 | -11.4 | 23.8 | 26.2 | 8.3 | -11 to 36 |
| | **era + hc** | **0.7** | -22.8 | 11.6 | 26.2 | 8.3 | -20 to 23 |
| wheel K10 | era + hc | 2.8 | -20.8 | 14.6 | 26.2 | 8.3 | -18 to 25 |
| edge 2-pick | today | 2.2 | -0.6 | 4.1 | 23.0 | -7.1 | -3.2 to 7.8 |
| | **era + hc** | **-9.0** | -16.6 | -6.7 | 23.0 | -7.1 | -13.9 to -3.7 |

2026-27 pooled, 2-pick rule: +10.0% on 266 slips, interval -6.5 to +26.8. Wheel: +18.0% on 39 slips, -34 to +70.

One leg per game and one per team were enforced (0 violations).

### Mislinked Bovada legs (2026-10-20..11-04), era + hc, 2026-27 pooled ROI %
| rule | base | drop slips with a flagged leg | drop every slip with any reb/ast leg in the window |
|---|---|---|---|
| 2-pick | 10.0 | 10.4 (1 slip) | 7.3 (27 slips) |
| wheel K16 | 18.0 | 21.1 (1) | -7.1 (18 of 39) |
| edge 2-pick | 2.9 | 2.5 (2) | 3.2 (15) |

The flag found only 83 legs, while the audit counts 239 Underdog legs. It is therefore **incomplete** (the "superset" note in the output table is wrong); the last column is the safe upper bound on removal. Model probabilities were not refit. For the 2-pick and wheel rules, removing window model scores changes nothing.

## 4. Leg level (2-pick rule's legs)
| period | legs | hit % | break-even % then (era + hc) | excess pts (95%) | hit minus today's 53.45 |
|---|---|---|---|---|---|
| 2024-25 | 1098 | 55.2 | 58.7 | -3.5 (-6.0 to -1.0) | +1.7 |
| 2025-26 | 1578 | 55.6 | 57.0 | -1.4 (-4.1 to 1.2) | +2.1 |
| 26-27 A | 166 | 56.6 | 53.45 | +3.2 (-3.2 to 9.7) | +3.2 |
| 26-27 B | 350 | 53.7 | 53.45 | +0.3 (-3.8 to 4.0) | +0.3 |
| all | 3192 | 55.3 | 57.0 | -1.7 (-3.4 to 0.0) | +1.8 (0.3 to 3.5) |

All cuts below are against break-even at era + hc, all periods.

| prop | legs | excess pts | | p_mkt | legs | excess | | books | legs | excess |
|---|---|---|---|---|---|---|---|---|---|---|
| rebounds | 700 | -0.8 | | <=0.48 | 238 | -2.9 | | 0 | 380 | +2.2 |
| threes | 470 | -3.0 | | 0.48-0.52 | 1850 | -2.1 | | 1 | 291 | -0.1 |
| pts+ast | 374 | -5.1 | | 0.52-0.55 | 707 | -2.1 | | 2 | 269 | -4.4 |
| PRA | 274 | -1.1 | | >0.55 | 16 | negative | | 3-4 | 849 | -2.0 |
| assists | 232 | +0.7 | | | | | | 5+ | 1403 | -2.4 |
| points | 215 | -0.6 | | | | | | | | |

Line type: all regular, so there is no lower/higher-payout split.

| concentration (2-pick) | today | era + hc |
|---|---|---|
| total units | +130.5 | -63.5 |
| best 3 / best 5 days, units | 28 / 46 | 25 / 38 |
| ROI without best 5 days | 5.2% | -6.3% |
| top 5% of slips, units (total without them) | 207.5 (-77) | 207.2 (-271) |

Wheel K16 at today's table: without its best 3 days ROI is -1.2% (from +11.3%).

## 5. Neighbourhood (no pulls, today's table)
Grid: 27 pools x K 4..30 x 8 structures x chunk/wheel; cells with >=30 / 10 / 10 slips in 2025-26 / A / B: 9,247. "Positive 3" = positive in 2025-26, A and B.

| group | positive 3 |
|---|---|
| all cells | 3.9% (era + hc 2.8%) |
| mix:under / mix:all | 42% / 45% |
| 2-pick Std / 3-pick Std | 3.6% / 11.3% |
| 3 Flex / 4 Flex (owner's preferred) | 0.1% / 1.8% |
| mix:under 3 Flex / 4 Flex | 0% / 0% |
| 5 Std / 6 Std / 5 Flex / 6 Flex | 3.3% / 3.8% / 4.3% / 5.7% |
| chunk / wheel | 4.1% / 3.7% |
| Unders / all / Overs | 6.1% / 4.6% / 0% |
| m_blend, m_app, m_gbm, m_mktcal (any side) | 0% |
| e_blend U / e_app U / e_gbm U | 4.2% / 3.1% / 5.7% |

- 2-pick chunk, mix:under: positive in all four periods for every K from 6 to 30 (ROI falls from about 8% at K8-11 to 3% at K30). K4-5 lose 2025-26. This is a plateau along K only, and only at today's table: at era + hc every K loses overall.
- The wheel is the same slips for K>=16, so K is not independent evidence there.
- 21 cells meet the owner's bar in hindsight (sizes 5-6 only, in mix or e_blend pools).
- Choosing the cell each month from earlier results only lost money: -21% over all cells of size 2-4 (469 slips), -6.7% within mix:under (320 slips), today-vs-era note: graded at era + hc.

## 6. Nulls (ROI %, 2-pick rule)
Placebo: 200 shuffles of outcomes within day x prop x side x line type x multiplier bucket; slot selection and model are not refit. Random: 500 seeds of Unders with a model probability, same line types, structure and exposure.

| today's table | real | placebo mean (p) | random mean (p) |
|---|---|---|---|
| all | 7.9 | -1.4 (0.015) | -5.8 (0.002) |
| 2024-25 | 5.9 | 0.7 (0.20) | -5.9 (0.018) |
| 2025-26 | 8.6 | -2.4 (0.025) | -5.1 (0.006) |
| 26-27 A | 11.8 | -6.1 (0.13) | -5.8 (0.14) |
| 26-27 B | 9.1 | -1.0 (0.20) | -8.2 (0.054) |

The selection beats chance before any allowance for having picked the cell from thousands. Wheel K16: placebo p 0.08, random p 0.07, and it loses to both nulls in 2024-25.

## 7. Availability ('close' snapshot, median 34 min before tip)
Entry capture: median 158 min before tip (10th-90th percentile 89-339); late_capture 6.6%.

| 2-pick legs | same line | moved | gone |
|---|---|---|---|
| all | 75% | 12% | 13% |
| 2026-27 A / B | 84% / 78% | 15% / 20% | 1% / 2% |

| 2-pick slips | share | all, today | all, era + hc | 2026-27 |
|---|---|---|---|---|
| every leg still there | 56% | 4.2 | -7.8 | -4.5 |
| a leg moved or gone | 44% | 12.6 | 1.2 | 38.3 |

This split uses information from after entry, so it is not a tradable filter. It does say that 2026-27 profit sits in slips whose lines later moved or vanished: execution timing matters.

## 8. Risk, 2-pick rule (1u per slip)
| | 2026-27 (either table) | all seasons, today | all seasons, era + hc |
|---|---|---|---|
| slips / days with a slip | 266 / 59 | 1653 / 389 | 1653 / 389 |
| slips per slip day | 4.5 | 4.2 | 4.2 |
| losing days (share) | 31 (53%) | 204 (52%) | 222 (57%) |
| longest losing streak, days | 5 | 6 | 11 |
| max drawdown, u | 15.5 | 49 | 153 |
| longest drought, days | 17 | 178 | 748 |
| worst week / month, u | -8.5 / -0.5 | -19.5 / -41.5 | -21.3 / -54.3 |

ROI by month, today's table (%): 2024-12 -11, 2025-01 14, 02 16, 03 -1, 04 21, 05 -50 (7 slips), 10 39, 11 -33, 12 14, 2026-01 -1, 02 39, 03 23, 04 4, 05 9, 10 -1, 11 16, 12 9.

Wheel K16, 2026-27: 39 slips, 71% losing days, streak 6, drawdown 8u, drought 26 days; months +18, +41, -100 (4 slips). All seasons today: streak 13, drawdown 27u, drought 284 days.

## 9. Slips needed to confirm
One-sided 5% test, 80% power, day-clustered variance.

| rule | true ROI +5% | true ROI +10% |
|---|---|---|
| 2-pick (today's table) | 5,848 slips | 1,462 slips |
| wheel K16 (today's table) | 17,026 slips | 4,256 slips |

These should be new slips, because the rule was picked after seeing the existing ones. At 4.5 per slip day, +10% needs about 325 slip days and +5% about 1,300.

## If it is paper-traded (not staked)
Freeze: the Under slots of section 1, re-selected monthly from earlier data only, by the Phase 3 code; top K=10 a day; 2-pick Standard, consecutive disjoint slips; one leg per game, team and player; no leg reused; unknown team unused; leg gone before entry = next ranked unused leg of the same line type, else drop the slip; enter at the scoring snapshot (about 2.5 h before tip) and record the offered modifiers and payout table.
