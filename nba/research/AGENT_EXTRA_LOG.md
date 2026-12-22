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
