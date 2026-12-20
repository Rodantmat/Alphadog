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


## Round S4A (2026-12-20 23:10 UTC, pass 4)
Pass 4 (2026-12-20) — food systems, calibration method, GABA / golden set. Parallel round S4A. 11 searches and fetches.

### Scoring: food systems
- MinSalud's labelling impact analysis (AIN, March 2026) compared four options. It chose a new ultraprocessed seal plus "microsellos" for packs under 30 cm². Its stated goals include stopping QR codes or links from replacing the seals on the pack. The criteria for the ultraprocessed seal are still undefined: based on NOVA, ingredients and characteristic additives. It sets no new sodium, sugar or fat cut-offs. Industry gets at least 6 months to comply. The 20 Dec draft status (W3) is consistent: no final resolution yet.
  https://www.minsalud.gov.co/Normativa/SiteAssets/Paginas/analisis-de-impacto-normativo/Documento%20Analisis%20de%20Impacto%20Normativo%20Etiquetado_20260317143726.pdf
- The same analysis gives evidence of products reformulated just under the seal thresholds:
  - A corn snack's sodium went from 586 to 228 mg/100 g, and its ingredient list from 7 to 20 items.
  - A plantain chip's sodium went from 680 to 279 mg.
  - A FIAN audit (Oct 2025) found that about 24% of the Bogotá drinks that should carry seals carried none and relied on QR codes.
  - Our score should not read "no seal" as healthy. Processing and additive markers must still count, and the seal status we compute from nutrients should override the printed one.
- Mexico (CDC Preventing Chronic Disease, June 2026; Mexico vs US surveys 2018-2023): after the warning labels, the share drinking sugary drinks rose less in Mexico than in the US (OR 0.88). The difference disappears when 2020 is left out, so the effect is modest and only associational. This adds no change to the score.
  https://www.cdc.gov/pcd/issues/2026/25_0422.htm
TOPIC: not clean

### Scoring: calibration method
- Norwegian reference-standard method (Food & Nutrition Research 2025):
  - Panel: 29 nutrition experts rated 100 foods on a 1-6 healthiness scale, one item at a time in random order and against all foods. Agreement within the panel was very high (Cronbach alpha 0.98, sweets lowest at 0.86).
  - Method: each Nutri-Score 2023 class was mapped to an expected expert score (A=6, B=5, C=3-4, D=2, E=1). Each disagreement was then graded as small or large.
  - Results: good agreement 41%, small disagreement 35%, large disagreement 22%. The problem groups were whole-grain vs refined, full-fat vs reduced-fat dairy and cheese, smoked fish, and plant-based substitutes.
  - Adopt this as the golden-set protocol: a 1-6 scale, Cronbach alpha of at least 0.8 per food group, and the expected-median mapping. Report the share of large disagreements next to kappa and rho, and give the four problem groups extra items.
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12013598/
- Gap: the numeric Nutri-Score 2023 parameters (sugar and salt scales, red-meat protein cap, fats ratio, beverage cut-offs) are only in Fig. 1 of the Nature Food 2024 paper and in the Scientific Committee reports. The text versions fetched here don't have them. Next pass: get the 2023 beverage and general-food tables from the Scientific Committee update report (rijksoverheid.nl, 30 Mar 2023).
  https://www.nature.com/articles/s43016-024-00920-3
TOPIC: not clean

### Scoring: Colombian GABA guide / golden set
- Sugary-drink tax (IBUA) 2026, per 100 ml: under 5 g added sugar $0; 5 to under 9 g $40; 9 g or more $68. Our doc only had the 2025 values ($38 / $65). DIAN's draft resolution of 14 Dec 2026 proposes $42 / $73 for 2027, with comments due 24 Dec. Update the tier labels in the golden set.
  https://incp.org.co/publicaciones/infoincp-publicaciones/impuestos/2026/12/se-ajustarian-las-tarifas-del-impuesto-a-las-bebidas-ultraprocesadas-azucaradas-para-2027/
