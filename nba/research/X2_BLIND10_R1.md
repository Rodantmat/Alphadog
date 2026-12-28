# X2 BLIND10 R1 - red team: what the study never questioned

2026-12-28 UTC (12-27 Bogota). Documents, code reading, light SQL and web search. No back-test was run and nothing is adopted. NBA only, no bet, no production change.
Web facts below are from operator help pages or third-party news read on this date; none was checked in the owner's app.

## 1. Headline
The study prices every app as a fixed-multiplier bet against the company, available to the owner. In California that frame is partly wrong or at risk:

|app|what the public pages say|effect on the frame|
|---|---|---|
|Underdog|California = **Champions** only (peer to peer). Payout = share of a pool by Champions Points; a point is "generally" $1; more winners can lower it|every Underdog figure (UV 2-pick, UV Flex-4) assumes the table is guaranteed. Not verified in his account; the 12-23 read shows miss tiers labelled "Up to"|
|PrizePicks|California = **Arena** (peer to peer) with a Minimum Guarantee equal to the table (Power 2-6). A settlement request filed 12-23 (Saldate v. SidePrize) is described as seeking to end payouts that do not depend on other entrants; the terms were not public; not approved|if approved, the fixed table used for P1-P5 would no longer exist in CA|
|Sleeper|guaranteed = stake x VS score, **or** pool 1st place 100x (the higher)|the pool prize was never priced (upside only)|
|Fliff|Pick'Em is peer to peer in CA: guaranteed multiplier plus leftover pool shared by score; Fliff Cash sportsbook is excluded in CA|leftover-pool upside never priced; check that the owner's product is Pick'Em, not Cash|
|Betr|standard Picks listed for CA|frame holds|

Sources: help.underdogsports.com articles 8923390, 10743467, 10730924, 13780101; ppc.land "PrizePicks was sued over its California game" (12-27); support.sleeper.com 9047931; getfliff.com/pickem; help.betr.app 9461963.
Also: help article 13780101 (dated 09-25, fetched now) lists Underdog 4-pick Flex **6x** / 1.4x; the slate uses 7.2x from the 12-23 in-app read. V4 says 6x would mean "do not elect Flex-4".

