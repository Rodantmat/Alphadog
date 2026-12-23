# X2 ONLINE RESEARCH R1: where pick'em edge comes from and what ROI is realistic (2026-12-23)

Tools: WebSearch / WebFetch only. No paid services, no sign-ups. Only this file was written; DB reads were SELECT only.
Evidence tags: **[M]** measured (sample stated by the source), **[R]** operator rule / help page, **[C]** claim or opinion, **[I]** my inference or arithmetic. Web pages were read through WebFetch summaries, not raw text; re-open a page before building on one number. Vendor blogs (Upside, SmartStake, Sickfade, PropLine, OddsShopper) sell tools.

## 0. Headlines

1. **Code vs payout mismatch in the repo.** `nba/final_slips_build.py` (lines 71 and 862) pays the Underdog 4-pick Flex one-miss tier at **1.5x**. The Underdog help page says **1.4x** [R, 2026-10-04]. The repo's own entry quote of 10-21 also implies 1.4 (prod modifier 0.9711, one-miss offer 1.63 = 1.4 x 1.17) [M, `nba_market.ud_payout_quotes`]. `build_ud_slip_engine.py` already uses 1.4. A third party reports a further cut to **1.2x on 2026-11-25** [C, one source, not verified]. UD 4-flex is a main set, so its backtest ROI is overstated: per-leg break-even 53.21% (1.5) vs 53.70% (1.4) vs 54.69% (1.2).
2. **The 4-pick all-hit 7.2x needs an in-app check.** The help page still says 6x [R, 09-25 and 10-04]. The 10-21 probe returned 7.2 exactly [M]. A 4-flex quote with a one-miss value taken today settles both numbers.
3. **No published, audited pick'em ROI exists** in what I could reach. The large tracked samples are sportsbook single bets, and they show **+2% to +4% per bet** (section 4).
4. **30-45% ROI per entry needs every leg to be truly 57-62%** (table 2.2). Measured sharp-vs-app edges do not support that at volume. [I] A defensible planning range is **0-15% per entry**, with higher only on promos, boosts or short-lived stale lines.
5. **Legal risk.** California's AG opinion of July 2025 calls pick'em betting; PrizePicks and Underdog moved California users to peer-to-peer formats; on 2026-12-21 the AG sued DraftKings over DFS. The owner is in California, so help-center tables may not be what his account pays. Check the app.

## 1. Payout tables and rules

### 1.1 PrizePicks [R, help center updated 2026-12-10]
| Picks | Power | Flex all | -1 | -2 |
|---|---|---|---|---|
| 2 | 3x | 2x | 0.5x | |
| 3 | 6x | 3x | 1x | |
| 4 | 10x | 6x | 1.5x | |
| 5 | 20x | 10x | 2x | 0.4x |
| 6 | 37.5x | 25x | 2x | 0.4x |
- Some higher-risk Flex lineups may also pay with three misses (not on every lineup). New versus the repo.
- Several players from one game may pay less; no numbers published. Repo measurement: 2-Power 2.8-2.9x, 3-Power 5.75x, 4-6 Power not adjusted.
- Demon / Goblin / discounted lines alter the payout; numbers only on the details screen. Less is now allowed on some alternates (article 2026-09-04).
- Same-player stacks score 0.95 per winning pick (help, 10-19).
- **Ties and DNPs** drop one tier. **Reboots** (early exit for injury/ejection, More picks only) also drop a tier (help, 10-19). Sport coverage for NBA must be checked. I found no reboot handling in `final_slips_build.py`; a grader without it under-states PP More legs.
- **Early Exit** cash-out slider exists since 2025-11-04. Peer-to-peer "Arena" in some states.

### 1.2 Underdog [R, help center 09-25 and 10-04-2026]
| Picks | Standard | Flex all | -1 | -2 |
|---|---|---|---|---|
| 2 | 3.5x | n/a | | |
| 3 | 6.5x | 3.25x | 1.09x | |
| 4 | 12x | 6x (app probe 10-21: 7.2x) | 1.4x (reported 1.2x since 11-25) | |
| 5 | 20x | 10x | 2.5x | |
| 6 | 35x | 25x | 2.6x | 0.25x |
| 7 | 65x | 40x | 2.75x | 0.5x |
| 8 | 120x | 80x | 3x | 1x |
- Per-pick modifiers scale the payout. Modifier pick voided or tied = boost lost.
- **Correlated picks change the multiplier both ways**: positive correlation lowers it, negative raises it (help 11010091). Size not published.
- "Shifted payouts": a shift stays after a void (help, 09-09).
- Flex is for fantasy Pick'em only, not prediction entries. Ties/voids step down a tier; 3-flex reverts to 2-pick Standard 3.5x. Max 5,000x.
- "Insured" is now Flex. Repo: entry = floor2(base x product of modifiers); 2+ prediction-market legs need sign-in to quote.

