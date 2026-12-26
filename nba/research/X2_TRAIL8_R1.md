# X2 TRAIL8 R1 - trailings alone, layered on baseline v2.2 / f2.1, learned combination, slips

Script `nba/research_x2_trail8.py` (run `nba-research-run.yml`, env `K=20`). Every cell is in `nba_research.x2_trail8_out`
(sections alone, alone_meta, hot, hot_any, base, layer, layer_meta, transfer, model_ll, model_coef, slips, slip_sample, meta, spot_feature).

## Verdict

- **Nothing is electable.** No trailing, alone, layered or learned, gives a proven addition to the rankers. No new rule reaches the >30% / >45% bar with evidence.
- **The "90-100% when on board" claim is false out of sample** on main lines: the next appearance hits about 50%.
- Trailings carry a little information on development and validation (more confirmed rules than the shuffle null), but on 2026-27 the confirmed rules average **-0.7 ROI points against the ranker alone**.

## Protocol

- Legs: playable main legs, five apps, graded by official settlement; 1,173,015 query rows (PP 497k, UD 266k, Betr 210k, Sleeper 117k, Fliff 83k). 72 trailing features, all from events dated strictly before the board date.
- PrizePicks = half-point lines (live rule); `prizepicks_w` = whole lines allowed. Discounted rows removed; goblin/demon/alternate never counted as main lines.
- PP/UD/Betr: development to 2026-01-31, validation to 2026-06-30, test 2026-27. Sleeper/Fliff (2026-27 only): development to 11-09, validation 11-10..11-30, test 12-01 on. 2026-27 has been read many times by this project.
- Leg ROI = flat 1 unit at the leg's own break-even. Shuffle null = outcomes permuted within day x app x side x p_win bucket, 20 times. Intervals: day-clustered bootstrap.
- Checks: 6 features rebuilt by brute force from raw history (all equal); one hit rate hand-checked from raw rows (Buzelis PRA Under, last 10 = 7/10); 3 slips hand-checked against raw legs and settlement (PP, Sleeper, Underdog).

## Variants and null

| test | tried | result | shuffle null |
|---|---|---|---|
| Trailing alone (bucket x app x side x family) | 24,847 cells | 38 positive in all 3 periods; none with all 3 intervals above 0 | mean 26.6, 95th pct 37.3 |
| Hot-leg cells | 828 | see below | random leg of same app/side |
| Layering (filter / rerank / pair / triple) | 66,005 / 77,760 / 11,426 / 9,206 = 164,397 | 11,964 pass development; 2,661 also pass validation | development 8,324 (p95 9,335); validation 1,985 (p95 2,458) |
| Best layered cell, min(dev,val) ROI | - | +15.7% | best cell on shuffled data: mean +32%, p95 +40% |
| Learned models | logistic + gradient boosting | no useful log-loss gain | - |

The count of passing rules beats chance; no individual rule does.

## 1. "Legs that hit 90-100% when on board" (next appearance, always unseen)

Main lines. "L10>=90%" = 9+ of the last 10 board appearances of that player x prop x side on that app (at least 8 seen). "10/10" = 100% of them. "All history>=90%" = whole past record, 8+ appearances.

| app | side | L10>=90%: n, next hit | 10/10: n, next hit | all history>=90%: n, next hit | random leg |
|---|---|---|---|---|---|
| PrizePicks | Lower | 1,679, .486 | 162, .469 | 77, .507 | .515 |
| PrizePicks | Higher | 1,303, .486 | 139, .496 | 122, .549 | .492 |
| Underdog | Lower | 1,068, .485 | 91, .418 | 60, .433 | .518 |
| Underdog | Higher | 854, .509 | 104, .558 | 132, .583 | .478 |
| Betr | Lower | 758, .499 | 87, .460 | 86, .500 | .517 |
| Betr | Higher | 595, .494 | 74, .514 | 130, .608 (ROI +10 [-5,26]) | .479 |
| Sleeper | Lower | 337, .552 | 60, .617 | 118, .636 (ROI -1) | .518 |
| Sleeper | Higher | 300, .470 | 51, .628 | 75, .587 | .475 |
| Fliff | Lower | 196, .480 | 43, .442 | 91, .429 | .517 |
| Fliff | Higher | 189, .466 | under 30 | 38, .474 | .484 |

