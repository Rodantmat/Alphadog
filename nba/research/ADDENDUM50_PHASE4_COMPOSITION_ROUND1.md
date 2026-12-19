# Addendum 50 - Phase 4 composition, round 1 (2026-12-19, written ~13:20 Bogota; earlier draft header said 13:40 in error)
Trigger: owner 13:08 Bogota "Realign with my directives... let the data ground the decision in phase 3 and phase 4. Keep going". Research only, no pipeline change.
Directive re-read: nba/research/NBA_SLIPS_ORIGINAL_DIRECTIVE_2026-12-17.md (sha 8769973491ac). Season weights 1.0/0.25/0.25/0.1. Keep all positive or near-breakeven bands.

## Method (research_compose.py, research_pairval.py)
Real legs only (nba_research.legs_graded, regular line type). Per day and per (side, prop) bucket the best leg by rank R (hit_prob, hit_rate_est, score_roi, roi). Compositions: POOL (top-M buckets of the day, bucket-top K 1/2, side Under/Over/Both, M 2/3/4) and PAIR (every pair of the 24 side-prop buckets, M=2). Distinct team and player per slip (matches app correlation shading rules). UD Standard 2 uses real per-leg multipliers (all 1.0 in legs_graded = nominal), UD Flex 3-6 from UFX table, PP/derived tables as in research_stack_check.py. No-bet day = 0. Reality Check and SPA-like over every composition x structure tried.

## Results (current + last season, 212 UD days / 374 PP days)
| App | Compositions | Best | p_RC | p_SPA |
|---|---|---|---|---|
| Underdog | 1,172 | PAIR hit_rate_est Under.rebounds + Over.points, Standard 2: weighted +38.7%, t 3.48 | 0.204 | 0.133 |
| PrizePicks | 1,224 | PAIR hit_rate_est Under.points + Under.pts_reb, P2: +13.9%, t 2.10 | 0.997 | 0.993 |
| UD derived Sleeper | - | best hit_prob Under.points+Under.rebounds +18.5% t 1.94 | see log | |
| UD derived Fliff | - | same family +10 to +12%, t 1.1-1.4 | see log | |
| UD derived Betr | - | same as Sleeper | see log | |
POOL (cross-prop top-M) compositions are all negative (UD Under K1 M2 -23% weighted).

## Underdog lead: Under rebounds (top1 by hit_rate_est) + Over points (top1 by hit_rate_est), distinct teams, Standard 2
192 days (about 0.9 slips/day), leg hits 60.9% / 57.8%, both-hit 38.5% vs break-even 28.6% at 3.5x.
| Check | Result |
|---|---|
| ROI real (mods all 1.0) | +34.9% (weighted +44.2%), t 2.83 |
| Re-priced 3.4x / 3.0x flat | +31.0% / +15.6% |
| Without best 5 / 10 days | +29.1% / +23.1% |
| Leave-one-player-out | min +29.8%, median +35.2% |
| Blocks | post-Nov 7 +68% (25d), pre +75% (14d), last +26% (153d) |
| Max drawdown / longest losing run | 9.5u / 8 days (1u per slip) |
| Months positive | 7 of 10 |
| Matched random-pair placebo (same buckets, same days) | mean -10.5%, sd 8.3, max +5.7% |
| score_roi rank variant | +28.8%, t 2.36 |
Neighbours (anchor Under rebounds hit_rate_est x every other bucket, 23 partners): Over points +34.9% t 2.83; Under turnovers +36.6% t 2.58; Over pra +22.3% t 1.82; Over reb_ast +19.8%; Under assists +16.0%; Over pts_ast +16.0%; Over rebounds +14.9%; 8 partners negative. A cluster, not a single cell.
Caveats: (1) RC p 0.204 after 1,172 compositions: not certified; (2) 212 days only (24-25 regular UD legs are lower_payout; 3-season EQUIV run dispatched); (3) 2026-27 per-leg modifiers are not archived (docs avg about 0.985, would cost about 1.5 pts); (4) UD Standard 2 only (no Power over 2 rule respected).

## Online research (Stokastic, OddsShopper, 4for4)
Apps shade multipliers on same-team correlated picks, so the distinct-team rule keeps pricing honest; positive correlation (same-team assists + scorer points; one beneficiary two lines) helps only if EV holds after shading; blowout spreads of 10+ hurt full-minutes Overs. Same-team compositions are untested (shading unknown).

## Status
Not certified. Promoted to Phase 4 candidate watch-list (directive: keep every positive band). Next: 3-season EQUIV extension, derived apps with EQUIV, Flex 3/4 compositions anchored on the cluster, drawdown/gates.
