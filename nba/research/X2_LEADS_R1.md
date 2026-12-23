# X2 LEADS R1: four open leads, pre-registered tests (2026-12-23)

Code: nba/research_x2_leads.py (workflow nba-research-run.yml). Outputs: nba_research.x2_leads_results. Research only.

## Pre-registered design (written and pushed before any test-period number was seen)
Common. Legs from nba_research.x2_legs: won not null, playable, line_type <> promo, preseason excluded (season opens 2024-10-22, 2025-10-21,
2026-10-20). Flat single-leg return = won x factor x base - 1 (base: PrizePicks 1.845, Underdog 1.871, Betr 1.843, Sleeper/Fliff 1 with the
decimal price). Day bootstrap 2,000 draws (whole days resampled), 95% interval. Placebo: outcomes shuffled inside day x prop x line_type x
side x multiplier bucket (5% log bins), 500 shuffles for legs, 200 for slips (100 in lead 4); p = share of shuffles with ROI >= real.
Periods: 2425, 2526, 26A (2026-10-20..11-08), 26B (from 11-09). Slips: greedy, best score first, one leg per game, distinct players, each
leg once, priced by research_x2_pricing.slip_payout (conservative).

Lead 1 (PrizePicks goblin/demon, captured quotes only, half-point lines, all 2026-27). No thresholds are chosen.
Rule: play when p_mkt x factor x 1.845 >= 1.00 / 1.03 / 1.05 and n_books >= 2. Also shown split at 11-20/11-21. Sensitivity base 1.732
(2-pick Power, the structure the factor was quoted on).

Lead 2 (Sleeper). Choose on 10-20..11-20, measure 11-21..12-21.
R1 points_q1 Under regular, multiplier >= {any, 1.70, 1.78}. R2 points Over regular, (mean10-line)/sd10 >= {any, 0, 0.5}.
R3 reb_ast Over regular, hr10 >= {any, .5, .6, .7}. R4 regular legs, player's past hit rate on the Sleeper board >= {any, .55, .60, .65}.
R5 regular legs, (past hit rate of that prop x side on Sleeper) - 1/multiplier >= {any, 0, .03, .05}.
Threshold = highest profit/sqrt(n) on the choose period (n >= 50). R1-R3 families come from bands found on the FULL period, so their test is
optimistic; therefore also a clean version: the 5 best prop x side x line_type groups by choose-period z (n >= 100), measured later.
Price rule (no choosing): p_mkt x multiplier >= 1.00 / 1.03 / 1.05, n_books >= 2.

Lead 3 (Betr regular lines). Grid p_mkt >= .55/.57/.60/.62, n_books >= 2/3, side O/U/both, prop family. Choose the cell on one season
(highest profit/sqrt(n), n >= 100), measure on the other, both directions. Primary fixed rule for slips: p_mkt >= .57, n_books >= 2, all
props, both sides. Slips: Perfect 2, 3; Flex 3, 4, 5.

Lead 4 (line gap, app main line vs consensus main line). Consensus = median over books (draftkings, fanduel, betmgm, williamhill_us,
betrivers, bovada, betonlineag, fanatics, pinnacle, novig, prophetx; >= 2 books) of each book's two-sided main line nearest even money, from
the window capture chosen the same way as the app legs. gap = app line - consensus. Over when gap <= -t, Under when gap >= t,
t = 0.5 / 1.0 / 1.5, with and without "consensus price leans the same way". Primary fixed rule: t = 1.0, no lean filter, all props. Choose
(t, lean, family) on the earlier period (2025-26; Sleeper/Fliff 10-20..11-20), n >= 100, measure later. Slip score = gap size then book
probability at the app line.

# Results (appended after the runs; the design above is unchanged)

ROI is flat return per 1 staked. [a, b] is the 95% day-block bootstrap interval. plc is the placebo mean ROI, p the share of shuffles at or above the
real ROI. Full detail: nba_research.x2_leads_results (lead, tbl, ord, row).

## Verdicts
| Lead | Verdict |
|---|---|
| 1 PrizePicks goblin/demon, captured quotes | No flat edge at real quotes. Modelled-multiplier bands look like a pricing artifact (inferred, bands not re-run on captured only). Price rule UNDETERMINED: 28 legs in 57 days |
| 2 Sleeper | NOT SUPPORTED |
| 3 Betr regular lines at table price | UNDETERMINED: the pre-registered rule almost never fires (5 legs in 2025-26, 2 in 2026-27) |
| 4 Line-gap legs | Direction carries information in 2025-26, but NOT SUPPORTED as a profitable rule; two small cells to forward-track only |

