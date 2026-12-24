# X2 GATES R1: the hurting layers as exclusion rules (research only, 2026-12-24)

Script `nba/research_x2_gates.py` (workflow `nba-research-run.yml`, `STAGE=catalogue` then `STAGE=final`). Results `nba_research.x2_gates_out`.

## PRE-REGISTRATION (committed before any final-window outcome was read by this study)
Catalogue = development + validation only (2024-25, 2025-26; Sleeper/Fliff 2026-10-20..11-30). Test outcomes are blanked at load.

### Catalogue clusters (ROI points = removed legs minus kept legs, all regular-population legs of a side; flat ROI)
| cluster | layers (overlap) | share removed | removed minus kept | where it holds |
|---|---|---|---|---|
| A baseline dislikes the leg | `pb<.52` ~ `gap<0` (Jaccard .69-.70); median / vs-opponent / hr10 weaker | 45-70% | -3 to -7 | PP, UD, Betr, Sleeper U; Fliff weaker |
| B market dislikes | `mkt<.50` (Jaccard .33-.40 with A) | 33-52% | -2 to -4.5 | PP, Betr, UD Over; UD Under not significant (-0.8 [-2.0, 0.3]) |
| C line worse than elsewhere | `harder_than_mktline` (contains most of `harder_than_apps`) | 2-14% | -3 to -10 | PP, UD, Betr; not Sleeper/Fliff |
| D matchup | opp DvP / allowance unfavourable | ~35% together | -1.5 to -3 | PP, UD |
| E minutes < 20 | | 3-13% | about 0 on the population | not supported here (kept only in UD strict) |

`base_under_mkt-.03` is contained in `pb<.52` (100%), so it is not a separate gate. UD "regular" has no development rows (2024-26 regular multipliers are placeholders), so UD gates come from all eligible UD legs (captured or price-derived).

### Gate sets (leg is REMOVED if any listed layer is true; a missing input leaves the leg in)
L = `line_harder_than_apps` or `line_harder_than_mktline`.
| app, side | loose | core | strict = core + |
|---|---|---|---|
| PrizePicks U, O | L | L, mkt<.50, pb<.52 | gap<0, DvP unfav, allowance unfav |
| Underdog U | L | L, pb<.52 | gap<0, emin<20, DvP, allowance |
| Underdog O | L | L, mkt<.50, pb<.52 | gap<0, emin<20, DvP, allowance |
| Betr U, O | L | L, mkt<.50, pb<.52 | gap<0 |
| Sleeper, Fliff U, O | L (imported; own data does not support it) | pb<.52 | gap<0, mkt<.50 |

### Definitions and as-of inputs
| gate | true when | input, as of |
|---|---|---|
| harder_than_apps | app line at least 0.5 worse for the side than the median regular line across apps (2+ apps) | x2_legs window boards (apps assumed captured together) |
| harder_than_mktline | at least 0.5 worse than the sportsbook consensus line | `x2_signals_player.mkt_*_line`, market_consensus label window, dropped if after tip |
| mkt<.50 | de-vigged market probability of the side < .50 | `x2_legs.p_mkt`; 2026-27 has a median +2.2 min lag after the app snapshot for PP/UD (a small lookahead live cannot have) |
| pb<.52 | availability-adjusted baseline probability of the side < .52 | x2_base2 + x2_avail_minutes cut=2 |
| gap<0 | line on the wrong side of the availability-adjusted mean | same |
| DvP unfav | opponent positional allowance at least 5% against the side | games before the date |
| allowance unfav | opponent season allowance at least 3% against the side | games before the date |
| emin<20 | expected minutes under 20 | x2_avail_minutes cut=2 |

### Tests fixed in advance
Final window 2026-10-20..12-22 (Sleeper/Fliff 12-01..12-22), one run. Population per app and side; seven frozen selections (PP Under top 20 and top 10 by baseline, Betr Under top 5, UD Under top 15, pooled unpriced Under top 10, pooled unpriced defence Under top 10, PP new-market Over top 5), top N chosen after gating. Controls: 200 random gates removing the same number of legs per day; same-price shuffle.