- Tax on listed ultra-processed foods (ICUI): still 20% in 2026. Bills 201, 223 and 224 of 2026 in the House would repeal all or part of these taxes; as of 29 Nov 2026 nothing has been voted.
  https://www.portafolio.co/economia/impuestos/impuestos-saludables-en-colombia-han-recaudado-8-17-billones-en-tres-anos-pero-que-tanto-cambio-el-consumo-507342
- Anchors for the golden set:
  - ANIF, from DANE's quality-of-life survey (ECV): daily sugary-drink consumption at ages 29-44 fell from 24.9% (2022) to 19.2% (2024).
  - BMC Medicine 2025: the median sugar in 38 drinks fell from 8.9 to 4.8 g/100 ml between 2015 and 2024.
  - Use these as reformulated drink items: re-check their current labels instead of trusting old Open Food Facts values.
  - Same source as the ICUI line above.
TOPIC: not clean


## Round S4B (2026-12-20 23:10 UTC, pass 4)
# Round S4B (pass 4) — 2026-12-20

Topics: personal care / cleaning, additive risk classes, and ingredient knowledge-base sources.

## Scoring: personal care / cleaning

Not clean. The new findings are below.

### PFAS (France)
- France has banned making, importing and selling cosmetics that contain PFAS since January 2026, wherever a PFAS-free alternative exists.
- The EU-wide PFAS restriction is still not adopted.
- Change: add a PFAS ingredient flag for cosmetics. Look for INCI names with "perfluoro", "polyfluoro", "PTFE", "-fluoro-" or "fluoroalcohol". Score it as caution, and mention the French ban in learn-more.
- Sources:
  - https://www.cosmeticsdesign-europe.com/Article/2026/01/07/france-bans-pfas-in-cosmetics-as-forever-chemicals-concerns-rise
  - https://www.ul.com/news/france-implements-major-pfas-restrictions

### Microplastics (EU Reg. 2023/2055)
The rule has staged sell-until dates for cosmetics:

| Product type | Allowed until |
|---|---|
| Rinse-off | 16 Oct 2027 |
| Leave-on | 16 Oct 2029 |
| Make-up, lip and nail | 16 Oct 2035 |

Make-up, lip and nail products must carry a "contains microplastics" label from 17 Oct 2031.
- Change: add a microplastics flag (polyethylene, nylon-12, acrylates copolymer beads, PMMA, glitter in rinse-off products).
  - Rinse-off: caution now, with a note that the EU bans them from 2027.
  - Leave-on and make-up: informational only.
- Source: https://single-market-economy.ec.europa.eu/sectors/chemicals/reach/restrictions/commission-regulation-eu-20232055-restriction-microplastics-intentionally-added-products_en

### INVIMA cosmetic alerts, 2026 pattern
- Most of the 2026 cosmetics/hygiene alerts concern fraudulent products with no NSO code, sold on Instagram, Facebook and WhatsApp. Examples:
  - Skin lighteners: Alerta 162-2026, 5 Jun 2026.
  - Kojic-acid peel spray: Alerta 248-2026, 12 Aug 2026.
  - Hair masks and facial soaps.
- The alerts rarely name an ingredient. The hazard they cite is that composition and safety are unverified.
- Change: a cosmetic with no visible NSO code gets "sin notificación INVIMA visible". Skin-lightening or "despigmentante" products sold without an NSO get "Evitar", because this is a fraud pattern known for hidden mercury and steroids.
- Sources:
  - https://www.invima.gov.co/alertas-sanitarias/despigmentante-isabel-de-alba
  - https://www.invima.gov.co/alertas-sanitarias/dr-melaxin-peel-shot-exfoliating-kojic-acid-turmeric-spray

### Not new
Sunscreen filter limits (benzophenone-3, octocrylene, homosalate) have nothing beyond what is already recorded. The only SCCS item found (2021) is already captured.

**TOPIC: not clean**

## Scoring: additive risk classes (EFSA/IARC)

Not clean.

### US dye phase-out, status in spring 2026
- There is still no federal ban on the six petroleum dyes.
- FDA's target for ending them moved from end of 2026 to 2027.
- Revocation of Citrus Red 2 and Orange B was started.
- Industry pledges are split:
  - Tyson: done in 2025.
  - General Mills: cereals by summer 2026, everything by end of 2027.
  - Campbell's: second half of fiscal 2026.
  - Mars: dye-free options from 2026.
  - Coca-Cola, Unilever and Mondelez: no firm commitment.