## 2. The assumptions asked about
|assumption|where|ever varied?|how to test on stored data|size if wrong|
|---|---|---|---|---|
|One build a day, all slips together; no later add-on build|slate8, x2_daily_final|REPLACE later builds: yes, no gain (LATE_R1, LATEWIN7_R1; 26-27 late boards first wave only, no PP/Betr). ADD slips only from lines posted after the build: not found|ud_line_flags close vs window + player_game_log. 1,927 of 18,732 Underdog main lines at close (10.3%) were not on the window board (11-01..12-26)|unknown; volume and possibly soft lines|
|Only top-N per app by one ranker; no per-stat / per-game quota by slip EV|slate7 builder|largely yes: rank x prop cells (BANDS8), game/player caps (CLOSE9), EV builder (CORR7/SLIPSIM)|closed|small|
|Flat stake per app, no tilt to the best app|STAKE in slate7|yes: weights, inverse variance, Kelly shares (CLOSE9 s6): helps V25/V30 only|closed; choosing dollars per app is the owner's|profit, not ROI|
|Payout tables constant; promos, boosts, free entries, deposit match, referral never priced|all|never. The exclusion of boosts and free picks is an assistant's reading ("x2 note") of "Do not count on discounted lines" (directives 12-23 01:21), still awaiting his correction|arithmetic: extra ROI = boost x (M-1) x P(win): 25% profit boost on a 3.5x 2-pick winning 36% = about +22 points on that entry. Offer frequency and caps are not stored (flash/promo legs stored 10-20..12-26: PP 49, Sleeper 94)|large per boosted entry, low volume|
|Only standard pick'em products|all|listed once (ONLINE: Champions, Rivals, Streaks, Ladders, Group Play, Team Picks, Cash Out), never priced|NOT TESTABLE: no offered prices or field results|unknown|
|All board days treated alike; no "best N days a week"|slate|day gates yes (BADDAYS, SIG8, abstention META9), a weekly quota not by name|same daily scores; expected no gain (gates failed)|small|
|Legs judged at main line; no best-rung-per-player choice|UV rule (is_alt false)|alt pools tested (ALT, UDALT7, MULT7); best rung per player-prop by p x multiplier not found. Under 26-27 playability most Underdog hidden rungs are not offered|x2_legs is_alt, playable; x2_final2_scores p_win per line|small to moderate, search risk high|
|Season weighting / recency inside 26-27|FINAL2, ranking|weekly walk-forward recalibration (UDCAL8), monthly parameters, 6 weighting schemes (older work)|closed enough|small|
|Model error by time since build / data freshness|window capture|minutes-error by news cut yes (LATE_R1). Median capture to tip about 210-220 min, 90th percentile 340; 22% of PP/UD legs are priced 5h+ before tip|closed as "later build does not help"|small|
|Grader = app settlement (DNP, OT, corrections, postponed)|x2_settle|rules coded (SETTLE_R1); never reconciled with a paid entry (owner_placements: 3 PrizePicks rows)|owner's settled entries vs x2_settle_legs|unknown, per app|
|Days independent (day-clustered bootstrap)|all intervals|lag-1 < 0.03 (BADDAYS); drawdown uses 7-day blocks; ROI intervals not week-blocked|re-run slate8 with DUMP, 7-day block bootstrap|small (interval width)|
|Leg still placeable after capture|build|LATE_R1: 93-98% open later. New count (UD main lines window -> close, n 19,132): 2.8% gone, 8.8% line changed (at close level: 2.0% moved down, 3.4% up)|elected picks only: x2_fwd_picks / ud_line_flags / pp_board_row|small (1-3 points)|
|Time to place by hand; max entry and account limits|slate|not measured; limits are reported anecdotally (ONLINE R4-R6)|owner timing; app screens|small at these stakes|

## 3. Further items (own)
B items are built into every payout and slate script (research_x2_pricing, research_x2_settle, slate8) unless the row says otherwise.

|#|assumption never questioned|varied?|test|size|
|---|---|---|---|---|
|B1|Underdog multiplier shown = money paid (Champions pool)|no|owner's Underdog transaction history: paid vs shown for every settled win|could move all Underdog ROI either way|
|B2|PrizePicks keeps a guaranteed table in CA|no|watch the court docket / app notice|can remove P sets|
|B3|No upside above the table (Sleeper 100x, Fliff leftover pool, Underdog point > $1, PP top score)|no|read "Contest Details" of settled entries. Sleeper full 5,000 pool averages 100/5000 = 2% of stake per entry; more if pools are underfilled or high-score entries win more often|+0 to +2 typical; more if underfilled|
|B4|Underdog 4-Flex top tier 7.2x|one in-app read only; help page says 6x|one more read or one settled 4/4|Flex-4 set|
|B5|Owner can place every day from an eligible location; apps decide by physical location at entry|no|owner|zero realised ROI on days he cannot place|
|B6|ROI is pre-tax; US treatment of gambling losses can make turnover-heavy play pay tax on more than net profit|no|owner + accountant; scale by yearly turnover|can be material for thin-edge volume rungs|
|B7|Cash, bonus cash and play-through money equal; no redemption friction (Fliff, Betr revive credit)|no|account terms|small|
|B8|`adjusted_odds` PrizePicks legs pay factor 1.00 (most P5 legs carry it)|flagged (PLAY, PAYQ), not resolved|in-app quote|can erase P5a/P5b +30..+44|
|B9|Payouts identical for every account and lineup ("may vary between lineup submissions", PrizePicks payouts page)|no|same legs quoted in his app vs stored pp_quote on the same minute|unknown|
|B10|Lines posted after the build are irrelevant|not found|section 2 row 1|unknown|
|B11|The captured price is the price at submit for Fliff and Sleeper|Underdog drift only (UDV)|fliff/sleeper capture pairs; forward timing log|small to moderate|
|B12|Flash-sale / promo legs are never worth an entry|excluded by rule|x2_legs special=4, line_type promo (143 legs in 26-27): grade them flat; info only|tiny volume|
|B13|No mid-entry action (Underdog Cash Out, PP Early Exit, Rescue/insurance)|no|NOT TESTABLE: offer prices not stored; a priced-with-margin exit should not add EV|none to small|
|B14|Betr tier legs ignored (176,073 alternate rows, no multiplier stored)|not priced|NOT TESTABLE: server-priced per entry, More only|unknown|
|B15|The 2026-27 boards we mine equal what a CA account is shown (scraper egress, state-specific lines)|US/CA egress noted for some pulls only|compare owner screen reads with the stored board|small|
|B16|Winner selection on 2026-27 does not bias the dollars allocated across sets|judgement only ("honest expectation")|walk-forward allocation (done in part, CLOSE9)|closed|

