# X2 THINLINE R1: thin / period projection against baseline v2 on posted lines (research only)

Script `nba/research_x2_thinline.py`, workflow `nba-research-run.yml`, output `nba_research.x2_thinline_out`.

## PRE-REGISTRATION (committed after the STAGE=dev run, before the STAGE=test run)

Rankers on identical leg pools: `v2` = x2_baseline_v2 day layer; `thin` = x2_thin_proj with its calibration; `avg` = mean of the two
(`v2core` = v2 without injury report is a diagnostic only). Ranking score = probability / leg break-even (same order as probability where the
break-even is constant). One leg per player per day, top N per app-day, voids stay in the ranking and are excluded from ROI, pushes void.
Development: A_dev = 2024-25 + 2025-26 to 2026-01-31; B_dev = 2026-10-20..11-30. Read now: A_val = 2026-02-01..06-30 (full-game threes) and
B_test = 2026-12-01.. (everything that exists only in 2026-27).

**December 2026 and Feb-Jun 2026 are not unseen.** Other studies (X2_PERIOD, X2_NEWMKT, X2_UNDER, X2_VERIFY) have read them for other rankers,
and X2_THIN_R1's appendix printed aggregate posted-line calibration of the thin projection over whole seasons. The thin per-stat method was also
chosen on 2024-25 + 2025-26 box outcomes.

Selections (11, all half-point lines). Chosen from development: the thin or average ranker was ahead of v2 there, or it is the main pooled cell of
an app. Development figures are flat ROI % and the gap to v2 in points; they are selection-biased and mostly not significant.

| id | read | app | group | side | ranker | top | dev ROI | dev vs v2 |
|---|---|---|---|---|---|---|---|---|
| S1 | B_test | underdog | improved_all | Under | thin | 5 | +4.2 | +6.7 |
| S2 | B_test | prizepicks | threes_attempted | Under | thin | 5 | +3.4 | +2.4 |
| S3 | B_test | betr | threes_attempted | Over | thin | 5 | +5.1 | +10.3 |
| S4 | B_test | betr | points_h1 | Over | avg | 10 | +5.9 | +5.6 |
| S5 | B_test | betr | improved_all | Over | avg | 10 | +2.8 | +6.1 |
| S6 | B_test | underdog | period_adopted | Under | thin | 5 | +2.8 | +0.7 |
| S7 | B_test | prizepicks | improved_all | Under | avg | 5 | +0.1 | +4.1 |
| S8 | B_test | fliff | improved_all | Under | thin | 10 | -6.2 | +9.1 |
| S9 | B_test | prizepicks | improved_all | Over | thin | 5 | -1.3 | +4.6 |
| S10 | A_val | prizepicks | threes_made | Under | thin | 5 | -1.4 | +0.3 |
| S11 | A_val | underdog | threes_made | Under | avg | 10 | -1.2 | +0.3 |

A selection SURVIVES only if, after Holm over the 11: flat ROI > 0 (one-sided, day bootstrap). "Thin beats v2" additionally needs the paired
day-bootstrap gap to v2 > 0 after Holm over the 11.

```json PREREG
[
 {"id":"S1","period":"B_test","app":"underdog","group":"improved_all","side":"U","lines":"half","ranker":"thin","n":5},
 {"id":"S2","period":"B_test","app":"prizepicks","group":"threes_attempted","side":"U","lines":"half","ranker":"thin","n":5},
 {"id":"S3","period":"B_test","app":"betr","group":"threes_attempted","side":"O","lines":"half","ranker":"thin","n":5},
 {"id":"S4","period":"B_test","app":"betr","group":"points_h1","side":"O","lines":"half","ranker":"avg","n":10},
 {"id":"S5","period":"B_test","app":"betr","group":"improved_all","side":"O","lines":"half","ranker":"avg","n":10},
 {"id":"S6","period":"B_test","app":"underdog","group":"period_adopted","side":"U","lines":"half","ranker":"thin","n":5},
 {"id":"S7","period":"B_test","app":"prizepicks","group":"improved_all","side":"U","lines":"half","ranker":"avg","n":5},
 {"id":"S8","period":"B_test","app":"fliff","group":"improved_all","side":"U","lines":"half","ranker":"thin","n":10},
 {"id":"S9","period":"B_test","app":"prizepicks","group":"improved_all","side":"O","lines":"half","ranker":"thin","n":5},
 {"id":"S10","period":"A_val","app":"prizepicks","group":"threes_made","side":"U","lines":"half","ranker":"thin","n":5},
 {"id":"S11","period":"A_val","app":"underdog","group":"threes_made","side":"U","lines":"half","ranker":"avg","n":10}
]
```

