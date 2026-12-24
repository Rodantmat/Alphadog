# X2 BETR UNDER R1: strict dev / validation / final test of the Betr regular-line Under band (research only, 2026-12-24)

Script `nba/research_x2_betr_under.py` (workflow `nba-research-run.yml`, `STAGE=dev|val|test`). Tables: `nba_research.x2_betr_under_legs`
(216,499 Betr regular legs with final HP and context, 38 MB), `nba_research.x2_betr_under_out` (all result rows). Nothing else written.
Scoring = `research_x2_final.py` imported unchanged, with the stored monthly walk-forward parameters.

## Bottom line
- **Not confirmed for money.** The final test is positive (+9.5% flat) but its interval includes zero, and it is a different bet from the one developed.
- **On the props that existed in 2025-26, the same rule returns -3.0% in 2026-27** (251 legs, hit 53.4%). The 2026-27 gain comes from new markets
  (2-point attempts, 1st-half points / PRA, fantasy). This split was looked at after the test (descriptive, not pre-registered).
- It is mostly a projection / ranking effect, not line shopping.
- Replication is exact: with voids removed before ranking, 885 legs in 2025-26 and 270 in 2026-27 (+11.05%), as in the earlier study.
- Note: another job was repairing p_mkt for 2026-10-20..11-21 while this ran, so market-based numbers there may shift slightly.

## Pre-registration (committed before validation and before the final test)
Original rule O: top 5 Betr regular UNDER legs a day, all props, one leg per player, ranked by final HP, voids stay in the ranking.
Candidates from development data (about 130 rules looked at): C1 agreement (baseline P >= 55.03% and market-anchor P >= 50%) top 5;
C2 same, top 15; C3 top 3; C4 top 5 with Betr line >= PrizePicks/Underdog median; C5 top 10 with expected minutes >= 26.
Choice rule: best validation ROI among candidates with >= 3 legs a day, only if it beats O by >= 1 point; else O.

| rule | dev legs / hit / ROI | validation legs / hit / ROI [95%] |
|---|---|---|
| O | 304 / 58.2 / +5.8 | 505 / 57.0 / +3.6 [-4.4, 11.5] |
| C1 | 310 / 59.4 / +7.9 | 510 / 56.3 / +2.3 |
| C2 | 909 / 57.7 / +4.7 | 1427 / 55.7 / +1.2 |
| C3 | 178 / 59.6 / +8.2 | 301 / 56.2 / +2.0 |
| C4 | 305 / 57.4 / +4.3 | 505 / 55.8 / +1.5 |
| C5 | 608 / 57.6 / +4.6 | 1019 / 56.1 / +2.0 |

Chosen: **O unchanged** (commit before the test run). The final test was one rule, run once. 2026-27 had already been seen for O.

Periods: dev = 2025-26 to 01-31 (66 days, Betr data starts late November); validation = 02-01 to end (111 days, includes playoffs);
final test = 2026-27 (54 days).

## Flat single-leg results, rule O (break-even 55.03%; reduced table 56.65%)
| | dev | validation | final test | val + test | all |
|---|---|---|---|---|---|
| graded legs | 304 | 505 | 249 | 754 | 1058 |
| hit % | 58.2 | 57.0 | 60.2 | 58.1 | 58.1 |
| ROI % standard | +5.8 | +3.6 | +9.5 | +5.6 | +5.6 |
| 95% day bootstrap | [-3.8, 15.3] | [-4.4, 11.5] | [-2.3, 20.4] | [-1.0, 12.2] | [0.1, 10.8] |
| ROI % at 56.65% | +2.8 | +0.7 | +6.3 | +2.5 | +2.6 |
| without best 3 / 5 days | +2.1 / +0.5 | +1.2 / -0.4 | +5.2 / +2.8 | | |
| void share % | 9.3 | 9.0 | 9.5 | | |

