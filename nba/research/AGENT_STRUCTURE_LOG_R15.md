# AGENT_STRUCTURE_LOG_R15 (structure agent, round 15, AlphaDog NBA, 2026-12-22/23)

Engine: nba/research_structure_r15.py (imports r14 -> r13b -> ... r6; same evaluator, monthly as-of qualification n>=60, void-aware, legs_graded UNION legs_graded_live through 12-21, deflated = raw - 8, paired CI = 7-day block bootstrap). Runs via nba-research-run.yml: r15n (NEST), r15l + r15l2 (LATE; r15l2 adds the jointly-capped add-on), r15w (WIDE). Tables nba_research.x_structure_r15_lines/_cells/_series. Builders, other workflows and production tables untouched (patch text only: SPEC_STRUCTURE_R15_BOOK.md). Hold-out 12-10..12-21 is complete (12-17..12-21 from legs_graded_live). Everything is in-sample unless marked NESTED. Drought = in-season days (7-day gap cap); DD at 1u core.

## Task 1 - nested walk-forward of the N_eff-budget book (kappa/weights chosen from prior months only)
Config space per book/cap: weight scheme {W0 frozen 1/.5/.25/.1; W1 core-heavy; W2 flatter} x kappa {.3,.4,.5,.6,.75,1.0} = 18. Month m picks its config from regular days strictly before m (n>=40), so evaluation starts 2026-03 (101 regular days: 42 in 25/26, 59 in 26/27, HO 11). Pre-registered primary = P4 P6L5G12, rule ROI. Reference primary on the same days: 3.32 spd, +20.2 (defl +12.2), 25/26 +28.3, 26/27 +13.4, drought 21d, DD 16.9u.
| book / rule | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought | DD | paired vs primary | vs fixed W0/k.5 (hindsight) | rank of 18 fixed | placebo pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P4 P6L5G12 ROI [PRIMARY] | 5.74 | +23.5 (+15.5) | +24.6 | +22.0 | +68.2 (30) | 54% | 5 | 26 | 26.7u | +3.2 [-9.8,+16.4] P.65 | -5.0 [-20.4,+10.3] | 16 | 24% |
| P4 SHARPE | 6.74 | +22.9 (+14.9) | +24.6 | +21.2 | +42.1 (65) | 54% | 5 | 15 | 26.7u | +2.6 [-9.6,+14.9] | -5.6 | 16 | |
| P4 LOWDD | 3.11 | +27.1 (+19.1) | +27.3 | +27.0 | +71.2 (31) | 47% | 5 | 21 | 21.9u | +6.9 [-3.0,+16.7] P.88 | -1.4 [-6.2,+2.6] | 7 | |
| P4 SMOOTH | 5.76 | +22.2 (+14.2) | +24.6 | +19.0 | +42.6 (25) | 54% | 5 | 27 | 26.7u | +2.0 [-10.8,+15.1] | -6.3 | 19 | |
| P5 P6L5G12 ROI | 5.00 | +23.0 (+15.0) | +27.5 | +19.4 | +45.4 (48) | 51% | 7 | 18 | 16.6u | +2.7 [-3.4,+9.2] P.75 | +5.2 [-0.3,+10.8] | 5 | 96% |
| P5 P6L5G12 LOWDD | 5.84 | +25.7 (+17.7) | +34.2 | +19.6 | +48.3 (48) | 52% | 7 | 18 | 17.2u | +5.4 [-0.2,+11.1] P.94 | +7.9 [+1.0,+15.0] | 1 | |
| P5 P12L10G24 ROI | 8.24 | +23.2 (+15.2) | +26.1 | +20.2 | +50.6 (70) | 53% | 5 | 18 | 34.1u | +2.9 [-9.1,+15.1] | +3.7 [-0.7,+8.3] | 3 | 95% |
| P5 P12L10G24 LOWDD | 6.58 | +23.3 (+15.3) | +26.2 | +21.1 | +48.1 (53) | 54% | 8 | 21 | 19.8u | +3.1 [-3.6,+10.5] | | 3 | |
- Honest reading: the R14 headline (P4 k.5 W0 = +28.5 on these days) was partly selection. Nested P4 (pre-registered) gets +23.5 (defl +15.5), 5 pts below the hindsight config, rank 16/18, only the 24th percentile of random per-month configs; paired vs primary +3.2 with CI [-9.8,+16.4] (not significant). The choices wander (W1/k1.0 most months, i.e. the budget is NOT chosen by the data for P4: k1.0 ~ k.5 on trailing ROI). What survives nested: P4/P5 books positive in both seasons (+22..+27) with deflated +14..+19 and the primary-like drought (15-26 d); the edge over the primary is +2..+7 pts, CIs include 0 except P5 LOWDD vs fixed (+7.9 [+1.0,+15.0]) and the dProfit/day CIs (+0.18..+0.61u/day, excluding 0 for ROI-rule books because they stake more).
- P5 books show a real nested gain over random configs (96th/95th percentile; core-heavy W2 with k .3-.4 selected nearly every month): at 5-8 slips/day the low-kappa mixed book is the most reproducible.
- LOWDD rule (smallest prior drawdown among prior ROI>=10) = lowest-risk nested row: P4 3.1 spd +27.1, 47% losing days, DD 21.9u; picks W0/k.5 after March (R14 headline reproduces as an as-of choice, but n small).
- Verdict task 1: kappa is NOT proven; keep .4-.5 core-heavy as the SHADOW setting, declare nested expectation ROI +23 (deflated +15), paired vs primary ~+3 (CI incl. 0).

