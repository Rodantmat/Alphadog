# X2 UNDER R1: PrizePicks regular Under top-20 (research only)

## PRE-REGISTRATION (committed after the dev run, before the validation and final runs)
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
