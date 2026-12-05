# NBA PROP-LINE PHASE — OWNER'S MAIN GUIDE (2026-12-04 23:45 / 23:47 PT)
Continuation of NBA_CALIBRATION_PROGRAM_2026-12-01_V2.md (the pair is one document). Re-read at the start of every NBA calibration session. DO NOT DRIFT.

## Owner directive (verbatim intent)
1. Calibration is where it needs to be: one formula calculates the full back data, calibrated. Before moving on (strategies/slips stay PARKED), adjust the formulas PROP LINE FOCUSED, one prop line at a time.
2. Deep research per prop line. It must affect ALL internal numbers properly and be scoped/adjusted on the back data accordingly (one formula, identical reruns, ordered recompute: calibration -> final_hp -> confidence refit -> confidence/score/edge/tier -> board_scored -> board_roi).
3. BOTH pipelines are in scope: classification/baseline AND the final scoring system (final hp, confidence, hit rate, ROI, final score).
4. Example only (not the strategy): FGA projection calculator — share = player avg FGA / team avg FGA; team volume vs opponent = mean(team FGA, opponent FGA allowed); projection = share x projected team FGA; compare with line. 50/50 averaging is a simple starting assumption, not validated.
5. EVERY prop line, even thin-data ones (a few weeks of data can give a very good formula). Research and test MULTIPLE formulas per prop line; keep the best; each prop line ends with its own set of formulas, possibly layered.
6. Formulas may apply to one pipeline or both. Many granularity levels in different layers: player profiles, prop-line variation thresholds, direction, and more.
7. Focus: sharper hp (already sharp, may improve) and better ROI — find better layers, trailings and rankings for hit rate, which flow into ROI and final score.
8. Document everything done and not documented yet plus this directive; keep realigning (compass, memory, repo).
9. Each prop line is an individual, possibly long study; track everything. Start with the best-ROI prop lines and go down; same care for all.
10. 23:47: research must be deep and exhaustive — individual formulas/techniques per prop line; test and simulate every nuance, layer, weight and specific; not rushed.
Standing: no caps ("granularity is the solution"); no single-leg betting; research online what strong systems do before probing; probe small then validate in stages; identical reruns; strategies/slips parked.

## Per-prop study protocol
A. Inventory: legs, days, date range, hit vs est vs breakeven, realised return, by app/line type/side/line bucket/tier.
B. Research: online (strong systems, papers, sharp users) + our own docs/data for the stat's drivers.
C. Candidate formulas (>=30 per prop): projection forms (shot-share x volume, minutes x rate, pace, opponent allowed, usage/absence redistribution, recency weights, shrinkage), distribution forms (mean/variance by prop and line bucket), profile/threshold/direction layers.
D. Test: weekly as-of (no leakage), out-of-sample, log-loss + calibration + top-k ROI; stage sample -> one season -> two seasons; high-count scrutiny.
E. Adopt only what wins out of sample; wire into BOTH pipelines as needed; replay back data in order; identity check; certify.
F. Log each study below (formula set, numbers, decision).

## Status log
- 2026-12-04 23:45: directive received and saved (this file, memory /areas/alphadog-nba-propline-phase.md, V2 doc pointer).
- Slip simulation (answer to 23:08 question), run 47493862711, nba/sim_slip_roi_v1.mjs (game_id from final_hp_v2): regular-line top legs avg est hit ~54% PP / ~56% UD vs break-even 54-62% (PP) / 53-55% (UD) at standard payout. PP regular slips realised ROI -10..-27% power, -12..-18% flex (all sizes 2-6); UD regular -5..+27% (score-ranked +2..+27%, all within noise, SE 7-49); all-lines pools over-claim (goblin/demon/modifier legs hit below estimate; PP all-pool -18..-81%; UD all-pool negative in 2025-26 all sizes); Sleeper (2 months) negative with absurd model EV. Conclusion: slip structure is not the cause; leg quality at ~54-56% hit is. Leg estimates calibrated on regular lines; top-ROI ranking picks over-claimed tails.
- Undocumented earlier items to add here: CT_TO default 2026-12-03; fhp 2026-12 identity baseline re-taken (n=76,098); layer F adopted (see V2 doc); sim workflow nba-sim-run.yml.