## Task 3 - daily budget from the realised day correlation (done before task 2 since task 2 uses it)
Realised same-day slip-outcome correlation (P5 P12L10G24 slips, 4410, demeaned, day-block CI) by number of shared games: 0 shared: -0.015 [-0.036,+0.006]; 1 shared: +0.068 [+0.047,+0.091]; 2+ shared: +0.257 [+0.186,+0.346]; per-slip sd 1.74u. (The R14 flat rho .15 over-penalised 1-game overlap and under-penalised 2+.)
Out-of-sample model check (rho fitted on one season, predicted vs realised day variance on the other): 25/26 -> 26/27 realised/predicted 1.19; 26/27 -> 25/26 1.87 (independent-slips model would be 3.2x and 5.6x too low). The model is the right order but under-states risk by 20-90%: treat budgets as lower bounds on risk.
Empirical independent bets/day N_emp = (sum w)^2 / (sum w^2 + sum w_i w_j rho_ij): T.55 primary 3.5 slips/day = 2.70 (p95 3.57), P4 k.5 3.65 slips/day = 2.68, uncapped P5 28.6 slips/day = 5.4. So a day is ~2.7-3 independent bets for the live-sized books and saturates near 5.
Risk budget (sd of day pnl in single-slip-sd units): primary 2.11 (p95 2.65). Books under a risk or N_emp budget, SD-parity scale = 0.3u x (primary day-pnl sd 4.42u / book day sd), daily stake in units:
| budget | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | drought | DD 1u | paired vs primary | N_emp | SD-parity scale per core unit | daily stake at 0.3u/core: mean/p95 | daily stake at SD-parity: mean/p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N_emp <= 2.0 | 2.82 | +25.8 (+17.8) | +23.7 | +29.3 | +41.1 (23) | 49% | 29 | 18.2u | +8.3 [-2.1,+18.4] | 1.96 | .458u | .66/.90 | 1.01/1.37 |
| N_emp <= 2.5 | 4.29 | +20.9 (+12.9) | +18.3 | +25.4 | +35.4 (31) | 49% | 25 | 16.6u | +3.4 [-6.9,+13.8] | 2.47 | .320u | 1.01/1.50 | 1.07/1.60 |
| N_emp <= 3.0 | 6.09 | +22.8 (+14.8) | +26.9 | +15.2 | +50.7 (42) | 55% | 30 | 21.9u | +5.3 [-3.3,+14.5] P.84 | 2.98 | .223u | 1.40/1.88 | 1.04/1.39 |
| N_emp <= 3.5 | 8.68 | +22.0 (+14.0) | +21.7 | +22.7 | +52.7 (54) | 55% | 51 | 34.1u | +4.5 [-5.3,+14.9] | 3.48 | .169u | 1.90/2.92 | 1.07/1.65 |
| risk R <= 2.42 | 8.24 | +15.7 (+7.7) | +16.0 | +15.4 | +34.1 (54) | 56% | 19 | 17.6u | -1.8 [-8.6,+5.4] | 3.70 | .269u | 1.38/1.54 | 1.24/1.38 |
| risk R <= 3.0 | 10.32 | +21.8 (+13.8) | +23.0 | +19.8 | +29.9 (70) | 51% | 18 | 22.6u | +4.2 [-4.5,+13.4] | 4.22 | .218u | 1.81/2.11 | 1.32/1.54 |
| risk R <= 4.22 | 16.81 | +18.9 (+10.9) | +19.9 | +17.2 | +40.3 (100) | 53% | 48 | 43.1u | +1.4 [-9.2,+12.8] | 4.80 | .147u | 2.65/3.14 | 1.30/1.54 |
| uncapped | 28.64 | +16.5 (+8.5) | +17.7 | +14.0 | +27.5 (117) | 55% | 46 | 56.9u | -1.0 [-12.5,+11.1] | 5.37 | .122u | 3.45/4.50 | 1.40/1.82 |
- ANSWER (daily stake budget in units, 0.3u primary equivalent): the primary itself stakes 3.5 slips x 0.3u = ~1.05u/day (mean; p95 ~1.5u) and carries ~2.7 independent bets. Holding day risk at the primary's level (SD-parity) the whole range of books costs ~1.0-1.3u/day mean (p95 1.4-1.8u) regardless of slips/day: 2.8 spd 1.0u, 6 spd 1.04u, 8.7 spd 1.07u, 17 spd 1.30u, 28 spd 1.40u. In per-slip terms: 0.3u (3.5/day), .22u (6/day), .17u (8.7/day), .15u (17/day), .12u (28/day). Budget rule: daily units = 1.05u x sqrt(N_emp_book/2.7 ...) is not needed - use the table: cap the day at N_emp 3.0 and risk 2.4-3.0 sd units, stake ~0.22u per core unit.
- N_emp <= 3.0 (6 slips/day, deflated +14.8, paired +5.3 [-3.3,+14.5], drought 30 d) is the best single point for "6/day with small risk"; its 26/27 (+15.2) is weaker than 25/26 and 12-10..12-21 is +50.7 (n 42). The R14 proxy kappa .4 admits an empirical risk of 3.1 sd units (vs primary 2.1) and kappa .5 3.6, i.e. the old proxy budget allowed 45-70% more day risk than the primary while the stake it printed was 6-7.6 units: the proxy over-stakes. 
- Verdict task 3: ADOPT the empirical budget formula (rho .015/.07/.26 by shared games, N_emp <= 3.0, SD-parity stake) into the shadow spec in place of kappa x N_eff; it replaces a tuned parameter with a measured one (but fitted on the same days, model under-states risk by 19-87% out of sample).

