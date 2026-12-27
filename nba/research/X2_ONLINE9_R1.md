# X2_ONLINE9_R1 - wider online pass for methods not yet tried (ONLINE9, 2026-12-27 UTC)

Online research and document/schema checks only. No model or ROI test was run, no table was written, nothing was bet. Every 'test' below is a proposal. More than 90 distinct web searches (Parallel_Search). Claims from web pages are the authors' own and were not verified on our data.

## Verdict

- 82 ideas. Closed by earlier work: 39. Partly closed (a narrower split is still open): 24. New and testable: 8. New but blocked by missing data or live access: 11.
- Open (new or partly closed) by priority: P1 10, P2 11, P3 11.
- No source showed a verified edge that would by itself clear the owner's bar. The open items are small refinements or unmeasured cells, and 2026-27 has already been read many times, so any pick among them should be fixed on 2024-26 first and then logged forward.
- Closure was checked by regex over extracted X2 docs, the X2_SIG8 script and a few remote greps, not by reading every doc in full. 'New' means no hit was found.

## Data facts checked for this pass

- nba_market.board_snapshots holds sportsbook alternate-line rows in window and close labels on sampled dates of 2024-25, 2025-26 and 2026-27. Morning labels appear on the sampled 2026-27 dates only. No per-book last-update time column (snapshot_ts and fetched_at only).
- No tracking per game, no rotation stints, no news timestamps, no national TV flag (per docs and table list). player_period_log, on/off and shot-zone as-of tables exist.

## 2026 rule and payout items seen online (verify in app before acting)

- PrizePicks payouts help page (dated 2026-12-10 when read) shows Power 3/6/10/20/37.5, some Flex entries paying with three misses, and payouts that can vary with contest factors [S88].
- PrizePicks added Less on demons and goblins from 2026-08-21, on part of the board [S73,S74]. Covered by MULT7_R1.
- Underdog help page (dated 2026-09-25) shows 4-pick Flex top 6x while stored app quotes to 12-23 show 7.2x [S86]. Already known (UDFLEX8, ONLINE_R1); UDFLEX8 says a 6x top tier misses the 45% bar, so the owner's in-app read is still the gate.
- Underdog replaced the two-minute cancel with Cash Out [S81].
- Fliff rules describe an extra prize distributed from a leftover pool in proportion to contest score [S82]. Not in our payout maths.
- NBA officiating: 2026-27 points of emphasis were updated on 12-01 (off-arm push-offs, flopping) [S59].

## Idea table

Status: C closed, P partly closed, N new and testable, B new but blocked. Sources are keys into the list at the end. Priority applies to P and N rows.


