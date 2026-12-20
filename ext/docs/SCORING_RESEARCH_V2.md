# SCORING_RESEARCH V2 (continuation of SCORING_RESEARCH.md — the two files are one document)

## Round 23 (2026-12-20) — food systems, calibration, GABA/golden set (pass 3)
# Research round A (round 3) - scoring topics - 2026-12-20

Checked against docs/SCORING_RESEARCH.md and docs/RESEARCH_TRACKER.md; only findings not already recorded are listed.

## Scoring: food systems
- WHO draft Integrated Food Profiling Model: CSPI comment letter (1 Dec 2026) says WHO reports the model flags about 97% of NOVA-4 foods.
  CSPI asks WHO to drop the "sensory ingredient" trigger (flavours, colours, sweeteners) for otherwise healthy foods and to target
  harmful groups instead (processed meat, sugary drinks, refined carbs, some additive classes). In a US adult sample, UPFs flagged
  for "moderation" were 48% of energy, the others 6%; only the "moderation" part tracked BMI, waist and insulin.
  Our use: keep the WHO-style gate, but our sensory-additive marker should lower the score less when the nutrient profile is clean.
  https://www.cspi.org/sites/default/files/2026-12/WHO%20IFM%20Comment_2026.pdf
- Nutri-Score 2023 vs NOVA (Public Health Nutrition; reported 5 May 2026): on 129,950 French Open Food Facts products, the update cut
  A/B and raised D/E in every NOVA group, hitting ultra-processed foods hardest (sweetened drinks, sweetened plant drinks, breads lost
  good grades). The two systems stay complementary: diet sodas can still score well, 100% juice poorly.
  France: new labels by March 2027. Black UPF band around Nutri-Score: proposed and tested (20,000+ people), not adopted.
  https://www.ingredientsnetwork.com/nutri-score-now-more-compatible-with-nova-news129311.html
- French Academy of Medicine (29 May 2026) recommends Nutri-Score as the single mandatory EU logo, with a UPF warning (black band).
  It notes that an independent European committee is working on adding ultra-processing criteria.
  https://www.academie-medecine.fr/nutri-score-a-scientific-tool-serving-public-health/?lang=en
- France order of 14 Mar 2025: 2-year relabel window; "Nouveau calcul" mark on packs with the new score; oily fish (sardines,
  mackerel) and low-sat-fat oils (olive, rapeseed, walnut) improve; only water gets A among drinks; sweetened drinks C-E.
  https://www.service-public.gouv.fr/particuliers/actualites/A18128?lang=en
- UK NDNS items (BMJ Nutrition, Prevention & Health 2025, via FoodNavigator Oct 2026): 36.2% UPF, 33.4% HFSS, 20.1% both, so about 44%
  of UPF items are not HFSS. This confirms a separate processing layer. A combined score should show WHICH part moved (nutrition vs
  additives), because removing one additive can change an app score without changing sugar, salt or fibre.
  https://www.foodnavigator.com/Article/2026/10/23/why-snack-nutrition-scores-and-non-upf-labels-disagree/
- Yuka rule confirmed by the same piece: Nutri-Score D/E also caps the Yuka score at 49 (not only one high-risk additive).
  We had only the additive cap recorded.
FOOD SYSTEMS: not clean

## Scoring: calibration method
- New concrete golden-set anchors from the 2026 Nutri-Score regrades (foodwatch, 16 Jan 2026), each with an expected direction:
  - Nesquik drink with low-fat milk, green -> orange
  - cornflakes, green -> orange
  - Yfood meal drink, A -> E
  - diet cola, B -> C
  - chips, C -> D
  - buttered toast bread, B -> C
  - 12%-sugar yogurt, B -> C
  - "reduced-sugar" granola, C
  - olive oil, B; butter stays E
  Use these as pass/fail checks that our nutrition layer reproduces NS2023.
  https://www.foodwatch.org/en/new-nutri-score-how-nesquik-dr-oetker-pizza-and-yfood-perform
- Regulator constraint on how a score is presented (Italy AGCM, Yuka, Aug 2022). Yuka had to:
  - lower the weight of Nutri-Score;
  - remove direct study links that read as endorsement;
  - add a disclaimer that diet is one part of health, beside exercise, smoking, stress and alcohol;
  - present the score as the app's opinion.
  Calibration output must therefore include a presentation check, not only agreement numbers; relevant to Colombian SIC consumer
  rules (not researched here). Older, but not in our docs.
  https://www.oliveoiltimes.com/briefs/food-health-app-receives-green-light-in-italy-after-curtailing-nutri-score-influence/111210
