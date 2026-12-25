# X2 FINAL2: final scoring v2 (research only, the live pipeline is NOT switched)

Formula version f2.0. Code: `nba/x2_final2.py` (the only place a score is computed), `nba/research_x2_final2_eval.py` (build, choice, certification, scorecard).
Status 2026-12-25: design chosen on 2024-25 and 2025-26. **2026-27 results have not been read for this formula when this section is committed.**

## 1. Definition
| item | rule |
|---|---|
| baseline input | baseline v2.2 DAY probability at the leg's own line, by the baseline's own pricing function. Injuries are already inside; nothing is added for them |
| whole-number lines | p_tie = the baseline's push probability |
| line-history correction, main props only | mean shifted by .75 x the predicted gap (posted line minus baseline median). Model: the baseline's level numbers + lines and gaps of EARLIER dates of the same player; no game results. Monthly refit. A minimal port of the X2_DISTILL_R1 'hist' model |
| market anchor, first that exists | P: sportsbook price at this line. L: price at another line, moved to this line. C: the median regular line of the apps, taken as 50%. N: none |
| app's own price | Underdog, Sleeper, Fliff multipliers as a probability. PrizePicks and Betr have none we observed |
| strict variant | prices and other apps' lines count only when captured at or before this leg's own board, pooled information included |
| latest variant | every price and line of the slate. Same parameters |
| model | ridge logistic (lambda 300) per anchor type, starting from the market alone; then an intercept and slope per app x side, starting from 0 and 1. At most 56 numbers. Refit monthly on earlier months, on the official settlement |
| p_win | P(win given the leg stands). Ties and voids leave the slip, as the apps' rules say |
| EV | (1 - p_tie) x (p_win / break-even - 1), at the app's own per-leg price |
| final score 0-100 | 100 / (1 + exp(-4 x (logit p_win - logit b))). b = break-even of that app's standard leg: PrizePicks and Betr .5503, Underdog .5358, Sleeper .5376, Fliff .5405, Fliff sportsbook .5348, Pick6 .56 (assumed). So 50 = break-even on a standard leg. It rises with p_win within an app and says nothing about non-standard prices: use EV for those |

First month: 2024-10 has no earlier legs, so it uses the starting values. The scorecard starts 2024-12-01.

## 2. Choice of the form
Development = 2024-12-01 to 2026-01-31, validation = 2026-02-01 to the end of 2025-26. Three forms: S (above), M (+ line type), R (+ prop family and two shape features, the X2_FINAL_R1 form).
Rule, written in the script before the run: take a more complex form only if log loss improves by at least .0003 and 2 day-clustered standard errors in both periods.

| comparison | gain development (SE) | gain validation (SE) | passes |
|---|---|---|---|
| S to M | .00012 (.00003) | .00015 (.00004) | no |
| M to R | .00007 (.00003) | .00010 (.00004) | no |
| S to R | .00019 (.00005) | .00024 (.00006) | no |

**Chosen: S.** All legs, log loss (one physical outcome = weight 1) / calibration slope:

| model | development | validation |
|---|---|---|
| market alone | .59489 / 1.07 | .53695 / 1.06 |
| baseline v2.2 | .60610 / .91 | .54536 / .94 |
| baseline + line history | .60288 / .96 | .54292 / .98 |
| **S** | **.59417 / 1.01** | **.53552 / .99** |
| M | .59404 / 1.01 | .53537 / .99 |
| R | .59397 / 1.01 | .53527 / .98 |

Line-history correction on main props, regular lines: log loss -.0041 (SE .0006) development, -.0037 (.0008) validation. Slope .19 to .21 and .23 to .23.
Note: the comparison left out the two NBA Cup finals (2024-12-17, 2025-12-16), which have no graded leg. The history build includes them.

## 3. Fixed before the 2026-27 read
- One read of 2026-10-20..12-23 with design S. No change to the formula after it.
- Probability claim: supported for an app if the day-clustered 95% interval of the log-loss change against the baseline alone is below zero.
- Ranking claim: supported for an app only if the interval of the top-10 or top-20 hit-rate difference (final score minus baseline alone, main lines, one leg per player) excludes zero in favour. ROI is reported beside it.
- Expected: clear log-loss gain over the baseline, about nothing over the sportsbook price on priced legs, no reliable top-N gain.
- 2026-27 has been read by many earlier studies. It is unread by this formula, not pristine.
