# Addendum 8 (2026-12-18 ~11:55 Bogota) - structure replays on PP Under regular legs (SQL, nba_research.legs_graded, distinct teams, hit_rate_est order, deterministic tie-break)
Pools: A = Under assists with tr40 eligibility (the registered band); B = pooled Under {assists, rebounds, points, blocks, turnovers}. Days per block: cur_post 31, cur_pre 17, last ~162, older 75-159 (A older is thin, tr40 needs history).

## PP Flex (3/1, 6/1.5, 10/2/0.4; repo NBA_MULTIPLIERS T50.3)
| Pool | Block | Flex3 | Flex4 | Flex5 |
|---|---|---|---|---|
| A | cur_post | -12.9 | -5.0 | -10.0 |
| A | cur_pre | +5.9 | -6.3 | +14.7 |
| A | last | -20.4 | -16.7 | -15.3 |
| A | older | -10.7 | -39.1 | -33.7 |
| B | cur_post | +25.8 | +21.0 | +29.7 |
| B | cur_pre | +5.9 | +23.5 | -38.7 |
| B | last | -14.2 | -15.7 | -13.8 |
| B | older | -16.4 | 0.0 | +4.7 |
No PP Flex positive in last season. Pool B is positive only in the current season.

## Derived Sleeper-style Max (leg 1.81 flat, size bonus 1.0797 at 3, 1.102 at 4; Sleeper Under per-leg prices NOT verified; Fliff 1.83 would be a little higher)
| Pool | Block | Max2 | Max3 | Max4 |
|---|---|---|---|---|
| A | cur_post | +5.7 | +23.9 | +18.3 |
| A | cur_pre | +34.9 | +13.0 | -26.1 |
| A | last | -19.6 | -13.1 | -19.7 |
| A | older | -12.9 | -6.1 | -48.6 |
| B | cur_post | +16.2 | +106.5 | +52.6 |
| B | cur_pre | +34.9 | +50.6 | +39.1 |
| B | last | -9.6 | -1.2 | -12.4 |
| B | older | -7.5 | -11.4 | +19.0 |
## CORRECTION (12:05 Bogota): REAL Sleeper/Fliff boards (2026-10-20+), real per-leg Under prices, top-3 distinct-team Under legs by hit_rate_est
Real Under regular leg price is about 1.32-1.41, NOT 1.81 (favourites are priced low), so the flat-1.81 derived table above overstates every Max row. Real-board replay (days 31 post / 17 pre): Fliff Max2 -2.2/-10.3, Max3 +9.4/+1.0, Max4 -5.3/-26.8; Sleeper Max2 -2.8/-4.0, Max3 +18.1/+26.9, Max4 +18.9/-26.5 (3-pick hit 42-48%). Random-order placebo (8 salts): Fliff Max3 -5.5/-3.4 (range -62..+31, -66..+70), Sleeper Max3 -28.3/-11.1 (range -80..+67, -73..+56). The real result sits inside the placebo range: not significant on 48 days. Status: noise-level lead, NOT a candidate; re-check as days accrue.

Lead (superseded by the correction above): pool B Max3 season-weighted about +36% (weights 1/.25/.25/.1), carried by the current season; last season about break-even (-1.2%), older -11.4%. Must be tested on REAL Sleeper/Fliff boards (since 2026-10-20) with the apps' real per-leg Under prices, and walk-forward; the current-season uplift may be a regime or a price artefact.
