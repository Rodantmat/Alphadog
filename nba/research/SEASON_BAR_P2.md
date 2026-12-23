# Season bar, phase 2: final (market, trailings, raw form, models, signal filters, filter pairs). 2026-12-23

Script: nba/research_x_deep_data.py (+ _fast, _trail), run through nba-research-run.yml. Tables: nba_research.x_deep_data_slips_fast, _placebo_fast, _honest, _calib, _trail_bands.

Bar: 26/27 ROI > 30% to Nov 8 (A) and > 45% from Nov 9 (B), at least 10 A and 30 B slips. Data: 2025-26 and 2026-27 (2024-25 not loaded in this run). Strategies tried: 1,011,704 over all apps (many overlap).

## Verdict

- Passing sets exist on all five apps in hindsight.
- Only PrizePicks still pays when the selection does not look at period B, and only on average: see the forward test.
- Sleeper, Betr, Underdog and Fliff: selected the same honest way, they lose on B. Do not treat their rows below as expected returns.

## Forward test (choose strategies with 25/26 > 0 and A > 30%, then read B)

| app | strategies chosen | mean B | median B | share with B > 45% | same rule on shuffled outcomes: mean B | all strategies, no selection: mean B |
|---|---|---|---|---|---|---|
| PrizePicks | 6382 | +43% | +19% | 35% | -4% | -6% |
| Fliff | 3462 | -3% | -10% | 11% | -20% | -15% |
| Underdog | 3899 | -7% | -9% | 6% | -21% | -19% |
| Betr | 222 | -20% | -20% | 2% | -30% | -25% |
| Sleeper | 525 | -38% | -43% | 6% | -43% | -52% |

Picking only the few best in-sample does not work: the top 20 by in-sample consistency on PrizePicks returned -12% on B (shuffled: +12%). The PrizePicks edge is spread over many strategies, not held by the top ones. The median is below the 45% bar. This forward test was not split by line type, so how much of it depends on the goblin/demon payout assumption is unknown.

## Placebo counts (outcomes shuffled within day, app, prop, line type, side, multiplier band; 10 shuffles)

| app | pass the bar, real | shuffled mean | shuffled max |
|---|---|---|---|
| PrizePicks | 8888 | 3154 | 4388 |
| Fliff | 905 | 450 | 632 |
| Underdog | 1100 | 694 | 1264 |
| Sleeper | 107 | 53 | 95 |
| Betr | 23 | 16 | 47 |

## Passing rows by app

Chosen with knowledge of B (25/26 > 0, both B halves > 0, B without best 3 days > 0), so these are inflated. ROI in %. "types": reg = regular, reg+low = plus goblin / lower payout, all = plus demon / higher payout. Slips column is total A / B / 25-26. Max DD in units of one slip.

### PrizePicks

| signal | filter | types, props, side | slip | per day | A | B | 25/26 | B halves | ex 3 days | losing days | longest losing run | max DD | slips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GBM + market >=.56 | not Questionable, stable minutes | all, core 4, both | 3 Flex | 10 | 152 | 199 | 9 | 188 / 219 | 60 | 64% | 7 | 167 | 165/290/1196 |
| market + stat distribution >=.59 | starter, stable minutes | all, core 4, both | 3 Flex | 6 | 144 | 168 | 3 | 227 / 85 | 54 | 71% | 15 | 145 | 102/201/680 |
| blend >=.59 | no back-to-back | reg+low, all props, both | 6 Flex | 3 | 168 | 124 | 36 | 59 / 241 | 52 | 73% | 7 | 16 | 34/48/54 |
| last-10 hit rate vs line >=.55 | none | all, all props, Over | 5 Power | 6 | 197 | 152 | 14 | 73 / 447 | 57 | 78% | 11 | 36 | 26/99/93 |

### Underdog (no Power above 2)

