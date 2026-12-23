# X2 model R1: walk-forward leg probability model (research only)

Script `nba/research_x2_model.py`. Tables `nba_research.x2_model_results` (about 9 MB), `nba_research.x2_model_p` (235 MB), view `nba_research.x2_model_legs`. Runs of 2026-12-23.

## Verdict

- **No model ranking on any of the five apps shows a profit that holds across periods.** No selection (any model, any N or edge threshold, any slip) has a bootstrap 95% interval above zero in every period it covers.
- **The rankings do carry information.** Many beat the shuffled-outcome placebo, and far more cells are positive than under shuffling. Beating the shuffle means "better than a random ranking", which starts several percent under water. It does not mean "beats the payout". Sleeper and Fliff show no clear signal on the secondary selection.
- **Probability quality: a small gain over the market, not a stable one.** The blend beats the raw market log loss by 0.0008 to 0.0025 in 2025-26 and 26A, is level with it in 2024-25, and is slightly worse than the raw market in 26B on every app. It beats the app-implied price everywhere it is quoted.
- Nothing here supports staking. No breakdown or ablation was run, because no edge survived to be decomposed.

## Method

- One probability per unique leg (date, player, prop, line), oriented to Over; Under = 1 - p. Trained on pooled unique legs, mapped to each app's rows. The `app` model adds the app's own price per app.
- Monthly expanding walk-forward, first predicted month 2024-12. Dispersion and season-decay half-life use earlier months only.
- Models: `mkt_raw` (baseline), `mkt_cal`, `books`, `proj`, `lr` (ridge logistic), `gbm` (lightgbm with market offset and monotone constraints), `blend` (of earlier out-of-sample logits), `app`.
- Money test: top N legs per day by p x per-leg decimal return - 1, flat stake, void = stake back. Day-block bootstrap. `x3` = ROI without the best 3 days.
- Placebo: outcomes shuffled within strata, **all models refit** on each shuffle, 20 shuffles (smallest possible p = 0.048). Training strata: day x prop x line type x multiplier bucket x market bucket (14% singletons). Evaluation strata: day x prop x line type x side x 5% multiplier bucket (0.4-3.6% singletons).
- Periods: 2425, 2526, 26A (to Nov 8), 26B (from Nov 9). Sleeper and Fliff have 26A/26B only.

### Choices made after seeing results (read before quoting numbers)

1. The logistic is fitted separately on priced and unpriced legs, and linear calendar features were dropped, after a 10% sample showed it losing on log loss.
2. **Secondary selection** (`money_q`, `slip_q`, env `PART=sec`): only legs with a line-matched market price from at least two books. Added after the first full run, because the primary selection was dominated by long shots and single-book prices (see Data problems).
3. Hyperparameters were fixed, not searched.

## Log loss gain over the raw market, priced legs (units of 0.0001; positive = better)

| app | period | mkt_cal | books | proj | lr | gbm | blend | app |
|---|---|---|---|---|---|---|---|---|
| prizepicks | 2425 | 1.8 | 1.6 | -133 | -16 | -29 | 0.1 | -3.6 |
| prizepicks | 2526 | 5.3 | 4.8 | -126 | 4.1 | -3.8 | 8.6 | 6.3 |
| prizepicks | 26A | 18.7 | 19.2 | -213 | 4.1 | 3.4 | 24.9 | 25.3 |
| prizepicks | 26B | -0.4 | -2.3 | -213 | -29 | -6.3 | -9.3 | -11.0 |
| underdog | 2425 | 2.3 | 2.4 | -199 | -13 | -32 | -0.8 | -5.5 |
| underdog | 2526 | 5.2 | 4.2 | -169 | 1.2 | -5.3 | 8.4 | 3.6 |
| underdog | 26A | 9.2 | 8.5 | -240 | -18 | -4.6 | 8.8 | 9.9 |
| underdog | 26B | 0.3 | 1.2 | -210 | -26 | -4.7 | -7.6 | -4.6 |
| sleeper | 26A | 12.0 | 11.1 | -217 | -5.1 | -1.8 | 15.7 | 15.4 |
| sleeper | 26B | 0.1 | -0.3 | -205 | -29 | -4.9 | -9.3 | -9.1 |
| fliff | 26A | 13.7 | 12.3 | -203 | -16 | -6.3 | 9.5 | 8.8 |
| fliff | 26B | 1.8 | 2.9 | -204 | -27 | -4.0 | -7.3 | -7.9 |
| betr | 2526 | 6.9 | 6.3 | -161 | 7.2 | -0.4 | 10.7 | 9.8 |
| betr | 26A | 17.1 | 16.3 | -175 | 4.5 | -1.8 | 20.2 | 20.3 |
| betr | 26B | 1.2 | -0.5 | -205 | -23 | -4.1 | -5.7 | -7.0 |