## 4. Top 12 (plausible ROI effect x testability)
|rank|item|effect|testability|needs|verdict now|
|---|---|---|---|---|---|
|1|Underdog CA is a pool: paid vs shown (B1)|very high|high: his history|owner / in-app read|OWNER DECISION + read|
|2|Boosts, free entries, deposit offers left out by an assistant's reading|high per entry|arithmetic now; frequency forward|owner decision, forward capture|OWNER DECISION|
|3|Underdog 4-Flex 6x vs 7.2x (B4)|high for one set|high: one read|in-app read|NOT TESTABLE from stored data|
|4|Owner's ability to place from an eligible location (B5)|total on affected days|certain to check|owner|OWNER DECISION|
|5|PrizePicks CA guarantee at risk (B2)|high for P sets|watch only|forward / news|PAPER-TRACK|
|6|adjusted_odds factor (B8, B9)|high for P5|one quote|in-app read|NOT TESTABLE from stored data|
|7|Pool upside: Sleeper, Fliff (B3)|low to medium, upside only|read settled entries|owner read|NOT TESTABLE from stored data|
|8|Add-on build from late-posted lines (B10)|unknown|good|stored data|TEST NOW|
|9|Grader vs paid entries reconciliation|unknown, either sign|good once entries exist|owner / forward|NOT TESTABLE yet|
|10|After-tax ROI (B6)|medium at volume|arithmetic|owner + accountant|OWNER DECISION|
|11|Capture-to-submit drift on elected picks (B11)|small|good for Underdog|stored data + forward|TEST NOW|
|12|Week-block intervals on the slate|small (honesty)|high|stored data|TEST NOW|

## 5. Testable now with stored data
1. Late-posted lines: `nba_market.ud_line_flags` (game_date, snapshot_label window/close, player, market_key, line, is_alt, hide, prediction_market) + `nba_stats.player_game_log`; p_win where present in `nba_research.x2_final2_scores`. Protocol: 26-27 halves only, shuffle null.
2. Drift/pull of elected picks: `nba_research.x2_fwd_picks` (app, line, mult, snapshot_ts) against `ud_line_flags` close and `nba_market.pp_board_row` (run_file, player, stat, line, odds).
3. Week-block bootstrap: `nba_research.x2_legs` + `x2_settle_legs` through `nba/research_x2_slate8.py` (DUMP).
4. Best rung per player-prop by p x multiplier: `x2_legs` (is_alt, playable, side_status, mult) + `x2_final2_scores.p_win`.
5. Promo legs flat ROI (info only): `x2_legs` (special=4 or line_type='promo', promo_mult, won/void).
6. Boost and pool-prize arithmetic: slip hit rates from the slate8 build.

Queries behind the new counts: `ud_line_flags` main lines (is_alt false, not hidden, not prediction), 11-01..12-26, joined on game_date, player, market_key; absence at close can include games already started.
