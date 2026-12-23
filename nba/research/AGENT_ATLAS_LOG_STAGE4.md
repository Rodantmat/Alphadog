# AGENT ATLAS LOG - STAGE 4 (same-game stacks, start times, F01, frontier, owner table)

Scripts: nba/research_atlas4_s4.py, nba/research_atlas4_s4b.py (import stage 1/2/3 unchanged). Run via nba-research-run.yml.
Tables (new only): nba_research.x_atlas4_{stacks,placebo,asof,stops,f01,front}_{ud,pp,sl,fl}, x_atlas4b_{slate,decomp,wave2}_{ud,pp,sl,fl}.
Data: legs_graded UNION legs_graded_live. Hold-out 2026-12-10..12-21 (7-10 test days per config). Dev = before hold-out. All pools as-of; stack/pool choices not tuned on hold-out. SL/FL/PP payouts: PP Flex proxy, same-game PP-style payout cuts applied conservatively. Sleeper/Fliff payouts UNCONFIRMED.

## 1. Rule verification (Underdog)
- Web (Underdog help/reviews): an entry needs >=2 different teams; same-team picks allowed but UD may cut payouts on correlated plays (documented NFL). Prediction legs cannot be in Flex. 
- Stored ud_live_slips: 676 rows, 72 with >=2 legs in one event_id. Same-game Flex paid the standard table (3/3 = 3.25, 6/6 = 25.0, 3 of 4 = 1.40). Opposing-team same-game stacks are placeable and paid standard.
- ZERO same-team slips exist in stored UD slips (about 700 checked). Same-team (s2_*) payout is UNVERIFIED -> not adoptable.
- Power max 2 picks respected (UD P2 only). Prediction legs: 2024-26 UD legs cannot be classified, stage-1 rule (version A) used.

## 2. Which stack type carries the edge (UD, F4-F6, dev ROI)
| spec | dev ROI | vs gs1 (no same game) | vs nat |
|---|---|---|---|
| o2_UU_bl (Under-Under opposing, blowout) | 9.5 | +5.5 | +1.0 |
| o2_AN (any side, opposing teams) | 9.3 | +5.1 | +0.6 |
| o2_UU | 9.0 | +5.1 | +0.5 |
| nat (stage-3 natural) | 8.8 | | |
| o2x2_AN (two pairs) | 7.8 | | |
| gs1 (no two legs one game) | 4.3 | | |
| same-team s2_* | ~ +3 | ~0 | negative |
Findings: the edge is an opposing-team same-game correlation effect. Under-Under cleanest. Same-team, points+assists same team and total-environment gating (low/high total, close) add nothing or hurt. Designed stacks do NOT beat natural selection (nat) - CIs vs nat include 0 for nearly all; they beat gs1 by +5 to +23 (CI mostly > 0). Stage-3 reproduced: nat F6 x8 ALL +25.1 dev, gs1 -4.1.
Placebo (random same-game pairs, NP=12 first pass / 40 second pass): ranking-chosen stacks beat random same-game pairs (placebo means 0-10, shuffle null -5 to -21 = house edge); structure alone gives ~+10 in RL F6. Smallest p reachable 0.077 with 12 draws. Multiplicity not fully adjusted.
Nested as-of choice of stack type: mostly picks o2_AN/o2x2_AN; hold-outs mostly negative; W3 ALL x8 as-of picks nat.

## 3. Start times / intra-day stop (task 2)
- Slate (250 days): median tip spread 210 min; 34% of UD days have two feasible waves (early start <= t0+90, late >= +90+150min game length).
- Realisable stop (slips placed in lock order, skipped if settled loss <= -L, L=3/5/8/12): skip_share 0.000, stagger_share ~0 in every app. All slips lock before the first game ends.
- Tip-window wave builders (60/120 min) just cut slips/day (3-5) and swing ROI wildly (UD F6 nat 18.2 -> -13 to -25; F4 RL nat 5.1 -> 17.5, CI includes 0); stops add nothing on top.
- Designed two-wave builder (wave2): usable days only 0-5% of days (UD a3x2_AN 4-5%, PP ~0-1%), stop skip_share 0, d_vs_nostop 0.0 everywhere. 
- Oracle (non-realisable) stop shows +1.5 to +9 ROI (UD F6 RL nat 18.2 -> 19.7, o2_UU 22.4 -> 26.9): that is look-ahead and must not be used.
VERDICT: intra-day stop REJECT (infeasible with real start times); not a loss-limit tool.

## 4. F01 effective-independent-bets cap (task 3), cap quantile 0.5 and 0.7
| app | n cfgs | bind share | mean dROI | mean DD change % | placebo DD p | CIs > 0 |
|---|---|---|---|---|---|---|
| UD | 13 | 0.55 | -0.24 | +2.5 | 0.59 | 0 |
| PP | 12 | 0.14 | +0.20 | -0.5 | 0.40 | 1 |
| SL | 10 | 0.12 | -0.28 | +1.0 | 0.54 | 2 |
| FL | 11 | 0.16 | -0.01 | +1.0 | 0.55 | 3 |
Typical rows: UD F6 nat ROI 18.2 -> 19.1 (CI -0.6..2.4), DD 136 -> 137; PP F6 o2_AN 16.2 -> 16.3. Only exception UD P2 o2_AN DD 36 -> 33 (p 0.02, one cell of 13, not corrected). VERDICT: REJECT (same as gap-audit F01): no drawdown or ROI change versus permutation placebo.

