# X2 ALT R1: are the apps' prices on non-standard lines wrong enough to bet? (research only, 2026-12-24)

Script `nba/research_x2_alt.py` (workflow `nba-research-run.yml`, env `STAGE=sample|all`). Results `nba_research.x2_alt_out` (section + jsonb, about 1-2 MB).
Run 1 (51620617565): models base / market / both. Run 2: same code plus model `raw`, added AFTER seeing run 1 (robustness, not pre-specified). The table holds run 2.

## Verdict
- No app's non-standard pricing is shown to be beatable. No cell survives Holm correction in any app.
- PrizePicks goblin/demon "winners" exist only on MODELLED multipliers and are an artifact (test below). On captured multipliers: zero surviving cells.
- Underdog, Sleeper and Fliff: nothing beyond noise. One weak forward-track candidate: Fliff Unders on steals/blocks/stocks picked by the raw baseline.

## Data used (graded, non-standard legs; 1,621,544 of 1,631,262 usable legs matched the baseline)
| app | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| PrizePicks captured (demon / goblin) | 0 | 0 | 12,518 / 8,284 (57 days) |
| PrizePicks modelled (demon / goblin) | 104,487 / 66,507 | 314,300 / 221,412 | 145,231 / 104,713 |
| PrizePicks no multiplier, dropped | 11,183 | 29,425 | 58,577 |
| Underdog lower+higher payout | 125,233 price-derived + 1,026 captured | 118,013 captured | 124,494 captured |
| Sleeper regular+alternate | - | - | 205,224 captured |
| Fliff pick'em | - | - | 79,820 captured |
| Betr | no multiplier stored: not testable | | |

No `default` multiplier rows exist among non-standard PrizePicks/Underdog legs; the script excludes `default` anyway.

## Method
- Probability: x2_base2 distribution at the exact line, then logistic recalibration per app x line type fitted on earlier months only (`base`); uncalibrated (`raw`); de-vigged sharp `p_mkt`; `both` = the lower of base and market.
- Break-even: the leg placed with n-1 neutral standard legs, each at that structure's own break-even, for every structure 2-6 (conservative `slip_payout`); the best structure is used. Edge = probability - break-even.
- Flat ROI = won x multiplier x base - 1 (base 1.845 PrizePicks, 1.871 Underdog, 1 for Sleeper/Fliff). `roi_be` = won / best break-even - 1 is also stored.
- Controls, within day x type x side x 5% multiplier bin: random leg (pool average) and shuffled outcomes (analytic mean and variance). Survivor = ROI > 0 and above both controls in BOTH periods, n >= 50 and 10+ days each.
- Periods: PrizePicks and Underdog 2025-26 v 2026-27 (2024-25 is extra); Sleeper, Fliff and PrizePicks-captured: 10-20..11-20 v 11-21..12-22 of 2026-27 (one season only).
- Thresholds are a fixed grid (edge > 0, .02, .05, .10), not tuned. Chance level = the whole search repeated on 20 shuffled worlds.

## Multiple testing
| set | cells (run 1) | survivors run 1 | chance mean / max | survivors run 2 (with raw, cells) | chance mean / max | Holm .05 |
|---|---|---|---|---|---|---|
| PP all (mostly modelled) | 168 | 18 | 0.05 / 1 | 29 (258) | 0.05 / 1 | 0 |
| PP captured only | 77 | 0 | 0.2 / 1 | 0 (105) | 0.55 / 2 | 0 |
| Underdog | 188 | 2 | 0.85 / 4 | 6 (342) | 0.95 / 4 | 0 |
| Sleeper | 299 | 1 | 0.2 / 1 | 2 (470) | 0.65 / 2 | 0 |
| Fliff | 160 | 5 | 1.9 / 8 | 13 (259) | 3.35 / 8 | 0 |

Benjamini-Hochberg 10%: 3 PrizePicks-modelled cells in run 1, none anywhere in run 2. Cells are nested across thresholds, so counts overstate the number of findings.

## Why the PrizePicks survivors are not real
All are demon Overs chosen mainly by the market or raw probability, with 0% captured multipliers in 2025-26 and at most about 20% (mostly under 3%) in 2026-27. Examples (flat ROI, legs): market edge > 0, threes: +13.7% (1,795, ~8.6/day) and +20.0% (402, ~7/day); all demon Overs: +1.9% (4,920) and +19.2% (624).
Direct test on captured legs (2026-27, demon Over, select p_mkt x MODELLED multiplier x 1.845 >= 1.00): 77 legs on 9 days, mean multiplier modelled 2.03 v real 1.58, ROI +12.1% modelled v **-9.9% real**. Selecting on modelled value picks the legs where the model overstates the payout. At >= 1.10 (29 legs, 4 days): +47.7% v +9.7%. Threes only, >= 1.00: 51 legs, +28.6% v +0.4%.

