# X2 DIST R1: which outcome distribution per stat (research only, 2026-12-24)

## Verdict
- On box scores the current full-game distribution (NB or gamma + calibration map) is already close to the best tested. Slope 1.01, no family beats it by a
  practical amount, several are clearly worse. **Keep it for all 24 full-game stats and dunks.**
- The low calibration slope against posted lines is **not** a distribution-shape problem: the same probabilities have slope about 1.0 on box-score outcomes, and
  no family moves the line slope materially. Inference (not tested directly): the cause is the mean where it disagrees with the line.
- First-quarter and first-half props have one small gain: power-law variance instead of the 6-bin constant. Log loss is better in all three periods for pts,
  reb, ast and pra (fg3m: flat or slightly worse on development); CRPS is mixed (-0.23% to +0.11%). Using it for every Q1 / H1 stat is a choice made after
  seeing 2026-27, not the pre-registered one.
- Top-10 / top-20 Under ranking: **no dependable gain.**

Script `nba/research_x2_dist.py` (workflow `nba-research-run.yml`). Runs: `STAGE=dev` 51643580932, `STAGE=final` after the pre-registration commit.
Dev/validation box numbers are identical in both runs (0 differences).

## PRE-REGISTRATION (committed after the dev/validation run, BEFORE the 2026-27 read)
The dev run loaded no game after 2026-06-30. Cut-off: pooled parameters for month M use games before the first day of M; player multipliers use games before
the slate date. Development 2024-11-01..2026-01-31, validation 2026-02-01..06-30. Choice = lowest box-score CRPS on development, per stat
(`nba_research.x2_dist_choice`).

| choice | stats |
|---|---|
| base (current: NB or gamma + map) | pts, fgm, fta, ftm, pf, pra, pr, pa, ra, fantasy, pts_q1, ast_q1, fg3m_q1, fg3m_h1 |
| base_raw (current without the map) | reb, ast, fg3m, fg3a, dreb, stocks |
| mix (minutes mixture) | stl, blk, dunks |
| mix_gap (mixture split by strength gap) | tov, oreb |
| blend (half current, half calibrated mixture) | fga, fg2a, fg2m, reb_q1, reb_h1, ast_h1 |
| nbcal (NB with power-law variance + map) | pra_q1, pra_h1 |
| zinb (zero-inflated NB) | pts_h1 |

Stated in advance: (1) primary comparison `chosen` against `base`; secondary `mix`, `mixcal`, `blend`. (2) Expected: full-game differences under 0.1% of CRPS;
small gain on Q1 / H1; no change in line calibration slope; no dependable ranking change. (3) A ranking gain counts only if its day-clustered 95% interval
excludes zero in 2026-27 for the same app and list size as before; about 80 cells are read per period.

## Method
- Input: `x2_baseline_v2_rows` layer D (formula v2.0): mean, phi, exp_min, min_sd. 66,799 played player-games. No market number enters any model.
- Scored on players who played (apps void a DNP), so every distribution is "given he plays". DNP probability is not modelled.
- Scores: CRPS (ranked probability score on integers), log loss and calibration slope at five half-point lines from -1.2 to +1.2 sd around the mean, PIT in ten
  bins. Intervals cluster by day.
- Lines: `x2_legs`, line_type regular, PrizePicks, Underdog, Sleeper, Betr, Fliff, 34 props. Over probability is conditional on no push.

## Families on box scores (average over stats, CRPS % against current; lower is better)
| family | dev | validation | 2026-27 |
|---|---|---|---|
| blend | -0.008 | -0.022 | -0.014 |
| current (base) | 0 | 0 | 0 |
| minutes mixture + map | +0.08 | +0.01 | +0.03 |
| NB power variance + map | +0.10 | +0.01 | +0.05 |
| current without map | +0.11 | +0.15 | +0.11 |
| zero-inflated NB | +0.10 | +0.12 | +0.12 |
| NB power variance, player-level dispersion | +0.17 | +0.19 | +0.17 |
| NB power variance, pooled | +0.17 | +0.20 | +0.19 |
| minutes mixture | +0.21 | +0.24 | +0.22 |
| empirical residual by position x size | +0.44 | +0.15 | +0.21 |
| NB, one phi per stat | +0.25 | +0.27 | +0.27 |
| gamma | +0.40 | +0.43 | +0.41 |
| skew-normal | +0.49 | +0.45 | +0.56 |
| NB with constant r | +0.86 | +0.80 | +0.89 |
| normal | +1.71 | +1.56 | +1.90 |
| Poisson (slope 0.80) | +2.15 | +2.11 | +2.21 |

Combos only (8 stats incl. PRA period): correlated parts +0.22 / +0.25 / +0.18, player-level correlation the same, shared-minutes joint +0.34 / +0.38 / +0.32,
**independent parts +0.66 / +0.66 / +0.63 with slope 0.85**. Fitting the combo directly (current) is best.

- Player-level dispersion: no gain over pooled (under 0.02%).
- Zero inflation: helps a plain NB a little, does not beat the current distribution.
- Minutes mixture: tiny development gains on blk, stl, dunks did not repeat in 2026-27 (+0.02%, +0.01%, +0.01%).
- Blowout split by team strength gap: minutes CRPS 3.169 with it, 3.167 without (2026-27). Not needed.

