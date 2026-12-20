# Calibration run 2 - score_food_cal2 (spec 4.6), 2026-12-20

Read-only on the DB (no queries; uses work/calib/all_rows.json = the 6,604-row pool and work/calib_sample.jsonl = 3,124 sample).
Nothing pushed or deployed. New files: scoring/score_food_cal2.py, scoring/test_score_food_cal2.py, work/calib/run2_*.py (+ cache2_*.pkl, base1_scores.pkl).
score_food.py, score_food_cal.py, criteria_food.py untouched. Run-1 numbers re-derived here (236/660/624/728/876 on the sample) match run 1 exactly.
Tests: 49/49 pass on score_food_cal2 (40 inherited, 1 rewritten, 9 new); 80/80 still pass on score_food and score_food_cal.

## 1. Result in one table (sample 3,124; 2,248 scored)
| | Excelente | Bueno | Regular | Malo | Sin datos | criteria PASS/FAIL/NODATA | pass rate |
|---|---|---|---|---|---|---|---|
| run 1 (cal) | 236 | 660 | 624 | 728 | 876 | 42 / 4 / 3 | 91.3% |
| run 2, seals as run 1 (per_seal) | 257 | 636 | 627 | 728 | 876 | 44 / 2 / 3 | 95.7% |
| run 2, seals only if NS class A-C (**chosen**) | 257 | 636 | 676 | 679 | 876 | 44 / 2 / 3 | 95.7% |
| run 2, seals display-only (none) | 260 | 657 | 652 | 679 | 876 | 44 / 2 / 3 | 95.7% |
Run 1 -> run 2 chosen: 75 of 2,248 scored change band (Malo>Regular 49, Bueno>Excelente 21, Bueno>Regular 3, Regular>Excelente 1, Excelente>Regular 1); Spearman 0.9856. "Sin datos" unchanged (honest-missing policy).
Pool (4,704 scored): run 1 443/1270/1325/1666 -> run 2 476/1229/1435/1564 (Exc/Bue/Reg/Mal).

## 2. Changes (what, why, effect)
| # | Change | Effect on data |
|---|---|---|
| 1 | A3 and the 49 cap are regulator-grade only: REGULATOR_A3 = E171, E127, E128 (new), E173 (new), E924/E924a; nitrites A3 only inside processed meat (IARC 1), A2 elsewhere. Safeguard in the detector downgrades any other A3 to A2. Every additive now carries `evidence` = regulatory / observational / technological; sweeteners, emulsifiers, gums, caramel IV, modified starches get "observational", penalise the Additives part, never cap, and add a reason line. | Already true for the table (cohort classes were A0-A2 in run 1), so 0 band moves; now enforced by code + tests, and visible in output. Observation: a clean-profile yogurt with sucralose + xanthan + carrageenan + polysorbate scores 78-79 Excelente (no cap by design). |
| 2 | Sensory-only WHO gate (sweetener/flavour/colour, no nutrient trigger) no longer caps at 74; it subtracts SENSORY_DEDUCT=5 per trigger, max 10. The 74 cap stays for sat fat, trans, free sugar, sodium triggers. `who_gate` flag and reasons still shown ("solo sensorial"). 97 of 2,248 scored products are sensory-only gated, 1,668 nutrient-gated. | +21 Bueno>Excelente. UPF-halo (flavour/colour/sweetener & Bueno+) 177/625 (28.3%) -> 174/625 (27.8%). Deduction grid on same data: 0/3/5/8/10/15 pts per trigger -> Excelente-with-marker 35/31/21/20/10/1, criteria 44/44/44/44/43/43. 5 kept (largest value that does not cost a criterion and still halves the sensory Excelentes). |
| 3 | SEAL_MODE: per_seal (run 1, 5 pts per seal) / none / disagree (5 pts per seal only when Nutri-Score class is A-C, i.e. when the two algorithms disagree). Seals always listed. Default = disagree. | See section 3. |
| 4 | Weights stay 55/25/20; `_finalize(ctx, w)` makes any weights re-runnable without re-scoring (asserted identical to score_food at defaults). | See section 4. |
| 5 | Scorer faults fixed: (a) "added for flavor and balance" on a mineral-water label no longer counts as a flavouring, English water words accepted by the water test (Voss sparkling 49 -> 100, criterion 13 FAIL -> PASS 100%); (b) energy-drink product lines (speed max, red bull, monster energy, vive 100, amper, rockstar) added to BEVERAGE_CAT and DISCRETIONARY_TERMS (Speed Max 84 Excelente -> 49, criterion 15 FAIL -> PASS 100%). Rejected: treating OFF tag `en:beverages` as drink (251 non-drinks carry beverage-like tags: Milo, galletas, granola, caramelos). | 2 criteria FAIL -> PASS |