- States:
  - West Virginia: statewide ban from 2028.
  - California: school-meal ban from 2027.
  - Texas and Louisiana: warning labels.
  - Several of these state laws are being challenged in court.
- Change: learn-more text for Red 40, Yellow 5 and Yellow 6 should say "EE. UU. planea retirarlos (meta 2027), aún permitidos". It must not say they are "prohibidos en EE. UU.". The status of imported US brands in Colombia is unchanged.
- Sources:
  - https://www.consumerreports.org/health/food-additives/one-year-later-are-synthetic-dyes-still-in-our-food-a5846944223/
  - https://www.fda.gov/food/color-additives-information-consumers/tracking-food-industry-pledges-remove-petroleum-based-food-dyes

### Not new
Nitrites/nitrates: no EFSA opinion after 2023. The 2017 and 2023 opinions are already recorded.

**TOPIC: not clean**

## Scoring: ingredient knowledge base sources

Not clean.

### Open Beauty Facts licence
- The database is ODbL and its contents DbCL, the same as Open Food Facts.
- Images are CC BY-SA and may contain third-party copyrighted graphics.
- Bulk exports are preferred, and scraping the API will be blocked.
- Change: the same share-alike rule as OFF applies to any OBF-derived cosmetics data. Add an "Open Beauty Facts" attribution line wherever OBF data is shown.
- Source: https://es-en.openbeautyfacts.org/data

### NLM/PubChem reuse terms
- PubChem's own policy page could not be fetched; the request returned a client error.
- NLM's general data terms apply:
  - US-government works are free of US copyright but may be protected in other countries.
  - Attribution to NLM must be clear and conspicuous, and must not imply endorsement.
  - Republished copies must be kept current or labelled as possibly out of date.
  - There is no warranty.
- This conflicts with the earlier data.gov note listing ODbL. Treat the strictest reading (ODbL share-alike) as binding until PubChem's own page confirms otherwise. Retry the policy page next pass.
- Source: https://www.nlm.nih.gov/databases/download.html

**TOPIC: not clean**


## Round S4C (2026-12-20 23:10 UTC, pass 4)
# Round S4C (pass 4) — Scoring: conditions; Scoring: supplements / baby / pet (2026-12-20)

## Scoring: conditions

New findings:

- **PKU label legend is mandatory in Colombia, so it can be used as a trigger.**
  - Res. 5109/2005 section 5.2.3(h) says any food with aspartame must carry "FENILCETONURICOS: CONTIENE FENILALANINA".
  - Rule: the legend text, or aspartame (E951) or aspartame-acesulfame salt (E962) in the ingredients, sets PKU to "Evitar".
  - When aspartame is listed but the legend is missing, mark it as a label issue ("leyenda obligatoria ausente").
  - The same resolution has no mandatory legend for polyols or caffeine, so our laxative and caffeine notes are our own advice, not a label requirement. The copy must say so (no "el empaque debe advertir").
  - https://normograma.invima.gov.co/compilacion/docs/resolucion_minproteccion_5109_2005.htm
- **Migraine: the evidence for individual foods is weak.**
  - A 2025 narrative review in Nutrients (Poboży et al.) finds the evidence for specific foods and additives inconsistent and mostly self-reported.
  - The best-supported triggers are alcohol (red wine) and caffeine. With caffeine, the risk is in irregular or high intake and withdrawal; a steady intake under about 200 mg/day is the suggested ceiling.
  - Chocolate, MSG, aspartame, nitrites and tyramine have only weak or anecdotal support.
  - Rule: migraine profile gives "Precaución" only for alcohol and high caffeine (energy drinks, more than about 80 mg per serving). MSG, aspartame, nitrites, tyramine and chocolate become an info note ("algunas personas reportan..."), not a caution. Our current flags.py puts them in caution and needs downgrading.
  - https://www.mdpi.com/2072-6643/17/21/3471
