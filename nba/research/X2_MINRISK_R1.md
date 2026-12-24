# X2 MINRISK R1: can we predict the big-minute games that beat our LESS legs? (2026-12-24, research only)

Script `nba/research_x2_minrisk.py` (`STAGE=dev|final`). Results `nba_research.x2_minrisk_out`, scores `nba_research.x2_minrisk_scores`.

## Verdict
1. **The upside is only weakly predictable at the cut-off.** AUC for "4+ minutes above expectation" is .59 / .60 / .56 (2024-25 / 2025-26 / 2026-27). The baseline's own spread gives .56 / .54 / .52. A coin flip is .50.
2. **It does not help the legs.** Inside the PrizePicks top 20 LESS the score still ranks who gets big minutes (AUC .59 to .60) but does not rank who loses (AUC .49 / .49 / .50).
3. **None of the 10 pre-registered rules beats the plain selection in 2026-27.** Best raw p .35, all Holm 1.0. Nine of ten were below plain.
4. **Do not drop risky players.** The third of the list with the highest predicted upside hit as well as or better than the rest in every window on PrizePicks.
5. The +38% to +47% minutes oracle of X2_R6TEST_R1 is not reachable with this information. Most of the upside stays unexplained even when overtime, late absences and teammate exits are known afterwards.

## Protocol
- Target: actual minutes minus `exp_min` of the baseline day layer (formula v2.2 in both runs), players who played, not listed out. Reported on `exp_min` >= 12 and `p_play` >= .5.
- Development to 2026-01-31, validation 2026-02-01 to 06-30, 2026-27 read once. First scored month is 2024-12 (the day layer starts 2024-10-22 and needs training games).
- Monthly walk-forward: each month's models use games before its first day. LightGBM and ridge logistic for up4, up6, down4; LightGBM quantiles 3, 10, 25, 50, 75, 90, 97. Hyper-parameters fixed in advance, not tuned.
- 166 features: 73 the baseline already has, 93 new (own surprise history, minutes shape and slope, team rotation habits, depth, probability-weighted late absences, rest habits, foul-prone competitors, absorption when these very teammates sat, season phase).
- Legs: loader, availability-adjusted probability, break-evens and official settlement from `research_x2_r6test.py`. Plain list = probability / break-even, one leg per player, top N. It reproduces 8,727 legs of the frozen R13 list (R13 has 8,804; mine loses 77).
- Commits: script `2c3d83a6`, 10 rules `3e6e3b34`, runs 51661497626 (dev) and 51664457359 (final).

## 1. Base rates (share of played games)
| | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| +4 or more | 24.4% | 23.5% | 22.6% |
| +6 or more | 14.8% | 13.9% | 13.1% |
| -4 or less | 23.0% | 23.3% | 22.9% |
| +4: starter / rotation / fringe | 23 / 26 / 24 | 24 / 24 / 22 | 23 / 22 / 23 |
| +4: expected 10-16 / 16-22 / 22-28 / 28-33 / 33+ | 29 / 27 / 27 / 23 / 19 | 26 / 26 / 24 / 23 / 19 | 24 / 23 / 25 / 23 / 13 |

## 2. Predictability
AUC, model against the baseline's own minutes cell (18 cells of expected minutes x volatility). Lift = rate in the top / bottom tenth divided by the base rate.

| target | season | n | base | AUC model | AUC cell | lift top | lift bottom |
|---|---|---|---|---|---|---|---|
| +4 | 2024-25 | 17,937 | .247 | .588 | .563 | 1.43 | .69 |
| +4 | 2025-26 | 23,621 | .239 | .602 | .542 | 1.54 | .54 |
| +4 | 2026-27 | 8,091 | .225 | .557 | .524 | 1.26 | .59 |
| +6 | 2024-25 | 17,937 | .145 | .636 | .608 | 1.90 | .49 |
| +6 | 2025-26 | 23,621 | .137 | .636 | .588 | 1.86 | .40 |
| +6 | 2026-27 | 8,091 | .125 | .602 | .568 | 1.54 | .36 |
| -4 | 2024-25 | 17,937 | .223 | .577 | .550 | 1.44 | .76 |
| -4 | 2025-26 | 23,621 | .225 | .594 | .550 | 1.62 | .67 |
| -4 | 2026-27 | 8,091 | .218 | .593 | .566 | 1.65 | .55 |

