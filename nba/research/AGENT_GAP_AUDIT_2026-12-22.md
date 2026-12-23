# AGENT GAP AUDIT - method-gap audit of the NBA slips research (2026-12-22)

Author: gap auditor agent (Sonnet 5.5). Read-only on production; no builder, workflow or shared-table edit. Web: WebSearch / WebFetch only (no Firecrawl, no Parallel). Nothing here is certified; every "untested" label means "no match in the 40 log files read and no prior-addendum finding", and each such claim carries the check used.

Status of this file: COMPLETE (pushed in stages: stage 1 = sections 0-2, stage 2 = section 3, stage 3 = sections 4-5; sections 6-7 are in the companion file nba/research/AGENT_GAP_AUDIT_2026-12-22_BRIEFS.md because one push is limited to 64 KB).

## 0. Executive summary (what the audit found)

Owner complaint: days of research found little and many alternatives were never looked at. The audit agrees with the second half.

1. One score carries everything. Almost every one of ~150 recorded tests is a veto, demote, boost, rank key, fill key, T threshold or structure layered on the SAME stored leg score (hit_rate_est / hit_rate_d, "hre"), qualified by bucket history. The only independent probability sources ever scored at leg level are: book consensus at the P3 window (ADD35, ADD44, ADD66), a ridge logistic on hre + features (FAC-E6, which "adds no information beyond hre"), Pe20 empirical probability, and minutes ridge (ONL-E5). No log built an independent per-player-game distribution model (minutes x per-minute rate, count/quantile distribution) and scored it against hre and the market on log-loss. RANK-R10 (pre-registered, results not yet posted at read time) is the first round that tries market/game/minutes/opponent/cross-app features as probability sources; ideas that duplicate R10 are marked IN FLIGHT below, not counted as new.
2. Evaluation has too little power. Slip ROI standard error is +-10 to +-15 points per set (ADD73 section 0), 26/27 is ~55 days, hold-outs are ~30 slips, and tie-break order alone moves a baseline by +-5 points (RANK-R2). Most lifts of 2-8 points are therefore undecidable by design. Lower-variance evaluators exist in the DB and were not used for selection: leg-level proper scores on 2.4M graded legs (legs_graded), 1.67M universe legs (prop_universe, to 2026-04-12), and closing-line value. Logs state "CLV NO for 26/27" (ONL-E5, ONL-E7) because nba_score.ud_leg_clv ends 2026-04-12; but nba_market.board_snapshots has label 'close' for 13 books through 2026-12-22 (15.8M rows, verified by query), so a 26/27 CLV evaluator can be rebuilt.
3. Data the logs call missing is present. Verified by query on 2026-12-22: Betr line history (board_snapshots book betr_us_dfs: 178 days, 2025-11-23..2026-06-13, 439,859 window rows; book betr: 54 days, 2026-10-27..2026-12-22) although ADD73 1d / STR-R7 s4 say "no Betr board history"; DraftKings Pick6 lines (book pick6, 656,028 rows, 2025-05-26..2026-06-13) never tested as an app; injury_report_snapshots 1,738,165 rows 2024-10-22..2026-12-23 (both seasons, as-of capable); nba_ref.defender_ratings 127,999 rows 2024-11-06..2026-12-19 with zero mentions in any log read; per-book prop prices from 13 books for both seasons (fanduel 7.6M, draftkings 4.3M, betonlineag 3.9M, bovada 3.2M, williamhill_us 2.4M, fanatics 2.0M, betmgm 2.2M, betrivers 1.4M ...), so per-book accuracy weighting is possible, but every consensus test used an equal-weight mean.
4. Honest-expectation caution. The online scan supports the logs: public modelers and papers report that no independent model reliably beats the closing line (NBA_AI repo; Polymarket-tennis paper arXiv 2612.08019: apparent edge vs a price disappears when conditioned on the price). The realistic edge sources left are (a) app-specific pricing (R12: "the primary's edge is UD lower_payout/regular line pricing"), (b) staleness vs news, (c) lower-variance selection and exposure control, (d) better calibration of the legs we already pick. The ranking in section 5 is built around those; it does not promise the 25-30% target, which no log supports.

Deliverables: section 1 TESTED map (58 rows); section 2 data inventory; section 3 UNTESTED ideas (>=150, with data/DB/cost/priority); section 4 online scan (>=25 cited sources); section 5 top-20 ranking; section 6 dispatch-ready briefs for the top 20; section 7 caveats.

## 1. TESTED map (method family -> what was tested -> verdict -> source)

Source tags as in ADDENDUM73 section 0 (RANK-Rn, STR-Rn, COMP-En, ROI-En, FAC-Rn/En, ONL-En, EXT-Rn). Verdict words are the logs' own. "Honest" = walk-forward. Window: ~145-183 betting days, 26/27 only ~55 days.

### 1.1 Qualification rules and thresholds
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T01 | Owner both-season rule (>=T in 25/26 and 26/27) | strict both-season, pooled n>=60 + 26/27 veto, expanding window, shrunk-per-season (DER=2), BLD0 variants | both-season worst of 3 (UD2 -9.1, UD4 -55.6); pooled wins; no rule beats builder after multiplicity deflation | RANK-R3, R7, R8; COMP-E5 |
| T02 | Threshold T | .52-.61 grids, plateau .54-.56 (UD), .55-.57 (PP); T.57/.59 tiers | T.55 adopted; T.57/.59 SHADOW-strong (selection risk, long droughts) | STR-R5, R10, R12; RANK-R5 |
| T03 | Rank depth RK 2-7 | RK3 vs RK4 vs RK5 | RK3 for UD4 post hoc; UNRESOLVED | COMP-E6, ROI-E5, RANK-R5 |
| T04 | LCB / empirical-Bayes qualification | Wilson LCB, EB k=50/100/200, 29 rules x 5 families | does not beat plain T.55 | STR-R5; RANK-R4 |
| T05 | Smooth qualification, shrinkage of top bins | top-bin shrink b .21-.43 | shadow only | RANK-R3 |
| T06 | Per-prop-line rank bands | 235 PP / 247 UD bands; 10 / 4 positive in both seasons vs 12.9 / 6.2 by chance | no persistence beyond chance | RANK-R8 |
| T07 | Nested choice of rule x T x RK | 108 configs, monthly | nested negative to +6 for UD4/PP5 | RANK-R4, STR-R4, R5 |

### 1.2 Ranking keys, fill keys, trailing
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T08 | hre vs hre x multiplier ("ev"/"sr") rank and fill | many | conflict #1/#10 PARTIAL; ties explain swings | RANK-R3..R5, STR-R6, ROI-E4 |
| T09 | rav / rav_hand_shr rank-average fills | constants in-sample | shadow; deflated +4..+14 | RANK-R5..R8; STR-R6 |
| T10 | Trailing windows t3..t20, season-weighted, per-family windows | PP trWinW, blends, 13 window shapes per prop | helps PP in a leaky first run, honest ~0; per-family windows no gain | RANK-R2, R9; ROI-E3 |
| T11 | evtr5 fill (trailing as fill sort) | positive R5, not reproduced R6 | UNRESOLVED | ROI-E5, E6 |
| T12 | Trailing/decay/Beta methods | none beats the 10-day mean | drop family | ROI-E6 |
| T13 | Calibrated keys: isotonic cal, hier:p (EB), Pe20 blend | cal +9.6 pooled, hier:p +6.3..+16.5, Pe20 w=.1 UD2 +27.0 | SHADOW (UD2 baseline low draw) | ROI-E6..E8; FAC-R5 |
| T14 | Kpl3 bootstrap lower-bound tilt, R2 shrunk rule | UD2 +29.8, UD4 +32.9 in rav fill | SHADOW (hold-out sign gate only) | RANK-R8, R9 |
| T15 | 11 "new ranking techniques" | all REJECT after multiplicity | | RANK-R8 |
| T16 | Season weighting 1/.25/.25/.1 | UD4x3 -10.0 vs placebo -3.1 | reject | FAC-R5 F6 |
| T17 | Multiplier normalisation by season | UD | no gain | RANK-R4 |
| T18 | Per-player residual coefficients (nba_score.player_resid_coef) | in production tables | not re-audited | n/a |

