# X2 PERIOD R1: period props and thin markets against the x2_base2 baseline (research only, 2026-12-24)

Script nba/research_x2_period.py (workflow nba-research-run.yml, STAGE=all). All tables are in nba_research.x2_period_eval
(section, row_no, data jsonb). The owner's matrix is section `matrix` (prop x app x side x season x ranking x top 1/2/3/5/7/10/15/20)
and `matrix_pooled`. Rankings: base (baseline probability), base_ev (probability x multiplier), l10 (player's last-10 hit rate),
price (app's own two-sided price), base_mult1 (Underdog multiplier 1.0 only), base_nosharp (no sharp price).

## Verdict
- No cell survives multiple-testing correction against break-even, in period props or thin markets.
- Period props exist in 2026-27 only (Oct-Dec), so the "above break-even in both 2025-26 and 2026-27" test cannot be run on them.
- Thin full-game, per prop: 1 of 314 cells is above break-even and beats placebo in both seasons (about 3 expected by chance if independent).
- The baseline does rank better than random inside a day, and adds a little to the app's price. That is skill, not demonstrated profit.

## 1. Inventory (nba_research.x2_legs)
Period props. All 2026-27, about 53-60 days, NO sharp price (p_mkt null on every leg). No period markets from sharp books found in the two dates sampled.
| app | prop: legs a day (both sides counted) | multiplier |
|---|---|---|
| Betr | pra_h1 124, points_h1 116, points_q1 47 (part alternates), rebounds_q1 51 (mostly Over only), pra_q1 17 legs total | none stored |
| Sleeper | points_q1 126, rebounds_q1 59, assists_q1 27 | stored |
| Fliff sportsbook | same three, same lines and counts as Sleeper, own prices | stored |
| Underdog | rebounds_q1 98, points_q1 82, 1h pra 30, points_h1 29, assists_q1 7; tiny: threes_h1/q1, rebounds_h1, assists_h1, 1q pra | stored modifiers |
| PrizePicks | quarters_with_3+_points 38, quarters_with_5+_points 21 (app odds type demon, a few stars goblin) | none stored |
| Fliff pick'em | none | - |
| Fliff 4th quarter (points, reb, ast) | one day of rows in board_snapshots, not in x2_legs, not graded | - |

Thin full-game markets: blocks, steals, stocks, turnovers on PrizePicks/Underdog/Betr (2024-25 or 2025-26 onward), Sleeper and Fliff (2026-27);
oreb, dreb, fouls, FTA/FTM, FGA/FGM, 2PA/2PM, 3PA, fantasy are 2026-27 only.

Grading: my independent grade from the box and period logs matched x2_legs.won on every leg graded by both (0 differences).
I graded Underdog 1h/1q pra myself (x2_legs leaves them ungraded). Q1 and H1 are unaffected by overtime.
ASSUMED, not tested: apps grade a player who played the game but not the quarter as 0 (no such case in Nov-Dec 10 Q1 legs checked).
No 2nd-half or 4th-quarter leg was graded, so no overtime rule was applied.
Under 1% of legs had no baseline row.

## 2. Scorecard
### Period, main lines, one row per line
| app | n | MAE base mean / median / line / last10 | slope | AUC base / last10 / price | log loss base / price |
|---|---|---|---|---|---|
| Betr | 8145 | 3.34 / 3.32 / 3.31 / 3.44 | 0.36 | .549 / .525 / - | .696 / - |
| Sleeper | 5943 | 1.91 / 1.87 / 1.90 / 1.95 | 0.49 | .562 / .542 / .572 | .692 / .684 |
| Fliff sb | 5932 | 1.91 / 1.87 / 1.90 / 1.95 | 0.49 | .562 / .542 / .572 | .692 / .684 |
| Underdog | 5551 | 2.34 / 2.31 / 2.36 / 2.40 | 0.54 | .569 / .548 / .567 | .687 / .683 |

Mean error ties the line. The median's edge on rebounds/assists Q1 is partly the half-point artefact (integer median against a .5 line).
Slope far below 1: the baseline is overconfident. Price + baseline logit (in-sample on 2026-27, descriptive): baseline coefficient 0.25 (SE 0.07)
on Sleeper/Fliff, 0.39 (0.08) on Underdog; AUC gain about .005-.013.

### Thin, main lines (pooled props)
| app | season | n | MAE mean / line | slope | AUC base / price / sharp market |
|---|---|---|---|---|---|
| PrizePicks | 24-25 | 4893 | .956 / .964 | 0.46 | .538 / - / .508 |
| PrizePicks | 25-26 | 8516 | .934 / .932 | 0.29 | .523 / - / .520 |
| PrizePicks | 26-27 | 28077 | 2.96 / 2.93 | 0.27 | .536 / - / .498 (n 300) |
| Underdog | 26-27 | 10022 | 2.23 / 2.28 | 0.95 | .656 / .660 / .655 |
| Betr | 26-27 | 14722 | 2.45 / 2.44 | 0.32 | .539 / - / .541 |
| Sleeper | 26-27 | 9997 | 3.71 / 3.70 | 0.82 | .602 / .609 / .658 |
| Fliff pick'em | 26-27 | 5544 | .909 / .976 | 1.15 | .652 / .648 / .659 |
| Fliff sb | 26-27 | 6098 | .908 / .974 | 1.09 | .646 / .645 / .658 |

Sharp-priced against unpriced splits are in sections scorecard_thin_priced and scorecard_thin_prop_priced.
AUC on apps with skewed multipliers is high for every method because the price itself separates outcomes.

### Disagreement with the line (side the baseline picks; hit % / stated %)
| gap from 50% | period Over | period Under | thin 26-27 Over | thin 26-27 Under |
|---|---|---|---|---|
| 0-2 | 48.3 / 51 | 50.6 / 51 | 50.9 / 51 | 51.2 / 51 |
| 5-10 | 52.0 / 57 | 56.5 / 57 | 54.7 / 57 | 55.6 / 57 |
| 10-15 | 55.4 / 62 | 61.2 / 62 | 57.8 / 62 | 59.0 / 62 |
| 20+ | 56.1 / 73 | 58.5 / 75 | 64.7 / 74 | 67.1 / 76 |
These pool all apps (the same line can repeat across apps) and ignore price.

## 3. Multiple testing
| set | cells | above break-even | also beat placebo p95 | pass BH 5% vs break-even | pass Bonferroni |
|---|---|---|---|---|---|
| thin, both 25-26 and 26-27 | 314 | 21 | 1 | 0 | 0 |
| period, 26-27 only | 488 | 149 | 80 | 0 | 0 |
| thin, 26-27 only | 1532 | 479 | 245 | 0 | 0 |
Against placebo (not break-even) BH passes 85 period and 309 thin cells in 2026-27. Cells are nested and overlapping, so they are not independent findings.
Placebo is the exact mean and variance of picking the same number of legs at random within the day from the same pool.

Selection check, thin: cells above break-even and placebo in 2025-26 returned -3.2% per leg in 2026-27 (all cells -8.9%); 17 selected, 2 stayed above break-even.

## 4. Surviving cells
Per prop, both seasons: PrizePicks blocks Under top 2 a day (line always .5-type).
| season | legs | hit | ROI at 54.2% |
| 2024-25 | 326 | 53.7% | -1.0% |
| 2025-26 | 379 | 57.8% | +6.6% (p 0.09) |
| 2026-27 | 114 | 59.6% | +10.1% (p 0.12) |
It fails 2024-25, neighbouring ranks are weak (top 3: 52.9, 54.4, 57.5), and at 55.03% it is thinner. Treat as noise-level.

## Watch list (NOT survivors)
### PrizePicks thin Unders pooled across props (chosen after seeing all three seasons)
| top a day | 2024-25 | 2025-26 | 2026-27 (legs 26-27) |
|---|---|---|---|
| 3 | 55.4 | 57.2 | 59.9 (177) |
| 5 | 55.1 | 57.0 | 58.6 (295) |
| 10 | 55.3 | 55.1 | 56.9 (590) |
Top 5, 7, 10 are above 54.2% and above placebo p95 in all three seasons. p against break-even for top 5: 0.29, 0.03, 0.10.
The prop mix changes in 2026-27 (mean line 1.5 before, 10.6 after: new props enter), so this is not the same bet across seasons.
Composition per prop was not broken down. No slip-level or correlation test.

### Period, one season only (ROI per leg; Oct-Nov / Dec)
| cell | legs | a day | hit | break-even | ROI | p | split |
|---|---|---|---|---|---|---|---|
| Underdog points_h1 Under top 5 | 193 | 4.8 | 64.8 | 58.0 (real modifiers) | +11.3% | .024 | +11.1 / +11.5 |
| Betr pra_h1 Under top 10 | 517 | 9.9 | 58.0 | 54.3 (assumed) | +7.0% | .035 | +8.9 / +3.5 |
| Betr pra_h1 Under top 20 | 1016 | 19.5 | 56.3 | 54.3 | +3.8% | .075 | +5.9 / -0.1 |
| Fliff sb rebounds_q1 Under top 10 | 478 | 8.7 | 65.3 | 61.5 (stored price) | +6.7% | .011 | +8.4 / +4.0 |
| Sleeper rebounds_q1 Under top 10 | 478 | 8.7 | 65.3 | 63.4 | +3.5% | .10 | +5.3 / +0.8 |
Period Unders pooled, top 20 a day: Underdog base_ev 58.2% vs 55.0% (+6.0%, 1025 legs); Betr 56.5 vs 54.3 (+4.1%); Fliff sb 60.6 vs 59.4 (+2.1%);
Sleeper -0.9%. Random Unders in the same pools returned -3.4% to -6.8%.
Sleeper and Fliff sb carry the same lines and outcomes, so they are one piece of evidence, not two.

## Price artefacts
- Underdog 2026-27 thin Unders, top 1-3 a day, hit 86-88% and LOSE 3-7% after the real modifier. 2024-25 and 2025-26 Underdog thin main lines carry a
  placeholder multiplier of 1.0, so their 55-60% Under hit rates must not be read as profit.
- PrizePicks quarters_with_3+_points: top 1 a day hit 60.4% (53 legs, stated 48%), top 3 51.6% against about 23% for all legs. No multiplier is stored,
  and the top ranks likely include the stars PrizePicks marks goblin, so it cannot be judged. Needs quoted multipliers.
  The baseline probability here assumes independent quarters.

## Not verified
- Betr payout on these legs (no multiplier stored); any reduced payout would remove the Betr cells.
- Whether each app accepts these period legs, and Unders, in the slip sizes assumed. Fliff sb parlay pricing as a product of leg prices.
- Break-even used: PrizePicks 54.2, Betr 54.25, Underdog 53.45 divided by the modifier, Sleeper/Fliff 1/multiplier. At 55.03 the PrizePicks margins shrink.
- Thin goblin/demon legs were not scored (multipliers modelled or missing). No ROI by slip, drawdown or capacity test.
- Nothing was tuned on 2026-27, but the watch list above was picked by looking at it.

## Next
Freeze the watch-list rules as written and score them forward from 2026-12-23 without changes; capture quarters_with multipliers.
