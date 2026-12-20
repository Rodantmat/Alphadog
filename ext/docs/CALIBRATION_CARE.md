# Calibration of scoring/score_care.py (personal care)

Version: score_care-v1-2026-12-20. Sample: 5,535 `personal_care`-domain products with ingredient text (`work/care/care_sample.jsonl`, read-only SQL, stratified over subcategories). Reproduce: `python3 scoring/criteria_care.py`, `python3 scoring/test_score_care.py`.

## 1. Population
| Item | n |
|---|---|
| Rows | 5,535 |
| Out of scope (supplements, pets, medicines mislabeled as personal_care) | 292 |
| Sin datos (no INCI, claims text, <4 recognised tokens, coverage <0.4) | 1,556 (28%, incl. the 292) |
| Scored | 3,979 |

## 2. K sweep (penalty scale), first pass, scored only
| K | Excelente | Bueno | Regular | Malo |
|---|---|---|---|---|
| 1 | 96.9% | 0.8% | 2.4% | 0.0% |
| 2 | 96.0% | 1.6% | 1.4% | 1.0% |
| 3 | 87.9% | 9.5% | 0.5% | 2.1% |
| 4 (chosen) | 81.1% | 15.5% | 0.9% | 2.5% |
| 5 | 75.6% | 17.2% | 4.4% | 2.8% |

K=1-2 compressed 96% into Excelente (no discrimination). K=4 keeps clean products Excelente and separates endocrine UV filters, fragrance-heavy and preservative-allergen products. Chosen by the anchor criteria, not by hitting a target shape.

## 3. Before / after (final pass)
| Band | Before fixes (K=4, first run) | After fixes |
|---|---|---|
| Excelente | 3,260 | 3,289 (82.7% of scored) |
| Bueno | 601 | 577 (14.5%) |
| Regular | 113 | 105 (2.6%) |
| Malo | 13 | 8 (0.2%) |
| Sin datos | 1,548 | 1,556 |

Fixes: free-from claim text no longer parsed as INCI (false coal tar / hydroquinone / BP-3 hits), "A (and) B" trade-mix and "A and B" tokens split (hid MCI/MI inside DMDM-hydantoin mixes), percent and parenthesis parsing (declared % over EU limit now works; fluoride ppm in parentheses), nappy regex no longer matches "pomada", hair-dye INCI fallback (PPD/aminophenols) only for non-cream names, leave-in/styling creams not treated as rinse-off shampoo, UV filters x0.6 outside sunscreen/SPF-claim products, D5/D6 rinse-off assumption removed, `info` class never carries penalty, zinc pyrithione text clarifies SCCS had found it safe (ban follows CMR classification).

## 4. Hazard prevalence (scored n=3,979)
| Measure | n | % |
|---|---|---|
| No penalised ingredient | 1,129 | 28% |
| Only fragrance-class penalty ("perfume-only") | 407 | 10.2%; all remain Bueno or Excelente |
| Legal cap (<=49) applied | 49 | 1.2% |
| Excelente with a prohibited ingredient | 0 | 0% |
| Regular/Malo with a single penalised ingredient (overkill candidates) | 4 | 0.1%; all legal facts (homosalate in aerosol, MI leave-on, lilial, 4-MBC) |
| Confidence >= 0.7 | 3,877 | 97% |
| "Sin fragancia" personal flag raised | 2,129 | 53% |

Top hazard ids: linalool 670, limonene 600, microplastics 517, alcohol denat 424, propylene glycol 420, D5/D6 356, BHT 324, TiO2 316. Class counts: allergen_fragrance 4,873, irritant 1,401, endocrine 1,127, iarc 649, environmental 528, restricted_use 431, allergen_preservative 319, prohibited_eu 67.

## 5. Median score by subcategory (scored)
makeup 90 (n=2,270), face_body_cream 89, conditioner 93, shampoo 91, deodorant 82, perfume 85, baby_care 89, sunscreen 83, hair_dye 96, soap_gel 95, hair_styling 88.5, nail 100, toothpaste 90, mouthwash 98. Lowest medians are deodorant (spray x1.3, aluminium, fragrance) and sunscreen (endocrine filters), as intended.

## 6. Criteria (`scoring/criteria_care.py`, 44 criteria)
PASS 34, FAIL 2, NODATA 8; pass rate of testable 94%.

| # | Result | Note |
|---|---|---|
| 9 | FAIL 88% vs 90% | MCI/MI in leave-on creams: 7 of 8 are Regular or worse; one baby hair cream (slash-joined "DMDM hydantoin/methylchloroisothiazolinone") scores Bueno 62. Left as is. |
| 44 | FAIL 2.8% vs 3% | Share Regular-or-worse among scored. Real Colombian shelf is mostly compliant; threshold not tuned to pass. |
| 3-8, 11, 12 | NODATA | No real products with hydroquinone-aclarante, triclosan mouthwash, banned parabens, formaldehyde, nappy propylparaben, or enough MI-rinse pairs in the sample. These behaviours are covered by unit tests (all pass). |

## 7. Tests
`scoring/test_score_care.py`: 50 cases, 50 pass (prohibited, restricted-by-context, wrong-use, depigmenting cap, toothpaste fluoride, SPF info, microplastics note, EU limit context, declared % over limit, short-list rules, personal flags ranked by prevalence, comedogenicity info-only, INVIMA states, out-of-scope, determinism, monotonicity).

## 8. Known gaps
- 28% Sin datos is mostly marketing text or partial lists in the source data, not scorer failure.
- "makeup" is the fallback for the category "cosmetics" (2,537 rows); some non-makeup items land there. Subcategory is from name+category regex; no ML.
- 70 of 204 KB entries are memory-sourced and flagged "memory-unverified" (see care_kb.json `verified`).
- Doc discrepancies: benchmark_systems.md labels MI 11.5% / MCI-MI 9.0% / linalool HP 10.1% "NACDG 2025"; they are the 2021-22 cycle published 2025 (2023-24: MI 9.2%, MCI/MI 7.0%, linalool HP 8.7%). Homosalate is now face-only 7.34%; MI is rinse-off only at 0.0015%; D5 leave-on date 6 Jun 2027 (regulation) vs 6 Jun 2026 (ECHA page).
- Cleaning products and supplements are handled by score_clean.py / score_supp.py; no cleaning rows were recalibrated here.
