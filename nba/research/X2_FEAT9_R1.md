# X2_FEAT9_R1 - implied minutes and preseason per-minute rate INSIDE the win probability

Date 2026-12-27. Script `nba/research_x2_feat9.py`. Run 52087885663 (complete). Table `nba_research.x2_feat9_out`.
Research only, paper only. 2026-27 has been read many times by this project.

## Verdict: NO GAIN. Do not change f2.1. Keep both as documented feature candidates.

Pre-registered rule: adopt only if log loss improves with the interval below zero in validation AND 2026-27, and the paired top-10 difference is not negative in any app. No dev-chosen or pre-specified model meets the rule.

## Method
- p_win2 = sigmoid(logit p_win + a + b x logit p_win + c x feature), ridge 10; "fonly" = no a, b. Refit monthly on earlier months only. Choice by development log loss.
- Legs: regular playable main lines, five apps, official settlement, strict price for 2026-27 (69,948 rows substituted). Development / validation / test: 467,764 / 189,123 / 326,195 legs.
- F1 = market-implied minutes (pts/reb/ast lines of the leg's OWN app; also pooled apps) minus last-5 or last-10 minutes, per-minute rates from baseline or last 10 games, signed by side. Coverage 82% (Sleeper 49%).
- F2 = preseason per-minute rate of the leg's stat over previous-season last-25 rate, minus 1, signed by side, Oct-Nov only; decays by games already played: linear N = 5/10/15/20/30, exponential 5/10/20, cut-off 5/10/20. Coverage 78% of Oct-Nov legs.
- F2 periods: development Oct-Nov 2024 (only Nov can be trained), validation Oct-Nov 2025, test Oct-Nov 2026. F1 periods: 2024-12..2026-01-31, rest of 2025-26, 2026-27.
- Forms: linear, clipped, threshold, separate Over/Under coefficient, fonly. Grouping: pooled, app, app x side, app x stat group, side x stat group.
- Variants: 125 F1, 192 F2, 2 combined.

## (a) Log loss, 1e4 x (p_win2 minus p_win), negative = better, day-clustered 95%

| model | development | validation | 2026-27 |
|---|---|---|---|
| F1 dev-chosen (IM10, fonly, side x stat) | +0.33 [-0.26, 0.96] | +0.29 [-0.12, 0.71] | +0.18 [-0.12, 0.49] |
| F1 pre-specified (IM5, linear, pooled) | +1.08 [-0.73, 2.91] | +0.52 [-0.98, 2.00] | -0.44 [-1.07, 0.24] |
| F2 dev-chosen (first 10 games, clipped, per app) | -2.29 [-8.91, 3.72] | -5.11 [-13.35, 2.37] | -0.58 [-3.36, 1.84] |
| F2 dev-chosen fonly (linear 15, app x side) | -2.08 [-6.48, 2.15] | -7.98 [-16.68, -0.68] | -0.38 [-1.90, 1.10] |
| F2 pre-specified (all Oct-Nov, linear, pooled) | +7.87 [-2.93, 19.34] | -0.15 [-10.10, 9.61] | -2.56 [-5.90, 0.70] |
| both, dev-chosen | -0.48 [-2.35, 1.14] | +0.23 [-0.15, 0.64] | -0.60 [-2.73, 1.33] |
| both, pre-specified | +0.97 [-1.43, 3.50] | +0.45 [-0.89, 1.78] | -2.36 [-4.58, -0.14] |

- F1: 0 of 125 variants has an interval below zero against p_win in any period.
- F2: 56 of 192 below zero in validation, 6 in test, 1 in both: exponential 5 games, fonly, side x stat: dev -1.63 [-3.85, 0.53], val -9.60 [-20.15, -1.01], test -2.97 [-5.93, -0.40]. It was not the development choice; 1 of 319 is within what chance gives. Forward-log candidate only.
- Recalibrating p_win without any feature changes nothing overall. p_win log loss .69217 / .69164 / .68438, slope 1.02 / 1.05 / 1.09.
- Calibration with features moves little (test slope 1.09 -> 1.03 to 1.14, ECE .008 -> .005 to .010).
- By app, side and stat group: no split of F1 or of the F2 dev choice has an interval below zero.
- Last-month coefficients (pre-specified forms): F1 .011-.013 per 5 implied minutes, F2 .16-.17 per 100% rate change (logit units). Both are small: about 0.3 points of win chance per 5 minutes, 0.4 points per +10% rate.

Shuffle null (feature permuted within day and app, best development gain over the family, 20 shuffles):
- F2 (48 variants): real -2.29; shuffled median -0.58, best -0.76. 0 of 20 as good. The preseason signal is real, but too weak to show an interval-clear gain.
- F1 (25 variants): real best +0.62 (worse than p_win); 20 of 20 shuffles did better. The IDEA9B increment (t = 2.8) does not survive walk-forward inside the model.

## (b) Top 10 a day per app, leg ROI points, p_win2 minus p_win, 2026-27 (paired; both sides, probability rank unless said)

| app | F1 | F2 (Oct-Nov) | both |
|---|---|---|---|
| Underdog | 0.00 | +0.88 [-0.47, 2.42] | -0.19 [-0.89, 0.46] |
| PrizePicks | +0.29 [-0.26, 1.00] | -1.80 [-7.57, 3.86] | -1.11 [-4.64, 2.45] |
| Betr | +0.79 [-1.44, 3.03] | -3.72 [-8.07, 0.39] | -2.01 [-6.65, 2.53] |
| Sleeper | +0.21 [-0.04, 0.66] | -0.11 [-1.13, 0.81] | -0.19 [-1.08, 0.72] |
| Fliff | +0.21 [-1.25, 1.65] | +1.49 [-0.63, 4.60] | +0.26 [-2.34, 2.78] |
| Underdog, value rank | -0.33 | +1.17 | +0.62 |
| Sleeper, value rank | -0.37 | +0.72 | +2.22 |
| Fliff, value rank | -0.41 | +10.81 [3.68, 17.57] | +2.62 [-2.12, 7.43] |

Unders only shows the same pattern (F2 Betr -4.82 [-9.53, -0.22]; F1 Fliff -2.25 [-3.71, -0.98]). Every model is negative in at least one app.
Fliff value rank with F2 is the one large cell (Unders +11.54 [4.32, 19.13]; pre-specified form +7.87 [-1.50, 17.38]). One season, Oct-Nov only, one of over 100 cells, no shuffle null for the value rank. It agrees with the IDEA9C N3 Fliff favourites lead: paper watch Oct-Nov 2027.

## (c) Elected sets rebuilt with p_win2 (2026-27 ROI %, Underdog as paid; [95% of the difference against the same build ranked by p_win])

| set | p_win base | F1 | F2 | both |
|---|---|---|---|---|
| UV 2-pick | 28.5 | 29.6 [0.0, 2.9] | 14.5 [-26.9, -1.4] | 23.3 [-15.6, 3.6] |
| UV Flex-4 | 64.5 | 64.5 [0, 0] | 65.3 [-57, 49] | 46.4 [-61, 9] |
| Fliff top 10 (published top 30 re-ranked) | 17.4 (published 28.0) | 15.5 [-9, 6] | 27.0 [-4, 25] | 21.2 [-6, 14] |
| Sleeper S1 (same) | 10.4 (published 4.9) | 8.8 [-6, 3] | 13.8 [-1, 8] | 10.1 [-7, 6] |
| PrizePicks anchor (re-ranked) | -0.3 (published 30.8) | -0.3 | -0.9 | 0.5 |

Earlier seasons (24-25 / 25-26): UV 2-pick base -6.0 / 1.2; F1 -7.5 / 4.6; F2 -4.6 / 2.9; both -7.9 / 5.9. UV Flex-4 base 16.3 / 21.2; F1 5.4 / 31.7; F2 10.0 / 12.4; both 8.5 / 19.3.
The UV rebuild with p_win reproduces the published UV numbers (check of the replay). The published Fliff, Sleeper and anchor ranks do not use p_win; ranking them by p_win is no better or worse, so they stay. Fliff favourites rank on the baseline probability; a p_win version builds almost nothing, so not applicable.

### Risk rows 2026-27
| set | model | slips/day | ROI % [95%] | max DD $ | losing-day run 1st/2nd | losing days % | drought |
|---|---|---|---|---|---|---|---|
| UV 2-pick | p_win | 2.95 | 28.5 [7, 52] | 30 | 5 / 3 | 44 | 4 |
| UV 2-pick | F1 | 2.95 | 29.6 [8, 53] | 30 | 5 / 3 | 44 | 3.5 |
| UV 2-pick | F2 | 2.93 | 14.5 [-6, 37] | 36 | 5 / 4 | 50 | 4 |
| UV Flex-4 | p_win | 1.53 | 64.5 [-5, 148] | 13 | 4 / 4 | 62 | 5 |
| UV Flex-4 | both | 1.51 | 46.4 [-16, 118] | 13 | 5 / 4 | 60 | 6 |
| Fliff top 10 | p_win rank | 2.96 | 17.4 [-12, 49] | 178 | 5 / 4 | 53 | 5 |
| Fliff top 10 | F2 | 3.02 | 27.0 [-2, 58] | 153 | 5 / 4 | 50 | 5 |
| Sleeper S1 | p_win rank | 2.89 | 10.4 [-9, 31] | 101 | 5 / 4 | 49 | 4 |
| Sleeper S1 | F2 | 2.89 | 13.8 [-6, 34] | 83 | 4 / 3.5 | 47 | 3.5 |

## Ledger
| angle | data used | variants | best result (dev / val / 2026-27, 1e4 log loss) | shuffle null | verdict |
|---|---|---|---|---|---|
| F1 implied minutes inside p_win | x2_legs, strict price, baseline v2, game log | 125 | dev-chosen +0.33 / +0.29 / +0.18 | 20 of 20 shuffles better | NO GAIN |
| F2 preseason rate inside p_win | preseason logs, game log | 192 | dev-chosen -2.29 / -5.11 / -0.58, intervals span 0 | 0 of 20 as good (dev) | NO GAIN; real weak feature candidate for October |
| F1 + F2 | both | 2 | pre-specified +0.97 / +0.45 / -2.36 | not run | NO GAIN |

## Limits
- F2 development is one month (Nov 2024).
- No new hand check of slips; the check is the UV reproduction. The F2 feature code is IDEA9C's, imported.
- Fliff / Sleeper are one season; their app-level coefficients use 2026-27 months only.
