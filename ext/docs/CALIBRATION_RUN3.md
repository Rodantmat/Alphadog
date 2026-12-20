# Calibration run 3 - score_food_cal3 (research recs 1-6), 2026-12-20

Read-only on the DB. Nothing pushed or deployed. Same data as run 2: work/calib/all_rows.json (6,604-row pool, 4,704 scored) and work/calib_sample.jsonl (3,124 sample, 2,248 scored).
New files: scoring/score_food_cal3.py (VERSION score_food-v1-cal3-2026-12-20), scoring/test_score_food_cal3.py, scoring/criteria_food_v2.py (criterion 7 selector patch; criteria_food.py untouched), work/calib/run3_cache.py, run3_analyze.py, cache3_default.pkl, cache3_drink49.pkl.
Tests: cal3 60/60 (49 inherited from cal2 unchanged + 11 new); score_food 40/40, cal 40/40, cal2 49/49 still pass.

## 1. Rules implemented (research_seal_sweet_ties.md recs)
| # | Rule | Constant / code |
|---|---|---|
| 1 | Seal penalty 5 per NUTRIENT seal (sugar, sat fat, trans, sodium), cap 10, only Nutri-Score A-C; edulcorantes seal excluded | SEAL_PENALTY 5, SEAL_PENALTY_MAX 10, SEAL_MODE "disagree" |
| 2 | One 5-point deduction per product for any NNS, no per-molecule stacking, polyols excluded, whenever an NNS is present (also when a nutrient trigger fires). Sweetener+flavour+colour max 10. Flavour/colour keep the run-2 rule (only when the WHO gate is sensory-only) | SWEETENER_DEDUCT=SENSORY_DEDUCT 5, SENSORY_DEDUCT_MAX 10 |
| 3 | Drinks: no deduction beyond Nutri-Score's own +4 NNS points; gate cap 69 instead of 49; 49 kept as flagged constant, default OFF | CAP_DRINK_GATE_OWNER_PRECAUTION 49, DRINK_CAP_OWNER_PRECAUTION False, CAP_DRINK_GATE 69 |
| 4 | Seal penalty + sweetener/flavour/colour deduction <= 15 (nominal points; the sensory deduction is reduced to 15 - seal penalty) | OVERLAY_MAX 15 |
| 5 | `score_precap` (composite before ceiling/deductions/caps, 1 decimal) set in `_finalize` (ctx["score_precap"]) and in the result; `rank_key(result)` = (score, precap, NS raw, additive penalty, #markers, ean); `sort_key` is the best-first ascending version (unscored last) | new result keys: score_precap, additive_penalty, ean |
| 6 | `suggest_alternatives(current, candidates)`: strictly higher score, or same score with >= 3.0 more pre-cap points | ALT_MIN_PRECAP_GAIN 3.0 |
| - | Seal string now "CONTIENE EDULCORANTES" (Res. 2492/2022); child warning kept as separate flag: result["advisories"] = ["EDULCORANTES: no recomendable en niños"], result["child_warning"] = bool | SEAL_SWEETENER, ADVISORY_CHILD_SWEETENER |
Note: the app copy app/src/scoring/food.js and app/test/seals.test.js still use the old seal string (not touched; needs the same change when cal3 is ported). The sweetener seal is still displayed for polyol-only products (regulation), but they get no deduction.

## 2. Bands, run 1 / run 2 / run 3
| sample (3,124) | Excelente | Bueno | Regular | Malo | Sin datos | criteria pass/fail/nodata (original selectors) | with criteria_food_v2 (crit. 7 patched) |
|---|---|---|---|---|---|---|---|
| run 1 | 236 | 660 | 624 | 728 | 876 | 42 / 4 / 3 = 91.3% | 43 / 3 / 3 = 93.5% |
| run 2 | 257 | 636 | 676 | 679 | 876 | 44 / 2 / 3 = 95.7% | 45 / 1 / 3 = 97.8% |
| run 3 | 260 | 684 | 625 | 679 | 876 | 44 / 2 / 3 = 95.7% | 45 / 1 / 3 = 97.8% |
| run 3 with owner drink cap 49 | 260 | 636 | 673 | 679 | 876 | - | - |
Pool (4,704 scored; Exc/Bue/Reg/Mal): run 1 443/1270/1325/1666, run 2 476/1229/1435/1564, run 3 481/1294/1365/1564.
Criterion 7 patch (scoring/criteria_food_v2.py, disjoint selectors, n 19 / 20): medians 24 vs 30.5 -> PASS in runs 2 and 3. Only remaining FAIL is #31 (loader data fault): run 2 81%, run 3 79% (need 85%); the one product that moved is "Sazonador Sabor Del Campo Humo de Leña" (basis "ml", scored as a drink: 49 -> 69 with the new drink cap), i.e. the data fault in section 8 of run 2. NODATA unchanged (14, 45, 47).

## 3. Movement
| comparison | Spearman (scored) | band changes (sample) | detail |
|---|---|---|---|
| run 3 vs run 2 | 0.9943 sample (2,248) / 0.9961 pool (4,704) | 54 of 2,248 (pool 75) | Regular>Bueno 51 (pool 70), Bueno>Excelente 3 (pool 5); score changes: 129 products in the sample |
| run 3 vs run 1 | 0.9836 sample / 0.9834 pool | 123 | Malo>Regular 49, Regular>Bueno 48, Bueno>Excelente 24, Regular>Excelente 1, Excelente>Regular 1 |
| (ref) run 2 vs run 1 | 0.9856 sample | 75 | |
Where the run 2 -> 3 moves come from (pool, scored 4,704):
- Drink cap 69 instead of 49: 64 products change score, all 64 change band (sample 48): the 51 Regular>Bueno moves in the sample are essentially these. Setting DRINK_CAP_OWNER_PRECAUTION=True returns the run-2 drink behaviour (bands row above).
- Seal penalty rules (nutrient seals only, cap 10, edulcorantes excluded): penalty differs from run 2 for 178 pool products (sample 94), caused by the edulcorantes seal no longer counting and by the 10-pt cap (cause split not measured).
- Sweetener 5-pt rule: see section 5.

## 4. Ties and rank uniqueness (sample, scored 2,248)
| plateau | products at score, run 2 | products at score, run 3 | distinct tie-break keys (run 3, ean excluded) | products still sharing a key | largest group |
|---|---|---|---|---|---|
| 24 | 346 | 332 | 190 | 188 | 37 |
| 49 | 338 | 287 | 155 | 166 | 41 |
| 74 | 200 | 200 | 94 | 142 | 18 |
| 69 (extra) | 104 | 123 | 54 | 88 | 27 |
All scored: 85 distinct displayed scores (2,240 products share a score with another) -> 928 distinct keys without the barcode (1,594 products still share a key with another; largest group 41). Pool: 89 distinct scores -> 1,531 distinct keys (3,599 sharing; largest 85). The ean is the final key, so the order is always total and deterministic; but "tied" products (same score, precap, NS raw, additive penalty, #markers) are mostly identical-nutrition variants (sizes, flavours, re-listings), not distinguishable by any score input, and the UI should show them as equal rank. Within the 24 plateau 332 products fall into 190 distinct keys (a 1.7x finer ordering), at 49 287 -> 155, at 74 200 -> 94. Full order check: sorting the sample by sort_key is non-increasing in displayed score (no band inversion). The research target "< 2% sharing the full key" is NOT met (71% of scored sample products share a key); the plateau structure comes from many near-duplicate rows, so I recommend de-duplicating identical-nutrition variants before measuring (not done here).

## 5. Sweetener 5-pt effect (re-running _finalize with the NNS flag off)
| group | scored with NNS in a non-drink | score moved | band moved | mean move |
|---|---|---|---|---|
| pool | 194 | 151 | 11 | -4.9 points |
| sample | 95 | 75 | 6 | - |
Not moved (43 pool): presumably already held by a lower cap or the class ceiling (not verified per product). NNS drinks (80 in the pool) get no extra deduction by rule 3.

## 6. Observations and open items
1. Criteria: 45/46 with the criterion-7 patch; the remaining fail (#31) needs the data fixes from run 2 section 8.
2. The drink cap decision dominates the run 2 -> 3 band movement (64 pool drinks Regular -> Bueno). Owner flag DRINK_CAP_OWNER_PRECAUTION restores 49.
3. Combined overlay limit is applied on nominal points (seal penalty is subtracted from the Nutrition part, which is weighted 55%, so its effect on the final score is smaller than the nominal figure).
4. Tie-break target (<2% sharing a key) not met; see section 4.
5. app/src/scoring/food.js still carries the old seal string and the run-1 logic.
