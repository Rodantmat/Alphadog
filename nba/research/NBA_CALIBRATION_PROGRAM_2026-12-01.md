# NBA CALIBRATION PROGRAM (opened 2026-12-01 20:58 PT, owner directive)
Goal: a calibration formula that is reliable for ANY given day: run it on any day and the numbers do not change (same formula => same numbers; a
difference means that day was not run with the same formula). No caps - granularity (step, level, layer, tier, profile) is the solution.
Approved only after an extremely high count of scrutiny tests pass. Published methods are REFERENCE ONLY.

## 0. Rules (owner)
- Own system, own formulas; use the data we have (2 seasons + 2026-27) to sharpen, test, simulate, adjust until reliable.
- Understand how a calibration change propagates into back data; recompute SCOPED (only what depends on the changed layer), never everything.
- Check whether each prop line needs its own calibration logic (per prop / per line type / per side / per tier / profile).
- No caps. Granularity with evidence-weighted pooling instead.
- Document every step; re-read this file before each step.

## 1. Current chain (read from code 12-01)
final_hp = sigmoid(logit(baseline_hp) + cal_shift).
  - 12 props (points, rebounds, assists, threes_made, steals, blocks, turnovers, stocks, pra, pts_reb, pts_ast, reb_ast): BOARD-CENTRED (final_hp_board_cal.py)
    L1 re-centre the ladder toward the board standard line (weight w per prop), L2 logistic per prop x line type (R,G1-3,D1-3) x side shrunk n/(n+K), K=400.
  - every other prop and any leg without a standard line: as-of shift per (prop, phase, band, side) (build_asof_calibration.py), shift = w*(logit actual - logit pred), w=n/(n+K).
  - confidence/score/edge sit on top (confidence model, dated sets) - they depend on the calibrated probability, so they must be recomputed after any calibration change.
Inputs the tunables see: only graded legs strictly before the date (as-of). Sets: final_hp_board_cal (427 dated sets), ladder_calibration_asof (as-of cells).

## 2. First diagnosis on the rebuilt back data (run 46813760198, 5,180,467 graded legs 2024-10-22..2026-06-30)
- Mean is right (stated .4575 / real .4571) but the SHAPE is wrong: both sides are overconfident at the tails.
  Under, stated .95 -> real .898 (-.068); .90 -> .878 (-.042); Under stated .05 -> real .193 (+.109), .10 -> .185 (+.053).
  Over, stated .95 -> .9375 (-.026); mid .50-.70 Over overconfident (-.012..-.017); low .20-.40 Over underconfident (+.007..+.010).
- By prop x side the signed gaps differ in SIGN: Over/Under gap  blocks +.023/-.012, steals +.019/-.015, stocks +.023/-.021, turnovers +.027/-.025,
  threes_made -.009/+.013, rebounds -.009/+.005, pra -.004/+.007: rare-event props (blocks, steals, stocks, turnovers) are mis-spread (too wide
  -> Over under-priced, Under over-priced), volume props mildly overconfident. => per-prop logic is needed; one global map is wrong.
- Chain split: the as-of chain legs in 2025-26 are -0.0150 (z -6.0, n=37,593) vs board chain +0.0015.
- Time: 2024-25 gap -0.003 flat; 2025-26 turns positive from Feb 2026 (+.004..+.006): a drift the dated sets do not follow.
- In-sample ceiling (per prop x side x chain x bin recalibration): logloss gain only 0.0010 of 0.549 -> the remaining miscalibration is a
  tail/shape issue worth fixing (it drives top-fifth picks) but is small in log-loss; the gain must be judged on the TOP legs, not on all rungs.
- Caveat: this population is every ladder rung (5.2M) - the BOARD population (diag 2, board_scored) decides what is bet; running now.

## 3. Reference research (online, 12-01; reference only)
- Isotonic / Platt / beta: parametric maps are stable on small cells, isotonic needs ~1000+ per cell and overfits; beta calibration adds a third shape parameter.
- Segmented / hierarchical calibration: shared base map + per-segment offsets shrunk by empirical Bayes (DerSimonian-Laird tau^2) - the idea behind our n/(n+K), but
  with the shrink strength estimated from the data instead of fixed K.
