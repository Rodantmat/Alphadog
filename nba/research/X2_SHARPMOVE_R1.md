# X2 SHARPMOVE R1: books move, pick'em app line does not

Code `nba/research_x2_sharpmove.py`. Results `nba_research.x2_sharpmove_out` (run='all'), signal legs `nba_research.x2_sharpmove_legs` (56,760 rows, 9 MB + 1.5 MB). Read-only on all existing objects. No odds API calls.

## Verdict
- The signal predicts: hit 54-55% against 47-49% over-rate on quiet legs and about 50% in the shuffle placebo, in 2024-25 and 2025-26.
- It is not profitable as measured. No app and season has a flat ROI above zero with an interval excluding zero. PrizePicks and Betr are near -1%; priced Underdog is negative because the app lowers the multiplier.
- Part of the gain over quiet legs is only the higher fair price. Against quiet legs at the same fair price the excess is +2.0 (PrizePicks), +3.5 (Betr), +1.2 (Underdog, interval includes 0) points.
- The "1-2 legs a day, 55.7/53.4/57.9" lead in X2_NEWS_R1 was the teammate-injury-news subset. On all legs the volume is 8-19 a day and the hit rate is 54-55%.
- Not a betting rule. Do not build slips from it.

## 1. Odds history inventory
| Season | Sportsbook player props | Capture times per game | DFS apps in same snapshot | Game odds |
|---|---|---|---|---|
| 2024-25 | betmgm, betonlineag, betrivers, bovada, draftkings, fanduel, williamhill_us, later fanatics; about 21 markets (13 base + 8 alternate) | 2: window (median lead about 149-485 min) and close (about 34 min) | prizepicks, underdog | morning + window, 11 books |
| 2025-26 | same | 2: window and close | prizepicks, underdog, pick6, betr_us_dfs | morning + window |
| 2026-27 | same kind of books plus circasports, mybookieag on some days | window only (ParlayAPI rows to 11-21; Odds API live window from capture_odds_props) | close exists for prizepicks, underdog, sleeper, fliff only | morning only, 9 books |

- Source: `nba_market.board_snapshots`. Other multi-row tables (market_consensus, rung tables, x_board_hourly) are derived or apps only. `archive.*`/`market.*` seen are MLB.
- No Pinnacle in 2024-26 (a Pinnacle-only test is impossible); it appears on a few 2026-27 dates. "Sharp" here means the consensus of US recreational books.
- Exceptions in 2026-27: previous-day ParlayAPI "routine" captures for 10-20/10-21, and one day (11-22) with about 20 "align" captures. Not a testable sample.
- P1/P2/P3 and Final Re-check store no extra sportsbook snapshot: the P3 soft-props step writes label 'window' again, and its upsert overwrites price and time for the same key, so a re-run destroys the earlier read. nba-final-recheck has no odds calls; nba-close-capture takes apps only.
- Backfill log: 2024-26 window and close about 1,323-1,326 events each per season, 420 credits per event-snapshot (historical rate). 2026-27 window 241 events at 210.

## 2. Method
Bet at the app's line in the close snapshot (before tip), direction of the books' move from window to close. Books: paired (same book, same line, both captures). PROB n = mean de-vig probability change of at least n points at the app's close line. App line unchanged. Alternates (goblin/demon) excluded. Break-even from `research_x2_pricing.breakeven`, 3-pick, adjusted by real multipliers; Underdog default-priced rows excluded in "UD priced". 95% intervals are day-block bootstrap. Void = did not play; pushes excluded.

Funnel for moves of 3+ points (pooled): PrizePicks 13,406 = app unchanged 3,505, app moved 6,985, line gone 2,916. Underdog priced 12,123 = 7,109 / 1,976 / 3,038. Betr 7,059 = 1,789 / 3,793 / 1,477.

