# X2 UNDER R1: PrizePicks regular Under top-20 (research only, 2026-12-24)

Script `nba/research_x2_under.py`, results `nba_research.x2_under_out` (stage dev / val / final). Loader and features are imported from
`research_x2_verify.py`. Runs: dev 51632189041, then val, then final (once), each through `nba-research-run.yml`.

## PRE-REGISTRATION (commit bc3c23ba, after dev, before validation and final)
Original rule (`orig`): PrizePicks regular Unders, one leg per player per day, top 20 a day by the baseline probability (base2 + at-line availability
adjustment), voids kept in the ranking (executable version). Dev ROI: 2024-25 +1.6%, 2025-26 to Jan 31 +0.9%, pooled +1.4% [-1.1, +3.9].

Candidates (picked from 46 variants tried on dev; all differences from `orig` were well inside the noise):
| name | rule | dev ROI 24-25 / 25-26 |
|---|---|---|
| `n10` | top 10 instead of 20 | +2.5 / +2.8 |
| `q60` | rank by percentile among the same prop's Under probabilities of the prior 60 days, top 20 | +0.8 / +2.6 |
| `q60+n10` | same, top 10 | +1.8 / +3.5 |
| `agree50+n10` | drop legs whose exact-line sportsbook price gives Under < 50%, top 10 | +2.2 / +2.7 |
| `blend+n10` | mean of baseline and sportsbook logits (no price = 50%), top 10 | +2.5 / +1.9 |

Rule for choosing on validation (2026-02-01..2026-06-30): the best candidate by flat ROI, only if above zero and at least 1.0 point above `orig`;
otherwise `orig`.

Contamination: earlier X2 studies had already shown the full 2025-26 and 2026-27 results of `orig` (+2.2% and +4.6%, voids removed), and I read them.
2026-27 is not blind for `orig`, only for the candidate's numbers.

## VALIDATION and CHOICE (commit fe9daa99, before the final run)
| rule | legs | hit | ROI [95% day bootstrap] | without best 5 days | minus `orig` [95%] |
|---|---|---|---|---|---|
| orig | 2147 | .567 | +3.0 [-0.7, 6.8] | +1.3 | - |
| n10 | 1100 | .567 | +3.1 [-2.8, 8.8] | -0.2 | +0.0 [-4.1, 4.2] |
| q60 | 2147 | .557 | +1.2 [-2.4, 4.7] | -0.7 | -1.9 [-4.0, 0.4] |
| q60+n10 | 1100 | .570 | +3.5 [-2.1, 9.2] | +0.3 | +0.5 [-4.2, 5.2] |
| agree50+n10 | 1100 | .575 | +4.5 [-0.9, 10.1] | +1.3 | +1.4 [-2.3, 5.3] |
| blend+n10 | 1100 | .565 | +2.6 [-3.1, 8.2] | -0.9 | -0.5 [-4.4, 3.5] |
| market-only ranking | 2147 | .555 | +0.8 [-3.4, 4.9] | -1.9 | |

**Chosen: `agree50+n10`.** Its gap over `orig` is not distinguishable from zero.

## FINAL TEST, 2026-27 (62 days, to 2026-12-23), run once
Break-even per leg .5503 (3-pick Power).
| rule | legs/day | hit | flat ROI [95%] | without best 3 / 5 days | Oct / Nov / Dec | voids removed |
|---|---|---|---|---|---|---|
| **orig** | 20 | .574 | **+4.3 [-0.6, 8.8]** | +2.5 / +1.4 | +2.6 / +2.7 / +7.4 | +4.6 [-0.1, 9.0] |
| **agree50+n10** | 10 | .596 | **+8.3 [+0.8, 15.7]** | +5.4 / +3.8 | +10.0 / +7.9 / +7.7 | +7.5 [0.4, 15.0] |
| market-only top 20 | 20 | .538 | -2.3 [-7.2, 2.3] | -4.3 / -5.3 | 0 of 3 positive | |
| all regular Unders | 938 | .517 | -6.1 [-7.8, -4.5] | | 0 of 3 positive | |