### What had already been seen (not blind)
All seven ungated selections had their 2026-27 (or December) results published before this study. `mkt<.50` on the PrizePicks Under top 10 was already tested there (agree50+n10 +8.3 v +4.3). The pooled rules' Oct-Nov window was their development window. The gates themselves were chosen without 2026-27 outcomes for PP/UD/Betr and without December for Sleeper/Fliff.

---

## RESULTS (final window read once; added after the pre-registration above)

### Verdict
1. **Gates do not improve any of the seven frozen selections.** No variant has a gated-minus-ungated interval above zero. Do not change a frozen rule.
2. Core gates do move the unranked PrizePicks, Betr and UD-regular populations toward zero, by about 3 to 8 ROI points. None gets meaningfully above zero.
3. Sleeper and Fliff: little or nothing. Line-only (loose) gates: almost nothing anywhere.

### Data state
The `p_mkt` repair had landed by the final run (39,098 rows matched the repair table, 0 differed; `x2_legs` 663,512 rows to 2026-12-22), so final numbers use repaired `p_mkt`. It had not landed shortly before the catalogue run; the PP/UD/Betr catalogue uses 2024-26 and is unaffected, the state seen by the Sleeper/Fliff catalogue (Oct-Nov) is not known. `X2_LEGS_REPAIR.md` did not exist.

### Catalogue detail (dev+val, regular legs, pooled removed-minus-kept)
| app side (population ROI) | strongest gates: share removed, removed minus kept |
|---|---|
| PP U (-6.6) | pb<.52 50% -3.6; mkt<.50 33% -4.4 [-5.3, -3.4]; gap<0 59% -3.3; harder_mktline 13% -3.8; harder_apps 3% -6.7 |
| PP O (-11.7) | pb<.52 70% -5.2; gap<0 41% -3.3; mkt<.50 37% -3.4; harder_mktline 14% -4.1 |
| Betr U (-5.8) | pb<.52 52% -3.9; mkt<.50 42% -4.5; gap<0 59% -3.2; harder_apps 3% -5.4 |
| Betr O (-13.3) | pb<.52 71% -6.2; gap<0 41% -3.9; mkt<.50 46% -3.8; harder_mktline 4% -6.7 |
| UD U (-7.5, all eligible) | pb<.52 45% -5.6; gap<0 57% -5.3; harder_mktline 8% -5.3; mkt<.50 -0.8 (ns) |
| UD O (-13.3, all eligible) | pb<.52 69% -6.5; gap<0 43% -7.2; harder_mktline 9% -7.1 |
| Sleeper U / O | pb<.52 U -6.1; O: gap<0 -3.5, pb<.52 -2.1 (ns) |
| Fliff U / O | pb<.52 U -4.4 (neither period significant alone), O -4.9 |

`pb<.52` has the same (hurting) sign in development and validation in all 7 families for PP U and PP O. Full family rows: section `fam`; overlaps: `overlap`.

