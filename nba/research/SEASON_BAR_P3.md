# SEASON BAR, PART 3: compositions and 2-6 structures (2026-12-23, research only)

Bar: 26/27 raw ROI > 30% from opening to Nov 8 (A) AND > 45% from Nov 9 (B); 25/26 positive a plus. Script `nba/research_x_deep_comp.py` (env `NPLAC=30`, three seasons; a first pass without 24/25, run 51251790491, gave the same 26/27 results). Tables `nba_research.x_deep_comp_{results,survivors,placebo,corr}`. No production change.

## Result
- Underdog passes. PrizePicks, Sleeper, Fliff and Betr do not pass with 25/26 positive.
- 1,606 app x composition x structure sets (57 composition names, 2-6 Power/Flex), each under 9 day gates: 12,657 rows. A>30 and B>45: 163. Also 25/26 not negative: 30. Strict (25/26>0, B1>0, B2>0, still positive without the 3 best days): 28 (20 Underdog, 8 cross-app). All 28 are also positive in 24/25.
- The 8 cross-app rows are the same Underdog slips (17,673 of 17,691 placements stayed on Underdog). They are not extra evidence.
- The passing sets are mostly one family: top legs by calibrated p x multiplier, 2 legs. The plain top-EV control passes, so the correlation-aware and optimiser compositions added nothing over it.
- 25/26 is barely positive (+1% to +11%) with drawdowns of 17 to 58 units and droughts up to 146 betting days. Treat this as a this-season result, not a three-season one.

## Placebo (30 iterations each, all gates)
| count of rows | observed | shuffle mean | shuffle max | model-null mean | model-null max |
|---|---|---|---|---|---|
| A>30 and B>45 | 163 | 111 | 168 | 186 | 317 |
| plus 25/26 not negative | 30 | 41 | 95 | 100 | 192 |
| strict | 28 | 1 | 6 | 88 | 173 |
| 25/26>0 and 26/27>0 | 312 | 393 | 538 | 756 | 1235 |

- Shuffle = outcomes permuted within day x app x prop x line type x side. Only the strict count beats it. The raw A/B count does not clearly beat it.
- Model-null = outcomes drawn from the calibrated probabilities with the estimated correlations. It assumes the model is right, so it shows the observed counts are below what the model itself predicts.

## Underdog: passing sets (ROI %, 1u per slip)
Columns: A, B, B1 (to Nov 30), B2 (from Dec 1), 25/26 (before Nov 9 / after), 26/27 without best 3 days, slips A/B, slips per day, 26/27 losing days / betting days, longest losing run, max drawdown (units), drought (days). Same columns for 25/26 drawdown last.

