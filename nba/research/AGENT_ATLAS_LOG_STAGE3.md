# AGENT_ATLAS_LOG_STAGE3 - band atlas stage 3 (2026-12-23 UTC, Sonnet agent)
Engine: nba/research_atlas3_s3.py (imports the unchanged stage-1/2 engines; workflow nba-research-run.yml, one run per app/task). Tables written (only these): nba_research.x_atlas3_walk (all apps), x_atlas3_filters_p2, x_atlas3_filters_f4, x_atlas3_stops, x_atlas3_portfolio (+ x_atlas3_ud_filter from the first run, unused). Nothing else touched (no builders, production tables, other workflows).
Data: universe = legs_graded UNION legs_graded_live (live: not voided, not playoff/play-in; 12-17..12-21), same prep as stage 2 (UD version A; Sleeper/Fliff/Betr pre-10-20 history = PP-regular re-priced, derived; Sleeper/Fliff/Betr payouts unconfirmed). Hold-out = 2026-12-10..12-21 (10 playable days for UD/PP, 9 for Flex-6 sets); "new5" = 12-17..12-21 only (never seen by stage 2). All dev numbers (before 12-10) reproduce stage 2: median |diff| of dev ROI 0.1 pt (UD max 1.7 pt, SL max 8 pt on thin configs: player-id tie-break order changes when legs are added); defl ROI reuses the stage-2 placebo (null_best - null_mean) because the dev window is unchanged.

## 1. As-of walk-forward re-run, extended hold-out (x_atlas3_walk; top-30 per app by stage-2 defl ROI after the evidence filter; UD also top-127 for the frontier)
UD top-30, extended hold-out (all lines = ALL/RL, mmw ranking; ROI %, 1u/slip):
| rank | config | slips/day | dev ROI | 25/26 | 26/27 | post Nov-7 | hold-out 12-10..21 | new5 12-17..21 | losing days | run | drought | max DD | defl ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | W3 m-.03 ALL F6 x8 | 7.4 | +27.5 | +28.1 | +24.2 | +47.4 | -63.1 (8d) | -75.5 | 71% | 19 | 123 | 145 | +5.1 |
| 2 | W1 m+.03 ALL F6 x8 | 7.1 | +24.0 | +24.7 | +17.5 | +83.5 | +72.9 (6d) | -88.8 | 73% | 10 | 72 | 86 | +1.6 |
| 3 | W1 m+.03 RL F6 x8 | 7.0 | +23.6 | +23.0 | +29.2 | +104.4 | -90.8 (5d) | -100 | 73% | 10 | 92 | 131 | +1.2 |
| 4 | W3 m-.03 RL F6 x8 | 7.4 | +20.1 | +18.8 | +27.3 | +53.9 | -66.2 (8d) | -73.4 | 75% | 19 | 124 | 136 | -2.3 |
| 9 | W1 m0 RL F4 x20 | 16.7 | +5.8 | +5.6 | +7.3 | +15.0 | -41.9 (9d) | -73.9 | 56% | 7 | 113 | 105 | -9.7 |
| 10 | W3 m-.03 RL P2 x20 | 19.4 | +5.6 | +5.4 | +6.8 | +13.6 | -9.0 (10d) | -14.9 | 48% | 5 | 99 | 88 | -10.0 |
| 16 | W3 m-.03 ALL P2 x20 | 19.5 | +4.7 | +4.3 | +6.3 | +12.6 | -7.2 (10d) | -17.6 | 50% | 6 | 97 | 96 | -10.9 |
| 18 | W1 m+.03 RL P2 x20 | 17.9 | +4.6 | +3.8 | +9.3 | +17.2 | -12.7 (10d) | -15.5 | 49% | 5 | 34 | 37 | -11.0 |
| 21 | W1 m+.03 ALL F4 x8 | 7.3 | +11.3 | +10.8 | +14.4 | +32.3 | +41.3 (7d) | -4.0 | 56% | 7 | 74 | 73 | -11.1 |
| 26 | W3 m-.03 RL P2 x30 | 28.1 | +3.5 | +4.1 | +0.6 | +10.8 | -6.8 (10d) | -14.1 | 51% | 5 | 67 | 88 | -12.1 |
(all 30 rows in x_atlas3_walk, top30=true.) Reading: of the 30 UD configs only 2 are positive in the 10-day hold-out (W1 m+.03 ALL F6 x8 +73% on 6 days; W1 m+.03 ALL F4 x8 +41% on 7 days) and both are negative on the 5 genuinely new days; every P2/F4 x12-30 set is negative in the hold-out (the only 6-30 slips/day sets that are not are the x8 Flex ones above) (P2 x20 -7% to -13%, F4 x20 -20% to -45%). The 5 new days alone: P2 x20 -15%, F4 x20 -50..-74%. Dev ROI +5-6% is not confirmed out of sample; stage-2 "shadow" for P2/F4 x20 stays shadow, with a clear negative flag.
Other apps (top by defl ROI after the evidence filter; hold-out 9-10 days):
| app | best configs (dev ROI, 25/26 / 26/27, hold-out) | verdict |
|---|---|---|
| PP | P5 x8 W3 +9.2 (4.8/25.0) ho -44.4; P3 x8 W1 m+.03 +4.6 ho -10.0; hold-out mostly negative (positive only: F5 x5 W4 +21.8 with dev ROI +0.9; F6 x8 W2 m+.03 +11.6; F6 x8 W4 +2.2; F5 x8 W2 +1.7); new5 negative everywhere | reject |
| SL | F6 x20 W2 +4.5 (3.8/6.8) ho -34.8 (post Nov-7 -19.5); F6 x8 W2 +14.4 ho -41.4; P3 x5 W1 m0 +5.4 ho +16.4 (10d) | reject (Flex), P3 shadow-only (payout unconfirmed) |
| FL | F6 x8 W3 +32.5 (0.3/150.0) ho +333.7 (9d) new5 +593; W2 +32.6 ho +340; F6 x20 W2 +19.4 ho +150 | shadow only: a handful of 6/6 days drive it, payout proxy, 25/26 ~0, 26/27 native ~40 days |
| BETR | P3 x8 W1 +6.9 (8.9/0.6) ho -17.5; P3 x5 +2.8 ho -4.0 | reject (derived history, 26/27 flat) |

