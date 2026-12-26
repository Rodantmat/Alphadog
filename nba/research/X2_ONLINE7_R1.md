# X2 ONLINE7 R1 - exhaustion audit: what has been tried, what the outside world claims, what is left

Date 2026-12-26. NBA only. Read only on all production data. Script for Part 4: `nba/research_x2_online7.py`.

## Answer first

No, not everything had been tried. Five testable gaps were run here (about 460 reported lines, so expect some to look good by chance). Result:

- **Nothing new is electable.** One lead is positive: PrizePicks legs ranked by a price taken from Sleeper and Fliff. It exists only in 2026-27 (no 2025-26 data for those apps, so it cannot meet the two-season rule), it is not measurably better than f2.1, and it rests on `adjusted_odds` legs whose payout factor was never confirmed in the app.
- Low-count line cells, cross-app routing, the skew filter and the weekend split: no gain.
- Exchange prices ranked better than the all-book mean in all five apps over 20 days, none with a profitable interval.
- **The largest thing still untried is free data:** Kalshi and Polymarket player-prop price history, which could test a sharp anchor on 2025-26 and on all of 2026-27. It needs a backfill that was not run here.

## Part 1. Inventory of what was already tried

Sources: the X2_*.md docs in nba/research and X2_PRIOR_WORK_INDEX.md (pre-12-23 work). Rows are grouped from the docs' verdicts; app and season coverage is by doc scope, not re-run here. PP PrizePicks, UD Underdog, SL Sleeper, FL Fliff, BE Betr. "All" seasons means 24-25, 25-26, 26-27 where the app has data (SL and FL: 26-27 only). Quality: proper = out-of-sample with a control; partial = narrow, short, or older pricing; flawed = known defect; never = not run.

