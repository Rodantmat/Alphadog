# X2 ONLINE RESEARCH R4: how strong prop projections work, and what it takes to beat a regular line (2026-12-23)

Companion to R1-R3. Tools: web search and fetch only. No paid services. Pages were read through fetch summaries (some stored copies, long pages only in part), not raw text. Re-open a page before building on one number.
Tags: **[M]** measured by the source, **[C]** claim or rule of thumb, **[I]** my inference or arithmetic.
Confidence: **H** primary/established with method shown; **M** self-reported but holdout and method shown; **L** small sample, vendor or opinion. Most GitHub sources are single-author, unreviewed PRs.

## 0. Bottom line

1. No source shows a public box-score projection beating a closing sharp price on NBA props. The best results tie it or lose to it.
2. Better projections do cut error against recent averages (minutes about 10-15%, points about 4%), but that is a different test from beating the line.
3. What has some support: minutes and absences (inputs that change the night), the market price as the starting point with a model residual, and speed or price gaps (R1).
4. **[I]** Calibration across alt lines is mostly inherited from where the line sits. Skill must be measured at the main line, against the market's probability.

First gate to build: `logit P(over) = a + b1*logit(p_mkt) + b2*(logit(p_model) - logit(p_mkt))`, walk-forward, day-block bootstrap. If b2's interval includes 0, the projection adds nothing to the price. Run it per stat.

## 1. Minutes

