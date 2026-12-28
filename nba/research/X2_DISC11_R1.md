# X2 DISC11 R1: does the shape of the stat leave p_win mispriced?

Research only. Local replay; nothing live touched. Scripts: coordinator scratch /home/claude/r11/disc/ (load.py, feat.py, ev.py, wf.py, wf2.py, ll.py, ll2.py, cells.py, hold.py, slips.py, f3.py, null*.py) - not pushed.
Data: 491,528 graded player-prop-lines (Under side, apps PP/UD/Sleeper/Betr/Fliff de-duplicated), 2024-10 to 2026-12-27; box scores joined 99.997%. dev 2024-25, val 2025-26, test 2026-27.
Three legs checked against box scores: Dybantsa 12-20-26 steals U0.5 (3, L); Amen Thompson 01-15-25 rebounds U9.5 (9, W); Sengun 02-10-26 PRA U35.5 (34, W).

## Verdict
NO GAIN overall; nothing adopted. Two PAPER items. p_win is well calibrated by stat, line, integer/half line, distance from median/mean and skew.

## 1. Calibration (hit minus p_win, points; dev / val / test)
| cell | dev | val | test |
|---|---|---|---|
| half lines | +0.2 | +0.2 | +0.1 |
| integer lines (p_win is already conditional on no tie) | +0.8 | +0.4 | -0.7 |
| zero-heavy stats | +0.4 | +0.7 | -0.4 |
| rebounds | +1.5 | +0.2 | +0.4 |
| rebounds, line .75-1.5 sd above median | +5.5 | +3.0 | +2.9 |
| line 2.5-4.5 | +1.3 | +0.7 | +0.8 |
| line 0.5, below median | -3.3 | -0.3 | -3.6 |

291 cells: 18 keep |z|>=2 in dev with the same sign in val and test (day sign-flip null mean 3.7, p .005); they overlap, are mostly rebounds, and shrink out of sample. Skew (H3): no effect. One season only, watch: Under turnovers -5.0, oreb -3.7, threes attempted -2.5.
Do not divide p_win by (1-p_tie): U + O = 1.00 at integer lines.

## 2. Log loss (x1e-4 vs p_win, negative = better), walk-forward monthly
| model, rows | dev | val | test | val+test [95%] |
|---|---|---|---|---|
| count model alone (zero-inflated NB), all | +333 | +306 | +295 | +301 [277,325] |
| p_win recalibrated, all | +0.9 | -0.0 | +0.4 | +0.2 [-0.3,0.7] |
| p_win + count blend (NB), all | +1.6 | -0.5 | +1.8 | +0.6 [-0.4,1.5] |
| + all shape cells, all | +6.4 | +1.0 | +3.5 | +2.2 [0.8,3.5] |
| zero-heavy only fit, ZINB blend | +1.3 | -4.6 | -4.3 | -4.5 [-7.0,-1.9] |
| zero-heavy only fit, NB hl25+ZINB | +0.9 | -4.8 | -8.0 | -6.5 [-9.0,-3.9] |
| zero-heavy only fit, same mean, normal shape (central p) | +1.4 | -3.1 | -4.6 | - |

Only the zero-heavy fit passes (val and test lower, pooled below 0; dev flat). Gain is from steals, blocks, stocks, oreb, Q1 rebounds. Part is the player's long-run mean (normal shape), part the count shape. Weight on the count model about 16%.

## 3. Slips (change vs live rebuild, ROI points [95%])
| set, variant | ROI | change | by period | losing days % | max DD $ | slips/day | verdict |
|---|---|---|---|---|---|---|---|
| Fliff fav, re-rank NB hl25+ZINB | 34.9 (25.4) | +9.5 [-3.6,22.6] | H1 +2.4 H2 +14.5 | 32.5 (35.0) | 20 (31) | 1.34 (1.36) | PAPER |
| Fliff fav, re-rank ZINB | 32.2 | +6.8 [-5.3,18.2] | +2.4 / +10.0 | 37.5 | 32 | 1.34 | PAPER |
| UV 2-pick, drop legs with blend shift < -0.02 (global hl25) | 14.4 (11.5) | +2.9 [0.2,5.8] | +3.6 / +0.4 / +8.8 | 44.9 (46.1) | 66 (70) | 2.60 (2.60) | PAPER |
| UV Flex-4, zero-heavy overlays | - | -20 to +1 | mostly negative | | | | NO GAIN |
| Fliff top-10, all overlays | - | -28 to +2 | | | | | NO GAIN |
| PP anchor 3-Power / Flex-4 | - | best +11.5 [-2.5,27] / +6.7 [-8,21] | | | | | NO GAIN |

UV 2-pick row: shuffle p .025 and passes the per-variant adopt tests, but it is 1 of about 150 slip variants, neighbours are weak (threshold -.015 gives +1.8, -.03 +0.4; val about 0) and the removed legs hit MORE than kept ones in 2025-26 (61.8% vs 55.9%). Not adopted.
Fliff fav: shuffle p .005-.007 is against a random re-ordering (which loses about 6), not against zero; interval over live spans 0; one season, 50 days. Controls: recalibration only -1.5; normal shape +4.9 [-6.6,16.0] (H1 -2.4).
Reorder-by-correction variants destroy the rank order (the recalibration control also loses) and are not evidence.

## Not proven / best untested idea
Not proven: any ROI gain; that count shape (rather than long-run mean) drives the Fliff fav result; anything outside 2026-27 for Fliff and PrizePicks.
Forward-log: Fliff fav re-rank with the zero-heavy blend (about 50 more slate days).
Untested: a separate value pool of low-count legs across all apps (both sides, Sleeper included) priced by the zero-heavy blend against each app's multiplier.
