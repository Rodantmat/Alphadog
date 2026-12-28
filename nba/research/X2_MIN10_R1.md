# X2 MIN10 R1: can a pre-tip model cut minutes error, and does ROI follow?

Script nba/research_x2_min10.py. Outputs nba_research.x2_min10_out. Run 52207317361 (success).
Periods: dev = 2024-25 + 2025-26 to 2026-01-31; val = rest of 2025-26; 2026-27 (already read many times).
Intervals are day-clustered bootstrap 95%. Diff = new minus current. Underdog on today's table only (paid-as-was not run).

## Verdict

| item | verdict |
|---|---|
| Minutes model into the score (cut-time and window-time variants) | NO GAIN |
| Minutes forecast by itself | error falls in dev, val, 2026-27 (about 3 to 4% MAE); it does not reach log loss or ROI |
| Actual starters + teammate DNPs (hindsight upper bound for a ~30 min pre-tip rerun) | NOT TESTABLE as a live rule; OWNER DECISION on storing confirmed starters |

Pre-registered test, primary l1C (best dev MAE), priced through l2C with walk-forward weight:

| condition | val | 2026-27 | pass |
|---|---|---|---|
| MAE diff below zero | -0.164 [-0.199, -0.133] | -0.133 [-0.176, -0.094] | yes |
| log loss diff below zero | -0.00004 [-0.00015, 0.00007] | +0.00007 [-0.00001, 0.00017] | no |
| paired ROI not negative in any app | UD Flex-4 set -12.9 pts | Fliff favourites -10.0 [-20.4, -0.8] | no |

## Step 0: current method and earlier tests

| item | state |
|---|---|
| Current minutes (v2.2) | monthly walk-forward LightGBM on recent-minutes decays, starter history, rest, team context; plus a day layer with injury-report features at min(15:20 ET, first tip - 85 min); no lines or spread |
| X2_AVAIL_R1 | boosted availability model MAE 4.475 (morning), 4.369 (t-90), 4.301 (DNP oracle) |
| X2_MINRISK_R1 | upside of +4 min weakly predictable (AUC about .6); 10 slip rules, none beat plain |
| X2_LATE_R1 | MAE falls with later cuts; rotation features add about 0.01 |
| X2_MOVE9 / IDEA9B / FEAT9 | minutes-change filters, implied-minutes slip signal, implied minutes inside p_win: NO GAIN |
| New here | residual model stacked on current minutes and stored minutes, surprise history, report reason, rotation stability, fouls, window-time spread/total/book-implied minutes; scored on minutes MAE, then priced to p_win |

## Q1. Audit of the HEAD10 simulation

HEAD10 used exp_min + r*(actual - exp_min) + noise, r = 0.10, where actual includes overtime, blowouts, fouls and in-game injuries.

| r | explained share of error variance | MAE before > after | RMSE before > after |
|---|---|---|---|
| 0.05 | 0.050 | 4.648 > 4.536 | 6.048 > 5.896 |
| 0.10 (HEAD10) | 0.099 | 4.648 > 4.423 (-4.8%) | 6.048 > 5.740 (-5.1%) |
| 0.25 | 0.248 | 4.648 > 4.061 | 6.048 > 5.244 |

So "10%" was 10% of error variance, not 10% of MAE.

| what happened (first match, in this order) | share of rows | share of squared error |
|---|---|---|
| overtime | 4.2% | 9.2% |
| own foul trouble (5+) | 4.4% | 3.9% |
| early exit / benched | 1.6% | 12.3% |
| blowout 18+ | 28.8% | 23.8% |
| teammate DNP 15+ min | 60.5% | 50.5% |
| none of these | 0.5% | 0.3% |

| information available (val) | squared-error cut | pre-tip knowable |
|---|---|---|
| l2C: window-time model | 4.8% | yes |
| + actual starters and teammate DNPs | 10.9% | partly, about 30 min before tip |
| + exits, overtime, margin, fouls | 24.9% | no |

These are what this model reached, not theoretical limits.

Restated ROI value: at build or window time, about zero on this evidence (Q5). The simulated signal improves log loss by about 0.005 because it is independent of the price; the model's real gain does not add to p_win.

