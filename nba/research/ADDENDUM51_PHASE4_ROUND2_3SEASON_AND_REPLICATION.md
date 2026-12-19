# Addendum 51 - Phase 4 round 2: 3-season extension, derived apps, replication (2026-12-19, written ~13:25 Bogota; earlier header said 13:55 in error)
Research only; no pipeline change. Season weights 1.0/0.25/0.25/0.1. EQUIV=1 adds 2024-25 UD lower_payout legs with mult >= 1.75 as regular (same equivalence as earlier derived runs).

## UD Under rebounds (top1 hit_rate_est) + Over points (top1 hit_rate_est), distinct teams, Standard 2 - 3 seasons
| Measure | Value |
|---|---|
| Days / both-hit | 339 / 36.3% (break-even 28.6%) |
| ROI (1u per slip) | +27.0% (weighted +39.2%), t 2.95 |
| Re-priced 3.4x / 3.0x | +23.4% / +8.8% |
| Without best 5 / 10 days | +23.7% / +20.2% |
| Leave-one-player-out min / median | +24.3% / +27.4% |
| Blocks post-Nov 7 / pre-Nov 7 / last / older | +68% (25d) / +75% (14d) / +26% (153d) / +17% (147d) |
| Max drawdown / longest losing run | 19.5u / 10 days |
| Matched random-pair placebo | mean -9.5%, sd 9.1, max +11.5% |
| score_roi rank variant | +25.6%, t 2.81 |
Reality Check over all pair+pool compositions (1,176): p_RC 0.178, SPA-like 0.147 (pair-only family, 1,104 comps: p_RC 0.117, SPA 0.130). Not certified at 0.05; best result so far (earlier families p 0.8-1.0).
Cluster partners (anchor Under rebounds): Over points +34.9% t 2.83 (current+last), Over pra +13.2% (3 seasons, post block -9%), Under turnovers +35.8% (219 d) BUT UD has NO 2026-27 Under turnovers legs in legs_graded (last 198 d, older lower_payout 110 d only): cannot be played now.

## Derived apps (UD legs priced with each app's table, 3 seasons)
| App | Best composition | weighted mean | t | p_RC |
|---|---|---|---|---|
| Fliff-derived | Under rebounds + Over points P2 | +23.9% | 3.15 | 0.667 |
| Sleeper-derived | Under rebounds + Over points P2 (best by t); best mean POOL Over K1 M4 P4 +25.7% (t 1.43) | +23.9% | 3.15 | 0.641 |
| Betr-derived | Under rebounds + Over points P2 | +17.0% | 2.39 | 0.915 |
The same pair leads every derived app; weaker payouts push p_RC up (more comparisons dilute). Real-board Sleeper/Fliff/Betr still 48 days max.

## PrizePicks, all pairs (3 seasons)
Best Under points + Under pts_reb P2 +13.9% (t 2.10), p_RC 0.993: nothing.

## Replication test (do pair rankings persist across seasons?)
| App | pairs | Spearman older~last | older~current | last~current | top decile of older: last / current |
|---|---|---|---|---|---|
| UD | 134 | +0.22 | -0.18 | -0.04 | -3.5% / -9.8% (all: -6.4% / +2.9%) |
| PP | 276 | +0.31 | 0.00 | +0.01 | -12.1% / -7.3% |
Pair rankings have weak persistence across seasons. Top decile by last season on UD: last +14.1%, older +13.5%, current +12.8% (vs all-pairs current +2.9%): mild last-to-current carry. So the UD pair is a lead, not a proven edge.

## Online research (Stokastic / OddsShopper / 4for4)
Apps shade multipliers for same-team correlated legs: distinct-team composition keeps nominal pricing honest. Blowout spreads (10+) hurt full-minutes Overs; game-script filters were tested in Addendum 42 (no positive bucket).

## Next
1) UD triple/quad (Flex 3/4) on the anchor pair (runs dispatched). 2) Drawdown and gates on the pair (units, droughts, losing days). 3) Check UD 2026-27 modifiers for Under rebounds/Over points legs (open item from band register addendum 3). 4) Owner decision list (shadow-tracking this pair) once triples finish.
