# X2 FLIFFFAV7 R1 - attack on MULT7 candidate 2 (Fliff favourite Unders, 2-pick, $10)

Research only. 2026-12-26. Sources: script `nba/research_x2_flifffav7.py` (run 51919177383), aggregates in `nba_research.x2_flifffav7_out`, derived history by SQL (appendix) in `nba_research.x2_flifffav7_derived`. Fliff data end 2026-12-23. 2026-27 has been read many times; nothing here is untouched test data. Intervals are 95%, day-clustered.

## Verdict: ELECT SMALL, low priority. It does not meet the ROI bar on an honest expectation.

- The reported +22.3% [5.0, 39.5] reproduces (101 slips), also in independent SQL.
- Do not plan on it. Plan on **+3% to +8% per slip**, below the >30% (to Nov 8) and >45% (after Nov 9) targets.
- Derived 2024-25 and 2025-26 are positive (+5.3%, +3.4% per 2-pick) but both intervals include zero.
- Whether Fliff accepts legs under 1.5 in a Pick'em 2-pick has never been seen. If the live check fails, reject.

## 1. Reproduction, playability, payout

| check | result |
|---|---|
| headline | 101 slips, 2.46/day over 41 slip days, ROI +22.3% [5.0, 39.5] |
| max drawdown "$28" at $10 | unit is right (2.8 stakes), but it is the rank-order figure. Slip-order median $40, p95 $48; bootstrap 95% $71 |
| raw board match | 233 of 241 selected legs matched `fliff_pickem_board` (8 not matched by my name join); multiplier and capture time identical on all matched |
| status | all captured, side_status=1, special=0, regular line |
| selected multipliers | 1.2: 6, 1.25: 5, 1.3: 9, 1.35: 23, 1.4: 97, 1.45: 101 |
| payout = floor2(product) | mean floor loss 0.0015 of stake multiple on winners |
| void rule | 10 void legs, 8 slips. Official rule (survivor pays if it won) 22.3%; treating loss+void as a loss 20.3% |
| same game | rule pairs different games. Allowing same game (different team): 5.9% of slips affected, ROI 21.1% if those pay x0.85 |
| capture to tip | median 206 min, minimum 14.5 min; one capture a day, so line survival is UNPROVEN |
| legs under 1.5 accepted in Pick'em | UNPROVEN: the 12-23 payout read quoted only 1.75-1.90 legs (5 of 5 = floor2(product)) |
| minimum entry multiplier, stake cap, account limits | UNPROVEN: nothing in the official rules doc or stored quotes. Selected 2-picks win about x1.96 (max 2.1) |

Spot check (multipliers against raw board rows, actuals against `nba_stats.player_game_log`), all match:

| date | legs (Under) | result |
|---|---|---|
| 10-26 | Gillespie steals 1.5 @1.45 (2, L); Peterson threes 1.5 @1.40 (3, L) | -$10 |
| 11-25 | J. Allen blocks 1.5 @1.40 (0, W); K. Murray steals 1.5 @1.40 (1, W) | x1.96, +$9.60 |
| 12-23 | Barlow threes 0.5 @1.20 (0, W); J. Collins pts+ast 17.5 @1.45 (13, W) | x1.74, +$7.40 |

## 2. Probability: this is not Fliff under-pricing heavy favourites

Fliff charges favourite Unders the same vig as everything else: multiplier x sportsbook de-vig = 0.908 (steals .910, threes .908, blocks .907, assists .904; log sd .02). The multiplier floor does not bind (lowest 1.05). Over/Under overround is 1.099 on favourites and 1.098 near even.

Priced legs below use the sportsbook window snapshot at the same line (taken before the board, so inside the board+10 min rule). `x2_strict_price` has no Fliff Pick'em rows.

| group (2026-27 real, voids out) | n | hit % | 1/mult % | book fair % | baseline % | leg ROI % |
|---|---|---|---|---|---|---|
| selected, book priced | 140 | 75.7 | 71.3 | 64.7 | 74.0 | +6.4 |
| selected, no book price | 91 | 81.3 | 71.5 | - | 74.0 | +13.9 |
| edge negative, priced | 759 | 69.8 | 70.8 | 64.3 | 65.1 | -1.2 |
| edge negative, unpriced | 397 | 68.5 | 71.5 | - | 65.8 | -3.9 |
| all selected | 231 | 77.9 | 71.4 | - | 74.0 | +9.3 [2.5, 16.3] |
| all favourite Unders, blind | 1396 | 71.0 | 71.1 | - | 66.8 | 0.0 [-3.2, 3.2] |