- Validity design note from the CSPI/NICHD data above: test our score's "moderation" split against diet outcomes, not just against
  NOVA membership; UPF sub-groups differ in harm.
- Searches for 2025-2026 expert-panel validation methods found nothing beyond the Norway reference-standard study already recorded.
CALIBRATION METHOD: not clean

## Scoring: Colombian GABA guide / golden set
- MinSalud labelling draft (repeals Res 810), extra facts from La República (24 Apr 2026, ANDI objections):
  - comments closed 6 May 2026;
  - 6-month transition;
  - stricter health-claim limits on products that carry seals;
  - new nutrition-table visual rules;
  - ANDI counts about 51,200 food companies affected, 98.5% of them micro to medium-sized.
  Still no final resolution found as of 20 Dec 2026 (unchanged status). New details: claim restrictions + table layout rules.
  https://www.larepublica.co/economia/andi-alerta-por-impacto-de-nuevo-etiquetado-de-alimentos-propuesto-por-minsalud-4379047
- PAHO FOP report (10 Mar 2026): Colombia is one of the three countries (with Argentina and Mexico) most aligned with PAHO best
  practice. Argentina meets 10 of 11 criteria. More than 30 countries are discussing warning rules. Supports using the octagon set as
  the authoritative Colombian layer.
  https://www.paho.org/en/news/10-3-2026-new-paho-report-highlights-progress-front-package-food-labeling-americas
- ICBF national plan for implementing the dietary guides 2023-2026 (Mar 2024, with FAO):
  - implements the 2015 GABA (and the 2018 guides for pregnancy and under-2s);
  - announces no new revision;
  - no app or FOP content in the visible part.
  So the 2015 GABA + the Aug 2025 "biodiversidad y alimentación real" guide stay our references. The ICBF page dates that guide
  1 Aug 2025; our doc says Oct 2025, so correct the date.
  https://www.icbf.gov.co/system/files/plan_nacional_de_implementacion_de_guias_alimentarias_2023-2026_dir_nutricion_8_marzo_2024.pdf
  https://www.icbf.gov.co/guia-de-alimentacion-para-la-poblacion-colombiana-basada-en-biodiversidad-y-alimentacion-real
GABA / GOLDEN SET: not clean

Searches done: 15 (9 web searches, 6 fetches used; 3 fetches off-topic or failed: BLV report 4xx, two unrelated diet-app papers).

## Round 24 (2026-12-20) — personal care/cleaning, additive risk classes, ingredient KB sources (pass 3)
# Scoring research round B (round 3) - 2026-12-20
Topics: personal care / cleaning; additive risk classes (EFSA/IARC); ingredient knowledge base sources.
Checked against docs/SCORING_RESEARCH.md and docs/RESEARCH_TRACKER.md first. Only NEW findings below.

## Scoring: personal care / cleaning
- Fragrance allergens: the docs still use the EU list of 26. Regulation (EU) 2023/1545 raised it to about 80
  (56 added, including entries for some essential oils and natural extracts). The same thresholds apply (0.001 percent
  leave-on, 0.01 percent rinse-off). New products must comply from 31 Jul 2026 and products already on sale from
  31 Jul 2028. The UK safety committee recommends the same extension for the UK.
  -> Our allergen flag list must use 80+ names, not 26.
  https://single-market-economy.ec.europa.eu/sectors/cosmetics/cosmetic-products-specific-topics/fragrance-allergens-labelling_en
  https://www.personalcareinsights.com/news/eu-fragrance-allergen-labeling-deadline.html
  https://cosmetic.chemlinked.com/news/cosmetic-news/uk-sag-cs-recommends-extending-fragrance-allergen-labelling-requirements-to-56-additional-ingredients