- Requiring 12 or 20 appearances does not change this. ROI of the L10 groups is negative on every app and side.
- The past rate was 91-100%; the price already sits near 50%.
- The few long-record cells above .55 are small, have intervals crossing zero, or pay less than break-even.
- Goblins (hit rate only; goblin payouts are modelled, so no ROI): PP goblin Higher with L10>=90% hit .695 on the next one, against .668 for **all** goblin Higher legs in 2026-27. About +2.7 points, not a selection edge worth the reduced payout.

## 2 and 3. Every trailing: alone, then layered

"Alone" = the best bucket (chosen on dev and val) across app x side, leg ROI % dev/val/test. "Layered" = filter or small rerank on top-N of baseline v2.2 / p_win / value: number confirmed on dev+val, how many beat the ranker on test, mean test uplift in ROI points. Verdict: **watch** = mean test uplift 2+ points (weak, unproven); **no** = the rest.

| trailing | what it is | alone (app side: dev/val/test) | layered n, beat, uplift | verdict |
|---|---|---|---|---|
| a_leg_hr3 | leg hit rate last 3 | UD L: -3/-3/-7 | 18, 7, -2.0 | no |
| a_leg_hr5 | last 5 | Fliff L: -2/+8/+1 | 27, 6, -2.5 | no |
| a_leg_hr10 | last 10 | UD L: -1/+1/-8 | 19, 11, 0.0 | no |
| a_leg_hr15 | last 15 | UD L: -4/-1/-2 | 27, 12, +0.7 | no |
| a_leg_hr20 | last 20 | UD L: -4/-3/-6 | 28, 15, +0.8 | no |
| a_leg_hrall | all history | UD L: -3/-2/-9 | 30, 18, +0.5 | no |
| a_leg_shrunk | all history, shrunk to .5 | UD L: -3/-1/-2 | 25, 8, +0.2 | no |
| a_leg_n | appearances seen | UD L: -3/-2/-6 | 28, 7, -1.2 | no |
| a_leg_due | long rate minus last 5 | UD L: -2/-3/-1 | 15, 8, -0.6 | no |
| a_streak | current streak | UD L: -2/-1/-14 | 19, 9, -0.9 | no |
| a_prev_hit | last one hit | UD L: -4/-3/-6 | 21, 17, +1.7 | no |
| a_season_hr | season to date | UD L: -4/-4/-5 | 25, 13, -0.2 | no |
| a_hr_simline | hit rate at lines within 1.0 | UD L: -3/-4/-4 | 20, 13, +2.1 | watch |
| a_line_vs_own10 | line vs own recent board lines | Betr L: -2/0/-3 | 24, 13, +0.5 | no |
| b_xapp_g5 | all apps, last 5 | UD L: -3/-1/-9 | 16, 11, -0.2 | no |
| b_xapp_g10 | all apps, last 10 | UD L: -2/-2/-6 | 10, 6, +2.6 | watch |
| b_xapp_g20 | all apps, last 20 | UD L: -4/-3/-3 | 9, 6, +3.7 | watch |
| b_xapp_season | all apps, season | Betr L: -2/0/-10 | 12, 8, +1.3 | no |
| c_player_side_g3 | player's Unders/Overs, last 3 days on board | Fliff L: -1/-2/-9 | 16, 3, -1.1 | no |
| c_player_side_g10 | last 10 | UD L: -3/-1/-4 | 27, 13, -0.6 | no |
| c_player_side_season | season | UD L: -3/-1/-4 | 15, 10, +2.4 | watch |
| c_app_player_g10 | same, this app only | UD L: -2/-2/-5 | 38, 17, -1.0 | no |
| d_appprop_d7 | app x prop x side, 7 days (soft pricing) | UD L: -3/-2/+3 | 12, 9, -0.7 | no |
| d_appprop_d14 | 14 days | UD L: -2/+3/-1 | 22, 15, -0.2 | no |
| d_appprop_d30 | 30 days | UD L: -2/0/-5 | 17, 9, +0.2 | no |
| d_appside_d7 | app x side, 7 days | UD L: -2/-3/-5 | 43, 13, -0.8 | no |
| d_appside_d30 | 30 days | UD L: -2/-2/-4 | under 8 confirmed | no |
| e_hr5 | line-relative hit rate, 5 games | UD L: -4/-3/-6 | 25, 13, +0.2 | no |
| e_hr10 | 10 games | Sleeper H: +2/-2/-8 | 23, 14, +0.8 | no |
| e_hr20 | 20 games | Betr H: 0/-1/-9 | 23, 12, +0.2 | no |
| e_hr_season | season | UD L: -4/-1/-5 | 27, 6, -3.4 | no |
| e_line_vs_l5 | line minus last-5 average | UD L: -3/-1/-3 | 23, 10, -0.4 | no |
| e_line_vs_l10 | minus last 10 | UD L: -3/-3/-3 | 18, 10, -0.5 | no |
| e_line_vs_season | minus season average | Fliff L: -2/-2/-8 | 30, 19, -0.2 | no |
| e_line_vs_med10 | minus median of 10 | UD L: -3/0/-2 | 17, 10, +3.7 | watch |
| e_z10 | z-score of line | UD L: -3/-3/-2 | 15, 11, +1.4 | no |
| e_mean10_vs_line_z | stored mean10 vs line | Betr L: -3/-3/-6 | 18, 10, +1.2 | no |
| e_min_trend | minutes last 3 minus last 10 | Fliff L: 0/+2/-2 | 30, 14, -1.7 | no |
| e_min5_trend | min5 minus min10 | Fliff L: +1/+8/+7 | 22, 7, -2.3 | no |
| e_usg_trend | usage last 3 minus 15 | Betr L: -1/0/0 | 9, 6, +2.9 | watch |
| f_line_move_for_me | app moved the line in this side's favour | Fliff L: -2/+5/-5 | 21, 12, +1.6 | no |
| f_prev_margin | last result vs last line | Fliff L: 0/-1/-2 | 19, 11, -0.2 | no |
| f_chase | app chased the result | UD L: -3/-2/-3 | 17, 10, -0.3 | no |
| f_fade_move | fade the chase | UD L: -4/-2/-5 | 18, 9, +0.2 | no |
| f_margin5_app | margin over app lines, last 5 | Fliff L: 0/-3/-2 | 17, 7, +0.9 | no |
| g_opp_allow10 | opponent allowed, last 10 vs season | UD L: +1/+5/-7 | 33, 13, +0.2 | no |
| g_opp_allow5 | last 5 | UD L: 0/+5/-9 | 15, 9, +1.0 | no |
| h_prevseason_hr | leg hit rate last season | UD L: -2/+1/+1 | under 8 confirmed | no |
| h_leg_hr30d | leg, 30 calendar days | UD L: -2/-3/-7 | 21, 9, -1.1 | no |
| h_board_freq14d | how often boarded | UD L: -4/-3/-5 | 17, 7, +0.4 | no |
| h_league_propside_d7 | all apps prop x side, 7 days | UD L: -3/-2/-5 | 27, 18, +2.1 | watch |
| h_team_propside_d30 | team's players, prop x side | Fliff L: 0/-1/-7 | 13, 4, -0.4 | no |
| h_opp_legs_d30 | legs vs this opponent | UD L: +2/+4/-9 | 14, 7, +0.4 | no |
| h_team_side_g10 | team side hit rate | Sleeper L: 0/+5/-7 | 17, 7, +0.5 | no |
| h_min_sd | minutes volatility | Betr L: +4/+2/-6 | 33, 12, -0.1 | no |
| h_days_since_game | rest/absence | UD L: -2/-1/+7 | 37, 27, +1.2 | no |
| h_games_14d | schedule density | Fliff L: -3/+2/-8 | 44, 18, -0.8 | no |
| h_floor_share | share of games far on the winning side | PPw L: 0/+9/-6 | 20, 8, -1.2 | no |
| h_venue_hr | home/away split at this line | Betr L: +5/+4/+9 | 28, 9, -2.3 | no |
| h_h2h_hr | head to head | Fliff L: +10/+1/-3 | 16, 8, +0.8 | no |
| i_leg_resid10 | result minus p_win, last 10 (luck) | UD L: -4/-1/-5 | 8, 1, -8.6 | no |
| i_leg_resid40 | last 40 | UD L: -4/-3/-3 | under 8 confirmed | no |
| i_price_vs_hist | p_win now vs before | UD L: 0/+2/-6 | 16, 11, +2.1 | watch |
| i_appprop_resid_d7/d14/d30 | app's recent mispricing of prop x side | UD L: about -4/-3/-4 | 49, 20, -2.6 | no |
| i_player_resid_g10 | player residual | UD L: -4/-2/-4 | 25, 10, -0.1 | no |
| i_xapp_resid_g10/g20 | cross-app residual | UD L: about -4/-3/-4 | 20, 9, -1.2 | no |
| i_cv10 | coefficient of variation | UD L: -3/+2/-3 | 21, 12, +0.3 | no |
| i_near_miss | share of near misses | UD L: +5/+11/+3 | 14, 4, -1.9 | no |
| i_rest_hr | hit rate on this rest pattern | UD L: -1/+2/-5 | 25, 9, -2.3 | no |

