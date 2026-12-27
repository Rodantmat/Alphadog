# X2 FINAL2: final scoring v2 (research only, the live pipeline is NOT switched)

Formula version **f2.1**. Code: `nba/x2_final2.py` (the only place a score is computed), `nba/research_x2_final2_eval.py` (build, choice, certification, scorecard).
Status 2026-12-25: built, certified, scored, written daily beside the old output.

**f2.0 is void.** The first build had a coding error: the baseline signal was reversed on LESS legs. It was found after 2026-27 had been read once with f2.0 (commit 6c8b40f registered that version). f2.1 fixes only that sign. The choice was run again on 2024-26 with the same rule, and S won again, so the 2026-27 numbers below are the **second** read. The f2.1 registration was stored in `x2_final2_out` (section `registration_f21`) before the rebuild, not committed. f2.0 results are kept in sections named `VOID_f20_*`.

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
| S to M | .00006 (.00002) | .00009 (.00003) | no |
| M to R | .00003 (.00002) | .00006 (.00004) | no |
| S to R | .00008 (.00003) | .00015 (.00004) | no |

**Chosen: S.** All legs, log loss (one physical outcome = weight 1) / calibration slope:

| model | development | validation |
|---|---|---|
| market alone | .59483 / 1.07 | .53681 / 1.06 |
| baseline v2.2 | .60610 / .91 | .54536 / .94 |
| baseline + line history | .60288 / .96 | .54292 / .98 |
| **S** | **.59399 / 1.02** | **.53534 / .99** |
| M | .59393 / 1.01 | .53525 / .98 |
| R | .59390 / 1.01 | .53519 / .98 |

Line-history correction on main props, regular lines: log loss -.0041 (SE .0006) development, -.0037 (.0008) validation. Slope .19 to .21 and .23 to .23.
Note: the comparison left out the two NBA Cup finals (2024-12-17, 2025-12-16), which have no graded leg. The history build includes them.

## 3. Fixed before the 2026-27 read (unchanged from f2.0)
- Read 2026-10-20..12-23 with design S. No tuning after it.
- Probability claim: supported for an app if the day-clustered 95% interval of the log-loss change against the baseline alone is below zero.
- Ranking claim: supported for an app only if the interval of the top-10 or top-20 hit-rate difference (final score minus baseline alone, main lines, one leg per player) excludes zero in favour. ROI is reported beside it.
- Expected: clear log-loss gain over the baseline, about nothing over the sportsbook price on priced legs, no reliable top-N gain.
- 2026-27 has been read by many earlier studies. It is unread by this formula, not pristine.

## 4. Certification (f2.1)
| check | result |
|---|---|
| Rows against posted, playable, non-promo legs of x2_legs | 3,756,211 = 3,756,211, every app and season |
| Legs with a score | 100.0% in 2024-26. 2026-27: Betr 99.8, Fliff 100, Fliff sportsbook 93.1, PrizePicks 98.1, Sleeper 100, Underdog 99.9. The rest have neither baseline nor market (combos, first basket) |
| Duplicates / formula versions | 0 / 1 |
| Live = history: 24 dates through the daily entry point | 307,309 legs, 1,466,979 numbers. 21 dates bit-identical. 3 dates (10-28, 11-10, 11-21): 3,304 rows differ, by at most 6e-8. Likely cause: the daily strict price is double precision, the stored one is single |
| Leak: 2025-03 and 2026-11 fitted again with nothing dated in or after the month | 0 difference in all parameters, gap model text identical |
| Baseline probability against x2_bv2_price, 1,500 legs | max 8e-8 |
| Features against an independent plain-loop recomputation | 1,438 legs on local test data, 0 problems |