- The sportsbook says these legs are about -9% each. All the profit is outcomes beating the book.
- The model itself expects 0.740 x 1.404 = +3.9% per leg (about +8% per slip). Realised +9.3% and +22.3%. The excess over the model is best read as luck.
- 2026-27 favourite Unders as a whole beat the book by about 6 points (blind ROI 0 instead of -9%). That tilt is one season.

By odds bucket (all favourite Unders):

| multiplier | n | hit % | 1/mult % | baseline % | ROI % |
|---|---|---|---|---|---|
| below 1.30 | 38 | 65.8 | 83.9 | 80.3 | -21.3 |
| 1.30 to 1.35 | 25 | 72.0 | 76.9 | 74.3 | -6.4 |
| 1.35 to 1.40 | 124 | 74.2 | 74.1 | 69.9 | +0.2 |
| 1.40 to 1.45 | 631 | 70.4 | 71.4 | 67.0 | -1.5 |
| 1.45 to 1.50 | 578 | 71.3 | 69.0 | 64.7 | +3.4 |

By prop (edge-positive legs, before the one-per-player rule):

| prop | n | hit % | baseline % | ROI % |
|---|---|---|---|---|
| steals | 90 | 76.7 | 73.1 | +8.6 |
| threes | 66 | 72.7 | 75.5 | +0.2 |
| blocks | 48 | 89.6 | 74.6 | +24.7 |
| stocks | 28 | 82.1 | 72.2 | +17.3 |

The baseline is over-confident below 1.3, and blocks carry most of the excess.

## 3. Selection bias

My null searches 423 Fliff-only rules (MULT7 searched 4,378 over five apps, so this understates the bias). 500 permutations each.

| null | candidate alone p | chance the best searched rule reaches its ROI (22.3%) | chance the best reaches its t (2.60) |
|---|---|---|---|
| outcomes shuffled within day x odds band x side | .004 | .86 | .108 |
| outcomes drawn at Fliff de-vig price | .000 | .74 | .036 |
| outcomes shuffled within whole day (destroys odds link; uninformative) | .000 | 1.00 | 1.00 |

- Random favourite-Under legs, same count per day: mean +2.2%, 5-95% [-13, 17]; observed beats it at p=.014.
- Read: the rule is better than random favourite Unders, but its ROI is unremarkable for the best of a search.

| split (rule frozen) | slips | ROI % |
|---|---|---|
| first half (before 11-24) | 48 | 23.3 [2, 43] |
| second half | 53 | 21.4 [-3, 49] |
| from 11-20 | 59 | 16.1 [-8, 41] |
| walk-forward rule choice by week | 81 | 19.2 [-3, 40] |
| frozen rule, same weeks | 76 | 23.1 [3, 45] |

7 of 9 weeks are positive.

## 4. Derived history

**What is derived:** the Fliff price (0.9082 / sportsbook median de-vig probability, noise sd .0223 in logs, rounded to 0.05, 20 draws plus one without noise) and the choice of lines (every sportsbook window line at steals 1.5, blocks 0.5/1.5, threes 0.5/1.5, assists 1.5). **What is real:** sportsbook prices, box outcomes, baseline v2.2 DAY probability (rebuilt in SQL from mean, dispersion and calibration map; equals stored `p_base` on 1,881 of 1,881 overlapping legs). Stocks are not included. Regular season only.

PrizePicks/Underdog lines cannot do this job alone: their old-season regular steals, blocks and stocks lines at 1.5 are coin flips (p about .50), so the favourite-Under population comes from sportsbook lines.

Frozen rule, 2-pick in rank order, $10, mean over the 21 price sets:

| season | slips | slips/day | leg ROI % | 2-pick ROI % [95] | all cross-game pairs % | max DD $ | losing-day run | drought | losing days % |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 724 | 4.8 | +1.7 [-1.2, 4.6] | +5.3 [-1.3, 12.0] | +5.9 | 134 | 5 | 1 | 44 |
| 2025-26 | 737 | 4.7 | +0.8 [-2.1, 3.7] | +3.4 [-3.2, 9.9] | +2.8 | 205 | 7 | 1 | 46 |
| 2026-27 | 87 | 2.3 | +1.8 [-5, 9] | +3.0 [-15, 21] | +4.6 | 60 | 4 | 2 | 45 |

| variant, leg ROI % (noise draws) | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| no baseline filter (blind) | -0.9 | -3.3 | -3.0 |
| rule (edge > 0, cut 1.5) | +1.7 | +0.8 | +1.8 |
| edge > 0.03 | +2.0 | +4.6 | +3.4 |
| cut 1.4 | +1.0 | +0.0 | +1.1 |

2-pick ROI % by month, Oct to Apr: 2024-25 -5, +16, -1, +11, -0, +10, -3; 2025-26 -6, -4, +9, -2, +9, +10, +10.

The baseline does add value (about 2.5 to 5 points per leg over blind) but it only just covers the Fliff vig. Derived 2026-27 gives +1.8% per leg where the real boards gave +9.3%.