| Finding | Number | Source | Conf |
|---|---|---|---|
| Minutes is the hardest input | stated, no figure | [DARKO about](https://www.darko.app/about) | H |
| EWMA+prior scaled to 240, plus redistribution, vs last-10 average, 2025-26 | MAE 4.87 vs 5.38 (n 33,576); rotation players 4.73 vs 4.96; fresh absence 4.74 vs 5.05; miss sd 6-7 min | [payoff-pitch PR 454](https://github.com/drfobusan-debug/payoff-pitch-/pull/454) [M] | M |
| Fitted model: half-life 2 games, same-role games x2, early exits x0.6, b2b and return adjustments, spread blowout term | MAE 5.55 -> 5.38 (last-10 5.53); starters 5.15; 5.10 with tonight's starters known; first game back bias +1.74 -> +0.45; returns after 3+ missed about 15% lighter; bench +4% / starters -1% on b2b | [archer-odds-tool PR 95](https://github.com/bythebarr/archer-odds-tool/pull/95) [M] | M |
| Rotation mixture vs EWM-5 | MAE 7.35 vs 7.12 (worse), but high-minute bias -1.85 -> -0.28 and 80% interval coverage 0.61 -> 0.78 | [nba-edge-finder PR 4](https://github.com/chmoses98/nba-edge-finder/pull/4) [M] | M |
| Role similarity for who absorbs minutes | MAE 7.175 vs 7.166 (position+height) vs 7.201 (proportional): no real difference; similarity partial R2 0.45% vs 3.4% for base minutes and headroom | [arXiv 2611.34688](https://arxiv.org/pdf/2611.34688) [M] | H |
| Next-game minutes skill vs season average | about 14.5% better | [Dunks & Threes EPM](https://dunksandthrees.com/about/epm) [M] | M-H |
| Value of minutes for points | shipped points miss 5.00; with actual minutes 4.10 (oracle, 18% lower); better public predictors (4.75 -> 4.36 min) did **not** lower points error (71 games) | [idea-wheel PR 173](https://github.com/vincentploum-cmyk/idea-wheel/pull/173) [M] | L-M |
| Blowout handling | expected min = competitive - (competitive - blowout)*P(blowout); example 36 - 6r, r from a full margin distribution | [Wager Theorem](https://thewagertheorem.com/nba-player-props-garbage-time/) [C, illustrative] | L |
| Heuristics (do not hard-code) | 4+ fouls/game: -1 to -2 min; spread 13+: stars -3 to -5, bench +5 to +8 | [LandYourBets](https://landyourbets.com/how-to-make-nba-minutes-projections) [C] | L |

No source gives a clean share of prop error due to minutes. The 18% oracle figure is the only direct one.

**Implement first:** minutes = recency-weighted (half-life about 2 games, fit it) regulation minutes, role-aware, availability-conditioned, team scaled to 240 with a per-player cap; then predict a minutes **distribution** (normal night / foul or injury early exit / blowout / overtime), not one number.

## 2. Per-minute / per-possession rates

**Recency and priors**
- [DARKO](https://www.darko.app/about) (H): weight beta^t per stat (the summary says t in days), age-dependent; blended with a modified Kalman filter by gradient boosting; priors for rookies; separate aging curves; opponent, rest, travel, home adjustments. It beat DFS projections in every tested stat except minutes. No error figures.
- [EPM skills](https://dunksandthrees.com/about/epm) (M-H): one decay per stat tuned by differential evolution (days or possessions); shooting decays slowest; context = age, league trend, home, b2b, team and opponent strength. Next-game gains over season average: usage 4.6%, TS 4.1%, pts/100 3.8%, 3P% 3.5%. Some design choices saw recent seasons (author's note).
- [KyShiesty NBA-Props](https://github.com/KyShiesty919/NBA-Props) (M): rate shrunk to last season with n/(n+15); matchup and pace at half strength; home +1.5%.
- [Basketball Analytics Lab](https://basketballanalyticslab.substack.com/p/finding-stability-when-early-season) (L, another league): 3P% needs about 160 attempts for +/-10%, about 300 for under 5%.

**Teammates out (evidence is split)**
| Result | Source | Conf |
|---|---|---|
| Three features (vacated minutes, assists, points) improve walk-forward deviance: PTS 1.30%, PRA 1.95%, REB 1.07%, AST 0.77%, 3PM 0.45% (about 52k games/market; backtest counts late scratches, so live gain smaller) | [thelab PR 78](https://github.com/thelabpicks/thelab/pull/78) [M] | M |
| Redistribution gets the average right, cannot tell **who** gains; no improvement over last-10 (NBA +0.05, interval spans 0). Per 10 min out: +2.2 min same position, +1.3 other | [fantasyscout PR 226](https://github.com/rodelBeronilla/fantasyscout/pull/226) [M] | M |
| Raw with/without ratios were 3.2% **worse** than nothing; `1+(raw-1)*n/(n+80)` only 0.08% better than nothing. Head-to-head needs k=32 just to reach neutral | [Boxscore-Whisperer PR 1](https://github.com/rajangrg503/Boxscore-Whisperer/pull/1) [M] | M |
| Team impact-of-absence term made holdout error worse | [nba-edge-finder PR 4](https://github.com/chmoses98/nba-edge-finder/pull/4) [M] | M |
| Usage-model bets -3.2% vs +0.7% without | [KyShiesty](https://github.com/KyShiesty919/NBA-Props) [M] | L-M |

**[I]** Use vacated minutes/AST/PTS as team-level features plus heavily shrunk individual with/without (k in the 40-160 range), only for **fresh** absences (older ones are already in the recent averages, as payoff-pitch notes).

**Opponent / position**
- [steezanomics DvP](https://steezanomics.com/learn/does-defense-vs-position-matter-for-nba-props/) (M): softest vs stingiest five, above player average: PTS +0.88, REB +0.53, AST +0.45, 3PM +0.09; centers +1.94 pts, SF +0.10. 12,003 player-games, **not** tested against lines, no controls.
- [nbaplayerpropbets](https://nbaplayerpropbets.com/articles/nba-player-prop-strategy/) (L): pace scales opportunities roughly in proportion (105 vs 100 = about 5%); gives no DvP sizes.

**Implement first:** stat = minutes x per-minute (or per-possession) rate, decomposed (FGA/FTA/3PA rates x efficiencies; rebound and assist opportunity rates), each component with its own fitted decay and empirical-Bayes prior. Opponent and pace shrunk (start at half strength, fit).

## 3. From projection to probability

| Method / finding | Source | Conf |
|---|---|---|
| Empirical error distribution of past predictions with similar means: log loss 0.658 vs negative binomial 0.661; over rates within about 1 point | [Syrreall/nba-model](https://github.com/Syrreall/nba-model) [M, no market test] | M |
| Negative binomial counts, normal for PRA | [KyShiesty](https://github.com/KyShiesty919/NBA-Props) | M |
| Joint PTS/REB/AST: player's empirical marginals + Gaussian copula; at Q75 all-three log loss 0.245 vs 0.264 independence vs 0.266 empirical copula; at medians 0.571 / 0.585 / 0.573. Minutes not conditioned on (authors name it as the main driver) | [arXiv 2611.10152](https://arxiv.org/html/2611.10152v1) [M] | M-H |
| Scoring intensity is lower after the first 6 minutes and in player rest periods (Q2/Q4) | [arXiv 2304.01538](https://arxiv.org/pdf/2304.01538) [M, field goals, 2018-19] | M |
| Ladder rungs of one player-game are one outcome, not independent samples | [nba-edge-finder PR 4](https://github.com/chmoses98/nba-edge-finder/pull/4) | H (logic) |

**[I] Implement:**
1. Simulate: draw game margin/pace -> minutes (mixture) -> per-minute components given minutes -> PTS, REB, AST, 3PM together. PRA, PR, PA, RA, fantasy score then come from the same draws with correlation built in. Never add separate marginals.
2. Counts: negative binomial or empirical residuals; points: empirical/skewed, not normal around the mean.
3. Half line: P(over)=P(X > L). Integer line: report P(over), P(push), P(under) and grade by app rule (pick'em tie = drop a tier, R1).
4. Quarter/half: model quarter minutes from the player's rotation pattern and quarter-specific rates; do not use game projection x 0.25. No prop-specific study found (L).
5. Compare median with the line, not mean.

## 4. Using the market

| Finding | Source | Conf |
|---|---|---|
| Raw market price was best in all 8 families (68,235 rows, 16,091 markets); data-only trailed by 3-7 log-loss points (their units); residual coefficients shrank toward 0 after bug fixes (points 0.134 -> 0.029) | [nba-edge-finder PR 4](https://github.com/chmoses98/nba-edge-finder/pull/4) [M] | M |
| Ensemble with price ties market: Brier 0.20572 vs 0.20570; stats-only 0.21154. A **line-move** model beat the close on 65% of 820+ bets, CLV +2.8 pts; same model at closing prices loses about 9%. Game markets mostly | [nba-edge-lab](https://github.com/jason11santos/nba-edge-lab) [M] | M |
| Model log loss 0.73-0.85 vs market 0.688; model AUC about 0.50 vs 0.55; top-10 picks claimed 64% and hit 46% | [odds-pipeline PR 25](https://github.com/BryGo1995/odds-pipeline/pull/25) [M] | M |
| Opening lines beatable more than closing: totals 338-277 (+4.9%) at openers, about -vig at close (team totals, not props) | [kush0735/NBA PR 1](https://github.com/kush0735/NBA/pull/1) [M] | L-M |
| Market-implied projection: blend median lines, invert a distribution, weight recently moved books | [Unabated](https://unabated.com/post/introducing-market-based-prop-projections) [C, no formula] | M |
| Blend final = w*market + (1-w)*model; default w .35, tested .75; bet at 4% edge | [KyShiesty](https://github.com/KyShiesty919/NBA-Props) | L-M |

Sharp books, devig choice, injury-news lag and pick'em softness: see R1-R3 (not repeated). No new measurement of pick'em-app lag was found.

**Implement first:** make the market the prior. Model the residual `actual - market-implied median` (or the logit offset) from features the price may miss: fresh absences, minutes change, blowout risk. Without a price for a leg, convert another line with the fitted distribution (R3 section 7).

## 5. Machine learning: works, fails, traps

**Reported to help:** per-stat boosted models cut MAE vs recent average (minutes 12%, points 4%, rebounds 3%, assists 2%, 3PM 1%) [Syrreall](https://github.com/Syrreall/nba-model); absence features [thelab](https://github.com/thelabpicks/thelab/pull/78); choosing models by calibration rather than accuracy (+34.69% vs -35.17% ROI, one test season, game bets) [Walsh & Joshi](https://arxiv.org/abs/2303.06021), also summarized in a [systematic review](https://arxiv.org/pdf/2410.21484).

**Reported to fail**
- XGBoost steals/blocks/rebounds, one test season, real closing odds: ROI -2.6%, -5.2%, -6.7% (rebounds hit 49.6% on 4,963) [Theseus thesis](https://www.theseus.fi/server/api/core/bitstreams/207772cc-08f0-4bd1-85b7-a2bcdb0f92d9/content) (M). Its abstract claims an edge its own tables do not show.
- Boosted over-model +18% in sample, -6% blind; blind test overall -1.8% original, +1.9% after changes (247 bets, z 0.3); first 5 games of season -28% [KyShiesty](https://github.com/KyShiesty919/NBA-Props).
- A deep-learning NBA **game** paper reports huge Kelly bankrolls; XGBoost +43.8% rests on 36 bets and a GRU lost about all on 1,047 [MDPI](https://www.mdpi.com/2078-2489/17/1/56). Not evidence for props.

Feature importance: the player's own average of the stat dominates (blocks 18%), then opponent shot profile and role/starter share [Theseus](https://www.theseus.fi/server/api/core/bitstreams/207772cc-08f0-4bd1-85b7-a2bcdb0f92d9/content). Quantile regression repos exist ([Risky-Scout](https://github.com/Risky-Scout/nba-player-props-model), seen in search only, results not checked).

**Leakage traps found in sources**
- Marking any zero-minute player as "out" leaked game flow and created a fake +8% [nba-edge-lab](https://github.com/jason11santos/nba-edge-lab).
- Injury feed stamped at fetch time cannot be used historically [payoff-pitch](https://github.com/drfobusan-debug/payoff-pitch-/pull/454).
- Backtest "out" from the box score includes late scratches the live build never saw [thelab](https://github.com/thelabpicks/thelab/pull/78).
- Actual blowout margin, actual starters, actual minutes used as inputs **[I]**.
- Test season used to pick the model [Theseus]; stale prices in line shopping [nba-edge-lab].

**Validation:** walk-forward with refit every 2-4 weeks; features as of a fixed build timestamp; one untouched season; bootstrap by game night; count every variant tried (R2 section 6).

## 6. Free data

| Source | Gives | Limits | Conf |
|---|---|---|---|
| [nba_api](https://github.com/swar/nba_api) (stats.nba.com) | logs, advanced, tracking, play-by-play, rotations | throttles; does not answer many cloud IP ranges (AWS, GCP, Azure); sleep ~1s | H |
| [pbpstats](https://www.pbpstats.com/) + api.pbpstats.com/docs | WOWY, on/off, lineup totals, margin frequencies, back to 2000-01 | rate limits not stated | H |
| Official injury report PDFs, `ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<time>.pdf` ([format notes](https://github.com/llimllib/nba_data/issues/109)) | timestamped statuses since Dec 2018; hourly to 2025-12-21, every 15 min after | filenames must be guessed by era; go slowly; games with nobody listed omitted | M-H |
| [BALLDONTLIE](https://nba.balldontlie.io/) | games, stats | injuries and projected lineups are **paid**: not usable under the no-cost rule | H |
| Projected/confirmed starters pages ([RotoWire](https://www.rotowire.com/basketball/nba-lineups.php)) | pre-tip starters | no free timestamped history; log forward; check terms (seen in search only) | L |

**Implement first:** backfill injury PDFs so every historical leg has "status as known at build time". Log starters and lines forward with timestamps.

## 7. Evaluation

Metrics, in order:
1. Encompassing coefficient b2 (section 0) per stat.
2. Log loss and Brier vs devig market on the **same** legs (model minus market, day-block interval).
3. CLV in probability points for flagged legs; over and under separately (R1, R2).
4. MAE of projected median vs line vs actual: `MAE(model) < MAE(line)` is the plain test; minutes MAE and bias by role.
5. Calibration **on main lines only**, by predicted bucket and by disagreement size (when model and line differ by 1+, 2+ units, who is right).
6. ROI last.

Sample needed, one-sided 5%, 80% power, independent legs **[I]**: n = 6.18*p(1-p)/d^2.
| Test | legs |
|---|---|
| 55% vs 50% | about 610 |
| 54.5% vs 52.4% | about 3,500 |
| 55% vs 54.3% (-119) | about 31,000 |
| 57% vs 55% | about 3,800 |
Legs sharing players and games are correlated: multiply by the measured design effect (R2). Selecting the best of many variants raises the bar further.

## 8. Realistic ceiling

- Against a sharp closing price: parity. No credible source shows projection-only profit on NBA props.
- Public prop models: rebounds 49.6% hit, steals/blocks negative ROI [Theseus]; blind +1.9% at z 0.3 [KyShiesty].
- Price-gap approaches: about +2 to +4% per single bet (R1), which is price, not projection.
- **[I]** For a projection to matter at pick'em, aim: b2 > 0 on at least one stat or condition (fresh absence, minutes jump, blowout), giving perhaps 54-56% on a small selected subset. That band is a target, not a demonstrated result.

## 9. Ten changes, ranked (expected value, then cost)

| # | Change | Test that decides | Evidence |
|---|---|---|---|
| 1 | Market as prior; model only the residual; encompassing gate | b2 > 0 walk-forward | market beat data-only in all 8 families (PR 4) |
| 2 | Availability-as-of-build-time from injury PDFs; fresh-absence redistribution of minutes, scaled to 240 | minutes MAE and leg log loss on absence nights | 4.74 vs 5.05 min (payoff-pitch) |
| 3 | Separate minutes model (half-life ~2, role weighting, early exits, return ramp, b2b, starters) | MAE below last-10 by role | 5.38 vs 5.53, 5.10 with starters (archer) |
| 4 | Rate x minutes by component, own decay and EB prior per component, last-season prior | next-game MAE vs current baseline | 3.5-4.6% rate gains (EPM) |
| 5 | Vacated minutes/AST/PTS features; individual with/without shrunk hard | deviance by market; then vs price | +0.5 to +2.0% deviance (thelab); raw ratios -3.2% (Boxscore) |
| 6 | Minutes as a distribution with blowout from spread, early exit, overtime | interval coverage, tail calibration | coverage .61 -> .78 (PR 4) |
| 7 | One joint simulation for all stats, combos, fantasy score, periods; empirical or NB residuals | log loss on combos vs independence | 0.245 vs 0.264 upper tail (copula paper) |
| 8 | Opponent and pace adjustments, shrunk, mostly PTS for bigs/guards | add-one-feature log loss | DvP gap +0.9 pts, C +1.9 (steezanomics) |
| 9 | Recalibrate and select by calibration on main lines, not by accuracy or alt-ladder fit | main-line reliability curve | Walsh & Joshi one season |
| 10 | Move-to-line signal: predict line movement from early board, score by CLV | CLV > 0 out of sample | beat close 65% of 820+ (nba-edge-lab, game markets) |

Do first: 1 (as the measuring stick, days), then 2-3, then 4-5.

## 10. Conflicts between sources

1. Teammate-out value: thelab gains 0.5-2%; fantasyscout none; Boxscore raw ratios harmful; PR 4 impact term rejected; KyShiesty usage bets worse. Targets differ (team vacancy vs who gains).
2. Who absorbs minutes: historical with/without helps (payoff-pitch) vs role similarity adds nothing (arXiv); archer's fitted redistribution setting was 0.
3. Minutes error: 4.4-4.9 (payoff-pitch, idea-wheel), 5.4 (archer), 7.1 (PR 4), 7.2 (arXiv, absence cases only). Populations differ; a repo advertising [1.65 MAE](https://github.com/aasheeeeesh/NBA-model) was seen in search only and looks implausible **[I]**.
4. Do better minutes help points: Syrreall/EPM show gains; idea-wheel saw none from 4.75 -> 4.36.
5. Minutes model choice: mixture has worse MAE but better bias and coverage than EWM.
6. Distribution: NB (several) vs empirical slightly better (Syrreall); copula: Gaussian beats empirical in the tail.
7. Market weight: .35 vs .75 (KyShiesty) vs near 1 (PR 4, nba-edge-lab).
8. Unders: +20.9% in 10+ spreads (KyShiesty, 190 bets, flagged bias) vs unders still negative (Theseus, R2 sickfade).
9. Decay unit: DARKO summary says days; R2 recorded half-lives in games. Check before copying constants.
10. Public headline claims vs tables: Theseus abstract vs negative ROI; MDPI bankroll vs tiny bet counts.

## 11. Not found / uncertain
- No study of the share of prop error from minutes beyond one oracle test.
- No prop-specific distribution or accuracy study for quarter/half props or fantasy score.
- No measured referee, foul-trouble or coach-pattern model with out-of-sample numbers.
- No sharp Reddit post with usable numbers surfaced.
- No pick'em-specific test of a projection against its lines with a credible sample.
