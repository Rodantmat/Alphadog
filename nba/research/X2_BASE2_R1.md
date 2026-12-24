# X2 BASE2 round 1: prototype board-agnostic baseline (research only, 2026-12-24)

Script `nba/research_x2_base2.py`, workflow `nba-research-run.yml`, env `STAGE=sample|all`.
Runs: sample 51502988282 and 51504868676 (2026-01-05..25), full 51505859478 (failed in grading: dtype bug, nothing saved), **full 51515197042 (all numbers below)**.

## Verdict
- As a projection system it is clearly better than the current baseline: lower error on minutes and on every prop with a comparable old projection, near-zero bias, 53 props for every expected player every day.
- It does **not** beat the market. On PrizePicks regular lines the log loss of its raw probabilities is worse than a coin flip in all three seasons, because it is far too confident about its gaps to the line.
- Its ranking has a small real signal on top of that (top-5 lists +2 to +4 points over random). Most of it stays under the roughly 56% per-leg break-even used in x2_legs (1/1.7857).

## Method
1. Minutes: LightGBM on 28 as-of features, refit monthly on earlier months only.
2. Rates: minutes x shrunk recency-weighted per-minute rate x opponent factor (overall and by position), corrected by a Poisson GBM with that product as offset. 41 base targets (17 full game + pts/reb/ast/3PM for Q1-Q4, H1, H2).
3. Combos: means are summed; the spread is fitted on the combo's own past errors, so covariance of the parts is included empirically (no simulation).
4. Distribution: negative binomial (gamma for fantasy score), per-row dispersion from a small GBM, then a calibration map (PIT) by stat and size of projection. Both are fitted on out-of-fold predictions from earlier months only.
5. Optional daily layer (`abs_*`): minutes and rates refitted with teammates listed Out/Doubtful at board time. Kept separate; the baseline never sees it.

## Storage
| object | content | size |
|---|---|---|
| nba_research.x2_base2 | 89,344 player-days, 484 dates, 2024-10-22..2026-12-22; arrays mean[], phi[] (53 props) plus abs_* | 89 MB |
| x2_base2_props, x2_base2_cal | prop index and distribution; calibration maps by month | 2 MB |
| x2_base2_eval | every result table as JSON (`section`, `row_no`, `data`) | 2 MB |
| view x2_base2_v | one row per player/prop/day | - |

P(over line) = 1 - G(F(line)); F = negative binomial with r = mean/(phi-1), p = 1/phi (gamma: shape mean/phi, scale phi); G = the row of x2_base2_cal for that prop, month and mu_bin. The maps for `abs_*` are not stored, so its calibrated ladder cannot be rebuilt from the table yet.
The owner's full matrix (prop x side x season x model x top 1/2/3/5/7/10/15/20/all, with placebo) is `section='matrix'`, 4,680 rows.

## Leakage audit
- Truncation test: features of 5 dates rebuilt with every game on or after that date removed: 550,346 values, 0 different.
- Grading join: x2_legs.stat_actual equals the box score on all 2,638,984 graded legs.
- Lookups use the last game with date strictly before d. Models, dispersion and calibration use only months before the month predicted.

| features | why as-of |
|---|---|
| minutes: recency means (3/5/10/20 games), last game, spread, starter last/recent | player's games before d |
| rest, career games, games since a gap, last gap, season game number, new team, team games missed | dates and teams of games before d; tonight's schedule is public |
| team/opponent net margin, pace, back-to-back | team games before d |
| regular minutes missing from the team's LAST game | last completed game only |
| per-minute rates (half-lives 5-80 games), volatility | games before d |
| position prior, opponent factors | league / opponent games before d |
| position | static fact from x2_signals_player |
| home, opponent, month, postseason | schedule |
| abs layer only: inj_status_w | last report at or before the board snapshot; report time zone not verified by me |

Not strictly as-of: rows with `asof_universe = false` (just traded, debut, or out more than 20 team games) take the player's team from the box score. That is a roster fact, but the live system would need a roster feed for them.

What was tuned where: half-lives and shrinkage on games before 2025-10-01; formula / GBM / average choice on 2024-25. I changed GBM size once after seeing the January 2026 sample, so 2025-26 is not perfectly clean. Nothing was changed after any 2026-27 result.