- Random Unders, same days and count: null -6.3 / -6.4 (95th pct -2.4 / -0.5), p = .001 for both rules (the floor of 1,000 draws).
- Same-price shuffle within day x prop: null -5.8 / -6.5 (95th pct -1.7 / +0.1), p = .001.
- Chosen minus original: +4.0 points [-1.4, +9.3], not significant.
- The chosen rule's lower bound is barely above zero, on two months, after a choice among five.

### Where the 2026-27 profit comes from (read before believing it)
Five markets that are absent from the development data (defensive rebounds, 3PT attempted, 2PT attempted, 2PT made, FG made) are 30% of `orig`'s legs
and carry almost all of its +4.3 (their hit rates .60-.70). The rest of `orig` is about 0%. For `agree50+n10` they are about 30% of legs and about
60% of the +8.3. Points combos (pts+ast, pts+reb, PRA) were negative under both rules in 2026-27. So 2026-27 is partly the same rule on new bets.

## Pooled per season, frozen rules (2024-25 and 2025-26 include development data)
| rule | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| orig | +1.6 [-1.5, 4.7] | +2.0 [-0.8, 4.8] | +4.3 [-0.5, 8.9] |
| agree50+n10 | +2.2 [-2.3, 6.8] | +3.6 [-0.4, 7.7] | +8.3 [0.6, 15.9] |

## Slips (per-leg hit against break-even; EV assumes independent legs, not simulated)
Break-even: Power 2/3/4/5/6 = .577/.550/.562/.549/.547; Flex 3/4/5/6 = .577/.550/.543/.542.
- 2026-27 `orig` (.574, interval .547-.600): clears all but Power 2 and Flex 3; the lower bound clears only Power 6, Flex 5, Flex 6.
- 2026-27 `agree50+n10` (.596, .553-.636): clears all; the lower bound clears Power 3/5/6 and Flex 4/5/6.
- All seasons `orig` (.562, .552-.573): clears Power 3/5/6, Flex 4/5/6; fails Power 2, Power 4 (even), Flex 3.
- All seasons `agree50+n10` (.571, .555-.586): clears all but Power 2 and Flex 3; the lower bound fails Power 4.

## Anatomy (development data only)
**Selection, not prop mix.** Band hit .559 / .556 against .528 / .515 for a random Under of the same prop on the same day: +3.2 / +4.1 points of
within-prop selection; prop mix adds only +0.6 / +0.1. In 2026-27 the same figure is +5.6.

**Not "line too high against a correct median".** The baseline median is a worse point forecast than the line (MAE 4.65 vs 4.59; band 4.41 vs 4.04).
In the band the median sits 2.0-2.5 stat units under the line, but results land above that median 52-58% of the time and below the line only 56%.
The model gets a weak direction right and badly overstates the size: predicted .65-.69, realised .56. Per-prop logit slope (1 = calibrated):
points and points combos .02-.12, rebounds .20-.33, assists .14-.39, reb+ast .17-.27, threes .50-.63, turnovers .21-.41.
More gap does not mean more hit: line minus median 0-1 units hits .54-.61, above 2 units .53-.54.

**Not mainly a pooled-ranking artefact.** Ranking against each prop's own trailing distribution (`q60`, `z60`) gives about the same ROI as raw
pooling. Ranking by percentile within the day and prop (`dayq`) gave about 0, a weaker form (tiny day groups). Unexplained: the pooled top decile of
all legs (several correlated legs per player, not ranked by day) hits only .52-.53, well below the daily one-per-player band.