## Q2. Current minutes error (minutes; bias = projected - actual)

| legs | season | n | MAE | RMSE | bias |
|---|---|---|---|---|---|
| all | 24-25 | 21744 | 4.701 | 6.140 | -0.17 |
| all | 25-26 | 28434 | 4.607 | 5.977 | -0.02 |
| all | 26-27 | 10204 | 4.442 | 5.759 | +0.02 |
| with a playable leg | 24-25 | 13475 | 4.364 | 5.712 | -0.23 |
| with a playable leg | 25-26 | 18421 | 4.302 | 5.635 | -0.24 |
| with a playable leg | 26-27 | 6416 | 4.134 | 5.371 | -0.32 |
| top-10 legs | 24-25 | 2588 | 4.518 | 5.992 | -0.57 |
| top-10 legs | 25-26 | 3989 | 4.518 | 5.886 | -0.91 |
| top-10 legs | 26-27 | 1966 | 4.211 | 5.507 | -1.00 |

## Q3. Model

Monthly walk-forward on earlier dates only, age decay 500 days, target = actual - current minutes.
Sets: A = cut-time features; B = A + stored minutes (morning availability, late, minrisk); C = B + window-time spread, total, book-implied.
Ridge, LightGBM L1 and L2, quantiles 10/25/50/75/90. Variants: 8 point models (+5 quantiles, 2 hindsight models).
Set C uses window-time inputs only for legs snapshotted after that time: about 100% of legs in 24-25 and 25-26, 38% in 2026-27 (others use B).
Largest gains in C: book-implied minutes (PRA, points, rebounds), team summed projected minutes, minrisk up/down.

## Q4. Minutes error change (all rows)

| model | MAE diff dev | MAE diff val | MAE diff 26-27 |
|---|---|---|---|
| last-5 (reference) | +0.459 [0.416, 0.503] | +0.601 [0.493, 0.747] | +0.585 [0.497, 0.690] |
| recal | +0.022 [0.018, 0.027] | +0.006 [0.004, 0.008] | +0.001 [-0.000, 0.002] |
| ridgeA | +0.107 [0.061, 0.158] | -0.013 [-0.029, 0.004] | +0.008 [-0.020, 0.033] |
| l1A | -0.070 [-0.084, -0.055] | -0.076 [-0.104, -0.050] | -0.033 [-0.059, -0.002] |
| l2A | -0.019 [-0.034, -0.006] | -0.040 [-0.064, -0.017] | -0.001 [-0.017, 0.021] |
| l1B | -0.091 [-0.108, -0.075] | -0.097 [-0.128, -0.067] | -0.047 [-0.076, -0.017] |
| l2B | -0.049 [-0.065, -0.034] | -0.061 [-0.089, -0.035] | -0.028 [-0.046, -0.010] |
| l1C | -0.155 [-0.176, -0.134] | -0.164 [-0.199, -0.133] | -0.133 [-0.176, -0.094] |
| l2C | -0.118 [-0.142, -0.098] | -0.124 [-0.154, -0.094] | -0.110 [-0.153, -0.078] |
| starters+DNPs (hindsight) | -0.255 [-0.284, -0.230] | -0.269 [-0.310, -0.226] | -0.193 [-0.237, -0.152] |
| full game (hindsight) | -0.665 [-0.704, -0.629] | -0.683 [-0.739, -0.629] | -0.625 [-0.686, -0.566] |

| RMSE | current | l1C | l2C |
|---|---|---|---|
| dev | 6.047 | 5.939 | 5.904 |
| val | 6.052 | 5.936 | 5.904 |
| 26-27 | 5.759 | 5.690 | 5.633 |

| top-10 legs MAE diff | val | 26-27 |
|---|---|---|
| l1C | -0.327 [-0.420, -0.231] | -0.255 [-0.326, -0.186] |
| l2C | -0.264 [-0.351, -0.178] | -0.209 [-0.285, -0.141] |