## Lead 1: PrizePicks goblins and demons (captured multipliers, half-point lines, 2026-27)
Coverage: 12,518 demon and 8,284 goblin captured legs over 57 days (41,086 / 17,142 missing; 143,631 / 103,096 modelled only). Only 888 demon and
957 goblin captured legs have p_mkt with 2+ books. Hit: demon .216, goblin .671.

(a) Modelled / real multiplier
| type, side | n | median ratio | p10 to p90 | ROI at real quote | ROI at model |
|---|---|---|---|---|---|
| demon Over | 10,984 | .941 | .834 to 1.135 (mean .967) | -34.8% | -37.0% |
| demon Under | 536 | .958 | | -5.1% | -8.9% |
| goblin Over | 7,220 | .962 | | -4.9% | -9.1% |
| goblin Under | 470 | .931 | | -2.3% | -8.8% |

Rank correlation of model error (demon / goblin): with outcome .031 / .023; with outcome residual .006 / .009; with p_mkt -.026 / -.008; with
hr10 .115 / .044; hr20 .127 / .047; z10 .128 / .060; line -.36 / +.22; with modelled edge (p x model x 1.845) .764 / .742 (n=801 / 881).
On average the model understates the real multiplier. The exception is selection on modelled edge in demons: top 20% has ratio mean 1.07 and ROI
-13.0% at model against -18.2% at the real quote (n=186). Goblin top 20%: -13.2% model, -9.4% real.

(b) Flat ROI at the real quote
| slice | n | ROI |
|---|---|---|
| demon Over | 11,915 (hit .205) | -33.8% [-41.6, -28.4] |
| demon Under (3 days) | 603 | -5.3% [-27, -1.4] |
| goblin Over | 7,772 | -5.0% [-8, -1.5] |
| goblin Under (3 days) | 512 | -2.6% [-12.4, -1.8] |
| demon Over, line minus standard 0..2 / 2..5 / over 5 | 3,210 / 2,046 / 5,023 | -9.7% / -23.8% / -56.2% |
| goblin Over, -2..0 / -5..-2 / -5 or lower | 2,554 / 2,188 / 1,963 | -5.7% / -4.5% / -4.2% |
| demon Over p_mkt .35-.45 / .45-.55 | 353 / 297 | -7.4% / -7.3% |
| goblin Over p_mkt .45-.55 / .55-.65 | 385 / 305 | -6.1% / -8.1% |
| goblin Under p_mkt .55-.65 (2 days) | 151 | +0.9% |

Demon Over by prop: assists -14.1, points -41.9, pra -38.2, pts_ast -29.8, pts_reb -34.2, reb_ast -32.4, rebounds -38, threes -24 (%).
Goblin Over by prop: assists -0.8, points -7.1, pra -5.5, pts_ast -3.9, pts_reb -6.5, reb_ast -2.4, rebounds -1.4, threes -6.0 (%).
Under cells cover 2-3 days (goblin Under pra +8.7%, n=114; demon Under points +0.3%) and support nothing.

(c) Rule p_mkt x real factor x 1.845, 2+ books
| threshold | legs | ROI | note |
|---|---|---|---|
| >= 1.00 goblin | 14 (3 days) | +6.3% [-100, +26] | |
| >= 1.00 demon | 14 (6 days) | -4.5% [-71, +31] | |
| >= 1.00 both | 28 (7 days), hit .536 | +0.9% [-67, +17] | plc -6.1%, p .35; to 11-20 n=20 +4.6% (p .33); from 11-21 n=8 -8.1% |
| >= 1.03 / 1.05 | 4 / 2 | -3.9% / -100% | |
| base 1.732, >= 1.00 | 2 | -100% | |

Slips from the >= 1.00 legs (2 days only): Power 2, 11 slips -8.7%; Power 3, 7 slips -6.1%.
Sample: 80% power for 5% ROI needs 2,128 goblin / 4,142 demon rule legs, which at the observed rate is thousands of days.

(d) Real slip quote / product of table and leg factors (median): 2-pick 1.00 (mean .988, 77,901 quotes) and .99; 3-pick about .89; 4-pick
1.00-1.02; 5-pick .90-.95; 6-pick .86-.97. Multiplying leg factors OVERSTATES 3-, 5- and often 6-pick payouts (3-pick by about 11%).

## Lead 2: Sleeper (2026-27)
Where the Phase 1 excess sits: points_q1 Under regular, points Over regular, reb_ast Over, points Over alternate. In stored tag p1, the 21 bar-passing
rows are only 9 distinct bands: single rank positions under ranks that are constant within a day, so order is a tie-break.