- Omnibus VIII (Reg. 2026/78), items not yet in the docs:
  - Perborates are now prohibited as a group.
  - Hexyl salicylate is restricted, up to 2 percent in hydroalcoholic fragrance, with lower limits for other products.
  - o-Phenylphenol preservative: 0.2 percent rinse-off, 0.15 percent leave-on.
  - 18 substances newly classified CMR (Delegated Reg. 2024/2564) moved to Annex II.
  - All of this has applied since 1 May 2026.
  https://www.hpra.ie/regulation/cosmetics/cosmetics-regulation/updates-to-restricted-and-prohibited-ingredients-in-cosmetic-products/omnibus-act-viii---new-substances-added-to-the-list-of-ingredients-restricted-or-prohibited-in-cosmetics-from-may-2026
- Chemicals simplification deal for cosmetics (Parliament and Council, 17 Jun 2026; provisional, needs endorsement):
  - When a newly classified CMR is not defended, it leaves the market fast: 6 months to stop placing it on the market,
    12 months until it can no longer be sold.
  - Derogation requests are possible within 12 months of the new classification.
  - The proposed exemption for oral or inhalation exposure was rejected.
  - Nanomaterial notification is kept.
  -> An "EU-prohibited" flag date must follow the Annex date, not the classification date.
  https://www.europarl.europa.eu/news/en/press-room/20260616IPR45506/chemicals-deal-on-simplification-of-cosmetics-fertiliser-and-labelling-rules
- Cleaning products, new EU Detergents Regulation (Parliament plenary Jan 2026; applies about 3.5 years after publication):
  - Full ingredient disclosure, including allergenic fragrances, on the physical label.
  - Optional digital label and a digital product passport.
  - Refills must carry a physical label.
  - Microbial (live-bacteria) cleaners will get their own risk method (sensitisation, food-contact surfaces).
  - Animal testing banned.
  - Industrial products must say "professional use only".
  - Biodegradability is required for non-surfactant organics above 10 percent, and capsule films must biodegrade
    within 6 years.
  - The phosphorus limit will be reviewed within 2 years.
  -> Scoring hook: "contiene microorganismos" flag; allergen list applies to cleaners too.
  https://www.europarl.europa.eu/news/en/press-room/20260120IPR32516/detergents-meps-revise-rules-to-improve-environmental-and-health-protection
- CLP (hazard labels on cleaners), changes affecting the GHS hazard data we read from labels and ECHA:
  - Most of the revised CLP (Reg. 2024/2865: label format, new hazard classes ED HH/ENV, PBT/vPvB, PMT/vPvM) is
    postponed to 1 Jan 2028 ("stop-the-clock", signed off Jan 2026).
  - The Jun 2026 deal sets a minimum x-height of 1.2 mm (0.9 mm at 125 ml or less), digital labels for 10 ml or less
    (never pictograms), and 15 months to relabel after a stricter classification.
  -> ED and PBT hazard classes become a usable official source for cleaner scoring from 2028. Until then, use the
     edlists plus harmonised CLH entries.
  https://www.europarl.europa.eu/news/en/press-room/20251017IPR30990/classification-labelling-and-packaging-of-chemicals-meps-agree-to-delay-rules
  https://erp-recycling.org/news-and-events/2026/01/classification-labelling-and-packaging-clp/
- Colombia, household hygiene products:
  - They fall under CAN Decision 706/2008 (Notificación Sanitaria Obligatoria, INVIMA "productos de higiene doméstica").
  - The technical rules are in CAN Res. 1370/2010, amended by CAN Res. 2335/2023 (8 Jun 2023): free-sale certificate
    dropped for some procedures, origin NSO copy accepted, contract-manufacturer documents.
  -> Cleaner equivalent of the food registro check: NSO code visible = "notificado ante INVIMA".
  https://normograma.invima.gov.co/compilacion/docs/resolucion_sgcandina_rsg2335.htm
  https://www.comunidadandina.org/StaticFiles/DocOf/DEC706.pdf
Scoring: personal care / cleaning: not clean

## Scoring: additive risk classes (EFSA/IARC)
- IARC Meeting 142 (9-16 Jun 2026) classified the phthalates BBzP, DBP and DINP as Group 2B. They matter for
  packaging migration and fragrance/cosmetics; DBP is already prohibited in EU cosmetics.
  -> Add to the IARC class table with the date; packaging is not an ingredient, so these are info only.
- Other IARC volumes: 137 (Feb 2026) covered drugs (hydrochlorothiazide, voriconazole, tacrolimus) and 138 (Jul 2026)
  gasoline and oxygenated additives, neither relevant to foods. Upcoming: Meeting 143 cannabis smoking (Nov 2026),
  Meeting 144 lead and cadmium (Oct 2027), which is relevant to contaminants in cacao and rice.
  https://monographs.iarc.who.int/wp-content/uploads/2026/07/Newsletter-IssueNo15-forweb.pdf
