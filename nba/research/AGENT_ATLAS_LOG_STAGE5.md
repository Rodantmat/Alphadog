# AGENT ATLAS LOG - STAGE 5 (multiplicity, environment, frustration, paper-confirm spec, forward freeze)
Date 2026-12-22/23. Sonnet. Script nba/research_atlas5_s5.py (imports stage 1-4b unchanged), run via nba-research-run.yml, one run per app (underdog, prizepicks, sleeper, fliff; Betr none). Tables (new only): nba_research.x_atlas5_{mult,multspec,placebo,envpair,envleg,envstd,frust,freeze}_{ud,pp,sl,fl}. Nothing touched: builders, production tables, other workflows.
Data: legs_graded UNION legs_graded_live to 2026-12-21, hold-out 12-10..12-21 (4-10 days per config). Same grid as stage 4/4b (3 pools x structures x ~37 specs x slips/day = 1,188-1,316 designed configs per app). SL/FL/PP payouts: PP Flex proxy (UNCONFIRMED for SL/FL). Everything below is in-sample for the choice except where "hold-out" is named.

## 1. Task 1 - paper-confirmation spec (read-only, no placing)
nba/research/ATLAS_STAGE5_PAPER_CONFIRM_SPEC.md (+ ATLAS_STAGE5_PAPER_CONFIRM_TEMPLATE.csv). 17 drafted slips: P2/F3/F4/F5/F6 opposing same-game stack each with a multiplier-matched no-same-game control (A1-A10), same-team slips B1-B6 (accept/cut/block, exact message, payout table), same-player sanity C1. Reads: per-leg multiplier before and after adding the 2nd same-game leg (silent correlation adjustment), full payout table, accepted/blocked trigger point, verbatim text, screenshot. Decision rules fixed in advance (+-0.5% tolerance, >=8 of 9 matched pairs). Block that fires only at submit is logged "unknown_until_submit" (no submit). Appendix: same protocol for Sleeper/Fliff payout confirmation.

