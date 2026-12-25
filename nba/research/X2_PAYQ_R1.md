# X2 PAYQ R1 - do the selected legs pay what was assumed? (PrizePicks adjusted odds, Underdog prediction legs)

Run 2026-12-25 UTC. NBA only. Script `nba/research_x2_payq.py` (second pass: `MODE=extra`). Numbers in `nba_research.x2_payq_out` (144 kB). ROI in %, brackets are 95% day-clustered intervals.

## Bottom line

- **PrizePicks.** In stored quotes, `adjusted_odds=true` did not change the payout. Best estimate of the per-leg factor on selected LESS legs: **1.00**. The evidence for the newly offered markets is thin (12 adjusted LESS legs quoted, all standard, none dated after 11-19) and nothing was read in the app. At a stress factor of 0.95 the flat interval crosses zero and 5-pick Flex turns negative.
- **Underdog.** Removing prediction legs and refilling barely moves the result (flat 5.7 [-2.4, 14.2] against 6.0 [-2.1, 14.3]). Prediction legs alone show no edge and, in stored quotes, could not go into a 2-pick Standard with a fantasy pick, nor into any Flex.
- On neither app is the flat per-leg interval of the selected list above zero except PrizePicks at factor 1.00 (8.6 [0.7, 16.5]). This says nothing about multiple testing or the half-point rule (see X2_PPBV_R1).

## PrizePicks

### Sources

| source | coverage | rows | use |
|---|---|---|---|
| `nba_market.pp_quote` (league 7) | 09-21 to 12-24 21:30 UTC | 241,954 | slip quotes (WNBA: 5,928, not used) |
| `nba/data/pp_payouts/*.json` | 514 files | 214,207 quotes; 213,865 ok; 511,531 board (projection, line) entries | quotes joined to board fields |
| `nba_score.live_slip_quotes` | 10-20 to 12-23 | 494 (372 ok, 24 adjusted) | not used in re-pricing |
| `nba_research.x2_pp_quote` | 12-23 | 1 (not ok) | none |
| `nba_market.pp_mined_leg`, `pp_mined_vs_model`, `x2_ppmult_out` | goblin/demon work | - | no price for adjusted standard lines |

Board fields: id, game, line, name, odds, stat, team, allow, start, player, adjusted_odds. **No per-projection multiplier, discount or modifier field.** `x2_legs` stores multiplier 1 as a table constant.

### What adjusted_odds is (measured)

- Flag share of standard rows: 69.3% Oct, 68.8% Nov, 67.3% Dec. Near 1.0 for Points, PRA, Pts+Rebs, Pts+Asts; near 0 for Fantasy Score, defensive and offensive rebounds. All goblin/demon rows carry it.
- It tracks neither the baseline probability (flat share across p deciles) nor a change in quoted payout.
- Different-game slips of standard lines, 2 to 6 picks, with 0, 1, 2 or 3+ adjusted legs: quoted Power and Flex equal the standard table (n=11,475, mean factor 0.9999). **One exception**: a 6-pick all-Under quote on 12-10 (33.5x and 20/2.25/0.4; factor 0.893 on the slip, about 0.98 per leg).
- Same-game slips are sometimes reduced. That is correlation pricing, not this flag.

| quoted legs in different-game all-standard slips (distinct projection-side) | LESS | MORE |
|---|---|---|
| old markets, adjusted | 1,286 | 994 |
| newly offered markets, adjusted | **12** (12 quotes, all exact) | 25 |

- New-market LESS lines without `allowed_wager_types` and not adjusted: 26 quoted once each, all accepted at the standard table.
- Selected legs found directly in quotes: 13 adjusted old-market LESS legs (20 quotes, all standard); **no adjusted new-market selected LESS leg was ever quoted**.
- Partner test (2-pick goblin/demon with a standard partner): adjusted against unadjusted partner, payout ratio median 1.000 on both sides (LESS n=5, MORE n=4,138).

### The selection (R48, 600 legs, 60 days)

| market | open | no allowed field | adjusted | side closed |
|---|---|---|---|---|
| newly offered | 14 | 131 | 207 | 1 |
| old | 14 | 6 | 227 | 0 |

Hit rate: new unadjusted 59.5% (n=126), new adjusted 62.2% (188), old unadjusted 66.7% (15), old adjusted 57.3% (218).