## Minutes MAE (played games)
| set | season | n | new | last 5 | last 10 | old baseline | with absences |
|---|---|---|---|---|---|---|---|
| all players | 2024-25 | 28,115 | 4.86 | 5.16 | 5.23 | - | - |
| all players | 2025-26 | 28,588 | 4.83 | 5.14 | 5.24 | - | - |
| all players | 2026-27 | 9,546 | 4.59 | 5.03 | 5.15 | - | - |
| with an old projection | 2024-25 | 23,582 | 4.82 | 5.13 | 5.19 | 5.35 | 4.71 |
| with an old projection | 2025-26 | 24,367 | 4.77 | 5.08 | 5.17 | 5.30 | 4.62 |
| with an old projection | 2026-27 | 8,756 | 4.55 | 5.01 | 5.14 | 5.32 | 4.45 |
| role-up (last 5 at least 4 above last 10) | 2026-27 | 438 | 5.14 | 6.51 | 6.83 | 6.42 | 5.07 |

"Old" is `baseline_history_h.proj_min` (all its players). X2_PROJ_ERROR.md reports 4.74 on priced players only; the populations differ.

## Projection MAE on regular lines (one row per player/prop/day)
"New" is the median forecast, "old" the old anchor on the rows where it exists.
| prop | 2025-26 old / new / line | 2026-27 old / new / line |
|---|---|---|
| points | 5.280 / 5.088 / 4.968 | 5.226 / 5.016 / 4.919 |
| rebounds | 2.304 / 2.203 / 2.213 | 2.115 / 1.960 / 2.007 |
| assists | 1.968 / 1.882 / 1.874 | 1.691 / 1.582 / 1.677 |
| pra | 6.695 / 6.423 / 6.203 | 6.642 / 6.345 / 6.166 |
| pts_reb | 6.218 / 5.985 / 5.822 | 6.155 / 5.929 / 5.819 |
| pts_ast | 5.893 / 5.671 / 5.479 | 5.949 / 5.705 / 5.562 |
| reb_ast | 3.089 / 2.979 / 2.944 | 2.992 / 2.833 / 2.893 |
| threes made | 1.253 / 1.161 / 1.194 | 1.190 / 1.045 / 1.112 |
| steals | 0.810 / 0.761 / 0.792 | 0.875 / 0.733 / 0.847 |
| blocks | 0.807 / 0.746 / 0.784 | 0.885 / 0.745 / 0.908 |
| turnovers | 1.095 / 1.039 / 1.059 | 1.162 / 1.085 / 1.122 |

The line stays ahead on points and all points combos. On low counts the comparison flatters us: a line of 0.5 or 1.5 cannot equal the outcome, a whole-number median can. Mean bias of the new projection is within 0.16 on the props above (old: about -0.9 points, -1.1 PRA per X2_PROJ_ERROR.md).

## Regular lines: calibration, AUC, log loss (one row per line, Over side)
Slope 1.0 = honest confidence. "3-way" = rows where new, old and market all exist.
| app, season | slope new / old | AUC 3-way new / old / market | log loss 3-way new / old / market |
|---|---|---|---|
| PrizePicks 2024-25 | 0.07 / 0.02 | 0.508 / 0.504 / 0.519 | 0.707 / 0.739 / 0.693 |
| PrizePicks 2025-26 | 0.13 / 0.06 | 0.512 / 0.511 / 0.517 | 0.708 / 0.736 / 0.693 |
| PrizePicks 2026-27 | 0.19 / 0.04 | 0.511 / 0.500 / 0.521 | 0.708 / 0.742 / 0.692 |
| Underdog 2024-25 | 0.05 / 0.01 | 0.508 / 0.504 / 0.519 | 0.708 / 0.740 / 0.693 |
| Underdog 2025-26 | 0.08 / 0.06 | 0.509 / 0.512 / 0.521 | 0.709 / 0.735 / 0.692 |

A coin flip has log loss 0.693. The new baseline is better than the old by 0.027-0.034 (many day-clustered standard errors) and worse than the market by 0.015-0.016 on PrizePicks.
Adding it to the market (fitted on earlier seasons): log loss change on PrizePicks -0.0001 (SE 0.00004) in 2025-26 and -0.0001 (SE 0.0001) in 2026-27. The weight is positive in both, but the gain is too small to matter alone.

**Underdog 2026-27 is not comparable.** Its main lines now carry skewed payouts (lower_payout Under hits 58.8% at factor 0.82, higher_payout Over 28.5% at 2.65). High hit rates there are price, not edge; the average return is below 1 in every group. All Underdog 2026-27 "bands" are discarded for that reason.

Alternate lines, PrizePicks goblins and demons (easier: the ladder itself separates outcomes): slope 0.92 / 0.93 / 0.95, against 0.73 / 0.75 / 0.80 for the old one; log loss 0.547 vs 0.573 on common 2026-27 rows. On rows with a market price the market is still better (0.664 vs 0.676).