## 3. Seal penalty: keep vs remove (sample, scored 2,248)
| mode | mean | sd | Malo | Spearman vs per_seal | band changes vs per_seal | pool criteria | median-gap separation* |
|---|---|---|---|---|---|---|---|
| per_seal (5/seal) | 46.5 | 25.0 | 728 | 1.000 | 0 | 44/46 | 540 |
| disagree | 48.4 | 23.3 | 679 | 0.9885 | 49 | 44/46 | 486 |
| none | 48.9 | 23.5 | 679 | 0.9862 | 76 | 44/46 | 475 |
*sum of the median gaps over the 18 pairwise criteria (bigger = group A vs B separated more).
Facts: pass rate is identical (44/46) in all three. 522 of 1,354 sealed scored products are class E and 313 class D, where the penalty only pushes them further down a floor already near 0 (double count of sugar/sat fat/sodium that Nutri-Score already scored); 519 are class A-C, where the seal says something the algorithm missed (e.g. Chocolisto B with sugar seal, Trident B with sweetener seal, Milo C). Full removal widens nothing useful and loses 12% of separation; keeping it everywhere compresses 49 D-class products into Malo. Decision: "disagree" (penalty only where the algorithms disagree). Evidence basis: FOP evidence supports seals as display, not as scoring input (benchmark 4). Spec 4.x says seals "subtract", so this is an owner decision; per_seal is one constant away.

## 4. Weights sensitivity (nutrition 45-70 / additives 10-35 / processing 5-30, step 5, sum 100 -> 27 valid settings; sample + 46 testable criteria)
| setting | Spearman vs 55/25/20 | products changing band (of 2,248) | criteria pass |
|---|---|---|---|
| 55/25/20 (baseline) | 1.0000 | 0 | 44 |
| 50/25/25 | 0.9999 | 1 | 44 |
| 60/25/15 | 0.9999 | 0 | 44 |
| 60/30/10 (Yuka-like) | 0.9995 | 6 | 44 |
| 45/25/30 | 0.9997 | 2 | 44 |
| 65/20/15 | 0.9998 | 0 | 44 |
| 70/10/20 (extreme) | 0.9984 | 9 | 44 |
| 60/10/30 (extreme) | 0.9979 | 10 | 44 |
All 27: Spearman vs baseline min 0.9979; all-pairs min 0.9962 / mean 0.9990; max 10 products (0.4%) change band; criteria pass 44/46 everywhere, same two failures. Marginal means by weight level are flat (95.7% for every level). Conclusion: the whole grid is one stable region; no setting is clearly better, so 55/25/20 stays and is, honestly, a design choice with almost no empirical consequence.
Why so flat (important for the method page): the offsetting guard (final <= min(class top, Nutrition + 10)) binds for 813 of 2,248 products (36%) and the caps bind for most of the rest, so the Nutri-Score class decides the band. Stress test with the guard switched off: Spearman falls to 0.968-0.9999, up to 9.4% of products change band, criteria pass 37-43 and depends on the weights (higher nutrition weight passes more, 70/10/20 gives 43). So the guard, not the weights, is what makes the score stable. Guard margin test (55/25/20): margin 4/6/8/10 -> 44 pass; 15 or none -> 43 (criterion 26 breaks); 10 kept.
Plateaus (side effect of guard + caps), sample scored: 346 products at exactly 24, 338 at 49, 200 at exactly 74, 104 at 69. 15% of products tie at 24; ranking inside a band is therefore coarse. A sub-ordering tie-break (e.g. by Nutri-Score raw points) would fix this without changing bands; not done (out of scope).