## 3. Signal by app and season (PROB3)
| App, season | Legs (a day) | Hit % [95%] | BE % | ROI % [95%] | Fair % | vs quiet | vs same price [95%] | Placebo mean/p95 |
|---|---|---|---|---|---|---|---|---|
| PP 24-25 | 1032 (4.9) | 54.1 [50.6,57.2] | 55.0 | -1.7 [-8.0,3.9] | 52.2 | +3.3 | +1.8 [-1.5,4.9] | 50.6/52.8 |
| PP 25-26 | 2447 (11.7) | 54.8 [52.5,57.1] | 55.0 | -0.3 [-4.6,3.7] | 52.1 | +4.4 | +2.6 [0.2,4.7] | 50.6/52.2 |
| Betr 25-26 | 1605 (9.1) | 54.5 [51.9,57.3] | 55.0 | -0.9 [-5.6,4.0] | 51.7 | +4.7 | +3.5 [0.9,6.2] | 50.2/52.1 |
| UD priced 24-25 | 3042 (14.4) | 54.7 [52.5,56.8] | 55.9 | -2.0 [-5.9,1.8] | 53.1 | +4.6 | +1.2 [-0.9,3.3] | 50.0/51.5 |
| UD priced 25-26 | 3921 (18.6) | 54.5 [52.8,56.3] | 59.1 | -7.6 [-10.6,-4.7] | 53.1 | +4.5 | +1.2 [-0.5,2.9] | 50.5/51.8 |
| UD incl default 24-25 | 4638 (21.9) | 54.4 [52.7,56.0] | 55.1 | -1.2 [-4.4,1.8] | 52.5 | +4.3 | +1.7 [0.0,3.3] | 50.2/51.5 |
| UD incl default 25-26 | 6236 (29.6) | 54.0 [52.5,55.3] | 57.1 | -5.1 [-7.8,-2.7] | 52.5 | +4.0 | +1.4 [0.0,2.8] | 50.3/51.3 |

Random direction on the same legs: ROI -7.8 to -12.3%. Quiet-leg over rate 47.5-48.8%.

Other definitions, pooled, hit % / ROI %:
| Rule | PrizePicks | Underdog priced | Betr |
|---|---|---|---|
| PROB2 | 52.6 / -4.3 | 53.7 / -5.7 | 53.2 / -3.3 |
| PROB3, 2+ books | 54.8 / -0.3 | 54.5 / -5.5 | 53.9 / -2.0 |
| PROB5 | 55.9 / +1.6 [-8.0,10.6], n=497 | 55.1 / -6.4, n=2287 | 54.2 / -1.5, n=238 |
| Line move 0.5 | 52.5 / -4.7 | 55.2 / -3.5 | 52.6 / -4.4 |
| Line move 1.0 | 52.4 / -4.7 | 57.9 / +1.1 [-4.4,6.4] | 52.6 / -4.3 |
| 2+ books agree | 52.7 / -4.3 | 52.7 / -6.6 | 52.1 / -5.3 |
| Mirror: app moved, books quiet (fade app) | 52.3 / -4.9 | 56.6 / -8.7 (BE 62.0) | 51.2 / -6.9 |
| App moved less than books (0.5 lag) | 52.5 / -4.7 | 53.5 / -10.5 | 50.5 / -8.2 |

PROB5 against same-price quiet legs: about 0 (PP 0.0, UD +0.3). Larger moves add fair price, not extra edge.

Splits (side, prop, move size, lead time, window-to-close gap, half season): no split is positive with an interval above zero in both seasons. Cells positive in both seasons (PP pts_ast, PP gap 3-6h, PP assists on PROB2/LINE0.5, UD points) have intervals spanning zero and come from about 1,500 split rows, so they are expected by chance. Close lead is 33-36 minutes for almost all legs, so lead time cannot be studied.

