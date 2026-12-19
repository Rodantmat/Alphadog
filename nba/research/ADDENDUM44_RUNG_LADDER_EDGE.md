# Addendum 44 - Rung-ladder interpolated market edge and skew (2026-12-19, Phase 3, nothing certified)

Run 50473123086 (research_rung.py). For every UD/PP regular leg with a window ladder in nba_market.rung_market (2-3 lines per player-market; interpolated when the app line is absent, gap <= 4), edge = market side probability (interpolated p_over, flipped for Under) minus the leg's breakeven; bucketed by edge and by ladder skew; 78 buckets with n >= 300.

Aggregated over props (weighted):
| App | Market edge bucket | Legs | Hit | Breakeven | ROI |
|---|---|---|---|---|---|
| UD | edge < -5 pts | 65,665 | 49.3% | 56.0% | -11.9% |
| UD | -5..0 pts | 22,621 | 51.8% | 56.0% | -7.4% |
| PP | edge < -5 pts | 53,165 | 49.8% | 56.0% | -11.1% |
| PP | -5..0 pts | 22,909 | 52.3% | 56.0% | -6.7% |

Findings:
- The relation is monotonic (hit rises as market edge rises), so market information is real signal.
- But legs with market edge > 0 are so rare that no prop/side bucket reaches n = 300: the app lines are almost never better than the de-vigged market against the flat breakeven. There is no positive-edge population to select from with this signal.
- The only positive-ROI bucket is UD threes Under, edge -5..0, +2.2% (n 395, t 0.49): noise.
- Ladder skew buckets show no extra separation beyond the edge buckets.

Verdict: consistent with Addendum 35 (consensus rank): market consensus orders legs correctly but never turns them into a +EV set at the flat breakeven. No candidate. Remaining: filter-on-ranked-picks interaction test, travel distance, ladders at the P3 snapshot for Sleeper/Fliff (their breakevens/multipliers differ, the mult-dependent edge there is not tested with this signal).
