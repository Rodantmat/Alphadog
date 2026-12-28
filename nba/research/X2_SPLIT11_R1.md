# X2 SPLIT11 R1 - when books split on a line, does WHICH book matter? (2026-12-28). Research only, nothing changed live.

**Verdict: NO GAIN. Gate failed (no log loss gain in every test period), so the six live sets were NOT re-ranked.**

## Method (rules written before reading outcomes)
- Legs: 782,980 graded main-line leg-sides with f2.1 p_win (OFFER11 extract). 8 books, window main lines. 83.5% have book lines, 39.3% sit on a split.
- Book reliability when off the median: share of times the actual landed on its side, minus the all-books rate for that side and stat family, shrunk (m=500) to the book, then to zero. Prior seasons only.
- p_win as logit offset + app-side intercepts + L2 (lambda 10). M0 intercepts. M1 any split (no book names). M2 (primary) M1 + reliability-weighted median and signed skill. M3 M1 + one term per book. M2app = M2 fitted per app.
- Test A = Feb-Jun 2025 (fit on earlier 2024-25), B = 2025-26 (fit 2024-25), C = 2026-27 (fit both earlier).
- Actuals: player_game_log (88.6% of 392k book player-stats matched). Null: 200 shuffles of which book owns which line within each player-stat.

## Log loss change vs live p_win (x 0.0001, NEGATIVE = better) [95%, day-clustered]
| model, legs | A | B | C |
|---|---|---|---|
| M0 all | +0.3 [-4.2,+4.4] | -0.6 [-2.1,+0.9] | -0.3 [-1.5,+0.9] |
| M1 all | +0.0 [-4.6,+4.2] | -1.0 [-2.4,+0.4] | +0.0 [-1.2,+1.2] |
| M2 all | +1.0 [-4.4,+6.0] | -0.4 [-2.0,+1.2] | +0.1 [-1.2,+1.4] |
| M3 all | +0.5 [-4.4,+5.3] | -0.7 [-2.2,+0.7] | +0.4 [-1.1,+1.8] |
| M2app all | +1.7 [-3.9,+7.1] | -0.4 [-2.0,+1.1] | +0.0 [-1.2,+1.3] |
| M1 split legs | +2.3 [-4.0,+8.5] | -1.3 [-2.8,+0.2] | +0.0 [-2.5,+2.6] |
| M2 split legs | +5.1 [-3.9,+13.5] | +0.0 [-2.7,+2.3] | +0.2 [-2.2,+2.8] |
| M3 split legs | +4.0 [-4.2,+11.8] | -1.0 [-3.0,+0.9] | +1.2 [-2.3,+5.0] |

Base log loss about 0.685-0.692, so every change is near zero. Calibration error on split legs, p_win -> M2: A .53 -> .80, B .38 -> .38, C .26 -> .35 points. Slope p_win 1.31 / 1.09 / 1.01, M2 .71 / .84 / 1.00.

## Which books (key test)
- Gain of M2 over M1 (any split): -0.35 (B+C), -0.43 (A+B+C), i.e. WORSE. Shuffled labels average -0.75 / -0.86; p = .14 / .10. M3: p = .23 / .22. Split legs only: p .10-.21. True names hurt less than random names, but they do not help, and this is not significant.
- Book skill does not persist. Points of accuracy above the side base rate when off the median:

| season | FanDuel | DraftKings | BetMGM | Caesars | BetOnline | Bovada | BetRivers | Fanatics |
|---|---|---|---|---|---|---|---|---|
| 2024-25 | +1.1 | +0.7 | -1.2 | -1.1 | +0.8 | -0.8 | +0.8 | -0.3 |
| 2025-26 | +0.5 | +0.1 | -0.1 | +0.3 | -0.9 | +0.1 | -0.1 | -0.2 |
| 2026-27 | -0.1 | +0.6 | +1.1 | +2.1 | -1.7 | -1.1 | -0.3 | +0.8 |

Correlation of the eight between seasons: -0.18 (24-25/25-26), +0.53 (25-26/26-27), -0.54 (24-25/26-27).

## The lead itself
Hit rate minus p_win on split legs, points (app line at the side-best / side-worst of the books): 2024-25 +0.7 / -1.0, 2025-26 +0.5 / -1.4, 2026-27 +1.1 / -0.8. The direction repeats; the size (1-2 points) is too small to move log loss measurably, with or without book names.

## Quote times
- No per-book last-update time is stored, so "stale after news" cannot be tested directly.
- 2024-25 and 2025-26: one window snapshot per day for apps and books, about 22:40 UTC, roughly 85 minutes after today's live pick time (history is fresher than live). 2026-27: about 21:20 UTC. 2026-12-16 had a later window pull (02:18): books dropped that day. close never used.
- Stale proxy: drop a lone outlier (one book against 3+ identical). M2 vs p_win: all +1.8 / +0.3 / +0.1, split +7.2 / +1.6 / +0.6. No better; M2 worse than M1 in all three.

## Not proven / limits
- Not proof that books are equal: effects under about 0.0002 in log loss are below resolution here.
- Lines only; each book's price at the line was not used. No slip-level test (gate).
- 10 fit variants (5 models x all quotes / lone outlier removed). No database tables written. Scripts stay in scratch r11/split (research_x2_split11.py, local replay); only this doc is pushed.
- Hand checks vs player_game_log: T. Murphy P+R 30 (U27.5 lost), R.J. Barrett PRA 19 (O23.5 lost), D. Booker P+R 25 (U26.5 won): all match.

## Best untested idea
Store each book's last_update time in the forward collection (if the feed we already pull returns it, no new cost; needs owner approval, it touches production). Then "stale after news" can be tested on forward data.