## Task 2 - late-game-only second wave
Wave = candidate legs whose game tips >= first tip of the day + D minutes (D 90 or 150, tips from board_snapshots, as-of safe); same sources (B57,H57,F4,B55,H55, as-of qualification), weights 1/1/.5/.5/.5; EARLY pool = tips before the cut. Tip join resolved for all legs.
| book | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought | DD | paired vs primary |
|---|---|---|---|---|---|---|---|---|---|---|
| LATE alone D=90 P4L3G8 | 4.31 | +19.6 (+11.6) | +28.2 | -15.8 | -24.0 (21) | 55% | 7 | 60 | 25.7u | +2.1 [-17.0,+19.8] |
| EARLY alone D=90 | 4.12 | +2.9 (-5.1) | -1.6 | +19.9 | +81.8 (20) | 57% | 7 | 119 | 47.8u | -14.6 [-33.1,+4.1] |
| LATE alone D=150 | 4.07 | +20.2 (+12.2) | +27.9 | -15.5 | -63.8 (14) | 48% | 9 | 34 | 23.0u | +2.7 |
| EARLY alone D=150 | 4.41 | +6.6 (-1.4) | +1.7 | +23.3 | +64.2 (28) | 57% | 7 | 148 | 39.1u | -11.0 |
| SPLIT early+late D=90 P6L5G12 k.5 | 6.03 | +12.7 (+4.7) | +13.4 | +10.3 | +70.0 (32) | 53% | 6 | 93 | 40.9u | -12.7 [-30.1,+3.6] vs P4 k.5 |
| SPLIT D=150 P6L5G12 k.75 | 8.16 | +11.8 (+3.8) | +10.7 | +15.9 | +34.4 (45) | 53% | 7 | 43 | 44.9u | -13.6 vs P4 k.5 |
| ADD late onto P4 (no joint caps) D=90 k.75 | 6.66 | +26.4 (+18.4) | +27.1 | +24.9 | +41.4 (58) | 49% | 5 | 44 | 29.3u | +8.9 [-1.4,+19.9]; vs P4 k.5 +1.1 [-8.0,+9.7] |
| ADD jointly capped D=90 P6L5G12 k.5 | 3.97 | +25.4 (+17.4) | +24.3 | +27.9 | +71.5 (33) | 52% | 5 | 30 | 17.7u | +7.9 [+0.6,+15.9]; vs P4 k.5 +0.1 [-3.2,+3.5] |
| ADD jointly capped D=90 P6L5G12 k.75 | 6.23 | +25.5 (+17.5) | +26.2 | +23.8 | +42.3 (54) | 50% | 6 | 48 | 29.0u | +7.9 [-2.9,+19.6]; vs P4 k.5 +0.1 [-8.7,+8.7] |
| ADD jointly capped D=150 P6L5G12 k.5 | 4.00 | +26.7 (+18.7) | +26.4 | +27.6 | +68.3 (32) | 51% | 5 | 30 | 17.7u | +9.2 [+1.3,+18.0]; vs P4 k.5 +1.4 [-3.0,+6.0] |
- Independence: daily pnl corr LATE~EARLY -0.04 (D90) / +0.03 (D150); realised slip correlation within LATE +0.26/+0.21, within EARLY +0.19/+0.20, LATE x EARLY same day -0.05/-0.01 (games disjoint). Empirical independent bets: P4 k.5 2.68 -> 4.17 (D90) / 4.04 (D150) when the late wave is added without budget (slips/day 3.65 -> 7.5/6.9). So a late wave DOES add independent bets mechanically (+1.4 N_emp).
- But it adds no edge: the late pool alone is positive in 25/26 (+28) and NEGATIVE in 26/27 (-15.8/-15.5) and in the hold-out (-24/-64); the early pool alone is ~0 in 25/26 (-1.6/+1.7). Splitting the pool by tip time halves each pool's depth and drops the top-ranked legs, so SPLIT books lose 12-14 pts of ROI vs the full-pool P4. When the late wave is added on top of the full-pool P4 under joint caps, it takes only 0-3% of admitted slips (the full pool already uses those games) and changes nothing (paired vs P4 k.5 +0.1..+1.4, all CIs include 0). Without joint caps the +8.9 vs primary is just P4 volume.
- Same-night sequencing on the late wave (skip late slips if every settled wave-1 slip lost): holdable 5-9% of late slips, profit saved +0.5u (z +0.4) / -1.0u (z -0.2): no signal.
- Verdict task 2: REJECT as a book component. Late-only waves are independent but not positive in 26/27; no gain over the full pool. Keep as a risk-diversifier idea only if a late-game-specific edge is found.

