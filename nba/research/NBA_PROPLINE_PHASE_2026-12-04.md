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

### Study log
(none finished yet; study 1 = turnovers)
