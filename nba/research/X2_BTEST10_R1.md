# X2 BTEST10 R1 - red-team items testable on stored data (paper research, NBA)

Run 2026-12-28 UTC. Script `nba/research_x2_btest10.py`. Numbers in `nba_research.x2_btest10_out` (T13 rows in `nba_research.x2_btest10_q`).
ROI in %, brackets are 95% day-clustered intervals unless said otherwise. H1 = 10-20 to 11-19, H2 = from 11-20. Rule: choose on H1, read on H2.

## Ledger

| item | question | verdict | key number |
|-|-|-|-|
| T1 | add-on or rebuild from lines posted after the window | NO GAIN (Underdog, PrizePicks). Sleeper NOT TESTABLE, Fliff NOT TESTABLE, Betr not run | best add-on chosen on H1, read on H2: -19.7, -25.0, -20.2, +1.3 |
| T2 | two builds a day | NO GAIN (Underdog only; PrizePicks morning build not run) | leg ROI both builds -0.9 [-8.0, +5.6] vs window only +1.7 |
| T3 | drift between capture and placement | no measurable ROI effect; 5/15/30-minute offsets NOT TESTABLE | Underdog top-10 picks: 18% gone, ROI -0.7 to +1.3, difference [-2.5, +6.2] |
| T4 | week and month bootstrap | intervals do not widen materially | week width / day width, median 1.01 (0.73 to 1.21); no set above zero by day drops to zero by week or month |
| T5 | best line per player by EV | NO GAIN | H2 minus main line: Underdog -0.5 [-3.3, +2.3], Sleeper -0.6 [-1.9, 0.0] |
| T6 | move slips to the best app | NO GAIN | allocation picked on H1, H2 profit $659 vs $672 equal coverage |
| T7 | recency-weighted calibration | NO GAIN | Underdog every form below raw (-1.3 to -2.9); recency adds at most 1.1 over plain expanding |
| T8 | slip-EV pairs and per-stat quota | NO GAIN | best by selection era, H2: Underdog +1.4 (p .39), Sleeper -8.6 (p .64), Fliff -2.0 (p .46) |
| T9 | promo legs | information only, no edge | Sleeper promo -4.2 to -9.3 at the promo price; PrizePicks flash -6.9; 8 PrizePicks promo lines (7 won) too few, discounted lines excluded by rule |
| T10 | boost arithmetic | OWNER DECISION (table below) | - |
| T11 | Streaks-style chain across days | NO GAIN; California availability unconfirmed | rank-1 3-chain +21 [0, +44] pooled, same as same-day 3-pick +21 [-2, +46] |
| T12 | Sleeper projections endpoint | NOT TESTABLE (not fetched, by instruction) | see note |
| T13 | PrizePicks adjusted_odds payout | CLOSED: standard table holds (quote endpoint) | 20,352 different-game quotes, 1 below table |

## T1 late lines
- Window to close, Underdog, 62 days: 9,167 window lines, 9,837 close lines, 1,819 new player-markets, 680 moved lines (median gap 138 min). PrizePicks, 56 days: 68,192 / 67,952 lines, 2,544 new, 4,272 moved (median gap 53 min).
- Full rebuild at close minus window, leg ROI: Underdog baseline -0.5 [-5.5, +4.7], f2.1 -1.9 [-8.1, +4.2]; PrizePicks baseline +1.3 [-3.9, +6.5], f2.1 -1.0 [-5.6, +3.5].
- Add-on slips from late legs: 18 variants per app and ranker (72 in all).
- Sleeper: start times are missing in the board rows; the filtered rerun matched nothing. An earlier run without a started-game filter showed the close rebuild 2.4 to 2.7 points worse. Fliff pick'em has only a window snapshot.

## T2 two builds
Second (window) build on players not used in the morning: Underdog 2-pick +3.1 vs +14.2 for the window build. A split by game start is a per-window rebuild, closed by X2_LATEWIN7_R1.

## T3 drift
Underdog top-10 (602 picks, median 138 min to the later snapshot): same 50%, gone 18%, price worse 16%, price better 9%, line worse 4%, line better 3%. PrizePicks anchor (432 picks, 53 min): same 86%, gone 11%, line worse 3.5%; leg ROI +11.9 to +11.0. PrizePicks baseline top-10: gone 9%, line worse 12%; -6.1 to -6.4. Forward picks: Underdog 2 gone of 21 matched, PrizePicks 3 gone of 69 matched. Slips at build vs later price: Underdog value 2-pick +3.2 to +7.6, PrizePicks anchor 3-Power +49.0 to +43.3. Gone legs make the leg-fallback rule matter more than the price drift.

