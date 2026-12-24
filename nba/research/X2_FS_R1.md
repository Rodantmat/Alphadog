# X2 FS R1: attempt to break the Fliff and Sleeper result (2026-12-24, research only)

Script `nba/research_x2_fs.py`; tables `nba_research.x2_fs_out` (493 rows, 459 KB), `nba_research.x2_fs_picks` (5,964 rows, 958 KB). Nothing else was written. The forward registry was not touched.

## 1. Verdict

No proven, live-reproducible edge at or near the 30-45% target, on Fliff or Sleeper.

- The published numbers replicate. That is replication of the same probability model, not independent confirmation.
- The Fliff profit depends on one particular ranking probability. An independently written price-aware model on the same legs gets about -2%.
- The ranking model's own expected value on its Fliff top 10 is only +2.3% per leg; realised was +13.1%. On Sleeper it is -0.1% against +4.7%.
- December alone is positive but its interval includes zero, and it does not survive the number of cells tried.
- Fliff 2-pick is the one candidate worth paper-tracking. Judgment, not a measurement: true value about +8% per slip, plausible range -15% to +35%. Sleeper: about 0%, range -20% to +20%.

| # | Check | Result |
|---|---|---|
| 1 | Replication | PASS (approximately) |
| 2 | Payout reality | CANNOT TELL for acceptance and payout at placement; capture fidelity passes |
| 3 | Strict price rule | Fliff PASS; Sleeper FAIL (no book price at all after 11-21) |
| 4 | Stale-line artefact | PASS for Fliff (not explained by stale lines, voids or news) |
| 5 | Concentration and robustness | FAIL (Sleeper), weak (Fliff) |
| 6 | Out of sample and multiple testing | FAIL |
| 7 | Liquidity and practicality | CANNOT TELL for limits |

Periods: all = 10-27..12-22; Oct-Nov = 10-27..11-30; Dec = 12-01..12-22. ROI in %, [day-bootstrap 95%]. Fliff stake $10, Sleeper $5.

## 2. Replication (check 1)

Inputs: per-side app multiplier; `p_mkt` = own devig of sportsbook rows (mean absolute difference from stored .0001); baseline probability; final HP with stored monthly parameters; then the weekly walk-forward ridge logistic of `research_x2_apps3.recal` (lam 30). EV = p x mult - 1; one leg per player; top 10 a day; random groupings, one leg per player and per game. My own loader, composer and summaries. The HP and recal functions were imported, so the probability is the published one.

| Rule | Published | Here, all | Oct-Nov | Dec |
|---|---|---|---|---|
| Fliff 2-pick top 10 | ~35 [13, 59] | 31.4 [9, 54] | 39.4 [11, 69] | 20.3 [-13, 56] |
| Fliff 3-pick top 10 | ~50 | 47.2 [9, 92] | 61.3 [6, 121] | 29.8 [-25, 86] |
| Sleeper 2-pick top 10 | 11.6 | 11.5 [-6, 29] | 16.3 [-4, 37] | 4.6 [-23, 36] |
| Sleeper 3-pick top 10 | 26.7 | 28.2 [-3, 63] | 30.2 [-4, 66] | 18.7 [-41, 98] |
| Sleeper fantasy Under top 5, flat | 26.7 (Dec) | 15.9 [5, 26] | 8.5 (selection period) | 26.7 (12-01..23), 27.8 (..22) |

## 3. Payout reality (check 2)

- Fliff multipliers: public no-login Pick'Em feed (`nba/fliff_pickem_board.py`), main line only, `status == 0` (selectable), one `window` capture a day, median 3.4 h before tip. `x2_legs` matches the raw table exactly on 77,282 of 77,506 name-matched legs (99.7%). No picked leg was captured after tip (closest 13 min).
- Coin type (Fliff Cash or coins) is not recorded anywhere in the data.
- A 2-pick needs 2 players from 2 teams (rules v2.0). Slips here use different games, so the modelled same-game cut and the same-game void chain do not arise.
- Fliff 2-pick with one void pays a winning survivor (official rule). `research_x2_pricing.slip_payout` refunds it; corrected here.
- Sleeper: Max only, floored product. Flex tiers were never confirmed and are not used.
- Not knowable without placing entries: acceptance, stake limits, multiplier at submission.

## 4. Lookahead and source of profit (check 3)