### 1.3 Signals / factors layered on hre (all demote, veto, boost or rerank)
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T19 | Injury / availability | Out+Doubtful veto, Questionable policy, teammate-out as-of and oracle, redistribution factors | veto precision 100% (n=1408), recall 60%; adopted as hygiene, no ROI claim | ONL-E5..E7; EXT-R2..R4 |
| T20 | Late re-check | real and simulated | +0.2..+0.7, CI spans 0 | ONL-E4; EXT; STR-R12 |
| T21 | Minutes projection | ridge PRE MAE 4.88 vs L10 5.10; veto/demote on dm_pre | Over veto SHADOW; Under with higher projected minutes win more (opposite of theory) | ONL-E5; FAC-R3 |
| T22 | Usage shift / on-off usage lift (US1-3) | decayed lift | reject | FAC-E7; ONL-E5 |
| T23 | Referee crew PF/FTA terciles (REF1-3) | from nba_stats.game_officials (post-game crews) | reject / null | FAC-E7; FAC-R5 |
| T24 | Rest, b2b, 3-in-4, density, travel distance, timezone, altitude (TR1-3, TI1-5) | 25/26 + 26/27 | reject; altitude is a UTA artefact | ADD43, ADD46; FAC-E7; ONL-E7 |
| T25 | Pace / total (PT1-3), game-total drop (LM1) | tertiles | reject / shadow-log | FAC-E7; FAC-R4 |
| T26 | Blowout / spread (BL1-2), game-script buckets | closing spread 2,580 games | no positive bucket; Over vetoes in-sample only | ADD42; FAC-E7; ONL-E7 |
| T27 | Home/away venue splits (HA1-2) | | reject | FAC-E7 |
| T28 | Opponent defence rank by prop family (OD1-3), oppdefpos, opp_rebr | | reject / weak shadow | FAC-E7; FAC-R5 |
| T29 | Role change (RC1-2), starter promotion, starter proxies | | reject | FAC-E7; FAC-R3 |
| T30 | Hot/cold, streak, form trend, line persistence | ADD43, ADD66 line persistence | frozen line selection optimistic; WF UD +15.3, PP -5.6 | ADD43; ADD66 |
| T31 | Same-game cap, combo coherence, cross-prop conflict | cap 1 -9.7 | reject | FAC-R5 |
| T32 | Per-leg factor model (L2 logistic, walk-forward, 10 placebos) | leg log-loss worse than hre | no information beyond hre | FAC-E6 |

### 1.4 Market / line information
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T33 | Book consensus rank (cons_edge/gap/p), 216 stacks x 212 days | window snapshot, equal-weight mean, exact-line match | nothing (p_RC .86-.99) | ADD35 |
| T34 | Rung-ladder interpolated edge and skew | UD/PP vs flat breakeven | monotonic, no +EV population | ADD44 |
| T35 | Window->close movement | | predicts outcomes, unknowable at P3 | ADD36, ADD37 |
| T36 | Late-move predictability | |r|<.05 | not predictable | ADD39 |
| T37 | Consensus as strategy at real per-leg multipliers | UD, PP, Fliff, Sleeper | apps price the book edge in; only PP regular EV 1.03 | ADD66 s3b |
| T38 | UD-vs-PP line discrepancy veto | leg-level -10 pts in worst band | SHADOW | ONL-E2 |
| T39 | Cross-app mirror, line shopping, best-EV app | | REJECT (UD always wins the EV choice) | STR-R12 |
| T40 | Line drift build->T-20 | 24 days | no actionable drift | EXT-R6 |
| T41 | RANK-R10 pre-registered: mkt, game, min, opp, xapp, ridge stack, conformal qualification | IN FLIGHT | results not posted at read time | AGENT_RANKING_LOG_ENTRY10_PREREG |