- EFSA FAF panel status (Jun 2026 plenary slides):
  - Re-evaluation programme: 212 of 317 E-numbers fully done, 38 in follow-up, 71 still to do (66 percent).
  - 2026 priorities: E962, talc E553b, nitrous oxide E942.
  - 14 opinions planned Q3 2026 to Q1 2027.
  -> "Re-evaluation pending" is a real state for about 1 in 3 additives; show it as such, not as "safe".
  -> Talc E553b gets an "EFSA re-evaluation in progress" note (IARC classified talc 2A in 2024).
  https://www.efsa.europa.eu/sites/default/files/2026-06/Item%2014%20-%20doc1%20-%20FAF%20Panel%20-%20ppt.pdf
- No 2026 EFSA opinion found on colours, nitrites or E171 beyond what the docs already hold.
Scoring: additive risk classes (EFSA/IARC): not clean

## Scoring: ingredient knowledge base sources
- CosIng 2.0 has an open machine endpoint that exports each annex as CSV:
  https://api.tech.ec.europa.eu/cosing20/1.0/api/annexes/{II,III,IV,V,VI}/export-csv
  - Example: the Annex V file is dated 11 Nov 2026 with about 58 rows.
  - Columns include reference number, INN, glossary name, CAS/EC numbers, product type, maximum concentration,
    conditions and warnings, regulation, SCCS opinions, CMR status and update date.
  -> Direct import of the restriction rules with limits and dates; no scraping needed.
     Status is information only (the legal text in EUR-Lex is CC BY 4.0).
- PubChem: the data.gov catalogue lists ODbL 1.0, public access. Earlier docs said "check its own licence".
  -> Treat PubChem-derived identifiers and properties as share-alike, like OFF. Verify on PubChem's own policy
     page before bulk import.
  https://catalog.data.gov/dataset/pubchem
- California Safe Cosmetics Program "Chemicals in Cosmetics" open dataset (data.ca.gov): manufacturer-reported products
  containing chemicals known or suspected to cause cancer or reproductive harm (Prop 65 list).
  -> Possible cross-check source for imported US brands sold in Colombia.
  https://lab.data.ca.gov/dataset/chemicals-in-cosmetics/630f9115-0286-4dd6-9e4e-04d406555465
Scoring: ingredient knowledge base sources: not clean

## Round 25 (2026-12-20) — conditions, supplements/baby/pet (pass 3)
# Research round C (round 3/23) — Scoring: conditions; Scoring: supplements / baby / pet — 2026-12-20

Rule (directive 27): any new finding = not clean. Known items from SCORING_RESEARCH rounds 1-22 were not repeated.

## Scoring: conditions

New findings:
1. **ADA Standards of Care 2027 (released Dec 2026).** The current edition is 2027, not 2026. Its nutrition section stresses healthy eating patterns, reducing processed foods and added sugars, and greater benefit from sustained weight loss. Protein guidance for older adults was updated; the summary gives no figures.
   -> The diabetes profile cites "ADA 2027". The added-sugar and processed-food penalties match the ADA line. No new numeric threshold.
   Source: https://diabetes.org/sites/default/files/2026-12/26.12.04%20SOC%202027_FINAL.pdf ; https://diabetes.org/newsroom/press-releases/american-diabetes-association-releases-standards-care-diabetes-2026

2. **Erythritol and xylitol: platelet and thrombosis signal (not in our docs; we only had the 2023 EFSA erythritol re-evaluation).**
   - Nature Medicine 2023: cardiac patients with high erythritol levels had about twice the 3-year risk of major cardiac events.
   - ATVB, Aug 2024: 30 g erythritol (about one "sugar-free" drink) raised plasma levels about 1,000-fold and enhanced platelet reactivity in healthy volunteers; glucose did not.
   - European Heart Journal, 2024: similar platelet findings for xylitol.
   - The Cleveland Clinic authors advise people with heart disease, diabetes or metabolic syndrome to avoid erythritol-sweetened products.
   - Limits: small, short-term mechanistic studies.
   -> Heart and diabetes profiles: erythritol (E968) or xylitol (E967) present -> "Precaución" with a short evidence note (observational plus small trials; not proof of harm). Never "Evitar". Stronger when the polyol appears early in the ingredient list.
   Source: https://consultqd.clevelandclinic.org/evidence-mounts-that-sugar-substitute-erythritol-raises-cardiovascular-risk ; https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10275890/

