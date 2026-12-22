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

## 2026-12-22 entry 3 - round 2: exact baselines, paired flag tests, feeds, late re-check (scripts nba/research_online2_paired.py, research_online2_feedprobe.py)
### 1. Baselines reproduced EXACTLY by running nba/research_pool_slips.py itself (run ids 51151010784, 51151017800) and by my paired script's BASE row
| Set | slips | ROI | 25/26 | 26/27 | losing days | run | max DD |
|---|---|---|---|---|---|---|---|
| UD 4-flex x6 (T.535 RK4) | 1108 | +19.4% | +11.7% | +50.5% | 58% | 6d | 31.1u |
| PP 5-flex x6 (T.54 RK5, regular) | 1106 | +11.5% | +8.9% | +21.2% | 63% | 6d | 52.8u |
| UD 2-std x3 (T.54 RK5) | 631 | +17.8% | +11.1% | +41.3% | 37% | 5d | 22.0u |
Round-1 research_xapp.py gave +7.5/+6.3 because its SQL differs (join + different row order => different tie-breaks in the greedy fill). Rule: any new test must keep the research_pool_slips legs SQL text byte-identical and add features by separate lookups (done in research_online2_paired.py; BASE row matches to the unit).
### 2. Correction to round 1: a spread/total table EXISTS
nba_market.game_lines_snapshots (label morning, h2h/spreads/totals, many books, 2025-10-21 .. 2026-12-22, both seasons, plus event_game_map event_id->game_id). nba_market.game_lines_closing has 25/26 only (ends 2026-06). Pool-leg coverage with morning spread+total: UD4 2889/3367, PP5 3737/4365, UD2 2227/2620. So blowout/pace was testable now.
### 3. Paired test (same slips; swap = replace flagged leg by next best unflagged leg under the same team/player/cap/share rules, drop = remove the slip). Delta = units on the changed slips only; CI = day bootstrap
Leg-level inside the pool (flagged wr vs rest wr, 25/26 | 26/27):
| Flag | UD4 | PP5 | UD2 |
|---|---|---|---|
| Over & abs spread>=11 | .524(126) v .549 | .607(28) v .555 | .517(60) v .553 |
| Over & abs spread>=11, 26/27 | .625(8) | .500(2) | .600(5) |
| Over & abs spread>=9 | .505(198) v .551 ; 26/27 .643(14) | .628(43) ; .600(5) | .484(91) v .555 ; .625(8) |
| Over & total<=Q25(225) | .514(148) v .550 ; .605(38) | .472(36) ; .700(10) | .535 ; .591 |
| Over, not starting today but started >=70% of last 10 (role demoted) | .452(42) v .550 ; .583(12) | .300(10) ; .667(3) | .458(24) ; .400(5) |
| Under, starting today but started <=30% of last 10 | .591(198) ; .491(53) | .518(309) v .559 ; .547(75) | .569(174) ; .521(48) |
| UD line harder than PP (regular) | n=2 / 8 | n=8 / 0 | n=2 / 6 |
Blowout/pace flags flip sign between seasons (25/26 flagged legs worse by 2-5 pts, 26/27 flagged legs BETTER, n small): not a stable edge.
Slip-level, whole-set results (base row first):
| Set | variant | slips | ROI | 25/26 | 26/27 | lose days | run | max DD | delta units on changed slips (CI95) |
|---|---|---|---|---|---|---|---|---|---|
| UD4 | base | 1108 | +19.4 | +11.7 | +50.5 | 58% | 6 | 31.1 | |
| UD4 | blowout Over>=11 swap | 1078 | +19.0 | +12.9 | +43.3 | 59% | 7 | 26.9 | -10.1 (-49,+29) |
| UD4 | Over>=9 swap | 1054 | +18.3 | +12.6 | +40.9 | 59% | 7 | 27.8 | -21.9 (-83,+33) |
| UD4 | low-total Over swap | 1058 | +18.5 | +11.0 | +50.7 | 59% | 7 | 29.8 | -19.3 (-83,+44) |
| UD4 | role-demoted Over swap (52 slips, 30 days) | 1103 | +21.0 | +14.1 | +49.2 | 58% | 7 | 31.8 | +17.0 (-18,+49) |
| UD4 | blowout11 + role-demoted swap | 1071 | +21.6 | +16.6 | +41.8 | 58% | 7 | 26.9 | +16.4 (-35,+65) |
| UD4 | UD line harder than PP, swap (12 slips) | 1106 | +20.5 | +11.8 | +56.8 | 58% | 6 | 31.1 | +11.6 (+4,+24) 6 days |
| PP5 | base | 1106 | +11.5 | +8.9 | +21.2 | 63% | 6 | 52.8 | |
| PP5 | blowout Over>=11 swap (11 slips) | 1102 | +10.8 | +7.9 | +21.2 | 64% | 7 | 53.4 | -8.8 (-27,+2) |
| PP5 | role-demoted Over swap (8 slips) | 1106 | +11.8 | +9.1 | +21.2 | 63% | 6 | 52.8 | +2.4 (0,+6) 5 days |
| PP5 | PP line harder than UD, swap (16 slips) | 1106 | +12.3 | +9.9 | +21.2 | 64% | 6 | 52.8 | +8.8 (-3,+28) 8 days |
| PP5 | role-promoted Under swap (423 slips, 38%) | 1018 | +16.5 | +17.2 | +14.3 | 60% | 9 | 43.4 | +40.8 (-46,+133) |
| UD2 | base | 631 | +17.8 | +11.1 | +41.3 | 37% | 5 | 22.0 | |
| UD2 | any flag with n>=10 (blowout11 any-side swap) | 625 | +12.2 | +3.9 | +41.9 | 38% | 5 | 29.0 | -36.1 (-86,+9) |
| UD2 | role-promoted Under swap (169 slips) | 631 | +12.8 | +4.0 | +44.2 | 38% | 3 | 32.5 | -31.3 (-88,+21) |
All other flags touch <3% of UD2/PP slips (2-16 slips) and cannot be priced. No variant has a CI excluding 0 except the 6-8 day cross-app swaps (n too small). Dropping instead of swapping always lowers units (it removes winning slips as often as losers).
### 4. No-late-recheck exposure (important evaluator bias)
nba_research.legs_graded contains ZERO DNP rows (join to player_game_log: 0 rows with min 0/null in 1.41M UD+PP legs) and the pool needs a log row, so the evaluator is an ORACLE on who played: every DNP/void leg is silently replaced by the next-best played leg. Board DNP rate in nba_market.board_outcomes: 3.1% (2025 rows), 4.0% (2026 rows). Model: each leg voids independently with prob p, void shrinks the slip to the (n-1) structure (same payout tables, refund if <2 legs left):
| Set | p=0 (oracle) | p=2% | p=3.5% | p=5% | lost ROI at 3.5% |
|---|---|---|---|---|---|
| UD4 | +19.4 (11.7/50.5) | +18.1 | +17.2 (10.0/46.3) | +16.4 | -2.2 pts |
| PP5 | +11.5 (8.9/21.2) | +10.8 | +10.2 (7.6/19.4) | +9.6 | -1.3 pts |
| UD2 | +17.8 (11.1/41.3) | +17.1 | +16.6 (10.4/38.5) | +16.1 | -1.2 pts |
So a real late re-check (replace the scratched leg with the next-best leg before lock, or place only after lineups) is worth +1.2 to +2.2 ROI pts, and ADDENDUM72 live ROI should be read ~1-2 pts lower if slips are placed before final inactives. (Max DD and loss runs barely move.)
### 5. Free feeds reachable from a GitHub Actions runner (probe run 51152122420)
| Feed | Status | Use |
|---|---|---|
| nba_market.game_lines_snapshots (own DB, morning, multi-book) | exists | blowout/pace at build time, no new feed needed |
| ESPN site.api.espn.com .../basketball/nba/scoreboard | 200, 0.2s, no key; spread + over/under per game (single book) | cross-check / refresh of spread+total at T-90 |
| ESPN .../basketball/nba/injuries | 200, 1.3MB, 113 entries with status + timestamp | timestamped injury snapshots (round-1 blocker #6) |
| official.nba.com injury-report PDFs (118 links, PDF 200) | 200 | authoritative status, needs pdf parse; hourly in the afternoon, final ~90 min pre-tip |
| rotowire.com lineups page | 200 HTML | starter confirmation ~30-60 min pre-tip; scraping ToS risk, shadow only |
| cdn.nba.com liveData odds/scoreboard | 403 from Actions | blocked |
| The Odds API (key in secrets; free plan 500 credits/mo) | events call returned non-JSON (quota or key state not checked) | already feeds the morning snapshots; do not add calls |
Proposed feed: no new odds feed is needed for blowout/pace (own snapshots cover it); add ONE timestamped table (nba_research.x_online_status: snapshot_ts, source, player, status) filled by ESPN injuries + scoreboard at ~T-120/T-60/T-30 min on game days. That enables the only idea in this round with a consistent leg-level sign (role demotion) to be forward-tested instead of back-fit.
### 6. What sharp pick'em / props players do about minutes and late checks (online, WebFetch of 2 pages; short)
- deucescracked guide: minutes are the foundation; check coach rotation, point spread and injury report; recheck the injury report late because status "often changes within hours of tip"; confirm the final inactive list before placing; most books void a prop if the player does not play.
- Action Network (blowouts vs props): blowouts hurt mainly the stars-over legs and multi-leg parlays; bench-player props also fail when starters sit; pros model minutes (PointsBet trader: algorithm plus manual foul/rotation adjustments).
Best idea tested = the role check (starter today vs trailing-10 starter rate), because it is exactly the late information.
### Verdicts
| Idea | App | Numbers | Verdict |
|---|---|---|---|
| Cross-app harder-line veto (swap) | UD, PP | UD4 +1.1 pts, PP5 +0.8 pts, UD2 +1.2 pts; touches 4-16 slips; leg n=2-8 | SHADOW (unpriceable, keep logging) |
| Blowout veto on Overs (spread>=9/11/13), swap | UD4/PP5/UD2 | UD4 -0.4/-1.1 pts, PP5 -0.7, 26/27 sign flips (.60+ flagged) | REJECT |
| Low-total Over veto | UD4/PP5/UD2 | -0.9 / +0.1 / -0.4 pts | REJECT |
| High-total Under veto | all | UD4 +3.9 pts but PP5 -2.6, UD2 -2.7 | REJECT |
| Role-demoted Over veto at lineup time (swap) | UD4 / PP5 / UD2 | +1.6 / +0.3 / 0 pts; 25/26 +2.4 pts, 26/27 -1.3 pts on UD4; legs n=96 pooled wr ~.45 vs .555 | SHADOW (forward-test once timestamped lineups exist; consistent sign, tiny n) |
| Role-promoted Under veto | PP5 | +5.0 pts but 26/27 -6.9 pts; UD sign opposite (UD2 -5.0) | REJECT |
| Late re-check (replace scratched leg / place after final inactives) | UD4 / PP5 / UD2 | worth +2.2 / +1.3 / +1.2 pts ROI vs no re-check at 3.5% void rate | ADOPT (operational rule; also re-state ADD72 as oracle) |
| New free feed | - | ESPN scoreboard+injuries and NBA injury PDF reachable | ADOPT feed x_online_status (timestamps), shadow use |

## Next 5 ideas
1. Build x_online_status snapshots (ESPN injuries/scoreboard every 30 min on game days) and forward-test role-demotion and questionable-status veto live.
2. Re-run ADD72 with a non-oracle evaluator: include legs of players who DNP (needs board_outcomes joined to legs_graded) so ROI includes true voids.
3. Same paired test on Sleeper/Fliff/Betr (26/27 only) for the role and blowout flags.
4. Minutes-projection feature (trailing minutes x spread x rest) as a continuous veto instead of binary flags.
5. Bootstrap CIs on the four ADD72 candidate sets (day-block) before any adoption.
