# X2 MULT7 R1 - non-standard legs as value legs, all five apps (2026-12-26)

Script: `nba/research_x2_mult7.py` (run 51906037910, commit fd4db079). Aggregates: `nba_research.x2_mult7_out`.

## Verdict
- No leg type on any app is profitable blind: hit rate is below the leg break-even in the categories with a price.
- Two rules are worth electing as candidates, neither certified and neither at the owner's ROI bar (>45% after Nov 9): **Underdog alt-Under 2-pick** and **Fliff favourite Unders** (below).
- PrizePicks, Sleeper, Betr: nothing that holds.
- 2026-27 has been read many times in this project and the two candidates were picked on it.

## What was tested
| item | count |
|---|---|
| ranked rules (app x category x model x rank x N x threshold) | 4,378 (3,154 eligible) |
| survivors (both 2026-27 halves > 0, above random; Underdog also 2025-26 > 0) | 195 (Fliff 119, Sleeper 46, Underdog 18, PrizePicks 12) |
| same search on shuffled outcomes, 3 runs | 106 / 109 / 66 survivors (mean: Fliff 52, Sleeper 23, Underdog 3, PrizePicks 16) |
| survivors with 95% interval above zero | 16 (shuffled: 3 / 16 / 8) |

Models: baseline v2.2, final f2.1, f2.1 latest, sportsbook strict, sportsbook latest. Latest-price models use prices that may post after the pick; nothing that depends on them is elected. Shuffling inside app x category x day breaks the price-outcome link, so it is a rough chance level, especially for PrizePicks.

## Payout effect per special leg
| app | leg type | payout effect | leg break-even, 2-pick / 3-pick | stored prices |
|---|---|---|---|---|
| PrizePicks | goblin, demon | pair pays about 3 x factor, compressed | 2-pick: 1/(pay x 3^-0.5); 3-pick: conservative fitted law of research_x2_pricing | 2024-26 modelled only; 2026-27 captured on 3-7% of legs |
| PrizePicks | adjusted_odds | standard table (see below) | .577 / .550 | flag only |
| Underdog | higher/lower multiplier m | 2-pick 3.5 x m1 x m2; 3-pick 6.5 x product (26 and 20 stored quotes, 3.49-3.50 and 6.49-6.50; same-game 3-picks seen reduced to 5.6) | .5345/m / .5358/m | 2025-26 and 2026-27 captured; 2024-25 almost all price-derived |
| Underdog | prediction-market | Standard only; no Flex; 2-pick with a fantasy leg refused; multi-leg pricing includes a fee | as above, unreliable | 2026-27 |
| Sleeper, Fliff | own multiplier | product | 1/m | 2026-27 only |
| Betr | tiers | EDGE 1-4 factors .708/.625/.583/.525 (More only); BOOSTED family factors unmapped | base / factor | no per-leg price; tiers recovered from board history |

PrizePicks LESS on goblin/demon lines exists (PrizePicks help page: since Aug 21 2026) but only on part of the board: `under_or_over` on about 9% of demon and 17% of goblin rows in December captures.

### PrizePicks adjusted_odds: what the stored quotes show
All-standard, different-game quotes matched to the flag by player, prop, line, side and date (flag as of the x2 snapshot, not the quote second). Power payout compared with the standard table 3/6/10/20/37.5.

| slip content | Oct 20 - Nov 30 | Dec 1 - 25 |
|---|---|---|
| exactly 1 adjusted LESS | 6,741 quotes, all standard | 3, all standard |
| 2+ adjusted LESS | 166, all standard | 72: 71 standard, 1 reduced (6-pick 12-10, 33.5x, about 0.98 per leg) |
| adjusted MORE only | 10,628, all standard | none in this filter |

Limits: December evidence is thin and has no 2-pick quote with an adjusted LESS leg; X2_PAYQ found no quote of any selected newly-offered adjusted LESS leg; no app screen was read. A quote is not a settled payout. Factor 1.00 is the best estimate, not proof. The adjusted LESS category itself loses blind (hit .518 vs .577).