"All" includes development, where the rule family was explored.
Months: 2025-11 +4.6, 12 +6.1, 2026-01 +5.8, 02 +0.6, 03 +0.2, 04 +3.2, 05 +7.2, 06 +24.3 (19 legs), 10 -12.8 (25), 11 +15.4, 12 +7.5.

## Controls (ROI %)
| | dev | validation | final test |
|---|---|---|---|
| rule O | +5.8 | +3.6 | +9.5 |
| random Unders, same days (p) | -6.4 (.014) | -4.4 (.021) | -6.7 (.003) |
| random Unders, same day and prop (p) | -4.6 (.018) | -0.7 (.14) | -4.7 (.006) |
| market-anchor ranking top 5 | -0.3 | +4.8 | +8.6 |
| baseline-only ranking top 5 | +2.9 | +6.0 | +8.1 |
| all Betr regular Unders | -6.6 | -5.1 | -6.0 |

Betr's price is flat, so the same-price shuffle is the random-Under control. Market and baseline controls here are the raw (not recalibrated)
probabilities. The blended final HP does not beat its parts in validation.

## Anatomy (development only; picks = rule O, small cells are noisy)
| dimension | finding (hit % / ROI %, n) |
|---|---|
| prop | rebounds 56.2/+2 (153), threes 59.4/+8 (64), assists 72.4/+32 (29), reb_ast 61/+11 (18), points 47/-14 (17) |
| period props | none exist in 2025-26 |
| expected minutes | <=20 61.5/+12 (39), 20-26 50.7/-8 (71), 26-30 54.7/-1 (64), 30-34 61.3/+11 (106), 34+ 70.8/+29 (24): not monotone |
| Betr line - baseline median | about 0: 66/+20 (44); +0.5: 56/+2 (127); +1..1.5: 61/+11 (90); 2+: 59/+7 (34). All Unders: better as the line sits higher (-10.8 to -4.3) |
| (line - mean)/sd | 0..0.15: 54/-2 (93); 0.15..0.3: 67/+22 (67); 0.5+: 66/+19 (32). All Unders: <-0.25 -14.3, 0.5+ +1.6 |
| anchor | priced at this line 57.5/+4.5 (193), ladder 57.4/+4.3 (101), consensus only 80 (10) |
| days into season | <=45 62.5/+14, 46-60 63/+15, 61-75 52/-6, 76-90 55/-1, 90+ 60/+9 |
| slate size | <=4 games 64/+17, 5-7 57/+4, 8-9 57/+4, 10+ 57/+3 |
| capture to tip | 1-3h 61/+11 (160), 3-5h 51/-8 (71), 5-8h 64/+16 (44), 8h+ 52/-6 (29): no pattern |

### Line shopping or projection?
| measure | value |
|---|---|
| all Betr Under lines equal to PrizePicks / Underdog / sharp anchor | 82% / 91% / 89% |
| all Betr lines higher / lower than PrizePicks+UD median | 9% / 10% (Betr is not generally higher) |
| picks: Betr higher than that median / lower | 29% / 0% (mean +0.15 stat units, 0.04 sd) |
| picks higher than sharp anchor line | 42% |
| SAME picks graded at PrizePicks+UD line vs at Betr line | 56.5 vs 57.0 (+0.5 pt from the line) |
| same, at PrizePicks line / at sharp anchor line | +0.0 pt / +2.0 pt |
| picks split: Betr higher / equal / no other line | 60.3 (63) / 57.0 (149) / 58.7 (92) |
| pure shopping, no model: every Under with Betr >= consensus+0.5 / +1 | -2.7% (1827) / +0.9% (744); equal lines -7.1% |
| rank only by (Betr - consensus)/sd | -1.4% |

A softer line is worth a few ROI points at pool level but is not enough alone. The picks' edge is mostly ranking (projection plus market),
with at most a small part (about 0.5-2 hit points) from softer lines.

### What changed in 2026-27
232 of 249 graded test picks have only a consensus-line anchor (2025-26: mostly sharp priced); a sharp line exists for 8% of picks (dev 97%).
Picks by prop: 2PA 50 (70%), points_h1 47 (62%), pra_h1 43 (53%), fantasy 38 (47%), points_q1 16, 2PM 15 (73%), others 40.