- **GERD (pediatric): diet evidence is limited.**
  - A 2025 systematic review (Alnaim) of 11 heterogeneous studies found the evidence on elimination diets limited, and found no consensus that dietary fat worsens reflux.
  - Rule: GERD triggers (fat at or above 17.5 g/100 g, coffee, chocolate, mint, spicy food, alcohol, citrus) stay at "Precaución", never "Evitar". The wording should say "puede empeorar síntomas en algunas personas".
  - https://pmc.ncbi.nlm.nih.gov/articles/PMC12219262
- **Mercury and pregnancy in Colombia (two items, December 2026 and 2025).**
  - On 6 December 2026, Minsalud issued a clinical protocol for mercury exposure. It names pregnant women and children as priority groups and fish as the main dietary source, but gives no portion advice. Our advice must therefore stay sourced to FDA/EPA or EFSA, with a note that Colombia has no national fish-portion guide.
  - INVIMA's 2025 monitoring plan for canned tuna keeps the limit at 1.0 mg/kg total mercury (Res. 148/2007) and covers 172 samples. The 2021-2023 rounds were fully compliant; 2015-16 had 10.4% exceedances.
  - Rule: canned tuna gets pregnancy "Precaución, limit portions", and the learn-more page shows the INVIMA monitoring.
  - https://www.minsalud.gov.co/Comunicaciones/noticias/2026/Paginas/MinSalud-establece-protocolo-para-detectar-y-atender-a-personas-expuestas-al-mercurio.aspx
  - https://www.invima.gov.co/invima_website/static/attachments/alimentos_pesca_y_acuicultura/plan_mercurio_en_atun_enlatado_2025.pdf

Not re-searched because already recorded: KDOQI/KDIGO potassium and phosphate additives (rounds 18 and 22).

TOPIC: Scoring: conditions — not clean

## Scoring: supplements / baby / pet

New findings:

- **Codex CCNFSDU45 (Nuremberg, November 2026; pre-session working group 1 November) on infant and young-child foods.**
  - Most countries (33, including the EU) back a full ban on added sugars. Others want limits per product category. Definitions of "added" and "free" sugars come first.
  - There is broad support for restricting partially hydrogenated oils, non-nutritive sweeteners, artificial colours and artificial flavours in these foods.
  - Sodium is to be limited, possibly per category.
  - Nutrient reference values for children aged 6-36 months were finalised and sent to the Codex Commission.
  - The committee will check whether the gluten-free standard should align with the new "may contain" allergen guidance.
  - A new standard for complementary foods continues in an electronic working group led by Saudi Arabia.
  - Rule for baby or toddler food:
    - added sugar, sweetener, artificial colour, artificial flavour or hydrogenated oil → "Evitar";
    - sodium above the category limit → "Precaución";
    - if gluten-free alignment comes later, re-check the celiac wording.
  - https://www.khlaw.com/codex-alimentarius-nutrition-and-foods-special-dietary-uses-main-outcome-ccnfsdu45
- **Pet: the toxic agent in grapes and raisins is now identified.**
  - Cornell and the ASPCA point to tartaric acid and potassium bitartrate (cream of tartar). Besides grapes, raisins, sultanas and currants, they occur in tamarind.
  - No safe dose is known.
  - Rule: pet toxic list adds "tamarindo", "cremor tártaro", "ácido tartárico", "bitartrato de potasio" and E334/E336 → "Evitar" for dogs.
  - Watch for false positives: E334 in human food is irrelevant unless the product is pet food or treats.
  - https://www.vet.cornell.edu/departments-centers-and-institutes/riney-canine-health-center/canine-health-information/grape-and-raisin-toxicity
  - https://www.aspcapro.org/node/104073
- **Supplements:** no change was found beyond round 22. Decreto 3249/2006 and Res. 3096/2007 still stand, as recorded.

TOPIC: Scoring: supplements / baby / pet — not clean
# Round S5A — pass 5 (2026-12-20): food systems, calibration method, GABA / golden set

