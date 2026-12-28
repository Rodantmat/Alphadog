# X2 HEAD10 R1: where is the ceiling, where is ROI lost

Run 52199810685 (success). Code: nba/research_x2_head10.py + research_x2_head10b.py. Rows: nba_research.x2_head10_out
(x2_head10_out_r1 = superseded all-lines first run). Not pushed: the 3-push limit was used by the code.
All hindsight oracles are DIAGNOSTICS, never strategies. 2026-27 has been read many times already.

## Q1 Ceilings: ROI %, top-10 legs/day, product scope. * = day-clustered 95% interval of the gap to ours excludes 0
| app season structure | ours | book close | perfect decile | perfect cell (in-sample) | actual lineup (hindsight) | minutes info 10% (simulated) | actual minutes |
|---|---|---|---|---|---|---|---|
| UD 24-25 2std | 8 | 19 | -4* | 38* | 18 | 29* | 176* |
| UD 25-26 2std | 10 | 14 | 9 | 27* | 28* | 37* | 179* |
| UD 26-27 2std | 25 | 0 | 18 | 61* | 18 | 27 | 105* |
| UD 24-25 4flex | 5 | 31 | -17* | 57* | 34 | 53* | 436* |
| UD 25-26 4flex | 11 | 35 | 20 | 60* | 55* | 62* | 429* |
| UD 26-27 4flex | 61 | 37 | 73 | 132 | 55 | 53 | 294* |
| PP 24-25 3power | -8 | 23* | -12 | 39* | 20 | 36* | 315* |
| PP 25-26 3power | -8 | 20* | -12 | 34* | 26* | 43* | 380* |
| PP 26-27 3power | -4 | -5 | 25 | 65* | 4 | 87* | 353* |
| Betr 25-26 4flex | -22 | 4 | -18 | 13* | -7 | 37* | 306* |
| Betr 26-27 4flex | -12 | 0 | 11 | 83* | 57* | 50* | 283* |
| Sleeper 26-27 2max | 7 | -14 | -7 | 33* | 5 | 35* | 146* |
| Fliff 26-27 2max | 2 | 4 | 15* | 22* | 5 | 3 | 24* |
Close paired gaps are against ours on the close-covered universe, so level differences can differ from the gaps.
N=5 and N=20 and PP 4flex are in the table.

## Q2 Elected sets, pooled, ROI points (parts sum to realised)
| set | market/payout drag | claimed edge | hit vs claim | void/DNP | pairing+luck | realised [95%] | thin-day share |
|---|---|---|---|---|---|---|---|
| UV 2-pick | +2.2 | +4.9 | +1.7 | -0.7 | +3.8 | +11.9 [5,19] | 7% |
| UV Flex-4 | +7.0 | +8.0 | +3.0 | -1.8 | +20.1 | +36.2 [16,57] | 62% |
| Fliff top-10 (26-27) | +13.1 | +2.8 | +27.1 | +0.7 | -15.8 | +28.0 [5,54] | 21% |
| Fliff favourites (26-27) | -21.0 | +4.4 | +34.3 | +1.0 | +6.7 | +25.4 [3,46] | 100% |
| PP anchor 3-Power (26-27) | -11.7 | +2.0 | +49.4 | -1.7 | -7.3 | +30.8 [-4,71] | 96% |
| PP anchor 4-Flex (26-27) | -11.6 | +2.0 | +60.7 | -2.2 | -9.0 | +39.8 [-2,86] | 95% |
| Sleeper S1 (26-27) | -0.1 | +0.6 | +3.8 | -0.3 | +0.9 | +4.9 [-13,25] | 60% |
No Betr elected set. PP anchors and Fliff favourites have NEGATIVE claimed ROI: their realised profit is hits above claim.

