# X2 R6TEST R1: tests T2, T3, T4, T7, T10, T12, T13, T14 from X2_ONLINE_R6

Run 2026-12-24. Research only. Script `nba/research_x2_r6test.py`, output `nba_research.x2_r6test_out` (stage `dev` and `final`).

## Bottom line
- **No new selection survives.** None of the 14 registered variants beats the plain ranking on the same pool in validation and 2026-27. None passes multiple-testing correction in validation or 2026-27.
- The largest lever found is minutes, but it is a diagnostic with future information, not a strategy.
- Watch item: playoff LESS (two playoffs positive, no 2026-27 playoffs yet).

## Protocol and checks
- Windows: dev = 2024-25 + 2025-26 to 2026-01-31; val = 2026-02-01 to 2026-06-30; 2026-27 = 2026-10-20 to 2026-12-22 (60 days).
- Flat ROI at each leg's break-even (from the existing research pipeline), day-clustered bootstrap 95% interval, official settlement (5,377 legs differ from box grades). Holm and BH across variants per window.
- Controls: plain = same pool, same count, unchanged baseline ranking. Random = same count per app-day-side from the pool (analytic).
- Repricing check: the repricing path reproduces the stored baseline probability exactly (max difference 0).

### Pre-registration and one deviation
- The variants are the `VARIANTS` dict of the script, committed at `85f327df` before any run. Text unchanged since.
- **Bug, fixed before the 2026-27 read** (commit `eeba4402`): `days_rest` already means days since last game minus 1, so back-to-back = 0. The first dev run used 1 (one day of rest) for `T14A_b2b_U` and the T13 rest labels. All numbers below come from the corrected run.
- Deviation: the pre-read record (dev/val summary) sits in the script comment at `eeba4402`, not in this doc, because the push limit was 3. 2026-27 was computed once, after that commit.
- **Unfixed bug:** the T2 overtime flag never fires (team `min` is game length 48/53, the threshold was 242). Overtime was recomputed by SQL, see T2.

## Registered variants
| id | definition |
|---|---|
| T4A_blk_U | Under; blocks; all apps pooled; one per player; rank p/BE-1; top 10 a day |
| T4B_lowmin_U | Under; any prop; expected minutes < 12; same ranking; top 10 |
| T7A_arena_U / T7B_arena_O | Under / Over; ast, blk, stl, reb; baseline mean x arena factor (prior games, shrink n/(n+41)); top 10 |
| T12A_ref_U / T12B_ref_O | Under / Over; pts, pra, pr, pa, fantasy, fta, ftm, pf; baseline mean x as-of crew factor; top 10 |
| T13A_star_U | Under; prior 10-game usage >= .27 and minutes >= 30; top 10 |
| T13B_role_U | Under; prior 10-game minutes < 28; top 10 |
| T14A_b2b_U | Under; zero rest days; top 10 |
| T14B_last3w_U | Under; last three weeks of regular season; top 10 |
| T14C_playoffs_U | Under; playoffs and play-in; top 10 |
| T3B_bestline_U / T3C_bestline_O | app main line >= 0.5 above (Under) / below (Over) every other app's line, captures within 30 min; top 10 |
| T10A_move | at the window line, take the side a ridge logistic (fit on dev window-to-close moves) predicts with abs(p-.5) >= .15; top 10 per app |

## Confirmatory results
Cells: ROI % [95% interval], legs / days. "vs plain" = variant minus plain, paired by day, 2026-27.