### Population, regular legs (ROI %; legs/day; gated minus ungated [95% CI])
| app side | none | loose | core | strict |
|---|---|---|---|---|
| PP U | -6.3 (924) | -6.1, +0.2 | -2.2 (394), +4.1 [3.0, 5.2] | -2.1 (266), +4.2 [2.9, 5.7] |
| PP O | -11.9 (1087) | -11.6 | -6.7 (324), +5.2 [3.8, 6.6] | -6.9 (282) |
| PP both | -9.4 (2010) | -9.0 | -4.3 [-5.4, -3.1] (718) | -4.6 (548) |
| UD reg U | -3.2 (145) | -2.6 | +0.1 [-4.2, 4.4] (72), +3.3 [0.7, 6.0] | -1.6 (39), ns |
| UD reg O | -10.8 (156) | -10.7 | -2.3 [-7.3, 2.5] (32), +8.4 [4.3, 12.6] | -5.2 (24) |
| UD all eligible U | -10.4 (1033, both sides) | -9.8 | -8.4 (585) | -8.1 (300) |
| UD all eligible O | -19.6 (1368) | -18.5 | -20.4 (366), ns | -23.1 (251), -3.5 [-5.6, -1.3] worse |
| Betr U | -6.4 (614) | -6.2 | -3.4 [-5.6, -1.1] (238), +3.0 [1.7, 4.3] | -3.2 (206) |
| Betr O | -15.3 (875) | -14.7 | -7.3 (176), +7.9 [5.8, 10.1] | -7.3 |
| Sleeper U (Dec) | -9.7 (957) | -9.7 | -8.0 (440), +1.7 [0.3, 3.3] | -8.9 (282) |
| Sleeper O (Dec) | -13.6 (983) | -13.7 | -12.1 (393), ns | -11.8 |
| Fliff U (Dec) | -6.5 (737) | -6.6 | -5.2 (325), ns | -6.5 |
| Fliff O (Dec) | -11.6 | -11.6 | -9.5 (281), ns | -8.9 |

The UD all-eligible U row's 1033 is the both-sides legs/day base (-15.6 none, -14.4 loose, -13.0 core, -14.9 strict for both sides).

### Frozen selections (ROI %; diff = gated minus ungated [95% CI]; p = share of 200 random gates at least as good)
| selection (days basis) | none [95% CI], without best 3 days | loose diff | core: ROI, diff, p | strict: ROI, diff, p |
|---|---|---|---|---|
| PP U top20 base (19.9/day) | 5.0 [0.1, 9.7], 3.1 | -0.3 [-1.2, 0.6] | 4.2, -0.8 [-1.9, 0.2], .025 | 5.4, +0.4 [-2.8, 3.6], .005 |
| PP U top10 base (10/day) | 8.8 [0.7, 16.7], 5.7 | -0.7 [-2.1, 0.5] | 7.9, -0.9 [-3.3, 1.3], .015 | 9.3, +0.5 [-4.2, 5.2], .01 |
| Betr U top5 hp (5/day) | 9.0 [-2.0, 20.6], 4.6 | 0.0 | 9.0, 0.0, .12 | 10.5, +1.5 [0.0, 3.7], .035 |
| UD U top15 (14.6/day) | 1.2 [-5.6, 8.4], -2.2 | -0.2 [-1.9, 1.4] | -0.5, -1.7 [-8.4, 5.0], .71 | 2.3, +1.1 [-6.1, 8.1], .12 |
| pooled unpriced U top10 (Dec) | 11.9 [-0.2, 23.4], 5.3 | -1.2 [-3.6, 0.0] | 11.9, 0.0, .10 | 13.2, +1.3 [-2.7, 5.3], .025 |
| pooled def unpriced U top10 (Dec) | 19.8 [4.1, 35.5], 10.5 | -1.9 [-5.3, 0.0] | 14.9, -4.9 [-10.9, 1.0], .18 | 17.2, -2.6 [-16.3, 9.2], .040 |
| PP new-market O top5 (5/day) | 13.8 [3.6, 24.1], 9.8 | -0.7 [-2.1, 0.0] | 13.1, -0.7, .005 | 13.1, -0.7, .005 |

- Low random-gate p-values mostly mean that deleting 60-70% of the pool at random wrecks the ranking. They do not mean the gates beat no gate.
- By month, ungated: PP top20 Oct 2.6 / Nov 2.7 / Dec 9.4; PP top10 11.7 / 8.3 / 7.6; Betr -12.8 / 15.4 / 6.3; UD 8.7 / 0.3 / -2.3; PP new-market O 20.1 / 10.3 / 14.6.
- Same-price shuffle (ungated): PP top20 -6.3 (p .002), PP new-market O -12.0 (p .002).
- Oct20-Nov30 for the pooled rules (their development window): unpriced none 12.6, core 11.0, strict 9.0; defence none 10.5, core 9.0, strict 7.1.
- Gates drop few baseline picks in places (Betr core 4, pooled unpriced core 2, PP new-market 2).
- Ungated numbers agree with earlier publications within a few tenths where comparable (pooled 11.9 and 19.8 exact).

