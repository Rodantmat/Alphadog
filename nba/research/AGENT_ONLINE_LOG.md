# AGENT ONLINE LOG - online slip-strategy research (front ONLINE), started 2026-12-22

> Round 6 (entry 7): see nba/research/AGENT_ONLINE_LOG_ENTRY7.md (cron fix, live injury feed, availability layer, flags, idea tests).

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

## 2026-12-22 entry 4 - round 3: NON-ORACLE evaluator, late re-check, x_online_status feed, forward-test design
Scripts (all in repo nba/): research_nonoracle.py (evaluator; run 51161580607), research_online_status.py (feed; run 51155667229). Table created: nba_research.x_online_status.
### 1. Non-oracle evaluator (research_nonoracle.py)
Method: candidate board = legs_graded rows + rows of nba_score.board_roi that never got graded for the same app/date (hre identical on 100% of matched rows, so ranks are the live ranks). Extra rows = 17,438 UD and 48,160 PP (2025-07..2026-12-16): DNP (no player_game_log row) and ungraded-with-log-row (pushes). Ranks by hre are computed on the FULL board, qualification (qb) is taken from graded legs exactly as ADD72, slips are fixed at placement with the same greedy/cap/share rules, void legs (DNP or push) are removed and the slip downgrades (UD Flex4->3-leg Flex payout with real mm of survivors, PP Flex5->Flex4 table, UD2 std / n<2 legs -> refund). Team for graded legs = log row only (ADD72 rule), for DNP legs = nearest known team. ORACLE row reproduces ADD72 to the unit (UD2 631 / UD4 1108 / PP5 1106 / SL5 proxy 860 slips). SL5/FL5 proxy = UD regular legs priced with the PP Flex table (T.53 RK7 x10), as final_slips_build does; no Sleeper/Fliff-specific data.
Real void exposure on slip legs: UD2 2.5% (DNP 2.1%), UD4 2.9% (2.4%), PP5 2.1% (1.4%), SL5 2.0% (1.7%); slips hit by a void: UD2 4.6%, UD4 9.9%, PP5 8.3%, SL5 8.5%. (Round-2 assumed 3.5%/leg: too high for top-ranked legs.)
| Set | variant | slips | ROI | 25/26 | 26/27 | lose days | run | max DD |
|---|---|---|---|---|---|---|---|---|
| UD2 std x3 | ORACLE (=ADD72) | 631 | +17.8 | +11.1 | +41.3 | 37% | 5d | 22.0u |
| | NON-ORACLE no re-check | 632 | +18.3 | +10.0 | +47.1 | 38% | 5d | 21.0u |
| | re-check 75% of DNP known | 632 | +17.5 (5-seed mean) | +10.4 | +42.1 | 38% | 5d | 21.8u |
| | re-check 100% | 632 | +17.5 | +10.9 | +40.5 | 37% | 5d | 22.0u |
| UD4 flex x6 | ORACLE | 1108 | +19.4 | +11.7 | +50.5 | 58% | 6d | 31.1u |
| | NON-ORACLE no re-check | 1121 | +16.8 | +9.0 | +47.8 | 60% | 6d | 30.1u |
| | re-check 75% | 1121 | +16.6 (mean) | +8.4 | +49.1 | 59% | 6d | 30.8u |
| | re-check 100% | 1121 | +17.0 | +9.0 | +48.8 | 58% | 6d | 31.2u |
| PP5 flex x6 | ORACLE | 1106 | +11.5 | +8.9 | +21.2 | 63% | 6d | 52.8u |
| | NON-ORACLE no re-check | 1106 | +11.5 | +7.7 | +25.1 | 62% | 6d | 55.7u |
| | re-check 75% | 1106 | +11.3 (mean) | +7.0 | +26.3 | 62% | 6d | 57.9u |
| | re-check 100% | 1106 | +11.1 | +6.9 | +25.8 | 62% | 6d | 58.9u |
| SL5/FL5 proxy x10 | ORACLE | 860 | +13.2 | +12.0 | +18.0 | 68% | 10d | 38.8u |
| | NON-ORACLE no re-check | 880 | +9.7 | +8.1 | +16.7 | 66% | 10d | 47.9u |
| | re-check 75% | 880 | +10.6 (mean) | +9.2 | +16.6 | 66% | 10d | 47.1u |
| | re-check 100% | 880 | +11.1 | +9.4 | +18.4 | 66% | 10d | 46.2u |
| UD2+UD4 | ORACLE | 1739 | +18.8 | +11.5 | +47.0 | 54% | 6d | 41.0u |
| | NON-ORACLE no re-check | 1753 | +17.4 | +9.4 | +47.5 | 55% | 6d | 36.5u |
| | re-check 100% | 1753 | +17.2 | +9.7 | +45.6 | 53% | 6d | 38.3u |
| All four | ORACLE | 3705 | +15.3 | +10.8 | +32.6 | 53% | 6d | 94.5u |
| | NON-ORACLE no re-check | 3739 | +13.8 | +8.6 | +33.9 | 52% | 6d | 105.9u |
| | re-check 100% | 3739 | +14.0 | +8.8 | +33.6 | 52% | 6d | 102.4u |
Day-block bootstrap (ROI pts): NON-ORACLE minus ORACLE: UD2 +0.5 [-2.6,+3.2], UD4 -2.6 [-6.5,+1.0], PP5 +0.1 [-4.0,+4.0], SL5 -3.5 [-8.3,+0.4]. Re-check(100%) minus no re-check: UD2 -0.8 [-3.6,+2.6], UD4 +0.3 [-2.1,+2.9], PP5 -0.4 [-2.6,+1.8], SL5 +1.4 [-0.3,+3.2].
Reading: the oracle overstates ROI by ~1.4-1.5 pts on the UD pair and the 4-set total, 2.6 pts on UD4, 3.5 on SL5, ~0 on UD2/PP5 (noise +-4). Round-2's +1.2..+2.2 "value of late re-check" is NOT reproduced with real voids: re-check recovers +0.2 on UD2+UD4 and the 4-set total (all CIs span 0), because the replacement leg is a lower-ranked leg and a Flex downgrade (n-1 table) is cheap. Only SL5 (+1.4) shows a hint. Losing days / run barely move; max DD unchanged +-5u (PP5 DD slightly worse after re-check, noise). Pushes are counted as voids and cannot be re-checked.
Realistic live ROI (use no-re-check numbers, since lineups are not re-checked live today): UD2 +18.3 (noisy), UD4 +16.8, PP5 +11.5, SL5/FL5 +9.7, UD pair +17.4, 4-set +13.8; in-sample on both seasons as ADD72.
### 2. x_online_status (verified)
Table nba_research.x_online_status (id, snapshot_ts, source, kind, game_date, event_id, team, player, status, detail, spread, total, tip_ts, src_ts), insert-only. research_online_status.py snapshots ESPN scoreboard (kind=line: home/away abbr in team/player, home spread, total, tip_ts, game state) and ESPN injuries (kind=injury: team, player, status, comment, ESPN item date). Verified run 51155667229 (12-22 20:00 UTC): 3 line rows (WSH-TOR, OKC-DET, GS-DAL with spread/total/tip) + 113 injury rows over 29 teams, 34 rows carry a game_date (teams playing that day; others keep full team name). Manual dispatch only, no cron. Limits: ESPN has no starters or minutes, single book, injury item date is the news date not the status time (snapshot_ts is the timestamp that matters).
### 3. Forward-test design: role-demoted Over veto (pre-registered)
- Flag definition (frozen): Over leg of a qualified bucket, player NOT starting today but started >=70% of last 10 games. Primary sample = ALL pool candidates of the 4 sets (not only chosen slip legs) to get power; secondary = chosen slip legs.
- Why not just wait on slips: round-2 flagged legs n=96 pooled (wr ~.45 vs .555 base) and ~0.46 flagged chosen legs/day. Detecting .45 vs .555 at 80% power, one-sided 5% needs ~140 flagged legs = ~300 days on slip legs alone; on the whole candidate pool (>=3-4x more flagged legs) ~75-100 days. Interim look at 45 days only for harm (flagged wr must not exceed base).
- Timestamps: x_online_status snapshot at ~T-120/-60/-30 before first tip of the slate (manual dispatch or a Claude scheduled task that triggers the workflow), written before the P3/final_slips build at 22:20 UTC. The starter flag itself is NOT available from ESPN pre-game: sources are (a) realized starter from nba_stats.player_game_starter_status after the game (measures the flag outcome, not a pre-game signal), (b) pre-game proxy built from the snapshots: own status Questionable/Doubtful/Probable, or a top-5-minutes teammate listed Out (role change both ways), (c) Rotowire projected lineups as a SHADOW capture only (one fetch per slate, ToS risk, not for production). Test (b) as the live-usable version; (a) stays the ground truth for the flag.
- Decision rule, fixed before data: adopt as a swap rule only if flagged legs' wr is lower than unflagged by >=5 pts with 90% one-sided CI excluding 0 on >=100 flagged pool legs AND the paired slip delta (swap vs keep) is >=0 in both calendar halves; otherwise reject. Log weekly: n_flagged, wr_flagged, wr_rest, paired delta units.
- Also log from the same snapshots: timestamped spread/total drift (snapshot vs own morning snapshot) and DNP-rate by status class (Questionable DNP rate) to price the re-check properly.
### Verdicts (round 3)
| Idea | Numbers | Verdict |
|---|---|---|
| ADD72 numbers are oracle | real void exposure 2.0-2.9% legs; ROI gap UD pair -1.4, 4-set -1.5, UD4 -2.6, SL5 -3.5, UD2/PP5 ~0 (+-4) | RESTATE ADD72 (use no-re-check table above) |
| Late re-check at lock | +0.2 on UD pair and 4-set, CIs span 0 (UD4 +0.3, SL5 +1.4, UD2 -0.8, PP5 -0.4) | NOT PROVEN, low priority (round-2 +1..2 pts not reproduced) |
| x_online_status feed | created and verified | ADOPT (shadow logging) |
| Role-demoted Over veto | forward test pre-registered above | SHADOW |
## Next 5 ideas
1. Dispatch x_online_status at T-120/-60/-30 daily for 3 weeks, then measure DNP rate by ESPN status class (Questionable/Doubtful) and whether a pre-lock exclusion of Questionable legs beats the oracle gap.
2. Add a Questionable/Doubtful veto at build time as a paired test on the 4 sets using x_online_status once ~40 slates exist.
3. Re-run the pool evaluator with push handling per app rules (UD push -> mm 1.0 leg, PP push -> n-1) separate from DNP to see if pushes explain the SL5 gap.
4. Day-block bootstrap CIs on the 4 candidate sets themselves (the NON-ORACLE gaps show +-4 pt noise on ROI).
5. Sleeper/Fliff real board DNP/void behaviour (only 2 months in legs_graded) before trusting the SL5/FL5 proxy.

