# X2 DEPTH R1: single-leg edge against daily rank depth (research only, NBA)

## PRE-REGISTRATION (committed after the dev/validation run 51654105624, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_depth.py`, table `nba_research.x2_depth_out`. Regular lines, one leg per player a day, official settlement
(`x2_settle_legs`; ties and voids dropped from ROI), flat break-even: PrizePicks / Betr .5503, Underdog .5358, Sleeper / Fliff 1 / multiplier.
Base ordering: availability-adjusted baseline probability (`p_adj`, research_x2_final), the one behind the known top-10/20 figures.
Development 2024-10 .. 2026-01-31, validation 2026-02-01 .. 06-30. The dev run loaded nothing later. Sleeper and Fliff have no history before 2026-10.

**Contamination.** Earlier studies (and I, reading them) have seen the 2026-27 results of the base ordering many times, and the full 2025-26
season. 2026-27 is not blind for base. It is blind for the depth curve beyond rank 20 and for most alternative orderings here.

Orderings tried (10): base, tie_pwin, ev_raw, ev_cal, interleave, gap_sd, mkt_avg, half_only, raw_base2, base_v2. ev_raw and ev_cal are the
same order as base wherever every regular leg has one price (PrizePicks, Betr, Underdog). 9 alternatives: a difference from base in 2026-27
counts only at two-sided p < .05 / 9 = .0056.

Rules, written after seeing dev and validation: (1) an alternative replaces base only if its ROI at N = 20 beats base by 1.0 point or more in
BOTH dev and validation. (2) N = the largest of 5, 10, 15, 20, 25, 30, 40, 50, 60 such that base cumulative ROI is above zero in both.

| App | Side | Ordering chosen | N a day | dev ROI at N | validation ROI at N |
|---|---|---|---|---|---|
| PrizePicks | LESS | base | 30 | +0.2 | +1.4 |
| Underdog | LESS | base | 30 | +1.5 | +0.2 |
| Betr | LESS | base | 25 | +3.0 | +1.5 |
| Sleeper, Fliff | LESS | base (no history) | 20, reference only | - | - |
| PrizePicks, Underdog | MORE | base | 0 (no depth passes) | - | - |
| Betr | MORE | base | 5 | +7.0 | +2.0 |

No alternative passed rule (1). Secondary, stated now: base_v2 (`x2_baseline_v2`) at N = 30 for PrizePicks and Underdog LESS (about 1 point above
base at N = 30 in dev and validation; v2's own design saw part of 2024-26). N is a point-estimate rule and lenient: on dev + validation the 95%
lower bound of cumulative ROI is above zero only up to N = 14 (Underdog), 7 (Betr), never for PrizePicks.