## Current against chosen, per prop group (box scores)
| group | slope dev / val / 26-27, current | chosen | CRPS % chosen (26-27) | PIT deviation current 26-27 |
|---|---|---|---|---|
| points | 0.985 / 0.982 / 0.988 | same | 0.000 | 0.046 |
| combos | 1.005 / 0.996 / 1.007 | same | 0.000 | 0.033 |
| fantasy | 0.998 / 0.993 / 1.011 | same | 0.000 | 0.041 |
| reb, ast | 1.003 / 0.990 / 0.999 | 1.003 / 0.991 / 1.002 | -0.002 | 0.028 |
| threes | 1.015 / 1.001 / 1.020 | 1.019 / 1.005 / 1.028 | +0.005 | 0.029 |
| stl, blk, stocks | 0.998 / 0.998 / 1.013 | 0.994 / 0.995 / 1.014 | +0.015 | 0.024 |
| oreb, dreb | 0.997 / 0.999 / 0.992 | 0.996 / 0.996 / 0.990 | -0.016 | 0.030 |
| tov, pf | 0.999 / 0.991 / 0.996 | 1.005 / 0.997 / 1.004 | +0.005 | 0.029 |
| shot volume | 1.002 / 0.998 / 0.999 | 0.999 / 0.996 / 0.999 | +0.010 | 0.036 |
| Q1 / H1 | 1.044 / 1.058 / 1.035 | 1.032 / 1.049 / 1.027 | -0.052 | 0.042 |

Reliability by decile, pooled: mean absolute gap current 0.006 / 0.008 / 0.011; calibrated mixture 0.007 / 0.008 / 0.011.

## Against posted regular lines
Calibration slope (1.0 = honest), current then chosen:
| group | dev | validation | 2026-27 |
|---|---|---|---|
| points | .114 / .114 | .138 / .138 | .188 / .188 |
| combos | .088 / .088 | .096 / .096 | .138 / .138 |
| reb, ast | .262 / .274 | .168 / .174 | .489 / .491 |
| threes | .480 / .466 | .495 / .512 | .565 / .570 |
| stl, blk, stocks | .600 / .594 | .599 / .611 | 1.103 / 1.105 |
| tov, pf | .362 / .368 | .458 / .444 | .737 / .739 |
| fantasy | - | - | .177 / .177 |
| oreb, dreb | - | - | .782 / .772 |
| shot volume | - | - | .282 / .283 |
| Q1 / H1 | - | - | .463 / .464 |

| app, season | legs | slope current / chosen | AUC current | log loss current | chosen minus current |
|---|---|---|---|---|---|
| PrizePicks 24-25 | 78,966 | .119 / .121 | .513 | .7052 | -0.00010 |
| PrizePicks 25-26 | 101,927 | .160 / .161 | .517 | .7040 | -0.00002 |
| PrizePicks 26-27 | 61,433 | .252 / .253 | .530 | .7010 | -0.00007 |
| Underdog 24-25 | 59,364 | .107 / .107 | .512 | .7058 | -0.00003 |
| Underdog 25-26 | 49,004 | .117 / .118 | .514 | .7059 | -0.00002 |
| Underdog 26-27 | 9,980 | .226 / .227 | .526 | .7014 | 0.00000 |
| Betr 25-26 | 65,866 | .206 / .206 | .521 | .7002 | -0.00002 |
| Betr 26-27 | 48,587 | .348 / .349 | .536 | .6952 | -0.00003 |
| Sleeper 26-27 | 56,623 | .482 / .481 | .555 | .6930 | +0.00003 |
| Fliff 26-27 | 41,895 | .580 / .579 | .558 | .6898 | +0.00005 |

The uncalibrated minutes mixture is a little better than current on lines in every app and period (-0.0001 to -0.0006 log loss) although it is worse on box
scores. Too small to matter.

