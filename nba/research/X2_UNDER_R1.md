# X2 UNDER R1: PrizePicks regular Under top-20 (research only)

## PRE-REGISTRATION (committed after the dev run, before the validation and final runs; commit bc3c23ba)
Dev run 51632189041 (`STAGE=dev`, loads nothing after 2026-01-31). Script `nba/research_x2_under.py`.

Original rule (`orig`): PrizePicks regular Unders, one leg per player per day, top 20 a day by the baseline probability (base2 + at-line availability
adjustment), voids kept in the ranking (executable version). Dev ROI: 2024-25 +1.6%, 2025-26 to Jan 31 +0.9%, pooled +1.4% [-1.1, +3.9].

Candidates (at most 5; all picked from 46 variants tried on dev, all differences from `orig` are well inside the noise):
| name | rule | dev ROI 24-25 / 25-26 |
|---|---|---|
| `n10` | top 10 instead of 20 | +2.5 / +2.8 |
| `q60` | rank each leg by its percentile among the same prop's Under probabilities of the prior 60 days, top 20 | +0.8 / +2.6 |
| `q60+n10` | same, top 10 | +1.8 / +3.5 |
| `agree50+n10` | drop legs whose exact-line sportsbook price gives Under < 50%, top 10 | +2.2 / +2.7 |
| `blend+n10` | mean of baseline and sportsbook logits (no price = 50%), top 10 | +2.5 / +1.9 |

Selection rule on validation (2026-02-01 to 2026-06-30), fixed now: take the candidate with the highest validation flat ROI, but only if that ROI is above
zero AND at least 1.0 point above `orig` on the same window. Otherwise the chosen rule is `orig`.

Contamination, stated up front: earlier X2 studies already showed the full 2025-26 and the 2026-27 results of the original rule (+2.2% and +4.6% with
voids removed), and I read them. The 2026-27 test is therefore not blind for `orig`; it is blind only for the new candidate variants' numbers.

## VALIDATION and CHOICE (committed before the final run)
| rule | legs | hit | ROI [95% day bootstrap] | without best 5 days | minus `orig` [95%] |
|---|---|---|---|---|---|
| orig | 2147 | .567 | +3.0 [-0.7, 6.8] | +1.3 | - |
| n10 | 1100 | .567 | +3.1 [-2.8, 8.8] | -0.2 | +0.0 [-4.1, 4.2] |
| q60 | 2147 | .557 | +1.2 [-2.4, 4.7] | -0.7 | -1.9 [-4.0, 0.4] |
| q60+n10 | 1100 | .570 | +3.5 [-2.1, 9.2] | +0.3 | +0.5 [-4.2, 5.2] |
| agree50+n10 | 1100 | .575 | +4.5 [-0.9, 10.1] | +1.3 | +1.4 [-2.3, 5.3] |
| blend+n10 | 1100 | .565 | +2.6 [-3.1, 8.2] | -0.9 | -0.5 [-4.4, 3.5] |

**CHOSEN, by the pre-written rule: `agree50+n10`** (+4.5 > 0 and 1.4 points above `orig`). The gap is not statistically distinguishable from zero.
