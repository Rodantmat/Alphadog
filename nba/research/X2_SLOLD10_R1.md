# SLOLD10: the old Sleeper slips, audited and rebuilt (slates 10-20 to 12-26, stake $1)
NOT PUSHED: the round's 3-push cap was used by the script. Code: nba/research_x2_slold10.py (commit a62ddeda, run 52202246311). Data: nba_research.x2_slold10_out (src prod_code, x2rank, null).

## Audit of production grading
- 471 graded slips, 2,345 legs: 2 legs stored hit but box score says miss (12-10 S_D player 1642273 PRA U27.5 actual 28; 12-23 H_NS107_6f_3 player 1631260 threes U2.5 actual 3).
- 1 official void production did not take (11-18 S_ALL #2, player 1627936). Payout = stake x (multiple - 1) correct; no fractional stakes; 161 of 239 S_ rows are shadow (stake 0).
- 7 days with identical legs under two names. Other payout differences come from the pre-11-18 Flex pricing.
- Owner-screen figures mix counts of all rows with ROI of staked rows only: S_ALL "72 slips +54.4%" is 29 staked slips; all 72 = +24.3%.

## Table (ROI %, 95% day-clustered interval, rebuild = current numbers, merged-app slips for H_NS)
| strategy | prod | audited [95%] | rebuild [95%] | cons | H1/H2 | to 11-08 / from 11-09 | after choice | slips/day | DD $1 | losing days run | null pct | rule | recommendation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S_ALL_5flex | +24.3 | +28.4 [-54,+144] | +39.4 [-36,+142] | +21.2 | +67/+9 | +137/-6 | +48 (65) | 1.23 | 14.3 | 10 | 95 | daily | paper-track |
| S_B_5flex_R5 | +22.8 | +17.9 [-88,+137] | +15.2 [-56,+81] | +12.5 | +24/-1 | +52/-26 | -15 (7) | 0.32 | 4.0 | 4 | 17 | fallback | drop |
| S_C_5flex_U20 | +16.2 | +15.7 [-25,+64] | -2.9 [-28,+24] | -6.0 | -10/+7 | +9/-10 | -8 (60) | 1.78 | 17.5 | 5 | 77 | drop | drop |
| S_D_6flex_U30 | +28.6 | +25.0 [-69,+141] | +0.2 [-32,+33] | -5.0 | -22/+30 | -4/+2 | +6 (74) | 2.13 | 24.1 | 8 | 79 | drop | drop |
| S_F_3flex_R10 | -5.0 | -4.9 [-28,+22] | -9.7 [-29,+11] | -12.6 | +3/-32 | +19/-26 | -22 (72) | 2.03 | 20.8 | 8 | 88 | drop | drop |
| S_T1_2max | +1.3 (3) | +1.0 | +6.7 [-33,+50] | +6.7 | +3/+12 | +7/+7 | +16 (43) | 0.79 | 9.6 | 6 | - | fallback | paper-track |
| S_T1_3flex | +1.8 (3) | +2.0 | +18.5 [-21,+62] | +15.2 | -1/+51 | -9/+37 | +27 (32) | 0.64 | 5.0 | 5 | - | fallback | paper-track |
| H_NS101_6f | +35.8 | +35.5 [-72,+154] | +22.1 [-49,+103] | +9.6 | +29/+14 | -34/+51 | -28 (14) | 0.61 | 7.0 | 11 | 85 | fallback | drop |
| H_NS102_6f | +40.7 | +40.3 [-68,+165] | -8.7 [-61,+57] | -17.9 | -43/+30 | -30/+2 | +1 (14) | 0.58 | 11.0 | 17 | 70 | drop | drop |
| H_NS103_6f | -8.5 | -8.7 [-82,+103] | -21.2 [-67,+44] | -28.8 | +12/-51 | +17/-39 | -57 (17) | 0.67 | 17.3 | 10 | 51 | drop | drop |
| H_NS104_5f | -4.3 | -4.6 [-66,+83] | -42.7 [-68,-15] | -46.2 | -55/-24 | -57/-31 | -37 (6) | 0.32 | 9.2 | 6 | 36 | drop | drop |
| H_NS105_4f | +22.0 | +21.6 [-55,+119] | +61.2 [+10,+119] | +52.2 | +71/+50 | +96/+36 | +66 (8) | 0.40 | 2.2 | 6 | 99 | daily | paper-track (best) |
| H_NS106_5f | -27.7 | -28.0 [-76,+35] | +20.6 [-40,+100] | +11.8 | +55/-17 | +31/+14 | -9 (10) | 0.38 | 2.9 | 3 | 86 | fallback | drop |
| H_NS107_6f | +11.7 | +10.7 [-78,+144] | -38.7 [-74,+16] | -44.5 | -47/-29 | -39/-39 | -7 (34) | 1.56 | 42.4 | 15 | 34 | drop | drop |
| H_NS108_6f | -34.8 | -35.1 [-83,+41] | -20.4 [-73,+44] | -27.2 | -36/-4 | -75/+1 | -33 (18) | 0.82 | 18.8 | 16 | 65 | drop | drop |
| H_NS109_6f | +80.9 | +80.5 [-61,+279] | +86.3 [-10,+199] | +69.6 | +151/-1 | +214/+25 | +5 (13) | 0.65 | 7.6 | 9 | 94 | daily | paper-track |
| H_NS110_6f | -42.0 | -42.3 [-79,+9] | +77.0 [-57,+256] | +61.2 | +45/+109 | -22/+117 | +181 (14) | 0.60 | 9.4 | 8 | 98 | daily | drop (rebuild does not reproduce production) |
| H_NS111_6f | -17.4 (2) | -18.0 | -73.2 [-91,-47] | -75.8 | -63/-82 | -51/-83 | -79 (6) | 0.22 | 10.2 | 11 | 40 | drop | drop |
| H_NS112_6f | -44.0 | -44.3 [-96,+20] | +22.7 [-90,+248] | +14.6 | +239/-85 | -31/+33 | -80 (7) | 0.29 | 10.2 | 10 | 83 | fallback | drop |
| SET H_NS1xx | +2.9 | +2.4 [-31,+39] | +4.0 [-22,+34] | -5.0 | +13/-6 | +1/+5 | -3 (161) | 6.98 | 36.3 | 5 | - | drop (cons negative) | drop |

prod = production grading, every graded row at 1 unit. audited = legs re-settled and repriced (central). cons = rebuild conservative pricing. H1/H2 split at 11-21.
after choice = slates after the strategy was chosen (10-26 T1, 10-28 ALL, 11-11 C/B/D/F, 11-28 H_NS), slips in brackets. null pct = where the rebuild sits among random legs from the same pool.

## Rebuild against production, common days
- Up to 12-15 no S_ slip is identical (overlap 0.17-0.34); board_scored / final_hp for those days were rebuilt 12-15/16.
- From 12-16: S_ALL 11 of 13 identical; NS104 4/4, NS105 3/5, NS107 13/18, NS108 6/8, NS109 6/7; poor for NS106 0/6, NS110 0/5, NS101 1/6, NS102 0/6. Cause of the remaining gaps not established.

## Same structures on the x2 rankers (2 slips a day)
| ranker | 2max | 3max | 3flex | 4max | 4flex | 5max | 5flex | 6max | 6flex |
|---|---|---|---|---|---|---|---|---|---|
| p_win | -10 | -12 | -13 | -16 | -10 | -17 | -9 | -18 | -10 |
| p_win x mult | -1 | -11 | +4 | -38 | -17 | +8 | +8 | -100 | -61 |
| random legs (mean) | -38 | -42 | -34 | -59 | -41 | -57 | -41 | -80 | -57 |

## Family-wise view
About 40 Sleeper strategy names were run in production, picked from searches of 2,349 rules (S_ALL), 20,332 (T1) and 127 combo candidates.
Best rebuild, H_NS105: null p about 0.012; over 12 H_NS about 0.14, over 40 about 0.38. S_ALL p about 0.05. None survives.

## Screen status
The owner screen shows only nba_score.final_slips (no Sleeper). All these are hidden; the engines still build into the old tables.
S_ALL staked 10-30..11-18, shadow from 11-20; S_C/B/D/F staked 11-12..11-19 then shadow; T1 10-26..28; H_NS101-112 from 11-29.

## Caveats
Sleeper payouts are a model fitted to the owner's entries (5-6 picks on few entries). Oct to mid-Dec probabilities are back-filled. Samples are 7 to 128 slips.

## Definitions
nba/sleeper_live_slip_engine.py:38-39 (T1), :48 (S_ALL), :193-232 (build). nba/roi_app_live_slip_engine.py:37-43. nba/final_set.json (NS101-112), built by nba/final_live_slip_engine.py and nba/final_live.py.