| App | Legs priced, stored | Legs priced, strict | Book quote minus board (median) |
|---|---|---|---|
| Fliff | 76,314 | 76,148 | -10.5 min |
| Sleeper to 11-21 | 58,576 | 52,799 | -2.8 min |
| Sleeper from 11-22 | 47,577 | 0 | +4.8 min |

| Strict price rule | all | Dec |
|---|---|---|
| Fliff 2 / 3-pick | 30.4 / 48.5 | 22.3 / 32.7 |
| Sleeper 2 / 3-pick | 10.0 / 15.2 | 8.0 / 6.0 |

Which input carries it (2-pick top 10, all / Dec):

| Ranking | Fliff | Sleeper |
|---|---|---|
| Published | 31 / 20 | 12 / 5 |
| Published without HP | 3 / 6 | -18 / -13 |
| Published without baseline | 23 / 22 | -5 / -1 |
| Published without market | 28 / 16 | 4 / 5 |
| Published, lam 5 / lam 300 | 22 / 17 | -3 / 8 |
| Price and market only | -2 / -6 | -24 / -26 |
| Devigged book p x mult | 3 / 32 | -9 / 18 |
| Baseline x mult | 3 / 24 | -12 (all) |
| HP x mult | 11 / 1 | 10 (all) |
| Independent logistic (own features) | -2 / -4 | -14 (all) |
| Independent + HP | 2 / -8 | -5 / -7 |
| Random | -16 / -16 | -31 (all) |

The profit is not the app mispricing its multiplier against the sportsbooks: removing the market barely changes Fliff, and book-only ranking is -14 in Oct-Nov. It comes from our projection (HP), in this one functional form. Only 29% of published Fliff picks survive removing HP; the independent model shares 14% (Fliff) and 3% (Sleeper).

## 5. Stale lines, voids, news (check 4)

Flat leg ROI on published top 10, all period.

| Group | Fliff n / ROI | Sleeper n / ROI |
|---|---|---|
| All | 455 / 13.1 | 513 / 4.7 |
| Line equals books' main line | 177 / 12.0 | 33 / 19.8 |
| Line easier than books | 23 / 17.6 | 5 / -67 |
| Line harder than books | 51 / 6.0 | 8 / -8 |
| No book main line | 219 / 15.2 | 484 / 4.6 |
| App later cut the price | 152 / 19.6 | 143 / 8.2 |
| App later raised it | 111 / -2.6 | 113 / 9.1 |
| Injury status changed after board | 34 / 7.7 (12 voids) | 39 / 18.2 (16 voids) |
| Team news in 60 min before | 11 / 20.9 | 20 / 19.9 |

(n in the first columns counts picks including voids in some rows; voids are excluded from ROI.) DNP voids: 15 of 470 Fliff, 16 of 530 Sleeper. Fliff reprices toward the picks by 0.53 implied points on average (0.19 for ranks 11-30), much smaller than the realised hit surplus (.574 against a fair .466).

## 6. Concentration (check 5)

| Test | Fliff flat / pairs | Sleeper flat / pairs |
|---|---|---|
| Base | 13.1 / 31.3 | 4.7 / 10.6 |
| Drop top 5 players | 8.2 | 0.9 |
| Drop top 10 players | 5.1 | -2.5 |
| Drop best 5 days | 5.5 / 12.8 | -0.8 / -3.0 |
| Top 3 / 5 / 10 / 20 / 30, flat | 25.5 / 22.9 / 13.1 / 7.5 / 2.5 | 4.0 / 2.7 / 4.7 / 2.9 / 0.4 |
| Ranks 11-30 | -3.0 | -1.8 |

"pairs" = every cross-game pair of the day's top 10, exact, no random draws.

- Multiplier buckets, Fliff: <1.70 4.3, 1.70-1.80 22.8, 1.80-1.95 10.4, 1.95-2.20 19.9, >=2.20 11.4. Not a long-shot artefact.
- Side: 98-99% of picks are Under. This is an Under rule.
- Props, Fliff: threes 31.6, PRA 29.8, stocks 19.5, steals 5.4, rebounds -4.1. Sleeper: fantasy 17.4, rebounds Q1 16.5, points Q1 -10.5, double-double -18.6.
- Fliff weeks (flat): +11, +8, +21, +27, +24, -8, +13, -18 (last week partial).

Slips, random groupings:

