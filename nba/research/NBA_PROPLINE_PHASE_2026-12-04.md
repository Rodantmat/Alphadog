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
(table to be filled by the inventory run)
