# X2 PROFILE R1: as-of player profile store and information test (research only, 2026-12-24)

Script `nba/research_x2_profile.py` (workflow `nba-research-run.yml`, env `STAGE=sample|build|dev|holdout`). Writes only `nba_research.x2_profile_{player,dict,out}`.

## Verdict
- The store is built and backfilled.
- **No profile rule passed the hold-out.** None of the 10 pre-registered rules has an uplift interval over the plain baseline ranking that lies above zero on any of 5 apps.
- **No profile block improved leg prediction.** On top of [baseline probability, market probability] the full profile added nothing in log loss on PrizePicks, Underdog or Betr, on validation or hold-out.
- **Projection gains are tiny** (at most about 0.3% MAE on the hold-out). The one block worth a follow-up is `teammate`.
- Change nothing in final scoring on this evidence.

## Store
| table | rows | size |
|---|---|---|
| x2_profile_player | 106,465 player-days, 485 dates, 380 features (2024-25 45,845; 2025-26 46,101; 2026-27 14,519) | 173.5 MB |
| x2_profile_dict | 380 (feature, block, definition, window, source, coverage) | 0.1 MB |
| x2_profile_out | results by stage and section | 1.1 MB |

Universe = `x2_signals_player` player-days that have at least one earlier game (November 2025 check: all 174 missing rows had no prior game).

Features by block: shape 80, line 67, role 50, consistency 32, teammate 30, base 26 (projection controls), minutes 22, context 19, quarter 18, shot 14, opptype 12, splits 9, rebast 1.

Archetypes: k-means, K=8, 13 role features, refit on prior data only at 2024-10-01, 2025-02-01, 2025-10-01, 2026-02-01, 2026-10-01, 2026-12-01, ids matched across refits. Centroids are in `x2_profile_out` (stage `build`, section `arch`).

Existing signal tables (not rebuilt here; some controls overlap): `x2_signals_player` (286 cols) holds rest/density/travel, minutes and usage windows, starter share, foul rate, per-stat last-10 distributions, venue and vs-opponent means, team/opponent ratings, DvP, injury status and vacated load, market and PrizePicks lines. `x2_signals_game` (187 cols) holds spreads/totals, team form and officials.

### Leak audit
Store rebuilt for 5 dates with all data of that date and later removed, then compared value by value: 2024-12-03 (378 rows), 2025-04-01 (257), 2025-12-10 (69), 2026-04-08 (263), 2026-12-22 (105), 380 features each. **0 differences.**

Not covered by the audit: the target date's universe, team, opponent and injury status come from `x2_signals_player` (taken as pre-game information); height, age and draft come from the current `nba_ref.players`; 5 dates are a sample.

## Test design
Development 2024-10-01..2026-01-31; validation 2026-02-01..2026-06-30; hold-out 2026-07-01 on (the 2026-27 season), run once, after R8-R10 were committed (commit fb8b7133). For the hold-out, models were fitted on development plus validation. The dev stage did not load 2026-27.

## (a) Projection
LightGBM correction of a base projection, with and without each block; players with 10+ games. Bases: `base2_avail` (current baseline with availability minutes) and `simple` (minutes x rate, development/validation only). `shuf` is the same feature set with rows permuted: it is the noise floor. MAE gain in %, log score gain in nats per row x1000 (positive = better), errors clustered by day.

| stat | val MAE all / shuf | hold MAE all / shuf | hold log all / shuf | teammate MAE val / hold | simple base, val MAE all |
|---|---|---|---|---|---|
| pts | .30 / -.15 | .26 / -.34 | 1.2 / -3.9 | .08 / .18 | 1.55 |
| reb | .03 / -.20 | .27 / -.11 | 2.1 / 0.1 | -.20 / .10 | .56 |
| ast | .07 / -.21 | .00 / .08 | 0.9 / 0.1 | -.07 / .33 | 1.25 |
| fg3m | .51 / .01 | -.03 / -.10 | 1.4 / -0.4 | .20 / -.02 | .94 |
| pra | .38 / -.28 | .07 / -.26 | 2.7 / -2.2 | .17 / .22 | 2.00 |
| stl | .26 / -.03 | -.15 / -.01 | 0.1 / -0.5 | -.03 / .32 | .75 |
| blk | .41 / .53 | .16 / .18 | 1.2 / -0.3 | .27 / .31 | .62 |
| tov | .74 / .15 | .22 / -.01 | 3.5 / -1.9 | .23 / .21 | 1.00 |