## 5. HSR-style benchmark and NOVA-like groups (processing markers count)
Score >= 50 (Bueno+) is used as the analogue of HSR >= 2.5 stars; ceiling from the HSR audit = 73.7% of UPF at >= 2.5 stars.
| group (needs an ingredient list) | sample n | mean score | Bueno+ | Excelente | pool n | pool mean | pool Bueno+ |
|---|---|---|---|---|---|---|---|
| G1 minimally processed-like (<= 4 ingredients, no additive) | 169 | 58.8 | 52.7% | 26.6% | 322 | 54.6 | 46.0% |
| G2/3 processed-like (no UPF marker) | 197 | 50.6 | 44.2% | 14.2% | 453 | 47.8 | 38.9% |
| G4 UPF-like (>= 1 marker) = **halo rate** | 746 | 44.2 | **30.4%** | 4.2% | 1,538 | 42.3 | **27.2%** |
| markers 0 / 1 / 2 / 3+ (mean) | 366 / 301 / 169 / 276 | 54.4 / 47.0 / 44.8 / 40.8 | 48 / 36 / 34 / 23% | | 775 / 611 / 357 / 570 | 50.7 / 44.4 / 40.4 / 41.4 | 42 / 31 / 26 / 24% |
UPF-halo 30.4% (sample) / 27.2% (pool) is far below the 73.7% ceiling, and score falls monotonically with marker count in the sample (pool 2 -> 3+ is flat, 40.4 vs 41.4). Caveat: groups are our marker proxy, not a human NOVA labelling, and are partly circular (markers feed the Processing part). The G1-G4 gap (14.6 points) is the marker effect plus its correlation with nutrients.

## 6. Criteria: remaining failures (44 pass / 2 fail / 3 NODATA = 95.7%)
| # | verdict | detail |
|---|---|---|
| 7 jugo/nectar con azucar < jugo 100% | **criteria selector fault, not scorer** | medians tie 24/24 because the two groups overlap (same "Jugo Hit Naranja"), and the regex `jugo` matches "Sazonador MAGGI jugoso al sarten". With disjoint selectors (`\bnectar\b|refresco de fruta|\bjugo\b.*(azucar|sabor)` vs `\bjugo\b|\bzumo\b` excluding nectar/bebida/refresco/azucar/jugoso, n 19 / 20) medians are 24 vs 30.5 = PASS. criteria_food.py not edited (comparability); recommended patch above. Would give 45/46 = 97.8%. |
| 31 caldo/cubo/sopa instantanea | **loader data fault** | 8 of 43 rows are dehydrated soups/creams with per-prepared-serving values (kcal 14-50, sodium 205-305) that score Bueno 69; cubes have kcal missing and sodium 173-190 mg/100 g (per cube). Fix the data (below), not the scorer. |
NODATA unchanged: malta, fruta en almibar, panela vs azucar (n too small).

