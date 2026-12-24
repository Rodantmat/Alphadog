# X2 TIMING R1: entry time, cross-app divergence, stale lines (2026-12-23)

Script: nba/research_x2_timing.py. Full run: nba-research-run.yml, run 51492669071 (X2_WRITE=1, 100 placebo draws).
Table: nba_research.x2_timing_legs (644,563 rows, 89 MB; one row per date, app, player, prop; main lines only; _m/_w/_c = morning/window/close).
Research only. No live code touched.

## Verdict
- Entering earlier or later does NOT help. On legs offered at every time, flat ROI is the same at morning, window and close
  (PrizePicks -9.1 to -9.4%, Underdog -6.4 to -6.5%, Sleeper -11.2 to -11.3%, Betr -8.4%).
- No early (morning) app x side x prop cell is positive in EITHER half of 2026-27 (68 cells with n>=100 in both halves).
- Beating the close is associated with winning (line moved for you: hit 54-59%; against: 40-46%), but that is hindsight. Flat ROI
  of the moved-for legs runs from -10% (multiplier apps) to +6%, and no tradable rule below finds those legs reliably enough.
- Cross-app divergence carries real information (far above the shuffled placebo) but not enough to pay the vig.
- Of 136 rule cells testable in both 2025-26 and 2026-27, 2 are positive in both, both Underdog DIV1.0 at close, with
  2025-26 at +0.1%. Treat as noise.

## Coverage (measured)
| period | apps with 2+ snapshots per day | snapshots, median minutes before tip | sharp odds at entry |
|---|---|---|---|
| 2024-25 (213 days) | PrizePicks, Underdog | window 149, close 34 | window and close |
| 2025-26 (177-211 days) | PrizePicks, Underdog, Betr | window 174-179, close 34 | window and close |
| 26A Oct 20-Nov 8 (19 days) | PrizePicks, Underdog, Sleeper | morning ~526, window ~220, close ~108 | window only |
| 26B Nov 9-Dec 22 (41 days) | PrizePicks, Underdog, Sleeper | morning ~497, window ~217, close ~80 | window only |

- No morning snapshot exists for 2024-25 or 2025-26. No 8h/4h/2h/1h ladder exists in any season; only these labels.
- Betr 2026-27 and Fliff pick'em have the window snapshot only: excluded from timing, included in window divergence.
- Sleeper has no history before 2026-27. 'routine' (previous day) captures are too sparse and were not used.
- nba_research.x_board_hourly has hourly boards for only about 5 days (Dec 19-23): too few to test.
- Share of app lines that changed: window->close 17-24% (2024-26), 7-12% (2026-27); morning->close 19-25% (2026-27).
- Grading check: on 5 sample dates, lines and outcomes match nba_research.x2_legs (stat mismatches 0; lines identical for
  PrizePicks, Underdog, Sleeper; Betr 1878 of 1904, several main lines).

## Method and assumptions
- One capture per (date, app, label), strictly before the leg's tip. Lines of at most 30 minutes apart form the "other apps" consensus (median).
- Sharp p = mean two-way devig at the exact line, books' same-label capture, not stamped later than entry + 5 min.
- Break-even: PrizePicks 55.03, Betr 54.25, Underdog 53.45 / multiplier, Sleeper and Fliff 1 / stored multiplier.
  DEVIATION: the flat Fliff 55.56% is correct only for a 1.80 quote; Fliff quotes run 1.45-2.40, so the stored one is used.
- "underdog" = multiplier exactly 1. "underdog_priced" = every main line with multiplier 0.75-1.25, priced with it. In 2026-27
  most Underdog main lines carry a multiplier below 1, so the strict set is small (n about 100-200 per rule).
- Intervals are day-clustered 95%. 804 rule cells were evaluated: expect some lucky ones.
- Slips: legs from the SAME capture only, distinct games, one leg per player per day, max 3 a day. 2024-26 close captures are
  per tip slot, so same-time pairs are rare and close-time slip counts are very small.
- Assumed, not verified: the captured line was actually available to place; app limits or void rules beyond DNP/push;
  Underdog 2024-25 "multiplier 1" is a feed default, not a quote.

## Rules tested
DIV x = app line at least x from the other apps' median, bet the favourable side (x = 0.5/1.0/1.5; /2apps = two or more apps).
STALE x = app line unchanged between two times while other apps moved x. SHARPMOVE3 = line unchanged, sharp p moved 3+ points.
SHARP+m = sharp p >= break-even + m. Also a walk-forward (side x prop x time) cell selector. All splits by side and prop group.

## Best rule per app, chosen on the earliest period with 150+ legs, then followed forward
random = same legs entered at a random offered time; placebo = outcomes shuffled inside date x prop x side (mean / 95th pct).

