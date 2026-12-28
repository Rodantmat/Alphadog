# X2 OFFER11 R1 - does the MENU carry information? (2026-12-28). Research only, nothing changed live.

**Verdict: NO GAIN. Nothing to adopt.** One weak paper lead on the Sleeper fallback set.

## Method (pre-registered before reading outcomes)
- Legs: x2_legs main lines (not alt, not late, playable; 2026-27 side_status=1, special 0/3), apps PP, Underdog, Sleeper, Fliff, Betr. 782,980 graded leg-sides with f2.1 p_win. Voids excluded.
- Books: board_snapshots 'window' label, one main line per book (price closest to even) for FanDuel, DraftKings, BetMGM, Caesars, BetOnline, Bovada, BetRivers, Fanatics. Name match about 92%.
- History features use prior dates only, same season.
- Screen: residual hit - p_win, cell vs rest of same app and side, day-clustered z. Pass = |z|>=2 in first period, |z|>=1.65 in second (where three seasons), same sign everywhere. Periods 2024-25 / 2025-26 / 2026-27; Sleeper and Fliff: before / from 2026-11-20.
- Slips: same builder and caps (research_x2_slate8, 100 pairings). Overlays veto or promote (within top 30) the flagged legs. 26-27 = the six live sets; earlier seasons = the two Underdog sets.

## Screen (115 cells, 1 passed; shuffle within day: chance of >=1 pass = 0.20)
| hypothesis | result |
|---|---|
| H1 few/many apps, few/many books | no pass; signs flip |
| H2 first 3 listings, rarely listed, short/long list | no pass |
| H3 stat added for the player (listed <=20% of last 10) | Sleeper Under +6.0 / +2.8 pts (z 3.6 / 2.0), the one pass. Underdog +2.1/+0.5/+1.1. PrizePicks nothing |
| H3 usual stat removed | no pass |
| H4 whole line, rounding of a non-half median | no pass (single periods only, signs flip on Sleeper/Fliff) |
| H4 books split, app at side-best vs side-worst line | consistent sign on all apps (e.g. PP Under side-worst -1.2/-1.8/-2.4; UD -1.1/-3.0/-2.2) but misses the first-period bar; this is the generic cross-book gap (XAPP9), not new |
| H5 app leaves its usual book | UD favourable +1.6/+3.4/+1.0; with line = book median only +1.4/+3.9/+0.9 (z .8/2.6/.4): no pass |
| H6 position inside a multiplier step | no pass; UD has one season of real multipliers |

Usual source in 2026-27: Underdog follows FanDuel (threes: Caesars); PrizePicks Caesars (points), BetOnline (assists, PRA, rebounds, threes); Sleeper and Fliff mostly Caesars (PRA: FanDuel); Betr Caesars / BetOnline. Two-decimal floor of a 2-pick payout is under 0.5% and was not tested as a pairing rule.

## Slip overlays (6 pre-named, all pools at once)
Pooled three seasons, live ROI 22.4, losing days 51.6%, max drawdown $121:
| overlay | ROI | change [95%] | losing % | DD $ | verdict |
|---|---|---|---|---|---|
| promote line better than usual book | 24.4 | +2.0 [-2.9,+7.0] | 52.0 | 117 | NO GAIN (p .12) |
| veto low in multiplier step | 22.5 | +0.1 [-0.0,+0.2] | 51.6 | 120 | NO GAIN |
| veto line worse than usual book | 21.9 | -0.5 [-2.7,+1.8] | 51.1 | 128 | NO GAIN |
| veto side-worst of split books | 20.6 | -1.8 [-4.3,+0.7] | 52.4 | 133 | NO GAIN |
| promote side-best of split books | 19.6 | -2.9 [-10.0,+4.5] | 53.1 | 110 | NO GAIN |
| promote added stat | 16.4 | -6.0 [-11.9,-0.3] | 52.8 | 106 | NO GAIN (worse) |

2026-27, six live sets (live 28.9 ROI, 38.0% losing days, DD $105, 10.2 slips/day): better-than-usual 31.3 (+2.4 [-4.5,+9.7]), 37.0%, $103; all others 23.7 to 29.0.

Sleeper S1 fallback with "promote added stat": 2026-27 ROI 1.2 to 8.8 (+7.7 [+0.3,+15.5]), losing days 51.9 to 48.4%, DD $92 to $75, 2.9 slips/day. At 30 pairings: first half 14.3 to 25.0, second 1.4 to 3.9, shuffle p .096. About 42 overlay-by-set reads were made. PAPER at most.

## Not proven / limits
- No overlay clears an interval above zero on the live sets. Sleeper, Fliff: one season.
- Scripts ran locally (scratch r11/offer: parse.py, feat.py, screen.py, null.py, cond.py, ov.py, run.py, null2.py); only this doc is pushed. No database tables written.
- Hand checks: A. Wiggins steals U0.5 10-29 (0 steals, win), D. Sabonis threes U0.5 11-25 (1, loss), M. Turner steals U0.5 11-25 (1, loss) match box scores. A Q1 leg could not be checked: player_period_log has no rows for 12-17.

## Best untested idea
When books split, use WHICH books sit on each side (usual source vs the rest) as a p_win input and test walk-forward on log loss; the split residual is z 3-4 in 2025-26, so f2.1 seems to under-use it.