### A. Fair price and market structure

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 1 | Pick devig method (multiplicative, additive, power, Shin, worst case) per market | S3,S4 | two-way book prices | yes | compare log loss of each method by prop | C | - | ONLINE7; AGENT_GAP_EXEC_LOG B01: nil |
| 2 | Weight books by their measured sharpness on NBA props | S1,S2,S5 | per-book p | yes (x2_legs p_*) | fit weights on 2024-25, score 2025-26 | C | - | B01, UDBLEND7 |
| 3 | Exchange or prediction market as the anchor (Novig, Kalshi, Polymarket) | S2 | exchange quotes | Kalshi from 2026-01 | anchor gap as ranker | C | - | PMKT7; ONLINE7 |
| 4 | Require 3+ reference books and agreement of at least 2 sharp ones | S5,S6 | n_books, per-book p | yes | ranker restricted to n_books>=3 with same-side agreement | P | P3 | AGENT_GAP R2-3 disagreement; exact gate not seen |
| 5 | Market-width filter: drop a leg when the reference books quote unusually wide vig | S7 | two-way prices per book | yes (board_snapshots price) | median overround by player-prop, test hit minus p by overround tercile | N | P1 | no hit |
| 6 | Leave-one-out consensus: find the single outlier book and follow the rest | S8 | per-book p and line | yes | compare legs where one book is the outlier with the others | P | P3 | AGENT_GAP R2-3; LEADS |
| 7 | Fit each player's full market-implied distribution from multi-book alternate ladders, then price app half-lines from it | S9,S10 | book alternate rows | yes, window+close, all 3 seasons (sampled dates) | fit a monotone CDF per player-prop, rank app legs by its probability against the current p | P | P1 | ALT/ladder gap test 26-27 only; R5TEST 6A/6B derived lines; a fitted multi-book CDF for 2024-26 not seen |
| 8 | Convert a book line to the app's different line with a count model | S11 | line, price, dispersion | yes | residual of converted p vs actual on off-line legs | C | - | R5TEST 6A/6B, DIST_R1 |
| 9 | Freshness filter: ignore a book quote that has not moved while others have | S12,S13 | per-book quote time | no (only snapshot_ts, fetched_at) | proxy: price identical morning to window while consensus moved (26-27 apps and Fliff only) | B | - | no hit |
| 10 | Follow line or price moves | S14 | two snapshots | yes | hit by move direction | C | - | SHARPMOVE, LATEWIN7, SEASON_BAR, ADDENDUM36-39 |
| 11 | Fade big line jumps (2+ points) as overshoot, on the full board rather than candidate pools | S14 | prior-game and current line | yes | on all app main lines, hit of the side opposite a jump of 2+ against the same player's previous line, by season | P | P1 | SIG8 tested line_change as a signal on f2.1 pools only |
| 12 | Half-point drift continues (follow small moves) | S15 | window and close | yes | conditional hit after 0.5 move | C | - | SHARPMOVE, ADDENDUM39 |
| 13 | Price move at unchanged number matters more than number move on low-count props | S14,S16 | two snapshots | yes | devig change at unchanged line | P | P3 | ONLINE_R2 #16; SHARPMOVE moves; unchanged-number split not confirmed |
| 14 | Prop-specific movement rates: trust early prices more on slow-moving props (assists) than fast ones (PRA) | S17 | window and close | yes | per prop, realised edge of window-price signal by that prop's move rate | N | P3 | no hit |
| 15 | React within seconds to injury news before books move | S18,S19 | second-level quotes | no | needs live polling | B | - | NEWS, TIMING |
| 16 | Teammate repricing lag after a late scratch: app legs on teammates not yet moved | S8,S20 | news time, window and close | partly (no news timestamps) | legs where a teammate turned Out between morning and window and the app line did not change (26-27) | P | P2 | NEWS_R1, LATEWIN7; morning-to-window app-unmoved split not confirmed |
| 17 | Post boards early: evening-before or morning prices are softer | S21,S36 | early snapshots | morning 26-27 only | ROI by entry time | C | - | TIMING: no gain; overnight not stored |

