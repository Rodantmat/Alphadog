# Round 10 results (coordinator notes)
## BLIND10 (done ~00:20 UTC 12-28) - red team; doc X2_BLIND10_R1.md
- HEADLINE: study prices every app as a guaranteed fixed multiplier. In California Underdog = "Champions" (peer-to-peer since July 2025) and PrizePicks = Arena (peer-to-peer nationwide since Aug 2025) - coordinator verified by web search (Legal Sports Report, Covers, SBC Americas, CDC Gaming, 2025). Payout = share of pool; shown amounts "up to". Our stored quotes: Underdog 26/26 match 3.5 x m1 x m2 and 344 Flex quotes; never reconciled against PAID entries. -> ask owner: do settled winners pay exactly the amount shown?
- Underdog Flex-4: help page 6x vs in-app 7.2x (12-23 read). adjusted_odds legs assumed to pay 1.00 (P5). Sleeper 100x pool prize / Fliff leftover pool = upside never priced.
- Boosts/free entries/deposit offers never priced (excluded by the assistant's reading of "no discounted lines").
- Owner-decision items: eligible location for entry; tax treatment at volume.
- TEST NOW items -> BTEST10 launched (late-posted lines, two builds, capture-to-placement drift, week-block bootstrap, best line per player, cross-app allocation, recency weighting, slip-EV quota, promo legs, boost arithmetic).
## ONLINE10 (done ~00:30 UTC 12-28) - economics beyond leg picking; doc X2_ONLINE10_R1.md. No test run.
- Biggest: California format (Underdog Champions pool; PrizePicks peer-group with minimum guarantee); AG sued DraftKings 12-21, PrizePicks sued 12-23 (agent's reading of web pages; not verified by me beyond the 2025 format switch).
- Promo arithmetic: Underdog Shared Picks boost 20/30% on 2-pick (needs a real second person; terms ban bonus abuse) +15.5/+23 pts at P=.31; Swipe 20% boost; Underdog Streaks 5-streak 20x; PrizePicks Flex Friday protected play ~+37 pts on one entry/week; profit boosts; new-user offers one-time; Fliff Extra Prize Payout (only adds, not in our maths).
- Tax: from 2026 only 90% of wagering losses deductible federally (itemisers) - owner/accountant matter.
- Testable: streak chain (sent to BTEST10 as T11); boost arithmetic (BTEST10 T10). Sleeper projections endpoint (rotowire) - undocumented, rights unchecked, not fetched.
- Stored placements: only 3 PrizePicks rows from 10-25 -> realised payouts never logged in this chat's tables (old chat has Saved Slips).
## DEPLOYMAP10 (done ~00:45 UTC 12-28) - read-only map: /home/claude/r10/deploymap10/DEPLOY_MAP.md
- Owner screen shows only nba_score.final_slips (today UD UDBR/UDHR + PP BKPP books). Jon's and Jessi's pages show NO slips since 12-22 (workers blank old slips; neither reads final_slips).
- Current grader wrong for PP 3-Power (uses 3-Flex table) and Sleeper/Fliff 2-picks (fixed 3.0x); cannot grade 1Q/1H/fantasy legs. UD multiplier units differ (x2 1.0 vs production 1.7857).
- UV Flex-4 and Fliff top-10 have no daily builder. PP anchor needs no new column (tracker R82 computes it).
- Plan: new publisher nba/x2_publish_slips.py after x2 scoring -> final_slips as X2_* rows; rollback = config row x2_live off. Unsafe before 12-28 slate (grader, mapping, builders, leg-gone bank, Jon/Jessi pages). Partial step possible: owner screen, R79-R82 sets (Fliff fav, UV 2-pick, Sleeper S1, PP anchor), drop-only, after grader fix + dry run.
- Owner questions: Jessi stake ($3 cap vs "stakes like mine" 11-24); UD cap 5 slips/day vs up to 7; variant-leg rule for Jessi/Jon; composition rules of 11-23; ranking for Jessi best-4/Jon tiers; Sleeper fallback trigger; in-app reads (Fliff <1.5 legs, UD Flex-4 tiers, PP adjusted odds).
- Launched: PUB10 (publisher DRY stage only, certify replay) and SLOLD10 (old Sleeper strategies audit + full-season rebuild).
## IN-APP READ, Underdog (Jessica's PC, Chrome b8956785, new tab group 214438289), 2026-12-28 00:55-01:00 UTC - coordinator, no entry submitted, picks cleared
- Account shows "Champions entry amount"; every leg carries Over/Under multipliers (balanced legs 1.87/1.87; e.g. 1.83/1.71); promos visible: 25% Boost ($50 max, 2+ picks, 2 left), 20% Boost Builder ($5-$100, 2+ picks, 1 left), 25% Soccer Boost. Balance $41.65. Max entry $5,000.
- 3 picks Under: Reaves 27.5 pts 1.71x, Murray 26.5 1.80x, Curry 26.5 1.74x -> Max 5.91x, Flex ~2.95x. Product of shown = 5.356 -> Max factor 1.1035.
- 4 picks (+ Maxey 25.5 Under 1.77x): Max 10.92x; Flex: "4 correct Up to 6.55x", "3 correct Up to 1.4x". Product of shown = 9.480 -> Max factor 1.152; Flex-4 top = 0.600 x Max.
- In x2 units (m = shown/1.7857; product 0.9323): Max-4 = 11.71 x Pm; Flex-4 top = 7.03 x Pm (study assumed 7.2 -> 2.4% lower on this quote); 3-of-4 = 1.4 (study's lower assumption). Flex-3 top ~2.95 = 3.14 x Pm (study 3.25 -> 3.5% lower).
- Wording "Up to" on Flex tiers (pool format). Owner says paid amounts are "very close" to shown.
- PrizePicks site: browser tool refuses the site (policy) - not read. Fliff (sports.getfliff.com): app loads in iframe, logged in ($235.75), not location-blocked, but shows sportsbook home / "Rotate Your Device"; Pick'Em board not found in this tab (owner's own Fliff tab uses DevTools phone mode) - not read.
## IN-APP READ, Fliff Pick'Em (owner's tab on Jessica's PC, tab group 214438289), 2026-12-28 01:07-01:10 UTC - no entry submitted, cart cleared
- Board reached via NBA channel -> category chips. Balance $235.75. Legs under 1.5x exist on upcoming games (3pt Made, Steals, Blocked Shots, Stl+Blk: 1.40x / 1.45x).
- 2-pick of two 1.40x legs ACCEPTED: Draymond Green 1.5 Steals LESS 1.40x + Brook Lopez 1.5 Blocked Shots LESS 1.40x -> "2 picks", "Play for 1.96x", "Max Payout 1.96x 2/2 correct", "1.96x Min prize" (= 1.40 x 1.40, floor 2 dec). Cart also offers "Add Boost", +$10 / +$50 / Max entry buttons; "$0.00 counts toward play-through".
- => Fliff favourites set is placeable; payout = product of leg multipliers as assumed. "Min prize" wording = extra prize can only add.
- PrizePicks tab: page Claude can't use (browser tool policy) - adjusted-odds payout remains unread.
## BTEST10 interim T13 (01:3x UTC 12-28) - PrizePicks adjusted_odds payout from stored real quotes: CLOSED
- Quotes 10-20..12-27, all-standard legs, different games, >=1 board-flagged adjusted_odds leg (table x2_btest10_q): 2-pick 3,805 at 3x; 3-pick 4,250 at 6x (Flex 3/1); 4-pick 4,237 at 10x (Flex 6/1.5); 5-pick 4,205 at 20x (Flex 10/2/0.4); 6-pick 3,855 at 37.5x (Flex 25/2/0.4), 1 exception. Flag does not change payout. Same-game slips sometimes cut (3-Power 5.75, 4-Flex 5/1.25) -> anchor slips must keep legs in different games.
- Today's R82 anchor: 4 of 10 legs quoted today at standard table. Help page: peer-to-peer pays the higher of leaderboard payout or Minimum Guarantee = standard table.
- Quote workflow nba-pp-payout-map.yml: no projection-id input; slipq mode has production side effects; gets quotes by browser-fingerprint impersonation through a proxy past the bot wall -> coordinator will NOT run or extend it. X2_PAYQ_R1 (12-25) had reached the same conclusion.
## HEAD10 (done ~01:4x UTC 12-28) - ceilings, loss decomposition, pool depth. Diagnostics only (hindsight oracles).
- Obtainable info (near-tip book price) ceiling, top-10/day: UD Flex-4 +31..+37, PP 3-Power +20..+23 (24-26), Betr +4, Sleeper -14. +30/+45 reached only with hindsight on most apps.
- Missing info ranked: (1) pre-tip minutes (explaining 10% of our minutes error, simulated): UD 2-pick +23-24, UD Flex-4 +48-50, PP 3-Power +39-49 pts; (2) confirmed lineup at build: +12..+43; (3) near-tip sharp price +2..+27. None testable: no timestamped history.
- 25-30 slips/day at +30% NOT supported on any app: our own claimed probability gives 0 slips/day at +30%; realised ROI over slips ranked 1-30: UD ~0..+1, PP -6, Sleeper -10, Betr -10, Fliff +3.
- WARNING: PP anchor and Fliff favourites have NEGATIVE ROI on our own claimed probabilities; profit is entirely hits above claim (+49/+61, +34 pts) -> unproven, one season.
- Calibration worst cells: 2 of 378 |z|>3 (1.0 expected), no persistence -> no repair target.
- Caveat: 26-27 "close" numbers unreliable (no close snapshot, 23-72% coverage, unreconciled). Table x2_head10_out. Doc local head10/X2_HEAD10_R1.md NOT pushed yet.
## FALLBACK10 (done ~02:22 UTC 12-28) - plan = SUB for all 7 sets, then shrink/drop. Doc local fallback10/X2_FALLBACK10_R1.md NOT pushed.
- Bank: own strategy's next ranked, depth 10 (Fliff top-10: 5; Fliff fav: whole list), different game+team from remaining legs, not already in that strategy's slips. No sub: UD Flex-4 -> 3-Flex; PP 3-Power -> 2-Power; PP 4-Flex -> 3-Power (never 3-Flex); 2-picks -> drop. Sleeper: no proven gain over drop.
- Line worse: UD/Fliff swap; Sleeper swap if worse >1; PP keep to 0.5 worse, swap at 1+; goblin swap; demon keep. Effect one-leg events: -2.4..+2 pts vs up to -18 if dropped.
- Ignore the "two gone, one sub, shrink" UD Flex-4 row. Line-move rules rest on thin samples.
## OWNER 21:09/21:13 Bogota: wants day-by-day season table in chat; stake ladder $1, +$1 per $25 accumulated, -$1 when it drops $25.

## MIN10 (minutes model) - DONE, NO GAIN, not adopted
- MAE better: -0.164 val, -0.133 26-27. Log loss flat (-0.00004 val, +0.00007 26-27). ROI: val gains do not repeat in 26-27; Fliff favourites -10.0 [-20.4,-0.8].
- HEAD10's "10% lower minutes error" used actual minutes (hindsight), not a reachable forecast gain.
- Starters lead: not adoptable, mixed. Storing confirmed starters = owner decision (needs an account at DunkAPI).
- Doc nba/research/X2_MIN10_R1.md (50a39df), script nba/research_x2_min10.py (05231a8), run 52207317361.
## PUB10 (dry publisher) - DONE; replay matches published ROI within $0.08 per set; doc X2_PUB10_R1.md. Grader and screen patches still open.
## DAY10 - season table shown to owner 12-27 (draw 43 + 12-23 + 12-25 + 12-26). 12-23 = rebuilt after the fact (no pre-tip UD/Fliff rows that day), not a pre-tip publication. 5th-95th pct over 100 pairings: ladder $913-$57,927, flat $172-$274.

## BTEST10 (T1-T13) - DONE, nothing adopted
- NO GAIN: late lines, two builds/day, best line by slip EV, cross-app allocation, recency weighting, EV quota, streak chain. No measurable effect: drift to placement (UD top-10 18% gone, PP anchor 11%). Intervals sound (week/day width 1.01).
- NOT TESTABLE: Sleeper/Fliff late lines, 5/15/30 min drift, Sleeper projections. NOT RUN: Betr late lines, PP morning build.
- T10 boosts = OWNER DECISION: one +25% boosted slip/day adds ~7-30 ROI pts to that set (UV2 +11, UVF4r +27, F2 +12, F3 +18, P5a +17, P5b +22).
- T6 dollars are at old stakes. Known NaN bug in to_cands (T8/T11) of nba/research_x2_btest10.py, computed locally. Agent exceeded the push limit (8 pushes, all [skip ci], pages builds triggered).
- Doc nba/research/X2_BTEST10_R1.md (dda5b49).
## Check 4 (02:44 UTC): run 52196037506 ended: hist part FAILED (statement timeout), so the 10 earlier dates through the publisher mapping are NOT certified. ROI replay itself is certified locally. Deployment build started (DEPA, DEPB): local patches only, coordinator reviews and pushes.
## DEPB (Jon/Jessi pages, ready text) - built locally, tests rerun by coordinator: all pass (902/367/9/155/15/33, ladder 0 mismatches). NOT pushed. Sent back for two fixes: Jon's Save must work (owner rule 11-11), Jon's old season ROI/history must stay (owner 12-22: history stays).
## DEPA v1 reviewed (03:15 UTC): 720 checks pass by its report; diffs read by coordinator. Sent back: shrink instead of drop when the bank is empty (UVF4, PP3P), and a rehearsal of the real LIVE path on the runner into nba_research.x2_pub_rehearse. Nothing pushed.
## SLOLD10 (old Sleeper strategies) - DONE: none earns a daily slip. Best H_NS105_4f +61.2 [10,119] rebuilt, 0.4/day, +21.6 on production's own slips; p about 0.38 after ~40 tries. Paper-track: NS105, NS109, S_ALL, S_T1. Correction to owner: S_ALL +54.4% was staked slips only (29 of 72); all 72 = +24.3%. Rebuild does not match production leg-for-leg.
Research round 10: all agents done. Open: DEPA fixes + rehearsal, pushes, switch.
## REHEARSAL (run 52217074775): real LIVE path on runner: 12-25/26/27 slips identical to dry (8+7+14), grades 15/15 equal, fallback works, 32-58 s to publish. PUB10 hist (run 52217890741): 10 dates, 113/113 slips same legs and same profit. CERTIFIED build+mapping+grade.
Pushed 03:27 UTC (X2_-only, inert): final_slips_build.py grader, final_slips_recheck.py, x2_fallback.py, x2_publish_slips.py, research_x2_pubrehearse.py, research_x2_pub10.py; bytes verified.

END-OF-NOTES-MARK
## DEPB v2 (03:07 UTC): Save restored, history kept, friend_engine grading for saved copies. x2_settle_legs is filled by nba-x2-legs-daily mode=grade right after P2A (~11:45 UTC), fallback 15:13 UTC, so it is ready before the 15:00 friend grade on a normal day. Push waits for DEPA (needs x2_grade_legs in final_slips_build.py).
## DEPLOYED WITH SWITCH OFF (03:46-03:55 UTC 12-28): owner page v1.8.1, Jon v1.12.0, Jessi v1.6.0, publish + ready-text steps, grader, recheck, fallback, bank column. x2_live row absent. Owner page with switch off = the same 6 slips (BKPP_1-3, UDBR_S2_1-2, UDHR_S2_1).
Found and fixed an OLDER bug (not from this deploy): the slips screen errored when a team had not filed its injury report (null player_name in dnpRisk); no 12-27 snapshot was ever stored.
SWITCH PLAN: turn on 12-28 after last night's grading (from 15:30 UTC, before 20:45 UTC) with {"on": true, "since": "2026-12-28"} + sets/max_unit per the owner's answers. Not earlier: turning it on hides the 12-27 slips from his page.
## VARY (owner 12-27 22:59: any variation to avoid losing days, drawdowns, raise ROI). ~290 variations on the 26-27 replay, 100 pairings: 63 set subsets, 137 weightings, caps, player/game exposure, slate size, stops, ladders.
- ROI in H1 does not predict H2 across variations (corr -0.05). Losing-day share does (0.60).
- Best: max 2 per set/day: 37.7 vs 32.6 [+0.6,+10.0], DD 15.3 vs 19.2; skip 1-3 game days: 34.9, losing 39.0% vs 41.9%. Both: 40.5, 38.4%, DD 14.5.
- Prior seasons (Underdog only): 3rd+ slips are NOT worse (24-25 max2 minus all +1.5 [-2.2,5.2]; 25-26 -0.6 [-4.0,2.5]).
- Stops / half stakes after losses: no gain. Ladder: +$1/$25 no cap median DD $942; cap $5 $78; at a +6% edge the ladder ends lower than flat $1 ($8 vs $39) with 31% vs 11% seasons lost.
## SWITCHED ON 04:02 UTC 12-28 (owner orders 12-27 23:01 and 23:03). x2_live = on, since 2026-12-28, six sets, no cap. Text counts reset for all three. Three live pages checked (run audit_x2_pages.py): no old slips, no errors, unit $1. Added: grading of saved X2 slips (placed_grade.py, step in legs-daily), reconcile job skips X2 saved slips. Owner page v1.8.2. Rollback: {"on": false}.
First real publish: 12-28 after P3 (~21:15 UTC), first tip 00:30 UTC.
## VAR11 - DONE, nothing adopted. Pairing/spreading/mix/slate size: no gain. PAPER: max 2 a set for Fliff/PP (needs ~270 slate days). Fliff weight x2 = fewer losing days (-3.9 [-8.5,-0.2]) without ROI gain, paper.
- Stake with days resampled at a +6% edge: ends negative flat $1 28%, +$1/$25 no cap 43%, cap $3 36%, cap $5 40%, $100 x unit 28%. This replaces the 11%/31% given to the owner on 12-27 (those only varied pairings, not days).
## GRADUAL LADDERS (owner 23:43), var11/q7.py. Jessi $3 limit added (page v1.6.1, text). Live ladder unchanged: +$1 per $25, no cap.
60 days, +6% edge / backtest: thresholds 25..800 +$1 each: median +17, neg 35%, DD 73 / +739, DD 96. Doubling 1/2/4/8/16/32/64: +11, 39%, 83 / +3996, DD 710. Doubling from $50: +30, 29%, 61 / +958..990, DD 240-284. Live: +9, 43%, 93 / +3361, DD 1432.
## LIVE LADDER from 12-28: x2_live.ladder levels 25/50/100/200/400/800, bets 1/2/4/8/16/32/64, no cap. Caps, 60 days, median profit / DD: +6%: cap4 15/73, cap8 12/81, none 11/83; +15%: 154/76, 83/107, 48/143; backtest: 622/73, 1060/134, 3996/710.
## REST OF SEASON (owner 12-28 00:04), rest/sim2.py: 98 regular days (753 games, to Apr 11) + 27 playoff days with 2+ games (2026 pattern), ~1,190 slips (157 playoffs; none on 1-game days). Per-set edges calibrated to the schedule. All six, flat $1: realistic (+6%) 64 [-110,259] neg 27%; good (+19%) 225; repeat (+31%) see file. Live ladder no cap: realistic +8, neg 43%. Past Underdog Apr 15 on: +7.2% (93 slips), +9.2% (74 slips); Dec 28-Apr 14: +18.4%, +6.2%. PP and Fliff never tested in playoffs.
