# X2 ONLINE RESEARCH R2: method steps with codable numbers (2026-12-23)

Companion to X2_ONLINE_R1.md and RERUN_ONLINE_2026-12-23.md; only what is new. Tools: WebSearch / WebFetch.
Tags: **[M]** measured by the source (sample stated), **[C]** claimed, **[I]** my inference, arithmetic or simulation (script not committed).
Pages were read through WebFetch summaries, not raw text. Key pages opened twice: steezanomics L5/L10, Underdog help, Basketball-Reference. Re-open anything else before building on one number. Several tool vendors are among the sources.

## 0. What changes the work

1. **L5/L10 hit rate is priced.** 2026-27 to 12-13, 40,033 lines: overs after 8 of last 10 cleared 52.5% (888/1,690) against a 57.0% break-even; all lines 48.1% vs 53.3%; unders after 2-or-fewer 55.5% vs 58.0% [M, steezanomics]. Hit rate rises with L10, but the price rises as fast. Only 9/10 and 10/10 cleared price, on 517 and 68 lines.
2. **Scoring environment moved.** 2026-27 (424 games) vs 2025-26: PTS 112.7 vs 115.6, pace 97.9 vs 99.4, FTA 24.0 vs 23.5, ORtg 114.6 vs 115.7, TRB 43.4 vs 43.8, AST 26.3 vs 26.7 [M, Basketball-Reference, 12-22]. Prior-season raw stats are about 2.5% high on points.
3. **Early 2026-27 overs hit under half in every stat**: 48.2% over 36,695 lines to 12-07; points 48.5, reb 48.6, ast 49.0, 3PM 47.3, PRA 47.5, PR 48.0, PA 47.7, RA 49.1, STL 49.3, BLK 46.6 [M]. Sportsbook main lines, overlapping combos.
4. **Underdog 4-flex 3-of-4 = 1.2x since 11-25** still rests on one third party (oddsightseer). The help page (dated 09-25) still shows 6x / 1.4x. Confirm in app. No November PrizePicks pricing change found.
5. **Nothing found** that measures how deep a top-N leg ranking holds on pick'em, a time-decay half-life for NBA props, or any pick'em ROI. These must come from our data.

## 1. Rankings

| Quantity | Evidence | Verdict |
|---|---|---|
| Devig price gap to sharp/exchange | R1 | keep as primary |
| CLV (entry vs close) | 883,577 football bets: realized return on (e^CLV - 1) slope 1.02 (95% 0.93-1.12); about 76 bets detect a 2% edge via CLV vs 24,000 via profit; past CLV ranks next season's return rho 0.31 vs 0.13 for past return [M, open-familyoffice; football sides, not props] | best certifier of a ranking |
| Model-only gap | week-1 NBA paper test: model Brier worse than market by about 0.011-0.012 at every horizon; market already had 74% of open-to-close gain at T-90, 96% at T-30 [M, 16 games, chmoses98] | do not rank on model alone |
| Top-10 by model per day | -7.0% on 500 bets (-5.7 to -13.1 by calibration window), AUC about 0.50 [M, BryGo1995] | counter-example |
| Better minutes model | minute error 4.75 -> 4.36 but points error unchanged (71 games); perfect minutes would cut points miss 5.00 -> 4.10 [M, idea-wheel] | minutes matter; public features do not get them |

Codable: rank key = devig p at exact app line minus structure break-even; certify each ranking with `hit_i = a + b*(p_close_i - p_entry_i) + e` (b near 1 = the CLV is real) [I].

Rank-depth test [I]: for rank r = 1..30 per day, compute leg hit minus break-even with a day bootstrap; fit an isotonic non-increasing curve; the usable N is the last r whose fitted value has a lower bound above 0. Do not pick N from the best slip ROI.

## 2. Trailings

