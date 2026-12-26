# X2 PMKT7 R1: prediction markets (Kalshi, Polymarket) as a free price anchor

Written 2026-12-26 about 10:55 UTC. NBA only, back data only. Script: nba/research_x2_pmkt7.py. Tables: nba_research.x2_pmkt7_px (quotes), nba_research.x2_pmkt7_res (all result cells). Numbers below are from eval run 51936038191 (10:43 UTC): 2025-26 = 125-127 leg days (from 2026-01-16), 2026-27 = 46 days (10-20 to 11-02 not yet loaded).

## Verdict
- Nothing here is electable. No Kalshi-ranked leg list or slip clears the ROI bar in both seasons with an interval above zero.
- Kalshi is free, keyless, tight and covers 30-62% of our 2026-27 leg-sides. As a probability it is about as good as the sportsbook mean and f2.1 (tiny edge over the book, none over f2.1). Blending it in does not help out of sample.
- Polymarket: too thin, no bid/ask history. Not backfilled, not tested.
- No production change. At most an optional shadow column.

## Source facts
- Kalshi trade-api v2 (api.elections.kalshi.com): markets, historical markets, 1-minute candlesticks with bid/ask. Series KXNBAPTS/REB/AST/3PT/STL/BLK/STOCK(S), PRA (2026-27 only). PR/PA/RA listed no markets. Player props exist from 2026-01-16; none for 2024-25.
- Markets open the night before the game. DNP settles to a "fair price".
- Rate limits for keyless calls are separate and unpublished (https://docs.kalshi.com/getting_started/rate_limits). At 12 req/s about half got 429; 4 req/s was used. A Kalshi developer agreement exists and was NOT read; Polymarket terms were not read.
- Monthly median volume: points 786 to 31k contracts, rebounds/assists about 300-4600, steals/blocks thin.
- Polymarket spot checks: 2026-01-15 about $1-11k total volume per prop type per game; 2026-12-25 MIA-BOS points volume about $818, rebounds 0, bid 0.10 / ask 0.54. Its coverage by app/prop was NOT measured (probe loop stuck).

## Method
Mid = (bid+ask)/2, spread <= 0.20, quote at min(board+10 min, tip-60 s). Board time = median snapshot of the date's legs (median 14:41 PT in 2025-26, 13:21 PT in 2026-27). Where our line is not a listed strike: interpolation on probit against sqrt(strike), bracketed only, never extrapolated.

## Coverage (share of leg-sides with a price; exact / ladder)
| Season | App | Any | Exact | Ladder | Median spread | Median last-trade age |
|---|---|---|---|---|---|---|
| 2025-26 | PrizePicks | 13.7% | 7.0 | 6.7 | .03 | 26 min |
| 2025-26 | Underdog | 14.3% | 7.5 | 6.8 | .03 | 24 |
| 2025-26 | Betr | 16.5% | 9.2 | 7.3 | .03 | 25 |
| 2026-27 | PrizePicks | 29.9% | 9.1 | 20.8 | .01 | 45 |
| 2026-27 | Underdog | 47.5% | 26.4 | 21.1 | - | 57 |
| 2026-27 | Sleeper | 47.9% | 27.2 | 20.7 | - | 58 |
| 2026-27 | Fliff | 61.8% | 35.2 | 26.7 | - | 59 |
| 2026-27 | Betr | 29.7% | 11.4 | 18.3 | - | 45 |

- Median quote age before the cut: 2 min. Share of ALL leg-sides that had a price and had also traded before the cut (2025-26 / 2026-27): PP 13/26%, UD 13/38%, Sleeper -/39%, Fliff -/50%, Betr 15/26%. Of quote rows, 17% (2025-26) / 26% (2026-27) never traded before the cut. A '-' in the spread column means not transcribed (stored in section cover).
- 2026-27 by prop: rebounds 94%, assists 95%, threes 91%, points 90%, PRA 87%, blocks 86%, steals 79%, stocks 28%; 0% for two-stat combos, fantasy, quarter/half, attempts.
- 2025-26 by prop: assists 44%, rebounds 42%, points 39%, threes 31%, blocks 13%, steals 8%.
- Because the combined first-look share was above 15% in 2026-27, the test went ahead.

## Interpolation check (leave-one-strike-out mean absolute error, sqrt / linear)
points .0157/.0177; rebounds .0143/.0202; assists .0151/.0238; threes .0107/.0187; steals .0169/.0315; blocks .0179/.0273; PRA .0126/.0134.

## (a) Calibration (log loss, lower is better)
| Sample | Kalshi | Book mean | f2.1 |
|---|---|---|---|
| test half (from 2026-04-21, n=24,066) | .68109 | .68178 | .68134 |
| 2025-26 (n=6,817) | .69259 | .69188 | .69094 |
| 2026-27 (n=22,829) | .68050 | .68127 | .68095 |

Test half, Kalshi minus book -0.0007 [-.0013, -.0001]; minus f2.1 -0.00025 [-.0009, .0005]. All sources over-predict Overs. Where Kalshi is 4+ points above the book on the Over, the Over hit 59.8% (n=107; book 50.9%, Kalshi 56.1%); where 4-8 points below, 43.2% (n=937).

## (c) Blend
Fitted on the first half, scored on the second: every recalibration and blend is worse than raw Kalshi or f2.1 (f2.1+book+Kalshi .68212). Dev-half Kalshi weight was negative (-0.20).

## (b) Flat legs, top 10 per day per app by edge (ROI %, 95% day-clustered interval)
| App, season | Kalshi | f2.1 | Book | Random priced |
|---|---|---|---|---|
| PP 25-26 | -4.9 [-10.2, 0.2] | -0.7 | -4.8 | -8.3 |
| PP 26-27 | -0.2 [-8.7, 8.1] | +2.8 | +2.0 | -8.4 |
| UD 25-26 | -6.8 [-12.3, -1.6] | 0.0 | -2.6 | -6.6 |
| UD 26-27 | -10.1 [-20.5, 0.6] | -22.0 | -14.5 | -13.3 |
| Sleeper 26-27 | -4.3 [-11.4, 2.7] | -9.7 | +1.3 | -10.5 |
| Fliff 26-27 | -5.0 [-12.9, 2.2] | -4.7 | -4.9 | -8.8 |
| Betr 25-26 | -5.0 [-10.7, 0.3] | +1.1 | -6.1 | -8.7 |
| Betr 26-27 | -1.2 [-10.0, 7.8] | +2.8 | -9.5 | -11.1 |

- Top 5 and top 20: same picture. LESS beats MORE everywhere and both are negative.
- Kalshi top 10 minus f2.1 top 10: no app is better in both seasons.
- Wider spread filter, quote at board, exact strikes only, linear interpolation: no setting turns positive with an interval above zero.
- By month (Kalshi top 10): positive months are scattered (PP Jan +13.0 and May +1.4 in 2025-26, Dec +7.9 in 2026-27; UD Jan +5.9; Betr Jan +2.9; Sleeper Dec +3.1; Fliff Dec +3.5); the rest are negative.
- Edge-above-zero subsets: Betr 26-27 +10.6 (n=149) but 25-26 -11.4. PrizePicks 25-26 MORE +27.8 [4.5, ..] on 42 legs, not repeated in 2026-27.

## Cells with a lower bound above zero
Out of 3,227 flat, 420 slip and 108 paired rows. In the main setting: 56 flat cells, all of them edge-above-zero subsets of 1-42 legs, or the single month March 2026 (Underdog blend, +11.6, 310 legs). Two slip cells, each with 2 slips. None holds in both seasons; this is what that many tries produces by chance.

## (d) Slips, Kalshi ranker (one per day per app and structure; PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2)
Columns: ROI %, profit, max drawdown, longest run of losing days, drought days, % losing days, slips. A dash means not transcribed here; every cell is in x2_pmkt7_res section slip.

| App / structure | Season | ROI [95%] | Profit | Max DD | Losing run | Drought | Losing days | Slips |
|---|---|---|---|---|---|---|---|---|
| PP power2 | 25-26 | -3.8 [-30, 24] | -$20 | $90 | 7 | 12 | 63% | 105 |
| PP power2 | 26-27 | -8.7 | -$20 | $50 | 4 | 7 | 65% | 46 |
| PP power3 | 25-26 | +12.1 [-31, 58] | $55 | $75 | 12 | 12 | 79% | 91 |
| PP power3 | 26-27 | -12.2 | -$25 | $75 | 14 | 14 | 83% | 41 |
| PP power4 | 25-26 | +1.3 | $5 | $170 | 31 | 31 | 88% | 77 |
| PP power4 | 26-27 | -21.6 | - | $85 | 17 | - | 89% | 37 |
| PP flex3 | 25-26 | -1.1 | -$5 | $60 | 5 | 12 | 43% | - |
| PP flex3 | 26-27 | -4.9 | - | $40 | 3 | 14 | 39% | - |
| PP flex4 | 25-26 | +5.2 | $20 | $73 | 6 | - | 57% | - |
| PP flex4 | 26-27 | +5.4 [-39, 58] | $10 | $35 | 6 | 6 | 51% | - |
| UD power2 | 25-26 | +9.8 [-21, 40] | $21 | $17 | 6 | 10 | 63% | 107 |
| UD power2 | 26-27 | -0.5 | $0 | $28 | 8 | - | 68% | 38 |
| UD flex3 | 25-26 | +8.2 | - | $17 | 4 | - | - | - |
| UD flex3 | 26-27 | -24.5 | - | $22 | - | - | - | 31 |
| UD flex4 | 25-26 | -5.7 | - | $32 | - | - | - | - |
| UD flex4 | 26-27 | -50.2 | - | $37 | 11 | - | 84% | 25 |
| Sleeper power2 | 26-27 | -30.9 | -$71 | $94 | 9 | 10 | 76% | 46 |
| Sleeper power3 | 26-27 | -56.7 [-92, -9] | - | - | - | - | - | 41 |
| Sleeper power4 | 26-27 | -11.1 | - | - | - | - | - | 37 |
| Sleeper flex3 | 26-27 | -34.4 [-62, -3] | - | - | - | - | - | - |
| Sleeper flex4 | 26-27 | -4.4 | - | - | - | - | - | - |
| Fliff power2 | 26-27 | -15.3 | - | $113 | 7 | - | 67% | - |
| Fliff power3 | 26-27 | -11.1 | - | $200 | 20 | - | - | - |
| Fliff power4 | 26-27 | -8.4 | - | $230 | 23 | - | - | - |
| Betr power2 | 25-26 / 26-27 | -8.3 / -8.7 | - | $31 / $15 | 8 / 4 | - | - | - |
| Betr power3 | 25-26 | +8.4 [-34, 55] | $16 | $38 | 19 | 19 | 78% | 92 |
| Betr power3 | 26-27 | +17.7 [-46, 95] | $15 | $19 | 7 | - | 78% | 41 |
| Betr power4 | 25-26 / 26-27 | -24.4 / +45.8 [-57, 161] | - | - | - | - | - | - / 36 |
| Betr flex3 | 25-26 / 26-27 | -7.9 / -1.2 | - | - | - | - | - | - |
| Betr flex4 | 25-26 / 26-27 | -13.8 / +25.7 | - | - | - | - | - | - |
| Combined power2 | 25-26 | -1.7 | -$17 | $105 | 8 | 7 | 62% | - |
| Combined power2 | 26-27 | -15.6 | -$170 | $245 | 8 | 3 | 72% | - |
| Combined power3 | 25-26 | +11.0 | $71 | $100 | 12 | - | - | - |
| Combined power3 | 26-27 | -19.1 | -$172 | $365 | 14 | 7 | 73% | - |
| Combined power4 | 25-26 / 26-27 | -6.1 / -7.2 | - | $212 / $383 | 25 / 9 | - | - | - |
| Combined flex3 | 25-26 | -0.5 | - | $86 | 6 | 4 | 58% | - |
| Combined flex3 | 26-27 | -17.5 | - | $127 | 9 | - | 73% | - |
| Combined flex4 | 25-26 / 26-27 | -1.5 / -1.0 | - | $119 / $124 | - / 8 | - / 3 | - / 57% | - |

Underdog has no Power above 2 picks; no slip was refused by the rules. Random controls (PP) ran about -21 to -35. The f2.1 ranker on the same pool also flips sign between seasons (PP flex4 +22.7 then -32.4; UD flex4 +17.5 then -58.2). Betr power3 is positive in both seasons but its interval spans zero, it is under the 45% bar and Betr flat Kalshi legs are negative: not a candidate.

## Spot checks
Three legs re-done by hand (quote, interpolation, board time, result): Walter 12-22 points 11.5 (0.4788, loss), Mara 12-13 rebounds 9.5 (0.505, win), Garland 11-10 PRA 31.5 (0.4994, loss). All match. Three complete slips were NOT hand-settled (per-day slips are not stored); settlement uses research_x2_settle.settle_slip.

## Daily operation, if ever wanted (shadow only)
At board time (about 16:20 ET): GET /markets?series_ticker=KXNBA{PTS,REB,AST,3PT,STL,BLK,STOCK,PRA}&status=open, then bid/ask per market or candlesticks. About 1-2k requests at 4 req/s (5-8 min), no key, no cost.

## Not done / limits
- 2026-27 dates 10-20 to 11-01 not loaded yet; backfill still running. Rerun: research run, script nba/research_x2_pmkt7.py, env MODE=eval (after 12:30 UTC, outside 15:30-17:30).
- Dev window has Kalshi only for 01-16 to 01-31; no 2024-25. 2026-27 has been read many times.
- Polymarket coverage by app/prop not measured. Kalshi and Polymarket terms not read.
- The stuck probe run (51910677712) holds the old code: if its eval ever runs it overwrites x2_pmkt7_res with linear-interpolation cells.