- The gain over the cell is real: +4, day-clustered 95%, dev +.034 to +.048, validation +.048 to +.078, 2026-27 +.014 to +.054.
- Brier skill over the cell: 1.4% / 2.3% / 0.5% (dev / validation / 2026-27). Calibration slope .88 / .97 / .74.
- Ridge logistic is about level with boosting (+4: .590 / .581 / .564).
- `min_q90` and `min_sd` alone: .55 to .56 dev, .53 to .54 validation, .53 in 2026-27.
- Spread and total (only lines stamped before the cut-off, 28% of rows) and 102 stored profile features add nothing: +.002 AUC at most.
- Quantiles: the 90% point improves pinball loss by 1.9% / 2.8% / 2.5%; the median by 1.1% / 1.3% / 0.2%.
- Most used features for +4: minutes not yet allocated on the team, recent size of the player's own surprises, expected minutes, games played this season, absorption.

## 3. Why it does not help
PrizePicks top 20 LESS:

| | dev | validation | 2026-27 |
|---|---|---|---|
| legs that got +4 | 30% | 34% | 31% |
| hit when +4 / when not | 34 / 65 | 40 / 65 | 36 / 67 |
| AUC of the score for +4 | .590 | .601 | .594 |
| AUC of the score for losing | .491 | .487 | .503 |
| ROI by risk third, low / mid / high | -2.3 / +2.2 / +3.4 | +2.8 / +2.8 / +3.2 | +6.8 / -4.2 / +11.7 |

Big minutes do kill the leg, but legs with high predicted risk win at least as often as the rest. Reading (inference, not tested): those lines already carry the upside, so avoiding them gives up a fair or better price.

High-risk third against the other two on the other apps, top 20 LESS: Underdog better in all three windows (2.9 / 1.8 / 10.8), Betr mixed (7.3 / 0.8 / -0.4), Sleeper +6.5 and Fliff +14.6 in 2026-27 only.

## 4. The 10 frozen rules
Forms: **drop** = plain top 20, then remove the 35% (M9: 50%) of the day's legs with the highest risk, no refill. **gate** = remove players above the 65% point of all earlier months' scores before ranking, refill. **mixv2 / mixshift** = re-rank by a probability integrated over the predicted minutes distribution (mixv2 also swaps the expected minutes to baseline v2).
ROI % [95% day-clustered], graded legs. Days: PrizePicks, Underdog and Sleeper 60, Betr 53, Fliff 54 in 2026-27; PrizePicks 274 / 110, Betr 66 / 111, Underdog 275 / 111 in dev / validation.