## 2. Filters on top of UD Power2 x20 (W3 m-.03 mmw RL) and Flex4 x20 (W1 m0 mmw RL) (x_atlas3_filters_p2 / _f4)
Filters (fixed ex ante, strictly prior-game features): mt_nodrop (not minutes-down: prior-3/prior-10 < .85), mt_up_only, rest_nob2b, rest_2d_only, ld_nohard (side-signed prior-10 mean vs line: not 'hard'), ld_easy2, ld_easy_only, combo (nodrop+nob2b+nohard). Pool is filtered before slip building (top 70 candidates, same builder). dROI = filtered minus baseline ROI over all test days (incl. hold-out), paired block-bootstrap (5-day blocks, 2000 draws) 95% CI; placebo = random thinning at the same pass rate (16 draws), p_placebo = share of placebo draws with dROI >= actual; as-of = pick the filtered or base series each day by prior cumulative ROI (>=30 days).
Base P2 x20: ROI +5.1%, 48% losing days, run 5, drought 99, DD 88, 19.4 slips/day.
| filter | pass | slips/day | ROI | dROI [95% CI] | p_placebo | hold-out | losing | run | drought | DD | as-of dROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mt_nodrop | .92 | 19.2 | +3.4 | -1.6 [-4.3, +1.0] | .88 | -1.8 | 48% | 7 | 141 | 126 | 0.0 |
| mt_up_only | .18 | 12.5 | -2.3 | -7.4 [-16, +1] | .24 | +5.5 | 56% | 10 | 216 | 126 | 0.0 |
| rest_nob2b | .80 | 18.9 | +5.0 | -0.1 [-4.3, +4.3] | .29 | +2.5 | 49% | 9 | 101 | 109 | -0.2 |
| rest_2d_only | .19 | 14.3 | -1.8 | -6.9 [-17, +3] | .24 | +45.5 | 52% | 7 | 213 | 136 | 0.0 |
| ld_nohard | .97 | 19.4 | +5.2 | +0.1 [-1.8, +2.0] | .53 | -7.5 | 47% | 5 | 92 | 93 | +0.05 |
| ld_easy2 | .75 | 19.3 | +5.6 | +0.6 [-3.4, +5.6] | .29 | -20.6 | 50% | 6 | 44 | 88 | -0.5 |
| ld_easy_only | .26 | 18.1 | -2.4 | -7.5 [-15, 0] | .41 | -24.8 | 57% | 14 | 177 | 168 | 0.0 |
| combo | .72 | 18.7 | +4.8 | -0.3 [-5.0, +4.4] | .24 | +0.7 | 48% | 10 | 49 | 98 | 0.0 |
Base F4 x20: ROI +5.2%, 56% losing, run 7, drought 113, DD 105, 16.7 slips/day.
| filter | pass | slips/day | ROI | dROI [95% CI] | p_placebo | hold-out | losing | run | drought | DD |
|---|---|---|---|---|---|---|---|---|---|---|
| mt_nodrop | .92 | 16.3 | +3.8 | -1.3 [-6.0, +2.9] | .18 | -17.5 | 56% | 5 | 84 | 84 |
| rest_nob2b | .79 | 16.1 | -1.8 | -7.0 [-13.7, -1.0] | .77 | -9.6 | 57% | 5 | 116 | 150 |
| ld_nohard | .98 | 16.6 | +5.5 | +0.3 [-1.9, +2.6] | .24 | -41.9 | 58% | 7 | 113 | 87 |
| ld_easy2 | .80 | 16.3 | +1.0 | -4.2 [-10.2, +2.2] | .35 | -30.6 | 56% | 7 | 115 | 118 |
| ld_easy_only | .30 | 12.8 | -13.1 | -18.3 [-27.5, -9.5] | .65 | -19.7 | 66% | 13 | 213 | 390 |
| combo | .71 | 15.8 | -4.4 | -9.6 [-18.4, -1.4] | .94 | +0.6 | 60% | 6 | 213 | 226 |
(mt_up_only dROI -11.2, rest_2d_only -10.6; both worse than base.) Verdict: none of the minutes-trend / rest / line-distance filters improves ROI or lowers losing days / runs / drought beyond placebo; every CI contains 0 or is negative; the as-of switch almost never selects the filtered set (dROI ~0). They are re-expressions of the trailing form already in the ranking (consistent with stage 2). REJECT as filters. ld_nohard is neutral (+0.1/+0.3, removes 2-3% of legs).

