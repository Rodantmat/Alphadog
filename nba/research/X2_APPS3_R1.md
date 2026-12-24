# X2 APPS3 R1 - Underdog, Sleeper, Fliff pick'em, Fliff sportsbook: price-aware EV (research only, 2026-12-24)

Script `nba/research_x2_apps3.py`. Results `nba_research.x2_apps3_out` (section + jsonb, about 8 MB; sections edges, logloss, ud_comparability, calib, matrix, rule, slips).
Runs: dev 51634510564 (data to 11-30 only); final (second attempt). The first final attempt (51636434579) crashed on a dict key clash before saving or printing any final number; only that key was fixed.
Rules were committed before the final run (first version of this file, commit 784f8e1; code a5b9707).

## Verdict
- Price-aware recalibration removes most of the HP over-statement on the legs it picks, mainly by refusing the longshot Overs.
- All four primary rules (one per app) were positive on 2026-12-01 onward and beat a same-price control (p about .008-.011), but every 95% interval includes zero. **No app is proven profitable.**
- Of 23 frozen rules one has an interval above zero: S5, Sleeper fantasy-points Under, +26.7% [+12.0, +40.7], 102 legs. It was +8.6% [-4, +21] in dev and was picked from about 14,800 cells. Track forward; do not treat as established.
- Slips on one month are too noisy to judge. Several positive single-leg rules lost as slips.

## Method
- Split for all four apps: dev 2026-10-27..11-30, final 2026-12-01 onward (graded through 12-23; baseline ends 12-22), one run.
- Underdog 2024-26 not used for selection (not comparable). Share at modifier >= 2: 0.0-0.1% vs 12.7% in 2026-27; at exactly 1.0: 43-50% vs 14% (old ones are mostly placeholders).
- p_r1: ridge logistic per app, refit weekly on earlier dates only, on final HP (stored monthly params), baseline, market, own-price implied probability (+ hinges), side.
- EV = p x payout - 1. Payout: Sleeper/Fliff the multiplier; Underdog modifier / 0.5358 (3-pick standard per leg). Flat ROI uses the same.
- One leg per player a day; voids stay in the ranked list (stake returned).
- Controls: same app x day x side x price decile (p below = share of 2,000 random same-price picks doing at least as well).
- December is not untouched by the project (earlier X2 studies and the stored HP params used it).

## 1. Where the HP was over-stated (final period, legs with EV > 0; predicted minus hit in points / flat ROI)
| app, side | raw final HP: n, gap, ROI | price-aware: n, gap, ROI |
|---|---|---|
| Underdog Over | 576, +9.0, -23.5% | 13, too few |
| Underdog Under | 905, +2.8, -1.0% | 484, -0.1, +2.1% |
| Sleeper Over | 220, +6.4, -11.3% | 0 |
| Sleeper Under | 640, +3.1, -2.8% | 94, -7.2, +15.7% |
| Fliff Over | 177, +6.9, -9.6% | 9, too few |
| Fliff Under | 695, +3.2, -3.4% | 325, -2.8, +7.6% |
| Fliff sb Over | 456, +4.9, -5.9% | 4, too few |
| Fliff sb Under | 1311, +3.2, -2.6% | 395, -3.2, +8.0% |

All qualifying legs (ladders included), price deciles with 100+ legs, no intervals. Dev Unders after recalibration: UD +2.1%, Sleeper +0.4%, Fliff +0.1%, Fliff sb -5.9%.
- Dev calibration by price: Underdog Over at 2.46x+: baseline .127, HP .123, price-aware .105, hit .096. Fliff sb Over at 2.25x+: baseline .360, HP .376, price-aware .201, hit .191. Fliff sb Under at the shortest price: HP .623, price-aware .792, hit .808 (HP under-stated).
- Log loss on final, price-aware / raw HP: UD .63501 / .63606, Sleeper .58103 / .58111, Fliff .68418 / .68425, Fliff sb .68407 / .68437. The overall gain is small; the difference is in the selected tail.
- The app's price alone is not enough: ranking by price-only EV, top 10 a day, dev: UD -31.6%, Sleeper -2.1%, Fliff -0.4%, Fliff sb +0.1%.

