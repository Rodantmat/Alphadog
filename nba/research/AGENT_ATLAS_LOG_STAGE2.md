# AGENT_ATLAS_LOG_STAGE2 - band atlas stage 2 (2026-12-23 UTC, Sonnet agent)
Engine: nba/research_atlas2.py (imports the unchanged stage-1 engine nba/research_atlas.py; workflow nba-research-run.yml, one run per APP, NSEEDS=3 placebo seeds).
Tables written (only these): nba_research.x_atlas2_bands, x_atlas2_enrich_null, x_atlas2_depth, x_atlas2_gates, x_atlas2_ud_filter, x_atlas2_strategies, x_atlas2_strat_null. Nothing else touched (no builders, no production tables, no other workflows).
Data: nba_research.legs_graded to 2026-12-16 (so the requested hold-out 12-10..12-21 is only 12-10..12-16 = 3-5 playable days per app: it is reported but statistically empty). Sleeper/Fliff pre-2026-10-20 history and all Betr are PP-regular legs re-priced (derived, not independent); Sleeper/Fliff/Betr payouts unconfirmed.

## 1. Enriched rank x trailing bands (x_atlas2_bands)
Base = stage-1 rankxtrail (5 rank keys hre/mmw/sroi/hp/cal x tr10|gl10 >= .6/.7/.8 x top 3/5/10/20) sliced by 8 features, all computed from strictly earlier games: minutes trend (prior 3 vs prior 10 games: dn <.85, flat, up >1.12), role (prior-10 minutes: bench <20, rot 20-27, start 27-33, star 33+), rest (b2b / 1 day off / 2+), opponent rest (b2b / fresh), opponent pace (opp prior-15 possessions vs league prior mean, side-aware fav/mid/unfav), opponent defence vs the prop's stat (opp prior-15 allowed vs league prior mean, side-aware), line distance (side-signed (prior-10 mean - line)/prior-10 sd: 4 buckets), player volatility (prior-10 cv, tertile edges global per prop = edge-only look-ahead). 3232 band specs per app. ALL positive-both / positive-current / near-breakeven bands are stored (rows with flag != '' only; negative rows dropped for size): PP 59,821 rows, UD 107,680 (A+B), SL 36,800, FL 42,330, BETR 34,371.
Placebo (label shuffle inside cell-day, 3 seeds, trailing + calibration recomputed): share of tested bands (n_s1>=30, n_s2>=10) positive in BOTH seasons, pooled over the 5 apps, version A:
| slice | tested | real both % | placebo both % | lift |
|---|---|---|---|---|
| no feature (stage-1 base) | 17036 | 5.21 | 1.57 | 3.31 |
| opp rest | 22286 | 5.58 | 1.96 | 2.85 |
| line distance | 26172 | 6.24 | 2.52 | 2.48 |
| minutes trend | 24862 | 5.29 | 2.28 | 2.32 |
| rest/b2b | 29462 | 6.12 | 2.66 | 2.30 |
| role | 32319 | 5.56 | 2.51 | 2.22 |
| opp pace | 30673 | 5.58 | 2.54 | 2.20 |
| opp defence | 32413 | 5.62 | 2.64 | 2.13 |
| volatility | 30873 | 5.38 | 2.52 | 2.13 |
Reading: every slice still beats placebo, but NO feature lifts the both-seasons rate above the un-sliced rank x trailing base (3.3x); slicing multiplies the number of tests and the placebo rate rises with it (1.6% -> 2-2.7%). Line distance and rest/b2b give the highest raw real rate (6.1-6.2%) but also the highest placebo; opp-rest is the cleanest lift among slices. Conclusion: the signal stays in rank x trailing form; the extra features are not independent edges, they are mostly re-expressions of the trailing form (line distance ~ gl10). Single-slice 'best' bands (e.g. steals Under + tr10>=.7 + opp_pace=mid on PP/BETR) are best-of-3000 and sit in the fp budget (fp rate per test ~2-2.7%); treat as shadow only.
Robust enriched examples (POS-BOTH, n>=120, shrunk>4%, as-of 26/27 positive; PP bands repeat in SL/FL/BETR as derived): PP steals Under top5 tr10>=.7 pace_mid (n 87/33, +15%/+30%, shr +13%); PP blocks Under top3 gl10>=.6 line slightly easy (122, +19%/+9%); PP threes Over DEMON top3 gl10>=.6 opp fresh (demon is not placeable under the owner's rule); FL steals Under top10 tr10>=.6 minutes up (105, +17%/+42%); SL points Under top5 tr10>=.6 opp pace unfavourable (101, +22%/+38%, native 26/27 sample thin); UD pts_reb Under top5 gl10>=.7 line easy (138/28, +7%/+34%, post -11%); UD reb_ast Under top10 tr10>=.6 low volatility (220/32, +10%/+17%).

## 2. Per-line top depth + candidate shadow gates (x_atlas2_depth, x_atlas2_gates)
x_atlas2_depth: per app x prop x side x line_type x family x rank key x trailing bucket x feature: depth_pos (largest top-k with pooled ROI>0, n>=50), depth_both (largest top-k flagged POS-BOTH), depth_contig (largest k with every smaller top-k ROI >= -2%; stage-1 families only, -1 = n/a for enriched) and the best_k by shrunk ROI with its s1/s2/post/as-of numbers. x_atlas2_gates: best 5 POS-BOTH bands per cell with shrunk ROI>0, n>=60; SHADOW-A = n>=100, as-of 26/27 ROI>0 with >=20 legs, post-Nov-7 ROI>0 (or n_post<10); SHADOW-B = rest.
| app | SHADOW-A gates (cells) | SHADOW-B gates (cells) | rank-only groups with depth_both>0 (avg depth) | rank x trailing groups with depth_both>0 (avg depth) |
|---|---|---|---|---|
| UD | 24 (8) | 55 (16) | 21 of 996 (1.3) | 74 of 1868 (9.2) |
| PP | 24 (11) | 99 (25) | 33 of 1248 (4.9) | 129 of 2039 (10.5) |
| SL | 15 (9) | 64 (18) | 19 of 408 (3.4) | 108 of 975 (11.0) |
| FL | 16 (11) | 88 (22) | 21 of 396 (3.7) | 159 of 1017 (10.4) |
| BETR | 11 (5) | 69 (18) | 10 of 576 (1.5) | 71 of 1017 (10.7) |
Top-depth takeaway: a pure internal rank is only positive in both seasons at depth 1-5 (UD 1.3 on average); once gated by trailing form the both-seasons depth is ~9-11 (up to 20, the deepest tested). Only 4 pure-rank rows reach depth>=12 with n>=200 and both seasons positive, all PP threes Over DEMON (not placeable). Cleanest UD shadow gates: points Over regular top20 sroi gl10>=.8 (n 290, +10.7%/+12.4%, post +34%); points Under regular rank-1 by gl10 (n 209, +6.7%/+19%); reb_ast Under regular top20 cal gl10>=.6 on b2b (n 314, +5.8%/+17.7%). PP: steals Under top5 tr10>=.7 (n 112, +17.5%/+29.9%), blocks Under top3 gl10>=.6. Gates are in-sample selections of best-of-many: use them as shadow filters, not as an edge claim.

## 3. UD placeable filter 2024-26 (x_atlas2_ud_filter; versions A and B in x_atlas2_strategies.ver)
Flag table nba_market.ud_line_flags exists only from 2026-10-20 (63 days). Flags are consistent per (date, player, market, line) (0 mixed rows). A = stage-1 rule (flagged prediction/hidden legs removed only on/after 2026-10-20; earlier legs unverifiable and kept). B = A + documented simulated rule for legs before 2026-10-20: drop every leg whose cell (prop, side, line_type) had a flag rate >= 50% among matched 2026-27 legs (n_matched>=20). 42 of 117 cells are dropped by the rule (every lower_payout/higher_payout cell of the main props plus regular assists, points, rebounds, threes_made Over/Under at 54-81%); survivors are mostly regular pra, pts_reb, pts_ast, reb_ast, steals, stocks. Against the real 2026-27 flags the rule has precision 0.73 (58,493 flagged of 79,650 matched legs in dropped cells) and recall 0.89 (58,493 of 65,483 flagged legs), in-sample by construction; it removes 450,525 of 533,621 (84%) of the legs before 2026-10-20. It is a blunt cell rule: it cannot say which individual line was a Prediction line, so B is a conservative lower bound and A an optimistic upper bound for UD 2024-26.
Effect on the atlas: B tests ~3x fewer bands (1,433 vs 4,841 rankxtrail with n_s1>=30) and the both-seasons lift of the base falls 4.8x -> 1.4x; for UD, A is dominated by regular/lower/higher legs a player could not always place pre-10-20, B is the conservative lower bound. Report both: strategy numbers below for UD are labelled A or B.

## 4. As-of walk-forward strategies built bottom-up (x_atlas2_strategies, x_atlas2_strat_null)
Method: for each test day t (all of 2025-26 and 2026-27; test days = block>=1) every leg is scored by the best shrunk, weighted, strictly-prior ROI among all 3232 bands (rank tops, rank x trailing, rank x trailing x feature) that contain it; a band qualifies for a cell on day t only if prior n>=30, shrunk weighted prior ROI > margin (-0.03 near-breakeven, 0.00, +0.03) and, for 2026-27 days, full 2025-26 ROI in the band > margin. Weights (W_OLD, W_LAST, W_PRE, W_POST): W1 .1/.25/.25/1 (stage-1 weights), W2 .25/.5/.5/1, W3 .05/.1/.1/1, W4 1/1/1/1; prior strength K=20. Legs ordered by that score (sh) or hre*mult (mmw); slips built greedily as in stage 1 (distinct player and team inside a slip, player cap 2/day, <=1 shared player between slips, UD: P2 only for 2 picks + Flex 3-6, no single slips); 1u/slip; structures 2-6 pick Power/Flex, ns 1..30 slips/day; UD line sets RL (regular+lower) and ALL, others regular only. Configs per app: ~1,700-1,900 (Betr 528).
Deflation: placebo = the identical search on label-shuffled results (3 seeds, same weights/margins/sizes/ns), same slips/day bucket, days_s2>=15. null_mean is the no-skill baseline (about -14 to -23% = house edge). defl_roi = roi_dev - (null_best - null_mean) is the expected forward ROI if the whole edge were best-of-N luck (conservative); excess_best = roi_dev - null_best (>0 beats the best placebo config); p_null = share of placebo configs at least as good. dev = all test days before the hold-out; ho = 2026-12-10..12-16.
Evidence filter for the table (applied to avoid 1-3 day flukes, e.g. 6-pick +200% configs on 30 active days): both seasons positive in dev, >=150 active days, >=1000 slips, >=30 dev days in 26/27. Top by defl_roi per slips/day bucket:
| app (ver) | structure | slips/day | dev ROI | 25/26 | 26/27 | post Nov-7 | hold-out 12-10..16 | losing days | longest run | drought (days under peak) | max DD (u) | defl ROI | vs best placebo | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD (A) | W1 m0 mmw RL Flex4 x20 | 17.0 | +5.8% | +5.3 | +9.3 | +15.4 | -14.6% (4d) | 56% | 7 | 108 | 102 | -9.7 | +4.2 | shadow |
| UD (A) | W3 m-.03 mmw RL Power2 x20 | 19.5 | +5.7% | +5.4 | +7.2 | +13.6 | -3.1% (5d) | 47% | 5 | 99 | 88 | -9.9 | +4.1 | shadow |
| UD (A) | W3 m-.03 mmw ALL Flex6 x8 | 7.5 | +27.7% | +28.4 | +24.2 | +47.4 | -52.4% (4d) | 71% | 19 | 119 | 145 | +5.3 | +17.7 | shadow (high variance) |
| UD (A) | W2 m-.03 mmw RL Power2 x5 | 5.0 | +14.9% | +9.5 | +36.5 | +55.5 | +24.0% (5d) | 48% | 7 | 59 | 37 | -29.4 | -18.7 | shadow |
| UD (B) | W4 m-.03 mmw RL Flex6 x8 | 7.3 | +10.6% | +11.7 | +3.5 | +38.3 | -92.9% (4d) | 77% | 18 | 143 | 188 | -16.7 | +1.1 | reject (no B config reaches 12-31/day) |
| PP | W3 m-.03 mmw REG Power5 x8 | 7.6 | +10.5% | +6.5 | +25.0 | +50.0 | -37.5% (4d) | 71% | 13 | 119 | 152 | -23.9 | -1.4 | reject |
| PP | W4 m-.03 REG Flex5 x5 | 5.0 | +0.9% | +0.9 | +0.6 | +8.5 | +50.0% (4d) | 68% | 14 | 152 | 112 | -110.8 | -87.6 | reject |
| SL | W2 m-.03 REG Flex6 x20 | 12.8 | +4.1% | +3.8 | +5.4 | -23.6 | -31.2% (4d) | 71% | 21 | 119 | 216 | -14.2 | +7.3 | reject (post-Nov-7 negative) |
| SL | W2 m-.03 REG Flex6 x8 | 7.9 | +13.9% | +8.3 | +35.9 | -9.1 | -34.9% (4d) | 76% | 21 | 91 | 152 | -26.2 | -5.9 | reject |
| FL | W2 m-.03 REG Flex6 x30 | 12.9 | +19.3% | +1.6 | +81.6 | +76.0 | -25.1% (4d) | 71% | 21 | 84 | 220 | -7.6 | +12.4 | shadow (26/27 native only 40 days, payout unconfirmed) |
| FL | W3 m-.03 REG Flex6 x8 | 7.3 | +33.3% | +0.3 | +152.7 | +174.7 | +30.0% (4d) | 75% | 21 | 94 | 175 | +0.2 | +18.4 | shadow (same caveat; 25/26 is ~0%) |
| BETR | W1 m0 REG Power3 x8 | 7.4 | +6.5% | +8.4 | +0.6 | -4.8 | +20.0% (5d) | 59% | 13 | 90 | 91 | -9.4 | +10.6 | reject (26/27 flat, post negative; derived history) |
No PP config reaches 12-31 slips/day with both seasons positive; no UD version-B config reaches 12-31/day (0 of 268 both-seasons-positive); no Betr config above 12/day is both-seasons-positive (0 of 98); of 1,728-1,920 configs per app only UD-A has both-seasons-positive configs with real evidence at 12-31/day (38 of 412).
Plain reading:
1. 6-30 slips/day is reachable only with UD (2-pick Power or Flex4, ROI about +5-6% dev, post-Nov-7 +14-15%, both seasons positive). It beats the best placebo config by 4 points and is positive in every block, but the selection-bonus-adjusted figure is -10%, and the hold-out (4-5 days) is negative. Verdict: shadow, not adopt.
2. The 25-30% ROI target is not reached by any config with a real sample. The +25-33% rows (UD ALL Flex6 x8, FL Flex6 x8) are 6-pick Flex (about 70-75% losing days, runs of 19-21, drawdowns 145-175u on 1-unit slips) and are the only ones with positive deflated ROI (+5.3 UD, +0.2 FL); both need a larger post-Nov-7 sample and the FL one depends on an unconfirmed payout table and 40 native days.
3. Hold-out 12-10..12-16 is 3-5 days: UD Power2 x5 +24% and FL Flex6 x8 +30% held, most others did not; no conclusion possible from that window and 12-17..12-21 is not yet graded in legs_graded.
4. The dominant fact from stage 1 stands: the bands that pass are rank x trailing form; features add no independent lift (section 1).

## Verdict list
adopt: none.  shadow: UD Power2 x20 / Flex4 x20 (version A, RL); UD ALL Flex6 x8; UD Power2 x5; FL Flex6 x8-x30 (payout unconfirmed); all SHADOW-A gates (x_atlas2_gates).  reject: PP all counts, SL (post-Nov-7 negative), BETR, UD version B at >=6/day.

## Next 5
1. Re-run in ~10 days when 2026-27 has >=80 dev days (current 26/27 dev days ~40) and the hold-out has >=10 days; add 12-17..12-21 once legs_graded is extended.
2. Replace the UD cell flag rule (B) with a leg-level rule using line ladder position (regular vs alt rung) once ud_line_flags has 60+ days with the board rung; re-test A vs B.
3. Test Power2-only UD at 12-20/day with a hard per-day stop and cap on same-game exposure (drawdown 88u).
4. Replace the slip-level payout proxy for SL/FL/BETR once the confirmed tables exist; reprice and re-deflate.
5. Test minutes-trend/rest as filters on top of UD Power2 x20 rather than as band slicers (fewer tests, same signal).
