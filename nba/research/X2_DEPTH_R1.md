# X2 DEPTH R1: single-leg edge against daily rank depth (research only, NBA)

## PRE-REGISTRATION (committed after the dev/validation run 51654105624, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_depth.py`, table `nba_research.x2_depth_out`. Regular lines, one leg per player a day, official settlement
(`x2_settle_legs`; ties and voids dropped from ROI), flat break-even: PrizePicks / Betr .5503, Underdog .5358, Sleeper / Fliff 1 / multiplier.
Base ordering: availability-adjusted baseline probability (`p_adj`, research_x2_final), the one behind the known top-10/20 figures.
Development 2024-10 .. 2026-01-31, validation 2026-02-01 .. 06-30. The dev run loaded nothing later. Sleeper and Fliff have no history before 2026-10.

**Contamination.** Earlier studies (and I, reading them) have seen the 2026-27 results of the base ordering many times, and the full 2025-26
season. 2026-27 is not blind for base. It is blind for the depth curve beyond rank 20 and for most alternative orderings here.

Orderings tried (10): base, tie_pwin, ev_raw, ev_cal, interleave, gap_sd, mkt_avg, half_only, raw_base2, base_v2. ev_raw and ev_cal are the
same order as base wherever every regular leg has one price (PrizePicks, Betr, Underdog). 9 alternatives: a difference from base in 2026-27
counts only at two-sided p < .05 / 9 = .0056.

Rules, written after seeing dev and validation: (1) an alternative replaces base only if its ROI at N = 20 beats base by 1.0 point or more in
BOTH dev and validation. (2) N = the largest of 5, 10, 15, 20, 25, 30, 40, 50, 60 such that base cumulative ROI is above zero in both.

| App | Side | Ordering chosen | N a day | dev ROI at N | validation ROI at N |
|---|---|---|---|---|---|
| PrizePicks | LESS | base | 30 | +0.2 | +1.4 |
| Underdog | LESS | base | 30 | +1.5 | +0.2 |
| Betr | LESS | base | 25 | +3.0 | +1.5 |
| Sleeper, Fliff | LESS | base (no history) | 20, reference only | - | - |
| PrizePicks, Underdog | MORE | base | 0 (no depth passes) | - | - |
| Betr | MORE | base | 5 | +7.0 | +2.0 |

