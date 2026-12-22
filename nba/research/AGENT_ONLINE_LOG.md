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
