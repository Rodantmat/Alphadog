# Research: seal penalty, sweetened products, tie-breaking (food score, 2026-12-20)

Scope: read-only research for scoring/score_food_cal2.py (SEAL_MODE="disagree", SEAL_PENALTY=5, SENSORY_DEDUCT=5, SENSORY_DEDUCT_MAX=10, CAP_DRINK_GATE=49, CAP_GATE=74). Nothing pushed or deployed.

URL status legend. OPENED = fetched through the web_fetch tool (page text returned for that URL). EXCERPT = the page came back as a search-result excerpt (its text was returned, but I did not run a separate full-page fetch). NOT OPENED = named only as a link inside another page. No tool here can render a page in a browser, so "opened" means text retrieved, not screenshot-verified. Two Yuka facts live only in images (the letter-to-100 table) and could not be read.

---------------------------------------------------------------------
## Q1. SEAL PENALTY

### Recommendation
Keep the "disagree" idea, but tighten it:
1. Penalty applies only when the Nutri-Score class is A, B or C and at least one NUTRIENT seal fires (sodium, azucares, grasas saturadas, grasas trans).
2. 5 points per nutrient seal, applied inside the Nutrition part, capped at 10 total (2 seals). Current code is uncapped (5 x len(seals)) and counts the edulcorantes seal. Change both.
3. Exclude the "CONTIENE EDULCORANTES" seal from this penalty entirely. It is not a nutrient-threshold seal, it has no overlap with Nutri-Score for foods, and it is scored once under Q2. Counting it here and in Q2 is double counting.
4. Classes D and E: no seal penalty (Nutri-Score already scored the same nutrients; our own calibration shows 835 of 1,354 sealed products are D/E, where it only pushes down an already-low floor).
5. Keep the existing who_gate (<=74 when a nutrient seal-type trigger fires). That already guarantees no sealed product reaches "Excelente", so the penalty only affects position inside Bueno/Regular.
6. Always display the computed seals (our nutrient-derived seals, not the printed ones). Resolution 2492 only requires a seal when the nutrient was ADDED in a processed/ultra-processed product, and the MinSalud 2026 impact analysis and a FIAN audit (both from our SCORING_RESEARCH_V2 notes, not re-opened here) report about 24% of Bogota drinks that should carry seals carried none. "No printed seal" must never read as healthy.

Why not "always": D/E double count, no evidence for it. Why not "never": the Chile cross-tab below shows seals fire on 36.5% of class C and 14.5% of class B products, so Nutri-Score alone misses nutrient excess in the A-C zone that the PAHO-style thresholds catch. Why not per_seal uncapped: no source supports a particular magnitude; 3-4 stacked seals would be an arbitrary 15-20 points.

Evidence strength for the recommendation: LOW to MODERATE. The direction (seals add information where Nutri-Score is lenient) is supported by observational cross-tabs. The magnitude (5 / cap 10) has no published support; it is a design choice. Our calibration found criteria pass rate identical (44/46) for per_seal, disagree and none, so the data cannot discriminate between them either. Pick the lowest-regret option and label it a design choice.

### What other systems do with overlap
No system I found adds a warning-label penalty on top of a nutrient-profile score. Reasons from the sources:
- Chilean/Mexican/Colombian seals ARE a nutrient profile (thresholds on sodium, free sugars, saturated fat, trans fat; Chile and Mexico also calories). They are alternatives to Nutri-Score, not complements. PAHO (2022 policy study) reports governments chose warning systems precisely because graded or traffic-light systems like Nutri-Score were seen as potentially endorsing products.
- Nutri-Score, HSR and Food Compass 2.0 have no seal input. Yuka derives its nutrition part from Nutri-Score and adds a separate additive part; no seal term.
- So there is no external precedent for either "always" or "disagree"; the penalty is our own bridge between two profiles. That is why the mode must be justified by the disagreement data, not by another system.