### B. Availability, minutes and roles

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 18 | Status-specific play probability for Questionable (stars differ; late listing differs) | S23,S24,S25 | injury status history with publish time | partly (inj_status; timing not confirmed) | play rate and minutes lost by status x minutes tier x listing lead time | P | P2 | RERUN_ONLINE L14 own-status veto; lead-time split not seen |
| 19 | Minutes haircut for players who were Questionable and then play | S26 | inj_status, minutes | yes | residual of Over hit for played-while-Q legs vs others | P | P2 | SIG8 status proxies; R5TEST return tests |
| 20 | Return-from-absence ramp | S27 | games_since_return | yes | Under hit on first games back | C | - | R5TEST 2A/2B, AGENT_GAP R2-6 |
| 21 | Ridge minutes model with blowout term | S28 | logs, spread | yes | minutes error vs min10 | C | - | MINRISK, MLPRED |
| 22 | Two-stage minutes: play/no-play then minutes mixture | S29,S30 | logs, status | yes | log loss of mixture | C | - | THIN minutes mixture, MINRISK |
| 23 | Force team minutes to sum to 240 (water-filling redistribution) | S31,S32 | roster, status | yes | minutes error with constraint | C | - | AVAIL_R1: no help |
| 24 | With/without and on/off usage redistribution | S33,S34 | player logs, outs | yes | shrunk with-without rates | C | - | AVAIL_R1, AGENT_GAP A17 |
| 25 | Lineup-sampling usage from rotation stints (who shares the floor) | S35 | play-by-play stints | no (no lineup/stint table) | would need ingest | B | - | MLPRED: lineup continuity not built |
| 26 | Market-implied minutes: back out minutes from the player's points/rebounds/assists book lines and apply to thin props (steals, turnovers, blocks, threes) | S36 | book lines, per-minute rates | yes | implied_min minus min10 as a ranker feature for thin-prop legs, walk-forward | N | P1 | no hit |
| 27 | Cross-stat tilt: points line above own model also raises shot, FT and turnover expectation (book-informed) | S36 | book line, baseline by prop | yes | add (points_line - baseline)/sd to thin-prop models that lack their own book line | N | P1 | no hit |
| 28 | Coach rest policy and the league participation policy (stars expected to play national TV and Cup games) | S37 | national TV flag, Cup flag | Cup yes (is_cup); TV no | DNP/minutes of stars on Cup vs other games | P | P3 | SIG8 is_cup; TV not stored |
| 29 | 65-game award threshold: eligible stars near the edge play through minor issues late | S37 | games played, minutes >=20 count | yes (player_game_log) | late-season availability and minutes for players within a few games of eligibility | N | P2 | no hit |
| 30 | Contract-year or incentive effects | S38 | contract data | no | would need a contract table | B | - | SIG8 cannot-build list |
| 31 | Revenge / former-team games | S39 | team history | yes | flag | C | - | SIG8 |
| 32 | Tanking and eliminated teams: rotation variance rises late season | S40 | standings as of date | yes (derivable) | minutes sd and Under hit for eliminated vs contending teams after All-Star | P | P2 | SIG8 win pct and post_allstar; elimination status not seen |

### C. Distribution and model

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 33 | Negative binomial / zero-inflated per count stat | S41,S42 | logs | yes | holdout log loss | C | - | DIST_R1, THIN_R1 |
| 34 | Attempts x make-rate (beta-binomial) for threes and free throws | S43 | fg3a, fta | yes | holdout log loss | C | - | THIN_R1 (c) kept |
| 35 | Player-specific dispersion (hierarchical) | S41 | logs | yes | shrunk dispersion per player vs global | P | P3 | PP_PAYOUT_FINDINGS rejected per-player dispersion for pricing; hit-probability version not confirmed |
| 36 | Skew-normal, NGBoost, LightGBM quantile heads | - | features | yes | pinball/log loss vs MLPRED best | P | P3 | DIST_R1 skew-normal tried; MLPRED: NGBoost, quantile objective not built |
| 37 | Full hierarchical Bayesian with player embeddings (NBA2Vec style) | S45 | play-by-play | partly | embedding as feature | P | P3 | MLPRED not built; ONLINE_R6 low priority |
| 38 | Conformal intervals as a bet gate | - | residuals | yes | bet only if interval excludes line | C | - | PRIOR_WORK D16; NBA_COMPASS |
| 39 | Select models by calibration, not accuracy | S47 | predictions | yes | ECE-based model pick | C | - | BV23, UDCAL8, LEGRANK |
| 40 | Logit pooling with extremizing of model, market and anchor | S48 | p sources | yes | fit exponent on 2024-25 | P | P2 | market+baseline blends done (UDBLEND7, AVAIL); extremizing exponent not seen |
| 41 | Online-learned blend weights that update daily | S49,S46 | p sources, outcomes | yes | exponential-weights blend vs fixed blend, day-forward | N | P2 | no hit |
| 42 | Winner's-curse shrinkage: penalise each leg's edge by its uncertainty (few books, short history, high minutes variance) before taking top N | S50,S51 | n_books, gp, sd10, min sd | yes | rank by edge minus k x standard error; choose k on 2024-25 only | N | P1 | ONLINE_R5 recommends; no test found |
| 43 | Possession-level simulator for joint outcomes | S52,S53 | play-by-play | no full PBP | simulate shared possessions | B | - | DIST_R1: no joint Monte Carlo |
| 44 | Gaussian copula across a player's stats | S54 | marginals | yes | combo log loss | C | - | ONLINE_R2/R4, BASE2 |
| 45 | Potential assists, rebound chances, touches as opportunity inputs | S55,S56 | tracking per game | no (season profiles only) | per-game opportunity rates | B | - | ONLINE_R6, LATE_R1 |
| 46 | Teammate shooting quality multiplies assist chances (who is on court to finish) | S57 | teammate fg%, outs | yes | assist residual vs expected make rate of available teammates | P | P2 | AGENT_GAP A17/AVAIL used vacated assists; make-rate weighting not seen |
| 47 | Regress shooting luck: recent makes far above attempts-based expectation fade | S58 | fg3a, fga, pct | yes | Under hit when l10 fg3% is far above season | C | - | SIG8 shooting signals, TRAIL8 |
| 48 | Whistle or points-of-emphasis regime (Dec 1 update, scoring down vs last season): refit level by stat before trusting old bias | S59,S60 | league per-game rates by week | yes | rolling league env ratio as offset; hit bias before vs after Dec 1 | P | P1 | league scoring-level drift was not tested as a Dec 1 break (no hit) |