## Task 4 - widen PP and Fliff pools (as-of; prereg weights; 'honest 6+/day' = spd>=6, deflated>0, both seasons >0 (Fliff 26/27 only), hold-out>0, drought<=60d)
PP (confirmed Flex/Power tables), sources: core PP4F59/PP4F57/PP5F57/PP5F59 + wide 3F57, 3F55, 4F55 (x4), 5F55, 6F57, 2P57, 3P57, 4F53/5F53/3F53 (x4, RK7), 4P57.
| PP book | caps | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | drought | verdict |
|---|---|---|---|---|---|---|---|---|
| core R14 | P6L5G12 | 4.00 | +15.3 (+7.3) | +16.0 | +13.7 | -8.6 (40) | 67d | saturates at 4.2/day |
| + wide weight>=.5 | P8L6G16 | 6.30 | +6.6 (-1.4) | +8.7 | +1.8 | -3.7 | 81d | FAILS (deflated<0, HO<0) |
| + wide weight>=.5 | P12L10G24 k.75 | 6.65 | +7.4 (-0.6) | +8.2 | +5.7 | -2.5 | 81d | FAILS |
| + weight>=.25 | P12L10G24 | 15.94 | +2.2 (-5.8) | +2.9 | +0.7 | -4.1 | 138d | FAILS |
| all sources | P4L3G8 | 6.30 | +4.6 (-3.4) | +6.3 | +2.0 | -4.9 | 85d | FAILS |
| all sources | P16L12G32 | 22.6 | +2.7 (-5.3) | +3.9 | +0.6 | -2.9 | 158d | FAILS |
Stand-alone wide PP sources are ~0 (3F57 -6.0, 3F55 -4.0, 2P57 -0.2, 4F55 +4.1, 4F53 +9.2 with 150-d droughts, 5F53 +6.7, 4P57 +0.4 with 85% losing). PP reaches 6+/day only by ADDING volume that has no edge: deflated -0.6..-6, hold-out negative on every row. Payout scale needed for the '+weight>=.25' 16/day PP book to hold deflated>0: x1.1 (defl +4.4); the confirmed table would have to be 10% richer. VERDICT PP: does NOT reach 6+/day honestly; cap 4/day (core P6L5G12 shadow <= 0.1u, hold-out negative -8.6).
Fliff (PP-proxy table x own mult x.9, UNCONFIRMED; own board history 47 bet days, 26/27 only): core FL3P57/FL3P55x2/FL4P57 3.8 spd +3.2 (defl -4.8), HO +15.4 (n 25), drought 49d. Wide: weight>=.5 5.5 spd -5.7 (defl -13.7); >=.25 11.4 spd -8.8 (-16.8); all 17.8 spd -10.0 (-18.0); every wide Flex source is strongly negative alone (3F/4F/5F -15..-48, 3P55 -9.9, 3P53 -6.5). Payout scale x1.2 of the proxy still only +9.2 (defl +1.2) at 11 spd. VERDICT Fliff: does NOT reach 6+/day; capacity 3.8/day; 6+ would need a table >=20% richer than the PP proxy AND 40+ more own-board days.

