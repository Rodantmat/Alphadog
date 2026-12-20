# Calibration - score_clean (cleaning / household), run 1, 2026-12-20

Read-only: SELECTs on cpdb (product_flags.domain='cleaning'), nothing written. Code: scoring/score_clean.py (score_clean-v1-2026-12-20),
KB scoring/clean_kb.json (generator work/gen_clean_kb.py), tests scoring/test_score_clean.py (49, all pass), criteria scoring/criteria_clean.py (31).
Pools: work/calib_clean/ing250.json (all 250 rows with domain 'cleaning' AND has_ingredients), work/calib_clean/names500.json (md5-ordered sample of 500 of the
11,634 'cleaning' rows without ingredients).

## 1. Finding that matters most: the pipeline's "cleaning" domain is polluted
Of the 250 "cleaning with ingredients" only **86 are household chemicals**. 164 are mis-classified (sodas, plant milks, mineral water, diapers, pads, facial
cleansers, baby creams: the domain regex matches "aseo", "agua", "limpieza", "cloro" inside "clorofila" etc.). Same in the name-only sample: 297/500 are
accessories (brooms, bags, gloves, dog harnesses, baby tubs) or non-cleaning items. score_clean returns band "No aplica" for these and never scores them.
**Action for the loader/flags owner:** fix product_flags.domain for these rows (the true chemical-cleaner universe is about 31% of 11,634 = ~3,600 plus the 86).

## 2. Results on the 86 real cleaners with ingredients
| Band | n | share of 84 scored |
|---|---|---|
| Excelente (75-100) | 26 | 31% |
| Bueno (50-74) | 56 | 67% |
| Regular (25-49) | 2 | 2% |
| Malo (0-24) | 0 | 0% |
| Sin datos (marketing text / unusable list) | 2 | - |
Mean 70.9. Confidence: alta 21, media 45, baja 18.

| Subcategory | n | min | median | max | Excelente | Bueno | Regular |
|---|---|---|---|---|---|---|---|
| air_freshener | 30 | 42 | 64.5 | 74 | 0 | 29 | 1 |
| laundry | 11 | 74 | 79 | 83 | 7 | 4 | 0 |
| dish | 10 | 64 | 83.5 | 88 | 7 | 3 | 0 |
| all_purpose | 8 | 64 | 74 | 86 | 3 | 5 | 0 |
| insecticide | 7 | 51 | 54 | 64 | 0 | 7 | 0 |
| softener | 6 | 64 | 83 | 84 | 5 | 1 | 0 |
| bleach | 3 | 69 | 69 | 69 | 0 | 3 | 0 |
| disinfectant | 2 | 74 | 74 | 74 | 0 | 2 | 0 |
| polish / bathroom / floor | 2 / 2 / 2 | 59 / 79 / 72 | 68 / 83 / 79.5 | 77 / 87 / 87 | 1 / 2 / 1 | 1 / 0 / 1 | 0 |
| drain | 1 | 49 | 49 | 49 | 0 | 0 | 1 |
Most frequent deductions: generic-list transparency 74 rows, undisclosed fragrance 70, nonionic surfactant 33, unspecified preservative 20, flammable solvent 19,
propellant 17, isothiazolinone 9 (all capped at 64), pyrethroid 7, hypochlorite 4, disinfectant quat 3.

Name-only sample (500): 297 "No aplica", 203 "Sin datos" with a subcategory and warnings but no score. Warnings fired: insecticide 6/6 insecticide rows, bleach-mixing 2/2
bleach rows, spray/flammable 7, keep-out 78. Subcategory coverage in retailer chemical categories: 98%.

## 3. Criteria suite (scoring/criteria_clean.py): 31 PASS, 0 FAIL, 0 NODATA (6 synthetic probe rows labelled `synthetic-*` fill the drain / ammonia / CMR cases that the real data lacks)
Honest limits: (a) the criteria are design invariants (hazard-by-design products never Excelente, warnings always present, no score without data), written
AFTER seeing the first outputs and the scorer was adjusted until they held, so 100% is a consistency check, not independent validation; (b) there is no
GABA/ICBF equivalent for cleaners and no independent expert score for these 86 products; (c) EWG's cleaning ratings cannot be ingested (terms) and were
not used. Version history of the tuning: v0 gave "Excelente" to the large majority of the real cleaners (79 of 250 rows incl. mis-classified ones) (no sensitiser caps, fragrance 4 points); added sensitiser cap 64, acute cap 49,
respiratory (quat) cap 74, subcategory caps, generic-list transparency deduction (replaced a hard cap that flattened 20 products at 69), air-freshener
exposure multiplier 2.5 for fragrance/propellant/flammable solvent, 100%-fragrance concentration factor x2, NaOH as pH regulator in laundry/dish (6 points, not 25),
percarbonate 8, hydrocarbon distillate 14 + cap 59.

## 4. Design choices that are NOT evidence-derived (flag them on the method page)
All point values (fragrance 6, LAS 3, isothiazolinone 14, pyrethroid 22, ...) and caps (64/49/74/69) are design choices scaled to the severity of the cited regulator
classification; no study fits such weights. Evidence labels: isothiazolinones/formaldehyde releasers STRONG (patch-test meta-analyses 2026), quats MODERATE
(occupational asthma series; household evidence is spray-level, RR 1.49 for weekly spray use), pyrethroid hazards regulator-level but EPA found no residential
risk of concern at labelled use for imiprothrin/prallethrin/cypermethrin (so the insecticide cap is a precaution, said so in the hazard text), fragrance allergens
STRONG for patch tests / WEAK for the dose in a household product.
Known over-generosity: 31% Excelente may still be high because ingredient lists in the DB are partial label reads and generic categories hide hazards; the
transparency deduction (max 10) and confidence-baja cap 74 mitigate. Recalibrate when more complete lists arrive (see clean_data_sources.md).

## 5. Next calibration steps (not done)
1. Golden set of ~40 cleaners with full SDS: compare class assignment vs SDS GHS classes (precision/recall of hazard classes, target >= 90%).
2. Check Safer Choice-certified product families (if any are sold in Colombia) all score >= Bueno.
3. Neutrality test (same recipe, other brand) is in the unit tests; add the sensitivity grid on weights (+-30%) and report rank stability, as for food.
4. Re-run criteria after the domain fix and after back-of-pack OCR adds ingredient lists.