L = Lower, H = Higher. Line chasing: fading the app's move does not pay.

Layered summary by app and side (confirmed rules, mean change against the same ranker, ROI points):

| app | side | confirmed | dev | val | test uplift | test ROI rules vs ranker |
|---|---|---|---|---|---|---|
| PrizePicks | Lower | 350 | +2.7 | +3.1 | -0.7 | 1.5 vs 2.2 |
| PrizePicks | Higher | 2 | +5.8 | +9.8 | +6.2 | 4.8 vs -1.5 |
| PP whole allowed | Lower | 497 | +3.0 | +3.7 | -0.3 | 2.9 vs 3.2 |
| Underdog | Lower | 300 | +2.5 | +2.2 | -0.7 | -2.4 vs -1.7 |
| Underdog | Higher | 2 | +4.1 | +7.4 | +4.9 | -11.0 vs -15.9 |
| Betr | Lower / Higher | 311 / 73 | +2.7 / +3.6 | +1.4 / +3.4 | -0.5 / -1.8 | 1.3 vs 1.8 / 2.1 vs 3.8 |
| Sleeper | Lower / Higher | 232 / 70 | +9.5 / +11.6 | +6.3 / +8.0 | +0.4 / +2.7 | -9.4 vs -9.8 / -8.2 vs -10.9 |
| Fliff | Lower / Higher | 732 / 88 | +6.3 / +18.6 | +4.8 / +12.8 | -1.9 / +0.2 | -3.8 vs -1.9 / -13.4 vs -13.6 |