## 3. Hard daily stop and same-game cap (x_atlas3_stops)
P2 x20 base: ROI +5.1, losing 48%, run 5, drought 99, DD 88. F6 ALL x8 (W3 m-.03) base: ROI +25.1, 71%, run 19, drought 123, DD 145, hold-out -63.1.
| set | rule | slips/day | ROI | dROI [95% CI] | hold-out | losing | run | drought | DD |
|---|---|---|---|---|---|---|---|---|---|
| P2 x20 | same-game cap gd=10 (max 10 legs of one game/day) | 18.8 | +3.4 | -1.7 [-3.9, +0.6] | -14.2 | 51% | 5 | 107 | 66 |
| P2 x20 | gd=8 | 18.3 | +3.3 | -1.8 [-4.8, +1.2] | -8.2 | 52% | 6 | 129 | 102 |
| P2 x20 | gd=6 | 17.1 | +0.6 | -4.4 [-8.5, -0.3] | -12.4 | 55% | 6 | 153 | 140 |
| P2 x20 | gd=3 | 11.1 | +1.4 | -3.6 [-10, +2] | -11.1 | 51% | 11 | 169 | 131 |
| P2 x20 | no two legs of one game in a slip (gs=1) | 19.4 | +3.9 | -1.1 [-3.7, +1.4] | -11.6 | 52% | 6 | 100 | 110 |
| P2 x20 | streak pause k=4 skip 1 day | 19.4 | +4.9 | -0.2 [-1.0, +0.4] | -9.0 | 48% | 4 | 100 | 88 |
| P2 x20 | drawdown pause dd>=50u skip 3 days | 19.4 | +5.0 | -0.1 [-1.3, +1.1] | -9.0 | 49% | 5 | 100 | 74 |
| P2 x20 | drawdown throttle: half stake when dd>=50u until dd<25u | 15.4 | +5.6 | +0.5 [-1.4, +2.5] | -9.0 | 48% | 5 | 121 | 69 |
| P2 x20 | IDEAL intra-day stop at -5u (needs staggered placement by game time) | 14.5 | +7.9 | +2.8 [-0.5, +6.3] | -1.2 | 58% | 9 | 61 | 56 |
| F6 x8 | gs=1 (no two legs of one game in a slip) | 7.2 | -4.1 | -29.3 [-52, -5] | -84.0 | 78% | 21 | 123 | 124 |
| F6 x8 | gd=10 | 7.2 | +18.3 | -6.9 [-17, +2] | -63.1 | 74% | 19 | 123 | 149 |
| F6 x8 | gd=6 | 6.1 | -0.1 | -25.3 [-43, -6] | -78.8 | 79% | 19 | 152 | 175 |
| F6 x8 | streak pause k=2 skip 2 days | 7.3 | +51.3 | +26.1 [+8.8, +43.5] | -39.3 | 65% | 11 | 58 | 62 |
| F6 x8 | streak pause k=3 skip 2 | 7.4 | +33.4 | +8.3 [-4.8, +19.3] | -52.4 | 71% | 13 | 98 | 106 |
| F6 x8 | drawdown throttle dd>=48u half until <24u | 5.4 | +31.5 | +6.4 [-5.2, +18.9] | -63.1 | 71% | 19 | 123 | 99 |
| F6 x8 | drawdown pause dd>=80u skip 3 | 7.4 | +26.5 | +1.4 [0, +4.3] | -63.1 | 71% | 16 | 104 | 130 |
Reading: (a) same-game caps only cost ROI on P2 x20 (no drawdown/run gain beyond noise). On Flex6 they destroy the edge (gs=1: -4%): the +25% of the 6-pick set comes from legs that share a game (correlated hits), so it is a correlation bet, not independent legs. (b) Realisable stops (pause after losing streak, drawdown pause/throttle) are neutral on P2 x20 (dROI within +-1, CIs contain 0; the half-stake throttle cuts DD 88->69 but lengthens drought 99->121). (c) Only the IDEAL intra-day stop helps P2 (+2.8, CI includes 0) and it is not realisable: all slips of a day lock before tip-off unless placement is staggered by game start (no game-start times in this data). (d) F6 streak pause k=2 skip 2 (+26 pts, CI excludes 0) is the best of 14 rules tried on one set (multiplicity), the neighbours (k=2 skip 1 +3.4, k=3 +8) are weaker and the hold-out stays -39%: shadow note only.