| rule (threshold picked 10-20..11-20) | choose ROI (n) | test 11-21..12-21 ROI (n) | p |
|---|---|---|---|
| R1 points_q1 Under, mult >= 1.78 | -9.7% (932) | -11.9% (875) | .20 |
| R2 points Over, z10 >= .5 | -7.5% (279) | -10.8% (237) | .36 |
| R3 reb_ast Over, hr10 >= .7 | -13.3% (328) | -12.2% (323) | .42 |
| R4 past hit >= .60 | -14.0% (130) | -19.1% (40) | .45 |
| R5 past hit - 1/mult >= .05 | -18.8% (2,737) | -19.5% (2,561) | .60 |
| clean: rebounds_q1 Under | +4.7% (468) | -10.4% (1,125) | .84 |
| clean: assists_q1 Over | -3.2% (153) | -10.0% (534) | |
| clean: double_double Under | -5.0% | -14.8% (502) | |
| clean: stocks Under | -7.8% | -5.0% (1,165) | .68 |
| clean: blocks Under | -8.6% | -8.3% (617) | |

Price rule p_mkt x mult >= 1.00 / 1.03 / 1.05: 12 / 8 / 5 legs in total, all in the choose period (test n=0); ROI -36% or worse.

Calibration (regular, two-sided margin 12.3-15%)
| mult | devig p | hit | ROI | alternate: devig p (assumed margin) | hit | ROI |
|---|---|---|---|---|---|---|
| 1.0-1.3 | .716 | .761 | -7.5% | .784 | .785 | -10.9% |
| 1.3-1.5 | .618 | .648 | -7.5% | .637 | .622 | -13.2% |
| 1.5-1.7 | .548 | .556 | -9.7% | .568 | .544 | -14.8% |
| 1.7-1.85 | .501 | .500 | -11.0% | .492 | .457 | -17.3% |
| 1.85-2.2 | .452 | .444 | -12.6% | .438 | .390 | -20.9% |
| 2.2-3 | .371 | .339 | -19.5% | .346 | .293 | -25.2% |
| 3-5 | .231 | .181 | -30.5% | .238 | .162 | -39.8% |
| 5+ | .138 | .080 | -48.1% | .126 | .059 | -60.0% |

Favourite-longshot bias; no bucket is positive.

## Lead 3: Betr regular lines (table price 1.843 per leg, break-even .5426)
| p_mkt >=, books >= | 2025-26: n, hit, ROI | 2026-27: n, hit, ROI |
|---|---|---|
| .55, 2 | 48, .604, +11.3% [-11, +36], plc -7.6, p .088 | 14, .571, +5.3% [-42, +47] |
| .55, 3 | 34, .706, +30.1% [+6, +56], plc -7.4, p .008 | 7, .714, +31.6% [-39, +84] |
| .57, 2 (primary) | 5, .200, -63% | 2, 1.000, +84% |
| .57, 3 | 1 | 0 |
| .60 and .62 | 0 | 0 |

- Choose-and-measure: no cell reached n >= 100 in either season, so no cell was chosen. Primary-rule slips: none could be built (0 slips in every
  structure). Side x prop family at .57: at most 3 legs in any cell.
- Regular lines almost never carry p_mkt >= .57 (7 of about 201,000). Alternate lines often do (about 30,000), but their multiplier is not stored,
  so they cannot be priced here.
- The p >= .55 with 3+ books cell is one of 16 grid cells, not chosen in advance, about 0.2 legs a day. It is an observation, not a finding.
  Sample: about 60 legs would confirm a true +30%; about 2,600 would be needed for +5%.
- Is Betr's line the consensus line? Mostly. Gap >= 0.5: 12.4% of matched 2025-26 legs and about 8% in 2026-27; gap >= 1.0: 2.8% and about 4%.
  Favourable-side hit at gap >= 0.5: .523 (2025-26), .506 (26A), .513 (26B); at >= 1.0: .543, .494, .512.

## Lead 4: line gap (app main line vs consensus of 2+ books)
Share of matched legs with gap >= 0.5 / >= 1.0

| app | 2425 | 2526 | 26A | 26B |
|---|---|---|---|---|
| PrizePicks | .308/.042 | .242/.049 | .114/.024 | .100/.019 |
| Underdog | .112/.058 | .116/.065 | .226/.203 | .205/.180 |
| Betr | - | .124/.028 | .081/.042 | .079/.039 |
| Sleeper | - | - | .101/.071 | .090/.057 |
| Fliff | - | - | .127/.083 | .114/.072 |

Primary rule (gap >= 1.0, no lean, all props): ROI (n), placebo

