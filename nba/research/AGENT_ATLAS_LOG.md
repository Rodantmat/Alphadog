# AGENT_ATLAS_LOG (phase-1 band atlas + phase-2 bottom-up composition) - 2026-12-22
Engine: nba/research_atlas.py (workflow nba-research-run.yml, env APP/PERM/STAGE). Tables written: nba_research.x_atlas_bands, x_atlas_summary, x_atlas_strategies, x_atlas_capacity, x_atlas_null (nothing else touched; v3.7 builder untouched).
Source: nba_research.legs_graded to 2026-12-16 (real legs; voids are absent from the table, so void-aware = voided legs never counted). Playoff/play-in skipped by date window (2025-04-14..09-30, 2026-04-13..09-30). Betr has NO rows in legs_graded: Betr = derived from PP regular legs priced at sqrt(3) per leg (2-pick power 3x). Sleeper/Fliff: native 2026-27 + PP-regular legs for earlier seasons priced at 1.788 (derived, flagged src).
UD placeable filter: nba_market.ud_line_flags only exists from 2026-10-20, so Prediction/hidden legs are removed in 2026-27 only; 2024-26 legs cannot be verified (stated, not hidden).
## Atlas structure
Cells = app x prop x side x line_type (UD regular/higher/lower, PP regular/goblin/demon, SL/FL regular). Rank within day x cell. Bands per cell:
 - family rank: 12 keys (hre, hp, score_certified, hit_rate_d, roi, roi_floor, score_roi, mm-weighted hre*mult, edge hre-be, calibrated hre (walk-forward bins), cal*mult, hp*mult) x 13 cumulative tops (1,2,3,4,5,6,8,10,12,15,20,30,50) + 11 exclusive slices (r1..r5, 6-8, 9-12, 13-20, 21-35, 36-60, 61-120)
 - trailrank: rank by trailing metric (tr3/5/10/20 = prior on-board leg hit rate of player-prop-side; trsw = same, season-weighted 1/.25/.25/.1; gl3/5/10/20 = share of previous N games that clear THIS line) x same tops/slices
 - trailthr: trailing >= .5/.6/.7/.8/.9/1.0 and < .5/.4 (pure hit-rate trailing, no internal number)
 - rankxtrail: top 3/5/10/20 of hre/mmw/sroi/hp/cal x (tr10 or gl10) >= .6/.8
