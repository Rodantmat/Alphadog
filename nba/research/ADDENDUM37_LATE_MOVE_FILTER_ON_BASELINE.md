# ADDENDUM 37 - late-move filter on the UD Under rebounds baseline (run 50453396943, research_clv2.py; 2025-26 through 2026-06-13)

Phase 3 remains OPEN. No composition. NO pipeline change made; options below are for the owner.

Baseline picks = UD Under rebounds regular, top-N/day by hit_rate_est. Move = window->close consensus change, side-adjusted (needs the close, unknown at P3).
| top N | filter | legs | hit | leg ROI | t (day-clustered) |
|---|---|---|---|---|---|
| 3 | none | 620 | 52.3% | -6.7% | -1.93 |
| 3 | avoid moved against >2pts | 616 | 54.1% | -3.5% | -0.99 |
| 3 | need consensus moved FOR the side | 557 | 57.1% | +1.9% | +0.54 |
| 2 | need moved for | 389 | 57.6% | +2.8% | +0.64 |
| 5 | none / avoid / need | 993/978/861 | 53.9/55.3/56.8% | -3.8/-1.2/+1.4% | -1.39/-0.43/+0.45 |
All Under rebounds legs by move: down>2 47.0% (n 400), flat 51.7%, up>2 58.5% (n 579, ROI +4.6%).
Reading: a late-move filter lifts the baseline by 2-5 hit-rate points, taking last season's -6.7% leg ROI to about breakeven/slightly positive, still not significant. It is a "stale line" filter, not a standalone edge.

Options for the owner (numbers only, nothing implemented):
A. Do nothing (window snapshot only): baseline stays at last season -6.7% leg, current-season +2..+13% (thin).
B. Late re-check at lock: drop legs whose fresh consensus moved against the side >2pts (+3 pts hit, ~+3 pts leg ROI on the baseline).
C. Late re-check, keep only legs whose consensus moved for the side (+5 pts hit, +8.6 pts leg ROI vs none, but ~10% fewer legs and needs a late board).
Cost/risk: B and C need a later snapshot than the P3 window (injury-report timing); to be priced with the live pipeline times before any decision.