### D. Game context

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 49 | Blowout risk by role | S61,S62 | spread | yes | minutes and hit by spread x role | C | - | SIG8, UNTESTED |
| 50 | Implied team total | S63 | spread,total | yes | feature | C | - | SIG8, AGENT_GAP A18 |
| 51 | Team reconciliation: sum of book player-point lines vs implied team total; when the sum is high, lean Under on that team | S64 | all player lines, game lines | yes | ratio per team-game, test Under hit by ratio quintile | N | P1 | no hit |
| 52 | Defence vs position | S65 | dvp | yes | signal | C | - | DEFENSE_R1, SIG8 |
| 53 | Altitude, travel, time zone, jet lag | S66 | schedule | yes | signal | C | - | SIG8, ADDENDUM46 |
| 54 | Teammate correlation rises in blowouts; choose stacks by spread | S67 | outcomes, spread | yes | pair lift by spread | C | - | CORR7 |

### E. Known app biases

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 55 | Unders beat Overs on stars | S68 | side, player tier | yes | hit by side x tier | C | - | R6TEST, UNDER_R1 |
| 56 | Steals/blocks 0.5: Under for low-minute players | S69 | minutes, line | yes | cell hit | C | - | R6TEST low-minute Under |
| 57 | PRA priced inconsistently with its parts on the same app | S70,S71 | same-player lines | yes | PRA line minus sum of part lines; hit by gap sign | P | P1 | BASE2 combos, R5TEST derived lines; same-app internal-consistency gap not confirmed |
| 58 | Fantasy-score line vs weighted component lines on the same app | S72 | fantasy and part lines | yes | gap sign test | P | P2 | APPS3 S5 fantasy; internal gap not confirmed |
| 59 | Demon/goblin Less side | S73,S74 | special legs, side | yes (26-27 special 1/2 side U) | hit x price | C | - | MULT7_R1 |
| 60 | Period (1Q/1H) props | S28 | period log | yes | cell hit | C | - | PERIOD_R1, THINLINE |
| 61 | Round-number or half-line shading (x.5 vs whole, milestone numbers 20/25/30) | S9 | line value | yes | hit minus p at lines just under/over round numbers | P | P3 | SIG8 line_level/line_half; round-number bins not seen |

