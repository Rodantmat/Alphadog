# AGENT EXTRA LOG (FRONT = additional methods) - evaluator: nba/research_extra_pool.py (extends research_pool_slips.py)
Base reproduced exactly: UD4x6 +19.4% (25/26 +11.7, 26/27 +50.5, DD 31.1u), UD2x3 +17.8%, PP5x6 +11.5%. All in-sample on both seasons (owner rule).

## 2026-12-22 19:30-19:55 UTC
1. Push handling: ZERO integer lines in legs_graded (all x.5) for every app/line type -> pushes cannot occur; push logic irrelevant. VERDICT: nothing to do.
2. Void/DNP: legs_graded only holds PLAYED legs (survivor bias). Shadow slips Dec18-21: 12/32 slips had a voided leg. Per-leg void (no game log) by board time: early board (12-20 19:00Z) 8/44 no-log + 6/44 low-min; boards >=21:00Z: 3/68 (4.4%). injury_asof_pick: Questionable-at-pick ends Out 46% (1701/3720), Doubtful->Out 98%.
   Simulation (random void, voided leg removed, UD flex shrinks to k-pick flex, k<3 refund): UD4x6 void 0% +19.4 | 4.4% +16.3 (DD 28.8) | 18% no recheck +6.3 (25/26 +0.3, run 10d, DD 40) | 18% with re-check catching 80% (replace from pool) +11.6. UD2x3 4.4% +14.4; PP5x6 4.4% +8.0. => backtest ROI overstated ~3.0-3.5 pts at post-injury-board void rate, ~13 pts at early board. Late re-check worth ~+2.4 pts (4.4% void) to +5.3 pts (18%) per UD4 slip. ADOPT re-check (drop Out/Doubtful, replace from backup pool) at lock time.
