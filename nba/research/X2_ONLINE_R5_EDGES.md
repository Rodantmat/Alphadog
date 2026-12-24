# X2 ONLINE R5 - EDGES BRIEF (2026-12-24)

Online research only. Extends R1-R4; does not repeat their payout tables. All numbers below are as published by the source; none was re-computed on our data unless marked "our calc". Several pages were read as excerpts or tool summaries, so re-open a source before building on an exact figure. "Vendor" = a company selling picks or data (conflict of interest, no audit).

## 0. Read this first

1. California risk (owner lives in CA). The CA Attorney General's opinion 23-1001 (July 2025) calls pick'em illegal betting, and on 2026-12-21 the AG sued DraftKings and warned other DFS operators. Operators still list CA as available. Access can change without notice. Sources: https://oag.ca.gov/news/press-releases/attorney-general-bonta-sues-draftkings-operating-illegal-sports-gambling ; https://sbcamericas.com/2026/12/21/california-draftkings-dfs-lawsuit ; https://californiasportsbooks.com/apps . Confidence: high on the lawsuit, unknown on timing for each app.
2. 25-30 slips a day is not supported by the evidence (see Q4 and section C).
3. The new NBA sportsbook restrictions (Q1) may or may not apply to pick'em apps. Check in-app.

## Q1. The Under bias

### Size
| Source (type) | Sample | Over hit rate | Note |
|---|---|---|---|
| DunkAPI https://dunkapi.com/research/nba-player-prop-over-rates-by-market (vendor) | 2026-27 to 12-03; pts n=4512 | pts 48.4, reb 48.1, ast 48.6, 3PM 47.1 | books' no-vig over 49.8/49.1/49.0/47.9 |
| Steezanomics https://steezanomics.com/learn/how-often-do-nba-player-prop-overs-hit (vendor) | 36,695 lines 2026-27 | 48.2 | already in R2 |
| Oddsloft https://oddsloft.com/research/market/2026-10 (vendor) | 8,309, Oct 2026 | 47.4 | unders: ast 54.9, PRA 54.7, 3PM 54.3, P+A 53.3, pts 51.5, reb 50.3 |
| Oddsloft https://oddsloft.com/research/prop-results (vendor) | 147,660, 2025-26 | about 48.5 | unders 3PM 53.8, rest 50.7-51.7; break-even per side about 53.3-53.5 |
| fantasysportsedge https://fantasysportsedge.com/research/prop-overs-hit-rate (vendor, gives CI) | 44,919 NBA | 47.4 vs 49.1 priced (-1.7, CI -2.5 to -0.9) | worst at +131 or longer (-2.5) |
| vigged https://vigged.com/learn/nba-prop-overs (vendor) | n/a | 48.0 vs 49.4 | blind Unders still lose |
| LFG https://lfgsports.ai/nba-prop-lines (vendor) | 5,629, two weeks | 47 | all stats below 49 |
| Betwatch https://betwatch.io/blog/nba-playoff-player-props-over-under (practitioner, CIs) | 3,363 playoff, Dabble+Underdog | 45.1 [42.4, 47.9] | one postseason |
| Sickfade (in R2) | 946k | ROI over -9.1, under -5.0 | blind Under loses too |

Reading: the Under tilt is real (about 1.5-3 points against the no-vig price) and smaller than the vig at books. Confidence high on direction, medium on size. It matches our own -6% for all regular Unders.
Test/implement: treat "Under" as a prior of +1.5 to +3 points, never as an edge by itself.

