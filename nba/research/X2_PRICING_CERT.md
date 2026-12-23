# X2 slip-pricing certificate (2026-12-23)

Module: `nba/research_x2_pricing.py` (pure Python; `python research_x2_pricing.py` runs the unit tests). Research only: nothing else imports it yet, and no builder, screen or pipeline was changed.

```
from research_x2_pricing import slip_payout, breakeven
slip_payout(app, structure, legs, results, mode="conservative")   # multiple of stake; 0 lost; 1.0 refund
```
Backtests: use the default `conservative` mode and report `central` beside it where the two differ.

**"Certified" covers only what the status column says.** Proven to the cent: PP all-standard different games, UD fantasy different games, Betr regular/boosted quotes. Everything else is bounded or modelled.

Test rounding: "exact" = within 0.006 (PP, UD) or 0.011 (others). Over/under = module / app - 1 (positive = module pays MORE than the app).

## 1. PrizePicks (power, flex)

| n | Power | Power break-even | Flex (all / -1 / -2) | Flex break-even |
|---|---|---|---|---|
| 2 | 3x | 57.74% | 2 / 0.5 | 61.80% |
| 3 | 6x | 55.03% | 3 / 1 | 57.74% |
| 4 | 10x | 56.23% | 6 / 1.5 | 55.03% |
| 5 | 20x | 54.93% | 10 / 2 / 0.4 | 54.25% |
| 6 | 37.5x | 54.66% | 25 / 2 / 0.4 | 54.21% |

| Rule | Source | Status | Test (quote-outcome pairs) |
|---|---|---|---|
| All-standard, different games | `pp_slip_rules` base_power, flex_all_standard, flex_2pick_base | CONFIRMED on quotes | power n=1,432 99.9% exact; flex n=3,364 99.9% exact. The misses are one quote of 2026-12-10 (6 standard Unders: Power 33.5, Flex 20 / 2.25 / 0.4) against 37.5 / 25 / 2 / 0.4. Not explained |
| All-standard, same game | power_same_game_v3, flex_same_game_v3; 4-6 power and 5-6 flex haircuts are mine | Conservative = lowest/assumed; central = full table | conservative: never over, power n=397 (max under -7%), flex n=1,010 (-25%). central: power 96.0% exact (max over +7%), flex 93.3% (max over +33%) |
| Goblin/demon Power 2 | compress(3 x fp), conservative x0.93 (grader v3) | CONFIRMED approximately | n=3,374: conservative over on 0.3% (max +38%), median -7%; central 92.7% exact, over 4.3% (max +49%) |
| Goblin/demon Power 3-6 | power_alt_v3; my bend above factor product 5 | Modelled from quotes | conservative different games: over on a small share, max +19%, median -6 to -11%, worst under -70% (demon stacks). central over up to +135% on big stacks - do not use central for demons |
| Goblin/demon Flex 3-6 | flex_alt_tiers lower envelope, thinned (never above source, up to 10% below) | Modelled lower bound | different games n=15,398 (with 2-pick): 38% exact, over >0.5% on 0.0% of rows (max +12%), median -10%. `load_flex_tiers()` takes the exact DB table |
| Goblin/demon Flex 2 | new lower envelope fitted here on 3,374 quotes | Modelled lower bound, in-sample | included above. Note: T50 / production pays this 0; PrizePicks does quote it |
| Same game + goblin/demon | haircut 0.78 (cons.) / 0.90 | UNCONFIRMED | n=8,082: flex never more than +18%; one demon 4-pick Power quote overpaid +170% |
| Void / DNP / tie | T50, reversion_values | Partly confirmed (T50 reports 79/79 refunds, mixed reversions 91-99%); single survivor compress(1.5 x factor) modelled | unit tests only |
| Same-player stacks, "reboots", early-exit cashout | help centre via X2_ONLINE_R1 | NOT modelled | - |

`pp_quote` rows were sampled (some sections 1 in 25, STACK 1 in 2) and rows with an unknown leg factor or n>6 skipped (4,155 of 15,031 lines). Factors are `pp_mined_leg.factor_mined`; a backtest using another factor source adds its own error. Also `live_slip_quotes` all-standard (359 rows, 11 with alternates skipped): different games all exact except 6-pick 42/43.

## 2. Underdog (standard, flex)

| n | Standard | break-even | Flex (0 / 1 / 2 misses) | break-even |
|---|---|---|---|---|
| 2 | 3.5x | 53.45% | not offered | - |
| 3 | 6.5x | 53.58% | 3.25 / 1.09 | 55.39% |
| 4 | 12x | 53.73% | 7.2 / 1.4 | 53.70% |
| 5 | 20x | 54.93% | 10 / 2.5 | 54.75% |
| 6 | 35x | 55.29% | 25 / 2.6 / 0.25 | 53.82% |

