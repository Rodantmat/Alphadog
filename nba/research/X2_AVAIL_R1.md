# X2 AVAIL R1: daily availability layer on top of a board-agnostic baseline (research only, 2026-12-24)

Script `nba/research_x2_avail.py` (workflow `nba-research-run.yml`, `STAGE=sample|all`). Sample = 2026-01-05..25, then full.
Full output: `nba_research.x2_avail_out` (`run='all'`, ordered by `ord`). Stored: `nba_research.x2_avail_minutes`
(260,887 rows, 26 MB; `cut` 0=morning 1=tip-90m 2=at-line; `e_min` = minutes if he plays; `x_*` = rate multipliers) and
`nba_research.x2_avail_team` (18,468 rows: vacated minutes / usage / ast / reb shares, absent list, report time used).

## Method
- As-of: box scores with date < game date; injury report published at or before the cut-off.
- Cut-offs: **morning** 09:00 ET; **t90** tip-90m; **at-line** the time the leg was captured (information-matched); **oracle** actual DNPs (ceiling only).
- Team not yet submitted at the cut-off: last game's absentees are presumed (weight 0.7).
- Minutes: boosted trees (own numpy implementation), refit monthly on earlier months only; inputs: recency-weighted minutes, starter history,
  projected starters, days/games missed, back-to-back, spread (only if the line predates the cut-off), vacated minutes by position, with/without.
  2023-24 rows warm up training and use actual DNPs as "absent" (no reports exist that season).
- Rates: per-minute EWMA with position prior; usage multiplier from vacated-share change, fitted on earlier months.
- Choices (model variant, half-lives, adjustment type) were made on 2024-25 + 2025-26. 2026-27 was not used to choose anything.
- The no-availability ablation and the level-fixed scorecard were added after the first full run had been seen.

## 1. Timestamp check (measured)
- Stored `snapshot_ts` was built with a fixed UTC-5 offset: it is 60 minutes late during daylight time, and old hourly files are :30 reports.
  Publish time was rebuilt from the PDF file name in America/New_York.
- Report `game_time` agrees with `tip_utc` within 15 min on 99.9% of 6,147 team-games.
- Rotation players listed OUT at the cut-off who then played: morning 24 of 10,884 (0.22%), t90 0 of 15,308, at-line 4 of 14,458.
- Hand check of 20 cases (10 known OUT, 10 late scratches) against raw report rows and game logs: all 20 had no game-log row; the 10 known were
  OUT in the last report before the cut-off; the 10 late were Questionable or unlisted then and OUT only in a later report.
- 1,135 late scratches exist at t90 (vs 11,242 known OUT); the model never sees them.
- Name match: 95.3% of report rows (677 of 751 names); unmatched are mostly players with no games.

## 2. Minutes MAE (players who played, rows that have an old-system projection)
| set | n | old system | last-5 | last-10 | no availability | morning | at-line | t90 | oracle |
|---|---|---|---|---|---|---|---|---|---|
| all | 45,305 | 4.908 | 4.757 | 4.808 | 4.465 | 4.475 | 4.381 | 4.369 | 4.301 |
| fresh 25+ min teammate absent | 8,338 | 5.495 | 5.386 | 5.447 | 5.131 | 5.097 | 4.799 | 4.750 | 4.670 |
| role-up (l5-l10>=4) | 2,234 | 7.022 | 5.801 | 7.005 | 5.431 | 5.505 | 5.307 | 5.276 | 5.148 |
| back-to-back | 7,342 | 5.074 | 4.973 | 5.002 | 4.657 | 4.896 | 4.544 | 4.512 | 4.448 |
| 2026-27 hold-out, all | 5,783 | 4.660 | 4.570 | 4.605 | 4.247 | 4.270 | 4.190 | 4.182 | 4.124 |
| 2026-27, fresh absence | 1,012 | 5.376 | 5.345 | 5.355 | 5.080 | 5.154 | 4.846 | 4.817 | 4.710 |

- t90 minus last-5, 95% CI by day: -0.417..-0.360 (all), -0.729..-0.553 (fresh absence).
- Best single half-life is about 2 games (hl2 4.979, hl3 5.005, hl10 5.255 on tune).
- Forcing team minutes to 240 did **not** help (best version 4.6148 vs 4.6134 without, tune), so it is not applied.
- Morning is weak on back-to-backs (team often not submitted yet).

## 3. Usage / rate adjustment (stat MAE with ACTUAL minutes, tune seasons)
| stat | none | team vacated-share | individual with/without, shrink k=100 / 1000 / 5000 |
|---|---|---|---|
| points | 3.7269 | 3.7145 | 3.7628 / 3.7258 / 3.7256 |
| rebounds | 1.5838 | 1.5831 | 1.6015 / 1.5853 / 1.5839 |
| assists | 1.2104 | 1.2075 | 1.2231 / 1.2111 / 1.2103 |
| FGA | 2.0936 | 2.0771 | 2.1124 / 2.0902 / 2.0919 |

The team-level adjustment is worth 0.0-0.8% (largest on FGA; points 0.33%, hold-out 3.686 -> 3.672). Individual with/without is harmful
unless shrunk almost to zero. On main legs the whole usage step moves MAE by about 0.003. Availability acts mainly through minutes.