## RESULTS (STAGE=test)

### Answer

- **No, the thin projection does not beat baseline v2 on posted lines.** Log loss: 0 of 236 test cells (8+ days, fliff_sb left out, cells overlap) have a
  thin-minus-v2 interval that excludes zero, and thin is lower in only 59. AUC: thin is higher with an interval above zero only on Underdog A_val steals
  (.556 vs .526 Over, .584 vs .548 Under, about 105 legs) and lower on PrizePicks B_test steals (.533 vs .574).
- **Pre-registered: 0 of 11 selections survive Holm** on ROI (smallest corrected p 0.131, S11) and 0 of 11 beat v2 after Holm (smallest 0.66, S4, the average ranker).
- Half-point lines: five selections have a positive point estimate (S1, S6, S8, S10, S11). None survives correction.
- **No rule is proposed for the forward tracker.**

### Pre-registered selections, by app (all half-point, so tie rate 0)

ROI = flat ROI % at the per-leg break-even, 95% day-bootstrap interval. rand = gap to random legs of the same app-days.

| app | id | selection | read | legs/day | distinct players (days) | hit % | ROI [95%] | vs v2 [95%] | vs rand | Holm ROI p | Holm vs v2 p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Betr | S3 | threes_attempted Over, thin, top5 | B_test | 4.7 | 71 (20) | 51.1 | -7.2 [-25.8, 11.4] | -0.0 [-18.4, 21.2] | -3.5 | 1.00 | 1.00 |
| Betr | S4 | points_h1 Over, avg, top10 | B_test | 9.7 | 83 (20) | 54.5 | -1.1 [-13.4, 11.6] | +5.2 [-1.1, 12.9] | +10.7 | 1.00 | 0.66 |
| Betr | S5 | improved_all Over, avg, top10 | B_test | 9.9 | 104 (20) | 48.7 | -11.5 [-24.9, 2.0] | -2.8 [-9.2, 2.9] | +3.8 | 1.00 | 1.00 |
| Fliff | S8 | improved_all Under, thin, top10 | B_test | 10.0 | 115 (20) | 55.2 | +1.9 [-9.7, 15.1] | -4.6 [-12.6, 3.4] | +9.8 | 1.00 | 1.00 |
| PrizePicks | S2 | threes_attempted Under, thin, top5 | B_test | 4.8 | 79 (20) | 48.9 | -11.1 [-32.6, 9.4] | +3.8 [-10.8, 18.8] | +2.2 | 1.00 | 1.00 |
| PrizePicks | S7 | improved_all Under, avg, top5 | B_test | 5.0 | 76 (20) | 53.0 | -3.7 [-21.9, 12.7] | +1.7 [-10.4, 14.5] | +3.2 | 1.00 | 1.00 |
| PrizePicks | S9 | improved_all Over, thin, top5 | B_test | 5.0 | 81 (20) | 48.0 | -12.9 [-39.4, 13.8] | +10.3 [-5.7, 26.5] | -1.8 | 1.00 | 1.00 |
| PrizePicks | S10 | threes_made Under, thin, top5 | A_val | 4.1 | 174 (109) | 58.6 | +6.5 [-2.3, 15.4] | +1.8 [-2.8, 6.3] | +4.5 | 0.70 | 1.00 |
| Underdog | S1 | improved_all Under, thin, top5 | B_test | 5.0 | 70 (20) | 60.8 | +11.3 [-4.0, 27.5] | +7.9 [-11.1, 26.6] | +21.6 | 0.70 | 1.00 |
| Underdog | S6 | period_adopted Under, thin, top5 | B_test | 5.0 | 60 (20) | 60.8 | +10.2 [-2.9, 25.0] | +3.1 [-10.9, 17.2] | +15.3 | 0.70 | 1.00 |
| Underdog | S11 | threes_made Under, avg, top10 | A_val | 5.9 | 209 (105) | 58.2 | +8.6 [+1.1, 16.2] | +0.4 [-1.1, 2.0] | +2.4 | 0.13 | 1.00 |