| rule | dev | validation | 2026-27 | plain 26-27 | minus plain 26-27 | random drop 26-27 |
|---|---|---|---|---|---|---|
| M1 PrizePicks LESS 20, drop up6 | +1.0 [-2.1, 4.2] 3,219 | +5.0 [0.1, 9.8] 1,312 | +4.2 [-1.4, 9.9] 706 | +4.9 | -0.7 [-4.4, 3.1] | +4.9 [1.1, 9.0] |
| M2 PrizePicks LESS 20, gate up6 | +1.4 [-1.2, 4.0] 4,654 | +3.7 [-0.3, 7.5] 1,880 | +4.2 [-0.5, 8.5] 1,099 | +4.9 | -0.8 [-4.5, 3.1] | +4.9 [2.6, 7.5] |
| M3 PrizePicks LESS 10, mixv2 | +4.7 [1.4, 8.3] 2,545 | +3.5 [-2.4, 9.2] 1,006 | +3.1 [-4.3, 10.6] 543 | +8.8 | -5.7 [-11.8, 0.4] | - |
| M4 Betr LESS 20, drop up6 | +5.9 [0.1, 11.7] 808 | +2.4 [-2.6, 7.4] 1,302 | +0.1 [-6.4, 6.4] 641 | -0.7 | +0.7 [-3.0, 5.0] | -0.6 [-4.8, 3.4] |
| M5 Betr LESS 5, mixshift | +4.1 [-5.4, 13.3] 309 | +7.9 [0.2, 15.4] 522 | +5.6 [-4.7, 16.8] 246 | +8.1 | -2.5 [-9.2, 3.8] | - |
| M6 Underdog LESS 20, drop up6 | +1.6 [-1.6, 4.8] 3,363 | +2.9 [-2.5, 8.0] 1,308 | -1.5 [-8.7, 5.4] 696 | +1.0 | -2.4 [-6.9, 2.4] | +0.9 [-3.1, 4.8] |
| M7 Sleeper LESS 20, drop up6 | no data | no data | -7.6 [-13.8, -1.2] 751 | -2.6 | -4.9 [-8.7, -0.7] | -2.6 [-6.6, 1.2] |
| M8 Fliff LESS 20, drop up6 | no data | no data | -5.1 [-11.3, 1.8] 672 | +1.4 | -6.5 [-11.5, -1.8] | +1.4 [-2.9, 5.6] |
| M9 PrizePicks MORE 20, drop down4 | -0.4 [-3.9, 3.1] 2,466 | -0.8 [-6.4, 4.8] 985 | -3.2 [-10.6, 4.4] 537 | +0.8 | -4.0 [-9.3, 1.1] | +0.7 [-4.9, 5.8] |
| M10 Underdog LESS 10, mixv2 | +3.4 [-0.2, 7.0] 2,642 | +3.3 [-2.0, 8.9] 1,064 | -6.4 [-14.9, 1.9] 553 | -1.5 | -4.9 [-11.8, 2.3] | - |

- Holm, ROI above zero: smallest .38 (M2). Holm, better than plain: 1.0 for all.
- Half / whole lines in 2026-27: M1 +4.5 (452) / +3.7 (254); M2 +4.7 (736) / +3.1 (363); M3 +3.9 (348) / +1.6 (195); M4 -0.8 (449) / +2.2 (192); M5 +2.2 (176) / +14.2 (70); M9 -3.8 (270) / -2.7 (267). Underdog, Sleeper and Fliff: half only.

### Whole grid (exploratory: 5 apps, both sides, top 5 / 10 / 20, 14 variants)
| window | cells | interval above plain | interval below plain | average difference |
|---|---|---|---|---|
| dev | 252 | 5 | 10 | -0.6 points |
| validation | 252 | 4 | 26 | -0.9 |
| 2026-27 | 420 | 3 | 39 | -1.1 |

Chance alone would give about 2.5% in each direction (cells are correlated). In 2026-27, 30 of the 210 LESS cells are reliably worse and 2 better.
- **The minutes-mixture lead of X2_DIST_R1 did not carry over to the frozen probability.** The same kind of mixture on the frozen mean, PrizePicks top 10: -1.6 / -1.3 / -2.2 against plain; with the predicted distribution -1.2 / -1.4 / -3.0. R34 uses the baseline v2 mean, a different ranking, so this does not close R34.
- MORE: preferring high upside or avoiding downside gives no repeatable gain on any app.

## 5. What stays unpredictable
"Extra" = observed +4 games minus what the same risk tenth gets without the event, as a share of all +4 games.

| event, unknown at the cut-off | dev | validation | 2026-27 |
|---|---|---|---|
| teammate expected to play (15+ minutes) does not * | 12% | 9% | 13% |
| teammate leaves early | 7% | 6% | 9% |
| overtime | 6% | 5% | 6% |
| teammate foul trouble | 1% | 2% | 2% |
| any of these | 31% | 34% | not valid (defect 1) |
| blowout | -16% | -22% | -14% |

\* Recomputed by SQL with baseline `exp_min` >= 15 and `p_play` >= .5.