## 4. Portfolio: primary + UD ALL Flex6 x8 (W3 m-.03) at stake w (x_atlas3_portfolio). Daily pnl correlation F6 vs P2 x20 = 0.59, vs F4 x20 = 0.47. Units = P2 slip 1u.
| primary | w | slips/day | ROI | 25/26 | 26/27 | hold-out | losing | run | drought | DD | worst day |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P2 x20 | 0 | 19.4 | +5.1 | +5.4 | +6.8 | -9.0 | 48% | 5 | 99 | 88 | -17.3 |
| P2 x20 | .05 | 19.7 | +5.4 | +5.8 | +7.0 | -9.7 | 48% | 5 | 99 | 93 | -17.4 |
| P2 x20 | .10 | 20.1 | +5.8 | +6.2 | +7.3 | -10.3 | 49% | 6 | 99 | 97 | -17.7 |
| P2 x20 | .20 | 20.8 | +6.4 | +7.0 | +7.8 | -11.6 | 50% | 6 | 99 | 106 | -18.5 |
| P2 x20 | .50 | 22.9 | +8.2 | +9.0 | +9.1 | -15.0 | 52% | 6 | 106 | 140 | -20.8 |
| F4 x20 | 0 | 16.7 | +5.2 | +5.6 | +7.3 | -41.9 | 56% | 7 | 113 | 105 | -17.3 |
| F4 x20 | .10 | 17.4 | +6.0 | +6.5 | +8.1 | -43.4 | 56% | 7 | 115 | 112 | -18.1 |
| F4 x20 | .50 | 20.3 | +8.7 | +9.4 | +10.8 | -47.8 | 57% | 6 | 124 | 146 | -21.2 |
Reading: ROI rises roughly linearly with w (it is the stake-weighted mix of +5% and +25%); max drawdown rises about +9u per 0.1 of Flex6 stake, longest losing run and drought do not improve (the F6 set has its own 19-run / 123-day drought). A tiny stake (w<=0.1) adds ~+0.7 pt ROI for ~+9u drawdown: no frustration benefit, only a lottery-like top-up; the hold-out gets worse with w.