Depth: no extension. Mean test uplift by N: top5 +0.2, top10 -0.8, top20 -2.3, top30 -1.2, top40 -2.6.

On the earlier best base (Underdog Lower, value ranker, top10, test leg ROI +9.1): of the 8 strongest confirmed additions, 2 beat it on test (`a_leg_n<=q50` +10.7, `d_appside_d7>=q80` +9.9). Both within noise.

Transfer of PP/UD rules to other apps: Betr 14 of 120 positive in all periods, Sleeper 0 of 45, Fliff 7 of 83. Transfer failed. Transferred rules were not built into slips.

## 4. Learned combination (ranker + trailings, walk-forward by month)

Log loss, all apps: validation p_win .6892, logistic .6892, boosting .6891; test .6863, .6860, .6860. Lower top-10 leg ROI % (dev/val/test):

| app | value ranker | logistic x payout | boosting x payout |
|---|---|---|---|
| PrizePicks | -0.6/+0.6/+1.3 | -0.5/+4.3/+4.1 | +0.1/+5.8/+2.4 |
| Underdog | +4.6/+1.4/+9.1 | +4.2/+3.9/+5.5 | +2.4/+4.9/+8.5 |
| Betr | +2.0/+1.6/+3.3 | +4.1/+1.9/+3.0 | -0.6/+0.6/-0.3 |
| Sleeper | -9.8/-6.7/-1.4 | +3.5/-10.6/+1.7 | -10.2/-5.7/+9.3 |
| Fliff | -0.5/-5.6/-8.3 | +2.6/-6.6/-0.8 | -4.5/-4.3/+12.3 |