## 2. Frozen rules, flat single-leg ROI %
| id | rule | dev ROI (legs) | final ROI [95% day bootstrap] (legs) | hit | mult | same-price control | p |
|---|---|---|---|---|---|---|---|
| U1* | UD ev Under top10 | +7.8 (317) | +2.0 [-8.7, 12.1] (202) | .535 | 1.03 | -13.4 | .010 |
| U2 | UD ev O+U top10 | -1.1 (316) | -0.9 [-11.9, 9.7] (202) | .520 | 1.05 | -13.9 | .026 |
| U3 | UD ev rebounds top5 | +20.1 (155) | -1.2 [-17.6, 17.1] (99) | .535 | .99 | -12.0 | .12 |
| U4 | UD baseline defense, mid price, top5 | +12.3 (158) | +12.6 [-8.3, 33.2] (99) | .606 | 1.00 | -14.0 | .001 |
| U5 | UD HP rebounds Under mid top5 | +11.2 (158) | -7.9 [-22.4, 8.8] (104) | .519 | .94 | -13.3 | .25 |
| U6 | UD HP period mid top5 | +10.0 (158) | -12.8 [-32.4, 7.1] (102) | .490 | .95 | -12.7 | .50 |
| S1* | Sleeper ev top10 | +5.9 (322) | +2.4 [-9.7, 15.6] (201) | .587 | 1.74 | -11.7 | .008 |
| S2 | Sleeper baseline defense Under top10 | +10.5 (310) | +7.4 [-3.9, 18.2] (195) | .590 | 1.88 | -10.4 | .004 |
| S3 | Sleeper market+price period Under low top5 | +12.0 (161) | -22.4 [-36.0, -7.7] (103) | .466 | 1.67 | -8.3 | .95 |
| S4 | Sleeper HP EV top10 | +8.1 (314) | -0.8 [-14.4, 13.6] (204) | .461 | 2.24 | -15.5 | .024 |
| S5 | Sleeper ev fantasy Under mid top5 | +8.6 (157) | **+26.7 [12.0, 40.7]** (102) | .706 | 1.79 | -9.0 | .0005 |
| S6 | Sleeper ev>0 Under top10 | +2.0 (132) | +9.7 [-12.0, 29.3] (64) | .609 | 1.79 | -9.5 | .038 |
| F1* | Fliff ev top10 | +17.7 (259) | +7.7 [-9.0, 25.4] (206) | .563 | 2.03 | -8.4 | .008 |
| F2 | Fliff ev rebounds Under mid top10 | +9.4 (255) | -14.5 [-27.3, -1.7] (181) | .464 | 1.84 | -7.6 | .84 |
| F3 | Fliff ev>0 defense Under top10 | +14.5 (167) | +11.6 [-5.8, 31.0] (111) | .559 | 2.06 | -8.3 | .019 |
| F4 | Fliff baseline defense Under top30 | +4.2 (914) | -5.2 [-11.8, 2.0] (561) | .506 | 1.97 | -8.3 | .21 |
| F5 | Fliff HP threes Over high top5 | +15.9 (159) | -16.7 [-37.6, 4.2] (102) | .412 | 2.03 | -13.6 | .65 |
| B1* | Fliff sb ev top10 | +2.7 (319) | +7.8 [-6.1, 20.3] (200) | .645 | 1.76 | -7.1 | .011 |
| B2 | Fliff sb ev period Under low top5 | +11.5 (161) | -4.4 [-20.3, 12.4] (101) | .574 | 1.66 | -5.3 | .47 |
| B3 | Fliff sb HP Under low top10 | +7.6 (315) | -2.7 [-11.7, 5.9] (204) | .681 | 1.42 | -3.6 | .41 |
| B4 | Fliff sb HP defense Under low top5 | +12.3 (156) | +1.1 [-13.7, 16.0] (104) | .712 | 1.42 | -3.6 | .18 |
| B5 | Fliff sb baseline assists Over high top5 | +14.0 (155) | -4.7 [-23.1, 13.7] (97) | .454 | 2.10 | -13.4 | .22 |
| B6 | Fliff sb market threes Over high top5 | +9.8 (158) | -7.7 [-26.4, 10.9] (101) | .465 | 1.99 | -15.0 | .23 |