## Scoring: food systems
- Nutri-Score 2023 numeric scales (Santé publique France FAQ on the updated algorithm), general foods, per 100 g:
  - Sugars, 0–15 points; one point at each threshold: 3.4, 6.8, 10, 14, 17, 20, 24, 27, 31, 34, 37, 41, 44, 48, 51 g.
  - Salt, 0–20 points; one point each 0.2 g step from 0.2 to 4.0 g.
  - Red meat: protein points capped at 2, so the positive component maxes at 12 instead of 17.
  - Cheese no longer has the 11-point rule that blocked protein points.
  - Polyols (sorbitol, mannitol, isomalt, maltitol, lactitol, xylitol, erythritol, polyglycitol) do NOT count as sweeteners in the drinks penalty; new EU-authorised non-nutritive sweeteners do.
  - -> We can now hard-code the sugar and salt scales and the red-meat cap. Still missing: grade boundaries A–E for general/drinks/fats (they sit in image tables), next pass.
  https://www.santepubliquefrance.fr/content/download/150262/file/FAQ-updatedAlgo-FRVF.pdf
- Health Star Rating: Australian and New Zealand food ministers (13 Feb 2026) asked FSANZ to draft a proposal making HSR mandatory, because voluntary uptake stalled at 39% (Australia) and 36% (New Zealand) against a 70% target. Two consultation rounds come before a final decision. No algorithm change was announced.
  https://www.foodregulation.gov.au/food-ministers-meeting-communique-13-february-2026
- Mexico: PROY-NOM-051-SE/SSA1-2025 (notice of 27 Oct 2025, 60-day consultation) changes numeral 4.5.3, the criteria for evaluating and calculating added critical nutrients. The notice doesn't mention changes to seal designs or legends.
  https://dof.gob.mx/nota_detalle_popup.php?codigo=5775291
- Peru (study reported 29 Jan 2026; 1,137 labels, 2018–2021): in the first octagon phase sugar fell 36.7%, sodium 14% and saturated fat about 10%. From the stricter 2021 phase, calories and some critical nutrients rose again in several categories.
  -> Reformulation can reverse, so a stored score needs a date and re-checking when the label changes. This supports the "just under the threshold" finding of S4A.
  https://www.infobae.com/peru/2026/01/29/octogonos-si-funcionaron-pero-solo-al-inicio-estudio-revela-retrocesos-en-alimentos-procesados/
- Brazil (Embrapa bulletin, Oct 2025; two surveys of 1,762 adults in the Southeast):
  - People who had seen the magnifying-glass label on a product they meant to buy: 36% to 71%.
  - But changing the choice fell from 52% to 45%, and buying a label-free alternative from 27% to 19%. That points to habituation.
  - Only 12.9% of eligible products carried the label in the first 12 months.
  - -> Warnings alone wear off. Our result screen should pair the warning with a concrete better alternative, not only a mark (consistent with the W4/U4 alternatives findings).
  https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1183271/1/BPD-43-v27-CS5-e-ISSN-05mar2026.pdf
- Uruguay (Brunet, Curutchet, Ares, J Nutr Educ Behav; reported 15 Jun 2026; ENDIS survey 2018 vs 2023, 4,377 children):
  - 6–23 months: soda and artificial-juice intake fell 14 points and cookies 15 points.
  - 2–4 years: sugary drinks fell 13 points and dairy desserts 9 points.
  - No income gradient. The design is repeated cross-sections, so the results are associations, not causation.
  https://www.elobservador.com.uy/ciencia-y-tecnologia/despues-del-etiquetado-alimentos-los-ninos-uruguayos-consumen-menos-productos-exceso-n6047246
- TOPIC: not clean

## Scoring: calibration method
- ATNi (Access to Nutrition initiative, 2025 two-pager): a Delphi process with 86 experts in 14 countries chose HSR, Nutri-Score and UK NPM as the reference models for judging company portfolios.
  - Recommended reporting: a binary share of "healthier" products (for example HSR ≥ 3.5), or a continuous sales-weighted mean score, with method transparency and a third-party audit.
  - -> For our golden set: report results in both forms, % "healthy" by our cut-off and mean score, against at least HSR and Nutri-Score. The Delphi gives an external precedent for picking reference models.
  https://accesstonutrition.org/app/uploads/2025/07/20250703_NPM_2pager_v3.pdf
- Still open: the Nutri-Score 2023 grade cut-offs (image tables in the FAQ PDF), so the calibration comparison cannot yet reproduce official grades exactly.
- TOPIC: not clean