| composition | struct | gate | A | B | B1 | B2 | 25/26 (pre/post) | no best 3 | slips A/B | /day | losing | run | DD | drought | 25/26 losing, run, DD, drought |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Top EV (control) | 2P | all | 42 | 61 | 72 | 47 | 3 (41/-2) | 44 | 57/120 | 3.0 | 17/59 | 5 | 6.9 | 5 | 106/164, 8, 46, 135 |
| Top EV (control) | 2P | under-heavy board | 42 | 70 | 79 | 58 | 3 (41/-2) | 47 | 57/93 | 3.0 | 14/50 | 5 | 6.9 | 5 | 104/162, 8, 46, 133 |
| Optimiser, independent | 2P | all | 47 | 61 | 72 | 47 | 3 (41/-2) | 46 | 55/120 | 3.0 | 17/59 | 5 | 6.9 | 5 | 106/164, 8, 47, 135 |
| Optimiser, correlation | 2P | all | 47 | 55 | 67 | 43 | 4 (17/2) | 42 | 55/120 | 3.0 | 17/59 | 5 | 9.5 | 5 | 102/164, 8, 39, 136 |
| Low + high tier or Under | 2P | under-heavy board | 42 | 70 | 79 | 58 | 5 (41/0) | 47 | 57/93 | 3.0 | 14/50 | 5 | 6.9 | 5 | 102/162, 7, 39, 121 |
| Wheel, 1 core + different fillers | 2P | all | 57 | 69 | 95 | 36 | 9 (31/6) | 55 | 101/203 | 5.5 | 13/57 | 4 | 12.8 | 5 | 67/145, 8, 58, 102 |
| Wheel | 2P | under-heavy board | 57 | 80 | 104 | 44 | 9 (31/6) | 60 | 101/164 | 5.5 | 8/48 | 4 | 12.8 | 4 | 65/143, 7, 57, 101 |
| Wheel | 2P | spread >= 11 day | 79 | 62 | 68 | 50 | 11 (-8/13) | 54 | 71/101 | - | 5/30 | 3 | 12.2 | 3 | 46/108, 8, 42, 70 |
| Wheel | 2P | 10+ games | 130 | 55 | 90 | 32 | 11 (17/10) | 50 | 30/69 | - | 4/18 | 3 | 12.2 | 3 | 16/38, 5, 32, 35 |
| Wheel | 4F | spread >= 11 day | 49 | 93 | 105 | 71 | 2 (-28/5) | 42 | 72/108 | - | 9/30 | 3 | 14.1 | 4 | 64/121, 5, 51, 106 |
| All Over | 2P | rich board | 75 | 76 | 82 | 39 | 6 (29/5) | 57 | 27/66 | 3.0 | 8/31 | 2 | 6.0 | 2 | 52/87, 7, 17, 36 |

Under-heavy board = at least 60% of the top 30 EV legs are Unders. Rich board = count of legs with EV >= 0.55 at or above its trailing 30-day median. The wheel reuses one leg in up to 6 slips a day, so one miss hits them all.

The rich-board rows below also pass strict in the three-season run:

| composition | struct | gate | A | B | 25/26 | 24/25 |
|---|---|---|---|---|---|---|
| Top EV (control) | 2P | rich board | 89 | 92 | 1 | 45 |
| Optimiser, independent | 2P | rich board | 89 | 92 | 1 | 47 |
| Low + high tier or Under | 2P | rich board | 89 | 92 | 2 | 45 |
| Wheel | 2P | rich board | 88 | 106 | 5 | 56 |

## Underdog: 24/25 (PP/UD boards exist; not part of the bar)
| composition | struct | gate | 24/25 | before Nov 9 / after | slips | losing / days | run | DD | drought |
|---|---|---|---|---|---|---|---|---|---|
| Top EV (control) | 2P | all | 27 | -1 / 30 | 489 | 57/163 | 6 | 19.3 | 27 |
| Top EV (control) | 2P | under-heavy board | 23 | 19 / 23 | 420 | 48/140 | 3 | 19.3 | 27 |
| Optimiser, independent | 2P | all | 27 | -6 / 31 | 478 | 59/163 | 6 | 18.3 | 27 |
| Optimiser, correlation | 2P | all | 18 | -21 / 22 | 480 | 63/163 | 6 | 24.3 | 43 |
| Low + high tier or Under | 2P | under-heavy board | 23 | 19 / 23 | 420 | 48/140 | 3 | 19.3 | 27 |
| Wheel | 2P | all | 41 | -8 / 46 | 641 | 62/138 | 4 | 32.5 | 17 |
| Wheel | 2P | under-heavy board | 41 | -2 / 45 | 548 | 52/117 | 4 | 32.5 | 17 |
| Wheel | 2P | spread >= 11 day | 45 | 15 / 48 | 523 | 46/108 | 3 | 20.2 | 19 |
| Wheel | 2P | 10+ games | 55 | 33 / 60 | 198 | 13/39 | 2 | 14.0 | 11 |
| Wheel | 4F | spread >= 11 day | 63 | -7 / 69 | 734 | 55/123 | 4 | 18.4 | 13 |
| All Over | 2P | rich board | 63 | -42 / 66 | 297 | 24/99 | 2 | 6.5 | 7 |