**Real app legs, same rule (2026-27):**

| app | leg ROI % | 2-pick top 10, edge>0 | top 30, edge>0 | edge>.03 (top 10) |
|---|---|---|---|---|
| Fliff sportsbook (`fliff_sb`, stand-in) | +4.1 [-0.6, 8.6] | +11.6 [1, 22], 247 slips, DD $82 | +7.1 [0, 14] | +17.8 [2, 32] |
| Sleeper, mult < 1.5 | -0.5 [-7, 6] | +3.1 [-12, 18], DD $101 | +3.7 [-10, 17] | -2.5 [-29, 22] |

## 5. Neighbours (2026-27 real)

| cut (edge>0) | slips | ROI % | DD $ |
|---|---|---|---|
| 1.3 | 2 | -28 | 6 |
| 1.4 | 12 | +30 | 10 |
| 1.45 | 54 | +10.4 | 42 |
| 1.5 | 101 | +22.3 | 28 |
| 1.6 | 270 | +11.1 | 68 |
| 1.7 | 514 | -2.3 | 347 |

| edge threshold (cut 1.5) | 0 | .01 | .02 | .03 | .04 | .05 |
|---|---|---|---|---|---|---|
| ROI % | 22.3 | 28.3 | 22.5 | 22.0 | 35.3 | 36.5 |
| slips | 101 | 70 | 42 | 31 | 12 | 6 |

Top 10 / 20 / 30 / all: 24.3 / 22.3 / 22.3 / 22.3 (the pool rarely exceeds 10).

| structure | slips | slips/day | ROI % [95] | DD $ | losing-day run | drought | losing days % |
|---|---|---|---|---|---|---|---|
| 2-pick | 101 | 2.46 | 22.3 [5, 39] | 28 | 3 | 3 | 34 |
| 3-pick | 53 | 1.66 | 12.4 [-19, 47] | 70 | 4 | 6 | 53 |
| 4-pick | 28 | 1.40 | 78.0 [14, 144] | 30 | 2 | 8 | 40 |
| 5-pick | 18 | 1.13 | 15.4 [-75, 136] | 50 | 5 | 20 | 75 |
| 6-pick | 9 | 1.00 | -7.1 [-100, 179] | 60 | 6 | 40 | 89 |

4-pick is 28 slips; do not read it as an edge. All are priced at the floored product; 3+ acceptance and pricing are equally unproven.

| stress | ROI % |
|---|---|
| random pairing, 200 draws (median; 5-95%) | 19.3; 13 to 26 (DD median $32, p95 $53) |
| different team only | 21.9 |
| remove best 1 / 3 / 5 / 8 days | 19.1 / 15.3 / 11.5 / 4.6 |
| remove best 3 / 5 / 10 players | 17.4 / 7.5 / 3.9 |
| only steals / threes / blocks / stocks | -4.4 / +0.7 / +55.4 (11 slips) / -12.0 |
| without steals / threes / blocks / stocks | 9.0 / 22.6 / 17.3 / 18.1 |

## 6. Risk at $10

Alone and mixed with the regular Fliff top-10 2-pick set (player cap 1 across both). Two builds of the regular set are shown (`A_pub`, `A_pub_strict`) because the result depends on which.

| set | slips/day | ROI % [95] | Nov / Dec % | max DD $ | DD boot95 $ | losing-day run | drought | losing days % | bankroll for 25% DD $ |
|---|---|---|---|---|---|---|---|---|---|
| favourites alone | 2.46 | 22.3 [5, 39] | 19 / 27 | 28 | 71 | 3 | 3 | 34 | 112 |
| regular alone, A_pub | 4.66 | 33.3 [6, 63] | 45 / 17 | 110 | 261 | 3 | 2 | 36 | 441 |
| + favourites, A_pub | 5.89 | 30.9 [9, 54] | 39 / 19 | 116 | 240 | 3 | 2 | 38 | 464 |
| regular alone, A_pub_strict | 4.60 | 25.1 [-3, 54] | 26 / 25 | 129 | 307 | 4 | 2 | 43 | 516 |
| + favourites, A_pub_strict | 5.85 | 24.9 [3, 48] | 24 / 26 | 93 | 265 | 3 | 2 | 38 | 371 |

Favourites alone by month, ROI % [95]: Oct 22.5 [-1, 63] (13 slips), Nov 19.0 [-4, 40] (51), Dec 26.5 [-3, 61] (37). Monthly intervals for the mixed sets were not computed.

- MULT7's "DD $129 to $84" is the merged-pool grouping on `A_pub_strict`. On `A_pub` the same merge goes $110 to $159. **Do not credit the favourites with lowering drawdown.** They add profit and slips.
- Wire them as a separate set, not interleaved into the regular pool.
- The regular top-5 set elected in X2_FLIFFD7 was not mixed here.