## Q3 15 largest calibration gaps (hit minus claimed, points; >=80 played legs)
| # | cell | n / played | gap | z | holds 26-27 |
|---|---|---|---|---|---|
| 1 | Betr U, high line, 32+ min | 1716/188 | +7.7 | 3.5 | not testable |
| 2 | UD U, low line, 20-28 | 945/242 | +6.8 | 2.8 | n/t |
| 3 | UD pts_ast U, high, 32+ | 390/88 | +6.0 | 2.3 | n/t |
| 4 | UD reb_ast U, <20 min | 863/87 | +5.6 | 3.3 | yes (+5.5 dev, +7.0) |
| 5 | Fliff steals U, high, 28-32 | 346/145 | +5.6 | 2.3 | 26-27 only |
| 6 | same, normal return (overlaps 5) | 330/141 | +5.4 | 2.2 | 26-27 only |
| 7 | Betr U, mid, 32+ | 913/111 | +4.4 | 1.7 | n/t |
| 8 | UD U, high, 32+ | 2304/434 | +4.2 | 2.3 | n/t |
| 9 | UD pra U, high, 32+ | 541/91 | +4.1 | 1.8 | n/t |
| 10 | Betr U, low, 20-28 | 654/100 | -3.9 | -1.2 | n/t |
| 11 | PP U, high, 32+ | 3989/393 | +3.9 | 2.6 | n/t |
| 12 | UD reb_ast U | 543/120 | +3.8 | 2.1 | n/t |
| 13 | PP U, mid, 32+ | 2132/178 | +3.8 | 2.2 | n/t |
| 14 | UD pts_ast U | 1180/244 | +3.7 | 2.7 | n/t |
| 15 | UD steals U, low, 20-28 | 642/96 | +3.3 | 1.6 | 26-27 only |
378 cells: 2 with |z|>3 (1.0 expected); dev-to-26-27 gap correlation -0.06. Days-since-return is "unknown" for 24-26 rows
in these cells. Log loss: close beats ours by 0.001-0.002 (24-26 UD, PP, Betr); in 26-27 ours is at most 0.0014 worse than
close/market on UD and Sleeper.

## Q4 Median slips/day available at ROI level (break-even / +30 / +45)
| app structure, 26-27 | ex-post calibrated (hindsight) | our claimed p | book close |
|---|---|---|---|
| UD 2std | 23 / 6 / 1 | 15 / 0 / 0 | 0 / 0 / 0 |
| UD 4flex | 11 / 5 / 3 | 7 / 0 / 0 | 0 / 0 / 0 |
| PP 3power | 29 / 8 / 2 | 8 / 0 / 0 | 0 / 0 / 0 |
| Sleeper 2max | 29 / 2 / 0 | 9 / 0 / 0 | 0 / 0 / 0 |
| Fliff 2max | 5 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Betr 4flex | 10 / 1 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
24-26 ex-post calibrated at +30: 0-1 median slips (UD, PP, Betr).
Realised, all slips ranked 1-30 per day: UD 2std +0.8 (24-25), +0.5 (25-26), +0.1 (26-27); PP 2power 26-27 -6;
Sleeper -10; Betr 2perfect 26-27 -10; Fliff +3. UD 26-27 top 1-5 only: about +25 (intervals include 0).

## Q5 Break-even map (leg hit %)
| set / structure | break-even | +30 | +45 | achieved 24-25 / 25-26 / 26-27 |
|---|---|---|---|---|
| UD 2std (UV) | 53.5 (26-27 51.0) | 60.9 (58.1) | 64.4 (61.4) | 54.9 / 55.2 / 58.3 |
| UD 4flex (UV) | 53.7 (50.3) | 58.4 (54.7) | 60.4 (56.6) | 55.0 / 56.7 / 58.1 |
| PP 3power, 4flex (anchor) | 55.0 | 60.1 | 62.3 | - / - / 61.6, 63.2 |
| Fliff 2max top-10 (1.95) | 52.0 | 59.3 | 62.6 | 59.2 |
| Fliff favourites (1.40) | 71.4 | 81.4 | 86.0 | 76.9 |
| Sleeper S1 (1.77) | 56.5 | 64.4 | 68.1 | 57.2 |
| Betr 4flex (top-10) | 57.4 | 62.5 | 64.8 | - / 56.1 / 57.2 |

## Missing information, ranked (top-10, ROI points)
| rank | information | UD 2std | UD 4flex | PP 3power | verdict |
|---|---|---|---|---|---|
| 1 | pre-tip minutes (explains 10% of minutes error, simulated, 24-26) | +23..24 | +48..50 | +39..49 | NOT TESTABLE: no timestamped minutes projections |
| 2 | confirmed lineup/status (hindsight, in-sample, 24-26) | +12..14 | +26..43 | +22..32 | NOT TESTABLE: no build-time lineup history |
| 3 | near-tip sharp price at app line (24-26) | +2..11 | +22..25 | +26..27 | PAPER-TRACK: log a 30-min pre-tip snapshot |
Not additive. Knowing DNPs alone: about 0. Cell repair and decile recalibration: NO GAIN.
25-30 slips/day at +30: OWNER DECISION, evidence says not supported.

## Caveats
- 26-27 sportsbooks have no "close" label (latest capture used); coverage 23-72%. For elected UV legs in 26-27 the
  close probability (0.49, 0.44) is far below market at build (0.57, 0.59) on a partial subset: unreconciled.
- Actual-minutes oracle includes in-game injuries and blowouts: unattainable.
- Checks done: break-even values match closed forms; decomposition parts sum to realised; run succeeded.
  Ceilings were not re-derived independently.
