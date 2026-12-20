# Calibration: score_supp (supplements and OTC information cards)

Version: score_supp-v1-2026-12-20. Read-only data from cpdb (SELECT only). No push, no deploy, no DB writes.
The score measures LABEL SAFETY AND TRANSPARENCY, never efficacy. Medicines get band "Informacion", score None.

## 1. Data used
| Set | Rows | Notes |
|---|---|---|
| domain=supplement | 1,154 (312 with ingredients) | all rows, work/calib_supp/supp_rows.json |
| domain=medicine | 1,781 of ~8,977 (281 with ingredients, plus a 1,500-row md5-ordered sample without) | work/calib_supp/med_rows.json |

## 2. Before / after (run 1 vs final)
### Supplement domain, band distribution
| Group | Run 1 | Final |
|---|---|---|
| With ingredients (312) | Bueno 257, Sin datos 25, Regular 21, Malo 9 | Bueno 269, Regular 21, Malo 1, Sin datos 21 |
| No ingredients (842) | Sin datos 766, Malo 31, Bueno 45 | Sin datos 813, Bueno 28, Malo 1 |
| ul_exceeded alerts | 49 (pack weight and "Vita C" read as vit A) | 7 |

### Supplement domain, final alert counts
proprietary_blend 63, additives 59, stimulant_unquantified 34, heavy_metals_note 15, cat_weight_loss 15, sport_no_seal 11, ul_efsa 10, caffeine 7, ul_exceeded 7, sugar_gummy 3, melatonin 2, caffeine_high 1, melatonin_gummies 1.
Kinds: suplemento 1,060; cosmetic (out of scope) 54; special_nutrition (Pediasure/Ensure) 38; not_in_scope 2.

### Medicine domain (1,781 rows), final
| Group | Result |
|---|---|
| With ingredients (281) | Informacion 128, Bueno 83, Sin datos 67, Malo 2, Regular 1 |
| No ingredients (1,500) | Informacion 1,318, Sin datos 160, Bueno 18, Malo 2, Regular 2 |
| Kinds | medicamento 1,446; supplements misfiled as medicine and now scored 209; food 45; pet/razor/other not_in_scope 46; cosmetic 28; not_medicine 5; special_nutrition 2 |

## 3. Fixes made during calibration (cause, fix)
| Issue | Fix |
|---|---|
| Pack weights ("x 180g") and "Vita C" read as dose / vit A | strict name-dose rule (single nutrient, mcg/mg/UI only, near the alias); `[\s-]+` separators |
| B6 105 mg scored 4 | graded UL tiers, total deduction capped at 45 |
| Niacinamide flagged against the 35 mg nicotinic-acid UL | niacinamide uses EFSA 900 mg only |
| "Vitamin A (beta-carotene)" flagged against retinol UL | routed to beta_carotene (no UL) |
| Compound minerals overstated elemental dose | amount dropped unless salt fraction known |
| Hidden-drug false positive from warning text | scans only name and parsed row names |
| Arnica gel flagged toxic plant | topical forms out of scope in supplement domain |
| Chocolate and creams filed as medicine | NOT_MED_RX, strict cosmetic guard, medicine KB checked first |
| `{Unit(s)}` / `Gram(s)` broke the splitter, CFU lost | pre-normalisation |
| HTML blocks merged into one row | closing block tags become row separators (found by test_html_and_entities_stripped) |

## 4. Criteria run (scoring/criteria_supp.py, run from repo root)
26 pool criteria plus 22 synthetic probes. All runnable criteria PASS. NODATA (no matching names in the sampled rows, covered by probes instead): criteria 1, 3, 4, 5, 6, 7 (weight-loss, melatonin gummies, sexual, muscle, INVIMA-alert names, sin-registro names).
Tests: `python3 scoring/test_score_supp.py` gives 79/79 passed.

## 5. Findings for the coordinator
1. The `domain` column is unreliable. Medicine holds vitamins, chocolate, razors, pet products, Rx drugs. Supplement holds cosmetics, Pediasure/Ensure and pet supplements. Real supplements sit elsewhere: VITAFER-L (INVIMA tadalafil alert) in "other"; melatonin gummies in personal_care/other/food; adelgazantes and potenciadores in food/medicine/personal_care. Route with `looks_like_supplement()` rather than the domain.
2. The DB has no registro sanitario field, so registration is read from text. With no visible registro the score is capped at 74, so no product reaches Excelente until registro is captured. This is deliberate.
3. About 600 of the sampled medicine cards have no identified active ingredient (brand names). MED_KB needs expansion.

## 6. Unverifiable or heuristic items
| Item | Status |
|---|---|
| TOXIC_PLANTS beyond the 8 confirmed in the INVIMA March 2025 list (Arnica oral, Acorus calamus, Allamanda, Aristolochia, Asclepias curassavica, Lantana camara, Mimosa pudica, Rauvolfia serpentina) | general toxicology, not checked against the PDF |
| MED_KB strengths, max daily doses, pregnancy and children rows | from general pharmacology, MedlinePlus not re-fetched line by line |
| Caffeine 400/200 mg, biotin lab interference, vit K/warfarin, St John's wort | from NIH ODS/MedlinePlus knowledge, not re-fetched |
| Registro number regex | heuristic |
| Salt elemental fractions | typical values |
| EFSA age bands mapped to IOM bands | approximate; EFSA has no UL for iron, vit C, manganese, K |
| ALERT_BLOCKLIST | copied from INVIMA alerts (Sep 2025, Sep 2026, Oct 2026); refresh from cpdb.invima_alerts |

## 7. Sources (as cited in score_supp.py)
Res. 810/2021 table 9 (VRN, unchanged by Res. 2492/2022); IOM/NASEM DRI UL tables; EFSA UL summary v11 (Aug 2025); Decreto 3249/2006 (arts. 3, 9, 20-21); Res. 3096/2007 claims; INVIMA toxic plant list (Mar 2025, Decreto 2266/2004); INVIMA alerts; JAMA 2023 melatonin gummies; JAMA Netw Open 2018 FDA tainted products; USADA 2026 seal programmes; Consumer Reports Oct 2025 (lead in plant proteins); DSLD and MedlinePlus public-domain data.
