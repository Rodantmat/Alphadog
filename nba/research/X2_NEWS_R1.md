# X2 NEWS R1 - is there a news-timing edge at our board snapshots?

Code: `nba/research_x2_news.py`. Runs: sample 51524904378 (2026-11-30..12-13), full 51525326647 (2024-25, 2025-26, 2026-27 to 12-22).
Output: `nba_research.x2_news_out` (run = 'sample' | 'all'), `nba_research.x2_news_events`.

## Verdict
No tradable rule is established. Apps react to injury news, but the lines that had NOT moved hit about the same as on quiet days,
and below break-even. Across 368 cells (rule x app x entry x all/prop/side) with n>=100 in both 2025-26 and 2026-27,
**0 had positive ROI in both seasons**. In finer splits (vacated minutes, lead, news age, prop) 2 of 81 testable cells were positive
in both (Underdog priced, star-return Unders, assists +4.6/+7.2 and pts_reb +0.3/+2.8 ROI), which is what chance produces.

## Method
- Events: status changes between consecutive injury-report snapshots on game day. Status play-probability Out 0, Doubtful .1,
  Questionable .5, Probable .95, else 1. Vacated minutes = player's mean minutes over last 10 played games x drop in probability.
  Only "fresh" absences (missed <=4 team games, <=30 days).
- STALE_OVER: teammate, >=10 vacated minutes published between two snapshots, app line (and multiplier within .02) unchanged: Over.
- STALE_UNDER: same, >=10 returning minutes: Under.
- SNAP_OVER (task 4): all teammate legs at the first snapshot after the news, no unmoved requirement, vacated >=25 / >=45.
- Graded at the line available at the entry snapshot. Break-even per leg: PP .550 (the .5503 3-Power/4-Flex figure), Underdog .5345,
  Betr .5425, Sleeper and priced Underdog from stored multipliers.
- Controls: same player on quiet days; analytic within-group shuffle (mean / p95); random-side p95.

## Timezone (verified)
`injury_report_snapshots.snapshot_ts` is ET wall time stamped with a fixed -05:00 all year, so in daylight time the stored UTC is
1 hour late. True instant = (stored UTC - 5h) read as America/New_York.
Checks: scraper code; calendar tip UTC vs report game_time in both EST and EDT months; report file hour; team filing wave at the
5pm ET deadline; and a behaviour test on fresh 20+ minute players listed Out (share still having a line at window capture):
in EDT, stamps 0..+1h after capture show 6.7% (news already public), in EST 70.3% (not yet public).
Board `snapshot_ts` 2024-26 is the odds API UTC time; 2026-27 uses live capture time.

## News supply
| season | fresh 15+ min ruled out per day | cleared per day | median lead to tip (out / cleared) | out news <45m before tip |
|---|---|---|---|---|
| 2024-25 | 5.0 | 4.5 | 70 / 40 min | 43% |
| 2025-26 | 5.1 | 4.9 | 100 / 85 min | 13% |
| 2026-27 | 4.9 | 4.3 | 90 / 75 min | 8% |

Vacated minutes do not flow cleanly to the main teammates: at 50+ vacated, actual minus recent average is +1.73 overall,
+0.46 for top-3 players, +2.29 same position, +5.63 for bench.

## How fast lines react (window to close unless stated; teammates of the absent player)
| app / season | quiet-day moved | out 10-20 | 20-30 | 30+ | ruled-out player's own lines pulled |
|---|---|---|---|---|---|
| PrizePicks 2024-25 | 13.0% | 38.9 | 51.4 | 64.7 | - |
| PrizePicks 2025-26 | 16.4% | 38.9 | 48.2 | 60.6 | 97.5% |
| PrizePicks 2026-27 | 7.9% | 38.2 | (n small) | 53.6 | 98.3% |
| Underdog 2025-26 | 13.0% | 36.6 | 45.5 | 56.4 | 97.5% |
| Betr 2025-26 | 15.5% | 34.3 | 37.6 | 52.9 | 99.4% |
| Sleeper 2026-27 (morning to window) | 11.3% | 24.6 | 32.4 | 35.4 | 100% |
| Underdog 2026-27 (morning to window) | 11.9% | 24.1 | 31.8 | 35.1 | 87.7% |

- Teammate lines are also pulled 11-19% on PrizePicks and 31-36% on Underdog 2025-26.
- PrizePicks teammate lines moved 38% when the news was under 30 minutes old, 46% at 60-120 minutes, 56% at 240+
  (different samples per age, so this is not a clean latency curve).
- Sharp fair probability on unmoved app lines shifts only about +0.2 to +0.9 pt toward the news (quiet -0.06): the unmoved line
  is mostly still close to fair.
- Unreliable and not used: PrizePicks `snapshot_ts` as a line update stamp (re-stamped on about 1% of lines while 8-13% move).
- Hourly board (13 events, Dec 19-23): anecdote only; teammate lines moving within hour 1: Underdog 20%, Sleeper 28%.