- **Stabilization** (share of players whose this-season average beats last season's at predicting the rest of season; 50% = tie) [M, etparlays, about 236 players x 2 seasons]:

| Stat | 3 g | 5 g | 10 g | 15 g | 20 g |
|---|---|---|---|---|---|
| Points | 39 | 50 | 56 | 58 | 58 |
| Rebounds | 32 | 37 | 46 | 52 | 53 |
| Assists | 39 | 44 | 53 | 57 | 58 |
| 3PM | 33 | 34 | 44 | 48 | 51 |
| Minutes | 48 | 52 | 56 | 62 | 64 |

- **DARKO half-lives in games** [C, darko.app; age 31]: minutes about 2, starting role 1, three-share 13, usage 17, assist rate 24, points 31, blocks 41, DREB 46, OREB 54, steals 75, FT% about 1.4 seasons, 3P% 1.5. So: decay minutes fast, rates slowly; one half-life for a raw stat line is wrong.
- **Line at season average is not 50/50**: over 47.0 points, 46.1 reb, 45.7 ast, 40.9 3PM, 49.0 PRA [M, dev.to scrapemint, 6 weeks]. A line below the mean can still be fair (right skew). Compare with the median, never the mean.
- **Trap: same opponent.** After 30+ vs a team, repeat rate 24.0% vs 26.0% usual (795 rematches); 20+/25+/35+ alike [M]. Usable as a negative control.
- **Trap: last-10 defence-vs-position.** Rank moves of 10+ places happen as often in random 10-game draws (16.2%) as really (12.7%); season average was closer next game 54.7% vs 45.2% (1,734) [M].
- **Trap: big-minute night.** After 34+ min, next game 32.7 after a day off and on a back-to-back alike (vs 36.5): mean reversion, not fatigue [M, 369 games].

## 3. Layering and signals

| Signal | Size | Priced? |
|---|---|---|
| Back-to-back, starters who play both | minutes 29.85 first night, 30.45 second (435 pairs) [M] | no minutes effect to price; sample is survivors |
| Back-to-back, availability | first-night starter next game: did not play 16.6% on b2b vs 5.1% after a day off; off bench 5.7 vs 6.4 [M, 560 / 2,970] | void/DNP risk, not a performance signal |
| Eastward jet lag, HOME team | point diff -1.29, rebound diff -1.29, win -6.0 pts (p .051); 451 of 10,862 home games; none for away [M, PMC9245584] | unknown; 10 seasons to 2021 |
| Blowout (ex-post) | over rate 46.7 / 44.9 / 43.8 / 40.9 for margin <=7 / 8-14 / 15-19 / 20+ (40,856) [M, datastreak] | R1 had ends only; needs P(margin) from spread |
| Margin base rates | 2023-24: median margin 10; 20+ in 19.1% of games [M, nbaanalytic] | - |
| DvP (season to date), 2025-26, 20+ min | result minus player average, softest minus stingiest five: PTS 0.88, REB 0.53, AST 0.45, 3PM 0.09; C points 1.94, SG 1.24, SF 0.10 [M, 12,003 player-games, not against lines] | not tested vs price |
| Teammate out, minutes | +2.9 min average to teammates; +1.54 per unit role similarity (SE .19); similarity partial R2 0.45% vs 3.4% for base minutes and headroom; no forecast gain [M, arXiv 2611.34688] | - |
| Injury report to line move | after a 20+ min player is newly Out/Doubtful: only 0.7% of teammate props moved within ~3 s; FanDuel median 3 min (75% by 16), DraftKings 15 (75% by 49); ~18% moved in the hour before [M, Eth91 PR] | the window is minutes long |
| Pregame line movement | 27.3% of NBA lines change number, avg 1.21; points 34.3%, PRA 48.5%, threes 5.1%; 29% off close at 24 h, 6.7% at 30 min; direction 47.3% up [M, probetrics, 891 games all sports] | no predictive claim |
| 1st-quarter minutes | whole Q1 in 4.2% of starts, 80 of 141 by five players; repeat 58.2% vs 1.9% [M] | unknown |
| Correlation of a player's PTS/REB/AST | mildly positive; Gaussian copula beats independence by 2-8% log loss at upper thresholds [M, arXiv 2611.10152] | apps price same-player stacks |

Redistribution formula (reference minutes, from the paper): share 240 team minutes in proportion to recent mean minutes, cap each at min(40, the player's 90th percentile), iterate over available players. Then `dmin_j = headroom_j-weighted share + 1.54*sim_j` as a candidate feature, where sim = cosine of standardized (3PA, AST, REB per minute) between teammate and the minute-weighted profile of the absent players.

Not found with usable numbers: referee prop effects beyond R1, rookie prop bias, public-betting-percentage or reverse-line-movement effect on NBA props (only an old NFL DFS study, marginal).

2026-27 points of emphasis (10-20): offensive off-arm contact, shoving screens, holds, drive bumps, flop and closeout definitions [C, Yahoo]. Fouls/turnover props may have shifted; FTA is only +0.5 so far.

## 4. Biases by prop and side

- All-book NBA, 960,466 graded props at closing price: Over ROI -9.1%, Under -5.0% [M, sickfade; dates not stated]. Neither side profits blind.
- One vendor's +EV picks skew by market: under share assists 78% (67), points 61% (95), rebounds 44% (94), R+A 39% (33) over 32 days [M, small, Upside; sport mix applies].
- Game-level skew: see line-at-average table in section 2; 3PM is the most skewed.
- Alt lines: ladder rungs paid the same as the O/U at the same book in 73% of 1,194 pairs; gaps 2-2.5% of payout [M, bet365, one day, mostly MLB/NFL].
- PrizePicks 3-pick Power break-even by shown multiplier: 2x 79.4%, 3x 69.3%, 4x 63.0%, 6x 55.0%, 10x 46.4%, 15x 40.5% [I, = M^(-1/3)]. A demon keeping r of the standard probability needs a boost >= 1/r.

## 5. Slip composition and structure

**Add-a-leg rule** (all-or-nothing, independent): add leg iff `p_new > M_old / M_new`. PP Power: 2->3 .50, 3->4 .60, 4->5 .50, 5->6 .533; UD Std: 2->3 .538, 3->4 .542, 4->5 .60 [I]. For Flex, recompute EV exactly: `EV = sum_k P(K=k)*pay_k - 1`, with P(K) = convolution of [1-p_i, p_i].

**Unequal legs, same mean .57** [I]:

| Structure | all .57 | half .62 / half .52 | one .66 anchor |
|---|---|---|---|
| PP 3 Power | +11.1% | +0.6% (1 good, 2 weak) | +9.1% |
| UD 3 Std | +20.4% | +9.0% | +18.2% |
| PP 5 Flex | +19.3% | +10.9% (2 good, 3 weak) | +18.4% |
| PP 6 Flex | +28.5% | +26.4% (3/3) | +27.2% |

An anchor does not rescue fillers. (The odd-sized "half" rows also lower the mean, so read them as "weak majority".)

**Correlation, upper bound if the app does not reprice** (equicorrelated Gaussian copula on all legs, p=.57) [I]:

| ROI at rho | 0 | .05 | .1 | .2 | .3 |
|---|---|---|---|---|---|
| UD 2 | 13.8 | 16.5 | 19.2 | 24.8 | 30.4 |
| PP 3P | 11.0 | 19.1 | 27.1 | 42.5 | 58.2 |
| PP 5F | 19.2 | 33.4 | 47.5 | 76.5 | 106 |
| PP 6F | 28.5 | 61.9 | 96.5 | 172 | 254 |

Two .57 legs joint probability: rho -.2 .294, -.1 .310, 0 .325, +.1 .340, +.2 .356, +.3 .372. Positive correlation helps Flex ladders too (their value is convex in hits); "negative correlation for Flex insurance" lowers EV and only buys lower variance. All-equal correlation across six legs is not realistic.

**Slips from a pool.** Choose K legs and S slips to minimize overlap: greedy on (max shared legs with earlier slips, max leg use, total use). Disjoint needs K >= S*n. Kelly for many simultaneous bets has no usable closed form for correlated legs (arXiv 2604.24723 covers independent bets only): simulate.

## 6. Gates and hurdles

- **Max of M null t-stats** `E[max] = (1-g)*Z(1-1/M) + g*Z(1-1/(M*e))`, g=.5772: M=10 1.57; 100 2.53; 1k 3.26; 10k 3.86; 1M 4.87 [I]. A million variants make t=4.9 ordinary if independent; use the effective number of trials (cluster strategies by slip overlap).
- **Deflated Sharpe** (standard form, from memory of Bailey & Lopez de Prado; the page fetched lost its formulas): `DSR = Z-cdf((SR - SR0)*sqrt(T-1)/sqrt(1 - skew*SR + (kurt-1)/4*SR^2))`, SR0 = sd(SR across trials)*E[max]. Use daily returns.
- **Harvey-Liu haircut** [M method]: t = SR*sqrt(T). Bonferroni p'=min(M p,1). Holm p'(i)=max_{j<=i} min((M-j+1)p(j),1). BHY p'(i)=min_{j>=i} min(M c(M) p(j)/j, 1), c(M)=sum 1/j. Convert back to t, then SR.
- **Empirical Bayes shrink**: `roi_adj = max(0, 1 - 1/Var(t across strategies)) * roi` [M method, arXiv 2607.06502]. If Var(t) is about 1, the family is all noise.
- **SPA**: arch.bootstrap.SPA(benchmark_losses, model_losses), block default sqrt(T); returns lower / consistent / upper p. Feed daily losses (= -profit), block 7-10 days [I].
- **PBO/CSCV**: split days into S even blocks, every half-half split, pick best in-sample, record its out-of-sample rank; PBO = share below median.
- **SPRT on legs** (alpha .05, beta .20: accept at LLR 2.773, reject at -1.558; step ln(p1/p0) on win, ln((1-p1)/(1-p0)) on loss) [I]: p0/p1 .5503/.58 about 1,065 legs if real, 745 if null; .5425/.575 892/624; .5345/.57 750/525. Wald ignores clustering: count one leg once and widen by day.
- **Anytime-valid alternative** [M method]: wealth `E_n = prod(1 + lam*(hit_i - p0_i))`, lam fixed before each bet; stop "real" when E >= 1/alpha. Valid under any peeking; handles a different break-even per leg.
- **Clustering**: within-game shared outcomes cut effective sample to about 56% in an NFL play-level study [M, arXiv 2406.16171]. Ours: design effect = var(day-bootstrap ROI) / var(iid ROI); divide n by it.

## 7. Season weighting

- Weight `w = 0.5^(age_games/h) * s^(season_boundaries)`; `n_eff = (sum w)^2 / sum w^2`. Fit h per component and s by walk-forward leg log loss [I].
- Component h starting grid from DARKO: minutes {1,2,4,8}, usage {8,17,30}, rates {20,40,75}. Prior-season switch point from the stabilization table: points and minutes about 5-10 games, assists 10-15, rebounds 15, threes 20+.
- Environment correction for carried-over values: multiply by league ratio (PTS .975, pace .985, TRB .991, AST .985, FTA 1.021).
- A football Elo study found selected recent-form weights mostly tiny (0.05-0.10 per match) with Brier gains <= 0.005 [M, arXiv 2612.16804]: expect little from fast decay on outcomes.
- Regime tags per slip: season, payout-table version (UD 4F before/after 11-25), rule-emphasis era.

## 8. Risk

165 days, 4 slips a day from one shared pool of K legs, flat 1u, independent legs (correlation and missed days make it worse) [I, 3,000 runs]. "Under water" = longest run of days below the previous peak.

| Structure | p | K | ROI | lose season | losing days | losing streak med/95% | under water med/95% | max DD med/95% |
|---|---|---|---|---|---|---|---|---|
| UD 2 | .56 | 24 | 9.6% | 7% | 63% | 9/15 | 51/131 | 27/53u |
| UD 2 | .58 | 24 | 17.8% | 0.3% | 59% | 8/13 | 32/78 | 20/36u |
| UD 3 | .56 | 24 | 14% | 7% | 46% | 6/9 | 54/135 | 41/78u |
| UD 3 | .58 | 8 | 27% | 0.9% | 48% | 6/9 | 37/96 | 38/70u |
| UD 3 | .58 | 24 | 27% | 0.3% | 42% | 5/8 | 33/82 | 32/56u |
| PP 3P | .56 | 24 | 5% | 27% | 46% | 6/9 | 80/161 | 52/98u |
| PP 3P | .58 | 24 | 17% | 2% | 42% | 5/8 | 42/110 | 34/64u |
| PP 4F | .58 | 24 | 17% | 0.8% | 53% | 7/11 | 36/88 | 24/44u |
| PP 5F | .56 | 8 | 12% | 17% | 68% | 11/17 | 69/155 | 58/109u |
| PP 5F | .56 | 24 | 12% | 9% | 62% | 9/14 | 57/138 | 38/72u |
| PP 5F | .58 | 24 | 27% | 0.1% | 56% | 8/12 | 31/72 | 25/44u |
| PP 6F | .58 | 8 | 40% | 6% | 72% | 12/20 | 56/134 | 78/147u |
| PP 6F | .58 | 24 | 39% | 1% | 74% | 13/21 | 42/99 | 55/98u |
| PP 3F | .58 | 24 | +0.9% | 41% | 43% | 5/8 | 91/163 | 27/55u |

- Widening the pool from 8 to 24 legs at equal edge cuts 95th-percentile drawdown about 20-45% on 3-6 picks.
- A real 14% edge (UD 3, .56) can sit under water for 135 days of 165. Do not kill a strategy on a slump inside its simulated 95th percentile.
- Longest run approx: `log_{1/q}(n*(1-q))`, q = loss probability [theory, csun].
- Drawdown-constrained Kelly [M theorem, Busseti-Boyd]: require `E[(r'b)^-lambda] <= 1`, lambda = ln(beta)/ln(alpha), then P(wealth ever < alpha) < beta. Fraction c of Kelly: P(ever halve) about 0.5^(2/c - 1): full .5, half .125, quarter .008 [theory, continuous approximation].

## 9. New ideas (not in R1 or the R/T/L/C/S/G lists)

DB = our history, FWD = forward logging.

| # | Idea | Data | One-line test |
|---|---|---|---|
| 1 | L10 bin as residual to price | DB | add L10 bin to logit(devig p); keep only if walk-forward log loss falls |
| 2 | L10 current-season-only vs carried-over window | DB | same residual test, two windows, Nov and Dec |
| 3 | Per-component half-life projection (minutes x rate) | DB | grid h per component; compare log loss at the app line with one-half-life version |
| 4 | Stat-specific prior switch (PTS 10, AST 15, REB/3PM 20+) | DB | vs uniform n/(n+3) on games 1-25 |
| 5 | League-ratio correction of carried-over stats | DB | 26/27 games 1-25 with and without the ratios |
| 6 | Line-minus-median z, never mean | DB | bucket devig residual by (line - median L20)/sd vs the mean version |
| 7 | Skew flag (mean > median) x Under for 3PM/STL/BLK | DB | residual hit vs devig p by skew tercile |
| 8 | Minutes reversion after 34+ or under 28 minutes | DB | did the line move with the outlier game; residual of the fade side |
| 9 | Void-probability model from b2b and status | DB | value slips with DNP downgrade; compare ROI Power vs Flex when p_void > .08 |
| 10 | Eastward jet-lag home Under (REB, PTS) | DB schedule | flag home teams back after eastward travel; residual by stat |
| 11 | P(margin >= 20) from our spread history x blowout over-rate gap | DB | logistic on spread; apply as p haircut to starter overs, test calibration |
| 12 | DvP only where gap is large (C and SG points) | DB | residual vs devig p for top/bottom five, season window only |
| 13 | Rematch history as placebo feature | DB | must show zero; if a pipeline gate passes it, the gate is too loose |
| 14 | Role-similarity minutes to beneficiaries vs price | DB | compute sim_j for absences; residual of overs by tercile |
| 15 | Book-specific reaction order after report (FanDuel first, DraftKings stale) | FWD / timestamped snapshots | when FD moved and DK or app has not, take FD's devig p |
| 16 | Use price move, not number move, for threes and other low counts | DB snapshots | veto on devig-p change >= 3 pts at unchanged line |
| 17 | Build time vs line stability (24 h 29% off close, 30 min 6.7%) | DB | CLV by minutes-to-tip bucket |
| 18 | Q1 props: whole-first-quarter rate | DB PBP | residual of 1Q overs for players with >60% whole Q1 |
| 19 | CLV-slope certification of each signal | DB | slope of hit on (p_close - p_entry) inside the signal's legs |
| 20 | E-value monitor per live strategy with per-leg break-even | FWD | replay past seasons; false-stop and detection times |
| 21 | BHY haircut over the whole tried family | DB | report survivors at p' <= .05 next to raw |
| 22 | EB shrink factor 1 - 1/Var(t) per strategy family | DB | if factor near 0, discard the family |
| 23 | Effective-trial count by clustering strategies on slip overlap | DB | cluster at Jaccard .5; use cluster count in E[max] |
| 24 | Day design effect before any sample claim | DB | day bootstrap vs iid variance ratio |
| 25 | Negative-control features (jersey parity, weekday of birth) | DB | run through the same search; their best ROI is the noise floor |
| 26 | Variable slip size by the day's p vector (add-a-leg rule) | DB | vs fixed size, same legs |
| 27 | Unequal-leg allocation: strong legs together vs spread | DB | same legs, both groupings, ROI and drawdown |
| 28 | Pool width K as a parameter (8..30) under fixed slips/day | DB | ROI and 95th DD by K; find where added legs lose edge |
| 29 | Rank-depth isotonic curve per prop x side | DB | section 1 method, choose N walk-forward |
| 30 | Positive pairs inside Flex, not only Power | DB + quotes | ROI with and without, after app repricing |
| 31 | Slump stop-rule from simulated under-water 95th pct | DB | compare to fixed 14-day trailing drop (T13/T14) on kept profit |
| 32 | Risk-constrained Kelly stake (lambda) vs flat vs quarter | DB | growth and max DD across both seasons |
| 33 | Regime tag for payout tables; re-price history per regime | DB | strategy ranking under old vs current UD 4F |
| 34 | Offensive-foul emphasis: screeners and drivers fouls/TO/minutes | DB | 26/27 vs 25/26 offensive-foul rate by player; residual of their unders |
| 35 | Demon/goblin implied p = M^(-1/n) vs alt consensus (research only, never shown as regular) | FWD quotes | margin per tier |

## 10. Sources fetched this round (2026-12-22/23)

steezanomics.com/learn/: index, do-l5-l10-prop-trends-matter, how-often-do-nba-player-prop-overs-hit, overs-vs-unders-player-props, does-defense-vs-position-matter-for-nba-props, nba-defense-vs-position-season-rank-vs-last-10-games, do-nba-starters-play-fewer-minutes-on-back-to-backs, do-nba-players-repeat-a-big-game-against-the-same-team, are-alt-lines-worse-odds-than-the-main-line, lakers-props-without-austin-reaves, how-often-do-nba-starters-play-the-whole-first-quarter, can-you-trust-nfl-prop-hit-rates-early-in-the-season.
basketball-reference.com/leagues/NBA_2027.html, /NBA_stats_per_game.html; dunkest.com/en/nba/news/247422; sports.yahoo.com/articles/2026-2027-nba-rule-points-092230252.html; abovethebreak.substack.com/p/free-throws-are-back-with-a-vengeance; frontofficesports.com/article/have-nbas-load-management-fixes-worked-stars-suggest-not.
sickfade.com/overs-vs-unders; upside.tools/research (+ unders-vs-overs-player-props, last-5-stats-already-priced-in); basketballpropbets.com/articles/prop-bet-win-rates (unsourced, not used); datastreak.com/insights/nba-blowouts-4th-quarter-props, /why-unders-hit-more-than-overs-player-props; nbaanalytic.com/articles/how-often-is-an-nba-game-actually-close.html; boydsbets.com/ats-margin-standard-deviations-by-point-spread; dev.to/scrapemint (line at average); etparlays.com/learn/nba-early-season-props; darko.app/about; probetrics.com/studies/prop-line-movement; 4for4.com/effect-reverse-line-movement-dfs-player-performance.
oddsightseer.com/blog/underdog-best-entry-types-after-payout-change; help.underdogsports.com/en/articles/13780101; oddsreference.com/dfs/pickem/pickem-platform-comparison (stale 07-19); propsedge.io (prizepicks-optimizer; nba-demons-goblins); sznlab.com/guides/prizepicks-goblins-demons; stokastic.com (nba-pickem-correlation-strategy; what-are-demons-and-goblins); shrstats.com/teammate-correlation-overview.
github.com: noahowsh/nba-props-backtest, BryGo1995/odds-pipeline/pull/25, Eth91/tennis-odds-collector/pull/74, bobnapor/VSCodeWorkspace/pull/5, vincentploum-cmyk/idea-wheel/pull/173, chmoses98/nba-edge-finder/issues/39.
arxiv.org: 2611.10152, 2611.34688, 2604.24723, 2503.17927, 2602.06379, 2607.06502, 2612.16804, 2406.16171, 1603.06183. pmc.ncbi.nlm.nih.gov/articles/PMC9245584. open-familyoffice.com/research/closing-line-value. mql5.com/en/articles/25014. en.wikipedia.org/wiki/Deflated_Sharpe_ratio. papers.ssrn.com/abstract_id=2326253. people.duke.edu/~charvey (P120 Backtesting). csun.edu (LongRunPredictions). bashtage.github.io/arch (SPA).
Not reachable: sportico.com officiating article (robots), legionreport.com (robots), three MJACode/rodelBeronilla GitHub pages (limits/errors).