## Scoring: Colombian GABA guide / golden set
- New regional evidence anchors for the golden set:
  - The Uruguay children's study gives category-level expected effects (sugary drinks, cookies, dairy desserts).
  - The Peru reversal suggests re-sampling golden products each year, because formulations drift.
  - -> Add a "label date" field to each golden item, and re-verify golden items older than 12 months.
- No new ICBF GABA document found beyond what S4A recorded.
- TOPIC: not clean (new anchors added, even though GABA itself is unchanged)
## Pass 5 (2026-12-20) — personal care / cleaning, additive risk classes, ingredient KB sources

### Scoring: personal care / cleaning
- Talc: ECHA's risk committee (RAC) recommends classifying talc as a Category 1B carcinogen, which would trigger a CMR ban in EU cosmetics; trade press expects it in 2027 but it is not final. The UK HSE (Jan 2026) found too little evidence and will not classify it.
  -> Talc (INCI "talc", E553b) in cosmetics: "Precaución — clasificación como cancerígeno en evaluación en la UE", not "Evitar" until the EU act is adopted; loose powders that can be inhaled (baby powder) weigh more than pressed.
  https://www.cosmeticsdesign-europe.com/Article/2026/01/29/uk-and-eu-regulations-diverge-on-talc-in-cosmetics
  https://insights.citeline.com/RS155096/EUs-Risk-Assessment-Committee-Adopts-Opinion-Classifying-Talc-As-1B-Carcinogen/link-BW64BBNKTBCYTGLCDNWPTZCMSA
- Formaldehyde in hair straighteners: the US FDA's proposed ban (formaldehyde and releasers in straighteners) is still stalled in 2026 after repeated missed deadlines; some US states (Maryland, California, Washington) ban formaldehyde in hair products.
  -> Keverine/"alisado" products: flag formaldehyde, methylene glycol, glyoxylic acid as "Evitar" (inhaled when heated) regardless of US federal status.
  https://www.powershealth.org/about-us/newsroom/health-library/2026/01/08/fda-misses-deadline-to-ban-formaldehyde-in-hair-straighteners
  https://www.drugs.com/news/fda-formaldehyde-ban-hair-products-hold-once-again-123441.html
- Triclosan: UK SAG-CS final opinion (Dec 2025) keeps 0.3% as safe for toothpaste, soaps, non-spray deodorants, face powder, concealer, nail cleaners and 0.2% for mouthwash; body lotion not assessed (SCCS had said 0.03%); asks for a child/adolescent risk assessment.
  -> Keep triclosan as "Precaución" (limits per product type); add "no evaluado para niños" note.
  https://assets.publishing.service.gov.uk/media/6a88244bc607a3e82a75c015/sag-cs-opinion-22-triclosan-in-cosmetic-products.pdf
- EU Reg. 2026/909 (in force 18 May 2026) amends the Cosmetics Regulation for benzyl salicylate, triphenyl phosphate, silver-zinc aluminium silicate, aluminium, water-soluble zinc salts, acetylated vetiver oil, citral, three hair-dye colourants (HC Blue 18, HC Red 18, HC Yellow 16), hydroxypropyl-p-phenylenediamine and DHHB. Exact limits not yet extracted (EUR-Lex page gave only the title).
  -> Next pass: extract the annex lines; update concentration limits for these 12 entries.
  https://eur-lex.europa.eu/eli/reg/2026/909/oj
- Cleaning products in Colombia: the national GHS decree (Decreto 1496/2018, workplace deadlines 2023/2024 under Res. 773/2021) EXCLUDES household hygiene products; those fall under Andean Decision 706/2008 (as amended by 784). So GHS pictograms are not mandatory on Colombian household cleaners.
  -> Our cleaner score cannot rely on GHS pictograms being on the label; read hazard words (corrosivo, irritante, "manténgase fuera del alcance de los niños", "no mezclar") and the ingredient list instead.
  https://quimicos.minambiente.gov.co/wp-content/uploads/2026/01/PPT_3.5_Avances-implementacion-SGA_Ingrid-Casas.pdf