| distribution (quantile loss, current > new) | q10 | q90 | 80% band coverage |
|---|---|---|---|
| val | 1.051 > 1.013 | 1.061 > 1.017 | 80.6% > 78.6% |
| 26-27 | 1.023 > 0.972 | 0.998 > 0.964 | 82.6% > 79.5% |

Shuffle null (model correction moved to another player that day, 200 perms): l1C real -0.155 / -0.164 / -0.133 vs null mean +0.115 / +0.139 / +0.164; p = 0.005 in all three.

## Q5. Price, rank, sets

Score = p_win + b * (logit at new minutes - logit at current minutes). b1 = full weight; wf = weight fitted on earlier months (last fitted weight for C: -0.16 to +0.09).

Log loss diff, all apps, all legs (negative is better):

| score | dev | val | 26-27 |
|---|---|---|---|
| A full weight | +0.00027 | +0.00110 | +0.00071 |
| A wf | -0.00005 | +0.00012 | +0.00010 |
| B full weight | +0.00090 | +0.00166 | +0.00094 |
| B wf | +0.00010 | +0.00002 | +0.00005 |
| C full weight | +0.00287 | +0.00294 [0.0015, 0.0044] | +0.00129 [0.0007, 0.0019] |
| C wf | +0.00007 | -0.00004 [-0.0002, 0.0001] | +0.00007 [-0.0000, 0.0002] |
| starters+DNPs wf (hindsight) | -0.00132 | -0.00177 [-0.0027, -0.0009] | -0.00034 [-0.0008, 0.0002] |
| HEAD10 r=0.10 sim (hindsight) | -0.00502 | -0.00477 [-0.0066, -0.0029] | -0.00488 [-0.0065, -0.0034] |

Top-10 legs/day per app, ROI % and paired diff in points:

| app, slip | period | current ROI | C wf diff | starters+DNPs diff | sim diff |
|---|---|---|---|---|---|
| UD 2 standard | val | -1.7 | +7.6 [-0.2, 15.4] | +16.0 [1.5, 30.5] | +28.5 |
| UD 2 standard | 26-27 | 23.1 | -1.8 [-7.0, 2.9] | +7.0 [-5.2, 19.2] | +6.1 |
| UD 4 flex | val | 4.7 | +7.2 [-13.4, 28.5] | +13.5 [-26.9, 50.0] | +71.9 |
| UD 4 flex | 26-27 | 66.0 | -6.6 [-18.5, 4.9] | +3.2 [-39.3, 42.5] | +2.9 |
| PP 2 power | val | -9.9 | +8.8 [2.0, 15.5] | +16.0 [2.7, 29.5] | +30.8 |
| PP 2 power | 26-27 | -6.5 | -3.1 [-8.7, 2.7] | +14.2 [1.8, 26.6] | +53.2 |
| PP 3 power | val | -8.0 | +11.8 [-6.0, 29.8] | +33.7 [4.1, 63.2] | +70.9 |
| PP 3 power | 26-27 | -1.7 | -2.4 [-19.2, 13.2] | +35.4 [8.0, 65.1] | +94.3 |
| PP 4 flex | val | -7.8 | +7.4 [-12.1, 25.8] | +36.9 [6.1, 66.7] | +73.3 |
| PP 4 flex | 26-27 | 5.8 | +1.9 [-12.1, 15.8] | +20.0 [-9.8, 50.7] | +103.2 |
| Fliff 2 | 26-27 | 1.0 | +3.2 [-1.8, 7.6] | +3.7 [-1.8, 8.3] | +4.9 |
| Sleeper 2 | 26-27 | 5.7 | -0.2 [-4.2, 3.8] | -2.1 [-11.3, 6.3] | +28.7 |
| Betr 2 | val | -14.9 | +2.0 [-3.1, 7.1] | +8.1 [-3.4, 19.0] | +24.6 |
| Betr 2 | 26-27 | -11.6 | +0.1 [-6.0, 6.7] | +6.6 [-7.7, 21.8] | +26.1 |

Betr 4 flex C wf diff: val +6.3 [-2.3, 14.5], 26-27 -2.8 [-16.7, 11.1].
Dev C wf: UD and PrizePicks within about 5 pts; Betr 2 -14.0 [-23.8, -4.4], Betr 4 flex -16.1 [-37.6, 4.3].