| app, rule | period | legs | hit | BE | flat ROI | random | placebo |
|---|---|---|---|---|---|---|---|
| PrizePicks SHARP+0 close | 2024-25 (train) | 211 | 57.8 | 55.0 | +5.1 +-13.9 | +3.1 | -9.4 / +0.8 |
| | 2025-26 | 477 | 55.1 | 55.0 | +0.2 +-9.0 | -0.8 | -8.7 / -2.1 |
| | 26A, 26B | none (no close sharp odds) | | | | | |
| PrizePicks DIV1.5 close | 2024-25 (train) | 220 | 56.8 | 55.0 | +3.2 +-14.6 | +3.1 | -9.8 / -0.8 |
| | 2025-26 | 165 | 61.8 | 55.0 | +12.3 +-13.5 | +9.9 | -10.7 / +0.2 |
| | 26A | 16 | 37.5 | 55.0 | -31.9 | -32.8 | -12.0 / +24.9 |
| | 26B | 79 | 51.9 | 55.0 | -5.7 +-22.2 | -7.2 | -11.2 / +5.8 |
| Underdog SHARP+2 close | 2024-25 (train) | 359 | 58.8 | 53.4 | +10.0 +-10.2 | +6.7 | -2.1 / +5.3 |
| | 2025-26 | 294 | 51.7 | 53.4 | -3.3 +-11.9 | -5.5 | -7.9 / -0.1 |
| Sleeper DIV1.0 window, 2 apps | 26A (train) | 303 | 54.5 | 59.0 | -7.6 +-10.9 | -8.2 | -17.1 / -9.7 |
| | 26B | 634 | 50.9 | 59.5 | -14.2 +-7.6 | -14.6 | -17.4 / -12.0 |
| Betr SHARPMOVE3 window->close | 2025-26 (train) | 1493 | 55.1 | 54.3 | +1.6 +-5.1 | +1.6 | -8.1 / -4.6 |
| | 26A, 26B | none (window only) | | | | | |
| Fliff DIV0.5 window | 26A (train) | 582 | 53.4 | 59.4 | -9.8 +-10.3 | -9.8 | -16.8 / -12.4 |
| | 26B | 1880 | 54.1 | 59.7 | -9.3 +-4.8 | -9.3 | -16.9 / -14.3 |

### Slips for those rules (ROI % / slips per day / losing days / longest losing streak days / max drawdown units / drought days)
| app, rule | period | 2-pick | 3-pick |
|---|---|---|---|
| PP SHARP+0 close | 2024-25 | -11.8 / 0.08 / 7 / 5 / 5.0 / 5 (17 slips) | -100 (3 slips) |
| | 2025-26 | -1.2 / 0.20 / 20 / 9 / 11.0 / 9 (41) | -66.7 / 0.04 / 8 / 8 / 8.0 / 8 (9) |
| PP DIV1.5 close | 2024-25 | -100 (5) | -100 (1) |
| | 2025-26 | +20.0 (10) | -100 (2) |
| | 26A | -25.0 (4) | none |
| | 26B | +1.8 / 0.68 / 13 / 5 / 5.0 / 5 (28) | +50.0 (10) |
| UD SHARP+2 close | 2024-25 | +5.0 / 0.09 / 11 / 5 / 6.5 / 5 (20) | none |
| | 2025-26 | +0.0 (14) | +75.0 (2) |
| Sleeper DIV1.0 window 2 apps | 26A | -19.3 / 2.63 / 13 / 5 / 9.6 / 3 (50) | -30.3 / 2.16 / 12 / 3 / 12.4 / 3 (41) |
| | 26B | -20.7 / 2.76 / 31 / 8 / 24.3 / 3 (113) | -21.0 / 2.39 / 25 / 10 / 28.1 / 7 (98) |
| Betr SHARPMOVE3 | 2025-26 | -24.4 / 0.94 / 48 / 12 / 42.8 / 6 (167) | +53.7 (27) |
| Fliff DIV0.5 window | 26A | -41.9 / 2.77 / 9 / 5 / 15.4 / 3 (36) | -15.9 / 2.54 (33) |
| | 26B | -7.5 / 3.00 / 22 / 4 / 17.7 / 3 (123) | -50.9 / 2.71 / 28 / 10 / 56.5 / 6 (111) |

Slip ROIs on fewer than about 100 slips are noise in either direction.

## Other results worth knowing
- SHARPMOVE3 window->close (line stuck, sharp moved): Underdog +2.3 (n=847, 2024-25) and +3.3 (n=1092, 2025-26), PrizePicks -4.9 and +1.9,
  Betr +1.6 (2025-26). Intervals +-5 to 7 include zero. It is the best lead here and CANNOT be tested in 2026-27 because the
  books are captured at the window only. Slips were not built for the Underdog version.
- PrizePicks divergence by period, window 0.5: -6.3, -4.8, -6.6, -4.1. Underdog: -3.8, -0.3, -13.5, -9.2.
- Underdog (priced) and Sleeper lower the multiplier on the divergent side (break-even 60-70% on big gaps): the gap is already priced.
- STALE rules from the morning: all negative on PrizePicks and Sleeper; small strict-Underdog positives have n<=42.
- Walk-forward cell selector: no app x time is positive beyond noise (best Underdog window 2025-26 +0.6 +-6.0, n=1160).

## Positive cells in both 2025-26 and 2026-27 (2 of 136)
| cell | 2024-25 | 2025-26 | 26A | 26B | 2026-27 |
|---|---|---|---|---|---|
| Underdog DIV1.0 close, Unders | +2.6 (n=1080) | +0.1 (1396) | +13.9 (46) | -0.0 (58) | +6.1 +-17.6 (104) |
| Underdog DIV1.0 close, 2 apps | - | +0.1 (1142) | +8.2 (64) | +13.8 (74) | +11.2 +-14.1 (138) |
Not evidence of an edge.

## What would make this testable
Capture sharp books at the close and morning labels in 2026-27 (they are window only today). That is the one missing input for
the SHARPMOVE and close-time SHARP rules. Any change to capture is a live-pipeline change and is the owner's call.