## Prop-line studies (ordered best ROI first; filled as the studies run)
### Inventory 1 (2026-12-05 UTC, Underdog regular lines, 2025-10-20..2026-12-02, board_roi_v2 x cal_truth; est>=0.53 = legs the model leans on)
Order = realised return of est>=0.53 legs at their own multiplier (best first). hit53 vs est53 shows skill/over-claim. Overall logloss ~0.693 = no skill; sd of est is only 0.02-0.05.
| prop | legs | logloss | n est>=.53 | hit | est | return |
|---|---|---|---|---|---|---|
| turnovers | 2,329 | .68759 | 317 | .618 | .547 | +10.4% |
| steals | 1,481 | .68793 | 225 | .596 | .545 | +6.4% |
| blocks | 441 | .68609 | 199 | .583 | .552 | +4.1% |
| stocks | 1,040 | .69006 | 154 | .558 | .551 | -0.3% |
| rebounds | 9,554 | .69120 | 1,131 | .549 | .542 | -2.0% |
| threes_made | 4,538 | .69100 | 973 | .549 | .547 | -2.0% |
| reb_ast | 8,895 | .69172 | 669 | .543 | .542 | -3.1% |
| pts_ast | 14,520 | .69313 | 995 | .527 | .544 | -6.0% |
| points | 30,852 | .69333 | 1,777 | .516 | .547 | -8.0% |
| pts_reb | 17,271 | .69313 | 1,011 | .513 | .546 | -8.3% |
| pra | 39,617 | .69306 | 2,516 | .509 | .547 | -9.1% |
| assists | 5,829 | .69170 | 347 | .507 | .544 | -9.4% |
| fantasy_score | 2,514 | .69255 | 647 | .505 | .540 | -9.8% |
| rebounds_q1 / points_h1 / points_q1 / rebounds_h1 / assists_q1 / threes_h1 / assists_h1 | 591 or fewer | thin | few | - | - | thin-data studies (still all get a study) |
Reading: low-count defensive/event props (turnovers, steals, blocks) have real skill and the model UNDER-claims them; points, combos, assists, fantasy have ~no discrimination (est>=.53 legs hit 50.5-51.6% vs est 54%) = largest accuracy upside for prop-specific formulas. Study order: turnovers, steals, blocks, stocks, rebounds, threes_made, reb_ast, pts_ast, points, pts_reb, pra, assists, fantasy_score, then period/half props. PP and other apps' inventories and per-side/line-bucket splits come inside each study.

