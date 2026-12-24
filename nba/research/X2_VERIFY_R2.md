# X2 VERIFY R2: independent check of X2_UNDER_R1, X2_SLIPSIM_R1, X2_BETR_UNDER_R1 (2026-12-24)

Code: `nba/research_x2_verify2.py` (PART=A, PART=BC). Numbers: `nba_research.x2_verify2_out`. Read only.
Own loader, baseline + availability probability, rules, grading, slip composer. Imported only `research_x2_pricing` and `nba_names`.
Data state: the x2_legs repair (`X2_LEGS_REPAIR.md`) had landed. 35,605 rows with a changed p_mkt, 0 still old. Stored and repaired give identical results.
ROI is flat single-leg at break-even .5503 unless stated. "Final" = 2026-27.

## Verdicts
| headline | reported | re-derived | verdict |
|---|---|---|---|
| PP Under `orig`, final | .574, +4.3 [-0.6, 8.8] | .574, +4.2 [-0.8, 8.5] | CONFIRMED with whole-number lines; half-point only: .550, **-0.1** |
| PP Under `agree50+n10`, final | .596, +8.3 [+0.8, 15.7] | .595, +8.1 [+0.5, 15.7] | CONFIRMED WITH CORRECTION: half-point only **+0.7 [-6.0, 7.0]** |
| market-only ranking | -2.3 | -1.5 (priced legs only: +2.5) | CONFIRMED WITH CORRECTION: depends on how unpriced legs are filled |
| all regular Unders | -6.1 | -6.0 | CONFIRMED |
| five new markets | ~30% of legs; nearly all of orig, ~60% of refined | 30%; 99% of orig units, 62% of refined | CONFIRMED; re-ranked without them: +0.5 and +0.5 |
| same-player correlation / other pairs | +7 to +13.5 pts / ~0 | PP: +8.8 to +11.3 / within 0.4 of 0 | CONFIRMED for PrizePicks; Underdog and Betr not re-run |
| PP top20 Flex4 2025-26 / 2026-27 | +9.2 / -5.5 | +9.2 / -5.5 on their legs | arithmetic CONFIRMED; NOT CONFIRMED as an estimate (grouping luck, below) |
| structure table | - | power3, power5, flex4, flex5 rows checked match | CONFIRMED for those; 2, 6-pick, flex3, power4 not re-run |
| half-point effect on top20 leg ROI | +1.8/+6.8 -> +0.8/+3.2 | +1.7/+6.0 -> +0.8/+3.2 | CONFIRMED WITH CORRECTION |
| Betr top5, final | 249 legs, 60.2%, +9.5 [-2.3, 20.4] | 249, 60.2%, +9.5 [-1.9, 20.7] | CONFIRMED; still not different from zero |
| Betr, props that existed in 2025-26 | 251, 53.4%, -3.0 | 251, 53.4%, -3.0 | CONFIRMED |

## The main finding: whole-number lines
| rule, ranking restricted to half-point lines | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| orig | -1.3 | +0.2 | -0.1 |
| agree50+n10 | +0.3 | +1.2 | +0.7 |
| agree50+n10, price stamped <= board | +0.3 | +1.2 | +1.3 |

- X2_UNDER_R1 does not report this. The live rule is half-point only.
- Inside the unchanged final selection, half-point legs earn +3.9 (orig) and +7.2 (refined) against +4.9 / +9.5 for whole lines. Removing whole
  lines and refilling to N with the next half-point legs gives about zero: the replacement legs lose.
- All regular Unders are not better on whole lines (-6.8 vs -5.9 in 2026-27).
- Whole lines push (void 16-19% in the selections). Counting pushes as losses: orig -1.8, refined +2.3 (stress test, not the app rule).