## 5. 2026-27 result, main lines (strict prices)
Log loss (lower is better, coin .6931) and calibration slope. Difference with day-clustered 95% interval.
| app | n | baseline alone | final | final minus baseline | final minus sportsbook, priced legs only |
|---|---|---|---|---|---|
| PrizePicks | 115,930 | .7022 / .25 | .6915 / .98 | -.0107 +- .0053 | -.0010 +- .0007 |
| Underdog | 119,431 | .6526 / .82 | .6469 / 1.01 | -.0058 +- .0028 | -.0010 +- .0007 |
| Betr | 81,666 | .6975 / .34 | .6898 / 1.12 | -.0077 +- .0027 | -.0008 +- .0009 |
| Sleeper | 117,136 | .6866 / .60 | .6804 / 1.12 | -.0062 +- .0040 | -.0006 +- .0005 |
| Fliff | 83,868 | .6900 / .59 | .6849 / 1.20 | -.0051 +- .0022 | -.0007 +- .0004 |
| Fliff sportsbook | 115,368 | .6595 / .77 | .6535 / 1.09 | -.0060 +- .0040 | -.0006 +- .0005 |

Top 20 a day, one leg per player, both sides: hit % / flat ROI % [95%].
| app | baseline alone | final | hit difference | ROI difference |
|---|---|---|---|---|
| PrizePicks | 58.9 / +7.0 [2.1, 12.2] | 57.1 / +3.7 [-1.2, 8.3] | -1.8 [-5.0, 1.5] | -3.3 [-9.1, 2.7] |
| Underdog | 82.2 / -12.4 | 84.8 / -11.0 | +2.6 [1.1, 4.2] | +1.4 [-0.6, 3.4] |
| Betr | 56.5 / +2.7 [-2.5, 7.6] | 58.8 / +6.9 [1.4, 12.4] | +2.3 [-0.3, 5.1] | +4.2 [-0.6, 9.2] |
| Sleeper | 67.4 / -6.5 | 70.3 / -7.2 | +2.9 [0.6, 5.3] | -0.7 [-4.1, 2.9] |
| Fliff | 65.6 / -2.1 | 69.0 / -2.2 | +3.4 [0.0, 6.6] | -0.1 [-5.2, 4.6] |
| Fliff sportsbook | 97.0 / -1.1 | 97.4 / -0.8 | +0.3 [-0.1, 0.8] | +0.3 [-0.2, 0.9] |

PrizePicks top 5 is worse than the baseline: -9.7 points of hit rate [-17.5, -1.8].
On Underdog, Sleeper and Fliff a probability ranking picks favourites with poor payouts. Ranking by EV there gives, top 20: Underdog -7.8 (LESS +4.0 [-2.2, 10.2], MORE -18.6), Sleeper -6.0, Fliff -4.3, Fliff sportsbook -8.7.
Latest-price variant, PrizePicks top 20: 59.5 / +8.1 [3.8, 13.1].

**Verdict by the registered rules.** Probability: supported on all six apps. Ranking: hit-rate rule met on Underdog, Sleeper and Fliff, but ROI did not improve on any of them, and no app met the rule on development or validation. Not met on PrizePicks, Betr and Fliff sportsbook. Do not replace the baseline ranking of PrizePicks with this score.

Development and validation, top 10 / top 20 hit-rate difference: PrizePicks -0.5 / -0.3 and -0.5 / +0.3; Underdog +1.3 / 0.0 and -2.0 / +0.3; Betr +0.9 / -1.7 and -1.6 / +1.0; Pick6 -3.2 / -2.1 and -1.3 / +1.7. All intervals include or touch zero.

Old pipeline final HP, 20 sampled dates per period, all apps pooled, log loss final / old / baseline: development .6254 / .6295 / .6298, validation .5877 / .5928 / .5987, 2026-27 .6062 / .6107 / .6088.

## 6. PrizePicks regular lines: strongest bands
Cells (prop x side x top N) above break-even (55.03%) in 2024-25, 2025-26 and 2026-27: 13 of 208, all LESS. Many cells were searched and they overlap: leads, not proven edges.
| prop, side | band | hit % 2024-25 / 2025-26 / 2026-27 | fades after |
|---|---|---|---|
| all props LESS | top 20 | 55.6 / 55.9 / 56.7 | ranks 21-40: 53.8 / 54.5 / 54.7 |
| points LESS | top 3 | 57.0 / 56.1 / 57.0 | top 5 in 2025-26: 54.1 |
| rebounds LESS | top 3 | 57.2 / 55.7 / 62.4 | top 5 in 2024-25: 53.7 |
| PRA LESS | top 7 | 55.4 / 56.7 / 56.1 | top 10 in 2026-27: 53.9 |
| steals + blocks LESS | top 3 | 55.7 / 55.9 / 60.6 | top 5 in 2024-25: 54.7 |
By probability, LESS pays from about .56 up in 2025-26 and .55 up in 2026-27, not in 2024-25. Full matrix for every app: sections `matrix_devval`, `matrix_test`.