Payout = floor to cents(base x product of modifiers); Flex partial uses the HIT picks' modifiers. 7-8 also coded (65/120; 40/2.75/0.5, 80/3/1), never tested.

| Rule | Source | Status | Test (`nba_market.ud_payout_quotes`, 269 quotes) |
|---|---|---|---|
| Fantasy picks, different games | PP_PAYOUT_FINDINGS 0p; `nba_main_ui.ud_payout` | CONFIRMED on app estimates | 100% exact: Standard 2-6 (47), Flex all-hit 3-6 (69), Flex partials (all) |
| Same game | 0p: x0.86-0.99 | Haircut 0.86 / 0.95 | conservative never over, under up to -16%; central over up to +15% |
| One Prediction leg in Standard | 0n: STD[n-1] x mods x price x 0.89 (cons.) / 0.94 | Modelled | 43 quotes: conservative never over (under to -9%); central +/-5% |
| Prediction legs not in Flex | owner rule (task) | Enforced (raises). CONFLICT: 0p records a placed 6-pick Flex with four "prediction-only" legs | - |
| 2+ prediction legs; 2-pick with one | - | UNMAPPED (raises) | - |
| 4-Flex one miss 1.4 | app estimates 10/10 (0p) | Confirmed as of 2026-10-21. A third-party report of a cut to 1.2 (2026-11-25) is unverified: `opts={"ud4_one_miss":1.2}` for sensitivity | - |
| Voids: step down a size; under 2 live = refund; 3-Flex to 2 = Standard | help centre (R1) | UNCONFIRMED on slips | unit tests |

`nba/final_slips_build.py` still pays 1.5 for 4-Flex one miss (stale). `ui_saved_slips` Underdog rows were not used as proof: many multipliers equal the UI's own estimate, and typed Standard readings (20) matched only 2 exactly (9 within 5%, -16% to +13%), probably line drift or same-game pricing.

## 3. Sleeper (max, flex)

At 1.78x per leg:

| n | Max (cons. / central) | break-even | Flex all / -1 / -2 central | Flex break-even (cons. / central) |
|---|---|---|---|---|
| 2 | 3.16 / 3.16 | 56.25% / 56.25% | - | - |
| 3 | 5.63 / 6.08 | 56.21% / 54.79% | 3.16 / 1.05 | 57.27% / 56.29% |
| 4 | 10.03 / 10.44 | 56.19% / 55.63% | 6.09 / 1.52 | 54.98% / 54.77% |
| 5 | 17.86 / 20.06 | 56.19% / 54.90% | 10.17 / 2.0 / 0.40 | 55.14% / 54.13% |
| 6 | 31.8 / 35.62 | 56.18% / 55.13% | 25.06 / 1.99 / 0.40 | 54.84% / 54.20% |

| Rule | Source | Status | Test (`ui_saved_slips`) |
|---|---|---|---|
| Max = product (cons.) x size bonus 1.0797/1.04/1.123/1.12 (central, different games) | `classification_config.sleeper_payout` (454 entries + 17 test slips) | Product CONFIRMED as a floor | 8 readings: central within 1.1%; conservative never more than +0.7% |
| Flex = share model | same config, `flex_share`; research_sleeper_tiers.py | Good on 3, 4, 6; weak on 5 full hit | central: 3-pick (20 entries) max over +4%; 4 (4) within 1%; 6 (43) +10% / -15%, medians 0 to -2%; 5 (53-55) full hit over up to +54%, median +1 to +6% |
| Conservative Flex = share x safety factor; 5-pick full hit cut as multiplier grows | fitted here | In-sample | 3, 4, 6: never over; 5: full hit still over up to +15%, partials up to +39% on two old-priced-looking entries (2026-11-02, 11-07) |
| Same-side same game: Max x0.85, Flex x0.95 | assumption; flex data show little discount | UNCONFIRMED for Max | - |
| Voids removed; under 2 live = refund; Flex with 2 live = Max | config voids | UNCONFIRMED on settled slips | unit tests |
| 7-8 picks | plain round robin | UNMAPPED | - |

Provenance caveat: most Sleeper tier rows have no `real_multiplier`; the stored tiers differ from the saved estimate, so they are treated as app readings, but who typed them is not recorded. The note "`nba/main_ui/pricing.js` overstates some 5-pick Flex full hits" follows from the same rows.

## 4. Fliff (max, flex, superflex)

Max at 1.80x per leg: product (2: 3.24, 3: 5.83, 4: 10.49, 5: 18.89, 6: 34.01), floored to cents; break-even 55.56% at every size.

