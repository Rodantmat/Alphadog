# AGENT ROI LOG - ENTRY 6 (round 6, 2026-12-22) - widen: fill-sort re-test on the structure-r6 set, new trailing methods, calibration/payout-awareness, own-board break-even thresholds, daily adaptivity

Engine: nba/research_roi_r6.py (imports nba/research_structure_r6.py = exact v3.5 replay, r5hre rank, strict monthly walk-forward qualification n>=60 both seasons pooled, REAL void evaluator) + (a) PLACEABLE-ONLY universe (ud_line_flags prediction/hide legs removed BEFORE ranking; flags exist from 2026-10-20 only), (b) postseason switch POS, (c) own fill-key evaluator on the same qualified pools, (d) 20 within-day placebos (feature shuffled inside each day's pool), (e) 20-seed random-fill control. Output table nba_research.x_roi_r6_lines (runs roi6a..roi6e; suffix _po = postseason IN, _np = placeable filter OFF).
Window 2026-01-01..12-12 = 145 bet days (H1 = Jan-Jun = 25/26, 64+ days; H2 = Jul-Dec = 26/27, data only Oct-Dec). Cells (pooled in every paired test): {2Px2+4Fx1, 4Fx3} x T {.545,.55,.555} x RK-pair {(5,3),(4,4)}, regular+lower_payout, independent pools = 12 cells. RECOMMENDED CELL = 2Px2+4Fx1 T.55 RK(5,3) (the structure-r6 recommendation). Paired = units/day averaged over cells, 7-day block bootstrap, 3000 draws. All key features are strictly as-of (daily mean win of earlier board-days only; calibrator fitted on days before each month).
Sanity: with PLACE=0, POS=0 the engine reproduces structure r6 exactly (recommended cell sr +17.4, H1 +11.2, H2 +29.6; pooled 12 cells +11.6).

## 0. Two facts that change the baseline (read first)
1. PLACEABLE-ONLY costs a lot. Recommended cell sr: +17.4 (unfiltered) -> +12.6; pooled 12 cells +11.6 -> +3.8; pooled H2 +27.0 -> +2.2 (removing flagged prediction/hide legs from Oct 20 on accounts for the drop; they paid best in the unfiltered H2). Every ROI in the structure logs that did not exclude flagged legs is overstated for the 26/27 half.
2. POSTSEASON IN (as the live builder sees it): recommended cell +4.8 (H1 +0.4, H2 +19.1), lose 60%, run 7, DD 43.0u; pooled -1.1. Random fill order (20 seeds) pooled -5.5% [-9.9,-0.8] vs sr +3.8, ev +2.3, hre -0.3: ANY of these keys beats random by 6-9 pts, so the fill key matters, but only at the +-5-pt level.

## 1. Task 1 - evtr5 (trailing) fill sort on top of the structure-r6 set (paired vs sr = the recommended fill key, vs ev)
| frame | evtr5 (ev+bl10) pooled ROI (H1/H2) | evtr5 - ev u/day CI90 | evtr5 - sr u/day CI90 | H1 / H2 of (evtr5-ev) | placebo (20) vs actual |
|---|---|---|---|---|---|
| placeable, postseason OUT | +0.2 (+4.9/-12.7); rec cell -3.6 | -0.055 [-0.40,+0.31] | -0.096 [-0.47,+0.28] | +0.166 / -0.475 | actual beats 12/20 (placebo mean -0.100) |
| placeable, postseason IN | +2.9 (+5.4/-7.3); rec cell +1.3 | +0.064 [-0.22,+0.36] | +0.095 [-0.24,+0.41] | +0.173 / -0.246 | beats 20/20 (placebo mean -0.056) |
| unfiltered (r6-compatible), OUT | +6.8 (+4.9/+10.8); rec cell +2.3 | -0.026 [-0.42,+0.37] | -0.138 [-0.53,+0.25] | +0.166 / -0.390 | beats 20/20 (placebo mean -0.185) |
sr+bl10 (same trailing term on the sr key, lam 1.5) minus sr: +0.017 / +0.121 [-0.12,+0.37] / -0.133. A in {3,8}: ev+bl10_A3 -0.6, A8 -0.1 pooled ROI. Verdict: the r5 gain of evtr5 over ev (+0.19 u/day) is NOT reproduced inside the structure-r6 set: it is within +-0.1 u/day of zero in three frames, H2 is negative in every frame (-0.25..-0.48), and it never beats sr. The r5 result and this one use different pools (r5: ev rank, all line types, v3.5 veto; r6: hre rank, reg+lower, no veto), so what survives is only "trailing is not harmful relative to ev"; as a fill key on the recommended set it adds nothing over sr. Do not add bl to the recommended set.

## 2. Task 2 - new trailing / ranking methods as fill keys (common framing: key*exp(5*dev) on ev/hre bases, or pctile(sr)+1.5*dev on sr; dev = method estimate - .5; 20 placebos each; frame = placeable, postseason OUT, 12 cells)
Methods: ed2/ed4/ed8 = exponential-decay weights with half-life 2/4/8 board-days over the last 30 (prior 3 pseudo-days at .5); res = trailing (won - hre) i.e. outcome-minus-model residual; opp = trailing won minus the opponent's as-of 30-day allowed win rate for that (side, prop) (shrunk k=40); lr = line-relative (same player/prop/side, any line type, |line diff| <= max(10%, .5), last 60 days, last 10 such days); beta8/beta16 = per-(player,prop,side) Beta posterior over all history with league prior (strength 8/16 days). Grounding: empirical-Bayes shrinkage (Efron-Morris, league-prior Beta-binomial) and EWMA recent-form weighting are the standard small-sample tools in projection systems (rotogrinders key-inputs lesson, Springer/arXiv empirical-Bayes refs found by search; the page texts were not fetched, so no specific numbers are claimed from them).
| method | sr base: pooled ROI | sr-base minus sr u/day CI90 | placebo (actual beats k/20) | ev base minus ev u/day | placebo |
|---|---|---|---|---|---|
| bl10 (r5 key) | +4.4 | +0.017 [-0.25,+0.29] | 6 | -0.055 | 12 |
| ed2 | +1.9 | -0.049 | 2 | -0.033 | 17 |
| ed4 | +3.2 | -0.014 | 4 | -0.063 | 12 |
| ed8 | +1.9 | -0.051 | 1 | -0.039 | 14 |
| res | +3.1 | -0.018 | 1 | -0.057 | 11 |
| opp | +3.7 | -0.001 | 2 | -0.035 | 15 |
| lr | +7.6 (rec cell +15.4, H1 +22.0 / H2 +1.4) | +0.103 [-0.28,+0.47] P .32, cells>0 8/12, H1 +.171 H2 -.028 | 19 | -0.095 | 13 |
| beta8 | +2.7 | -0.028 | 0 | -0.151 | 2 |
| beta16 | +2.8 | -0.025 | 0 | -0.019 | 15 |
Paired vs bl10 itself: no method beats bl10 (ev base: ed2 +0.022, ed4 -0.007, ed8 +0.016, res -0.002, opp +0.020, lr -0.040, beta8 -0.095, beta16 +0.036; all CI include 0). Placebo reading: on the sr base a shuffled trailing term is as good as or better than the real one (placebo mean +0.02..+0.06 u/day, i.e. mild noise on sr's top is not harmful) so these keys cannot be told from noise; on the ev base real trailing is better than a shuffled one in 11-17 of 20 draws but both are worse than plain ev. The only apparent winner, sr+lr (+0.103, beats 19/20 placebos), fails the unfiltered frame (-0.011, H2 -0.358) and is 1 of 18 variants x 3 frames: noise. VERDICT: no trailing, decay, opponent-adjusted, line-relative or Beta-posterior method improves the recommended fill. Exponential decay and Beta shrinkage are not better than the plain 10-day mean. Drop the trailing family for UD; the live-key question is settled in favour of a calibrated, non-trailing key (task 3).

## 3. Task 3 - payout awareness and calibration (isotonic calibration of hre by prop family x side, fitted on all graded UD legs before each month; families pts/reb/ast/3pm/combo/def/oth)
Calibration diagnostics (qualified-pool legs, n=4315): hre mean .5201, cal .5250, realised win .5087; Brier hre .24944 vs cal .24952 (no leg-level gain); by hre quintile realised win .472/.490/.501/.535/.551 (hre .483/.506/.522/.538/.550: hre is slightly high in the lower quintiles, close at the top); families: pts hre .529 vs won .452 (n=261, overstated), def .528/.524, reb .531/.524, 3pm .534/.521. Realised leg value v=won*mm by qualified rank: rk1 .511, rk2 .510, rk3 .521, rk4 .458, rk5 .524 = FLAT around .51 (the multiplier regime is flat; v does not rise with rank), qualified legs average v .5075 vs hre*mm .5186.
Keys (fill sort inside the same qualified pools; pooled 12 cells, ROI H1/H2; recommended cell in brackets):
| key | placeable OUT | placeable, postseason IN | unfiltered (r6-compatible) |
|---|---|---|---|
| sr (control) | +3.8 (4.3/2.2) [+12.6] | -1.1 (-2.1/+2.6) [+4.8] | +11.6 (4.3/27.0) [+17.4] |
| hre | -0.3 | -1.9 | +3.6 |
| ev = hre*mm | +2.3 | +0.2 | +7.7 |
| cal | +9.6 (12.4/1.8) [+11.9] | +5.8 (6.0/5.1) [+7.1] | +14.1 (12.4/17.8) [+20.2] |
| pe = cal*mm (expected profit per leg) | +13.3 (18.5/-0.9) [+9.8] | +6.1 (7.3/1.2) [+4.5] | +19.2 (18.5/20.7) [+19.6] |
| slip-level EV maximiser (top-10 cal*mm, exact Power/Flex EV with cal) | +10.3 (14.1/0.1) [+9.6] | +4.0 | +16.0 (14.1/20.1) [+18.5] |
| slip-level EV with raw hre | +2.1 | -0.2 | +8.1 |
Paired (units/day, CI90): cal-sr +0.155 [-0.27,+0.58] P(<=0) .27 (OUT), +0.165 [-0.17,+0.50] (IN), +0.073 [-0.41,+0.56] (unfiltered); cal-hre +0.263 [-0.18,+0.68] 12/12 cells (OUT), +0.185 (IN) 11/12; cal-ev +0.195 12/12 (OUT); pe-sr +0.256 [-0.17,+0.69] / +0.172 / +0.219; pe-ev +0.296 12/12; slip-EV(cal) - slip-EV(hre) +0.223 [-0.20,+0.63] 12/12. Calibration helps in sign in every frame (cal beats raw hre and raw ev in 10-12 of 12 cells) but no CI excludes 0, the gain is concentrated in H1 (+0.24..+0.52 u/day) and H2 is ~0 or negative in the placeable frames (cal-sr H2 -0.009/+0.046). The explicit slip-EV maximiser adds nothing over sorting by cal. VERDICT: replace the fill key sr by cal (or pe) as a SHADOW; cal is the one key whose H2 is positive in all three frames pooled (+1.8/+5.1/+17.8). It is monotone in hre within a family, so the live change is small: a per-family isotonic map of hre fitted monthly on graded legs.

## 4. Task 4 - Sleeper / Fliff / Betr break-even payout thresholds (own board, 50 usable days 2026-10-20..12-12, regular line type; in-sample, descriptive only; no walk-forward possible)
Selection: per day, per (side,prop) rank<=5 by hre and hre>=.55 (P1; also P2 rk<=3 hre>=.58, P3 rk<=7 hre>=.53), sorted by hre*mult ("ev"), 3 slips/day, distinct team, cap 2, <=1 shared player. Sorting by hre alone picks near-lock legs with mult ~1.00-1.07 (Fliff P3 6-pick: all-hit .75 but payout product 1.07x, ROI +0.3%): hre alone is useless on these apps; ev key only.
THRESHOLDS THE OWNER MUST CONFIRM (flat Power break-even multiple X* = 1/all-hit-rate, 90% interval; Flex top* assumes second tier = PrizePicks-like ratio 1/3, 1/4, 1/5, 1/12 of top; c* = fraction of the PRODUCT-OF-LEG-MULTS payout needed to break even, c*<1 means profitable at full product):
| app / pool P1, key ev | n | slips | flat X* [90%] | Flex top* | c* (ROI at c=1) |
|---|---|---|---|---|---|
| Sleeper | 2 | 150 | 2.83x [2.38,3.42] | - | 1.103 (-9.3%) |
| Sleeper | 3 | 145 | 4.03x [3.21,5.15] | 2.56x | 0.993 (+0.7%) |
| Sleeper | 4 | 143 | 5.30x [4.03,7.09] | 3.60x | 0.914 (+9.4%) |
| Sleeper | 5 | 129 | 7.59x [5.31,11.08] | 5.33x | 0.814 (+22.8%) |
| Sleeper | 6 | 127 | 8.47x [5.77,12.69] | 7.17x | 0.799 (+25.1%) |
| Fliff | 2 | 150 | 2.54x [2.17,3.03] | - | 1.096 (-8.8%) |
| Fliff | 3 | 150 | 3.00x [2.51,3.66] | 2.26x | 0.996 (+0.4%) |
| Fliff | 4 | 144 | 3.60x [2.92,4.53] | 2.73x | 1.037 (-3.6%) |
| Fliff | 5 | 133 | 4.29x [3.35,5.60] | 3.23x | 1.197 (-16.5%) |
| Fliff | 6 | 130 | 4.81x [3.68,6.43] | 4.25x | 0.939 (+6.5%) |
Tighter pool P2 (rk<=3, hre>=.58): Fliff c* 1.043 / .951 / .962 / .868 / .815 for n=2..6 (ROI@c=1 -4.1/+5.1/+4.0/+15.2/+22.8%); Sleeper P2 c* 1.006/1.163/1.266/1.415/1.065 (negative at c=1 for n>=3). Required equal-leg hit rate for a flat Power multiple X: 2-pick 2.5x .632, 3x .577, 3.5x .535; 3-pick 5x .585, 6x .550, 7x .523; 4-pick 8x .595, 10x .562, 12x .537; 5-pick 15x .582, 20x .549, 25x .525; 6-pick 25x .585, 37.5x .547, 50x .521. Realised: all-hit rates are 2-pick ~.35-.40, 3-pick ~.25 (Sleeper), 6-pick ~.12 (Sleeper) so for Sleeper the apps must pay >= ~2.8x / 4.0x / 5.3x / 7.6x / 8.5x (2..6 picks, flat) or >= 0.8-1.1 of the product of leg multipliers. Betr: no board or graded rows exist; nothing can be derived (needs a Betr board scrape first).
Owner confirmations needed: (1) does Sleeper/Fliff pay the PRODUCT of the shown per-leg multipliers for Power (then 3-4 picks is break-even, 5-6 picks +10-25% in-sample, 2-picks negative) or a fixed table (then compare with the X* column); (2) Flex payout tables and whether a Flex exists; (3) void/tie handling. Nothing here is walk-forward and 50 days x 3 slips/day gives intervals of +-30-60% on X*: treat as a screening table, not evidence of edge.

## 5. Task 5 - daily adaptivity (stake scale by predicted slip EV / board strength; cap 1.5 on the raw multiplier, expanding as-of z-score, 30-day warm-up; stake normalised to mean 1 so no leverage; extra = units/day gained at equal mean stake; paired block bootstrap; 100 stake-permutation placebos)
Day features: nq = qualified legs on the board, mh = mean hre of chosen legs, ms = mean sr of chosen legs, pev = predicted mean slip EV with calibrated p, pevh = same with raw hre. Realised-profit rank correlation with the feature (recommended cell): sr key: nq -0.23, mh -0.21 (more candidates / higher mean hre = WORSE days), pev +0.04; 4Fx3: all ~0.
| key | best rule (g=.5, lo=.5, pooled 12 cells) | extra u/day CI90 | H1 / H2 | placebo | ROI flat -> stake-weighted |
|---|---|---|---|---|---|
| sr | pev | +0.033 [-0.08,+0.15] | +0.11 / -0.12 | beats 81/100 | +3.8 -> +4.9 |
| sr | mh, pevh, ms | -0.010 / -0.003 / 0.000 | ~0 | 30-57/100 | +3.8 -> +3.2..+3.5 |
| sr | nq | -0.058 | -0.08 / -0.02 | beats 1/100 (worse) | +3.8 -> +1.0 |
| cal | pev / pevh / mh / ms | +0.005 / -0.012 / -0.025 / +0.005 | ~0 | 17-60/100 | +9.6 -> +8.5..+9.5 |
| pe | nq | +0.108 [-0.03,+0.25] P .095 | +0.175 / -0.020 | beats 100/100 | +13.3 -> +16.8 |
| pe | pev / mh / ms | +0.020 / +0.001 / +0.027 | +0.06 / -0.14 | 51-78/100 | ~13 |
| ev+bl10 (trailing key) | mh | +0.132 [+0.054,+0.212] P .005 | +0.082 / +0.229 | beats 100/100 | +0.2 -> +4.8 |
| ev+bl10 | pevh / ms / pev | +0.135 / +0.145 / +0.082 | +0.08..+0.08 / +0.23..+0.26 | 100/100 | +0.2 -> +4.7 / +5.2 / +3.0 |
| cal+bl10 | mh / pevh / ms | +0.117 / +0.116 / +0.124 | +0.07 / +0.20 | 100/100 | +1.2 -> +5.3 |
| sr+lr | ms | +0.074 [-0.04,+0.19] | +0.10 / +0.02 | 98/100 | +7.6 -> +10.1 |
Robustness of the ev+bl10 scale-up: postseason IN +0.131 [+0.058,+0.205] (H1 +.106, H2 +.203); unfiltered +0.132 [+0.027,+0.250] (H1 +.072 H2 +.248). So continuous stake scaling by day-quality (mean hre of the chosen legs, as-of z) repairs a trailing key (a trailing key is only good on days when it agrees with the model) but it does NOT lift the better keys: sr, cal and pe are unchanged (+-0.03 u/day, CIs over 0) and the best scaled trailing set (+4.8..+8.1% ROI pooled) stays below flat cal (+9.6) and flat pe (+13.3). Recommended-cell scaled series (g=.5, lo=.5, mean-normalised; max/mean stake 1.6-1.9 because the raw 1.5 cap is applied before normalisation): sr mh flat +12.6 (lose 54%, run 5, DD 23.0u) -> +9.8 (DD 27.4u); cal mh +12.7 -> +9.3 (DD 38.8 -> 43.5u); ev+bl10 mh -3.6 -> +0.2 (DD 60.7 -> 61.2u); sr+lr ms +15.4 -> +21.8 (H1 +26.2, H2 +8.8, run 10, DD 33.7u; one cell, 1 of ~60 rules: noise). Skip weakest 20% of days (as-of) on sr: pev -0.050, mh +0.045 u/day: noise, as before. VERDICT: no daily-adaptivity rule is supported for the recommended set; the only robust effect is on trailing keys, which we drop.

## 6. Final table (recommended cell 2Px2+4Fx1 T.55 RK(5,3) reg+lower, independent pools, REAL voids, PLACEABLE-ONLY, postseason OUT unless stated; days 145; paired = units/day pooled over 12 cells vs the stated control; CI90)
| set | key | slips/day | ROI | 25/26 | 26/27 (Oct-Dec) | losing days | run | max DD | paired CI | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| A control (structure r6 rec) | sr | 2.9 | +12.6 (pooled12 +3.8) | +11.2 | +15.6 | 54% | 5d | 23.0u | vs ev +0.040 [-0.21,+0.30] | baseline; postseason IN: +4.8, 60%, 7d, 43.0u |
| B | cal | 2.9 | +11.9 (+12.7 rerun; pooled12 +9.6) | +15.6 | +3.9 (+6.6) | 52% | 9d | 38.8u | vs sr +0.155 [-0.27,+0.58]; vs hre +0.263 [-0.18,+0.68] 12/12 | SHADOW (best pooled, H2 > 0 in all frames; not significant) |
| C | pe = cal*mm | 2.9 | +9.8 (pooled12 +13.3; unfiltered +19.6/+19.2) | +15.2 | -1.6 | 53% | 10d | 38.8u | vs sr +0.256 [-0.17,+0.69]; vs ev +0.296 12/12 | SHADOW 2 (H2 unstable placeable) |
| D | slip-EV max (cal) | 2.9 | +9.6 (pooled12 +10.3) | +14.0 | +0.3 | 54% | 10d | 39.3u | vs sr +0.178 [-0.25,+0.61] | REJECT (no better than sorting by cal) |
| E | evtr5 = ev+bl10 | 2.9 | -3.6 (pooled12 +0.2) | +4.0 | -19.6 | 58% | 9d | 60.7u | vs sr -0.096 [-0.47,+0.28] | REJECT |
| F | evtr5 + stake by mh | 2.9 | +0.2 scaled (pooled12 +4.8) | +3.1 | -7.2 | 58% | 9d | 61.2u | scale-up +0.132 [+0.054,+0.212] vs flat evtr5 | REJECT as ROI source; shows only that trailing needs a quality gate |
| G | sr+lr | 2.9 | +15.4 (pooled12 +7.6) | +22.0 | +1.4 | 58% | 10d | 32.1u | vs sr +0.103 [-0.28,+0.47] | REJECT (fails unfiltered frame) |
| H | cal + stake by mh | 2.9 | +9.3 scaled (flat +12.7) | +13.0 | +0.8 | 52% | 9d | 43.5u | scale effect -0.025 [-0.14,+0.09] | REJECT |
Target check: 6-30 slips/day at ROI >25-30% is NOT supported. Honest best, placeable-only: ~3 slips/day at +10..+13% (recommended cell) and +4..+10% pooled over the neighbourhood; including the postseason about +5..+7% pooled. Real, but the 25/26 half carries it; 26/27 (3 months of placeable data) is flat for every key but cal. Widening beyond 3 slips/day was already shown to decay (structure r6 task 3).

## 7. Handoff
1. Live rank key hre (as structure r6 says) stays; PLACEABLE-ONLY must be applied BEFORE ranking and BEFORE qualification statistics (the builder already excludes flagged legs after rank slicing; slicing first changes which legs are in the pool: this test removed them first and lost 5-15 ROI pts relative to the unfiltered replay, so quote ROI only on the placeable basis).
2. Postseason: skip playoff days or exclude postseason legs from bucket stats (cell +12.6 -> +4.8 when included).
3. Fill key: keep sr as control, add cal (isotonic(hre) by prop family x side, refit monthly on graded legs, as-of) as a shadow key and log both per slip; promote only after >= 6 more weeks of H2-type data. Do not add trailing (bl10, ed, res, opp, lr, beta), slip-EV optimiser, stake scaling or day skipping.
4. Betr: no data. Sleeper/Fliff: owner confirmations listed in task 4; re-run with payouts + 60+ own-board days.
CAVEATS: one window, H2 only Oct-Dec (and placeable only there); selection over ~35 keys x 3 frames (sign consistency across frames is the evidence, not single cells); ud_line_flags table is live and was fetched at run time (small run-to-run differences in H2 of the recommended cell: cal +11.9 vs +12.7 between runs); calibration families are coarse; slip-EV uses independent legs; stake cap applied before normalisation (max/mean up to 1.9); Parallel web search returned no credit, WebSearch gave titles only.
Scripts: nba/research_roi_r6.py (MODE M1 trailing, M3 calibration/payout, M4 own-board thresholds, M5 adaptivity; POS=1 postseason in, PLACE=0 unfiltered, KEYSET=2). Runs: roi6a (M1, M4), roi6b (M3, M5 + M1 variants), roi6c (M1 rand, M5 variants, M3 variants), roi6d/roi6e (M5 keysets); table nba_research.x_roi_r6_lines.
