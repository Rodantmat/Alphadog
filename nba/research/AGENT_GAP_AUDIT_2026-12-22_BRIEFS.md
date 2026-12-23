# AGENT GAP AUDIT 2026-12-22 - companion file: dispatch-ready briefs and caveats

Main file: nba/research/AGENT_GAP_AUDIT_2026-12-22.md (sections 0-5). IDs (A01, B01, V01 ...) refer to section 3 there; ranks refer to section 5.

## 6. Dispatch-ready test briefs for the top 20

### 6.0 Common rules (apply to every brief; copy into the dispatch)
- Evaluator: keep the research_pool_slips.py legs SQL byte-identical and add features by separate lookups (ONL-E3 rule: otherwise the baseline moves 5-10 points). Slip tests use the paired swap design (same slips, replace only flagged/changed legs by the next unflagged leg under the same cap/share rules; delta = units on changed slips only) against the builder v3.7 primary (UDBR + UDHR, T.55, P3L2G6) for UD and PP5 T.55 RK5 / PP4 T.57 for PP, with the other apps as derived 26/27-only reads.
- As-of: every feature uses rows strictly before the leg's board built_at (P3 window, about 21:16Z of the slate date; if absent use 21:16Z); injury status as of the last official snapshot <= 21:30Z (R10 convention); monthly refit using only earlier months; no same-day rows; no "last 10 rows" (ROI-E2 leak).
- Universe: UD placeable legs only (ud_line_flags excluded BEFORE ranking where flags exist), regular + lower_payout; playoff days skipped; void-aware exact settlement; 1u per slip; regular-season days 2025-11..2026-12-21.
- Gate G1 (leg level): log-loss and Brier vs the hd baseline on all legs and on K-top-12 per bucket-day; paired 5-day block bootstrap 90% CI excludes 0; same sign in 25/26 and 26/27 (owner qualification rule: positive in both seasons; 24/25 not required).
- Gate G2 (slip level, only if G1 passes): paired dROI vs builder with p5 > 0, positive in both seasons, hold-out 12-10..12-21 dROI >= 0 (sign gate only), White/Hansen reality check over the whole family run in the brief (p < .20), deflated dROI >= +2.
- Gate G3 placebo: 20 label-permuted placebos within day x prop; real must beat the placebo p90.
- Gate G4 nested: any parameter (window, weight, threshold) is chosen on prior months only; report the nested number, not the best cell.
- Report: per structure 2, 3, 4, 5, 6 picks, Flex and Power where the app allows it (UD Power max 2 picks, no prediction legs in Flex, <=1 shared player), ROI, 25/26, 26/27, slips/day, losing days %, longest losing run, max DD.
- Output tables: nba_research.x_gap_<id>_*; scripts nba/research_gap_<id>.py dispatched through nba-research-run.yml; no production table touched.

### 6.1 B01 per-book accuracy-weighted consensus
- Hypothesis: a consensus weighted by each book's out-of-sample accuracy (per prop x side) has lower Brier/log-loss at the app line than the equal-weight mean; devig method (multiplicative / power / Shin) is scored on the same legs.
- Data: nba_market.board_snapshots (label window and close, 13 books, price, line), nba_stats.player_game_log (outcomes; board_outcomes has no bookmaker), nba_market.market_consensus (equal-weight baseline).
- As-of: weights for month M from months < M only; consensus at the P3 window snapshot.
- Metric: Brier and log-loss at the app line (exact-line legs) for equal mean, weighted mean, best single book, per devig method; then ADD35 re-run for the 12 best (prop, side) stacks only.
- Gates: G1 on all exact-line legs both seasons; G2 only for the ADD35 stacks that pass; placebo = shuffled book weights.
- Cost S-M, 1 script.