No model beats the ranker consistently. It adds nothing electable.

## 5. Slips

Per app x side, the rule with the best min(dev,val) ROI at N 5/10/20 (and the one with the best uplift) was built with the slate builder and official settlement, against the same ranker unfiltered and a random order. All structures 2-6 are in section `slips`. Lower rules shown below; **development and validation are selection periods, so those columns are optimistic**.

Rule definitions (qNN = that percentile of the feature over development legs of all apps):
- UD: baseline v2.2 top5; `d_appside_d7>=q80 & g_opp_allow5>=q80 & h_games_14d>=q50`.
- PP half: p_win top5; `d_appside_d7<=q50 & e_hr10>=q50`.
- PP whole allowed (not a live rule): p_win top5; `d_appside_d7<=q50 & g_opp_allow5>=q50 & e_line_vs_med10>=q50`.
- Betr: baseline top5; `i_cv10>=q80`.
- Sleeper: baseline value top5; `e_mean10_vs_line_z<=q50 & i_price_vs_hist>=q80`.
- Fliff: baseline value top5; `e_min_trend<=q20`.

Columns: ROI % by season, pooled [95%], unfiltered and random pooled; slips / per betting day; max DD $ / longest losing-day run / second / % losing days / drought (days without a winning day) / bankroll $. UD at today's 3.5x (as paid in pooled 2-pick: 9.5 [-5,26]).

### Underdog (stake $2; no Power above 2)
| struct | 24-25 | 25-26 | 26-27 | to 11-08 / from 11-09 | pooled | unfiltered / random | slips, /day | DD / L1 / L2 / lose / drought / bank |
|---|---|---|---|---|---|---|---|---|
| 2 | 24 | 21 | 9 | 4 / 10 | 19 [2,37] | 7 / -4 | 166, 1.4 | 20/6.5/5/54/100/121 |
| 3 | 69 | 22 | 6 | -14 / 10 | 29 [-5,67] | 8 / 3 | 87, 1.0 | 29/12/8/74/111/134 |
| 4 | 135 | 122 | -59 | -72 / -55 | 66 [-20,158] | -10 / -20 | 46, 1.0 | 32/11/9/82/147/128 |
| 5 | - | -100 | 54 | - / 54 | -12 [-100,164] | 25 / -16 | 7, 1.0 | 6/3/3/86/173/72 |
| Flex 3 | 38 | 7 | -10 | -18 / -8 | 10 [-7,29] | 0 / -5 | 87, 1.0 | 20/6/5/45/99/80 |
| Flex 4 | 95 | 79 | -35 | -46 / -33 | 45 [-4,98] | 0 / -16 | 46, 1.0 | 17/9/3.5/54/114/67 |
| Flex 5 | - | 30 | 31 | - / 31 | 30 [-49,111] | 17 / -15 | 7, 1.0 | 3/2/1/43/130/26 |

Structure 6: not enough slips. Drought of 100+ days: the gate is shut most of the time.