| variant | dev | val | 2026-27 | plain 26-27 | vs plain 26-27 | Holm 26-27 |
|---|---|---|---|---|---|---|
| T4A_blk_U | -6.8 [-11.9,-1.8] 1331/250 | -3.1 [-9.3,+3.9] 613/107 | +0.1 [-8.7,+8.3] 576/60 | +13.4 | -13.3 [-24.1,-2.2] | 1 |
| T4B_lowmin_U | -9.8 [-24.5,+5.3] 131/80 | +3.8 [-18.6,+28.0] 70/46 | +3.8 [-26.9,+37.1] 31/14 | +13.4 | -9.6 [-41.7,+27.9] | 1 |
| T7A_arena_U | +1.9 [-1.7,+5.3] 2448/275 | +5.5 [+0.4,+10.4] 982/111 | +2.2 [-4.8,+8.8] 563/60 | +1.0 | +1.2 [-2.6,+5.0] | 1 |
| T7B_arena_O | -3.8 [-7.4,+0.1] 2398/275 | -0.5 [-6.6,+5.5] 975/111 | +0.2 [-9.6,+10.1] 555/60 | +0.5 | -0.2 [-5.1,+4.5] | 1 |
| T12A_ref_U | -2.3 [-5.5,+1.1] 2612/275 | -0.6 [-6.8,+5.2] 1058/111 | +0.6 [-6.9,+8.3] 577/60 | +0.1 | +0.5 [-1.5,+2.6] | 1 |
| T12B_ref_O | -3.4 [-6.9,+0.3] 2562/275 | +1.9 [-4.0,+7.9] 1041/111 | -3.7 [-11.8,+4.9] 568/60 | -6.0 | +2.3 [-0.6,+5.3] | 1 |
| T13A_star_U | -0.0 [-4.5,+4.2] 1929/274 | +5.6 [-2.1,+13.4] 597/111 | +9.5 [+1.8,+17.2] 418/60 | +13.4 | -3.9 [-15.2,+6.9] | 0.13 |
| T13B_role_U | +3.1 [-0.4,+6.7] 2515/275 | +5.2 [+0.1,+10.5] 991/111 | +5.2 [-2.8,+13.2] 566/60 | +13.4 | -8.2 [-15.1,-1.2] | 1 |
| T14A_b2b_U | +2.4 [-2.6,+7.7] 1360/167 | +1.8 [-4.9,+9.3] 464/57 | +9.7 [-0.8,+19.7] 304/35 | +14.3 | -4.6 [-16.9,+7.6] | 0.44 |
| T14B_last3w_U | +1.1 [-13.5,+15.6] 196/21 | +7.0 [-6.9,+20.8] 192/21 | no data yet | | | |
| T14C_playoffs_U | +11.2 [+4.2,+18.3] 477/50 | +3.8 [-5.6,+12.7] 441/47 | no data yet | | | |
| T3B_bestline_U | -0.9 [-4.8,+3.0] 2285/275 | +0.6 [-4.8,+6.2] 1010/111 | +1.8 [-5.9,+8.9] 528/60 | +8.1 | -6.2 [-16.3,+3.6] | 1 |
| T3C_bestline_O | -3.1 [-6.8,+0.6] 2239/275 | -3.4 [-9.0,+2.2] 993/111 | -0.6 [-7.4,+5.8] 552/60 | -3.8 | +3.2 [-6.3,+12.9] | 1 |
| T10A_move (dev in-sample) | +0.3 [-2.0,+2.7] 6626/313 | -3.4 [-6.5,-0.5] 3173/111 | -0.3 [-3.8,+3.3] 2767/60 | opposite side -10.2 | +9.9 [+5.4,+14.3] | 1 |

- Plain ROI for the all-days pooled top 10 Under: dev +3.0, val +5.5, 2026-27 +13.4. T14B/T14C same-day plain is identical to the variant by construction, so compare them with these.
- Only T14C in dev passes Holm (0.027).
- All variants except T4A/T4B beat or match random legs from their pool. Beating random is the baseline ranking, not the new filter.

Half vs whole lines, 2026-27 (ROI %, legs):

| variant | half | whole |
|---|---|---|
| T7A | +5.4 (453) | -10.8 (110) |
| T7B | +3.0 (452) | -11.8 (103) |
| T12A | +0.2 (556) | +12.5 (21) |
| T12B | -5.0 (503) | +6.2 (65) |
| T13A | +11.0 (329) | +4.1 (89) |
| T13B | +4.1 (422) | +8.5 (144) |
| T14A | +13.6 (231) | -2.9 (73) |
| T3B | +0.9 (369) | +4.0 (159) |
| T3C | +3.0 (395) | -9.7 (157) |
| T4A | +0.1 (576) | none |
| T4B | +7.3 (30) | -100 (1) |
| T10A | -0.3 (2753) | +3.8 (14) |