| app | 2425 | 2526 | 26A | 26B |
|---|---|---|---|---|
| PrizePicks | -2.0% (3,494) plc -7.4 | +0.7% [-1.9, +3.2] (5,016) plc -8.1 | -3.7% (483) | +1.3% [-5.9, +8.5] (752) plc -8.7 |
| Underdog | -2.5% (3,669) | +3.6% [-0.4, +7.5] (3,156) plc -7.1 | -10.8% (3,651) plc -12.3 | -12.2% [-13.9, -10.6] (6,966) plc -12.8 |
| Betr | - | +0.1% [-4.2, +4.6] (1,648) plc -8.8 | -8.9% (255) | -5.6% [-16.5, +5.9] (711) plc -9.1 |
| Sleeper | - | - | -9.7% (1,241) | -9.9% (2,222) |
| Fliff | - | - | -11.8% (841) | -7.1% (2,150) |

Underdog 2425 and 2526 assume multiplier 1.0 (not captured). Modified lines were probably paid too generously there, so treat those two as optimistic.

Choose on the earlier period, measure later

| app, cell | choose | later |
|---|---|---|
| PrizePicks gap>=1.0 points | 2526 +3.0% (1,166) | 2627 +0.4% [-9.6, +10.8] (250, 4.2/day), plc -9.0, p .048 |
| Underdog gap>=1.0 points | 2526 +8.2% (645) | 2627 -11.3% (2,084) |
| Betr gap>=1.0 with book lean | 2526 +4.0% (140) | 2627 +8.8% [-15.2, +32.6] (61, 1.2/day), hit .590, plc -8.6, p .072 |
| Sleeper gap>=1.0 threes | -3.1% | -16.9% |
| Fliff gap>=0.5 threes | +5.2% | -16.3% |

Real slips, one leg per game (descriptive; many structures, do not pick the best row)

| app, rule, structure | 2526 | 26A | 26B |
|---|---|---|---|
| PrizePicks fixed, Power 2 | -9.0% | -15.4% | -7.8% |
| PrizePicks fixed, Power 3 | +0.8% [-10, +12] | +1.4% | +8.6% [-19, +36]; 5.5 slips/day, losing days 17/34, run 3, max DD 18, drought 17 |
| PrizePicks fixed, Flex 4 | -2.2% | -9.4% | +19.4% [-8, +50]; 3.7/day, losing days 16/31, run 4, max DD 8.5, drought 9 |
| PrizePicks chosen (points), Power 3 | +8.7% [-20, +38] | +20% (20 slips) | +41% [-38, +111] (34 slips) |
| Underdog fixed, 2-pick | +11.6% [+2, +21]; losing days 84/174, run 10, max DD 23.5, drought 77 | -19.3% | -22.9% |
| Underdog fixed, Flex 4 | +18.8% | -40.6% | -47.6% |
| Betr fixed, Perfect 3 | +1.3% | -51.4% | +9.4% [-34, +60] |
| Betr fixed, Flex 4 | -5.9% | -13% | +3.5% |

Sleeper and Fliff slips are negative (-10% to -53%) apart from two tiny chosen Fliff cells. Every other row, with slips/day, losing days, streak,
drawdown and drought, is in x2_leads_results (lead 4, c_slips).

Survival to the close snapshot (gap >= 1)
- Same line still up: PrizePicks 44% (2526), 77% (26A), 66% (26B); Underdog 38% / 78% (2526 / 26B); Betr 48% (2526); Sleeper 80% / 71%. No-gap legs: 72-92%.
- late_capture is NOT over-represented (2425 about 18-20%, same as no-gap legs; 2526 0%; 26B about 2%).
- 19-45% of gap legs move toward consensus by close.
- ROI of gap legs changed or gone vs kept: PrizePicks 2526 +2.8 / -2.0, 26A +2.1 / -5.5, 26B +2.1 / +0.9; Underdog 2526 +6.4 / -1.0; Betr 2526
  +5.2 / -5.4 (%). Part of the backtest return sits in lines that do not last, which may not be obtainable when the slip is placed.

## What is a real candidate
Nothing is established. Two cells are worth forward-tracking on paper only, with the rule frozen as written here:
1. PrizePicks gap >= 1.0 (points first). Beats placebo but flat ROI is about zero (-4% to +1% all props); slip intervals include zero. About 2,600
   legs are needed to detect a true +5%.
2. Betr gap >= 1.0 with book lean. +4.0% then +8.8%, both intervals include zero; at 1.2 legs a day a +5% edge needs about 2,000 days, a true +9% about 700.

## Caveats
- Consensus capture time approximates the app capture (same window selection); players matched on normalized names.
- Unpriced app lines use rung interpolation or the nearest rung; one-sided prices are divided by 1.07.
- Sleeper and Fliff have 2026-27 only; no Betr close snapshot in 2026-27.
- Many cells were looked at. Anything not marked as the primary or chosen rule is descriptive.
