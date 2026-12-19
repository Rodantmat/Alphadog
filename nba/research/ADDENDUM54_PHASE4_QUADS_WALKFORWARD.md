# ADDENDUM 54 - Phase 4: Flex 4 quads and walk-forward (2026-12-19, ~13:40 Bogota)

Runs: 50523901144 (UD, EQUIV=1, ALLQUAD unanchored, hit_rate_est) and 50523904890 (UD, EQUIV=1, MODE=both, TRIPLE/QUAD anchored on Under.rebounds+Over.points).
Nothing here is certified.

## Walk-forward (rank on 2024-25 + 2025-26, test on unseen 2026-27)
| Family | Comps | Top-5 pre ROI | Top-5 current ROI (mean) | Family mean current | corr(pre,cur) |
|---|---|---|---|---|---|
| QUAD unanchored (all 4-combos of 18 buckets) | 1039 | 60-73% | -14.3% | +5.3% | -0.004 |
| PAIR | 183 | 29-33% | -19.9% | +5.1% | -0.073 |
| POOL | 18 | 19-32% | +23.9% | +10.6% | +0.62 |
| TRIPLE (anchored) | 17 | 8-12% | +34.2% | +31.9% | -0.155 |
| QUAD (anchored) | 76 | 38-53% | +66.3% | +59.1% | -0.047 |

## Reality Check
- Unanchored quads, 3039 comps, 365 days: best = anchor pair + Over rebounds + Over reb_ast (F4), mean +49.8%, p_RC 0.055, SPA-like 0.005.
- Anchored, 546 comps: same quad, +48.1%, p_RC 0.045, SPA-like 0.040.

## Interpretation (honest)
1. Selecting pairs or unanchored quads on older data does NOT predict 2026-27 (corr about 0, top-5 negative). The ranking among compositions does not persist.
2. The anchored families look good on 2026-27, but the anchor pair was chosen using full-sample data including 2026-27, so the anchored walk-forward is contaminated (the family mean itself is +59%). Anchored p-values are conditional.
3. The one robust-looking item: the same quad is best in both RC runs, and the unanchored RC p is 0.055 over 3039 comps. Borderline, not certified. Winner's-curse risk is large (UD Flex 4 breakeven about 52.5% leg hit rate; 3/4 payout 1.64x vs table 1.5x conservative).
4. POOL family shows persistence (corr +0.62), but only 18 comps and the full-sample POOL grid was negative; treat as lead only.

## Status
Candidates remain uncertified. Next: other anchors (reb_ast, pra, stocks), overlap rule, derived-app quads, droughts/losing days per app. No pipeline change made; shadow-tracking proposal still pending the owner.