### F. Slip construction, staking, payouts

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 62 | Correlated-pair exploitation on apps that pay independent | S75 | pair outcomes | yes | pair lift | C | - | CORR7, SLIPSIM, NBA_COMPASS 25d |
| 63 | Optimal leg count and Flex vs Power | S76,S77 | payout tables | yes | ROI by structure | C | - | STRUCT8, SIG8, BADDAYS |
| 64 | Parlay-aware Kelly (mixed-integer or simultaneous) | S78 | slip outcomes | yes | growth vs flat | P | P3 | ONLINE_R2 #32, PORT2; MIP version not seen |
| 65 | Risk-constrained Kelly for stake by drawdown limit | S79 | slip returns | yes | max drawdown vs flat | P | P3 | ONLINE_R2 listed; result not confirmed. Stakes are fixed by owner |
| 66 | Hedge the last leg on another app or book | S75 | live quotes | no live | locked profit maths | C | - | BADDAYS_R1 |
| 67 | Same edge leg spread across apps to dodge limits and reduce variance | S80 | candidate lists | yes | portfolio sim | C | - | PORT, PORT2, caps docs |
| 68 | Underdog Cash Out as a variance tool | S81 | cash-out offers | no | needs in-app values | B | - | ONLINE7 |
| 69 | Fliff contest extra prize (leftover pool shared by contest score) adds EV beyond the table | S82 | settled entries | no | owner logs contest score and extra prize on each entry | B | - | ONLINE7 listed, never tested |
| 70 | Sleeper pool prize (top score gets 100x) | S83 | pool results | no | log entries | B | - | NBA_MULTIPLIERS: small value |
| 71 | Peer formats (UD Champions, Streaks, Ladders; Betr group) with weak fields | - | field results | no | log paid places | B | - | ONLINE7 |
| 72 | Betr Edge/Anchor/Discount and Edge Combo pricing | S85 | multipliers | partly | edge x mult | C | - | BETRTAB8, BETR_UNDER (promos excluded) |
| 73 | Underdog Flex-4 top tier: help page shows 6x, stored app quotes show 7.2x | S86,S87 | in-app quote | quotes to 12-23 | re-read in app before electing | C | - | UDFLEX8, ONLINE_R1; still an owner in-app read |
| 74 | PrizePicks payout can depend on contest factors / multiplier tiers (help page updated 12-10) | S88 | quotes per slip | some | log quoted multiplier per slip and compare with table | P | P1 | PAYQ, PPMULT; forward quote log still needed |
| 75 | 2-pick Flex on PrizePicks | S89 | payout table | yes | ROI | C | - | NBA_COMPASS 26: negative |

### G. Practitioner playbooks

| # | idea | src | data | stored? | one-sentence test | st | pri | docs |
|---|---|---|---|---|---|---|---|---|
| 76 | Component box-count projection (minutes then 14 counts, trees + nets) with daily rule updates | S36 | logs, lines | yes | rebuild | C | - | MODEL, MLPRED, LEGRANK, BASE |
| 77 | Use morning PrizePicks lines before books post | S36 | morning board, book post time | 26-27 morning | hit of legs with no book quote yet at morning | P | P2 | TIMING morning; no-book-yet subset not confirmed |
| 78 | Gate on minutes stability (recent swing above 4 minutes) | SX | min5 vs min10 | yes | filter | C | - | SIG8, MINRISK |
| 79 | Track CLV as the promotion rule for paper slips | S3 | close price | yes | CLV vs later ROI by strategy | P | P2 | CLV noted in docs; as a promotion gate not confirmed |
| 80 | Flags first seen close to tip differ from early flags in quality | S3 | first-seen time | no (3 labels) | proxy by label | C | - | TIMING, LATE |
| 81 | Kalshi under-reacts to large in-game shocks | S90 | in-game quotes | no | not pre-game | B | - | no hit |
| 82 | Hot-hand salience: public overbuys recent streaks | S90 | hr5 | yes | fade | C | - | TRAIL8, SIG8 hot_over |

## Suggested order (stored data only, pre-register on 2024-26)