## Top-N by day, PrizePicks regular lines, all props pooled (hit %, placebo = random ranking)
| side, top | 2024-25 new / old / placebo | 2025-26 new / old / placebo | 2026-27 new / old / placebo |
|---|---|---|---|
| Over 1 | 49.7 / 49.1 / 48.2 | 51.8 / 47.9 / 47.4 | 53.4 / 51.8 / 48.3 |
| Over 5 | 49.5 / 49.1 / 48.2 | 50.3 / 49.3 / 47.7 | 52.6 / 49.8 / 48.5 |
| Over 10 | 49.4 / 48.9 / 48.2 | 49.6 / 48.8 / 47.8 | 51.3 / 48.6 / 48.5 |
| Under 1 | 52.9 / 52.0 / 51.9 | 54.6 / 54.4 / 52.6 | 56.1 / 56.3 / 51.7 |
| Under 5 | 52.8 / 51.0 / 51.9 | 54.6 / 53.6 / 52.3 | 53.8 / 53.3 / 51.5 |
| Under 10 | 52.2 / 51.3 / 51.8 | 53.5 / 52.7 / 52.2 | 53.2 / 52.2 / 51.5 |

Top 1 of each prop is predicted at 61-71% and hits 50-56%: the stated probability is not usable as a hit rate against a line.

### PrizePicks bands at 55%+ that beat the 95th placebo percentile in both 2025-26 and 2026-27
| prop, side | top | 2024-25 | 2025-26 | 2026-27 (legs) |
|---|---|---|---|---|
| rebounds Over | 1 | 52.1 | 59.3 | 69.5 (59) |
| rebounds Over | 3 | 52.3 | 55.0 | 58.8 (177) |
| rebounds Under | 7 | 54.9 | 56.0 | 56.2 (413) |
| rebounds Under | 10 | 53.3 | 55.1 | 56.3 (588) |
| blocks Under | 2 | 53.4 | 57.5 | 59.6 (114) |

- 21 of 192 PrizePicks cells beat placebo in both seasons (old: 10); chance alone would give about 0.5 if cells were independent, but they are nested, so read it as "some signal", not 21 findings.
- Only rebounds Over (top 1-3) also beats placebo in 2024-25, at 52-53%, which is under break-even. Rebounds is the one prop with support in every season. None of these is ready to bet.

## Disagreement with the line, PrizePicks regular (side picked by the new baseline)
| gap from 50% | 2024-25 Over / Under | 2025-26 Over / Under | 2026-27 Over / Under |
|---|---|---|---|
| 0-2 pts | 50.0 / 50.7 | 48.2 / 51.3 | 47.6 / 50.7 |
| 5-10 pts | 49.7 / 51.8 | 50.1 / 52.5 | 51.0 / 53.6 |
| 10-15 pts | 49.6 / 53.4 | 51.4 / 53.1 | 52.0 / 55.3 |
| 20+ pts | 50.9 / 51.3 | 57.0 / 53.9 | 58.0 / 52.4 |

Hit rate rises with disagreement in 2025-26 and 2026-27, weakly and not in 2024-25. The 20+ Over cells are 635 and 593 legs, standard error about 3 points.

## Coverage
| season | as-of players a day (expected 8+ min) | share of them who played | share of 10+ minute players covered | share of 20+ minute players |
|---|---|---|---|---|
| 2024-25 | 172 | 70% | 97.5% | 98.8% |
| 2025-26 | 182 | 69% | 97.6% | 98.8% |
| 2026-27 | 221 | 67% | 97.1% | 98.4% |

Each player has all 53 props. About 30% did not play: removing them needs the injury report, which is daily data. The old baseline_hp is present on 72% / 82% / 70% of graded PrizePicks regular lines; the new one scored all of them.
Not built: double/triple double, dunks, quarters with 3+/5+ points, two-player combos, first basket.

## Absence layer
Minutes MAE falls another 0.10-0.15 and points MAE about 0.03-0.04. Log loss on PrizePicks regular lines improves by 0.0015 (SE 0.0008), 0.0038 (0.0009), 0.0028 (0.0007) by season; AUC moves by 0.001-0.003. It makes the projection better, but the line already contains the same news.

## Not verified
- Injury-report time zone (taken from the X2_SIGNALS certification).
- H2 is defined as full game minus H1, overtime included; no H2 legs exist to confirm the apps' rule.
- Period props have legs in 2026-27 only, so no cross-season check.
- Whether the old baseline's constants were fitted on the seasons it is compared on (that would favour the old one).
- No ROI, slip or payout simulation was run.
