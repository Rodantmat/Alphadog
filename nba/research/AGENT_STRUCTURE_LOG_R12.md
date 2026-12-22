# AGENT_STRUCTURE_LOG_R12 (structure finder, round 12, AlphaDog NBA)

Engine: nba/research_structure_r12.py (imports R11..R6). Tables: nba_research.x_structure_r12_lines / _cells / _series.
Window: 2026-01-01..2026-12-21, 154 regular days (H1 25/26 = 95d, H2 26/27 = 59d), HO = 12-10..12-21 (11d). 1u/slip. Deflated = raw - 8 pts. Paired CIs = 7-day block bootstrap. Playoffs skipped, void-aware, placebo = outcome shuffle (3 seeds). Pre-registration lines are in the lines table at each stage start.
Primary reproduced exactly: UDBR+UDHR T.55 P3L2G6 = 3.48 spd, +17.5 (defl +9.5), 25/26 +19.6, 26/27 +13.4, HO +39.8 (n32), losing days 56%, run 6, drought 21d, DD 17.5u.

## Task 1 - cross-app mirrors: REJECT
- PP exact mirror of UD primary legs: listed 35% of slips, ROI -6.1 (25/26 -5.1, 26/27 -7.0), paired vs same slips on UD -13.2. Daily-PnL corr with UD book +0.51. PP own-line mirror -15.1.
- Sleeper/Fliff mirrors: only 4-7% of slips listed; at x0.8/0.9/1.0 ROI -10.7/-1.8/+7.1, always worse than UD (paired -14..-32). Corr +0.21.
- Combined books with cross-app leg cap 3/4: ROI +13.1/+12.7 (paired -4.4/-4.9), DD 21.8/24.8u. Cap 2 adds nothing. Per-leg exposure avg 1.8-2.2 slips (max 4).
- The primary's edge is UD lower_payout/regular line pricing; it does not transfer.

## Task 2 - line shopping (best hit_prob x payout): REJECT
UD always wins the EV choice (0 legs moved, delta 0). Own-line EV choice +17.5 vs random-assignment placebo +14.5 (EV beats placebo but equals fixed UD). Calibration: UD ex-ante EV +5.3 vs realised +17.5; PP EV -12.9 vs realised -6.1. Reverse (PP-native sets to UD): tiny n, paired +0.9/+2.4.

## Independent native books (PP/Sleeper/Fliff)
- PP natives: 4Fx3 T.57 +10.2 (13.2/1.3); 5Fx3 T.57 +18.4 (24.0/3.5); 6F T.57 +32.1 but 84% losing, run 21; 3P +8.8 (26/27 -2.4). Daily corr with UD +0.07..+0.12 (real diversification, no ROI gain).
- Portfolio UD + PP4F + PP5F (1/.5/.5): 5.11 spd, +16.2 (defl +8.2), 18.7/10.5, DD 24.5u, paired -1.4. UD + PP4F T.59 (1/1): 3.95 spd +18.6, paired +1.0.
- Sleeper native (multiplier-aware): all negative. Fliff 3P/4P +5..+13 at x1.0 only, negative at x0.9, 26/27 only, payout unconfirmed.

## Task 3 - goblin/demon, UD line types: REJECT
- Goblin: 0/38 cells positive in both seasons (mean -21.2). Demon: 7 cells positive both seasons but 83-93% losing days, HO -76..-100%.
- UD high-only pools negative; low-only unstable; "all" lines not additive (paired +0.4 [-1.8,+3.3]); +low -3.5; +high -5.3. Higher+lower PAIR slips mostly negative/tiny n (PAIR4 2H+2L T.53 +10.2/+19.0 n=91, 71% losing, CI includes 0).

## Task 4 - re-check lift: ~0
Void legs 3.3-3.4%; 8.2-8.5% of slips contain one (-13.1% vs clean +15.6% at P3L2G6). Simulated replacement lift +0.3..+0.7 (P3L2G6, CI includes 0) and -0.6..-1.2 (P4L3G8). Live recheck log has only 2026-12-22 rows (no outcomes). Verdict: operational void safeguard, no measurable ROI lift.

## Task 5 - safe 2P vs Flex lottery, high-T tiers: main positive finding
- UD 2P 24 cells mean +13.5, 17/24 positive both seasons, 54% losing days. UD 4F +14.4 (10/12). 5F +11.2. 6F +11.0 (77% losing). 3F +2.3. PP 2P -1.5 (0/8). PP 5F +13.3, PP 6F +24.7 (82% losing, run 21).
- High-T UD 2P: 2Px1 T.59 RK5 +25.9 (25.5/28.1, HO +25.0, 1.0 spd, DD 9.0u, 58% losing); 2Px3 T.59 RK3 +25.6 (22.6/45.1, 43% losing, 2.85 spd, DD 20.5u). T.61 fails (+3.0, 25/26 -9.1). Plateau T.57-.59.
- Compositions (B = 2Px2 RK5 + 4Fx1 RK3 key sr; H = same, key rav_hand_shr):