Per band: n, hit rate, break-even (mean 1/mult), leg ROI = mean(won*mult)-1 for s0/s1/pre(W_PRE)/post(W_POST)/s2, pooled, season-weighted roi_w, shrunk ROI (K=40 toward the cell), 95% half-width, as-of walk-forward (wf_n/wf_roi: band-cell kept on day t only if prior ROI>0, n>=30, and for 2026-27 days also 2025-26 ROI>0), flag.
Flags: POSITIVE-BOTH-SEASONS / POSITIVE-CURRENT / NEAR-BREAKEVEN (pooled ROI within 1 CI half-width below 0). Nothing discarded for multiplicity: all kept and flagged; false-positive count per prop line = tests x empirical null rate (label-shuffle within cell-day, 1 seed, trailing and calibration recomputed on shuffled labels).
## Stage 1 results (UD, PP)
Bands with n_s1>=30 & n_s2>=10, POSITIVE-BOTH rate REAL vs SHUFFLED NULL (same filter):
| app | family | tested | real both % | null both % |
|---|---|---|---|---|
| UD | rank | 13067 | 0.74 | 0.66 |
| UD | rankxtrail | 2880 | 2.29 | 0.33 |
| UD | trailrank | 9755 | 0.78 | 0.48 |
| UD | trailthr | 2809 | 0.28 | 0.98 |
| PP | rank | 11220 | 1.80 | 4.59 |
| PP | rankxtrail | 2409 | 5.69 | 1.9 |
| PP | trailrank | 8367 | 0.72 | 0.61 |
| PP | trailthr | 2395 | 0.63 | 0.76 |
Plain reading: pure internal-rank bands (hre/hp/score/roi/...) are NOT above chance in the both-seasons test, in either app. The only family above its null is rank x trailing-form (gl10/tr10 >= .8 on top of a rank), 2.3% vs 0.3% UD and 5.7% vs 1.9% PP: that is the one place the kept bands carry signal beyond noise. Everything (positive, current-positive, near-BE) is stored in x_atlas_bands; counts: UD both 247 / current 5522 / near 11074 bands; PP both 414 / current 6134 / near 14214 (of ~48-55k band-cell rows).
Robust kept bands (POS-BOTH, n>=100, shrunk>0, as-of 2026-27 positive) - examples: UD pts_reb Over higher_payout tr10>=.7 (n 65/54, ROI +5%/+59%, shrunk +17%); UD points Under regular rank-1 by gl10 (hr .60/.67, ROI +6.7%/+19%); UD points Over regular top10-20 by hp/sroi/hre with gl10>=.8 (n 263/27, ROI +10.7%/+12.4%); PP steals Under regular top10 with tr10>=.8 (n 108/44, +10.8%/+13.6%); PP turnovers Over regular top10 with gl10>=.8 (n 74/38, +1.4%/+22%, weak 25/26); PP rebounds Over demon rank 2-3 (n 163/48, positive both but 24-31% hit rate = high variance). Per prop line summary in x_atlas_summary (top depth per key, best key, best trailing, kept counts, fp_expected).
## Stage 1 composition (as-of qualification = the bottom-up kept bands; IS = in-sample both-seasons rule for comparison)
Slips built greedily, distinct player+team inside a slip, player cap 2/day, <=1 shared player between slips, 1u/slip. 1456 UD and 560 PP strategies evaluated (8 keys x 3 variants x line sets x sizes 2-6 x NS). Best-of-N warning: IS rows are overfit by construction.
UD, as-of (walk-forward, both seasons positive, deduped), 206 test days:
| slips/day | key | struct | ROI all | 25/26 | 26/27 | post Nov-7 | losing days | longest losing run | max DD u |
|---|---|---|---|---|---|---|---|---|---|
| 2.0 | sroi RL | P2 x2 | +11.3% | +14.0 | 0.0 | -10.5 | 48% | 10 | 26 |
| 2.0 | mmw RL | P2 x2 | +5.1% | +3.1 | +16.0 | +43.5 | 49% | 6 | 35 |
| 2.9 | sroi ALL | P2 x3 | +9.4% | +11.1 | +1.8 | -16.9 | 57% | 10 | 31 |
| 2.9 | sroi ALL | F4 x3 | +5.9% | +5.6 | +8.0 | -20.0 | 62% | 6 | 32 |
| 10.9 | sroi RL | P2 x12 | +6.4% | +6.4 | +6.8 | -25.2 | 50% | 10 | 50 |
| 17.4 | sroi ALL | P2 x20 | +1.6% | +1.7 | +1.4 | -25.8 | 54% | 10 | 63 |
PP as-of: NO as-of strategy was positive in both seasons (best IS rows only: tr10 P4 x1 1.0/day +26% IS, 25/26 +31 vs 26/27 +7; sroi P3 x8 4.0/day +3.6% IS).
## Capacity (6-30 slips/day), stage 1 verdict
UD: 6-30 slips/day is reachable only as 2-pick Power at ROI about +1% to +6% on the as-of rule, and both seasons positive but post-Nov-7 negative (-25%): not a deployable edge. PP: nothing both-seasons-positive as-of at any count. The kept bands themselves (rank x trailing form) are the lead; they are thin per day (tens of legs per season per cell).
Next: derived apps (Sleeper/Fliff/Betr, running), then enrich rankxtrail bands (more trailing thresholds, minutes/role/rest signals) before another composition pass.