| Rule, all period | slips/day | profit $ | losing days | median losing-day streak | median / p95 max drawdown $ | grouping p5..p95 |
|---|---|---|---|---|---|---|
| Fliff 2-pick | 4.7 | 690 | 41% | 3 | 113 / 140 | 19..43 |
| Fliff 3-pick | 2.6 | 525 | 58% | 5 | 130 / 267 | 6..88 |
| Sleeper 2-pick | 4.7 | 142 | 49% | 5 | 97 / 142 | 3..20 |
| Sleeper 3-pick | 2.7 | 181 | 53% | 5 | 90 / 155 | 1..55 |

(Fliff 3-pick and the grouping ranges come from the run before the 2-pick survivor correction, which does not affect 3-pick.)

## 7. December and chance (check 6)

| Dec | ROI | p, random same-price legs | p, fair-price null | bootstrap P(ROI<=0) |
|---|---|---|---|---|
| Fliff 2-pick | 20.0 | .019 | .020 | .12 |
| Fliff 3-pick | 30.1 | .060 | .079 | .15 |
| Fliff 2-pick strict | 20.8 | .018 | .015 | .13 |
| Sleeper 2-pick | 4.5 | .032 | .036 | .40 |
| Sleeper 3-pick | 19.0 | .053 | .056 | .34 |

(Computed before the survivor correction.) Cells tried by earlier studies: about 14,800 development cells in APPS3, 23 final tests without correction, 30 pre-registered portfolios in PORT. Bonferroni on p = .019 gives .44 (23 tests), .57 (30), 1 (14,800). Cells are correlated, so these are upper bounds; December has also been read by several studies, which they do not count. The random-leg p measures "better than random legs at this price" (random loses 12-20%), not "profitable"; the bootstrap column answers that.

## 8. Practicality (check 7)

| Per day (median) | Fliff | Sleeper |
|---|---|---|
| Eligible legs / players / games | 1,458 / 93 / 7 | 3,412 / 93 / 7 |
| Players with positive model EV | 13 | 3.5 |
| Picks still offered at the same line at close | 85% | 84% |
| Same price at close | 29% | 35% |
| Already offered in the morning (same line) | 67% | 69% |
| Same player-prop-side as previous game day | 2% | 2% |

Sleeper's top 10 is mostly negative-EV by its own model (median 3.5 positive players).

## 9. Proposed paper-track rules (frozen text; not added to the registry)

Common: `window` capture only; sportsbook rows captured at or before that board capture (strict); probability = HP (monthly parameters, fitted before the month) then `recal` "r1", lam 30, refitted weekly on earlier weeks only; EV = p x captured multiplier - 1; one leg per player (highest EV); playable legs, promos excluded; official settlement; no December-onward retuning; start with the first slate after this text.

- FS-F2 (primary): Fliff, top 10 a day, 2-pick Max, different games and teams, $10. Pairs scored as all cross-game pairs.
- FS-F5 (secondary): the same, top 5.
- FS-S5: Sleeper, prop fantasy_points, side Under, 1.74 < multiplier <= 2.13, top 5 by EV, flat and 2-pick Max, $5. No sportsbook price exists for it. Model EV on these picks is about -1.6% against +16% realised, so treat it as a hypothesis only.
- Controls: same number of random same-day legs at matched multipliers.
- Pass bar: at least 60 game days and 500 graded legs; lower 95% day-bootstrap bound of flat leg ROI above 0; better than the matched random control at p < .01. Even a pass shows a positive edge, not 30-45%.
- For Sleeper, capture sportsbook prices before the app board, or the market term is absent live.

## 10. Measured, assumed, not verified

Measured: everything in the tables above from stored captures and box settlement.
Assumed: floored product payout; the captured price would have been accepted; void rules from published text; best-estimate ranges in section 1 are judgment.
Not verified: any real entry; Fliff coin type; limits; HP construction for leakage beyond the earlier audit; live scoring of this probability end to end; FS-S5 concentration by player and day.

Run notes: run 51658704181 failed in the stale section (`z.flags`); run 51661439257 saved main, chance, ablation, fantasy-Under and price checks, then failed on `z.lt` (pandas method name). Sections 5, 6 and 8 were therefore computed with read-only SQL on `x2_fs_picks`. The committed script still has the `z.lt` bug; use `z["lt"]` before re-running.