## 2026-12-22 entry 5 - round 4: continuous status feed, online research (new data), minutes-projection model (scripts nba/research_online4.py, nba/research_online_status.py; workflow .github/workflows/nba-online-status.yml; results table nba_research.x_online4_out tags r4b, r4c)
### 1. Status feed is now continuous (new workflow nba-online-status.yml, writes ONLY nba_research.x_online_status)
Cron (UTC): evening 21:35, 22:05, 22:35, 23:35 daily (first tips 23:00-00:30 UTC; 22:05 sits before the 22:20 final-slips build) + weekend afternoon 15:20/16:20/17:20 (Sat/Sun) + Dec 25 / Jan 1 / Jan 18 afternoons; manual dispatch defaults FORCE=1. The script gates itself (GATE=150: writes only if a not-yet-started game tips within 0..150 min, else exits in ~10 s before any DB/pip work; psycopg installed lazily only when writing). A meta row (kind=meta, status=min_to_first_tip, detail=minutes) is written per snapshot so each snapshot is classifiable as T-120/-60/-30. Verified: forced run 51163883205 succeeded (3 lines + 115 injuries, table 235 rows/2 snapshots, job ~15 s).
Cost estimate: <= ~4 runs/day evening + ~3 weekend afternoon = ~150 runs/month, each ~1 billed Linux minute (checkout sparse + setup-python + 1 HTTP call; non-game-day / out-of-window runs exit in ~10 s but bill 1 min) = ~150-200 min/month, ~5-7% of the 3,000 min included in the $4 plan; DB growth ~115 injury rows x ~4 writing runs/day = ~14k small rows/month. Not touched: any other workflow or production table. Known limits: ESPN has no starters/minutes and a single book; a game that tips >150 min after a cron slot is simply not snapshotted at that slot (the next slot catches it).
### 2. Online research: what public modelers use that we lack (WebSearch/WebFetch; Parallel search had no credit)
Sources read: RotoGrinders "Key inputs in an NBA projection system" and "Accurately predicting minutes", OddsShopper "make your own NBA projections", OddsIndex injury guide, arXiv "Who fills the gap? role similarity and teammates' minutes when NBA players are ruled out" (2611.34688), Stokastic minutes/usage/pace page, deucescracked/Action Network (rounds 2).
- Minutes is the master variable (OddsShopper: +2 min moves a rebounds projection 5.5 -> 6.6). Baseline = 0.65-0.75 x season minutes + 0.25-0.35 x last-5; then adjust for (i) injuries/teammates out (largest factor), (ii) role change from last-5 usage/minutes (ignoring blowout-inflated bench spikes), (iii) blowout: from |spread| 7 each extra point cuts projected minutes ~1.5% (RotoGrinders rule of thumb), (iv) matchup by eye.
- Usage: turnover-adjusted usage x minutes (RotoGrinders weights FPPG 50-55%, minutes 20-25%, usage 15-20%, team total 10-14%, DvP 5-10%, pace 5-10%). Market blend (model/market 50/50 or 75/25) is the standard sharp step.
- arXiv: teammates absorb more minutes if more similar in 3PA/AST/REB rates (~1.1 min per SD of similarity) but similarity does not detectably improve minutes forecasts (partial R2 0.45% vs 3.4% for reference minutes and headroom): the allocation of vacated minutes is hard to forecast, consistent with our result below.
- Timing: books move within minutes of confirmed news; most adjustment in first 15-30 min; late-tip status 60-90 min pre-tip. NBA injury report due 5 PM ET prior day, updates through ~90 min pre-tip.
Availability in our DB (checked): minutes/rest/schedule/spread/total: yes both seasons. Usage % (nba_stats.player_game_log_usage): yes, history complete. Teammate-out: redistribution_factors / availability_training / injury_asof_pick exist ONLY to 2026-04-14 (25/26 + 24/25), nothing for 26/27 pre-game; realized absences from player_game_log (post-game = oracle upper bound). Shot quality, tracking, on/off asof tables start 2026-09/10 (26/27 only) so cannot satisfy the two-season rule. Market-move: nba_score.ud_leg_clv ends 2026-04-12 and 26/27 board_snapshots has morning (~16:10 UTC), window (~19:38 UTC), close (~19:40 UTC) i.e. window-close only 2 min apart.
### 3. Leg-level residual screen (inside qualified UD pool, T.535 RK<=5: 3,436 legs = 844 Over / 2,592 Under, 212 days; plus WIDE pool T.50: 17,979 legs)
Residual = won - hre centred per (side, prop, line_type, season). 90% day-block bootstrap CI (1000). PASS = n>=100/50 per season, same sign and >=1 pt both seasons, CI excludes 0. NULL CALIBRATION: random 3-bin features pass 6/60 = 10% of cells, so ~10% passes is chance.
Real pass counts: qualified pool 3 of 41 cells (7%), WIDE pool 5 of 46 (11%) => the feature set as a whole is indistinguishable from noise. Pooled effect in pts of hit rate (flagged minus rest of the same side); n25/26 | n26/27 effects in brackets:
| Feature (side, bin) | Qualified pool | Wide pool | Reading |
|---|---|---|---|
| usg shift L5/L20 down (Under) | -4.9 [-8.9,-0.9] (-5.1 | -4.3) PASS | -1.3 [-3.4,+1.0] | shrinks in wide pool; sign consistent, selection fragile |
| usg shift up (Over) | -5.5 [-12.9,+2.1] (-8.4 | +6.3) | -0.5 | no |
| teammates out realized (oracle) big (Under) | +2.5 [-0.8,+5.9] | -2.1 [-3.7,-0.5] PASS | sign flips between pools: no |
| star (28+ min) teammate out (Over) | -3.8 [-9.9,+2.4] | -0.8 | no |
| teammates out AS-OF status, big (Under) | +5.2 [+1.4,+9.2] 25/26 only | -0.0 | only one season, vanishes in wide pool |
| rest differential / opp b2b / home-stand / road-trip depth | all |eff|<=3.6, CI spans 0 except away-early Over -6.2 (-3.6 | -15.0) / wide -3.0 (-2.9 | -3.7) | = plain away-game Over penalty, known from rounds 1-2 |
| market move pick->close against (Under) | -0.9 | -3.8 [-6.0,-1.5] 25/26 only (n=2,221), placebo p=0.00 | strongest single leg-level hit but one season (feed ends 2026-04) |
| minutes model dm_pre <= -12% (Over) | -6.0 [-14.9,+2.8] (n=84) | -5.5 [-10.0,-0.7] (-5.1 | -9.9) PASS | adverse sign as theory says |
| minutes model dm_pre >= +12% (Under) | +8.5 [+1.0,+16.0] (+10.5 | +3.5) | +4.5 [+1.1,+8.2] (+4.6 | +4.1) PASS | OPPOSITE of theory: Under legs the model expects to play MORE win more (not a veto, possibly a boost) |
### 4. Minutes-projection model (non-oracle, walk-forward)
Ridge (numpy) refit monthly on all earlier player-games from 2024-10; features: L10/L5/L3/L30 minutes, L10 sd, rest gap/b2b, team games missed, home, morning spread |s|, blowout excess over 7, favourite, total, interactions m10 x blowout/|s|, starter flag; spread missing before 2025-10-21 (indicator). Test: 32,940 player-games 2025-11..2026-12.
| MAE minutes | all | bench <20 | rot 20-28 | starter 28+ | 25/26 | 26/27 |
|---|---|---|---|---|---|---|
| L10 mean | 5.10 | 5.81 | 5.14 | 4.21 | 5.09 | 5.11 |
| 0.75xL30+0.25xL5 (public rule) | 5.18 | | | | | |
| ridge PRE (usable at lock) | 4.88 (-4.3%) | 5.49 | 4.91 | 4.15 | 4.90 | 4.83 |
| ridge TM (+realized teammate vacated minutes = oracle) | 4.94 | 5.27 | 5.04 | 4.44 | 4.96 | 4.87 |
The model improves L10 by ~0.2 min MAE (consistent in both seasons); the oracle teammate-out information does NOT help overall (helps bench -0.5, hurts starters +0.3): vacated-minute allocation is not forecastable with these features, matching the arXiv result.
Slip-level paired tests (qualified buckets as ADD72, swap = veto, demote = move to the end; units = sum of changed-day unit differences; CI 90% day bootstrap; placebo = 30 random flags with the same prevalence among the eligible legs):
| Rule | Set | flagged legs | ROI (base) | 25/26 | 26/27 | dUnits [90% CI] | placebo mean / p90 | verdict |
|---|---|---|---|---|---|---|---|---|
| both sides adverse dm_pre>5/8/12% veto | UD2 | 531/324/172 | +9.6/+10.5/+11.7 (+17.8) | +4.0 / +5.4 / +4.7 | +29.7 / +28.8 / +36.3 | -52 / -46 / -39 (CIs exclude 0 on the negative side) | -32/-24/-18 | REJECT (Under legs with higher projected minutes are winners) |
| same, UD4 | UD4 | 707/424/224 | +24.6/+25.7/+22.4 (+19.4) | +10.3/+14.4/+12.4 | +90.7/+73.8/+64.2 | +4 / +42 / +25 [-90,+93 ... -51,+132] | -49/-20/-4 ; p90 -3/+51/+43 | noise (slips drop to 887-1,065) |
| Over-only dm_pre <= -5% veto | UD4 | 310 | +23.7 (+19.4) | +16.5 (+11.7) | +53.3 (+50.5) | +30.4 [-22,+79] | -17.0 / +15.5 | SHADOW |
| Over-only dm_pre <= -8% veto | UD4 | 182 | +23.2 | +15.7 | +53.3 | +34.3 [-10,+76] | -18.6 / +15.6 | SHADOW |
| Over-only dm_pre <= -12% veto | UD4 | 84 | +22.5 | +15.4 | +51.2 | +31.5 [-2.9,+69.6] | -15.7 / +3.3 | SHADOW (best vs placebo; sign positive in both seasons; lose days 57%, run 7 vs 6, DD 31.7 vs 31.1) |
| Over-only dm_pre <= -5/-8/-12% | UD2 | 183/112/49 | +17.8..+18.0 | +11.1 | +41.3..+42.4 | +0.9 / 0 / 0 | | no effect (0-3 slips touched) |
| Over-only dm_tm (oracle teammates) <= -5/-8/-12% | UD4 | 421/291/163 | +18.9/+17.0/+19.6 | | | -27 / -40 / -4 | | REJECT (oracle info worse than PRE) |
| usg shift down Over veto | UD2 / UD4 | 109 / 205 | +18.0 / +16.3 | | | +1.0 / -43 | | REJECT |
| opp b2b Under veto | UD2 / UD4 | 438 / 495 | +15.6 / +15.1 | | | -14 / -73 | | REJECT |
Base rows reproduce ADD72 exactly (UD2 631 slips +17.8, UD4 1,108 slips +19.4).
Caveats: the Over-only rule touches 84-310 legs (~8% of UD4 slips), CI at 90% includes 0 for -5% and -8% variants, only ~50 days of 26/27, qualification is in-sample for base and variant alike (so the pair is clean), the minutes model itself is walk-forward (no outcome leakage), spread data for the model starts 2025-10-21.
### Verdicts (round 4)
| Idea | Numbers | Verdict |
|---|---|---|
| Continuous x_online_status feed | workflow verified, ~150-200 min/month | ADOPT |
| Usage-rate shift (L5/L20) | qualified Under down -4.9 pass, wide -1.3 CI spans 0; slip veto UD4 -43 | REJECT |
| Teammate-out minutes (oracle, realized) | no effect on MAE overall, leg effects sign flips by pool, Over-only veto UD4 -4..-40 units | REJECT (and as-of version has no 26/27 data) |
| Schedule spots (rest diff, opp b2b, road trip, home stand) | all within noise except away-game Over penalty (known) | REJECT |
| Market move pick->close (UD) | Under against -3.8 [-6.0,-1.5] 25/26 only; no 26/27 feed | NEEDS FEED (retest after ~40 slates with lock-time snapshots) |
| Minutes model, both-side veto | UD2 -39..-52 units | REJECT |
| Minutes model, Over-only veto dm_pre<=-5..-12% | UD4 +30..+34 units vs placebo p90 +3..+16; both seasons up; UD2 0 | SHADOW (candidate for adoption at ~100 more days) |
| Minutes model as ranker boost for Unders (dm_pre>=+12%) | leg +4.5 [+1.1,+8.2] both seasons, but slip effect not yet tested | NEXT |
## Next 5 ideas
1. Test Under boost/priority for dm_pre >= +8/+12% (rank bump among qualified Unders) and Over veto jointly, walk-forward, UD2/UD4, with placebo.
2. Backfill timestamped injury status for 26/27 from NBA official injury-report PDFs (reachable from Actions) so teammate-out can be tested as-of in both seasons; keep adding live from x_online_status.
3. Rebuild ud_leg_clv for 26/27 and store pick-time vs lock-time UD lines (add a UD line snapshot to the T-60 slot); then test the move-against veto (Under -3.8 pts in 25/26).
4. Add a quantile/count-model minutes (starter indicator from player_game_starter_status now complete: 108k rows) and per-player minute-variance (sd10) to flag fragile Overs.
5. Replace hre with a model-vs-market blend test (50/50 and 75/25 per OddsShopper) using market_consensus p_over per player/line.