| Rule | Source | Status | Test |
|---|---|---|---|
| Max = product of decimal odds | contest rules v2.0; pricing.js | CONFIRMED different games, approximately | 113 readings, 92 exact; different games 91/104, max over +9%, under -3% |
| Same game priced below product: x0.85 per game with 2+ picks (cons.) / 0.92 | fitted here on 9 entries (7 below product) | Modelled | conservative: under to -15%, never over; central within +8% / -8% |
| Flex = prod / (1 + sum(m-1)), pays with <=1 miss (1.80 legs: 3: 1.72, 4: 2.50, 5: 3.78) | Fliff web code (research_fliff_flex_compare.py) | **NOT CONFIRMED and contradicted**: 4 stored "Flex" rows show 2.88, 8.52, 8.52, 2.68, far above the formula (near the Max product) | 0 of 4. **Do not use Fliff Flex / SuperFlex in any decision** |
| SuperFlex | same code | UNCONFIRMED | none |
| Void drops the pick; all same-game picks void together; Flex/SuperFlex under 3 = refund; Max under 2 = refund | contest rules (R1), live engine docstring | UNCONFIRMED on settled slips | unit tests |

## 5. Betr (perfect = power, dynamic = flex)

| n | Perfect | break-even | all-LESS Perfect | Dynamic (all / -1 / -2) | all-LESS Dynamic |
|---|---|---|---|---|---|
| 2 | 3 | 57.74% | 2.75 | 2 / 0.5 (61.80%) | 1.75 / 0.5 |
| 3 | 6 | 55.03% | 5.5 | 3 / 1 (57.74%) | 2.75 / 1 |
| 4 | 10 | 56.23% | 9 | 6 / 1.5 (55.03%) | 5.5 / 1.25 |
| 5 | 20 | 54.93% | 18 | 10 / 2 / 0.4 (54.25%) | 9 / 1.75 / 0.25 |
| 6 | 35 | 55.29% | 31.5 | 20 / 1.5 / 1 (54.56%) | 18 / 1.25 / 1 |

7-10 also coded from `pp_slip_rules.betr_payout_v1`.

| Rule | Source | Status | Test (`nba_market.betr_quote`, outcome pairs) |
|---|---|---|---|
| Regular and all-LESS tables | betr_payout_v1 (Betr's own pricing query) | CONFIRMED on quotes | 912/912 exact |
| Boosted tiers leave the regular table | same | CONFIRMED | 246/246 exact (boost itself ignored) |
| EDGE_1..4 | priced per entry by Betr | Conservative bound only; central is a rough fit | 293 rows: conservative never over, under to -90% (two+ EDGE); central up to +105% on partial tiers. Exclude EDGE legs from backtests where possible |
| Void = reduce to live size; under 2 = refund; all-LESS judged on live legs in conservative | assumption | UNCONFIRMED | unit tests |

## 6. How backtests should treat the unconfirmed
1. Default `conservative`. A rule that only passes in `central` has not passed.
2. Leave out, or report separately: Fliff Flex/SuperFlex, Betr EDGE legs, Sleeper 7-8 picks, PP same game with goblin/demon, UD Prediction legs.
3. Count void-affected slips and state their share; void rules rest mostly on help text.
4. Error bounds above are in-sample for every constant fitted here (PP 2-Flex envelope, demon bend, Sleeper safety factors, Fliff same-game, Betr EDGE).

## 7. Only the owner can confirm (build the slip, read the number; do NOT submit)
1. Underdog, 4 picks, 4 different games, all 1.0x, Flex: read "4 correct" (module 7.2; help page says 6) and "3 correct" (module 1.4; alternatives 1.2, 1.5).
2. Underdog, 3 picks including one marked Prediction: does Flex block it, and what exact label does the blocking leg carry? Also a 2-pick Standard with one Prediction pick: read the multiplier.
3. Fliff, 5 picks at 1.70, 1.60, 1.65, 1.60, 1.60 (5 games): switch Max / Flex / SuperFlex and read every tier (module Max 11.49, Flex 2.77; stored row says 8.52). Also 3 picks at 1.80, Flex (module 1.72).
4. Fliff, 2 picks from one game, Max: read multiplier against the product.
5. Sleeper, 5 picks about 2.3x, 5 games, Flex: read all three tiers (central about 29 / 4.6 / 0.87; conservative 22 / 4.4 / 0.85).
6. Sleeper, 3 picks at about 1.78, 3 games, Max (central 6.08 vs product 5.63); then 2 same-side picks from one game.
7. PrizePicks, 6 standard picks, 6 games, Power and Flex: 37.5 and 25/2/0.4, or 33.5 and 20/2.25/0.4?
8. PrizePicks, 4 standard picks with two from the same team: read Power and Flex.
9. Any settled entry on any app that had a DNP or push: picks, structure, stake, amount paid (this is the only proof of void rules).

## Not done
No new online research in this front beyond X2_ONLINE_R1. No settled slip with a payout amount was found to test void handling. MLB-era `score.slip_entries` multipliers carry no per-leg data and were not used.