### 1.5 Structure, composition, exposure, stake, volume
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T42 | Sizes 2-6, Power vs Flex, per app | 5,472 + 2,182 + 3,456 + 1,344 configs | UD 2P std + 4F primary; PP 5F shadow; PP 2-4 reject; UD 3F/5F/6F weak | STR-R1..R12 |
| T43 | Mixed ladders, shared-player overlap (<=1), player cap 2 | | adopt as insurance (P3L2G6) | STR-R2..R4; COMP-E6 |
| T44 | Exposure caps player/leg/game, cross-app caps | | neutral insurance | COMP-E1..E6 |
| T45 | Volume ladder, slips/day vs ROI | 3-20/day | pools saturate; ROI ~0 beyond 10/day | STR-R6, R11; COMP-E5 |
| T46 | Day skipping, thin-day skip, board-strength tiers | | not supported (regime artefact) | STR-R2, R9 |
| T47 | Stake: mean-hre scaler, tertile, stake ladders, Kelly, adaptive stake | | no rule supported; Kelly edge too small, use as risk cap only | ROI-E6, E7; STR-R9, R10 |
| T48 | Drawdown / drought Monte Carlo, block bootstrap | | 0.2-0.3u stakes | COMP-E5, E7; STR-R6 |
| T49 | Under-only, Over drop, side balance | | conflicting (#22) | ROI-E7, E8; STR-R11; COMP-E8 |
| T50 | Pairwise leg correlation (UD residuals, same-team, opposing, pair types) | <=1 pt of 27% | negligible, reject as an edge | ONL-E1; COMP-E1 |
| T51 | UD line types (regular / lower / higher), goblin/demon | | exclude higher; goblin 0/38 cells; demon lottery | STR-R5, R12; RANK-R3 |
| T52 | Prediction/hidden-line legs, placeable-only | 54% of UD legs flagged | placeable edge much smaller; unresolved | COMP-E6, E7 |
| T53 | Playoffs | skip playoff days | rule resolved; builder lacks it | STR-R7 |
| T54 | Early-stop / same-night sequencing | | not placeable | STR-R11 |

### 1.6 Calibration, leakage, evaluation hygiene
| # | Family | Tested | Verdict | Source |
|---|---|---|---|---|
| T55 | hre calibration (slope ~0.6, over-confident), leakage audits | PIT audit, as-of rebuild | no leak found; replay-freeze test still open | ROI-E4, E5; RANK-R3 |
| T56 | Multiplicity / Reality Check / SPA / placebo / deflation (-8 pts) | all rounds | best p_RC .12-.18 | ADD31, ADD32, RANK-R5 |
| T57 | Oracle vs real voids (2.5-3.3%/leg), non-oracle evaluator | | oracle overstated 1.4-3.5 pts | ONL-E4; EXT-R1 |
| T58 | Sleeper / Fliff / Betr derived and own-board | 26/27 only | payouts unconfirmed; REJECT/shadow 0 | ADD34, ADD41, ADD47, ADD48; STR-R9..R12 |

## 2. Data inventory (verified by information_schema / count queries on 2026-12-22)

| Table | Rows | Range | Used in logs? | Note |
|---|---|---|---|---|
| nba_research.legs_graded | 2,381,373 | 2024-10-22..2026-12-16 | yes (base) | UD regular only from 2025-06-05; no Betr, no Pick6 |
| nba_research.legs_graded_live | n/a | to 2026-12-21 | yes | union in R8+ |
| nba_market.prop_universe | 1,667,024 | 2024-10-22..2026-04-12 | little | has model_p, result, kind, price_source: whole-universe legs, not only board |
| nba_market.board_snapshots | 35,925,848 | 2024-10-22..2026-12-25 | partly | 13 sportsbooks + DFS apps; labels window 18.2M / close 15.8M / morning 1.13M (26/27 only) |
| nba_market.market_consensus | 4,025,347 | 2024-10-22..2026-12-22 | yes | window to 12-22, close only to 2026-06-13; columns p_over_mean/median/sd, books |
| nba_market.rung_market | 1,221,909 | 2024-10-22..2026-12-22 | ADD44 | alt ladders exist only to 2026-06 |
| nba_market.board_outcomes | 8,891,753 | 2024-10-22..2026-12-21 | partly | no bookmaker value (null) |
| nba_market.game_lines_snapshots | 354,642 | 2024-10-22..2026-12-22 | yes | morning to 12-22; window only to 2026-06-13 |
| nba_market.game_lines_closing | 13,405 | 2024-10-22..2026-06-14 | ADD42 | |
| nba_market.fliff_pickem_board | 84,172 | 2026-10-26..2026-12-22 | yes | |
| nba_market.ud_line_flags | 554,374 | 2026-10-20..2026-12-25 | yes | prediction/hidden flags |
| nba_market.ud_payout_quotes | 269 | 2026-10-21..2026-11-19 | yes | has same_game field |
| nba_daily.injury_report_snapshots | 1,738,165 | 2024-10-22..2026-12-23 | ONL / EXT | official report, ~120 snapshots/day |
| nba_stats.player_game_log (+advanced, scoring, usage) | 88,910 | 2023-10-24..2026-12-21 | yes | 3 seasons |
| nba_stats.player_period_log | 294,723 | 2023-10-24..2026-12-10 | little | quarter box scores: blowout minutes curve possible |
| nba_stats.player_game_starter_status | 108,849 | complete | ONL | |
| nba_stats.game_officials | 12,365 | historical crews | FAC | post-game crews |
| nba_ref.referee_assignments | 1,324 | 2026-10-06..2026-12-22 | no | pre-game assignments, 26/27 only |
| nba_ref.defender_ratings | 127,999 | 2024-11-06..2026-12-19 | NEVER (0 mentions) | as-of ratings, shrunk_rating, switch rate |
| nba_ref.arenas | | | ONL | altitude, timezone |
| as-of profiles: playtype 53,722; shot_quality 38,088; on/off 6,914; tracking 6,864; dvp 8,791 | | 2026-09-26/2026-10-12..2026-12-21 | partly | 26/27 only: cannot satisfy two-season rule |
| nba_team.team_game_log_four_factors / _advanced | 8,248 | 3 seasons | little | pace, ratings |
| nba_score.board_true_hp | 2,076,828 | 2024-10-22..2026-12-22 | ? | model_hp, true_hp, market_hp, dk_p |
| nba_score.price_shop_ledger | 17,502 | 2026-04-10..2026-12-22 | ? | per-app listed/same-line/p x m |
| nba_score.player_ev_disp | | | ? | ev_cv, ev_mean per player-date (volatility) |

Discrepancies between the logs and the DB (all verified): (a) Betr history exists (see 0.3); (b) CLV for 26/27 is rebuildable from board_snapshots 'close'; (c) injury snapshots cover both seasons (EXT-R3 already corrected the older "no 26/27 source"); (d) Pick6 never used.

## 3. UNTESTED candidate ideas (count at the end of the section)

Legend. DB: Y = in the DB for both seasons; P = partial (one season or short window); N = not in DB. Cost: S = one SQL/script run (<1 h), M = one engine script + a few workflow runs (about a day), L = new data feed / pipeline (days). Pri: H / M / L (judged by expected edge x power x cost; see section 5 for the scored top 20). [R10] = overlaps the in-flight RANK-R10 pre-registration, run only after its result is posted. Every idea inherits the gates in section 6.0. "Untested" check: keyword absent from the 40 log files read AND absent from the ADDENDUM 30-72 titles/verdicts; where a close neighbour was tested, it is named.

### 3A. Own probability models and ranking inputs (22)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| A01 | P(X>line) from minutes distribution x EB-shrunk per-minute rate (count model) is better calibrated than hre at the top ranks | player_game_log, usage, starter_status, injury snapshots, game_lines_snapshots morning | Y | M | H |
| A02 | Negative binomial per prop (reb, ast, stl, blk, tov, 3pm) with player-level EB dispersion beats a normal/empirical hre on leg log-loss | player_game_log | Y | M | H |
| A03 | Hurdle / zero-inflated count for blk, stl, 3pm on 0.5/1.5 lines (no model has priced low lines structurally) | player_game_log | Y | M | M |
| A04 | Conway-Maxwell-Poisson captures under-dispersed 3pm / steals better than Poisson/NB | player_game_log | Y | M | L |
| A05 | Points: skew-normal / lognormal mixture with sd tied to minutes and usage beats a symmetric hre | game log, usage | Y | M | M |
| A06 | Quantile GBM (q .05..95) per prop, conformalised (CQR), gives P(over) at every line incl. alt lines | game log + features | Y | M | M |
| A07 | NGBoost / distributional GBM per prop | same | Y | M | L |
| A08 | Void-aware EV: P(play) model (status, starter, minutes, rest) lets qualification drop void-prone legs before ranking (slips with a void: -13.1% vs clean +15.6%, STR-R12) | injury snapshots, starter_status, availability_prior | Y | M | M |
| A09 | Combo props (PRA, PR, PA, RA) priced as sums of jointly simulated components using each player's empirical residual correlation, not as separate hre | game log | Y | M | M |
| A10 | Fantasy-score props from the component distributions | game log | Y | S | L |
| A11 | Beta-binomial EB for FG3% / FT% x attempts distribution prices made-3s and points props | game log (fg3a/fg3m) | Y | M | M |
| A12 | Hierarchical player x opponent x venue partial pooling on per-minute rates (mixed model) | game log, defender_ratings | Y | L | L |
| A13 | Market-anchored residual model: predict (actual - consensus line) with GBM, then convert to probability | market_consensus, features | Y | M | H |
| A14 | Non-linear GBM classifier on (features + consensus p + hd) walk-forward, log-loss graded [R10 uses ridge only] | legs_graded, market_consensus | Y | M | M |
| A15 | Per-player volatility (ev_cv, sd10) x distance of line from mean: low-volatility players are safer at tight lines | player_ev_disp, game log | Y | S | H |
| A16 | Role-conditioned distributions (starter / 6th man / bench) instead of one pooled rate | starter_status | Y | M | M |
| A17 | Lineup-scenario mixture: P(key teammate plays) from injury status -> mixture of with/without conditional distributions | injury snapshots, game log WOWY, availability_prior | Y | M | H |
| A18 | Top-down possession model (spread/total -> team possessions -> player share) vs bottom-up average; the gap is the signal | game_lines_snapshots morning, four_factors | Y | M | M |
| A19 | Ensemble in log-odds space (as NBA_AI) of hre, A01/A02 and market p | all above | Y | M | H |
| A20 | Per-prop x side x line-band learned blend weights optimising log-loss, not slip ROI [R10 stack overlaps] | legs_graded, market_consensus | Y | S | H |
| A21 | Per-minute rate half-life search per stat (rate-level decay, not hit-rate-level; ROI-E6 tested hit-rate decays only) | game log | Y | S | M |
| A22 | Variance of hre error by prop (heteroscedastic calibration): calibration slope differs by prop/side/line-band; fit slope per cell | legs_graded | Y | S | M |

### 3B. Market and line information (24)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| B01 | Per-book accuracy weights (Brier by book x prop) give a better consensus than the equal-weight mean used in every test | board_snapshots close + game log outcomes (13 books) | Y | S | H |
| B02 | Book disagreement (p_over_sd, range of lines) marks uncertain legs: veto high disagreement, boost unanimous | market_consensus.p_over_sd, books | Y | S | M |
| B03 | Devig method matters: power / Shin vs multiplicative vs equal-margin, scored on outcome calibration for two-way props | board_snapshots prices | Y | S | M |
| B04 | Alt-ladder CDF fit (monotone spline, heavy tails) prices any app line, replacing linear logit interpolation [R10 interpolates only] | rung_market (to 2026-06) | P | M | L |
| B05 | Other DFS apps as extra "voters": accuracy of Sleeper / Fliff / Betr / Pick6 lines vs sportsbooks; stale-app lines are the edge, sharp-app lines are information | board_snapshots | Y | S | M |
| B06 | Disagreement index across 5 DFS apps + 13 books (std of normalised lines) as veto/boost | board_snapshots | Y | S | M |
| B07 | Integer-line pushes: legs on integer lines have a push probability and different refund rules; ROI by line decimal and app is untested | legs_graded.line, board_outcomes | Y | S | H |
| B08 | Key-number calibration: hre error as a function of the line value (e.g. 24.5 vs 25.5 points) | legs_graded | Y | S | L |
| B09 | Price asymmetry at the same line (-130/+100 vs -110/-110) carries beyond-devig information | board_snapshots.price | Y | S | M |
| B10 | Number of books posting a market (liquidity) as a confidence weight in qualification | market_consensus.books | Y | S | M |
| B11 | Exchange / prediction-market prices (novig, prophetx) as sharp anchor | board_snapshots (3 weeks Nov 2026) | N | L | L |
| B12 | Morning -> window consensus move as a signal | board_snapshots morning (26/27 only, ~60 days) | P | S | L |
| B13 | Team-total vs sum-of-player-points coherence: sums that exceed team totals flag over-priced Overs | game_lines + consensus | Y | M | M |
| B14 | Cross-market consistency per player (points line vs PRA line vs component lines) at consensus level (apps tested only at line level, 2% coverage) | market_consensus | Y | M | L |
| B15 | App multiplier as a market signal: per-leg multiplier is the app's own probability; deviation of implied app p from consensus p by app and line type | board_snapshots.multiplier, ud_payout_quotes | P | M | M |
| B16 | Vig/hold of the underlying book market as quality of the consensus | board_snapshots price | Y | S | L |
| B17 | Hook vs full-point lines: half-point boundary (x.5) legs priced differently across apps | legs_graded, board_snapshots | Y | S | M |
| B18 | Closing consensus as the evaluation label for all signals (lower variance than W/L) -> see V01 | board_snapshots close | Y (rebuild) | M | H |
| B19 | Sharp-book subset only (fanduel + draftkings + williamhill) vs all books as the probability source | board_snapshots | Y | S | M |
| B20 | Window-time snapshot staleness inside P3: lines at 21:16Z vs the hourly board snapshot at tip-60 (EXT-R5 hourly pulls exist since Dec) | x_board_hourly | P | S | M |
| B21 | Which books lead the move (Granger-style lead/lag among books between window and close) -> weight leaders | board_snapshots window/close | Y | M | M |
| B22 | Line-vs-consensus gap restricted to the same half-point (exact-line only) vs adjusted gap (all tests used exact-line match, so many legs are dropped) | consensus + rung | Y | S | L |
| B23 | Over-price vs Under-price vig asymmetry predicting side bias per prop | board_snapshots | Y | S | L |
| B24 | Consensus calibration by prop x side (is the market itself biased on Unders for pick'em-style props?) | consensus + outcomes | Y | S | M |

### 3C. Leg selection (14)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| C01 | As-of Over source by prop x line type (STR-R11 idea 4): Over-containing slips +26.7 vs Under-only -5.3 contradicts the Over-drop; test Overs as a qualified source, not a drop | legs_graded | Y | S | H |
| C02 | Joint EB shrink across rank neighbours (RANK-R3 idea 3): rank r borrows from r-1/r+1 and from the other side | legs_graded | Y | S | H |
| C03 | Leg-level proper-score screen on ALL 2.4M legs for each signal before any slip test (power 100x slip ROI) | legs_graded, prop_universe | Y | S | H |
| C04 | prop_universe model_p vs hre vs market: three-way log-loss horse race in 25/26 over the whole universe | prop_universe, market_consensus | Y | S | H |
| C05 | Per-player "reliability" priors: players whose own history of beating hre is persistent (player_resid_coef audit) | legs_graded | Y | M | M |
| C06 | Team-level reliability (teams where hre systematically errs: coaching/rotation volatility) | legs_graded + team | Y | S | L |
| C07 | Prop-family allocation limits: cap legs per family per slip (points vs reb/ast vs combos) | composition | Y | S | L |
| C08 | Minimum-minutes floor (L10 minutes >= m) filter by line-to-mean distance | game log | Y | S | M |
| C09 | Line distance in standardised units (|line - mean|/sd) as selection rather than hre bucket | game log | Y | S | M |
| C10 | Exclude legs whose line is a recent-career-high anchor (line set after a spike) | game log, line history | Y | S | M |
| C11 | Under-minutes-risk Overs: legs with high spread blow-out risk AND fragile minutes (sd10) | game log, game lines | Y | M | M |
| C12 | Exclude legs on teams playing the second night of a back-to-back WITH a Q partner (compound conditions; singles rejected) | injury, schedule | Y | S | L |
| C13 | New-prop / new-line-type cold start: shrink toward family prior when n small (26/27-only props lean on Nov-Dec, COMP-E8) | legs_graded | Y | S | M |
| C14 | Selection by predicted slip-level survival (leg void + hit joint) instead of independent leg ranks | A08 + hre | Y | M | M |

### 3D. Slip construction (12)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| D01 | Slip-EV optimiser with empirical joint outcomes (bootstrap days, pair/triple residual covariance by prop pair) instead of greedy fill by sum of leg keys | legs_graded residuals | Y | M | H |
| D02 | Greedy vs exhaustive/beam search over the pool for the max-EV slip under shared-player and cap rules | pool | Y | S | M |
| D03 | Pair selection by empirical copula of leg outcomes by prop-pair and same-game status | legs_graded, ud_payout_quotes same_game | Y | M | M |
| D04 | Rank-position pairing: always pair one top-rank with one mid-rank leg (barbell) vs all-top | pool | Y | S | L |
| D05 | Minimise leg-level downside correlation to exposure: diversify by game script (one leg in a likely blowout, one in a close game) | game lines | Y | S | L |
| D06 | Pair legs by common cause negative covariance (Over + Under of same game total) | pool | Y | S | L |
| D07 | Dynamic pool refill after each slip (adaptive exposure: reduce key of legs already used) - tested as caps only, not as soft penalty on key | pool | Y | S | M |
| D08 | Leave-one-out slip repair: replace the weakest leg by the best unused leg subject to caps | pool | Y | S | L |
| D09 | Slips from different qualification tiers mixed (.59 shallow + .55 deep) with per-tier structure (R12 partial) - systematic grid | pool | Y | S | M |
| D10 | Prop-type-pure slips (all rebounds / all assists) to exploit same-prop calibration | pool | Y | S | L |
| D11 | Multiplier-aware pairing: pair high-mult with low-mult legs for the product-payout apps | per-leg mult | P | M | M |
| D12 | Day-level slip count chosen by pool depth (adaptive n) vs fixed n | pool | Y | S | L |

### 3E. Structures (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| E01 | 2P Standard at very high T on UD (R12: T.59 positive) extended to a smoother T grid .56-.60 and to 3-pick Flex at high T | pool | Y | S | M |
| E02 | Hybrid ladders: 2P + 3F + 4F by day strength measured causally | pool | Y | S | L |
| E03 | Insurance/protected entries (UD) priced vs Flex (4for4: breakeven 16.8% -> 61.6% for insured 3-leg) - formal compare | ud_payout_quotes | P | S | L |
| E04 | Power vs Flex for the same legs on PP at the same T (COMP-E8 PP Power 5 shadow) with real PP payout map | pp_leg_multiplier | P | M | M |
| E05 | Slip size by leg-level hre dispersion: more legs when all are strong | pool | Y | S | L |
| E06 | "Same leg in two structures" overlap vs "different legs per structure" (diversification test) | pool | Y | S | L |
| E07 | Per-app structure derived from the app's break-even per leg (UD 2P/3F break-even ~54-58%) | payout maps | Y | S | L |
| E08 | Sleeper "All-In" vs Classic flex structure (unconfirmed payout; test only after in-app quotes) | in-app | N | L | L |

### 3F. Correlation and hedging between slips (10)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| F01 | Effective number of independent bets per day (same-night serial dependence, STR-R11 idea 3) as the exposure cap | daily pnl | Y | S | H |
| F02 | Slip-level correlation matrix across the day's slips (shared games) and cap by max correlated exposure | slips | Y | S | M |
| F03 | Hedging across apps: opposite sides of the same leg on PP vs UD when lines differ (middle) | board_snapshots | Y | M | L |
| F04 | Game-level cluster exposure: cap by game total points exposure, not by leg count | slips | Y | S | M |
| F05 | Pace-cluster exposure: cap Over legs from the same high-total game | game lines | Y | S | M |
| F06 | Daily-PnL beta to league-wide Under hit rate (day factor) and neutralise with side balance by day | legs_graded | Y | S | M |
| F07 | Day-factor forecasting: does yesterday's Under hit-rate residual predict today's? (ROI-E8: Unders -2..-4.5 pts Dec 13-21) | legs_graded | Y | S | M |
| F08 | Same-player multi-prop correlation (pts+reb+ast of one player) within Power 2 | game log | Y | S | L |
| F09 | Same-team assist/points stack in Power 2 (Stokastic) with payout-reduction accounting | ud_payout_quotes same_game | P | M | L |
| F10 | Joint-day Monte Carlo of the whole portfolio with empirical dependence to set the number of slips by DD target | pnl | Y | S | M |

### 3G. Bankroll and stake (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| G01 | Stake scaled by model uncertainty (conformal/CQR width, p_over_sd) rather than mean hre | A06/B02 | Y | S | H |
| G02 | Multi-slip Kelly with the empirical covariance (Long arXiv 2603.26620 is independent-only; pick'em payouts are non-multiplicative) | pnl | Y | M | M |
| G03 | Risk-of-ruin-targeted stake ladder with regime filter (CUSUM on residual of Unders) | pnl | Y | S | M |
| G04 | Drawdown-triggered de-risking tested walk-forward (ROI-E9 regime throttles tested after the fact) | pnl | Y | S | L |
| G05 | Stake by slip's void exposure | pool | Y | S | L |
| G06 | Stake by app (Betr/Fliff/Sleeper) when payout unconfirmed: cap by break-even scale k* | quotes | P | S | L |
| G07 | Fractional Kelly on 2P Standard safe tiers (R12) | pnl | Y | S | L |
| G08 | Day-bank allocation across tiers (.59/.57/.55) by marginal DD per unit | pnl | Y | S | M |

### 3H. Timing (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| H01 | Morning placement (before news) vs P3 window: stale favourable lines captured early; test on 26/27 morning snapshots | board_snapshots morning | P | M | M |
| H02 | Per-leg placement time = tip - 45 min (post lineup confirmations) | x_online_status | P | M | M |
| H03 | News-triggered rebuild only when a key teammate status changes (event study of lines vs teammate-out) | injury snapshots + lines | Y | M | M |
| H04 | Half-day lag: do UD lines react slower than PP/books to Out news? measure reaction latency by app | board_snapshots hourly | P | M | M |
| H05 | Early-slate vs late-slate performance (first-tip bucket) | legs_graded + calendar | Y | S | L |
| H06 | Weekend / holiday / early-tip slates (28% of slates) have different calibration | calendar | Y | S | M |
| H07 | Build at P3 vs rebuild at T-30 comparison with real boards (EXT: only from 12-22) | final_slips | P | S | L |
| H08 | Window vs close line selection: pick the app whose line has not moved yet (stale-app index) | board_snapshots | Y | M | M |

### 3I. Cross-app (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| I01 | Pick6 (DraftKings) lines as a seventh app and as an extra voter | board_snapshots pick6 | Y | M | M |
| I02 | PP "promo" and Betr boosted multipliers (betr_quote.perfect_boosted, prizepicks_promo rows) as +EV promos | betr_quote, board_snapshots | P | M | M |
| I03 | UD higher/lower-payout ladder of the same player vs consensus implied rung probability | underdog_ladder_history, rung | P | M | M |
| I04 | Leg-level app choice by calibrated EV with per-app multiplier for Sleeper/Fliff (product-of-multipliers; k*=0.8-1.1) | in-app | P | M | M |
| I05 | PP vs UD same-leg line gap as a boost (easier by >=1 line) - ONL-E2: no benefit beyond hre in 25/26 | legs | Y | S | L |
| I06 | Cross-app bankroll: shift stake toward the app with the lowest observed daily-PnL correlation | pnl | Y | S | L |
| I07 | Fliff own-multiplier legs (alt multipliers 1.16-6.37 inflate flat-proxy ROI) priced correctly | fliff board | P | M | M |
| I08 | Sleeper steals Under lead (p .056) revisited with real multipliers | sleeper | P | M | L |

### 3J. Data sources (10)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| J01 | Betr graded history rebuilt for 25/26 from betr_us_dfs lines + game logs (logs claim none) | board_snapshots betr_us_dfs | Y | M | H |
| J02 | Pick6 graded history rebuilt (656k rows) | board_snapshots pick6 | Y | M | M |
| J03 | NBA official L2M / referee assignment feeds (pre-game assignments only 26/27) | nba_ref | P | M | L |
| J04 | Play-by-play derived shot-location/usage by lineup for 25/26 (as-of profiles exist only 26/27) | external | N | L | M |
| J05 | Second Spectrum / tracking hustle stats back-history | external | N | L | L |
| J06 | Rotowire projected minutes / starters feed (ToS risk, shadow only) | external | N | L | M |
| J07 | FanDuel/DraftKings alt-line ladders at P3 for 26/27 (alt ladders end 2026-06) | feed | N | L | M |
| J08 | Closing-line archive build for 26/27 consensus (see V01) | board_snapshots | Y | M | H |
| J09 | Coach/rotation tendencies from period logs (minutes in Q4 by margin) | player_period_log | Y | M | M |
| J10 | Weather/arena/altitude combos | arenas | Y | S | L |

### 3K. Line types (6)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| K01 | Per-player rung choice by max (calibrated p x per-rung multiplier) on UD ladders (price_shop_ledger) | price_shop_ledger, ladders | P | M | M |
| K02 | UD lower_payout line is where the primary's edge lives (R12): characterise by prop and line distance, find sub-pockets with persistent edge | legs_graded | Y | S | H |
| K03 | Demon legs as the Over component in Power with high T (R12: 7 cells positive both seasons, lottery) with block bootstrap | legs_graded | Y | S | L |
| K04 | PP goblin Under legs priced with product payouts (pp_leg_multiplier) | pp_leg_multiplier | P | M | L |
| K05 | Standard vs lower/higher line shift as a probability shifter (the apps' own p) | ud_payout_quotes | P | M | M |
| K06 | Hidden/prediction legs: leg-level evidence they win 74% at mult 1.06 - find placeable equivalents | ud_line_flags | P | S | L |

### 3L. Player archetypes (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| L01 | Floor players (low minutes sd, stable role) vs boom-bust: archetype from 3 seasons of minutes/usage clusters | game log | Y | S | M |
| L02 | Big men rebound Unders after teammate big out (opposite direction) | game log | Y | S | L |
| L03 | Rookies / second-year / age curve in-season trend | players_asof | Y | S | L |
| L04 | Two-way / G-league call-ups and injury replacements | rosters | P | M | L |
| L05 | High-usage guards: assists Under when usage-sharing teammate returns | on/off | Y | S | L |
| L06 | Foul-prone players: PF-per-minute -> early foul trouble minutes risk | game log | Y | S | M |
| L07 | Free-throw-rate archetype: points over/under sensitivity to referee crew (REF1-3 tested at crew tercile only) | officials | Y | S | L |
| L08 | Team role-stability index (lineup continuity from lineup_profile) | lineup_profile | P | M | L |

### 3M. Game-script models (7)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| M01 | Blowout minutes curve per player from period logs (Q4 minutes by margin bucket) feeds A01 | player_period_log, spread | Y | M | H |
| M02 | Team-total / spread / total joint simulation of the game script and player stat conditional distributions | game lines, game log | Y | L | M |
| M03 | Under legs in close-game (small spread, low total) vs blowout (starters sit) | game lines | Y | S | M |
| M04 | Garbage-time rebounds/assists for bench players (Over bench legs in blowouts) | period log | Y | S | M |
| M05 | Overtime probability by spread (extra minutes) as a small Over boost | game lines | Y | S | L |
| M06 | Second-half lines unavailable; derive first-half/second-half distributions from period log for halftime-correlated structure | period log | Y | M | L |
| M07 | Playoff-like intensity games (national TV, rivalry) | calendar | P | M | L |

### 3N. Matchup models (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| N01 | Defender-level matchup ratings (nba_ref.defender_ratings, as-of, 2024-11..) for points/assists per leg | defender_ratings | Y | M | M |
| N02 | Positional True-DvP weighted by minutes-at-position (FantasyLabs) vs our crude oppdefpos | game log + dvp | P | M | L |
| N03 | Opponent-specific stat-allowed index [R10 opp EB k=200 in flight] | game log | Y | M | M |
| N04 | Switch-rate / help-block rate of the opponent for rebounds/blocks | defender_ratings | Y | M | L |
| N05 | Play-type exposure x opponent defensive play-type percentile (26/27 only) | playtype asof | P | M | L |
| N06 | Opponent rim-protection index for big-man points Unders | defender_ratings, blocks | Y | S | L |
| N07 | Opponent 3PA allowed rate vs shooter 3PA rate for 3pm | team logs | Y | S | M |
| N08 | Opponent turnover-forcing pace for guard tov Overs | team four factors | Y | S | L |

### 3O. Referees / officiating (4)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| O01 | Pre-game crew assignments (26/27) with as-of crew PF/FTA from game_officials 3 seasons: only the assigned-crew version is not post-game | referee_assignments, game_officials | P | M | L |
| O02 | Crew x team pair residuals (arXiv 2605.17845: weak) on totals | game_officials | Y | S | L |
| O03 | Crew foul-call volume vs player FT-attempt props | officials, game log | Y | S | L |
| O04 | Lead referee only vs crew mean | officials | Y | S | L |

### 3P. Injuries and rotation (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| P01 | WOWY ridge: per-player rate shifts when each teammate is out (3 seasons of game logs), EB-shrunk, as features for A01/A17 | game log | Y | M | H |
| P02 | Report-time hazard: Questionable status resolves to Out with probability by time-to-tip (use for staged placement) | injury snapshots | Y | S | M |
| P03 | Next-man-up Overs (Action Network "hidden value") measured as-of at the snapshot time | injury, game log | Y | M | M |
| P04 | Multiple stars out (>=2 of top-3 by minutes): non-linear usage effects | injury | Y | S | M |
| P05 | Returning-from-injury minutes restriction as a continuous hazard (TI4 tested a flag) | game log | Y | S | L |
| P06 | Team-level injury load index (sum of missing minutes) vs pace and totals | injury | Y | S | L |
| P07 | Late-scratch base rate (23.5% of sits unlisted) by team/starter/arrival time as leg risk | injury, game log | Y | S | M |
| P08 | Rest-day announced load management patterns (stars on second night, age>=33) | schedule | Y | S | L |

### 3Q. Schedule, travel, rest (5)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| Q01 | Rest differential (team rest minus opponent rest) as a continuous covariate in A01 (arXiv 2112.14649: +0.35 net rating per rest day) | calendar | Y | S | L |
| Q02 | 3-games-in-4-nights team effect on minutes of starters (paper: -1.29 net rating) | calendar | Y | S | L |
| Q03 | West-to-east red-eye / travel-sequence (Charest 2021: away-home -4% per 500 km) | arenas, calendar | Y | S | L |
| Q04 | Back-to-back on the road vs home as a game-level pace/total factor | calendar | Y | S | L |
| Q05 | Season-phase effects (post All-Star, March load management, tanking teams) | calendar | Y | S | M |

### 3R. In-season trends and regression to the mean (8)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| R01 | Regression of recent over-performance: legs whose L10 mean beats season mean by >1 sd regress (Over on spike lines) | game log | Y | S | M |
| R02 | Line stickiness: books anchor on season mean while L10 mean moved - test line-minus-L10 gap by side | game log + lines | Y | S | M |
| R03 | Season-start vs season-end calibration drift of hre (month-of-season) | legs_graded | Y | S | M |
| R04 | Bayesian updating of the day factor (league-wide Under bias) with exponential decay | legs_graded | Y | S | M |
| R05 | Calibration by days-since-last-injury | game log | Y | S | L |
| R06 | Minutes trend vs stat-rate trend decomposition (which one persists) | game log | Y | S | M |
| R07 | Player-specific hit-rate persistence by prop (random-effects variance) | legs_graded | Y | S | M |
| R08 | 3-season-weighted priors for per-minute rates with age adjustment | game log | Y | S | L |

### 3S. Pace and possessions (4)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| S01 | Pace-adjusted per-possession rates replace per-minute rates in A01 | four_factors, advanced | Y | M | M |
| S02 | Matchup pace = f(team pace, opp pace) vs the book total as the pace input | team_game_log_advanced | Y | S | L |
| S03 | Possession share change when a ball-handler is out | game log | Y | M | M |
| S04 | Pace regime by month (rule changes 2026 tweaks per KSL/AP) | team logs | Y | S | L |

### 3T. Evaluation and meta-method (10)
| ID | Hypothesis | Data | DB | Cost | Pri |
|---|---|---|---|---|---|
| V01 | CLV-proxy harness: score every candidate signal by window->close consensus move and by closing-line p (variance 30x lower than W/L); rebuild 26/27 close from board_snapshots | board_snapshots close | Y | M | H |
| V02 | Leg-level proper-score harness (log-loss, Brier, calibration slope) across all legs, paired day-block bootstrap, as the first gate for every signal | legs_graded | Y | S | H |
| V03 | Minimum detectable effect table: ROI MDE for each set given n slips and day clustering; kill tests whose MDE > the target lift | any | Y | S | M |
| V04 | Frozen forward-test registry with pre-registered rule list (R12 idea 1) run on a scheduled task | x_ tables | Y | M | M |
| V05 | Common random numbers for tie-breaks: a deterministic, seed-averaged evaluator (baseline moves +-5 pts with row order) | evaluator | Y | S | H |
| V06 | Nested walk-forward for every adoption (config choice on prior months only) | any | Y | M | M |
| V07 | Selection-bias estimator: simulate the best-of-N procedure on shuffled outcomes to deflate per family size, not a flat -8 | any | Y | S | M |
| V08 | Season-block bootstrap of rank order stability for T/RK plateaus | any | Y | S | L |
| V09 | Out-of-universe test: train on props, test on props never seen in qualification (new-prop cold start) | legs_graded | Y | S | M |
| V10 | Replay-freeze test (conflict #15 still open): replay 5 days with maps frozen | production replay | P | M | M |

Count: 3A 22 + 3B 24 + 3C 14 + 3D 12 + 3E 8 + 3F 10 + 3G 8 + 3H 8 + 3I 8 + 3J 10 + 3K 6 + 3L 8 + 3M 7 + 3N 8 + 3O 4 + 3P 8 + 3Q 5 + 3R 8 + 3S 4 + 3T 10 = 192 ideas (S about 113, M about 70, L about 9).
Seed-expansion check (owner rule: 3 examples -> ~50, 6 -> ~100): the 6 owner families (rankings, trailings, layering, signals, composition, structure) were extended to 192 ideas across 20 families; about 113 of them are "S" cost (one script run).

## 4. Online scan (TASK 2): what sharp bettors, quant blogs, papers and open-source projects use

Method note: WebSearch returned link lists only; every claim below is taken from the fetched page text (29 pages fetched fresh on 2026-12-22, several returned as stored copies as flagged by the fetch tool). Sources 30-43 were read earlier by the ONLINE agent (AGENT_ONLINE_LOG entries 1-5) and are cited from that log, not re-fetched. One fetch (numberfire box-score-distribution question) had no answer content and is excluded. Promotional pages are marked (promo): treat their claims as method descriptions, not evidence.

### 4.1 Source table
| # | Source (URL) | Method / claim extracted | In our system? |
|---|---|---|---|
| 1 | Walrusquant, Negative binomial match prediction (https://walrusquant.github.io/rust-bet-tracker/blog/negative-binomial-match-prediction) | Poisson forces variance = mean; high-scoring sports are over-dispersed; NB adds a dispersion parameter estimated from sample mean/variance; start with Poisson, move to NB if tails are under-estimated | NO (no count/dispersion model in any log) |
| 2 | Long, Optimal Parlay Wagering and Whitrow Asymptotics, arXiv 2603.26620 (https://arxiv.org/html/2603.26620) | Kelly for parlays under INDEPENDENCE: parlay stake = product of per-leg one-event Kelly stakes; a parlay leg that is not +EV alone should not be included; correlation and non-multiplicative pick'em payouts are out of scope | NO (our stakes are flat; correlation handled by caps) |
| 3 | Walrusquant, Devig methods compared (https://walrusquant.github.io/rust-bet-tracker/blog/devig-methods-compared) | Equal-margin, multiplicative (MPTO), Shin, odds-ratio/power, logarithmic; differences <1% in unbalanced markets, Shin pushes favourites/longshots apart | NO (consensus uses one devig; method never scored) |
| 4 | Chanchani, Measuring sportsbook accuracy on NFL props (https://shaanchanchani.github.io/articles/sportsbook-props) | Brier + outcome-distance correlation per book on 12,624 matched props; Pinnacle sharpest, ESPN BET second; power method correlates better than multiplicative (favourite-longshot bias); Brier gaps tiny (~.247-.249), significance uncertain | NO per-book weights (idea B01, B03) |
| 5 | Walsh and Joshi, accuracy vs calibration in sports betting (summary: https://deepai.org/publication/machine-learning-for-sports-betting-should-forecasting-models-be-optimised-for-accuracy-or-calibration ; paper arXiv 2303.06021) | Models selected by calibration earned far higher ROI than models selected by accuracy on NBA odds data (reported average ROI 110% vs 3%, one season) | PARTLY (isotonic/hier calibration used, but model/config selection is by slip ROI, not by calibration/log-loss) |
| 6 | Kingsley Onoh, two-model minutes prediction (https://dev.to/kingsleyonoh/why-i-split-minutes-prediction-into-two-models-instead-of-one-1epj) | Stage A classifier P(play) with synthetic zero rows, stage B regressor on minutes>0; features minutes avg, rest, home, opponent pace, usage, role; minutes dominates every stat target; classifier over-confident for healthy starters | NO (our ridge predicts minutes directly, ONL-E5; no P(play) x minutes split) |
| 7 | NBA_AI repo (https://github.com/NBA-Betting/NBA_AI) | Ridge/XGBoost/MLP/transformer ensemble, log-odds averaging of win probabilities, Brier vs no-vig closing line; author states no model beats the closing line | NO ensemble; consistent with our null results |
| 8 | r/algobetting "Beating books on NBA props" (https://r.enesgenc.dev/r/algobetting/comments/1kf2o9j/beating_books_on_nba_props) | ~1,500 Monte Carlo tests vs -110; regular-season models fail in playoffs (8-15 anecdote); small samples | consistent with playoff skip rule |
| 9 | r/algobetting "NBA betting prediction model" (https://lr.eu.psf.lt/r/algobetting/comments/1hhc0x2/nba_betting_prediction_model) | Commenters: replace simple averages with feature engineering + XGBoost/LightGBM, positional matchup splits, back-to-backs, injuries, minutes projections, player-similarity models, convert projections to probabilities then compare to sharp odds | PARTLY (no GBM probability model, no similarity model) |
| 10 | RotoGrinders ShotQuality prop model (https://rotogrinders.com/grids/shotquality-advanced-analytics-prop-betting-model-4080623) | Simulated outcome distribution per player stat from game environment, defensive matchup, pace/usage, expected minutes; P(clear line) vs implied probability, refreshed every 10 min | NO simulation (tracking/shot-quality as-of data only 26/27) |
| 11 | UBC NBA minutes project (https://zhang-haipeng.github.io/2020/02/10/project-NBA-minutes.html) | LightGBM minutes beats the 5-game-average baseline (MSE 38.2 vs 50.2, R2 .65 vs .55) on 151k rows | PARTLY (ridge only, MAE -4.3%) |
| 12 | DraftKings Network, power of correlation (promo) (https://dknetwork.draftkings.com/?p=159889) | SGP pairs: star points + team-total, scorer points + passer assists; small-sample conditional rates (65% -> 75% over 8 games) | NO joint model; pair residual tests were ~0 (ONL-E1) |
| 13 | Systematic review of ML in sports betting, arXiv 2410.21484 (https://arxiv.org/pdf/2410.21484) | Calibration-optimised models higher profit; Brier/RPS/ROI metrics; fractional Kelly adaptive staking; pitfalls: leakage, small data, frequent retraining; Wilkens: no advantage over bookmaker-implied models | PARTLY |
| 14 | WPI/DraftKings MQP (https://digital.wpi.edu/downloads/s7526g506?locale=zh) | Linear/Lasso/RF/NN for points, assists, rebounds by tier (A/B/C by average points); gains vs mean baseline; baseline had data snooping | NO tiered per-prop models |
| 15 | Stokastic, best PrizePicks alternatives (promo) (https://www.stokastic.com/articles/dfs-strategy/best-prizepicks-alternatives) | Edge = true probability at the offered line (devigged 20+ books, line movement into lock) vs the app's break-even; Sleeper multipliers vary with public action; deposit promos | PARTLY (consensus p at window only; no per-book weighting; promo EV untested) |
| 16 | Bleacher Nation, DFS app payouts (https://www.bleachernation.com/daily-fantasy/2026/05/18/dfs-apps-payouts/) | Pick'em hold 10-20% vs sportsbook props 8-12%; per-leg break-even about 58% for 2-leg 3x and 3-leg 5x; value mainly in player props and promo/boosted picks | consistent with break-even tables |
| 17 | 4for4 SharpStack pick'em optimizer (promo) (https://www.4for4.com/sharpstack/pickem) | Benchmarks every PP/UD/Pick6/Sleeper line against vig-free sharp-book and exchange odds, edge per pick, slip EV; no correlation described | PARTLY (Pick6 never used) |
| 18 | Stephen, Yep, Fain, Modeling player fatigue, arXiv 2112.14649 (https://ar5iv.labs.arxiv.org/html/2112.14649) | Fatigue effect overstated: exertion explains <1%; +0.35 net rating per rest-day advantage; back-to-back no significant effect; 3 games in 4 days -1.29 net rating | consistent with our rest/b2b rejects (TR/TI rules) |
| 19 | FantasyLabs, Enhanced True DvP (https://www.fantasylabs.com/articles/now-in-nba-player-models-an-enhanced-true-dvp/) | DvP measured as points vs salary-implied expectation, weighted by the player's minutes share at each position; future play-type version | PARTLY (oppdefpos is raw positional rank) |
| 20 | Ref Impact Metric, arXiv 2605.17845 (https://arxiv.org/html/2605.17845) | Win-probability swings per foul event; weak relation with foul volume; crew-game associations only | consistent with referee rejects |
| 21 | Statsurge, NBA Monte Carlo game simulator (https://statsurge.substack.com/p/nba-game-simulator-a-monte-carlo) | Possession-level simulation, team tendencies and pace; player correlations only implied; no validation numbers | NO simulation |
| 22 | Stokastic, NBA pick'em correlation (https://www.stokastic.com/articles/dfs-strategy/nba-pickem-correlation-strategy) | Positive: PG assists + scorer points, same-player usage spike lines; negative: top-two scorers; blowout shared downside; PP/UD cut the multiplier for correlated same-team picks; sims carry teammate correlation; no coefficients | PARTLY (ONL-E1 pair tests ~0; ud_payout_quotes has a same_game field) |
| 23 | OddsShopper, make your own NBA projections (https://www.oddsshopper.com/articles/betting-101/how-to-make-your-own-nba-projections) | Minutes drive every stat; override minutes and per-minute rate; blend model with market 100/75-25/50-50; projection treated as a distribution (8.1 mean can still clear 9.5 at 35%) | PARTLY (market blend untested; R10 ridge only) |
| 24 | Action Network, injuries and lines (https://www.actionnetwork.com/education/how-injuries-affect-betting-lines-a-guide-to-market-movement) | Lines move in seconds on star news; secondary-player props are where hidden value sits until books adjust | PARTLY (availability layer; no timed event study) |
| 25 | Bayesian hierarchical EPAA, arXiv 2405.10453 (https://arxiv.org/html/2405.10453v2) | Cluster-based partial pooling of shot selection and accuracy; posterior predictive distributions of points | NO hierarchical per-minute-rate model (hier:p is a calibration shrink only) |
| 26 | Conformalized quantile regression, arXiv 1905.03222 (https://arxiv.org/pdf/1905.03222) | Split-conformal wrapper on quantile regressors: finite-sample coverage, adaptive width under heteroscedasticity | NO (conformal bins in R10 prereg are Mondrian Wilson bounds, not CQR) |
| 27 | Model edge or model miscalibration? arXiv 2612.08019 (https://arxiv.org/pdf/2612.08019) | Edge vs a market price is not evidence the price is wrong; models extremize; recalibration fixes scale not ranking; condition on the current price ("horse race") before claiming edge | NO conditioning-on-price check in our consensus tests |
| 28 | Charest et al., NBA back-to-back travel (https://pmc.ncbi.nlm.nih.gov/articles/PMC8636381) | Away-home back-to-back wins 54%, away-away 39%; each +500 km on trip home -4% win chance; eastward better than westward | partly (ADD46 tested travel; team-level, not player-level) |
| 29 | 4for4, How to win money on pick'em (https://www.4for4.com/2023/preseason/how-win-money-playing-pick-em-sites) | Pick'em lines can lag books by minutes after late injuries; payouts do not vary with over/under; insurance sharply raises break-even; 8.42% vig on a 2-leg UD entry | PARTLY (staleness untestable at P3; insurance E03) |
| 30-43 | Previously read by the ONLINE agent (AGENT_ONLINE_LOG entries 1-5): RotoGrinders "Key inputs in an NBA projection system" and "Accurately predicting minutes"; OddsShopper projections; OddsIndex injury guide; arXiv 2611.34688 (teammate minutes when players are ruled out); Stokastic minutes/usage/pace; deucescracked/Action Network; BettingPros; OddsReference UD strategy; Justin Bales; Rotowire lineup alert timeline; statz.ai CLV guide; nbarefbetting; statsbench blowout rule; Chanchani NFL | Minutes baseline 0.65-0.75 x season + 0.25-0.35 x L5; blowout cut ~1.5% per spread point beyond 7; RotoGrinders weights FPPG 50-55 / minutes 20-25 / usage 15-20 / team total 10-14 / DvP 5-10 / pace 5-10; model/market 50/50 or 75/25 | covered by ONL-E1..E7 except market blend, ladder-implied distributions |

### 4.2 Methods extracted and what is NOT in our system yet
| Method (sources) | In system? | Gap -> idea |
|---|---|---|
| Count/quantile distribution per prop (NB, Poisson, hurdle, CQR) (1, 25, 26, 14, 9) | No | A01-A07, A22 |
| Minutes = P(play) x minutes given play, GBM (6, 11, 23, 30-43) | Ridge on minutes only | A01, A08, A17, M01 |
| Usage / possession share with teammate-out (10, 22, 24, 30-43) | Usage-lift flags (rejected) | P01, S03, A17 |
| Opponent-adjusted rates, minutes-weighted positional DvP (19, 9) | Raw rank DvP | N01-N03 |
| Pace / game environment top-down (10, 21, 30-43) | Pace tertile flags | A18, S01 |
| No-vig market probability, power/Shin, per-book accuracy (3, 4, 15, 17) | Single mean consensus | B01-B03, B19, B21 |
| Model-vs-market blend (23, 7) and calibration-based selection (5, 13) | Partial (R10 ridge) | A14, A19, A20, V02 |
| Condition on price before claiming edge (27) | No | V02, B18 |
| Line movement / CLV as the performance metric (24, 29, 30-43) | Rebuilt only to 2026-04 | V01, J08 |
| Correlation: pair types, payout shading (12, 22) | Residual pair tests ~0 | D01, D03, F09 |
| Kelly with correlation (2, 13) | Flat + MC DD | G02, F01 |
| Stale-line timing after news (24, 29) | Re-check lift ~0 | H01-H04, H08 |
| Fatigue/travel (18, 28) | Rejected flags | Q01-Q05 (low) |
| Referee impact (20) | Rejected flags | O01-O04 (low) |

Findings from the scan that change priorities: (i) every serious public builder either reports no edge vs the close (NBA_AI, Wilkens via the review, source 27) or sells a de-vigged sharp-book comparison (15, 17): consistent with our R12 conclusion that the primary's edge comes from app pricing, so the ranking in section 5 favours calibration, per-book weighting, exposure control and evaluation power over new "signal" vetoes; (ii) fatigue, referee and travel evidence is weak in the literature (18, 20, 28), matching our rejects, so those families are low priority; (iii) minutes is the master variable (6, 11, 23) and the only credible new information is the teammate-out/lineup scenario mixture (A17, P01) and the blowout minutes curve (M01).

## 5. Top-20 untested ideas ranked by (expected edge x data availability / cost)

Scales: Edge E 1-5 (judged against the honest range +5..+15% ROI, SE +-10; E counts lift in leg calibration or risk reduction), Data D 1-5 (5 = in DB both seasons, no build), Cost C = 1 (S), 2 (M), 4 (L). Score = E x D / C. Ties broken by E. R10 overlaps are flagged and gated.

| Rank | ID | Idea | E | D | C | Score |
|---|---|---|---|---|---|---|
| 1 | B01 | Per-book accuracy-weighted consensus (and devig method scoring B03) | 3 | 5 | 1 | 15.0 |
| 2 | C01 | As-of Over source by prop x line type (resolves conflict #22) | 3 | 5 | 1 | 15.0 |
| 3 | A20 | Per-prop learned blend of hre / market / model on log-loss (after R10) | 2 | 5 | 1 | 10.0 |
| 4 | B07 | Integer-line and half-point push structure by app | 2 | 5 | 1 | 10.0 |
| 5 | F01 | Effective-independent-bets exposure cap (frustration control) | 2 | 5 | 1 | 10.0 |
| 6 | C02 | Joint EB shrink across rank neighbours | 2 | 5 | 1 | 10.0 |
| 7 | A15 | Player volatility x line distance | 2 | 5 | 1 | 10.0 |
| 8 | A01 | Minutes x per-minute-rate NB distribution model (+A02) | 4 | 5 | 2 | 10.0 |
| 9 | V01 | CLV-proxy evaluation harness (rebuild 26/27 close) | 4 | 4 | 2 | 8.0 |
| 10 | G01 | Stake by model uncertainty width | 2 | 4 | 1 | 8.0 |
| 11 | D01 | Slip-EV optimiser with empirical joint outcomes | 3 | 5 | 2 | 7.5 |
| 12 | A13 | Market-anchored residual GBM | 3 | 4 | 2 | 6.0 |
| 13 | A17 | Lineup-scenario mixture (WOWY + status probability) | 3 | 4 | 2 | 6.0 |
| 14 | J01 | Betr graded history rebuild from betr_us_dfs lines (+Pick6 J02) | 3 | 4 | 2 | 6.0 |
| 15 | M01 | Blowout minutes curve from player_period_log | 3 | 4 | 2 | 6.0 |
| 16 | D03 | Empirical copula pair selection | 2 | 5 | 2 | 5.0 |
| 17 | A08 | Void-aware EV (P(play) model) before ranking | 2 | 5 | 2 | 5.0 |
| 18 | K01 | Per-player rung choice by calibrated p x multiplier | 3 | 3 | 2 | 4.5 |
| 19 | N01 | Defender-level matchup ratings | 2 | 4 | 2 | 4.0 |
| 20 | A18 | Top-down possession allocation vs bottom-up | 2 | 4 | 2 | 4.0 |

Sequencing note: run V01 and the leg-level harness (V02) first because they raise the power of every later test; run B01, C01, B07, F01, C02, A15 in parallel (all S cost, read-only SQL on existing tables); A01/A13/A17/M01 share one feature build.

## 6. Dispatch-ready briefs for the top 20 and 7. Caveats

See companion file nba/research/AGENT_GAP_AUDIT_2026-12-22_BRIEFS.md (section 6.0 common gates, briefs 6.1-6.20, section 7 caveats). Brief numbering follows the rank order of section 5.