## 2026-12-22 entry 6 - round 5: feed schedule check, minutes veto/boost on exact v3.5 framing, injury-report backfill, consensus + cross-app slip tests (scripts nba/research_online5.py, 5b, 5c, 5d, research_online5_inj.py, research_online5_injprobe.py; outputs nba_research.x_online5_out tags r5_t2a, r5_t2b, r5_t5, r5b, r5b7, r5b3, r5c, r5d; new table nba_research.x_online_inj)
### Framing (all slip tests below)
v3.5 builder logic replicated on nba_research.legs_graded (UD and PP): bucket qualification = pooled n>=60 and v=avg(won*MM)>=T with 26/27 veto (n>=15, v<T); rank/sort key K=coalesce(hit_rate_d,hit_rate_est)*MM (UD) / hre (PP); greedy fill, player cap 2, distinct team, share<=1; 3 slips/day. Sets: UD4x3 T.545 RK4, UD2x3 T.54 RK5, UD4r/UD2r T.55 regular+lower_payout (RK4/RK5), PP5x3 T.55 regular RK5. Void-aware: each leg voids with prob 3.5% independently, expected profit by exact enumeration of void subsets with the builder shrink tables (UD flex steps one table down, PP drops a tier, <2 legs = refund). Paired = same candidate pool, veto = flagged leg removed (next best fills), boost = key x1.03/1.06 or flagged first; delta = sum of per-day expected units, day-block bootstrap (2000), 20 placebos of random flags with equal prevalence among eligible legs. IN-SAMPLE: qualification uses all days of both seasons for base and variant alike (pair is clean, level is not). Base ROIs are higher than ADD72/v3.5 notes (UD4x3 +30.2, 26/27 +93.8) because only 3 slips/day, K-sorted and oracle on who played; use deltas, not levels.
Base rows (void 3.5%): UD4 +30.2 (25/26 +12.4, 26/27 +93.8, lose 59%, run 7, DD 25.4u, 621 slips); UD2 +20.7 (+11.5/+52.1, 43%, 7, 23.8u, 636); UD4r +32.0 (+24.3/+74.2, 56%, 12, 26.7u, 553); UD2r +24.4 (+18.8/+44.1, 42%, 4, 21.0u, 634); PP5 +4.6 (-1.8/+26.9, 72%, 15, 38.2u, 588).
### 1. Status feed (task 1)
Workflow .github/workflows/nba-online-status.yml is on main. Table at 21:38 UTC on 12-22: 235 rows, 2 snapshots (20:00 and 20:37, both MANUAL dispatches: 113+115 injury rows, 3+3 line rows, 1 meta row min_to_first_tip=202 -> first tip ~00:00 UTC). No scheduled row yet: first cron slot is 21:35 UTC (GitHub cron lags 5-20 min); see the addendum line at the end of this entry for the confirmation check. Slot analysis for a 00:00 UTC first tip: 21:35 = T-145, 22:05 = T-115 (the T-120 bucket), 22:35 = T-85, 23:35 = T-25 (the T-30 bucket); there is NO slot near T-60 (23:00). Recommend one more cron '5 23 * * *' (T-55). Weekday first tips of 23:00 UTC (Fri) shift every bucket 60 min earlier, fine.
### 2. Minutes model veto/boost on exact v3.5 framing (task 2); dm_pre = (walk-forward ridge minutes - L10)/L10 (MAE 4.92 vs L10 5.13)
| Rule | Set | flagged | ROI after | 25/26 | 26/27 | lose | run | DD | dUnits 95% CI (90%) | dU 25/26 / 26/27 | placebos >= actual |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Over dm<=-5% veto | UD4 | 300/844 | +40.5 | +15.5 | +130.0 | 56% | 7 | 18.5 | +62.6 [+2.2,+128.9] (+12.4,+117.5) | +14.7 / +47.9 | 1/20 |
| Over dm<=-8% veto | UD4 | 184 | +35.3 | +14.8 | +108.6 | 56% | 7 | 17.3 | +30.5 [-4.1,+66.1] | +11.5 / +19.0 | 5/20 |
| Over dm<=-12% veto | UD4 | 107 | +33.2 | +15.3 | +97.3 | 56% | 7 | 17.3 | +17.6 [-6.8,+43.4] | +13.8 / +3.7 | 7/20 |
| Over dm<=-5/-8/-12% veto | UD2 | 300/184/107 | +23.6/+24.1/+22.9 | +12.7/+14.8/+13.8 | +60.7/+56.2/+54.0 | 42-43% | 5-7 | 20.6-27.6 | +18.4 [-17,+56] / +21.9 [-2.5,+52] / +14.1 [-7,+39] | + / + | 14/7/5 of 20 |
| Over dm<=-5/-8/-12% veto | UD4r (T.55 reg+lower) | 68/35/18 | +29.1/+31.0/+33.7 | +21.5/+24.0/+27.1 | +71.5/+69.3/+69.3 | 55-58% | 12 | 25.6-26.2 | -17.6 / -6.4 / +8.4 (all CI span 0) | -/-/+ ; -/-/- | 14/9/3 of 20 |
| Over dm<=-5/-8/-12% veto | UD2r | 68/35/18 | +22.8/+23.1/+23.8 | +16.6/+17.1/+17.9 | +44.1 | 40-41% | 4 | 21.0 | -10.5 / -8.2 / -4.0 | 25/26 negative | 17/17/17 of 20 |
| Under dm>=+8% boost b03/b06/first | UD4 | 491/3434 | +19.6/+21.1/+34.7 | | | | | | -66.3 [-133,-3] / -56.9 / +27.7 [-70,+119] | first: +46.2 / -18.5 | 18/17/4 of 20 |
| Under dm>=+12% boost b03/b06/first | UD4 | 323 | +26.9/+28.1/+37.3 | | | | | | -21.2 / -13.6 / +43.7 [-40,+128] | first: +56.3 / -12.6 | 13/12/1 of 20 |
| Under dm>=+8/+12% boost (3 variants) | UD2 | 651/416 | +14.0..+19.9 | | | | | | -5..-43 (all CI span 0) | mostly - | 11-15 of 20 |
| Under dm>=+12% boost b03/b06/first | UD4r | 223 | +28.9/+31.3/+33.7 | | | | | | -16.7 / -4.0 / +9.6 | first: +7.0 / +2.6 | 17/12/3 of 20 |
| Under dm>=+12% boost b03/b06/first | UD2r | 227 | +23.5/+24.8/+23.8 | | | | | | -6.2 / +2.4 / -4.3 | mixed | 13/8/4 of 20 |
| JOINT Over<=-12% veto + Under>=+12% boost | UD4 / UD2 / UD4r / UD2r | | +30.4 / +20.8 / +32.3 / +24.7 | | | | | | +0.4 / +0.4 / +1.1 / +1.7 | mixed | no placebo |
Leg level, UD4 Over dm<=-5%: 25/26 flagged wr .563 vs rest .488 (flagged BETTER), 26/27 .413 vs .437. Flagged Under dm>=+12% win more in 25/26 (.610 vs .565) but not in 26/27 (.569 vs .628). Placebo means for Over-vetoes are positive (+6.6..+12) in the UD4/UD2 pools: removing ANY Over from these pools helps (known away/Over penalty), so only the rank among placebos matters.
Reading: the one 95% CI that excludes 0 (UD4 -5%: +62.6 [+2.2,+128.9], placebo rank 1/20) does not strengthen as the flag tightens (-8%: 5/20, -12%: 7/20, round-4 hre-keyed pool had its best at -12%), does not replicate on UD2 (14/7/5 of 20), on T.55 reg+lower_payout (UD4r -17.6/-6.4/+8.4, UD2r negative) and has the wrong sign at leg level in 25/26. Under boost: negative for rank bumps, "flagged first" is positive on UD4 in 25/26 only (+46..+56 vs -13..-19 in 26/27) and negative on UD2.
### 3. NBA official injury reports backfilled (task 3)
Fetchable from Actions (urllib, UA header): ak-static.cms.nba.com/referee/injury/Injury-Report_YYYY-MM-DD_<time>.pdf (WebFetch/sandbox are blocked; Actions are not). Two filename regimes: 2025 files are hourly (..._05PM.pdf has header "05:30 PM"); from ~Jan 2026 quarter-hours (..._05_15PM.pdf, header 05:15 PM, no on-the-hour files). Text comes out of pdfplumber with spaces stripped (BostonCeltics, Brown,Jaylen, HarperJr.,Ron) and wrapped reasons; parser handles it (verified on 2025-12-04/05 and 2026-12-18/19 vs the PDF). Rule used: per game date, latest report with header time <= 5:15 PM ET (always before the 22:20 UTC build; the 25/26 hourly "05PM" files were excluded because their header is 5:30 PM). Heavy parallel fetching got throttled (403) in the first passes; reruns with 1-3 workers filled the gaps. Result: nba_research.x_online_inj (insert-only, own table): 18,217 rows over 270 game dates (2025-10-21..2026-12-22), statuses Out/Questionable/Doubtful/Probable/Available + reason, covering both seasons from ONE consistent source (no 26/27 gap any more). Name match to roster: unmatched rows are almost all two-way/G-League "Out" names. Tests: nba/research_online5b.py (tags r5b / r5b7 / r5b3 = teammate "freshness" none / 7d / 3d: teammate counts only if he played within N days, otherwise long-term absences swamp the flag at 76% prevalence).
| Rule | Set | flagged | ROI after | 25/26 | 26/27 | lose | run | DD | dUnits 95% CI (90%) | dU 25/26 / 26/27 | placebos >= actual |
|---|---|---|---|---|---|---|---|---|---|---|---|
| own Questionable/Doubtful veto | UD2 | 177/5414 | +23.2 | +12.6 | +59.3 | 42% | 7 | 23.8 | +15.8 [-16.6,+53.9] | +5.4 / +10.3 | 3/20 |
| own Questionable/Doubtful veto | UD4 | 132/4167 | +27.6 | +13.1 | +79.5 | 58% | 7 | 21.0 | -17.2 [-70,+25] | +3.1 / -20.3 | 16/20 |
| own Probable veto | UD4 / UD2 | 95 / 118 | +29.4 / +20.5 | | | | | | -6.3 / -1.0 | | 10/20 |
| FRESH (<=7d) star(>=24 L10 min) teammate Out/Doubtful, Over veto | UD2 | 265/5414 | +25.4 | +14.2 | +63.6 | 44% | 7 | 23.8 | +29.9 [-10.1,+75.9] (-4.4,+67.6) | +13.5 / +16.4 | 2/20 |
| same, <=3d | UD2 | 162 | +25.6 | +15.7 | +59.7 | 43% | 7 | 23.8 | +31.4 [-5.6,+74.8] (+0.1,+66.4) | +20.5 / +10.9 | 0/20 |
| same, <=7d / <=3d | UD4 | 265 / 162 | +30.4 / +33.9 | +9.7 / +10.7 | +105.6 / +117.1 | 59% | 7 | 26.0 | -0.7 / +20.8 [-26,+78] | -13.5,+12.8 / -8.5,+29.3 | 8 / 4 of 20 |
| FRESH star teammate Out, Over boost b03 | UD4 / UD2 | | +25.1 / +24.0 | | | | | | -32.2 [-61,-7] / +21.0 [-3.4,+56] | | 20/20 / 3/20 |
| FRESH star teammate Out, Under veto | UD2 / UD4 | | +6.5..+11.8 / +21.9..+30.2 | | | | | | -56.8 [-129,+18] / -90.4 [-174,-4] / -69.3 / -7.3 | negative 25/26 | 20/20 |
| FRESH star teammate Out/Doubtful any side veto | UD2 / UD4 | 2163 / 1641 | +7.3 / +22.5 | | | | | | -85.9 [-172,+6] / -83.2 | | 19/20 |
| FRESH >=18m teammate Out x2+ veto | UD2 / UD4 | 922 / 701 | +14.9 / +21.8 | | | | | | -37.7 / -58.7 | negative both seasons | 19/20 |
| star teammate Questionable veto | UD4 / UD2 | 1118 / 1446 | +26.5 / +13.6 | | | | | | -39.4 / -45.9 | | 13/20 / 18/20 |
Leg level (both seasons): Overs with a fresh star teammate out win LESS (UD pool: .512 vs .564 in 25/26, .534 vs .574 in 26/27; <=3d: .500 vs .564 / .533 vs .573) - usage boost is already priced in by the line and the pool's selection; Unders with a fresh star teammate out win MORE (.591 vs .546 / .632 vs .549), so any "teammate out" veto on Unders or on both sides is harmful (UD2 -57..-90 units). Only "star teammate out -> veto Over" has the right sign in both seasons on UD2 (+13.5/+16.4 and +20.5/+10.9, placebos 2/20 and 0/20, 90% CI touches 0), but UD4 is flat to mixed, so this is a SHADOW candidate, not an adoption.
### 4. Online research and testable ideas (task 4)
Read (WebSearch/WebFetch): Stokastic Kalshi-vs-DFS-pickem (projection-first, compare to the price at each venue, break-even 2.67% for 6-pick power, ~54.7%/leg; pick the widest gap), OddsShopper why-pickem-projections-change (entry volume moves lines, a move toward you means you beat the close, each line point is ~4-5 pts of win probability for a mid-20s scorer, compare to de-vigged consensus), deucescracked back-to-back page (market already adjusts for rest; no blind fades), Stokastic projection page (adjustable minutes and usage, re-price after late scratches; de-vigged consensus of 20+ books followed to tip), RotoGrinders/arXiv minutes pieces already cited in entry 5. legionreport hit-rate page is robots-blocked. Parallel search remains out of credit.
Testable now, tested here: (a) closing-line / market proxy: sportsbook consensus window snapshot (~19:38 UTC, before the build), nba_market.market_consensus, both seasons (212 + 60 days); (b) market move pick->close: ud_leg_clv still ends 2026-04-12, 26/27 not testable; (c) pace/total, rest, travel, usage, minutes news: already rejected in entries 3-4, minutes redone in section 2; (d) sharp-vs-public splits: no data source.
Consensus results (research_online5c.py, tag r5c; 5d = leg-level gradient, tag r5d). Equal-line legs only (UD line == consensus main line); side probability p = consensus de-vigged P(side) at that line.
Leg-level gradient, WIDE UD pool (T.50 RK5, n=15,823 equal-line legs): wr by p bucket <.45 .478 | .45-.50 .504 | .50-.52 .524 | .52-.55 .554 | .55-.60 .563 | >=.60 .617 (monotone, both seasons: 25/26 .483..616, 26/27 .467..632). FLAG p<.50: wr -5.3 pts [-7.0,-3.6] (25/26 -5.2 [-7.1,-3.3], 26/27 -4.0 [-8.6,+0.4]); BUT value (won*MM) diff only -0.9 [-2.6,+0.7]: UD's own multipliers already price the market disagreement. UD regular only: wr diff -2.0 [-4.6,+0.6]; PP regular: +0.9 [-1.5,+3.2] (no signal). So the market says our leg is weaker, the leg does win less, and the app payout already compensates on UD non-regular lines.
| Rule | Set | flagged | ROI after | 25/26 | 26/27 | lose | run | DD | dUnits 95% CI (90%) | dU 25/26 / 26/27 | placebos >= actual |
|---|---|---|---|---|---|---|---|---|---|---|---|
| equal line, consensus side p<.52 veto | UD2 | 1380/3182 | +28.7 | +18.0 | +65.6 | 41% | 7 | 19.6 | +50.0 [-5.3,+107.9] (+3.9,+98.6) | +31.9 / +18.1 | 2/20 |
| equal line, consensus side p<.50 veto | UD2 | 929 | +25.7 | +15.2 | +61.4 | 42% | 7 | 19.6 | +31.6 [-7.1,+72.8] (-1.9,+65.9) | +18.4 / +13.3 | 3/20 |
| equal line, consensus side p<.50 veto | UD4 | 823/2360 | +37.4 | +19.1 | +115.8 | 56% | 8 | 17.1 | +33.4 [-74.7,+142.1] | +31.4 / +2.0 | 3/20 (slips 592 vs 621) |
| equal line, p<.52 veto | UD4 | 1161 | +27.8 | +15.4 | +86.2 | 58% | 8 | 16.7 | -28.5 [-147,+83] | +12.9 / -41.4 | 12/20 |
| equal line, p<.50 / .52 veto | PP5 | 580 / 1293 | +8.4 / +12.3 | +0.6 / +3.0 | +36.7 / +52.9 | 71 / 62% | 13 / 11 | 43.8 / 42.9 | +20.9 / +30.1 [CI +-50..+118] | +10.8,+10.1 / +19.6,+10.5 | 7 / 6 of 20 |
| UD line easier than consensus, boost b03 / first | UD4 / UD2 | 273 / 421 | +27.2 / +32.5; +19.9 / +12.4 | | | | | | -18.9 / +14.1; -5.4 / -53.0 | | 15,5 / 10,7 of 20 |
| UD line harder than consensus veto | UD4 / UD2 | 70 / 83 | +24.9 / +20.0 | | | | | | -33.7 / -4.2 | | 20 / 17 of 20 |
| consensus side p>=.55 boost b03 / first | UD4 / UD2 / PP5 | | | | | | | | UD4 -0.6 / -76.0; UD2 -4.2 / -89.5; PP5 +38.0 / +71.3 [-6.8,+153] | PP5 first +63.6 / +7.7 | 5,2 of 20 (PP5) |
| no-consensus legs veto | UD4 / UD2 / PP5 | 1918 / 2383 / 1832 | +19.9 / +13.8 / -2.9 | | | | | | -85.6 / -44.4 / -37.6 | | not informative |
Reading: the consensus-disagreement veto on UD2 is the only slip-level result with BOTH seasons positive, 90% CI excluding 0 at p<.52, 2-3/20 placebos beating it and a monotone leg-level gradient; but it is a veto of 43% of the pool, the effect is value-neutral at leg level (priced in by multipliers), UD4 and UD2r/UD4r (not tested for consensus) are not supportive, and ~20 consensus cells were tried. Verdict SHADOW with a pre-registered rule below.
### 5. Cross-app line differences at slip level (task 5; research_online5.py TASK=5, tag r5_t5)
Overlap is thin: among UD regular pool legs the PP line matches 1,267 same / 308 UD easier / only 3 UD harder (UD4 pool, n=4,278 legs; 2,700 have no PP regular line for that player/prop/side); Sleeper 122 same / 80 easier / 1 harder, Fliff 168 / 31 / 5 (26/27 only: Sleeper/Fliff boards exist 54 days). The "harder-line veto" therefore touches 1-7 legs and cannot be priced (dU 0.0 to -1.2). Boost "own line easier than another app":
| Rule | Set | flagged | ROI after | 25/26 | 26/27 | lose | run | DD | dUnits 95% CI (90%) | dU 25/26 / 26/27 | placebos >= actual |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD line easier than PP, boost b03 | UD4 | 308/1578 | +30.4 | +5.2 | +120.4 | 59% | 7 | 28.8 | +1.3 [-59,+68] | -34.9 / +36.2 | 8/20 |
| UD line easier than PP, boost b03 / first | UD2 | 309 | +20.3 / +10.4 | +11.0 / -3.0 | +52.1 / +56.2 | 44% / 45% | 7 | 23.8 / 36.3 | -2.7 / -65.5 | | 13 / 15 of 20 |
| UD line easier than Sleeper, boost b03 | UD4 | 80/203 | +36.3 | +12.4 (no board) | +121.7 | 57% | 7 | 25.4 | +37.9 [+2.8,+88.9] (+6.8,+79.4) | 0.0 / +37.9 | 1/20 |
| UD line easier than Fliff, boost b03 | UD4 | 31/204 | +36.8 | +12.4 (no board) | +124.0 | 57% | 7 | 25.4 | +41.1 [+7.5,+93.6] (+10.4,+84.2) | 0.0 / +41.1 | 0/20 |
| UD line easier than Sleeper / Fliff, boost b03 | UD2 | 82 / 33 | +21.2 / +20.7 | | +54.3 / +52.1 | 42-43% | 7 | 23.8 | +3.1 [0,+9.4] / 0.0 | 0 / +3.1 | 3 / 11 of 20 |
| boost "first" (any of the above) | UD4/UD2 | | | | | | | | UD4 -33.8 / -70.3 / -41.2; UD2 -65.5 / -34.5 / +6.3 | | |
| PP line easier than UD, boost b03 / first | PP5 | 421/1596 | +11.0 / +4.5 | +6.3 / -2.0 | +27.8 / +27.6 | 70% / 71% | 10 / 15 | 40.9 / 50.9 | +38.1 [-27.8,+106] / -0.1 | +36.9 / +1.2 | 4 / 18 of 20 |
| PP line harder than UD, veto | PP5 | 21/1596 | +4.6 | | | 72% | 15 | 38.9 | +0.1 [-4.8,+5.4] | | 9/20 |
Leg level: the Sleeper/Fliff-easier legs win .625/.645 vs pool v .618: no leg-level edge, the slip gain comes from 80/31 legs in ~50 days of 26/27 (can never satisfy the two-season rule, 12 cross-app variants tried, 2 CI excl 0). UD-vs-PP "easier" legs: wr .534 (25/26, n=281) and .630 (26/27, n=27) vs pool .559/.571: no support. Verdict: Sleeper/Fliff-easier boost SHADOW (26/27 only, small n); everything else REJECT.
### Verdict table (round 5)
| Rule | App / structure | ROI after (base) | 25/26 | 26/27 | lose days | run | max DD | dUnits 95% CI | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Over minutes veto dm<=-5% | UD4x3 T.545 | +40.5 (+30.2) | +15.5 | +130.0 | 56% (59) | 7 | 18.5 (25.4) | +62.6 [+2.2,+128.9], placebo 1/20 | REJECT as builder veto (fails on -8/-12%, UD2, T.55 sets; wrong leg-level sign); log dm_pre only |
| Over minutes veto dm<=-12% | UD4x3 | +33.2 | +15.3 | +97.3 | 56% | 7 | 17.3 | +17.6 [-6.8,+43.4], 7/20 | REJECT |
| Over minutes veto dm<=-5% | UD2x3 T.54 | +23.6 (+20.7) | +12.7 | +60.7 | 42% | 5 | 27.6 | +18.4 [-17,+56], 14/20 | REJECT |
| Over minutes veto dm<=-12% | UD4r T.55 reg+lower | +33.7 (+32.0) | +27.1 | +69.3 | 55% | 12 | 25.7 | +8.4 [-5.8,+24.2], 3/20 | REJECT (-5%: -17.6) |
| Under dm>=+12% boost | UD4x3 | +26.9..+37.3 (+30.2) | | | | | | -21 / -14 / +44 [-40,+128] | REJECT |
| Own Questionable/Doubtful veto | UD2x3 | +23.2 (+20.7) | +12.6 | +59.3 | 42% | 7 | 23.8 | +15.8 [-16.6,+53.9], 3/20 | SHADOW (UD4 -17.2) |
| Fresh star-teammate-out Over veto (<=7d) | UD2x3 | +25.4 (+20.7) | +14.2 | +63.6 | 44% | 7 | 23.8 | +29.9 [-10.1,+75.9], 2/20 | SHADOW (UD4 flat) |
| Teammate-out veto, Unders or any side | UD2/UD4 | +6.5..+22.5 | | | | | | -37..-90 | REJECT (Unders with a star out win more) |
| Consensus side p<.52 veto (equal line) | UD2x3 | +28.7 (+20.7) | +18.0 | +65.6 | 41% | 7 | 19.6 (23.8) | +50.0 [-5.3,+107.9] (90%: +3.9,+98.6), 2/20 | SHADOW, leading candidate |
| Consensus side p<.50 veto | UD4x3 | +37.4 (+30.2) | +19.1 | +115.8 | 56% | 8 | 17.1 | +33.4 [-74.7,+142.1], 3/20 | SHADOW (noisy, 592 slips) |
| Consensus side p<.50 / .52 veto | PP5x3 | +8.4 / +12.3 (+4.6) | +0.6 / +3.0 | +36.7 / +52.9 | 71 / 62% | 13 / 11 | 43.8 / 42.9 | +20.9 / +30.1 (CI +-50..+118) | SHADOW (PP5 itself has no honest edge) |
| UD line easier than Sleeper/Fliff boost | UD4x3 | +36.3 / +36.8 (+30.2) | n/a | +121.7 / +124.0 | 57% | 7 | 25.4 | +37.9 [+2.8,+88.9] / +41.1 [+7.5,+93.6], 1/20 and 0/20 | SHADOW (26/27 only, 80/31 legs, cannot meet both-season rule) |
| UD/PP harder-line veto, easier-line boost | UD4/UD2/PP5 | | | | | | | 0 to +1 / -3 to +38 CIs span 0 | REJECT (3-21 legs; thin overlap) |
### Handoff to the builder owner
1. Do NOT add any of these as vetoes to final_slips_build.py v3.5 today: no rule passes "positive 25/26 and 26/27 + CI excluding 0 + placebo p<.05 + replicates on the T.55 framing".
2. Shadow-log (cost: SQL on the existing build snapshot, no new feeds): per candidate leg at build time, add to the logged legs JSON the fields dm_pre (needs the minutes model; optional), cons_side_p (market_consensus window snapshot at equal line, else null), fresh_star_tm_out (from nba_research.x_online_inj or the live ESPN injuries snapshot at T-60), and the UD line relative to the Sleeper/Fliff/PP regular line (easier/same/harder). Evaluate monthly with this entry's code.
3. Pre-registered adoption rule for the leading candidate (UD2x3 veto when equal-line consensus side p<.52): adopt when, on days AFTER 2026-12-22 only, n>=60 days, the paired delta is >=0 in both calendar halves and 90% day-bootstrap CI excludes 0 with <=2/20 placebos beating it; reject if the first 30 days show delta<0.
4. x_online_status: add a cron near T-60 ('5 23 * * *'); after ~40 slates compare ESPN status classes with nba_research.x_online_inj for the same dates (now both available), which also lets fresh-star-out be computed live from the same source as the backfill.
5. Backfill rule: the official PDF with header time <= 17:15 ET is always available before the build; keep fetching with <=3 workers (parallel bursts get 403).
### Addendum A (22:10 UTC) - consensus veto on the T.55 reg+lower_payout framing (tag r5cr) and feed schedule
Consensus veto does NOT replicate on the T.55 regular+lower_payout sets: UD4r p<.50 -28.5 [-72,+13] (11/20 placebos), p<.52 -29.5 [-92,+30] (7/20), UD2r p<.50 +0.1 [-39,+38] (8/20), p<.52 +14.3 [-38,+69] (6/20), slips 504-526 of 553 for UD4r. So the consensus veto is a UD2-base-framing result only; verdict stays SHADOW but demoted (not a leading adoption candidate).
Status feed schedule: as of 22:10 UTC NO scheduled run of nba-online-status.yml has appeared (cron slots 21:35 and 22:05 UTC passed; the last 60 workflow runs, back to ~21:40, contain only manual research/deploy runs, while other repo crons at 21:34 fired within ~1 min); x_online_status still 235 rows / 2 manual snapshots. GitHub often registers a new schedule only after the next default-branch event or up to ~1 h later; not confirmed. Fallback if 22:35 / 23:35 also miss: dispatch the workflow (FORCE=0 respects the gate) from the Claude scheduled task that runs the final-slips build.
## Next 5 ideas
1. Pool-level (not leg-level) consensus veto for UD2 only, with p threshold fixed at .52, run daily in shadow and compare to live final_slips (tag the slips that the veto would change).
2. Test boost (not veto) of Unders with a fresh star teammate out (leg wr .59-.65 vs .55): rank bump among qualified Unders, both UD2/UD4, with placebos.
3. Repeat consensus gradient with the multi-snapshot align labels (2026-11-22 only) to see whether the T-60 consensus beats the 19:38 UTC window one.
4. Sleeper/Fliff overlap grows with time (54 days now): re-run section 5 at 120 days; rule out the 26/27-only artifact.
5. Backfill the PDF reports with reason text into a "reason class" (illness, rest, injury management, G League) and test whether 'Injury Management' / 'Rest' statuses (late scratches) predict DNP better than status alone for the void model (3.5%/leg).