## Task 5 - per-app election table (UD at 1u/slip; units = core stake; HO = 12-10..12-21 on legs_graded UNION legs_graded_live)
| app | structure | slips/day | ROI (defl) | 25/26 | 26/27 | HO (n) | losing days | longest run | drought in-season | max DD 1u | stake (core unit) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | T.55 primary B+H P3L2G6 (live) | 3.48 | +17.5 (+9.5) | +19.6 | +13.4 | +39.8 (32) | 56% | 6 | 21d | 17.5u | 0.3u | ADOPTED |
| UD | P4 book k.5 W0 P6L5G12 (hindsight kappa) | 3.65 | +25.3 (+17.3) | +24.6 | +27.0 | +71.2 (31) | 51% | 5 | 21d | 16.2u | 0.3u (SD-parity .33u) | SHADOW-strong |
| UD | P4 book NESTED (walk-forward, ROI rule) | 5.74 | +23.5 (+15.5) | +24.6 | +22.0 | +68.2 (30) | 54% | 5 | 26d | 26.7u | 0.2u | SHADOW (honest expectation) |
| UD | P4 NESTED LOWDD | 3.11 | +27.1 (+19.1) | +27.3 | +27.0 | +71.2 (31) | 47% | 5 | 21d | 21.9u | 0.3u | SHADOW |
| UD | P5 P6L5G12 NESTED LOWDD (core-heavy k.3) | 5.84 | +25.7 (+17.7) | +34.2 | +19.6 | +48.3 (48) | 52% | 7 | 18d | 17.2u | 0.22u | SHADOW-strong (6/day) |
| UD | N_emp<=3.0 empirical-budget book P12L10G24 W0 | 6.09 | +22.8 (+14.8) | +26.9 | +15.2 | +50.7 (42) | 55% | 8 | 30d | 21.9u | 0.22u | SHADOW (6/day) |
| UD | P5 P12L10G24 NESTED ROI | 8.24 | +23.2 (+15.2) | +26.1 | +20.2 | +50.6 (70) | 53% | 5 | 18d | 34.1u | 0.17u | SHADOW (8/day) |
| UD | P5 k.4 P12L10G24 (R14, hindsight) | 8.42 | +21.8 (+13.8) | +23.8 | +18.5 | +47.6 (71) | 52% | 6 | 19d | 21.2u | 0.2u | SHADOW |
| UD | N_emp<=4.0..risk<=4.22 volume | 13-17 | +18.3..+18.9 (+10.3..+10.9) | +17.1..+19.9 | +17.2..+20.9 | +40..+47 | 53-55% | 5-6 | 48-53d | 43-47u | 0.1-0.15u | SHADOW volume |
| UD | uncapped P5 volume | 28.6 | +16.5 (+8.5) | +17.7 | +14.0 | +27.5 (117) | 55% | 6 | 46d | 56.9u | 0.05-0.1u | SHADOW volume only |
| UD | late-game wave (D 90/150) | 4.1-4.3 | +19.6/+20.2 | +28 | -15.8 | -24 / -64 | 48-55% | 7-9 | 34-60d | 23-26u | 0 | REJECT |
| PP | core PP4F/5F T.57/.59 P6L5G12 | 4.00 | +15.3 (+7.3) | +16.0 | +13.7 | -8.6 (40) | 63% | 8 | 67d | 30.0u | 0.1u | SHADOW <= 0.1u |
| PP | widened to 6-16/day | 6.3-16 | +2..+7 (-6..-0.6) | +3..+9 | +0.7..+6 | -2.5..-4.9 | 60-62% | 10 | 81-138d | 48-72u | 0 | REJECT widening |
| Fliff | native 3P/4P book P3L2G6 x.9 | 3.45 | +4.7 (-3.3) | n/a | +4.7 | +15.7 (23) | 51% | 4 | 42d | 6.7u | 0 | SHADOW 0, unconfirmed table |
| Fliff | widened 5.5-17.8/day | 5.5-17.8 | -5.7..-10 (-14..-18) | n/a | -5.7..-10 | +1.5..+7.7 | 57-60% | 4 | 50d | 19-36u | 0 | REJECT |
| Sleeper | native book | 2-3 | -24..-31 | n/a | -24..-31 | -6..-16 | 52% | 5 | 50d | 17-27u | 0 | REJECT (R14, unchanged) |
| Betr | PP legs, Betr tables | 2.5-4 | +3..+5 (-5..-3) | +1..+3 | +7..+10 | -10..-11 | 65-69% | 10-14 | 150d | 25-36u | 0 | REJECT (R14, unchanged) |