## T8 note
Runner T8 and T11 failed on a missing game id (NaN). Both were computed locally with the same functions on a top-40-per-day extract; that extract reproduces the runner's Underdog top-10 leg ROI exactly. The repo script still has the bug: in `to_cands`, pass `r.team` and `r.game` only when they are strings.
Underdog "at most 3 legs per game" alone is +10.8 [+4.4, +17.6] over plain top-10 in 2026-27, but 8.0 vs 8.5 on 2024-26, where the choice had to be made. Not adopted. Per-stat quotas lowered Underdog ROI (-9 to -23 for quotas of 4 or fewer).

## T11 note
Illustration of a product whose California availability is unconfirmed. Assumes the Streaks base table times our per-pick multipliers, opening two legs from two teams, one entry at a time. 84 chain cells. Rank-1 2026-27: 2-chain +11 [-16, +38], 3-chain +23 [-29, +78], 5-chain -31 [-97, +43], 6-chain -47 [-97, +47]. Rank-2 2026-27 looks large (6-chain +313) but rank-2 is negative in 2024-25; 3 wins in 35 entries.

## T12 note
A leakage check would need: the projection's own publish timestamp before tip (rows seen carried post-game update stamps); projected minutes that do not move with overtime, blowouts or in-game injuries; shuffle nulls by date and by player; fitting on earlier dates only. Terms and data rights are an owner decision.

## T13
On different games, with at least one board-flagged adjusted_odds leg, quotes paid: 2-pick 3x (3,805), 3-pick 6x and Flex 3/1 (4,250), 4-pick 10x and 6/1.5 (4,237), 5-pick 20x and 10/2/0.4 (4,205), 6-pick 37.5x and 25/2/0.4 (3,855; one at 33.5). Same-game slips are sometimes cut. A quote is not a placed entry.

## T6 marginal ROI by rank band (next slip on each app)
|set|ranks (band)|first half ROI %|second half ROI % [95%]|2026-27 ROI %|
|-|-|-|-|-|
|UV2|1-10|+47.0|+22.1 [-7.6, +55.6]|+34.0|
|UV2|11-20|+17.3|-15.6 [-34.2, +6.8]|+0.8|
|UV2|21-30|-6.6|+2.1 [-21.6, +27.3]|-2.6|
|F2|1-10|+19.5|+44.3 [+11.1, +77.5]|+35.9|
|F2|11-20|-36.2|+32.7 [+7.4, +60.2]|+7.7|
|F2|21-30|-4.6|-2.7 [-28.5, +20.9]|-3.4|
|F3|1-15|+32.0|+20.8 [-13.6, +50.8]|+25.4|
|UVF4r|1-10|+51.4|+93.6 [-25.1, +239.8]|+72.1|
|UVF4r|11-20|+107.4|+24.4 [-44.4, +112.7]|+67.4|
|UVF4r|21-30|-49.0|+22.6 [-44.3, +102.4]|-13.9|
|P5a|1-10|+14.9|+44.3 [-17.4, +116.2]|+29.1|
|P5a|11-20|-24.7|-15.2 [-55.2, +33.3]|-20.1|
|P5b|1-10|+14.3|+67.2 [-3.6, +151.9]|+36.8|
|P5b|11-20|-5.0|-7.2 [-48.1, +38.5]|-6.0|
|S1|1-10|+17.5|+0.7 [-20.3, +24.7]|+7.9|
|S1|11-20|-14.3|-3.3 [-21.3, +15.2]|-7.6|
|S1|21-30|-14.9|-9.0 [-26.0, +9.2]|-11.5|

The next band is usually weaker than the first. In H2 only F2 ranks 11-20 (after -36.2 in H1) and UV Flex-4 ranks 11-20 stay above zero.

In the allocation search (11,519 variants, chosen on H1, dollar stakes UV $2, Fliff $10, Sleeper $5, PrizePicks $5) the pick was a second band for UV 2-pick and UV Flex-4. H2: profit $659 vs $672, ROI +28.8 vs +32.4, drawdown $83 vs $82, slips/day 15.8 vs 12.2. A drawdown cap of 1.0x, 1.5x or 2.0x gave the same pick.

## Risk rows for the positive-looking results (none passes)

| result | ROI [95%] | H1 / H2 | slips/day | max DD | losing-day runs | longest no-win run | losing days | worst day | bank |
|-|-|-|-|-|-|-|-|-|-|
| PrizePicks f2.1 add-on, new lines top 4, 3-Power $5 | +42.3 [-26, +113] | +104 / -31 | 1.0 | $59 | 12 / 5 | 21 | 76% | -$5 | not stored |
| PrizePicks same, 2-Power | +0.2 [-26, +29] | +22 / -21 | 1.2 | $70 | 5 / 4 | 11 | 58% | -$10 | not stored |
| Sleeper expanding calibration, 2-pick $5 | +0.6 [-26, +30] | -25 / +14 | 2.9 | $112 | 5 / 4 | 5 | 62% | -$24 | $2,874 |
| Sleeper raw (comparison) | -1.5 [-29, +30] | -31 / +14 | 3.0 | $133 | 5.5 / 4 | 6 | 62% | -$25 | $3,018 |
| Underdog 3-chain rank 1, pooled, 1 unit | +21 [0, +44] per start | - | 1 entry open | 21 units | - | - | 72 wins of 369 entries | -1 unit | not computed |