### 1.3 Sleeper [R, support.sleeper.com 02-2026]
- 2-8 picks, per-pick multipliers, at least two teams. No formula or table is published.
- Flex: 3+ picks, one miss; two misses only with 5+; minimum Flex multiplier 1.25x. Voids removed; 2 left = 2-pick Max; one team left = refund.
- Repo measurement (supersedes any table): Max = product of leg multipliers x size bonus (1.08 at 3, 1.10 at 4); Flex = round robin of (n-1) sub-slips. NBA board about 1.78 per side.
- **The `SL5` PP-Flex-table proxy in `final_slips_build.py` is not Sleeper's payout.**

### 1.4 Fliff [R, contest rules v2.0, 10-05-2026]
- Contest multiplier built from selection multipliers. Max (all), Flex (one miss), SuperFlex (two misses); no table published; refund if fewer than 3 selections remain in Flex/SuperFlex.
- If one same-game pick is voided, all picks from that game are voided (settlements from 11-23).
- Pick'Em is listed only for CA, KS, KY, MN, NM, ND, OK, RI, SC, SD, UT, WV.
- Fliff Cash [R, sweepstakes rules]: must be played through before redeeming; minimum 50; one request per 5 days; up to $5,000 per period, may be capped $1,000/week; KYC; expires 30 days after last login. These rules reduce realizable value.
- Repo: selections about 1.80/1.85, so break-even 55.6% / 54.1%. **The `FL5` PP-table proxy is not Fliff's payout.**

### 1.5 Betr [R, help 16805326, 09-28-2026]
| Picks | Flex all | -1 | -2 | -3 |
|---|---|---|---|---|
| 2 | 2x | 0.5x | | |
| 3 | 3x | 1x | | |
| 4 | 6x | 1.5x | | |
| 5 | 10x | 2x | 0.4x | |
| 6 | 20x | 1.5x | 1x | |
| 7 | 35x | 2x | 1.25x | |
| 8 | 50x | 2x | 1.5x | 1.25x |
| 9 | 100x | 2x | 1.5x | 1.25x |
| 10 | 200x | 2x | 1.5x | 1.25x (-4: 1x) |
- Edge picks, boosts, anchors, Edge Combos change the multiplier. Perfect tables differ between third parties (3/5/10/20/35x on one); repo found Betr prices each entry on its server (all-Under 3-pick 5.5x). Never hard-code.

### 2.1 Break-even leg hit rate (independent legs, base tables, no modifiers) [I, computed]
| Picks | PP Power | PP Flex | UD Std | UD Flex | Betr Flex |
|---|---|---|---|---|---|
| 2 | 57.74 | 61.80 | 53.45 | - | 61.80 |
| 3 | 55.03 | 57.74 | 53.58 | 55.39 | 57.74 |
| 4 | 56.23 | 55.03 | 53.73 | 55.59 (help) / 53.70 (7.2,1.4) / 54.69 (7.2,1.2) | 55.03 |
| 5 | 54.93 | 54.25 | 54.93 | 54.75 | 54.25 |
| 6 | 54.66 | 54.21 | 55.29 | 53.82 | 54.56 |
| 7 | | | 55.08 | 55.42 | 55.26 |
| 8 | | | 54.97 | 55.07 | 54.08 |
Sleeper 1.78 per leg: 56.2%. Fliff 1.80 / 1.85: 55.6% / 54.1%. PP per-leg "-119" is about 54.3%.