## 7. Wiring, if elected

1. Board: today's latest `window` capture of `nba_market.fliff_pickem_board`; Under rows (`option_type` 1), main line, open, not promo or special, tip in the future.
2. Multiplier m < 1.5 (1.5 itself excluded).
3. p = baseline v2.2 DAY-layer Under probability for that player, prop and line. Keep p - 1/m > 0. No probability, no leg.
4. One leg per player (largest p - 1/m), sort by p - 1/m, top 30.
5. Slips: 2-pick, $10. Ranks 1+2, 3+4, skipping forward when the game is the same. Each leg once. A player already in the regular set is skipped.
6. No prop, day or game filter.

Slip screen must verify live, before showing a slip:
- each leg is selectable in Pick'em and both can sit in one 2-pick (never yet observed under 1.5);
- multiplier and line still equal the board's; drop the leg if m >= 1.5 or p - 1/m <= 0 after a change;
- quoted payout equals floor2(m1 x m2);
- two players, two teams, two games; tip not passed;
- $10 accepted.

Stop suggestion (judgement, not tested): pause at a $100 drawdown on this set, or if the leg hit rate over 150 legs is below the mean of 1/multiplier.

## Not done, and limits

- No real Fliff Pick'em history before 2026-10-26, and no quote of a leg under 1.5.
- Line survival, stake caps and account limits cannot be read from stored data.
- Baseline v2.2 was built 2026-12-24, after the test season was seen; monthly bundles are walk-forward but the formula choice is not.
- The script's derived section (4b) failed with `KeyError: 'roi'` when a draw yields no slips (fix: `if not len(rr): continue` after `make_slips`). Sections 1-6 and 4a run and save before it. The SQL below replaces it; the push limit left no room to repair the script. A later commit (d44640f) widened 4b's line types and added a menu list; it was not run and its "menu" mode does not filter to the menu. Ignore 4b.
- `x2_flifffav7_out` rows with `n_book` 0 and `alt_model` `mkt` reflect the missing Fliff rows in `x2_strict_price`; section 2 above supersedes them.
- Variants: 168 cut/threshold/top cells, 5 structures, 45 walk-forward rules, about 25 stress and pairing cells, 8 other-app cells, 12 derived cells, 10 mixed sets, plus the 423-rule null.

## Appendix: derived history SQL

`x2_flifffav7_derived` (kept, 4.6 MB): from `nba_market.market_consensus` (`snapshot_label='window'`, the six prop/lines above, `p = 1 - p_over_median >= 0.55`); player id by `nba_ref.norm_name(player)` = `x2_legs.name_key`; outcome = `nba_stats.player_game_log` stat below line (void if no minutes); probability from `x2_baseline_v2_rows` (layer 'D'), `mean[prop_id+1]`, `phi[prop_id+1]/1000`, negative binomial P(X=0) or P(X<=1), then linear interpolation on the 51-point map in `x2_baseline_v2_maps` (cell = number of `cuts` below the mean). Columns: d, season, nk, prop, line, gm, books, p, won, void, base.

Selection and price (rule variant; seed 0 = no noise, seeds 1-20 = draws):

```sql
WITH z AS (SELECT DISTINCT ON (d,nk,prop,line) * FROM nba_research.x2_flifffav7_derived
           WHERE base IS NOT NULL ORDER BY d,nk,prop,line,gm),
pr AS (SELECT z.*, s.seed, round((0.9082/p*exp(CASE WHEN s.seed=0 THEN 0 ELSE 0.0223
  * sqrt(-2*ln((('x'||substr(md5(z.d::text||nk||prop||line::text||s.seed||'a'),1,7))::bit(28)::int+0.5)/268435456.0))
  * cos(6.283185307*((('x'||substr(md5(z.d::text||nk||prop||line::text||s.seed||'b'),1,7))::bit(28)::int+0.5)/268435456.0)) END))::numeric*20)/20 AS mult
  FROM z CROSS JOIN generate_series(0,20) s(seed)),
o AS (SELECT DISTINCT ON (seed,d,nk) * FROM pr WHERE mult<1.5 AND base-1/mult::float8>0
      ORDER BY seed,d,nk,base-1/mult::float8 DESC,prop,line),
rk AS (SELECT o.*, row_number() OVER (PARTITION BY seed,d ORDER BY base-1/mult::float8 DESC,nk) r FROM o)
SELECT * FROM rk WHERE r<=30;
-- 2-pick: join r to r+1 (r odd, different gm); pay floor2(m1*m2); void leg: survivor's mult if it won, else 1; both void: 1.
-- Interval: day-clustered standard error, averaged over seeds.
```
