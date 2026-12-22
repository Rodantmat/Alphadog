# ADDENDUM 70 - FINAL CANDIDATES (2026-12-22, ~12:00 Bogota). NOT CERTIFIED.
Scripts: nba/research_final_cands.py (one consistent evaluator; runs 51105414787), research_portfolio.py DUMP runs 51106295491..51106338167. All real graded legs (legs_graded), UD EQUIV 3 seasons, 1u/slip, hit_rate_est top-1 per bucket per day, distinct team+player.
Directive realignment: owner 12-20 18:04 (best positive candidates are elected even under the 25-30% target); owner 12-22 10:53/10:54/11:08 (find ROI, no killing, complete final work).

## Single-slip candidates (1 slip/day, days = days the slip is buildable)
| ID | App | Structure | Legs | Days | ROI | Units | 26/27 | Nov8+ | Last | Lose days | Run | MaxDD | Boot 5/95 | No best 5 |
| U1 | UD | Standard 2 | Under reb + Over pts | 339 | +27.0 | +92 | +70.5 (39d) | +75.0 (24d) | +25.8 | 64% | 10d | 19.5u | +11.5/+42.5 | +23.7 |
| U2 | UD | Flex 3 | U1 + Over reb | 271 | +16.6 | +45 | +53.4 | +69.6 | +10.3 | 38% | 8d | 12.4u | +5.0/+29.0 | +12.7 |
| U3 | UD | Flex 3 | U1 + Over reb_ast | 260 | +15.3 | +40 | +49.1 | +54.1 | +11.3 | 38% | 5d | 12.8u | +3.2/+27.3 | +11.2 |
| U4 | UD | Flex 4 | U1 + Over reb + Over reb_ast | 182 | +65.0 | +118 | +146.5 (23d) | +237.5 (12d) | +46.0 | 51% | 7d | 13.0u | +35.2/+96.2 | +49.3 |
| P1 | PP | Power 2 | top2 Over oreb | 49 | +28.6 | +14 | +28.6 | +45.2 | n/a | 57% | 5d | 8.0u | -8.2/+65.3 | +9.1 |
| P2 | PP | Power 3 | top3 Over oreb | 48 | +62.5 | +30 | +62.5 | +54.8 | n/a | 73% | 13d | 13.0u | 0.0/+125 | +11.6 |
| SL2/3/4 | Sleeper (derived) | Power 2/3/4 | cluster | 339/260/182 | +16.0/+37.7/+79.5 | +54/+98/+145 | | | | | | 20/20/24u | | |
| FL2/3/4 | Fliff (derived) | Power 2/3/4 | cluster | | +16.0/+27.5/+62.9 | +54/+72/+114 | | | | | | | | |
| BT2/3/4 | Betr (derived) | Perfect 2/3/4 | cluster | | +8.8/+33.8/+59.3 | +30/+88/+108 | | | | | | | | |
Derived apps price UD legs with each app's unconfirmed payout table (Sleeper CP 1.788^n x size bonus, Fliff 1.788^n, Betr Perfect 3/6/10). Daily PnL correlation SL/FL/BT = 1.00 (same legs), UD U4 vs derived 0.96, PP vs UD 0.02-0.04.

## Volume tier (UD 4-pick Flex, bucket threshold selection, caps player/game)
| Config | Slips/day | ROI 3 seasons | Honest walk-forward | Since Nov7 (WF) | Last (WF) | MaxDD (WF) |
| thr .58 N6 caps 4/8 | 5.5 | +50.6 (in-sample on older+last) | +18.9 (5.9/d) | -10.7 | -7.9 | 107u |
| thr .54 N20 caps 5/10 | 18.9 | +33.8 | +19.0 (18.6/d) | -7.9 | -6.5 | 282u |
Honest read: the +50% rests on 2024-25 legs that are in the bucket training set; walk-forward is about +19% and negative on last season and since Nov 7.

## Combined portfolios (series sum; slip-overlap rule NOT applied here - live builder must drop slips sharing 2+ players)
| Set | Slips/day | ROI | Units | 26/27 | Nov8+ | Lose days | Run | MaxDD | Worst day |
| A UD ladder (U4>U2>U3>U1) | 1.0 | +32.1 | +109 | +93.3 | +128.6 | 50% | 8d | 20u | -1u |
| D A + UD vol WF .58 N6 + PP P1+P2 | 6.4 | +21.9 | +519 | +17.1 | +18.8 | 48% | 9d | 81u | -9u |
| E D + Sleeper ladder | 7.3 | +23.8 | +644 | +27.6 | +35.5 | 52% | 9d | 98u | -10u |
| F UD ladder + UD vol WF .54 N20 + PP + SL/FL/BT ladders | 20.6 | +21.3 | +1620 | +22.0 | +25.3 | 51% | 9d | 243u | -24u |
Caveats: anchor pair/cluster chosen on all data (p_RC 0.12-0.18 after search; ranking inside family does not persist); Feb negative in both full seasons; PP oreb is 49 days of one season; derived payouts unconfirmed (Sleeper/Fliff Flex rules, Betr alt lines); same legs across apps means one bad day hits every app.