### 6.2 C01 as-of Over source by prop x line type
- Hypothesis: the unresolved Under-only vs Over-drop conflict (#22: Over-containing slips +26.7 vs Under-only -5.3) is a prop/line-type effect; qualifying Overs as-of per (prop, line_type) beats both a global Over drop and no drop.
- Data: nba_research.x_rank_r8_legs (legs_graded + legs_graded_live).
- As-of: side-cell shrunk leg value from prior legs only (k=150 EB, ROI-E8 construction), cell = prop x line_type x side.
- Metric: paired dROI vs builder v3.7 for three rules (no drop, global Over drop, per-cell as-of keep); leg-level residual by cell.
- Gates: G1-G4; deflate by the number of cells (RC over cells).
- Cost S.

### 6.3 A20 per-prop learned blend (after R10)
- Hypothesis: optimal weights of {hd, market p, own model p} differ by prop x side x line band and are stable out-of-sample when fitted on log-loss rather than slip ROI.
- Data: legs_graded, market_consensus, R10 outputs (x_rank_lines r10 tags), A01 output when available.
- As-of: monthly refit on legs < M; weights regularised toward the global fit (ridge lambda 40 as R10).
- Metric: log-loss and calibration slope vs R10 p_all; slip effect only if G1 passes.
- Gates: G1-G4; blocked until R10 results are posted (avoid duplicating its stack).
- Cost S.

### 6.4 B07 integer-line and push structure
- Hypothesis: legs on integer lines (push possible) and half-point lines differ in realised value vs hre because push handling differs by app (UD push = multiplier 1.0 leg, PP n-1) and hre may treat pushes as losses or voids.
- Data: legs_graded (line, won, roi), board_outcomes (leg_result including push), app push rules (ONL / ADD73 section 3).
- As-of: bucket stats from prior legs.
- Metric: ROI by decimal part of line, by prop, by app; leg-level hit rate vs break-even split by push.
- Gates: G1 (both seasons, n >= 300 per cell), then G2 as a qualification mask (exclude or tilt integer-line legs).
- Cost S.

### 6.5 F01 effective independent bets and exposure cap
- Hypothesis: capping daily exposure by the effective number of independent bets (from same-night dependence) cuts drawdown and losing-day share at equal ROI better than slip-count or leg caps.
- Data: daily slip PnL from the walk-forward runs (x_structure_r12_series), game ids per leg, first-tip times.
- As-of: dependence estimated on days < D (expanding).
- Metric: max DD, longest losing run, losing days %, drought; ROI unchanged within CI; compared to P3L2G6.
- Gates: DD down by >= 15% with paired dROI >= -1 in both seasons; placebo = random caps with the same removal share; nested.
- Cost S.

### 6.6 C02 joint EB shrink across rank neighbours
- Hypothesis: bucket x rank value shrunk jointly across neighbouring ranks and the other side (hierarchical) predicts next-day leg value better than the global rank mean (RANK-R3 idea 3).
- Data: legs_graded / x_rank_r8_legs.
- As-of: monthly refit; k grid {50,100,200}.
- Metric: leg-level log-loss of the shrunk value vs bucket value; slip paired dROI at the builder cells.
- Gates: G1-G4.
- Cost S.

### 6.7 A15 player volatility x line distance
- Hypothesis: for equal hre, legs with low player-level volatility (ev_cv, sd10) and a line close to the mean win more at the top ranks than high-volatility legs, i.e. hre is mis-scaled for volatility.
- Data: nba_score.player_ev_disp, player_game_log, legs_graded.
- As-of: sd and mean from games before the slate date; volatility terciles fixed on months < M.
- Metric: residual (won - hd) by volatility tercile x distance bin, 90% day-block CI; slip effect via a tilt key hd + b x z.
- Gates: G1-G4; same sign both seasons on Over and Under separately.
- Cost S.

### 6.8 A01 / A02 minutes x rate count-distribution model
- Hypothesis: P(X > line) built as sum over a minutes distribution of an NB (or normal for points) with EB-shrunk per-minute rates and player-specific dispersion is better calibrated than hd at ranks 1-12, and the disagreement (model - hd) separates winners.
- Data: player_game_log (+_usage, _advanced), starter_status, injury_report_snapshots, game_lines_snapshots morning, calendar.
- As-of: monthly refit; rates shrunk with EB (k per stat) on games before the slate; minutes model = ridge (ONL-E5) + P(play) stage.
- Metric: leg-level log-loss/Brier/calibration slope vs hd and vs market on all legs and top-12; ROC of (p_model - hd) for won.
- Gates: G1 first; then slip-level as fill key and as qualification mask; G2-G4; also scored against market p (condition on price, source 27).
- Cost M (feature build shared with A13, A17, M01).

### 6.9 V01 CLV-proxy evaluation harness
- Hypothesis: scoring signals by closing-line value (window consensus p vs close consensus p of the leg side) detects real information with ~30x less variance than W/L ROI and is rebuildable for 26/27.
- Data: board_snapshots label close/window (13 books) to 2026-12-22, market_consensus, ud_leg_clv (to 2026-04-12 for validation).
- As-of: window snapshot at P3 time; close = tip snapshot (validation only, not for selection).
- Metric: validate that the rebuilt 25/26 CLV equals ud_leg_clv; then CLV of the builder primary legs vs the pool (mean close-p minus window-p, day-block CI) for 25/26 and 26/27; correlation of per-signal CLV with per-signal ROI across the 58 tested families.
- Gates: rebuild matches ud_leg_clv within rounding on 25/26; harness then used as a screening gate (CLV positive both seasons) before ROI tests.
- Cost M.

### 6.10 G01 stake by model uncertainty
- Hypothesis: slips whose legs have narrow predictive uncertainty (p_over_sd across books, CQR width) deserve larger stake; stake tiers by uncertainty give lower DD per unit ROI than flat or mean-hre stakes.
- Data: market_consensus.p_over_sd and books, A06/CQR output (optional), pool slips.
- As-of: tier cutoffs from prior-day quantiles.
- Metric: ROI per unit stake, DD, drought, vs flat 0.3u and vs the mean-hre scaler (STR-R9).
- Gates: paired dU/day > 0 in both seasons, p5 > 0; placebo = random tier assignment; nested.
- Cost S.

### 6.11 D01 slip-EV optimiser with empirical joint outcomes
- Hypothesis: choosing slips to maximise simulated slip EV, with joint leg outcomes bootstrapped by day and pair/triple residual covariance by prop pair, beats greedy fill by summed leg keys at equal exposure.
- Data: legs_graded residuals, pool per day, payout tables (UD flex per leg, PP table).
- As-of: covariance from days < D.
- Metric: paired dROI vs builder fill, slips/day constant; check realised vs simulated EV calibration.
- Gates: G1 is replaced by calibration of simulated vs realised slip EV; G2-G4.
- Cost M.

### 6.12 A13 market-anchored residual model
- Hypothesis: predicting (actual - consensus line) from features (minutes, teammate-out, game environment, opponent, rest) with a walk-forward GBM yields a probability that adds information beyond the consensus price.
- Data: market_consensus (line, p), A01 feature build, player_game_log.
- As-of: monthly refit; the consensus is an input so any gain is gain over price (source 27 horse race).
- Metric: log-loss gain vs consensus-only p; calibration slope; slip dROI when used as fill/qualification tilt.
- Gates: G1-G4; placebo = permuted residual targets.
- Cost M.

### 6.13 A17 lineup-scenario mixture
- Hypothesis: mixing with-teammate and without-teammate conditional distributions by P(teammate plays | status, time) is better calibrated than a single hre for legs of players whose key teammates are Questionable/Doubtful.
- Data: injury_report_snapshots (both seasons), availability_prior, game logs for WOWY (P01), starter_status.
- As-of: status at snapshot <= 21:30Z; WOWY rates from games before the date; P(plays) from the last 2 seasons by status and hours to tip.
- Metric: leg-level log-loss on the affected legs vs hd; slip effect as a swap of affected legs.
- Gates: G1 (n >= 300 affected legs per season), G2-G4.
- Cost M.

### 6.14 J01 Betr (and Pick6) graded history rebuild
- Hypothesis: the claim "no Betr board history" is false: betr_us_dfs lines (178 days in 25/26) plus game logs give graded Betr legs; with Betr's fixed Perfect table and its boosted multipliers, Betr can be evaluated under the owner's two-season rule; the same rebuild works for Pick6 (656k rows).
- Data: board_snapshots book betr_us_dfs / betr / pick6 (market_key, player, side, line, price, labels window/close), player_game_log, betr_quote (payout table, boosted multipliers).
- As-of: lines at the window label; hre from the existing hd model (join by player/prop/line via the same keys used for legs_graded).
- Metric: leg hit rate vs the app's break-even by prop x side; builder-style qualification rows; slips with the Perfect table (all-under discount undocumented: report with and without).
- Gates: G1 (per-leg edge vs break-even, both seasons) then G2-G4; payout assumptions flagged UNCONFIRMED.
- Cost M. Verify first with one SQL: count of distinct (player, market) per day for betr_us_dfs.

### 6.15 M01 blowout minutes curve
- Hypothesis: a per-player Q4/second-half minutes curve conditional on pre-game spread (from player_period_log) improves the minutes input and prices blowout risk for Overs better than the binary BL1/BL2 flags.
- Data: nba_stats.player_period_log (to 2026-12-10), game_lines_snapshots morning (spread), player_game_log.
- As-of: curve fitted on games before the slate date; shrunk to role prior.
- Metric: MAE of minutes vs ridge (4.88) overall and for |spread| >= 8; leg-level log-loss of the minutes-conditioned A01 vs hd on Over legs; slip-level as a swap for high-risk Overs.
- Gates: G1-G4; effect must hold for starters (28+ min) separately.
- Cost M.

### 6.16 D03 empirical copula pair selection
- Hypothesis: pairs of legs with measurable positive joint outcome dependence (not only same-team) raise Power-2 / Flex-4 slip hit rates beyond the independent product; the apps pay as independent except for the same-game shading.
- Data: legs_graded + game ids, ud_payout_quotes same_game field (269 quotes), player_game_log.
- As-of: pair statistics from days < D, pooled by (prop pair, same game, same team, side pair).
- Metric: realised joint hit rate vs product by pair type with n >= 500; slip-level swap with a pair-dependence bonus.
- Gates: G1 on pair-level excess (CI excludes 0, both seasons); G2-G4; payout shading accounted for.
- Cost M.

### 6.17 A08 void-aware EV before ranking
- Hypothesis: an explicit P(void) per leg (status, starter, minutes, rest, team injuries) used inside the key (EV x (1 - P(void) loss)) beats ranking on hre and fixing voids afterwards (slips containing a void: -13.1% vs clean +15.6%).
- Data: injury_report_snapshots, starter_status, availability_prior, player_game_log (void = no game-log row).
- As-of: P(void) model refit monthly on earlier months.
- Metric: leg-level AUC / log-loss of P(void); slip paired dROI when legs with P(void) > x are excluded or EV-adjusted; slips with a void share.
- Gates: G1-G4; must beat the already adopted Out+Doubtful veto (incremental).
- Cost M.

### 6.18 K01 per-player rung choice
- Hypothesis: among a player's available UD rungs (regular, lower_payout, higher_payout) the rung with the highest calibrated p x per-rung multiplier beats the fixed-line-type pools.
- Data: legs_graded line_type and mult, price_shop_ledger (17.5k rows from 2026-04), underdog_ladder_history (archive), rung_market.
- As-of: per-line-type calibration from prior legs (EB by prop x side x distance).
- Metric: paired dROI vs regular+lower pool; realised vs predicted per-rung EV.
- Gates: G1-G4; only 26/27 for price_shop_ledger, so replicate with legs_graded mult for 25/26.
- Cost M.

### 6.19 N01 defender-level matchup ratings
- Hypothesis: as-of defender_ratings (shrunk_rating, switch_rate, help_block_rate) of the opposing primary defenders predict the leg residual for points/assists/rebounds beyond team defence rank.
- Data: nba_ref.defender_ratings (2024-11-06..2026-12-19, as_of_date), player_game_log, lineup / starter status for likely matchup.
- As-of: latest rating with as_of_date < slate date.
- Metric: residual by rating tercile, 90% day-block CI, both seasons; placebo = permuted ratings within team-day.
- Gates: G1 first (leg level has power); G2-G4 only if G1 passes.
- Cost M.

### 6.20 A18 top-down possession allocation
- Hypothesis: allocating the book total/spread into team possessions and player shares (top-down) and comparing it with the bottom-up average produces a disagreement that predicts Over/Under residuals.
- Data: game_lines_snapshots morning (spread, total), team_game_log_advanced (pace), four_factors, player_game_log usage/minutes.
- As-of: morning snapshot of the slate date; team pace from games before.
- Metric: residual by sign/size of (top-down - bottom-up) per prop family, 90% CI, both seasons; slip swap if G1 passes.
- Gates: G1-G4.
- Cost M.

## 7. Caveats of this audit
- "Untested" means untested in the 40 log files and ADDENDUM 30-72 verdict lines read; a few older logs (AGENT_FACTORS_LOG probes 1-4, AGENT_EXTRA_LOG rounds 1-5) were read in summary form via their consolidated ADDENDUM73 rows, so an idea close to one of those may have a partial neighbour test (named where I knew of it).
- Edge scores E are judgement calls; the honest range in the logs is +5..+15% ROI with SE +-10, so no brief promises a lift, and several briefs are designed as leg-level gates because slip ROI cannot resolve a 2-5 point effect.
- Data counts come from information_schema and count queries run on 2026-12-22; one per-book count query timed out and was not repeated (book list and row counts per book come from the earlier successful group-by). board_outcomes has a null bookmaker column, so per-book accuracy (B01) must join game-log outcomes, not board_outcomes.
- Online scan: summaries reflect what the fetched pages said (some stored copies); promotional pages are not evidence of edge; the Walsh and Joshi ROI figures are from a one-season NBA odds experiment and a secondary summary page.
- No production table, builder or workflow was changed. Only this file under nba/research/ was written.
