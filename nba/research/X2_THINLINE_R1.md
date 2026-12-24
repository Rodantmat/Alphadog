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
