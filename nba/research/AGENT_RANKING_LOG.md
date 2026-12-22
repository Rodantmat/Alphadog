# AGENT RANKING LOG (front: trailings and rankings) - appended 2026-12-22

Script: nba/research_rank_eval.py (read-only). Raw output: table nba_research.x_rank_lines (tags ud_all2, ud_wf50b, pp_all2, pp_wf50, plus earlier probes ud_is, ud_wf, ud_is50, ud_wf50, ud_all, pp_all).
Method: every day, rank legs of the board by a ranker (no bucket-by-rank qualification), top-k distinct players for top-k v; greedy slips (distinct player+team, player cap 2, share<=1 between slips) for slip ROI. Trailing features from nba_stats.player_game_log, games strictly before the leg date: hit rate of THIS line over L5/L10/L20, exponential (half-life 10), season-weighted (cur 1 / prev .25 / older .1), window-weighted (L10 1.0 / L11-30 .25 / L31-60 .25 / older .1), gap = (mean_L10|L20 - line)/std_L20. Walk-forward logistic refit monthly on prior data only. MODE=wf universe = buckets (side,prop,line_type) re-qualified monthly with prior data only (TU=0 means whole board). Evaluation window 2025-11-01..2026-12-16 (207 UD days, ~60 days of 26/27) => ALL numbers are out-of-sample for the universe and for LR; the ranker columns (hre, score_roi, ...) are the stored legs_graded values (cannot verify they were never recomputed with later data: caveat).

## 2026-12-22 probe 1 - qualified-bucket universe, bucket-level TU
- Bucket-level qualification (v>=.525 in both seasons, in-sample) leaves only 513 UD legs; walk-forward bucket qualification at TU .54 gives a universe whose realized v is .514/.510 (vs the .54 required): bucket averages do not persist, only rank-within-bucket carries edge. Verdict: bucket-level qual is useless as a universe, use the whole board or TU .5.

## 2026-12-22 probe 2 - top-3 per day leg value v (UD, whole board, walk-forward) 
Baseline hre top3: v 25/26 .502, 26/27 .571. Pure trailing hit-rate rankers (tr5/10/20, EW, season-weighted, window-weighted) and gap10/gap20: all within noise of hre or worse (dv -0.04..+0.01, t between -2 and +0.4). Shrinkage/Bayes blends hre+trailing: dv ~0 (t<1). hre already contains the trailing information. Payout-aware rankers win: score_roi +0.071 (t+2.0), roi_floor +0.089 (t+2.3), hre*mm +0.084 (t+2.2), ens(hre,hp,trEW,rfl) +0.064 (t+2.6) in 26/27 (dv relative to hre).
Verdict: REJECT trailing hit rate as a UD ranker; ADOPT payout-aware ranking.

## 2026-12-22 probe 3 - slip ROI, UD (walk-forward universe, whole board TU=0 / bucket TU=.5)
| ranker | struct | slips/day | ROI | 25/26 | 26/27 | lose days | run | maxDD u |
|---|---|---|---|---|---|---|---|---|
| hre (baseline) | 2 std x3 | 3.0 | -3.0% | -10.6% | +18.6% | 50% | 9 | 54.8 |
| score_roi | 2 std x3 | 3.0 | +19.6% | +8.5% | +51.2% | 45% | 7 | 27.2 |
| ens score_roi+roi_floor | 2 std x3 | 3.0 | +21.0% | +6.0% | +63.3% | 49% | 8 | 47.5 |
| LRfull*mm (WF logistic x mm, TU .5) | 2 std x3 | 3.0 | +23.2% | +11.8% | +56.0% | 42% | 6 | 33.5 |
| blendEW0.2*mm (TU .5) | 2 std x3 | 3.0 | +16.6% | +8.1% | +40.9% | 46% | 7 | 36.5 |
| hre (baseline) | 4 flex x6 | 6.0 | -31.6% | -35.2% | -21.5% | 81% | 29 | 397 |
| ens score_roi+roi_floor+blendEW*mm | 4 flex x6 | 6.0 | +25.9% | +0.3% | +98.1% | 53% | 10 | 62.8 |
| ens score_roi+gap20 (TU .5) | 4 flex x6 | 6.0 | +26.6% | +8.3% | +80.7% | 48% | 6 | 49.7 |
| blendEW0.2*mm (TU .5) | 4 flex x6 | 6.0 | +33.8% | +11.5% | +100.1% | 53% | 15 | 60.1 |
| LRfull*mm (TU .5) | 4 flex x6 | 6.0 | +36.5% | +0.7% | +142.5% | 58% | 8 | 69.9 |
3-pick Flex x6: hre -34..-36%; no ranker positive in both seasons (not adopted). 2 std x6: best ens score_roi+gap20 +16.2% (6.4/44.6), DD 45.6.
Notes: raw hre ordering is badly negative on Flex because it ignores multiplier (mm): hre*mm alone turns 4x6 from -31.6% to +18.8%. 26/27 numbers rest on ~60 days and are outlier driven (4x6 +142% is a few big mm days); 25/26 is the cleaner check: robust = score_roi family on 2x3 (+8.5% 25/26).
Verdict: shadow score_roi (2x3) and blendEW0.2*mm / ens_sroi+gap20 (4x6) against current pool method; reject trailing-only.

## 2026-12-22 probe 4 - PrizePicks regular (flat payouts, no mm), Flex tables PP proxy, whole board WF
| ranker | struct | slips/day | ROI | 25/26 | 26/27 | lose days | run | maxDD u |
|---|---|---|---|---|---|---|---|---|
| hre (baseline) | 5 flex x6 | 5.9 | -3.0% | -11.4% | +23.5% | 68% | 9 | 138 |
| blend 0.8*hre+0.2*trWinW | 5 flex x6 | 5.9 | +15.8% | +16.6% | +13.1% | 66% | 8 | 42.0 |
| gap20 (TU .5) | 5 flex x6 | 5.9 | +11.8% | +9.3% | +19.6% | 66% | 10 | 60.4 |
| hre (baseline) | 5 flex x3 | 3.0 | -1.5% | -9.1% | +22.3% | 75% | 12 | 67 |
| trWinW (window-weighted trailing hit rate) | 5 flex x3 | 3.0 | +33.6% | +39.3% | +15.7% | 70% | 11 | 25.0 |
| ens hre+tr20+gap20 | 5 flex x3 | 3.0 | +25.0% | +29.6% | +10.6% | 70% | 13 | 41.8 |
| hre | 4 flex x6 | 6.0 | -8.1% | -13.1% | +6.7% | 61% | 9 | 142 |
| gap20 | 4 flex x6 | 6.0 | +8.1% | +8.3% | +7.4% | 53% | 5 | 57.0 |
Verdict: for PP trailing (window-weighted 1/.25/.25/.1, 20% blend into hre, or line-vs-mean gap) helps materially and is positive in both seasons: shadow blend_hre_trWinW_0.2 for PP Flex5; trWinW pure on x3 is the highest but 70% losing days: shadow only.

## Caveats
- Walk-forward for the universe and for the LR model, but ranker columns (hre, score_roi, roi_floor) are stored values; if they were rebuilt with later-season maps the baseline is flattered, not the trailing features (those are strictly pre-date).
- 26/27 sample ~60 days; per-season ROI SE for 6 slips/day is roughly +-15% (25/26) and larger for 26/27. Differences under ~10 ROI points between rankers are not distinguishable.
- Prediction legs/single leg/Underdog rules respected (Power only size 2; slips share<=1). Sleeper/Fliff/Betr not run (no payout mapping).

## Next 5 ideas
1. Re-run the owner's qualified pool method with ranker=score_roi / blendEW*mm instead of hre (should lift the in-sample +18.8% UD set; check 25/26).
2. Per-prop trailing: trailing of the leg's own prop only works for PP; test prop-specific blend weights a(prop) walk-forward (points/rebounds/assists vs combos).
3. Minutes/usage-adjusted trailing (L5 minutes vs season minutes) as a veto or weight, and rest/back-to-back flag, on the trailing hit rate.
4. Ranker-diversification across slips (slip k uses ranker k) to cut shared-player correlation and drawdown on 4x6.
5. Tune PP window weights (1/.25/.25/.1 variants: L7/L20/L40) and Under/Over split; add Sleeper/Fliff once payouts are confirmed.

# ROUND 2 (2026-12-22, evaluator nba/research_rank_pool.py; raw lines in nba_research.x_rank_lines tags r3_ud4, r3_ud2, r3_pp5, r3_pp_perprop, r2_calib)

Method: pool method of research_pool_slips.py. Bucket=(side,prop,line_type); legs ranked inside bucket-day by RS; (bucket,rank<=r) qualifies if v=avg(won*MM)>=T; slips filled from qualified legs by SK. Variants per ranker R: SK (RS=hre, sort by R), RS+SK (R used for bucket rank AND sort), RS (R only for bucket rank, sort by hre). 'is' = owner rule in-sample (25/26 n>=60 and 26/27 n>=15). 'wf' = every month re-qualified using ONLY earlier months (25/26 n>=30 and, once 26/27 prior n>=15, also 26/27), eval 2025-12-01..2026-12-16 (~165 days, 26/27 ~55 days), T scanned +-.01. CIs: 2000 day-bootstrap resamples of ROI, and paired bootstrap of ROI difference vs hre baseline; P = share of resamples with ranker > baseline. All rankers/baseline get 3 random tie-break seeds (results averaged).
IMPORTANT reproduction note: ADDENDUM72 baseline (+19.4% UD4, 25/26 +11.7) is NOT exactly reproduced: with random tie-breaks the in-sample baseline is +14.0% (25/26 +7.8, 26/27 +42.0); 26% of top-4 UD legs per bucket-day are tied on hit_rate_est, so the stored +19.4 depends on arbitrary DB row order (about +-5 pts of luck). Treat in-sample baseline as ~+14..19.