### Re-priced, 2026-27 (factor applied to adjusted legs only)

Scenarios: **best = optimistic = 1.00** (nothing observed pays more than standard). **Pessimistic = 0.95 - an assumption, not a measurement**; it is deeper than the only reduced quote implies per leg (0.98). 0.90 and lower are stress only.

| factor | BE per adjusted leg: flat and 3P / 4F / 5F | flat per leg (547) | 3-pick Power | 4-pick Flex | 5-pick Flex |
|---|---|---|---|---|---|
| 1.00 standard = best | .550 / .550 / .543 | 8.6 [0.7, 16.5] | 25.4 [-3.6, 57.7] | 27.9 [-3.7, 63.1] | 15.7 [-32.2, 76.1] |
| 0.97 | .567 | 6.2 [-1.5, 13.9] | 17.4 [-9.7, 47.3] | 17.0 [-11.4, 48.9] | 2.6 [-39.3, 55.6] |
| 0.95 pessimistic | .579 / .589 / .583 | 4.6 [-3.0, 12.2] | 12.3 [-13.4, 40.8] | 10.2 [-16.7, 40.0] | -5.3 [-43.6, 43.0] |
| 0.90 stress | .611 | 0.6 [-6.6, 7.8] | 0.2 [-22.1, 25.2] | -5.7 [-28.0, 18.9] | -23.1 [-53.0, 15.3] |
| 0.85 stress | .647 | -3.4 [-10.2, 3.6] | -11.0 [-30.4, 10.5] | -19.7 [-38.3, 0.7] | -38.0 [-61.5, -8.3] |

Slips: 200 seeded groupings, one leg per game. Days able to form them: 53 (3P, 2.5 slips a day), 46 (4F, 1.6), 35 (5F, 1.1).

| flat, by market | 1.00 | 0.95 |
|---|---|---|
| newly offered (314) | 11.1 [0.8, 21.5] | 7.7 [-2.2, 17.8] |
| old (233) | 5.3 [-7.5, 16.9] | 0.4 [-11.8, 11.6] |

| flat, by month | Oct | Nov | Dec |
|---|---|---|---|
| 1.00 | 11.7 [-9.1, 31.7] | 8.3 [-4.1, 19.7] | 7.2 [-4.3, 18.2] |
| 0.90 | 3.4 | -0.1 | -0.1 |

If the owner prefers to play only unflagged legs (with refill): flat 4.2 [-2.4, 10.7] (532 legs, hit 57.3), 3P -12.2, 4F -7.7, 5F -3.7. Dropping flagged legs without refill: flat 9.5 [-4.9, 25.0] (141 legs, under 3 a day). Neither is needed if the quotes are right.

## Underdog

### What a prediction leg is (measured)

| | prediction | fantasy |
|---|---|---|
| payload `provider_type` | `prediction_market` | `probability` |
| odds key | `prediction` (decimal) | `fantasy` |
| LOWER decimal price, main lines, median | 1.74 (p10 1.26, p90 2.10) | 1.87 (odds median) |
| extra fields | contract_url, contract_terms_url, expires_at | - |
| captures sampled (17), main-line rows | 14,120 | 8,473 |

- Share of main lines flagged, window captures: Oct 55%, Nov 70%, Dec 66% (by day about 45-82%; routine day-before captures 23-41%). Points and assists about 92%, blocks 90%, rebounds 89%, threes and PR 82%, PRA 74%, steals 22%, 1Q/1H props and fantasy points 0%.
- Stored quotes (`nba_market.ud_payout_quotes`, 10-21 to 11-19 have prediction legs):
  - any slip with a prediction leg: Flex not enabled, 159 of 159 (without: enabled 185 of 185);
  - 2-pick, one prediction plus one fantasy: refused, 28 of 28;
  - 2-pick, two predictions: priced in 2 of 29;
  - 3 to 6 picks all prediction: not combinable;
  - 3+ picks with exactly one prediction: Standard priced, with a per-contract fee. Quote over table times modifiers: median about 1.01-1.03 at 3 picks, 1.13 at 5.
- No quote after 11-19 contains a prediction leg (the 75 quotes of 12-23 have none).
- Conflict kept open: PP_PAYOUT_FINDINGS 0p records a placed 6-pick Flex with four "prediction-only" legs.