## 2. Task 2 - multiplicity correction (day-block bootstrap, block 5, B=2000, joint over the whole grid)
Statistic: ROI difference of each designed config vs gs1 (no two legs one game) and vs nat (natural builder), on days where both are active. Raw p (normal on bootstrap se), Holm, BH-FDR, Westfall-Young step-down max-T (joint resampling of the same days for every config).
| app | control | m (designed) | m opposing-team | raw p<.05 | expected by chance | BH q<.05 | WY<.05 (all) | WY<.05 (opposing) | max t |
|---|---|---|---|---|---|---|---|---|---|
| UD | gs1 | 1313 | 818 | 97 | 66 | 0 | 0 | 0 | 3.53 |
| UD | nat | 1316 | 821 | 75 | 66 | 0 | 0 | 0 | 3.48 |
| PP | gs1 | 1188 | 722 | 133 | 59 | 1 | 1 | 0 | 3.96 |
| PP | nat | 1188 | 722 | 25 | 59 | 0 | 0 | 0 | 2.88 |
| SL | gs1 | 1216 | 732 | 111 | 61 | 11 | 1 | 6 | 4.06 |
| SL | nat | 1220 | 732 | 57 | 61 | 0 | 0 | 0 | 3.12 |
| FL | gs1 | 1221 | 742 | 26 | 61 | 0 | 0 | 0 | 2.39 |
| FL | nat | 1221 | 742 | 46 | 61 | 0 | 0 | 0 | 3.15 |
Spec-level (mean over the grid, bootstrap CI of the mean; Holm over ~30 specs):
| app | spec | vs gs1 mean d | 95% CI (block 5) | raw p | Holm p | block 1 CI | block 10 CI |
|---|---|---|---|---|---|---|---|
| UD | o2_AN | +5.1 | [+1.2, +9.4] | 0.0066 | 0.18 | [0.0, 10.7] | [1.0, 9.4] |
| UD | o2_UU | +5.2 | [+0.9, +9.5] | 0.0100 | 0.26 | [0.0, 10.7] | [0.8, 10.0] |
| UD | o2x2_AN | +6.6 | [-0.8, +14.3] | 0.046 | 1.0 | | |
| UD | o2_AN / o2_UU vs nat | +2.7 / +2.7 | [-0.7, 5.9] / [-1.0, 6.4] | 0.058 / 0.087 | 1.0 | | |
| PP | o2_AN / o2_UU | +4.4 / +4.2 | [-0.7, 9.8] / [-1.4, 10.2] | 0.056 / 0.081 | 1.0 | | |
| SL | o2x2_AN | +13.1 | [-3.9, 23.8] | 0.031 | 0.82 | | |
| FL | o2_AN / o2_UU | -3.9 / -2.3 | [-9.8, 5.0] / [-7.9, 7.1] | 0.85 / 0.73 | 1.0 | | |
Reading: the UD stack-vs-no-same-game gain (about +5 pts on average over the grid) is robust to block length but its lower bound is about 0 at block 1; once the number of specs is counted it is not significant (Holm 0.18-0.26), and no single UD config survives Westfall-Young. UD raw hits (97 vs 66 by chance) mean there is a small average effect, but no config can be named as the winner. Versus natural selection the gain is +2.7 [-0.7, 5.9]. PP: one config at the very top (WY<.05 across the whole family, not opposing-team). SL has 6 opposing-team configs with WY<.05 versus gs1 (F6 o2x2_AN x8, F6 o2_AN x20 etc.) but the pair covariance on SL is zero (section 3), payouts are a proxy, and none beats nat (0 of 1220) -> treat as proxy artefact, not a stack effect. FL: nothing.
Placebo (random same-game pairs of the same spec, 200 draws each, all apps flag ok = 200 draws; family = top-8 opposing configs by t among qualified):
| app | config | obs ROI | placebo mean | gs1 ROI | p single | p family-wise (max-z) | obs minus mean placebo, 95% CI (day block) |
|---|---|---|---|---|---|---|---|
| UD | W3 RL P2 o2_AN x8 | 14.4 | 4.2 | -1.3 | 0.005 | 0.010 | +10.3 [2.0, 18.5] |
| UD | W3 ALL P2 o2_AN x8 | 13.4 | 2.5 | -2.3 | 0.005 | 0.005 | +10.7 [3.1, 18.6] |
| UD | W3 RL P2 o2_UU x8 | 12.5 | 4.9 | -1.3 | 0.010 | 0.060 | +7.8 [0.0, 16.0] |
| UD | W1 ALL F4 o2x2_AN x12 | 13.5 | 0.8 | 5.6 | 0.005 | 0.005 | +12.8 [5.3, 20.5] |
| PP | W1 REG F5 o2_AN x8 | 9.0 | 0.5 | 1.0 | 0.035 | 0.134 | +8.9 [2.0, 15.6] |
| PP | W1 REG F6 o2_UU x8 | 11.1 | 3.2 | -25.2 | 0.209 | 0.82 | +8.1 [-7.1, 24.3] |
| SL | W3 REG F6 o2x2_AN x8 | 40.6 | -0.2 | -17.5 | 0.005 | 0.005 | +34.8 [16.4, 54.3] |
| SL | W3 REG F6 o2_UU x8 | 35.4 | 4.9 | -17.5 | 0.005 | 0.015 | +25.1 [3.7, 48.1] |
| FL | W2 REG P3 o2_AN x5 | 10.9 | -5.9 | 0.1 | 0.005 | 0.015 | +14.3 [1.8, 26.6] |
| FL | W2 REG F6 o2x2_AN x8 | 37.2 | 7.5 | 16.6 | 0.010 | 0.025 | +18.3 [-2.9, 42.3] |
(smallest p with 200 draws = 0.005; full 32 rows in x_atlas5_placebo_*.) Ranking-chosen opposing pairs beat RANDOM opposing pairs from the same top-70 pool by about +8 to +13 pts on UD, with family-wise p 0.005-0.06. That says the pool ranking matters (random pairs include weaker legs); it does not say correlation, because the stack set does not beat nat (+2.7, CI includes 0).

