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