## 7. Changed constants (score_food_cal2.py vs cal, VERSION score_food-v1-cal2-2026-12-20)
| constant | run 1 | run 2 |
|---|---|---|
| SEAL_MODE (new) | - | "disagree" (alternatives "per_seal", "none") |
| SEAL_PENALTY | 5 per seal always | 5 per seal, only when NS class A-C |
| SENSORY_DEDUCT / SENSORY_DEDUCT_MAX (new) | - | 5 per trigger / 10 |
| who_gate cap 74 (CAP_GATE) | any trigger | nutrient triggers only (sat fat, trans, free sugar, sodium) |
| CAP_DRINK_GATE 49 | unchanged | unchanged (still applies to drinks with sensory triggers; 22 sensory-only drinks in the sample hit it) |
| REGULATOR_A3 (new) | - | E171, E127, E128, E173, E924, E924a; nitrites A3 in processed meat only |
| OBSERVATIONAL / REGULATORY_WARN (new) | - | evidence tags (sweeteners, emulsifiers, gums, caramels, polyols, starches / Southampton colours) |
| ADD_DB / ADD_NAMES | - | + E128 (rojo 2G), E173; additive output gets `evidence` |
| CEILING_MARGIN (new, was literal 10) | 10 | 10 (tested 4-15) |
| W_NUTRITION/ADDITIVES/PROCESSING | .55/.25/.20 | .55/.25/.20 |
| flavour detection | any "flavor" | strips "added for flavor (and balance)", "para dar sabor" first |
| water ingredient words | Spanish | + water, carbon dioxide, artesian, mineral |
| BEVERAGE_CAT, DISCRETIONARY_TERMS | - | + speed max, red bull, monster energy, vive 100, vive100, amper, rockstar |
Code structure: `_finalize(ctx, w)` holds combine + guard + deduction + caps; `score_food(product, _ctx=None)` fills ctx. Output additives gain `evidence`; reasons gain "solo sensorial" and "Evidencia solo observacional".
Tests changed/added: test_who_gate_caps_best_band rewritten (sweetener -> deduction, nutrient trigger -> cap 74); new: a3_only_regulator_grade, cohort_only_additives_no_cap_and_tagged, regulator_additives_still_cap (E128, E171), nitrite_a3_only_in_processed_meat, sensory_gate_is_deduction_capped_at_max, seal_modes, finalize_matches_score_and_weights_move_scores, weights_default_sum_100, energy_drink_name_and_mineral_water_flavor_phrase.

## 8. Data-fix list (loader/data faults, not scorer; counts over the 6,604 pool)
| fault | rows | example EANs |
|---|---|---|
| Dehydrated soups/creams stored per prepared serving (kcal 14-50, sodium ~200-300); one row has kcal = sodium = 384.6 (duplicated value) | ~8 | 7702024015215, 7702024015307, 7702024534044, 7702024600848, 7702024796169, 7702024015185 |
| Caldo en cubo stores per-cube values (kcal missing, sodium 173-190 mg/100 g) | 8 | 7702024006282, 7702024008255, 7702024027577, 7702024045304, 7702024542124 |
| Ice cream per-serving or implausible (sugar 0-2 g, kcal 51-132 with fat < 3 g) | 6 | 7708479655525 (sugar 0), 7708479655495, 7709990151817, 7708479655600, 7708479655648, 7702011130389 |
| Sodium unit error (mg x1000: 35,000-563,000 mg/100 g) | 26 | 7702011007018 (563,000), 7702354253585 (35,000) |
| `ingredients` field holds nutrition-panel OCR text instead of ingredients | 29 | 7702014568844, 7702024015307, 7708507552123, 7701023414050 |
| `basis` = "ml" on a non-drink (vinagres, butter spray) so it scores with the drink model | 54 | 0196005720040 (Crisco butter spray, 49 as a drink), 7702020055185 |
| Sugars > carbohydrates | 13 | 7702011161345, 7702345733096, 7702993047583 |
| Energy off by > 50% vs macros | 126 | 7702011161345, 7702011270597, 7702011272751 |
| Saturated fat > total fat | 6 | 7702011082299, 7707521913996, 7701001654249 |
| Negative protein (-8.33, treated as missing) | 1 | 7702011074294 |
| Category tag `en:beverages` etc. is unreliable (251 non-drinks tagged) and "Speed Max" has no ingredients | - | 55548311 |

## 9. Open items for the owner
1. Seal mode: "disagree" chosen on data (pass rate tie, less compression); spec says seals subtract in all cases, so confirm.
2. Sweetener/emulsifier-only products can now reach Excelente (e.g. sucralose yogurt 78; 21 sample products moved Bueno>Excelente). Deduction 10 per trigger halves that again but loses one criterion; decide.
3. Plateaus at 24/49/74 (15%, 15%, 9% of scored): a tie-break by Nutri-Score raw points inside a band would restore ranking resolution.
4. Apply the criterion-7 selector patch and the data fixes above, then re-run (expected 45/46, then #31 becomes testable).
5. Method-page wording: weights are a design choice and the score is stable across 27 settings because the class-based guard decides the band; no outcome validation exists for any weighting (benchmark 4).
6. Not run (no panel data): golden-set panel, seal kappa vs experts.