| signal | filter | types, props, side | slip | per day | A | B | 25/26 | B halves | ex 3 days | losing days | longest losing run | max DD | slips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| blend >=.56 | not Questionable, floor above line | all, core 4, Under | 2 Power | 3 | 52 | 56 | 26 | 44 / 88 | 30 | 46% | 5 | 21 | 35/42/197 |
| market + distribution >=.56 | not Questionable | reg, core 4, Under | 2 Power | 30 | 40 | 47 | 2 | 41 / 74 | 22 | 47% | 8 | 147 | 115/107/2507 |
| stat distribution >=.61 | none | reg, all, Under | 6 Flex | 6 | 105 | 58 | 32 | 10 / 236 | 19 | 65% | 16 | 80 | 71/47/586 |

### Fliff (lines derived before own board; payouts assumed)

| signal | filter | types, props, side | slip | per day | A | B | 25/26 | B halves | ex 3 days | losing days | longest losing run | max DD | slips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| blend >=.56 | not Questionable, bench | reg, core 4, Under | 2 Power | 3 | 45 | 53 | 23 | 37 / 82 | 27 | 42% | 4 | 15 | 42/89/215 |
| market + distribution >=.56 | not Questionable, no back-to-back | reg, all, both | 3 Power | 3 | 72 | 89 | 15 | 37 / 166 | 34 | 55% | 6 | 31 | 53/100/363 |
| ensemble >=.56 | starter, stable minutes | reg, core 4, Over | 2 Power | 3 | 53 | 55 | 26 | 36 / 77 | 22 | 49% | 6 | 14 | 46/68/65 |

### Sleeper (lines derived before own board; payouts assumed)

| signal | filter | types, props, side | slip | per day | A | B | 25/26 | B halves | ex 3 days | losing days | longest losing run | max DD | slips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stat distribution >=.61 | none | reg, combos, both | 5 Power | 3 | 105 | 155 | 10 | 109 / 237 | 20 | 80% | 14 | 56 | 51/88/355 |

### Betr (lines derived before own board; payouts assumed)

| signal | filter | types, props, side | slip | per day | A | B | 25/26 | B halves | ex 3 days | losing days | longest losing run | max DD | slips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| market + distribution >=.56 | not Questionable, bench | reg, all, Under | 3 Power | 6 | 44 | 50 | 4 | 24 / 78 | 1 | 63% | 9 | 54 | 25/56/304 |

## Models against the market (log loss, lower is better; walk-forward by month)

| model | 25/26 from Nov 9 | 26/27 A | 26/27 B |
|---|---|---|---|
| market only | 0.6199 | 0.6003 | 0.5993 |
| ensemble | 0.6186 | 0.5941 | 0.5977 |
| GBM + market | 0.6186 | 0.5980 | 0.5975 |
| blend | 0.6173 (subset) | 0.5952 | 0.5973 |
| GBM without market | 0.6233 | 0.6159 | 0.6053 |

The blend's 25/26 figure covers fewer legs; its market-only figure on the same legs is 0.6198. Models beat the market by a little only when the market price is one of their inputs.

## Trailings (phase 1b, partial)

38,604 trailing x app x prop x line type x side x rank-depth bands with enough legs: 47 are above break-even in both 25/26 and 26/27. Shuffled outcomes give 51 on average. No single trailing band is better than chance. (This count uses per-leg value above 0.565; 2024-25 was not included.)

## Data problem found and fixed

Underdog alternates with multiplier exactly 1.7857 (a default for "unknown") and alternates whose multiplier contradicts the line type created false edges (+300% to +500% on Underdog before removal). 20,028 legs are now dropped, PrizePicks goblins/demons included. Other work that reads nba_research.legs_graded alternates should apply the same filter.

## Unconfirmed payouts and assumptions

- PrizePicks goblin/demon: standard table scaled by leg multiplier / 1.786. Rows with types "all" depend heavily on this.
- Underdog alternates: table scaled by multiplier / 1.7857.
- Sleeper: product x 0.92, Flex as round robin. Fliff: product of odds for Power, PrizePicks-style Flex as stand-in. Betr: PrizePicks-style 2-4 as stand-in.
- Sleeper/Fliff/Betr lines before their own boards are derived from PrizePicks regular lines.
- Stricter than app rules: one leg per team per slip, at most 1 shared player between slips, at most 3 slips per player per day.
- The filter pairs (second batch) were chosen after seeing first-batch results.

## Not done

2024-25 in this run; the full phase 1b/3 re-run (superseded by the season-bar order); a forward test split by line type.