| Composition | caps | spd | ROI (defl) | 25/26 | 26/27 | HO | losing | run | DD | paired vs T.55 |
|---|---|---|---|---|---|---|---|---|---|---|
| T.55 primary | P3L2G6 | 3.48 | +17.5 (+9.5) | 19.6 | 13.4 | 39.8 | 56% | 6 | 17.5u | - |
| T.57 B+H | P3L2G6 | 3.15 | +23.4 (+15.4) | 22.8 | 26.8 | 33.3 | 49% | 6 | 29.9u | +5.9 [-14.0,+26.6] |
| T.59 B+H | P3L2G6 | 2.86 | +22.3 (+14.3) | 17.2 | 55.4 | 60.7 | 44% | 4 | 17.7u | +4.7 [-13.7,+23.2] |
| T.57 B+H | P4L3G8 | 4.42 | +28.2 (+20.2) | 28.1 | 28.4 | 42.9 (n28) | 52% | 6 | 35.2u | +10.1 [-8.3,+29.5] |
| .57 then .55 filler | P4L3G8 | 5.26 | +22.6 (+14.6) | 24.6 | 18.4 | 48.0 (n50) | 54% | 7 | 30.5u | +4.5 [-4.9,+14.5] |
| .59/.57/.55 | P4L3G8 | 5.47 | +19.1 | | | | | | | |
| G59 2Px3 only | P4L3G8 | 2.93 | +23.1 | 17.4 | 59.1 | 59.1 | 37% | 5 | 20.0u | |

- Placebo (shuffle, 3 seeds): B59 real +19.6 vs max +11.0; B57 +25.9 vs +3.2; B55 +15.5 vs -0.2.
- MC DD p95 raw/haircut-8 (stake 0.1/0.2/0.3u):
  - P3L2G6: T.55 3.8/5.1, 7.6/10.1, 11.4/15.2u; T.57 4.2/5.6, 8.5/11.2, 12.7/16.7u; T.59 2.8/3.8, 5.7/7.5, 8.5/11.3u; .59 then .57 3.0/4.1, 6.1/8.3, 9.1/12.4u.
  - P4L3G8: T.55 4.2/6.0, 8.4/11.9, 12.7/17.9u (lose-run95 10, drought95 63/90d); T.57 5.3/7.0, 10.6/14.1, 15.9/21.1u (run 9, drought 67/85d); T.59 4.4/6.1, 8.9/12.1, 13.3/18.2u (run 7, drought 78/96d); .57 then .55 4.6/6.5, 9.1/13.0, 13.7/19.5u; .59/.57/.55 4.9/6.9, 9.9/13.9, 14.8/20.8u; G59 2.8/3.7, 5.6/7.4, 8.4/11.1u (run 6); G59+B59+H59 4.3/5.9, 8.5/11.9, 12.8/17.8u.
- Observed equity drought for T.57/.59 is long (239-263d) vs 21d for T.55.
- Mixes: UD 2Px1 T.59 + w x (4F/5F) stay +25..+28 raw, DD 8.4-16.5u; + 6F lottery DD 22.9u, HO +0.6; + PP4F dilutes to +14..+19.

## Limits
11-day hold-out; the T.57/.59 grid was visible in R10 (selection risk; paired CIs vs T.55 include 0); Sleeper/Fliff payout tables unconfirmed and only 59 own-board days (26/27); re-check is simulated; goblin payout = PP Power x prod(leg mult/1.7857); slip-level CIs are too narrow given day-level dependence.

## Election table
| App | Set | Verdict |
|---|---|---|
| UD | T.55 primary P3L2G6 | stays adopted |
| UD | T.59 B+H P3L2G6 (lowest frustration) | SHADOW-strong, stake 0.2-0.3u |
| UD | T.57 B+H P4L3G8 (4.4 spd, +28.2) | SHADOW-strong / adopt-candidate, 0.2u |
| UD | .57 then .55 filler P4L3G8 (5.3 spd) | SHADOW |
| UD | G59 2Px3 | SHADOW |
| UD | line-type pools, PAIR, mirrors, shopping | REJECT |
| PP | 4F/5F T.57 native | SHADOW <=0.1u |
| PP | goblin/demon, mirror of UD | REJECT |
| Sleeper, Fliff | natives/mirrors | REJECT (shadow 0) |
| Betr | no history | REJECT |

## Next 5 ideas
1. Frozen 30-day forward test of T.57/T.59 tiers (decide adopt vs reject).
2. Log first-tip time per slip to size same-night dependence and re-check timing.
3. Confirm Sleeper/Fliff multipliers in-app before any stake.
4. Test T.57-.59 on UD 3F/4F families and a smoother T grid (.56/.58) for plateau robustness.
5. Stake-size by DD target (0.2u at T.59 gives p95 DD ~7.5u haircut).
