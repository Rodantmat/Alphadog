# Round 11 results (coordinator log)
## POOL11 - done 12-28. Agent's figures, NOT yet re-checked by the coordinator
- Pooled residual added to ranking: NO GAIN in all six sets (108 variants; UV2/UVF4 0 of 18 positive in all three seasons). CLOSED.
- Chance true ROI > 0 / > 5% after a 5-pt execution haircut: UV2 .93/.79, UVF4 .86/.74, F3 .86/.69, F2 .84/.67, PP4F .62/.46, PP3P .55/.37. Priors are a judgement. UV2 strongest, PrizePicks sets weakest.
- Watching one set alone needs hundreds of slips. Pooled pause rule: PAPER, owner decision, not deployed. Pause all if flat-stake ROI <= -47/-27/-20/-17/-13/-11% after 15/30/45/60/90/125 betting days (56% caught at true -10%, 2% false at +6%). Simulated without streaks or drift.
- Next: leg-level monitor -> LEGMON11.
## LEGMON11 - done 12-28. Agent's figures
- Leg-level monitor: failed its pre-set gate (corr with later slip ROI +0.01, 49 checkpoints, p .70). NO GAIN. Not proof it is useless: no dead season in history to detect.
- Pooled pause rule reproduced from raw replay (56% -> 61% caught at -10%, independent days). But blind to fading: +15% dying to -10% at betting day 30 -> paused 4% by day 125, at day 60 -> 0%. Never catches one dead set of six. False pauses 12-31% at long-run +6% under drift assumptions. Stays PAPER; DO NOT propose to owner as is.
- Next: rolling 45-60 day rule (FADE11); price-move monitor without outcomes (needs closing data, 24-25 and 25-26 only).
## FADE11 - done 12-28. Verdict PAPER. CHECKED by coordinator
- Rule: pause all when flat $1 shadow is ~$45 below peak; keep paper tracking; resume when paper profit minus 5% of stake is ~$26 above its low. Never on ladder dollars.
- Coordinator reran every variation and rebuilt the drawdown trigger separately on the same resampled days: agrees (30% vs 31% healthy +15% seasons paused, independent days).
- CAUTION: the headline averages (18% false alarm, $1 cost at +15%) lean on 10/20-day blocks of one 60-day window that mean-reverts. Independent days: 31% false alarm, cost $7.3; with drift up to 40%. Use these as the honest figures.
- Caught, independent days no offset: dies day 30 97%, gain $56; day 60 91%, gain $31. Mix: 88% / $70, 79% / $42.
- Real Underdog 24-25 and 25-26: only cost money ($2 and $15 flat; $16 and $31 ladder); 25-26 paused in 79% of pairings, all false.
- No rule sees one dead set of six. Not proposed for deployment; owner may choose it as insurance.
- (My first normal-day check used sd 8.54 for all worlds; at +15% the rescaled sd is 7.06, so its 70% was too high.)
## PROXY11 - done 12-28. Agent's figures, not re-checked
- NEGATIVE: no stand-in tracks PP3P, PP4F, F2, F3 (overlap 4-23%, daily corr -.09 to +.18). Past seasons say nothing for or against them: four of six live sets rest on ~60 days, no spring or playoff evidence.
- UD sets real on 3 seasons: UV2 +9/+10/+25, UVF4 +24/+33/+61. Plan on past-season figures; after Dec 27: UV2 +10/+4, UVF4 +30/+6 (24-25/25-26).
- PP anchor legs hit 59.9% where DK+FD say 52.7%: the edge, if real, sits in what Sleeper/Fliff know beyond the books.
- No stable slate-size pattern. Next: SHADE11 (is that gap the source, and is it predictable).
## OFFER11 - done 12-28. Doc pushed by agent (9baf358). Agent's figures, not re-checked
- NO GAIN: 115 menu cells, 1 passed (chance level 20%). Six slip overlays, none with interval above 0 on live sets; best "line better than usual book" +2.0 [-2.9,+7.0].
- PAPER at most: Sleeper S1 fallback, promote newly added stat +7.7 [+0.3,+15.5], one of ~42 reads, second half small.
- Lead: books split on a line -> residual vs p_win z 3-4 in 25-26 -> SPLIT11 (which books on which side, inside p_win).
- player_period_log gap known (loader ends 12-10).
## SHADE11 - done 12-28. Headline leg rates rechecked by coordinator (coord/anc.py)
- PP anchor legs hit ~59-60% while app price says 53.4% and consensus 52.7%; break-even 55.0%. No stored price explains it. Rank 11-20 legs drop to ~51%.
- Shade vs DK+FD is real but tiny and vanishes against all-book consensus. Not modelable; no past stand-in. Blended rankings all worse than live.
- Agent's judgement: P(true leg rate > 55%) 50-60%; plan on 54-56% = PP ROI near zero to slightly positive, not +34%.
- Settle: closing-price capture near tip for anchor legs, 2-3 weeks. NEEDS OWNER OK (shared Odds API credits / production capture). Or ~2 months graded legs.
## DISC11 - done 12-28. Doc pushed by agent (b79cb7f). Agent's figures, not re-checked
- NO GAIN adopted. p_win well calibrated by line type, skew, zero-heavy stats. Count model only helps when fitted on zero-heavy stats (pooled log loss -6.5e-4 [-9.0,-3.9]; dev flat).
- PAPER: Fliff favourites (F3) re-ranked with zero-heavy blend +9.5 [-3.6,22.6], 50 days. PAPER: UV2 drop legs marked down +2.9 [0.2,5.8], 1 of ~150 variants, val ~0.
- Next: LOWCNT11, separate low-count value pool across apps.
## Waiting on owner (asked 12-28 ~06:05 UTC): PrizePicks sets A keep / B flat $1 / C paper; OK for closing-price capture (~10 Odds API credits a day, exact cost to confirm). NOTHING changes until he answers.
## SPLIT11 - done 12-28. Doc pushed by agent (c269f76). Agent's figures, not re-checked
- NO GAIN: which books sit on each side of a split adds nothing to p_win (label shuffle p .14/.10); book skill does not persist between seasons (-.18, +.53, -.54). Slip test not run (gate failed). Family closed.
- Small steady split effect (+0.5 to +1.1 / -0.8 to -1.4 pts) too small to use.
- Capture idea (needs owner): store each book's last_update time if the feed returns it.
## COMBO11 - done 12-28. Agent's figures, not re-checked
- NO GAIN: combo props priced from parts (copula) add nothing in 25-26 and 26-27; reverse signal passes narrowly but tiny; both UD sets -1.7 [-6.9,+3.3]. App-menu contradictions lose on PP and UD; Sleeper/Fliff +5/+6 not proven (n 142/179).
- Combo legs are 21-57% of UD live-set legs. Next: PERIOD11 (first-half / first-quarter legs, singles and combos).
## Check 12-28 06:3x UTC: live grading of 1H/1Q legs
- OK: x2_settle_legs has period results through 12-26 (12-27 not run yet, due 11:45 UTC). Only 12-11 is wholly ungraded (38 UD, 40 Sleeper legs). No break for the live slips.
## UNDER11 - done 12-28: NO GAIN (Under tilt +0.8/+1.5/+1.8 pts, real, too small; no 3-season PP set; 32 rankings). RAISED: 581 of 600 anchor legs carry PP adjusted_odds; payout never quoted -> coordinator checking
- Coordinator check: adjusted_odds is ALREADY CLOSED (BTEST10 T13, ~20,350 stored real quotes 10-20..12-27 with >=1 flagged leg all paid the standard table, 1 exception in 6-picks). Anchor ROI not overstated by this. X2_PLAY_R1 / V5 wording is out of date: fix in the final document.
## LOWCNT11 - done 12-28. Doc pushed by agent (83ac4162). Agent's figures, not re-checked
- NO GAIN, all five apps. Blend is a better probability (26-27 -12.4e-4) but no pool pays; without top 5 slips every pool is negative; adding to live six cuts ROI (all five pools -16.5 pts, DD 18.5 -> 37.6).
- DB note for agents: wrap x2_legs / x2_settle_legs / x2_final2_scores in MATERIALIZED CTEs filtered by app and date.
## ATTRIB11 - done 12-28. Agent's figures; coordinator check of period-leg calibration below
- Expected ROI from our own claims vs realised 26-27: UV2 20.8/26.3, UVF4 48.4/64.5, F2 7.1/28.3, F3 11.4/25.4. F2 surplus sits in ranks 1-5 (+8.7), same shape as PP anchor.
- UD past-season ROI (+9/+10, +28/+35) uses TODAY's payouts; as paid then UV2 -5.7/+1.4, UVF4 16.3/21.2. Forward planning uses today's 3.5x; UVF4 6x vs 7.2x still open.
- 26-27 UD sets are a different leg mix: 51% Q1/H1 legs (none in older seasons), 94-97% without a book price. Past seasons do NOT validate them directly. CORRECTS what the owner was told.
- UVF4 without top 5 slips: 13/21/-16. Planning ROI (judgement): UV2 +10 (0..25), UVF4 +25 (0..50), F2 +8 (-8..20), F3 +8 (-5..18).
## Coordinator check of the Underdog live pool (coord/ud.py, 12-28)
- In the live-filtered pool the claims hold: 26-27 rank 1-5 hit 57.4 vs claim 59.1 (be 51.7), 6-10 56.2 vs 56.7 (be 52.8). Period legs in top 10: 58.8 vs 59.1 (be 53.5), leg ROI +10.6 [0.2,21.4]. Unlike the PP anchor, no unexplained surplus. Unfiltered high-value candidates miss badly (45% vs 52%): the live filters matter, never relax them.
- LEAD (seen after looking): full-game legs with multiplier < 1 overclaim: value 0-5% gap -7.7 [-14.5,-1.5], top 10 n 60 gap -12.1 [-25.4,+1.1]. -> MULT11
- 24-25/25-26 top 10: hit 55.3/56.1 vs claim 54.5, be 53.5.
## DYNLEG11 - done 12-28. Agent's figures, not re-checked
- NO GAIN: choosing size by the day adds nothing beyond "use bigger slips" (within-season shuffle p .06-.22), and raises losing days.
- LEAD (diagnostic, 1 of 46): UVF4 as 4-pick Standard instead of Flex: alone +23.4 [6.8,40.8], all three seasons up, but losing days 61 -> 80%, DD $30 -> $43. Owner prefers low drawdown. -> MULT11 part 2
## MULT11 - done 12-28. Agent's figures; +23.4 Standard result now reproduced by two separate builds
- Part 1 low-multiplier legs: NO GAIN for the primary rule; 2 PAPER cells of 20 (chance ~2). All candidates are calibrated (+2.2), only the selected tail overclaims, mostly in H2 on n 20.
- Part 2 UVF4 Flex -> 4-pick Standard: alone 36.2 -> 59.6 at today's payouts, all three seasons up, losing days 60 -> 80%, DD about double. In all six sets at planning edge, flat: ROI 8.4 -> 11.3, median 143 -> 194, 5th pct -56 -> -29, DD +$3, losing days 53 -> 55%. As paid by date alone only +13.6 [-1.7,29.4]. PAPER: needs the real 4-pick Standard payout read and forward tracking; owner option.
- Ladder at planning edge: median $21 vs $143 flat, losing seasons 28-32% vs 8-13%. Owner already chose to keep the ladder (12-28 00:10): report once, do not nag.
- Next: HIGHP11 (claims >= 65%, bears on F3 and the low-multiplier legs).
## LATE11 - done 12-28. Doc and script pushed by agent (cd76c0d). Agent's figures, not re-checked
- NO GAIN: no phase or team-status group to drop; 36 overlays flat. No phase negative in both seasons for UV2 or UVF4. Void share rises from ~3% to 5-7% in Feb deadline window and last two weeks: UV2 refunds, Flex-4 reprices. PP and Fliff untested (no past data).
## HIGHP11 - done 12-28. Agent's figures, not re-checked
- p_win honest at 65%+ in all seasons. The Fliff F3 key overclaims 2-7 pts in general, 18-22 when picked for disagreeing with books. In F3's own domain it has held (+3.7 vs claim), 60 days only.
- F3 is a bet that books are wrong on low lines (steals, blocks, threes). Placed 76.9 hit, be 71.0, +5.9 [-1.3,12.9]. Planning cut from +8 to about -3..+6% ROI (judgement). Every agreement rule leaves no slips: NO GAIN.
- Next: STEAL11 (de-vig of favourites; steals/blocks Unders on Fliff/Sleeper/Underdog).
## STEAL11 - done 12-28. Agent's figures, not re-checked
- NO GAIN: steals/blocks lead mostly de-vig method; past seasons power de-vig +0.3/-0.0; pre-set test failed. 1.5-line remainder +2.3/+2.3 (chosen after looking) is below Fliff's price (stand-in -1.9 vs break-even).
- F3 leans on steals/blocks/stocks legs; every split is worse than live F3. Leave F3 as is. Stat-correction risk ~0.1%.
- Book prices for steals/blocks 24-25 and 25-26 exist in nba_market.board_snapshots ('window').
## UDPAY11 - done 12-28. Table logic and live grader rechecked by coordinator
- Underdog Flex-4 = 7.2x / 1.4x (not 6x), 4-pick Standard = 12x, 2-pick 3.5x, times leg multipliers: many stored quotes plus in-app reads. The "2.4% less / 7.03x" note was an error in reading the button figure: WITHDRAWN. 12-28 screen: 6.55/10.92 = 0.600 = 7.2/12.
- Not confirmed by a stored PAID amount (Champions pool can pay a little less). Smallest check: 3-5 completed winners in the app, shown vs paid.
- 4-pick Standard stays PAPER (losing days, drawdown, one of 46).
## ALLOC11 - done 12-28. Agent's figures, not re-checked; everything rests on assumed edges
- Live ladder, main beliefs (median / 5th pct / losing seasons / DD95): live 16/-90/36%/2244; PP B counted 33/-84/29%/1823; PP B not counted 61/-98/30%/1764; PP C 36/-47/22%/1765. Harsh: live -8, B -1, C +12. If PP is as good as the backtest: A 17,854, B 12,046, C 10,646.
- Flat: PP A 95/-76/19%, PP C 96/-38/12%. Underdog-heavier weights gain only if Underdog really is the better app; bad if beliefs are swapped. Updating weights helps a little, learns slowly. PAPER / owner option.
## LOWLINE11 - done 12-28. NO GAIN on the Under lean or correction. RAISED a possible drift, coordinator check in coord/drift.py and coord/udm.py
- Underdog live pool, December top 10: full-game legs (n ~57) hit ~42% vs ~59% claimed, period legs 62.9 vs 58.6. Small sample, but same direction as the book-vs-p_win finding. -> DRIFT11
## DRIFT - cause found by coordinator 07:5x UTC 12-28 (needs DRIFT11 confirmation)
- Share of low-line legs where p_win is >5 pts from book: 0% in 24-26, 1% Oct, 15% Nov, 34% Dec 2026. x2_final2_scores.anchor has no P/L (same-line book price) for PP and UD since ~11-22; anchor_latest does. The strict time rule drops the book price, live days too (12-27 checked). Known in X2_STRICT_R1 but not repaired for live.
- Do NOT patch before DRIFT11 shows the price is known before publish and the effect on slips; then owner approval.
## DRIFT11 - done 12-28 ~08:2x UTC. FAULT CONFIRMED (agent), scale agrees with coordinator check
- Since 11-22 book prices are captured 1-4 min AFTER the boards, so the strict rule nulls them for PP, UD, Sleeper, Fliff_sb (live 12-25..27 too). Price is known before scoring: honest to use.
- With price: log loss better, UD -16.6e-4 [-23,-9], 26 of 31 days. Slips 11-22..12-22 NOT better: UV2+UVF4 14.8 -> -5.5, change -20 [-53,+4]; all six -1.6 [-6.5,+2.7]. Claimed edge on UD legs shrinks 30-60%. December full-game miss not explained by it.
- Repair: move the odds step before the board step in nba-p3-afternoon-light.yml. DEADLINE 01-01 13:23 UTC refit reads null p_strict for 11-22..12-27 (x2_strict_price, x2_final2_price).
- Nothing changed. Next: FAULT11 (same fault simulated on 24-25 and 25-26, large sample), REPAIR11 (patch and test prepared, not pushed), PERBASE11 (period log ends 12-10: period baselines).
## PERBASE11 - done 12-28. NO FAULT: live period baselines are complete (quarter files fill what the tables miss; run log quarters_last = box_last on 8 of 8 runs). Period legs no worse after 12-10. 12-11 = Cup final, no regular box score.
- Small: player_period_log 12-10 and x2_raw_player_period 12-22 feed only the paper tracker base and Sleeper fallback; optional reload diff in perbase/repair (untested). player_dunks 12-12 (~0.3% of legs). Idea: alert if quarters_last < box_last. All need owner approval; low priority.
## TIMING11 - done 12-28. Agent's figures, not re-checked
- NO GAIN: dropping or swapping legs on later prices (UV2 -1.3 [-5.1,2.1], UVF4 -5.9 [-13.9,1.5] vs live recheck), publishing later not supported.
- Useful to owner: 35 min before tip only 61% of UV2 legs are still at our line (20% worse line, 16% gone, 3% better): place soon after publish.
- Next: LINEMON11 (share of picks whose own app line moves our way as an outcome-free edge monitor).
## REPAIR11 - prepared 12-28, NOT pushed. repair/p3_odds_first.diff (one step moved before boards, timeout 10 -> 4 min), cleanup.sql with backup, RUNBOOK.md
- Push today by 20:45 UTC if approved; clean-up before 01-01 13:23 UTC (207,617 + 25,739 rows). Separate gap: if the odds step fails fully, X2 legs stay not_ready until 60 min before tip.
## LINEMON11 - done 12-28. Agent's figures, not re-checked. NO GAIN as edge judge; PAPER health line for PrizePicks only
- PP picks: line/type moves our way 12% vs 4% random (0.5% against vs 4%), gone or re-typed 27% vs 6% before the first tip. Real and stable (Oct-Nov and Nov-Dec) but worth <1 pt of the ~6-pt unexplained surplus. Place PrizePicks first.
- Move share does not predict a set's next-month ROI (n 14). UV/F2 monitor unusable (46-73% false alarms).
- Next: PPGONE11; ODDSFAIL11 (item 36).
## ODDSFAIL11 - prepared 12-28, NOT pushed (oddsfail/odds_fail.diff, 5 files, RUNBOOK.md). Weak spot confirmed; no total odds failure in 32 live slates
- Recommend deploy 12-29 or later with owner's OK, not on the first live day: five files incl. publisher. Risk covered meanwhile by the 21:25 and 21:50 UTC checks (manual legs dispatch mode=pretip from 60 min before tip).
## FAULT11 - done 12-28 08:4x UTC. By the pre-set rule: RESTORE the price (agent; rebuild matches stored p_win 99.7%)
- UV2+UVF4 at today's pay, with / without: 24-25 14.1/6.7, 25-26 16.9/8.5, 10-20..11-21 55.5/39.7, 11-22..12-22 -1.5/15.3; POOLED 17.5/10.6, +6.9 [-3.8,+17.3], chance higher .90 (x3 weight on last month .78). Log loss pooled -5.3e-4 [-7.4,-3.3]. Gain sits in Flex-4; UV2 level.
- Weak point: most top-10 picks are now Q1/H1 legs, seen only in 26-27; there price showed no accuracy gain.
- ASKED OWNER 12-28 ~08:4x UTC: approve REPAIR11 patch for today (push by 20:45 UTC) and stored-price clean-up before 01-01 13:23 UTC; outage fix from 12-29. NO ACTION until he says yes.
## PPGONE11 - done 12-28. Agent's figures, not re-checked. NO GAIN as a rule; execution cost measured
- ~15 min after our 21:19 capture 13% of PP picks have no standard line and 5% moved; by ~20 min before tip 28% and 13%. Mostly steals/blocks/threes at low lines, re-typed our way.
- 3-Power ROI 33 -> 25 and 4-Flex 34 -> 28 if placed near tip with the publisher's fallback (intervals include 0). Gone legs hit 64.8, survivors 58.6 (not significant). UD and Fliff: 2-5% gone, no matter.
- Idea: log PP board at +5/+15/+60 min to measure the placing window (needs owner OK).
## RESTATE11 - done 12-28. Agent's figures, not re-checked
- 13 rejected or weak sets re-judged with the price restored: none rescued. UV 3-pick Standard and 5-Flex now fail (second half turns negative).
- PAPER: Sleeper blend 2-pick (SL2) +22 raw 26-27, both halves positive, expectation +3 [-11,+17]; Sleeper S1 -4 [-18,+10]; Betr 3-pick +13 raw, expectation -17 [-34,-1]. No live Sleeper or Betr set justified.
- Next: BLEND11 (SL2 blend on Betr, rule fixed first, 25-26 season available).
## PERMOD11 - done 12-28. Agent's figures, not re-checked. NO GAIN
- New period model: better log loss (50/50 -19.0e-4 [-27.1,-11.1], both halves) but worse picks: UV2 25.4 -> 16.3, UVF4 64.5 -> 40.2. Added top-10 legs hit 50.3, dropped 55.9. Keep current p_win for period legs. Period claims >= 65% overclaim -7.1 [-13.1,-1.9] (seen after looking).
- PATTERN: a more accurate probability has not meant better picks in 26-27 (DRIFT11, PERMOD11, Sleeper blend). Bears on the open repair decision -> PARADOX11.
## PARADOX11 - done 12-28 ~09:3x UTC. Agent's figures, not re-checked. Recommendation to restore the price STANDS
- Price reversal of last month is ordinary luck (p .11; a better version shows worse ROI in 38% of 28-day windows). Price is no worse in the top 20; claimed edge realised equal or better in all four periods. The period model is truly worse in its tail: stays rejected.
- Keep / restore all / full-game only: pooled ROI 10.6 / 17.5 / 18.2; 26-27 28.3 / 29.3 / 34.7; chance best 15 / 35 / 50% (judgement). Full-game only was found after looking and has no patch: PAPER.
- New gate for any probability change: log loss on the top 20 and positive-value legs, not only on all legs.
## BLEND11 - done 12-28. Agent's figures, not re-checked. NOT CONFIRMED: Sleeper blend is luck
- Same rule on six untouched cells (Betr 25-26, 26-27; UD and PP 24-25, 25-26): slips +2.1 [-3.2,+7.4], blend ROI -0.9; legs +1.2 [-0.9,+3.4]. Fails the pre-set tests. SL2 dropped from PAPER.
- Cause on Sleeper: long multipliers (>= 2.1x) claim 47.2, hit 37.2 (seen after looking, one season).
## TRACK11 - prepared 12-28, NOT deployed. track/ (script, workflow proposal, NOTE.md)
- Days needed to judge at slip level: 4-pick Standard 340+, price rules 440-2,700, max 2 a set 420+, Sleeper shrink 330+. ~100 slate days left. A daily job near tip-off (500-900 GitHub min a month, 2-11 min margin) is not worth it.
- Coordinator decision: no daily job. The same paper lines can be computed afterwards from stored inputs (x2_legs, final2 scores, settle, published slips); do it monthly.
- Next: EVAL11, a lower-noise way to compare rules.
## EVAL11 - done 12-28. Agent's figures; its tests rerun by coordinator. New standard: eval/STANDARD.md, estimators.py
- Leg-based estimate has only 0-30% less noise for pick changes, ~10x for structure changes. Our own probability must never be the yardstick.
- PRICE REPAIR: realised +6.4 [-4.1,+17.3] but leg estimate -0.5 [-9.5,+8.7]; gap is UVF4 legs co-hitting. The +7 ROI is not supported leg by leg; chance higher ~.46 not .90. Accuracy still better (log loss -5.3e-4 [-7.4,-3.3]). Recommendation now: repair for correctness, NOT urgent, not on the first live day; stored-price clean-up still due before 01-01 13:23 UTC.
- 4-pick Standard: realised +23.4, leg estimate +8.0 [+3.3,+13.9]: GAIN by the standard but a third of the size; stays PAPER (80% losing days). Max 2 a set +4.9 [-0.0,+9.7] borderline.
- Next: COHIT11.
## COHIT11 - done 12-28. Agent's figures, not re-checked. NO GAIN, change nothing
- Legs of different games are independent day to day: UD full Under pool +0.0002 [-0.0010,+0.0014]; ranked pools up to +.0076, all include 0. Not predictable before tip. Do not mix Overs to spread risk.
- The 1.32x all-four rate of price-restored Flex-4 is best read as luck: other groupings of the same day's top legs 1.01-1.07. Confirms EVAL11: price repair is a correctness fix, not a ROI gain.
- 4-pick Standard conflicts with the owner's rule (Underdog above 2 picks = Flex): not to be proposed unless he lifts it. DOC11 written: doc/X2_FINAL_PRODUCT_V6_ADDENDUM.md
## SMALL11 - done 12-28 ~13:45 UTC. Agent's figures, not re-checked
- 4-game slate: no crash or bad slip in 2,102 replayed slips. Expect tonight 5-8 slips at $1: Underdog 2-3, Fliff 2-3, PrizePicks 1-2. Empty F3 or PP4F tonight is NORMAL, not a fault.
- No reason to bet differently on small days (UV2 -2 [-19,15]; UVF4 changes sign by season).
- GAP: an empty publish raises no alert and gets no retry (p3_text.py line 261 only fires 0-60 min before tip; scoring gate says already done). Fix for owner OK, with the odds-outage fix, from 12-29. Tonight: coordinator counts X2_ rows at 21:25/21:50 UTC; if zero after scoring, dispatch nba-x2-daily-scoring tasks=auto.
## DECAY11 - done 12-28. Agent's figures, not re-checked. NO GAIN, change nothing
- No sign that our edge fades (UD top 10 slope -0.4 pts per 10 weeks [-1.8,+1.0]); Q1/H1 top-10 edge +4.9 [-0.5,+10.4]; planning Jan-Apr +2 pts a leg (-3..+7), judgement. 60 days can only show a collapse. 4 rules, none helps.
- WATCH: Underdog ordinary full-game Unders fell from 38 to 12.7 a game (late Oct to mid Dec) while prediction-market Unders rose 21 -> 97 (mean mult .98 -> .86). Our UD pool is shrinking and leans on Q1/H1 (7 of top 10). -> PRED11
## ALERT11 - prepared 12-28, NOT deployed. alert/alert.diff (daily scoring workflow + p3_text.py), RUNBOOK.md
- Reruns publish if no X2 row exists before first tip, one retry after 60 s, owner alert once a day. Apply after odds_fail.diff. Earliest 12-29 with owner's yes. Limits: a partly empty publish is not caught; publish step limit 10 -> 22 min.
## PRED11 - done 12-28. Agent's figures, not re-checked. KEEP prediction legs out
- Shift is Underdog's board, not our flag: ordinary full-game Unders 38 -> 10-17 a game; with Q1/H1 the pool we rank went ~41 -> 26-32 and is flat since mid November. Steals Unders gone since 11-19.
- Prediction Unders lose: top 10 -6.3 pts vs break-even [-10.0,-2.7]; six variants cut UV2 by 18-26 ROI points; mixed 2-picks were refused 28 of 28 in quotes.
- Fill is safe to ~5 ordinary legs a game; expected value halves near 10. Flex-4 cannot fill on days under 4 games (about 1 in 3 slate days Jan-Jun in past seasons).
- WATCH: UV2 +48.5% first half vs +2.9% second half; ranks 6-10 from 12-01 -3.8, 11-20 -6.4. -> DEPTH11
## DEPTH11 - done 12-28. Agent's figures, not re-checked. Underdog depth stays at 10
- UV2 top 4/6/8: ROI change ~0, total dollars -79/-32/-16. UVF4 the same. Ranks 1-10 all above break-even over three seasons; recent weakness of 6-10 looks like noise.
- PAPER: Fliff 2-pick from the top 5 instead of 10: ROI 29.4 -> 60.6, dollars 38 -> 52, both halves up, leg estimate +31 [+7,+56], null p .05. One 60-day window, seen before (F1). PP anchor top 5: fewer dollars, no.
## FTOP11 - done 12-28. Agent's figures, not re-checked. Fliff top 5: did not break, NOT proven -> PAPER (already tracked as R78/F1)
- Live F2 = R65, strict price list; shares ~77% of legs with the latest-price list used in DEPTH11/ATTRIB11/POOL11. Same result on both: top 5 61% vs 30%; most cautious pricing 40% vs 15%.
- No concentration, no stale-price or grading artefact. ~20 looks; no such effect on UD or PP in three seasons. Chance truly better ~70% (judgement), likely true gain +5..+10, needs 660 days for +10.
- Idea needing owner OK: capture Fliff's board a second time near tip.
## EARLY11 - done 12-28. Agent's figures, not re-checked. NO GAIN, nothing to prepare
- Lines off the books do not pay more at season start, after the All-Star break, after the deadline, in playoff round 1, or after a trade/long absence. No window above break-even in every season. No avoid rule either.
## Page speed check 12-28 18:0x UTC
- Owner page: first open after any slip change rebuilds the view (stored build times 8-92 s since 12-20; 12-28 18:00: 43 s with no DB load), then a stored copy is served. NOT caused by the x2 switch. The cpdb burst at 15:26 (~22 heavy queries) made it time out (>90 s).
- Nothing warms the page after the X2 publish or a recheck swap. TONIGHT: run audit_x2_pages.py right after publish (it opens and stores the view). Permanent warm-up/faster query -> PAGE11 (prepare only).
- Asked owner 15:45 UTC: pause cpdb-autopilot 20:45 UTC until slips checked. NO ACTION without his yes.
## PAGE11 - prepared 12-28, NOT deployed (page/code.diff, wf.diff, apply_view.py, RUNBOOK.md). Tests rerun by coordinator
- 80-90% of a rebuild is the whole-slate board query, which the X2 screen does not need. Expected first open 5-9 s (3-5 s with the view change) instead of 40-90 s. The phone gives up at 60 s.
- The injury snapshot changes every 15 min in the evening, so the stored view goes stale then too: warming alone lasts minutes. Tonight: tell the owner to reopen once if it fails.
- Earliest 12-29 with owner's yes; the view change is a DB change and is named separately.