## Other apps: closest sets (fail)
| app | composition | struct | gate | A | B | 25/26 | no best 3 | slips A/B | losing / days | DD | why it fails |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PrizePicks | All Under, different games | 4P | all | 40 | 80 | -9 | 30 | 57/105 | 32/54 | 27 | 25/26 negative |
| PrizePicks | Rank 13-24 | 6P | all | 44 | 105 | -33 | -32 | 38/77 | 52/58 | 25 | 25/26 negative, a few days |
| Betr (PP legs, proxy) | All Under, different games | 4P | all | 40 | 80 | -8 | 30 | 57/105 | 32/54 | 27 | 25/26 negative |
| Betr (PP legs, proxy) | Top EV | 4P | all | 40 | 70 | -6 | 24 | 57/105 | 33/54 | 27 | 25/26 negative |
| Fliff | p 50-55% | 3P | rich board | 93 | 47 | -6 | 20 | 27/66 | 13/31 | 11.5 | 25/26 (derived) negative |
| Sleeper | Small props only | 2P | all | 64 | 6 | -20 | -18 | 57/105 | 31/54 | 18 | B far under 45 |

## Nested check (choose on 25/26 only, read 26/27; mean of the top 10, all days)
| app | 25/26 | A | B | 26/27 | all sets 26/27 |
|---|---|---|---|---|---|
| Underdog | 6 | 26 | 43 | 37 | 12 |
| PrizePicks | 68 | 12 | 35 | 28 | -16 |
| Sleeper | 1 | -61 | -16 | -31 | -42 |
| Fliff | 5 | -64 | -17 | -33 | -32 |
| Betr | 7 | 9 | 11 | 10 | -7 |

Underdog picks chosen blind to 26/27 land near the bar but under it (A 26, B 43).

## Empirical leg correlations (over-direction residuals, same sign in all 3 seasons)
Same player: pts/3PM +0.53, pts/reb +0.17, ast/reb +0.12. Teammates: ast/3PM +0.045, ast/pts +0.042, pts/pts -0.038, ast/ast -0.037. Opponents and cross-game: within +/-0.015. Teammate and opponent effects are too small to move a slip's break-even.

## Limits
- Payouts: Underdog 4F uses 7.2x/1.5x (builder table), leg multipliers are board values, same-game factor 0.95 applied; slips are not quote-confirmed. PrizePicks goblin/demon multipliers are modelled; 2-pick Flex (2x/0.5x) unconfirmed. Betr, Sleeper and Fliff payouts unconfirmed.
- Sleeper and Fliff 25/26 is derived: Underdog legs priced at the 26/27 median price by prop x side x hit-estimate decile. It is a proxy, not a real board.
- `board_roi` rows for past dates were mostly rebuilt after the game (about 90% of Underdog 26/27 rows). This run takes `hit_rate_est` as as-of and did not verify that.
- Day gates and best-of-many selection are in-sample on 26/27. A is only 19 days.
- Props covered: all on the board except dunks (no result source). Quarter/half legs after 2026-12-10 dropped (period log ends there). Voids removed and slips re-priced.
- Certified bands and signals from the other agents not used.

---

# SECOND GENERATION: near-miss rescue on pre-tip inputs (2026-12-23)

**This changes the reading of the section above: the Underdog passers do NOT pass when `hit_rate_est` is removed.** Treat them as unconfirmed, not as candidates.

`legs_graded` is not an independent pre-tip source: on the dates sampled (2025-01-15, 2026-01-15, 2026-11-20) its `hit_rate_est` is identical to the `board_roi` rows rebuilt on 2026-12-16/17. Only `legs_graded_live` (from 2026-12-17) is stamped before tip, too short to test. So `nba/research_x_deep_comp2.py` drops `hit_rate_est` and builds leg probability from: game logs before the date (hit rate of the line, last 10 and 20; line distance from the 20-game mean), the pre-tip `window` market consensus, and the multiplier, calibrated on earlier months only. Lines and multipliers still come from the board tables. Tables `nba_research.x_deep_comp_v2_{results,corr,placebo}`.