### FULL PROP CATALOG (owner 23:57 PT: "there are many props not on your list, I need all of them") — found 2026-12-05 UTC in nba_score.cal_truth (51 raw names, alias-merged)
Raw name -> canonical; truth rows; days; from. ALL of these get a study. Coverage = whether a scored board exists today (board_scored_v2) — props with truth but no board must also get a baseline/hp formula so they can be scored.
| canonical (aliases) | truth rows | days | from | scored board today |
|---|---|---|---|---|
| points | 1,320,318 | 466 | 2024-10-22 | yes (all apps) |
| pra | 1,224,442 | 466 | 2024-10-22 | yes |
| pts_reb | 1,032,617 | 466 | 2024-10-22 | yes |
| pts_ast | 752,473 | 466 | 2024-10-22 | yes |
| rebounds | 638,343 | 466 | 2024-10-22 | yes |
| reb_ast | 548,691 | 466 | 2024-10-22 | yes |
| assists | 409,007 | 466 | 2024-10-22 | yes |
| threes_made | 343,254 | 466 | 2024-10-22 | yes |
| blocks | 82,066 | 466 | 2024-10-22 | yes |
| steals | 74,191 | 466 | 2024-10-22 | yes |
| stocks | 63,613 | 466 | 2024-10-22 | yes |
| double_double (to_record_a_double_double) | 52,237 + 3,137 | 467 | 2024-10-22 | PP/Fliff/Sleeper |
| turnovers | 37,593 | 466 | 2024-10-22 | yes |
| fantasy_score (fantasy_points) | 37,392 + 36,390 | 42 | 2026-10-20 | PP/UD/Sleeper |
| fga (field_goals_attempted) | 8,724 + 246 | 43 | 2026-10-20 | PP |
| points_q1 | 7,878 | 43 | 2026-10-20 | UD/Fliff/Sleeper |
| fg3a (threes_attempted) | 7,234 + 7,092 | 42 | 2026-10-20 | PP |
| two_pointers_attempted (two_pointers_attempts) | 6,990 + 3,207 | 42 | 2026-10-20 | truth only |
| fgm | 6,807 | 43 | 2026-10-20 | PP |
| two_pointers_made | 6,430 | 42 | 2026-10-20 | truth only |
| fta (free_throws_attempted) | 6,384 + 128 | 43 | 2026-10-20 | PP |
| ftm | 5,792 | 43 | 2026-10-20 | PP |
| personal_fouls (fouls) | 4,957 + 171 | 41 | 2026-10-20 | PP |
| points_h1 | 4,526 | 38 | 2026-10-20 | UD |
| pra_h1 | 4,290 | 37 | 2026-10-20 | truth only |
| rebounds_q1 (reb_q1) | 4,149 + 190 | 42 | 2026-10-20 | UD/Fliff/Sleeper |
| oreb | 3,824 | 43 | 2026-10-20 | PP |
| triple_double (to_record_a_triple_double) | 916 + 778 | 42 | 2026-10-20 | truth only |
| dreb | 2,030 | 43 | 2026-10-20 | PP |
| quarters_with_3+_points | 1,537 | 39 | 2026-10-20 | truth only |
| quarters_with_5+_points | 859 | 39 | 2026-10-20 | truth only |
| assists_q1 | 912 | 40 | 2026-10-20 | UD/Fliff/Sleeper |
| threes_made_h1 (threes_h1) | 128 + 128 | 5 | 2026-11-01 | UD |
| rebounds_h1 | 58 | 4 | 2026-11-01 | UD |
| threes_made_q1 (threes_q1) | 46 + 46 | 3 | 2026-11-01 | UD |
| assists_h1 | 12 | 4 | 2026-11-01 | UD |
| promo variants (points_promo, points_rebounds_assists_promo, threes_promo, double_double_promo, prizepicks_promo app) | 66 / 48 / 22 / 2 | 1-27 | 2026-10-23 | PP promo — handle as their base prop with the promo pricing |
Also seen on boards: 17 books (DK, FD, BetMGM, Caesars/WH, BetRivers, Bovada, BetOnline, Fanatics, MyBookie, Novig, Pinnacle, ProphetX, Circa, Pick6, PP, UD, Sleeper, Fliff). Sharp-book lines exist mainly for the 8 core props (points, rebounds, assists, threes, pra, pts_reb, pts_ast, reb_ast); thinner for steals/blocks/stocks/turnovers.

### Per-prop procedure (owner 23:57 PT)
1. MULTIPLE ROUNDS OF RESEARCH first (online: papers, sharp users, projection models; our own docs). Keep researching until a round adds nothing new.
2. Then testing and simulation: layers, factors, many formulas and techniques, everything found — gradually on back data.
3. If it improves: replicate to the FULL back data, then wire LIVE in the pipelines (baseline/classification and final scoring) accordingly, identity-checked and certified, then next prop.