## Calibration on special legs, 2026-27 (hit vs break-even; model mean in brackets)
| app / type | legs | hit | break-even | baseline | f2.1 |
|---|---|---|---|---|---|
| PP goblin More | 115,973 | .667 | .801 | .650 | .666 |
| PP demon More | 180,649 | .211 | .306 | .213 | .216 |
| PP goblin-label LESS | 17,624 | .601 | .696 | .598 | .594 |
| PP demon-label LESS | 20,747 | .419 | .496 | .424 | .429 |
| UD higher-payout Under | 5,998 | .390 | .421 | .402 | .395 |
| UD lower-payout Under | 11,106 | .676 | .727 | .673 | .659 |
| UD higher-payout Over | 24,813 | .229 | .287 | .236 | .238 |
| Sleeper 2.0-2.5 Under | 6,234 | .405 | .465 | .420 | .456 |
| Fliff <1.5 Under | 1,396 | .710 | .711 | .668 | .639 |
| Betr EDGE_4 | 14,769 | .725 | 1.100 | .700 | .719 |

Both distributions are mostly close to the outcome rate on special lines; the prices are what lose. f2.1 has the lower log loss in most types. Per-prop and reliability-bin tables: sections `cal_prop`, `reliab`, `reliab_app`.

## Public claims
| claim | result |
|---|---|
| goblins are safe legs for bigger Flex | No. Captured prices: -9% per leg; 5-pick Flex about -35% |
| demons on low-minute-variance stars | No. -36% per leg captured (other stars -31%); -48% vs -40% with all prices |
| fade demons with LESS | No. LESS side types lose blind (mostly modelled prices) |
| >2x Unders on Sleeper/Fliff | No blind edge; only latest-price rankings looked positive |
| app price vs sportsbook alternate line | gaps above 3% too rare to trade; no bucket with an interval above zero in 2026-27 |
| Underdog prediction legs vs books | blind negative; pm main Under by book price +10% but second half negative: not elected |

## Candidate 1 - Underdog alt-Under, Standard 2-pick
**Definition.** Underdog legs that are open and playable, not prediction-market, side Lower, with a multiplier m other than 1. value = f2.1 strict p_win - 0.5345/m. Keep value > 0.03, one leg per player (highest value), top 10 a day by value. Pair in rank order, different teams (use different games: no stored quote prices a same-game 2-pick). $2.

2026-27 (Oct 20 - Dec 23), 2-pick reproduced independently from raw rows (229 slips, +35.53%, $27.76, identical):

| structure | slips/day | ROI [95%] | random | max DD $ | losing days run | drought days | % losing days | 2025-26 ROI | 2024-25 ROI |
|---|---|---|---|---|---|---|---|---|---|
| Standard 2 | 4.1 | 35.5 [5, 65] | -11 | 27.8 | 4 | 4 | 45 | 6.8 | 8.0 |
| Flex 3 | 2.7 | 27.6 [-8, 67] | -34 | 24.7 | 4 | 6 | 58 | 2.5 | -1.3 |
| Flex 4 | 1.9 | 109 [3, 247] | -38 | 31.0 | 6 | 8 | 61 | 10.4 | -6.4 |
| Flex 5 | 1.8 | 111 [-8, 286] | -38 | 20.7 | 7 | 13 | 65 | 37 (10 slips) | -2.9 |
| Flex 6 | 1.0 | 512 [11, 1354] | -57 | 26.1 | 15 | 18 | 77 | 289 (5 slips) | -46 |

