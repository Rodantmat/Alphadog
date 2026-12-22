# AGENT ONLINE LOG - online slip-strategy research (front ONLINE), started 2026-12-22

## 2026-12-22 entry 1 - sources read and rules extracted
Sources: Stokastic (NBA pick'em correlation; PrizePicks value workflow), BettingPros (slip size/props), OddsShopper (Flex vs Power; goblin/demon), OddsReference (Underdog strategy), 4for4 (pick'em sites), Justin Bales substack.
Rules extracted -> test status:
| # | Online rule | Our test | Verdict |
|---|---|---|---|
| 1 | Pick the entry size with the lowest break-even/leg: PP 5-pick Flex (~54%/leg) beats 2-pick Power (~58%); UD 3-pick std ~55% | Already how addendum 72 is built (PP Flex5, UD 2 std + 4 flex). 3-pick flex negative 25/26, Power 2/3/4 negative 25/26 (ADD72) | confirms existing choice |
| 2 | Compare app line vs another market's line; the gap is the edge (line shopping / off-market lines 5-10%) | No sharp-book table exists in DB. Used PP vs UD regular lines as the "other market" (SQL on legs_graded, both seasons) | POSITIVE leg-level signal, see entry 2 |
| 3 | Correlation: same-team same-direction (assist+points, pace), avoid opposing/cannibal scorers; apps shade payout | SQL pairs of UD regular legs hre>=.535 (joint vs product): same-team same-side +0.3pt (25/26, n=31.9k), +1.5pt (26/27, n=773); opp same-side +0.6pt / 0.0; diff-side same-team -0.7pt | negligible (<=1pt of ~27%), reject as an edge; keep distinct-team rule |
| 4 | Goblin/demon are payout adjustments not value; check each version at its payout | PP goblin wr .647 / demon .268 in DB; owner rule: never on slip screen as regular line | not used (owner rule), reject |
| 5 | Bankroll 1-2% per entry, spread entries, flex for variance | consistent with current 1u slips; maxDD tables in ADD72 | no change |
| 6 | Line movement / injury timing | pp_line_history has no timestamps (date, pn, market, line) -> cannot test | blocked, needs timestamped snapshots |
| 7 | Blowout/pace risk for overs | no spread/total table in DB | blocked, needs odds feed |

## 2026-12-22 entry 2 - cross-app line discrepancy (UD vs PP regular lines)
fav = how much easier this app's line is than the other app's (Over: other-line minus this-line; Under: this-line minus other-line).
Leg win rate, UD regular legs, by model hit_rate_est band:
| band | fav class | 25/26 wr (n) | 26/27 wr (n) |
|---|---|---|---|
| hre .53-.56 | same line | .519 (6775) | .617 (149) |
| hre .53-.56 | fav>=1 | .519 (4997) | .576 (229) |
| hre .53-.56 | UNFAV (UD harder than PP) | .422 (261) | .414 (208) |
| hre .50-.53 | UNFAV | .468 (3989) | .530 (621) |
| hre >=.56 | UNFAV | .471 (34) | .400 (10) |
PP regular legs, hre .51-.53: unfav vs UD wr .446 (3529) / .511 (570) vs fav0-1 .549 / .518.
Raw: Over on the app with the lower line (>=1) wins .515/.517 vs .483/.470 same-line; Under on the higher-line app .541/.552 vs .517/.526. Model hre already prices ~2/3 of it.
Reading: a leg whose line is WORSE than the other app's for the same player/prop/side underperforms the model by ~10 pts in the top hre band, in both seasons. Being better by >=1 adds nothing beyond hre in 25/26.
Slip-level pool test (research_xapp.py, XM=veto vs off, regular only, other-app line avg-deduped; in-sample, same evaluator):
| Set | off ROI (25/26, 26/27) | veto ROI (25/26, 26/27) | note |
|---|---|---|---|
| UD 2-pick std x3 (T.54 RK5) | +17.0% (+12.7, +32.0) | +17.0% (+12.7, +32.0) | identical: veto touches almost no top legs |
| UD 4-pick flex x6 (T.535 RK4) | +7.5% (+2.7, +28.2) | +2.9% (+0.3, +13.9) | worse |
| PP 5-pick flex x6 (T.54 RK5) | +6.3% (-0.6, +30.9) | +7.0% (+0.3, +30.9) | +0.7pt |
Caveat: my off baselines (UD4 +7.5, PP5 +6.3) do not reproduce ADD72 (+19.4, +11.5): tiny changes in leg ordering/dedup swing ROI by 5-10 pts, so the pool evaluator is too noisy to rank a veto that touches <3% of legs. The leg-level signal is robust, the slip-level effect is unmeasurable here.
Verdict: SHADOW the veto (drop UD/PP regular legs whose line is harder than the other app's); do not claim ROI. Needs a paired design (same slips, swap only flagged legs) to price it.

## Next 5 ideas
1. Paired test: take the live final_slips legs, replace flagged legs with the next qualified leg, compare graded results (removes evaluator noise).
2. Sleeper/Fliff/Betr discrepancy vs UD/PP on 26/27 (only 2 months of data) for the same veto.
3. Add timestamped line snapshots (open vs close) to test line-movement direction; pp_line_history lacks timestamps.
4. Pull game total/spread (odds feed) to test blowout-risk veto on minutes-dependent overs and pace stacks.
5. Reproduce ADD72 baselines exactly (find why +19.4 vs +7.5) and add bootstrap CIs to every candidate.