### Where it is strongest (all weak-to-medium: short windows, many cuts)
- KOOGA 10,838 props, Nov 20-Dec 7 2026 https://www.koogaprops.com/blog/nba-overs-vs-unders-player-props-graded-data (vendor): over 48.7; blocks over 41.9 vs 46.1 priced; steals 49.8 vs 52.9; assists over 51.1; points lines 20-24.5 over 43.4 (n=143); 3PM 2.5 over 41.4 vs 47.2 (n=278); 3.5+ over 34.0 (n=47); assists <=3.5 over 52.5 (n=765).
- KOOGA steals/blocks, 2,007 props https://www.koogaprops.com/blog/nba-steals-blocks-props-graded-data (vendor, 3 weeks): steals 1.5 Under 68.9% (n=315) vs 59.9 priced, stable across halves (68.7/69.1); steals 0.5 fair; blocks 0.5 Under 56.5 vs 53.4 but faded in the second half (52.8 vs 53.2); blocks 1.5 Under 61.8 vs about 57.
- KOOGA home/away https://www.koogaprops.com/blog/home-vs-away-player-props-graded-data (their model's picks, not blind; not usable as a bias estimate).
Test/implement: one pre-registered pass over our 3 seasons for steals 1.5 U, blocks 1.5 U, 3PM 2.5+ U, points 20-24.5 U, by app and by price available.

### Causes
- Right-skewed stat distributions (mean above median), public Over preference (consensus in R1/R2).
- Injuries/early exits, DNP minutes cuts, blowouts (below).
- Lines chase the last game by about 0.5 with no predictive value (Betwatch, playoffs).

### Blowout / garbage time
- Goated, 5,152 NBA games https://www.goatedbets.com/garbage-time-blowouts-study (vendor research, medium-high): starters' minutes vs own average by final margin 0-5 +1.9, 11-15 about 0, 16-20 -1.7, 21-30 -3.5, 31+ -5.9, same for winners and losers; POINTS fall mainly for the losing side (21-30: winners -0.2, losers -4.1; 31+: -1.0 / -5.7). 18.8% of starter games end with 20+ margin. Starters trailing 15+ at half beat their season median 36.3% of the time; leading 15+ 50%; within 5, 53%.
- Betwatch playoffs: over rate 48.5 / 48.4 / 44.1 / 36.4 for margins 0-6 / 7-14 / 15-24 / 25+.
Test/implement: signed-spread feature (big UNDERDOG starter Under), not absolute spread: P(margin bucket | spread) x minutes/points delta by role and winner/loser.

### Returns from absence (best-evidenced single item)
- Goated https://www.goatedbets.com/rest-rust-layoffs-study (2022 to 2026-11-16; vendor research): first game back after 3-5 missed: minutes -12%, points -11%, points over the season median 40.2% (n=624); 6-10 missed 35.5% (n=265); 11+ 32.5% (n=203). Minutes -16/-10/-6/-4.5/-3% in games 1-5 back. FG% barely moves. Caveats: the yardstick is the season median, NOT a posted line (books already shade), and absence reason is unknown.
- Same study: NBA team on a back-to-back after overtime is 4.1 points below strength (n=87), double a normal back-to-back. Team level, not props.
Test/implement: flag games 1-5 after 3+ missed; measure Under hit vs the actual app line on our data, volume stats only.

### DNP / early exit rules by app (they change Under EV in our favour)
| App | Rule | Source |
|---|---|---|
| PrizePicks | Reboot protects MORE only (full-game; exits in 1H, no 2H return, treated as DNP). LESS is still graded, so it can win. Some attempt-type and period stats excluded. DNP = no participation; 3-pick Flex reverts to 2-pick Power, 2-pick refunds; same-team leftover refunds | https://www.prizepicks.com/reboots ; https://www.prizepicks.com/help-center/dnps-reboots-and-ties |
| Underdog | "Rescue" only for Over picks (plays 1H not 2H, full-game); otherwise graded on stats | https://help.underdogsports.com/en/articles/11146189-what-happens-if-my-player-gets-injured |
| Sleeper | NBA 1H exit, no return: MORE voided as DNP, LESS graded as a win if under; fewer than 2 picks across teams refunds | https://support.sleeper.com/en/articles/9869439-nba-injury-insurance |
| Betr | Revive covers MORE only, paid as play-through cash; LESS graded normally; DNP = zero minutes; may void/change any projection | https://help.betr.app/en/articles/9828715-betr-injury-insurance-promotions ; https://help.betr.app/en/articles/16804702-voids-cancellations-refunds |
| Fliff | see R1 (same-game void); no new finding | |
Confidence high (operator pages). 
Test/implement: grader must apply More-only protection per app; re-grade back data; Under keeps early-exit wins.