Elected sets (stakes: PP $5, UD $2, Fliff $10, Sleeper $5; streak figures are means over tie draws):

| set | period | score | ROI % | diff pts [95%] | slips/day | max DD $ | losing run | drought | losing days % | days |
|---|---|---|---|---|---|---|---|---|---|---|
| UD 2-pick | val | current | 3.4 | | 2.77 | 48 | 6.8 | 5.8 | 52 | 91 |
| UD 2-pick | val | C wf | 5.2 | +1.8 [-8.5, 12.5] | 2.88 | 42 | 6.5 | 5.6 | 51 | 91 |
| UD 2-pick | val | st+DNP | 9.0 | +6.0 [-11.4, 23.3] | 2.64 | 31 | 5.8 | 6.2 | 47 | 89 |
| UD 2-pick | val | sim | 30.6 | +27.3 [7.1, 47.9] | 2.79 | 26 | 5.8 | 5.3 | 40 | 91 |
| UD 2-pick | 26-27 | current | 28.6 | | 2.95 | 29 | 5.2 | 3.5 | 44 | 60 |
| UD 2-pick | 26-27 | C wf | 25.3 | -3.3 [-7.9, 1.0] | 2.90 | 26 | 4.6 | 3.5 | 45 | 60 |
| UD 2-pick | 26-27 | st+DNP | 34.4 | +5.8 [-7.2, 19.5] | 2.80 | 23 | 4.0 | 3.2 | 41 | 60 |
| UD 2-pick | 26-27 | sim | 29.5 | +0.9 [-24.4, 24.6] | 2.97 | 27 | 4.6 | 3.8 | 44 | 60 |
| UD Flex-4 | val | current | 22.8 | | 1.45 | 40 | 15 | 7 | 70 | 60 |
| UD Flex-4 | val | C wf | 11.7 | -12.9 [-40.1, 9.5] | 1.52 | 33 | 7 | 3 | 58 | 60 |
| UD Flex-4 | val | st+DNP | -3.1 | -26.9 [-85.8, 31.7] | 1.45 | 31 | 5 | 4 | 53 | 55 |
| UD Flex-4 | val | sim | 71.5 | +51.9 [-3.7, 110.1] | 1.44 | 16 | 5 | 5 | 49 | 63 |
| UD Flex-4 | 26-27 | current | 64.5 | | 1.53 | 13 | 4 | 4 | 62 | 47 |
| UD Flex-4 | 26-27 | C wf | 59.1 | -5.4 [-21.8, 6.4] | 1.53 | 13 | 4 | 4 | 64 | 47 |
| UD Flex-4 | 26-27 | st+DNP | 68.6 | +1.8 [-43.0, 51.5] | 1.48 | 29 | 12 | 4 | 63 | 46 |
| UD Flex-4 | 26-27 | sim | 51.4 | -15.3 [-99.0, 65.1] | 1.53 | 24 | 10 | 4 | 60 | 47 |
| Fliff top-10 | 26-27 | current | 29.4 | | 2.79 | 118 | 4.0 | 3.4 | 43 | 47 |
| Fliff top-10 | 26-27 | C wf | 35.6 | +6.2 [-10.1, 23.9] | 2.89 | 119 | 4.2 | 3.0 | 44 | 47 |
| Fliff top-10 | 26-27 | st+DNP | 41.8 | +12.4 [-6.9, 30.7] | 2.74 | 88 | 4.2 | 3.3 | 43 | 47 |
| Fliff top-10 | 26-27 | sim | 25.0 | -4.4 [-28.6, 22.1] | 2.89 | 120 | 4.0 | 3.0 | 44 | 47 |
| Fliff favourites | 26-27 | current | 25.4 | | 1.70 | 31 | 3 | 2 | 35 | 40 |
| Fliff favourites | 26-27 | C wf | 15.3 | -10.0 [-20.4, -0.8] | 1.78 | 64 | 4 | 2 | 43 | 40 |
| Fliff favourites | 26-27 | st+DNP | 21.6 | -3.8 [-16.2, 7.7] | 1.70 | 35 | 3 | 2 | 35 | 40 |
| Fliff favourites | 26-27 | sim | 11.0 | -18.1 [-39.1, 2.7] | 2.02 | 72 | 4 | 4 | 44 | 43 |
| PP anchor 3-Power | 26-27 | current | 26.2 | | 1.83 | 94 | 7.2 | 7.2 | 66 | 54 |
| PP anchor 3-Power | 26-27 | C wf | 30.8 | +4.6 [-17.5, 30.4] | 1.81 | 96 | 8.2 | 8.2 | 67 | 54 |
| PP anchor 3-Power | 26-27 | st+DNP | 17.4 | -5.5 [-54.0, 42.5] | 1.85 | 82 | 7.0 | 7.0 | 65 | 53 |
| PP anchor 3-Power | 26-27 | sim | 59.8 | +33.5 [-28.0, 94.0] | 2.00 | 62 | 5.8 | 5.8 | 56 | 54 |
| PP anchor 4-Flex | 26-27 | current | 41.4 | | 1.59 | 50 | 5.6 | 3.7 | 59 | 44 |
| PP anchor 4-Flex | 26-27 | C wf | 39.4 | +1.2 [-20.9, 29.2] | 1.61 | 45 | 6.0 | 4.4 | 62 | 44 |
| PP anchor 4-Flex | 26-27 | st+DNP | -6.4 | -55.3 [-118.3, 4.5] | 1.59 | 72 | 6.8 | 5.4 | 66 | 44 |
| PP anchor 4-Flex | 26-27 | sim | 74.5 | +31.4 [-36.2, 96.0] | 1.56 | 31 | 5.1 | 2.7 | 47 | 48 |
| Sleeper S1 | 26-27 | current | 9.2 | | 2.91 | 82 | 5.2 | 3.9 | 50 | 53 |
| Sleeper S1 | 26-27 | C wf | 6.9 | -2.3 [-8.2, 2.1] | 2.91 | 78 | 5.0 | 3.9 | 49 | 53 |
| Sleeper S1 | 26-27 | st+DNP | -2.4 | -11.6 [-20.2, -3.2] | 2.85 | 101 | 5.0 | 4.0 | 52 | 53 |
| Sleeper S1 | 26-27 | sim | 18.6 | +9.4 [-10.4, 29.1] | 2.89 | 50 | 4.3 | 2.5 | 46 | 53 |