**By dimension (band hit, 24-25 / 25-26):**
- Prop: reb+ast .58/.58, rebounds .58/.58, assists .57/.56, PRA .58/.55, points .54/.55, pts+reb .52/.52, pts+ast .53/.49.
- Line size: 2-12.5 .57/.56-.58; 21+ .52/.51 (weakest).
- Sharp price: no price .58/.57; price Under .48-.52 .55/.54; .52-.56 .55/.58; under .48 .45/.43 (only 64/40 legs).
- Minutes (expected tier; expected minus last-10): no usable pattern; minutes-down is not where the edge is. `mindown` filter made it worse.
- P(play) below .5: .44/.43 (39/46 legs). Listed Probable: .47/.40 (128/50). Questionable: .56/.51. Small cells.
- Other apps' lines, home/away, previous-game line change, month, line vs last-10: no stable driver. Back-to-back slightly higher (.58/.59).
- Requiring PrizePicks' line to be at or above other apps' (`lineup`, `linehi`) hurt (-3.0 in 2024-25).

## Mirror tests (original rule, no tuning; ROI 24-25 / 25-26 / 26-27, in brackets all legs of that side)
| pool | ROI | band hit | note |
|---|---|---|---|
| PrizePicks Over | -5.5 / -1.5 / +0.1 (-12) | .520/.542/.551 (base .48) | ranking helps Overs as much; base rate too low to profit |
| Underdog regular Under | +0.9 / +2.1 / +3.6 [-2.5, 9.6] (-3.8/-3.5/-3.0) | .541/.547/.555 | break-even .536; 2024-26 multiplier is a placeholder, so not reliable money |
| Betr regular Under | - / +2.2 / -0.6 [-5.6, 4.5] (-6) | .562/.547 | normal payout table assumed |
| Sleeper regular Under | - / - / -4.7 [-8.9, -0.5] (-8.5) | .626 (be .655) | priced away |
| Fliff regular Under | - / - / -1.8 [-6.1, 2.5] (-5.8) | .641 (be .652) | priced away |

The selection effect is **not** PrizePicks-specific: about +2.5 to +7 hit points over all legs of the pool on PrizePicks, Underdog and Betr (on
Sleeper and Fliff the gap is about +11-12 points but their prices rise with it). Whether it pays depends on the app's price. (Underdog including higher/lower lines in 2026-27 is price-skewed: -10.9.)

## What a daily job must produce (not built here)
1. As-of player universe for today's slate and base2-style mean/phi per prop plus that month's calibration map. `x2_base2` is a research backfill
   from completed games and cannot score a future slate. `x2_baseline_v2` (being built separately, not yet proven on real data per its own doc) is a
   different artefact: the frozen rule must be re-checked on it before its numbers are assumed to carry over.
2. The at-line availability layer (`x2_avail_minutes` cut=2: minutes if he plays and rate multipliers from the latest injury report). Removing it
   (`noavail`, dev) moved ROI -0.6 / +2.6, so it matters little on average, but it is part of the tested rule.
3. The PrizePicks regular board at the time of betting (2026-27 history: median 218 min before tip, 10th-90th percentile 132-339).
4. For `agree50+n10`, a sportsbook price for the exact line captured at or just before the board (history has a median +2.2 min lag, 11% over 5 min:
   a small lookahead in 2026-27 that live cannot have).
5. Output and log the list before tip; never rebuild it after.

## Forward days needed (game days, 80% power, 95% two-sided interval excluding zero)
| true ROI | orig (day sd .19-.20) | agree50+n10 (sd .30) |
|---|---|---|
| as observed 2026-27 (+4.3 / +8.3) | 155 | 108 |
| +4.6 | 135-155 | 335-350 |
| +2.2 (nearer the older seasons) | 590-680 | 1,460-1,520 |
| +1.0 | 2,900-3,300 | 7,000+ |

A season has about 165-210 game days. If the truth is near +2, one more season will not confirm it.

## Measured, assumed, not verified
- Measured: everything above from stored legs, base2, availability and injury tables.
- Assumed: PrizePicks payout tables from `research_x2_pricing`; regular legs pay the standard table with no correlation or "reduced payout"
  adjustment; a captured line was still placeable; void legs refund.
- Not verified: slip-level correlation (same game / team legs in the top list); placeability and limits on the thin new markets; base2 and
  availability tables were not rebuilt (design choices in base2 and the availability model saw 2024-26); Underdog 2024-26 multipliers; the Betr table.
- base2's own authors changed GBM size once after seeing January 2026, inside this study's development window.