### NBA restrictions (new, 2026-10-16 memo to sportsbook partners)
No parlays of multiple Unders on one player; no Unders on players expected under 12 minutes; no boosted alternate Unders; no first-of / tip / missed-shot bets. Earlier limits: two-way and 10-day players, turnovers, fouls, missed FTs. Prediction markets outside it. Sources: https://www.legalsportsreport.com/282553/nba-bans-more-prop-bets-parlays-but-rules-exclude-prediction-markets/ ; https://www.covers.com/industry/nba-bans-certain-bet-types-ahead-of-new-season-oct-16-2026 ; https://apnews.com/article/nba-sports-betting-e902f3a237d12fd7831fcd3348999575 . One low-quality source says PrizePicks/Underdog follow separate rules https://windailysports.com/nba-new-betting-rules-banned-bets-2026/ . NOT CONFIRMED for DFS apps.
Inference (unverified): turnovers being banned at books may explain why that pick'em market has no sharp price.
Test/implement: check each app's board for turnovers, low-minute Unders, same-player multi-Less; drop legs from the plan where blocked.

## Q2. New and thin markets

- No credible published study of how apps derive period, attempt-type, rebound-split or fantasy-score lines. No documented fix-speed or exploitation record. Fantasy-score/combo "mispricing" material found was marketing only.
- PrizePicks may cap max entry per member, sport AND stat type, at any time https://www.prizepicks.com/help-center/player-picks (operator). Thin markets are the likeliest to be capped (inference).
- Practitioner warnings: whole-game divide-by-N shortcuts are common https://content.shurzy.com/post/first-half-player-props-guide (opinion, low).
- Our own UNDER_R1 is the best evidence on this question: five new markets carry nearly all the edge. Expect decay (Q7).
Test/implement: for each new market compute app line / main line per player; if the ratio is nearly constant across players, the app is scaling mechanically and players whose true ratio differs are the target (hypothesis).

## Q3. Period and attempt-type lines done properly