### PrizePicks, half-point lines (stake $5)
| struct | 24-25 | 25-26 | 26-27 | pooled | unfiltered / random | slips, /day | DD / L1 / L2 / lose / drought / bank |
|---|---|---|---|---|---|---|---|
| Power 2 | 7 | -4 | 80 (few) | 6 [-10,21] | -6 / -22 | 144, 1.6 | 81/5/4/50/87/360 |
| Power 3 | 5 | -8 | - | 4 [-27,35] | -4 / -18 | 78, 1.0 | 126/16.5/12.5/81/90/505 |
| Power 4 | 24 | 4 | - | 21 [-46,96] | -24 / -20 | 48, 1.0 | 113/21/7.5/86/145/453 |
| Power 5 | -100 | -100 | - | -100 | -30 / 10 | 14, 1.0 | 70/14/0/100/401/280 |
| Flex 2 | -3 | -10 | 40 (few) | -4 [-13,6] | -12 / -23 | 144, 1.6 | 73/5/4/50/87/293 |
| Flex 3 | -4 | -7 | - | -3 [-20,15] | -10 / -22 | 78, 1.0 | 73/4/3/39/90/291 |
| Flex 4 | 23 | 17 | - | 26 [-17,72] | -11 / -21 | 48, 1.0 | 59/5/4/50/87/237 |
| Flex 5 | -55 | -30 | - | -26 [-66,17] | -14 / -8 | 14, 1.0 | 33/5/5/71/226/132 |

PP whole-lines rule: Power 2 pooled +13 [-3,29] (11/15/10), Power 3 +16 [-18,54]; the rule barely fires in 2026-27 and includes whole lines.

### Betr (stake $2; 2025-26 on)
| struct | 25-26 | 26-27 | to 11-08 / from 11-09 | pooled | unfiltered / random | slips, /day | DD / L1 / L2 / lose / drought / bank |
|---|---|---|---|---|---|---|---|
| 2 | -4 | 8 | 9 / 7 | -1 [-12,10] | -12 / -24 | 308, 1.5 | 55/7/6/52/10/334 |
| 3 | 28 | 36 | 38 / 35 | 30 [3,58] | -3 / -30 | 152, 1.0 | 31/13/8.5/73/24/214 |
| 4 | 4 | 76 | 227 / 26 | 23 [-31,83] | -8 / -40 | 90, 1.0 | 49/20/11/85/46/280 |
| 5 | -100 | -100 | -100 / -100 | -100 | -69 / -44 | 24, 1.0 | 48/24/0/100/205/208 |
| Flex 2 | -13 | -7 | -11 / -6 | -12 [-18,-6] | -17 / -25 | 308, 1.5 | 75/9/7/57/10/348 |
| Flex 3 | 5 | 9 | -7 / 14 | 6 [-7,19] | -10 / -26 | 152, 1.0 | 21/4/4/38/24/138 |
| Flex 4 | -2 | 54 | 143 / 25 | 13 [-20,48] | -11 / -27 | 90, 1.0 | 33/6/4/53/40/176 |
| Flex 5 | -54 | -18 | -19 / -18 | -38 [-66,-5] | -53 / -41 | 24, 1.0 | 20/8/4/63/107/104 |

Betr 3-pick has a positive interval, but it is one of many structures and rules, its 3-pick pooled figure includes the selection periods, and the leg-level test interval of the rule crosses zero (+7.9 [-4,20]). Not electable.

### Sleeper (stake $5; 2026-27 only, pooled includes selection weeks)
| struct | to 11-08 / from 11-09 | season | unfiltered / random | slips, /day | DD / L1 / L2 / lose / drought / bank |
|---|---|---|---|---|---|
| 2 | 39 / 33 | 34 [5,63] | -17 / -6 | 80, 1.5 | 37/5/3/48/5/470 |
| 3 | 84 / 23 | 38 [-15,91] | -57 / -36 | 45, 1.0 | 53/8.5/6/75/12/699 |
| 4 | 243 / 119 | 157 [17,312] | -70 / -36 | 26, 1.0 | 36/7/5/75/18/500 |
| 5 | - / -100 | -100 | -100 / 77 | 7, 1.0 | 35/7/0/100/45/720 |
| Flex 3 | 26 / 11 | 15 [-14,43] | -37 / -19 | 45, 1.0 | 23/5/4/54/6/370 |
| Flex 4 | 138 / 81 | 98 [14,191] | -50 / -17 | 26, 1.0 | 14/2/2/45/6/227 |
| Flex 5 | - / -12 | 12 [-70,122] | -62 / 26 | 7, 1.0 | 10/2/2/57/27/160 |