S11's raw interval is above zero, but v2 gives +8.2 on the same pool and random legs +6.3: it is the Underdog threes Under pool, not the ranker.
S1 and S6 are unpriced 85-100% of the time, so no sportsbook price supports them.

### Pooled improved props, top 10, half-point lines: ROI %, thin vs v2 (gap [95%])

| app | side | A_val (threes only) thin / v2 | gap | B_test thin / v2 | gap |
|---|---|---|---|---|---|
| Betr | Over | -16.8 / -16.4 | -0.4 [-3.2, 2.5] | -11.5 / -8.7 | -2.8 [-11.4, 5.9] |
| Betr | Under | +2.4 / +1.8 | +0.6 [-2.8, 3.8] | -7.7 / -4.3 | -3.4 [-15.0, 7.2] |
| Fliff | Over | - | - | -13.7 / -10.4 | -3.3 [-15.3, 8.5] |
| Fliff | Under | - | - | +1.9 / +6.5 | -4.6 [-12.5, 3.5] |
| PrizePicks | Over | -16.3 / -17.2 | +0.9 [-1.6, 3.4] | -16.1 / -17.2 | +1.1 [-8.2, 9.5] |
| PrizePicks | Under | +5.8 / +4.0 | +1.8 [-0.3, 4.2] | -15.1 / -6.8 | -8.3 [-15.6, -0.9] |
| Sleeper | Over | - | - | -14.9 / -10.5 | -4.4 [-15.9, 5.9] |
| Sleeper | Under | - | - | +2.2 / +2.2 | 0.0 [-11.3, 10.4] |
| Underdog | Over | -18.1 / -18.6 | +0.5 [-1.5, 2.2] | -10.9 / -9.5 | -1.4 [-16.4, 15.4] |
| Underdog | Under | +9.0 / +8.2 | +0.8 [-1.7, 3.3] | +3.5 / +10.8 | -7.3 [-16.1, 1.5] |

Calibration slope and AUC, Under, all lines, thin vs v2 (B_test): Underdog improved_all AUC .599/.599, slope .78/.79; Sleeper .594/.593, .74/.74;
Fliff .594/.593, .70/.74; Betr .523/.531, .26/.35; PrizePicks .503/.503, .16/.13. Full cells (both sides, AUC, log loss, slope, intervals) are in section `metrics`.

### Whole vs half

| period, ranker thin | cells (50+ graded) | mean ROI % | tie rate % | beats v2 / worse (raw intervals) |
|---|---|---|---|---|
| A_val half | 120 | -5.4 | 0 | 1 / 3 |
| A_val whole | 48 | -8.5 | 20.8 | 0 / 0 |
| B_test half | 397 | -6.9 | 0 | 4 / 19 |
| B_test whole | 72 | -2.5 | 14.5 | 2 / 0 |

On whole lines B_test pooled top10: Betr thin Over +5.1 / Under +7.5 (v2 -1.6 / +3.0), PrizePicks Over +2.4 / Under -7.8 (v2 +1.6 / -5.8); every gap interval includes zero.
Cells overlap heavily (nested N, nested groups); they are a description, not independent tests.

### Post-hoc only (not evidence)