## Limits
- Nested start 2026-03 leaves 42 days of 25/26 and 11 hold-out days; 18 configs share one weight/kappa grid whose upper end (k1.0, ~no budget) the data prefers for P4: the nested result cannot confirm kappa .4-.5.
- Empirical rho is fitted on all days (the cross-season check shows the model under-states day variance by 19-87%). N_emp and the SD-parity stake are descriptive, not independent evidence.
- Late-wave pools are halved by construction; a better late-specific ranking is untested. PP/Fliff tables: Fliff proxy, 47 own-board days.
- Paired CIs include 0 on every nested row except P5 LOWDD vs fixed W0/k.5 (+7.9 [+1.0,+15.0], one of ~20 comparisons).

## Next 5 ideas
1. Forward-test the frozen R15 spec (30 graded days) with N_emp<=3.0 / SD-parity stake plus P4-nested as shadows.
2. Fit rho by shared PLAYER/prop-family (not just games) and test a regime-dependent N_emp budget (thin-pool days).
3. Late-game-specific ranking (rest/back-to-back, injuries known by 4pm) before retrying a second wave.
4. Map Fliff/Sleeper payout tables in-app (3 slips each); only then price the widened Fliff pool.
5. Per-month as-of weights by trailing ROI shrink for the volume tier instead of a fixed 1/.5/.25/.1.