## Tradable rules (unmoved line). hit% (break-even), legs per game day, quiet-day hit
| rule | app, entry | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| Over, out>=10 | PP close (55.0) | 50.5, 18/d, q48.4 | 49.2, 33/d, q48.9 | 49.1, 13/d, q48.8 |
| Over, out>=10 | PP window (55.0) | - | - | 49.4, 55/d, q49.2 |
| Over, out>=10 | UD priced close | 50.4 (53.4), 12/d | 47.4 (53.4), 13/d | 46.9 (57.3), 10/d |
| Over, out>=10 | Betr close (54.3) | - | 47.9, 29/d, q48.5 | - |
| Over, out>=10 | Sleeper window / close | - | - | 48.8 (56.9), 35/d / 51.2 (56.9), 8/d |
| Under, return>=10 | PP close (55.0) | 51.8, 24/d, q52.2 | 52.2, 38/d, q51.0 | **57.7** +-5.6, 14/d, q50.9, 21 days |
| Under, return>=10 | PP window (55.0) | - | - | 51.1, 14/d, q50.3 |
| Under, return>=10 | UD priced close | 51.7 (53.4), 15/d | 52.5 (53.4), 15/d | 59.1 (58.9), 10/d |
| Under, return>=10 | Betr close (54.3) | - | 52.7, 28/d | - |
| Under, return>=10 | Sleeper window / close | - | - | 54.0 (57.3) / 57.3 (57.8) |
| Under, return>=20 | PP close | 52.6, 5/d | 53.4, 8/d | 49.4, 4 days |

- Larger vacated minutes does not help Overs: PP 2025-26 10-20: 49.1, 20-30: 49.7, 30-45: 50.1, 45+: 47.9; 2026-27 falls 50.9 to 45.7.
- The one notable positive (2026-27 PP close Unders, +4.8% ROI, above shuffle p95 54.3) rests on 21 days, is 51.1 at the window
  entry of the same season and 52.2 in 2025-26. Treat as noise until it repeats forward.
- Line value: unmoved lines later moved toward the bet about 5-6% and against 3-6%. Essentially none.
- Narrower variants (top-3 minutes, same position, with/without history, bench, base2 absence delta, status change only) do not
  clear break-even in both seasons. Base2-delta cells are tiny (under 1 leg/day) and swing from 29% to 69%.
- Best directional signal: sharp moved 3+ pt while the app did not. PP 55.7 (2024-25, +1.2% ROI) and 53.4 (2025-26, -3.0%),
  Betr 57.9 (2025-26, +6.8%), against 47-49 on quiet days; but 0.7-1.7 legs/day and no 2026-27 test (sharp close not available).
  A lead to watch, not a rule.
- "Other apps already 0.5+ higher": strong line value (the lagging app catches up) but hit 46-56%, not reliably above break-even
  (Underdog priced needs 61%+ on 2026-27 multipliers).

## All teammate legs after news (no unmoved requirement)
| rule | app, window entry | 2024-25 | 2025-26 | 2026-27 | legs/day |
|---|---|---|---|---|---|
| vac>=25 | PrizePicks | 49.4 | 48.6 | 49.3 | 190-253 |
| vac>=45 | PrizePicks | 50.2 | 48.2 | 48.8 | 97-128 |
| vac>=25 | Underdog | 49.0 | 48.3 | 47.0 | 47-149 |
| vac>=45 and others higher | Underdog | 50.0 | 55.4 (be 53.4, +3.7%) | 38.9 (n=36) | 1-6 |

All near or below quiet-day controls. No Under version of this at-snapshot test was run.

## Cost of being late (the faster-capture question)
Grading the same legs at the PRE-news line (an upper bound: it assumes you get the old line the instant the report publishes):

| | pre-news line | later line |
|---|---|---|
| PP Over out>=10, 2025-26 | 51.3 | 49.5 |
| PP Under return>=10, 2024-25 / 2025-26 | 53.1 / 53.6 | 51.8 / 52.1 |
| PP Under return>=10, 2026-27 close | 59.1 | 57.4 |
| Betr Over / Under, 2025-26 | 50.3 / 54.1 | 48.7 / 52.2 |
| UD priced Under, 2025-26 | 53.9 | 52.4 |

The move costs about 1.5 to 3 points of hit rate. Recovering all of it would still leave Overs below break-even; return Unders
would reach break-even only marginally (UD, Betr 2025-26) or in the short 2026-27 sample. **The data does not justify building a
faster capture as a betting edge.** If wanted as a measurement, capture the boards right after each report for 4-6 weeks forward;
true latency and whether the old line can still be entered cannot be learned from 2-3 snapshots a day.

## Limits: measured vs assumed
- Measured: line values at 2-3 snapshots/day, graded outcomes, report contents, report-time conversion.
- Assumed: report is public at its header time; a captured line was still enterable; Underdog 2024-26 multiplier 1 is a feed
  placeholder; simple position and with/without definitions.
- Not testable: news landing after the last snapshot; morning-to-window before 2026-27; reaction speed in minutes; sharp close in
  2026-27; Betr after window in 2026-27.
- No slip-level simulation (no leg rule survived to build slips from). Many cells were examined; isolated positives are expected.
- Intervals quoted are day-clustered 95%.