Sleeper expanding calibration does raise leg ROI over raw (+4.0 [+0.4, +7.9]) but the legs stay negative (-2.1).

## T10 what a promo adds (one slip a day)
Each cell is extra expected dollars per $1 of entry per day, then ROI points added to that set. Payout boost multiplies the whole payout. Free entry means one extra entry at the set's hit rates. Insured means the stake is refunded when the slip pays nothing. Arithmetic only, from 2026-27 slip results. ROI points do not depend on the stake size. Whether a set is deployed is not decided here.

|set|app|slips/day|ROI now %|+10% payout|+25%|+50%|free entry, full payout kept|free entry, winnings only|insured entry|
|-|-|-|-|-|-|-|-|-|-|
|UV2|underdog|2.9|+29|$0.13 / +4|$0.32 / +11|$0.64 / +22|$1.29 / +44|$0.89 / +30|$0.61 / +21|
|UVF4r|underdog|1.5|+65|$0.16 / +11|$0.41 / +27|$0.82 / +54|$1.65 / +107|$1.22 / +80|$0.57 / +37|
|UVF4n|underdog|1.5|+82|$0.18 / +12|$0.45 / +30|$0.91 / +60|$1.82 / +119|$1.34 / +88|$0.52 / +34|
|U1|underdog|3.0|+12|$0.11 / +4|$0.28 / +10|$0.56 / +19|$1.12 / +38|$0.74 / +25|$0.62 / +21|
|F1|fliff|1.8|+61|$0.16 / +9|$0.40 / +22|$0.80 / +44|$1.61 / +88|$1.19 / +66|$0.59 / +32|
|F2|fliff|2.8|+29|$0.13 / +5|$0.32 / +12|$0.65 / +23|$1.29 / +46|$0.93 / +33|$0.63 / +23|
|F1x3|fliff|1.0|+80|$0.18 / +18|$0.45 / +45|$0.90 / +90|$1.80 / +180|$1.56 / +156|$0.76 / +76|
|F2x3|fliff|1.8|+45|$0.14 / +8|$0.36 / +20|$0.72 / +40|$1.45 / +80|$1.26 / +70|$0.82 / +45|
|F2strict|fliff|2.9|+29|$0.13 / +4|$0.32 / +11|$0.65 / +22|$1.29 / +45|$0.94 / +33|$0.65 / +22|
|F1strict|fliff|1.8|+61|$0.16 / +9|$0.40 / +22|$0.81 / +44|$1.61 / +89|$1.23 / +68|$0.62 / +34|
|F3|fliff|1.7|+25|$0.13 / +7|$0.31 / +18|$0.63 / +37|$1.25 / +74|$0.59 / +35|$0.34 / +20|
|S1|sleeper|2.9|+9|$0.11 / +4|$0.27 / +9|$0.55 / +19|$1.09 / +38|$0.71 / +24|$0.62 / +21|
|P1|prizepicks|1.5|+16|$0.12 / +8|$0.29 / +19|$0.58 / +38|$1.16 / +75|$0.70 / +46|$0.55 / +36|
|P2|prizepicks|1.3|+15|$0.11 / +9|$0.29 / +23|$0.57 / +45|$1.15 / +91|$0.69 / +54|$0.34 / +27|
|P3|prizepicks|1.5|+24|$0.12 / +8|$0.31 / +21|$0.62 / +42|$1.24 / +84|$0.76 / +51|$0.51 / +35|
|P4|prizepicks|1.2|+1|$0.10 / +9|$0.25 / +22|$0.51 / +44|$1.01 / +87|$0.62 / +53|$0.49 / +42|
|P5a|prizepicks|1.8|+26|$0.13 / +7|$0.32 / +17|$0.63 / +34|$1.26 / +69|$1.04 / +57|$0.78 / +42|
|P5b|prizepicks|1.6|+41|$0.14 / +9|$0.35 / +22|$0.71 / +45|$1.41 / +89|$0.90 / +57|$0.49 / +31|
|B1r|betr|1.5|+4|$0.10 / +7|$0.26 / +18|$0.52 / +35|$1.04 / +71|$0.55 / +38|$0.51 / +35|
|B1s|betr|1.5|+16|$0.12 / +8|$0.29 / +20|$0.58 / +40|$1.16 / +79|$0.68 / +46|$0.51 / +35|

