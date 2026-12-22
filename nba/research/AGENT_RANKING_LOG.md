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