Best model per app: blend or app in 2526/26A; `mkt_cal` or `books` in 26B (about zero). The projection alone is far worse than the market everywhere.

App-implied price against the raw market (same units): PrizePicks -40 to -42, Underdog -44 / -82 / -104 / -158, Sleeper -74 / -101, Fliff -44 / -49, Betr -46 / -79 / -81.

Unpriced legs (reference = projection): the blend gains 0.002 to 0.027 over the projection. `gbm` is worse than the projection on Underdog 2425 and 2526.

Calibration (all out-of-sample legs, blend and app): predicted and realised rates by decile agree within about 0.02.

Full Brier, intervals and counts: `x2_model_results`, section `ll`.

## Flat ROI, blend, top 10 per day

`n`, ROI %, 95% interval, `x3`, placebo p.

### Primary selection (all money-eligible legs)

| app | 2425 | 2526 | 26A | 26B |
|---|---|---|---|---|
| prizepicks | 1750: -3.5 [-8.6, 1.7] x3 -4.9 p .81 | 2090: 5.3 [1.0, 9.5] x3 4.4 p .05 | 190: -2.2 [-17.8, 15.4] x3 -13.9 p .38 | 400: -13.3 [-23.8, -3.7] x3 -17.2 p .48 |
| underdog | 1750: -2.6 [-7.6, 2.5] x3 -4.0 p .43 | 2110: 2.2 [-2.2, 6.8] x3 1.2 p .05 | 190: -34.3 [-70.5, 7.8] x3 -64.0 p .33 | 400: -66.7 [-92.9, -34.9] x3 -92.0 p .71 |
| sleeper | | | 190: -41.2 [-67.4, -14.1] x3 -61.6 p .14 | 400: -26.6 [-41.8, -11.0] x3 -34.9 p .29 |
| fliff | | | 130: 10.2 [-9.9, 30.9] x3 -2.3 p .19 | 400: 0.4 [-10.9, 11.9] x3 -4.8 p .24 |
| betr | | 1770: 2.9 [-1.3, 6.9] x3 1.7 p .05 | 120: -2.0 [-17.4, 12.5] x3 -12.5 p .29 | 400: 4.1 [-3.9, 11.6] x3 0.8 p .05 |

The `app` model, top 10: PrizePicks -4.9 / 5.7 / -5.2 / -4.4; Underdog -1.3 / 3.2 / -14.1 / -63.7; Sleeper -30.5 / -3.3; Fliff 14.8 / -1.4; Betr 2.7 / -3.5 / 2.7.

### Secondary selection (two or more books)

| app | 2425 | 2526 | 26A | 26B |
|---|---|---|---|---|
| prizepicks | 1750: -2.0 [-7.3, 3.5] x3 -3.2 p .62 | 2090: 1.3 [-3.1, 5.8] x3 0.2 p .05 | 190: 2.1 [-12.5, 16.7] x3 -7.6 p .29 | 400: -9.1 [-19.6, 2.1] x3 -14.2 p .86 |
| underdog | 1750: -0.7 [-6.0, 4.8] x3 -2.0 p .19 | 2107: 2.3 [-1.9, 6.7] x3 1.3 p .05 | 190: 0.6 [-18.0, 18.8] x3 -11.7 p .05 | 400: -4.4 [-15.0, 7.8] x3 -10.3 p .76 |
| sleeper | | | 190: -14.3 [-30.8, 1.4] x3 -24.9 p .52 | 400: -7.5 [-17.1, 3.2] x3 -12.3 p .52 |
| fliff | | | 130: -6.2 [-25.5, 11.0] x3 -18.6 p .52 | 400: -6.4 [-17.4, 6.0] x3 -11.8 p .52 |
| betr | | 1770: 4.3 [-0.1, 8.7] x3 3.2 p .05 | 120: -5.2 [-20.8, 12.7] x3 -16.6 p .33 | 400: -0.5 [-11.4, 11.2] x3 -5.9 p .10 |

### Blend at other N and edge thresholds (ROI % by period, placebo p in brackets; periods as above)