ROI diffs are computed on days both versions have slips, so a diff need not equal the difference of the two ROI columns.

Rank shuffle for C wf (60 perms): hit rate p = 0.74 dev, 0.13 val, 0.75 26-27.
Controls: published ranking reproduced 1.000; elected-leg score coverage 0.998.

## Q6. Sources of pre-tip starters or minutes (web search only, nothing captured)

| source | timestamps | terms on automated capture | free | use |
|---|---|---|---|---|
| DunkAPI (dunkapi.com) | lineups Expected/Confirmed with expected_at/confirmed_at, every 10 min from 2026-12-12; earlier days final only | API/MCP use, storing and model research allowed; no redistribution, no scraping the website; league rights not granted | 500 credits/month, lineups 2 per call; needs an account | only candidate found; owner decision. Minutes/prop projections are paid |
| NBA official injury report | yes | not reviewed; already ingested | yes | keep |
| NBA.com statistics | - | not for gambling use | - | no |
| RotoWire | yes | automated access forbidden without written consent | no | no |
| RotoGrinders | - | robots forbidden | - | no |
| SportsDataIO | - | unauthorised automation forbidden; trial data scrambled | no | no |
| Lineups.com | - | no scraping | - | no |
| BankrollSZN | - | bots and scrapers forbidden | page free | no |
| MatchWiz | - | no scraping or bulk reuse | page free | no |
| Daily Fantasy Fuel | page shows update time | no clause seen in the excerpts read; not cleared | page free | ask before use |
| ESPN | - | personal, non-commercial only (per third-party summaries) | - | no |
