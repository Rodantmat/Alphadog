# X2 PPMULT R1 - PrizePicks goblin / demon leg multipliers: modelled vs quoted

2026-12-24. Research only. Script `nba/research_x2_ppmult.py`; every number below is in `nba_research.x2_ppmult_out` (one row per section).
f = per-leg factor. "Real" = PrizePicks' own 2-pick quote with one standard partner, de-compressed (`nba_market.pp_mined_leg.factor_mined`), pre-tip, latest quote per leg.
Break-even = 0.56 / f. A higher f than real overstates the leg.

## Verdict

- Goblin / demon multipliers are NOT certified. Across all captured legs the model is slightly LOW (-4.4% mean). Among the legs a ranking selects it is HIGH.
- Live shown-positive demons with a captured quote (12-17..12-23): 36 of 36 are negative at the real quote (mean factor shown 3.33, real 2.29; leg ROI +3.2% -> -11.8%).
- No goblin / demon leg is in `final_slips` today (23 PrizePicks slips, 0). The exposure is the ROI board, plus the live-check repricing path.
- Back data does not follow one formula: stored goblin / demon ROI for 12-17..12-22 does not reproduce from the current estimate; 12-23 reproduces exactly.

## 1. Where the number is produced and used

Producers
| what | where |
|---|---|
| Model A, the main price | `nba_config.pp_pricing_model` (current `pp-leg-v2-sqrt-cap-conservative-floor190`, 2026-09-21); formula `nba_market.pp_price_version`, `nba/sql/db_functions.sql:514`; keys `pp_refresh_prices` `:589` (called `.github/workflows/nba-p3-afternoon-light.yml:515`); view `nba_market.pp_leg_price`, `nba/sql/db_views.sql:133` |
| Model B, fallback (Over only) | `nba_market.pp_hp_factor(prop, final_hp)` `db_functions.sql:392` = max(.6333, .5 / clamp(a + b*hp, .072, .99)); fit `pp_hp_price_refit` `:398` (in-sample OLS) |
| Quotes | `nba/pp_payout_map.py` (cap `PP_MAX_QUOTES` :62, shard `PP_SHARD` :66-70), `.github/workflows/nba-pp-payout-map.yml`, `nba/load_pp_mined_legs.py` -> `nba_market.pp_mined_leg` |

Model A is a power-normal on sqrt(line) distance from the standard line, f = 0.5 / implied_p, floors 0.6333 / 0.5667, haircuts 3 / 7 / 17%, per-family spread constant; constants from about 115 legs mined 2026-09-21 and not refit since.
A captured quote never replaces it: window rows of 12-23 carry `price_source` model / rule / unpriced only. `nba/NBA_SLIP_BUILDING_STRATEGY.md:1198` says "a mined quote outranks the model"; the data does not show that.

Consumers
| consumer | where |
|---|---|
| Board, Overview, ROI candidates: COALESCE(model A, model B) | `nba/main_ui/board.js:140, 369, 424` (lookup CTE :74-78) |
| Break-even | `board.js` `legPricing` :199-218 (factor :211, break-even :215-216) |
| ROI board write `nba_score.board_roi` | `board.js` `roiSnapshot` :482 on; P3 workflow :763, :1083 |
| Leg ROI estimate (break-even is an input, c about .57 on demon Over) | `nba/main_ui/roi.js` `estimateHit` :132-148, `legRoi` :182-193 |
| Coefficients trained on modelled break-evens | `nba/research_roi_coef_build.py:4-13` -> `nba_score.roi_coef` |
| Slip-card repricing when a leg turns demon / goblin | `nba/main_ui/livecheck.js:449-455, 465-475` |
| Live engine (shadow D / G strategies) | `nba/live_slip_engine.py:893, 1073` |
| Final slips builder | PrizePicks specs are `lts=["regular"]` (`nba/final_slips_build.py:50-52`, hygiene :511): no goblin / demon |
| Slip screen | old engine slips hidden (no `screen_old_slips` config row); pool keeps PrizePicks standard only (`nba/main_ui/slips.js:969`) |

## 2. Accuracy against captured quotes (model = what the board uses)

38,499 captured legs; 35,222 have a model price (3,277 have none). Error = model / real - 1.

| month | kind | n | real | model | MAE | median error | mean error |
|---|---|---|---|---|---|---|---|
| 2026-10 | demon | 3,074 | 3.18 | 2.97 | .375 | -6.9% | -5.4% |
| 2026-10 | goblin | 1,647 | 0.80 | 0.77 | .047 | -3.2% | -3.4% |
| 2026-11 | demon | 14,758 | 2.94 | 2.76 | .387 | -7.0% | -4.9% |
| 2026-11 | goblin | 9,541 | 0.84 | 0.80 | .051 | -4.0% | -3.8% |
| 2026-12 | demon | 3,929 | 3.31 | 3.12 | .421 | -6.9% | -3.8% |
| 2026-12 | goblin | 2,273 | 0.79 | 0.76 | .037 | -3.2% | -3.8% |