## 4. Robustness
- Leave one book out (8 books), PROB3: PP 52.6-54.9 per season, Betr 53.3-55.0, UD 53.5-54.7. No single book carries it.
- Single book only (DK, FD): weaker, PP 51.5-53.2.
- 3 and 4 books required: PP 2025-26 rises to 56.9/56.2 but 2024-25 falls to 52.1/50.5. Not stable.
- Bovada mislinked combo markets (X2_PMKT_AUDIT) are in 2026-27 ParlayAPI rows, outside this test; dropping Bovada changes little.
- Line still offered at close: built in (the bet is placed there). Whether the feed line was really placeable is not verifiable.
- Closing-line value: not measurable; no capture after close.

## 5. Slips (diagnostic only; the signal did not pass)
One leg per game/team/player, one leg per player per day. "Same capture" is executable; "any time" pairs legs across different tip times and is an upper bound.

PROB3, same capture:
| App, season, size | Slips (a day) | ROI % [95%] | Losing days | Longest losing streak | Max drawdown (units) | Drought |
|---|---|---|---|---|---|---|
| PP 24-25 2-pick | 118 (0.56) | -26 [-50,1] | 45/65 | 8 | 38 | 8 |
| PP 25-26 2-pick | 329 (1.57) | -16 [-30,-1] | 64/107 | 10 | 53 | 6 |
| PP 24-25 3-pick | 15 (0.07) | -60 [-100,38] | 11/12 | 8 | 11 | 8 |
| PP 25-26 3-pick | 71 (0.34) | +27 [-19,72] | 26/40 | 5 | 7 | 5 |
| Betr 25-26 2-pick | 215 (1.22) | -23 [-38,-8] | 48/79 | 6 | 51 | 4 |
| Betr 25-26 3-pick | 33 (0.19) | +24 [-42,94] | 14/21 | 5 | 7 | 5 |
| UD 24-25 2-pick | 361 (1.70) | -11 [-26,4] | 60/97 | 9 | 50 | 3 |
| UD 25-26 2-pick | 492 (2.33) | -20 [-32,-7] | 76/121 | 10 | 100 | 8 |
| UD 24-25 3-pick | 71 (0.34) | -2 [-43,39] | 28/40 | 6 | 14 | 6 |
| UD 25-26 3-pick | 109 (0.52) | -24 [-55,10] | 31/41 | 10 | 32 | 7 |

Any time (upper bound), PROB3: 2-pick ROI -8 to -13% everywhere. 3-pick PP +16 [-16,50] and +4 [-17,23], Betr -0.4, UD -7 and -16. LINE0.5 slips and default-included Underdog are in the results table; none is positive with an interval above zero.

## 6. Sample needed
Legs for 95% confidence (two-sided) and 80% power against break-even 55.03%: true hit 58% about 2,200; 57% about 4,900; 55.9% (observed PP PROB5) about 25,600, roughly 100 seasons at 1.2 legs a day. The PROB3 point estimates are below break-even, so more data would not show profit unless the truth differs from them. The PP PROB3 upper bound (56.4%) already argues against an edge larger than about 1.4 points.

## 7. What live measurement would need (proposal only, nothing changed)
- A second sportsbook prop capture per tip slot at about T-35, saved under a new label (never 'window', which it would overwrite), with the app boards read at the same moment. The existing close capture fires once, at first tip minus 25, and takes apps only, so later tip slots would be hours earlier than the history.
- Cost: the capture_odds_props comment says 21 Odds API credits per game live, about 170 on an 8-game night, about 26,000-28,000 per season (1,230-1,330 games). Credit balance not checked.
- Recommendation: do not spend credits on this alone. If a close sportsbook capture is added for other reasons (for example CLV), log this signal forward with no stake.

## Measured, assumed, not verified
- Measured: everything in the tables above, from stored snapshots and box scores.
- Assumed: the close-snapshot app line could be bet; DFS feed lines are not stale; Underdog 2024-26 graded against today's 3.5x table (the old 3x table raises break-even); a second capture costs the same as the documented live rate.
- Not verified: placeability, CLV, any 2026-27 performance, true sharp books (Pinnacle, Circa), Pick6/Sleeper/Fliff, news timing inside the window-to-close gap. Many rules and splits were tried with no multiple-testing correction.
