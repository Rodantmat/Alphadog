# AGENT GAP EXEC LOG (gap-audit executor, Sonnet 5.5) - started 2026-12-22 (PT) / 2026-12-23 00:40Z

Scope: briefs from nba/research/AGENT_GAP_AUDIT_2026-12-22_BRIEFS.md, order V01, B01, C01, B07, F01, C02, A15, A01, G01, J01.
Scripts: nba/research_gap_<id>_*.py (+ nba/research_gap_common.py), run via nba-research-run.yml. Tables: nba_research.x_gap_<id>_*. No builder, production table or other workflow touched.

## Common method and deviations (read first)
- Evaluator = POOL METHOD with AS-OF qualification (proxy of the builder primary, NOT builder v3.7 itself): legs from legs_graded + legs_graded_live (UD regular+lower_payout, regular-season days 2025-11-01..2026-04-12 and 2026-10-20..2026-12-21, playoffs skipped), UD placeable-only (ud_line_flags prediction/hide dropped BEFORE ranking; flags exist for 26/27 only), a cell (side,prop,line_type,rank<=5) qualifies when its EB-shrunk (k=150) value won*mm from STRICTLY EARLIER days >= .55; slips = pool fill by hre, player cap 2, <=1 shared player, team-unique (research_pool_slips.py rules); UD tables as in that script. Baseline reproduces the known level (UD 2P +18.5%, 4F +16.4%, 25/26 +15.7/+14.4, 26/27 +26.3/+43.0).
- Voided legs are dropped from the pool (not modelled as a smaller slip): small optimism. Hold-out 12-10..12-21 is ~8 days: sign gate only.
- G2 = paired dROI p5>0 (5-day block bootstrap) AND positive both seasons AND hold-out >=0 AND White RC p<.20 over the whole family run (variants x 5 structures) AND deflated dROI >= +2 (deflated = observed - E[max of centred bootstrap over the family]).
- "leg ROI" columns in x_gap_c01_cells / c01 prints are (won*mm - 1) = leg VALUE minus 1, not a ROI against break-even; ignore the "0 of 20 cells positive" line there. Differences between kept/dropped sets are unaffected.
- Betr/Sleeper/Fliff payouts remain UNCONFIRMED; no app other than UD was slip-tested except J01 (Betr Perfect table 3/6/10).