All: MAE .260, median absolute error 7.1%, within 3% on 19% of legs, more than 15% high on 5.5%.

- By source: model A demon Over -5.0% (n 18,786), goblin Over -4.6% (11,539). Fallback goblin Over +7.8% (510). Legs priced "as standard" (1.0): goblin Over +8.0% (366).
- By prop (demon, mean error): threes +11.2% (40% of them more than 15% high), rebounds +3.7%, blocks +3.0%, assists +2.4%; steals -16.3%, pts_ast -9.7%, stocks -9.4%, fga / fta / fg3a about -12%.
- By distance: demons more than 8 line units out -7.5% (MAE .69); demon MAE rises from .07 near the standard line to .70 beyond 2 standardised units. Goblins are -3 to -5% at every distance.
- By baseline-probability gap, player expected minutes, standard-line level and ladder tier: same pattern (low by 2-9%); full tables in `acc_gap`, `acc_minutes`, `acc_stdlevel`, `acc_ladder_tier`.
- By the model's own factor: demon 3+ MAE .72; goblin legs priced 1.5-2 are +9.5% high (n 50).

### Selection bias
Ranking each day by baseline P x modelled factor (59 days, all sides):

| top per day | kind | factor overstatement | EV at model price | EV at real quote |
|---|---|---|---|---|
| 5 | all | +17.9% | +32.2% | +15.4% |
| 10 | demon | +14.4% | +21.3% | +9.0% |
| 20 | demon | +9.3% | +11.3% | +4.1% |
| 50 | demon | +2.5% | -2.4% | -3.6% |
| 10 | goblin | -0.4% | +3.1% | +3.7% |

Picking the biggest modelled edge picks the model's errors. Goblins show almost none of this.

### Is the captured sample representative? No.
- Window-board alternates on quoted dates from November: about 5,149 a day, 10.0% quoted (November 13.9%, December 4.9%).
- December quoted demons sit farther out (1.77 against 1.30 standardised units) on higher standard lines (16.9 against 10.0).
- December has zero Under alternates and zero steals, blocks, stocks or dunks quoted. Points 5%, rebounds 1.5%, assists 1.8%.
- Demon quotes whose `board_tiers_v2` kind is not demon: 22%; goblin 20%. The board's own `odds` field is the right one.
- Quotes move: of 8,534 legs quoted more than once before tip, 41% changed by over 0.5% and 23% by over 5%.

## 3. Corrected estimate, walk-forward

Weekly: a week is priced only from quotes of game dates before its Monday (minimum 800). `ridge_key` = robust ridge on log real factor using log model factor, signed distance from the standard line, baseline P at the alt and standard lines (`x2_base2`), standard-line level and prop, plus the median residual of earlier quotes with the same prop, kind, side, standard line and alt line. `iso_distance` = isotonic on distance alone. `ridge_key_cons` = `ridge_key` x the 20th percentile residual.

Out of sample, 30,162 legs:

| estimator | MAE | median abs error | mean error | within 3% |
|---|---|---|---|---|
| current model | .252 | 6.9% | -4.7% | 19% |
| iso_distance | .177 | 4.0% | +1.0% | 40% |
| ridge_key | .181 | 4.1% | +0.3% | 39% |
| ridge_key_cons | .197 | 5.3% | -3.6% | 25% |
| current x q20 | .258 | 7.0% | -4.8% | 23% |

Demon MAE .387 -> .278, goblin .046 -> .033. Not fixed: demon Under (-5.5% either way, n 866).

Under selection (factor bias / EV at the estimator / EV at the real quote, both kinds):

| top per day | current | ridge_key | ridge_key_cons |
|---|---|---|---|
| 5 | +18.2% / 28.3 / 10.6 | +7.5% / 22.2 / 15.0 | +3.1% / 17.2 / 15.0 |
| 10 | +15.5% / 20.5 / 6.5 | +5.4% / 16.5 / 11.5 | +1.1% / 11.8 / 11.5 |
| 20 | +10.2% / 12.3 / 3.7 | +3.7% / 10.9 / 7.6 | -0.6% / 6.4 / 7.6 |

The corrected estimators also select better legs (real EV of the top 5: 10.6% -> 15.0%). They do not certify anything: 39% within 3% is not a mapped app, and accuracy on uncaptured props and Unders is extrapolation.

### Slip mechanics relied on (`nba/research/X2_PRICING_CERT.md` lines 29-33)
| structure with a goblin / demon leg | rule | status |
|---|---|---|
| Power 2 | compress(3 x factor product), conservative x0.93 | confirmed approximately (n 3,374) |
| Power 3-6 | power_alt_v3, bend above factor product 5 | modelled from quotes |
| Flex 2-6 | lower-envelope tier tables | modelled lower bound |
| same game with goblin / demon | haircut .78 / .90 | unconfirmed |