### Seal vs Nutri-Score agreement (Latin America)
Chile basic basket, n=736 (OPENED, PMC9690311): share of products with 0 seals by Nutri-Score class: A 94.9%, B 85.5%, C 63.5%, D 23.6%, E 9.4%. So products with at least one seal: A 5.1%, B 14.5%, C 36.5%, D 76.4%, E 90.6%. Among A-C (444 products) 74 (16.7%) carry a seal. E products: 77.1% carry 3 seals. Caveat: Chilean seals include calories and use Chilean thresholds (sodium 400 mg, sugar 10 g, sat fat 4 g per 100 g solids), not the Colombian 10%-of-energy rule.
Mexico n=38,872 (OPENED, PLOS Med 2022): the Mexican nutrient profile classifies 19.1-23.8% of products as warning-free vs 19.7% for the PAHO model; Chile phase 1 and Brazil models were far more permissive (46-47% warning-free) and agreed least with PAHO (kappa < 0.432). The PAHO model is the strictest and is the one Colombia adopted in 2492/2022 (ABECE MinSalud, EXCERPT). Direction: seals are stricter than Nutri-Score on sodium, sat fat and free sugars, so A-C products with seals are real signal, not noise.
Colombia: MinSalud systematic review (EXCERPT) found the PAHO model flagged more Bogota products than the Chilean model (80.2% vs 66.4% eligible for warnings; a 2019 Bogota sample of 6,708 products).
Predictive validity: Navarra SUN cohort (EXCERPT, Frontiers Nutr 2022) found the Chilean warning-label score and Nutri-Score predicted all-cause mortality equally (HR Q4 vs Q1 1.51 vs 1.40; AIC 4264 vs 4266). Implication: the two profiles carry largely overlapping information, so stacking them fully (always) is not supported, and there is no incremental-validity study to size a combined penalty.
Consumer evidence (Colombia RCTs, EXCERPT, PLOS One 2022 and 2024, n about 8,000 each): warnings beat Nutri-Score for identifying products high in nutrients of concern and for lowering purchase intention. This is about communication, not scoring validity. Use it only to justify displaying seals prominently and never letting a sealed product look top-tier.

### The edulcorantes seal specifically
- Legal rule (Res. 2492/2022 art. 5, modifying art. 32, Table 17; OPENED via normograma SuperSalud and EXCERPT of the MinSalud PDF): "Cualquier cantidad de edulcorantes" in a processed or ultra-processed packaged food where sweeteners were added. Seal text "CONTIENE EDULCORANTES" (the "no recomendable en ninos" wording in our code is from the earlier design; the 2492 octagon text reads only "CONTIENE EDULCORANTES"). Not a nutrient threshold; any amount triggers it.
- Origin: MinSalud's 2022 impact analysis (EXCERPT) recommended adding "otros edulcorantes" and trans fat when adopting the PAHO model. PLOS Med 2022 states the PAHO model and Mexican profile evaluate NNS based on possible harm to children, and that the original Chile, Peru and Uruguay proposals had an NNS threshold that final regulations dropped due to food-industry interference. So Colombia and Mexico are the strictest on this point.
- Res. 810/2021 art. 33 positive seal also excludes products using caloric or non-caloric sweeteners (EXCERPT). The regulator therefore treats sweeteners as a quality marker, not only a warning.
- Nutri-Score overlap: only for beverages (2023 algorithm adds +4 N points for any NNS). For solid foods Nutri-Score gives no NNS signal, so a seal-driven or Q2 deduction does not double count there.
- Caveat for the code: GENERIC_SWEETENER terms ("edulcorante") count as NNS unless polyol. Colombian "edulcorantes" in the regulation may include polyols and caloric sweeteners ("calorico y/o no calorico" appears in art. 33). Our seal logic is stricter than WHO/Nutri-Score (which exclude polyols). Keep seal display per regulation; keep penalty logic on NNS only (Q2).