\* primary. Mean of the four primaries on final about +5% (not independent: shared games).
The Fliff defense-Under lead of X2_ALT_R1 does not hold as a broad rule (F4 -5.2%); the narrower EV>0 version (F3) stayed positive.

### Underdog rules on older seasons (secondary; not comparable prices, today's payout table, 1.0 placeholders)
ROI % 2024-25 / 2025-26 to 01-31 / rest of 2025-26: U1 +7.2 [2.7, 11.5] / +3.6 [-2.4, 9.6] / -0.6 [-6.1, 5.2]; U2 +7.9 / +4.1 / +0.3; U3 +6.4 / +3.1 / +0.2; U4 +6.6 / +2.5 / +2.8; U5 +6.9 / +4.2 / -7.2.
2-pick paid 3x (not 3.5x) then, so historical money was about 14% lower per winning 2-pick. The fading trend is a warning.

## 3. Slips (December, one slip a day from the rule's top legs, distinct games, real outcomes)
ROI % (slips). Stakes: Underdog $2, Sleeper $5, Fliff $10. One month: standard errors run from 20 to 250 points.

| rule | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| U1 Standard | -41 (21) | -81 (21) | -100 (21) | -100 (17) | -100 (14) |
| U1 Flex | n/a | -23 | -64 | -78 | -96 |
| U4 Standard | +40 (20) | +107 (19) | +135 (15) | +179 (7) | - |
| U4 Flex | n/a | +43 | +69 | +75 | - |
| S1 Max | -20 (21) | -29 (21) | -40 (21) | -27 (15) | +45 (13) |
| S1 Flex (unconfirmed tiers) | n/a | -6 | -18 | -15 | +2 |
| S2 Max | +49 (20) | +29 (20) | -26 (20) | -100 (14) | -100 (12) |
| S2 Flex (unconfirmed) | n/a | +4 | -3 | -51 | -44 |
| S5 Max | +99 (21) | +141 (18) | +295 (13) | -100 (4) | - |
| S5 Flex (unconfirmed) | n/a | +83 | +202 | +90 | - |
| F1 Max | +79 (21) | +250 (21) | +148 (20) | +223 (17) | -100 (13) |
| F3 Max | +32 (15) | +96 (14) | -100 (12) | -100 (11) | -100 (9) |
| B1 Max (sportsbook) | -16 (21) | -75 (21) | -91 (21) | -100 (15) | -100 (12) |

Risk (losing days / days, longest losing streak in days, max drawdown $, longest run of slips with no profit):
| slip | P&L $ | losing days | streak | max DD | drought |
|---|---|---|---|---|---|
| U1 Flex 3 | -9.78 | 13/21 | 5 | 11.66 | 5 |
| U4 Flex 3 | +16.46 | 6/19 | 3 | 7.88 | 3 |
| S1 Flex 3 (unconf.) | -6.30 | 13/21 | 4 | 27.25 | 4 |
| S2 Max 2 | +49.45 | 11/20 | 4 | 20.00 | 4 |
| S5 Flex 3 (unconf.) | +74.80 | 2/18 | 1 | 5.00 | 1 |
| S5 Max 2 | +103.55 | 8/21 | 3 | 15.00 | 3 |
| F1 Max 2 | +165.20 | 13/21 | 4 | 51.30 | 4 |
| F1 Max 3 | +526.00 | 13/21 | 4 | 40.00 | 4 |
| B1 Max 2 | -34.00 | 15/21 | 8 | 92.80 | 8 |