## 2026-12-28 22:14 UTC: first live publish, Underdog late
- 22:02 published 5 slips (Fliff 3, PP 2). UV2/UVF4 missing: scoring reached final2 at 21:58 with status no_day_baseline; the DAY baseline (run 52393187169) finished only 22:02.
- Cause: baseline v2 gate waits while P1 runs. NBA P1 Weekly Static (Mondays 19:00 UTC, run 52363758682) was still running at 22:14 (step 3f since 20:20). First try deferred after 902 s, second waited about 600 s.
- Recovery: dispatch tasks=score:2026-12-28; 3 Underdog slips inserted 22:10:56, the first 5 unchanged. Pages OK: owner 8, Jon 8, Jessi 5. No second text.
- Repeats on Mondays while P1 is long (next 01-04). Two fixes to prepare, not deployed: the baseline does not wait for P1; scoring waits for, or reruns after, the DAY baseline. alert.diff only covers "no X2 row at all", so extend it to a missing set.
- 23:40 UTC late check: 8 slips pending, same built_at, pages 8/8/5. No leg player flagged in sources stamped up to ~22:00 UTC; nothing fresher found, posted lines not rechecked (last boards 21:19-21:29). x_online_* has no rows with game_date 12-28 and injury_report_snapshots stopped at 21:15: check why.
- P1 run 52363758682 ended FAILURE 22:29:58 (officials register, verify loads, certify weekly layer, stale sources, step 3f). Also failed 12-21 and 12-14, then a rerun passed. Look at 3f (over 2 h) with backlog 56. NBA Final Chain 23:29 failed: cause not checked.