| app | selection | primary | secondary |
|---|---|---|---|
| prizepicks | top5 | -4.0 (.76) / 7.6 (.05) / -11.4 (.57) / -20.8 (.62) | -3.7 (.81) / 1.6 (.05) / -5.7 (.38) / 0.8 (.14) |
| prizepicks | top20 | -1.8 (.24) / 3.0 (.05) / -2.7 (.38) / -6.5 (.10) | -1.5 (.10) / 0.5 (.05) / 0.2 (.19) / -1.0 (.19) |
| prizepicks | top50 | -1.7 (.05) / 1.2 (.05) / -1.9 (.19) / -4.9 (.05) | -2.1 (.05) / -0.9 (.05) / 2.1 (.05) / -1.4 (.05) |
| prizepicks | edge>0 | -2.0 (.05) / 0.2 (.05) / -3.0 (.19) / -3.0 (.05) | -2.1 (.05) / -0.6 (.05) / 0.9 (.05) / -2.9 (.05) |
| prizepicks | edge>0.05 | -2.2 (.24) / 0.7 (.05) / -3.1 (.14) / -2.5 (.05) | -1.8 (.05) / -3.9 (.43) / 9.1 (.05, n 189) / 2.4 (.05) |
| underdog | top5 | -0.8 (.24) / 2.3 (.10) / -3.1 (.33) / -74.6 (1.0) | 2.5 (.14) / 4.8 (.05) / -10.5 (.29) / -2.6 (.67) |
| underdog | top20 | -2.0 (.10) / 2.7 (.05) / -22.7 (.05) / -67.9 (.33) | -0.2 (.05) / 3.0 (.05) / 1.3 (.05) / 0.4 (.05) |
| underdog | top50 | -1.7 (.05) / 1.7 (.05) / -24.7 (.14) / -61.3 (.43) | -0.7 (.05) / 2.4 (.05) / 0.2 (.05) / -2.5 (.05) |
| underdog | edge>0 | -1.0 (.05) / 1.6 (.05) / -10.8 (.05) / -20.0 (.48) | -0.7 (.05) / 2.2 (.05) / 2.9 (.05) / -0.5 (.05) |
| underdog | edge>0.05 | -2.5 (.05) / 3.8 (.05) / -12.9 (.05) / -24.2 (.71) | -1.4 (.05) / 5.5 (.10) / 17.2 (.05, n 143) / 1.1 (.19) |
| sleeper | top5 | -50.8 (.19) / -34.4 (.62) | -24.7 (.90) / -10.0 (.43) |
| sleeper | top20 | -38.8 (.33) / -21.5 (.05) | -13.1 (.76) / -7.1 (.52) |
| sleeper | top50 | -30.5 (.43) / -20.1 (.14) | -9.0 (.52) / -9.1 (.71) |
| sleeper | edge>0 | -19.2 (.81) / -14.9 (.81) | 2.8 (.05, n 163) / -6.9 (.19) |
| sleeper | edge>0.05 | -22.1 (.52) / -17.0 (.29) | -30.7 (.67, n 9) / -6.0 (.19, n 22) |
| fliff | top5 | 9.5 (.19) / 1.0 (.76) | -9.5 (.52) / -5.2 (.48) |
| fliff | top20 | -0.9 (.52) / -3.7 (.33) | -11.4 (.90) / -7.8 (.81) |
| fliff | top50 | -10.4 (1.0) / -2.7 (.10) | -11.9 (1.0) / -4.9 (.43) |
| fliff | edge>0 | -5.8 (1.0) / -4.0 (.05) | -4.4 (.86) / -4.9 (.05) |
| fliff | edge>0.05 | -5.8 (.81) / -2.9 (.05) | -5.5 (.67, n 28) / -0.9 (.05) |
| betr | top5 | 2.7 (.05) / -12.1 (.67) / 1.4 (.29) | 5.4 (.05) / -21.5 (.95) / 1.3 (.24) |
| betr | top20 | 1.0 (.05) / 3.0 (.10) / 1.4 (.14) | 3.1 (.05) / 0.9 (.29) / -1.1 (.10) |
| betr | top50 | 0.8 (.05) / -1.1 (.29) / 1.2 (.05) | 0.0 (.05) / 2.4 (.10) / -2.2 (.05) |
| betr | edge>0 | -0.4 (.05) / -2.4 (.05) / -2.9 (.05) | 0.0 (.05) / 0.3 (.05) / -2.7 (.05) |
| betr | edge>0.05 | -0.8 (.05) / -3.3 (.38) / -1.3 (.05) | 5.4 (.24) / 10.3 (.10, n 99) / -0.1 (.05) |

## Slips (blend, up to 5 per day, conservative payouts)

ROI % / max drawdown in units / longest losing-day streak / drought, then placebo p. `P` = primary, `S` = secondary.