## 4. Damage in the live numbers (built pre-tip, 12-17..12-23)

Method: each stored estimate is kept and moved only by its price term, logit(p_new) = logit(stored) + c x (logit(be_new) - logit(be_stored)), so the stored factor returns the stored ROI exactly. For 12-17..12-22 the c used is the current formula's (approximation).

ROI board: 18,436 demon and 17,091 goblin rows. Shown positive: 168 demon, 226 goblin.

| set | price used | n | ROI shown | ROI repriced | positive -> negative |
|---|---|---|---|---|---|
| shown-positive demon | captured quote | 36 | +3.2% | -11.8% | 36 |
| shown-positive demon | corrected | 153 | +4.9% | -2.7% | 116 (conservative 119) |
| shown-positive goblin | corrected | 190 | +6.1% | +10.4% | 40 (conservative 71) |
| shown-positive goblin | captured quote | 0 | - | - | not measurable |
| top 20 demon per day by shown ROI | captured quote | 39 | +1.8% | -11.9% | 30 |
| all captured demon | captured quote | 686 | -25.0% | -25.5% | 36 |

- The other way round: with the corrected price 394 demon and 405 goblin rows go negative -> positive, because the typical leg is priced low.
- The ROI change is damped by the estimate's own use of break-even. Paid flat at the real price, the 31 captured, graded shown-positive legs return -1.6% against +52.1% at the shown factor (5 days; too small to conclude from, direction only).
- Slips: `final_slips` none affected. 123 shadow `live_slips` with D / G legs (228 alt legs, 0 of them captured): corrected payouts are within 0.6% at the median, EV -39.7% -> -39.3%, none positive either way, no flips. No quoted alternate slip exists to compare.

### One-formula check (owner requirement)
Rows reproducing from the current `roi_coef` + `estimateHit`: 12-17..12-22 1.5-2.2% (mean absolute ROI difference .053-.061; demon Under estimate differs by about .08), 12-23 100%. Those six days were written by an earlier estimate and need a rebuild with the current one, whatever is decided on factors.

## 5. Recommendation

1. Treat goblin / demon as NOT MAPPED until quoted. A leg counts as certified only with PrizePicks' quote for the same player, line and side, taken shortly before it is shown or placed. Start with 30 minutes and tune from the re-quote drift.
2. Keep them out of final slips and the slip screen (already so). On the ROI board, never show an unquoted alternate as positive ROI. If a number must be shown, label it estimate and use `ridge_key_cons` (selected-leg bias -0.6 to +3.1%), not the current model.
3. Capture: now about 300 quotes a game day (two runs of 150 at about 08:08 and 12:43 PT, 1.9 s a quote). The whole alternate board (about 5,100 legs) is about 2.7 h serial, or about 20 minutes with 8 `PP_SHARD` runs side by side; November averaged about 2,000 a day. Cheaper: just before each `roi-snapshot`, quote the top 300 alternates by modelled ROI (about 10 minutes), and add steals, blocks, stocks and Unders, which have no December quotes. Proxy cost and blocking risk of the higher rate were not measured.
4. One formula everywhere: compute the factor once, in SQL, into a versioned table keyed by leg and as-of week, with its source (quoted / estimate) and quote time; every consumer reads it. Order: fresh quote, else estimate.

### Patch locations (listed, not changed)
- `nba/sql/db_functions.sql:392, 514` and `nba/sql/db_views.sql:133`: corrected estimator and quote precedence, versioned.
- `nba/main_ui/board.js:74-78, 140, 369, 424`: read that single factor; drop the inline fallback.
- `nba/main_ui/board.js:199-218` and `:482` on: store factor source and quote time; gate unquoted alternates.
- `nba/main_ui/livecheck.js:449-455, 465-475`: same factor.
- `nba/live_slip_engine.py:893, 1073`: same factor.
- `nba/research_roi_coef_build.py`: refit `roi_coef` on the new factor (break-even is a model input), then rebuild `board_roi` for every back day with that one formula.

## Measured, assumed, not verified
- Measured: quote-against-model errors, coverage, quote drift, walk-forward errors, the reproduction check, counts of board rows and slips.
- Assumed: the de-compressed 2-pick quote is the leg's factor (it inherits the compression curve, knee 9.1, and a 0.1 / 0.25 payout step, so small errors are partly rounding); quotes apply at the time the board was built; damage numbers move only the price term.
- Not verified: larger-slip payouts beyond the certification file; same-game alternates; any uncaptured leg's real price; December Unders, steals, blocks, stocks; nothing was checked in the PrizePicks app itself (no account was opened).