## T2: minutes oracle (diagnostic only; uses actual minutes)
Frozen PP top 20 Under, rate held at expected, minutes replaced by actual.

| measure | dev | val | 2026-27 |
|---|---|---|---|
| legs / days | 4988 / 274 | 2000 / 110 | 1096 / 60 |
| hit % | 55.8 | 56.7 | 57.8 |
| losers: stat minus baseline mean | 6.0 | 6.2 | 6.1 |
| of which minutes | 1.7 | 2.0 | 1.9 |
| of which per-minute rate | 4.3 | 4.2 | 4.2 |
| losers: minutes over expected | +3.7 | +3.8 | +4.4 |
| winners: minutes over expected | -0.7 | -0.1 | -0.0 |
| losers with 4+ extra minutes % | 45 | 48 | 51 |
| losers that would win at expected minutes % | 19 | 19 | 20 |
| hit % at expected minutes (counterfactual) | 60.7 | 61.8 | 63.8 |
| top 20 re-ranked with actual minutes, ROI % (unattainable ceiling) | +44.0 | +38.3 | +47.2 |
| top 20 re-ranked normally, ROI % | +1.3 | +2.4 | +5.1 |

- Share of baseline error variance explained by minutes (all PP Unders): 29 / 29 / 26 %.
- About 30% of the losers' miss is minutes; about 70% is rate.

Causes among losers with 4+ extra minutes, % (top 20; non-exclusive, so they add past 100):

| cause | dev | val | 2026-27 |
|---|---|---|---|
| role-up (next 3 games average 3+ min above expected; hindsight) | 47 | 43 | 55 |
| teammate (20+ min) missed, not listed Out/Doubtful at cut-off (proxy) | 35 | 31 | 37 |
| blowout (margin 15+) | 25 | 27 | 19 |
| teammate foul trouble | 7 | 8 | 11 |
| overtime (SQL, all PP regular Under losers, not top 20; box-graded) | 15 | 11 | 12 |

- Overtime games are 6.1 / 4.8 / 4.7 % of losing PP Unders and 3.8 / 2.9 / 3.0 % of winners.
- Late absences are no more common among losers than among all legs (32 vs 29, 27 vs 28, 34 vs 33 %). Hit with vs without one: 51.5/57.6, 57.3/56.4, 56.1/58.6. A later cut-off is worth little on this evidence.
- Blowout games hit better, not worse (2026-27: 63 vs 56 %).
- Minutes MAE (base2 / with availability / v2 day): dev 4.32/4.24/4.29, val 4.50/4.43/4.39, 2026-27 4.18/4.13/4.11.

**Verdict:** minutes matter a lot; how much a better pre-tip model could recover is not measured. Role-ups are the biggest named group.

## T4: markets books stopped offering (from 2026-10-16)
Coverage check (PP regular Under legs with a book price): blocks about 80% in 2025-26, then 25% Oct 2026, 29% Nov, 12% Dec. Turnovers fell to 0 from autumn 2025, so that is not tied to 10-16. Personal fouls exist only in 2026-27, never priced.

Pool ROI %, LESS / MORE (before = 2024-26, after = 2026-27):