### R49 / R54 re-measured, 2026-27 (break-even .5358 flat at 1.0x, .5345 2-pick)

R54's legs are R49's list with a 1.0x-only, no-Prediction entry rule and refill, so row 2 is the R54 leg list. R54's own seeded pairing and its 4-pick Flex shadow were not reproduced.

| legs | n | hit | flat | 2-pick Standard | Oct / Nov / Dec flat |
|---|---|---|---|---|---|
| R49 as stored (all 1.0x; 23% prediction) | 539 | 56.8 | 6.0 [-2.1, 14.3] | 12.7 [-3.4, 30.8] | 5.5 / 8.6 / 2.5 |
| **R54: no prediction, refilled** | 526 | 56.7 | **5.7 [-2.4, 14.2]** | **13.2 [-2.4, 30.1]** | 5.7 / 8.7 / 1.5 |
| prediction only, own top 10 | 506 | 52.6 | -1.9 [-9.4, 5.0] | -6.2 [-20.2, 8.4] (not placeable) | 2.6 / -2.5 / -4.5 |
| the prediction legs inside R49 | 136 | 53.7 | 0.2 [-14.6, 14.4] | -10.0 [-43.8, 29.8] (not placeable) | - |
| the other legs inside R49 | 403 | 57.8 | 7.9 [-1.5, 17.8] | 21.2 [0.7, 41.7] | - |

The last row is a subset without refill, chosen after seeing the split; do not quote it as the rule.

**Stored payout of the flagged legs.** `x2_legs` holds 1.0 for them. The raw payload was matched for only 15 of 138 selected prediction legs (mean modifier 0.93, p10 0.70, 5 below 1, 1 above) against 460 of 461 others (mean 0.999). Re-pricing R49 with the matched raw values: flat 5.7 [-2.3, 14.2], 2-pick 12.2 [-4.1, 30.3]. So the stored 1.0 is not reliable for prediction legs, and excluding them is the safe reading.

**2024-25 and 2025-26: the split cannot be made.** `x2_play_v` has no prediction flag for those seasons and `ud_line_flags` starts 2026-10-20.

## Minimal in-app read (nothing submitted)

PrizePicks (the browser tool refused the site earlier, so the owner reads). NBA, LESS on lines in newly offered markets (FGA, 3PA, 2PA, FTA, FTM, 2PM), different games:

1. 2-pick Power: two flagged lines that differ from an ordinary one in any visible way (badge, arrow, note). Read the multiplier against 3x.
2. 3-pick: read Power against 6x, toggle Flex, read against 3x/1x.
3. 5-pick Flex: read against 10x/2x/0.4x.
4. On the same screen: is LESS offered on two lines of the kind our capture gives no allowed-wager field?

Three slips on each of two different days (six readings) settle the direction. They cannot rule out a rare reduction.

Underdog:

1. One LOWER Points pick marked Prediction (shown 1.0x) plus one ordinary pick: 2-pick Standard. Record the error or multiplier.
2. Add a second ordinary pick: 3-pick Standard multiplier and fee; then toggle Flex and record whether it is available.
3. Note how the app marks a Prediction pick before it is added.

## Measured and assumed

| measured | assumed |
|---|---|
| flag shares, quote payouts, Underdog refusals, hit rates, ROI at a given factor | the quote endpoint returns what a placed entry is paid |
| | factor 1.00 carries over to the unquoted new-market LESS legs |
| | pessimistic factor 0.95; one uniform factor per flagged leg |
| | a quote accepting a LESS leg means the app shows the button |
| | the capture-time Underdog flag is the state at entry |

## Not verified

- Anything on a PrizePicks screen; settlement-time changes to payouts; did-not-play and tie handling.
- New-market adjusted LESS quotes after 11-19.
- Whether Underdog's prediction behaviour in October-November quotes still holds (none since 11-19).
- The full text of X2_ALT_R1, X2_FINAL_PRODUCT_DRAFT_V2 and `research_x2_pricing.py`; only searched for the relevant terms. The pricing code already refuses Prediction legs in Underdog Flex and does not map a 2-pick containing one.
- Slip ROI here differs from X2_PPBV_R1 in grouping and in which days can form a slip; compare scenarios within this file only.