## Stage 2 (2026-12-22, continuation agent): derived apps + deflation/placebo, no restart
Tables complete for all 5 apps: x_atlas_bands (PP 55452, UD 47651, SL 20108, FL 19615, BETR 24850 rows), x_atlas_strategies (UD 1456, PP 560, FL 568, SL 456, BETR 72), x_atlas_summary 302, x_atlas_null 20. Derived history (Sleeper/Fliff pre-2026-27 and all Betr) is PP-regular legs re-priced, so those bands are the PP bands repriced, NOT independent evidence; Betr/Sleeper/Fliff payouts unconfirmed.
Real vs label-shuffle null, % of bands (n_s1>=30, n_s2>=10) positive in BOTH seasons:
| app | rank real/null | rank x trail real/null | trailrank real/null | trailthr real/null |
|---|---|---|---|---|
| UD | 0.74/0.66 | 2.29/0.33 | 0.78/0.48 | 0.28/0.98 |
| PP | 1.80/4.59 | 5.69/1.89 | 0.72/0.61 | 0.63/0.76 |
| SL | 1.56/0.98 | 6.23/1.75 | 0.93/0.33 | 0.43/0.58 |
| FL | 2.07/1.39 | 8.62/2.19 | 1.46/0.91 | 0.72/1.01 |
| BETR | 0.74/0.56 | 3.49/1.08 | 0.20/0.14 | 0.20/0.13 |
Deflation reading: only rank x trailing-form (gl10/tr10 on top of a rank) beats placebo in every app (3-7x null). Pure rank, pure trailing threshold: indistinguishable from chance (PP rank is BELOW null). Robust kept bands (POS-BOTH, n>=100, shrunk>0): PP 341 (124 as-of positive), UD 150 (146), FL 279 (112), SL 190 (61), BETR 86 (29); SL/FL/BETR inherit PP legs so count once, not three times.
Best as-of (walk-forward) strategies per app (ASOF0 rule; positive both seasons required):
| app | struct | slips/day | ROI | 25/26 | 26/27 | post Nov-7 | losing days | longest run | max DD u | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD | sroi P2 x2 | 2.0 | +12.3% | +15.2 | 0.0 | -10.5 | 49% | 10 | 26 | shadow, 26/27 flat |
| UD | sroi P2 x12 | 10.9 | +6.4% | +6.4 | +6.8 | -25.2 | 50% | 10 | 50 | reject (post-Nov negative) |
| UD | mmw P2 x3 | 3.0 | +4.1% | +2.7 | +12.1 | +42.5 | 56% | 9 | 51 | shadow |
| UD | sroi F4 x3 | 2.9 | +5.9% | +5.6 | +8.0 | -20.0 | 62% | 6 | 32 | shadow |
| PP | tr10 P5 x1 | 1.0 | +16.8% | +30.8 | -33.3 | +5.3 | 94% | 31 | 31 | reject (26/27 negative) |
| SL | mmw P2 x1 | 1.0 | +8.0% | +4.9 | +47.7 | +47.7 | 66% | 12 | 25 | shadow, proxy payout |
| SL | gl10 F4 x1 | 1.0 | +5.3% | +6.3 | -100 (tiny n) | - | 59% | 7 | 16 | reject |
| FL | gl10 F4 x1 | 1.0 | +4.6% | +6.3 | -1.6 | -53.5 | 58% | 7 | 16 | reject |
| BETR | tr10 P3 x1 | 1.0 | +2.3% | +2.3 | none | +83 tiny | 83% | 18 | 27 | reject (no 26/27 sample) |
In-sample (IS0, overfit by construction, for reference only): FL hp F6 +24%, SL gl10 P3 +28%, UD gl10 F4 +48% (74 days), PP tr10 P4 +26%; none survives the as-of rule.
Capacity 6-30 slips/day: only UD reaches it (2-pick Power, as-of ROI +1% to +6.4%, post-Nov-7 -22 to -26%); no app reaches the >25-30% ROI target at 6-30/day. Honest verdict: no deployable 6-30/day strategy; bands remain a lead (rank x trailing form) for composition tests, not a strategy.
Next 5: (1) enrich rankxtrail with minutes/role/rest/opp-pace trailing; (2) per-cell top-depth tables from x_atlas_summary into the builder as shadow gates; (3) re-run as-of with 26/27-only warm-up as data grows (post-Nov-7 sample is thin); (4) confirm Sleeper/Fliff/Betr payout tables then reprice; (5) UD placeable filter for 24-26 once line flags can be backfilled.