| app, structure | set | 2425 | 2526 | 26A | 26B |
|---|---|---|---|---|---|
| PP power 2 | P | -17.9/133/8/2 .62 | -5.5/80/7/3 .05 | 2.7/17/4/1 .10 | -25.1/54/8/2 .33 |
| PP power 2 | S | -17.5/140/6/2 .50 | -9.2/96/7/4 .05 | -10.0/23/6/2 .35 | -21.3/49/4/1 .50 |
| PP power 3 | P | -17.1/141/6/6 .67 | -3.8/67/5/4 .05 | -8.4/22/3/3 .24 | -19.8/52/3/3 .14 |
| PP power 3 | S | -19.7/133/6/5 .60 | -9.6/113/7/4 .10 | -15.3/28/6/4 .55 | -0.5/27/3/3 .05 |
| PP flex 3 | P | -20.9/133/8/6 .71 | -7.6/68/6/4 .05 | -20.5/23/8/1 .33 | -22.1/46/9/2 .14 |
| PP flex 4 | P | -4.8/53/9/2 .05 | 4.9/41/7/2 .05 | -0.6/21/8/1 .24 | -23.0/45/4/2 .33 |
| PP flex 4 | S | 0.7/40/7/2 .05 | -8.3/100/10/3 .05 | -20.0/16/4/1 .45 | -6.4/30/5/2 .10 |
| UD standard 2 | P | 2.2/31/8/4 .05 | 2.7/46/11/5 .05 | -95.8/91/19/19 .90 | -93.0/186/40/40 1.0 |
| UD standard 2 | S | 0.4/43/6/4 .05 | 0.1/62/8/3 .15 | 4.3/13/2/2 .15 | -19.8/48/7/4 .95 |
| UD standard 3 | P | -13.1/97/6/6 .29 | 20.5/40/5/4 .05 | -98.8/84/17/17 .67 | -100/180/36/36 1.0 |
| UD standard 3 | S | 5.4/47/3/3 .05 | 13.6/55/6/4 .05 | 6.9/28/4/4 .15 | 10.8/30/6/6 .15 |
| UD flex 3 | S | -7.3/70/6/1 .05 | 2.8/56/7/1 .05 | -6.8/19/4/1 .15 | -10.0/32/6/2 .25 |
| UD flex 4 | S | -1.8/58/10/2 .10 | 6.6/36/10/2 .05 | 11.9/12/4/2 .05 | 8.4/26/6/1 .10 |
| SL max 2 | P / S | | | -32.4 .19 / -28.5 .60 | -5.4 .05 / -13.7 .50 |
| SL max 3 | P / S | | | -100 1.0 / -14.8 .30 | 0.1 .10 / -16.1 .50 |
| SL flex 3 | P / S | | | -93.1 .90 / -19.0 .40 | -37.7 .05 / -12.7 .45 |
| SL flex 4 | P / S | | | -81.5 .38 / -25.0 .50 | -57.1 .43 / -22.3 .70 |
| FL max 2 | P / S | | | -5.1 .52 / -22.6 .75 | 5.4 .10 / -9.4 .45 |
| FL max 3 | P / S | | | 7.5 .43 / -2.3 .35 | -5.2 .52 / 0.7 .25 |
| BT perfect 2 | P | | -10.0/83/5/3 .05 | -11.2/10/3/2 .14 | -8.4/19/4/3 .05 |
| BT perfect 3 | P | | -25.1/189/10/7 .67 | 5.5/10/1/1 .14 | -8.7/26/5/2 .10 |
| BT dynamic 3 | P | | -19.7/138/8/7 .29 | -2.7/5/4/1 .05 | -18.3/35/5/2 .10 |
| BT dynamic 4 | P | | -18.8/133/11/5 .48 | 23.5/6/2/1 .05 | -9.3/23/6/1 .14 |

**The one row worth a forward test** is Underdog standard 3-pick, secondary: positive in all four periods (5.4, 13.6, 6.9, 10.8). It is not a finding: it is one row picked from hundreds, on a selection added after the fact, with p = 0.15 in both 2026-27 periods, and Underdog regular lines before July 2026 use the assumed 1.0x default multiplier. The `mkt_cal` (market-only) ranking is comparable in 26A/26B (17.0, 6.2) but slightly negative before.

All other slips, the `app`, `gbm`, `mkt_cal` variants and first-slip-only (`x1`) rows: section `slip` / `slip_q`.

## How much is luck: cells counted against the placebo

Every (app, model, selection) with at least 100 legs, counted as positive if ROI > 0 in every period it has. These include `prizepicks_mod`.

