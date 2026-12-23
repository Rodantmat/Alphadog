# Season bar P6: bet-time re-score (INTERIM 1, 01:33 EST 2026-12-23)

**Strategy re-scores are not available yet.** The table build is still running (26/27 done, 25/26 about half). Numbers below are leg coverage only.

Table: `nba_research.x_bettime_legs` (builder `nba/research_x_bettime_build.py`, runner `nba/research_x_bettime_run.py`).
A leg counts (`ok`) when the line is in the decision-window snapshot taken before its tip, the game tips after 13:15 PT, and the player is not Out/Doubtful at the last injury cut <= 16:15 ET. Underdog multiplier = 1.7857 x window modifier.

## 26/27 coverage (A = to Nov 8, B = Nov 9 on)

| app | line type | legs A | kept A % | legs B | kept B % | price changed A/B % |
|---|---|---|---|---|---|---|
| underdog | regular | 8,248 | 82.9 | 9,939 | 89.0 | 0 / 0.1 |
| underdog | higher_payout | 14,366 | 85.4 | 24,089 | 90.0 | 0 / 1.1 |
| underdog | lower_payout | 19,415 | 87.1 | 58,475 | 77.7 | 8.1 / 7.9 |
| prizepicks | regular | 24,386 | 93.4 | 56,101 | 91.5 | modelled |
| prizepicks | goblin | 36,190 | 93.4 | 80,252 | 91.4 | modelled |
| prizepicks | demon | 38,348 | 93.5 | 85,334 | 91.8 | modelled |
| sleeper | regular | 53,267 | 90.4 | 133,067 | 91.1 | 0 / 0 |
| fliff | regular | 29,999 | 84.3 | 76,116 | 84.9 | 0 / 0 |

Injury drops are 0.1-0.6% of legs. Most drops are closing-only lines (not in the window snapshot) and early tips (2-5%).

## Limits
- Lines, prices and injuries are bet-time. Estimates (hit_rate_est etc.) before 12-17 are still the 12-16 rebuild.
- PrizePicks has no stored price; goblin/demon multipliers stay modelled.