## Slips with real outcomes, rule O, $2 stake
Construction: from the rule's ranked list (it continues past rank 5 when needed), disjoint slips, at most max(1, 5//k) a day (so two 2-picks,
otherwise one), one leg per player a day, one leg per game per slip, at least 2 teams; voids reprice the slip (assumed rule).
Flex = Betr "Dynamic". Columns: ROI standard / reduced all-LESS; losing days of days played; longest losing-day streak; max drawdown $
(standard / reduced); drought = longest run of played days without a winning slip.

### Development
| slip | slips (a day) | ROI % | losing days | streak | max DD $ | drought |
|---|---|---|---|---|---|---|
| 2 Perfect | 132 (1.97) | -12.1 / -18.0 | 38/66 | 6 | 54 / 65 | 10 |
| 2 Flex | 132 (1.97) | -12.1 / -18.0 | 38/66 | 6 | 42 / 53 | 10 |
| 3 Perfect | 63 (0.94) | +17.5 / +7.9 | 48/63 | 11 | 26 / 28 | 11 |
| 3 Flex | 63 (0.94) | -2.4 / -7.5 | 31/63 | 6 | 14 / 18 | 11 |
| 4 Perfect | 61 (0.91) | +13.1 / +2.5 | 51/61 | 17 | 38 / 39 | 17 |
| 4 Flex | 61 (0.91) | +4.9 / -4.1 | 33/61 | 7 | 23 / 26 | 9 |
| 5 Perfect | 59 (0.88) | -33.9 / -39.8 | 54/59 | 19 | 58 / 61 | 19 |
| 5 Flex | 59 (0.88) | -10.2 / -22.0 | 37/59 | 7 | 25 / 34 | 7 |
| 6 Perfect | 54 (0.81) | +14.8 / +3.7 | 49/54 | 19 | 42 / 45 | 19 |
| 6 Flex | 54 (0.81) | +9.6 / -2.8 | 35/54 | 8 | 24 / 29 | 9 |

### Validation (fewer slips in small playoff slates)
| slip | slips (a day) | ROI % | losing days | streak | max DD $ | drought |
|---|---|---|---|---|---|---|
| 2 Perfect | 182 (1.64) | -5.5 / -12.0 | 50/91 | 6 | 50 / 63 | 6 |
| 2 Flex | 182 (1.64) | -11.5 / -18.0 | 50/91 | 6 | 50 / 68 | 6 |
| 3 Perfect | 77 (0.69) | 0.0 / -8.1 | 60/77 | 14 | 50 / 51 | 14 |
| 3 Flex | 77 (0.69) | -13.0 / -17.9 | 38/77 | 3 | 27 / 31 | 14 |
| 4 Perfect | 64 (0.58) | -14.1 / -22.3 | 56/64 | 13 | 48 / 50 | 13 |
| 4 Flex | 64 (0.58) | -13.3 / -22.3 | 39/64 | 7 | 29 / 34 | 7 |
| 5 Perfect | 55 (0.50) | 0.0 / -9.5 | 50/55 | 16 | 44 / 45 | 16 |
| 5 Flex | 55 (0.50) | -8.7 / -21.4 | 41/55 | 11 | 20 / 27 | 11 |
| 6 Perfect | 50 (0.45) | +10.0 / -1.0 | 47/50 | 15 | 32 / 36 | 15 |
| 6 Flex | 50 (0.45) | +10.0 / -1.5 | 31/50 | 7 | 15 / 20 | 8 |