1. Uncertainty-penalised ranking (winner's curse): one tuning constant, chosen on 2024-25.
1. Market-width filter on reference books.
1. Multi-book alternate-ladder distribution as the fair price for app half-lines.
1. Market-implied minutes and cross-stat tilt for props with thin book coverage.
1. Team sum of player points lines against implied team total.
1. Same-app internal consistency (PRA against parts, fantasy against parts).
1. Full-board line-jump fade, and a before/after 12-01 level check.
1. Forward logs only: PrizePicks quoted multiplier per slip and Fliff extra prize per entry.

## Sources

- S1 Sharpest Sportsbooks 2026: Ranked on Real Dat - https://oddsfloor.com/sharpest-sportsbooks
- S2 The Sharpest Sportsbook and Exchange, Graded - https://upside.tools/research/sharpest-sportsbook-exchange
- S3 Research Report December 2026 - https://www.oddscouter.com/research/sportsbook-accuracy-devig-ev-2026-12
- S4 How to Devig a Player Prop: Two-Way Prices, A - https://parlaytools.com/articles/devig-player-prop-alt-lines-sharp-book
- S5 Use Multi-Book Devigs and Custom Weighting to - https://help.outlier.bet/en/articles/11011706-use-multi-book-devigs-and-custom-weighting-to-increase-your-roi
- S6 How It Works: +EV & De-Vigging Guide | Fair L - https://fairlinesports.com/guide
- S7 How Much Vig Is on NBA Player Props? | Steeza - https://steezanomics.com/learn/how-much-does-an-nba-player-prop-cost-you
- S8 NFL player props: do books overprice overs? — - https://moneydawg.io/research/backtests~nfl_props_bias~FINDINGS.md
- S9 Alternate lines: pricing, probability steps - https://oddsgrove.com/guides/odds-math/alternate-lines-pricing-and-vig-curves/
- S10 PropLine API Docs — Player Props & Odds API - https://prop-line.com/docs
- S11 PreciseAPI | How to Pull Player Props Data - https://preciseapi.com/blog/player-props-data-guide
- S12 Methodology — Lakeshore Edge - https://www.lakeshore-edge.com/methodology
- S13 Detecting Stale Sportsbook Lines: The Three T - https://parlay-api.com/blog/detecting-stale-sportsbook-lines-2026-05-19
- S14 Player Prop Line Moves: What 1,803 Graded Pro - https://www.koogaprops.com/blog/player-prop-line-moves-graded-data
- S15 Does line movement mean anything? | The Lab - https://sportsedgemodel.com/lab/does-line-movement-mean-anything
- S16 How Much Player Prop Lines Move Before the Ga - https://www.probetrics.com/studies/prop-line-movement
- S17 Which NBA Prop Lines Move Most Before Tip-Off - https://dunkapi.com/blog/nba-prop-line-movement-2026-27
- S18 NBA Injury News: How Fast Sportsbooks Actuall - https://www.smartstake.app/learn/nba-injury-news-line-movement
- S19 Stale lines: NBA props every 30 seconds in th - https://github.com/imthomasgg/linesmith/pull/92
- S20 What Actually Moves NBA Player Props? | ET Pa - https://www.etparlays.com/learn/nba-what-moves-player-props
- S21 When Do Betting Lines Come Out? NFL, NBA, NHL - https://gamelens.ai/blog/when-do-betting-lines-come-out
- S23 How often do questionable NBA players play? - https://seamfantasy.com/articles/how-often-do-questionable-nba-players-play
- S24 How Often Do Questionable Players Play in the - https://isheplayingtonight.com/nba-injuries/questionable-play-rate
- S25 NBA injury report analysis: what questionable - https://fivevsfive.com/analysis
- S26 When an NBA Player Listed “Questionable” Play - https://mysports.ai/en/research/nba-questionable-players-minutes
- S27 NBA Minutes Projections: Why Points Props Fol - https://www.statpro.io/blog/nba-minutes-projection
- S28 Fourth & Value — NBA Forecasting and Market P - https://fourthandvalue.com/research/nba-forecasting-and-market-pricing.html
- S29 Why I Split Minutes Prediction Into Two Model - https://www.kingsleyonoh.com/journal/nba-scenario-engine-usage-vacuum-modeling
- S30 How PropSims NBA Projections Are Made | PropS - https://propsims.com/methodology/nba
- S31 feat(projection): baseline, water-filling min - https://github.com/ttmuangkeo/courtside/pull/11
- S32 Model NBA player minutes, injuries and oppone - https://github.com/kyleskom/NBA-Machine-Learning-Sports-Betting/pull/528
- S33 NBA on/off calculator: any lineup, with or wi - https://hoopsnightly.com/on-off
- S34 NBA Usage Shock: Player Stats With and Withou - https://statyx.io/nba-props/usage-shock
- S35 court-vision/docs/models/possession-simulator - https://github.com/neeljshah/court-vision/blob/master/docs/models/possession-simulators.md
- S36 GitHub - ChrisZovko/nba-prop-finder · GitHub - https://github.com/ChrisZovko/nba-prop-finder
- S37 NBA Player Availability and Rest Rules: Parti - https://hermesstats.com/en/guides/nba-player-rest-availability-policy
- S38 Pump-Faking the Effort? Evidence from NBA Pla - https://papers.ssrn.com/sol3/Delivery.cfm?abstractid=3791435
- S39 Garbage Time and Blowouts: What They Do to Pr - https://www.goatedbets.com/garbage-time-blowouts-study
- S40 Exploring tanking strategies in the NBA: an e - https://www.tandfonline.com/doi/full/10.1080/14413523.2021.1970972
- S41 Predicting Sensational Stats, pt 3 - Binomial - https://www.binomialbasketball.com/p/predicting-sensational-stats-pt-3
- S42 Basics in Negative Binomial Regression: Predi - https://squared2020.com/2017/08/20/basics-in-negative-binomial-regression-predicting-three-point-field-goal-percentages
- S43 Building a Bayesian Sports Betting Model: Par - https://analytics.bet/articles/building-a-bayesian-model-part-4
- S45 NBA2Vec: Dense Feature Representations of NBA - https://arxiv.org/html/2302.13386v1
- S46 Bayesian Ensembling: Insights from Online Opt - https://arxiv.org/pdf/2505.15638
- S47 Machine learning for sports betting: Should m - https://www.sciencedirect.com/science/article/pii/S266682702400015X
- S48 Combining multiple probability predictions us - https://www.sciencedirect.com/science/article/pii/S0169207013001635
- S49 CRPS Learning - https://arxiv.org/html/2102.00968v3
- S50 The Optimizer's Curse - James E. Smith - https://jimsmith.host.dartmouth.edu/wp-content/uploads/2022/04/The_Optimizers_Curse.pdf
- S51 A flexible defense against the winner’s curse - https://projecteuclid.org/journals/annals-of-statistics/volume-53/issue-6/A-flexible-defense-against-the-winners-curse/10.1214/25-AOS2553.short
- S52 How a Possession Simulator Thinks | CourtVisi - https://neeljshah.github.io/court-vision/analytics/explainers/how-a-possession-simulator-thinks
- S53 NBA Play by Play Simulation | SinkOrSim White - https://www.sinkorsim.ai/white-papers/pbp-nba-simulation
- S54 Modeling the Joint Distribution of Box Score - https://arxiv.org/html/2611.10152v2
- S55 How to Research NBA Rebounds Props | StatPro - https://www.statpro.io/blog/nba-rebounds-props
- S56 nba rebound and assist props - https://slateline.co/articles/nba-rebound-and-assist-props
- S57 NBA Assists Props: Potential Assists, Teammat - https://www.propsedge.io/blog/nba-assists-props
- S58 NBA Threes Props: Attempts, Shooting Luck and - https://www.propsedge.io/blog/nba-three-pointers-props
- S59 Update: 2026-27 Points of Emphasis | NBA Offi - https://official.nba.com/update-2026-27-points-of-emphasis
- S60 NBA Total Points: Average, Over/Under Rates a - https://verdecto.com/guides/nba-total-points-average-how-often-over-under-each-line-overtime-frequency-2026-27-betting-rules
- S61 NBA Blowout Risk and Player Props: 10,366 Gra - https://www.koogaprops.com/blog/nba-blowout-risk-player-props
- S62 Blowout risk in NBA player props: 1,230 games - https://www.projectpunt.com/blog/blowout-risk-counted
- S63 How to Calculate NBA Implied Team Totals From - https://matchstat.com/predictions-tips/nba-implied-team-totals-spread
- S64 NBA Projection Model & Player Grade Methodolo - https://sideline-scouts.com/methodology
- S65 Does NBA Defense vs Position Matter for Props - https://steezanomics.com/learn/does-defense-vs-position-matter-for-nba-props
- S66 Scoring Benefits to Eastward Travel in the NB - https://journals.sagepub.com/doi/10.1177/15270025221100202
- S67 NBA DFS Correlation: 3 Seasons, 500,000 Pairs - https://kindoflost.com/2026/09/nba-dfs-correlation-measured
- S68 NBA Overs vs Unders: What 10,838 Graded Props - https://www.koogaprops.com/blog/nba-overs-vs-unders-player-props-graded-data
- S69 NBA Steals and Blocks Props: What 2,007 Grade - https://www.koogaprops.com/blog/nba-steals-blocks-props-graded-data
- S70 pra betting nba combo props - https://betbank.ai/articles/pra-betting-nba-combo-props
- S71 NBA Points vs PRA Combo Props: What 6,195 Gra - https://www.koogaprops.com/blog/nba-points-vs-pra-combo-props-graded-data
- S72 prizepicks nba fantasy score - https://slateline.co/articles/prizepicks-nba-fantasy-score
- S73 Demons and Goblins, Explained: Less Picks Are - https://www.prizepicks.com/playbook-article/demons-and-goblins-explained-less-picks-new-feature
- S74 prizepicks goblins and demons - https://slateline.co/articles/prizepicks-goblins-and-demons
- S75 PrizePicks Optimizer: How to Build the Best S - https://www.propsedge.io/blog/prizepicks-optimizer-how-to-build-the-best-slip
- S76 The Parlay Puzzle: Expected Utility and Multi - https://www.ucd.ie/economics/t4media/WP2026_10.pdf
- S77 NBA PrizePicks Math: Break-Even Rates and Wha - https://parlayledger.com/guides/nba-prizepicks-break-even-math
- S78 Optimal Parlay Wagering and Whitrow Asymptoti - https://arxiv.org/html/2603.26620v1
- S79 Optimal sports betting strategies in practice - https://arxiv.org/html/2107.08827v1
- S80 Pick’em Restrictions - Limited Player | Under - https://help.underdogsports.com/en/articles/10993883-pick-em-restrictions-limited-player
- S81 Pick'em Cancel Is Now Cash Out | Underdog Spo - https://help.underdogsports.com/en/articles/16836437-pick-em-cancel-is-now-cash-out
- S82 Fliff Pick’Em Rules - https://www.getfliff.com/fliff-pickem-contest-rules
- S83 Sleeper Player Picks Rules | Sleeper Support - https://support.sleeper.com/en/articles/9047931-sleeper-player-picks-rules
- S85 Betr Picks Pick Types | Betr Help Center - https://help.betr.app/en/articles/10966853-betr-picks-pick-types
- S86 Pick'em Standard & Flex Entry Payouts | Under - https://help.underdogsports.com/en/articles/13780101-winnings-and-payouts
- S87 Pick'em Flex - Flexed Payouts | Underdog Spor - https://help.underdogsports.com/en/articles/13161362-pick-em-flex-flexed-payouts
- S88 Payouts - https://www.prizepicks.com/help-center/payouts
- S89 Introducing 2-Pick Flex Plays on PrizePicks - https://prizepicks.com/playbook-article/2-pick-flex-plays-on-prizepicks-hit-one-pick-get-paid
- S90 Underreaction, salience, and hot-hand beliefs - https://www.sciencedirect.com/science/article/abs/pii/S2214635026001218
- SX GitHub - 1akashkalita/SportsEdge: Unattended - https://github.com/1akashkalita/SportsEdge