### Volume: legs with calibrated probability above per-leg break-even, December, per day
| app | none: legs / players / realized ROI | core: legs / players / realized ROI | core slips/day, mean, 2 / 3 / 4 / 5 / 6 pick |
|---|---|---|---|
| PrizePicks | 63 / 38 / +4.0 | 61 / 37 / +3.4 | 17.9 / 9.9 / 5.9 / 3.3 / 1.3 |
| Underdog | 69 / 41 / -10.9 | 41 / 26 / 0.0 | 12.6 / 7.2 / 4.1 / 2.2 / 0.9 |
| Betr | 51 / 27 / -0.3 | 50 / 27 / -0.3 | 12.4 / 6.8 / 4.1 / 2.2 / 0.9 |
| Sleeper | 31 / 24 / +2.5 | 15 / 12 / +10.7 | 5.2 / 2.7 / 1.4 / 0.7 / 0.2 |
| Fliff | 35 / 29 / -1.4 | 7 / 6 / +16.9 | 2.4 / 1.1 / 0.5 / 0.1 / 0.1 |

Distinct players across apps per day: none 71.6, loose 70.1, core 55.8, strict 49.6. About 4 games a day. Slips are alternatives per size (not additive across sizes); 5- and 6-pick median is 0.

**Against 25-30+ slips/day:** with one leg per player per day across ALL apps, core supports at most about 28 two-pick or 18 three-pick slips (ungated 36 / 23). Counting each app separately (a player may repeat across apps) core gives about 50 two-pick or 28 three-pick. That is volume at roughly break-even (PP +3.4, Betr -0.3, UD 0.0; Sleeper and Fliff positive on very few legs), not strong ROI. PrizePicks per-leg break-even used is .550 (3-pick power); a 2-pick paying 3x would need .577, so the 2-pick count overstates what clears.

### Proposed registry additions (not written to the registry; shadow comparisons only)
- `X2G-R13S`: R13 (PP Under top 20) with PP strict gates, tracked beside R13.
- `X2G-PPU10S`: PP Under top 10 by baseline with PP strict gates.
- `X2G-R15S`: R15 (Betr Under top 5) with Betr strict gates.
- `X2G-HYG`: core gates on unranked PrizePicks, Betr and UD-regular legs, as a "do not use" filter; expectation is near break-even, not profit.
- Not proposed: any gate on UD Under top 15, pooled unpriced, pooled defence or PP new-market Over.

**Daily job must capture per leg, at or before the board snapshot:** every app's regular line from the same capture (harder_than_apps); sportsbook consensus line and de-vigged price with their timestamps (harder_than_mktline, mkt<.50); availability-adjusted baseline probability, mean and expected minutes (pb<.52, gap<0, emin<20); opponent DvP and allowance through the previous day; thresholds frozen from `x2_layer2_out` section `thr`.

### Measured v assumed; not verified
- Measured: everything in the tables, from one final-window run; day-clustered intervals.
- Assumed: break-evens (PP power 3, Betr perfect 3, UD standard 3 with multipliers, Sleeper/Fliff 1/multiplier); apps captured together; flat per-leg ROI.
- Not verified: price timestamps for `p_mkt` (small lookahead reported for PP/UD); possible contamination of the Oct-Nov consensus line; any slip-level payout or correlation; `X2_SLIPSIM_R1.md` was not read.
- Limits: about 60 days of one season (December only for Sleeper/Fliff); Sleeper/Fliff gates come from about 6 weeks; 7 selections x 3 variants with no multiplicity correction; UD gates derived mostly from non-regular legs.