Leg-level test (12-01 on, 100 legs): +19.7 [4.8,32.9] against -3.2 for the ranker. The most interesting item here, but picked from 164k variants on a few weeks of data; other confirmed Sleeper Lower rules average -9.4 on test. **Paper-watch only.**

### Fliff (stake $10; 2026-27 only; Flex table not mapped)
| struct | to 11-08 / from 11-09 | season | unfiltered / random | slips, /day | DD / L1 / L2 / lose / drought / bank |
|---|---|---|---|---|---|
| 2 | 10 / 37 | 31 [3,61] | 11 / 6 | 70, 1.3 | 80/5.5/4/55/6/915 |
| 3 | 9 / 116 | 87 [27,152] | -17 / 27 | 40, 1.0 | 87/7.5/5.5/72/11/1254 |
| 4 | -100 / 164 | 98 [-78,349] | -72 / 29 | 16, 1.0 | 68/8/4/83/33/1080 |
| 5 | - / -100 | -100 | -100 / -100 | 3, 1.0 | 30/3/0/100/39/760 |

The same rule on test legs: +3.9 against +15.4 unfiltered. The slip numbers come from the selection weeks. Not electable.

### Higher side
Elected Higher rules, 2-pick pooled ROI: PP -0.4 (Power), Underdog -3, Betr -4, Sleeper -0.5 and +11, Fliff +20 (its test leg ROI is -9). Nothing to use.

### Combined portfolio (one 2-pick per app x side rule, all ten, Higher included)
| period | ROI % [95%] | slips/day | DD $ | L1 / L2 | % losing days | drought | bank $ |
|---|---|---|---|---|---|---|---|
| 24-25 | 4 [-7,17] | 2.2 | 67 | 7/6 | 52 | 7 | 552 |
| 25-26 | 1 [-6,8] | 5.3 | 125 | 6.5/5 | 50 | 3 | 1,092 |
| 26-27 | 13 [0.4,26] | 9.2 | 119 | 4/3 | 46 | 2 | 1,130 |
| to 11-08 | 20 [-6,43] | 7.7 | 54 | 3/2 | 43 | 2 | 702 |
| from 11-09 | 11 [-4,27] | 9.9 | 116 | 4/3 | 48 | 1 | 1,465 |
| pooled | 6 [0.1,13] | 4.5 | 157 | 7/7 | 50 | 7 | 866 |

Far under the 30% / 45% bar, and no unfiltered control was run for the portfolio itself. Not proposed.

## Sources for seed trailings
- dailyfantasyfuel.com/prizepicks-trends/nba (L5/L10/L20/season, streaks, head to head)
- pickfinder.app/sportsbooks/prizepicks (L5/10/15, average difference, defence rank)
- bettingpros.com/nba/props/streaks
- youtube.com/watch?v=B8JTvjk0xh0 (hit rates are not probabilities)
- toadsports.net/learn/hit-rates-vs-projections-player-props
- medium.com/@jriordan1 (coefficient of variation)
- rudebets.com backtest article

## Limits
- 2026-27 is short and re-read; Sleeper/Fliff have about two months.
- Underdog 2024-26 multipliers are partly 1.0 placeholders; PP goblin multipliers are modelled.
- Fliff Flex payout table is not mapped, so Fliff Flex is missing.
- Model feature scaling uses data before 2026-01-31; boosting refits every 3 months.
- Earlier work used: X2_LAYER2, X2_LEGRANK, X2_RESID (read), X2_GATES, X2_PROFILE, X2_BASE2 (keyword scan). All agree: little beyond price; gates did not improve frozen selections.
- First run failed (database shared memory full on a parallel query); parallel query was turned off and the rerun completed.