### 2.2 Leg probability needed for a target entry ROI [I]
| Structure | 0% | +5% | +15% | +30% | +45% |
|---|---|---|---|---|---|
| UD 2 Std | 53.45 | 54.77 | 57.32 | 60.94 | 64.37 |
| UD 3 Std | 53.58 | 54.46 | 56.14 | 58.48 | 60.65 |
| UD 5 Std | 54.93 | 55.47 | 56.49 | 57.89 | 59.17 |
| UD 4 Flex (7.2/1.4) | 53.70 | 54.54 | 56.14 | 58.38 | 60.44 |
| UD 6 Flex | 53.82 | 54.35 | 55.34 | 56.71 | 57.95 |
| PP 3 Power | 55.03 | 55.93 | 57.66 | 60.06 | 62.29 |
| PP 5 Flex | 54.25 | 55.00 | 56.42 | 58.39 | 60.18 |
| PP 6 Flex | 54.21 | 54.74 | 55.75 | 57.13 | 58.39 |

## 2. Documented edge sources and measured size

| Source of edge | What was measured | Size | Confidence |
|---|---|---|---|
| App line/price vs sharp consensus | Sickfade tracker, 18,586 graded picks, 3%+ edge: 56.2% hit, +3.4% ROI (95% 2.1-4.8), first-posted price, self-graded [M] | small, real | medium |
| Best price vs sharp at same line (NBA props) | MJACode repo: unders beating Pinnacle no-vig, 25,204 bets 2023-26, +2.85% (90% 1.75-3.96); unused-season 2025-26 +2.1%; author expects ~+2% live [M, self] | +2% | medium |
| Model + price floors (NBA props) | Same author: 66,588 bets, +3.6% at 5 books, +1.45% at second-best price; chosen from 546 cells [M, self] | +1.5 to +3.6% | medium-low |
| Blind side bias | 505,932 NBA propositions: overs -7.3%, unders -2.2% [M]. Upside: overs hit below no-vig price by 0.3-2.3 pts; DraftKings NBA 1.7 [M, 252k props] | 1-2 pts per leg toward Under; not enough alone | medium-high |
| Sharp move not yet followed | Upside, 1,547 plays 10/10-10/28: old price beat the close 76.9% after a Pinnacle move vs 64.9% without; median minutes to move: Fanatics 2.7, Caesars 3.8, FanDuel 15.8, DraftKings 18.1, Hard Rock 38.6 [M]. No ROI; books, not pick'em apps | potentially the largest; needs minutes-level data | medium |
| Injury news latency | SmartStake, 188 NBA items, Nov 2026: direction in median 31 s (8 s for stars out), half the books moved in ~2.5 min [M, one week]. No pick'em-app lag was measured anywhere | window of minutes | low-medium |
| Residual longshot bias after devig | Glush SSRN, 18,238 two-way markets: ~1-2 pts, about 5 pts in player props (longshot side wins more than implied) [M] | up to ~5 pts in skewed prices | medium (one paper) |
| Exchange vs book accuracy | Upside: closing-price score Novig 121%, Kalshi 91%, FanDuel 68%, DraftKings 63%, bet365/BetRivers/Hard Rock under 50% [M]. PropLine NBA Brier: only Polymarket US beats the other-book average (+9.4 bp, 47k props) [M] | better reference price | medium |
| Alt lines (goblin/demon, ladders) | KyShiesty repo: alt point ladders -40% [M, small]; repo: Sleeper/UD alternates cost 13-26% on the harder side | negative | medium |
| Correlation | Underdog adjusts both ways; PP publishes nothing; Upside (MLB): a free correlated pair only on 6-Power, moving break-even 54.7 -> 52.7 [C/M] | up to ~2 pts per leg where unpriced | low for NBA |
| Promos, boosts, discounts | Math only; no measured pick'em promo ROI found. Sleeper boosts pay the increment as play-through credit [R] | large per event, low volume | low (unmeasured) |
| Projection models beating the close | Mostly not: KyShiesty blind +1.9% on 247 bets (z 0.3), best cell unders in 10+ spread games +20.9% on 190 bets [M, small, self]; teammate-out features improve deviance 0.5-2% over the author's model, not shown against price [M]; role-similarity paper: no gain for minutes [M]; schedule effects 2 of 22 significant, about chance [M] | near zero | - |

