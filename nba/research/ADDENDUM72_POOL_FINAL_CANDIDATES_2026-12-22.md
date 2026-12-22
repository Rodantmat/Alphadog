# ADDENDUM 72 - POOL-METHOD FINAL CANDIDATES (2026-12-22)

Owner rule (12-22 14:04): a slip source must be positive in 2025-26 and 2026-27; 2024-25 is not required. Earlier anchor/top-1 evaluation was too tight (regular lines only, rank 1 only, 3-season positivity). Replaced by the pool method.

## Method
- Bucket = (side, prop, line_type, rank-in-day by hit_rate_est <= RK). Qualifies when per-leg value v = avg(won x MM) >= T in BOTH 2025-26 (n>=60) and 2026-27 (n>=15). UD line types regular / higher_payout / lower_payout all included.
- Daily slips filled greedily from qualified legs (best hit_rate_est first): distinct player and team per slip, player cap 2/day, any two slips of an app share <=1 player.
- Evaluator: nba/research_pool_slips.py. Live builder: nba/final_slips_build.py (table nba_score.final_slips; qualification recomputed every build from legs_graded).

## Research results (in-sample on both seasons)
| Set | Slips/day | ROI | 25/26 | 26/27 | Nov8+ | Losing days | Run | Max DD |
|---|---|---|---|---|---|---|---|---|
| UD 2-pick Std x3 (T.54 RK5) | 3.0 | +17.8% | +11.1% | +41.3% | +44.7% | 37% | 5d | 22u |
| UD 4-pick Flex x6 (T.535 RK4) | 5.3 | +19.4% | +11.7% | +50.5% | +82.7% | 58% | 6d | 31u |
| UD 2x3 + 4x6 combined | 8.2 | +18.8% | +11.5% | +47.0% | +67.5% | 54% | 6d | 41u |
| PP 5-pick Flex x6 (T.54 RK5, regular) | 5.5 | +11.5% | +8.9% | +21.2% | +22.8% | 63% | 6d | 52.8u |
| Sleeper/Fliff proxy Flex 5 x10 (T.53 RK7) | 4.3 | +13.2% | +12.0% | +18.0% | +6.8% | 68% | 10d | 38.8u |
| All apps | 20.5 | +14.6% | +11.1% | +28.5% | +29.7% | 54% | 5d | 130.5u |

## Caveats
- Sleeper/Fliff payouts UNCONFIRMED (PP Flex table proxy). Betr: no composition positive in both seasons under Perfect pricing.
- Qualification is in-sample; walk-forward expected lower. Overlap across configs not enforced in the combined sums.
- Anchor rank-offset volume slips lose the edge (U4o2 -17.5%, S4o2 -52%); not used.
- 3-pick Flex negative in 25/26; 6-pick Flex fails 26/27; PP Power 2/3/4 negative in 25/26.

## Live check 12-21 board (FORCE)
11 slips: UD2 x3, UD4 x2, PP5 x4, SL5 x1, FL5 x1. Live board is thinner than history (few legs clear the thresholds), so volume < research.

## Open
Slips-screen row mapping + real-Chrome test; real Sleeper/Fliff/Betr payout mapping; overlap-aware cross-config simulation; per-line/trailing granularity via existing tier_map tables; PP goblin/demon tiers.
