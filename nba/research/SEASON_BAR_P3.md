# SEASON BAR, PART 3: compositions and 2-6 structures (2026-12-23, research only)

Bar: 26/27 raw ROI > 30% from opening to Nov 8 (A) AND > 45% from Nov 9 (B); 25/26 positive a plus. Script `nba/research_x_deep_comp.py` (env `NOOLD=1 NPLAC=30`, run 51251790491). Tables `nba_research.x_deep_comp_{results,survivors,placebo,corr}`. No production change.

## Result
- Underdog passes. PrizePicks, Sleeper, Fliff and Betr do not pass with 25/26 positive.
- 1,606 app x composition x structure sets (57 composition names, 2-6 Power/Flex), each under 9 day gates: 12,657 rows. A>30 and B>45: 163. Also 25/26 not negative: 24. Strict (25/26>0, B1>0, B2>0, still positive without the 3 best days): 22 (16 Underdog, 6 cross-app).
- The 6 cross-app rows are the same Underdog slips (17,673 of 17,691 placements stayed on Underdog). They are not extra evidence.
- The passing sets are mostly one family: top legs by calibrated p x multiplier, 2 legs. The plain top-EV control passes, so the correlation-aware and optimiser compositions added nothing over it.
- 25/26 is barely positive (+1% to +11%) with drawdowns of 17 to 58 units and droughts up to 146 betting days. Treat this as a this-season result, not a three-season one.

## Placebo (30 iterations each, all gates)
| count of rows | observed | shuffle mean | shuffle max | model-null mean | model-null max |
|---|---|---|---|---|---|
| A>30 and B>45 | 163 | 111 | 168 | 174 | 282 |
| plus 25/26 not negative | 24 | 42 | 92 | 75 | 162 |
| strict | 22 | 1 | 5 | 63 | 149 |
| 25/26>0 and 26/27>0 | 302 | 397 | 528 | 710 | 1340 |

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
- 24/25 not run in this pass. Certified bands and signals from the other agents not used.