### Evidence table Q1
| # | Source | URL | Year | Finding | Strength | Status |
|---|---|---|---|---|---|---|
| 1 | Discrepancy between food classification systems (Chile, n=736) | https://pmc.ncbi.nlm.nih.gov/articles/PMC9690311 | 2022 | Share of products with seals by Nutri-Score class: A 5%, B 14.5%, C 36.5%, D 76%, E 91% | Moderate (one basket, Chilean thresholds) | OPENED |
| 2 | Evaluation of Mexican warning-label NP (n=38,872) | https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1003968 | 2022 | PAHO model strictest; Mexico NP near-perfect agreement; Chile phase 1, Brazil permissive; NNS criterion dropped in Chile/Peru/Uruguay | Moderate-high (large sample) | OPENED |
| 3 | Res. 2492/2022 text (SuperSalud compilation) | https://normograma.supersalud.gov.co/compilacion/docs/resolucion_minsaludps_2492_2022.htm | 2022 | Table 17 thresholds; edulcorantes = any amount; applies when nutrient added in processed/UPF product | Primary legal text | EXCERPT |
| 4 | MinSalud ABECE for 2492/810 | https://minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VS/PP/SNA/abece-aplicacion-resolucion-2492-2022-y-810-2021.pdf | 2025 | PAHO model adopted; edulcorantes and trans seals added; health/nutrition claims restricted when seals present | Primary regulator | EXCERPT |
| 5 | MinSalud AIN ex post | https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VS/PP/SSNAB/analisis-impacto-normativo-ext-post-etiquetado-frontal-alimentos-envasados.pdf | 2022 | Recommends PAHO NP incl. "otros edulcorantes" and trans fat | Primary regulator | EXCERPT |
| 6 | MinSalud NP model review (Colombia) | https://minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VS/PP/SSNAB/revision-sistematica-perfiles-nutrientes-etiquetado-frontal-advertencia.pdf | 2022 | Bogota 6,708 products: PAHO 80.2% vs Chile 66.4% eligible for warnings | Moderate | EXCERPT |
| 7 | Navarra SUN cohort, warning score vs Nutri-Score | https://www.frontiersin.org/journals/nutrition/articles/10.3389/fnut.2022.951738/full | 2022 | Equal mortality prediction (AIC 4264 vs 4266) | Moderate (Spanish cohort, Chilean thresholds) | EXCERPT |
| 8 | Colombia RCT 2022 / 2024 | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0263324 ; https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0303514 | 2022/2024 | Warnings outperform Nutri-Score on identifying high-in products and purchase intention | Moderate (online experiments); communication only | EXCERPT |
| 9 | PAHO policy study FOPNL Americas | https://www.paho.org/sites/default/files/2022-12/policy-study-front-pack-nutrition-labeling-americas.pdf | 2022 | Governments avoided graded/endorsing labels such as Nutri-Score | Policy view | EXCERPT |
| 10 | Uruguay policy process | https://pmc.ncbi.nlm.nih.gov/articles/PMC10195407 | 2021 | Uruguay moved away from the PAHO model toward Chile-based limits (more flexible for industry) | Descriptive | EXCERPT |

### Conflicting evidence Q1
- Chile/Uruguay argument: seals alone (no composite) are the "official" quality statement; adding a penalty duplicates it. Counter: our composite also includes additives and processing, so the seal penalty only repairs the nutrient part where Nutri-Score offsets (protein, fibre, fruit) hide an excess.
- Navarra cohort says both profiles predict equally; that argues for not stacking at full weight.
- Chile seals include calories and different thresholds, so the 16.7% disagreement rate is an upper-bound analogy, not a Colombian measurement. Our own pool numbers (519 sealed products in A-C of 1,354 sealed scored) are the right local figure.

### Uncertain
- Optimal magnitude (5 vs 3 vs 10) and cap: no data. Needs outcome-linked validation (none exists for Colombia).
- Whether seal-bearing A-C products are in fact worse in outcomes than seal-free A-C products at the same Nutri-Score: untested anywhere I found.

---------------------------------------------------------------------
## Q2. SWEETENED PRODUCTS

