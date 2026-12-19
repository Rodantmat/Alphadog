# ADDENDUM 35 - sportsbook-consensus ranks (cons_edge / cons_gap / cons_p) x all props/sides x M2-4, with Reality Check (UD run 50448334747, PP run 50448337273)

Phase 3 remains OPEN. No composition.

Data: nba_market.market_consensus, 4.0M rows 2024-10-22..2026-12-18, main-line markets 2-4 books (alternate lines 1 book), exact-line match to the app leg.

UD: 216 stacks, 212 days. Best by mean Under PRA cons_gap M4 +21.3%/day, t 0.87, p_RC 0.989; best by t Under turnovers cons_edge M3 t 1.57, p_SPA_like 0.96. Nothing.
PP: 216 stacks, 374 days. Best by mean Under rebounds cons_edge M4 +28.1%, t 1.63, p_RC 0.857; best by t Under rebounds cons_edge/cons_p M3 t 2.03, p_SPA_like 0.95. Nothing after the search, but PP Under rebounds by market consensus is a consistent-direction lead worth a leg-level check (cons_edge vs breakeven, per-day cluster).

Interpretation: the app-vs-book gap, ranked at the P3 window snapshot, is not a distinguishable edge on UD or PP at slip-P&L level. The sources say the edge sits in the minutes after late injury news (stale lines); our consensus is a single 'window' snapshot, so staleness cannot be measured with it.
Next: (1) leg-level cluster test of PP Under rebounds cons_edge top-3/day; (2) check snapshot_label values in market_consensus for earlier-vs-later pairs (line-movement/staleness signal); (3) rank trailings/layering vs baseline; (4) amend addenda 19/23/24.