## 5. Low-frustration frontier (x_atlas3_walk.pareto): maximise defl ROI, minimise losing days, longest run, drought (extended period; only configs with ROI>0)
UD Pareto front (15 of 127; defl ROI is negative for all but rank 1-2 = the stage-2 deflation says even the best are consistent with best-of-N luck):
| rank | config | slips/day | dev ROI | hold-out | losing | run | drought | DD | defl ROI |
|---|---|---|---|---|---|---|---|---|---|
| 1 | W3 ALL F6 x8 | 7.4 | +27.5 | -63.1 | 71% | 19 | 123 | 145 | +5.1 |
| 2 | W1 m+.03 ALL F6 x8 | 7.1 | +24.0 | +72.9 | 73% | 10 | 72 | 86 | +1.6 |
| 18 | W1 m+.03 RL P2 x20 | 17.9 | +4.6 | -12.7 | 49% | 5 | 34 | 37 | -11.0 |
| 65 | W1 m+.03 RL P2 x12 | 11.3 | +6.7 | -12.5 | 51% | 8 | 33 | 42 | -15.7 |
| 12 | W1 m+.03 RL F4 x8 | 7.2 | +12.0 | -40.7 | 58% | 5 | 67 | 68 | -10.4 |
| 20 | W2 m0 RL P2 x20 | 19.2 | +4.6 | -24.7 | 51% | 7 | 47 | 63 | -11.0 |
| 19 | W4 m+.03 RL P2 x20 | 19.0 | +4.8 | -31.8 | 50% | 7 | 65 | 68 | -10.8 |
| 10 | W3 m-.03 RL P2 x20 | 19.4 | +5.6 | -9.0 | 48% | 5 | 99 | 88 | -10.0 |
| 9 | W1 m0 RL F4 x20 | 16.7 | +5.8 | -41.9 | 56% | 7 | 113 | 105 | -9.7 |
Best frustration profile (in-sample selection, W1 m+.03 weights = stage-1 weights with a +3% margin): P2 x20 rank 18: drought 34 days, DD 37u, run 5, 49% losing, yet hold-out -12.7%. PP/SL/FL/BETR fronts are in x_atlas3_walk (pareto=true): PP P5 x8 / P3 x8, SL F6 x20 / P3 x12, FL F6 x8-x30, BETR P3 x8/x5; none has a positive hold-out except FL (payout proxy).