### Recommendation (numbers to implement)
- Trigger: any non-nutritive sweetener (NNS) per the Nutri-Score Appendix 3 definition: acesulfame K, aspartame, advantame, cyclamate, neotame, saccharin, sucralose, steviol glycosides (stevia), thaumatin, NHDC, plus new EU-authorised NNS. Polyols (sorbitol, mannitol, xylitol, erythritol, maltitol, isomalt, lactitol, polyglycitol) are NOT NNS in WHO 2023 and Nutri-Score; they stay at the current zero/limited treatment. Generic "edulcorante" with no named molecule: treat as NNS unless a polyol is named (as code already does).
- Deduction: 5 points, ONCE per product (a single trigger). Do not stack per molecule. Reason: every cohort exposure is total intake; no source supports dose-count or per-molecule weighting, and the single cohort that separates molecules (NutriNet-Sante, one population) is not replicated.
- Apply it whenever an NNS is present, not only when the WHO gate fires on sensory triggers alone. Today a product with a nutrient gate trigger plus NNS gets the 74 cap but no sweetener deduction; that is inconsistent. Keep SENSORY_DEDUCT_MAX = 10 across sweetener + flavour + colour, applied after the ceiling guard as today.
- Beverages: Nutri-Score 2023 already adds 4 negative points for NNS presence in drinks and the Scientific Committee's stated effect is "C to E; zero-sugar NNS drinks are C". Confirm the scorer's beverage N includes that +4 (the NS 2023 beverage table in the SPF FAQ). If it does, the extra 5-point deduction on a drink is a second counting of the same evidence, so for beverages use deduction 0 beyond the NS points and keep a cap. Suggested cap: <=69 (the C top, equal to Nutri-Score). Our current CAP_DRINK_GATE = 49 is stricter than Nutri-Score and than any regulator and is flagged in code as "design choice". Evidence supports "never A/B", not "never Bueno". If the owner wants to keep 49, label it a precautionary choice tied to the Colombian child-warning, not to the WHO evidence.
- Caps: total non-nutrient deductions (sweetener/flavour/colour max 10, plus seal penalty max 10) should not exceed 15 combined, so a clean product with one NNS plus two seals cannot lose more than 15 points through our own overlays.
- Never use the deduction to create a hard cap at 49 for a single NNS (that is Yuka's "red" cap; see below). Only regulator-grade hazards (A3: IARC 1/2A, EU-banned, FDA-revoked) justify a hard cap. IARC 2B for aspartame is below that bar (code comment already excludes IARC 2B).

### Strength of evidence per deduction level
| Level | Evidence for | Evidence against | Verdict |
|---|---|---|---|
| 0 (no deduction, only NS beverage points) | JECFA 2023 reaffirmed aspartame ADI 40 mg/kg; EFSA 2025 acesulfame K ADI 15 and "no safety concern", EFSA 2026 sucralose ADI 15 unchanged, "no safety concern at reported uses" (extension to fine bakery not concluded); NS and HSR give no NNS penalty for foods | WHO 2023 suggests NNS not be used for weight control or NCD risk reduction; cohort associations | Defensible for drinks (already in NS); weak for foods because WHO guidance is the newest, broadest source |
| 5 (recommended) | WHO 2023 conditional recommendation (low certainty): no long-term body-fat benefit, observational links to T2D, CVD, mortality; NS 2023 penalises NNS in drinks; Food Compass 2.0 scores artificial sweeteners/flavours/colours -1 on a 1-100 scale (small); Yuka orange/yellow additives are -6 to -15 | Low certainty, confounding and reverse causation; regulators say within ADI is safe | Best match to a "conditional, low-certainty" guideline: a modest nudge, not a verdict |
| 10 | Yuka -15 for orange; NutriNet-Sante CVD HR 1.09 overall | IARC 2B is hazard only (liver, limited); no dose-response in our data; double counts the seal and the WHO gate | Not supported; would overstate low-certainty evidence |
| Hard cap 49 (Yuka red) | Yuka lists sucralose red since 03/2023 and applies -30 plus 49 cap | Yuka's own method is a precautionary opinion; EFSA 2026 found no safety concern at current uses | Do not copy |

### Key numbers behind the recommendation
- WHO systematic review (Rios-Leyvraz and Montez 2022; 283 studies; OPENED via NCBI Bookshelf excerpt and WHO page): prospective cohorts: all-cause mortality HR 1.12 (1.05-1.19, very low certainty), CVD mortality 1.19 (1.07-1.32), CVD events 1.32 (1.17-1.50), stroke 1.19, hypertension 1.13, no association with overall cancer (HR 1.02, 0.95-1.09), bladder cancer OR 1.31 in case-control (very low). RCTs: energy intake -569 kJ/day, sugars -38 g/day, BP and lipids null.
- Guideline (WHO 2023): conditional recommendation, low certainty, applies to all NNS (acesulfame K, aspartame, advantame, cyclamates, neotame, saccharin, sucralose, stevia and derivatives); excludes polyols and low-calorie sugars; not relevant to people with pre-existing diabetes.
- IARC 2023: aspartame Group 2B (limited human evidence for hepatocellular carcinoma; three studies of artificially sweetened beverages; chance, bias or confounding not ruled out). JECFA the same month: no convincing evidence of harm, ADI 0-40 mg/kg bw unchanged; dietary exposure mean up to 10 mg/kg (children), below the ADI.
- NutriNet-Sante BMJ 2022 (103,388 adults): total artificial sweetener CVD HR 1.09 (1.01-1.18); cerebrovascular 1.18; aspartame cerebrovascular 1.17; acesulfame K CHD 1.40 (1.06-1.84); sucralose CHD 1.31 (1.00-1.71). One cohort, self-reported diet, absolute differences small (CVD 346 vs 314 per 100,000 person-years).
- ASB-mortality meta-analysis (Nutrition Journal 2024, EXCERPT): all-cause HR 1.13 (1.06-1.21), CVD mortality 1.26 (1.10-1.44), high heterogeneity (I2 66%, 52%).
- Cancer umbrella meta-analysis (Frontiers Med 2025, EXCERPT): artificial sweeteners overall RR 1.00 (0.94-1.06); ASB RR 0.98 (0.96-1.01). Cancer signal weak outside the aspartame-liver hazard flag.
- Nutri-Score 2023 beverages (OPENED, SPF FAQ): NNS = presence/absence, 4 points in N; scientific rationale "not promote NNS, avoid substitution of sugar by NNS"; drinks with NNS land C-E, 0 sugar = C; sugar <2 g/100 mL without NNS can reach B.
- HSR (EXCERPT, HSR site): calculator uses energy, saturated fat, sodium, sugars, FVNL, protein, fibre; "does not consider other health effects of ingredients" so NNS has no direct penalty (diet drinks score through energy and sugars only).
- Yuka (OPENED): additives scored yellow -6, orange -15, red -30 plus cap 49; red needs serious effects + high level of evidence (IARC/EFSA/etc. or converging studies) + exposure of concern. Sucralose moved yellow to red in 03/2023; cyclamate red to orange; erythritol green to yellow. Yuka does not rate sweeteners as products.
- Food Compass 2.0 (OPENED, Nature Food 2024; supplement EXCERPT): additives domain has "artificial sweeteners, flavors or colors" as ONE attribute scored -1 or 0 (present/absent) on the 1-100 scale. Only 321 branded items had ingredient data, i.e. the weight is small and the evidence base thin.

### Evidence table Q2
| # | Source | URL | Year | Finding | Strength | Status |
|---|---|---|---|---|---|---|
| 1 | WHO guideline, use of non-sugar sweeteners | https://iris.who.int/server/api/core/bitstreams/da17bb58-541e-4fd8-959c-512c85cf9f5a/content | 2023 | Conditional recommendation against NNS for weight control or NCD risk; low certainty; excludes polyols | Guideline, low certainty | EXCERPT |
| 2 | WHO systematic review and meta-analysis | https://www.who.int/publications/i/item/9789240046429 and https://ncbi.nlm.nih.gov/books/NBK592255?report=printable | 2022/23 | Cohort HRs above; cancer null | Low-very low certainty | EXCERPT |
| 3 | IARC aspartame summary | https://www.iarc.who.int/wp-content/uploads/2023/07/Summary_of_findings_Aspartame.pdf | 2023 | Group 2B; JECFA ADI 40 unchanged | Primary | OPENED |
| 4 | JECFA database aspartame | https://apps.who.int/food-additives-contaminants-jecfa-database/Home/Chemical/62 | 2023 | ADI 0-40; exposure below ADI | Primary | EXCERPT |
| 5 | EFSA acesulfame K 2025 | https://efsa.onlinelibrary.wiley.com/doi/10.2903/j.efsa.2025.9317 | 2025 | ADI raised to 15 mg/kg; no safety concern | Primary regulator | OPENED |
| 6 | EFSA sucralose 2026 | https://efsa.onlinelibrary.wiley.com/doi/10.2903/j.efsa.2026.9854 | 2026 | ADI 15 unchanged; no concern at current uses; extension to bakery not concluded | Primary regulator | OPENED |
| 7 | EFSA sweeteners topic / aspartame | https://www.efsa.europa.eu/en/topics/topic/sweeteners ; https://www.efsa.europa.eu/en/topics/topic/aspartame | 2013-2026 | Aspartame 2013 ADI 40 safe; no new opinion foreseen; E962 re-evaluated 2026 | Primary regulator | OPENED / EXCERPT |
| 8 | BMJ NutriNet-Sante CVD | https://www.bmj.com/content/378/bmj-2022-071204 | 2022 | HR 1.09 total; molecule-specific signals | Moderate-low (single cohort) | EXCERPT |
| 9 | Nutrition Journal ASB mortality | https://nutritionj.biomedcentral.com/articles/10.1186/s12937-024-00985-7 | 2024 | All-cause HR 1.13; CVD 1.26 | Low-moderate (heterogeneity) | EXCERPT |
| 10 | Cancer umbrella meta-analysis | https://www.frontiersin.org/journals/medicine/articles/10.3389/fmed.2025.1647178/full | 2025 | RR 1.00 (0.94-1.06) | Moderate | EXCERPT |
| 11 | SACN statement on WHO guideline (UK) | https://assets.publishing.service.gov.uk/media/67ea97b3ea9f8afd8105627d/sacn-position-statement-on-non-sugar-sweeteners.pdf | 2025 | Reviews the same SR; observational evidence low/very low certainty | Independent appraisal | EXCERPT |
| 12 | SPF Nutri-Score FAQ updated algorithm | https://www.santepubliquefrance.fr/sites/default/files/rdd/document/FAQ-updatedAlgo-V11.pdf | 2025 | NNS +4 in beverages, C-E; Appendix 3 list; polyols excluded | Primary method | OPENED |
| 13 | Nutri-Score committee beverage report summary | https://nutriscore.blog/2022/12/16/report-of-the-european-scientific-committee-in-charge-of-updating-the-nutri-score-changes-to-the-algorithm-for-beverages | 2023 | NNS beverages can no longer be B | Secondary summary | EXCERPT |
| 14 | HSR how ratings are calculated | http://www.healthstarrating.gov.au/about/how-ratings-are-calculated | n.d. | No NNS penalty; other health effects not considered | Primary method | OPENED (page text partial) |
| 15 | Yuka additive method | https://help.yuka.io/l/en/article/yth80j3vle-sources-analysis-of-food-additives | n.d. (ret. 2026) | -6/-15/-30 and cap 49 | Primary method (commercial) | OPENED |
| 16 | Yuka additive risk changes | https://help.yuka.io/l/en/article/emapfusi0n-risk-level-changes-additives | 2024 | Sucralose yellow to red 03/23 | Commercial opinion | EXCERPT |
| 17 | Food Compass 2.0 | https://www.nature.com/articles/s43016-024-01053-3 | 2024 | Artificial sweeteners/flavours/colours attribute -1/0 | Peer reviewed | OPENED |
| 18 | BfR sweeteners in soft drinks | https://www.bfr.bund.de/assets/01_Ver%C3%B6ffentlichungen/Stellungnahmen_englisch/health-risk-assessment-of-the-use-of-sweeteners-in-soft-drinks.pdf | 2025 | ADIs: ace-K 9 (pre-2025), aspartame 40, sucralose 15, steviol 4 | Primary regulator | EXCERPT |

### Conflicting evidence Q2
- Regulators (JECFA, EFSA 2013/2025/2026) find no safety concern within ADI; WHO's guideline asks for caution on long-term benefit and chronic disease. These answer different questions (toxicology vs nutrition value), so both can hold. The deduction models the second, not the first.
- IARC 2B vs JECFA no-change: hazard vs risk. IARC itself says the classification does not indicate risk at a given exposure.
- Cohort associations vs RCT nulls on blood pressure and lipids: reverse causation (people with higher risk choose diet products) is plausible; WHO rated certainty low or very low.
- ASB vs SSB: cohort comparisons often show sugar-sweetened beverages worse than ASB; I did not open a source with that head-to-head here, so no claim. Our drink penalty should still leave NNS-only drinks above sugary ones (true under NS: C vs D/E).
- Yuka's red sucralose rating conflicts with EFSA 2026; Yuka's criteria rely on "converging studies" and on exposure estimates, and Yuka's own tests show products below ADI.

### Uncertain
- Whether a single sweetener in a minor-ingredient food (a few mg per serving) carries any measurable risk: no dose data for foods; all cohort exposure is dominated by diet drinks (Advances in Nutrition umbrella review notes 53% of NNS intake comes from soft drinks in NutriNet-Sante).
- Stevia and monk fruit: WHO groups them with NNS; EFSA 2010 ADI 4 mg/kg; very few outcome studies. Treat as NNS for consistency; flag low evidence.
- Pediatrics: Colombian seal says not for children; WHO guideline has no child-specific harm finding beyond lack of benefit. Evidence insufficient to differentiate child products.

---------------------------------------------------------------------
## Q3. TIES AND RANKING INSIDE A BAND

### Recommendation
Do not change displayed scores or bands. Add a hidden, deterministic rank key and use it everywhere products are ordered (alternatives, search, lists):

rank_key = (displayed_score DESC, precap_score DESC, ns_raw ASC, additive_penalty ASC, processing_markers ASC, barcode ASC)

Definitions:
1. displayed_score: the integer after caps (as today). Bands never invert.
2. precap_score: the weighted composite 0.1-resolution BEFORE the offsetting ceiling and all caps (the value `score` holds at the top of `_finalize`, before `ceiling`). It is continuous, uses all three parts, and is already computed; expose it as `score_precap` (float, 1 decimal). This is what separates the 346 products stuck at 24 and 338 at 49: they differ in how far above the cap they would otherwise sit.
3. ns_raw: Nutri-Score raw points (lower is better; ctx already has nutri_points.raw). Second key because it is the only published, externally validated ordering inside our nutrition part. It also separates products with precap_score equal to 1 decimal.
4. additive_penalty, then processing marker count: deterministic tie-breakers consistent with the score design.
5. barcode: stable final key only so order never flickers. Equal-key products must be shown as equal rank (tied), not artificially ordered, when the UI shows rank numbers.

Why precap before ns_raw: plateaus at 49 mix products from different classes (D capped, C capped by A3/gate/drink cap). Nutri-Score raw points are comparable only within a class, but the composite is comparable across classes. Using raw first would rank a D product (raw 11) above a C product (raw 5) never; using composite first handles it.

For "healthier alternative" suggestions (not in any standard):
- Candidate must be in the same category, with displayed_score strictly higher OR (same score and precap_score higher by at least 3.0 points). The 3-point floor is a proposal to be tested; no source sets it.
- Never suggest a product in a lower band; prefer a higher band even if precap is lower.
- Show band name and score; do not show precap_score or rank_key to users (avoid false precision, since the 0.1-resolution is not clinically meaningful).

Validation plan (before shipping): on the 3,124 sample compute (a) share of products sharing the exact full rank_key (target < 2% outside identical-ingredient duplicates), (b) Spearman of rank_key order vs displayed score (must be 1.0 on the displayed key; the tie-break only reorders equal scores), (c) within-category top-5 alternatives stability when precap is perturbed +/-0.5 (measure rank changes), and (d) manual review of 30 pairs at 24, 49 and 74 that are reordered, confirming a human agrees the earlier one is healthier.

### How other systems handle granularity and ties
| System | Granularity | Ties and within-band ordering | Source |
|---|---|---|---|
| Nutri-Score | Integer raw score -15..+40 (about 56 levels) mapped to 5 classes (A <=0, B 1-2, C 3-10, D 11-18, E >=19 for general foods) | Class only on the label; the raw score is public in calculators. Designed to give >=3 classes per category (discrimination), not to rank inside a class. 2023 update: still "limited discrimination" noted for ready meals (60% C) and some subcategories | SPF CoU 2025; BMC IJBNPA 2023; Eur J Nutr 2026; MRI |
| HSR | Raw HSR points mapped to 0.5-5 stars (10 steps), category specific | Stars only on pack; comparison advised within similar foods; discriminating ability is >=3 grades in most categories; the points score exists but is not shown | FSANZ; HSR guide v9.1; Slovenian study 2023 |
| Food Compass 2.0 | Continuous 1-100 | Scores can be "considered continuously"; authors suggest presenting relative position inside categories (top/middle/bottom third) when substitutes are compared; tiers <=30, 31-69, >=70 | Nature Food 2024; Tufts FAQ 2026 |
| Yuka | Score 0-100, A-E bands via Nutri-Score letter mapped to a smoothed number | Yuka states it refined the mapping "to avoid threshold effects" between products with similar nutrient values and caps D/E at 49; it recommends alternatives by category, availability and rating (no published tie rule) | Yuka help (OPENED); Yuka press kit 2026 |
| Ranking UIs for alternatives | not documented | I found no published guidance on tie-breaking for "healthier alternative" lists in Yuka, Nutri-Score or HSR materials | search, none found |

So: no published standard exists. The design above is an engineering choice built on three sourced principles: use the underlying continuous score, never reorder across class/band, and prefer category-relative comparison (Food Compass tiers, Nutri-Score within-category design).

### Evidence table Q3
| # | Source | URL | Year | Finding | Strength | Status |
|---|---|---|---|---|---|---|
| 1 | SPF Nutri-Score conditions of use | https://www.santepubliquefrance.fr/sites/default/files/rdd/document/march2025CoU_EN.pdf | 2025 | Score ranges to classes (A min-0, B 1-2, C 3-10, D 11-18, E >=19; beverages differ) | Primary method | EXCERPT |
| 2 | SPF Nutri-Score FAQ | https://www.santepubliquefrance.fr/sites/default/files/rdd/document/FAQ-updatedAlgo-V11.pdf | 2025 | Nutritional score vs Nutri-Score distinction; raw score range | Primary method | OPENED |
| 3 | Nutri-Score discrimination, Norway | https://ijbnpa.biomedcentral.com/articles/10.1186/s12966-023-01525-y | 2023 | Most subcategories span >=3 classes; exceptions (oils, eggs, ASB) 1-2 classes | Moderate | EXCERPT |
| 4 | Nutri-Score vs HSR, Slovenia | https://pmc.ncbi.nlm.nih.gov/articles/PMC10002453 | 2023 | Both discriminate >=3 grades in most categories; agreement 70%, rho 0.87 | Moderate | EXCERPT |
| 5 | Ready meals cluster in C | https://link.springer.com/article/10.1007/s00394-026-04105-5 | 2026 | 60% of ready meals in class C: limited within-class discrimination | Moderate | EXCERPT |
| 6 | HSR implementation guide v9.1 | https://www.healthstarrating.gov.au/sites/default/files/2026-09/Health%20Star%20Rating%20System%20Implementation%20Guide%20v9.1.pdf | 2026 | Points to star rating; category specific | Primary method | EXCERPT |
| 7 | FSANZ HSR | https://www.foodstandards.gov.au/consumer/labelling/Health-Star-Rating-System | 2026 | Half-star to 5-star scale; compare similar foods | Primary | EXCERPT |
| 8 | Food Compass 2.0 | https://www.nature.com/articles/s43016-024-01053-3 | 2024 | 1-100 continuous; high overlap with HSR (82% of HSR 5.0 have FCS>=70) but wide spread inside bins | Peer reviewed | OPENED |
| 9 | Food Compass FAQ | https://tuftsfoodismedicine.org/food-compass-frequently-asked-questions | 2026 | Suggests relative tiers within categories | Primary developer | EXCERPT |
| 10 | Yuka Nutri-Score mapping | https://help.yuka.io/l/en/article/owuc9rbhqs | 2021 | Smoothed mapping to avoid threshold effects; D/E <=49 | Commercial method | OPENED (table is an image, values unread) |
| 11 | Yuka press kit | https://yuka.io/wp-content/uploads/presskit/us/yuka-presskit.pdf | 2026 | Alternatives chosen by category, availability, rating | Commercial | EXCERPT |
| 12 | Nutri-Score 2023 update commentary | https://dspace.library.uu.nl/server/api/core/bitstreams/54114919-c8f5-4e1c-a994-cdf1fe01ad6d/content | 2026 | Few categories balance inter- and intra-group discrimination; limitations persist | Commentary | EXCERPT |

### Conflicting evidence Q3
- Nutri-Score's own framing: its classes are meant to show relative differences between similar products, so ranking inside a class is outside its intended use. A hidden sub-order uses information the label deliberately hides; acceptable for ordering but should not be shown as meaningful distinctions.
- Food Compass shows a single product ranked in the same HSR bin can differ by 10 to 100 points, so finer ordering contains real information; but Food Compass is not Nutri-Score-based and is not validated for our composite.
- Over-fine ordering risks false precision: a 0.3-point difference is below any measurement certainty (labels rounded, tolerance up to +-20% on declared values per Res. 810 art. on tolerances). That is the reason for the 3-point floor in alternatives.

### Uncertain
- Optimal minimum precap difference for suggesting an alternative (3 is a proposal).
- Whether users prefer being shown equal-scored products as ties or ordered; no usability evidence found.

---------------------------------------------------------------------
## Implementation checklist (exact rules)
1. SEAL_MODE="disagree": seal_pen = min(10, 5 x number_of_nutrient_seals) if class in A,B,C else 0; exclude "CONTIENE EDULCORANTES".
2. Sweetener: if NNS present (named NNS or generic "edulcorante" without polyol) deduct 5 once (counts toward SENSORY_DEDUCT_MAX = 10 with flavour and colour); beverages: skip extra deduction when the NS beverage NNS +4 is already in N, cap <=69 (or keep 49 as an owner-labelled choice); never hard-cap a single NNS at 49 outside the existing A3 rules.
3. Combined overlay limit: sensory deductions + seal penalty <= 15 points.
4. Expose score_precap (float, 1 dp) and ns raw; rank by rank_key above; alternatives need strictly higher band/score or >=3 precap points.
5. Tests: add cases for (a) A-C product with 3 nutrient seals loses exactly 10; (b) D product with seals loses 0; (c) edulcorantes seal alone loses 0 from seal penalty and 5 from sweetener rule; (d) polyol-only product no deduction; (e) tie plateau at 24/49/74 gives total order with no band inversion.

## Things I could not verify
- Yuka's letter-to-score table (image) and which specific sweeteners besides sucralose are red.
- EFSA 2013 aspartame opinion and the Nutri-Score Scientific Committee's full 2023 beverage report (read only through summaries and the SPF FAQ).
- The exact current MinSalud text that adds "no recomendable en ninos" to the sweetener seal: the 2492/2022 octagon reads "CONTIENE EDULCORANTES"; our code string appends the child warning (cosmetic, check against the printed seal).
- Any study sizing a combined seal plus Nutri-Score penalty, or any published tie-breaking rule for alternatives: none found.