- Role matters. Steezanomics https://steezanomics.com/learn/how-often-do-nba-starters-play-the-whole-first-quarter (2026-12-07): starters who play the whole Q1 score 9.30 Q1 points vs 3.80 otherwise; the same 29 players 9.34 vs 4.90. Partly reverse causation (early foul trouble or a bad start shortens Q1).
- BetLogic https://betlogic.ai/learn/nba-first-quarter-props (vendor, method): do not divide by 4; starters play more of Q1; condition on posted starting role and expected Q1 minutes.
- Open-source examples use fixed 1H ratios (about 48% pts, 47% reb, 49% ast) https://github.com/rubenray2001/nba-2025-2026-prediction-model (hobby, low) or 1H split features https://github.com/DevanshDaxini/nba_ev_bot . Neither shows audited results.
- R1/R4 already cite lower Q2/Q4 intensity (arXiv 2304.01538).
Method to implement: Q1 stat = P(start) x E[Q1 minutes | start, coach pattern] x per-minute Q1 rate (shrunk toward the player's full-game rate) x Q1 pace factor; 1H the same with Q2 bench pattern; attempts = minutes x attempt rate, then makes = attempts x shrunk percentage. Use simulation of the distribution (median, not mean) before comparing to the line.

## Q4. Portfolio construction

Break-evens: R1 tables stand. Our calc with PrizePicks Power multipliers 3/6/10/20/37.5 (confirm they are current and unchanged for all-Under entries), independent legs:
| Per-leg p | 2-pick | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| 0.570 | -2.5% | +11.1% | +5.6% | +20.3% | +28.6% |
| 0.596 | +6.6% | +27.0% | +26.2% | +50.4% | +68.1% |
Shrink p to 0.567 and these fall fast. Larger slips multiply a real edge and also multiply an error in p and the drawdown.

- Uhrin et al. https://arxiv.org/abs/2107.08827 (academic, includes basketball): with uncertain probabilities, plain Kelly/Markowitz often ruin; adaptive fractional Kelly was the robust choice.
- Long arXiv:2603.26620 and R2's risk table: see R1/R2.
- Dmochowski https://pmc.ncbi.nlm.nih.gov/articles/PMC10306238/ (peer reviewed): value depends on how far your estimate of the MEDIAN is from the line; only bet beyond a minimum gap (about 2.4 percentiles from the median at standard vig). NFL totals/spreads; the logic carries over, the numbers may not.
- Correlation: Underdog lowers multipliers for positively correlated picks (R1). Our SLIPSIM shows only same-player pairs correlate (+9 to +13), which the NBA sportsbook rule targets for Unders.
- Volume arithmetic (our calc): 25-30 slips x 2-6 legs = 50-180 leg slots a day. With roughly 10-20 qualified independent players a night (assumption, verify), each leg repeats 3-18 times. That is one bet placed many times, not diversification. R2: a wider pool cuts drawdown 20-45%; more slips on the same pool does not.
Test/implement: size by day-level simulation with resampled whole days; cap exposure per player and per game; report slips AND distinct legs.

## Q5. Operator counter-measures

| App | Documented | Source | Quality |
|---|---|---|---|
| PrizePicks | Max entry varies by member/sport/stat, changeable any time; one lineup per contest (their wording: only one per "PrizePicks contest"); two teams minimum; liability cap in ToS $250; entry limits at sole discretion | https://www.prizepicks.com/help-center/player-picks ; https://www.prizepicks.com/help-center/terms-of-service | operator |
| PrizePicks | Peer "leaderboard + minimum guarantee" format in CA and some states; payout can differ on discounted projections or same team/game | https://www.prizepicks.com/help-center/potential-outcomes | operator |
| PrizePicks | User capped at $5 per slip without notice | https://upside.tools/research/prizepicks-limited-max-entry | vendor anecdote |
| Underdog | Dollar limits per single player's projections and per entry (Champions); correlated picks reprice; CA listed as Champions (peer pool) | https://help.underdogsports.com/en/articles/12341099-champions-faq ; https://help.underdogsports.com/en/articles/8923390-pick-em-drafts-availability | operator |
| Sleeper | none found beyond rules above | | |
| Betr | may void/change/remove any projection | https://help.betr.app/en/articles/9461972-betr-picks-house-rules | operator |
| Fliff | min/max/odds change without notice | https://getfliff.com/sports-prediction-rules | operator |
Books limit minor-prop bettors hard (anecdote: $45-$270) https://www.reddit.com/r/algobetting/comments/1fxzpa7/ (low).
Test/implement: keep a capacity ledger (date, app, stat, max stake offered, payout offered for the exact slip); record real multipliers for all-Under slips.

## Q6. Other edges (untested by us)

| Idea | Evidence | Quality |
|---|---|---|
| Return-from-absence Under | Goated numbers above (vs median, not line) | medium |
| Signed-spread blowout Under | Goated, Betwatch | medium |
| Over traps: early-season rebound Overs, under-line-movement, Cup games break blowout logic | 5,098 graded props https://www.reddit.com/r/algobetting/comments/1y9m8bu/ | low-medium |
| Compare app line with alt ladder to read distribution shape | same thread (comment) | low; R-log already found no alt mispricing |
| Traded player, first games on new team | game score 6.2 first game vs 7.2 by game 20 https://fansided.com/2020/01/14/nylon-calculus-traded-players-adjust-new-team ; ESPN 2025 on weak 2-pt shooting by newcomers | low for props |
| Rookies early season | opinion only https://www.sportsbookreview.com/picks/nba/why-you-should-be-focusing-on-nba-rookies-early-in-the-season ; https://wagerlens.com/blog/props-little-history says it is unproven | low |
| Back-to-back / altitude line mis-adjustment, cross-app middles, promo ROI, stale lines after late scratch | no quantified prop evidence found (our news-timing test already found none) | none |

## Q7. Telling a real 57-60% from luck

- Published strategies lose about half their Sharpe out of sample; dependence of results on a few observations predicts decay better than the in-sample t-stat. Falck, Rej, Thesmar https://arxiv.org/abs/2105.01380 (academic; equity factors, not betting).
- Winner's curse: the best of many bands is biased up; shrink. https://arxiv.org/abs/2605.18887 ; https://arxiv.org/abs/2603.12867 ; https://arxiv.org/abs/2206.11868
- Sequential / anytime-valid testing lets you look daily without inflating error: https://arxiv.org/abs/2603.19551 ; e-processes for correlated streams https://arxiv.org/abs/2612.14533
- A structural model added nothing to the closing price (soccer, 19 seasons) https://arxiv.org/abs/2608.11505 ; consistent with our main-line result.
Illustration (our calc; priors are assumptions): observed 0.596 on 620 legs, SE about 0.020 before day clustering, prior mean 0.55. Prior SD 0.015 gives a shrunk p of about 0.567; prior SD 0.03 gives about 0.582. Size on the shrunk value.
Test/implement: freeze rules, day-clustered e-value per rule, drop-best-5-days check, stop rule per new market (for example rolling 3-week hit below 0.55).

## A. Ranked 12 testable expansions

1. Per-app More-only early-exit grading (operator rules; changes Under EV; re-grade back data).
2. Return-from-absence Under, games 1-5 (points over season median 33-40% in game 1).
3. New-market decay monitor with stop rules (our edge sits in five new markets; strategies decay).
4. Shrunk per-leg p for sizing and slip-size choice (winner's curse literature).
5. Signed-spread underdog-starter Under (losers lose 4-6 points in blowouts, winners about 0-1).
6. Role-conditioned period model using posted starters and Q1 minutes (9.30 vs 3.80 Q1 points).
7. App new-market line / main line ratio test for mechanical scaling (hypothesis, no external proof).
8. Line-level Unders: steals 1.5, blocks 1.5, 3PM 2.5+ (KOOGA; 3 weeks only).
9. Distinct-leg budget and day-level simulation with exposure caps (volume arithmetic).
10. Minimum-gap rule on median distance before a leg qualifies (Dmochowski).
11. Capacity ledger: limits, offered multipliers, blocked combos per app (operator terms).
12. Pre-registered forward e-values plus drop-best-days fragility (sequential testing, Falck).

## B. Conflicting claims

- Under size: blind unders win 50.2-54.9% by source/stat/window, while several say blind Unders still lose.
- Assists: Oddsloft Oct under 54.9 vs KOOGA over 51.1 (and over 52.5 at <=3.5).
- High lines: KOOGA says points 20-24.5 lean Under; our UNDER_R1 found 21+ lines weakest.
- Steals: blended rates near fair vs KOOGA 1.5 Under 68.9 (line split explains part).
- Blowout: Goated finds 4th-quarter scoring not lower and the points hit mostly on losers; generic "big spread = fade both sides" heuristics disagree.
- California: apps list it; AG says illegal and has sued one operator; Underdog page shows Champions-only there, which differs from what R3 recorded.
- NBA prop restrictions on DFS apps: unknown.

## C. Realistic ROI and volume

- No audited pick'em ROI record was found anywhere. Credible support: about 0 to +10% on stakes (R1 planning 5-15%; our SLIPSIM -5 to +10%). Above 20% is unproven. Price-shopping singles studies sit around +2-4%.
- Volume: our simulation supports about 6-7 slips a day. 25-30 across five apps would mostly repeat the same legs; it raises stake at risk and limit exposure without adding independent bets.
- A losing-day streak cannot be engineered away at this edge; see R1/R2 drawdown tables.

## D. Still unknown

Whether apps apply NBA restrictions; current all-Under multipliers per app; how apps set new-market lines; whether return/blowout effects survive against the actual app line; how long new-market softness lasts; CA access over the season.