## Errors hunted (final-test selections)
| check | result | size |
|---|---|---|
| duplicate player-day, player-prop-line | 0 | none |
| board at/after tip | 0 (2024-25 has no calendar ids; mins_to_tip used) | none |
| regrade from box score / period logs | 0 mismatches (orig 2024-26: 7,569; final: 1,229 and 614) | none |
| MORE-only counted as Under | 0 by stored sides; 2024-26 backfill cannot show it | - |
| PrizePicks payout-map boards | orig: 1,215 of 1,238 exact standard line seen, 7 seen only as goblin/demon; refined: 609 of 620, 0 | <= 0.6% of orig legs |
| sportsbook price after board time | 76% of priced 2026-27 candidates used >= 1 later row; strict rule: .597, **+8.4** | no inflation; strict loses 43% of prices |
| own price rebuild vs stored | 99.9% within .005 | - |
| injury report after board time | 20 orig / 10 refined legs; without them +4.0 / +7.8 | -0.2 / -0.3 |
| player outside as-of universe | 15 / 10 legs; without them +4.0 / +7.6 | -0.2 / -0.5 |
| late_capture | without them +4.4 / +8.6 | none |
| two regular lines, pick the higher | 0 in 2026-27 (22-30 legs a season earlier) | none |
| combos / no projection | 7 / 4 combo legs; 38 / 20 legs filled with no projection on thin days | small; not separately measured |
| winning Unders of players under 10 / 15 minutes voided | orig +3.0 / +0.7; refined +7.3 / +5.5 | up to -2.6 to -3.5. PP early-exit rule UNVERIFIED |
| DNP = void | used by all studies | repo: "partly confirmed" (X2_PRICING_CERT) |

## Robustness (final; orig / refined)
- agree50 adds nothing: plain top 10 without the price filter is +8.0 against +8.1. The gain over orig is from N = 10.
- N = 5, 10, 15, 20, 30: orig +6.0, +8.0, +4.6, +4.2, +2.4; refined +7.3, +8.1, +4.2, +3.9, +2.4. Half-point refined: -0.8, +0.7, +0.5, +0.9, +2.4.
- Weeks positive: 8 of 10 / 7 of 10. First half of month +6.9 / +6.0, second +2.0 / +9.9.
- Games a day 1-4, 5-7, 8-9, 10+: orig +7.5, +8.3, +1.4, -0.1; refined +17.5, +3.0, -3.6, +9.2.
- Drop one prop and re-rank: +2.7 to +5.0 / +5.0 to +9.0. Drop top 5 players by leg count: +5.8 / +8.0.
- Without the best 5 days: +1.3 / +3.7. Week-block 95%: [-0.3, 8.6] / [0.7, 14.8].

## Slips
- Their PP_ALL20 legs match x2_legs (0 missing, 0 result mismatches, no duplicates, <= 20 a day). Flex4 chunk: -6.3 / +9.2 / -5.5, 624 / 209 slips,
  losing days 83 of 151 / 32 of 49, identical.
- 60 random groupings of the same legs, Flex4 mean [5%, 95%]: 2024-25 -8.1 [-16.7, +1.2]; 2025-26 +2.6 [-5.5, +10.0]; 2026-27 +0.8 [-11.5, +12.1].
  The published pair is one high draw and one low draw. Power5: -15.7, +3.5, -2.0 with ranges of roughly -50 to +46.
- Own baseline-only half-point top 20 (chunk): Flex4 -4.6 / -2.0 / -0.8; Flex5 -7.6 / +8.9 / -5.0; Power5 -27.3 / +15.9 / -20.6.
- The blended final score itself was not re-derived (X2_VERIFY_R1 did); own baseline picks share 29% of PP_ALL20 and 99% of PP_ALL20_BASE.

## Betr
- 0 duplicates, 0 after tip, 0 result mismatches against x2_legs, 3 MORE-only legs, 61 whole-number legs.
- Regrade: 2 of 247 stored as void show a win in the period log (Curry 11-11, Sheppard 12-01, 1st-half PRA). Effect under +1 point, against the study.
- Half-point only +7.1 [-3.2, 17.4]; two-sided only +7.3; no 1st-half props +8.7; no period props +11.5; reduced 5.5x table +6.3.
- Own baseline-only ranking: +2.9 / +6.0 / +8.1 (dev, val, final); old props only in final: -1.7.
- N = 3, 5, 10: +10.2, +9.5, +4.7. Drop one prop: +5.0 to +14.5.

## Not verified
Price and payout at placement; PrizePicks DNP, push and early-exit settlement on real slips; which sides were selectable in 2024-26;
the blended HP score behind slips and Betr; rebuild of base2 and availability tables; multiple testing across the rules tried.