- Andean Resolución SG 2349/2023: nonylphenol and nonylphenol ethoxylates (endocrine disruptors) limited to under 0.1% in household hygiene products; 24-month transition (ended Aug 2025), non-compliant products must be withdrawn.
  -> New cleaning flag: nonylphenol / nonylphenol ethoxylate / "NPE" / "nonoxynol" -> "Evitar" (prohibited above 0.1% in the Andean Community since 2025).
  https://normograma.invima.gov.co/compilacion/docs/resolucion_sgcandina_rsg2349.htm
- TOPIC: not clean

### Scoring: additive risk classes (EFSA/IARC)
- EFSA FAF Panel work plan 2026-2027 (July 2026): follow-up opinions expected end-2026 to mid-2027 for phosphates (E338-341, E343, E450-452), tartaric acid and salts (E334-337, E353-354), tocopherols (E306-309), ribonucleotides (E626-635), gluconates (E574-579), nitrous oxide (E942), cyclamates (E952). Carrageenan (E407/E407a), glutamates (E620-625), iron oxides (E172), silicates, EDTA (E385) and others have preparatory work only, with no dates.
  -> Additive notes: "reevaluación EFSA en curso (2026-27)" for the first group; carrageenan stays on the 2018 EFSA temporary status (no infant-formula use under 16 weeks) plus the NutriNet association already recorded.
  https://www.efsa.europa.eu/sites/default/files/2026-07/Annex%20IV_12.2%20FAF%20Panel%20workplan%202026-2027_0.pdf
- TOPIC: not clean

### Scoring: ingredient knowledge base sources
- CosIng 2.0 exposes a public CSV export per annex at api.tech.ec.europa.eu (e.g. /cosing20/1.0/api/annexes/III/export-csv and /annexes/V/export-csv), so annex restrictions can be refreshed by a scheduled job without scraping.
  -> Add a monthly GitHub Action that downloads annexes II, III, IV, V, VI CSVs and diffs them against our flag lists.
  https://api.tech.ec.europa.eu/cosing20/1.0/api/annexes/III/export-csv
- Open Food Facts additives taxonomy: OFF maintains it in its server repo and wiki (Global additives taxonomy); the wiki licence page was blocked by bot protection, so the taxonomy's own licence could not be confirmed this pass (database is ODbL; content/images CC BY-SA per earlier rounds).
  -> Treat the taxonomy as ODbL (share-alike) until confirmed; keep it in the public data layer only.
  https://wiki.openfoodfacts.org/Global_additives_taxonomy
- TOPIC: not clean
# Round S5C (pass 5) — Scoring: conditions; Scoring: supplements / baby / pet (2026-12-20)

## Scoring: conditions
- Asthma / sulphites: Colombian label law (Res. 5109/2005, art. 5 parágrafo, item 8) makes sulphite a mandatory allergen
  declaration only at 10 mg/kg or more. So a declared "sulfitos" means at least 10 mg/kg. Rule: in the asthma profile,
  declared sulphites (main list) -> Precaución; sulphites only in the traces/"puede contener" statement -> info note, not
  Precaución. The same article (5.2.3 h) confirms the aspartame legend "FENILCETONURICOS: CONTIENE FENILALANINA"
  (already used as the PKU trigger).
  https://normograma.invima.gov.co/compilacion/docs/resolucion_minproteccion_5109_2005.htm
- Osteoporosis / caffeine: 2025 meta-analysis (Frontiers in Nutrition; 14 observational studies, ~563k people) found coffee
  linked to LOWER osteoporosis risk (OR 0.79) and tea too (OR 0.75). So caffeine/coffee should not trigger Precaución in the
  osteoporosis profile; keep only phosphoric-acid colas (older cola-BMD evidence in women) and high sodium.
  https://www.frontiersin.org/articles/10.3389/fnut.2025.1559835/full
- MASLD (fatty liver): the EASL-EASD-EASO 2024 guideline names sugar-sweetened beverages and red meat as dose-dependent
  risks, links Mediterranean-type diets to lower risk, calls high-sugar ultra-processed food a key driver, and says people
  with steatotic liver disease should drink no alcohol (none at all with advanced fibrosis). Rule update: fatty_liver Evitar
  also for sugary drinks (beverage with added sugars), Precaución for processed red meat and ultra-processed products;
  alcohol stays Evitar. (Fructose wording not found in the visible part; keep the existing fructose-syrup rule.)
  https://karger.com/ofa/article/17/4/374/906475/EASL-EASD-EASO-Clinical-Practice-Guidelines-on-the