## Task 1 - UD 4-pick Flex x6 (T .535 RK4), walk-forward ROI (25/26 | 26/27), 3 values of T
| variant | T.525 | T.535 | T.545 |
|---|---|---|---|
| hre baseline | -4.0 (-6.3/+2.6) | -1.8 (-4.9/+7.5) | -1.1 (-2.6/+4.7) |
| score_roi SK | +3.5 (0.0/+13.8) P.93 | +7.2 (+5.6/+12.0) P.99 | +7.1 (+6.5/+9.5) P.98 |
| hre*mm SK | -0.6 | +3.9 (+3.1/+6.4) P.96 | +5.1 (+4.3/+8.5) P.92 |
| blendEW.2*mm RS+SK | +19.7 (+4.6/+60.7) P1.0 | +14.7 (+13.1/+19.2) P.98 | +9.0 (+8.2/+11.7) P.90 |
| ens_sroi+blendmm RS+SK | +13.8 (+6.8/+32.9) P.99 | +15.8 (+14.5/+19.3) P.99 | +13.3 (+12.6/+15.8) P.97 |
| ens_sroi+rfl RS+SK | +5.1 | +6.6 (+3.5/+16.1) | +10.6 (+8.2/+21.3) |
RS-only (rank in bucket by R, sort by hre) is always worse than baseline or equal: the bucket rank must be coherent with the sort key. Best: use a payout-aware blended ranker for BOTH bucket rank and slip order. blendEW.2*mm = (0.8 hre + 0.2 EW-trailing hit rate(hl10)) * mm. ens = sum of day-percentiles of score_roi and blendEW.2*mm.
In-sample same variants (T.535): hre +14.0 | blendEW.2*mm RS+SK +30.0 (25/26 +23.4, 26/27 +56.7, CI [+13,+48], DD 37.7) | ens_sroi+blendmm RS+SK +18.5 | score_roi SK +12.1 (so in-sample score_roi SK is NOT better; WF gain of score_roi is mainly via a more stable qualification, small).
Out-of-sample honest reading: WF baseline ~ -2 +- 12 (CI) i.e. the owner's qualified pool does NOT reproduce its in-sample +14..19 when qualified on prior data only. Best WF candidates reach +14..16% (CI lower bound +1..+3, T-stable) but P(>base) ~.98 is for one structure among ~20 tested (multiple testing): shadow, not adopt.
## UD 2-pick Std x3 (T .54 RK5), WF T.54: hre +0.7 (-7.4/+22.7); hre*mm SK +10.5 (+5.4/+24.5) P.94; roi_floor SK +10.9 P.96; ens_sroi+rfl RS+SK +12.2 (+10.7/+16.2) P.92; blendEW.2*mm RS+SK +17.2 (+5.6/+47.4) P.94, ens_sroi+blendmm RS (!) +20.8 (+13.9/+38.9) P.98 but its RS+SK is +12.9; in-sample baseline +21.0 (14.3/45.1). Same direction as UD4 but weaker evidence.
## PP 5-pick Flex x6 (LTS regular, T .54 RK5, top-12/bucket-day by hre prefilter), WF: hre -6.4/-1.5/-3.6 (T.53/.54/.55). Trailing blends: blendWinW.2 SK -3.8/-0.5/-5.5, RS+SK -3.2/-0.6/-0.3, trWinW SK +1.3/-3.5/-7.0, blendEW.2 SK +0.5/+5.0/+4.1: all within noise, none consistent -> the Round-1 "+15.8% blend" does NOT survive inside the pool WF (it was whole-board). score_roi RS+SK: +13.6 (+12.0/+17.9) P1.00 | +14.2 (+11.8/+20.7) P.98 | +16.2 (+16.6/+14.9) P.99 at T.53/.54/.55, positive both seasons at all 3 T (DD 67-81u, lose 61-66%). In-sample score_roi RS+SK is only +9.4 (hre +9.9), so the WF lift comes from qualification stability, not in-sample fit. Shadow candidate for PP.
## Task 2 - per-prop trailing blend tuning (PP, WF, tune a in {0..1}, 13 window shapes, per prop, choice for month M from data < M)
WF global(var,a) -11.9% | WF per-prop a only +7.3% (25/26 +3.9, 26/27 +18.9) | WF per-prop (var,a) -3.4% | fixed blend .2 -1.9% | fixed .5 -1.6% | pure win10_30_60 +3.5% | hre baseline +7.4% (this run's tie-break) | ORACLE in-sample per-prop best +4.0% (below baseline!). All P(>base) <=.49. Top-5 hit rate by prop (hre vs blend .2): assists -2.4pts, points -0.8, rebounds -0.7, pts_reb 0, pra -0.1, threes +1.8, stocks +1.4, pts_ast +1.6, blocks +1.2: signs differ by prop, magnitudes within noise (n~2500/prop => SE 1pt). Props outside points/rebounds/assists/threes/stl/blk/combos have no trailing feature (dunks, fga, fta ... unchanged). VERDICT: REJECT per-prop trailing tuning (no window shape or weight survives WF; the oracle itself does not beat the baseline).
## Task 3 - hit_rate_est calibration (nba_research.legs_graded; season label 2025=25/26, 2026=26/27)
- ALL line types, UD: bins .40-.75 are within +-1.5 z in 25/26 and 26/27 (e.g. .60-.62 pred .609 real .617; .70-.75 pred .720 real .712; 26/27 .75+ pred .817 real .805). 24/25 over-predicts at the tails (.75+ pred .816 real .548): pre-2025-11 cold start, consistent with maps built as-of (no look-ahead gain).
- UD REGULAR lines only (the lines the pool uses): top bins over-predict in 25/26: .54-.56 pred .547 real .523 (z -3.9, n 6752), .56-.58 .570/.533 (z -2.8), .60-.62 .609/.551; top decile (hre>=.532) pred .550 real .527 n 12389; by prop in the top decile: points .551/.512 (z -3.8), pra .550/.509 (z -4.6), pts_reb .548/.503 (z -3.3), pts_ast -1.3, threes -1.3; rebounds .547/.552, assists .548/.547, reb_ast .547/.543, steals/stocks/turnovers fine. So regular-line hre is overconfident ~2.3 pts at the top and mostly on points-family props (these are 'combo/points' regular lines), not on rebounds/assists. 26/27 regular is thin (n=1702 top decile, pred .538 real .530).
- Walk-forward logistic recalibration (refit monthly on prior data, global / per prop / per prop+side) does NOT improve out-of-sample log-loss or Brier vs raw hre: UD regular raw .69244 vs global .69256 / prop .69263 / prop+side .69251; UD all raw .66522 vs .66724 / .66844 / .66875. In the top decile recalibration under-predicts (regular: raw .5385 vs real .5287, recal .518; all: raw .678/real .677, recal .626). VERDICT: NO global or per-prop recalibration map is justified; hre is already calibrated on average; the only defect is regular-line top-decile overconfidence of ~2 pts on points/pra/pts_reb. A dedicated map (UD regular, those 3 props, top bins -> shrink by ~0.02-0.04) is the only thing worth a shadow test. Fitted global map for reference: UD regular 0.55->0.529, 0.60->0.558, 0.65->0.587, 0.70->0.618 (slope ~0.6 on logit).
- PP regular: raw top decile 25/26 pred .519 real .527 (z ok), 26/27 pred .526 real .524: PP calibrated; per-prop z within +-1.2 except blocks +2.2 (25/26) and dunks +3.0 (26/27). (PP WF recal table: see x_rank_lines tag r2_calib when the job finishes.)
## Task 4 - leakage check of stored hit_rate_est / score_roi / roi_floor
- legs_graded is an exact copy of nba_score.board_roi for the same legs (checked 2026-12-14, all 4 apps: mean/max abs diff of hre, hit_prob, score_roi, roi_floor, mult = 0.0000) -> board_roi is the source.
- board_roi history is a REPLAY (nba/replay_board_roi.mjs): historical dates were all (re)built 2026-12-16 (built_at), through the same roiSnapshot module as live; replay caps the as-of tables (pp payout map, board snapshots, UD line flags, tier rows) only for 2026-27 slates (cap = production live run time); back seasons use tables that 'do not grow'. Whether the underlying tier maps / calibrations (hit_prob, tier rows) were fit with data after the leg date cannot be proven from the table: I could not find the as-of fit step in replay_board_roi.mjs itself (it reads maps). NOT proven leak-free; what the data show:
  (a) calibration is as good on live-built boards as on the replay: boards 2026-12-17..21 (built_at same day as game_date, graded from player_game_log, points/reb/ast/3pm/pra only): PP hre>=.55 n=4917 pred .671 real .691; UD n=1225 pred .607 real .622 -> no in-sample inflation (real >= pred);
  (b) the replay is NOT better calibrated in old months than in new: 24/25 first months over-predict heavily (PP Oct-24 top pred .707 real .594; UD Oct-24 .682/.517), a leaked fit would do the opposite;
  (c) in-pool, the effect that would be inflated by leakage (in-sample vs WF gap) is the qualification (T chosen on same data), not the ranker.
  Residual risk: ranker columns being fit-on-all-history maps (e.g. tier ROI tables) would flatter score_roi/roi_floor specifically; only a replay of the same legs with maps frozen at the leg date can settle this. Proposed test: run replay_board_roi.mjs for 5 days of 25/26 with RR_STORE=v2 and as-of caps and compare score_roi to the stored (needs the owner's replay env; I did not touch production/other workflows).

## Verdict table (honest numbers = WF unless stated; ROI = pool method, per structure)
| app/structure | candidate | WF ROI (T.525/.535/.545 or .53/.54/.55) | 25/26 | 26/27 | vs baseline | verdict |
|---|---|---|---|---|---|---|
| UD 4 Flex x6 | blendEW.2*mm RS+SK | +19.7 / +14.7 / +9.0 | +4.6..+13.1 | +11.7..+60.7 | P .90-1.0 | SHADOW (best) |
| UD 4 Flex x6 | ens_sroi+blendmm RS+SK | +13.8 / +15.8 / +13.3 | +6.8..+14.5 | +15.8..+32.9 | P .97-.99 | SHADOW (most T-stable) |
| UD 4 Flex x6 | score_roi SK (order only) | +3.5 / +7.2 / +7.1 | 0..+6.5 | +9.5..+13.8 | P .93-.99 | SHADOW (small, safe) |
| UD 2 Std x3 | ens_sroi+rfl RS+SK / blendEW RS+SK | +12.2 / +17.2 (T.54) | +10.7 / +5.6 | +16.2 / +47.4 | P .92-.94 | SHADOW |
| PP 5 Flex x6 | score_roi RS+SK | +13.6 / +14.2 / +16.2 | +12.0..+16.6 | +14.9..+20.7 | P .98-1.0 | SHADOW |
| PP 5 Flex x6 | trailing blends (WinW, EW, 7-20-40) | -5..+5 | mixed | mixed | P .2-.9 | REJECT (round-1 +15.8 was whole-board, not pool) |
| PP per-prop trailing tuning | WF per-prop a / (var,a) | +7.3 / -3.4 (base +7.4) | | | P<=.49 | REJECT |
| hit_rate_est recalibration | global/per-prop/per-prop-side logistic | log-loss worse than raw | | | | REJECT; only UD-regular points/pra/pts_reb top-bin shrink worth shadow |
| baseline hre pool (owner) | in-sample +14..19, WF -4..+2 (UD4), +0.7 (UD2), -7..-1.5 (PP5) | | | | | in-sample figures overstate by ~15 pts |
Caveats: ~55 days of 26/27; ROI SE per structure ~+-12 pts; ~20 ranker variants x 3 T x 3 structures tested: P(>base) values are not multiplicity-corrected, a P of .98 for the best of 20 is roughly chance-level evidence; consistency across T and across 25/26 and 26/27 is the real evidence. Sleeper/Fliff/Betr not run.

## Next 5 ideas
1. Re-run WF with qualification on a SMOOTHED value (shrink bucket v toward the app mean, empirical Bayes) so qualification does not depend on a hard T; compare with score_roi rank.
2. Per-prop UD-regular shrink map (points/pra/pts_reb top bins) as a shadow ranker input; test WF in pool.
3. Hit-rate-aware qualification: qualify bucket-ranks on mean score_roi (not on realised v) with realised v only as veto; walk-forward.
4. Replay-freeze leakage test: rerun board_roi for 5 random 25/26 days with maps frozen at the day (owner env) and diff score_roi/hre.
5. Seed-robust owner baseline: rebuild the production builder with deterministic tie-break (secondary key score_roi) since 26% of top legs tie on hre and results vary +-5 pts with row order.

# ROUND 3 (2026-12-22, engine nba/research_rank_r3.py MODE=recon|smooth|shrink|leak|leg5|live|final; raw lines nba_research.x_rank_lines tags r3_recon r3_smooth r3_shrink r3_leak r3_leg5 r3_live r3_final)

Unified engine: same legs (legs_graded, PP regular / UD all line types), same monthly walk-forward (cells re-qualified each month from prior months only), same payout tables (RP.pay), random tie-break averaged over 3 seeds (or deterministic -hre,pid where marked det), optional 3.5% void Monte Carlo ("v35", 8 paths). Eval 2025-12-01 (~177 UD days, 26/27 ~55 d) unless marked. Rules: A60 = pooled n>=60, v>=T (structure agent WFA); B60 = A60 + 26/27 veto (v2>=T once n2>=15; structure WFB); R30 = 25/26 n1>=30 and v1>=T and 26/27 veto (ranking round 2). Variants: base_hre = rank+sort hre; SK_sr = rank hre, sort score_roi (what the structure agent tested); RSSK_sr = rank AND sort score_roi (what ranking tested). ROI SE per cell ~ +-10-12 pts: differences under ~10 pts are not distinguishable.

## HEADLINE FINDINGS (read first)
1. LIVE vs RESEARCH MISMATCH (new, important): the live worker runs with ROI_SCORE_FIT and ROI_F_FIT OFF (roi.js: "fitted score_roi / layer F ... ON only where =1 (the replay); live at the production swap"). board_roi rows built live (2026-12-16 onward, built_at same day, hit_rate_d NULL) have score_roi = the OLD hand blend (verified: 0.55*cert + 0.45*clamp(60+300*(.7 roi+.3 floor)) reproduces stored score_roi with mean abs diff 0.000 on 12-16..12-21) and hit_rate_est = layer D (no F map). All history (<= 12-15, = legs_graded) is the replay with both fits ON. The builder qualifies buckets on replay ranks of the FITTED score_roi but ranks/sorts live legs by the HAND score_roi: the rule validated in rounds 2-3 is not the rule that runs. Emulated on history (live key = hand blend from stored cert/hit_rate_d/mult, validated on the 6 live days: mean abs diff 0.07): UD4F ok (+10..+22), UD2P weaker (hand B60 +6.4 vs hd_ev +17.3), PP5F similar; see table 4. Fix: either flip the two env flags (the owner's pending production swap) or key the builder on a live-computable key (hit_rate_est x mult), see spec.
2. Leakage (task 4): CERTIFIED as-of for the layer fits. Stored score_roi of every sampled replay day (24 dates 2025-11-03..2026-12-01, UD+PP, 48 date-app cells) is reproduced EXACTLY (mean abs diff 0.000) by recomputing from stored columns with the roi_score_coef/roi_score_cdf row of max(asof) <= game_date; recomputing with the LATEST coefficients gives diffs 1.5-10.8 points and top-200 overlap 0.62-0.99, so a leak would have been visible. Layer D (hit_rate_d = sigmoid(a+b*logit(hit_prob)+c*logit(breakeven)) with roi_coef of the as-of week) also reproduced to 0.0000 (latest coefs: 0.02-0.13 off). Build scripts train weekly on legs with game_date < Monday W (roi_coef, roi_score_*, roi_f_map). Residual uncertainty: hit_prob (final_hp) calibration tables (calib_map_v3 / ladder_calibration_asof carry as_of_date, 112/69 as-of sets) and 24/25 cold start were not recomputed; calibration of live-built vs replay-built days is equivalent (round 2). Certainty: HIGH for the three ROI-layer fits and score_roi; MEDIUM-HIGH for hit_prob upstream (as-of by design, not recomputed).
3. Reconciliation (task 1): the two agents measure different things and mostly agree where they overlap. (a) PP: my engine reproduces structure's PP 5F x3 T.55 hre (rule A60, eval 2026-01): +14.2 v35 (25/26 +11.7, 26/27 +19.2) vs their +17.6 (+13.5/+26.0): the difference is the arbitrary tie-break draw (97% of PP days have a tie inside the top-5 hre; seed spread +-3) - their number is one lucky draw of a best-of-grid cell. It reproduces SK_sr (sr as sort only): +0.3 vs their +4.0, and ranking's PP5 RSSK_sr x6 T.53/.55 R30: +12.3/+15.7 vs +13.6/+16.2. (b) Why they disagree: (i) the ranking agent's baseline hre was run at T .53/.54/.55 x6 slips (mean -1.5), structure's winner is the T.55 x3 cell: at T.55 hre is mildly positive, at T<=.54 negative, i.e. the PP baseline ROI is a steep function of T (PP edge is thin, break-even ~54-55%); (ii) structure tested score_roi only as a sort key over hre-ranked buckets (SK_sr: avg +0.9 vs hre +3.0), ranking tested it for bucket rank AND sort (RSSK_sr: avg +7.9, +20.5/+17.5/+15.7/+15.1 at T.55 x6 in all four rule x eval combos): a sort key that disagrees with the bucket rank is worse than either; (iii) x3 vs x6 (x6 is better for sr, x3 for hre); (iv) voids: -1 pt. Which protocol is right: the engine above is identical to both; the honest PP statement = "grid-mean PP edge is small, +1..+5% for hre, +8..+10% for payout-aware key at T.55, CI includes 0 in 3 of 4 ns=3 cells and excludes 0 only at ns=6 T.55 B60 (P>base .98)". The structure agent is right that there is no robust honest PP edge for hre and that its +17.6 is a selected tail; the ranking agent is right that rank=sort=score_roi is better than hre at x6 (P .92-.99, 6 cells) but the absolute level is +8..+16, with a 70% losing-day share and a 20+ day run: SHADOW only, same verdict as round 2.
4. Reconciliation UD: structure's UD 2P x3 sr +6.7 reproduced (+7.1, A60 eval Jan); UD 4F x3 sr +21.6 (T.54 RK3) not reproduced exactly: same-family cells RK4 T.525/.545 give +15.5/+8.5 (A60, eval Jan). Ranking round-2 UD4 baseline hre (in-sample +14..19) vs honest WF: hre -2 +-12, consistent with the structure log. The rule matters: strict "both seasons >= T" (the live builder's qualify()) ~ R30 is the WORST of the three rules in every app (UD4F marginal A60 +4.7 / B60 +3.0 / R30 +0.7; UD2P +9.0/+8.0/+4.6; PP +5.5/+3.1/+3.2) because it removes cells that are positive only pooled.

## 1. Factorial (recon) - marginal means of v35 ROI over all other factors (A60/B60/R30 x eval Dec/Jan x ns 3/6 x T)
| app | factor level | mean ROI | 25/26 | 26/27 |
|---|---|---|---|---|
| PP5F | RSSK_sr / SK_sr / base_hre | +7.9 / +0.9 / +3.0 | +4.7 / -1.8 / +1.1 | +15.0 / +7.9 / +7.4 |
| PP5F | ns 3 / ns 6 | +2.7 / +5.2 | -1.9 / +4.5 | +13.3 / +6.9 |
| PP5F | T .53 / .55 | +1.7 / +6.2 | -2.7 / +5.4 | +12.0 / +8.2 |
| UD4F | RSSK_sr / SK_sr / SK_ev / base_hre | +5.5 / +4.7 / +3.1 / -1.9 | +1.9 / -1.1 / +0.2 / -3.3 | +12.6 / +17.4 / +9.4 / +1.1 |
| UD4F | rule A60 / B60 / R30 | +4.7 / +3.0 / +0.7 | -0.5 / -0.5 / -0.8 | +15.7 / +10.5 / +4.2 |
| UD2P | RSSK_sr / SK_ev / SK_sr / base_hre | +10.2 / +10.2 / +5.6 / +2.8 | +6.4 / +10.5 / +2.7 / +3.5 | +17.5 / +9.0 / +11.3 / +1.5 |
| UD2P | rule A60 / B60 / R30 | +9.0 / +8.0 / +4.6 | +5.6 / +5.6 / +6.1 | +15.8 / +12.7 / +1.0 |
Deterministic tie-break (production-like -hre,pid): UD4F sr RS+SK T.535 ns3: B60 +8.1 (25/26 +4.0, 26/27 +20.4), R30 +4.8; PP5F sr RS+SK T.54: B60 -0.2, R30 -4.5 (the PP result at T.54 ns3 is a coin flip). Eval start Dec vs Jan changes marginals by < 3 pts (not a driver); voids -1 to -2 pts.

## 2. Smooth qualification (task 2), sr RS+SK, ns 3, v35 ROI (25/26 | 26/27); hard_B30 = B rule n>=30
| rule | UD4F T.525 | UD4F T.535 | UD4F T.545 | UD2P T.54 | PP5F T.54 |
|---|---|---|---|---|---|
| hard B30 | +23.3 (-0.1/+79) | +12.7 (+2.9/+36) | +16.5 (+7.6/+38) | +22.3 (+11.6/+47) | -3.9 (-10.3/+13) |
| hard B60 | +6.3 (-1.7/+26) | +10.5 (+3.3/+28) | +7.5 (+8.1/+6) | +12.0 (+8.0/+21) | +4.7 (-1.3/+20) |
| EB k=100 (shrink v toward the rank-r app mean, qualify v_eb>=T) | +25.6 (+4.2/+77) | +23.7 (+14.4/+46) | +19.0 (+7.8/+52) | +5.7 (-6.7/+34) | +4.4 (+7.3/-3) |
| EB k=25..400 | UD4F: all 5 k positive at T.525/.545 except k400 T.545 (-31, no cell qualifies); k=200 T.535 26/27 -8 | | | UD2P unstable (k25 +23.5, k50 +17.7, k100 +5.7, k400 +17.2) | PP: k200 +12.9 only |
| mean-sr qualification (Q 50-80, v veto .50-.535) | = "none" at veto .50 (+32..+35, driven by 26/27 +104..+110; 25/26 +4..+5); Q90 negative | | | veto .52: +23..+24 | +2..+8 noisy |
| no gate at all (top-RK of every bucket, sorted by sr) | +36.3 (-0.7/+124) | same | same | +21.7 (+6.6/+56) | +1.0 (-4.9/+16) |
Reading: (i) EB k=100 beats the hard rules on UD4F at all three T (25/26 +4.2/+14.4/+7.8 vs hard B60 -1.7/+3.3/+8.1; range across T 19.0-25.6 vs 6.3-16.5 = much less T-sensitive); paired P(EB100 > hard B30) = .62/.89/.56 at T .525/.535/.545 (UD4F), .01 on UD2P, .91 on PP5F: weak evidence, but EB100 is positive in BOTH seasons at all three T (hard B30 25/26: -0.1/+2.9/+7.6). Note 'no gate' beats hard B30 pooled (P .94/.99/.97) only through the 26/27 outlier season (+124%) while its 25/26 is -0.7. In final (table 4): UD4F EB100 vs B60: fit_hre +7.7 vs -0.7, fit_sr +17.2 vs +5.6, hand +22.3 vs +10.2, but hd_ev 10.2 vs 13.5 (no gain). UD2P and PP: EB does not help (UD2P fit_sr 5.5 vs 10.1; PP -5 for every key). (ii) mean-score_roi qualification adds nothing: with a loose v veto it is "no gate", and the no-gate sr sort is itself +36 (26/27 +124, an outlier-driven season with 3.0x higher_payout multipliers) with 25/26 -0.7: the 25/26 number is the one to trust and the gate (v>=T) is what turns 25/26 from ~0 to +4..+14. (iii) Verdict: smooth gate = EB k=100 for UD4F with score_roi-family keys: SHADOW; nothing for UD2P/PP.

## 3. Top-bin shrink, UD regular points/pra/pts_reb (task 3), WF fit each month on prior legs (won ~ a + b (hre-.52), hre>=.52, hre' = min(hre, fit)); fitted b .21-.43, a .488-.498 (top-bin legs of these 3 props are close to coin flips: real .512 at mean hre .554 in 25/26; 26/27 top-4 legs real .552 at hre .533, i.e. the shrink is wrong in 26/27 but results still positive). sr' = sr + 788 (hre'-hre) (788 = score_roi points per unit hre).
| structure | T | base sr | shrink RS+SK | shrink SK only | const -.025 | hre*mm shrunk RS+SK |
|---|---|---|---|---|---|---|
| UD4F x3 | .525 | +6.3 (-1.2/+27) | +9.1 (+5.8/+22) | +7.6 | +8.2 | +18.0 (+27.8/+3) |
| UD4F x3 | .535 | +10.5 (+3.8/+30) | +13.7 (+12.4/+24) | +15.0 | +15.8 | +15.9 (+20.5/+12) |
| UD4F x3 | .545 | +7.5 (+8.3/+9) | +14.3 (+20.8/+7) | +14.4 | +12.1 | +11.9 (+15.7/+10.5) |
| UD4F x6 | .535 | +4.0 (-0.8/+20) | +11.3 (+10.4/+20) | +11.1 | +11.1 | +11.2 (+13.8/+11) |
| UD2P x3 | .54 | +12.0 (+9.0/+23) | +15.1 (+12.3/+27) | +14.5 | +15.1 | +18.1 (+19.5/+20) |
Shrink is >= base at 5/5 cells (+3..+7 pts), lowers drawdown (UD4F x3 T.535 DD 50 -> 25), positive in both seasons at 9/10 (T.545 26/27 +6.7/+7.3 fine). Pair tests in the final run: hd_ev_shr vs baseline hre B60: P>0 .89-1.00 on UD4F (6 cells), .98-1.00 UD2P. Verdict: SHADOW the shrink (shrink hre before hre*mm for those 3 props on regular lines, top bin only).

## 4. FINAL candidate matrix (live-computable keys, B60 and EB100; v35 ROI mean over cells: UD4F 3T x ns3/6 = 6 cells; UD2P ns3/6 = 2; PP5F T.53/.55 x ns3/6 = 4)
Keys: fit_hre = stored hit_rate_est (replay F-fitted); fit_sr = stored score_roi (replay, fitted); hand_live = what the live worker's score_roi would have been (hand blend, layer-D est); hd_ev = hit_rate_d x mult/1.7857 (live layer-D hit_rate_est x multiplier, available live today); hd_ev_shr = hd_ev with the top-bin shrink.
| app | rule | fit_hre | fit_sr | hand_live | hd_ev | hd_ev_shr |
|---|---|---|---|---|---|---|
| UD4F | B60 | -0.7 (-1.2/+0.4) | +5.6 (+1.5/+15.7) | +10.2 (+1.4/+31.8) | +13.5 (+5.4/+33.0) | +18.9 (+18.5/+19.6) |
| UD4F | EB100 | +7.7 (+1.5/+25.4) | +17.2 (+6.9/+45.3) | +22.3 (+12.2/+47.5) | +10.2 (+9.1/+12.9) | +12.0 (+13.7/+6.7) |
| UD2P | B60 | +1.7 (+1.5/+2.1) | +10.1 (+6.7/+17.9) | +6.4 (+7.0/+5.2) | +17.3 (+10.7/+32.5) | +18.4 (+12.5/+31.9) |
| UD2P | EB100 | +14.9 (+5.5/+36.4) | +5.5 (-3.9/+27.1) | +17.4 (+7.4/+40.4) | +9.3 (+8.7/+10.9) | +13.5 (+15.3/+9.4) |
| PP5F | B60 | +1.7 (+2.0/+0.6) | +10.2 (+9.3/+12.4) | +8.2 (+5.3/+15.5) | +9.4 (+8.0/+12.9) | n/a |
| PP5F | EB100 | -1.1 (-2.3/+2.3) | +4.1 (+2.9/+6.4) | +6.2 (+3.6/+11.6) | +3.9 (+3.1/+5.3) | n/a |
Under B60 every payout-aware key (fit_sr, hand_live, hd_ev, hd_ev_shr) is positive in 100% of its cells on UD4F (6 cells) and UD2P (2 cells); hre alone is positive in 33% of UD4F cells (mean -0.7) and +1.7 on UD2P. Pair vs hre B60 (95% CI of dROI, P>0): UD4F hd_ev T.525 ns3 [+3,+65] .99, T.535 [-8,+28] .82, T.545 [-7,+36] .89; hd_ev_shr [+8,+61] 1.00 / [-7,+33] .89 / [-2,+38] .96; UD2P hd_ev ns3 [-0,+35] .97, ns6 [+4,+27] 1.00; PP5F hd_ev ns3 .60/.61, ns6 .94/.97. Live-variant check (R3LIVE): MISMATCH (qualify on fitted cells, rank+sort by hand = what runs live now) UD4F B60 +20.3 / R30 +13.6, UD2P +8.5/+6.8, PP5F T.55 +13.1: the mismatch does not destroy the edge on UD4F/PP but is not what was validated, and UD2P hand B60 is +4.1 vs hd_ev +19.0.
Note hd_hre_base (layer-D hre rank+sort without mult) is -10.4 (UD4F), -2.6 (UD2P): hre without the multiplier loses everything that the payout-aware key gains; the key must contain mult.

## 5. Goblin/demon and UD higher/lower payout (task 5)
- PP goblin: leg ROI (won x mult - 1, single leg) top-3 per day by any key: -0.10..-0.15 (25/26) and -0.09..+0.03 (26/27); WF-qualified legs (rank<=3, T 1.0-1.1): 25/26 -0.127 (n=58) / 26/27 +0.10 (n=88) for hre/ev; sr/rf only 26/27 (+0.10..+0.35, n 23-136). No key positive in both seasons -> REJECT (consistent with the owner's goblin/demon ban on slips). PP demon: -0.1..-0.4 in every key and both seasons -> REJECT. ranking key for a future retest: rf (roi_floor) is least bad (demon -0.02..-0.06).
- UD higher_payout pool (WF, UD4F/UD2P): every key negative (UD4F -5..-13, UD2P +0.7..-18), 26/27 worse -> REJECT as a standalone pool; best key sr (-2..-7), worst hre.
- UD lower_payout pool: UD4F B60 hre -13, ev +4.8, sr -0.9, rf +11.5 (25/26 -4..-24, 26/27 +44..+100 outlier), R30 all negative (-18..-32); UD2P -3.5..-28 -> REJECT standalone. Leg level: top-3/day ROI 25/26 -0.07 (ev/sr/rf), 26/27 +0.24..+0.28 (n small, multiplier regime 1.34-1.64 in 26/27 vs flat 1.50 in 25/26).
- UD regular pool alone: UD2P hre B60 +11.5 / R30 +12.7 vs sr -0.4/+4.4 (rf +13.3/+14.6); UD4F hre +3.9/+7.1 vs sr +6.8/+15.5. For constant-multiplier lines hre (or rf) is already the right key and sr hurts UD2P; sr is a percentile across ALL line types (it only helps by pricing multipliers), so on mixed boards use the explicit hre x mult key. All the UD edge is in regular lines + the mixed multiplier ordering, none in a standalone higher/lower pool.
- Rank key for higher/lower lines inside the mixed pool: hre*mult (hd_ev). Ties: hre ties in the top-5 of the day: PP regular 97%, UD regular 94%, goblin 35%, UD higher 62%, UD lower 19%, demon 17%.

## VERDICT TABLE (round 3)
| item | verdict | evidence |
|---|---|---|
| Live score_roi != researched score_roi (flags off) | FIX BEFORE TRUSTING LIVE NUMBERS | exact formula match on live days; builder qualification uses fitted ranks |
| Leakage of fitted layers (roi_coef / roi_f_map / roi_score_*) | NO LEAK (high certainty) | 48 date-app cells reproduced to 0.000 with as-of coefs; latest coefs differ 1.5-10.8 pts |
| UD key = hit_rate_est x mult (hd_ev), rank AND sort, B60/A60 pooled rule | ADOPT for UD2 (shadow-to-adopt for UD4) | UD2P +17.3 (10.7/32.5) all cells >0, P .97-1.00; UD4F +13.5 (5.4/33.0) all 6 cells >0 |
| UD4 with score_roi + EB k=100 qualification | SHADOW | UD4F +17.2 (+6.9/+45.3), 25/26 positive at 3 T; not on UD2P/PP |
| top-bin shrink (UD regular points/pra/pts_reb) | SHADOW (adopt after 3 more weeks) | +3..+7 pts at 5/5 cells, DD halves, 26/27 calibration contradicts |
| hard "both seasons >= T" qualification (current builder) | REPLACE by pooled n>=60 + 26/27 veto | worst of 3 rules in every app (UD4F +0.7 vs +3.0/+4.7) |
| mean-score_roi qualification with v veto | REJECT | equals no gate at loose veto, negative at strict |
| PP5 Flex (sr or hd_ev, rank=sort, T.55, x6) | SHADOW only | +8..+16 but 70% losing days, run 20+, CI includes 0 at ns=3; hre alone ~0 |
| PP goblin/demon, UD higher/lower payout as own pools or keys | REJECT | negative in at least one season for every key |

## Caveats
~55 days of 26/27, ROI SE ~10-12 per cell; the 26/27 UD numbers are inflated by a multiplier regime (higher_payout mult 3.0 vs 1.9 in 25/26): trust the 25/26 column as the stable check. The final matrix tests 5 keys x 3 rules x 3 apps: P(>base) values are not multiplicity corrected; cells inside a table are highly correlated (same days). hand_live is emulated on history (floor term approximated by roi - 0.0162 x mult; mean abs diff to stored 0.07 on live days). Sleeper/Fliff/Betr not run.

## Next 5 ideas
1. Flip ROI_SCORE_FIT/ROI_F_FIT live (or run replay_board_roi RR_STORE=prod for today and let the builder read board_roi_v2), then re-snapshot and compare live vs emulated hand_live for 2 weeks.
2. Re-run the UD pool with key hit_rate_est x mult for RS and SK with nested walk-forward over (rule, k, T) so the choice of EB k / T is itself honest.
3. Joint EB shrink across (bucket, rank) neighbours (hierarchical: rank r borrows from r-1/r+1 and from same prop other side) instead of the global rank mean.
4. Replace the multiplier-regime-sensitive 26/27 evaluation: use separate multiplier-normalised value (won x mm / mm_season_mean) to see if the UD 26/27 gain is regime or edge.
5. Tie-break key: test secondary keys (rf, trailing blend, minutes) on the 94-97% tie days of regular lines.


# ROUND 4 (2026-12-22, engine nba/research_rank_r4.py MODE=sweep|nested|tie|norm|flags, imports r3 engine; raw lines nba_research.x_rank_lines tags r4_sweep_UD2/UD4/PP5, r4_ext_*, r4_nested_*, r4_tie, r4_norm, r4_flags)

Protocol = EXACT builder v3.4: K = hit_rate (hit_rate_d, else hre) x MM/1.7857 (UD) or hit_rate (PP) for bucket rank AND fill sort; qualification pooled n>=60, v>=T, veto if 26/27 n>=15 and v2<T (= r3 rule B60) re-qualified every month from PRIOR months only; fill cap 2/player, <=1 shared player, distinct team; deterministic tie-break (-hd, pid) = "det"; "rand" = mean of 3 random tie-break seeds (the expected value; det is one arbitrary draw); 3.5% void Monte Carlo; eval 2025-12-01..2026-12-16 (~178 slip days, 26/27 ~55 d); 3 slips/day; stake 1u/slip in the tables (builder stakes .5). ROI CI per cell ~ +-20 pts; paired differences between neighbouring T/RK cells have P(>0) .1-.9 = NOT distinguishable. Honest estimate of the procedure = nested (table 3).

## HEADLINES
1. Threshold: no T in .535-.56 is provably better; the evidence picks a PLATEAU, not a point. UD2: T .545 RK5 is the centre (25/26 +11.8..+14.6, 26/27 +24.7, DD 30, both seasons positive in det and rand), .54 and .55 are within 2-4 pts, .535 is negative in 25/26, T>=.555 collapses (26/27 -4..-15). The structure agent's .55 is inside the plateau (UD2 .55 RK5 +13.7..+14.0, 25/26 +10, 26/27 +23) but .545 has the lower DD (30 vs 37) and the better 25/26; the nested T-only procedure picks .545 RK5 in 5 of 8 months. UD4 and PP5 keep improving with T up to .56-.57 (fewer days qualify), so there .55-.555 is the lower-regret choice.
2. UD4 is not honestly provable: nested walk-forward over rule x T x RK gives -9..+3 for every selector (mean of all 108 configs +0.1..+4.8, builder base -1.5 over the same days); fixed cells are +11..+19 but monthly results swing -40..+54. UD2 nested +7..+16, PP5 nested +5..+6 (72% losing days).
3. Ties: the 94-97% figure is a DAY-level share on the fitted hre. On the live key K only 8% (UD) / 12% (PP) of bucket-days have a tie inside the top 5 (F-fitted hre: 39% / 65%). No secondary key predicts outcome inside ties (AUC .48-.53, CIs straddle .5) except hd itself (already the builder's 2nd key; AUC .516/.527 UD) and, at equal K, a LOWER multiplier (AUC .46/.43 for mult, .54/.57 for breakeven, CIs exclude .5 in both seasons): K slightly over-rewards multiplier. Pipeline tie-break swings (+-15 pts, sign flips with T and app) are noise.
4. UD multiplier regime: higher_payout mean mult 1.896 (25/26) -> 3.013 (26/27, sd 1.54); lower 1.505->1.531; regular constant 1.786. Normalising 26/27 mults to the 25/26 regime removes ~1/3-1/2 of UD2's 26/27 gain (T.54 RK5 +38.3 -> +24.5; T.55 RK5 +23.0 -> +8.8) and leaves UD4's mostly intact (+33..35 -> +23..41); every normalised cell stays positive in both seasons (UD2 26/27 +6.9..+24.5, UD4 +10.8..+40.9). Top-4-per-bucket legs in 26/27 hit only 48.6% (hd predicted 50.3%): the 26/27 UD edge is multiplier selection, not hit rate. (The flat mm=1 variant is meaningless - it pays lower_payout legs at 1.0 - discard.)
5. Flags: with flags OFF the v3.4 builder is self-consistent (qualifies on hit_rate_d, ranks on live hit_rate_est = layer D; score_roi unused). Turning ROI_F_FIT on changes live hit_rate_est to the F-fitted value while qualification still reads hit_rate_d => the MISMATCH_F case below (worst in 5 of 5 cells). F is not better than D for the builder (D-F: UD2 +7.2/+5.7, UD4 +3.2/+1.0, PP5 +4.7 ROI pts at the base cells; not significant). Recommendation: do NOT turn the flags on for the builder's sake; if they are turned on for other consumers, pin the builder to hit_rate_d.

## 1. Walk-forward T x RK (B60, v35, eval 2025-12-01). Cell = ROI (25/26 | 26/27); lose%/run/DD from the det run at 1u/slip
UD2 (Standard 2-pick x3), rand-mean | det:
| T | RK3 | RK4 | RK5 (lose / run / DD det) |
|---|---|---|---|
| .535 | +14.8 (+0.5/+47.9) \| +11.1 | +14.3 (-0.8/+49.4) \| +11.5 | +15.2 (-1.9/+54.5) \| +12.7 (48% / 7 / 68) |
| .54 | +15.9 (+11.9/+25.0) \| +11.5 | +16.5 (+11.3/+28.4) \| +12.1 | +19.3 (+11.0/+38.3) \| +15.8 (46% / 5 / 45) |
| .545 | +9.6 (+12.6/+2.6) \| +6.7 | +10.0 (+12.6/+3.9) \| +8.5 | +17.7 (+14.6/+25.0) \| +15.7 (45% / 7 / 30) |
| .55 | +9.1 (+11.9/+2.6) \| +9.9 | +9.4 (+11.0/+5.7) \| +7.3 | +14.0 (+10.1/+23.0) \| +13.7 (44% / 5 / 37) |
| .555 | +5.0 (+8.2/-2.7) \| +4.5 | +1.5 (+8.7/-15.0) \| +3.5 | +5.0 (+9.1/-4.4) \| +5.7 (43% / 7 / 40) |
| .56 | +7.1 (+9.8/+0.1) \| +7.1 | +10.7 (+13.3/+3.9) \| +9.5 | +8.0 (+14.6/-8.4) \| +6.8 (47% / 17 / 48) |
UD4 (Flex 4-pick x3), rand | det:
| T | RK3 | RK4 | RK5 (lose / run / DD det) |
|---|---|---|---|
| .535 | +4.3 (-0.8/+17) \| +0.7 | +7.2 (+2.3/+18.8) \| +7.3 | +4.4 (-5.4/+28) \| +1.2 |
| .54 | +9.7 (+8.8/+11.9) \| +5.7 | +13.4 (+10.6/+19.9) \| +12.0 | +14.8 (+7.1/+33.2) \| +12.2 (63% / 8 / 56) |
| .545 | +11.0 (+11.6/+9.4) \| +5.4 | +13.9 (+13.8/+14.4) \| +11.7 (66% / 10 / 54) | +19.6 (+11.5/+39.8) \| +18.8 (61% / 14 / 44) |
| .55 | +7.9 (+11.2/-1.6) \| +14.6 | +8.7 (+9.2/+7.2) \| +10.7 | +17.2 (+10.4/+34.7) \| +17.2 (62% / 7 / 56) |
| .555 | +8.4 (+7.9/+11.9) \| +8.4 | +14.0 (+13.9/+14.5) \| +17.8 (67% / 7 / 24) | +14.2 (+14.2/+14.0) \| +11.4 (66% / 12 / 39) |
| .56 | +17.1 (+11.4/+89) \| +15.4 | +20.4 (+12.4/+110) \| +18.4 | +18.2 (+15.9/+33.8) \| +16.2 (67% / 7 / 23) |
| .565-.58 (ext) | +19..+23, 25/26 +10..+18, DD 17-34, only 136-142 of 178 days qualify; 26/27 +97..+152 = high-multiplier outlier | | |
PP5 (Flex 5-pick x3, regular lines), rand | det:
| T | RK3 | RK4 | RK5 (lose / run / DD det) |
|---|---|---|---|
| .535 | +11.8 (+5.7/+28) \| +4.9 | +9.4 (+2.4/+27.7) \| +6.9 | +3.4 (-4.9/+24.9) \| +3.1 |
| .54 | +15.0 (+10.7/+26.4) \| +5.1 | +15.3 (+12.5/+22.7) \| +5.5 | +6.8 (+0.6/+23.0) \| +2.0 |
| .545 | +14.5 (+10.5/+25.3) \| +12.1 | +14.1 (+16.3/+8.3) \| +14.6 | +9.1 (+11.0/+4.3) \| +9.5 (71% / 15 / 72) |
| .55 | +17.9 (+11.7/+34.6) \| +17.3 | +16.9 (+18.1/+13.7) \| +16.9 (72% / 17 / 53) | +11.9 (+15.0/+3.7) \| +10.4 (72% / 15 / 62) |
| .555 | +12.9 (+2.3/+45) \| +10.8 | +10.3 (+9.7/+12.2) \| +13.3 | +10.1 (+10.8/+8.1) \| +5.6 |
| .56 | +7.3 (+2.4/+24.9) \| +3.3 | +17.3 (+18.0/+14.4) \| +21.8 | +19.0 (+21.8/+11.9) \| +18.6 (70% / 11 / 31) |
| .565 (ext) | +10.6 \| +8.9 | +15.7 (+11.5/+37) \| +18.4 | +19.9 (+19.3/+21.3) \| +16.0 (spd 2.35, 66% / 10 / 30) |
| .57 (ext) | +2.4 \| -16.1 | +6.4 \| +10.3 | +8.0 \| +6.8 |
T-marginal (mean over RK, rand): UD2 .535 +14.7 (25/26 -0.8) / .54 +17.2 / .545 +12.4 / .55 +10.9 / .555 +3.9 / .56 +8.6; UD4 +5.3 / +12.6 / +14.9 / +11.3 / +12.2 / +18.6; PP5 +8.2 / +12.4 / +12.6 / +15.6 / +11.1 / +14.6. RK-marginal: UD2 RK5 +13.2 vs +10.3/+10.4; UD4 RK5/4/3 +14.7/+12.9/+9.7; PP5 RK3/4/5 +13.2/+13.9/+10.1.
Monthly (rand-mean ROI, slips): UD2 T.545/.55 RK5 -20..-18 only in Feb-26; UD4 T.545 RK4 Feb -40, Nov -19; PP5 T.55 RK5 Apr -40, Oct -48.
Shared-player UD2 + UD4 combined (the builder shares one <=1-player rule across both sets), stake .5/.5, slips/day, ROI (25/26 | 26/27), lose, run, DD in units:
| UD2 (T,RK) + UD4 (T,RK) | slips/day | det | rand-mean |
|---|---|---|---|
| .54/5 + .545/4 (v3.4 today) | 5.8 | +12.2 (+6.1/+27.7) 53% 5 d DD 23.8 | +10.8 (+5.0/+25.8) 56% DD 24.0 |
| .545/5 + .545/4 | 5.8 | +11.0 (+5.6/+24.4) 52% DD 21.4 | +9.6 (+5.8/+19.3) DD 19.0 |
| .55/5 + .55/4 (structure's .55) | 5.7 | +6.1 (-0.4/+23.3) 56% DD 48.2 | +7.0 (+1.5/+21.7) DD 45 |
| .545/5 + .555/5 | 5.6 | +13.2 (+9.8/+22.7) 53% run 7 DD 18.8 | +11.6 (+7.1/+24.5) 56% run 6 DD 23.3 |
| .545/5 + .555/4 | 5.4 | +12.6 (+7.7/+29.0) 56% DD 20.3 | +11.1 (+5.4/+29.8) DD 24.9 |
| .54/5 + .555/4 | 5.4 | +13.5 (+7.8/+32.3) DD 25.0 | +12.3 (+5.3/+35.4) |
| .55/5 + .555/4 | 5.4 | +12.4 (+7.7/+28.5) DD 26.4 | +11.2 (+6.2/+28.3) |
| .545/5 + .55/5 | 5.8 | +5.2 (+1.6/+14.4) DD 30.9 | +5.2 (+2.8/+11.3) |
Note UD4 at exactly T .55 is a local dip in RK4/RK3 (+8.7/+7.9) between .545 and .555: another sign that cell-level differences are noise.

## 2. Tie-break study (UD4 pool, PP5 pool; regular lines for PP)
- tie share in the top-5 of a bucket-day: UD hre(F) 38.6% / hd 8.1% / K 7.7%; PP hre(F) 64.5% / hd 12.2%. Days with >=1 tie anywhere: 94-100% (the "94-97%" figure).
- Concordance AUC of a secondary key inside groups of legs with equal F-hre (groups with >=2 legs: UD 7.6k, PP 5.9k) and inside K-bins of .004 (UD 14.9k, PP 11.1k groups); 25/26 | 26/27, bootstrap over days. UD sameF: hd .516 [.500,.531] | .527 [.499,.558]; trail_ew10 .502 | .518; trail 10/30/60 .497 | .502; minutes10 .483 [.471,.497] | .497; line .484 [.471,.498] | .476; fitted score_roi = hd. UD K-bin: hd .523 | .539; breakeven .537 | .570; mult .463 | .430; roi_floor .504 | .543; trail_ew10 .511 | .536; minutes .499 | .478. PP sameF: hd .505 | .518; trail_ew10 .514 | .516; trail10/30/60 .510 | .528; minutes .497 | .500; line .492 | .484. PP K-bin: everything .49-.51 (minutes10 .514 | .506, the only >.5 CI in 25/26).
- Pipeline (B60, base RK, tie-break by key, vs random mean): primary F hre x mm UD4 T.545: +trail_ew10 +14.3, +minutes +4.7, +hd +1.0, -hd -7.9; at T.55: +trail_ew10 +15.0, +minutes +6.3, +hd -2.2; PP5 F hre T.545/.55: +hd +2.7/+6.5, +trail_ew10 -6.4/-0.9, +minutes -5.3/+3.9, -trail -16.7/-15.7. Primary live K: every key within +-4 (UD4 T.545 +trail_ew10 +2.8 / -trail +2.4 = same sign both ways = noise; PP5 -3.8..+2.4). The "+14/+15" for trailing on UD4/F is not reproduced at the live key, not reproduced on PP5 (negative), and its reverse sign is also positive => reject.
- Verdict: keep the builder's order (-K, -hd, pid asc). Because hit_rate_est live = layer D has 3.5-4.7k distinct values, pid only decides ~8-12% of bucket-days and is arbitrary but harmless (rand-vs-det difference of the whole pipeline is +-3-4 pts, same size as T-cell noise). If a secondary key is wanted for symmetry, "lower multiplier first" is the only one with CIs excluding .5 in both seasons, and it is already implied by -hd at equal K.

## 3. Nested walk-forward over rule (B60, A60, R30, EB k=50/100/200) x T (6) x RK (3 UD..5): 108 configs/struct, 2 seeds, NP=4; at each month choose by prior-month ROI or t-stat (k=1 best, k=10 ensemble mean); evaluated on 165 days from ~Mar-2026
| struct | selector space | nested ROI (25/26 | 26/27) | lose / run / DD | mean of ALL configs | builder base cell |
|---|---|---|---|---|---|---|
| UD2 | all rules x T x RK, k=10 roi | +8.9 (+7.0/+11.7) | 53% / 5 / 16 | +8.2 | +22.5 (T.54 RK5) |
| UD2 | B60 only, T x RK, k=10 tstat | +10.7 (+7.2/+14.9) | 52% / 5 / 19 | +10.6 | +22.5 |
| UD2 | B60, RK=5, T only, k=1 | +16.1 (+5.6/+28.6) | 49% / 7 / 21 | +14.1 | +22.5; picks T.545 in 5 of 8 months, .54 in 2 |
| UD2 | all rules, k=1 roi | -5.5 (+5.3/-21.0) | 54% / 11 / 49 | | rules pick EB100 = unstable at k=1 |
| UD4 | all rules x T x RK k=1 / k=10 | -2.0 / -5.0 (25/26 -11.6 / -11.5) | 63-64% / 7 / 27 | +0.1 | -1.5 |
| UD4 | B60 only k=10 roi / tstat | +2.4 / +2.9 (25/26 -8.6 / -7.8, 26/27 +22) | 65-67% / 8 / 26-27 | +4.8 | -1.5 |
| UD4 | B60 RK=4 T only k=1 roi/tstat | -6.2 / +3.1 | 68-71% / 13 / 37-52 | +3.6 | -1.5 |
| PP5 | B60, T x RK k=1 / k=10 | +6.2 (+1.6/+12.7) / +5.3 (-1.1/+15.0) | 67-72% / 10-11 / 26-34 | +6.3 | +0.3 (T.55 RK5) |
| PP5 | all rules k=1 / k=10 | +5.2 / -6.0 | 73-75% / 7-10 | +3.0 | +0.3 |
Rule marginals (mean over RK; full period): B60 >= A60 ~ R30 for UD2 (.54: +19.2/+27.6/+24.1) and UD4 (.545: +15.3/+18.2/+22.8), EB200 is unstable (UD4 T.56 -8.0, PP5 T.56 -8.5, T.555 +26.4), EB50/100 add nothing consistent. Conclusion: keep B60; the selector cannot beat 'average config' on UD4/PP5, so the choice of T for those structures is not an optimisation target - take the plateau centre and treat the ROI as a ~+3..+6 expectation with +-12 SE. (Caveat: nested uses only 8 monthly decisions and the first 3 months are burn-in; the later 60% of days is weaker for UD4 than the full period, which includes the strong Dec-Jan.)

## 4. Multiplier normalisation by season (UD), B60 rand-mean, ROI (25/26 | 26/27)
| cell | raw | normalised to 25/26 regime |
|---|---|---|
| UD2 T.54 RK5 | +19.3 (+11.0/+38.3) | +15.1 (+11.0/+24.5) |
| UD2 T.545 RK4 | +10.0 (+12.6/+3.9) | +10.9 (+12.6/+6.9) |
| UD2 T.55 RK4 | +9.4 (+11.0/+5.7) | +10.1 (+11.0/+8.1) |
| UD2 T.55 RK5 | +14.0 (+10.1/+23.0) | +9.7 (+10.1/+8.8) |
| UD4 T.54 RK5 | +14.8 (+7.1/+33.2) | +17.0 (+7.1/+40.9) |
| UD4 T.545 RK4 | +13.9 (+13.8/+14.4) | +13.0 (+13.8/+10.8) |
| UD4 T.55 RK4 | +8.7 (+9.2/+7.2) | +12.6 (+9.2/+23.4) |
| UD4 T.55 RK5 | +17.2 (+10.4/+34.7) | +13.5 (+10.4/+23.2) |
Mean multiplier by line type (25/26 -> 26/27): higher_payout 1.896 -> 3.013 (sd .109 -> 1.540), lower_payout 1.505 -> 1.531, regular 1.786 -> 1.786. Top-4/bucket-day legs by K: 25/26 hit .5153 (hd .5278), won*mm .5010; 26/27 hit .4862 (hd .5028), won*mm .5008 raw vs .4430 normalised. Reading: 25/26 is the clean season (unchanged by normalising) and is positive in all 8 cells (+7.1..+13.8); the 26/27 gain is partly a regime effect for UD2 (T.55 RK5 +23 -> +9) but never negative once normalised, so qualification 'positive in 2025-26 AND 2026-27' holds under both mult regimes for UD2 T.54-.55 and UD4 T.54-.55.

## 5. Flags (ROI_SCORE_FIT / ROI_F_FIT): read-only analysis; workers untouched
Facts: live board_roi rows from 12-16 have hit_rate_d NULL, hit_rate_est = layer D, score_roi = hand blend; history = replay (hit_rate_d = D, hit_rate_est = F, score_roi fitted). Builder v3.4 keys on hit_rate_est x mm live and on coalesce(hit_rate_d, hit_rate_est) x mm in history = D in both => already consistent with flags OFF.
| scenario (B60, rand-mean) | UD2 T.54 RK5 | UD2 T.55 RK5 | UD4 T.545 RK4 | UD4 T.55 RK4 | PP5 T.55 RK5 |
|---|---|---|---|---|---|
| D x mm (live today, flags OFF) | +19.3 (11.0/38.3) | +14.0 (10.1/23.0) | +13.9 (13.8/14.4) | +8.7 (9.2/7.2) | +11.9 (15.0/3.7) |
| F x mm (flags ON, builder reads hit_rate_est) | +12.1 (9.9/17.1) | +8.3 (13.5/-3.7) | +10.7 (11.3/9.2) | +7.7 (9.9/1.2) | +7.2 (11.1/-3.1) |
| MISMATCH_F (qualify on D cells, rank+sort F: flags ON, builder unchanged) | +4.0 (2.3/7.8) | +7.5 (4.3/14.7) | +5.5 (6.6/2.7) | +4.5 (4.4/4.7) | +8.3 (8.2/8.5) |
| fitted score_roi key (flags ON, builder on sr) | +11.8 | +6.6 | +6.9 | +9.7 | +12.5 |
| hand score key (flags OFF, builder on sr) | +4.2 | +16.2 | +13.9 | +11.3 | +11.2 |
Paired dROI vs D: F P(>0) .21/.29/.40/.47/.35; MISMATCH .05/.22/.20/.33/.33 (CIs +-20): F is never reliably better, the mismatch is the worst or near-worst everywhere. Calibration: logloss F slightly better than D overall (UD 25/26 .68816 vs .68857, 26/27 .62917 vs .62945; PP equal) and at the top bin (UD top-3/bucket-day: D predicts .531/.505, real .515/.487; F predicts .522/.524, real .515/.517) but F carries less ranking spread; D top-4 vs F top-4 leg sets overlap 83% (UD), 100% (PP, hd ~ hre).
Power: the daily D-vs-F P&L difference has sd 3.0-4.4u (UD) -> 2,300-7,000 betting days to see a 5-pt ROI gap at 80% power (PP score keys 330-400 days only because their picks are almost identical). A two-week live ROI comparison therefore CANNOT decide the flags; it can only verify mechanics.
Two-week check design (no worker changes; needs the owner's replay env):
 1. Each day after the live build (P3 + board_roi + final_slips snapshot), run replay_board_roi.mjs with RR_STORE=prod for that game_date (reads production, writes only nba_score.board_roi_v2, as-of coefficients) = what the board would be with both fits ON. Snapshot the live board_roi rows of the same day (built_at) into a side table so later rebuilds cannot overwrite them.
 2. Daily pass/fail checks (14 days, ~700 UD + 700 PP regular legs/day): (a) layer D identity: live hit_rate_est == replay hit_rate_d to 1e-4 for >=99.9% of legs (validates that K = D is the same number live and in history); (b) hand reproduction: mean|stored score_roi - emulated hand| <= 0.1 (was 0.07); (c) bucket top-RK overlap live-vs-replay under D >= 0.99, and F-vs-D overlap within 0.83 +-0.05 (UD) / >=0.97 (PP) as the history says; (d) rebuild the builder on board_roi_v2 using D keys -> slips identical to final_slips rows; using F keys -> report slip/leg differences; (e) grade both slip sets on real results (descriptive only, no decision).
 3. Decision rule: flip the flags only if (a)-(c) hold AND the builder is first pinned to hit_rate_d for BOTH qualification and ranking (so flags cannot change K), or the builder is re-qualified and re-validated on F with a fresh T plateau (history says F gives -2..-7 pts vs D, so there is no reason to). Until then: advice = keep flags OFF for the builder; the research-consistent change is already in v3.4 (D x mm).

## VERDICT TABLE (round 4)
| item | verdict | evidence |
|---|---|---|
| UD2 Standard 2 x3, T .545 RK5, K=hd x mm, B60 | ADOPT | rand +17.7 (+14.6/+25.0), det +15.7 (+11.8/+24.7), lose 45%, run 7, DD 30 (1u); nested T-only +16.1 (+5.6/+28.6); normalised 26/27 still >= +6.9 |
| UD4 Flex 4 x3, T .555 RK5 | SHADOW (low stake) | rand +14.2 (+14.2/+14.0), det +11.4 (+11.6/+10.9), lose 66%, run 12, DD 36-39; nested ~0 (-9..+3) |
| UD2 + UD4 combined (.545/5 + .555/5, stake .5/.5) | adopt as the pair | +13.2 det / +11.6 rand (25/26 +9.8/+7.1, 26/27 +22.7/+24.5), lose 53-56%, run 6-7, DD 19-23u, 5.6 slips/day |
| PP5 Flex 5 x3, T .55 RK4 | SHADOW only | rand/det +16.9 (+18.1/+13.7, +17.7/+14.7), lose 72%, run 14-17, DD 42-53; nested +6 (+1.6/+12.7) |
| T .55 for UD2 + UD4 (structure agent) | within noise; slightly worse | combo .55/5+.55/4 +6.1..+7.0, DD 45-48 vs .545/.555 +11..+13, DD 19-23 |
| T .54 / .545 for UD4 (v3.4 today) | within noise; DD high | UD4 RK4 .545 +11.7..+13.9 but DD 53-54, run 10-24 |
| tie-break secondary keys (trailing, minutes, line, rf, cert) | REJECT | AUC .48-.53, pipeline effects +-15 sign-unstable |
| hard rule B60 vs A60/R30/EB | keep B60 | nested rule choice does not beat B60; EB200 unstable |
| ROI_SCORE_FIT / ROI_F_FIT flags for the builder | NOT ADVISABLE; builder is already consistent with flags off; if turned on pin builder to hit_rate_d | F -2..-7 pts vs D, MISMATCH_F worst, power ~0 for a 2-week ROI check |

## Recommended builder parameters (v3.5)
SETS: UD2 ("underdog","underdog",None, T=.545, RK=5, size 2, ns 3, key K=hit_rate x MM), UD4 (T=.555, RK=5, size 4, ns 3), PP5 (regular only, T=.55, RK=4, size 5, ns 3, key K=hit_rate), SL5/FL5 unchanged shadow (not tested). Rule B60 as coded in qualify() (N1=60, N2=15, veto). Tie-break: sort (-K, -hre, pid). Stakes UD2 .5, UD4 .5 (or .35 while shadow), PP5 .4 shadow. Qualification and ranking must both read hit_rate_d where present (coalesce(hit_rate_d, hit_rate_est)) - on live rows that is hit_rate_est (D) until the flags change.

## Caveats
~55 days of 26/27; per-cell ROI SE +-12-20 so every T/RK difference below ~10 pts is indistinguishable; the 18-cell grids per structure are not multiplicity corrected; nested uses 8 monthly decisions; the 26/27 UD figures contain the higher_payout multiplier regime (3.0 vs 1.9); the combined UD2+UD4 numbers apply the shared <=1 player rule via prior-slip seeding (builder order UD2 then UD4); Sleeper/Fliff/Betr not run; the 3.5% void model is iid.

## Next 5 ideas
1. K = hd x mm^a with a in .5-1 (tie study: at equal K the lower-multiplier leg wins more, AUC .57 on breakeven) - walk-forward in pool.
2. Per-structure T by bucket lower confidence bound (v - z*se) instead of flat T, nested, since T behaviour differs by structure (UD2 peaks .54-.545, UD4/PP5 rise to .56+).
3. Higher-T regime for UD4/PP5 (.565-.58) with a minimum-days guard: only 136-164 of 178 days qualify and the 26/27 outliers are multiplier driven; test with normalised mults and slips/day >= 2.
4. Run the two-week mechanical live-vs-replay check (section 5) and, in parallel, grade the 12-17..12-21 final_slips.
5. UD2 + UD4 + PP5 portfolio stake sizing under the shared rule (bootstrap DD95) now that combined DD in units is known.

---
## Round 5 (rank/trailing agent): common evaluator, plateau, postseason, deflation

Engine: nba/research_rank_r5.py (exact v3.5 logic, independent pools, ud_line_flags dropped after rank slicing, exact 3.5% void by subset enumeration). Cells in nba_research.x_rank_r5_cells (about 4,900 cells; tag per run). Window 2025-12-01..2026-12-16 (178 days with playoff days skipped; 225 days with them). 26/27 = days >= 2026-07-01 (~55 days, outlier-prone). All numbers are in-sample for T/RK choice. Plateau = cell average over T .54-.56 x RK 3-5 (15 cells), ps mode, line types regular+lower_payout (rl) unless stated.

### Findings
1. POSTSEASON: legs without an exact game-log team were silently dropped by earlier engines; a faithful replay (pf) with playoff slips loses 5-9 ROI pts per set (playoff slips -15..-50%). Rule to adopt in builder: skip days in the playoff window (or exclude postseason legs from bucket stats AND fills). ps ~ pa otherwise.
2. PREDICTION FLAGS: dropping prediction/hide legs removes the 26/27 edge of all-line-type sets (UD2 live all 26/27 +20.5 -> +0.1). With rl the effect is small. So: line types rl only. The r4 UD2 .545 RK5 all-lt adopt and the composition UD4 .545 RK4 all-lt are both not robust (plateau: +8.2 with 26/27 -1.4; +2.3 with 26/27 -15.0).
3. KEYS: structure's claim hre > hd*mm is NOT reproduced (det ties are an unlucky draw for hre; with random ties hre:sr rl ~ +15 = live). hre and sr stored values are not live-reproducible (live hit_rate_est = D, live score_roi = unfitted hand). evtr as rank+fill is negative (UD2 -3.8, UD4 -5.3, 0-2 of 12 cells positive). Trailing windows: leg-level slope of v on trailing win is ~0.05-0.4/unit, far below what evtr A=5 implies. Best slip-level trailing (gl_win10_30_60 A5 UD2 +13.3, gl_L10 A5 UD4 +13.9) came out of ~150 variants: exploratory shadow only.
4. NEW FILL KEY (the only robust gain): rav = per-day rank average of a payout-aware key (hand = emulated live score_roi, or K=hd*mm) and shr (bucket prior-month pooled v, from the builder's own qualify()). Leak-free and live-computable. Flat and both-seasons-positive across T .535-.56 and RK 3-5.

### Plateau table (ps, rl unless noted; T .54-.56 x RK 3-5)
| Set | Key (rank:fill) | ROI [90% CI] | 25/26 | 26/27 | Lose% | Run | DD | spd |
|---|---|---|---|---|---|---|---|---|
| UD2 | hd*mm live | +12.4 [0,+29] | +9.1 | +21.9 | 47 | 5 | 31 | 2.8 |
| UD4 | hd*mm live | +11.8 [-5,+31] | +8.4 | +28.1 | 61 | 7 | 33 | 2.5 |
| UD2 | hd:rav_hand_shr | +20.8 [+6,+38] | +18.0 | +28.9 | 44 | 5 | 12 | 2.8 |
| UD4 | hd:rav_hand_shr | +24.9 [+5,+45] | +18.8 | +57.1 | 61 | 7 | 25 | 2.5 |
| UD4 | live:rav_k_shr | +25.0 [+7,+45] | +18.5 | +56.3 | 57 | 7 | 26 | 2.5 |
| UD2 all-lt (r4 cell T.545 RK5 live) | | +8.2 [-7,+27] | +12.3 | -1.4 | 46 | 12 | 39 | 3.0 |
| UD4 all-lt (composition T.545 RK4 live) | | +2.3 [-16,+20] | +7.5 | -15.0 | 61 | 8 | 58 | 2.9 |
| 2Px2+4Fx1 structure B (hre:sr, T.55) | | +10.9 [-8,+30] | +5.0 | +29.5 | 56 | 9 | 23 | 1.45 |
| UD2+UD4 rav_hand (0.3/0.7 stakes) | | +23.5 [+6,+41] | +18.6 | +44.5 | 58 | 7 | 20 | 2.56 |
Other: UD2 live all 5.8 (26/27 -4.0); UD4 live all 7.0 (26/27 +0.1). hre (stored) UD2 +4.3/UD4 +2.1; hd +5.9/+4.8; hremm +11.2/+12.2; hd:hand +10.5/+10.9. T curve for live rl rises to ~.565-.57 then falls at .58+; high-T 26/27 is outliers, centre kept at .55-.56. T.535 negative in 25/26.

### Paired (5-day block bootstrap, 3000 draws; UD2 rav_hand = C)
C - UD2 live rl +8.4 [-1.9,+22.0] P=.92; C - UD4 live +9.1 P=.88; C - r4 cell +12.7 P=.93; C - composition cell +18.5 [+2.9,+33.0] P=.97; C - structure B +9.9 P=.91; C vs UD4 rav_hand -4.0 [-14.7,+7.7] P=.33 (tie); combined vs C -2.7 (tie).
MC drawdown over 100 days (block 7): UD2 rav_hand 0.3u median/p95 4.1/7.0, P(loss) 0.9%; UD4 rav_hand 0.3u 4.4/8.5, P(loss) 2.3%; combined 0.3 3.9/7.2; live-key UD2 5.3/9.8, P(loss) 10%; live UD4 5.4/10.7, P(loss) 16%.

### Multiplicity
About 4,900 cells loaded in this round, but cells are almost one factor (effective N ~1.4 of daily PnL correlation); 80 key x set x line-type families. Reality-check bootstrap over families: null max ROI mean +16.5, p95 +32.0 (single cells: null max +34.8, p95 +56.6 over 1,949 cells; no single cell is significant). Best family (UD4 rav) +25 and UD2 rav +20.8 exceed the null mean but not p95. Deflated estimate: UD2 rav_hand ~ +4 to +10, UD4 ~ +8 to +14. Other fronts ran thousands more configs. Treat +5..+10 as the honest expectation; the owner target of >25-30% ROI is NOT supported by the data.

### Recommendation (builder v3.7 candidate)
- Skip playoff days (2026-04-14..06-30 pattern) or exclude postseason legs from bucket stats and fills.
- Line types: regular + lower_payout only; keep flag drop.
- Rank/qualification key: hd*mm (live K). Fill/sort key: rav_hand_shr (rank-average of hand blend and shr = bucket prior-month v); fallback rav_k_shr.
- T .55, RK 4 (plateau .54-.56, RK 3-5), tie-break (-K,-hre,pid) kept; independent pools; 3 slips/set.
- UD2 x3 primary at 0.3u; UD4 x3 co-primary at 0.3u-0.5u (not 0.7u; P(loss) 2.3% either way, DD scales). UD2 is the lower-variance leg (DD 12, lose 44%). Shadow: structure B (hre:sr, not live-reproducible), trailing gl_win10 variants, evtr (reject).
- Reject: evtr key, all-line-type sets, UD4 .545 RK4 all-lt.

## Pointers to later round entries
- ENTRY6: nba/research/AGENT_RANKING_LOG_ENTRY6.md (rav_hand_shr fill, strict owner rule rejected, playoff handling).
- ENTRY7: nba/research/AGENT_RANKING_LOG_ENTRY7.md (shrunk per-season rule, Kpl3 lower-bound tilt, PP/SL/FL priors).
- ENTRY8: nba/research/AGENT_RANKING_LOG_ENTRY8.md (extended-history replication, per-line bands, derived SL/FL/Betr, new keys; engine nba/research_rank_r8.py; pre-registration AGENT_RANKING_LOG_ENTRY8_PREREG.md).
- ENTRY9: nba/research/AGENT_RANKING_LOG_ENTRY9.md (qualify-on-K rank-by-Kpl3, hier:p x Kpl3 x Over drop, per-family trailing windows, lower-bound fill sorts; engine nba/research_rank_r9.py; pre-registration AGENT_RANKING_LOG_ENTRY9_PREREG.md; shadow spec SPEC_RANK_R9_SHADOW.md).