Hold-out n = 8,677 per stat.

- Against `simple` the gains are real but come mostly from `teammate` and `context`, which carry injury and role information `base2_avail` already uses.
- On the hold-out the full profile beats control by day-clustered z >= 2 only in log score for pra, tov and reb (reb also in MAE, z 2.4).
- `teammate` MAE on the hold-out: z >= 2 for ast, blk, stl, pra, tov, pts (z 2.0 to 4.3). Validation agrees in size only for blk, tov, pra; ast and stl were slightly negative there.
- `context` hurt hold-out MAE (-0.3 to -0.6%) for ast, blk, fg3m, pts, stl, tov, although `ctx_season_game_no` ranks high in feature importance. Treat season-position features as non-transferring.
- Profile-based dispersion (all blocks) was significantly worse than the control dispersion on the hold-out for pts, ast, fg3m and not significantly different for the other five. Shuffled features hurt it too, so this is mostly overfitting. No profile dispersion.
- Calibration was measured by log score only; no reliability tables were produced.

## (b) Legs
Real graded regular lines (`x2_legs`). `base` below = top 20 a day per side by baseline probability, one leg per player.

### Screen (development, validation as confirmation)
1,236 tests (tercile contrast of each feature inside legs with baseline probability >= .55).

| | real | shuffled outcomes |
|---|---|---|
| FDR q .10 survivors | 2 | 0.25 (max 2) |
| abs z >= 2 | 70 | 60.3 |
| abs z >= 3 | 7 | 4.6 |
| largest abs z | 4.19 | 3.54 |

1 test survived FDR and was confirmed on validation. Across all tests the sign repeats on validation 54.8% of the time. This is close to pure noise. The strongest item: Overs on veterans hit less (`bio_experience`, PrizePicks dev -5.6 pts, validation -0.1; Underdog -6.4 / -4.2).

### Profile block added to [baseline, market] (log loss)
Hold-out, all blocks together: PrizePicks -0.09 (z -0.8), Underdog -0.10 (z -0.3), Betr -0.36 (z -1.4) (x1000, positive = better). No single block reached z >= 2 on the hold-out in the positive direction. `splits`, `line` (PrizePicks, Betr) and `quarter` (Betr) were significantly worse.

Top-20 Under hit, without -> with profile: validation PrizePicks .538 -> .562, Underdog .543 -> .552, Betr .535 -> .550; hold-out .555 -> .541, .535 -> .538, .516 -> .527. The validation hint did not carry over.

### Pre-registered rules
Rule = take only flagged legs, rank by baseline, top 20 a day. Thresholds = development PrizePicks terciles. R1-R7 were set from prior reasoning, R8-R10 from the development/validation screen.

| rule | side and condition |
|---|---|
| R1 | U, boom/bust player, previous game spike, line moved up |
| R2 | U, high minutes volatility |
| R3 | O, stable minutes, low variance, baseline >= .55 |
| R4 | U, minutes fall in blowouts and spread >= 8 |
| R5 | O, relevant teammate out |
| R6 | U, line high against own 40-game mean |
| R7 | U, right-skewed scorer |
| R8 | O, young players |
| R9 | O, small rest-vs-b2b minutes swing |
| R10 | U, minutes trending up (last 5 vs 40) |

Hold-out, uplift over base in hit points (95% day-bootstrap interval):