## Top Under legs per app-day (one per player), hit % of current and change with its 95% interval
| app, season | top | current | chosen change | mix change (secondary) |
|---|---|---|---|---|
| PrizePicks 24-25 | 10 | 55.5 | +0.35 [-0.25, 0.97] | +0.51 [-0.75, 1.71] |
| PrizePicks 24-25 | 20 | 55.0 | +0.38 [-0.03, 0.76] | -0.09 [-0.85, 0.68] |
| PrizePicks 25-26 | 10 | 56.8 | +0.42 [-0.12, 1.02] | +1.31 [0.22, 2.52] |
| PrizePicks 25-26 | 20 | 56.3 | +0.41 [0.01, 0.82] | +0.59 [-0.12, 1.37] |
| PrizePicks 26-27 | 10 | 58.3 | +0.83 [-0.54, 2.34] | +2.84 [0.54, 5.36] |
| PrizePicks 26-27 | 20 | 57.5 | +0.55 [-0.27, 1.30] | +1.40 [-0.17, 3.00] |
| Underdog 24-25 | 10 | 54.6 | +0.15 [-0.39, 0.69] | +1.18 [0.15, 2.27] |
| Underdog 24-25 | 20 | 54.7 | +0.10 [-0.28, 0.51] | +0.08 [-0.61, 0.77] |
| Underdog 25-26 | 10 | 57.2 | -0.19 [-0.66, 0.24] | -0.09 [-1.04, 0.81] |
| Underdog 25-26 | 20 | 55.7 | 0.00 [-0.29, 0.29] | -0.20 [-0.86, 0.51] |
| Underdog 26-27 | 10 | 55.3 | +0.23 [-0.74, 1.27] | -0.29 [-2.38, 1.99] |
| Underdog 26-27 | 20 | 55.5 | +0.29 [-0.06, 0.69] | -0.53 [-1.88, 0.85] |
| Betr 25-26 | 10 | 57.7 | -0.35 [-0.84, 0.13] | -0.58 [-1.62, 0.54] |
| Betr 25-26 | 20 | 56.5 | -0.09 [-0.43, 0.22] | -0.22 [-1.01, 0.55] |
| Betr 26-27 | 10 | 57.1 | +0.55 [-0.79, 1.88] | +1.05 [-1.50, 3.65] |
| Betr 26-27 | 20 | 56.0 | +0.53 [-0.65, 1.75] | +0.50 [-1.53, 2.39] |
| Sleeper 26-27 | 10 | 65.2 | -0.99 [-1.97, 0.00] | -1.25 [-3.06, 0.66] |
| Sleeper 26-27 | 20 | 63.4 | 0.00 [-0.66, 0.66] | -0.71 [-2.10, 0.65] |
| Fliff 26-27 | 10 | 65.5 | +0.18 [-0.91, 1.27] | 0.00 [-1.46, 1.64] |
| Fliff 26-27 | 20 | 65.9 | -0.18 [-1.09, 0.64] | -0.09 [-1.36, 1.09] |

Hit rates are not adjusted for leg payouts. 2024-25 and 2025-26 include the months used to choose. PrizePicks `mix` top 10 is positive in all three seasons
(+0.5, +1.3, +2.8): a lead worth forward-testing, not a result, since it was secondary, one of many cells, and other apps do not agree.

## Recommendation (for x2_bv2_core.py; nothing was changed there)
| stats | rule | minutes mixture |
|---|---|---|
| all full-game stats incl. combos, fantasy, dunks | keep the current NB / gamma + per-row phi + map | no |
| Q1 and H1 (pts, reb, ast, fg3m, pra) | phi = max(1.02, a*mu^(b-1)), then the map core already fits | no |
| combos | keep the direct fit on the combo's own errors; never convolve independent parts | no |

| period prop | a | b | period prop | a | b |
|---|---|---|---|---|---|
| pts_q1 | 2.739 | 0.933 | pts_h1 | 3.394 | 0.866 |
| reb_q1 | 1.151 | 1.019 | reb_h1 | 1.323 | 0.909 |
| ast_q1 | 1.081 | 1.084 | ast_h1 | 1.104 | 1.061 |
| fg3m_q1 | 1.572 | 1.400 | fg3m_h1 | 1.195 | 1.215 |
| pra_q1 | 2.885 | 0.847 | pra_h1 | 4.679 | 0.718 |

(variance = a*mu^b, fitted before 2026-12-01; all months are in `x2_dist_params`, run `final`, family `nbpow`.)

Correlation of parts' residuals (for any future joint pricing, not needed for single legs), by expected minutes under 18 / 18-28 / over 28:
| pair | under 18 | 18-28 | over 28 |
|---|---|---|---|
| pts-reb | .45 | .30 | .21 |
| pts-ast | .32 | .19 | .12 |
| reb-ast | .35 | .22 | .17 |
| stl-blk | .09 | .04 | .03 |

Given the realised minutes these fall to about 0 (pts-reb .06, pts-ast -.01, reb-ast .07): minutes create almost all of the within-player correlation.
Full fantasy matrices: `x2_dist_params`, run `final`, families `corr` and `corr_given_minutes`.

## Measured, assumed, not verified
- Measured: everything in the tables above.
- Assumed: DNP legs are void; regular legs in `x2_legs` are playable as stored; 2024-25 and 2025-26 baseline rows are as-of as documented.
- Not verified / not done: baseline v2.0 is not certified (position defect for some 2026-27 roster-only players); its own model choices saw part of 2024-25 and
  2025-26; layer C not run; Q2-Q4, H2, double/triple double and quarters-with-N not studied; no copula or Monte Carlo joint model (correlation entered through
  the variance or shared minutes nodes); no ROI or slip simulation; about 4% of leg rows had no played baseline row and are excluded; the SQL price function was
  not cross-checked against the Python pricing.

## Storage
| table | content | size |
|---|---|---|
| nba_research.x2_dist_eval | every result table as JSON (run dev / final; section box, reliability, lines, rank, minutes, choice, meta) | 4.0 MB |
| nba_research.x2_dist_params | monthly parameters per stat and family; run `recommend` = one row per stat | 1.4 MB |
| nba_research.x2_dist_choice | pre-registered choice | 32 kB |