3. Cross-app line discrepancy (regular lines, own line vs mean of other apps' regular line): residual (won - hre) +1.0 to +4.7 pts when own line is >=.25 more favourable, -1 to -4.4 pts when less favourable (UD/PP both seasons, 9 of 10 cells). As a filter on the pool: UD4 XL=1 +17.7 (DD 34.4) vs +19.4; UD2 +19.4 vs +17.8 (DD 26.4 vs 22); PP5 +9.5 vs +11.5 (DD 76 vs 53); XL=2 (require favourable) UD4 +13.6 on 1.5 slips/day. VERDICT: reject as filter (hre already prices it; mixed). Informational only.
4. Day of week (pool slips): no stable pattern (UD4 Tue +57 / Fri +50 but 25/26 Thu -11, Sat -8; 26/27 cells 6-7 days). reject.
5. Slip floor MINH on mean hre: UD4 MINH .56 -> 59 days only, ROI -6.1% ; UD2 MINH .57 40 days +12.5%. Higher hre slips do WORSE. reject. Stake scaling STKK=+1 (more on high hre): UD4 +14.5 (DD 63u), UD2 +13.8 (DD 33). reject. STKK=-1 (more on LOW hre slips) UD4 +25.4% (25/26 +14.2, 26/27 +53.5, DD 37.8, worst day -11u) - IN-SAMPLE, mined; see ORDER test below.
6. Streak structure: day-to-day autocorrelation ~0 (UD4 +0.005, UD2 -0.036, PP5 -0.012); P(win day | prev k losing days) no pattern. Throttle (stake x0.5 after a losing day): UD4 ROI 17.9 DD 24.3 (vs 19.4 / 31.1); UD2 17.3 DD 17.7 (vs 17.8 / 22.0); PP5 10.3 DD 37.6 (vs 11.5 / 52.8). Pure risk reduction (smaller avg stake), no predictive edge. Optional shadow.
7. UD MM: v=avg(won*mult) flat ~0.83 across line_type/mult buckets (UD margin uniform); lower_payout mult 1.78 legs 26/27 with hre>=.56 show v=1.27 but live board lower_payout mult never exceeds 1.67 -> data artifact (default mult), do not use.
8. Shadow/final vs backtest: nba_research.shadow_slips only 4 days (32 slips, 20 graded, 12 void_review); nba_score.final_slips 1 day pending. Too thin for consistency test; revisit when >=30 days.
9. Fill ORDER inside the qualified pool (desc = best hre first = current builder; asc; rand), UD4x6: desc +19.4 (11.7/50.5, DD 31.1) | asc +23.7 (23.8/23.3, DD 38.4) | rand +15.1 (9.1/40.0, DD 46.2). UD2x3: desc +17.8 | asc +4.6 | rand +4.6. PP5x6: desc +11.5 | asc +7.4 | rand +12.6 (5.1/39.7, DD 72.6). Opposite directions per structure => no robust ordering effect, in-sample noise. UD4 asc is the only variant with equal seasons -> SHADOW only. Same reason STKK=-1 (+25.4) stays shadow.
10. Throttle details (stake x0.5 after N consecutive losing days; N=1/2): UD4 ROI 17.9/18.1 DD 24.3/25.4 (base 19.4/31.1); UD2 17.3/17.0 DD 17.7/22.0 (base 17.8/22.0); PP5 10.3/10.8 DD 37.6/45.9 (base 11.5/52.8). Stake x0 (skip) after loss days is worse on ROI and not better on DD.
## Handoff next 5 ideas
1. Post-injury board only: measure real void rate per board build hour from final_slips/shadow (needs >=30 days) and make the builder re-check at lock (drop Out/Doubtful, replace from backup pool), add void-aware EV (flex shrink) to the builder ranking.
2. Questionable-at-pick avoidance: join injury_asof_pick by name to legs to quantify EV of dropping Questionable legs (46% go Out) vs losing slip count.
3. True late-line CLV: nba_score.leg_clv has only ~2.9k rows; extend with PP line history (pp_line_history) to test close-line drift as filter (needs timestamps).
4. Real UD flex shrink payouts (3-pick after 1 void, 2-pick) confirmed from UD rules/screens; current sim assumes k=3 flex table and refund below.
5. Walk-forward (train 25/26 buckets, test 26/27) of ORDER asc and STKK=-1 to see if the low-hre-first result survives out of sample.

## ROUND 2 - 2026-12-22 20:00-20:30 UTC (script nba/research_extra2.py, runs 51157052704 S1/S2, 51157063897 S3, 51157074977 S4, 51157083891 S5)
Data note: board_roi built_at was bulk-rebuilt on 12-16 for older dates, so true build hour exists only for 12-17..21 (5 boards). Injury table injury_asof_pick ends 2026-04-14 => injury tests cover 24/25 + 25/26 only, 26/27 cannot be tested by status. Void = board leg with no game-log row / not in legs_graded.
### T1 void rate (UD/PP, hre>=.535, legs on board incl. DNP)
| status at pick | UD 25/26 void% | UD 24/25 | PP 25/26 | PP 24/25 |
|---|---|---|---|---|
| no entry / Available | 1.2 / 1.0 | 1.1 / 1.1 | 1.2 / 1.2 | 1.0 / 0.2 |
| Probable | 2.2 | 1.9 | 2.3 | 2.9 |
| Questionable | 34.7 (876 of 2562 end Out) | 27.6 | 37.1 | 41.6 |
| Doubtful / Out | 100 (30 / 318 legs on the board) | 100 | 100 | 100 |
26/27 (no injury info, all boards to 12-16): UD 6.1%, PP 5.8% of hre>=.535 legs. Post-injury boards 12-17..21 (SQL, no game log row): 21:23-21:45Z builds PP 0.7-5.1%, UD 1.4-5.3% (12-18 worst, 5.3%); 19:58Z build UD 3.0%/PP 2.1%. No monotonic build-hour effect in 5 boards; mean ~2.5% UD. Q-at-pick ends Out ~34% of pool-grade legs (round 1 46% was all players). Boards still list Out/Doubtful-at-pick legs (UD 318+30 of 5.9k in 25/26): if builder does not already strip them that alone is ~6% void.
Real-void pool sim (voids kept in the ranking, flex shrink / refund rules of round 1; UD shrink payouts still assumed):
| set | no voids (base) | real voids, no recheck | drop Out/Doubtful@pick | drop Q too @pick | oracle final-Out | 80% catch |
|---|---|---|---|---|---|---|
| UD4x6 | +19.4 (11.7/50.5) | +17.7 (12.5/37.3) | +17.2 | +21.2 (16.9/37.3) | +17.5 | +17.5 |
| UD2x3 | +17.8 | +18.0 | +18.5 | +19.0 | +19.5 | +19.5 |
| PP5x6 | +11.5 | +5.6 (4.0/11.2) | +4.7 | +3.0 | +2.9 | +3.3 |
Reading: real voids cost UD4 -1.7, UD2 0, PP5 -5.9 pts; but even the ORACLE re-check (knows every final-Out) does not recover ROI (-0.2 / +1.5 / -2.7): replacements are lower-rank legs and slip ROI swings +-3 pt from refilling alone. Round-1 claim (re-check +2.4..5.3) does not replicate with real voids. Late re-check = hygiene (avoid certain void and shrunk structure), not an ROI source. Rule to build: at lock drop any Out/Doubtful, replace from the backup pool at same side/prop; Questionable: keep unless a replacement within .01 hre exists.
### T2 Questionable-at-pick, leg level (legs that played; resid = wr - hre)
UD hre>=.535: Q resid +1.2 (25/26, n=1686 played) / -3.1 (24/25); Available -1.2/-2.6; Probable +0.7/-1.2. PP: Q -0.7/-1.4; Available -0.5/-0.5; Probable -1.3/+0.5. min<15 share Q 5.4% vs 6.0% none. => Q players who play are NOT worse than model; the only cost is the ~35% void. Penalising Q at leg level = reject; avoid-Q only as structure hygiene (see pickQ above, +3.5 on UD4 25/26 is rank noise because oracle gives nothing).
### T3 calibration (hre vs win rate, played legs)
Deciles all line types: 25/26 and 26/27 calibrated within +-1.3 pt every decile for UD and PP (UD 25/26 dec10 hre .630 wr .626; 26/27 dec10 .821 vs .808; PP dec10 .773 vs .774). Only 24/25 UD dec10 overstated (.633 vs .568) and PP 24/25 (.774 vs .744). Linear slope wr~hre: UD all .92/.96, PP all .99/1.02, but UD REGULAR lines only .27/.28 (PP regular 1.00/.65): inside the narrow regular range hre barely discriminates (monotone remap would not change within-bucket order). Props with large residual (hre>=.535): UD pts_reb -3.8 (25/26), fantasy_score -3.1 (26/27); PP two_pointers_attempted -10.7, fga -6.7 (26/27, thin) - already cut by bucket qualification.
'High hre slips do worse' check (pool slips, desc fill, ROI by mean-hre quintile): UD4 25/26 +16.6/+22.1/-10.9/+42.6/-12.0, 26/27 +4/+113/+76/+34/+26; UD2 25/26 -8/+9/+54/-12/+11, 26/27 +38/0/+82/+50/+39; PP5 25/26 +33/+4/0/+8/0, 26/27 -1/-22/+59/+78/+9. Not monotone, signs flip between seasons, n=28-178 per cell => noise, NOT a ranking inversion. Pool-leg quintiles (v by leg hre): UD4 26/27 Q5 .632 best; 25/26 flat .51-.56. Win rate by within-bucket rank flat/noisy (UD4 25/26 .533/.530/.551/.660, 26/27 .602/.568/.525/.360). Verdict: hre is not miscalibrated at the top in the two qualifying seasons; no shrink/remap needed for ranking (monotone).
### T4 walk-forward (qualification trained on 25/26 only: v1>=T, n>=60; evaluated on 26/27 = true out of sample; TRAIN is in-sample)
| set | order/stake | TRAIN 25/26 ROI | TEST 26/27 ROI |
|---|---|---|---|
| UD4x6 (36 buckets) | desc (current) | +13.8 | +9.6 (lose 50%, DD 28.5) |
| | asc (low hre first) | +13.8 | -8.8 (lose 70%, run 13) |
| | rand | +10.2 | +7.6 |
| | cal (train cell value) | +46.7 | +5.6 |
| | desc STK=-1 / +1 | +14.0 / +14.2 | +8.0 / +9.5 |
| UD2x3 (37) | desc | +1.9 | +16.7 |
| | asc / rand / cal | +3.7 / +7.1 / +38.8 | -0.7 / -13.1 / -19.3 |
| PP5x6 (35) | desc | +13.9 | -13.0 (lose 80%) |
| | asc / rand / cal | -2.8 / +1.6 / +8.9 | -12.9 / +24.0 / -6.9 |
Owner-qualified (both seasons, in-sample) test numbers are not out of sample; they reproduce round 1 (UD4 asc 23.8/23.3 in-sample, WF kills it: -8.8). Low-hre-first fill and low-hre stake (STK=-1): REJECT (do not survive WF). Cell-calibrated remap order: REJECT (big overfit: +38.8 train, -19.3 test). Current desc is best or tied in WF for UD4/UD2. Plain WF qualification gives UD4 +9.6%, UD2 +16.7%, PP5 -13.0% in 26/27 (44 days): PP5 pool does not survive WF with 25/26-only qualification (in-sample both-season +11.5 is selection-assisted); UD pools do.
### Verdict
| idea | verdict |
|---|---|
| late re-check at lock (drop Out/Doubtful, replace) | ADOPT as hygiene, no ROI claim (oracle gain ~0) |
| penalise/drop Questionable leg | REJECT as leg filter; only as tie-break |
| hre top-end miscalibration / shrink remap | REJECT (calibrated 25/26 and 26/27) |
| 'higher hre slips worse' | NOISE (sign flips) |
| low-hre-first fill, STK=-1 | REJECT (WF -8.8 / -0.7 / -12.9) |
| cell-calibrated order | REJECT (overfit) |
| PP5 Flex pool | WATCH: WF 26/27 -13.0 |
### Next ideas
1. Confirm whether the live builder strips Out/Doubtful at build (S1: they are 5-6% of board hre>=.535 legs).
2. Extend injury_asof_pick to 26/27 so Q-at-pick/void tests cover both seasons.
3. Real UD void payouts (flex shrink) confirmed from UD screens.
4. Bootstrap CIs on WF test ROI (44-48 days; +-15 pts).
5. Rolling-origin WF (monthly refit) of qualification instead of one split.

## ROUND 3 - 2026-12-22 (read-only checks; no builder/table changes). Sources: nba_daily.injury_report_snapshots (official NBA report, ~120 snapshots/day, 2024-10-22..today, INCLUDES 26/27 - round-2 note "no 26/27 source" is obsolete; join by "Last, First" -> nba_ref.players last_name+first_name, letters-only lowercase), nba_score.final_slips, nba_research.shadow_slips, nba_score.board_roi, nba_stats.player_game_log.
### T1 does the live board / builder include injured players?
final_slips_build.py has NO injury filter (only team_map from game log; board_legs reads board_roi hre). Board_roi 12-17..12-21, hre>=.535, status at board build time (latest report snapshot <= built_at), void = no player_game_log row that day:
| app | status at build | legs | void | % void |
|---|---|---|---|---|
| UD | none | 3560 | 36 | 1.0 |
| UD | Available / Probable | 139 / 24 | 5 / 0 | 3.6 / 0 |
| UD | Questionable | 179 | 67 | 37.4 |
| UD | Doubtful / Out | 3 / 5 | 3 / 5 | 100 |
| PP | none | 9631 | 102 | 1.1 |
| PP | Available / Probable | 374 / 60 | 8 / 0 | 2.1 / 0 |
| PP | Questionable | 420 | 137 | 32.6 |
| PP | Out | 3 | 3 | 100 |
Every void with a non-none status ended Out on the report (final status match 100%). Out/Doubtful at build is tiny on post-injury boards in 26/27 (UD 8 of 3910 = 0.2%, PP 3 of 10.5k): the board mostly drops them (round-2 25/26 figure of 5-6% was early boards). The real void sources are Questionable-at-build (UD 58% of all UD voids, PP 54%) and late scratches that are not on the report at build (UD none-status 36 legs 1.0%, PP 1.1%; at least 30/36 and 85/102 of those turned Out on the report afterwards).
Total board void UD 3.0%, PP 2.5% at the 12-17..21 build hours (19:58-22:21Z).
final_slips (only 12-21 exists in the table; the 12-22 snapshot is not built yet, board_roi has no 12-22 rows): 87 leg slots in 22 rows, 33 distinct players. Builder sets only (UD2, UD4, PP5, SL5, FL5; 44 leg slots): 0 Out/Doubtful, 1 Questionable-at-build (Isaiah Stewart in SL5_1 and FL5_1, ended Available, played, hit) , 0 voids. Non-builder cands in the same table (U4, BT4) held Day'Ron Sharpe, status Out at build (Doubtful->Out), voided: U4 3 hit + 1 void, BT4 3 hit + 1 void. So the production builder is clean on this one day by luck, not by rule; the other candidate writers (U4/BT4/UV*/P2/FL4/SL4) carry the same exposure (Out at pick passes the board).
### T1b timing: when does the report settle? (official report snapshots, player-games 12-01..12-21, tip from game_time ET; status = latest snapshot <= tip-k; final = latest <= tip)
| status at | n | final Out | final Q | final Avail/Prob |
|---|---|---|---|---|
| T-120 Questionable | 165 | 70 (42%) | 0 | 95 |
| T-120 none (not listed) | 168 | 35 (21%, listed late) | 0 | 1 |
| T-120 Doubtful / Out | 26 / 1070 | 100% / 99.7% | 0 | 0 / 3 |
| T-60 Questionable | 50 | 11 (22%) | 0 | 39 |
| T-60 none / Available | 146 / 142 | 14 (10%) / 1 | 0 | 0 / 141 |
| T-30 Questionable | 2 | 0 | 0 | 2 |
| T-30 none / Available | 133 / 190 | 1 / 0 | 0 | 0 / 190 |
| T-30 Out | 1200 | 1200 (100%) | 0 | 0 |
Reading: the report is final by T-30 (only 2 Questionable left, 1 late Out among 323 unlisted/available). T-120 still misses 42% of Q->Out and 35 late adds; T-60 is nearly settled (11 Q->Out + 14 listed-late left; 59 of 70 Q->Out already visible). Note (none) rows at T-120 are only players the report lists at tip (selection), so the late-scratch rate for random board legs is the ~1% above.
### T2 shadow/final vs backtest
final_slips 12-21 (builder sets, real graded from game log, builder pay tables; UD partial-hit mult approximated by mean leg mult): UD2 3 slips +1.33 u/slip (2 wins at 3.5x * mm, 1 loss) vs backtest +0.18 ; UD4 2 slips (builder filled only 2 of 6, cands short) -0.22 u (+0.56 on a 3/4 flex, -1 on 2/4); PP5 4 slips +0.20 u (3,4,4,3 hits); SL5 +1.0, FL5 +1.0 (proxy). Builder grade() would mark any void as void_review and never pay the shrunk structure: needs a rule (spec below). One day, n=11 slips: no consistency test; ROI differences are noise.
shadow_slips (UD comps and Fliff/Sleeper CONS, 12-18..12-21, 32 slips, board build 19:58-21:45Z): 12 of 32 void_review (12-20: 8 of 13 had a voided leg; 12-21: 3 of 9; 12-18/19: 0 of 9). Graded only (20): UD_PAIR_P2 4 slips +3.00 u (+75%), UD_F3_RA 3 graded +1.34, UD_F3_REB -0.82, UD_F4_PRA 2 graded -0.50, UD_F4_CORE 1 graded -1.00, CONS_FLIFF 4 graded -1.0, CONS_SLEEPER 4 graded -2.5. Voided slips excluded = survivor bias: shadow results above are NOT comparable to a void-aware backtest. Void incidence in shadow (37% of slips) vs. board leg void ~3%: with 3-4 legs per slip expected 9-12% of slips; observed 37% is high because shadow comps pick high-ranking legs, which concentrate Questionable stars. The final_slips pool legs: 1 Q in 44 slips legs. Needs >=30 days.
### T3 payout rules when a leg voids / player DNP (official help pages fetched 2026-12-22)
| app | rule | source |
|---|---|---|
| Underdog | Flex "reverts down to the next closest entry": 8F80x->7F, 7F40x->6F, 6F25x->5F, 5F10x->4F, 4F 6x->3F (3x), 3F -> 2-pick Standard 3.5x (page also shows 3F 3.25x once). Multiple voids push down accordingly (5F with 2 voids -> 3F). 1 loss payouts: 4F 1.4x, 3F 1.09x, 5F 2.5x. Only one team/one player left -> void + refund. Standard: no separate table on the page; a void leaves a shorter Standard (2-pick Standard + void = single leg, presumably refunded/voided; confirm in app). Flex protection needs >=3 picks. A voided/tied modifier removes the boost. | help.underdogsports.com/en/articles/13161362-pick-em-flex-flexed-payouts |
| PrizePicks | DNP leg removed, payout "lowers by one tier": Flex 6->5->4->3 Flex, 3 Flex -> 2 Power, 2 Flex -> refund; Power 6->5->4->3->2 Power, 2 Power -> refund. Same-team remainder -> auto refund. | prizepicks.com/help-center/dnps-reboots-and-tied-projections |
| Sleeper | DNP (0:00 min in basketball) leg voided; >=3 picks graded with adjusted payouts (formula not given); 2-pick contests cancelled and refunded; one-team remainder cancelled and refunded. Cancel-by-user only within 5 min, nothing started. | support.sleeper.com/en/articles/9047931-sleeper-player-picks-rules |
| Fliff | no pick'em DNP page found by search (Fliff help centre not indexed); UNCONFIRMED, treat as PP-like. | - |
| Betr | only the 2023 sportsbook house rules found: parlay leg void is removed and remaining multipliers recalculated; basketball bets on a player who does not play a quarter void; no Betr Picks DNP page found. UNCONFIRMED for Picks. | massgaming.com Betr House Rules |
Consequences for the research sim: (a) UD flex shrink assumption (k-pick flex table, refund below) is the same as the official rule except 4F->3F uses 3F ~3.0-3.25x and a 3F with a void becomes 2-pick STANDARD 3.5x (sim used refund) - a 3F with one void is a 2-pick standard that needs both legs to hit; (b) PP: removal lowers the tier, which for Flex equals the k-1 flex table, and 3F->2 Power not refund (sim refunded below 3). Both are small corrections; direction: voids on UD4 cost less than a pure refund in 3F+void case only if both remaining legs hit (3.5x * mm vs refund) -> EV of the 3F+void case is positive-leaning compared to the refund assumption when P(2 hit)*3.5>1, i.e. needs hre^2>0.286 (hre>.535 gives .286 exactly -> neutral). Net: refund assumption in the sim is approximately fair.
### Verdict
| item | verdict |
|---|---|
| builder strips Out/Doubtful at build | NO (no filter), but post-injury board already drops almost all (0.2%); risk is Questionable (UD 37% / PP 33% void) + 1% late scratches |
| report timing | settled by T-30; T-60 has already resolved 84% of the T-120 Q->Out cases (59 of 70); T-120 misses 42% of Q outcomes |
| late re-check step | ADOPT as hygiene (spec below) |
| Questionable leg | do not drop at build (resid not worse; round 2); drop only at re-check once status is Out/Doubtful, or if still Q at T-30 treat as keep |
| shadow vs backtest | NOT TESTABLE yet (1 final_slips day, shadow 4 days with voids excluded) |
| payout rules | UD/PP/Sleeper confirmed; Fliff/Betr unconfirmed |
### SPEC - late re-check step (additive; writes only nba_score.final_slips)
Inputs: nba_score.final_slips (pending, today), nba_score.board_roi (backup pool = same builder qualified candidate list, regenerated by qualify()+board_legs() for the same set), nba_daily.injury_report_snapshots, nba_ref.players, nba_stats.player_game_log (team map).
Schedule (ET game times; run per game-date, per slip): R1 at T-120 of the earliest game in the slip, R2 at T-60, R3 at T-30 of each leg's game (apps lock per game/slip at first tip; re-check must finish before the earliest tip of the slip). R3 is final authority.
Rule per leg: key = lower(letters of last_name||first_name) from nba_ref.players by pid; status = latest snapshot for (game_date,key) with snapshot_ts <= now. Flag OUT if status in (Out, Doubtful). Flag QUESTIONABLE if status = Questionable (info only at R1, at R2 replace only if a candidate with hre within .01 exists, at R3 Q is kept since 2 of 2 remaining Q resolved available; a Q still listed at R3 has no data -> keep). No snapshot = keep. Game postponed (no rows for the matchup) = keep, grading handles.
Replacement: for each flagged leg, take next qualified leg from the set's candidate list (same qualify() bucket result, sorted by hre desc, same side/prop bucket first, then any qualified bucket) that satisfies: distinct player and team inside the slip (team from team_map, excluding the replaced leg's team slot), player cap CAP=2 per day across all slips of the set after the swap, any two slips of the same app share <= SHARE=1 players (UD2/UD4 share the rule across both), leg not itself OUT/Doubtful, line_type allowed by the set, line/mult read from the CURRENT board_roi row (new line, not the old one). If no replacement exists keep the slip with the OUT leg and mark void_risk (grade will shrink it). Do not reshuffle other legs. Write: UPDATE nba_score.final_slips SET legs=<new json>, recheck_log=... (add column recheck jsonb via ALTER TABLE ... ADD COLUMN IF NOT EXISTS, additive): log per run: ts, T-offset, old_pid, new_pid, status, reason. Keep original snapshot in legs_orig jsonb (additive column, first write only) so grading can compare. Never delete rows.
Grading change (needed): replace the current "any void -> void_review" with real rules: voids = legs without game-log row (plus min=0); UD: hits among remaining k legs, k-pick flex table (4F: 4=7.2x, 3=1.5x; k=3: 3x/1x? use confirmed UD table 3F 3x, 1 loss 1.09; k=2 -> 2-pick Standard 3.5x all hit else 0) ; k<2 or one-team remainder refund (profit 0). PP/SL/FL: k-pick flex tier down (5F->4F: 4=6x,3=1.5x; 4F->3F: 3=3x, 2=1x; 3F->2 Power 3x; k<2 refund) - PP numbers from its own payout table, verify before coding.
Report: add to MODE=recheck (env RECHECK_T=120|60|30), print RECHECK lines, no other workflow touched.