**Sharpest books and weights.** Upside's prop weights: Novig 7, Kalshi 7, DraftKings/ProphetX/Pinnacle 1.4, FanDuel 1, others capped 0.1 (all sports pooled, not NBA-specific) [M method undisclosed]. FanDuel/DraftKings moved first on 37% of moving NBA prop lines, Pinnacle on 7% [M, SmartStake]. Fit weights on our own graded data.
**Devig.** Multiplicative is the worst of the tested methods on 90k football matches (Power and the authors' method best) [M, arXiv 2604.17194] and on 64,670 tennis markets (additive / odds-ratio / probit best, multiplicative understates 80%+ favourites by 1.7-2.7 pts) [M]. Neither graded US props. Near 50/50 prices methods barely differ; they matter for 0.5-line threes/steals/blocks.
**Vig.** NBA morning boards 10/21-22: median about 6.9% on main markets, 7.6-7.8% steals/blocks [M]. That matches flat legs losing at least 6-8% on every app.
**CLV.** It is the fastest live check, but Upside finds only part of it is real on Overs (33-34% at DK/FD closes vs 89-95% on Unders) [M].
**Lines move.** One PrizePicks day (Nov 1): 47.6% of standard points lines changed before tip [M, 103 offers, author on a data-API team].
**Thresholds people use.** 3-5% EV for props (filter guides), "a point or two" above break-even (OddsShopper); Sickfade counts 3%+ edge (1% on exchanges) [C].
**Injury rule changes.** From 2025-26, a game-day report is due 11am-1pm local for late games (8-10am for tips 5pm or earlier), except second of a back-to-back; updates every 15 minutes [R, news]. Play rates (Jan-Dec 2026 tracker): Probable 86.9% (450), Questionable 48.1% (1,872), Doubtful 4.4% (340) [M, third party].
**Limits on winners.** PrizePicks accounts get capped silently; two writers report $5 per slip and one $25 per-player exposure [C, anecdotes]. A winning system may have little capacity.

## 3. Slip construction math [I unless noted]

ROI, full Kelly fraction and slips needed to detect the edge (80% power, one-sided 5%), independent legs:
| Structure | p=.55 | p=.57 | p=.59 | p=.62 |
|---|---|---|---|---|
| UD 2 Std | +5.9%, K 2.4%, N 4,600 | +13.7%, K 5.5%, N 880 | +21.8%, K 8.7%, N 360 | +34.5%, K 13.8%, N 150 |
| UD 3 Std | +8.1%, K 1.5%, N 5,500 | +20.4%, K 3.7%, N 950 | +33.5%, K 6.1%, N 380 | +54.9%, K 10%, N 160 |
| PP 3 Power | -0.2% | +11.1%, K 2.2%, N 2,700 | +23.2%, K 4.7%, N 670 | +43%, K 8.6%, N 220 |
| PP 5 Flex | +5.0%, K 1.1%, N 12,000 | +19.3%, K 4.6%, N 930 | +35%, K 8.9%, N 320 | +61.5%, K 16.7%, N 130 |
| PP 6 Flex | +7.5%, K 0.5%, N 18,400 | +28.5%, K 2.0%, N 1,560 | +52.8%, K 4.0%, N 550 | +96.6%, K 8.2%, N 220 |
| UD 6 Flex | +11.5%, K 0.8%, N 8,000 | +33.4%, K 2.5%, N 1,150 | +58.8%, K 4.7%, N 450 | +104%, K 9.3%, N 190 |
| UD 8 Std | +0.5% | +33.7%, K 0.3%, N 8,600 | +76%, K 0.6%, N 2,200 | +162%, K 1.4%, N 730 |

Simulation: 5 slips/day, 165 days, flat 1u, slips independent (real slips share games, so true risk is higher):
| Structure | leg p | ROI | P(losing season) | losing days | median max DD | 95th pct DD |
|---|---|---|---|---|---|---|
| UD 2 Std | .56 | +9.8% | 4.0% | 50% | 28u | 54u |
| UD 3 Std | .56 | +14.2% | 3.7% | 38% | 44u | 81u |
| UD 3 Std | .58 | +26.8% | 0.1% | 34% | 32u | 58u |
| PP 3 Power | .56 | +5.4% | 25.5% | 38% | 54u | 109u |
| PP 5 Flex | .56 | +11.9% | 7.0% | 67% | 39u | 77u |
| PP 5 Flex | .58 | +26.9% | 0.0% | 61% | 26u | 46u |
| PP 6 Flex | .56 | +17.6% | 12.7% | 83% | 78u | 155u |
| UD 6 Flex | .56 | +22.0% | 6.5% | 71% | 72u | 137u |
| UD 5 Std | .56 | +10.1% | 28.8% | 75% | 110u | 225u |

- Small slips verify fastest and draw down least; long ladders multiply edge and variance together. For the same leg edge, Underdog Standard 2/3 needs the lowest hit rate and has the lowest drawdown per unit of ROI.
- A legs-positive rule is the theory result: with independent events, a parlay belongs in the optimal Kelly book only if every leg is positive on its own, and optimal parlay stakes are products of single-leg stakes (Long, arXiv 2603.26620). Never fill a slip with a weak leg for size.
- Reusing a strong leg raises exposure, not expected value per unit; size total per-leg exposure by the leg's own Kelly, and simulate the joint book with the measured correlations. Use a fraction of full Kelly, since p is estimated.

## 4. Published tracked results and what ROI is credible

| Claim | Sample | Assessment |
|---|---|---|
| Sickfade +3.4% (sharp edge 3%+), +2.0 to +2.6% other models | 9.5k-28k graded | most useful public number; self-graded, not audited |
| MJACode +2 to +4% NBA prop singles | 25k-83k backtest bets | careful (holdout, intervals, search size disclosed), not live |
| "Over 4% per wager" (OddsJam affiliate review) | ~8 months, no totals | marketing |
| Parlayers: 57.5-59% pick hit rate | 6,056 picks / 237 days; last 30 days 53.1% | self-reported, inconsistent, no ROI |
| arXiv 1910.08858: NBA 3-11% | thresholds chosen on the same sample | in-sample upper bound; game lines |
| arXiv 2303.06021: calibration-chosen model +35% vs accuracy-chosen -35% | one NBA season | one season; lesson is to select by calibration |
| Pikkit / Reddit / Discord sheets for pick'em | none retrievable | no evidence either way |

**Realistic range [I].** A per-leg edge of e over break-even gives about (1+e)^n - 1 on an n-leg all-hit entry. Measured e is about 2-4% from price shopping: 4-13% on 2-3 legs, 8-25% on 5-6 legs before correlation adjustments, voids, limits and selection shrinkage. Plan on **5-15%**, treat above 20% on a few hundred slips as unproven, and treat long-run 45%+ claims as not credible without thousands of logged entries. The repo's own finding (nothing holds on pre-tip inputs) fits this: the public edge is a few percent and lives in price and timing, not in box-score features.

## 5. Modelling practice beyond the market
- Minutes, teammate absence and pace improve a projection but no source showed them beating a closing sharp price at scale.
- Blowouts: NBA overs hit 46.7% with final margin <=7 vs 40.9% at 20+ (40,856 props) [M, ex-post margin, not a pre-game signal].
- Early season: shrink to last season with n/(n+3) beat one author's model for games 1-20 [M, vs own model]; NBA totals were biased early each season, 56.7% strategy (old sample, 2007 paper).
- Hot hand: small (1.5-5.8% on shot make after streaks, averaged effect negative league-wide) [M]. Referees: differences exist at crew level, "modest" robustness, no prop test. Fatigue/back-to-back: injury-risk evidence, no dependable performance signal.

## 6. Backtest hygiene
- Simulation study (20 strategies, 504 days, 9 markets): White's Reality Check held 4.5-6.4% false alarms at nominal 5%; Hansen SPA and StepM reached 12.6%; deflated Sharpe 0.02-1.7% but found a true Sharpe-2 edge only 9.4% of the time [M, canlicapital]. Keep White RC as the main gate, DSR as a conservative second.
- An injected-truth study (arXiv 2610.07701) finds admission gates help when training t < 2.5 and add little above it.
- Effect of search: one author's 1,518-rule survivor was still shaded from +2.9% to +2%. Apply the same shrink.
- Walk-forward by month, day-block bootstrap, pre-registered forward test. Sample needs are in section 3 (hundreds to tens of thousands of slips). Test at **leg level first**: far more samples than slips.
- Season weighting: no source gives an NBA prop weighting. Tune a half-life on leg log-loss; re-price old legs at today's tables before weighting.

## 7. New testable ideas, ranked (expected value, then cheapness)
Not in the repo lists read (R01-R25, T01-T19, L01-L35, C01-C20, S01-S10, N1-N5) unless noted as an extension. Data key: DB = existing board/odds history; FWD = needs forward logging.

| # | Idea | Data / test | EV | Cost |
|---|---|---|---|---|
| 1 | Fix UD 4F one-miss (and confirm 7.2, 1.2) then re-grade UD4 sets | one app quote; code constant | protects bankroll | trivial |
| 2 | Fit book weights per prop family by leg log-loss, walk-forward (beats median/fixed weights?) | DB | high | low |
| 3 | Devig bake-off: multiplicative vs additive vs power vs probit, by prop and price skew | DB | medium-high | low |
| 4 | Longshot-tilt recalibration of devigged p by price bucket and side | DB | medium-high | low |
| 5 | Over-tax correction per book and prop estimated on prior months, applied before EV | DB | medium | low |
| 6 | Translate book price at a different line to the app line with a per-player count distribution, to widen priced coverage | DB | high | medium |
| 7 | Unpriced-correlation map: empirical joint hit rates for every NBA pair type and direction vs the app's quoted adjustment | DB + quote endpoint | high | medium |
| 8 | Put the best unpriced pair inside PP 4-6 pick entries (repo saw no Power adjustment there) | DB + quotes | medium-high | low after 7 |
| 9 | Underdog negative-correlation boosts: find pairs raised more than their true correlation justifies | DB + quotes | medium | medium |
| 10 | Collect Kalshi / Polymarket / Novig NBA prop prices (public endpoints) and score them against our books | FWD | high | low-medium |
| 11 | App-lag meter: timestamped app lines next to book lines after each move; EV by minutes of lag | FWD (snapshot every few minutes) | highest | medium-high |
| 12 | Event-triggered build on each 15-minute injury report change, for teammates of newly ruled-out players, before the app moves | FWD + existing injury feed | high | medium |
| 13 | Second build window after the 11-1 local report and at T-30; compare CLV by build time | FWD | medium-high | low |
| 14 | Promo / boost / discount ledger: capture every app's daily promo, price it, bet only positive ones; track separately | FWD | high per event | low-medium |
| 15 | CLV as live KPI and stop rule: log closing devig p for each placed leg, Over and Under separately | FWD + DB | high (measurement) | low |
| 16 | Sleeper price gate: fair p x per-side multiplier >= 1+margin with real Sleeper product/round-robin payout (replace PP proxy) | DB (54+ days) + FWD | medium-high | low |
| 17 | Fliff price gate with real selection multipliers and play-through haircut | FWD | medium | low |
| 18 | Reboot-aware PrizePicks grading and a More-side preference for early-exit-risk players | DB (minutes, play-by-play) | medium | low-medium |
| 19 | Sharp two-source agreement: require exchange and Pinnacle both past break-even | DB few days + FWD | medium | low |
| 20 | Leader-follower weights: which book moves first per prop; weight the leader intraday | FWD | medium | medium |
| 21 | Intraday app-line move direction (not game-to-game N1) as veto or boost | FWD | medium | low after 11 |
| 22 | Select and tune models by classwise calibration error instead of ROI | DB | medium | low |
| 23 | Early-season shrink n/(n+3) to last season as a ranking input for games 1-20 (extends N3, which tested a flag) | DB | medium-low | low |
| 24 | Early-season total bias: lean by game total in first weeks of each season | DB game lines | low-medium | low |
| 25 | Zero-inflated / negative-binomial model for 0.5-1.5 line threes, steals, blocks; compare median-based p with book p | DB | medium | low |
| 26 | Full with/without teammate features (all rotation players, not only fresh star) tested against the price, not the old model | DB | medium-low | medium |
| 27 | Joint-simulation Kelly across the day's slips using measured correlations, vs fixed units | DB | risk control | medium |
| 28 | Per-leg exposure sizing: cap each leg's total stake at a fraction of its own Kelly | DB | risk control | low |
| 29 | PrizePicks 3-miss Flex lineups: record which lineups carry the extra tier and price it | FWD quotes | unknown | low |
| 30 | Early-Exit / Early-Payout offers: log them and compare with fair remaining value | FWD | unknown | medium |
| 31 | California peer-to-peer formats: record realized payout vs table per entry; detect differences | owner entries | protects bankroll | low |
| 32 | Underdog prediction-priced sides vs the exchange at the same timestamp (repo compared with books only) | FWD | medium | low after 10 |
| 33 | Overnight / opening board: measure CLV of legs taken at app board open vs afternoon | FWD | medium | low |
| 34 | Capacity plan: expected units per day under $5 caps across apps, so research optimizes what can be placed | math | practical | trivial |

Order of work: 1, then 2-5 (days, existing data), then 7-8, then start logging for 10-15 now because they cannot be back-filled.

## 8. Sources (fetched 2026-12-22/23 unless noted)

| URL | Page date | Type | Used for |
|---|---|---|---|
| prizepicks.com/help-center/payouts | 2026-12-10 | R | tables |
| prizepicks.com/help-center/potential-outcomes | 10-19 | R | same-game, stacks |
| prizepicks.com/help-center/dnps-reboots-and-ties | 10-19 | R | voids, reboots |
| prizepicks.com/playbook-article/demons-and-goblins-explained-introducing-less-and-more-picks | 09-04 | R | alternates |
| prizepicks.com/press-news/prizepicks-introduces-early-exit-feature | 2025-11-04 | R | early exit |
| help.underdogsports.com/en/articles/13780101 | 09-25 | R | tables |
| help.underdogsports.com/en/articles/13161362 | 10-04 | R | flex, reversions |
| help.underdogsports.com/en/articles/11010091 | 2026 | R | correlation |
| help.underdogsports.com/en/articles/8974208 | 09-09 | R | shifted payouts |
| help.underdogsports.com/en/articles/10847198 | - | R | 5,000x cap |
| support.sleeper.com/en/articles/9047931 | 02-13 | R | rules |
| support.sleeper.com/en/articles/9261402 | 02-02 | R | flex |
| support.sleeper.com/en/articles/10722683 | - | R | boosts |
| support.sleeper.com/en/articles/10715621 | 2025 | R | promo (expired) |
| help.betr.app/en/articles/16805326 | 09-28 | R | flex table |
| help.betr.app/en/articles/9461944 | - | R | flex table |
| getfliff.com/fliff-superstars-contest-rules | 10-05 | R | Pick'Em rules |
| getfliff.com/sweepstakes-rules | - | R | redemption |
| getfliff.com/pickem ; getfliff.com/fliff-cash-flex | - | R | product (no tables) |
| oddsightseer.com/blog/underdog-best-entry-types-after-payout-change | 09-30, upd 11-25 | C | UD cuts 1.5>1.4>1.2 |
| propellerpicks.com/tools/underdog-payout-calculator | 11-14 | C | table check |
| propellerpicks.com/tools/prizepicks-payout-calculator | 09-09 | C | table check |
| stokastic.com/articles/dfs-strategy/how-underdog-fantasy-multipliers-work | 07-13 | C | 8-pick |
| stokastic.com/articles/dfs-strategy/nba-pickem-correlation-strategy | - | C | pair directions |
| stokastic.com/articles/prediction-markets/kalshi-vs-dfs-pickem-apps | - | C | price comparison |
| oddsreference.com/dfs/pickem/pickem-platform-comparison | 07-19 | C | stale tables (do not use) |
| oddsassist.com/dfs/betr-picks ; /sleeper-vs-prizepicks | - | C | Betr Perfect, Sleeper examples |
| upside.tools/research (index) | - | list | - |
| .../unders-vs-overs-player-props | 08-30 | M (prices only) | under share |
| .../beat-closing-line-still-losing | 10-27 | M | over tax, CLV |
| .../sharpest-sportsbook-exchange | 10-14 | M | sharpness |
| upside.tools/learning-center/sharpest-sportsbooks | 10-15 | M/C | weights |
| .../fair-odds-consensus-book-weights | - | C | weights are judgment |
| .../most-accurate-devig-method | 08-30 | M (tennis) | devig |
| .../steam-chasing-sports-betting | 10-2026 | M | move timing |
| .../prizepicks-vs-underdog-pricing | 08-2026 | M (1 market) | break-evens |
| .../prizepicks-119-pricing-explained | 08-21 | M (1 leg) | -119 |
| .../prizepicks-3-pick-vs-6-pick | 11-2026 | C | slip size |
| .../prizepicks-correlation-strategy | - | C/M (MLB) | free pair |
| .../underdog-fantasy-strategy | 12-04 | C | examples |
| .../how-many-bets-to-know-ev-is-working | - | I | variance |
| .../prizepicks-limited-max-entry | 08-01 | C | limits |
| .../positive-clv-sharp-bets ; /last-5-stats-already-priced-in ; /follow-sharp-money-player-props ; /stale-lines-sports-betting | - | C, no data | checked, nothing measured |
| .../kalshi-mispriced-odds-vs-sportsbooks ; /how-professional-sports-bettors-make-money | - | anecdote | - |
| prop-line.com/sportsbook-accuracy | rolling 30d | M | NBA book Brier |
| sickfade.com/results/prizepicks | rolling | M (self) | tracked ROI |
| smartstake.app/learn/nba-injury-news-line-movement | 11-2026 | M (1 week) | news latency |
| github.com/MJACode/betting-model/pull/960 ; /979 | 10-2026 | M (self) | prop ROI |
| github.com/KyShiesty919/NBA-Props | 10-2026 | M (self) | blind test |
| github.com/thelabpicks/thelab/pull/78 | 11-2026 | M (self) | teammate-out |
| github.com/Kevocado/NBA_Predictor/pull/113 | 11-2026 | M (self) | early shrink |
| dev.to/johnnycapital/... PrizePicks line moves | 11-2026 | M (1 day) | move rate |
| datastreak.com/insights/nba-blowouts-4th-quarter-props | - | M | blowout |
| steezanomics.com/learn/how-much-does-an-nba-player-prop-cost-you | 10-2026 | M | vig |
| talkbasket.net/234722-... | 12-2026 | M (3rd party) | play rates |
| ksl.com/article/51421972 | 2025-12-19 | news | injury rule |
| espn.com/nba/story/_/id/47361909 | 2025 | news | 15-min updates |
| sbcamericas.com/2026/12/21/california-draftkings-dfs-lawsuit | 12-21 | news | California |
| cbssports.com/betting/news/underdog-fantasy-changes-its-featured-game-for-california | 2025 | news | UD CA format |
| ingame.com/prizepicks-dumps-against-house | 2025 | news | PP P2P |
| en.wikipedia.org/wiki/PrizePicks | - | ref | background |
| arxiv.org/pdf/2604.17194 | 2026 | M | devig |
| arxiv.org/pdf/2607.14430 | 07-2026 | M | parlay markup grows with legs (Kalshi) |
| arxiv.org/pdf/2609.06739 | 09-2026 | M (MLB) | public bias |
| papers.ssrn.com/abstract_id=7530258 | 09-29 | M | longshot tilt |
| papers.ssrn.com/abstract_id=2149603 | 2007 | M | early totals |
| arxiv.org/html/2603.26620 | 2026 | theory | Kelly parlays |
| arxiv.org/html/2606.07811 | 06-2026 | M | price underreaction |
| arxiv.org/pdf/1910.08858 ; 2303.06021 | 2019 / 2023 | M | thresholds, calibration |
| arxiv.org/pdf/2006.14609 | 2020 | M | hot hand |
| arxiv.org/pdf/2605.17845 ; 2611.39689 | 2026 | M | referees |
| arxiv.org/pdf/2611.34688 ; 2611.10152 | 2026 | M | minutes, joint stats |
| arxiv.org/pdf/2610.07701 ; canlicapital.com/notes/which-overfitting-tests-hold-their-size | 2026 | M (sim) | hygiene |
| pmc.ncbi.nlm.nih.gov/articles/PMC6107769 | - | M | load = injury risk only |
| unabated.com/articles/art-and-science-of-dfs-pickem-strategy ; unabated.com/tools/core/dfs-pickem | - | C | method |
| oddsshopper.com (prizepicks-optimizer, prizepicks-limits) ; 4for4.com 2023 ; bettingpros.com slip size ; help.outlier.bet 12674224 ; betsharpmoney.com filter guide ; parlayersfs.com ; medium.com/beyondtheev ; pinnacleterminal.io devig ; oddsreference.com accuracy report ; fantasylabs.com correlations | various | C | thresholds, claims |

Not reachable: Reddit threads, an X post on the UD 4-flex cut (robots), celticslife and sciencedirect pages, the Harvard MLB bias thesis, one GitHub page (rate limit). No Pikkit pick'em data found.