## 3. Task 3 - is the edge explained by game environment (total / spread)?
(a) Mechanism: residual covariance of same-game pairs in the top-70 pool, rho = mean(zi*zj) - mean((zi+zj)/2)^2, z = (won - hit_rate_est)/sd, day-block CI. UD pool W3 RL, test days.
| pair type | all | pre-game total low | mid | high | pre spread close | mid | blowout | realised margin <6 | 6-15 | >=15 |
|---|---|---|---|---|---|---|---|---|---|---|
| UU opposing (n=33,749) | +0.021 [0.004, 0.036] | +0.002 [-0.035, 0.033] | +0.010 [-0.017, 0.037] | +0.038 [0.016, 0.063] | +0.013 [-0.018, 0.043] | +0.035 [0.011, 0.060] | +0.015 [-0.012, 0.040] | +0.034 [0.001, 0.067] | +0.012 [-0.014, 0.032] | +0.014 [-0.011, 0.037] |
| UU same team | +0.002 [-0.019, 0.019] | +0.027 | +0.010 | -0.020 | | | | | | |
| OU opposing | +0.006 [-0.027, 0.053] | | | | | | | | | |
| OO opposing (n=417) | +0.065 [-0.024, 0.193] | | | | | | | | | |
PP / SL / FL: UU opposing rho -0.008 / -0.007 / -0.006 (CIs include 0) in every total tercile, so the non-UD stack gains are not a correlation effect at all (leg quality + proxy payout).
(b) Slip-level standardisation (stack vs no-same-game slips within 3x3 tercile cells of slip mean total x mean |spread|, weights = stack slips; day-block CI; clustered OLS with environment, side mix and points-share controls):
| config | raw d vs gs1 | standardised d vs gs1 [CI] | vs nat standardised [CI] | OLS coef none -> env+side+prop (t) |
|---|---|---|---|---|
| UD P2 o2_AN W3 RL x8 | +15.6 | +16.8 [8.9, 26.0] | +14.5 [7.5, 23.5] | +15.6 (3.6) -> +15.4 (3.5) |
| UD P2 o2_AN W3 ALL x8 | +15.7 | +18.1 [9.5, 26.2] | +16.0 [7.6, 24.2] | +15.7 (3.5) -> +15.4 (3.4) |
| UD P2 o2_UU W3 ALL x8 | +14.3 | +16.3 [8.2, 25.0] | +14.5 [6.7, 23.2] | +14.3 (3.1) -> +17.3 (3.8) |
| UD F4 o2x2_AN W1 ALL x12 | +8.0 | +6.8 [-1.8, 16.0] | +8.6 [-0.3, 17.8] | +8.0 (1.9) -> +7.5 (1.7) |
| UD F4 a3_UU W3 RL x12 (team any) | +9.6 | +11.5 [0.8, 21.7] | +7.2 [-3.2, 15.4] | +9.6 (2.1) -> +11.7 (2.5) |
| UD F6 o2_UU W3 RL x8 | +21.1 | +21.6 [-2.8, 44.1] | +3.7 [-16.5, 24.3] | +21.1 (1.6) -> +21.0 (1.6) |
Conditioning on total, spread, Under share and prop mix removes none of the P2 edge (share explained -8% to -15%, i.e. slightly negative). VERDICT: the in-sample P2 stack edge is NOT explained by pre-game pace/total/spread or by side mix. But: (1) these are the best cells of a 1,300-config grid (winner's curse; hold-out of the same P2 sets is -21 to -29 on 9 days); (2) the underlying pair covariance is small (rho 0.02) and sits mostly in high-total (+0.038) and mid-spread games, near 0 in low-total games, and is not concentrated in realised blowouts or total shocks -> it is partly environment-modulated (high pre-game total) rather than game-script; (3) F4/F6 stacks do not clear 0 vs nat.

## 4. Task 4 - frustration, best 3 UD stack sets vs primary (exposure matched to 3 slips/day; units = 1u per slip)
Best 3 = lowest Westfall-Young p among qualified opposing-team UD configs (all three are the same family, P2 o2 x8; the stage-4 owner rows are added below for diversity). Primary: literal UD2 pool builder (Standard 2 x3, T.54 RK5, all line types; reproduces ADD72: +17.8%, 37%, run 5, DD 22u) and the atlas proxy (nat P2 x3), which is much weaker (+0.1%).
| set | slips/day | ROI | 25/26 | 26/27 | hold-out (days) | losing days % | longest run | drought (days below peak) | max DD (matched) | 25/26: run/drought/DD | 26/27: run/drought/DD | worst 30d | 30d windows <0 % | MC 60d: P(net<0) / median DD / p95 DD / P(run>=10) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY UD2 literal x3 | 3.0 | +17.8 | +11.1 | +41.3 | +11.3 (5) | 37 | 5 | 57 | 22 | 5/42/21 | 2/9/9 | -16.6 | 16 | 11% / 17 / 33 / 0% |
| proxy nat P2 x3 RL | 3.0 | +0.1 | -4.1 | +13.2 | +13.6 (10) | 54 | 12 | 170 | 71 | 12/118/71 | 10/24/25 | -39.9 | 52 | 50% / 26 / 55 / 13% |
| UD4 nat F4 x5 RL (proxy) | 5.0 | +5.1 | +5.4 | +4.2 | -31.8 (9) | 61 | 8 | 164 | 82 raw / 49 matched | | | -27.8 | 51 | 37% / 23 / 47 / 15% |
| BEST1 P2 o2_AN W3 RL x8 | 7.8 | +14.4 | +15.6 | +10.4 | -23.5 (9) | 49 | 8 | 58 | 20 | 8/58/20 | 8/15/10 | -14.9 | 15 | 5% / 9 / 19 / 9% |
| BEST2 P2 o2_AN W3 ALL x8 | 7.9 | +13.4 | +15.2 | +7.5 | -21.5 (9) | 53 | 8 | 32 | 15 | 6/32/15 | 8/17/10 | -8.7 | 11 | 7% / 9 / 18 / 4% |
| BEST3 P2 o2_UU W3 ALL x8 | 7.8 | +11.9 | +13.7 | +5.7 | -28.6 (9) | 51 | 8 | 35 | 13 | 6/35/13 | 8/14/9 | -6.5 | 11 | 7% / 9 / 17 / 2% |
| owner F4 o2x2_AN W1 ALL x12 | 9.9 | +13.5 | +12.8 | +21.0 | +73.4 (4) | 52 | 5 | 23 | 10 | 5/22/10 | 4/13/6 | -4.1 | 5 | 7% / 9 / 17 / 1% |
| owner F4 a3_UU W3 RL x12 (team any) | 10.6 | +15.0 | +15.6 | +11.7 | -8.5 (8) | 56 | 7 | 35 | 13 | 7/29/12 | 6/17/7 | -9.7 | 12 | 7% / 10 / 18 / 3% |
| owner F6 o2_UU W3 RL x8 | 7.5 | +22.4 | +19.1 | +38.4 | -33.0 (7) | 72 | 11 | 44 | 29 | 11/37/29 | 11/12/13 | -16.1 | 15 | 17% / 24 / 47 / 45% |
Paired ROI difference vs the literal UD2 primary (day-block CI): BEST1 -2.6 [-18.6, 13.3], BEST2 -3.8 [-19.6, 12.3], BEST3 -4.9 [-20.8, 11.1], F4 o2x2_AN -3.8 [-23.1, 15.7], F4 a3_UU -2.8 [-20.4, 15.7], F6 o2_UU +4.5 [-24.2, 36.1]; daily-P&L correlation with the primary 0.12-0.29 (a diversifier, not a replacement).
Reading: at the same exposure the P2 stack sets do not beat the literal UD2 primary on ROI (lower, CI wide), have MORE losing days (49-53% vs 37%) and longer runs (8 vs 5), shorter droughts in 25/26 (32-58 vs 42-57 days, similar) and lower DD (13-20u vs 22u at matched exposure) only because they are spread over 8 slips/day at 0.375u each. They lost in the hold-out (-21 to -29, 9 days). F4 o2x2_AN has the best frustration profile (run 5, drought 23, DD 10u, 5% negative 30-day windows) with a +73 hold-out on 4 days but WY p 0.79. F6 is a high-variance set (72% losing days, 45% chance of a >=10-day losing run in 60 days). Non-UD frustration (PP 77% losing days, run 13, DD 144; SL 66-74%, run 10-12) is far worse than UD.

## 5. Report by app (best candidate per app; verdict) and forward freeze
| app | structure / spec | slips/day | ROI all | 25/26 | 26/27 | hold-out (days) | losing days % | longest run | max DD (raw u) | WY p (opp family) | pair rho (UU opp) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | P2 o2_AN W3 RL x8 | 7.8 | +14.4 | +15.6 | +17.0 (dev) | -23.5 (9) | 49 | 8 | 52 | 0.11 | +0.021 [0.004, 0.036] | SHADOW (no adopt: WY not significant, hold-out negative, not better than nat or UD2 primary) |
| UD | F4 o2x2_AN W1 ALL x12 | 9.9 | +13.5 | +12.8 | +17.4 | +73.4 (4) | 52 | 5 | 31 | 0.79 | same | SHADOW (lowest frustration) |
| UD | F6 o2_UU W3 RL x8 | 7.5 | +22.4 | +19.1 | +38.4 | -33.0 (7) | 72 | 11 | 74 | 1.0 | same | REJECT (variance, WY) |
| PP | F6 o2_UU W1 REG x8 | 7.3 | +11.1 | +9.2 | +1.7 | +95.6 (7) | 77 | 13 | 144 | 0.063 | -0.008 | LOG ONLY (no correlation, 77% losing days, DD 144) |
| PP | F5 o2_AN W1 REG x8 | 7.6 | +9.0 | +9.0 | +5.9 | +23.4 (8) | 60 | 8 | 53 | 0.91 | -0.008 | LOG ONLY |
| SL (payout unconfirmed) | F6 o2x2_AN W3 REG x8 | 7.4 | +40.6 | +31.6 | +45.7 | +165.5 (8) | 74 | 12 | 53 | 0.029 | -0.007 | LOG ONLY (proxy payout; no pair correlation; not better than nat) |
| SL | P3 o2_AN W3 REG x5 | 4.9 | +22.1 | +20.8 | +25.9 | +26.9 (10) | 47 | 6 | 37 | 0.94 | -0.007 | LOG ONLY (lowest frustration) |
| FL (payout unconfirmed) | P3 o2_AN W3 REG x5 | 4.9 | +10.9 | +10.3 | +5.4 | +43.8 (10) | 50 | 8 | 51 | 0.997 | -0.006 | REJECT |
| Betr | none | | | | | | | | | | | none |
Forward shadow freeze: nba/research/ATLAS_STAGE5_FREEZE_SPEC.json (frozen 2026-12-22, data through 2026-12-21, first forward day 2026-12-22). Also in x_atlas5_freeze_{ud,pp,sl,fl}.

## 6. Verdict stage 5
- Opposing-team stacks: stay SHADOW. Not significant after multiplicity (UD spec-level Holm 0.18-0.26; no config survives Westfall-Young; vs nat +2.7 CI includes 0). Not adopt.
- The average UD stack gain (+5 pts vs no-same-game) is robust to block length and is NOT explained by game total, spread or side mix; the pair covariance behind it is small (rho 0.02, concentrated in high-total games).
- Ranking-chosen pairs beat random same-game pairs by +8 to +13 (UD, family-wise p 0.005-0.06): pool quality, not correlation.
- Non-UD stack gains have zero pair covariance: payout proxy / leg-quality artefacts; no stake use.
- Frustration: stack sets are not lower-frustration than the literal UD2 primary except F4 o2x2_AN (run 5, DD 10u at matched exposure).
- Same-team and 'team any' specs: REJECT until the paper-confirm read.

## 7. Next 5 ideas
1. Run the paper-confirm spec (Task 1) on one slate; recompute stage 5 with the shown tables (cuts) before any forward capital.
2. Forward shadow (frozen list) for 30/60/90 days; first look 2027-01-21, decision 2027-02-20 (dates are estimates: start 12-22 plus 30/60 days).
3. Test whether the stack gain is just gs1 penalising top legs: build 'nat-with-pairs-forced-out-only-when-same-team' control (same legs as nat, same-game pairs split across different slips) and compare.
4. Correlation-aware pair selection: choose opposing UU pairs only in games with pre-game total in the top tercile (rho 0.038) as a pre-registered spec on the shadow list.
5. Re-measure UU opposing rho by prop pair (points-points vs rebounds-points) and by half-season as hold-out extends (re-check 2027-01-15).