## ROUND 4 - 2026-12-22 (late re-check implemented; Q-policy; UD line pulling)
### T1 BUILT: nba/final_slips_recheck.py + .github/workflows/nba-final-recheck.yml (dispatch only, NO cron)
Additive: ALTER TABLE nba_score.final_slips ADD COLUMN IF NOT EXISTS legs_orig jsonb, recheck jsonb (only in non-DRY); UPDATE legs/legs_orig(first write only)/recheck for pending rows; never deletes; does not import/edit final_slips_build.py (qualify()/board_legs() copied). Env: RECHECK_T=120|60|30 DATE ASOF=ts (replay) DRY=1 ANYSTATUS=1 ALLCANDS=1 (non-builder cands reported FLAG_ONLY) FORCEOUT=pid,pid (DRY test hook).
Status: injury_report_snapshots latest per player_name with snapshot_ts<=ASOF (NOT_YET_SUBMITTED ignored), name key = letters-only unaccented lower(last||first) (also first||last) against nba_ref.players; unmatched names logged (first version lost accents: Demin, Krejci, Lopez, Matkovic; fixed with NFKD, then 0 unmatched on 12-21).
Rule: Out/Doubtful -> replace; Q: T=120 info only, T=60 replace only if a non-Q candidate within .01 hre exists, T=30 keep. Replacement: next of the same qualified pool (sorted sr, hre, pid) with distinct player/team in slip, cap 2 per app/day, <=1 shared player with other slips of that app, not Out/Doubtful, current board line/mult. No replacement -> leg kept with void_risk flag.
Dry runs on DATE=2026-12-21 (22 rows incl. non-builder cands):
| run | out flagged | Q legs | legs changed |
|---|---|---|---|
| T=60 ASOF 12-21 23:00Z | 0 | 2 (SL5_1/FL5_1 Q player 1630191, no within-.01 replacement -> kept) | 0 |
| T=120 ASOF 12-21 21:00Z | 0 | 2 | 0 |
| T=30 final report, ALLCANDS | 2 (U4_x/BT4 Sharpe 1630549, flag-only) | 0 | 0 builder |
| FORCEOUT test 1628436+1626171 (synthetic) | 9 | - | 7 changed, 1 NO_REPLACEMENT (SL5_1: derived pool empty), constraints held |
Builder sets on 12-21: 0 real Out legs -> real run is a no-op write-wise (adds the columns). Replacement quality in the synthetic test: hre .537->.510, .548->.529 (delta .02-.03).
### T2 Questionable-at-T-120 policy (UD4 flex model, void shrink 4F 7.2/1.5 -> 3F 3.25/1.09 -> 2 std 3.5 -> refund; p=.56 per leg, others void 1.1%; Q void 42% at T-120 / 22% if still Q at T-60 (round 3 T1b))
| policy | slip EV (u) with 1 Q leg | vs no-Q slip +.165 |
|---|---|---|
| keep Q | T-120 +.107 ; (still-Q at T-60) +.136 | -.058 / -.029 |
| replace at T-120, repl delta hre 0 / .02 / .04 / .06 | +.165 / +.133 / +.102 / +.070 | gain vs keep +.058 / +.026 / -.005 / -.037 |
| replace at T-60 (still-Q only), delta 0 / .02 / .04 | +.165 / +.133 / +.102 | gain vs keep(T-60) +.030 / -.002 / -.034 |
Break-even replacement-quality loss: .04 hre at T-120, .02 at T-60. Observed replacement delta in the synthetic test .02-.03 => replace-at-T-120 is roughly neutral to slightly positive (+.01..+.03 u per affected slip), replace-at-T-60 for remaining Q is ~0 or negative. Q share is small: 1 of 44 builder legs on 12-21 (UD board Q 179/3910 = 4.6% of hre>=.535 legs, PP 4.3%), so total effect <= ~0.3-1 pt ROI. Model, not backtest (no 26/27 Q-at-pick pool backtest exists with real shrink). Plus: Q players who play have no resid penalty (round 2), so replacement only buys void protection.
### T3 are UD lines pulled when a player is ruled Out?
board_roi keeps ONE build per date (many built_at stamps inside one build, not snapshots), so a later pull cannot be seen directly. Static test, boards 12-17..21 (any hre), status = latest report snapshot <= build, rotation = avg min >=20 last 10 games:
| status at build | rotation players | on UD board | on PP board |
|---|---|---|---|
| Available | 20 | 18 (90%) | 18 |
| Probable | 3 | 3 | 3 |
| Questionable | 31 | 23 (74%) | 24 |
| Doubtful | 5 | 2 | 0 |
| Out | 139 | 1 (0.7%) | 1 |
=> both apps do not post (or have pulled) lines for players already ruled Out at build; Out players essentially never reach the board. Residual void exposure is therefore Questionable (UD 74% still listed) and late scratches (~1%), as in round 3. Whether UD pulls a line AFTER the build (late Out) is untestable until board snapshots are kept hourly (idea: snapshot UD board at T-120/T-60 into x_ table).
### Verdict
| item | verdict |
|---|---|
| nba/final_slips_recheck.py + workflow | ADOPT (shadow-run T=60 and T=30 before enabling cron) |
| Out/Doubtful replace | ADOPT |
| Q at T-120 | keep (or replace only if replacement delta hre <= .03); neutral |
| Q still at T-60 | keep unless a within-.01 candidate exists (as built) |
| lines pulled for Out | YES at build (0.7%); post-build pull untestable |
### Next
1. Keep hourly UD/PP board snapshots (x_ table) to measure post-build pulls. 2. Backtest Q-policy on 12-17.. real boards once >=30 final_slips days. 3. Grade path: update final_slips grading (void shrink) already in builder; verify it uses legs after recheck. 4. Cron for recheck at T-120/T-60/T-30 after one more dry week.

