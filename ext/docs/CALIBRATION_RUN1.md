# Calibration run 1 - score_food (spec 4.6), 2026-12-20

Pool: all 6,604 rows of cpdb.products JOIN cpdb.nutrition_100 (read-only SELECTs, 14 chunks of <=500, normalised nutrient columns mapped to
per_100 keys). Sample: 3,124 products, stratified over 38 heuristic subcategories (regex on name + retailer category, helper
work/calib/classify.py), cap 110 per subcategory; every subcategory with >= 50 available is >= 50. Raw sample: work/calib_sample.jsonl.
Subcategories < 50 available: malta 9, gaseosa_zero 11, congelado_preparado 11, energizante 12, formula_infantil 23, postre_gelatina 27,
barra_cereal 29, agua 31, compota_bebe 40, endulzante_azucar 44. Cosmetics/cleaning are not in cpdb food data (not testable here).

## Overall bands (n = 3,124)
| | Excelente | Bueno | Regular | Malo | Sin datos |
|---|---|---|---|---|---|
| before | 246 | 773 | 471 | 758 | 876 |
| after (score_food_cal.py) | 236 | 660 | 624 | 728 | 876 |

Sin datos 28% = data gaps (216 missing sodium, 203 missing sugars, 84 supplements out of scope); embutido 54%, supplements 82%.
Not changed (honest-missing policy).

## Per-category before > after (percent of scored products Bueno+ / percent of all Malo)
See work/calib/before.txt and work/calib/after.txt for full band counts. Key rows:
| subcat | n | %SinDatos | %Bueno+ before > after | underkill flag before > after |
|---|---|---|---|---|
| embutido | 110 | 54 | 41 > 2 | YES > no |
| gaseosa | 110 | 21 | 30 > 5 | YES > no |
| caramelo_goma | 110 | 22 | 22 > 14 | YES > no |
| helado | 110 | 24 | 45 > 1 | - |
| papas_snack | 110 | 20 | 24 > 27 | YES > YES (see note) |
| gaseosa_zero | 11 | 27 | 38 > 38 | YES > YES (see note) |
| arequipe_bocadillo | 110 | 15 | 22 > 21 | - |
| leche_saborizada | 110 | 11 | 28 > 22 | - |
| aceite_grasa | 93 | 17 | 35 > 25 | - |
Overkill (>80% Malo or <35 score): none before or after (worst: chocolate_cacao 65% Malo, malta 44%, postre_gelatina 44%).
Note: the remaining papas_snack / gaseosa_zero flags are bucket noise from my regex classifier (nuts, protein bars, muffins, sugar-free
chocolate land in those buckets), not scorer errors; true chips/zero sodas are capped at Regular after the fix.

UPF-halo (products with >= 1 flavour/colour/sweetener marker scoring Bueno+): before 205/626 = 32.7%, after 177/626 = 28.3%.
Remaining halo is mostly clean-profile plant drinks, cereals, teas, yogurts (CSPI rule, intended). A PROC_WEIGHTS bump (flavour/sweetener
20>28, colour 15>22) only moved it to 27.6%: rejected (not worth the churn). Real lever needs a code rule (cap when >= 2 sensory markers).

## Criteria suite (scoring/criteria_food.py, 49 criteria, run on the 6,604 real products, selectors by name regex)
| | PASS | FAIL | NODATA | pass rate of testable |
|---|---|---|---|---|
| before | 34 | 12 | 3 | 74% |
| after | 42 | 4 | 3 | 91% |
Failures after: #7 jugo/nectar con azucar vs jugo 100% (medians 24 vs 24: Nutri-Score 2023 beverage table puts 10-11 g sugar juice in E;
tie), #13 agua 89% Excelente (needs 90%; one flavoured sparkling water + a mislabelled "Agua Line"), #15 energizantes 83% (a "Speed Max" row without
ml basis or name keyword scores 84), #31 caldo/cubo 81% (rows carry per-cube values: kcal 0, sodium ~170 mg/100 g, a data/normalisation problem).
NODATA: malta (3 rows), fruta en almibar, panela vs azucar (n too small).

## Changed constants (scoring/score_food_cal.py; score_food.py untouched; VERSION score_food-v1-cal1-2026-12-20)
| constant | change |
|---|---|
| CAP_PROCESSED_MEAT (new) | 49: processed meat never Bueno |
| CAP_DISCRETIONARY (new) | 49 for terms in DISCRETIONARY_TERMS (helado, gomas/caramelos, bocadillo/arequipe/leche condensada, papas fritas/chips/chicharron, gaseosa brands/malta/energizante, caldo, mayonesa) |
| DISCRETIONARY_TERMS (new) | list above |
| PROCESSED_MEAT | + pernil, lomo de cerdo, pechuga de pavo, jamon de pavo, cochinillo, luncheon, pinchos, apanado(s), especial de pavo, carnes frias/maduradas |
| BEVERAGE_CAT | + coca cola, pepsi, sprite, fanta, colombiana, kola, postobon, quatro, schweppes, ginger ale, kombucha, refresco de fruta |
| NOT_BEVERAGE | + frutos secos, nueces y semillas, mani y mezclas, mani, nueces, almendras, dulces y chocolates, confiteria, galletas, papas fritas, rosquitas, dulces tipicos, gomitas, caramelos, chocolates, pasabocas (fixes real bug: parent category "Bebidas, snacks y dulces/..." made nuts, sweets and biscuits score as drinks) |
Code hook: 5 lines before the final rounding (apply cap when processed_meat or hay matches DISCRETIONARY_TERMS, not for water).
Tests: 40/40 pass on score_food.py and 40/40 on score_food_cal.py (test_score_food_cal.py = same tests, import swapped).

## Open items for the owner
1. The new caps are design choices on top of Nutri-Score (like CAP_DRINK_GATE): candy/chips/ice cream/soda/processed meat capped at Regular. Confirm.
2. Data: bouillon cubes and several ice creams store per-serving values (kcal 0, sugar 0-2 g): fix in loader, not scorer.
3. Juice 100% vs nectar tie follows NS2023; decide whether a juice floor is wanted.
4. Subcategories come from my regex classifier; a proper category taxonomy would make per-category checks more reliable.
5. Not run: golden-set panel, seal kappa, Spearman (no panel data yet).