## 5. Owner table by app (qualified: days>=100, 25/26>0 and 26/27>0, slips/day>=2, CI vs gs1 > 0; best by dev ROI; hold-out 12-10..12-21)
| app | structure / spec | slips/day | ROI all | 25/26 | 26/27 | hold-out (days) | new5 | losing days % | longest run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD (RL) | P2 o2_AN x8 | 7.8 | +14.4 | +15.6 | +17.0 | -23.5 (9) | -15 | 49 | 8 | 52 | shadow |
| UD (RL) | F4 a3_UU x12 | 10.6 | +15.0 | +15.6 | +13.0 | -8.5 (8) | +16.5 | 56 | 7 | 45 | shadow |
| UD (RL) | F4 a3_AN x12 | 10.8 | +14.1 | +14.8 | +10.5 | +10.4 (9) | -7 | 55 | 7 | 47 | shadow (best hold-out) |
| UD (ALL) | F4 o2x2_AN (W1) x12 | 9.9 | +13.5 | +12.8 | +17.4 | +73.4 (4) | -100 | 52 | 5 | 31 | shadow, lowest DD, vs nat +5.2 CI [0.3,17.4] |
| UD (RL) | F6 o2_UU x8 | 7.5 | +22.4 | +19.1 | +38.4 | -33.0 (7) | +27.9 | 72 | 11 | 74 | shadow (high variance) |
| UD (RL) | F6 s2_UU x20 same-team | 12.1 | +18.1 | +21.6 | +5.5 | -72.4 (7) | -66 | 61 | 11 | 132 | reject (unverified payout, hold-out bad) |
| PP | F5 o2_AN W1 x8 | 7.6 | +9.0 | +9.0 | +5.9 | +23.4 (8) | -66 | 60 | 8 | 53 | shadow (vs nat +3.2, CI incl 0) |
| PP | F6 o2x2_AN W3 x8 | 7.3 | +20.0 | +17.9 | +28.2 | +17.8 (7) | -79 | 75 | 18 | 116 | shadow, vs nat F6 +32 CI [12.5,52.9] (nat F6 is -12) |
| PP | F6 o2_UU x12 | 10.2 | +8.5 | +0.1 | +47.9 | -33.6 (7) | -77 | 73 | 13 | 206 | reject |
| SL (unconfirmed payout) | F6 o2x2_AN W3 x8 | 7.4 | +40.6 | +31.6 | +45.7 | +165.5 (8) | +376 | 74 | 12 | 53 | shadow only (vs nat +14.3 CI [5.8,53.6]; hold-out from few 6/6 days) |
| SL | P3 o2_AN x5 | 4.9 | +22.1 | +20.8 | +25.9 | +26.9 (10) | +17.7 | 47 | 6 | 37 | shadow (lowest frustration, vs nat +8.2 CI [5.0,28.8]) |
| FL (unconfirmed payout) | F6 nat W2 x5 | 5.0 | +66.2 | +12.6 | +163.3 | +562 (9) | +985 | 79 | 28 | 95 | reject/shadow: history driven by a few big days, longest run 28 |
| FL | F6 o2_AN_lt W2 x12 | 7.8 | +40.8 | +15.3 | +60.3 | +171 (7) | +431 | 73 | 10 | 77 | shadow |
All are dev-selected from a large grid: ROI is in-sample for the choice; hold-out is the only out-of-sample view and has 4-10 days. No adopt: none is positive in both seasons AND hold-out AND beats nat with CI > 0 AND placeable-proven.

## 6. Low-frustration frontier (with stacks)
Lowest losing-day share/run among qualified: SL P3 o2_AN x5 (47%, run 6, DD 37, +22 ROI); UD P2 o2_AN x8 (49%, run 8, DD 52, +14); UD F4 o2x2_AN ALL W1 x12 (52%, run 5, drought 23, DD 31, +13.5). Frustration drops with F4/P2/P3 and opposing-team pairs; F6 stacks keep 70-80% losing days. 

## 7. Verdicts
- Opposing-team same-game stacks (UU/AN): SHADOW. The edge is real versus no-same-game (gs1), but is not distinguishable from natural selection (nat) and hold-out is mixed.
- Same-team stacks: REJECT (never evidenced in stored slips, payout unknown, weaker).
- Environment gating (low/high total, blowout, close): REJECT (no consistent gain).
- Intra-day stops: REJECT (infeasible, tips cluster; 0-5% two-wave days).
- F01 exposure cap: REJECT.
- Sleeper/Fliff: figures not usable for staking until payouts confirmed.

## 8. Next 5 ideas
1. Place a small UD paper/live set of opposing-team same-game Flex slips (F4 o2x2_AN, P2 o2_AN) to confirm payouts, and one same-team slip to test payout cuts.
2. Rerun placebo with 500 draws on the 5 shadow configs for real p-values and a family-wise correction.
3. Measure the stage-3 nat edge versus stack decomposition on pure pair counts (1 vs 2 vs 3 pairs) with matched slips per day.
4. Confirm Sleeper and Fliff Flex/Power multipliers in-app, then recompute SL/FL rows.
5. Test correlation-aware leg selection (choose pairs by as-of residual correlation by game environment) instead of random opposing pairs; extend hold-out as days accrue (re-check on 2027-01-15).