3. **Gout: refine the rules.**
   - ACR only conditionally recommends limiting purines, with low-certainty evidence.
   - The strongest signals are sugar-sweetened drinks, HFCS and fruit juice, and alcohol.
   - Low-fat dairy is linked to lower serum urate.
   - Plant purines (vegetables, soy) are not linked to higher risk; DASH is linked to lower urate.
   -> Gout profile:
   - "Precaución": HFCS / jarabe de maíz alto en fructosa / fructosa, juices, and alcohol.
   - Do NOT penalise vegetable or legume/soy purines.
   - Low-fat or nonfat dairy is a positive for gout.
   - Keep yeast extract, organ meats and meat extracts as "Precaución".
   Source: https://eatrightpro.org/news-center/practice-trends/gout-is-a-purine-restricted-diet-still-recommended

4. **Codex CAC49 (7 Jul 2026) adopted risk-based precautionary allergen labelling (PAL) guidelines.**
   - They are an annex to the General Standard for the Labelling of Pre-packaged Foods.
   - PAL ("puede contener") should be used only when the risk has been assessed and cannot be controlled by allergen management.
   - FAO/WHO set a gluten reference dose of 4 mg gluten, replacing the old 5 mg wheat-protein figure, aimed at keeping daily intake at or below 10 mg.
   - The "sin gluten" claim threshold stays at 20 mg/kg.
   -> Celiac and allergy profiles:
   - Colombia has not adopted the Codex PAL rule yet (Res. 5109/2005 still applies), so a "puede contener trigo/gluten" today is not proof of real risk. Keep "Evitar" for celiac (conservative).
   - Add a "¿Qué significa 'puede contener'?" learn-more entry.
   - Design a future switch: once a Codex-aligned national rule exists, PAL becomes risk-based and the app keeps "Evitar".
   - Track any MinSalud PAL resolution.
   Source: https://www.food-safety.com/articles/11587-codex-adopts-internationally-harmonized-precautionary-allergen-labeling-at-cac49 ; https://www.food-safety.com/articles/10912-fao-who-experts-recommend-gluten-reference-dose-for-precautionary-allergen-labeling ; https://celiac.org/tag/codex/

5. **Pregnancy and Listeria, local angle.**
   - INVIMA Alerta 89-2026 (15 Apr 2026): fresh cheeses (campesino and doble crema types, three brands) sold with expired registrations.
   - FDA guidance: high-risk groups should avoid queso-fresco-type cheeses even when pasteurised, after outbreaks linked to post-pasteurisation contamination.
   -> Pregnancy profile: queso fresco / campesino / cuajada / doble crema -> "Precaución" even if pasteurised ("cómalo cocido/caliente"). Unpasteurised -> "Evitar" (already designed). Products matched to INVIMA alerts -> red banner (already designed).
   Source: https://www.invima.gov.co/alertas-sanitarias/quesos-frescos-tipo-campesino-graso-semiblando-humedad-65-graso-45-tipo-doble-crema-rico-en-grasa-semiblando-humedad-65 ; https://www.fda.gov/food/buy-store-serve-safe-food/queso-fresco-type-cheeses-consumer-guidance

6. **FODMAP polyol cut-offs: gap found, nothing new to apply.**
   - Monash does not publish its gram cut-offs; they exist only in the app and in Varney et al. 2017 (J Gastroenterol Hepatol 32 Suppl 1, PubMed 28244665), which could not be fetched this round.
   -> IBS stays as designed: sorbitol, mannitol, maltitol, xylitol, isomalt or polydextrose -> "Precaución"; no gram threshold until the Varney paper is read (next round).
   Sources: https://monashfodmap.com/blog/how-traffic-lights-are-determined/ ; https://pubmed.ncbi.nlm.nih.gov/28244665/

Already-known flag-engine fixes, re-confirmed (no new evidence):
- Add a polyol laxative note.
- Hydrogenated oil with 0 mg trans -> "Precaución", not "Evitar".
- The celiac wording must say "declara 'sin gluten'", not "certificado".
- Mediterranean diet must not be "likely" for sweet biscuits.

