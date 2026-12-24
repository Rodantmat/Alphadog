# X2 Underdog shadow (paper) log - rule ud_mixU_std2_k10_v1

Paper only: nothing is placed. 1u per slip (owner stake $2 = 1u). Spec: X2_UD_CANDIDATE.md. Tables nba_research.x2_ud_shadow_slips / _legs / _log. This file is rewritten from the log table by research_x2_ud_shadow.py.

| date | status | slips | winning slips | legs hit | profit u | cum u | cum ROI | losing-day streak | drawdown u | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-17 | graded | 4 | 0 | 3/8 | -4.00 | -4.00 | -100.0% | 1 | 4.00 | pool 34 |
| 2026-12-18 | graded | 5 | 2 | 6/10 | +2.00 | -2.00 | -22.2% | 0 | 2.00 | pool 35 |
| 2026-12-19 | graded | 4 | 1 | 2/8 | -0.50 | -2.50 | -19.2% | 1 | 2.50 | pool 31 |
| 2026-12-20 | graded | 5 | 0 | 4/10 | -4.00 | -6.50 | -36.1% | 2 | 6.50 | pool 38 |
| 2026-12-21 | graded | 5 | 1 | 6/10 | -1.50 | -8.00 | -34.8% | 3 | 8.00 | pool 40 |
| 2026-12-22 | graded | 4 | 1 | 3/8 | -0.50 | -8.50 | -31.5% | 4 | 8.50 | pool 30 |
| 2026-12-23 | pending | 5 | - | - | - | - | - | - | - | pool 36 |

## Notes
- 12-17..21 were seen when the rule was chosen: they are a construction check, not new evidence. 12-22 is the first date the study never used. 12-23 was stored before any result, from the 21:22 UTC window board.
- Construction check 12-17..21: the tracker and the candidate pack's own build give the same 23 slips and 46 legs, same order, results and payouts (runs 51482159144 and 51482956693).
- The workflow cannot commit (read-only token): after a run, copy the printed `MD|` lines into this file, or read the log table.