With up to 3 disjoint slips a day: F1 2/3/4-pick +27 / +60 / +34; U1 Flex 3/4 -7 / -42; S1 Flex 3/4 +5 / +5; S5 2-pick +79 (40 slips); B1 2/3/4 -18 / +3 / -19.
In dev, one a day: S1 negative at most sizes; F1 +58 / +23 / -30 / -49 / -100; U1 +59 (2-pick) and +57 (3 flex), the opposite sign of December. Slip ROI here is mostly noise.

## 4. Forward days needed (80% power, two-sided 5%, from each rule's December day-to-day spread)
| rule | assumed true ROI | days |
|---|---|---|
| U1 | +5% | ~185 |
| S1 | +5% | ~270 |
| F1 | +5% | ~510 |
| B1 | +5% | ~300 |
| S5 | +10% | ~90 |
| S2 | +7% | ~95 |
| F3 | +10% | ~120 |

About 110 days of this season remain after 12-23. S5 and S2 can be judged this season; the primaries mostly cannot, one at a time.

## Measured vs assumed
Certified/read in app (per X2_PRICING_CERT): Underdog Standard/Flex tables x modifiers; Fliff Max = floor2(product).
Assumed: Sleeper Flex tiers (never confirmed); Sleeper Max bonus not applied (plain product); Fliff sportsbook parlays priced like pick'em parlays; app fantasy-point formula = NBA's (1/1.2/1.5/3/3/-1) - this carries S5 and is not checked in Sleeper; every leg placeable at the stored price at bet time; multipliers not re-read in app.
Same-game and same-team rules were not exercised (one leg per game per slip).

## Not verified
- Stored inputs available at snapshot time (X2_VERIFY_R1: small lookahead in 2026-27, injury news after the snapshot on ~4% of Sleeper legs, sharp price 2-4 minutes later than board).
- p_mkt for 10-20..11-21 was being repaired by another agent during these runs; dev numbers may move slightly.
- The dev variant that added 2024-26 Underdog legs to the training set returned the same log loss to 5 decimals (.63109) as without them. I could not explain this (the function does change its output on synthetic data), so that test is not usable.
- Sleeper/Fliff fantasy and low-count grading against the apps; availability of 10 legs a day in a slip; stake limits.
- Multiplicity: about 14,800 dev cells; 23 final tests without correction.

## Pre-registration (as committed before the final run)
| id | app | ranker | side | family | price tercile | top a day |
|---|---|---|---|---|---|---|
| U1* | underdog | ev | U | all | all | 10 |
| U2 | underdog | ev | O+U | all | all | 10 |
| U3 | underdog | ev | O+U | rebounds | all | 5 |
| U4 | underdog | evbase | O+U | defense | mid | 5 |
| U5 | underdog | hp | U | rebounds | mid | 5 |
| U6 | underdog | hp | O+U | period | mid | 5 |
| S1* | sleeper | ev | O+U | all | all | 10 |
| S2 | sleeper | evbase | U | defense | all | 10 |
| S3 | sleeper | mkt_price | U | period | low | 5 |
| S4 | sleeper | evhp | O+U | all | all | 10 |
| S5 | sleeper | ev | U | fantasy | mid | 5 |
| S6 | sleeper | evpos | U | all | all | 10 |
| F1* | fliff | ev | O+U | all | all | 10 |
| F2 | fliff | ev | U | rebounds | mid | 10 |
| F3 | fliff | evpos | U | defense | all | 10 |
| F4 | fliff | evbase | U | defense | all | 30 |
| F5 | fliff | hp | O | threes | high | 5 |
| B1* | fliff_sb | ev | O+U | all | all | 10 |
| B2 | fliff_sb | ev | U | period | low | 5 |
| B3 | fliff_sb | hp | U | all | low | 10 |
| B4 | fliff_sb | hp | U | defense | low | 5 |
| B5 | fliff_sb | evbase | O | assists | high | 5 |
| B6 | fliff_sb | mkt_price | O | threes | high | 5 |

Rankers: ev = price-aware p; evpos = same, EV>0 only; evbase = raw baseline x payout; evhp = final HP x payout; mkt_price = market+price recalibration x payout; hp = highest final HP. Non-primary rules were picked from the dev matrix, so their dev numbers are inflated.