## 4. Scorecard on main lines (PrizePicks, else Underdog; regular lines; 3 seasons)
Raw medians are under-projected (old baseline -0.79, new -0.42 stat units), so every projection below also gets the same walk-forward
median offset fitted on earlier months' legs ("level-fixed"). MAE vs actual stat:

| set | n | line | old raw | old | last-10 | no availability | morning | t90 | at-line | gap closed | of which availability |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 234,675 | 4.324 | 4.624 | 4.605 | 4.572 | 4.490 | 4.474 | 4.451 | 4.455 | 53% | 12% |
| fresh absence | 39,874 | 4.533 | 4.977 | 4.889 | 4.851 | 4.801 | 4.748 | 4.674 | 4.684 | 58% | 33% |
| role-up | 9,661 | 4.367 | 4.948 | 4.775 | 4.698 | 4.567 | 4.519 | 4.486 | 4.491 | 70% | 19% |
| model minutes up >=4 vs l10 | 11,992 | 4.359 | 5.291 | 4.988 | 5.063 | 4.801 | 4.596 | 4.494 | 4.504 | 77% | 47% |
| fresh absence and up >=3 | 7,684 | 4.538 | 5.388 | 5.130 | 5.215 | 5.112 | 4.813 | 4.653 | 4.659 | 80% | 76% |
| back-to-back | 34,963 | 4.498 | 4.763 | 4.750 | 4.715 | 4.659 | 4.696 | 4.615 | 4.619 | 52% | 16% |
| 2025-26 all | 106,841 | 4.198 | 4.475 | 4.456 | 4.443 | 4.367 | 4.350 | 4.331 | 4.336 | 46% | 12% |
| 2026-27 all | 36,797 | 4.450 | 4.778 | 4.749 | 4.670 | 4.581 | 4.569 | 4.553 | 4.560 | 63% | 7% |

"Gap closed" = share of (old - line) removed by the at-line projection; "availability" = the part the no-availability ablation does not get.
**The line is still more accurate** overall and in every large subset (at-line minus line +0.119..+0.145, 95% CI).

## 5. Side picks and market blend
Level-fixed, at-line, hit rate on the leaned side (expected from side base rates in brackets):

| set, min disagreement | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| all, 0.25 sd | .510 (.501), n 32,133 | .512 (.505), n 37,958 | .534 (.506), n 13,447 |
| all, 0.5 sd | .516 (.502), n 7,010 | .521 (.508), n 9,030 | .558 (.512), n 3,632 |
| fresh absence, 0.5 sd | .516, n 1,406 | .517, n 2,155 | .510, n 736 |
| model minutes up, 0.5 sd (at-line) | .511 (.495), n 699 | .554 (.510), n 918 | .672 (.542), n 250 |
| model minutes up, 0.5 sd (t90) | .524 (.496), n 708 | .573 (.509), n 899 | .670 (.540), n 267 |

- Walk-forward blend `p_mkt + disagreement`: log-loss change vs market alone 0.00000 (-0.00006..+0.00005, t90) overall. **No proven added
  weight** in any subset or prop: no interval lies wholly below 0. Lowest points (t90): fresh absence & minutes up -0.0009 (-0.0040..+0.0019),
  reb+ast -0.0003, rebounds -0.0002.
- Top 1/2/3/5/10 a day by prop and side (raw medians) vs shuffled-outcome placebo: cells beating it (p<.05) in both 2025-26 and 2026-27:
  at-line 7 of 120, t90 9, morning 3, old baseline 4. Cells are nested and the under-lean of raw medians is in them. Rebounds Over top-3
  (at-line .525/.526/.599 vs placebo .47-.48) is the most repeatable; it clears a pick'em break-even of about .545 only in 2026-27.

## 6. Where the projection beats the line in BOTH 2025-26 and 2026-27
- MAE: nowhere.
- Side picks above about .545 in both, at disagreement >=0.5 sd (level-fixed):
  - model minutes up >=4 vs last-10: at-line .554 / .672 (n 918 / 250), t90 .573 / .670 (n 899 / 267); 2024-25 .511-.524.
  - role-up (l5-l10>=4): t90 .556 / .641 (n 478 / 198), 2024-25 .468; the **old baseline** does about the same (.549 / .641), and at-line is
    only .529 in 2025-26.
- Treat these as **leads, not results**: picked after looking at several subsets and thresholds; legs from one player-day (combos) are correlated
  and no clustered interval was computed; 2026-27 is two months; the blend test does not confirm them. Pre-register and forward-test.

## 7. Not verified / limits
- Break-even and ROI with real multipliers were not computed.
- The old system's numbers are the stored history (09:00 ET report only); live adds `availability_delta`, which is not written back.
- Spread timing and injury-PDF availability at the stated minute rest on the stored timestamps and file names.
- Projected starters come from the last game's starters; no confirmed-lineup feed was used.
- 2023-24 warm-up training uses actual absences (training only, never a graded row).
- Inactive players missing from reports, and coach decisions, are unknown to the model.
