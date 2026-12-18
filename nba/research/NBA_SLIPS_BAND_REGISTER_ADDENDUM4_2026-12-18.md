# Band register addendum 4 (2026-12-18 ~11:10 Bogota) - Phase 1B trailings (research_rank_tops.py TRAIL=1), real legs, season-split
Filter for the multi-season register: core props, >=2 seasons with data, every season ROI >= 0, without-best-5-days >= 0, n >= 150. Everything else stays in the raw log (runs 50331602674 PP, 50331609145 UD, 50331615984 SL, 50331622183 FL, 50331628613 UD->Betr; PP->Betr derived rows were cut by the log cap and must be re-pulled).

## PP (flat 1.79 regular): trailing alone as rank
No band passes the multi-season filter. 11 rows have >=2 seasons with data; best is Under stocks shr10 r26-40 (+7.8%, n106, w5 -6.9%) - too thin. Trailing alone does not hold ROI on PP across seasons; keep as enrichment inputs for Phase 2 layering.

## UD
7 bands pass, small: lower_payout Under stocks tr10 top1 +8.2% (n200, 24-25 +8/152, 26-27 +8/48); regular Under stocks tr40 top1 +4.4% (n183); regular Under steals streak top1 +3.5%; regular Under assists streak top1 +5.8% (n248, 25-26 +4/203, 26-27 +5/39); lower_payout Under stocks shr10 top2 +4.0% (n370); regular Under assists tr20_min top1 +3.4%; lower_payout Under stocks trAll top1 +7.1%. All priced at flat mult (UD per-pick modifiers not applied) - provisional.

## Sleeper / Fliff
Only the current season (26-27) has real rows; no multi-season test possible; raw bands are in the run logs. Derived-from-PP/UD history is the next step.

## UD->Betr derived
Apparent +20-25% bands (Under threes_made on UD lower_payout legs, top1-5) are NOT valid: UD lower_payout legs are easy, ~70% hit lines, priced here at a flat Betr-equivalent 1.765 which Betr does not pay for such legs (Betr prices each leg itself). Derivation must use Betr's own per-leg quote logic (nba_market.betr_quote). Do not rely on it.

## Next
Phase 2 layering on the registered bands (single-season, thin) with placebo; Betr derivation with real per-leg pricing; Sleeper/Fliff derived-from-PP/UD with their own multipliers.