## Goblins and demons
Captured multipliers, 2026-27, Over, flat ROI (first / second half):
| prop | demon | goblin |
|---|---|---|
| points | -41.9 (-42 / -42), n 2,110 | -7.1 (-7 / -7), n 1,215 |
| rebounds | -38.0 (-41 / -33), 881 | -1.4 (-5 / +2), 518 |
| assists | -14.1 (-16 / -12), 698 | -0.8 (+6 / -6), 386 |
| threes | -24.0 (-37 / -15), 735 | -6.0 (-5 / -6), 674 |
| points combos | -33.9 (-34 / -34), 7,491 | -5.1 (-7 / -2), 4,979 |

- Both are priced against the player; demons far worse. No prop family is under-priced.
- Distance from the baseline median (standardised; modelled + captured, 2025-26 and 2026-27): demon Over -16% near the median, -22% at +0.25..0.75, -28/-32% at +0.75..1.5, -35/-61% beyond +1.5. Goblin Over: -7/-10% at -1.5..-0.75, -11/-13% in the middle, -18% above the median.
- In real slips goblins are worse than the flat number: the conservative module pays a lower table for any alternate leg (factor 0.6-0.7 goblin: best-structure break-even 91%).

## Underdog modifier lines
- Every side x type has negative flat ROI in all three seasons: lower_payout Over -9 to -16%, Under -5 to -11%; higher_payout Over -11 to -22%, Under -6 to -12%. 2026-27 by modifier bucket: higher Over -17 to -28%, lower Over -13 to -15%.
- Fairness against the baseline (2025-26): recalibrated baseline slope 1.10, market 1.16; log loss market 0.6827 v baseline 0.6833 (higher_payout). Modifiers understate the spread on higher_payout (slope of outcome on app-implied 1.5) and overstate it on lower_payout (0.76). Margin is larger than that distortion.
- 2026-27: the recalibration carried from earlier seasons is wrong on higher_payout (predicts .360, hits .296; raw .306). Use neither for betting. Raw-baseline selections are still negative on the whole (higher Over edge > 0: -7.1% / -14.1%).
- 2024-26 returns use today's payout table and, in 2024-25, price-derived modifiers.

## Sleeper and Fliff multipliers
- They rank probability correctly (slope of outcome on 1/multiplier 1.00-1.04) with a margin: implied .562 v hit .500 (Sleeper regular), .436 v .341 (Sleeper alternates), .549 v .500 (Fliff).
- Favourite-longshot bias on Sleeper alternates: -11% at 1.0-1.3, -29% at 2.5-3, -45% at 4-6, -63% at 6+.
- Unders lose less than Overs: Sleeper -8.6% v -14.0%, Fliff -6.0% v -12.2%.

## The baseline on alternate lines
- Raw slope within one type is far from 1 (PrizePicks goblin .47 / demon .71 in 2025-26). The .92-.95 in X2_BASE2_R1 was probably goblins and demons pooled, where the ladder itself separates outcomes (inference, not re-run).
- Walk-forward recalibration gives 1.03 / 1.06 in 2025-26 and 1.27 / 1.17 in 2026-27.
- On rows with a market price the market has the lower log loss for PrizePicks goblins and demons.
- It does select better than random on demons (run 1, captured only, edge > 0: -33% v -47% control), still deeply negative.

## Top-N a day (1,2,3,5,10,20), not part of the correction above
- Underdog: negative at almost every N, every model, both seasons (best: raw top1 +0.5% in 2025-26, -14.6% in 2026-27).
- PrizePicks captured: negative or sign-flipping. PrizePicks modelled: positive in places in 2025-26, artifact as above.
- Sleeper base, top 1/2/3/5: +34/+5/+10/+3% then +52/+25/+19/+9%. Fliff base: +21/+11/+2/-2% then +76/+60/+41/+20%. Only 25-31 legs per period at top1 and multipliers 2.3-3.1 (standard error about 30 points): noise until forward-tracked. Market and `both` selections do not repeat it.

## Forward-track only (paper), rule frozen here
Fliff pick'em, Under, steals/blocks/stocks, raw x2_base2 P(Under) - best break-even > 0: +4.6% (637 legs, 25 days, hit 56.7% at 1.94) then +4.9% (719, 28 days, 55.8% at 1.97), ~26 legs a day; random control -3.3% / -6.4%. Threshold .02: +6.3% / +9.0% (385 / 401). Day-clustered standard error about 4-5 points per half, fails Holm and BH, found with the post-hoc `raw` model, one season.

## Measured v assumed, not verified
- Measured: outcomes, lines, captured multipliers, sharp prices.
- Assumed: slip rules of `research_x2_pricing` (same-game not modelled; voids not exercised), today's payout tables applied to past seasons, PrizePicks modelled factors.
- PrizePicks captured quotes are the latest before the day's first tip, not necessarily at board time, and come from a mined sample of about 6% of legs.
- Multipliers were not re-read in any app; Fliff/Sleeper grading of low-count props has only a few hand checks (X2_LEGS_CERT).
- Player-level correlation inside slips is ignored; no slip simulation was run because no cell qualified.
- 2025-26 is not perfectly clean for the baseline (X2_BASE2_R1); 2026-27 has been looked at by earlier X2 work.