## MONDAY11 - prepared 12-29 01:5x UTC, NOT deployed (monday/monday.diff, RUNBOOK.md)
- Baseline waited for P1 until its claim passed 3 h (claimed 19:01:28, wait ended about 22:01:30). Its real needs from P1 are loaded in ~43 min. Fix: ignore P1 after 75 min; scoring waits up to 12 min for the DAY baseline. Tests pass.
## RECHECK FAULT 12-28: no late scratch check ran on the X2 slips
- nba-final-recheck crons (22:00-00:30 UTC) did not start before tip; the only evening run (00:16) was the delayed 15:35 tracker cron. All 8 slips: recheck NULL. The official 00:00 UTC report lists none of the 17 players, so no harm. 12-23 verify log shows the same (41 slips, no stamps).
- Workaround: dispatch nba-final-recheck.yml env AUTO=1 at about T-60 and T-35. Permanent: dispatch from the scheduler as NBA Close Capture is (it fires on time). Needs owner yes.
- CORRECTION: the injury feed did NOT break. injury_report_snapshots loads around P3 and next day by design; x_online_inj_live loaded 00:00 UTC report at 00:12.
- NBA Friend Page Run (schedule, grade, FLIFF) fails with KeyError 'team' in old-engine nba_friend.slips grading (also 12-25, 12-26, 12-27). Jon's X2 page is served and correct.
- NBA Close Capture already stores app closing boards (PP, UD, Sleeper, Fliff) daily; backlog closing-price item is only the sportsbook close.
## SCRATCH11 - done 12-29 04:0x UTC (coordinator, x2_pub_dry hist, 10-20..12-22, sampled days, small)
- Six live sets: 9 of 228 legs void (3.9%), 9 of 88 slips touched (10%). Slips with a void: none lost money, together +5.71 at $1. All-board void rate 12-18..12-27: Fliff 2.5, UD 3.0, PP 3.5% (PP includes pushes).
- Voids also include scratches after the last check and pushes, so the re-check can save only part of this. Fixing its timer is right but worth little; priority below the Monday fix.
- CLV11 not run: already answered by LINEMON11/TIMING11/PPGONE11.
## OWNER DECISION 12-28 23:43 Bogota: item 7 YES. The rest (1-6, 8-10) "not really useful": DECLINED. Do not deploy, do not ask again.
- So: the stored-price clean-up is NOT run before 01-01; PrizePicks sets stay as they are; cpdb job untouched; Monday and re-check fixes not deployed. If an Underdog set is missing on a Monday, rerun scoring by dispatch (tasks=score:DATE), as on 12-28.
## CLOSEODDS11 - LIVE 12-29 04:5x UTC (nba/x2_close_odds.py, .github/workflows/nba-x2-close-odds.yml)
- Starts with NBA Close Capture (first tip - 25 min). Only games and markets of the day's X2 legs, PP first, hard cap 10 credits a date. Tables nba_research.x2_close_odds, x2_close_odds_runs. Nothing live reads them.
- Full pull would be ~20 credits a game (80-240 a day), hence the narrow pull. 8 tests, dry run, one paid test: 1 market = 1 credit, 123 prices.
- Limits: quarter and half legs not covered; for later games it is the last price before the first tip. First real night 12-29.
## CHECK 12-29 06:0x UTC: backlog 7 (period model) not rerun. PERMOD11 already did it (UV2 25.4 -> 16.3, UVF4 64.5 -> 40.2) and its rule stops the combo variant too. CLOSED.
- RULE: before queuing a study, search RESULTS11, r9/r10 results and the prior-work index. Two queued items (CLV11, PERIOD) were already answered.
- 24 candidate ideas searched against past notes: nearly all already covered. Not covered: national TV games (data not stored), team exposure across a day's slips. What moves the answer now is graded live slips and CLOSEODDS11.
## TEAM11 - done 12-29 (coordinator, team11/, rule written first). NO GAIN: no team cap needed on Underdog
- Top-20 legs of the live-filtered UD pool, 484 days, 9,108 legs. Pair correlation: same team -.012 (n 9,654), opponents +.004, other games +.002. Same team minus other games -.014 [-.035,+.007].
- 26-27 alone -.090 [-.143,-.031], i.e. teammates offset each other (60 days, one of three cuts: not used). PP and Fliff not tested.
## FIRST LIVE NIGHT 12-28, graded 12-29 12:43 UTC: -6.88 at $1 (Fliff 0-3 -3.00, PP 0-2 -2.00, UD UV2 0-2, UVF4 3 of 4 pays 1.12 -> +0.12). Unique legs 8 of 17. 12 full-game legs checked against the box score by hand: all match; 5 quarter/half legs not checked by hand.
- FAULT FIXED (reported to owner): Final Chain graded at 11:45:39, settlement written by X2 Legs Daily about 11:46, so all 8 stayed pending. Regraded by dispatch; added step "Grade the published X2 slips" to nba-x2-legs-daily.yml (commit b014739e), test run ok. First real use 12-30.
- OPEN, small: baseline replay check for 12-28 says DIFF (C max 1781, D max 16; the phi values are stored as scaled integers). Not explained; likely input rows corrected between the live build and the replay. Look before 12-30.
## OWNER 12-29 09:17 Bogota: did not place 12-28, probably not 12-29. Accumulated HELD AT ZERO, tracking goes on, forever research goes on.
- New key x2_live.acc_since = 2099-01-01 (stake, "Accumulated" line of the three texts, Jessi's page total). since stays 2026-12-28, so pages, results and grading are unchanged. When he says he starts placing: set acc_since to that date. Files: x2_publish_slips.py, p3_text.py, main_ui/x2_pages.js, Jessi page v1.6.3. Tests: 2 new, page suites pass; engine test not run (needs a local database, file not changed).
- Baseline replay DIFF of 12-28 (and 12-26): most likely NBA box-score rewrites overnight (10,505 rows updated in player_game_log); not proven. Live rows used what was known.
## REPEAT11 - done 12-29 (coordinator, rule first). NO GAIN
- Same player, stat and side again within 14 days vs fresh: edge -1.2 pts [-2.6,+0.3], negative in all 3 seasons (9,484 repeats). After a win vs after a loss: +0.8 [-1.5,+3.0]. Underdog pool, 23,390 legs.
## TEAM11/REPEAT11 extension - done 12-29 17:0x UTC (rule first). Same questions on every other stored pool with 400+ legs (19 pools, tests 57, Bonferroni)
- Cells that exclude zero: 0. Fliff pools have only 26-27 (about 1,350 legs) so a small effect would not show. Output repeat11/ext.txt.
- Gemini 429 again 17:00 UTC. "Legs offered per player" not run: breadth already covered in an earlier study (H1 breadth).
## 12-29 22:07 UTC: second live publish. 16 slips (PP 5, UD 6, Fliff 5), all six sets, pages OK (owner 16, Jon 16, Jessi 8). Owner 18:01 Bogota: still testing only, grading reviewed 12-30, research continues.
## AGREE11 - done 12-29 (coordinator, agree11/, rule first, 9,108 top-20 UD legs, 3 seasons). NO GAIN
- Leg also listed by the older UD ranker: +0.4 pts [-2.1,+2.9]. Also in the PP lists: +0.2 [-3.2,+3.5].
- Ranks 1-7 vs 8-20: edge +3.0 vs +0.8, diff +2.2 [-0.4,+4.7], positive in all 3 seasons but fails the 98.3% interval. No winner's curse at our top. In line with DEPTH11 (depth stays 10).
- Reading: arXiv 2612.08019 (tennis): recalibration fixes levels, not ranking; the model adds little once the price is known near the start; ROI falls with edge size. arXiv 2605.16066 (football): ROI peaks near 0.2 EV, then declines (winner's curse). DFS articles: correlation pairs (we found the app discount larger), break-even tables (known).
- CLOSEODDS11 first real night 12-29: started 23:35:19 UTC with Close Capture, 10 of 10 credits, 9 games, 895 prices, every PP leg's stat covered. 8 UD quarter/half/fantasy pairs not covered, Fliff mostly left out by the cap.
## PRICEGAP12 - done 12-30 (coordinator, rule first, 759k priced legs, nba/research_x2_pricegap12.py). CURRENT MIX RIGHT, keep
- Win on price and baseline together, UD 3 seasons: price t 37, baseline t 6.8; PP 26-27: price t 5.6, baseline t 2.0. p_win log loss beats price alone (UD -4.8e-4) and baseline alone (-141e-4). Same for few or many books. Claimed-edge 2%+ UD legs: claimed .550, hit .550.
- NOPRICE12 (upper bound of a missing price, baseline only): UD top 10 -5.3 pts a leg [3.4,7.2], all 3 seasons; PP -1.5 [-0.3,3.3].
- NOPRICE13 (exact live code, price blank, other apps' lines kept, 482 slates) running from 01:59 UTC 12-30.
## NOPRICE13 - done 12-30 03:3x UTC (coordinator, rule first, nba/research_x2_noprice13.py). THE MISSING PRICE COSTS PICKS
- Exact live code on 456 slates before 11-22-26 (99.8% equal to stored p_win), same legs, strict price present or blank, other apps' lines kept. Top 10 a day, edge = hit - break-even:
  UD Unders +2.7 with, +0.2 without: diff +2.5 [+0.7,+4.2], +2.6 / +2.4 / +2.4 by season. PP regular +1.9 with, -0.5 without: +2.4 [+0.6,+4.3], +2.7 / +2.3 / +0.7. Top 20: UD +1.7 [+0.5,+2.9], PP +2.2 [+0.9,+3.5].
- Without the price the claims are too high (UD claimed .583, hit .523). Nearly all of our leg edge comes with the price.
- Fits EVAL11 (five weeks, -0.5 [-9.5,+8.7] ROI points: too short to see it). REPLACES the "coin flip" reading of the price repair. Limits: plain top-10 lists, not the live slip rules; PP before 26-27 is a proxy (PROXY11); more other-app lines this season may soften the loss (26-27 alone 32 slates, wide).
- Action: tell the owner once with these numbers; fix prepared in repair/ (applies cleanly to the live workflow 12-30). His decision.
## NOPRICE14 - done 12-30 05:12 UTC (rule first; slip level, exact live code, 488 slates to 12-28, one slate lost to a timeout). GO
- ROI with / without the price, plain top 10 a day, every combination: UD 2-pick +10.6 / -0.1 (diff +10.7 [3.5,17.9]); UD 4-flex +19.6 / -0.5 (+20.2 [6.7,33.7]); PP 3-power +10.5 / -6.7 (+17.3 [6.0,28.3]). PP 4-flex is the same number by arithmetic (6x / 1.5x equals the average of its 3-sets), so it is not a separate test. Better in each of 3 seasons; since 11-22 (32 slates) +15 / +30 / +22, intervals include 0. Months better: 14, 13, 16 of 21.
## PRICE REPAIR - DEPLOYED 12-30 05:43 UTC (owner "Do it" 12-29 22:36 Bogota, after "be sure"; replaces his 12-28 no to items 4 and 5)
- nba-p3-afternoon-light.yml: odds step moved from after the boards to just before the PrizePicks board, timeout 10 -> 4 min (commits f0fa7687, b26cbc18; live file sha256 f56ad63c... equals the tested file). Rollback: revert both commits.
- History: p_strict restored from x2_legs.p_mkt, 11-22..12-29: x2_strict_price 207,617 rows, x2_final2_price 38,821 rows; check: 0 missing, 0 different. Backups x2_repair11_strict_bak, x2_repair11_f2price_bak. Undo: repair/cleanup_rollback.sql (run by date ranges; the one-shot update of the big table is too slow).
- First live use: P3 of 12-30. Expect price_used = price_available in x2_daily_final2 for UD and PP.

## 12-29 graded by itself 11:46 UTC (grading step works): 16 slips, 5 won, -0.69 at 1 (PP 0/5 -5.00, UD 3/6 +1.62, Fliff 2/5 +2.69). Two test nights -7.57 on 24. Accumulated held at 0.
## ONESIDE12/13 - done 12-30. One-sided sportsbook prices (fanatics steals+blocks Over only; Over-only alternate ladders, 9 books), which the legs builder drops. NO GAIN.
- Runs 52757819526 (leg) and 52760709028 (slip). Rules written first (oneside/STATE.md), 2 leg hypotheses, 2 slip variants.
- Leg level: alternates beat our number on log loss in all three seasons (core +61e-4, combo +84e-4 joint v recalibrated baseline; price t 27-29, baseline t 10). Steals+blocks: 26-27 only, joint +16e-4 [-1.3,+31.5]; not proven.
- Slip level, live pool, 454-456 slates to 11-21. B = joint number on those legs, C = drop those legs:
  UD 2-pick: 24-25 B +2.8 C +2.1; 25-26 B -4.3 [-8.0,-1.1] C +0.2; 26-27 B -0.2 C -2.5. UD 4-flex all: A +17.6 B +15.4 C +18.4; B-A -2.2 [-6.5,+1.6], C-A +0.8 [-4.4,+5.4].
  PP 3-power all: A +8.8 B +4.0 C +9.0; B-A -4.7 [-8.1,-1.3], C-A +0.2 [-1.7,+2.0].
- Why: only 5.6% of UD and 1.5% of PP live top-10 legs have such a price; more accurate on average, but it brings in worse picks (same as PERMOD11). Keep the current code.
- Limit: slip step stops 11-21 (later stored scores lacked prices), so fanatics steals+blocks is hardly tested at slip level. Reopen only with 60+ more days.
- Side check, UD live top 10 this season, leg ROI: quarter/half legs n 151: to 11-21 +24.8 (se 17), from 11-22 +1.1 (se 8.7). No fault. Priced full-game legs from 11-22 were chosen WITHOUT the price (-19.3, se 10.5): the fault repaired 12-29.
- Fact: the odds source lists player_points_q1 / rebounds_q1 / assists_q1; not requested by us. No period price on any leg. Never bought. -> backlog 66.
## RANK12 (PrizePicks part) - done 12-30. NO CHANGE. Leg ROI by rank, regular lines, stored p_win: 24-25 top 10 +0.1/+3.6/+0.4 (ranks 1-3/4-6/7-10), 11-20 -1.6/-2.7; 25-26 +5.7/+4.9/+5.7 v -0.2/-1.2; 26-27 -2.1/+1.7/-0.6 v +6.7/+8.0 (se 5-7).
- This season's inversion is not in the two large seasons and is within noise; part of it was built without prices (from 11-22). Keep ranks 1-10. Fliff: raw pool only looked at, not the live rule, so no conclusion.
- QUERY TRAP: x2_final2_v has null p_win rows; ORDER BY ... DESC puts them first. Always filter p_win>0 and p_win<1.
## Q1ODDS - live recorder from 12-30 (owner's yes 08:52 Bogota). nba/x2_q1_odds.py + nba-x2-q1-odds.yml, starts beside P3, cap 24 credits a day, tables nba_research.x2_q1_odds, _runs. Nothing live reads it.
- One-game check 13:56 UTC (Pistons home game): 1 credit; only FanDuel, only Q1 points, 8 players, both sides. No Q1 rebounds or assists at that hour. Q1 rebounds are most of the Underdog Q1 board, so the use may be small. Look again at pick time.
- Judge after 3-4 weeks: does the Q1 points price beat our number on Q1 points legs, then slips. Owner's rule 12-30: live only if clearly positive and nothing gets worse.
- Off switch: disable the workflow or delete the workflow_run trigger.
## STATBIAS12 (replaces backlog 65) - rule written 12-30 14:0x UTC before outcomes. Live-pool top 20 (UD Under, PP regular; p_win/be, one leg a player), claimed minus hit by stat, 24-25 / 25-26 / 26-27. A stat counts only with the same sign in all three seasons and pooled |t| > 3 (~25 cells looked at). Then a drop test on slips.
- RESULT: NO GAIN, no stat passes on either app. Underdog big stats (points, PRA, rebounds, reb+ast, assists, pts+ast, pts+reb, threes; n 700-1,400 each) pooled gap within +-1.4 pts: claims are honest by stat.
- Closest: Underdog steals Under, same sign in all three seasons (-5.9 / -9.9 / -6.1), pooled -6.7, t -2.5, n 338 (261 this season), leg ROI -2.7. Fails the t > 3 rule; 1 of ~40 cells. PAPER watch only: re-read once at n >= 600, no other look.
- PrizePicks: signs flip between seasons everywhere (e.g. assists Under +4.5 / -2.1 / -10.5; rebounds Over -1.2 / +8.7 / -16.1). Nothing to act on.
## BACKLOG 64 Fliff part: CLOSED as duplicate of DEPTH11 / FTOP11 (top 5 PAPER, R78). Gemini 429 again 17:0x UTC 12-30. Web pass: blowouts, stale lines, Under lean only; all closed families.
## ANCHOR12 - rule written 12-30 17:1x UTC before outcomes. Live-pool top 10 (UD Under; PP regular) split by price source: P same line, L moved from another line, C apps' median, N none. Drop or replace a group only if its leg ROI is below the rest in all three seasons AND the pooled gap > 3 se; then paired slip test. 8 cells. Days to 11-21-2026 (later scores lacked prices).
- RESULT: NO GAIN. No price-source group is below the rest in all three seasons on either app; nothing to drop.
- Leg ROI (se), 24-25 / 25-26 / 26-27 to 11-21. UD: P +8.4 (2.4) / +2.7 (2.3) / n 19; L -6.5 (9.6) / +7.0 / -8.0; C +21.2 / +18.4 (9.3) / -1.2 (10.7); N -7.3 (6.0) / +9.9 (6.1) / +8.6. PP: P -1.5 (3.6) / +4.2 (3.5) / n 12; L +3.3 (2.5) / +5.0 (2.7) / -14.2 (10.8); C n 22 / +19.8 (9.1) / +3.8 (6.4).
- Fact: this season to 11-21 only 19 of 295 UD and 12 of 281 PP top-10 picks had a same-line price, against 82% (UD) and 35% (PP) in the two past seasons.
## PRICESHARE12 - done 12-30. No fault. Same-line price on the regular main-stat board, sampled days: PP 61-78% in 25-26, 72-81% in 26-27; UD 98-99% in 25-26, but 13-82% in 26-27 because Underdog's ordinary board shrank (78-137 main-stat Unders and Overs on December nights) and what is left is lines books do not post.
- Every stored price is used by the formula (P legs = legs with a price; under 1% exceptions, 367 of 50,000+).
- So top picks are mostly unpriced by SELECTION: a price pulls a claimed edge down, so priced legs rarely reach the top 10. Expect the 12-29 repair to work mainly by REMOVING bad priced picks, not by filling the slips with priced ones.
## 12-30 graded by itself 11:49 UTC: 8 slips, +1.81 at 1 (PP +3.00, 1 of 3; UD -2.81, 1 of 4, one leg void (Quickley out); Fliff +1.62, 1 of 1). First build with prices: strict = latest on all apps (UD 1,090, PP 2,098). Three nights: -5.76 on 32.
## SWAP12 publish before the paper tracker: PUBSAME12 run 52848537332, 32 of 32 slips identical. NOT live: auto mode blocked scheduling it; asked the owner 12-30 evening. Files swap/new.yml, old.yml.
## CROWD12 - rule written 12-31 12:4x UTC before outcomes. Live-pool top 10 (UD Under, PP regular, p_win/be, one leg a player): legs from a game giving 4+ of the 10 v the rest, slates with 5+ games, three seasons to 11-21-2026. Act only if lower in all three seasons and pooled gap > 3 se. 2 cells.
- RESULT: rule not met, no harm from crowded games; the opposite on Underdog. Leg ROI (se) crowded v rest: UD 24-25 +18.5 (6.6) v +5.2; 25-26 +14.7 (6.0) v +5.9; 26-27 +47.8 (34) v +3.0. PP 24-25 +1.4 v -3.3; 25-26 +3.8 v +4.4; 26-27 +21.1 (15.9) v 0.0.
- UD pooled gap about +13 pts, naive t about 2.6 (legs of one game are correlated, so really less); the direction was not predicted and PP does not confirm it. A LEAD, not a finding. Next: slip-level test of the UD one-game limit (now 34% of slips) at 50% and none, with losing days and drawdown. Rule before running: paired interval above 0 pooled, all three seasons positive, drawdown not worse.
## EARLY12 - 12-31 early slate (first tip 18:00 UTC). Published 17:53:48, 22.5 min after P3 started (17:31:16), 6 min to spare. 7 slips: PP 4, Fliff 3. MISSING: UV2, UVF4 (Underdog) and F3.
- Cause: day baseline (layer D) absent. P2B took 107 min and was cut in "Refit the confidence deduction model" (15 min in; 75-86 min on 12-29/30). nba-x2-baseline-v2 waited 15 min for it (16:51 run: deferred_pipeline_running), then at 17:29 stood aside for P3 (deferred_p3_about_to_start). Built 17:55:16 in 7 s, too late: a rerun needs about 14 min, publisher closes at the first tip.
- Fix prepared, NOT live (needs the owner's yes): swap/bv_new.py (sha bd4b0ab3; live = bv_old.py 8993e012). DAY build runs at once inside 45 min before P3. Replay of clocks: both failed runs today would have built; evening, morning and C+D cases unchanged.
- With swap/new.yml (publish before the tracker): tracker took 17:49:40-17:53:19, so 3.6 min more margin today.
- Playability step: 338 s today (17:44-17:49), 15 times the scoring itself. Look at it: backlog 71.
- Q1 recorder: 8 games, 8 credits, FanDuel points only. Pages: audit after publish. Texts sent 17:53.
- Next early slates: 01-02 (18:00 UTC, 10 games), 01-10, 01-14, 01-16, 01-17 (15:30 UTC), 01-18, 01-24, 01-30, 01-31.
## 12-31 graded by itself 11:48 UTC: 7 slips, +4.47 at 1 (PP +3.50, 2 of 4, one leg void; Fliff +0.97, 1 of 3). Four nights -1.29 on 39 (PP -0.50, UD -3.07, Fliff +2.28).
## Monthly refit 2027-01: player models stored 11:58 UTC by the morning run; the price-mix settings (final2_month, 3.72m legs, 11 min) were waiting for the late GitHub cron, so the same task was dispatched 13:51, done 14:03. Coefficients close to December. First refit on restored prices. x2_daily_params (PrizePicks pool, x2_daily_final) has no refit job and stays at 2026-12: backlog 72.
## CROWD13 - done 01-01. Underdog one-game limit 34% (live) v 50% v none. 487 slates to 12-22, live UV pool, live builder, 100 draws (crowd13/live.py). NO ADOPT; a volume option.
- UV2 at $1 a slip: 34% ROI +11.4, 2.61 slips, profit +145, drawdown 35, losing days 46%. 50%: +11.1 (diff -0.3 [-3.3,+2.5]), 3.60 slips, +194, 39, 53%. None: +9.7 (diff -1.7 [-5.3,+1.8]), 4.21, +198, 41, 53%.
- By season 50% v 34%: -1.4 / -0.5 / +3.7. UVF4: 50% changes nothing; none +30.7 v +36.2 (diff -5.5 [-18.1,+7.5]).
- The leg-level lead of CROWD12 does not turn into slip ROI. 50% gives about a third more profit for about a third more stake, more losing days and slightly more drawdown: fails the owner's rule of 12-30 (nothing worse).
- A first run on lowcnt/X.pkl was wrong (low-count stats only, not the live list) and is discarded.

# Forever backlog (coordinator). Status: OPEN / RUNNING / CLOSED
1 DISC11 count-shape pricing: discreteness, integer vs half lines, zero inflation, skew, mean vs median - CLOSED (no gain; two PAPER)
2 POOL11 hierarchical pooling of residual edge; which live sets are real; when to retire or scale a set - CLOSED (no ranking gain; pause rule PAPER, needs owner)
3 OFFER11 which legs get offered: selection, rounding, who copies whom, first listing, thin menus - CLOSED (no gain)
4 PROXY11 PP anchor and Fliff favourites rebuilt from sportsbooks on 24-25 and 25-26, and playoffs - CLOSED (stand-ins fail; 4 of 6 sets have 60 days only)
5 Gemini new-angle pass (quota error 429 at 05:15 UTC 12-28, retry each check); 429 again 06:12 and 07:28 UTC (3 models), 09:09 UTC; 429 again 04:0x UTC 12-29 - OPEN
6 COMBO11 joint model of two stats of one player (copula) for combo props - CLOSED (no gain)
7 PERIOD11 quarter-1 / first-half markets as their own rank family (small lines, separate model); plus period combos from parts - STOPPED (was stuck on a web permission prompt; main questions answered by coord/ud.py, ATTRIB11, PERBASE11; period model done in PERMOD11: worse picks; combos stop by its own pre-set rule) - CLOSED 12-29
8 Rank by probability that p_win is right (conformal selection), not by p_win - CLOSED (uncertainty penalty no gain, IDEA9A)
9 Leg reuse across apps: same leg on two apps, exposure vs edge - CLOSED (exposure caps covered in VARY)
10 DYNLEG11 dynamic number of legs by available edge that day - CLOSED (no gain)
11 Foul rate / referee crew effect on low-count stats - merged into 22
12 Live forward evidence: tracker rules R76-R85 plus live X2 results, weekly - RUNNING from 12-28
13 LEGMON11 leg-level live monitor: hits minus claimed probability on every candidate leg - CLOSED (no gain; season-to-date pause rule blind to fading)
14 FADE11 rolling-window pause rule for a fading edge, pooled and per app - CLOSED (PAPER; insurance only, costs in real UD seasons)
15 Near-tip sharp price move toward/against the pool's legs as an outcome-free edge monitor - BLOCKED (no 26-27 close snapshots; predicted CLV already no gain, SHARP9)
16 SHADE11 where the PP anchor and Fliff edge comes from: Sleeper/Fliff price minus sportsbooks - CLOSED (edge unexplained by any price; closing-price test needs owner)
17 SPLIT11 when books split on a line: which books on which side, fed into p_win - CLOSED (no gain)
18 UNDER11 PrizePicks Under lean, three seasons, multi-season PP set - CLOSED (no gain)
19 CLOSECAP closing prices of the day's anchor legs, capture design + credit cost - NEEDS OWNER
20 LOWCNT11 low-count legs value pool, all apps, zero-heavy blend against each app's price - CLOSED (no gain)
21 LATE11 late-season behaviour: clinched / eliminated / tanking teams, Feb trade window, first weeks after the break; do the live sets hold, should any set or player group be dropped then - CLOSED (no gain)
22 REF11 merge of item 11 with referee foul/pace tendencies on free throws and points, only if crews are known before the pick time - CLOSED without a run (referee features no gain in RESID_R1 and R6TEST)
23 ATTRIB11 what drives the Underdog and Fliff sets' profit: model, multiplier, luck; same test that exposed the PrizePicks anchor - CLOSED (finding, nothing to adopt)
24 MULT11 Underdog low-multiplier full-game legs overclaim: drop or shrink them; and 4-pick Standard against Flex-4 on the live ladder - CLOSED (no gain; Standard-4 PAPER, owner option)
25 HIGHP11 are our highest claimed probabilities (65%+) honest, tested on past-season alternate lines with a book price; bears on Fliff favourites - CLOSED (no gain; F3 planning lowered)
26 TIMING11 value of re-ranking with later prices at the recheck times, past seasons with window and close snapshots - CLOSED (no gain; place early)
27 STEAL11 low-line steals and blocks favourite Unders: true book error or a de-vig artefact; Fliff, Sleeper, Underdog - CLOSED (no gain)
28 LOWLINE11 general Under lean at low lines across all low-count stats, learned on two past seasons with proper de-vig, applied forward - CLOSED (no gain)
29 UDPAY11 what Underdog really pays on Flex-4 (6x or 7.2x) and 4-pick Standard (12x?), from stored quotes only - CLOSED (7.2/1.4 and 12x; paid amount unread)
30 ALLOC11 how to split stake across the six sets using the cautious (shrunk) edges instead of backtest ROI; also prices PrizePicks options A/B/C on the live ladder - CLOSED (supports B or C for PrizePicks; owner decides)
31 DRIFT11 p_win worse than its own book input at low lines since Nov 2026: cause (inputs, baseline, coverage), effect on live sets, fix for approval - CLOSED (fault confirmed; repair needs owner)
32 FAULT11 same missing-price fault simulated on two past seasons: do Underdog slips win more with or without the price - CLOSED (restore price, .90)
33 REPAIR11 prepare and test the price repair and the refit clean-up, no push - READY, ASKED OWNER 12-28
34 PERBASE11 period baselines when the period log stops at 12-10: effect on first-half / first-quarter legs - CLOSED (no fault)
35 LINEMON11 app's own line move after our pick (lowered vs raised) as an edge monitor without outcomes, per set - CLOSED (no gain; place PP first)
36 ODDSFAIL11 odds step fails completely -> X2 slips blocked until 60 min before tip: small fallback - READY, owner OK needed, not urgent
37 PPGONE11 what PrizePicks does to our picks before tip (27% gone or re-typed): direction, timing, results if not placeable - CLOSED (no rule; place at once)
38 PERMOD11 a proper model for first-half and first-quarter legs (half of the Underdog picks, no book price): rotation, period shares, joint combos - CLOSED (no gain)
39 RESTATE11 Sleeper, Betr and other rejected or weak sets were judged on scores that lacked the book price since 11-22: re-judge with the price restored - CLOSED (none rescued; Sleeper blend PAPER)
40 BLEND11 Sleeper blend rule (mean of p_win and baseline) applied unchanged to Betr and to the other apps' past seasons - CLOSED (not confirmed; Sleeper blend dropped)
41 PARADOX11 why more accurate probabilities do not give better picks in 26-27: selection, multiplier, noise; what should the ranking target be; bears on the price repair - CLOSED (luck; restore stands)
42 price for full-game legs only against all legs: forward paper comparison once the price is restored - OPEN (after owner decision)
43 TRACK11 separate paper tracker for the open PAPER ideas (4-pick Standard, price on full-game legs only, max 2 a set, PP closing health line, Sleeper long-multiplier shrink), own table, no touch on live files - CLOSED (not deployed; monthly after-the-fact report instead)
44 SLMULT11 Sleeper long-multiplier overclaim: fixed shrink, forward only - part of 43
45 EVAL11 lower-noise way to compare rules (leg-level, expected value, control variates), re-read past verdicts that were only undecided - CLOSED (standard adopted for research)
46 COHIT11 do legs of one slip hit together more than their rates imply (rank, stat, app, day): decides Flex vs Standard and the price result - CLOSED (independent; luck)
47 DOC11 rounds 10 and 11 written into the final document (V6 draft) with the closed-families list refreshed - DONE
48 SMALL11 today's kind of slate (4 games): does the live publisher fill the six sets, what falls back, past ROI on 2-4 game days - CLOSED (fills; 5-8 slips expected)
49 DECAY11 does an app's mistake fade as a market gets older (weeks since a prop type first appeared, start of season, after a payout change); first-half legs on Underdog above all - CLOSED (no fade seen; supply shift found)
50 alert and retry when the X2 publish is empty (extend item 36 patch) - ALERT11 READY, owner OK needed
51 PRED11 Underdog is moving Unders to prediction-market lines, which our sets skip: supply trend, value, real slip price, use in the 2-pick - CLOSED (keep out)
52 DEPTH11 how deep in the ranking to go (top 4 to 10) as the ordinary Underdog pool shrinks - CLOSED (UD no; Fliff top 5 PAPER)
53 FTOP11 is the Fliff top-5 surplus real or an artefact (stale prices, long odds, one stat, legs gone when placed) - CLOSED (PAPER, R78)
54 EARLY11 first weeks of a season have more lines off the books: do off-book legs pay more then (24-25, 25-26, 26-27), as a rule for next October - CLOSED (no gain)
55 PAGE11 slips page first open 8-92 s: warm it after publish and recheck, make the board query faster - READY, owner OK needed -> OWNER DECLINED 12-28
56. MONDAY FAULT (12-28): P1 weekly blocks the DAY baseline, so Underdog sets miss the first publish. Prepare the fix and tests before Mon 01-04; extend alert.diff to partial misses. Needs owner yes. - READY (monday/), owner OK needed -> OWNER DECLINED 12-28
57. RECHECK timers: dispatch the late scratch check from the scheduler; count how often a leg's player is ruled out between build and tip, and its cost. - MEASURED (low value, see SCRATCH11); scheduler fix waits for owner OK -> OWNER DECLINED 12-28
58. CLV11: use the stored app closing boards (Close Capture) to measure whether our legs' lines move our way before tip, per set. No new cost. - CLOSED (duplicate of LINEMON11, TIMING11, PPGONE11)
59. Closing sportsbook price against our legs, PP first: judge after 2-3 weeks of CLOSEODDS11 (from 12-29) - RUNNING
60. TEAM11 team exposure across all slips of a day: several legs of one team on different slips, effect on losing days and drawdown; replay, no new data - CLOSED (no gain)
61. REPEAT11 repeat picks, and last pick won or lost - CLOSED (no gain)
62. AGREE11 two rankers agree - CLOSED (no gain)
63. PRICEGAP12 on legs with a sportsbook price: does our probability still add once the price is known, per season and app; and does it add more where the books are wide or few? If not, rank priced legs by price and unpriced by model (search notes first) - CLOSED: mix right; missing price costs about 2.5 pts a leg (NOPRICE13)
64. RANK12 - CLOSED (PP no change; Fliff = DEPTH11, FTOP11, R78)
65. NEARMISS12 -> STATBIAS12 - CLOSED (no gain); Underdog steals Under on paper watch, re-read at n >= 600
66. PERIODPRICE quarter-1 prices: RECORDING from 12-30 (see Q1ODDS); judge after 3-4 weeks
67. ONESIDE12/13 one-sided prices - CLOSED (no gain)
68. ANCHOR12 picks by price source - CLOSED (no gain)
69. PRICESHARE12 why only ~6% of our top picks had a same-line price in Oct-Nov 2026 (82% before): feed, books, new markets or lines; what more could be covered at no cost - CLOSED (feed is fine)
70. CROWD13 - CLOSED (ROI same; 50% is a volume option for the owner)
71. PLAYSLOW playability step takes 5-6 min before publishing: why, and can it run faster with the same output - OPEN
72. PPPARAMS PrizePicks pool settings (x2_daily_params) have no monthly refit: does an older month cost anything - OPEN