## ROUND 5 - 2026-12-22 (re-check scheduled; grade() verified; board snapshot; hygiene numbers; tracker). Files: nba/final_slips_recheck.py (v2), .github/workflows/nba-final-recheck.yml, nba/research_x_recheck_test.py, nba/research_x_board_hourly.py, nba/final_slips_tracker.py (+shim nba/research_x_tracker.py). Builder NOT edited.
### T1 re-check scheduled (cron live in nba-final-recheck.yml)
- v2 changes: sets/qualify()/board_legs()/team_map() are now IMPORTED from final_slips_build.py (read-only, main-guarded import) instead of copied. Round-4 copy had stale T (UD2/UD4 .54 vs builder v3.3 .55, UD4 RK 3 vs 4, fill key sr) -> it would have rebuilt a different pool than the builder. Now it always follows the live builder version.
- AUTO=1 (set by the schedule): per pending date, per SLIP first tip = min tip of the games of its legs (nba_calendar.games, team ids match legs[].team); mins = tip - now; label 120 if 75..150, 60 if 45..75, 30 if 8..45, else no-op; a slip is processed once per label (recheck log), so late/double cron firings are harmless. The recheck JSON gets an entry per processed slip even when nothing changed (audit trail).
- Cron (UTC): 22:00, 22:30, 23:00, 23:30, 00:00, 00:30 (+ 15:35 tracker). First-tip classes 2026-27 (63 slates): mostly 00:00Z (weekday standard), a few 23:00Z/23:30Z/00:30Z/01:00Z, and ~28% (18 of 65) EARLY (17:00-22:00Z, weekends/holidays).
| first tip (Z) | runs that act (label) |
|---|---|
| 23:00 | 22:00 (60), 22:30 (30) |
| 23:30 | 22:30 (60), 23:00 (30) |
| 00:00 | 22:30 (120, first run after the 22:20 build), 23:00 (60), 23:30 (30) |
| 00:30 | 22:30 (120), 23:30 (60), 00:00 (30) |
| 01:00 | 23:00 (120), 00:00 (60), 00:30 (30) |
(runs inside the same label window after the first are skipped by the once-per-label rule.)
- FINDING (not fixed, builder cron is not mine): the builder cron is 22:20Z. ~28% of slates (18 of 65 since 10-20) tip before that (Sat/Sun/holiday 17:00-22:00Z; e.g. 12-20 tip 20:00Z, 12-25 17:00Z). Slips for those days are built after the first game started (final_slips shows built_at 12-22 20:2x for the 12-19/12-20 rows = backfill). The re-check cannot help there (mins < 8 -> no-op). Needs an earlier builder run on early-tip days (e.g. builder cron at ~2.5 h before the first tip derived from nba_calendar.games, same gating idea).
- Cost: each run ~40-85 s -> 1-2 billed minutes. Re-check runs: no board snapshot (moved to the daily job), pip without upgrade. Estimate 6 x 1 min + tracker/board job ~4 min = ~10 min/day = ~300 min/month in season (Team plan 3000 included); offseason ~same unless crons are disabled (runs exit in seconds). If trimming is wanted: drop 22:00 and 00:30 (4 runs/day, ~240 min/month; loses T-60 for 23:00 tips and T-30 for 01:00 tips).
- Prod dry replay (workflow dispatch AUTO=1 DRY=1 ANYSTATUS=1 NOW=2026-12-21T23:05Z): 12-21 slate first tip 00:00Z, mins_to_first=55, 11 slips processed (labels 60 and 120 for slips with later games), 0 Out legs, 2 Q legs, 0 changes, 0 unmatched names; 12-20 slips (tips passed) -> to_process=0. Real run on 12-22 will be the first live write (adds columns legs_orig, recheck).
### T2 grade() after re-check: VERIFIED (separate table nba_research.x_final_slips_test; nba_score.final_slips untouched)
- Code read: grade() selects `legs` from the row, so it grades whatever the re-check left in `legs`; legs_orig/recheck are never read (preserved). A replaced leg is a full board dict (pid, prop, side, line, mult, team) -> graded like any leg at the NEW line/mult. A void leg that was replaced is simply no longer in `legs` -> no void. A leg kept with void_risk (no replacement) has no game_log row if the player really sat -> counted as void -> shrink_profit.
- Test results (nba/research_x_recheck_test.py, run on Actions, exit 0): G1 payout grid 85 cells (UD2, UD4, PP5, SL5, FL5 x every voids x hits cell, UD legs with mixed mult 1.7857/1.9464/1.9286, void_risk flags, a push) = 0 mismatches vs an independent expectation from the help-page rules; G2 unsupported prop -> void_review; A1 label windows; A2-A6 AUTO gating (far before tip no-op, 55 min before tip processes 11, same label twice skipped, after all tips no-op); E2 forced Out (2 players, test hook) replaced in all 7 slips that held them (SL5_1/FL5_1: derived pool empty -> no replacement -> void_risk flag, as in round 4); E3 legs_orig == original legs only for changed slips; E4 distinct player/team in slip, cap<=2 per app/day, <=1 shared player across slips of an app (also across UD2/UD4) all hold after replacement; E5 a second run (T=60) changes nothing; E6 grade() on the re-checked legs: 11 slips, 0 mismatches vs expectation recomputed from current legs and real 12-21 game log.
- Quirks seen (builder, not changed): (a) UD mult/1.7857 divisor makes mm 1.0000008 for a plain 1.7857142 leg (profit 2.2500780 instead of 2.25, immaterial). (b) game_log row with min=0 (1 row in 9,552 since 10-20) would be graded, not voided (PP rule: 0:00 = DNP void): optional one-line compat change `if r is None or not r[8]: void` - NOT applied. (c) grade() has no guard for an incomplete game_log day: if grade runs before the log is loaded every leg is a void, status becomes 'graded' with profit 0 permanently; guard idea: skip dates where nba_stats.player_game_log has no row for a leg's team that day (or no rows at all) - NOT applied, flag for the builder owner.
### T3 hourly board snapshot
- Live source exists: nba_market.board_snapshots (raw pulls by the P pipeline): UD/Sleeper/Fliff 3 pulls per slate day (morning ~16:12Z, window ~21:20Z = build, close ~23:39Z = T-20), PrizePicks continuous (~5,000 snapshot_ts/day). Built nba_research.x_board_hourly(app, game_date, hour_ts, ts, label, player, prop, side, line, mult) = last row per app/player/prop/side/line/hour for the 13 builder props; idempotent insert, own-row prune after 14 days; 50.8k rows / 11.9 MB for 3 days (~4 MB/day -> ~55 MB steady state). Runs in the daily 15:35Z job (and on manual dispatch). It cannot add pulls (that needs the P-pipeline fetchers: not touched), so resolution for UD/SL/FL is still 3 per day; ask for one extra pull (label window2) at ~T-45 (23:15Z).
- Analysis (54 slate days 10-20..12-21, builder pool legs vs the 'window' and 'close' pulls; exact player/prop/side/line):
| app / set | legs in window | same line at close | line moved (avg abs move) | gone at close |
|---|---|---|---|---|
| UD2 regular | 359 | 90.8% | 5.0% (1.11) | 4.2% |
| UD4 regular | 293 | 90.8% | 5.5% (1.06) | 3.8% |
| UD2 higher/lower_payout | 617 | 72.6% | 26.1% (3.39) | 1.3% |
| UD4 higher/lower_payout | 437 | 75.7% | 22.9% (3.53) | 1.4% |
| PP5 (regular, first run, all) | 1,084 | 78.7% | 6.1% | 15.2% |
=> ~9% of UD regular pool legs have a different or no line 20 min before tip (a built slip's leg may not be placeable at the built line); non-regular UD rungs re-price ~25%. This is a placement-time risk the re-check does not see (board_roi is built once). Only a T-45/T-30 board pull would let the re-check swap/flag them (design: replacement from x_board_hourly latest hour, flag only when |line move| >= 0.5). Not enabled (needs the extra pull).
### T4 hygiene numbers (pool legs of the builder UD and PP pools, 54 slate days 2026-27, void = no game_log row; first Out/Doubtful snapshot vs build time and tip)
| app | pool player-days | void | Out/Doubtful already on the report BEFORE the board build | Out by T-60 | Out only after T-30 | never listed |
|---|---|---|---|---|---|---|
| UD | 938 | 28 (3.0%) | 26 (92.9%) | 0 | 0 | 2 (7.1%) |
| PP | 947 | 37 (3.9%) | 35 (94.6%) | 1 (2.7%) | 0 | 1 (2.7%) |
- Pool player-days listed Questionable on the report that then played: UD 27, PP 30.
- READING: (1) the builder has NO injury filter and the pool is enriched for stale Out lines: 93-95% of all pool voids were already Out/Doubtful when the board was built. So the FIRST re-check after the build (22:30Z, label 120) removes ~93% of the void exposure; T-60 adds 0-3%, T-30 final authority adds ~0 in 54 days (round 3: 1 late Out in 323). Keep T-60/T-30 only as cheap insurance. (2) ~7% of voids (~0.2% of pool legs) are never on the report: unfixable. (3) Chosen builder slip legs voided 1 of 123 leg slots on 12-18..12-21 (0.8%), 1 of 33 slips; pool 3-4% but slips pick the top of the pool. So ROI value stays small (+0.2 pts from round 3) but it is a free tail-risk cut: it also removes the 'Out leg in a Standard 2-pick = refunded slip' case.
- Not run: ESPN injuries (x_online_status) as a second source: the table has one day of snapshots; the official report already settles by T-30, ESPN is only useful for pre-report lead time (earlier than the 22:30Z first run, not needed here).
### T5 tracker (nba_research.x_tracker, rebuilt daily by the 15:35Z job)
- Method: nba/final_slips_tracker.py replays the live builder rules (SETS, CAP/SHARE, N1/N2, shrink_profit imported from the builder) on nba_research.legs_graded day by day on 26/27 days with qualification fitted only on earlier days (walk-forward, void-free), expectation mu_ref = replay mean - 1.5 pts (non-oracle gap), sd_slip = replay per-slip sd. Live: graded final_slips per set/day -> z_d, one-sided CUSUM on losses (K=.5, H=4; ARL0 ~168 days), second CUSUM vs BREAK-EVEN (cusum0_lo) because the expectation itself is noisy, cumulative z. Rows kind wf / day / summary.
| set | WF replay days | slips | replay ROI | SE (pts) | early (<11-20) / late | reading |
|---|---|---|---|---|---|---|
| UD2 | 45 | 135 | -4.0% | 13.7 | -4.9 / -2.7 | v3.3 UD2 has no walk-forward edge on 26/27 so far |
| UD4 | 30 | 52 | +9.4% | 28.2 | -6.2 / +56.2 | too few qualifying days |
| PP5 | 37 | 89 | +41.6% | 29.8 | +4.0 / +80.0 | 5-pick jackpot variance, uninformative |
| SL5, FL5 | - | <20 | - | - | - | no replay possible (derived pool); reference = break-even |
The live branch is exercised on the test table (DRY, LIVE_TBL=x_final_slips_test); no real graded final_slips rows exist until the 15:05Z grade on 12-23. First informative read needs ~30 graded days per set.
### Verdict
| item | verdict |
|---|---|
| cron schedule + AUTO per-slip gating | ADOPT (live) |
| recheck importing builder sets | ADOPT (fixes stale T/RK copy) |
| grade() reads re-checked legs, void/replace/void_risk rules | VERIFIED (85-cell grid + e2e, 0 mismatches) |
| min=0 row and incomplete-game-log guards in grade() | FLAG for builder owner (not applied) |
| x_board_hourly | ADOPT (shadow table); needs an extra pull at T-45 to be useful |
| builder cron 22:20Z vs ~28% early-tip slates | FLAG (slips built after first tip) |
| T-30 final authority | keep (insurance); value is the first post-build run |
| tracker/CUSUM | ADOPT, informative from ~30 live days |
### Next
1. Builder owner: earlier snapshot on early-tip days; optional min=0 / incomplete-log guards in grade(). 2. Add a P-pipeline pull at T-45 and let the re-check compare legs to it (flag moved lines >= .5). 3. After 12-23 check the first live recheck entries (select cand, recheck from nba_score.final_slips) and x_tracker. 4. At 30 graded days read cusum / cusum0 per set. 5. UD2 walk-forward -4.0% (+-14): confirm with the pooled-rule variant before keeping UD2 live.

## ROUND 6 - 2026-12-22 (adaptive trigger, grade() guards, line drift, tracker v2, health checks). Builder NOT edited (another agent owns v3.6). New files only + nba_research.x_extra_* tables.
Files: .github/workflows/nba-final-slips-adaptive.yml, nba/research_x_adaptive.py, .github/workflows/nba-final-health.yml, nba/research_x_health.py, nba/research_x_drift.py, nba/research_x_line_verify.py, nba/research/x_grade_guards.patch (+ x_grade_guard_test.py), nba/final_slips_tracker.py (v2, my own file).
### T1 early-tip slates: event trigger after P3 (live)
- KEY FACTS (nba_control.pipeline_runs P3, 58 successful slates 10-20..12-21): P3 is dispatched by the Cloudflare scheduler at 21:16Z (earlier on early-tip days: claimed = first tip - ~29 min, e.g. 12-20 19:31Z for a 20:00Z tip) and takes 12-31 min (recent 18-31); nba_score.board_roi.built_at is written ~1 min before P3 finishes. So the board is ready at P3 finish; on early-tip slates that is tip-15..tip+0, i.e. NOT earlier. The 22:20Z builder cron is therefore 1.5-4 h after the board on early days. GitHub's own crons on this repo were measured 2-4 h late (P3 workflow header) so a cron poll is unreliable AND costs ~30 min/day.
- DESIGN (implemented, no builder edit): workflow nba-final-slips-adaptive.yml, trigger workflow_run of "NBA P3 Afternoon Light" (completed) + workflow_dispatch. Gate nba/research_x_adaptive.py: (a) board_roi settled (>=60 s old), P3 not 'claimed', an official injury snapshot within 3 h before board built_at (same window as builder guard); (b) first tip (nba_calendar.games) within EARLY_N=110 min of now, OR now >= 22:20Z of the slate date (cron dropped/late); (c) NO row of the builder's own sets (cand ~ ^(UD2|UD4|PP5|SL5|FL5)_n$) for the date in nba_score.final_slips (other writers' rows U4/P2/UV*/BT4/SL4.. are ignored: first snapshot wins). If all hold it runs the existing builder MODE=snapshot DATE=<slate> unchanged; builder inserts are ON CONFLICT DO NOTHING and its own guards (today PT, board PT date, injury lag, MAXAGEH 6) still apply. Every decision (run/skip + reason) is logged in nba_research.x_extra_adaptive (and `inserted` after a run). Own concurrency group; the 22:20Z cron stays as fallback. Normal slates (first tip > 110 min away, e.g. 00:00Z tips: P3 done ~21:46Z = 134 min) are left to the cron by design (set EARLY_N=999 to always build right after P3).
- HISTORICAL COVERAGE (58 slates; old = max(22:20Z cron, P3 finish), new = adaptive rule, P3 finish + 2 min): slips built before the first tip: old 39 (67%) -> new 53 (91%); rescued 14 slates (all 14 are early-tip slates; early slates = 18 of 58 = 31%, first tip before 22:20Z); built earlier than the cron on 19 slates (avg 116 min earlier); still after tip 5 (all because P3 itself finished at/after the tip: 11-15, 11-21, 12-06, 12-13, 12-20) - cannot be fixed downstream of P3. tip distribution from nba_market.game_lines_snapshots commence_time = calendar tip + 10 min (same classes), calendar used.
- TESTS: dispatch TEST=1 DATE=2026-12-20 (gate ignores rule (c), builder DRY=1 FORCE=1): run green, decision logged (run, test=true), builder printed 7 DRY slips, inserted=0, rows unchanged (7). Gate dry on live 12-22: see follow-up below.
- COST: workflow_run fires once per P3 completion: ~1 billed min when the gate says 'leave to cron' (pip + checkout + gate ~35 s), ~2 min when it builds => ~45 min/month.
### T2 grade() guards: patch NOT applied (nba/research/x_grade_guards.patch against builder sha 7c50809; the file is being edited by another agent - re-apply by hand if the context moved)
- GUARD 1 incomplete game log: before grading a slip, count player_game_log rows per team for the date; if any leg team has < 5 rows and the slip is < 2 days old -> DEFER (stay pending, one log line), after 2 days -> treat as postponed (void). GUARD 2: min null/0 row = DNP void (1 row in 9,552 since 10-20; PP rule 0:00 = DNP). Facts: nba_calendar.games.game_status is NOT reliable (12-20/12-21 still status 1), so the guard uses the log itself; log teams = 2 x games on all checked days (12-14: 22 teams, 12-21: 20 teams).
- Synthetic test (nba/research/x_grade_guard_test.py, fake connection, original vs patched builder text): S1 empty log: original writes 'graded', voids=2, profit 0 forever, patched defers - PASS; S2 partial load (team B missing) defers - PASS; S3 complete log identical to original - PASS; S4 min=0 row: original grades a loss (-1.00), patched voids it (Standard 2-pick refund 0.00) - PASS; S5 postponed (3 days) grades with void - PASS; S6 legs with team None not blocked - PASS. RESULT OK.
### T3 line drift build -> T-20 (UD pool = top-5 per day/side/prop/line_type by hre x mult, 24 days with window+close pulls, 2,634 legs; nba_research.x_extra_drift)
| class | n | exact line still listed at close | moved (avg move) | gone | payout ratio close/window (same line) | v0=avg(won x mult) same / moved / gone |
|---|---|---|---|---|---|---|
| regular | 649 | 80.7% | 10.3% (1.19) | 8.9% | 0.994 | .855 / .826 / .862 |
| higher/lower payout | 1,985 | 89.5% | 4.8% (1.75) | 5.7% | 1.000 | .934 / .786 / 1.038 |
- READING: price (payout) drift at an unchanged line is ~0 (regular -0.6% per leg, rungs 0.0%): the 'UD rungs re-price ~25%' number of round 5 was line changes measured on a different key; with exact player/market/side/line only 4.8% of rungs move and 5.7% vanish. The cost is PLACEABILITY, not ROI: ~19% of regular legs are not placeable at the built line by T-20 (a 4-leg slip of regular legs keeps all legs with p~0.43), but moved/gone legs are not systematically better or worse (v0 .83-.86 vs .855 for regular; rungs moved .786 is small n=95, gone 1.038 n=113 - noise) so replacing them from the same qualified pool costs ~0 ROI. Placement happens mostly BEFORE T-20 (build 22:20Z, tips 00:00Z+), so the T-20 numbers are an upper bound for the owner.
- CHEAPEST HANDLING (implemented as FLAG-only, nothing restricts the pool): nba/research_x_line_verify.py compares each builder slip leg with the newest raw pull of its own app (nba_market.board_snapshots; UD/SL/FL newest 30-min cluster, PP 4 h) -> ok / moved(near) / gone / unverifiable into nba_research.x_extra_line_verify, run on demand or by the health workflow (TOOL=lineverify). Test on 12-21 slips vs the 12-21 close pulls: UD 12 ok / 2 gone, Sleeper 5 ok, PP mostly 'gone' (PP pull cluster is not a full board: PP flags are low-reliability until the PP pull semantic is checked). Restricting to regular lines is NOT worth it (regular is the MORE drifting class: 19% vs 10.5%, rungs are not the problem). Better: add one more UD/SL/FL pull at ~T-45 (label window2; P-pipeline owner) and let the re-check swap/flag legs with |line move| >= .5 (needs the extra pull; not enabled).
### T4 tracker (nba/final_slips_tracker.py v2) - issues found and fixed
- (1) BACKFILL/post-tip rows were counted as live: the 12-18..12-21 rows (and a part of 12-22) were built on 12-22 17:51-20:41Z, AFTER the games, and qualify() reads nba_research.legs_graded which already contains those days' outcomes -> in-sample. First grade (12-23 15:05Z) would have put them into x_tracker/CUSUM. Now live rows = status graded AND built_at <= first tip of the slate (nba_calendar.games) AND payout_note not 'BACKFILL/%'; the run prints 'live-honest graded slips=n of m graded rows'. (2) replay mismatched the live builder v3.5/3.6: rank/fill key was score_roi (builder: hit_rate x mult/1.7857 for UD), qualification was the old 'both seasons >= T' (builder: pooled n>=60 and v>=T, veto if 26/27 n>=15 and v2<T) and UD2 shared a prior with UD4 (builder: separate pool, empty prior). All three now follow the builder (N1/N2/CAP/SHARE/SETS/shrink_profit still imported from it). New walk-forward references (prod dry run, DRY=1, no write): UD4 +19.2%, UD2 +31.3%, PP5 +36.7% (119 slips, se 26 pts), SL5 -21.5% (27 slips), FL5 +57.0% (26 slips); SE 26-62 pts for the shadow sets = uninformative, only UD4/UD2 matter; reference stays break-even for the second CUSUM track. (3) reads graded rows by cand regex `_\d+$`: ok (SL5_1 -> SL5; rows U4/P2/UV*/BT4 ignored). Live branch can only be proven with real graded rows: 12-22 slips (built 22:20Z, tip 00:00Z) are the first live-honest ones => x_tracker live row appears on 12-23 15:35Z. Verify then: select * from nba_research.x_tracker where kind='summary'.
### T5 daily health row (nba_research.x_extra_health, upsert per (check_date, mode); workflow nba-final-health.yml: 15:50Z morning, 23:20Z evening; exit 1 only on FAIL)
- evening (today's slate): calendar/ET-date boundary, P3 status, app boards present (underdog>=500, prizepicks>=500, sleeper>=300, fliff>=300 rows in board_roi), stale board (built PT date, injury snapshot within 3 h, built after first tip), builder rows vs expected (UD4 3, UD2 3, PP5 3, SL5 1, FL5 1), slips built before first tip / BACKFILL, duplicates (player/team in slip, per-app player cap 2, share <= 1, cross-app exposure informational), leg fields (player/tier/factor/line_type), adaptive decisions, re-check ran (WARN if 0 slips re-checked within 45 min of the first tip), DST (WARN <= 7 days before a PT switch: fixed-UTC crons P3 21:16Z/builder 22:20Z/tracker 15:35Z shift 1 h; next switch 2027-03-14). morning (yesterday): game-log completeness (teams in log = 2 x games), grading (no pending, no graded slip with ALL legs void), stuck pending > 1 day, x_tracker freshness, DST.
- Test (DRY, evening, DATE=2026-12-21): board/P3/duplicates/DST OK; WARN builder_rows (UD4=2 of 3), WARN timing (11 slips built after first tip, i.e. the 12-22 backfill), WARN leg_fields (44 legs without player/tier/factor/line_type = pre-v3.6 rows). First scheduled rows: 12-23 15:50Z (morning 12-22), 12-22 23:20Z (evening 12-22).
### Flags (for the main session / builder owner)
1. grade() guards (T2) - patch ready, not applied. 2. Every commit to main triggers 'AlphaDog v2 Mobile Auto Deploy' + 'pages build and deployment' (mostly cancelled but each costs a runner start): with several agents committing all day that is the largest hidden minute sink - consider path filters on those two workflows. 3. GitHub crons on this repo run hours late: recheck crons (22:00-00:30Z) and builder 22:20Z can slip; the adaptive workflow covers the builder (event trigger), the re-check has no such fallback - the health row warns when no slip is re-checked 45 min before the tip. 4. board_roi of an early-tip slate is only ready at ~tip-15..tip+: nothing downstream can build earlier; P3 would have to start earlier (scheduler) or the slate must accept post-tip building (builder does not drop started games' legs; board_roi from P3 already excludes started legs). 5. P3 on 12-22 was still running 40 min after the claim (usual 18-31 min).

### Round 6 follow-up - LIVE proof of the adaptive trigger (2026-12-22 22:13Z)
- P3 12-22 ran 55 min (claimed 21:16:23, finished 22:11:33; board_roi rebuilt 22:10:27). workflow_run fired by itself at 22:13:24: gate decision RUN ("board settled, injury ok, first tip in 107 min" <= EARLY_N 110), builder MODE=snapshot inserted 6 rows at 22:15:07 (UD2_1..3, PP5_1..3, SHADOW notes, v3.6 legs carry player), logged in nba_research.x_extra_adaptive (inserted=6). The 22:20Z cron will find the rows and insert nothing (ON CONFLICT DO NOTHING + gate rule c). UD4/SL5/FL5 had no qualified slips on this board. Note the builder cron would have run 5 min later on the same board: the gain today is small, the point is that the path works end to end with no manual step.
- Side finding: P3 duration varies 12-66 min (12-17 66 min, 12-22 55 min); with EARLY_N=110 a slow P3 pushes a normal slate (tip 00:00Z) into 'early' - harmless (same board, earlier slips).
