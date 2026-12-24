# X2 LEGS: nba_research.x2_legs, build notes, defects and certification (2026-12-23)

Build: nba/research_x2_legs_build.py. Certification (read-only, independent code): nba/research_x2_legs_cert.py, workflow nba-research-run.yml, final run 51281566566.
The generated report starts after section D. Everything below is research only.

**Update 2026-12-24:** p_mkt / per-book prices (10-20..11-21), team context (11 player-days) and 10 line_type labels were repaired; the generated numbers below predate that. See X2_LEGS_REPAIR.md.

## A. How to use the table (read before any backtest)
- One row per (game_date, app, name_key, prop, line, side). Apps: prizepicks, underdog, sleeper, betr (betr_us_dfs in 2025-26), pick6, fliff (pick'em board), fliff_sb (Fliff sportsbook).
- `mult` is a per-leg FACTOR for prizepicks / underdog / pick6 (decimal equivalent used here: factor x 1.7857 = 1/0.56) and a decimal multiplier / price for sleeper, fliff, fliff_sb.
- `mult_src`: captured = quoted value in the window feed; table_constant = PrizePicks standard leg (1.0, priced by the slip table); price_derived = Underdog 2024-25 alternates, from the captured price (checked on 2025-26 rows that carry both: max gap 0.0043 over 4,259 rows); modelled = PrizePicks goblin/demon, value ONLY in `mult_model` (`mult` is NULL); default = constant placeholder, not a quote; missing = NULL.
- Filter `won IS NOT NULL` (push, DNP, no box score and unsupported stats are NULL). `void` is true for push / DNP / game_not_found only, one rule for every app; each app's revert rules belong to the slip layer. Filter `playable` (false = Underdog rung hidden by ud_line_flags). Filter `line_type <> 'promo'` for strategies.
- `line_type` goblin/demon is BY DIRECTION (harder side = demon). PrizePicks' own line label and legs_graded_live call an Under on a low line "goblin"; the multiplier is the same.
- `p_mkt` = mean of two-way multiplicative devig over the books with both sides on the exact line; NULL = unpriced. Per book: p_pin, p_dk, p_fd, p_mgm, p_bov, p_nov, p_px.

## B. Why no feature uses same-day or later data
- Board, sportsbook prices and game lines: snapshot_label 'window' (game lines: window, else morning), and only rows captured before the tip. 0 rows have mins_to_tip <= 0. 146 rows have no resolvable tip (team unknown); they were captured before the day's first tip.
- Capture = last window capture before the day's earliest tip. If none exists (early games), the last capture before the leg's own tip, flagged late_capture (132,856 rows).
- hr5/hr10/hr20/hr_season, mean, sd, minutes, rest_days, gp: played games with game_date STRICTLY BEFORE the leg's date (searchsorted side='left'). Audit on 20,000 random legs: 100% equal to an independent strictly-prior recompute; the leaky "including game_date" definition matches only 59% (hr10) and 13% (mean10).
- b2b / opp_b2b: previous calendar day only. No model column is read from any rebuilt table.
- Same-day values used on purpose, for identity or outcome only: team / opponent / home / game_id come from the day's box row (schedule facts) and stat_actual / won / void from the box score. Side effect: a DNP player who changed clubs may have NULL team, so filtering on team IS NOT NULL mildly favors players who played. Do not filter on it.

## C. Source-data defects (measured, not repaired)
1. PrizePicks per-leg multipliers: none in the raw board. 2024-25 and 2025-26 goblins/demons are 100% modelled or missing. 2026-27 has mined quotes on about 6% of goblin/demon rows. A mined quote is the latest one before the day's first tip, not necessarily before the board snapshot.
2. The PrizePicks model is BIASED LOW against its own quotes (table in section 4): demon Over +0.155 (mean absolute gap 0.385), goblin Over +0.035. Modelled ROI understates payouts. 59 modelled demons have factor <= 1.
3. Underdog: every 2024-25 main line and 99.3% of 2025-26 main lines are exactly 1.0 with the placeholder price -137 ('default', 232,942 regular legs). 2026-27 live main lines vary, so 1.0 cannot be assumed to be what the app showed.
4. Underdog hidden rungs: 157,124 rows playable=false.
5. Betr: no per-leg multiplier in any season (live rows have no price either). No Betr ROI can be computed from this table.
6. Pick6: main lines are a constant 1.0 ('default'); 'alternate' rows have no multiplier.
7. Sleeper, Fliff, Fliff sportsbook: 2026-27 only.
8. nba_ref.player_name_map holds "alias -> X" rows under the same player_id. A reader that keeps one name per id loses the real name (first sample build lost Herb Jones, Claxton, Cam Thomas, McBride, Huff and others). Fixed here; other code that reads the map this way has the same risk.
9. PrizePicks combo legs ("A + B"): a suffix-alias lookup can glue them to one unrelated player. Fixed: player_id, team and game context are NULL; they are graded from both players; they have no form and no market probability.
10. Live archive keeps old rows of pulled lines, so only the rows of one capture (one fetched_at) are used. Betr writes a small first batch then the main one; the first is dropped as superseded.
11. Game lines: 2026-27 has no usable 'window' snapshot; all 2026-27 spread/total come from 'morning' (gl_src). 21,942 rows of 2026-27 have no line.
12. 2,933 rows are 2026 preseason dates (before Oct 20); they are ungraded (no_boxscore). Exclude by date.
13. No stat source: fliff_sb first_to_score, PrizePicks dunks, first basket, some 1st-half combos (void_reason no_stat).
14. p_mkt: a single book stands behind 32% of priced legs; coverage is low on deep ladders (Underdog 2026-27 higher_payout 20%, Sleeper alternates 22%).
15. legs_graded_live app 'fliff' mixes pick'em and sportsbook prices: all 2,195 multiplier differences there equal the x2 fliff_sb price, and the 224 live-only rows are sportsbook lines.

## D. Unresolved / open
- NOT BUILT: median of the stat over last 10 and 20 games (mean10, sd10, mean20, sd20 exist; median10, median20 do not).
- 59 Underdog multiplier differences against legs_graded_live are not individually explained.
- ROI cells outside the -8%..-28% band (not build errors in the 48 hand checks, but not proven correct either): PrizePicks demon 2026-27 -34.6% quoted / -36.2% modelled, goblin 2026-27 quoted -7.9%, Sleeper alternate -32.9%, Pick6 higher_payout 2025-26 -30.4%. Longshot-heavy ladders are the likely reason; not tested.
- Fliff and Sleeper hand checks are 4 legs each (one season); 48 legs in total.
- Per-app payout constants (1.7857) are a single-leg reporting convention, not a slip table; older Underdog tables differed.
- Table is 967 MB including one index (app, game_date); database 82 GB (it was 81 GB when this build first read it, other agents writing too).
- Other fronts read x2_legs while the last two small repairs were applied (combo rows; 15 dates for team/tip). Runs started before 2026-12-23 08:05 UTC may have seen the earlier values of those rows.

---

# X2 LEGS certification (generated by nba/research_x2_legs_cert.py)

Rows 3,855,006; dates 2024-10-22 .. 2026-12-21 (499 game days). Table total 967 MB (heap 937 MB); database 82 GB.
Indexes: CREATE INDEX x2_legs_app_date ON nba_research.x2_legs USING btree (app, game_date)

## 1. Invariants
| check | rows |
|---|---|
| legs captured at or after their own tip (mins_to_tip <= 0) | 0 |
| legs with no tip / snapshot time | 146 |
| legs flagged late_capture (captured after the day's first tip, before own tip) | 132856 |
| won set on a void leg | 0 |
| won NULL without a void_reason | 0 |
| duplicate (game_date, app, name_key, prop, line, side) | 0 |
| duplicate (game_date, app, player_id, prop, line, side), player_id not null | 0 |

Late captures by date: 2024-10-26 2518, 2024-10-27 1346, 2024-11-02 2549, 2024-11-03 553, 2024-11-09 1228, 2024-11-10 2261, 2024-11-16 1057, 2024-11-17 2784, 2024-11-23 2172, 2024-11-24 1438, 2024-11-29 2619, 2024-12-01 3327, 2024-12-07 2209, 2024-12-08 3163, 2024-12-14 556, 2024-12-15 2990, 2024-12-25 943, 2024-12-28 2798, 2024-12-29 2453, 2024-12-31 2059, 2025-01-05 2120, 2025-01-11 1417, 2025-01-12 3036, 2025-01-18 2090, 2025-01-19 2434, 2025-01-20 717, 2025-01-23 3783, 2025-01-25 4373, 2025-02-01 3738, 2025-02-02 1209, 2025-02-08 3938, 2025-02-22 2220, 2025-02-23 4560, 2025-03-02 3025, 2025-03-09 2777, 2025-03-16 2311, 2025-03-22 2032, 2025-03-23 2967, 2025-03-29 3550, 2025-03-30 4540, 2025-04-05 2384, 2025-04-06 3606, 2026-10-09 40, 2026-10-11 146, 2026-10-12 209, 2026-11-15 27447, 2026-12-13 1164

## 2. Ungraded / void reasons by app
| app | dnp | game_not_found | graded | no_boxscore | no_stat | push |
|---|---|---|---|---|---|---|
| betr | 22721 | 1552 | 656462 | 1191 | 530 | 2452 |
| fliff | 2438 | 0 | 79820 | 0 | 0 | 0 |
| fliff_sb | 3468 | 0 | 110342 | 336 | 8206 | 0 |
| pick6 | 4529 | 471 | 311164 | 201 | 0 | 0 |
| prizepicks | 52761 | 2138 | 1566902 | 2818 | 3312 | 12707 |
| sleeper | 6050 | 0 | 205307 | 1333 | 4 | 91 |
| underdog | 26956 | 720 | 763775 | 2847 | 1234 | 168 |

## 3. Rows and coverage, app x season x line_type (shares)
| app | season | line_type | n | captured | table_const | price_derived | modelled | default | missing | p_mkt | pid | spread | hr10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| betr | 2025-26 | alternate | 310207 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.594 | 1.000 | 1.000 | 1.000 |
| betr | 2025-26 | regular | 129647 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.849 | 1.000 | 1.000 | 1.000 |
| betr | 2026-27 | alternate | 162254 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.298 | 1.000 | 0.992 | 0.997 |
| betr | 2026-27 | regular | 82800 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.493 | 1.000 | 0.992 | 1.000 |
| fliff | 2026-27 | regular | 82258 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.886 | 1.000 | 0.997 | 1.000 |
| fliff_sb | 2026-27 | regular | 122352 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.666 | 1.000 | 0.992 | 0.929 |
| pick6 | 2024-25 | alternate | 361 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.607 | 1.000 | 1.000 | 1.000 |
| pick6 | 2024-25 | higher_payout | 601 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.371 | 1.000 | 1.000 | 1.000 |
| pick6 | 2024-25 | lower_payout | 157 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.930 | 1.000 | 1.000 | 1.000 |
| pick6 | 2024-25 | regular | 2552 | 0.000 | 0.000 | 0.000 | 0.000 | 0.615 | 0.385 | 0.999 | 1.000 | 1.000 | 1.000 |
| pick6 | 2025-26 | alternate | 10686 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.990 | 1.000 | 1.000 | 1.000 |
| pick6 | 2025-26 | higher_payout | 156176 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.319 | 1.000 | 1.000 | 1.000 |
| pick6 | 2025-26 | lower_payout | 54094 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.754 | 1.000 | 1.000 | 1.000 |
| pick6 | 2025-26 | regular | 91738 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.993 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2024-25 | demon | 115356 | 0.000 | 0.000 | 0.000 | 0.934 | 0.000 | 0.066 | 0.337 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2024-25 | goblin | 72531 | 0.000 | 0.000 | 0.000 | 0.946 | 0.000 | 0.054 | 0.521 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2024-25 | regular | 176886 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.679 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2025-26 | demon | 346096 | 0.000 | 0.000 | 0.000 | 0.945 | 0.000 | 0.055 | 0.474 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2025-26 | goblin | 241132 | 0.000 | 0.000 | 0.000 | 0.953 | 0.000 | 0.047 | 0.721 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2025-26 | regular | 216788 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.704 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2026-27 | alternate | 496 | 0.000 | 0.000 | 0.000 | 0.054 | 0.000 | 0.946 | 0.236 | 0.996 | 0.992 | 0.994 |
| prizepicks | 2026-27 | demon | 206902 | 0.062 | 0.000 | 0.000 | 0.728 | 0.000 | 0.210 | 0.263 | 1.000 | 0.991 | 0.992 |
| prizepicks | 2026-27 | goblin | 135202 | 0.063 | 0.000 | 0.000 | 0.803 | 0.000 | 0.134 | 0.440 | 1.000 | 0.991 | 0.993 |
| prizepicks | 2026-27 | promo | 4 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 |
| prizepicks | 2026-27 | regular | 129245 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.390 | 0.932 | 0.925 | 0.920 |
| sleeper | 2026-27 | alternate | 95749 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.215 | 1.000 | 0.993 | 0.999 |
| sleeper | 2026-27 | promo | 91 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.714 | 1.000 | 0.967 | 1.000 |
| sleeper | 2026-27 | regular | 116945 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.699 | 1.000 | 0.986 | 0.998 |
| underdog | 2024-25 | higher_payout | 65378 | 0.008 | 0.000 | 0.992 | 0.000 | 0.000 | 0.000 | 0.947 | 1.000 | 1.000 | 1.000 |
| underdog | 2024-25 | lower_payout | 65308 | 0.008 | 0.000 | 0.992 | 0.000 | 0.000 | 0.000 | 0.947 | 1.000 | 1.000 | 1.000 |
| underdog | 2024-25 | regular | 130717 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.936 | 1.000 | 1.000 | 1.000 |
| underdog | 2025-26 | higher_payout | 61335 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.943 | 1.000 | 1.000 | 1.000 |
| underdog | 2025-26 | lower_payout | 61586 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.944 | 1.000 | 1.000 | 1.000 |
| underdog | 2025-26 | regular | 102963 | 0.007 | 0.000 | 0.000 | 0.000 | 0.993 | 0.000 | 0.947 | 1.000 | 1.000 | 1.000 |
| underdog | 2026-27 | higher_payout | 142452 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.195 | 1.000 | 0.994 | 0.996 |
| underdog | 2026-27 | lower_payout | 143783 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.420 | 1.000 | 0.993 | 0.996 |
| underdog | 2026-27 | regular | 22178 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.453 | 1.000 | 0.930 | 0.967 |

## 4. Flat single-leg ROI, app x line_type x season
Payout = factor x 1.7857 (PrizePicks, Underdog, Pick6, Betr) or the multiplier / decimal price itself (Sleeper, Fliff, Fliff sportsbook). roi_quoted uses captured, table-constant and price-derived multipliers; default and modelled rows are shown apart. Void, push, ungraded and hidden rows excluded.
| app | line_type | season | n | graded | hit | breakeven | roi_quoted | n_quoted | roi_default | n_default | roi_model | n_model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| betr | alternate | 2025-26 | 310207 | 298263 | 0.410 |  |  | 0 |  | 0 |  | 0 |
| betr | alternate | 2026-27 | 162254 | 156747 | 0.367 |  |  | 0 |  | 0 |  | 0 |
| betr | regular | 2025-26 | 129647 | 123227 | 0.496 |  |  | 0 |  | 0 |  | 0 |
| betr | regular | 2026-27 | 82800 | 78225 | 0.486 |  |  | 0 |  | 0 |  | 0 |
| fliff | regular | 2026-27 | 82258 | 79820 | 0.500 | 0.549 | -0.091 | 79820 |  | 0 |  | 0 |
| fliff_sb | regular | 2026-27 | 122352 | 110342 | 0.500 | 0.544 | -0.095 | 110342 |  | 0 |  | 0 |
| pick6 | alternate | 2024-25 | 361 | 360 | 0.261 |  |  | 0 |  | 0 |  | 0 |
| pick6 | alternate | 2025-26 | 10686 | 10523 | 0.500 |  |  | 0 |  | 0 |  | 0 |
| pick6 | higher_payout | 2024-25 | 601 | 597 | 0.147 | 0.232 | -0.202 | 597 |  | 0 |  | 0 |
| pick6 | higher_payout | 2025-26 | 156176 | 153546 | 0.157 | 0.216 | -0.304 | 153546 |  | 0 |  | 0 |
| pick6 | lower_payout | 2024-25 | 157 | 157 | 0.567 | 0.749 | -0.246 | 157 |  | 0 |  | 0 |
| pick6 | lower_payout | 2025-26 | 54094 | 53192 | 0.653 | 0.803 | -0.187 | 53192 |  | 0 |  | 0 |
| pick6 | regular | 2024-25 | 2552 | 2542 | 0.500 | 0.560 |  | 0 | -0.109 | 1569 |  | 0 |
| pick6 | regular | 2025-26 | 91738 | 90247 | 0.495 | 0.560 |  | 0 | -0.116 | 90247 |  | 0 |
| prizepicks | alternate | 2026-27 | 496 | 479 | 0.549 | 0.721 |  | 0 |  | 0 | -0.038 | 24 |
| prizepicks | demon | 2024-25 | 115356 | 111855 | 0.231 | 0.309 |  | 0 |  | 0 | -0.259 | 104487 |
| prizepicks | demon | 2025-26 | 346096 | 332725 | 0.244 | 0.329 |  | 0 |  | 0 | -0.271 | 314300 |
| prizepicks | demon | 2026-27 | 206902 | 199025 | 0.230 | 0.316 | -0.346 | 12518 |  | 0 | -0.362 | 145231 |
| prizepicks | goblin | 2024-25 | 72531 | 70322 | 0.669 | 0.797 |  | 0 |  | 0 | -0.159 | 66507 |
| prizepicks | goblin | 2025-26 | 241132 | 232412 | 0.658 | 0.770 |  | 0 |  | 0 | -0.147 | 221412 |
| prizepicks | goblin | 2026-27 | 135202 | 130335 | 0.652 | 0.762 | -0.079 | 8284 |  | 0 | -0.142 | 104713 |
| prizepicks | promo | 2026-27 | 4 | 4 | 1.000 |  |  | 0 |  | 0 |  | 0 |
| prizepicks | regular | 2024-25 | 176886 | 166212 | 0.500 | 0.560 | -0.107 | 166212 |  | 0 |  | 0 |
| prizepicks | regular | 2025-26 | 216788 | 203806 | 0.500 | 0.560 | -0.107 | 203806 |  | 0 |  | 0 |
| prizepicks | regular | 2026-27 | 129245 | 119727 | 0.499 | 0.560 | -0.109 | 119727 |  | 0 |  | 0 |
| sleeper | alternate | 2026-27 | 95749 | 92700 | 0.341 | 0.436 | -0.329 | 92700 |  | 0 |  | 0 |
| sleeper | promo | 2026-27 | 91 | 83 | 0.482 | 0.544 | -0.102 | 83 |  | 0 |  | 0 |
| sleeper | regular | 2026-27 | 116945 | 112524 | 0.494 | 0.557 | -0.118 | 112524 |  | 0 |  | 0 |
| underdog | higher_payout | 2024-25 | 65378 | 63162 | 0.439 | 0.505 | -0.131 | 63162 |  | 0 |  | 0 |
| underdog | higher_payout | 2025-26 | 61335 | 58878 | 0.441 | 0.529 | -0.167 | 58878 |  | 0 |  | 0 |
| underdog | higher_payout | 2026-27 | 142452 | 52361 | 0.276 | 0.355 | -0.256 | 52361 |  | 0 |  | 0 |
| underdog | lower_payout | 2024-25 | 65308 | 63097 | 0.561 | 0.632 | -0.113 | 63097 |  | 0 |  | 0 |
| underdog | lower_payout | 2025-26 | 61586 | 59135 | 0.558 | 0.668 | -0.164 | 59135 |  | 0 |  | 0 |
| underdog | lower_payout | 2026-27 | 143783 | 72133 | 0.583 | 0.698 | -0.168 | 72133 |  | 0 |  | 0 |
| underdog | regular | 2024-25 | 130717 | 125795 | 0.500 | 0.560 |  | 0 | -0.107 | 125795 |  | 0 |
| underdog | regular | 2025-26 | 102963 | 98702 | 0.500 | 0.560 | -0.115 | 712 | -0.107 | 97990 |  | 0 |
| underdog | regular | 2026-27 | 22178 | 18671 | 0.498 | 0.560 | -0.111 | 18671 |  | 0 |  | 0 |

Cells (n>=200) OUTSIDE the -8% .. -28% band:
| app | line_type | season | basis | n | roi |
|---|---|---|---|---|---|
| pick6 | higher_payout | 2025-26 | roi_quoted | 153546 | -0.304 |
| prizepicks | demon | 2026-27 | roi_quoted | 12518 | -0.346 |
| prizepicks | demon | 2026-27 | roi_model | 145231 | -0.362 |
| prizepicks | goblin | 2026-27 | roi_quoted | 8284 | -0.079 |
| sleeper | alternate | 2026-27 | roi_quoted | 92700 | -0.329 |

### PrizePicks modelled factor against the captured quote (same leg)
| line_type | side | n | captured | model | bias | mae |
|---|---|---|---|---|---|---|
| demon | O | 11210 | 3.221 | 3.066 | 0.155 | 0.385 |
| demon | U | 550 | 1.221 | 1.181 | 0.040 | 0.085 |
| goblin | O | 7393 | 0.777 | 0.742 | 0.035 | 0.038 |
| goblin | U | 480 | 0.891 | 0.830 | 0.061 | 0.063 |

Legs hidden as not offered (playable = false): {'underdog': 157124}

## 5. Regular lines hit rate by side
| app | season | side | n | hit |
|---|---|---|---|---|
| betr | 2025-26 | O | 65545 | 0.477 |
| betr | 2025-26 | U | 57682 | 0.518 |
| betr | 2026-27 | O | 45990 | 0.466 |
| betr | 2026-27 | U | 32235 | 0.516 |
| fliff | 2026-27 | O | 39910 | 0.483 |
| fliff | 2026-27 | U | 39910 | 0.517 |
| fliff_sb | 2026-27 | O | 55171 | 0.452 |
| fliff_sb | 2026-27 | U | 55171 | 0.548 |
| pick6 | 2024-25 | O | 1281 | 0.453 |
| pick6 | 2024-25 | U | 1261 | 0.547 |
| pick6 | 2025-26 | O | 48982 | 0.479 |
| pick6 | 2025-26 | U | 41265 | 0.515 |
| prizepicks | 2024-25 | O | 83127 | 0.488 |
| prizepicks | 2024-25 | U | 83085 | 0.512 |
| prizepicks | 2025-26 | O | 101927 | 0.484 |
| prizepicks | 2025-26 | U | 101879 | 0.516 |
| prizepicks | 2026-27 | O | 64697 | 0.484 |
| prizepicks | 2026-27 | U | 55030 | 0.516 |
| sleeper | 2026-27 | O | 57151 | 0.470 |
| sleeper | 2026-27 | U | 55373 | 0.519 |
| underdog | 2024-25 | O | 62905 | 0.486 |
| underdog | 2024-25 | U | 62890 | 0.514 |
| underdog | 2025-26 | O | 49571 | 0.482 |
| underdog | 2025-26 | U | 49131 | 0.518 |
| underdog | 2026-27 | O | 9682 | 0.480 |
| underdog | 2026-27 | U | 8989 | 0.518 |

## 6. Market probability calibration (all legs with p_mkt)
| bin | n | mean_p | hit |
|---|---|---|---|
| 0.000 | 1807 | 0.078 | 0.071 |
| 0.100 | 56129 | 0.166 | 0.146 |
| 0.200 | 106900 | 0.253 | 0.232 |
| 0.300 | 190720 | 0.351 | 0.332 |
| 0.400 | 705736 | 0.472 | 0.469 |
| 0.500 | 773709 | 0.530 | 0.530 |
| 0.600 | 210125 | 0.645 | 0.637 |
| 0.700 | 88203 | 0.746 | 0.742 |
| 0.800 | 17983 | 0.815 | 0.814 |

Mean books behind p_mkt: 3.41; share with a single book: 0.322

## 7. As-of audit (random 20,000 legs, recomputed from the logs)
| definition | legs | hr10 equals table | mean10 equals table |
|---|---|---|---|
| strictly before game_date (the build rule) | 20000 | 1.000 | 1.000 |
| including game_date (would be a leak) | 20000 | 0.598 | 0.124 |

Legs in the sample whose player played that day (where the two definitions can differ): 19,339.

## 8. Hand-checked legs against the raw snapshot and the game log
48 legs checked; 48 OK. Selection is by hash (not by outcome).

| date | app | player | prop | line | side | line_type | mult | mult_src | raw_mult | raw_price | snap_utc | mins_to_tip | log_stat | won | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025-10-30 | prizepicks | devinvassell | stocks | 1.500 | U | regular | 1.000 | table_constant |  | -137.000 | 21:40:39 | 169.300 | 1.000 | 1 | OK |
| 2026-05-04 | prizepicks | devinvassell | reb_ast | 9.500 | O | demon |  | modelled |  | 100.000 | 21:40:37 | 239.400 | 8.000 | 0 | OK |
| 2026-03-09 | prizepicks | camspencer | assists | 8.500 | O | demon |  | modelled |  | 100.000 | 21:40:37 | 119.400 | 8.000 | 0 | OK |
| 2026-04-10 | betr | jabarismith | assists | 2.500 | O | alternate |  | missing |  | -137.000 | 21:40:38 | 239.400 | 2.000 | 0 | OK |
| 2026-06-03 | pick6 | lukekornet | pts_reb | 4.500 | O | lower_payout | 0.800 | captured | 0.800 | -137.000 | 21:40:36 | 169.400 | 1.000 | 0 | OK |
| 2026-04-07 | pick6 | rudygobert | rebounds | 16.500 | O | higher_payout | 3.600 | captured | 3.600 | -137.000 | 21:40:38 | 89.400 | 12.000 | 0 | OK |
| 2026-03-10 | pick6 | cjmccollum | rebounds | 2.500 | O | lower_payout | 0.700 | captured | 0.700 | -137.000 | 21:40:38 | 119.400 | 9.000 | 1 | OK |
| 2025-12-18 | prizepicks | ajgreen | assists | 3.500 | O | demon |  | modelled |  | 100.000 | 22:40:38 | 149.400 | 1.000 | 0 | OK |
| 2026-05-18 | pick6 | ajaymitchell | reb_ast | 11.500 | O | higher_payout | 5.700 | captured | 5.700 | -137.000 | 21:40:37 | 179.400 | 9.000 | 0 | OK |
| 2025-11-02 | underdog | egordemin | threes_made | 1.500 | O | higher_payout | 1.080 | captured | 1.080 | -115.000 | 18:25:38 | 274.400 | 1.000 | 0 | OK |
| 2026-02-20 | underdog | zionwilliamson | pts_reb | 30.500 | O | regular | 1.000 | default | 1.000 | -137.000 | 22:40:38 | 149.400 | 34.000 | 1 | OK |
| 2026-10-25 | sleeper | rudygobert | stocks | 1.500 | U | regular | 2.280 | captured | 2.280 |  | 20:17:40 | 162.300 | 1.000 | 1 | OK |
| 2026-04-19 | betr | tyresemaxey | pts_ast | 32.500 | O | regular |  | missing |  | -137.000 | 15:05:38 | 124.400 | 29.000 | 0 | OK |
| 2026-11-06 | underdog | rudygobert | blocks | 2.500 | U | lower_payout | 0.570 | captured | 0.570 | -714.000 | 21:20:30 | 219.500 | 1.000 | 1 | OK |
| 2025-04-11 | prizepicks | jalenduren | rebounds | 13.500 | O | demon |  | modelled |  | 100.000 | 21:40:39 | 89.300 | 16.000 | 1 | OK |
| 2026-12-12 | prizepicks | giannisantetokounmpo | pts_reb | 44.500 | O | demon |  | modelled |  | 100.000 | 21:22:07 | 247.900 | 40.000 | 0 | OK |
| 2026-10-28 | prizepicks | scottiebarnes | rebounds | 8.500 | O | demon |  | modelled |  | 100.000 | 20:18:57 | 191.000 | 6.000 | 0 | OK |
| 2026-10-26 | underdog | neemiasqueta | rebounds | 7.500 | U | lower_payout | 0.870 | captured | 0.870 | -137.000 | 20:19:27 | 190.600 | 5.000 | 1 | OK |
| 2026-11-02 | underdog | cadecunningham | assists | 7.500 | U | higher_payout | 1.050 | captured | 1.050 | 109.000 | 21:23:50 | 186.200 | 7.000 | 1 | OK |
| 2026-12-05 | fliff | kevinhuerter | steals | 0.500 | O | regular | 1.850 | captured | 1.850 |  | 22:01:23 | 148.600 | 1.000 | 1 | OK |
| 2024-12-05 | underdog | alexsarr | assists | 1.500 | O | lower_payout | 0.791 | price_derived |  | -272.000 | 22:40:38 | 89.400 | 0.000 | 0 | OK |
| 2026-11-10 | prizepicks | khamanmaluach | points | 7.500 | U | goblin |  | modelled |  | 100.000 | 21:19:41 | 280.300 | 11.000 | 0 | OK |
| 2025-02-23 | prizepicks | garytrent | pts_reb | 9.500 | O | goblin |  | missing |  | -137.000 | 22:40:37 | 29.400 | 20.000 | 1 | OK |
| 2026-05-25 | betr | donovanmitchell | rebounds | 5.500 | O | alternate |  | missing |  | -137.000 | 21:40:37 | 149.400 | 4.000 | 0 | OK |
| 2026-12-10 | betr | christianbraun | points | 12.500 | O | regular |  | missing |  |  | 21:34:05 | 325.900 | 10.000 | 0 | OK |
| 2026-03-17 | betr | collingillespie | reb_ast | 8.500 | U | regular |  | missing |  | -137.000 | 21:40:38 | 149.400 | 11.000 | 0 | OK |
| 2026-04-20 | underdog | karlanthonytowns | turnovers | 2.500 | U | regular | 1.000 | default | 1.000 | -137.000 | 21:40:38 | 149.400 | 3.000 | 0 | OK |
| 2025-02-21 | prizepicks | mikeconley | pts_ast | 13.500 | O | regular | 1.000 | table_constant |  | -137.000 | 22:40:38 | 239.400 | 10.000 | 0 | OK |
| 2026-11-27 | underdog | onyekaokongwu | pra | 19.500 | O | lower_payout | 0.670 | captured | 0.670 | -303.000 | 21:20:54 | 219.100 | 15.000 | 0 | OK |
| 2024-10-30 | underdog | jamorant | points | 19.500 | O | regular | 1.000 | default |  | -137.000 | 21:40:39 | 149.300 | 14.000 | 0 | OK |
| 2025-04-27 | underdog | coryjoseph | assists | 1.500 | U | higher_payout | 1.231 | price_derived |  | 113.000 | 15:00:37 | 484.400 | 6.000 | 0 | OK |
| 2026-12-12 | betr | cedriccoward | pts_reb | 28.500 | O | alternate |  | missing |  |  | 21:32:37 | 27.400 | 36.000 | 1 | OK |
| 2026-11-27 | betr | lukadoncic | assists | 9.500 | O | alternate |  | missing |  |  | 21:49:08 | 280.900 | 8.000 | 0 | OK |
| 2026-10-23 | sleeper | dennisschroder | threes_made | 0.500 | O | alternate | 1.340 | captured | 1.340 |  | 19:32:41 | 207.300 | 0.000 | 0 | OK |
| 2026-11-11 | sleeper | meleekthomas | rebounds | 5.500 | O | alternate | 6.180 | captured | 6.180 |  | 21:18:40 | 161.300 | 4.000 | 0 | OK |
| 2026-12-20 | betr | ousmanedieng | threes_made | 0.500 | O | alternate |  | missing |  |  | 19:48:38 | 311.400 | 1.000 | 1 | OK |
| 2026-10-22 | sleeper | jaylenbrown | points | 19.500 | O | alternate | 1.550 | captured | 1.550 |  | 20:18:57 | 161.100 | 21.000 | 1 | OK |
| 2026-10-21 | fliff_sb | pjwashington | reb_ast | 7.500 | O | regular | 1.800 | captured |  | -125.000 | 20:18:36 | 251.400 | 6.000 | 0 | OK |
| 2026-11-02 | fliff_sb | jrueholiday | points | 12.500 | U | regular | 1.800 | captured |  | -125.000 | 21:19:55 | 280.100 | 17.000 | 0 | OK |
| 2026-12-01 | fliff_sb | scoothenderson | points | 13.500 | O | regular | 1.909 | captured |  | -110.000 | 21:21:30 | 398.500 | 11.000 | 0 | OK |
| 2026-12-18 | fliff | gogabitadze | points | 9.500 | U | regular | 1.950 | captured | 1.950 |  | 21:30:45 | 179.200 | 11.000 | 0 | OK |
| 2026-12-04 | fliff | nickeilalexanderwalker | stocks | 1.500 | O | regular | 2.150 | captured | 2.150 |  | 21:29:21 | 150.600 | 1.000 | 0 | OK |
| 2026-12-02 | fliff_sb | derikqueen | threes_made | 0.500 | O | regular | 2.400 | captured |  | 140.000 | 21:18:40 | 221.300 | 0.000 | 0 | OK |
| 2026-11-04 | fliff | immanuelquickley | points | 16.500 | U | regular | 1.900 | captured | 1.900 |  | 21:37:58 | 262.000 | 13.000 | 1 | OK |
| 2025-06-22 | pick6 | chetholmgren | pts_ast | 19.500 | O | higher_payout | 1.300 | captured | 1.300 | -137.000 | 21:40:37 | 139.400 | 18.000 | 0 | OK |
| 2025-05-27 | pick6 | pascalsiakam | pra | 29.500 | U | regular |  | missing |  | -137.000 | 21:40:37 | 139.400 | 37.000 | 0 | OK |
| 2025-06-16 | pick6 | chetholmgren | pts_reb | 19.500 | O | lower_payout | 0.600 | captured | 0.600 | -137.000 | 21:40:37 | 174.400 | 20.000 | 1 | OK |
| 2025-06-19 | pick6 | jalenwilliams | pra | 33.500 | O | regular | 1.000 | default | 1.000 | -137.000 | 21:40:37 | 174.400 | 20.000 | 0 | OK |

## 9. Reconciliation with nba_research.legs_graded_live, 2026-12-17 .. 2026-12-21
| app | _merge | legs |
|---|---|---|
| fliff | both | 8622 |
| fliff | only x2 | 148 |
| fliff | only live | 224 |
| prizepicks | both | 28119 |
| prizepicks | only x2 | 14029 |
| prizepicks | only live | 20 |
| sleeper | both | 14946 |
| sleeper | only x2 | 5663 |
| underdog | both | 10097 |
| underdog | only x2 | 18708 |

| app | both | both graded | won differs | x2 only graded | live only graded | stat differs | mult compared | mult differs >0.02 | line_type differs |
|---|---|---|---|---|---|---|---|---|---|
| fliff | 8622 | 8424 | 0 | 0 | 0 | 0 | 8622 | 2195 | 0 |
| prizepicks | 28119 | 27411 | 0 | 0 | 0 | 0 | 26094 | 854 | 3620 |
| sleeper | 14946 | 14602 | 0 | 0 | 0 | 0 | 14946 | 4 | 6101 |
| underdog | 10097 | 9796 | 0 | 0 | 0 | 0 | 10097 | 59 | 0 |

Line type pairs that differ (x2 -> live):
| app | line_type | line_type_live | mult_src | legs |
|---|---|---|---|---|
| prizepicks | alternate | goblin | missing | 2 |
| prizepicks | alternate | goblin | modelled | 2 |
| prizepicks | demon | goblin | missing | 182 |
| prizepicks | demon | goblin | modelled | 1740 |
| prizepicks | demon | regular | captured | 2 |
| prizepicks | demon | regular | missing | 7 |
| prizepicks | demon | regular | modelled | 8 |
| prizepicks | goblin | demon | missing | 147 |
| prizepicks | goblin | demon | modelled | 1404 |
| prizepicks | goblin | regular | missing | 2 |
| prizepicks | regular | demon | table_constant | 80 |
| prizepicks | regular | goblin | table_constant | 44 |
| sleeper | alternate | regular | captured | 6093 |
| sleeper | promo | regular | captured | 8 |

Multiplier differences by source (x2 decimal - live):
| app | mult_src | n | mean | share_over_002 |
|---|---|---|---|---|
| fliff | captured | 8622 | -0.009 | 0.255 |
| prizepicks | captured | 956 | 0.005 | 0.893 |
| prizepicks | modelled | 19069 | 0.000 | 0.000 |
| prizepicks | table_constant | 6069 | 0.000 | 0.000 |
| sleeper | captured | 14946 | -0.000 | 0.000 |
| underdog | captured | 10097 | -0.000 | 0.006 |

Rows only in live, by class:
| app | class | legs |
|---|---|---|
| fliff | Fliff SPORTSBOOK line (x2 app fliff_sb), not on the pick'em board | 224 |
| prizepicks | only in another snapshot (close,morning) | 17 |
| prizepicks | only in another snapshot (close,morning,routine) | 3 |

Rows only in x2 (apps the live table holds), by class:
| app | class | legs |
|---|---|---|
| fliff | live scores one other line for this player-prop-side | 70 |
| fliff | player not scored by the live board | 36 |
| fliff | player-prop not scored by the live board | 42 |
| prizepicks | live scores one other line for this player-prop-side | 58 |
| prizepicks | live scores other rungs, not this one | 4505 |
| prizepicks | player not scored by the live board | 1 |
| prizepicks | player-prop not scored by the live board | 1682 |
| prizepicks | prop not on the live graded board | 7662 |
| prizepicks | side not scored by the live board | 121 |
| sleeper | live scores one other line for this player-prop-side | 30 |
| sleeper | live scores other rungs, not this one | 934 |
| sleeper | prop not on the live graded board | 4696 |
| sleeper | side not scored by the live board | 3 |
| underdog | hidden by ud_line_flags (playable = false in x2) | 15853 |
| underdog | live scores one other line for this player-prop-side | 152 |
| underdog | live scores other rungs, not this one | 159 |
| underdog | player not scored by the live board | 132 |
| underdog | player-prop not scored by the live board | 160 |
| underdog | prop not on the live graded board | 2251 |
| underdog | side not scored by the live board | 1 |

Capture times, live board_built_at vs x2 snapshot_ts (UTC):
| game_date | min_live | max_live | min_x2 | max_x2 |
|---|---|---|---|---|
| 2026-12-17 | 2026-12-17 22:21:25.538228+00:00 | 2026-12-17 22:21:30.074779+00:00 | 2026-12-17 21:18:17+00:00 | 2026-12-17 21:48:24+00:00 |
| 2026-12-18 | 2026-12-18 21:25:43.329943+00:00 | 2026-12-18 21:41:44.042995+00:00 | 2026-12-18 21:17:57+00:00 | 2026-12-18 21:31:18+00:00 |
| 2026-12-19 | 2026-12-19 21:23:27.740802+00:00 | 2026-12-19 21:33:04.355420+00:00 | 2026-12-19 21:19:30+00:00 | 2026-12-19 21:26:24+00:00 |
| 2026-12-20 | 2026-12-20 19:41:43.362116+00:00 | 2026-12-20 19:58:26.962810+00:00 | 2026-12-20 19:34:12+00:00 | 2026-12-20 19:48:38+00:00 |
| 2026-12-21 | 2026-12-21 21:26:34.742402+00:00 | 2026-12-21 21:45:29.241023+00:00 | 2026-12-21 21:17:59+00:00 | 2026-12-21 21:32:17+00:00 |

## 10. Rows and ROI by month, app x season x month x line_type
| app | season | month | line_type | n | captured | p_mkt | hit | roi |
|---|---|---|---|---|---|---|---|---|
| betr | 2025-26 | 2025-11 | alternate | 18337 | 0.000 | 0.575 | 0.410 |  |
| betr | 2025-26 | 2025-11 | regular | 6786 | 0.000 | 0.874 | 0.496 |  |
| betr | 2025-26 | 2025-12 | alternate | 62287 | 0.000 | 0.604 | 0.411 |  |
| betr | 2025-26 | 2025-12 | regular | 24303 | 0.000 | 0.881 | 0.494 |  |
| betr | 2025-26 | 2026-01 | alternate | 64424 | 0.000 | 0.562 | 0.408 |  |
| betr | 2025-26 | 2026-01 | regular | 28032 | 0.000 | 0.867 | 0.497 |  |
| betr | 2025-26 | 2026-02 | alternate | 46719 | 0.000 | 0.618 | 0.406 |  |
| betr | 2025-26 | 2026-02 | regular | 20712 | 0.000 | 0.846 | 0.497 |  |
| betr | 2025-26 | 2026-03 | alternate | 67208 | 0.000 | 0.575 | 0.413 |  |
| betr | 2025-26 | 2026-03 | regular | 28004 | 0.000 | 0.835 | 0.497 |  |
| betr | 2025-26 | 2026-04 | alternate | 35779 | 0.000 | 0.603 | 0.406 |  |
| betr | 2025-26 | 2026-04 | regular | 15214 | 0.000 | 0.786 | 0.497 |  |
| betr | 2025-26 | 2026-05 | alternate | 13547 | 0.000 | 0.708 | 0.413 |  |
| betr | 2025-26 | 2026-05 | regular | 5823 | 0.000 | 0.845 | 0.498 |  |
| betr | 2025-26 | 2026-06 | alternate | 1906 | 0.000 | 0.715 | 0.416 |  |
| betr | 2025-26 | 2026-06 | regular | 773 | 0.000 | 0.873 | 0.493 |  |
| betr | 2026-27 | 2026-10 | alternate | 14442 | 0.000 | 0.259 | 0.346 |  |
| betr | 2026-27 | 2026-10 | regular | 7421 | 0.000 | 0.506 | 0.481 |  |
| betr | 2026-27 | 2026-11 | alternate | 89365 | 0.000 | 0.318 | 0.365 |  |
| betr | 2026-27 | 2026-11 | regular | 46439 | 0.000 | 0.494 | 0.487 |  |
| betr | 2026-27 | 2026-12 | alternate | 58447 | 0.000 | 0.277 | 0.377 |  |
| betr | 2026-27 | 2026-12 | regular | 28940 | 0.000 | 0.488 | 0.488 |  |
| fliff | 2026-27 | 2026-10 | regular | 9134 | 1.000 | 0.889 | 0.500 | -0.092 |
| fliff | 2026-27 | 2026-11 | regular | 43666 | 1.000 | 0.923 | 0.500 | -0.091 |
| fliff | 2026-27 | 2026-12 | regular | 29458 | 1.000 | 0.831 | 0.500 | -0.090 |
| fliff_sb | 2026-27 | 2026-10 | regular | 23502 | 1.000 | 0.692 | 0.500 | -0.088 |
| fliff_sb | 2026-27 | 2026-11 | regular | 58248 | 1.000 | 0.689 | 0.500 | -0.098 |
| fliff_sb | 2026-27 | 2026-12 | regular | 40602 | 1.000 | 0.619 | 0.500 | -0.096 |
| pick6 | 2024-25 | 2025-05 | alternate | 361 | 0.000 | 0.607 | 0.261 |  |
| pick6 | 2024-25 | 2025-05 | regular | 983 | 0.000 | 0.998 | 0.501 |  |
| pick6 | 2024-25 | 2025-06 | higher_payout | 601 | 1.000 | 0.371 | 0.147 | -0.202 |
| pick6 | 2024-25 | 2025-06 | lower_payout | 157 | 1.000 | 0.930 | 0.567 | -0.246 |
| pick6 | 2024-25 | 2025-06 | regular | 1569 | 0.000 | 0.999 | 0.499 | -0.109 |
| pick6 | 2025-26 | 2025-10 | alternate | 1427 | 0.000 | 0.991 | 0.502 |  |
| pick6 | 2025-26 | 2025-10 | higher_payout | 2459 | 1.000 | 0.464 | 0.192 | -0.233 |
| pick6 | 2025-26 | 2025-10 | lower_payout | 459 | 1.000 | 0.939 | 0.677 | -0.120 |
| pick6 | 2025-26 | 2025-10 | regular | 4213 | 0.000 | 0.996 | 0.499 | -0.109 |
| pick6 | 2025-26 | 2025-11 | alternate | 3517 | 0.000 | 0.979 | 0.500 |  |
| pick6 | 2025-26 | 2025-11 | higher_payout | 8468 | 1.000 | 0.420 | 0.182 | -0.293 |
| pick6 | 2025-26 | 2025-11 | lower_payout | 1512 | 1.000 | 0.911 | 0.644 | -0.139 |
| pick6 | 2025-26 | 2025-11 | regular | 13604 | 0.000 | 0.998 | 0.499 | -0.109 |
| pick6 | 2025-26 | 2025-12 | alternate | 1916 | 0.000 | 0.993 | 0.498 |  |
| pick6 | 2025-26 | 2025-12 | higher_payout | 7794 | 1.000 | 0.410 | 0.186 | -0.281 |
| pick6 | 2025-26 | 2025-12 | lower_payout | 1591 | 1.000 | 0.886 | 0.620 | -0.171 |
| pick6 | 2025-26 | 2025-12 | regular | 13693 | 0.000 | 0.998 | 0.498 | -0.112 |
| pick6 | 2025-26 | 2026-01 | alternate | 2696 | 0.000 | 0.997 | 0.498 |  |
| pick6 | 2025-26 | 2026-01 | higher_payout | 9595 | 1.000 | 0.362 | 0.181 | -0.292 |
| pick6 | 2025-26 | 2026-01 | lower_payout | 1813 | 1.000 | 0.852 | 0.589 | -0.213 |
| pick6 | 2025-26 | 2026-01 | regular | 13756 | 0.000 | 0.996 | 0.496 | -0.114 |
| pick6 | 2025-26 | 2026-02 | alternate | 1130 | 0.000 | 0.998 | 0.501 |  |
| pick6 | 2025-26 | 2026-02 | higher_payout | 15419 | 1.000 | 0.350 | 0.163 | -0.213 |
| pick6 | 2025-26 | 2026-02 | lower_payout | 4259 | 1.000 | 0.760 | 0.652 | -0.181 |
| pick6 | 2025-26 | 2026-02 | regular | 8796 | 0.000 | 0.997 | 0.496 | -0.114 |
| pick6 | 2025-26 | 2026-03 | higher_payout | 56468 | 1.000 | 0.311 | 0.157 | -0.318 |
| pick6 | 2025-26 | 2026-03 | lower_payout | 22964 | 1.000 | 0.732 | 0.670 | -0.180 |
| pick6 | 2025-26 | 2026-03 | regular | 21397 | 0.000 | 0.999 | 0.495 | -0.117 |
| pick6 | 2025-26 | 2026-04 | higher_payout | 37461 | 1.000 | 0.270 | 0.146 | -0.306 |
| pick6 | 2025-26 | 2026-04 | lower_payout | 14927 | 1.000 | 0.689 | 0.648 | -0.197 |
| pick6 | 2025-26 | 2026-04 | regular | 11498 | 0.000 | 0.967 | 0.491 | -0.123 |
| pick6 | 2025-26 | 2026-05 | higher_payout | 16070 | 1.000 | 0.291 | 0.134 | -0.337 |
| pick6 | 2025-26 | 2026-05 | lower_payout | 5774 | 1.000 | 0.871 | 0.634 | -0.206 |
| pick6 | 2025-26 | 2026-05 | regular | 4054 | 0.000 | 0.988 | 0.478 | -0.146 |
| pick6 | 2025-26 | 2026-06 | higher_payout | 2442 | 1.000 | 0.307 | 0.126 | -0.526 |
| pick6 | 2025-26 | 2026-06 | lower_payout | 795 | 1.000 | 0.859 | 0.647 | -0.207 |
| pick6 | 2025-26 | 2026-06 | regular | 727 | 0.000 | 0.981 | 0.491 | -0.123 |
| prizepicks | 2024-25 | 2024-10 | demon | 2471 | 0.000 | 0.645 | 0.285 | -0.210 |
| prizepicks | 2024-25 | 2024-10 | goblin | 2155 | 0.000 | 0.691 | 0.692 | -0.160 |
| prizepicks | 2024-25 | 2024-10 | regular | 8592 | 0.000 | 0.683 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2024-11 | demon | 7503 | 0.000 | 0.653 | 0.284 | -0.196 |
| prizepicks | 2024-25 | 2024-11 | goblin | 6190 | 0.000 | 0.741 | 0.684 | -0.148 |
| prizepicks | 2024-25 | 2024-11 | regular | 23571 | 0.000 | 0.691 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2024-12 | demon | 9718 | 0.000 | 0.544 | 0.265 | -0.225 |
| prizepicks | 2024-25 | 2024-12 | goblin | 7309 | 0.000 | 0.672 | 0.680 | -0.150 |
| prizepicks | 2024-25 | 2024-12 | regular | 25157 | 0.000 | 0.678 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-01 | demon | 14829 | 0.000 | 0.383 | 0.235 | -0.272 |
| prizepicks | 2024-25 | 2025-01 | goblin | 10226 | 0.000 | 0.527 | 0.690 | -0.149 |
| prizepicks | 2024-25 | 2025-01 | regular | 31808 | 0.000 | 0.707 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-02 | demon | 14836 | 0.000 | 0.374 | 0.236 | -0.239 |
| prizepicks | 2024-25 | 2025-02 | goblin | 9021 | 0.000 | 0.573 | 0.681 | -0.156 |
| prizepicks | 2024-25 | 2025-02 | regular | 24863 | 0.000 | 0.690 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-03 | demon | 22883 | 0.000 | 0.289 | 0.224 | -0.250 |
| prizepicks | 2024-25 | 2025-03 | goblin | 12858 | 0.000 | 0.477 | 0.677 | -0.152 |
| prizepicks | 2024-25 | 2025-03 | regular | 33972 | 0.000 | 0.677 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-04 | demon | 29053 | 0.000 | 0.178 | 0.213 | -0.279 |
| prizepicks | 2024-25 | 2025-04 | goblin | 16412 | 0.000 | 0.345 | 0.654 | -0.162 |
| prizepicks | 2024-25 | 2025-04 | regular | 20272 | 0.000 | 0.631 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-05 | demon | 11765 | 0.000 | 0.263 | 0.207 | -0.298 |
| prizepicks | 2024-25 | 2025-05 | goblin | 6901 | 0.000 | 0.491 | 0.624 | -0.186 |
| prizepicks | 2024-25 | 2025-05 | regular | 7180 | 0.000 | 0.621 | 0.500 | -0.107 |
| prizepicks | 2024-25 | 2025-06 | demon | 2298 | 0.000 | 0.404 | 0.194 | -0.355 |
| prizepicks | 2024-25 | 2025-06 | goblin | 1459 | 0.000 | 0.719 | 0.606 | -0.205 |
| prizepicks | 2024-25 | 2025-06 | regular | 1471 | 0.000 | 0.657 | 0.501 | -0.105 |
| prizepicks | 2025-26 | 2025-10 | demon | 21241 | 0.000 | 0.566 | 0.264 | -0.222 |
| prizepicks | 2025-26 | 2025-10 | goblin | 14809 | 0.000 | 0.794 | 0.667 | -0.133 |
| prizepicks | 2025-26 | 2025-10 | regular | 13934 | 0.000 | 0.733 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2025-11 | demon | 58089 | 0.000 | 0.494 | 0.247 | -0.262 |
| prizepicks | 2025-26 | 2025-11 | goblin | 41155 | 0.000 | 0.748 | 0.669 | -0.133 |
| prizepicks | 2025-26 | 2025-11 | regular | 37718 | 0.000 | 0.754 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2025-12 | demon | 54980 | 0.000 | 0.486 | 0.247 | -0.268 |
| prizepicks | 2025-26 | 2025-12 | goblin | 38849 | 0.000 | 0.735 | 0.659 | -0.146 |
| prizepicks | 2025-26 | 2025-12 | regular | 34850 | 0.000 | 0.693 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2026-01 | demon | 61496 | 0.000 | 0.446 | 0.239 | -0.291 |
| prizepicks | 2025-26 | 2026-01 | goblin | 41650 | 0.000 | 0.685 | 0.658 | -0.146 |
| prizepicks | 2025-26 | 2026-01 | regular | 38918 | 0.000 | 0.696 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2026-02 | demon | 40136 | 0.000 | 0.486 | 0.239 | -0.284 |
| prizepicks | 2025-26 | 2026-02 | goblin | 27708 | 0.000 | 0.733 | 0.645 | -0.164 |
| prizepicks | 2025-26 | 2026-02 | regular | 24872 | 0.000 | 0.704 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2026-03 | demon | 59659 | 0.000 | 0.440 | 0.243 | -0.272 |
| prizepicks | 2025-26 | 2026-03 | goblin | 41534 | 0.000 | 0.696 | 0.657 | -0.147 |
| prizepicks | 2025-26 | 2026-03 | regular | 37605 | 0.000 | 0.703 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2026-04 | demon | 34887 | 0.000 | 0.425 | 0.241 | -0.278 |
| prizepicks | 2025-26 | 2026-04 | goblin | 24043 | 0.000 | 0.662 | 0.641 | -0.167 |
| prizepicks | 2025-26 | 2026-04 | regular | 20443 | 0.000 | 0.650 | 0.500 | -0.107 |
| prizepicks | 2025-26 | 2026-05 | demon | 13564 | 0.000 | 0.540 | 0.239 | -0.255 |
| prizepicks | 2025-26 | 2026-05 | goblin | 9901 | 0.000 | 0.812 | 0.669 | -0.145 |
| prizepicks | 2025-26 | 2026-05 | regular | 7410 | 0.000 | 0.666 | 0.500 | -0.106 |
| prizepicks | 2025-26 | 2026-06 | demon | 2044 | 0.000 | 0.548 | 0.231 | -0.264 |
| prizepicks | 2025-26 | 2026-06 | goblin | 1483 | 0.000 | 0.804 | 0.659 | -0.168 |
| prizepicks | 2025-26 | 2026-06 | regular | 1038 | 0.000 | 0.624 | 0.501 | -0.105 |
| prizepicks | 2026-27 | 2026-10 | alternate | 153 | 0.000 | 0.255 | 0.523 | 0.188 |
| prizepicks | 2026-27 | 2026-10 | demon | 42362 | 0.040 | 0.244 | 0.230 | -0.363 |
| prizepicks | 2026-27 | 2026-10 | goblin | 28670 | 0.033 | 0.395 | 0.648 | -0.147 |
| prizepicks | 2026-27 | 2026-10 | promo | 2 | 0.000 | 0.000 | 1.000 |  |
| prizepicks | 2026-27 | 2026-10 | regular | 26814 | 0.000 | 0.365 | 0.498 | -0.110 |
| prizepicks | 2026-27 | 2026-11 | alternate | 223 | 0.000 | 0.260 | 0.573 | -0.193 |
| prizepicks | 2026-27 | 2026-11 | demon | 98956 | 0.083 | 0.289 | 0.232 | -0.353 |
| prizepicks | 2026-27 | 2026-11 | goblin | 65061 | 0.089 | 0.466 | 0.653 | -0.136 |
| prizepicks | 2026-27 | 2026-11 | promo | 1 | 0.000 | 0.000 | 1.000 |  |
| prizepicks | 2026-27 | 2026-11 | regular | 61420 | 0.000 | 0.405 | 0.499 | -0.110 |
| prizepicks | 2026-27 | 2026-12 | alternate | 120 | 0.000 | 0.167 | 0.539 | -0.314 |
| prizepicks | 2026-27 | 2026-12 | demon | 65584 | 0.044 | 0.237 | 0.227 | -0.370 |
| prizepicks | 2026-27 | 2026-12 | goblin | 41471 | 0.042 | 0.432 | 0.656 | -0.132 |
| prizepicks | 2026-27 | 2026-12 | promo | 1 | 0.000 | 0.000 | 1.000 |  |
| prizepicks | 2026-27 | 2026-12 | regular | 41011 | 0.000 | 0.385 | 0.500 | -0.108 |
| sleeper | 2026-27 | 2026-10 | alternate | 17323 | 1.000 | 0.194 | 0.318 | -0.361 |
| sleeper | 2026-27 | 2026-10 | promo | 17 | 1.000 | 0.529 | 0.471 | -0.157 |
| sleeper | 2026-27 | 2026-10 | regular | 22082 | 1.000 | 0.737 | 0.492 | -0.120 |
| sleeper | 2026-27 | 2026-11 | alternate | 47292 | 1.000 | 0.261 | 0.347 | -0.313 |
| sleeper | 2026-27 | 2026-11 | promo | 36 | 1.000 | 0.778 | 0.515 | -0.028 |
| sleeper | 2026-27 | 2026-11 | regular | 55781 | 1.000 | 0.723 | 0.494 | -0.118 |
| sleeper | 2026-27 | 2026-12 | alternate | 31134 | 1.000 | 0.158 | 0.344 | -0.335 |
| sleeper | 2026-27 | 2026-12 | promo | 38 | 1.000 | 0.737 | 0.455 | -0.148 |
| sleeper | 2026-27 | 2026-12 | regular | 39082 | 1.000 | 0.642 | 0.495 | -0.117 |
| underdog | 2024-25 | 2024-10 | higher_payout | 1848 | 0.000 | 0.983 | 0.454 | -0.084 |
| underdog | 2024-25 | 2024-10 | lower_payout | 1840 | 0.000 | 0.983 | 0.545 | -0.153 |
| underdog | 2024-25 | 2024-10 | regular | 6685 | 0.000 | 0.788 | 0.500 | -0.107 |
| underdog | 2024-25 | 2024-11 | higher_payout | 8667 | 0.000 | 0.977 | 0.439 | -0.125 |
| underdog | 2024-25 | 2024-11 | lower_payout | 8665 | 0.000 | 0.977 | 0.560 | -0.116 |
| underdog | 2024-25 | 2024-11 | regular | 18541 | 0.000 | 0.959 | 0.500 | -0.107 |
| underdog | 2024-25 | 2024-12 | higher_payout | 9382 | 0.000 | 0.972 | 0.441 | -0.125 |
| underdog | 2024-25 | 2024-12 | lower_payout | 9384 | 0.000 | 0.973 | 0.559 | -0.116 |
| underdog | 2024-25 | 2024-12 | regular | 19121 | 0.000 | 0.973 | 0.500 | -0.107 |
| underdog | 2024-25 | 2025-01 | higher_payout | 11763 | 0.000 | 0.974 | 0.439 | -0.134 |
| underdog | 2024-25 | 2025-01 | lower_payout | 11710 | 0.000 | 0.974 | 0.561 | -0.110 |
| underdog | 2024-25 | 2025-01 | regular | 23370 | 0.000 | 0.973 | 0.500 | -0.107 |
| underdog | 2024-25 | 2025-02 | higher_payout | 9656 | 0.000 | 0.948 | 0.437 | -0.136 |
| underdog | 2024-25 | 2025-02 | lower_payout | 9657 | 0.000 | 0.948 | 0.563 | -0.103 |
| underdog | 2024-25 | 2025-02 | regular | 17691 | 0.000 | 0.947 | 0.500 | -0.107 |
| underdog | 2024-25 | 2025-03 | higher_payout | 13713 | 0.000 | 0.925 | 0.439 | -0.134 |
| underdog | 2024-25 | 2025-03 | lower_payout | 13713 | 0.000 | 0.925 | 0.561 | -0.108 |
| underdog | 2024-25 | 2025-03 | regular | 25320 | 0.000 | 0.935 | 0.500 | -0.107 |
| underdog | 2024-25 | 2025-04 | higher_payout | 7458 | 0.000 | 0.878 | 0.439 | -0.135 |
| underdog | 2024-25 | 2025-04 | lower_payout | 7457 | 0.000 | 0.878 | 0.561 | -0.116 |
| underdog | 2024-25 | 2025-04 | regular | 14863 | 0.000 | 0.861 | 0.500 | -0.107 |
| underdog | 2024-25 | 2025-05 | higher_payout | 2374 | 0.000 | 0.906 | 0.434 | -0.145 |
| underdog | 2024-25 | 2025-05 | lower_payout | 2369 | 0.000 | 0.907 | 0.566 | -0.132 |
| underdog | 2024-25 | 2025-05 | regular | 4381 | 0.000 | 0.931 | 0.500 | -0.108 |
| underdog | 2024-25 | 2025-06 | higher_payout | 517 | 1.000 | 0.930 | 0.427 | -0.159 |
| underdog | 2024-25 | 2025-06 | lower_payout | 513 | 1.000 | 0.930 | 0.571 | -0.119 |
| underdog | 2024-25 | 2025-06 | regular | 745 | 0.000 | 0.940 | 0.499 | -0.108 |
| underdog | 2025-26 | 2025-10 | higher_payout | 3919 | 1.000 | 0.952 | 0.462 | -0.116 |
| underdog | 2025-26 | 2025-10 | lower_payout | 3923 | 1.000 | 0.953 | 0.539 | -0.183 |
| underdog | 2025-26 | 2025-10 | regular | 7972 | 0.006 | 0.957 | 0.500 | -0.108 |
| underdog | 2025-26 | 2025-11 | higher_payout | 9826 | 1.000 | 0.978 | 0.437 | -0.172 |
| underdog | 2025-26 | 2025-11 | lower_payout | 9855 | 1.000 | 0.979 | 0.563 | -0.162 |
| underdog | 2025-26 | 2025-11 | regular | 19987 | 0.008 | 0.966 | 0.500 | -0.107 |
| underdog | 2025-26 | 2025-12 | higher_payout | 10087 | 1.000 | 0.966 | 0.446 | -0.158 |
| underdog | 2025-26 | 2025-12 | lower_payout | 10131 | 1.000 | 0.966 | 0.553 | -0.173 |
| underdog | 2025-26 | 2025-12 | regular | 16104 | 0.008 | 0.950 | 0.500 | -0.107 |
| underdog | 2025-26 | 2026-01 | higher_payout | 10786 | 1.000 | 0.960 | 0.441 | -0.167 |
| underdog | 2025-26 | 2026-01 | lower_payout | 10841 | 1.000 | 0.961 | 0.558 | -0.164 |
| underdog | 2025-26 | 2026-01 | regular | 19073 | 0.008 | 0.954 | 0.500 | -0.107 |
| underdog | 2025-26 | 2026-02 | higher_payout | 7516 | 1.000 | 0.949 | 0.436 | -0.177 |
| underdog | 2025-26 | 2026-02 | lower_payout | 7581 | 1.000 | 0.949 | 0.563 | -0.158 |
| underdog | 2025-26 | 2026-02 | regular | 12741 | 0.008 | 0.951 | 0.500 | -0.107 |
| underdog | 2025-26 | 2026-03 | higher_payout | 10890 | 1.000 | 0.903 | 0.441 | -0.168 |
| underdog | 2025-26 | 2026-03 | lower_payout | 10943 | 1.000 | 0.903 | 0.559 | -0.163 |
| underdog | 2025-26 | 2026-03 | regular | 16543 | 0.007 | 0.942 | 0.500 | -0.108 |
| underdog | 2025-26 | 2026-04 | higher_payout | 5910 | 1.000 | 0.871 | 0.436 | -0.181 |
| underdog | 2025-26 | 2026-04 | lower_payout | 5909 | 1.000 | 0.875 | 0.560 | -0.157 |
| underdog | 2025-26 | 2026-04 | regular | 7942 | 0.004 | 0.874 | 0.499 | -0.109 |
| underdog | 2025-26 | 2026-05 | higher_payout | 2107 | 1.000 | 0.953 | 0.436 | -0.182 |
| underdog | 2025-26 | 2026-05 | lower_payout | 2109 | 1.000 | 0.953 | 0.564 | -0.149 |
| underdog | 2025-26 | 2026-05 | regular | 2307 | 0.003 | 0.948 | 0.500 | -0.108 |
| underdog | 2025-26 | 2026-06 | higher_payout | 294 | 1.000 | 0.976 | 0.423 | -0.208 |
| underdog | 2025-26 | 2026-06 | lower_payout | 294 | 1.000 | 0.976 | 0.577 | -0.133 |
| underdog | 2025-26 | 2026-06 | regular | 294 | 0.000 | 0.993 | 0.500 | -0.107 |
| underdog | 2026-27 | 2026-10 | higher_payout | 25081 | 1.000 | 0.277 | 0.291 | -0.194 |
| underdog | 2026-27 | 2026-10 | lower_payout | 22066 | 1.000 | 0.417 | 0.623 | -0.149 |
| underdog | 2026-27 | 2026-10 | regular | 8465 | 1.000 | 0.584 | 0.500 | -0.107 |
| underdog | 2026-27 | 2026-11 | higher_payout | 77069 | 1.000 | 0.202 | 0.276 | -0.256 |
| underdog | 2026-27 | 2026-11 | lower_payout | 76048 | 1.000 | 0.409 | 0.584 | -0.165 |
| underdog | 2026-27 | 2026-11 | regular | 9952 | 1.000 | 0.463 | 0.496 | -0.115 |
| underdog | 2026-27 | 2026-12 | higher_payout | 40302 | 1.000 | 0.130 | 0.261 | -0.323 |
| underdog | 2026-27 | 2026-12 | lower_payout | 45669 | 1.000 | 0.441 | 0.560 | -0.182 |
| underdog | 2026-27 | 2026-12 | regular | 3761 | 1.000 | 0.130 | 0.500 | -0.107 |