| group, app | LESS before | LESS after | MORE before | MORE after |
|---|---|---|---|---|
| blocks, PP | -6.8 | -6.5 [-14.8,+1.6] (522) | -10.1 | -10.2 |
| blocks, Betr | -4.5 | -6.8 (120) | -13.4 | -17.8 |
| blocks, Fliff / Sleeper / Underdog | no data | -5.7 / -8.9 / -9.1 | no data | -15.2 / -16.1 / -23.9 |
| control points props, PP | -6.9 | -5.8 | -9.9 | -11.5 |
| control points props, Betr | -6.2 | -6.3 | -10.9 | -12.0 |
| expected min < 12, PP | -7.9 | +0.0 [-40.6,+18.9] (190) | -2.8 | -17.2 (197) |
| turnovers, PP | -4.9 | -14.8 (1097) | -12.3 | -2.3 (1099) |
| personal fouls, PP | new market | -2.6 [-8.9,+4.2] (781) | new market | -14.6 |

- Difference-in-differences against points props, blocks LESS, ROI: all apps -0.8 [-7.1,+5.3]; PP -0.7 [-10.2,+8.2]. MORE: -2.2 [-8.3,+4.3].
- Turnovers: PP LESS got worse (-11.0 [-17.4,-4.8]) and MORE better (+11.5 [+4.9,+17.8]), but MORE still loses (-2.3) and the price loss predates the date. Exploratory.

**Verdict:** not real. Nothing became profitable.

## T7: arena / home-scorer factor
Residual slope on the factor (1 = fully real and missing from the baseline):

| stat | dev | val | 2026-27 |
|---|---|---|---|
| pooled | 0.47 [0.02,0.92] | 0.28 [-0.34,0.90] | -0.01 [-0.62,0.60] |
| ast | 0.17 | 0.17 | 0.03 |
| blk | 0.23 | -0.47 | 0.44 |
| stl | 1.94 [0.62,3.26] | -0.21 | -0.08 |
| reb | 0.41 | 0.65 | -0.04 |

The factor is small (5th-95th percentile: ast 0.975-1.026, reb 0.980-1.020, stl 0.946-1.047, blk 0.945-1.072) and changes about 90% of no picks.

**Verdict:** not real as an improvement (pooled slope fades to zero; no gain over plain).

## T12: referee crew factor
Timing: 2026-27 crews are published before tip (captured about 16:09 UTC). 2024-26 use the crew that worked (from box scores), assumed equal to the published crew.

| residual slope | dev | val | 2026-27 |
|---|---|---|---|
| points | -0.01 [-1.27,1.25] | 1.49 [-1.39,4.38] | 0.08 [-2.13,2.29] |
| points combos | 0.10 | 1.08 | -0.37 |
| fta/ftm | no rows | no rows | 0.60 [-1.28,2.49] |
| personal fouls | no rows | no rows | 3.06 [0.83,5.28] (2366) |

- The crew factor moves the probability by 0.35 points on average.
- The fouls slope has one window only and is unpriced; it cannot be replicated yet.

**Verdict:** points and free throws not real. Fouls: not testable until a second season.

## T13: LESS by star level, slate, day, team standing
Pool ROI % (all apps, Under), dev / val / 2026-27:

| cell | ROI |
|---|---|
| star | -5.9 / -3.2 / -8.1 |
| starter | -6.7 / -3.7 / -7.8 |
| role | -6.9 / -7.1 / -7.8 |
| slate 1-4 games | -3.8 / -3.1 / -8.8 |
| slate 5-8 | -6.4 / -6.6 / -7.1 |
| slate 9+ | -7.7 / -5.1 / -7.9 |
| own team win% < .35 | -7.5 / -5.4 / -9.7 |
| own team win% > .65 | -5.4 / -6.2 / -6.1 |

No day of week, standing or opponent cell is stable across windows. National TV / marquee data is not stored, so it was not tested (free schedules with broadcasters exist; not pulled).

**Verdict:** not real.

## T14: calendar
Pool ROI % (all apps, Under):

| cell | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| back-to-back | -4.0 | -3.6 | -6.3 |
| one day rest | -6.3 | -6.4 | -8.6 |
| 2+ days | -7.6 | -6.5 | -7.1 |
| pre All-Star | -6.7 | -6.9 | -7.8 |
| post All-Star (before last 3 weeks) | -7.2 | -5.3 | none yet |
| last 3 weeks | -8.0 | -5.7 | none yet |
| playoffs | -1.1 | -2.5 | none yet |