No alternative passed rule (1). Secondary, stated now: base_v2 (`x2_baseline_v2`) at N = 30 for PrizePicks and Underdog LESS (about 1 point above
base at N = 30 in dev and validation; v2's own design saw part of 2024-26). N is a point-estimate rule and lenient: on dev + validation the 95%
lower bound of cumulative ROI is above zero only up to N = 14 (Underdog), 7 (Betr), never for PrizePicks.

---

# RESULTS (one read of 2026-27, run 51657071156 on commit b9ab7b0f)

## Plain answer
| App | Legs a day with an edge (all seasons positive, point estimate) | Pre-registered N (cumulative ROI 24-25 / 25-26 / 26-27) | Games a day at that N (26-27) | Distinct players in season at that N (24-25 / 25-26 / 26-27*) | Where the edge ends |
|---|---|---|---|---|---|
| PrizePicks LESS | about 10 (+0.8 / +3.0 / +8.8) | 30: 0.0 / +0.9 / +3.0 | 6.8 | 392 / 419 / 317 | ranks 21-30 lost in all 3 seasons |
| Underdog LESS | about 10 (+2.0 / +4.9 / +5.1) | 30: +0.5 / +1.9 / +1.5 | 7.0 | 421 / 415 / 304 | ranks 11-20 about zero or below |
| Betr LESS | about 10 (- / +3.4 / +1.6), 2 seasons | 25: - / +2.1 / +1.0 | 6.7 | - / 366 / 260 | beyond 25-30 |
| Sleeper | 0 (top 20 -4.4) | reference 20 | 6.5 | - / - / 263 | negative at every depth |
| Fliff | 0 (top 20 -1.5) | reference 20 | 6.3 | - / - / 270 | negative at every depth |
| PrizePicks / Underdog MORE | 0 | 0 | - | - | - |
| Betr MORE | 5 (- / +3.9 / +6.9) | 5 | 3.0 | - / 218 / 119 | about 5-10 |

\* 2026-27 is a part season (60 days or fewer). Legs a day = players a day (one leg per player).

- **No app, ordering or N has a 95% lower bound above zero in every season.** The edge is small and consistent in sign, not proven season by season.
- The pre-registered N of 25-30 passes its own rule in 2026-27 (all point estimates above zero) but it is an average that the top 10 holds up.
  Legs 11-30 are roughly break-even: they add volume and dilute ROI from about +3 to about +1.
- **No alternative ordering extends the depth.**

## Slip size matters (the flat break-even is the 3-pick)
Per-leg break-even from the payout tables in `research_x2_pricing.py`, against hit rates of the top N (PrizePicks 30: 55.0 / 55.5 / 56.7;
Underdog 30: 53.8 / 54.6 / 54.4; Betr 25: - / 56.2 / 55.6).

| App, structure | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| PrizePicks Power | 57.7 | 55.0 | 56.2 | 54.9 | 54.7 |
| Underdog Standard | 53.5 | 53.6 | 53.7 | 54.9 | 55.3 |
| Betr Perfect, normal table | 57.7 | 55.0 | 56.2 | 54.9 | 55.3 |
| Betr Perfect, all-LESS table (unconfirmed whether applied) | 60.3 | 56.7 | 57.7 | 56.1 | 56.3 |

PrizePicks 2-pick and 4-pick Power are not covered by this depth. Underdog 5-6 picks are not covered at N = 30. If Betr applies the all-LESS table, its depth is not covered.

## Slip capacity per day (one leg per player per app; arithmetic only)
| Legs N per app | 2-pick | 3-pick | 4-pick | 5-pick | 6-pick |
|---|---|---|---|---|---|
| 10, leg used once / twice | 5 / 10 | 3 / 6 | 2 / 5 | 2 / 4 | 1 / 3 |
| 20 | 10 / 20 | 6 / 13 | 5 / 10 | 4 / 8 | 3 / 6 |
| 25 (Betr) | 12 / 25 | 8 / 16 | 6 / 12 | 5 / 10 | 4 / 8 |
| 30 (PrizePicks, Underdog) | 15 / 30 | 10 / 20 | 7 / 15 | 6 / 12 | 5 / 10 |

These are full-slate counts (2026-27). Small slates give fewer: the 2025-26 average at N = 30 is about 28 legs.
Three apps at the pre-registered N give 10 + 10 + 8 = 28 three-pick slips a day with each leg once (56 twice). At N = 10 each: 9 (18 twice).
The same players repeat across apps, so those slips are not independent.

## Depth bands, base ordering (ROI % [95%], hit % / tie %)
### PrizePicks LESS
| Ranks | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| 1-3 | -2.5 [-9.8,4.9] 53.7/4 | +5.5 [-1.9,13.3] 58.0/4 | +11.5 [-1.8,24.9] 61.4/6 |
| 4-5 | +5.0 [-3.6,13.8] 57.8/5 | +1.2 [-8.4,10.2] 55.7/4 | -0.7 [-18.3,17.3] 54.6/6 |
| 6-10 | +1.1 [-5.1,7.0] 55.6/4 | +2.1 [-3.3,7.7] 56.2/3 | +10.9 [0.1,21.6] 61.0/5 |
| 11-15 | 0.0 [-5.9,6.0] 55.1/4 | +2.3 [-3.4,7.9] 56.3/4 | -1.1 [-10.5,8.1] 54.4/7 |
| 16-20 | +0.4 [-4.9,5.8] 55.3/4 | -0.4 [-6.0,5.2] 54.8/3 | +3.4 [-7.1,13.2] 56.9/5 |
| 21-30 | -1.1 [-5.4,3.2] 54.4/3 | -1.4 [-5.5,2.4] 54.3/2 | -0.9 [-8.1,6.1] 54.6/4 |
| 31-40 | -2.2 [-6.9,2.6] 53.8/2 | -1.4 [-5.7,3.0] 54.2/3 | +8.5 [-0.2,16.7] 59.7/4 |
| 41-60 | -3.8 [-7.0,-0.4] 53.0/3 | +3.1 [0.0,6.2] 56.8/3 | +0.7 [-5.4,6.5] 55.4/3 |
| 61-100 | -5.4 [-8.4,-2.6] 52.1/2 | -3.0 [-5.4,-0.4] 53.4/2 | -0.8 [-5.6,4.3] 54.6/3 |

### Underdog LESS (ties under 1%)
| Ranks | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| 1-3 | -0.6 [-7.6,6.5] 53.3 | +7.0 [-0.7,14.9] 57.4 | -7.8 [-21.2,5.5] 49.4 |
| 4-5 | -1.0 [-10.1,7.9] 53.0 | +3.3 [-6.2,12.6] 55.3 | +3.5 [-13.5,20.6] 55.5 |
| 6-10 | +4.7 [-0.9,10.5] 56.1 | +4.2 [-1.7,9.8] 55.8 | +13.5 [3.1,23.9] 60.8 |
| 11-15 | -0.4 [-5.9,5.5] 53.4 | -0.4 [-6.1,5.3] 53.3 | -1.1 [-11.7,9.5] 53.0 |
| 16-20 | -2.3 [-8.5,4.2] 52.4 | -1.4 [-7.1,4.2] 52.8 | +3.0 [-9.5,15.5] 55.2 |
| 21-30 | +0.6 [-3.4,4.6] 53.9 | +1.6 [-2.4,5.7] 54.4 | -2.0 [-9.7,6.4] 52.5 |
| 31-40 | +0.9 [-3.7,5.3] 54.1 | -2.1 [-6.9,2.7] 52.4 | -4.2 [-12.0,3.6] 51.3 |
| 41-60 | -0.7 [-4.2,2.8] 53.2 | +0.3 [-3.2,3.9] 53.7 | -1.2 [-8.4,6.4] 53.0 |
| 61-100 | -1.8 [-4.5,0.8] 52.6 | -4.2 [-6.8,-1.5] 51.3 | -0.5 [-8.6,7.3] 53.3 |

### Betr
| Ranks | LESS 2025-26 | LESS 2026-27 | MORE 2025-26 | MORE 2026-27 |
|---|---|---|---|---|
| 1-3 | +1.0 [-7.0,9.0] | -0.9 [-14.4,12.5] | +4.8 [-2.9,12.0] | +7.3 [-7.3,22.4] |
| 4-5 | +10.7 [1.1,19.5] | +21.1 [3.0,38.1] | +2.5 [-6.2,11.5] | +6.3 [-10.1,23.1] |
| 6-10 | +1.9 [-4.3,8.1] | -4.8 [-14.6,5.1] | -6.2 [-11.8,-0.4] | +4.2 [-6.1,13.7] |
| 11-15 | -2.4 [-8.7,4.5] | -6.6 [-17.0,3.5] | -2.9 [-9.5,4.0] | -6.9 [-19.2,5.2] |
| 16-20 | +4.5 [-2.0,10.3] | +1.0 [-8.4,10.8] | -8.3 [-15.7,-1.2] | -4.5 [-15.6,7.3] |
| 21-30 | -0.9 [-5.9,4.1] | +6.4 [-1.5,14.2] | -8.3 [-12.8,-3.9] | -2.2 [-8.6,4.6] |
| 31-40 | +1.4 [-3.4,6.2] | -4.7 [-12.8,3.8] | -10.6 [-15.8,-5.4] | -10.8 [-19.3,-2.6] |
| 41-60 | -2.3 [-5.8,1.5] | +2.0 [-3.7,8.1] | -7.6 [-11.1,-4.1] | -13.2 [-18.8,-7.9] |
| 61-100 | -6.1 [-9.4,-2.7] | -1.1 [-7.6,5.3] | -7.2 [-10.5,-3.9] | -5.4 [-10.7,0.3] |

### Sleeper and Fliff (2026-27 only)
| Ranks | Sleeper LESS | Sleeper MORE | Fliff LESS | Fliff MORE |
|---|---|---|---|---|
| 1-3 | -1.7 [-12.0,9.0] | -7.2 [-17.4,3.2] | -1.4 [-10.6,8.4] | -12.8 [-25.1,-0.6] |
| 4-5 | -5.4 [-18.1,6.7] | -6.5 [-20.5,7.2] | -9.1 [-22.6,4.2] | -5.7 [-20.3,8.3] |
| 6-10 | -1.9 [-11.1,7.2] | -6.0 [-14.6,2.9] | -2.3 [-11.5,6.1] | -3.3 [-12.9,5.3] |
| 11-15 | -10.2 [-18.9,-1.5] | -9.2 [-18.0,-0.9] | +11.6 [1.9,20.2] | -3.5 [-10.9,3.6] |
| 16-20 | -2.5 [-10.4,4.8] | -1.7 [-8.6,5.0] | -10.8 [-21.1,-1.2] | -11.4 [-20.1,-3.3] |
| 21-30 | -1.7 [-7.6,3.9] | -10.4 [-15.7,-5.3] | -5.3 [-10.7,0.4] | -9.1 [-15.1,-3.4] |
| 31-40 | -7.9 [-13.8,-2.4] | -10.1 [-17.3,-2.7] | +0.4 [-6.1,7.1] | -5.6 [-13.1,1.9] |
| 41-60 | -2.4 [-6.5,1.9] | -10.1 [-14.4,-5.6] | -3.5 [-8.4,1.2] | -14.1 [-19.2,-9.0] |
| 61-100 | -3.7 [-7.6,0.0] | -5.6 [-9.2,-2.0] | -5.2 [-10.3,0.1] | -3.2 [-7.9,1.6] |

### PrizePicks and Underdog MORE (ROI %, ranks 1-3 / 4-5 / 6-10 / 11-15 / 16-20 / 21-30)
- PrizePicks 2024-25: -6.4 / -6.3 / -2.3 / -7.1 / +2.2 / -6.6. 2025-26: +9.3 / +5.3 / +0.9 / -2.9 / -4.5 / -5.2. 2026-27: +2.2 / +25.1 / -2.4 / +2.5 / -8.5 / +1.4.
- Underdog 2024-25: -12.6 / -6.2 / -5.4 / -6.0 / -5.6 / -4.0. 2025-26: +0.4 / -4.8 / -6.4 / -6.6 / -11.2 / -8.8. 2026-27: -5.5 / +0.4 / -3.7 / -1.4 / -8.8 / -4.3.

## Orderings
ROI difference from base in 2026-27, points, at N = 20 / N = 30 (two-sided p). Nothing reaches p < .0056.

| Ordering | PrizePicks | Underdog | Betr | Sleeper | Fliff |
|---|---|---|---|---|---|
| tie_pwin | -3.2 (.045) / +1.2 (.43) | same as base | +3.4 (.044) / +0.2 (.89) | same | same |
| ev_raw / ev_cal (ev_cal shown) | same | same | same | -4.1 (.35) / -7.1 (.03) | -4.0 (.40) / -4.5 (.23) |
| interleave | -0.4 / -0.1 | -5.9 (.015) / -4.1 (.04) | -0.2 / -3.2 | +0.3 / -1.2 | -0.8 / +2.0 |
| gap_sd | -3.9 (.03) / -0.7 | -0.6 / +0.8 | +0.8 / -1.0 | -2.0 / -0.7 | -1.3 / +1.6 |
| mkt_avg | -2.5 / -2.5 | -2.4 / -1.0 | -1.1 / -4.1 | +0.8 / -0.9 | +1.0 / +1.3 |
| half_only | -4.4 (.017) / -0.1 | same | +1.6 / +0.1 | same | same |
| raw_base2 | -2.8 / -0.6 | +0.2 / -1.6 | +1.6 / -1.7 | +0.8 / -0.9 | -0.7 / -0.5 |
| base_v2 | -2.2 / +0.2 (.94) | -1.9 / -3.0 (.08) | -0.1 / -2.8 | +1.7 / +0.7 | +0.2 / +1.5 |

The secondary base_v2 at N = 30 did not hold: PrizePicks +3.2 (base +3.0), Underdog -1.6 (base +1.5).

Largest N (1-100) with cumulative ROI 95% lower bound above zero (0 = none; not always contiguous), 24-25 / 25-26 / 26-27:

| Ordering (LESS) | PrizePicks | Underdog | Betr (25-26 / 26-27) |
|---|---|---|---|
| base | 0 / 0 / 91 | 0 / 28 / 0 | 7 / 0 |
| tie_pwin | 0 / 0 / 41 | 0 / 28 / 0 | 0 / 0 |
| ev_raw, ev_cal | 0 / 0 / 91 | 0 / 28 / 0 | 7 / 0 |
| interleave | 0 / 8 / 19 | 18 / 11 / 0 | 11 / 0 |
| gap_sd | 0 / 0 / 1 | 0 / 11 / 0 | 0 / 0 |
| mkt_avg | 0 / 0 / 5 | 0 / 20 / 0 | 5 / 0 |
| half_only | 0 / 0 / 39 | 0 / 28 / 0 | 0 / 0 |
| raw_base2 | 0 / 27 / 2 | 0 / 28 / 0 | 10 / 0 |
| base_v2 | 0 / 47 / 49 | 29 / 38 / 0 | 0 / 0 |

Sleeper and Fliff: none above N = 1 under any ordering. MORE: none for Betr base in either season.

## By probability threshold and pool percentile (LESS)
- Calibrated P >= .53: PrizePicks 19 / 72 / 92 legs a day, ROI +0.2 / +0.1 / +1.6. Underdog 19 / 35 / 30, +0.6 / -0.1 / +3.2. Betr - / 43 / 66, +1.0 / -0.1.
  The count a threshold selects swings several-fold between seasons, so rank is the steadier selector.
- Pool percentile: the bottom half of the pool is negative in every app and season (-2.1 to -6.3). No finer cut is stable.

## Splits (exploratory: many comparisons, no correction, do not act without a forward test)
ROI % inside the overall top 20, LESS, 24-25 / 25-26 / 26-27.

| Split | PrizePicks | Underdog | Betr (25-26 / 26-27) |
|---|---|---|---|
| half line | -1.8 / +2.1 / +5.1 | +0.6 / +2.1 / +3.0 | +1.9 / -1.4 |
| whole line | +4.2 / +1.6 / +4.7 | -6.7 (n100) / - / - | +4.2 / +1.5 |
| priced | -2.3 / +1.5 / -0.7 | -0.4 / +0.7 / -1.5 | +1.7 / -5.5 |
| unpriced | +4.2 / +2.8 / +6.9 | +7.8 / +14.6 / +6.1 | +4.2 / +1.4 |
| 32+ minutes | -2.8 / +7.3 / +13.4 | +1.5 / +5.9 / +11.4 | +12.1 / +14.1 |
| steals/blocks/stocks | +4.5 / +16.2 / +11.4 (n31-172) | +22.6 / +10.6 / +34.8 (n18-108) | +17.0 / n3 |
| points | -0.9 / -0.6 / +1.9 | +0.6 / -1.3 / +1.3 | +1.4 / -0.7 |
| combos | -0.7 / -0.9 / -0.5 | -0.7 / +0.9 / -2.3 | -0.9 / -15.2 |

Unpriced legs did better than priced in every app and season, but re-ranking inside unpriced legs only does not reliably deepen the edge
(top 20: PrizePicks -0.7 / -0.7 / +4.1, Underdog +1.0 / +0.3 / +0.4). Slate size shows no stable pattern. Half-point and whole-number legs do not differ consistently.
All splits, all bands, the smoothed curve (`section='smooth'`) and raw-probability thresholds (`prob_raw`) are in the table.

## Measured, assumed, not verified
- Measured: hit, tie, ROI and day-clustered bootstrap intervals (2,000 draws) on stored legs with official settlement.
- Assumed: ROI is flat per leg at the break-even above. A tie is dropped; inside a slip it usually shrinks the slip to a worse size.
  Underdog 2024-26 regular multipliers are placeholders (1.0). Slip capacity is floor arithmetic.
- Not verified: no slip simulation; no same-team, same-game or correlation rules; payout tables not re-read in the apps; settlement not matched to
  real entries; tie_pwin uses the unadjusted base2 mean for push probability; N was picked among 9 depths with no correction;
  X2_GATES_R1 and X2_BADDAYS_R1 were not read. Underdog top 15 here is ranked by baseline probability and is not the selection called
  "UD LESS top15" in X2_SETTLE_R1 (ranked by final score over all line types).

## Files and sizes
`nba/research_x2_depth.py` (about 20 KB; env STAGE=dev|final), this document, and `nba_research.x2_depth_out` (94,322 rows, 37 MB; stage dev 45,419, final 48,903).
