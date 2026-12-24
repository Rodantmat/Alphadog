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