Checked, nothing new:
- MinSalud Res. 0276/2026 covers bottled water and ice only (no sugars or sweeteners allowed; labels must name the disinfection treatment; 18-month transition).
- INVIMA Res. 2025013945 covers relabelling and stickers (a missing allergen declaration needs prior authorisation). Not scoring.

**Scoring: conditions: not clean** (erythritol/xylitol cardiovascular note, gout refinements, Codex PAL plus the 4 mg gluten reference dose, pregnancy fresh-cheese rule, FODMAP cut-off gap).

## Scoring: supplements / baby / pet

New findings:
1. **Baby food sugar keeps failing the WHO model** (FoodNavigator, Sep 2026, round-up):
   - Spain, 2025: about 80% of products fail WHO-Europe's NPPM (2022).
   - US, 2024: 60% fail the nutrient criteria and 0% meet the promotion criteria.
   - UNICEF Southeast Asia: about half contain added sugars or sweeteners, 72% of snacks and finger foods.
   - No Latin American data found.
   - WHO 2023 guidance for 6-23 months (complementary feeding) and the 2025 implementation guidance discourage sugary drinks and sweetened foods.
   -> No rule change (the NPPM design is already in). Add a calibration expectation: most commercial baby snacks in Colombia should score "Regular/Malo" under our baby profile. If our test set scores them well, the profile is too lenient.
   Source: https://www.foodnavigator.com/Article/2026/09/07/baby-foods-sugar-problem-persists-globally/ ; https://www.who.int/publications/i/item/9789240121683 ; https://www.who.int/publications/i/item/9789240081864

2. **AAFCO Pet Food Label Modernization (PFLM): timeline and label fields.**
   - Model regulations adopted. New label elements:
     - a human-style "Pet Nutrition Facts" box;
     - an Intended Use statement on the lower third of the front panel ("completo y balanceado para…" vs treat);
     - standardised ingredient terms;
     - optional handling and storage icons.
   - States must adopt the rules themselves. AAFCO recommends 6 years of enforcement discretion after the 2024 Official Publication, so old and new labels will coexist until about 2030.
   - The feline Ca/P limits apply to both label types.
   -> Pet parser reads both layouts:
     - the Intended Use line is the strongest "complete vs complementary" signal;
     - nutrient values may arrive per 1,000 kcal in the new box, so convert before comparing with FEDIAF/AAFCO;
     - imported US foods sold in Colombia will show both formats.
   Source: https://avma.org/news/aafco-adopts-consumer-friendly-pet-food-labeling-guidelines ; https://www.petfoodindustry.com/safety-quality/pet-food-regulations/news/15837431/aafco-aligns-feline-calcium-phosphorus-enforcement-with-pflm ; https://www.aafco.org/wp-content/uploads/2023/10/AAFCO-PFLM-Nutrition-Facts-Final-July-2023.pdf

3. **Xylitol is sold as "birch sugar" ("azúcar de abedul")** (FDA, Colorado State Univ. vet hospital).
   -> The pet-toxic alias list adds "azúcar de abedul / birch sugar / E967 / xilitol". This matters for human products a pet might eat, such as peanut butter, gum and sugar-free sweets: show "Tóxico para perros" on human foods with xylitol when the user's profile has a dog.
   Source: https://vetmedbiosci.colostate.edu/vth/animal-health/birch-sugar-is-the-same-thing-as-xylitol-and-its-toxic-to-dogs/ ; https://www.fda.gov/consumers/consumer-updates/paws-xylitol-its-dangerous-dogs

4. **Supplements: INVIMA, no new rule.**
   - Alerts continue: nine fraudulent supplements withdrawn (RCN news); the INVIMA library has new 2026 documents.
   - No new supplement resolution was found for 2025-2026. Decreto 3249/2006 and Res. 3096/2007 are unchanged.
   -> Nothing to change.
   Source: https://www.noticiasrcn.com/salud-y-bienestar/alerta-invima-suplementos-dietarios-fraudulentos-1058289

**Scoring: supplements / baby / pet: not clean** (PFLM label fields and coexistence period, birch-sugar alias with the dog-household flag on human foods, baby calibration expectation).

## Verdicts
- Scoring: conditions: not clean
- Scoring: supplements / baby / pet: not clean
