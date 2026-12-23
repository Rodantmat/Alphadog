# AGENT GAP AUDIT - method-gap audit of the NBA slips research (2026-12-22)

Author: gap auditor agent (Sonnet 5.5). Read-only on production; no builder, workflow or shared-table edit. Web: WebSearch / WebFetch only (no Firecrawl, no Parallel). Nothing here is certified; every "untested" label means "no match in the 40 log files read and no prior-addendum finding", and each such claim carries the check used.

Status of this file: written in 3 stages (stage 1 = sections 0-2, stage 2 = section 3, stage 3 = sections 4-6).

## 0. Executive summary (what the audit found)

Owner complaint: days of research found little and many alternatives were never looked at. The audit agrees with the second half.

1. One score carries everything. Almost every one of ~150 recorded tests is a veto, demote, boost, rank key, fill key, T threshold or structure layered on the SAME stored leg score (hit_rate_est / hit_rate_d, "hre"), qualified by bucket history. The only independent probability sources ever scored at leg level are: book consensus at the P3 window (ADD35, ADD44, ADD66), a ridge logistic on hre + features (FAC-E6, which "adds no information beyond hre"), Pe20 empirical probability, and minutes ridge (ONL-E5). No log built an independent per-player-game distribution model (minutes x per-minute rate, count/quantile distribution) and scored it against hre and the market on log-loss. RANK-R10 (pre-registered, results not yet posted at read time) is the first round that tries market/game/minutes/opponent/cross-app features as probability sources; ideas that duplicate R10 are marked IN FLIGHT below, not counted as new.
2. Evaluation has too little power. Slip ROI standard error is +-10 to +-15 points per set (ADD73 section 0), 26/27 is ~55 days, hold-outs are ~30 slips, and tie-break order alone moves a baseline by +-5 points (RANK-R2). Most lifts of 2-8 points are therefore undecidable by design. Lower-variance evaluators exist in the DB and were not used for selection: leg-level proper scores on 2.4M graded legs (legs_graded), 1.67M universe legs (prop_universe, to 2026-04-12), and closing-line value. Logs state "CLV NO for 26/27" (ONL-E5, ONL-E7) because nba_score.ud_leg_clv ends 2026-04-12; but nba_market.board_snapshots has label 'close' for 13 books through 2026-12-22 (15.8M rows, verified by query), so a 26/27 CLV evaluator can be rebuilt.
3. Data the logs call missing is present. Verified by query on 2026-12-22: Betr line history (board_snapshots book betr_us_dfs: 178 days, 2025-11-23..2026-06-13, 439,859 window rows; book betr: 54 days, 2026-10-27..2026-12-22) although ADD73 1d / STR-R7 s4 say "no Betr board history"; DraftKings Pick6 lines (book pick6, 656,028 rows, 2025-05-26..2026-06-13) never tested as an app; injury_report_snapshots 1,738,165 rows 2024-10-22..2026-12-23 (both seasons, as-of capable); nba_ref.defender_ratings 127,999 rows 2024-11-06..2026-12-19 with zero mentions in any log read; per-book prop prices from 13 books for both seasons (fanduel 7.6M, draftkings 4.3M, betonlineag 3.9M, bovada 3.2M, williamhill_us 2.4M, fanatics 2.0M, betmgm 2.2M, betrivers 1.4M ...), so per-book accuracy weighting is possible, but every consensus test used an equal-weight mean.
4. Honest-expectation caution. The online scan supports the logs: public modelers and papers report that no independent model reliably beats the closing line (NBA_AI repo; Polymarket-tennis paper arXiv 2612.08019: apparent edge vs a price disappears when conditioned on the price). The realistic edge sources left are (a) app-specific pricing (R12: "the primary's edge is UD lower_payout/regular line pricing"), (b) staleness vs news, (c) lower-variance selection and exposure control, (d) better calibration of the legs we already pick. The ranking in section 5 is built around those; it does not promise the 25-30% target, which no log supports.

Deliverables: section 1 TESTED map (58 rows); section 2 data inventory; section 3 UNTESTED ideas (>=150, with data/DB/cost/priority); section 4 online scan (>=25 cited sources); section 5 top-20 ranking; section 6 dispatch-ready briefs for the top 20.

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