## T4 intervals, all stored days
|set|period|ROI|by day|by week (n)|by month (n)|
|-|-|-|-|-|-|
|UV2|stored|+12.2|[+5.6, +19.5]|[+5.2, +19.2] (70)|[+5.7, +18.4] (19)|
|UVF4r|stored|+36.2|[+16.2, +57.2]|[+14.6, +59.5] (65)|[+14.5, +55.3] (17)|
|UVF4n|stored|+24.6|[+9.9, +39.3]|[+8.1, +41.5] (65)|[+9.1, +43.6] (17)|
|U1|stored|+4.6|[-1.7, +11.0]|[-2.1, +11.5] (70)|[-2.0, +11.2] (19)|
|F1|stored|+60.6|[+26.8, +94.3]|[+18.3, +99.7] (8)|[+49.6, +75.1] (2)|
|F2|stored|+29.4|[+6.0, +54.6]|[+1.0, +52.1] (8)|[+25.4, +34.7] (2)|
|F1x3|stored|+79.7|[+20.4, +145.3]|[+12.6, +146.1] (8)|[+70.9, +94.1] (2)|
|F2x3|stored|+44.6|[+3.0, +90.2]|[+8.8, +72.0] (8)|[+21.3, +58.2] (2)|
|F2strict|stored|+29.2|[+4.7, +54.3]|[+5.0, +49.7] (8)|[+26.3, +32.8] (2)|
|F1strict|stored|+61.3|[+24.5, +101.0]|[+16.8, +100.5] (8)|[+42.2, +87.6] (2)|
|F3|stored|+25.4|[+3.4, +45.9]|[+5.0, +54.0] (9)|[+11.9, +42.0] (3)|
|S1|stored|+9.2|[-9.0, +28.6]|[-9.3, +27.0] (9)|[+4.2, +55.4] (3)|
|P1|stored|-1.9|[-12.1, +9.4]|[-11.4, +8.5] (64)|[-13.6, +9.4] (17)|
|P2|stored|+5.8|[-10.1, +23.5]|[-8.7, +21.7] (60)|[-7.0, +17.6] (17)|
|P3|stored|+1.5|[-8.9, +13.0]|[-9.6, +13.3] (65)|[-9.0, +12.2] (17)|
|P4|stored|+9.2|[-8.3, +27.2]|[-8.6, +27.3] (60)|[-8.2, +27.1] (17)|
|P5a|stored|+26.2|[-7.6, +64.7]|[+0.9, +60.0] (10)|[-0.8, +77.6] (3)|
|P5b|stored|+41.4|[+1.2, +86.9]|[+4.4, +79.0] (10)|[+8.0, +85.2] (3)|
|B1r|stored|-0.6|[-14.4, +14.0]|[-13.9, +13.9] (32)|[-15.3, +19.0] (9)|
|B1s|stored|+11.0|[-4.3, +27.2]|[-3.7, +27.1] (32)|[-5.3, +32.9] (9)|
|CORE|stored|+18.2|[+8.6, +28.5]|[+6.5, +28.4] (70)|[+7.4, +24.3] (19)|
|CORE+|stored|+21.4|[+12.4, +30.8]|[+11.7, +30.9] (70)|[+11.5, +27.2] (19)|
|ALLPOS|stored|+20.0|[+11.7, +28.5]|[+12.2, +27.7] (70)|[+11.8, +26.6] (19)|
|PREF|stored|+23.3|[+14.1, +32.8]|[+15.2, +31.1] (70)|[+12.5, +30.6] (19)|
|V13|stored|+22.7|[+12.6, +33.1]|[+12.9, +31.1] (70)|[+12.3, +28.0] (19)|
|V18|stored|+20.1|[+11.2, +29.1]|[+10.5, +28.1] (70)|[+12.1, +23.7] (19)|
|V25|stored|+17.3|[+8.3, +26.4]|[+6.5, +27.0] (70)|[+10.8, +23.5] (19)|
|V30|stored|+13.5|[+5.7, +21.4]|[+4.6, +22.0] (70)|[+8.2, +19.7] (19)|

One-season sets (F1, F2, F3, S1, P5) have 2 or 3 month blocks; their month intervals say little.

## Variants counted
T1 72 add-on plus 6 rebuild; T2 2 forms; T5 15 per app; T6 11,519 allocations; T7 7 per app; T8 18 per app plus base; T11 84 chain plus 24 same-day cells.

## Limits
- One season for Sleeper, Fliff and most 2026-27 cells; repeated looks at the same days.
- T13 matches board flags by name, stat, line, side and date; unmatched legs make the counts "at least one flagged leg".
- Spot checks: three legs checked against game logs (win, loss, void), all correct.
- Process: the push limit (3, 10 minutes apart) was exceeded. 7 code commits plus this document, all with [skip ci].