- Histamine intolerance: a 2025 review finds no validated test or biomarker, too few controlled trials, and food histamine
  levels that vary too much for reliable lists. The review was funded by a maker of DAO supplements. Rule: keep histamine as an
  "intolerance" info flag (aged cheese, cured meats, fermented foods, wine) at Precaución at most, never Evitar, and add a
  "evidencia limitada" note to its learn-more page.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC12470264
- ADHD / synthetic colours: no new 2025-2026 trial found. The newest items are an opinion letter (Brain & Spine) citing the
  California OEHHA 2021 review. Current rule (Southampton colours -> Evitar for ADHD profile) rests on the same older
  evidence; consider Precaución + learn-more instead of Evitar (evidence is suggestive, effect small). Learned, so not clean.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC11736054
- Caffeine / young people: BfR opinion 037/2026 (7 Jul 2026) keeps the EFSA 3 mg per kg body weight threshold for children
  and teens. It sees no harm at that level but flags high acute intake (some teens drink up to 4 L a day). Pregnancy stays
  at the EFSA limit of 200 mg/day. Rule: energy drinks -> Evitar for young_children/infant and Precaución for teens; show
  "mg cafeína por lata" when it is printed on the label.
  https://www.bfr.bund.de/assets/01_Ver%C3%B6ffentlichungen/Stellungnahmen_deutsch/energydrinks-bfr-aktualisiert-bewertung-der-gesundheitlichen-risiken-fuer-kinder-und-jugendliche-bei-akutem-und-chronischem-verzehr.pdf
  https://efsa.europa.eu/en/efsajournal/pub/4102
- Scoring: conditions: **not clean**

## Scoring: supplements / baby / pet
- Protein powders and lead: Consumer Reports (Oct 2025) tested 23 powders and shakes. More than two-thirds had more lead per
  serving than CR's 0.5 µg/day level of concern. Plant-based powders averaged about 9 times dairy powders and about twice
  beef powders. Whey/dairy was lowest. FDA's interim reference levels (2.2 µg/day children, 8.8 µg/day women of childbearing
  age) are not limits. A 2026 CR follow-up says levels got worse. Rule: supplement profile shows an info note "las proteínas
  vegetales en polvo suelen tener más metales pesados" for plant-protein powders, with no score penalty unless a test result
  exists. Prefer whey/dairy in alternatives.
  https://www.opb.org/article/2025/10/16/consumer-reports-finds-lead-in-popular-protein-powders/
  https://www.consumerreports.org/media-room/crinthenews/people-new-study-doubles-down-on-troubling-presence-of-lead-in-popular-protein-powders-its-gotten-even-worse
- INVIMA supplement adulteration: INVIMA withdrew 4 "supplements" (Vifer Max, VitAfer-L, VitAfer-L Gold with tadalafil;
  X-BULL with undeclared sildenafil) on 29 Sep 2025, and keeps issuing alerts on "fraudulent products promoted as
  supplements" sold online. Rule: keep a blocklist of named products from INVIMA alerts (name + registro), shown as
  "Alerta INVIMA" and scored at 0. Sexual-performance and weight-loss "natural" products without a valid registro ->
  Precaución "categoría con adulteraciones frecuentes".
  https://www.invima.gov.co/blog/sala-de-prensa-13/alerta-sanitaria-especial-invima-retira-del-mercado-cuatro-suplementos-dietarios-por-contener-sustancias-no-autorizadas-134
  https://www.invima.gov.co/blog/sala-de-prensa-13/el-invima-alerta-por-42-alimentos-promocionados-irregularmente-como-suplementos-deportivos-nutricionales-y-o-energeticos-607
- Pet (AAFCO/FEDIAF): no new 2025-2026 nutrient-minimum change found beyond what is recorded (FEDIAF Sep 2025, AAFCO PFLM).
- Scoring: supplements / baby / pet: **not clean** (lead note, INVIMA blocklist rule)