### Study log
- Study 1 = turnovers (best-ROI prop by inventory 1). Research round 1 started 2026-12-05.
- 2026-12-05 owner 23:57 PT addendum: ALL props (catalog above is the full list); multiple research rounds per prop until little new appears; then test/simulate layers, factors, formulas, techniques gradually on back data; winners replicated to full back data and wired live in both pipelines.
- Study 1 research rounds 1-2 (done): minutes x EW per-minute rate (half-life ~20 appearances, ~100-minute prior), Poisson/NB discrete tails (turnovers ~Poisson), opponent forced-turnover rate, own team turnover rate, pace, minutes trend, usage/ball-handler role, form windows L5/L10/L30, home/B2B, sharp-book devig (thin coverage), per-market logit slope calibration.
- Study 1 current baseline (read from code): classification_ladder_v12 negbin, alpha 0.12, k_stab 95, zero_adjust, replacement mode (shift lambda 0.5/0.25 tested worse); factors f_pace, f_opp_forced, f_impl_own, is_home, is_b2b; role tiers LOW/MID/HIGH/ELITE at 1.5/2.5/3.5; ladder +/-10.
- Study 1 test harness v1: nba/sim_tov_study_v1.mjs (workflow nba-sim-run.yml). Monthly walk-forward logistic layers on logit(final_hp), 26 candidate feature sets; metrics log-loss gain and top-decile hit. First run 47497137805 dispatched 2026-12-05 08:03Z.
- Study 1 harness v1 RESULT (n=17,842 side-rows, 2025-01..2026-12, walk-forward monthly; ll_base 0.68939 = almost no skill, turnovers are noisy). Log-loss gain x1e-4 vs live final_hp / top-decile hit (live 57.29%): P (Poisson, EW rate x L10 minutes) alone positive; P_opp +17.0 / 59.25%; P_opp_own +16.5 / 59.47%; P_opp_own_min_form +15.6 / 59.19%; all-features +13.9 / 59.02%; gap +8.3; single non-Poisson features (home, b2b, min3, min30, ast, use, form, own, opp alone) NEGATIVE (-4..-12). IMPORTANT: every candidate is -24..-30 in 2026-27 and positive in 2024-25 for features that cannot matter - the refit layer itself (side intercept + slope) costs ~-8 vs raw hp, so true gain over a refit-only control is ~+25e-4 for Poisson+opponent-forced. 2025-26 negative for all Poisson candidates (-13). Verdict: signal exists (Poisson projection + opponent forced-turnover rate, top-decile +2.2pp ~1.8 SE) but small and season-unstable; harness v2 adds a refit-only control, half-life/prior/minutes/NB-dispersion variants, side-specific coefs, replacement (no live hp) forms.
- Study 1 harness v2 RESULT (run 47497409326): every Poisson+opponent-forced variant lands at +13..+19 (x1e-4 log-loss), top-decile 59.3-59.9% vs live 57.3%: half-life 10 +13.0, 20 +17.0, 40 +18.7 (best, longer memory), NB dispersion k=40 +17.0 (dispersion irrelevant), minutes L5/L30 variants +13.5, side-specific coefficients +16.7, adding line-gap +16.4. REPLACEMENT (ignore the live hp entirely, Poisson+opponent forced only) = +16.5 / top-decile 59.7% - the live hp adds nothing beyond the simple projection for turnovers. All variants: 2024-25 +36..+50, 2026-27 +34..+42, 2025-26 -11..-17 (common to all -> season level/refit effect, being tested with a fixed-coefficient no-refit grid). Research round 3 (web) returned nothing new -> research converged; testing continues.
- Study 1 v3 FIXED-COEFFICIENT GRID (run 47497702982; no refit, one formula, scored per season): z = logit(final_hp) + s*(a*logit(P_over Poisson, EW half-life 40 appearances, 100-minute prior, x L10 minutes) + b*ln(opp forced-TOV 15g / league)), s=+1 Over / -1 Under. BEST ROBUST: a=0.1, b=0.5 -> +16.6e-4 log-loss, POSITIVE IN ALL THREE SEASONS (2024-25 +21.4, 2025-26 +6.4, 2026-27 +20.9), top-decile hit 60.2% vs live 57.3%. Same shape with plain P (hl20) +15.7 / 60.1%, NB20 +15.6. Larger a (0.2-0.4) gives higher top-decile (60.4-60.6%) but 2025-26 turns negative (-3..-18). Candidate TOV-L1 (provisional). Next: finer grid + granularity segments (side, line level, favourite/dog), then replicate to full back data and wire in final-hp chain.
- Study 1 SEGMENT TEST (run 47497976176; best (a,b) per segment, in-sample on same rows): under a=.2/b=.75 +16.0 (2026-27 -17.8); over not shown; line<=1.5 a=.3/b=.75 +25.0 (2025-26 -12.9); line 2.5 +25.5 (2026-27 -13.0); line 3.5 +32.8 (all seasons +); line>=4.5 n=403 unstable; favourites (hp>.55) a=.15/b=.5 +16.3 (all seasons +); dogs +4.2. No segment beats the global layer in every season -> NO segment layer for turnovers; granularity does not pay here. TOV-L1 stays global a=0.1 b=0.5.
- GENERIC FRAMEWORK decision (2026-12-05): the layer z = logit(final_hp) + s*(a*logit P_NB-over(EW rate hl40 x L10 minutes, per-prop dispersion k) + b*ln(opponent-ALLOWED stat 15g / league)) is prop-agnostic (opponent allowed = what that team's opponents accumulate in the stat). Harness generalised (ST_PROP/ST_COL/ST_K/ST_KEYS env); first pass launched for steals, blocks, rebounds, assists, threes_made, points (k = 40/15/15/10/7/12) to see where the same structure has signal; each prop then gets its own deep study (formulas, layers, segments).
- Generic-layer FIRST PASS results (fixed-coefficient grid, x1e-4 log-loss vs live final_hp, per season 2024-25/2025-26/2026-27): STEALS best fK20 a=0.1 b=0 +21.5 (17.2/15.1/31.0), a=0.1 b=0.5 +20.4 (15.4/16.0/28.8) - positive in all seasons, strong candidate; BLOCKS fK80 a=0.1 b=1 +23.6 (11.5/2.4/86.8) positive all seasons (2026-27 dominates); ASSISTS best +2.4 (a=0 b=0.5, opponent-allowed only) = no projection signal beyond live hp (hp already sharp; needs prop-specific formulas, e.g. teammate/usage and role, not the generic layer). REBOUNDS and THREES_MADE: no grid cell beats the identity (best of the top-25 list is <= 0; the 25th is -5.1 / -8.3; own-team factor c=1 hurts everywhere) -> the generic projection layer adds nothing for them; their live hp is already at or above this information level, so they need prop-specific formulas (opponent rebound/miss environment, shooting-zone and attempt-volume models) in their own studies. POINTS pending (heavy run). RELIABILITY/TOP-K RESULT (2025-01..2026-12, fixed layer, runs 47498950777/954165/956926): TURNOVERS fK40 a=.1 b=.5: top-10% hit 60.45% vs live 56.81% (n=2,417; +3.6pp ~3.6 SE), over-side top-10% 59.3% vs 55.2%, under 59.0% vs 58.7%, avg p of new top decile 0.599 vs hit 0.6045 = calibrated; live hp top-decile hit 0.568 vs claimed 0.583 (over-claims). STEALS fK20 a=.1 b=.5: top-10% 73.17% vs 73.00% (no top-end change; gain is in the body of the distribution); live reliability slightly under-claims 0.4-0.55 bins. BLOCKS fK80 a=.1 b=1: top-10% 77.93% vs 77.05% but the new top decile claims 0.821 vs hit 0.779 (OVER-CLAIMS at the tail) -> blocks needs smaller b or a tail-aware form before adoption. Verdict: turnovers = clear ROI-relevant gain; steals = log-loss gain only; blocks = needs refinement. Original next-step text: reliability (calibration) + top-k of the three winners (turnovers fK40 .1/.5, steals fK20 .1/.5, blocks fK80 .1/1) to confirm the layer does not break calibration, then decide where to wire (before cmap1 into baseline vs after cmap1 into final_hp).
- 2026-12-05 08:30Z UPDATE (live-safe rule + points + wiring): (1) LIVE-SAFE RE-RUN (team = team of the player's latest prior game, opponent from nba_calendar.games, so tonight's games work without a box score): turnovers top-10% hit 60.03% vs live 56.81% (was 60.45% with the box-score team) - the signal survives the live-safe rule. (2) POINTS first pass (run 47498294992, 1,021,621 usable rows): every cell of the generic layer is NEGATIVE (best a=0,b=0 identity 0.0; a=.1/b=.5 -11.5e-4, all seasons negative; opponent-allowed alone -0.1; own-team factor -2.1) while live top-decile hit is already 86.5% -> points live hp is already at or beyond the projection information level; points needs prop-specific formulas (usage/shot-volume x efficiency, FGA calculator seed), NOT the generic layer. (3) MODULE: nba/prop_layer_v1.py (commit 31ad13f) = formula PL1, one code path for back data and live, identity when <8 appearances or game unresolved; PARAMS today turnovers (hl40,k0=100,k=40,a=.1,b=.5) and steals (hl20,k=40,a=.1,b=.5); blocks NOT adopted (tail over-claim). (4) WIRING: nba/build_final_hp.py (commit 106f728) applies PL1 after cmap1 when FE_PROP_LAYER=1 (default OFF), appends "+pl1" to cal_chain and recomputes cal_shift. Applied AFTER cmap1, so the calibration map is not aware of the layer (open decision: before cmap1 would require refitting the maps). (5) DRY-RUN: .github/workflows/nba-prop-layer-dryrun.yml (FE_WRITE=0, FE_DATE, FE_PROP_LAYER=1) dispatched run 47499635386 for 2026-12-03 turnovers,steals to validate dtypes, team-id format, calendar join and cal_chain inside the real pipeline. REBOUNDS research round 1 (2026-12-05, web): consensus structure = minutes first (StatPro 2026-27 sample: over hit 60% when the player reaches his median minutes vs 27% when not; back-to-back 40% vs 46%; margin>=15 41% vs 48%) -> rebound CHANCES = missed shots in the game (both teams; pace x opponent FG% x 3PA share) x player share of misses (REB% / OREB% and DREB% separately; Bayesian beta/gamma ability split, PMC12671482) -> adjust for teammate bigs on the floor/absences, opponent crash vs retreat, opponent shot mix (threes = long rebounds toward guards), blowout minutes; opponent rebounds-allowed-by-position is a weak signal (47.8% vs 47.7% over rate top vs middle). Candidate prop-specific formulas to test: R1 mu = rate_per_min x min10 x (opp+team projected misses / league misses); R2 split OREB/DREB with own and opponent crash rates; R3 add minutes-risk (spread, b2b); R4 teammate-big-out indicator. Generic layer (opponent-allowed REB only) already showed NO gain. DRY-RUN RESULT (run 47499635386, 2026-12-03, FE_WRITE=0): success - cmap1 then PL1 inside the real build_final_hp: turnovers moved 94/94 legs, steals 290/290, no dtype/team-id/calendar errors, cal_chain suffix path ran. BLOCKS refined grid (run 47499704115, fixed coefficients, per season 24-25/25-26/26-27, x1e-4): fK80 a=.1 b=0 +32.2 (19.0/14.6/90.2), a=.1 b=.5 +31.6 (19.0/11.2/94.0), a=.1 b=.75 +27.7 (19.0/3.4/92.1); larger a (.15-.2) gains more only via 2026-27 and goes negative in 2025-26 (-6..-11) -> reject. Blocks candidate BLK-L1 = fK80 a=.1 b=.5 (all seasons positive); reliability/top-k check dispatched next, adopt only if the tail does not over-claim. BLK-L1 RELIABILITY (run 47500042539, a=.1 b=.5): top-10% hit 78.09% (claims 0.8126) vs live 77.07% (claims 0.789); under top-10% 80.94% vs 79.77%, over 57.01% vs 56.55% -> hit improves +1.0pp but the claim rises more than the hit (tail over-claim 3.2pp vs live 1.8pp); testing a smaller layer a=.05 b=.25 next. REBOUNDS R1 (harness sim_reb_study_v1.mjs, run 47500140652, 433,307 rows, miss-pool = expected both-team misses / player's recent-game misses, pw 0/.5/1, plus opponent-allowed b and pool term e): best cell +1.2e-4 (fP a=.05 b=.5: -1.9/+3.2/-0.0 by season) -> NO signal; R1 miss-pool adds nothing over live hp (top-10% hit 88.2% already). Rebounds live hp is saturated vs box-score-derived projections; remaining rebound ideas need information the hp does not have: teammate-big absence/lineup (injury table), spread/minutes-risk, opponent shot-mix (3PA share), offensive vs defensive split - queue as R2-R4. BLOCKS small layer (run 47500545636, a=.05 b=.25): top-10% hit 77.71% claims 0.8008 vs live 77.07% / 0.789 -> still over-claims at the tail (2.4pp vs 1.8pp) -> blocks NOT adopted in PL1; parked until a tail-aware form. REPLICATION STARTED (2026-12-05 ~08:50Z): backup nba_score.final_hp_v2_prepl1 (turnovers, steals, blocks rows before PL1; restore = copy back); nba-replay-downstream.yml step=final_hp with FE_PROP_LAYER=1 FE_PROPS=turnovers,steals dispatched as 3 runs (2024-11-04:2025-06-30, 2025-10-01:2026-06-30, 2026-10-01:2026-12-03). After they finish: verify cal_chain has +pl1, rerun the harness on the new final_hp_v2 (gain vs prepl1), then downstream order: confidence refit -> score/edge/tier -> board_scored -> board_roi -> identity checks/certification. REMINDER: techniques differ per prop (owner-confirmed 2026-12-05 00:45 PT); PL1 only fits turnovers/steals. NEXT after that: rebounds R2-R4, then assists/threes/points prop-specific (smaller b / tail-aware), then rebounds/assists/threes/points prop-specific research rounds, one prop at a time.
