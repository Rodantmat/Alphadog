# Addendum 42 - Game-script buckets (spread / total) and data availability (2026-12-19, Phase 3, nothing certified)

Run 50468152134 (research_gamescript.py, first run 50467052339 matched 0 because Pinnacle has only 35 closing rows; fixed to draftkings_an closing, 2024-10-22..2026-06-14, ~2,580 games).
Method: ALL regular UD/PP legs (not a selected top-N) bucketed by |home spread| (<4, 4-8, 8-12, 12+) and total (<221, 221-229, 229-237, 237+), by app x prop x side; edge = hit - breakeven; t clustered by day. Buckets with n >= 300 only (53 buckets). Matched days are only 25-102 per bucket (closing-line coverage limits the join).

Findings:
- No bucket has a positive edge. Every printed bucket is negative (edge -2.9 to -11.2 points, UD regular breakeven 56%), because the unselected-leg baseline is about -12% ROI on UD.
- Most negative: UD PRA/points/pts_ast Over in high-total or low-spread (<4) games (hit 44.8-47%); UD points Under in mid spreads (4-8) -8.6 (t -5.1). These show where NOT to place legs, not where an edge exists; relative differences between spread/total buckets within a prop are small (a few points) and not separable from baseline noise at these n.
- Verdict: spread/total game-script buckets give no standalone positive signal. Possible use is only as a negative filter on top of a ranked pick (untested, would add a trial).

Data availability audit (for the injury-report signal):
- No injury-report table exists in nba_stats / nba_market / nba_research / nba_ref. nba_stats.player_game_starter_status is post-game. Historical injury-conditioned signals are untestable until snapshots exist. Logging injury-report snapshots at each P3 build would be a pipeline change: PROPOSED to the owner, NOT implemented.
- nba_market.game_lines_snapshots holds spreads/totals/moneylines by snapshot through 2026-12-18 (482 days, per-bookmaker): a P3-time spread/total source exists for a cleaner future test (replace closing with the window snapshot).

Remaining untested in Phase 3: travel/schedule density, rung-market shape, player-form volume trends, spread/total as a filter on ranked picks.
