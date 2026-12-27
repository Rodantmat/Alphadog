# X2 IDEA9A R1 - five new ideas from the online pass

2026-27 has been read many times in earlier rounds; treat every 2026-27 number as weak evidence.
Code: `nba/research_x2_idea9a.py`. Periods: dev = 2024-25 + 2025-26 to 2026-01-31, val = rest of 2025-26, test = 2026-27.
One-season sets (Sleeper, Fliff, PrizePicks anchor): dev = to 2026-11-23, test = from 11-24.
"Value" = leg return % at the 2-pick break-even. CI = day-clustered 95%.

## Ledger

| Angle | Data | Variants | Best result (95% CI) | Shuffle null | Verdict |
|---|---|---|---|---|---|
| 1 Uncertainty-penalised top-N, shrink to market, drop top ranks, filters | 998k class legs, 5 apps | 31,086 screen cells (all ideas) | dev-chosen per app: test value PP -10.7, UD -11.7, SL 6.0, FL -2.0, BE -0.3; no gain over base with CI above 0 | best dev uplift p: PP .35, UD .60, SL .00 (test .15), FL .35, BE .90 | NO GAIN |
| 2 Market width (hold) filter and weight | width on 83% of legs | in screen cells | widths almost flat (.067/.069/.071); UD narrow+mid test diff +3.6 [-6,13] | in row 1 | NO GAIN |
| 3 Online-learned blend (EW / FTRL / ONS) | 3 expert sets x 4 groupings x 30 methods | 360 jobs | log loss never beats the static blend on dev; Betr 2-pick test 4.0 [-10,19] | not run (no dev winner) | NO GAIN |
| 4 Early price for slow props, latest for fast | UD main lines, 225k rows (window vs close) | 9 rule families, 2 pools | slow->window, fast->close: diff dev +5.5 (+-3.6), val +3.9 (+-5.0), test -1.5 (+-2.3) | not run (fails test) | NO GAIN; morning price NOT TESTABLE (not stored) |
| 5 Follow / fade 2+ line jumps, full board | 998k legs | 2,002 jump cells | every control cell negative; fade less bad than follow, never positive except 8 tiny Fliff cells (CI spans 0) | best dev cell p: PP .10, UD .36, SL .02, FL .08, BE .18 (none holds in all periods) | NO GAIN |
| Elected UV 2-pick | 151 changes | 151 | 1 beat base in all periods (19 expected by chance) | best p_test .25 | NO GAIN |
| Elected UV Flex-4 | same | 151 | 0 (19 expected) | .25 | NO GAIN |
| Elected Fliff top-10 | same | 78 | 14 (20 expected) | .48 | NO GAIN |
| Elected Fliff favourites | same | 74 | 7 (18 expected) | .15 | NO GAIN |
| Elected PP anchor 3P / 4F | features redone by SQL | 79 + 79, plus 36 leg tests | no filter raises top-3 or top-10 hit rate with CI above 0 in both periods | 3P p .85; 4F feature variants void in that run | NO GAIN |
| Elected Sleeper S1 | same | 77 | 4 (19 expected) | .98 | NO GAIN |
| All slip structures 2-6 | slip_var | 138 rows | no variant has a 2026-27 ROI lower bound above 0; none significantly better than base on test | - | NO GAIN |

## Positive but not adopted (none adds to the current sets)

| Item | Slips/day | ROI % [95%] by period | Max DD $ | Losing-day runs / losing days / drought | vs base |
|---|---|---|---|---|---|
| Fliff favourites, narrower-half width only | 1.55 | H1 60.0 [30,85]; H2 27.6 [-3,58]; 26-27 41.4 [19,63] | 22 | 3/3, 29%, 5 | dev +33.6 [3.5,63.1]; test +3.2 [-15,21]; 87% of slips; this variant not null-tested |
| UV 2-pick, reorder by games played (gp:8), today's table | 2.88 | 24-25 11.7 [1,22]; 25-26 11.1 [0,23]; 26-27 30.3 [9,52] | 68 | 7/6, 45%, 7 | dev +2.7, val -0.8, test +3.5, all CIs span 0 |
| same, as paid | 2.88 | 24-25 -3.3 [-12,6]; 25-26 2.2 [-8,13]; 26-27 30.3 [9,52] | 118 | 7/6, 45%, 7 | - |
| UV Flex-4, skip top 2, today's table | 1.49 | 24-25 13.0 [-14,43]; 25-26 34.2 [4,65]; 26-27 95.1 [23,180] | 53 | 9/8, 59%, 23 | dev -10.1, val +1.1, test +30.5 [-41,101] |
| Sleeper top-5 value ranker with line-jump tilt, 2-pick only | 1.84 | 26-27 14.9 [-17,49] | 108 | 8/6, 69%, 10 | dev +5.9 [-7,21], test +14.2 [-2,35]; 3-pick -26.8, 3-flex 4.2 |

## PrizePicks anchor redo (leg level, SQL)
The elected run matched features to only 3% of anchor legs, so its anchor filter and reorder results are void (rank skipping is valid).
Redone from `x2_online7_pp` joined to `x2_legs` and window book prices (discount rows not excluded, one leg per player).
Base top-3 hit: dev 63.7%, test 60.5%. Top-10: 58.8%, 60.0%.
Tested: games played, minutes spread, model-market gap, book count, book dispersion, width, 2+ jump follow/fade, skip top 1-3.
Only minutes spread <= .15 was up in both periods at top-3 (+1.0 [-6,7] and +1.2 [0,4]): noise level. Skip-top made top-10 test worse.

## Not testable / limits
- Morning book prices are not stored (idea 4).
- 2026-27 book close is not stored; idea 4 test uses p_win vs latest p_win.
- One-season sets have about two months of games.

## Tables
`nba_research.x2_idea9a_out` (screen, jumps, online, slip_var), `x2_idea9a_el` (elected), `x2_idea9a_mv` (UD window/close legs). 22 MB total.
