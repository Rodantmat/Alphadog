# X2 ONLINE RESEARCH R3: where each app's own pricing may be soft (2026-12-23)

Companion to X2_ONLINE_R1.md and X2_ONLINE_R2.md; repeats are only there to mark a conflict or a change.
Tools: WebSearch / WebFetch. Tags: **[M]** measured by the source (sample stated), **[C]** claimed or operator statement, **[I]** my inference or arithmetic.
[Sn] = source table in section 12 (URL + page date). All pages fetched 2026-12-23 (some from the fetch service's stored copy) and read through WebFetch summaries, not raw text. Re-open a page before building on one number.

## 0. Headlines

1. **No source measures a positive-EV soft spot on Sleeper, Betr, Fliff, or PrizePicks demons/goblins.** What exists is price structure and data availability. Every soft spot below is a hypothesis to test on our data unless marked [M].
2. **Underdog: the multiplier a pick'em entry gets looks much worse than the `american_price` in the same feed** [I from one sample, section 5]. Value Underdog legs from the multiplier, never from american_price.
3. **Sleeper moves multipliers far more often than lines** (18 payout moves vs 1 line move in 120 s, one snapshot) [M, S9]. A staleness or CLV measure that watches only the number misses Sleeper's repricing.
4. **Fliff is the most expensive book measured (9.04% hold on NBA points) but its price predicts about as well as the market** [M, S23, S44]. Use it as an information source; bet it only where it is the best price (about 1.5% of sides) [M, S24].
5. **UD 4-flex 1.2x still has no second source.** Help page (09-25) 6x/1.4x; a calculator checked 11-14 (before the date) 1.4x; OddsAssist (modified 12-07) 1.5x, stale; Upside (modified 12-04) 7.2/1.5. Nothing dated after 11-25 confirms or denies it. Settle with an in-app quote.
6. **California availability conflicts.** OddsAssist (12-07) says Underdog standard Pick'em is not offered in CA (Drafts, Champions, Predict are) [C, S36]; lines.com (checked 12-01) says CA is not on the Pick'em exclusion list [C, S35]. Sleeper Picks is listed for CA [C, S14]. The app is the only proof.

## 1. Soft spots per app, with evidence strength

| App | Candidate soft spot | Strength |
|---|---|---|
| Sleeper | per-side multipliers that lag sharp moves; low-attention lines | very low (hypothesis; data is collectable) |
| Fliff | the few sides where Fliff is best price; boosted odds usable with Fliff Cash | low (price share measured, edge not) |
| Betr | free daily pick, boosts, No Sweat; server-side entry pricing | very low |
| PrizePicks | stale goblin/demon alternates after the standard line moves; flash-sale lines | low (move rates by tier measured, one day) |
| Underdog | 1.0x sides where sharp p is far from 50%; disagreement between its own three price sets | low (price structure observed, outcomes not) |

## 2. Sleeper

- Each side has its own multiplier, likelier outcome pays less [C, S2]. Observed 1.15-3.53 with 1.78 most common on 09-22 [M, S9]; a 10-26 slate showed 1.58-2.11 [M, S12]. One run's margin (sum of 1/multiplier minus 1) about 0.12 [M, S3], against about 0.069 median hold at books [M, S23].
- Break-even per leg = 1/multiplier: 1.78 -> 56.2% [S3, S12]. With the repo's measured size bonus (1.08 at 3 legs, 1.10 at 4) the 1.78 break-even is about 54.8% / 54.9% [I].
- Entry 2-8 picks, max 100x, $5,000 max win per entry, $1-500 entries [C, S2, S6].
- Multiplier boosts and payout boosts: terms are per promo; extra winnings may be paid as play-through credit that must be used within 30 days [C, S4, S5]. No standing boost percentage is published.
- PicksVS (pool + guaranteed side): guaranteed part pays entry x VS score; regular pool 1st place 100x [C, S7].
- **Alternates conflict:** one vendor saw no ladders on the public board on 10-29 (one line per player/stat/game) [S3]; another offers an alternate-line switch with an example 2.0x at 22.5 vs 1.25x at 14.5 [S8].
- The public board carries `pick_popularity` and over/under **pick counts** (sample 115 / 23) [S8]. No other app exposes its own order flow like this.
- Tool coverage: Upside, OddsJam (Fantasy plan), Sharp App, OddsShopper cover Sleeper; Outlier does not [S10]. None publishes a measured Sleeper edge. OddsShopper's author says dynamic pricing is usually worse than a sportsbook [C, S2].

## 3. Fliff

- Median hold, NBA morning boards 10/21-22: Fliff 9.04% vs BetOnline 6.41, Bovada 6.71, DraftKings 6.75, Hard Rock 6.78, Fanatics 6.80, theScore 6.84, Pinnacle 6.96, FanDuel 6.98, BetMGM 7.11, Caesars 7.16, betPARX 7.18, BetRivers 7.66 [M, S23].
- Best price share, 10/21-26, 49 games: over 54 of 3,543 quoted sides (1.5%), under 50 of 3,497 (1.4%) [M, S24].
- Accuracy: -1.6 bp Brier vs same-line market (95% -3.3 to +0.2), 22,213 NBA props, 30 days [M, S44].
- Redemption: min 50, max 1,000 Fliff Cash a week, 5,000 a month [C, S27]. Play-through 1x-20x per award; each play counts the lesser of risk or net win; oldest pod first [C, S26, 2024-10-23]. Daily boosted odds apply to Fliff Cash too [C, S25].
- Value of an award with play-through N is roughly `award*(1 - N*0.09)` at straight-bet hold, so N above about 11 is worth nothing and parlays cost more [I].
- No measured +EV method and no published max stake or parlay table found.

## 4. Betr

- Table read 12-17 [C, S15]: Perfect 2/3/4/5/6/8 = 3/5/10/20/35/100x. Dynamic: 3: 2.25 / 1.25; 4: 5 / 1.5; 5: 10 / 2.5; 6: 20 / 1.25 / 1.05; 7: 35 / 2 / 1.25; 8: 50 / 5 / 1.5.
- **Conflicts with the Flex table in R1** (3: 3x/1x; 5: 10/2/0.4). Never hard-code; quote each entry.
- Perfect break-even per leg [I]: 2: 57.7, 3: 58.5, 4: 56.2, 5: 54.9, 6: 55.3, 8: 56.2.
- Entry types that change the multiplier: Edge picks, Boosts, Anchors, Edge Combos; no published rule [C, S17]. Free daily pick, Boosted picks, No Sweat refunds [C, S15]. At least two teams.
- **All-under discount: nothing found** beyond the repo's own observation (3 unders 5.5x).
- Coverage: Upside, OddsJam, Sharp App [S10]. One scanner disables Betr Perfect for lack of a published grid [S39].

## 5. Underdog

- Modifiers 09-22: range 0.60-19.82; 3,483 of 9,122 sides (38%) at 1.0 [M, S29].
- The feed has three price sets (multiplier, american/decimal, "fantasy" odds) that disagree and are not derived from one another [M per vendor, S29].
- Sample main line 10-29 [M, S30]: over 0.79x with american -179; under 1.19x with +145. At the 2-pick standard per-leg base sqrt(3.5)=1.871 the entry really pays 1.48 (about -209) and 2.23 (about +123). Implied overround: about 12.6% on the multipliers vs 4.9% on american_price [I, one line; measure across the board].
- Churn: 3.1% of 5,542 lines changed in 9 min; 17% of 6,182 in 25 min (line, multiplier, price or status; one pair each) [M, S29].
- Correlation: positive lowers, negative raises; no numbers, only QB-receiver examples [C, S31]. Same-game scaling size: nothing found.
- Promos: Supercharge (random, extra fee, boost paid as 1x play-through credit) [C, S32]; Boost Builder starting near 10% [C, S36]; a voided or tied modifier pick loses the boost even on flex [C, S33].
- Champions: payout depends on the pool and ties split; stated prizes are guaranteed; same hit rules as Standard/Flex; no field size [C, S34, S33, S37].

## 6. PrizePicks

- **Goblin/demon:** no formula published [C, S19]; the per-line multiplier is absent from a public API [S20]. A feed that applied flat 0.7 goblin / 1.55 demon to every line produced false demon edges of +20-26%; the fix treats a multiplier repeating on 90%+ of an app's alternate lines as a default [M code, S21, 10-02]. Check our stored board for this.
- A third-party approximate table (2-pick goblin 2x vs standard 3x) is unmeasured and internally inconsistent; do not use [S22].
- Board mix in one 12-23 snapshot, all sports: demon 68%, goblin 20%, standard 12% [M, S20b].
- Share of offers whose line changed before tip, NBA one day (11-01): standard 47.6%, demon 28.0%, goblin 13.0% [M, S51]. Alternates sit still more often.
- **No measured case of a demon or goblin being +EV against sportsbook alt prices was found.** The method (3+ books at the same alternate number) is described without results [S38].
- Same team or game may pay less, no numbers [C, S18]. Arena scoring: demon win 1.05, standard 1, goblin or discounted 0.95, same-player stack 0.95 per win [C, S18, 10-19].
- Flash Sale: one lineup per user, lower More number at the same payout; Less must use the non-discounted number [C, S40].
- Table conflict: an undated intercom article shows 3-Power 5x and 3-Flex 2.25/1.25 [S41], unlike R1's help-center values (6x, 3/1). Treat as stale or state-specific.
- California Arena vs standard payouts: the operator says they are identical [C, search-result title only, x.com/PrizeSupport/status/1940485651767742568, about 2025-07]. No independent check found.

## 7. Converting a book price to a different line

Published practice:
- Negative binomial for points, rebounds, assists, threes, stocks and combos; calibration on 31,982 picks 11/04-12/10: predicted 50-55 -> 51.7, 55-60 -> 56.2, 60-65 -> 60.5, 65-70 -> 64.7, 70-75 -> 68.6 [M, S45, proxy lines, not real ones].
- `Var = mu + c*mu^p` with isotonic correction of P(over); points variance/mean about 3.3 from 4-point to 23-point players; c and p not published [M, S46]. Out-of-sample 2025-26/2026-27; not scored against market lines.
- Scanners that skip any book quoting a different line [S39]; SmartStake converts across lines by sport and market but does not publish how [S42].
- **No source published fitted per-stat dispersion values or accuracy of line conversion against real NBA odds.**

Starting priors [I, from general knowledge, NOT sourced except points 3.3; fit before use]. "Step" = probability moved by one whole unit of line near the median (computed):

| Stat | var/mean prior | example mean | sd | step |
|---|---|---|---|---|
| Points | 3.3 [S46] | 10.5 / 20.5 | 5.9 / 8.2 | 7% / 5% |
| PRA | 3.0 | 30.5 | 9.6 | 4% |
| Rebounds | 1.5 | 5.6 / 10.6 | 2.9 / 4.0 | 14% / 10% |
| Assists | 1.4 | 3.6 / 8.6 | 2.2 / 3.5 | 18% / 12% |
| Threes | 1.15 | 2.0 | 1.5 | 26% |
| Turnovers | 1.1 | 2.2 | 1.6 | 25% |
| Steals | 1.0 (Poisson) | 1.0 | 1.0 | 37% |
| Blocks | 1.15 | 0.8 | 1.0 | 33-48% |

Use: anchor the player's mean so the model reproduces the book's devig p at the book's line, then read p at the app line. Half a point on a count stat only matters if it crosses an integer.

## 8. Sharpness and consensus

PropLine NBA props, last 30 days to about 12-23, Brier in bp vs other books on the same line (higher better) [M, S44]: Polymarket US +9.4 (47,017; only one clearly beating), Bet105 +6.1 (320), Kalshi -1.1 (45,120), Fliff -1.6, Novig -2.2 (73,073), theScore -2.2, DraftKings -2.6 (19,737), BetRivers -4.3, Hard Rock -4.3, BetMGM -4.7, Pinnacle -5.0 (7,037), ProphetX -7.4 (77,920), Bovada -7.9, FanDuel -8.5, BetOnline -8.8.
This disagrees with the Upside weights in R1 (Novig 7, Kalshi 7, DK/ProphetX/Pinnacle 1.4). Fit our own.
Minimum books: one repo uses a median no-vig only with 3+ books at the same line [S46]; SmartStake lets users set required books and a minimum sharp count, default not published [S42]. Circa: no NBA prop measurement found.
Kalshi NBA props 2025-26 [M, self, S49]: price "well calibrated" but order flow one-sided; resting NO on every line +1.65c per contract (33,475 fills), resting YES -2.03c (9,258). Consensus-filtered market making +3.8c (95% 0.66-6.97, in-sample). So use the mid, not last trade.

## 9. Timing

- Unmeasured estimates only: repricing 5-15 min (fast) to 30-60 min (slow) after confirmed news; openers can hold 18-24 h [C, S47]. "PrizePicks can lag about a day" [C, S48]. R1/R2 have the measured sportsbook lags.
- **No measurement of pick'em-app lag after injury news and no CLV study of pick'em entries found.** Our own timestamped snapshots are the only route. A vendor API started recording PrizePicks history on 10-28 (free tier 7 days) [S20], not usable for backtests of past seasons.

## 10. Low-volume and exotic props

- Hold: steals 7.78%, blocks 7.63% vs points 6.84, rebounds 6.93, assists 6.89, PRA 6.93, threes 6.91 [M, S23].
- Steals: overs hit 43.2% of 7,017 graded main-line props (lines mostly 0.5) [M, S50, 09-07]; so unders about 56.8% at half lines [I]. Books price the under as the favorite; the question is whether an app offers Less at flat price.
- Double-doubles: minutes-driven pricing, no hold data [C, S52]. First-quarter, offensive rebounds, fantasy score: **no pricing study found**. NBA fantasy score weights pts 1, reb 1.2, ast 1.5, blk/stl 3, TO -1 [C, S53].
- Alt ladders: one page puts most of the overround on the long side (about 90% in its example) and 12-18% margin on combo alts three steps out [C, S54].
- Rejected: "unders hit 60.3% vs overs 51.6%" (no source, sums above 100) [S55].

## 11. New testable ideas (not in R1, R2 or their idea lists)

DB = history we hold (check the field is stored); FWD = forward logging.

| # | Idea | Data | One-line test |
|---|---|---|---|
| 1 | UD: entry price from multiplier vs american_price gap | DB UD fields | board-wide overround of each; which predicts hits better (log loss) |
| 2 | UD: calibration by multiplier bucket x side x stat | DB | hit minus bucket break-even, day bootstrap, walk-forward |
| 3 | UD: 1.0x sides where sharp p is at least break-even +2 | DB | share of all positive-gap legs that are 1.0x, and their hit rate vs modified |
| 4 | UD: three price sets disagreement as a veto | DB/FWD | residual of hit vs sharp p by (fantasy odds - multiplier implied) |
| 5 | Sleeper: multiplier move with unchanged line | FWD (stored 54+ days if timestamped) | residual of hit on change in devig multiplier p |
| 6 | Sleeper: calibration by multiplier bucket | DB | hit minus 1/m per bucket and side |
| 7 | Sleeper: cheap-overround lines (1/m_o + 1/m_u low) | DB | ROI by overround tercile at equal sharp gap |
| 8 | Sleeper: pick-count share fade/follow | FWD | residual vs sharp p by over-share tercile |
| 9 | Sleeper: low total pick count = stale line | FWD | gap to sharp and hit residual by count quartile |
| 10 | PP: stale goblin/demon after the standard line moved | DB/FWD | alternates unmoved after a standard move of 1+: hit vs implied p |
| 11 | PP: flat/default multiplier guard | DB | flag any multiplier on 90%+ of alternates; exclude and re-run affected results |
| 12 | PP: per-player sd implied by the goblin-standard-demon ladder | FWD quotes | compare with our sd; do large disagreements predict hits |
| 13 | PP: Less on a player whose flash sale is live | FWD | hit of Less at the standard number vs sharp p |
| 14 | PP Arena: entry composition vs realized payout | FWD owner entries | paid vs table by demon/goblin/stack mix |
| 15 | Champions: less-popular legs reduce prize splitting | FWD | realized payout vs popularity of legs |
| 16 | Per-stat dispersion fitted from cross-book different lines at one timestamp | DB | choose dispersion that makes both books' devig p agree; no outcomes needed |
| 17 | Var = mu + c*mu^p plus isotonic vs constant var/mean | DB game logs | log loss at book lines, both seasons |
| 18 | Per-player sd from book alt ladders vs population sd | DB alt odds | log loss on translated-line legs |
| 19 | Alt devig putting margin mostly on the long side | DB | log loss on alt rungs vs multiplicative |
| 20 | Fliff price added to the consensus | DB | walk-forward log loss with and without |
| 21 | Pinnacle and FanDuel down-weighted for NBA props (PropLine ranking) | DB | same test, drop-one-book |
| 22 | YES-side shade when an exchange is the fair price | DB/FWD | hit minus mid by side of the exchange market |
| 23 | Steals/blocks Less at flat app price | DB | hit of every app-offered Less vs break-even, by line and player role |
| 24 | Off-market sides (app better than every book): error or adverse selection | DB | hit vs sharp p on these sides only |
| 25 | Decay of edge between build and placement | FWD re-reads | EV change after 10/30/60 min per app; set a re-check gate |
| 26 | Cross-app disagreement (UD vs Sleeper implied p, same line) | DB | when they differ 4+ pts, which side hits |
| 27 | Fliff award valuation gate: use only when N*hold < 1 | math + ledger | value each award before play |
| 28 | Per-state format registry (what CA can actually place) | app check | strategies ranked only over placeable formats |

Top 15 by expected value then cheapness: 1, 11, 2, 16, 3, 10, 6, 5, 23, 24, 25, 21, 26, 7, 18.

## 12. Sources (URL, page date)

| Key | URL | Page date | Type |
|---|---|---|---|
| S1 | smartstake.app/learn/how-to-beat-prizepicks | 2026-09-23 | C |
| S2 | oddsshopper.com/articles/comparisons/how-to-play-sleeper-picks | 07-30 | C |
| S3 | apify.com/logiover/sleeper-picks-scraper | obs. 10-29 | M (vendor) |
| S4 | support.sleeper.com/en/articles/10722683-multiplier-boosts | 11-18 | C (operator) |
| S5 | support.sleeper.com/en/articles/10104136-payout-boosts | 02-19 | C |
| S6 | support.sleeper.com/en/articles/5556078-sleeper-picks-basics | undated | C |
| S7 | support.sleeper.com/en/articles/9047931-picksvs-rules | 02-13 | C |
| S8 | apify.com/zen-studio/sleeper-player-props | 04-09, mod. 12-16 | M (vendor) |
| S9 | apify.com/neverempty/sleeper-player-props-scraper | obs. 09-22 | M (vendor) |
| S10 | upside.tools/compare/best-dfs-pickem-optimizers | 11-22 | C |
| S12 | github.com/dachhack/stathead/pull/598 | 10-26 | M |
| S14 | bettorsinsider.com/fantasy/reviews/sleeper/ | 05-27 | C |
| S15 | oddsassist.com/dfs/betr-picks/ | 12-17 | C |
| S16 | gameofskill.gg/betr-picks-review | 12-2026 | C |
| S17 | ssbet.io/betr-vs-prizepicks/ | 10-27 | C |
| S18 | prizepicks.com/help-center/potential-outcomes | 10-19 | C |
| S19 | sznlab.com/guides/prizepicks-goblins-demons | 10-23 | C |
| S20 | prizepicksapi.com/docs | 12-2026 | C |
| S20b | prizepicksapi.com/ | 12-23 | M (vendor) |
| S21 | github.com/dafonsed/NFL-Lab/pull/29 | 10-02 | M (code) |
| S22 | heatcheckhq.io/blog/prizepicks-demons-goblins-explained | 04-16 | C |
| S23 | steezanomics.com/learn/how-much-does-an-nba-player-prop-cost-you/ | 10-28 | M |
| S24 | steezanomics.com/learn/which-sportsbook-has-the-best-nba-player-prop-odds/ | 10-28 | M |
| S25 | oddsplays.com/reviews/fliff/ | 11-05 | C |
| S26 | fliff.zendesk.com/hc/en-us/articles/21474489587730-Play-Through-Conditions | 2024-10-23 | C |
| S27 | bettingusa.com/sports/reviews/fliff/ | 11-19 | C |
| S28 | thelines.com/betting/social-sportsbooks/fliff/ ; xclsvmedia.com/fliff-cash-redemption-caps-2026-novig-rebet-prophetx-power-user-switch/ | 12-10 ; 05-19 | C |
| S29 | apify.com/neverempty/underdog-player-props-scraper | obs. 09-22 | M (vendor) |
| S30 | apify.com/logiover/underdog-fantasy-scraper ; apify.com/neuro-scraper/underdog-fantasy-player-props-scraper | obs. 10-29 ; undated | M (vendor) |
| S31 | help.underdogsports.com/en/articles/11010091-correlated-picks-how-stacking-players-affects-your-payout-multiplier | 2026 | C |
| S32 | help.underdogfantasy.com/en/articles/11419358-supercharge | undated | C |
| S33 | help.underdogsports.com/en/articles/10730924-payout-differences-and-discrepancies | 09-09 | C |
| S34 | help.underdogsports.com/en/articles/12341099-champions-faq | 09-28 | C |
| S35 | lines.com/dfs/underdog-fantasy | 12-18 | C |
| S36 | oddsassist.com/dfs/how-underdog-works/ | 12-07 | C |
| S37 | rotogrinders.com/sports-betting/underdog-fantasy/champions | 10-09 | C |
| S38 | propsedge.io/cheat-sheets/nfl-demons-goblins | undated | C |
| S39 | github.com/anthonymorelli/vigil | 10-30 | M (code) |
| S40 | prizepicks.com/promos/discounts | undated | C |
| S41 | intercom.help/prizepicks/en/articles/9047668-payouts-explained | undated | C (likely stale) |
| S42 | smartstake.app/learn/fantasy-2-0 ; /prizepicks-optimizer ; /how-does-prizepicks-make-money | 09-24 ; 10-19 ; 10-18 | C |
| S44 | prop-line.com/sportsbook-accuracy | rolling 30d | M |
| S45 | github.com/justintosu/linelab | 12-2026 | M (self) |
| S46 | github.com/ejuntan/nba-prop-finder | 11-2026 | M (self) |
| S47 | nbaplayerbets.com/articles/nba-injury-news-prop-betting/ | 07-22 | C |
| S48 | scoutsintel.com/articles/prizepicks-line-shopping.html | 12-13 | C |
| S49 | github.com/akilatrades/sports-market-maker | 10-19 | M (self) |
| S50 | datastreak.com/insights/bet-nba-steals-props | 09-07 | M |
| S51 | dev.to/johnnycapital/how-often-do-prizepicks-lines-move-before-tip-off-a-small-nba-study-and-code-to-check-tonights-1p15 | 11-2026 | M (1 day) |
| S52 | landyourbets.com/how-to-bet-nba-double-doubles | 04-2026 | C |
| S53 | pickfinder.app/prizepicks | 11-01 | C |
| S54 | nbaplayerpropbets.com/articles/alt-line-strategy-nba-props/ | 07-14 | C |
| S55 | basketballpropbets.com/articles/under-vs-over-props-strategy/ | 07-25 | C (rejected) |

Also read, little or nothing usable: help.outlier.bet/en/articles/13003913 (11-20); rotogrinders.com/fantasy/prizepicks-promo-code/demons-and-goblins; stokastic.com (what-are-demons-and-goblins-at-prizepicks, 07-31; prizepicks-vs-underdog-vs-sleeper, 07-21); upside.tools/research/prizepicks-vs-underdog-pricing (mod. 12-04); upside.tools/learning-center/sharpest-sportsbooks (10-15, no NBA weights); betbetter.world/studies/state-of-the-vig-2026 (09-09, NBA preseason prop margin 6.84% on 135,666 markets); propellerpicks.com/tools/underdog-payout-calculator (11-14); oddsassist.com/dfs/how-prizepicks-works (12-20); betravon.com/blog/prizepicks-break-even-win-rate; propsbot.ai/prizepicks-cheat-sheet-today-nba (10-20); gambeta.ai/en/blog/nba-player-props-ai-guide; harvardsportsanalysis.org/2023/05/moneyb-ball (salary study, off topic); github.com/chmoses98/nba-edge-finder/pull/4 (09-23, raw market beat hybrids in all 8 families); github.com/pbwitt/fourth-and-value/pull/154; gamblingsite.com/research/closing-line-report-july-2026; smartstake.app/learn/kalshi-vs-sportsbook (MLB only).
Not readable: the X post on the UD cut (robots), help.betr.app/en/articles/9461944, leanbackplayer.com California thread, line-reaper-backend PR 237 (repo disabled), several GitHub pages (fetch limit), dumbmoneypicks.ai, one huggingface file. Reddit threads did not surface.