## 7. Daily
`nba/x2_daily_final.py` runs v2 after its own output, for the same legs, inside a try block: a failure is logged (stage `final2`) and leaves the old output alone. Old output checked identical before and after the change (hash of 48,045 rows, 2026-12-23).
- `nba_research.x2_daily_final2`: full detail, last 18 dates. `nba_research.x2_final2_scores`: compact history; read it through `x2_final2_v`.
- Strict prices of new dates go to `x2_final2_price`. Boards archived late are scored the next day (`catch_up`).
- The job of the 1st (task `bundle_if_missing`) also fits the month's v2 parameters, about 20 minutes. Until then the last month is used, status `older_parameters`.
- Needs the baseline DAY rows of the slate; without them it logs `no_day_baseline` and writes nothing. Re-run with `score:DATE` or `replay:DATE`.

## 8. Limits
- Only replays have run. No live slate yet.
- `x2_settle_legs` ends 2026-12-23. Later legs are fitted on box grades (an early exit counts as a loss) until it is extended.
- PrizePicks alternate multipliers are mostly modelled; Underdog 2024-26 regular multipliers are placeholders; Pick6 .56 is assumed; Betr has none.
- Strict means captured at or before the leg's board as stamped, not proof that it was on screen.
- Tables: 342 MB now. Growth about 4 MB a slate plus up to about 170 MB for the 18 detail dates, so the 600 MB limit is reached during the season.
- Reproducing the choice run needs `LEGS_TABLE=nba_research.x2_final2_dev_legs` (a view without the two Cup finals), because the comparison step fails on dates with no graded leg.

## 9. Baseline refit differences (open item of X2_BASELINE_V2)
Bundles of 2025-03 and 2026-11 fitted again on four runs. With AVX-512 available: identical. With it switched off: 563 and 590 of 88,336 stored numbers differ, at most 7.5e-15 absolute and 9e-14 relative; no model text differs. Priced probabilities over a month of legs (67,818 and 256,792 lines, both layers): 0 difference as stored, 1.8e-14 before rounding. It does not matter. Proposed tolerance for refit_check: relative 1e-9 on numbers, model texts identical.

## 10. Changes of 2026-12-25 and 12-26 (added 2026-12-27 UTC; supersede anything above that says otherwise)

- **Playability columns (12-25):** `x2_daily_final` / `x2_daily_final2` carry `side_status`, `special`, `prediction_market`, `evidence_ts`, plus `play_ok` (status 1, special 0, not prediction market, not alternate, board before tip) and `play_rank` (rank by score among `play_ok` rows per date, app, side). Written after scoring; earlier columns unchanged. NULL = not classified when scored; `x2_legs` is authoritative. Definitions: X2_LEGS_DAILY.md section 10.
- **Value form of the Underdog rule:** rank by `p_win` x multiplier (`x2_daily_final2`, Lower, non-alternate main lines, special 0, not prediction market, no 1H combo, top 10), frozen as tracker rule R80 (UDF2R7-UV). The multiplier-line set R77 uses `p_win` - 0.5345/multiplier > 0.03. Paper tracking only.
- **Defect patch (12-26, X2_DEFECT7_R1.md):** `line` <= 0 is unscoreable (no probability, no score, `play_ok` false, out of future monthly training); discounted PrizePicks "regular" rows get `special` = 6 (dates from 12-27), so `play_ok` is false. No line, price or probability changes. Historical rows are marked in column `defect`.
- **Later studies on this score:** X2_UDF2R7_R1.md, X2_F2VAL8_R1.md, X2_UDCAL8_R1.md (the last keeps raw f2.1 `p_win` x multiplier for Underdog, no recalibration).