- Multicalibration (Hebert-Johnson 2018; MCGrad 2025): calibrate inside many overlapping subgroups; iterate until no group shows a violation.
- Smooth ECE (Blasiok & Nakkiran 2024): kernel-smoothed calibration error, no bin hyper-parameter - use it as the scrutiny metric.
- Walk-forward / as-of only (no random CV); freeze base + calibrator before opening the evaluation period.
- Backfill: write a versioned shadow table, validate, swap; idempotent partition overwrite; recompute only partitions downstream of the changed layer.

## 4. Scoped recompute map (what depends on calibration)
calibration tunables -> final_hp(.final_hp, cal_shift) -> confidence refit input (graded legs' final_hp) -> confidence / score / edge / conf_tier -> board_scored -> board_roi.
A change in the L2 map of prop P only changes final_hp rows of prop P (and only dates >= the change's first as-of date if the map is as-of dated);
confidence model cells of P and the props it pools with, then board_scored/board_roi rows of P. Baseline (baseline_history) is upstream and never changes.

## 5. OWNER REQUESTS LOG (verbatim intent, PT)
- 12-01 19:53: DB too full - clean what is safely cleanable; after the new baseline back data is certified delete ALL old baseline data (done: 95 -> 67 GB).
- 12-01 20:41: short answer - is all back data on the proper formula for every day and every internal number? (answered yes, 424 days + 2026-27).
- 12-01 20:43: find out whether production still needs leg_card_v2, _lr_*, frame_legs_p, tier_map_legs*, slip_engine_slips_*; old slip strategies not needed (will be rerun).
  Result: dropped unread tables (4 slip variants, tier_map_legs_post, frame_*, ua*_cells); KEPT slip_engine_slips(+mf/nosteals), tier_map_legs(+_sel*), ud_tier_map_legs_curr
  (live slip engines read them) and _lr_* / leg_card_v2 (daily Honest Referee) - drop after the strategy rerun.
- 12-01 20:58: CALIBRATION PROGRAM - understand what fails; own methods (published ones as reference only); enough data to calibrate our own system; tests and
  simulations until reliable; understand how calibration changes propagate to back data, recompute SCOPED; research online; per-propline logic?; end product =
  formula giving identical numbers for any day when rerun (a difference means a different formula); exhaustive scrutiny before approval; granularity on every step /
  level / layer / tier / profile; NO CAPS - granularity is the solution.
- 12-01 23:21: keep track of all requests and everything being done; keep documentation fresh; keep going, stop only when completed.

## 6. ACTIVITY LEDGER (what was done, PT)
- 20:58 mapped chain (section 1); 21:0x online research (section 3); diag 1 run 46813760198 (section 2).
- diag 2 (board population) too slow joining names per leg (run 46814598098 cancelled after ~65 min) -> built permanent truth table nba_score.cal_truth
  (game_date, player_id, prop[our names], line, side, won; PK) from board_outcomes with a precomputed player-name map (nba_score._cal_pmap, dropped when done).
  Monthly inserts are CPU heavy (~30 min/month); 4 parallel range workers (swap_build_cal_truth_range.py) since 23:0x PT. 2024-10..2025-01 done.
- diag scripts research_calib_diag.py / research_calib_diag2.py now read cal_truth (fast). NEXT: run them when cal_truth is complete, then design (section 7).

## 7. BOARD-POPULATION DIAGNOSIS (slice 2024-10-22..2025-01-31, run 46835864826; 2,934,490 board legs, 9 apps; cal_truth only has these months + 2025-05/06 + 2025-10 so far)
Fit logit(real) = a + b*logit(final_hp)  (b < 1 = over-spread / overconfident).
- Overall b=0.90 (a=-0.02). Over b=0.94, Under b=0.76: UNDERS are the over-spread side. Mean gap -0.0025 (Under -0.0069, Over -0.0004).
- By app: standard-line boards are the worst: underdog b=0.31 (gap 0.000, ll .6993), betrivers b=0.49, prizepicks b=0.78, betmgm .81, bovada .84, draftkings .90, fanduel .91.
  (b near 0.3-0.5 = our final_hp varies across these legs while reality is ~50/50: the spread carries almost no information beyond the line.)
- By prop x side: rare props are nearly pure noise in their spread: stocks Over/Under b=.27/.29, turnovers .25/.26, steals .56/.60, blocks .74/.62.
  Volume props: points .95/.78, assists .90/.64, rebounds 1.01/.70, threes_made 1.03/.80, pra .91/.81, pts_reb .88/.88, pts_ast .87/.82, reb_ast .92/.69.
- WHAT HE BETS (final_hp >= .65): every prop x side is overconfident. Over -0.7..-2.4 pts; Under -2.0..-5.7 pts (assists U -7.1, rebounds U -5.7, reb_ast U -5.6, blocks U -5.2);
  rare props -9..-18 pts (steals O -9.3, stocks O/U -15.6/-17.8, turnovers O/U -16.4/-17.6).
- Caveat: early-season slice (as-of sets start 2024-11-09); the full 2 seasons (cal_truth completing) must confirm before any design is frozen.
Design consequence: a second calibration layer in logit space with PER-(prop, side) slope+intercept (not a global map), shrunk hierarchically
(side -> prop x side -> prop x side x line type / tier), fitted strictly as-of; rare props get strong compression by DATA (b~.3), not by a cap.

## 8. PROTOTYPES (walk-forward, monthly refit, slice 2024-10..2025-02; unique board legs)
- P1 (run 46836577570) per prop x side slope+intercept on final_hp: overall ll .55555 raw -> .55672 (worse); top (>=.65) gap -1.35 pts -> +2.2 pts (over-corrected);
  rare props improved (stocks ll .7106->.6928, turnovers .7227->.6983) but still -9..-12 pts. Lesson: a 2-parameter map is the wrong shape.
- P2 (run 46837376762) hinge (7 knots) logit map, hierarchy global->side->family(vol/combo/rare) x side->prop x side: ll .55439 -> .55488 (flat/slightly worse);
  Dec/Jan/Feb improve (-.0012 each) but Nov (126k training legs) worsens (+.0056). Top bins go from -1.4/-1.6 pts (raw) to +1.3..+2.0 pts (calibrated).
  => out-of-sample, a second map fitted on earlier months OVER-corrects every bin by ~3 pts.
- ROOT-CAUSE HYPOTHESIS (to test): stacked as-of layers. final_hp is already the output of an as-of calibration that keeps improving month to month (more sets),
  so the miscalibration a later layer learns from last month's final_hp is not the miscalibration of next month's final_hp (feedback / non-stationary input).
  A second layer fitted on a moving first layer cannot converge. DESIGN PRINCIPLE: ONE calibration map, fitted on the STATIONARY input (baseline_hp, which never depends on calibration),
  with granular features (prop, side, line distance to the board standard line, tier/profile), as-of, hierarchical; no stack.
  P3 (running, CP_COL=baseline_hp) measures what a single map from baseline_hp reaches vs the current chain on the same months.
- P3 (run 46838244739) same hinge hierarchy but INPUT = baseline_hp (stationary, never depends on calibration): ll raw .57946 -> .57191; top bins -0.8..-6.0 pts -> +0.2..+1.3 pts.
  Confirms: calibrating the stationary input works; but baseline alone is worse than the current chain (.5544) because the chain also uses the board standard line.
- P4 (run 46840046548) = P3 + board-line features d=(line-L0)/sqrt(max(L0,1)), d*z, and a line-type level (R/G/D x rung 1-3) under prop x side, hierarchy
  global -> side -> family x side -> prop x side -> line type, K=3000/1500/600/300/150, monthly walk-forward on 2024-10..2025-02:
    log-loss: raw baseline .57959 | CURRENT CHAIN (final_hp) .55439 | P4 single map .54744   (-0.0070 vs the current chain; Brier .1979 -> .1858)
    month by month ll_cal: Nov .5499, Dec .5502, Jan .5442, Feb .5457 (every month incl. the 126k-leg cold start beats the chain's raw .5636/.5557/.5480/.5503)
    top bins stated vs real (out-of-sample): .5-.6 +0.2 pts | .6-.65 +0.2 | .65-.7 +0.1 | .7-.8 -0.0 | .8+ +0.0   (current chain: -0.5..-1.6 pts)
    props bet most (points O/U, assists O) within +-1.3 pts; rare props still -2..-3 pts in the top bin (thin cells) -> next: family-level pooling of the line-type level, more history.
  => A SINGLE as-of map on the stationary baseline + board-line features replaces the stacked chain (L1 weight + L2 + as-of shift) and is better AND unbiased on the bets.
  NEXT: (1) full two seasons with daily as-of refit once cal_truth completes (warm 2025-26 season, prior-season carry-over, cold-start rule); (2) add granularity: ladder centre c,
  role_tier / var_band / minutes tier, app, phase; (3) per-cell determinism and as-of leak tests; (4) scoped recompute plan (final_hp rows of changed props / dates only).
