# Season bar, phase 2: first pass (market + trailings + raw form). 2026-12-23

Script: nba/research_x_deep_data.py (+ _fast, _trail). Full tables: nba_research.x_deep_data_slips_fast, x_deep_data_placebo_fast. Models (GBM, logit, Poisson/NB, quantile, blends) and signal filters were still running when this was written.

Bar: 26/27 ROI > 30% to Nov 8 (A) and > 45% from Nov 9 (B), with at least 10 A slips and 30 B slips. 140,219 strategies tried (all apps).

## Placebo (outcomes shuffled within day, app, prop, line type, side, multiplier band; 10 shuffles)

| app | clear the bar (real) | placebo mean | placebo max | pick top 20 on 25/26 + 26A, result on 26B |
|---|---|---|---|---|
| PrizePicks | 2106 | 1028 | 1712 | +65% (95% of the 20 positive) |
| Underdog | 15 | 65 | 134 | -45% |
| Sleeper | 20 | 6 | 15 | -40% |
| Fliff | 13 | 40 | 89 | -39% |
| Betr | 4 | 0.2 | 2 | -34% |

Reading: only PrizePicks shows more passes than chance that also carry over out of sample. Even there, about half the passes are what luck produces. Underdog and Fliff pass counts are BELOW chance. Selecting on 25/26 alone did not carry into 26/27 on any app.

## PrizePicks (43 strategies pass and also have 25/26 > 0, both B halves > 0, B without best 3 days > 0, 25/26 slips >= 50)

| signal | legs | slips | per day | A | B | 25/26 | B half 1 | B half 2 | B ex best 3 days | losing days | longest losing run | max DD (units) | slips A/B/25-26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hit rate vs line, same home/away, >=.55 | regular+goblin | 6 Power | 3 | 89 | 220 | 13 | 288 | 93 | 91 | 88% | 33 | 127 | 27/72/317 |
| same | regular+goblin | 6 Flex | 3 | 67 | 146 | 4 | 191 | 61 | 63 | 81% | 23 | 91 | 27/72/317 |
| hit rate vs line, last 10, >=.55, Over | all line types | 5 Power | 6 | 197 | 152 | 14 | 73 | 447 | 57 | 78% | 11 | 36 | 26/99/93 |
| player+prop+side trailing, >=.575 | all line types | 4 Power | 6 | 131 | 100 | 1 | 66 | 207 | 56 | 53% | 5 | 32 | 24/96/171 |
| position vs opponent trailing, >=.55, Over | all line types | 5 Power | 30 | 40 | 151 | 137 | 97 | 370 | 49 | 77% | 13 | 238 | 27/127/703 |

All ROI in %. "ex best 3 days" is over A+B. These figures are inflated by selection (best of many) and by small A samples (24-27 slips). Expect much less live; the out-of-sample figure (+65% on 26B for the top-20 picks) is the better guide, and it comes from one season window only.

## Other apps: nothing I would play

| app | best row | A | B | 25/26 | why not |
|---|---|---|---|---|---|
| Underdog | home/away hit rate, 2-pick Power, 3 a day | 111 | 162 | -16 | pass count below chance |
| Sleeper | market probability, 2-pick, 1 a day | 32 | 52 | -3 to -37 | B second half -100% |
| Fliff | hit rate vs this opponent, Under defence/misc, 6 Flex | 76 | 48 | +11 | B first half -77%, pass count below chance |
| Betr | market vs book line gap, core 4, 3 Power, 3 a day | 89 | 47 | -2 | 25/26 slightly negative (keep for enrichment) |

## Data problem found and fixed

Underdog alternate legs with multiplier exactly 1.7857 (a default for "unknown"), and alternates whose multiplier contradicts the line type, created false edges (+300% to +500% on Underdog before removal). They are now dropped, for PrizePicks goblins/demons too. Other research that reads nba_research.legs_graded alternates should apply the same filter.

## Unconfirmed payouts and assumptions

- PrizePicks goblin/demon: standard table scaled by leg multiplier / 1.786.
- Underdog alternates: table scaled by multiplier / 1.7857.
- Sleeper: product x 0.92, Flex as round robin. Fliff: product of odds for Power, PrizePicks-style Flex as stand-in. Betr: PrizePicks-style 2-4 as stand-in.
- Sleeper/Fliff/Betr lines before their own boards are derived from PrizePicks regular lines.
- Stricter than app rules: one leg per team per slip, at most 1 shared player between slips, at most 3 slips per player per day.