- About two thirds of the big-minute games are tied to none of these events: coach decisions and how the game went.
- Blowouts lower the chance of +4 (15-18% against 28-30% otherwise).
- Losing PrizePicks top-20 legs with +4 (44 to 47% of losers): overtime in 12 / 12 / 14% against 5 / 6 / 5% of all legs; a late teammate absence in 57 / 63% against 48 / 55% (dev / validation).
- **Value of later news:** knowing every late absence lifts AUC from .595 to .618 and the explained share of the minutes error from 2.3% to 3.9% (validation). Knowing overtime, margin, exits and fouls as well: .692 and 9.7%. So a later cut-off or lineup feed is worth little for this problem, and about 90% of the minutes error stays unexplained even with hindsight.

## 6. Leak certification
Five dates rebuilt with every result dated on or after the date removed, monthly models refitted from that input: 2025-03-06, 2025-12-26, 2026-10-29, 2026-11-23, 2026-12-22. 1,443 rows, 239,538 feature values, 1,200 scored players: **0 differences** in features and scores. All 74,394 stored dev rows had identical feature hashes when rebuilt in the final run.

## 7. Known defects
1. **Phantom roster players, 2026-27 only.** Roster-only rows (src 2) exist only this season (5,156 rows, average chance to play .20). They have no "games missed" value and I treated them as available. This inflates depth and vacated-minutes features and makes the "unlisted absence" flags of 2026-27 invalid (about 80% of legs flagged). Effect on the score looks nil: AUC .556 in teams with such players, .558 without. Not fixed, because a repaired run would be a second read of 2026-27.
2. In 2024-26 part of the legs were captured before the cut-off (PrizePicks 21% dev, 26% validation; Betr 42% / 28%), so the score can know later news than the line. That flatters the filters there, and they still do not win. 2026-27: 99.6% or more captured after.
3. Underdog 2024-26 multipliers are placeholders (1.0). Those cells were first computed in the final run and did not inform rule choice. The PrizePicks and Betr rules were chosen from a grid, so their dev / validation figures are selected.

## 8. Forward tracking and porting
- **Proposed for paper tracking as a filter or re-rank: none.** M1 to M10 stay as tested here; exact definitions are the `RULES` block of the script at `3e6e3b34`.
- **One reverse lead, found after seeing 2026-27, not evidence:** `H1` = plain top 20 LESS (R13 for PrizePicks), keep the 7 legs of the day with the highest `p_up4`, ties by name key. If tracked it must be compared with the other 13 legs of the same list. The apps share many players, so they are not independent confirmation.
- To compute the score live: after the baseline DAY layer of the slate, run `build()` on `x2_bv2_core.assemble(before=D)` with the stored listing and C / D rows, then predict with the month's bundle (`x2_minrisk_models` holds 2026-12) and refit on the first slate of each month. Fix defect 1 first. A replayed date took 7 to 15 seconds including a refit. **Not worth wiring in on this evidence.**

## 9. Measured, assumed, not verified
- Measured: all tables, from stored data.
- Assumed: break-evens of the existing pipeline (PrizePicks, Betr .5503; Underdog .5345 / multiplier; Sleeper, Fliff 1 / multiplier); flat single legs, no slip effects; `x2_dist_params` are as-of as documented; birth dates and positions are static.
- Not verified: why high-risk legs hold up (line pricing is an inference); playoffs separately; other hyper-parameters; whether a model trained directly on leg losses would do better.

## Files and tables
| object | content | size |
|---|---|---|
| `nba/research_x2_minrisk.py` | code | 58 KB |
| `nba_research.x2_minrisk_scores` | 94,372 player-games, 447 dates, 2024-12-01 to 2026-12-23: p_up4, p_up6, p_dn4, minutes q50 / q75 / q90, feature hash, controls; version `minrisk_r1:edbc7e4e` | 26 MB |
| `nba_research.x2_minrisk_out` | 2,317 result rows (stage dev / final) | 7 MB |
| `nba_research.x2_minrisk_models` | the 2026-12 bundle | 0.7 MB |