| Idea | Family | Apps | Seasons | Result | Quality | Doc (X2_ unless said) |
|---|---|---|---|---|---|---|
| Sportsbook-price anchor baseline, f2.0/f2.1 | ranking | all | all | beats random; no app proven profitable | proper | BASELINE_V2, FINAL2, FINAL_R1 |
| 7 baseline candidates, recalibration per app | ranking | all | all | none better; only SL fantasy Under +26.7 Dec, 1 of 23 | proper | BV23_R1, APPS3_R1, BASE2_R1 |
| Direct outcome ML models and leg rankers | ranking | all | all | 0 of 10 beat the price | proper | MODEL_R1, MLPRED_R1, LEGRANK_R1, DISTILL_R1 |
| Projection, distribution, thin-line models | ranking | all | all | no gain over price | proper | DIST_R1, THIN_R1, THINLINE_R1, PERIOD_R1 |
| Trailing hit rates, streaks, shrinkage, position vs opp, consensus of rankers, season weighting | ranking | PP UD BE | 24-26 | no edge | partial (old pricing) | PRIOR_WORK_INDEX |
| About 40k season-bar configs, atlas bands | ranking/layering | PP UD | 24-26 | in-sample winners fail | flawed (in-sample) | SEASON_BAR_P1-P3, PRIOR_WORK_INDEX |
| Per-book accuracy weights; devig multiplicative vs Shin vs power | pricing | UD keys | 25-26, 26-27 | nil (differences 1e-4 log loss); method does not matter | partial (predates exchange data) | AGENT_GAP_EXEC_LOG B01 |
| Residual features on top of price | signal | all | all | none beats price | proper | RESID_R1 |
| Teammate out/return, blowout, rest, referee, period, fantasy/combos, role change, early season, softest line, correlated pairs (298 cells) | signal | all | all | none above zero | proper | UNTESTED_R1 |
| Pace, total, spread, back to back, travel, day of week, slate size, season stage, DvP, defender ratings, volatility | signal | PP UD BE | 24-26 | hygiene only (injury veto) | partial | PRIOR_WORK_INDEX |
| Low-count defense family (steals/blocks/stocks) | signal | all | all | family loses | proper, pooled not by line | DEFENSE_R1, R6TEST_R1 |
| Minutes upside, availability, minutes oracle | signal | all | all | AUC .59, 0 of 10 rules; oracle +38 to +47 is diagnostic only | proper | MINRISK_R1, AVAIL_R1, R6TEST_R1 |
| Unders in several forms; Betr Unders | signal | all | all | Betr +9.5 test, interval includes zero | proper | UNDER_R1, BETR_UNDER_R1, UNPR_R1 |
| Online ideas: early-exit grading, return from absence, big-underdog starters, low-count Unders, minimum gap, derived lines, low-minute players, arena scorer, star, role, last 3 weeks, line-move model, best line across apps | signal | all | all | none; playoffs is a watch item | proper | R5TEST_R1, R6TEST_R1, ONLINE_R1-R6 |
| Layer cells (250,544; 15 pre-registered) and exclusion gates | layering | all | all | 0 pass; no gate beats ungated above zero | proper | LAYER2_R1, GATES_R1 |
| Player and board profiles; bad-day prediction and skip/cap/stop/hedge policies | layering/risk | all | all | no signal; bad days not predictable | proper | PROFILE_R1, BOARDPROF_R1, BADDAYS_R1 |
| News timing (0 of 368 cells); late injury/starters | timing | all | all | closes 13-29% of the gap, no rule | partial (other agents now) | NEWS_R1, LATE_R1 |
| Entry time; cross-app line divergence | timing | all | all | no help; divergence real but below vig | proper | TIMING_R1 |
| Book moved, app did not | timing | all | all | 54-55% hit, about break-even | proper | SHARPMOVE_R1 |
| Alternate, goblin, demon, non-standard lines | app mechanics | PP UD SL FL | all | nothing survives Holm; 36 of 36 demon cells negative at real quote | partial (quotes are model or small) | ALT_R1, PPMULT_R1, LEADS_R1 |
| New markets; period props | signal | all | 26-27 | nothing survives | partial (short) | NEWMKT_R1, PERIOD_R1 |
| Portfolios, slip counts, exposure caps, rank depth | composition/risk | all | all | edge only in top ~10; no portfolio creates edge | proper | PORT_R1, PORT2_R1, DEPTH_R1 |
| Structures 2-6 Power/Flex, correlation in slips | structure | PP UD BE | all | chosen on 25-26 lose on 26-27 | proper for PP UD BE; SL FL partial | SLIPSIM_R1 |
| Structure rounds R2-R17, composition rounds 1-10 | structure | PP UD | 24-26 | superseded | flawed (in-sample) | PRIOR_WORK_INDEX |
| Fliff 2-pick candidate; UD top10 2-pick | ranking | FL UD | 26-27 (UD all) | FL depends on one model form (independent about -2); UD about +6 unproven | partial | FS_R1, UDV_R1, UD_CANDIDATE, STRESS_R1 |
| Half-point PP top 10; payout quality; Betr certification | app mechanics | PP UD BE | 25-26, 26-27 | PP -0.6 | proper | PPBV (research script), PAYQ_R1, BETR_CERT |
| Settlement, playability, strict prices, payouts, leakage audits | infrastructure | all | all | rules applied | proper | SETTLE_R1, STRICT_R1, APP_RULES_OFFICIAL, LEAKAGE_AUDIT |
| Stake scaling, throttles, drift pause, stops | risk | PP UD | 24-26 | change variance, not edge | partial | PRIOR_WORK_INDEX |
| EV optimiser, pair dependence | structure | PP UD | 24-26 | no lift (other agent re-testing) | partial | PRIOR_WORK_INDEX D01, D03 |
| Cross-app price anchor (other apps' two-sided multipliers) | pricing | - | - | - | never, until Part 4 here | ONLINE_R2/R3 idea only |
| Exchange (Novig/ProphetX) or Pinnacle alone as anchor | pricing | - | - | - | never, until Part 4 here | - |
| Kalshi / Polymarket prop prices | pricing | - | - | - | never (no data stored) | ONLINE idea only |
| Overnight board at app release; minute-level app-lag meter | timing | - | - | - | never | ONLINE idea only |
| Peer-to-peer formats (UD Champions, Rivals, Streaks, Ladders; Fliff contest extra prize; PP group payouts; Betr Group Play); Cash Out | app mechanics | - | - | - | never | - |

## Part 2. Online research (web search and fetch, no paid tools)

Evidence grades: A = graded data with sample and method; B = data but vendor, short or self-selected; C = opinion or method with no results. None of the public sources gives an audited, third-party, NBA pick'em record with intervals.

| Claim | Grade | Source |
|---|---|---|
| NBA props: Novig and Kalshi are the most accurate prices; vendor weights Novig 7, Kalshi 7, DK/ProphetX/Pinnacle 1.4, FanDuel 1 | B | https://upside.tools/research/sharpest-sportsbook-exchange |
| Novig most accurate on 391,679 NBA prop lines; DK and FanDuel lead moves | B | https://oddsfloor.com/sharpest-sportsbooks |
| Median NBA prop margin: Kalshi 2.0, Novig 2.5, ProphetX 2.9, FanDuel 6.1, Pinnacle 7.0, Fliff 9.8 | B | https://betwatch.io/best/nba-player-prop-odds-comparison |
| Pinnacle is not the sharpest on props; use a median of several books | C | https://parlaytools.com |
| Power devig beats multiplicative on biased longshots | A (not props) | https://sciencepublishinggroup.com/article/10.11648/j.ajss.20170506.12 |
| 2025-26: Unders won 51.5% of 147,660 NBA props; threes 53.8%; only threes clear the vig, barely | A- | https://oddsloft.com/research/prop-results |
| 2026-27: 10,838 props, Over 48.7% vs no-vig 49.8%; blocks Over 41.9 vs 46.1, steals 49.8 vs 52.9; points 20-24.5 Over 43.4; threes 2.5 Over 41.4 vs 47.2 | B (vendor, 3-7 weeks) | https://www.koogaprops.com/blog/nba-overs-vs-unders-player-props-graded-data |
| Steals 1.5 Under 68.9% vs 59.9 price; blocks 1.5 Under 61.8 vs 57 | B (315 props) | https://www.koogaprops.com/blog/nba-steals-blocks-props-graded-data |
| 2026 playoffs: Over 45.1% of 3,363 props; 36% in blowouts | A- | https://betwatch.io/blog/nba-playoff-player-props-over-under |
| Kalshi NBA props 2025-26: model adds information (t=13.8) but loses 0.9c per contract after fees | A- (pre-registered) | https://github.com/akilatrades/sports-market-maker/blob/main/docs/nba-model.md |
| Kalshi-priced Overs overpriced by 2.2 points (2,699 props) | B | https://mysports.ai |
| PrizePicks early lines Oct 28-Dec 20 2026: 57.9% on 1,956 picks, 56.4% before any book posted; late prices, projection alone, line chasing, arbitrage failed | B- (self-reported) | https://github.com/ChrisZovko/nba-prop-finder |
| NBA model 61% accuracy, momentum and rare-stat Unders | C (not against break-even) | https://github.com/akshatg10104/prizepicks-ml |
| 18,866 graded picks 56.2%, ROI +3.5 +/-1.4, all sports; Dec -1.1 | B | https://sickfade.com/results/prizepicks |
| +10.46% all-time ROI, Pikkit verified | B- (vendor) | https://autodfs.com |
| Breakevens favour 4-6 legs or UD 3/5 picks; rotate legs | C | https://unabated.com/post/art-and-science-of-dfs-pickem-strategy ; https://establishtherun.com/how-to-beat-pick-em-on-underdog-fantasy |
| Early returns: overs hit 72% when minutes beat median by 3+, 17% when 5 short (oracle information) | B | https://statpro.io |
| Kalshi parlays overpriced against legs | A | https://arxiv.org/abs/2607.14430 |
| Gaussian-copula joint box-score model | A (method) | https://arxiv.org/abs/2611.10152 |
| Separate bets beat parlays when leg win probability is low | A (theory) | UCD working paper WP2026_10 |
| Simultaneous Kelly: shrink by 1/(1+(N-1)rho) | C | oddsgrove / statometrics |
| Apps post NBA lines the evening before, earlier than books | B | https://betwatch.io |
| PP and UD lines differ on 31% of shared props (8% by 1+) | B | https://parlay-api.com |
| Free data: Kalshi public historical markets, trades and 1-minute candles | A (vendor docs) | https://docs.kalshi.com/getting_started/historical_data |
| Free data: Polymarket NBA dataset with 2025-26 and 2026-27 player points/rebounds/assists markets | B | https://huggingface.co/datasets/epinnock/polymarket-nba |
| PrizePicks Reboot and Sleeper injury insurance protect MORE only | A (rules) | https://www.prizepicks.com/reboots |
| Underdog now offers Cash Out on any entry at its own fair price | A (rules) | https://help.underdogsports.com/en/articles/16836437-pick-em-cancel-is-now-cash-out |
| PrizePicks payouts may depend on contest (group) factors | A (rules) | https://www.prizepicks.com/help-center/payouts |
| Operators limit winning accounts and stake sizes | A (rules) | https://help.underdogsports.com/en/articles/10742502 |

Promotions (profit boosts, discounted lines, free entries, Superstar Swipe 20% boost) are real value in public guides but are excluded from every ROI here, as directed.

## Part 3. Gap list, beyond what the four parallel agents are testing

Excluded because other agents are on them: placement-time pricing, correlation-aware slip EV and stacks, late-news windows, goblin/demon/variable-multiplier value legs.

| Rank | Gap | Why it could matter | Testable now? |
|---|---|---|---|
| 1 | Cross-app price anchor (devig the other apps' two-sided multipliers at the same line) | PrizePicks and Betr publish no price; this is a second, independent price on the exact line | Yes, 26-27. Part 4 T1 |
| 2 | Exchange or Pinnacle anchor | Public sources rate Novig/Kalshi sharpest on NBA props | Partly: exchange columns exist only for part of Nov 2026. T2 |
| 3 | Kalshi and Polymarket prop price history | Extends the sharpest anchor to all of 2025-26 and 2026-27; free | Needs a free backfill (Kalshi historical API, Polymarket dataset). Not run |
| 4 | Low-count and high-line cells by exact line | Outside data says steals/blocks/threes/high points Unders are mispriced; here only pooled | Yes, three seasons. T3 |
| 5 | Route each day's legs or slip to the app with the best edge | Never tested as a book-level rule | Yes. T4 |
| 6 | Skew flag (mean above line on count props) and weekend effect | Two public hypotheses never run | Yes. T5 |
| 7 | Overnight board at app release, minute-level app lag | The one public record with a large positive number uses early lines | Needs earlier/denser snapshots than the window snapshot; overlaps agent (a) partly |
| 8 | Contest formats: UD Champions/Rivals/Streaks/Ladders, Fliff extra prize, Betr Group Play, PP group payouts | Payout can exceed fixed tables when the field is weak | No: field results and payouts are not stored; would need entry records |
| 9 | Cash Out as a variance tool | New UD rule | No history of offered prices. It charges a margin, so it cannot add expected ROI without a mispriced offer |
| 10 | Playoff Unders | 2026 playoffs Over 45.1% | Only 25-26 playoffs stored; act in April |
| 11 | Tracking inputs (potential assists, rebound chances, touches) | Not in the price-residual test as a focused set | Partly; low priority after RESID found nothing |
| 12 | Real payout quotes, limits, account risk | Decides what can actually be staked | Not testable from data |

## Part 4. First tests

Method. Legs: regular lines from `x2_legs`; side open (status 1 or not recorded); PrizePicks codes 0 and 3; Betr code 0; no Underdog prediction legs. Settlement `x2_settle_legs`. Ranking is fixed before results are read, one leg per player per day. Flat ROI: PrizePicks and Betr against .5503, Underdog modifier/.5358, Sleeper and Fliff their multiplier. Intervals: 95%, resampling days, 2,000 times. All 2026-27 figures are on test data already read many times. Run: nba-research-run.yml 51898080621.

### T1. Cross-app anchor (2026-27)

Anchor = devigged two-sided Sleeper and Fliff multipliers at the same player, stat and line; an app is never its own anchor.

| App | Random leg | Top 10 by anchor [95%] | Oct-Nov / Dec | Top 10 by f2.1, same legs |
|---|---|---|---|---|
| PrizePicks | -8.4 | +7.7 [+1.1, +14.5] | +6.2 / +10.5 | +2.4 [-4.6, +9.9] |
| Underdog | -6.3 | -1.7 [-8.7, +5.9] | +0.1 / -5.4 | +5.4 [-1.2, +11.8] |
| Sleeper | -11.1 | -4.6 [-10.8, +1.7] | -5.5 / -3.0 | -6.5 [-16.6, +3.1] |
| Fliff | -8.8 | -8.7 [-17.5, -0.5] | -11.4 / -4.2 | -9.4 [-18.3, -0.5] |
| Betr | -10.6 | -2.6 [-10.8, +5.7] | +0.3 / -7.1 | -2.1 [-8.5, +4.2] |

Robustness for PrizePicks (table `nba_research.x2_online7_pp`; 61 days, 610 legs unless said):

| Variant | Hit % | Flat ROI [95%] | ROI if adjusted legs pay 0.95 [95% low] | Oct-Nov / Dec |
|---|---|---|---|---|
| Sleeper + Fliff anchor (no Fliff sportsbook) | 59.6 | +8.2 [+1.3, +15.5] | +3.1 [-3.4] | +6.9 / +10.5 |
| Sleeper only (snapshot about 2 min before PP) | 58.7 | +6.5 [-0.5, +14.1] | +1.4 [-5.2] | +3.3 / +12.7 |
| Fliff only (snapshot about 9 min after PP; 550 legs) | 57.0 | +3.5 [-4.2, +11.4] | -1.5 [-8.8] | +2.3 / +5.4 |
| Legs without `adjusted_odds` (480 legs, mostly More) | 50.3 | -8.2 [-16.7, -0.5] | -8.2 | -10.5 / -3.9 |
| f2.1, same legs | 56.4 | +2.4 [-4.9, +9.7] | -2.5 [-9.5] | -2.6 / +11.9 |
| Blend of f2.1 and anchor | 59.3 | +7.5 [-0.2, +14.7] | +2.4 [-4.9] | +5.8 / +10.6 |

Anchor minus f2.1: [-2.8, +14.7], not distinguishable. 591 of the 610 anchor legs carry `adjusted_odds`. PAYQ_R1 estimated their factor at 1.00 from a thin quote sample. Betr, the closest control (same anchor and break-even), is -2.6.

### Slips, one per day per app and structure, 2026-27 (dollars at PP $5, UD $2, Sleeper $5, Betr $2)

Max DD is the largest fall from a high in cumulative dollars; losing-day run is the most losing days in a row; drought is the most days without a new high. Ranking = anchor:

| Book | ROI % [95%] | Oct-Nov / Dec | Max DD | Losing-day run | Drought (days) | Losing days |
|---|---|---|---|---|---|---|
| PP 2P Power | -2.3 [-36, +31] | -8.0 / +8.6 | $60 | 8 | 53 | 64% |
| PP 3P Power | +50.8 [-11, +120] | +34.4 / +82.1 | $75 | 12 | 24 | 74% |
| PP 3 Flex | +5.7 [-24, +36] | +2.5 / +11.9 | $46 | 5 | 53 | 59% |
| PP 4 Flex | +27.5 [-25, +83] | +8.8 / +63.1 | $59 | 8 | 43 | 62% |
| UD 2P | -24.0 [-56, +9] | -17.8 / -35.7 | $35 | 10 | 60 | 69% |
| UD 3 Flex | -31.2 [-55, -4] | -37.7 / -18.7 | $41 | 6 | 60 | 67% |
| Sleeper 3 Flex | -26.7 [-50, -2] | -18.0 / -43.3 | $82 | 13 | 59 | 70% |
| Betr 4 Flex | -4.6 [-36, +36] | -10.6 / +4.8 | $23 | 4 | 31 | 50% |
| Combined 2P, 5 apps | -16.1 [-35, +4] | -15.3 / -17.6 | $159 | 6 | 57 | 56% |
| Combined 3P, 3 apps | +1.3 [-28, +32] | +4.8 / -5.2 | $109 | 5 | 32 | 59% |
| Combined 3 Flex, 4 apps | -14.0 [-29, 0] | -13.3 / -15.4 | $137 | 6 | 59 | 57% |
| Combined 4 Flex, 4 apps | -6.6 [-29, +16] | -12.4 / +4.1 | $116 | 6 | 52 | 67% |

Control, ranking = f2.1: combined 2P -1.8 (DD $120, run 11, drought 41), 3P -21.6 (DD $172, run 17, drought 61), 3 Flex -5.4 (DD $76, run 6, drought 59), 4 Flex -3.5 (DD $159, run 15, drought 60). PP 3P under f2.1: -5.4. PP rows here include `adjusted_odds` legs at factor 1.00. No Fliff slip figures: same-game pairs have no mapped price and the script did not force separate games.

### T2. Exchange and Pinnacle anchors (same legs, top 10 a day)

| App | Exchange (Nov 1-21, 20 days) | All-book mean, same legs | Pinnacle (Nov 1-8, 7 days) | Mean, same legs |
|---|---|---|---|---|
| PrizePicks | +1.6 [-15, +17] | -0.8 | -8.9 | +9.3 |
| Underdog | +1.2 [-17, +16] | -3.6 | too thin | - |
| Sleeper | -3.8 [-14, +6] | -13.1 | +3.9 | -3.9 |
| Fliff | -0.7 [-16, +12] | -14.7 | +4.0 | -24.9 |
| Betr | +5.8 [-5, +16] | +0.1 | -14.3 | -3.9 |

Exchange is ahead in five of five (same games, so not five independent results), and no interval clears zero. Pinnacle: too short to say anything.

### T3. Low-count and high-line cells (all playable legs, no ranking)

No cell has an interval above zero. Best: blocks 1.5 Under, Betr 25-26 +9.2 [-3.7, +22.4], PrizePicks 25-26 +3.4 [-9.8, +15.2], no 26-27 sample. The public hit rates reproduce on Sleeper and Fliff (steals 1.5 Under 65-66%, blocks 1.5 Under 63-64%) but the multipliers already price them: ROI -3.4 to +0.1. Threes 2.5+ Under 26-27: -6.6 to -10.8. Points 20+ Under: -1.1 to -5.3. The matching Overs are far worse (steals, blocks, stocks Overs mostly -9 to -28): a useful "never pick" list.

### T4. Routing across apps (f2.1 edge)

| Test | 25-26 | 26-27 |
|---|---|---|
| Pooled top 10 across apps | +3.2 [-0.7, +6.8] | -3.8 [-13.5, +6.3] |
| Best single app, top 10 (picked after the fact) | PrizePicks +5.0 [+1.2, +8.6] | Betr +4.1 [-2.3, +10.4] |
| One 2-pick a day in the app with the best model EV | +0.1 [-20, +20]; DD $128, run 12, drought 196 | +30.8 [-46, +126]; DD $60, run 12, drought 20 |
| One 3-pick a day, same rule | +5.3 [-20, +33]; DD $136, run 15, drought 137 | -29.1 [-100, +82]; DD $125, run 25, drought 25 |

Routing adds nothing. In 26-27 the model EV sends the slips to Sleeper and Fliff long prices.

### T5. Skew flag and weekend

Count-stat Unders whose 20-game mean is at or below the line did better than those with mean above it in 9 of 9 app-season groups (gap 1.5 to 18 points). That is the reverse of the public "skew helps the Under" idea. As a filter on the f2.1 PrizePicks top 10 it does nothing (-1.5 points, difference [-4.8, +1.4]). Weekend against Monday-Thursday: no consistent difference.

### Spot check by hand

| Pick | Raw multipliers (More / Less) | Anchor by hand | Stat, result |
|---|---|---|---|
| 10-23 D. Hunter threes 1.5 Less | Sleeper 1.95/1.64; Fliff sportsbook 2.00/1.69 | .543 | 0, win |
| 11-10 S. Hauser points 5.5 More | Sleeper 1.65/1.93; Fliff 1.70/1.95; sportsbook 1.69/2.00 | .539 | 12, win |
| 12-01 B. Hyland reb+ast 5.5 More | Fliff 1.65/2.05 | .554 | 13, win |

All three match the script.

## What to do next

1. Backfill Kalshi historical candles (free public endpoints) and the public Polymarket NBA dataset at the placement time, then re-run T1 and T2 on 2025-26 and 2026-27. This is the one route found that could turn the PrizePicks lead into a two-season test.
2. Read the PrizePicks app payout on a handful of `adjusted_odds` slips. It decides whether the lead is +8 or +3 flat.
3. If (1) is not done: record the anchor ranking beside f2.1 as a shadow column. No production change is justified by this study.

## What could not be done

Overnight and minute-level timing, contest formats (Champions, Rivals, Streaks, group payouts), real limits and payout quotes, 2025-26 for Sleeper and Fliff anchors. Devig method and per-book weights were already settled (AGENT_GAP_EXEC_LOG B01).

## Appendix. SQL behind the PrizePicks robustness table

Pool table (kept): `nba_research.x2_online7_pp`, 11 MB. Built from `x2_legs` (dates from 10-20, regular, not alt) for PrizePicks with status 1 and code 0 or 3; `sl` and `fl` are the side's devigged probability from Sleeper and from Fliff pick'em, p(Under) = (1/mU)/((1/mU)+(1/mO)), More = 1 - that; joined to `x2_settle_legs.status` and `x2_final2_v.p_win`.

```sql
WITH p AS (SELECT *, coalesce((sl+fl)/2, sl, fl) x,
  (side='U' AND prop IN ('threes_made','steals','blocks','stocks','rebounds','assists') AND mean20>line) skew
  FROM nba_research.x2_online7_pp),
v AS (SELECT 'anchor' v, game_date,name_key,prop,status,special,x k FROM p WHERE x IS NOT NULL
  -- other variants: k = sl; k = fl; special=0; k = p_win; k = (p_win+x)/2; k = p_win where skew is not true
  ),
u AS (SELECT DISTINCT ON (v,game_date,name_key) * FROM v ORDER BY v,game_date,name_key,k DESC,prop),
t AS (SELECT *, row_number() OVER (PARTITION BY v,game_date ORDER BY k DESC,name_key) rn FROM u)
SELECT v,game_date, count(*) n, sum(CASE status WHEN 'W' THEN 1/0.5503-1 WHEN 'L' THEN -1 ELSE 0 END) profit
FROM t WHERE rn<=10 AND status IN ('W','L','T','V') GROUP BY 1,2;
-- interval: 2,000 resamples of days (random(), so the last decimal moves between runs)
```