- Underdog period_adopted Under, thin, top10, half: B_test +11.2 [3.3, 19.2], 10 legs/day, 94 players, vs v2 +3.7 [-4.7, 11.6]; B_dev was 0.0. Picked after the read.
- Fliff steals Under, thin, top5: B_test +21.9 [3.7, 40.2], B_dev +5.6, vs v2 +0.2. Steals is not an improved prop.
- Underdog points_q1 Under, avg, top10: B_test +11.3 [-1.2, 22.4], vs v2 +8.6 [2.9, 15.5]; B_dev +0.4 and -1.0 vs v2. points_q1 was not adopted by thin.
- Only 2 of 397 B_test half-point thin cells have an ROI interval above zero.

### Coverage: legs per day, priced % (p_mkt), from section `coverage`

Full-game threes, steals, blocks before 2026-27 (A_dev shown as 2024-25, 2025-26; "-" = none):

| app | prop | A_dev legs/day Over | A_val Over / Under |
|---|---|---|---|
| Betr | threes_made | -, 18.3 | 13.1 / 10.7 |
| Betr | steals | -, 23.0 | 14.0 / 10.7 |
| Betr | blocks | -, 15.4 | 9.7 / 5.9 |
| PrizePicks | threes_made | 10.2, 14.0 | 8.9 / 8.9 |
| PrizePicks | steals | 6.1, 14.2 | 9.2 / 9.2 |
| PrizePicks | blocks | 4.2, 7.7 | 5.4 / 5.4 |
| Underdog | threes_made | 11.1, 12.2 | 7.2 / 7.0 |
| Underdog | steals | 2.1, 2.5 | 2.2 / 2.0 |
| Underdog | blocks | 1.5, 1.7 | 1.4 / 1.4 |

2026-12 (B_test). Period props are 0% priced on every app. No Q2/Q3/Q4/H2 legs are posted. pra_h1 has no thin prop.

| app | prop: Over/Under per day (priced %, whole % where not 0) |
|---|---|
| Betr | points_h1 58/58 (0, wh7); points_q1 16/8 (0); rebounds_q1 20/- (0); threes_made 29/15 (~93); threes_attempted 46/46 (0, wh55); two_pointers_made 30/30 (0, wh46); steals 8/3 (~70); blocks 6/3 (~48) |
| PrizePicks | threes_made 20/20 (84); threes_attempted 50/34 (0, wh54/41); two_pointers_made 34/27 (0, wh42/27); oreb 26/23 (0, wh20/16); steals 9/9 (17); blocks 10/10 (12) |
| Sleeper (fliff_sb same) | points_q1 64/64, rebounds_q1 42/42, assists_q1 21/21 (0); threes_made 76/76 (97); steals 60/60 (33); blocks 24/24 (34) |
| Fliff | threes_made 79/79 (96); steals 63/63 (32); blocks 25/25 (33) |
| Underdog, regular lines | points_h1 6/6; points_q1 13/12; rebounds_q1 7/6; assists_q1 1/1 (all 0); threes_made 3/2; steals 9/-; blocks 1/1 |
| Underdog, higher/lower payout lines | points_h1 9/9; points_q1 29/23; rebounds_q1 41/41; assists_q1 3/3 (all 0); threes_made 83/83 (~86); steals 96/1 (21); blocks 20/21 (25) |

### Checks, measured, assumed, not verified

- Checks: v2 probabilities recomputed here equal nba_research.x2_bv2_price on 40 legs (max difference 0). Thin log loss and stated probability
  match the X2_THIN_R1 appendix for 2024-25 (identical n). Later seasons have different n (date cut-offs) and were not matched leg for leg.
- Measured: everything in the tables above. Assumed: per-leg break-evens from research_x2_pricing (PrizePicks power3, Betr perfect3, Underdog standard3
  over multiplier, Sleeper/Fliff 1/multiplier). No correlation, slip rules or placement limits are modelled. pick6 excluded.
- B_test is about 20 days. Legs on 2026-12-11 and 2026-12-23 have no thin projection and are outside every ranker's pool (about 11% of B_test legs).
- Not verified: leg outcomes (taken from x2_legs as stored); whether the thin and v2 inputs are strictly point-in-time (not re-audited here); why
  2026-12-11 has no thin rows; whether each posted leg was placeable.