## 6. Owner table by app (ROI over all test days incl. hold-out in 'ROI all'; 1u/slip; verdict combines evidence and hold-out)
| app | structure | slips/day | ROI dev | ROI all | 25/26 | 26/27 | losing days | longest run | max DD (u) | hold-out 12-10..21 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | RL P2 x20 (W3 m-.03 mmw) | 19.4 | +5.6 | +5.1 | +5.4 | +6.8 | 48% | 5 | 88 | -9.0 (10d) | shadow, hold-out negative: do not adopt |
| UD | RL P2 x20 (W1 m+.03) | 17.9 | +4.6 | +4.2 | +3.8 | +9.3 | 49% | 5 | 37 | -12.7 (10d) | shadow (lowest drought 34d) |
| UD | RL F4 x20 (W1 m0) | 16.7 | +5.8 | +5.2 | +5.6 | +7.3 | 56% | 7 | 105 | -41.9 (9d) | reject for now (hold-out and new5 -74%) |
| UD | ALL F6 x8 (W3 m-.03) | 7.4 | +27.5 | +25.1 | +28.1 | +24.2 | 71% | 19 | 145 | -63.1 (8d) | shadow at tiny stake only; correlation bet; hold-out negative |
| UD | ALL F6 x8 (W1 m+.03) | 7.1 | +24.0 | +24.4 | +24.7 | +17.5 | 73% | 10 | 86 | +72.9 (6d), new5 -88.8 | shadow (lower run/DD than W3 version) |
| PP | REG P5 x8 (W3 m-.03) | 7.6 | +9.2 | n/a | +4.8 | +25.0 | 71% | 13 | 164 | -44.4 (9d) | reject |
| SL | REG F6 x20 (W2 m-.03) | 12.8 | +4.5 | n/a | +3.8 | +6.8 | 71% | 21 | 216 | -34.8 (9d) | reject (post-Nov-7 -19.5) |
| FL | REG F6 x8 (W3 m-.03) | 7.3 | +32.5 | n/a | +0.3 | +150.0 | 76% | 21 | 185 | +333.7 (9d) | shadow only, payout unconfirmed, few 6/6 days |
| BETR | REG P3 x8 (W1 m0) | 7.4 | +6.9 | n/a | +8.9 | +0.6 | 59% | 13 | 91 | -17.5 (10d) | reject |
No config adopts: nothing reaches both the 25-30% ROI target and a low-frustration profile with a positive extended hold-out. 6-30 slips/day exists only as UD P2/F4 at ~+5% dev ROI, now -7..-45% on the 10-day hold-out (exception: F4 ALL x8 at 7.3/day, +41% on 7 days, -4% on the 5 new days).

## Verdict list
adopt: none. shadow: UD RL P2 x20 (W3 and W1 m+.03 versions, flagged negative hold-out), UD ALL F6 x8 (tiny stake, max w 0.1), FL F6 x8 (payout unconfirmed). reject: UD F4 x20 for now, all PP / SL / BETR, minutes-trend / rest / line-distance filters, same-game caps, day-level stops (neutral to negative), F6 + primary mixing as a frustration fix.

## Next 5
1. Re-run once the hold-out has >=20 playable days (about 2 weeks of live grading) and extend with the live table automatically; the dev block is frozen so numbers stay comparable.
2. Add game start times to the pool so an intra-day stop can be tested realistically (staggered placement): the ideal -5u stop gave +2.8 pt on P2 x20.
3. Same-game correlation edge in Flex6: test explicit same-game stacks (2-3 legs of one game, Over/Over) as a designed structure instead of a by-product; gs=1 removes the +25%.
4. Confirm Sleeper/Fliff Flex payout tables; then reprice FL F6 x8 (+333% hold-out is driven by a few 6/6 days).
5. Walk-forward weight search is exhausted (W1-W4 x 3 margins); next lever is composition (slip count per day by day-quality score) rather than more weights.