Pools: no filter, market available, market >= 55%, 4+ books, trailing >= 60%, market+trailing, line distance >= 0.25 sd, leg band profitable in earlier months, spread <= 6, spread >= 9, 28+ minutes. 12 compositions, every 2-6 structure, 9 day gates. Other agents' band tables were not used: they are keyed on the same rebuilt score or selected with 26/27 outcomes.

## Count by app (rows)
| app | rows | A>30 and B>45 | plus 25/26 not negative | strict |
|---|---|---|---|---|
| Underdog | 5,251 | 12 | 2 | 0 |
| PrizePicks | 11,212 | 63 | 37 | 1 |
| Sleeper | 8,865 | 0 | 0 | 0 |
| Fliff | 5,078 | 0 | 0 | 0 |
| Betr | 2,884 | 0 | 0 | 0 |

## Previous Underdog passers and near-misses, no filter
| app | set | struct | A | B | 25/26 | 24/25 | B before (with `hit_rate_est`) |
|---|---|---|---|---|---|---|---|
| Underdog | Top EV | 2P | -100 | -12 | -7 | 89 | 61 |
| Underdog | Optimiser with correlation | 2P | -98 | -9 | -9 | 90 | 55 |
| Underdog | Wheel | 2P | -100 | 23 | -6 | 90 | 69 |
| Underdog | Wheel, spread 11+ days | 4F | -83 | 122 | -1 | 121 | 93 |
| Underdog | All Over | 2P | -100 | -23 | -22 | 64 | 55 |
| PrizePicks | All Under, different games | 4P | 26 | -33 | -20 | -39 | 80 |
| PrizePicks | Rank 13-24 | 6P | -100 | -13 | -65 | -55 | 105 |
| Betr | Top EV | 4P | -2 | -43 | -37 | -25 | 70 |
| Fliff | p 50-55%, rich board | 3P | -5 | -47 | -41 | - | 47 |
| Sleeper | Small props | 2P | -47 | -10 | -4 | - | 6 |

The near -100 values in window A come from this model ranking long shots first (weak calibration at high multipliers), so they are not a clean re-test of the old picks. The filtered pools remove most long shots and Underdog still fails: Top EV 2P with market >= 55% is A 57 / B 17 / 25/26 -19; with trailing >= 60% A -30 / B 31 / -1; with line distance A 4 / B 23 / -7. Whether the old pass came from a better model or from information in the rebuilt score is not decided by this run.

## What passes on pre-tip inputs
| app | set | struct | A | B | B1 / B2 | 25/26 | 24/25 | w/o best 3 | slips A/B | losing / days | run | DD 26/27 | DD 25/26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PrizePicks | Top EV, line distance >= 0.25 sd | 5P | 52 | 72 | 42 / 118 | 10 | -51 | 24 | 57/105 | 40/54 | 9 | 27 | 98 |

One row out of 33,290. It fails 24/25 badly and has a 98-unit 25/26 drawdown: not a candidate on its own.

26/27-only, no prior-season test possible (the earlier-months band filter selects nothing in 25/26): PrizePicks 5P/6P band pools, for example small props 5P A 104 / B 146, slips 21/88, 25 losing days of 37.

## Other limits
- 24/25 Underdog is not usable as evidence: 310k of its 311k graded legs carry one flat 1.79 multiplier, so the 24/25 returns (here and in the section above) are likely inflated.
- Leg universe is still the rebuilt board (which lines existed). Payout caveats above still apply.

## Placebo for the second generation (20 iterations each)
| count of rows | observed | shuffle mean / max | model-null mean / max |
|---|---|---|---|
| A>30 and B>45 | 75 | 77 / 124 | 31 / 68 |
| plus 25/26 not negative (rows with no 25/26 slips count here) | 39 | 20 / 38 | 14 / 32 |
| strict | 1 | 3.1 / 7 | 4.0 / 12 |

The one strict row is within chance. The second row's excess is mostly PrizePicks band pools with no 25/26 slips, so it is not evidence of 25/26 support. No set on any app is supported on pre-tip inputs.