- Frozen PP top 20 in playoffs: dev-window playoffs +6.5 [+0.6,+12.4], val-window +4.5 [-1.8,+10.5].
- Month has no repeatable pattern (in season order October to June, pool ROI stays between -8.8 and +1.4).

**Verdict:** last three weeks not real. Back-to-back: a small pool effect (2-3 points), too small and not a better selection. Playoffs: possibly real; cannot be confirmed before April-June 2027.

## T10: line-move prediction
Coverage: two captures (window, close). 2024-26: PP, Underdog, Betr. 2026-27: close exists for PP, Underdog, Sleeper; none for Betr or Fliff.

| measure | dev (in-sample) | val | 2026-27 |
|---|---|---|---|
| lines that move % | 20.6 | 22.9 | 9.8 |
| direction accuracy, model | 74.7 | 74.6 | 81.9 |
| majority-side accuracy | 54.1 | 50.4 | 56.2 |
| other apps' line alone | 83.0 | 86.0 | 91.9 |
| sharp price alone | 76.2 | 76.0 | 82.8 |
| traded legs whose line moved our way % | 94.9 | 94.3 | 98.1 |
| ROI % when it moved our way | +3.4 | +2.3 | +4.2 |
| ROI % trading rule, all legs | +0.3 | -3.4 | -0.3 |

Exploratory, not registered:
- Taking the sharp-priced side at the window line (abs(p-.5) >= .05): +2.5 [-4.6,+9.2], +8.0 [+1.1,+14.2], +4.3 [+0.4,+8.2]. This is the existing price signal, not line prediction.
- T10A on Betr only, 2026-27: +20.2 [14.4,26.7] (506 legs), one app of five, with no close capture to check the move. Treat as unverified.

**Verdict:** direction is predictable; the value is too small.

## T3: cross-app line differences
PP Under pool by line position, ROI %:

| PP line vs other apps | dev | val | 2026-27 |
|---|---|---|---|
| best by 0.5-1 | -3.1 [-5.6,-0.6] | -2.4 [-6.4,+1.8] | -2.5 [-6.7,+1.7] |
| other | -6.7 | -4.6 | -5.8 |
| worse | -10.7 | -11.8 | -10.9 |

- By app pair (gap >= 0.5), PP Under vs Betr: +2.2 / -3.2 / -1.0; vs Underdog: -4.1 / -5.7 / -4.2. The mirror (worse line): -10.4 / -11.7 / -7.2 and -10.6 / -15.1 / -7.0.
- Underdog legs with usable multipliers are nearly absent before 2026-27, so 2024-26 is mostly PP and Betr.

**Verdict:** real (a better line helps, a worse line hurts) but too small to beat break-even, and no gain over the plain ranking.

## Ranked: what survives
1. Nothing as a new selection rule.
2. Keep as known hygiene: do not take the worse line across apps (confirms the earlier layer finding).
3. Watch: playoff LESS; re-run T14C in the 2027 playoffs.
4. Research lead: minutes and role-up prediction (T2 sizes the ceiling, not the attainable gain).

## Measured, assumed, not verified
- Measured: everything in the tables, from stored data.
- Assumed: break-even per app as in the existing pipeline (T10 uses PP 0.5503, Betr 0.5425, Underdog 0.5345/multiplier, others 1/multiplier); flat single-leg ROI, no entry correlation or pick-count payout effects; 2024-26 crews equal published crews.
- Not verified: the Betr 2026-27 T10 cell; capture-time alignment between apps in T10; the late-absence proxy; that book policy caused the coverage fall; 2026-27 playoffs and season end.

## Files and tables
- `nba/research_x2_r6test.py` (about 48 KB)
- `nba/research/X2_R6TEST_R1.md` (this file)
- `nba_research.x2_r6test_out`: 2,641 rows (dev 921, final 1,720), 2.8 MB. The `dev` stage is the pre-fix run (rest labels wrong there); use `final`, which holds all three windows.