### Final test (2026-27)
| slip | slips (a day) | ROI % | losing days | streak | max DD $ | drought |
|---|---|---|---|---|---|---|
| 2 Perfect | 110 (2.00) | +12.7 / +4.8 | 25/55 | 4 | 16 / 20 | 4 |
| 2 Flex | 110 (2.00) | 0.0 / -8.0 | 25/55 | 4 | 13 / 19 | 4 |
| 3 Perfect | 50 (0.91) | +70 / +56 | 33/50 | 7 | 14 / 14 | 7 |
| 3 Flex | 50 (0.91) | +12 / +4 | 25/50 | 4 | 8 / 8 | 7 |
| 4 Perfect | 45 (0.82) | +98 / +79 | 34/45 | 7 | 14 / 15 | 7 |
| 4 Flex | 45 (0.82) | +48 / +34 | 23/45 | 5 | 12 / 14 | 6 |
| 5 Perfect | 39 (0.71) | +108 / +87 | 32/39 | 13 | 26 / 26 | 13 |
| 5 Flex | 39 (0.71) | +70 / +51 | 22/39 | 6 | 11 / 12 | 6 |
| 6 Perfect | 35 (0.64) | +117 / +96 | 31/35 | 12 | 24 / 24 | 12 |
| 6 Flex | 35 (0.64) | +74 / +54 | 19/35 | 7 | 13 / 15 | 7 |

Slip ROI swings widely (35-60 slips a row for 3-6 picks; a handful of wins decides it) and legs from the new markets carry the test figures.
Do not read them as expected returns. Over dev plus validation most sizes are near zero or negative.

### One-MORE-leg variant (k-1 Unders + the day's top Over; standard table only), ROI %
| slip | dev | validation | test |
|---|---|---|---|
| 2 Perfect / Flex | +6.7 / -2.2 | -10.4 / -15.7 | +0.9 / -5.0 |
| 3 Perfect / Flex | +6.3 / -6.3 | +10.4 / -7.1 | +46 / +7 |
| 4 Perfect / Flex | +9.8 / +15.6 | +4.7 / -13.3 | +107 / +54 |
| 5 Perfect / Flex | -27.1 / -3.9 | +14.5 / -0.4 | +159 / +90 |
| 6 Perfect / Flex | -3.7 / +6.9 | +10.0 / +11.8 | +260 / +158 |

Losing streaks and drawdowns for these rows are in `x2_betr_under_out` (section `slips`, variant `one_more`).

## Forward days needed (80% power, two-sided 95%, about 4.55 graded legs a day, day clustering about neutral)
| true hit rate assumed | legs | game days |
|---|---|---|
| 60.2% (final test) | about 710 | about 160 |
| 58.1% (all periods) | about 2,000 | about 440 (about 2.7 seasons) |
| 57.0% (validation) | about 4,900 | about 1,080 |
| 53.4% (like-for-like 2026-27) | never (below break-even) | |

Slip-level confirmation would take far longer.

## What a daily job must capture
1. Betr board at one fixed time (history: about 21:00-22:00 UTC, median 3-3.5 h before tip; 10th percentile about 1.5-2.4 h): player, prop, period,
   line, tier REGULAR, **whether Less is actually offered and selectable**, team, game, snapshot time.
2. Same moment: PrizePicks, Underdog, Sleeper, Fliff main lines and any sharp priced line (these make the anchor).
3. Before it: the baseline (x2_base2) for the day, availability table (cut 2), the month's x2_final parameters (refit monthly on earlier months).
4. After: box score including period stats for grading; void / DNP handling; the Betr multiplier shown on the actual slip.
5. Forward log of the frozen rule, no changes, with a separate column for old markets versus new markets.

## Measured, assumed, not verified
- Measured: everything in the tables above, from stored lines and box-score outcomes.
- Assumed: standard table = 2026-12-24 screen reading; reduced = October quotes; void reduces the slip; legs in a slip are priced independently
  with no same-slip adjustment; rows with an Under in `x2_legs` were really selectable.
- Not verified: price at placement and settled payout; that 1st-half props and Less on these players can be picked (the 12-25 board offered no
  1st-half props, and several 3-point / rebound / 1st-quarter players were More only); how Betr grades period and fantasy props and voids;
  availability and baseline tables were not rebuilt; the model design and ridge strength were chosen using 2025-26, so dev and validation are
  not fully out of sample for the scoring model.