- 2026-27 months (2-pick): Oct +28, Nov +44, Dec +24. Without the 3 best days: +17. Different games only: +35.3, DD $39.9.
- Profit $163 on $458 staked, about $8 a day.
- Per leg: 2025-26 +5.5%, 2024-25 +5.6%, 2026-27 +13.4% [2, 25]. Threshold 0: +10.8; 0.06: +8.5. Baseline alone +0.4; sportsbook strict has too few legs.
- History is far under the bar. Flex 4-6 figures rest on rare big hits.
- About 70% of legs are steals, 1Q rebounds, 1Q points, 1H points, threes. Each leg is in one slip.

## Candidate 2 - Fliff favourite Unders, 2-pick
**Definition.** Fliff open playable Under legs with decimal odds below 1.5, baseline v2.2 p - 1/odds > 0, one per player, top 30 a day, pairs in rank order from different games, $10.

| structure | slips/day | ROI [95%] | random | max DD $ | losing run | drought | % losing days |
|---|---|---|---|---|---|---|---|
| 2-pick | 2.5 | 22.3 [6, 39] | 3 | 28 | 3 | 5 | 34 |
| 3-pick | 1.7 | 12 [-19, 47] | 1 | 70 | 4 | 6 | 53 |
| 4-pick | 1.4 | 78 [16, 143] | 3 | 30 | 2 | 8 | 40 |
| 5-pick | 1.1 | 15 [-76, 136] | -34 | 50 | 5 | 20 | 75 |
| 6-pick | 1.0 | -7 [-100, 179] | -8 | 60 | 6 | 40 | 89 |

One season only. 2-pick by month: Oct +23, Nov +19, Dec +27. Legs: steals, threes, blocks mostly; median odds 1.40. Consistent with the X2_ALT forward-track (same data, not independent proof).

**Both together** (2-picks): 5.6 slips/day, ROI 26.4 [12, 43], $388 on $1,468, max DD $38.5, losing run 3, drought 1, 39% losing days, about $25 staked a day.

## Adding to the regular top-10 sets (2026-27; regular pool = x2_port2_legs, rebuilt with this script's grouping)
| app, structure | regular only: spd / ROI / DD $ | with specials mixed in: spd / ROI [95%] / DD $ |
|---|---|---|
| Fliff 2-pick (+<1.5 Unders) | 4.6 / 25.1 / 129 | 6.0 / 29.8 [10, 50] / 84 |
| Fliff 3-pick (same) | 2.7 / 42 / 139 | 3.8 / 53 [4, 99] / 100 |
| Underdog 2-pick (+alt Unders) | 4.9 / 1.8 / 67 | 7.7 / 11.3 [-5, 27] / 63 |
| Underdog Flex 4 (same) | 2.0 / -21 / 68 | 3.6 / 21 [-8, 52] / 72 |
| PrizePicks 2/3 Power, 3/4 Flex (+adjusted LESS top 1) | about the same | no gain |
| Sleeper 2-pick | 4.9 / -3.0 / 111 | +4 to +13, all intervals cross zero |

Run Underdog specials as their own slips rather than mixed (own set +35.5). Cross-set player caps with the regular slips were not tested.

## What the slip screen would have to show
1. The live multiplier/odds of each leg at build time; recompute value and drop the leg if it no longer passes.
2. Underdog: the Lower button with its multiplier, including 1Q/1H and steals markets, and f2.1 live for those markets (not checked here that the live pipeline produces it).
3. Fliff: Under odds below 1.5 and the live baseline probability.
4. Slip payout as quoted by the app; if it differs from 3.5 x m1 x m2 (Underdog) or the product (Fliff), do not place.

## Not done / limits
Stake limits and acceptance of these exact slips not checked in any app; no app screen read; Fliff/Sleeper have one season; PrizePicks 2024-26 goblin/demon prices are modelled; Betr BOOSTED-family factors unmapped; no cross-app exposure cap.

Spot check (raw x2_legs + settlement): 10-20 Wallace stocks 1.29 W + Drummond threes 0.86 W = 3.88x; 10-20 Walsh steals L + Holmgren steals W = 0; 10-21 Acuff PRA 2.09 W + Camara stocks 1.24 W = 9.07x.