| rule | PrizePicks | Underdog | Betr | Sleeper | Fliff |
|---|---|---|---|---|---|
| R1 | -4.3 [-8.9, 0.3] | +4.6 [-0.8, 9.8] | +0.1 [-3.9, 3.9] | -9.6 [-13.9, -5.2] | -11.2 [-15.3, -7.3] |
| R2 | -2.8 [-5.9, 0.4] | -4.2 [-7.6, -1.1] | -1.8 [-5.4, 1.6] | -2.8 [-5.8, 0.2] | -3.0 [-6.0, -0.1] |
| R3 | -0.2 [-5.1, 4.9] | -2.1 [-12.7, 8.2] | -2.0 [-8.3, 4.3] | -9.3 [-14.2, -3.9] | -8.8 [-14.3, -2.6] |
| R4 | -4.4 [-8.8, 0.3] | 0.0 [-5.6, 6.1] | -1.6 [-8.1, 4.7] | -2.8 [-7.5, 1.6] | -2.6 [-7.5, 2.3] |
| R5 | +0.2 [-5.5, 5.6] | -0.1 [-5.7, 5.5] | -3.9 [-9.2, 1.8] | -2.1 [-6.0, 1.8] | -1.8 [-5.5, 2.1] |
| R6 | -2.4 [-5.3, 0.4] | -1.3 [-3.9, 1.3] | +1.1 [-1.4, 3.5] | -1.8 [-3.7, 0.0] | -2.7 [-4.7, -0.9] |
| R7 | -0.6 [-3.4, 2.3] | -1.8 [-4.8, 1.0] | +1.7 [-1.7, 5.1] | +2.2 [-0.3, 4.8] | +1.5 [-1.0, 4.0] |
| R8 | +2.3 [-1.1, 5.7] | -1.7 [-5.0, 1.7] | -1.9 [-5.6, 2.0] | -1.3 [-4.3, 1.8] | -1.3 [-4.8, 2.0] |
| R9 | -1.0 [-4.3, 2.3] | -0.6 [-3.5, 2.2] | -3.7 [-7.6, 0.1] | -4.0 [-7.0, -1.2] | -2.9 [-6.2, 0.3] |
| R10 | -0.9 [-4.8, 2.8] | +0.9 [-3.4, 4.8] | -1.0 [-4.4, 2.4] | +1.3 [-2.0, 4.8] | +0.6 [-2.7, 3.7] |

Flagged hit rates, PrizePicks hold-out (base Under .582, Over .549; break-even .5503): R1 .539, R2 .554, R3 .548, R4 .538, R5 .551, R6 .557, R7 .576, R8 .572 [.543, .601], R9 .539, R10 .572 [.539, .607].

- Controls: the same flags dealt to random players of the same day and prop. Several rules beat that placebo (for example R7, R8, R10) but not the base ranking. Beating the placebo only says the flag orders its own slice better than a random slice of equal size; adoption needs uplift over base, which none has.
- Development/validation for R1-R7 showed the same: no interval above zero; R1 was already harmful on PrizePicks (-2.1 / -6.0).
- Sleeper and Fliff have legs only in 2026-27 and pay by price, so no break-even or ROI is stated for them.
- The intervals are per cell and not corrected for 50 cells. Flat hit rates are not slip ROI (correlation not modelled).

## Adopt / noise
**Adopt now:** nothing.

**Worth one paired test inside the baseline pipeline (not a version bump yet):** the `teammate` block (without-player rates, teammate-out interactions) for tov, pra, pts, blk. Expected size 0.2-0.3% MAE. Its effect on leg hit rate is not shown: the block added nothing to leg log loss.

**Noise or not transferring:** archetype-conditioned and volatility/shape rules, boom/bust after spike, garbage-time Unders, line-history and reaction features as leg filters, splits, quarter profile, opponent-type, profile-based dispersion, season-position features.

**Keep the store** for later questions; it is not wired into anything.

## Measured vs assumed
Measured: coverage, the leak audit sample, projection gains, leg log loss, rule hit rates and intervals.
Assumed: break-evens (PrizePicks/Betr .5503, Underdog .5346); the upstream tables (`x2_base2`, `x2_base2_cal`, `x2_avail_minutes`, `x2_legs`, signals universe) are themselves as-of and correctly graded; feed sides were playable.

## Not verified
- Whether upstream baseline and availability artifacts are leak free.
- Stats outside pts, reb, ast, fg3m, pra, stl, blk, tov; prop markets outside points, rebounds, assists, pra, threes in the line-history features.
- One hold-out season, partial (through 2026-12-22). Effects smaller than about 3 hit points per rule cannot be detected here.
- Goblin/demon and alternate lines were not tested.