## C01 as-of Over source by prop x line type - 2026-12-23 00:53Z - REJECT
Run: research_gap_c01_oversource.py -> x_gap_c01_{cells,keptdrop,metrics,paired}.
Rules vs BASE (as-of qualified UD pool): global Over drop; per-cell as-of keep of Over (cell prop x line_type x side, EB k150, T in .50/.52/.54/.56, Over-only and both sides); nested monthly T. 10 variants x 5 structures = 50 comparisons.
Numbers: BASE 2P +18.5% (25/26 +15.7, 26/27 +26.3), 4F +16.4% (+14.4/+43.0). Over drop: 2P dROI -6.4 (p5 -10.9), 4F -13.1, 6F -54.5. Best 2P cell rule (T.52 Over) +1.99 (p5 -1.22, 25/26 +0.49, 26/27 +9.78, hold-out -16.75, placebo p90 +0.01 -> beats placebo but fails everything else). No variant passes G2 (0/50); RC p(best)=.89; best deflated -17.8 (nested_cell_over 5F, +6.45 raw, 26/27 -38.6).
Leg level: qualified Over legs kept vs dropped by the per-cell rule differ by +1.05pp (25/26, CI -7.9..+10.4) and +2.6pp (T.54, CI -6.4..+12.5); 26/27 has <=132 qualified Over legs so cells are empty. Qualified legs are 38% Over.
Verdict: the Over-vs-Under conflict (#22) is not resolved by a per-(prop,line_type) as-of rule; an Over drop costs ROI and no cell rule survives deflation. Do not adopt. Next: needs more 26/27 qualified legs (n=260) before any side rule can be tested.

## B01 per-book accuracy-weighted consensus - 2026-12-23 ~01:05Z - REJECT
Run: research_gap_b01_bookweights.py -> x_gap_b01_{g1,nested,devig,perbook}. Exact-line half-point UD legs, 8 sportsbooks, window snapshot, weights from prior months only (>=150 prior legs per book per prop), gamma in {0,1,2,4,8} of 1/MSE, best single book, nested monthly choice, 20 shuffled-weight placebos.
Coverage warning: 93k keys in 25/26 but only 4.9k in 26/27 have any exact-line sportsbook price; only 1,166 26/27 keys have enough history for weights.
Numbers (log-loss improvement vs equal-weight mean, x1e-4): 25/26 gamma=8 +0.025 (CI +0.003,+0.047), best single book -0.56; 26/27 gamma=8 -0.097 (CI -0.215,+0.053), best single book -9.8 (CI -17.7,+0.9). Nested monthly choice: +0.046 (25/26), -0.097 (26/27). That is ~5e-6 log-loss: nil. Per-book standalone LL (25/26): williamhill 0.6874, betonline 0.6877, betmgm 0.6881 ... draftkings 0.6897 (spread 2e-3, book-to-book differences are not stable across seasons: betonline best in 26/27).
Devig (equal-weight consensus, same keys): multiplicative LL 0.68792 < Shin 0.68797 < power 0.68802 (25/26 all legs); same order in 26/27; differences 1e-4 or less.
Verdict: REJECT. G1 fails in 26/27 (wrong sign) and the 25/26 gain is 2 orders of magnitude below any slip-relevant size; ADD35 re-run not warranted (no stack gets a better p). Devig method does not matter (use multiplicative).

## B07 integer-line and push structure - 2026-12-23 ~01:12Z - NOT APPLICABLE (population absent) / REJECT mask
Run: research_gap_b07_integer_push.py -> x_gap_b07_{presence,graded,pp_outcomes,pp_totals,analytic}.
Finding 1: legs_graded holds ZERO integer-line legs for every app (underdog, prizepicks, sleeper, fliff). Underdog board window snapshots carry integer lines only twice in 26/27 (2 legs, 1 day) and never in 25/26: the UD push question does not exist; hre cannot mis-handle pushes on UD.
Finding 2: PrizePicks does post integer lines (25/26 19,061 legs on 199 days; 26/27 5,345 legs on 61 days) and the graded pool excludes them. Graded through board_outcomes: push rate 11.3% (25/26) / 11.7% (26/27); win rate excluding pushes 50.0% / 49.6% (Over about 49%, Under about 51% in rebounds / rebs+asts / assists, no cell near the 54% Flex break-even).
Finding 3 (analytic, PP tables, p=.56 per other leg): one integer leg with 10% push probability changes slip EV by -0.6% (5F), -0.6% (6F), -1.1% (4F/3P), +0.6% (2P), +0.7% (4P), 0.0% (3F). Pushes are therefore about neutral for the PP Flex structures used and mildly negative for power 3/5.
Verdict: no mask to add (the builder already never sees integer legs on PP); no deflated effect (n/a). Betr (26/27) integer lines are 2% of legs (653 of 27k), Betr 25/26 5% - see J01.

## C02 joint EB shrink across rank neighbours (and other side) - 2026-12-23 ~01:07Z - leg-level SHADOW, slip-level REJECT
Run: research_gap_c02_jointeb.py -> x_gap_c02_{g1,metrics,paired}. As-of kernel pooling of cell (side,prop,lt,rk) with rk+-1 (w .5) and optionally the other side (w .5), k in {50,100,200}, vs bucket EB k150.
G1 (MSE of leg value v, x1e-4, positive = joint better; day-block 90% CI): joint200 25/26 +1.89 (+1.08,+2.71), 26/27 +4.49 (+3.64,+5.31); jointside200 +1.28 (+0.34,+2.25) / +4.63 (+3.43,+5.94); joint100 +1.0 (-0.39,+2.37) / +11.8; joint50 -0.93 / +18.7. Log-loss gains of the same sign (joint200 +4.4e-4 / +12.1e-4). Slip level: 0 of 70 variants pass G2 (RC p .96, best deflated -48.9; 5F joint100 T.55 dROI +9.4, p5 -20.3, 26/27 -70.5); no placebo line was printed for the slip step, so no placebo claim is made. Caveat: joint pools 2-3x more legs, so part of the gain is effective sample size, not structure.
Slip level (UD, qualification by joint estimate T .54/.55/.56, fill key variant): 0 of 50 variant x structure cells pass G2; best raw dROI +9.4 (5F joint100 T.55, p5 -20.3, 26/27 -70.5), RC p=.96, best deflated -48.9; fill key by joint estimate 2P -33.0.
Verdict: use joint200 as a better-calibrated cell value for logging/shadow; do NOT adopt as a qualification rule (qualified-set size changes 2x and slip ROI falls). Next: apply joint200 only inside the existing qualification (same set, reorder) once 26/27 qualified legs exceed ~1,500.

## A15 player volatility x line distance - 2026-12-23 ~01:15Z - REJECT
Run: research_gap_a15_volatility.py -> x_gap_a15_{cells,slopes,metrics,paired}. Features as-of (last 20 games, >=8): mean, sd, cv=sd/mean, side-aligned distance dz=(mean-line)/sd (Over) ; cv terciles fixed on prior months per prop; legs rk<=12.
Slopes of (won - hre) on cv z-score: Over -0.0009 (25/26, CI -0.007,+0.005) / -0.0049 (26/27, -0.010,+0.0005); Under +0.0010 / -0.0010. On dz: Over +0.0187 (-0.004,+0.041) / -0.0040; Under +0.0086 / -0.0068. No feature has the same signed CI-excluding-zero effect in both seasons on either side. Cell table (x_gap_a15_cells): the "Under, middle volatility, line far unfavourable" cell is negative in both seasons (-3.0 and -4.4 pp) but its 26/27 CI includes 0 (-9.5..+0.3); no cell was verified as CI-excluding-0 in both seasons, and with a 36-cell grid this is consistent with chance.
Slip level (nested monthly slope tilt of the fill key, exclusion of top-cv tercile / far-unfavourable legs, low-cv only): 0 of 30 cells pass G2; RC p=.37. Largest raw: tilt_dz 6F +38.8 (26/27 0 slips), 5F +27.3 (p5 +15.6, 26/27 +39.5, hold 0, deflated -6.5).
Verdict: REJECT (hre is not visibly mis-scaled for volatility or line distance; G1 fails).

## G01 stake tiers by cross-book uncertainty - 2026-12-23 ~01:17Z - REJECT
Run: research_gap_g01_stakeunc.py -> x_gap_g01_{metrics,gate}. u = mean leg p_over_sd (>=3 books) at the window snapshot; tertile cutoffs from prior slips only; stakes 1.5/1.0/0.5 (narrow -> larger), normalised to equal total stake; 200 random-tier placebos; mean-hre scaler as comparator.
dU/day vs flat (per structure; flat ROI): 2P +0.023 (p5 -0.076; flat +18.5%, tier +19.3%), 3F -0.039, 4F +0.033 (p5 -0.054; +16.4 -> +17.2, max DD 45.7 -> 51.4), 5F -0.016, 6F degenerate (too few slips with u). Reverse tiers are no worse. No structure passes (p5>0, both seasons, beats placebo p90).
Comparator (not the brief's claim): mean-hre scaler passes the gate for 3F only (dU/day +0.099, p5 +0.020, 25/26 +0.121, 26/27 +0.034, DD 28.0 -> 25.6) and fails 2P/4F/5F/6F: 1 pass in 15 = chance.
Verdict: REJECT. Cross-book dispersion does not identify slips that deserve a bigger stake.

## F01 effective-independent-bets exposure cap - 2026-12-23 ~01:22Z - REJECT
Run: research_gap_f01_effbets.py -> x_gap_f01_{metrics,gate,neff}. UD 2P x3 + 4F x6 per day (6.5 slips/day, 173 days); n_eff = S^2/V with leg exposure and as-of same-game residual correlation (expanding), cap = prior-day quantile q (50/60/70/80) of n_eff, stakes rescaled to equal total stake; slip-count cap as comparator; 200 permuted-scale placebos.
Numbers: mean n_eff 7.3 (median 8.9) vs 6.5 slips/day. BASE max DD 55.2u, longest losing run 8d, drought 71d, losing days 53.8%, ROI +17.4%. Best n_eff cap q50: max DD 53.1u (-3.8%), ROI +18.5% (dROI +1.17, p5 +0.22, 26/27 0.00 because the cap never binds there), drought 68d; slip-count cap q50: DD -1.6%. Gate needs DD -15%: none passes; placebo p10 (52.5) is better than the real cap (53.1).
Verdict: REJECT. Same-night dependence is too small (rho about 0) for an n_eff cap to differ from a plain exposure scale; drawdown is driven by hit-rate runs, not exposure concentration.

## A01 minutes x rate negative-binomial model - 2026-12-23 ~01:31Z - REJECT (as implemented)
Run: research_gap_a01_nbmodel.py -> x_gap_a01_{g1,blend}. EWMA minutes (7-point Gauss-Hermite over minutes), EB per-minute rate (k=150 min, league prior from games before 2025-10-21), NB dispersion from conditional residuals shrunk to league alpha; no P(play) stage, no injury inputs; half-point UD legs (regular, lower, higher payout).
G1: model log-loss 0.714 (25/26) / 0.634 (26/27) vs hd 0.688 / 0.606: worse by 261e-4 (CI -289,-234) and 272e-4 (CI -334,-212); calibration slope of logit(model) 0.23 / 0.73 (hd 0.89 / 1.05). AUC of (model - hd) for won: 0.516 / 0.509 (rk<=5: 0.510 / 0.486). Nested stack (logit won ~ logit hd + logit model, refit on prior months, rk<=12): vs hd -0.2e-4 (25/26, CI -2.6,+2.1) and -13.9e-4 (26/27, CI -20.3,-7.7); vs market where exact-line price exists: -2.0e-4 (25/26), -2.6e-4 (26/27, n=4.2k).
Slip level skipped (G1 gate not met). Verdict: REJECT; the naive game-log NB carries no information beyond hd. Honest caveat: untested are P(play), starter and injury inputs and opponent/context features (A13, A17, M01 territory).


## J01 Betr / Pick6 history rebuild - 2026-12-23 ~01:25Z - REJECT
Run: research_gap_j01_betr.py -> x_gap_j01_{g1,tot,slips_all_rkle5,slips_qual_t56}. The audit claim "no Betr history" is false: board feed betr_us_dfs (25/26, 178 days, price -137 fixed) and betr (26/27, 54 days, price null); pick6 25/26 only. Different feeds across seasons (continuity assumed). Payout table Perfect 2:3, 3:6, 4:10 is UNCONFIRMED.
Hit rate excl. push: betr_us_dfs Over 47.8% / Under 51.7%; betr (26/27) Over 46.6% / Under 51.5%; pick6 Over 48.2% / Under 51.3%. Best prop x side Under cells 51-52.6% vs break-evens 2P 57.7 / 3P 55.0 / 4P 56.2%: none clears. hre-linked rk<=5 slips ROI 2P -14.6%, 3P -5.3%, 4P -6.4%. As-of qualified T.56 slips: 0.
Verdict: REJECT. Pick6 has no 26/27 feed so cannot meet the two-season rule; Betr needs confirmed payouts before any further work.

## V01 CLV-proxy evaluation harness - 2026-12-23 - PARTIAL (rebuild gate FAILED; downstream tables pending)
Run: research_gap_v01_clv.py -> x_gap_v01_* (rerun after a pandas `.lt` attribute bug crashed the first run after the coverage/validation step; rerun still executing when this entry was written, so only the first-run outputs are recorded).
Coverage: sportsbook "close" snapshots do NOT exist for 2026-27 (0 rows / 0 days); only the 8-book window snapshot exists there (61 days). 2025-26 has close for 8 books over 201 days. Therefore sportsbook CLV cannot be rebuilt for 26/27 (the audit's claim is wrong); the only 26/27 option is an app-own price-move proxy (UD / Fliff / PrizePicks).
Rebuild vs nba_score.ud_leg_clv (25/26, 346,870 matched legs): window-line corr 0.997, MAD 0.004, within 0.001 only 42% (0.005: 69%, 0.02: 96.6%); close corr 0.994 (within 0.001: 33.5%); CLV delta corr 0.931. Gate "matches within rounding" FAILED: the source book set / snapshot differs, per-book match <= 21%.
Verdict so far: harness not adoptable as a drop-in for ud_leg_clv; usable as a 25/26-only research proxy. No power gain claimed for the other briefs.