| set | positive in all periods: real | shuffled mean (max of 20) | positive in 26A and 26B: real | shuffled mean (max) |
|---|---|---|---|---|
| legs, primary | 19 | 3.1 (10) | 24 | 5.1 (12) |
| legs, secondary | 32 | 1.7 (4) | 60 | 4.2 (10) |
| slips, primary | 6 | 1.5 (6) | 13 | 3.4 (14) |
| slips, secondary | 6 | 0.7 (2) | 19 | 5.4 (13) |

Without `prizepicks_mod` (modelled multipliers): primary 19 real against 3.1 (10), and 24 against 5.1 (12); secondary 14 against 1.7 (4), and 34 against 3.8 (9).

Leg rankings clearly contain signal. Cells are strongly correlated, and any informative ranking (the raw market too) moves ROI from the random-leg level toward zero, which by itself produces more positive cells. It is not evidence of an edge over the house. Cells with all-period intervals above zero: none.

Models against the market ranking (`mkt_raw`, secondary, top 10): the raw market is close to the models in many cells, and `mkt_cal` is comparable to or better than `blend` in most. The extra features add no demonstrated money value.

PrizePicks demon/goblin with **modelled** multipliers (`prizepicks_mod`) is a sensitivity only. Its positive cells depend on the multiplier model and are not evidence.

## Data problems found (not fixed; outside this task)

1. **Suspect single-book prices.** In Oct-Nov 2026 there are Underdog rebounds lines priced only by Bovada with p_mkt 0.4-0.66 far above the player's form (for example line 16.5 against a 10-game mean of 9.6, p 0.58). They look like a mislinked market; I did not verify the source. Value ranking picks exactly such rows. Worth checking in `x2_legs` for all apps and in Phase 1-3 results that use `p_mkt`.
2. **Long-shot miscalibration.** Underdog 26A/26B primary picks are almost all higher-payout double-double and triple-double Overs with no market price (26B top 10: average multiplier about 34x decimal, hit rate 1%, model average p 0.15). The model's tail probability there is wrong. Do not rank unpriced long shots by edge.
3. The large Underdog primary losses in 2026-27 are these higher-payout long shots, not the regular board.

## What is and is not supported

Supported:
- App prices are less accurate than the book market.
- A calibrated market probability is slightly better than the raw one in most periods.
- Ranking by market or model value beats ranking at random on PrizePicks, Underdog and Betr in most cells.

Not supported:
- Any app, model, selection or slip being profitable going forward.
- The added features (form, projection, minutes, vacated usage, referees, pace, travel) improving on the market price for money.

## Launching the engine on these scores (not tested)

Phase 1:

`APP=<app> TABLE=nba_research.x2_model_legs EXTRA_RANKS=m_blend,m_app,m_gbm,m_mktcal,e_blend,e_app,e_gbm TAG=p1model WRITE=1` with script `research_x2_phase1.py`.

Phase 3:

`APP=<app> TABLE=nba_research.x2_model_legs EXTRA_RANKS=m_blend,m_app,m_gbm,m_mktcal,e_blend,e_app,e_gbm LAYERS=inline TAG=p3model WRITE=1` with script `research_x2_phase3_slips.py`.

- `m_*` are side-specific probabilities, `e_*` are edges at the per-leg return. Rows before 2024-12 and Betr alternates are null.
- Phase 3's fixed pre-declared pools do not include extra ranks; they enter only through the walk-forward recipes.
- The engine excludes Underdog default multipliers unless `INCLUDE_DEFAULT=1`, so its Underdog history differs from this file's.

## Other deviations from the brief

- `x2_model_p` is wide (one column per model: `p_mkt_cal`, `p_gbm`, `p_blend`, `p_app`), not (model, p), to stay under 400 MB.
- Voided legs are kept as stake-back, as the engine does.
- Underdog regular non-alternate lines with no captured multiplier (July 2024 to June 2026) count at 1.0x. PrizePicks modelled multipliers are kept out of the `prizepicks` rows.
- Referee features for 2024-26 use the crew recorded in the box score.
- A later primary run of a placebo shuffle deletes that shuffle's secondary rows; rerun `PART=sec` after it.
- Placebo runs cover money and slips only, not log loss (log loss has bootstrap intervals in the table).

## Reproduce

Workflow `nba-research-run.yml`, script `research_x2_model.py`:

- `STAGE=real WRITE=1`
- `STAGE=placebo SHUFFLES=1-5 WRITE=1` (and 6-10, 11-15, 16-20)
- the same with `PART=sec` for the secondary selection
