# Scoring research (owner directive 19, 2026-12-19): neutral, stronger and more complete than Yuka / Bobby Approved

## Round 1 - how the known systems score
| System | Output | Built on | Weak points (what users/experts criticise) |
|---|---|---|---|
| Yuka food | 0-100, 4 colours (75+ excellent, 50 good, 25 poor, <25 bad) | 60% Nutri-Score nutrition, 30% additives (4 risk dots; one high-risk additive caps at 49), 10% organic bonus | additive "presence not dose"; EU-centric; single number hides context; Italian antitrust complaint about opaque, simplistic method; organic bonus unrelated to health of the item |
| Yuka cosmetics | 0-100 | worst ingredient sets the band (red <25, orange <50) + penalties: -10 carcinogen/endocrine, -7 multi-risk, -2 single risk; few-ingredient adjustment | ignores concentration; more transparent labels (listing traces) score worse; fear-mongering per cosmetic chemists |
| Bobby Approved | pass / "almost" / fail | 10 rules: no seed oils, refined/artificial sugars, harmful preservatives, GMOs, artificial/"natural" flavours, pesticides, dyes, ultra-processed, toxins, fragrance; 100+ flagged ingredients, list not published | one person's rules (no credentials), no published method, ignores nutrition (sugar grams, sodium), same product shown both approved and not, recommends own FlavCity brand = NOT neutral; <10% of products pass |
| EWG Food Scores | 1 (best)-10 | nutrition (UK FSA/Ofcom model) weighted most, ingredient concerns (additive substance score x food weighting by ADI, contaminants: mercury, BPA, arsenic, pesticides), processing least; +0.5 if not organic | US-only data; organic penalty |
| Nutri-Score 2023/24 | A-E | per 100 g/ml: negative points (energy, saturated fat, sugars, salt, + non-nutritive sweeteners for drinks) minus positive (fibre, protein, fruit/veg/legumes); separate algorithms for foods, fats/oils/nuts, cheese, red meat, beverages (water = only A drink) | nutrition only, no additives/processing |
| NOVA | groups 1-4 | group 4 (ultra-processed) if ANY marker: food substances of no culinary use (HFCS, maltodextrin, dextrose, invert sugar, hydrolysed/isolated proteins, hydrogenated/interesterified oils, mechanically separated meat...) or cosmetic additive classes (flavours, enhancers, colours, emulsifiers, emulsifying salts, sweeteners, thickeners, foaming/anti-foaming, bulking, carbonating, gelling, glazing agents) | binary, no nutrition |
| PAHO Nutrient Profile Model (Colombia's seals, Res. 2492) | "excess" flags | thresholds relative to energy: free sugars >=10% kcal, sat fat >=10% kcal, trans >=1% kcal, sodium >=1 mg/kcal (Colombia uses absolute per-100 values in its resolution), sweeteners present | warnings only |

## Design principles we take from this (neutral and transparent)
1. **Publish the method** inside the app ("¿Cómo calculamos?") - every point traceable to a rule and a source (EFSA, IARC, WHO/PAHO, FDA, INVIMA, SCCS, Colombian resolutions). No brand can pay, partner or appear as "recommended" by sponsorship; suggestions chosen only by score + category + availability + price.
2. **Dose and context**: use quantities when known (sugar g/100 g, additive ADI weighting like EWG, ingredient position in the list as proxy), never "presence = danger" alone. Show "contains X (low concern at the usual amount)" vs "high concern".
3. **Separate what is personal from what is general**: the general score (nutrition + additives + processing) must not be mixed with personal fit. Personal flags (allergy/intolerance/diet/condition) are shown FIRST and can turn the verdict into "No apto para ti" regardless of score.
4. **Category-aware**: compare like with like (fats/oils, cheese, drinks, baby food each have their own scale, as Nutri-Score 2023 does); cosmetics scored per subcategory (toothpaste, shampoo, sunscreen, deodorant, baby care, cleaning...).
5. **Confidence**: show data completeness ("Basado en ingredientes y tabla nutricional del empaque" vs "Datos incompletos") - never a confident score on missing data (our flags already use 'unknown').
6. No organic bonus inside the health score (organic is a separate badge/preference), no dietary ideology (seed oils, "natural flavours") inside the general score - those are user-selectable preferences (we already have d_no_seed_oils, d_no_ultra_processed...).

## Round 2 - personal care & cleaning: subcategory-aware rules (evidence anchors)
- Best neutral model found: **Danish Consumer Council THINK Chemicals (Kemiluppen)** - rules per product type, tied to
  official classifications: CMR substances (EU suspected carcinogen/mutagen/reprotoxic) -> worst grade in ALL products,
  even if SCCS deems a level safe; formaldehyde releasers -> C; perfume + allergenic plant extracts -> B generally but C
  in CHILDREN'S products; perfume NOT penalised in toothpaste; titanium dioxide judged only in products that are
  swallowed (toothpaste, lip, chewing gum) because EFSA no longer considers E171 safe as food additive.
  => adopt: same ingredient, different weight by subcategory + exposure (rinse-off vs leave-on, swallowed, children,
  spray/inhaled, applied to large skin areas).
- Toothpaste: benefit for fluoride >= 1000 ppm (1350-1500 ppm for >= 7 y / higher risk; ADA requires fluoride for
  cavity claims; sugar never allowed); flags: triclosan (not safe in combination for children < 3 y), SLS/cocamidopropyl
  betaine/propylene glycol/PEGs/menthol/essential oils as possible oral irritants for sensitive users (personal flags,
  not general penalties), TiO2 (swallowed).
- Sunscreen: SCCS limits (EU 2022/1176): benzophenone-3 max 2.2% body / 6% face, octocrylene 10% (9% propellant spray),
  homosalate 0.5% EU general (7.34% face) / UK SAG-CS 10% sunscreen -> concentrations unknown on labels, so flag as
  "filtro con restricciones en la UE" (notice, not danger); reward broad-spectrum/mineral only as information.
- Shampoo/soap/cream: fragrance allergens (26 EU list, labelled >0.001% leave-on / >0.01% rinse-off), MI/MCI,
  formaldehyde releasers (DMDM hydantoin, quaternium-15, imidazolidinyl/diazolidinyl urea, bronopol), parabens
  (propyl/butyl restricted, iso/benzyl banned in EU), triclosan, coal-tar dyes; rinse-off weighs less than leave-on.
- Deodorants: aluminium salts = notice (evidence of harm weak; SCCS safe up to set limits), perfume allergens.
- Cleaning products: hazard classes (GHS) - corrosive (sodium hydroxide), bleach (never mix with ammonia/acids: show a
  mixing warning), quats (asthma), phosphates (environment), fragrance allergens; for skin-condition users (eczema,
  contact dermatitis) the personal flags matter more than a general score.

## Round 3 - our scoring design (draft v1, to be refined in further rounds)
Score 0-100 per product, ONE verdict word + colour + icon; computed per category family, never across families:
- Foods/drinks (per 100 g/ml): Nutrition 55% (Nutri-Score 2023 algorithm with category variants: general, cheese,
  red meat, fats/oils/nuts, drinks) + Additives 25% (EFSA/IARC/WHO-based risk classes weighted by ADI and list position;
  one high-risk additive caps the score at 49 like Yuka) + Processing 20% (NOVA markers count; group 4 caps at 74) ;
  Colombian octagon seals computed (PAHO/Res. 2492 thresholds) shown separately and each seal subtracts within
  Nutrition. Infant foods: own rules (no added sugar/salt/honey < 1 y, protein/iron needs).
- Personal care (per subcategory: toothpaste, mouthwash, shampoo, conditioner, soap/shower gel, deodorant, face/body
  cream, sunscreen, baby care, makeup, hair dye, intimate care): ingredient hazard classes (CMR / endocrine (EU ED list,
  SCCS) / allergen (EU 26 + extended SCCS list) / irritant / environmental) x exposure factor (leave-on 1.0, rinse-off
  0.4, swallowed x1.5 for oral, children x1.5, spray inhaled x1.3) + benefits (fluoride in toothpaste, SPF/UVA claim).
- Cleaning/household: GHS hazard (corrosive, toxic, sensitiser), respiratory sensitisers, environment, mixing hazards.
- Supplements: dose vs upper limits (EFSA/IOM UL) for vitamins/minerals, banned/risky substances (INVIMA alerts),
  stimulants (caffeine > 400 mg/day), proprietary blends opacity.
- Personal layer (separate, shown first): allergy (contains/traces = Evitar), intolerance (Precaución), diet fit
  (Apto / Probablemente / No), condition (Evitar / Precaución / OK) - from cpdb.product_flags + profile_warnings.
- Confidence badge from data completeness; never a coloured score when ingredients+nutrition are both missing.

## Round 4 - condition rules with authoritative anchors (feed c_* flags; extend scoring/flags.py)
- Hypertension / heart / CKD: WHO sodium < 2 g/day; label bands per 100 g (UK FSA): low <= 0.1 g sodium, medium
  0.1-0.6, high > 0.6 g -> high = Evitar for hypertension/CKD, medium = Precaución. Salt substitutes (potassium
  chloride) = Evitar for CKD.
- CKD: phosphate additives (absorbed ~90%) E338-E341, E343, E450-E452 or any "fosfato/fosfórico" -> Evitar; potassium
  additives (cloruro/fosfato/citrato de potasio) -> Precaución; high protein -> Precaución (KDIGO 2024: 0.8 g/kg,
  avoid > 1.3 g/kg); cola drinks -> Evitar.
- Pregnancy: alcohol (none is safe) -> Evitar; caffeine (limit 200 mg/day; flag energy drinks/coffee/guaraná) ->
  Precaución; unpasteurised milk/cheese, raw/smoked fish, deli meats (unless heated), liquorice root tea -> Evitar/
  Precaución; high-mercury fish (shark, swordfish, marlin; tuna limit) -> Precaución; retinol/liver supplements -> Precaución.
- Infants < 1 y (WHO complementary feeding): honey, added sugar, added salt, sweeteners, juice drinks -> Evitar;
  young children: caffeine, sweeteners ("No recomendable en niños" seal), Southampton colours -> Precaución.
- Diabetes: added/free sugars and sugar seal -> Evitar when high; refined starch, sugary drinks -> Evitar; fibre and
  protein are positives; sweeteners -> notice; alcohol with food only.
- High cholesterol / heart: saturated fat seal, trans fat (any partially hydrogenated oil -> Evitar).
- Celiac: gluten-containing cereals or "puede contener trazas de trigo" -> Evitar; "sin gluten" claim -> OK;
  not detected without claim -> Precaución (already implemented).
- PKU: aspartame / phenylalanine -> Evitar. Gout: fructose/HFCS, alcohol (beer), yeast extract, organ meats -> Precaución.
- Every condition message ends with: "Consulta a tu médico o nutricionista" (directive 18).

## Round 5 - calibration / validation method (directive 25)
- Evidence: Nutri-Score has the strongest criterion validation of 9 nutrient-profiling systems (AJCN 2024 meta-analysis:
  best vs worst diet quality -> CVD HR 0.74, cancer 0.75, mortality 0.74); the 2023 update raised agreement with French
  dietary guidelines from 63% to 85% of criteria (fixed nuts, fatty fish, sweet spreads, savoury snacks, sweetened
  drinks). Known weak spots everywhere: cheese, oils (olive vs seed), juices, plant milks, wholegrain vs refined,
  processed fish, instant noodles, dried fruit, flavoured milks, dressings (FSANZ HSR review 2026; Norway expert panel;
  Slovenia NS vs HSR).
- Our calibration protocol:
  1. Sample >= 3,000 products stratified by category/subcategory (at least 50 per subcategory incl. cosmetics,
     cleaning, supplements, baby), only with full data.
  2. Distribution checks per subcategory: % per verdict, median score; red-flag if a subcategory is >80% "Evitar"
     (overkill) or a known-unhealthy group (soda, candy, processed meat) gets >20% "Bueno" (underkill).
  3. Anchor list ("golden set") of ~200 products with expected verdicts from dietary guidelines (Colombian GABA guide,
     WHO), e.g. plain water/fruit/legumes/plain yoghurt/olive oil/eggs high; soda, candy, sausages, instant noodles low;
     cheese/oil/juice/plant milk treated by their own scales. Agreement target >= 85% (Nutri-Score 2023 level).
  4. Compare against Nutri-Score 2023, HSR and the Colombian octagon seals on the same products (kappa/Spearman) and
     explain every disagreement.
  5. Second opinion: send product data (never label images) + our verdict to Gemini for a structured critique
     (over/under-penalised? which rule?), aggregate the disagreements, check them against literature, adjust rules,
     re-run; repeat until stable. Log every version and its metrics in docs/SCORING_CALIBRATION.md.
  6. Neutrality test: no brand variable in any rule; verify same-recipe products of different brands score equal.

## Round 6 - open sources for our ingredient knowledge base (to build next, as data jobs)
- EFSA OpenFoodTox 3.0 (Zenodo 10.5281/zenodo.19388272, Apr 2026, xlsx 22.6 MB): 7,880 substances, 19,452 reference
  values (ADI/TDI), genotoxicity -> ADI-based weighting of additives (EWG-style food weight factor).
- JECFA additive DB (ADI, INS numbers) + Codex GSFA (permitted additives per food category, max levels).
- EU CosIng (INCI names, functions, Annex II prohibited / III restricted / IV colourants / V preservatives /
  VI UV filters with max %) -> cosmetic ingredient hazard + regulatory status.
- edlists.org (EU + national endocrine disruptor lists I-III, updated twice a year; e.g. BHA, BP-3, propyl/methyl
  paraben, D4) -> endocrine flag.
- IARC Monographs classifications (Group 1/2A/2B), EU CLP harmonised classification (CMR), EU 26 fragrance allergens +
  SCCS extended list, Southampton colours, phosphate/potassium additive lists (renal), NOVA marker lists.
- Open Food Facts taxonomies (additives, ingredients incl. vegan/vegetarian/palm-oil flags, allergens; ODbL) - we
  already use OFF data; taxonomies give multilingual synonyms incl. Spanish names.
- Colombian rules: Res. 810/2021 + 2492/2022 (seals, PAHO thresholds), INVIMA alerts/recalls (sanitary alerts feed).
=> Plan: `cpdb.ingredient_kb` (canonical ingredient, synonyms es/en/INCI/E-number, functional class, hazard classes,
   ADI, regulatory status, evidence sources, plain-language explanation es/en/pt/fr) built by an Action from these
   files; scoring and the "why" texts in the app read from it.

## Round 7 - additive risk classes (pass 1)
Evidence ladder we will use per additive (neutral, sourced, shown in the app's "¿por qué?"):
 A0 no concern (EFSA/JECFA re-evaluated, exposure < ADI); A1 limited (needs ADI-aware context or sensitive groups:
 PKU, children, IBD); A2 moderate (regulator restricted use levels / consistent cohort signals); A3 high (banned or
 genotoxicity not excluded by a major regulator, IARC 1/2A as an additive).
Findings so far:
- E171 titanium dioxide: EFSA 2021 "can no longer be considered safe" (genotoxicity not ruled out); EU ban 2022;
  still allowed in US/Colombia -> A3.
- Nitrites/nitrates E249-E252: EFSA 2023 nitrosamine exposure "a health concern"; EU lowered max levels; nitrite
  ADI 0.07 mg/kg bw (EFSA) / 0.07 JECFA (FASEB table shows 0-0.7? verify) -> A2-A3 in processed meat (IARC Group 1
  is for processed meat itself, not the additive).
- Aspartame E951: IARC 2B (2023) but JECFA/EFSA keep ADI 40 mg/kg; EFSA reaffirmed Sept 2026 via E962 -> A1
  (+ mandatory PKU flag "fuente de fenilalanina").
- Sucralose E955: EFSA 2026 re-eval keeps ADI 15 mg/kg, no concern at current uses; uncertainty when heated
  (chlorinated compounds) -> A1 (note: don't bake with it).
- Acesulfame K E950: EFSA 2025 raised ADI to 15 mg/kg -> A0-A1. Saccharin 2024, erythritol 2023, neotame 2025
  re-evaluated.
- Emulsifiers: CMC E466 / polysorbate 80 E433 - mouse + small human trials show microbiome/inflammation effects;
  NutriNet-Santé (PLOS Med 2024) associations of carrageenan E407 with breast cancer (HR 1.32) and E471 with cancer;
  observational, needs replication; EFSA set no numerical ADI concerns for E471/celluloses -> A1-A2 with IBD flag.
- Colours: Southampton six (E102, E104, E110, E122, E124, E129) carry EU warning "may affect activity and attention
  in children" -> A2 for kids' products. Red 3 erythrosine (E127): US FDA revoked food use (Jan 2025, effective 2027)
  -> verify and classify.
- Microbiome review (PMC 2026): sweeteners & emulsifiers have strongest human evidence; cohort HRs modest
  (1.03-1.15); causality for chronic disease unproven -> keep these A1-A2, never A3.
Next pass: Red 3/US dyes, BHA/BHT/TBHQ, potassium bromate, phosphates (renal), MSG, benzoates+vit C (benzene),
 caramel IV (4-MEI), INVIMA's permitted list differences vs EU.

## Round 8 - supplements, baby food, pet food (pass 1)
- Yuka does NOT rate: alcohol, plain sugar, infant formula, protein supplements, pet food, nutritional supplements,
  products without nutrition values. => a real gap we can fill, but each needs its own model, not Nutri-Score.
- Baby & toddler foods (6-36 months): WHO Europe Nutrient & Promotion Profile Model (NPPM, 2022) = ready-made,
  science-backed checklist: no added free sugars or sweeteners (incl. juice, honey, syrups); max 15% energy from total
  sugar in meals/snacks; sodium <= 50 mg/100 kcal (100 if cheese in name); no industrial trans fat; total fat
  <= 4.5 g/100 kcal (most); min energy density (dry cereal 80 kcal/100 g, savoury meals 60); snacks <= 50 kcal/serving;
  min protein in meals; purées max age 12 months, min age 6 months; front "alto en azúcar" if >30% energy in fruit
  purées/desserts or >40% in dairy; spout pouches must say decant; no health/marketing claims. UK test: 34% failed free
  sugar, 68% failed protein -> the model discriminates. Honey < 12 months = hard red flag.
- Infant formula (0-12 months): composition is legally fixed (EU 2016/127, Codex) -> we don't rank brands as better/worse;
  show only compliance facts, allergens (milk, soy), hydrolysed/AR/LF type, and the breastfeeding statement (WHO Code).
  Neutral by design.
- Supplements: score on (a) dose vs EFSA/IOM tolerable Upper Intake Levels (UL) per age -> flag above UL (vit A, D,
  iron, zinc, B6, niacin, selenium...), (b) proprietary blends without amounts (transparency flag), (c) third-party
  testing marks (USP/NSF/Informed Sport) as good flags, (d) additives/colours, (e) condition interactions (vit K vs
  warfarin, iron vs kidney/haemochromatosis, caffeine/stimulants in pregnancy/hypertension), (f) INVIMA registration
  present. EU has no binding maxima yet; ULs are the reference.
- Pet food: FEDIAF 2025 Nutritional Guidelines (and AAFCO in Americas): "complete" vs "complementary"; life stage;
  nutritional maxima (e.g. vit D, trace elements) -> score = completeness claim present + life-stage match + additives
  (colours, BHA/BHT) + protein source named; toxic-for-pets ingredients (xylitol, grapes/raisins, onion/garlic powder,
  chocolate) as hard red flags for treats.

## Round 9 - Colombian dietary guides & golden set (pass 1)
- GABA 2015 (ICBF, >2 years) 9 messages: fresh & varied (Plato saludable de la Familia Colombiana: 6 groups + water +
  activity); dairy + egg daily; fruit & veg every meal; legumes >= 2x/week; offal weekly vs anaemia; REDUCE "productos de
  paquete", fast food, gaseosas & sugary drinks; REDUCE salt, embutidos, enlatados, packaged salty foods; heart: avocado,
  peanuts, nuts, less vegetable oil/margarine, avoid butter/lard; daily activity.
- NEW (ICBF Oct 2025): "Guía de alimentación para la población colombiana ... basada en biodiversidad y alimentación
  real" - explicitly adopts NOVA: "Prioriza siempre alimentos naturales o mínimamente procesados ... y evita los
  productos comestibles y bebibles ultraprocesados (PCBU)"; promotes local/territorial real foods; per-group daily
  needs (e.g. fruit & veg 520 g/person/day raw). => NOVA processing level is an OFFICIAL Colombian criterion -> keep it
  as a scoring component and as a visible fact ("Ultraprocesado (NOVA 4)").
- ENSIN 2015 priorities: adult excess weight 56.4% (obesity 18.7%), school-age 24.4%, adolescents 17.9%; anaemia under-5
  24.7%, pregnant 26.2%; vit A deficiency under-5 27.3%; UPF share rising 2005->2015; highest UPF quintile eats sodium
  2,169 mg/day vs 1,332 lowest, free sugars 15.4% vs 8.1% energy (PLOS GPH 2024). => Colombian weighting priorities:
  sugary drinks, sodium (embutidos, enlatados, snacks), free sugars; positive flags for iron/vit A fortification where
  relevant for kids/pregnancy profiles.
- Golden set seeds (expected verdicts, to build ~200 with these anchors): plain fresh milk / plain yogurt / eggs /
  dry beans & lentils / plain oats / natural peanuts -> Excelente-Bueno; gaseosa regular, jugo de caja azucarado,
  salchicha/salchichón, ramen/sopas instantáneas, papas de paquete, galletas rellenas -> Malo-Evítalo; diet soda ->
  Regular (sweeteners, no nutrients) ; arepa precocida plain -> Bueno-Regular by sodium; panela -> sugar (no Nutri-Score
  benefit) ; aceite vegetal -> oils scale.

## Round 10 - personal care / cosmetics, pass 2 (EU rules 2024-2026 + Danish method data)
- EU 1223/2009 consolidated 18-May-2026 + recent amendments to encode as rules (all useful even though Colombia follows
  CAN Decision 833/2018, which references EU/US lists):
  retinol/retinyl acetate/palmitate max 0.05% RE body lotion, 0.3% other + mandatory "Contains Vitamin A. Consider your
  daily intake" (2024/996); kojic acid face/hand only 1%; alpha-arbutin 2% face/0.5% body; arbutin 7% face; genistein
  0.007%, daidzein 0.02%; triclosan 0.3% only listed uses; salicylic acid 0.5%, not for <3 y (except shampoo), not oral;
  hydroxyapatite nano only toothpaste 10%/mouthwash 0.465%; silver powder only toothpaste/mouthwash 0.05% (2026/78,
  applies 1-May-2026; silver massive & nano now prohibited as CMR 2); TPO banned in nail products from 1-Sep-2025 (CMR 1B,
  no sell-through); benzophenone-1 and benzophenone-2 proposed for Annex II prohibition (Sept 2026 draft); BHA safe
  <=0.07% dermal only (SCCS Mar 2026); salicylic acid children's exposure opinion 2025.
- Danish THINK Chemicals (Kemiluppen, 46k products): problem frequency in their DB - perfume 60%, environmental concern
  45%, endocrine disruptors 25%, allergenic plant extracts 17%, CMRs 6%, allergenic preservatives 4%; common EDCs: benzyl
  salicylate, BHT, salicylic acid, cyclopentasiloxane, ethylhexyl salicylate, methylparaben, hexamethylindanopyran;
  cocktail effect of daily multi-product use is their rationale for flagging EDCs even when each product is within limits.
=> Personal-care scoring v1 rules: (1) prohibited-in-EU substance present -> red flag "Prohibido en la UE" (neutral fact)
   regardless of score; (2) restricted substance in wrong product type/age group -> red (e.g. salicylic acid in baby
   leave-on); (3) concentration unknown -> show the EU limit as context, not an assumed overdose; (4) EDC list (edlists
   I-III) -> orange with evidence level and the cocktail explanation; (5) fragrance allergens: flag only for users with
   sensitive skin/allergy profile, mild info for others (60% of products have perfume - flagging all would be overkill);
   (6) rinse-off vs leave-on and baby/child products change weights; (7) no reward for shorter or vaguer INCI lists.

## Round 11 - conditions, pass 2 (2024-2026 guidelines)
- Hypertension (2025 AHA/ACC, Sept 2025; KDOQI commentary Nov 2026): sodium < 2,300 mg/day, ideal < 1,500; DASH pattern;
  potassium 3,500-5,000 mg/day from food; alcohol: abstinence optimal. Potassium-based SALT SUBSTITUTES (25-30% KCl) help BP
  BUT must be flagged for CKD and for people on drugs that reduce potassium excretion (ACEi, ARBs, MRAs, potassium-sparing
  diuretics) -> condition-conflict rule: salt substitute = good flag for HTA, red flag for CKD / those drugs (we can't know
  drugs -> show caution text "si tomas medicamentos para la presión, consulta").
- WHO (2024-2026): sodium < 2 g/day adults (5 g salt), children lower by energy; potassium >= 3,510 mg/day; free sugars < 10%
  energy (<5% better); non-sugar sweeteners NOT recommended for weight control or NCD prevention (conditional) -> for
  weight/diabetes profiles show sweeteners as neutral-to-caution info, not as a 'good swap'.
- CKD (KDIGO 2024 + ASN Kidney Health Guidance on potassium & phosphorus food additives, JASN Nov 2025): sodium < 2 g/day;
  more plant foods, fewer ultra-processed; potassium additives ranked: HIGH likelihood to raise serum K = potassium phosphate,
  potassium chloride; LIKELY HIGH = potassium lactate, potassium citrate; LITTLE effect = potassium sorbate, acesulfame-K.
  Phosphorus additives (phosphates, E338-E343, E450-E452) highly absorbed -> flag for CKD G3-G5 (we ask stage optionally).
  Word "potasio"/"fosfato" in ingredients is the trigger (ingredient KB maps E-numbers and Spanish names).
- Pregnancy: NICE - no salt restriction solely to prevent pre-eclampsia (so don't over-flag salt for pregnancy profile).
=> Rules refined: per-condition daily references (sodium 2,300 / 1,500 HTA & CKD 2,000), per-serving % of daily limit shown
   ("Esta porción = 35% de tu sodio diario"), additive-level renal flags with the ASN likelihood tier, salt-substitute
   conflict handling, sweetener messaging aligned with WHO 2023/2024.

## Round 12 - calibration method, pass 2 (how real profiling models are validated)
- WHO 3-step validation for any nutrient profile model: (1) content validity (does it sort foods by healthfulness),
  (2) convergent validity (agreement with another system / national dietary guidelines), (3) predictive validity
  (diets scored high -> lower disease risk; Nutri-Score has the strongest evidence: HR ~0.74 CVD/mortality, AJCN 2024 meta-analysis).
- Criteria-checklist method (J Nutr 2024): turn dietary guidelines into ~41 testable criteria ("fresh vegetables must rate
  well", "sweetened drinks below plain water", "salted nuts below plain nuts"); NS2023 met 85% vs NS2021 63%.
  -> We build the same from GABA/ICBF 2025: ~40-60 Colombian criteria (panela vs sugar, arepas, bocadillo, gaseosas, embutidos,
  leche saborizada vs leche, avena, granola "fit"), each a pass/fail test in the calibration suite.
- Expert-panel reference standard (Norway 2025): 29 experts rated 100 foods 1-6; agreement Cronbach alpha 0.98; exclude raters
  who give identical scores to a whole group. -> Our golden set: ~200 products, 3+ raters (Gemini as one opinion only, plus
  published Colombian dietitian content), report alpha, then weighted kappa / Spearman of our score vs panel.
- Agreement benchmarks to aim for: NS2023 vs WHO Europe profile kappa 0.65 overall (87% agreement) but weak for oils (0.18),
  sauces (0.35), dairy (0.46), convenience foods (0.46), meat (0.47) -> those categories need extra rules / checks in our model.
  Canada's CFSS: rho 0.78 vs food-guide classification = "good"; rho >= 0.40 minimum acceptable.
- Known failure to avoid: Australia's HSR gives >= 2.5 stars to ~74-78% of ultra-processed foods (kappa with NOVA 0.09) ->
  "health halo". Our test: % of NOVA-4 products scoring "Bueno" must be low and reported every calibration.
- Discordance metric (CFSS): share of products >= 2 quintiles apart from the reference; target < 15%.
=> Calibration doc spec updated: criteria suite + golden panel (alpha, kappa, rho) + UPF-halo rate + per-category kappa + discordance.

## Round 13 - food scoring systems, pass 2 (2024-2026)
- WHO integrated food profiling model (Nov 2026): a product is "consume in moderation" if it EXCEEDS any of: sat fat >10% energy,
  trans >1% energy, free sugars >10% energy (foods) / >5% (beverages), sodium >1 mg/kcal or >300 mg/100 g (>40 mg/100 ml
  non-caloric drinks) - OR it contains ANY flavour, colour or sweetener. Binary, regulatory; explicitly NOT a graded score and
  "not identified" does not mean healthy. -> We use it as a hard "moderación" gate inside our graded score (caps the best band).
- Hybrid evidence (Lancet Reg Health Americas, Oct 2026; Chile study Dec 2026): PAHO nutrient thresholds OR UPF additive markers
  (sweeteners, flavourings, colourings) catch far more unhealthy products (54% -> 79%) than either alone. Confirms our design:
  Nutri-Score base + additive/UPF layer + seals.
- Colombia (PAHO 2026 scorecard): Res. 810/2254 uses PAHO NPM thresholds, captures ~99% of ultra-processed products; octagon
  warning for sweeteners. Colombian RCT (PLOS One 2024): octagons beat Nutri-Score for spotting "high in" products (79% vs 37%)
  -> on the result screen show our score AND the octagon-style "Alto en" badges; people here already trust octagons.
- Food Compass 2.0 (Nature Food 2024): gives POSITIVE points for non-ultraprocessed foods (not only penalties), scores artificial
  additives, fibre, dairy fat; raises minimally processed fish/dairy/eggs/meat, lowers flavoured yogurts, processed cereals,
  plant-based meat/milk alternatives. -> add a positive "poco procesado" bonus, not only UPF penalty.
- Nutri-Score 2023 beverages: milk, milkshakes and plant drinks now scored as beverages; sweeteners +4 penalty points; fruit
  juices still under-penalised (free sugars) -> our beverage rule treats juice sugar as free sugar.
- NewTools-score (Norway): Nutri-Score 2023 + 7 tweaks, refined low-fibre grains never A/B; 11% of products change grade
  -> adopt the fibre rule for arepas, pan, galletas, cereales.
- Model disagreement (Frontiers Dec 2026): six NPMs agree on only 51% of products; kappa 0.29-0.76 -> never rely on one model;
  report category-level checks.
=> Changes: WHO "moderación" cap, poco-procesado bonus, fibre rule for refined grains, juice = free sugar, octagon badges shown.

## Round 14 - ingredient knowledge-base sources, pass 2 (LICENCES matter)
- EFSA OpenFoodTox 3.0 (Zenodo, Apr 2026): 7,880 substances, 45,682 study results, 19,452 reference values (ADI/TDI etc.), EFSA
  outputs to Dec 2025; .xlsx export 22.6 MB + IUCLID 1.1 GB; Power BI dashboards. LICENCE CC BY-ND 4.0 (no derivatives):
  we may USE it with attribution to derive our own judgements, but must NOT publish a restructured copy/extract -> keep any OFT
  import in a private table, never commit OFT-derived files to the public repo; show only our own wording + citation link.
- Codex GSFA / JECFA (FAO/WHO): free for NON-COMMERCIAL use with acknowledgement; adaptation/bulk restructuring needs FAO/WHO
  written permission. Our app will be freemium (commercial) -> do not bulk-import GSFA/JECFA; link to individual pages, cite
  individual ADI values in our own words; ask FAO (copyright@fao.org) if bulk is ever needed.
- Open Food Facts (ODbL + DbCL; images CC BY-SA): free incl. commercial, but SHARE-ALIKE - if we publicly use a database
  adapted from OFF, the adapted database must be offered under ODbL; attribution required ("Contiene datos de Open Food
  Facts..."). Taxonomies (additives, ingredients, allergens, labels) usable on the same terms. -> legal note for owner: the
  OFF-derived part of cpdb must stay ODbL-open (our repo is already public); app UI needs the attribution line; products with
  OFF images keep CC BY-SA credit.
- EU sources: CosIng is information-only (legal status only in Reg. 1223/2009 annexes); EUR-Lex/EU texts are CC BY 4.0
  (reuse with attribution, derivatives allowed) -> preferred base for cosmetics limits and EU additive permissions.
- US eCFR is public domain (additive permissions, GRAS) -> freely usable.
- Colombia: Res. 2606/2009 (INVIMA) is the national food-additive regulation (permitted list by food type; others need SEAB
  evaluation, Acta 5/2016). Government acts are public -> our "Estado en Colombia" field comes from it.
- Food Additive Index (foodadditiveindex.com) shows the same licence analysis and publishes CSVs of 1,189 additives with E/INS/CAS/
  PubChem ids (check its own licence before reuse).
=> KB plan changed: public layer = OFF taxonomies (ODbL) + EU law (CC BY) + eCFR + Res 2606 + PubChem ids; private layer = OFT values
   used for our judgements only; Codex/JECFA cited by link. Owner note: ODbL share-alike applies to the OFF-derived product data.

## Round 15 - supplements / baby / pet, pass 2
- Supplements, Colombia: Decreto 3249/2006 (amended by Decreto 3863/2008, Decreto 272/2009) + Res. 3096/2007 (nutrition/health
  claims); INVIMA registro sanitario required; INVIMA publishes "ingredientes autorizados para suplementos dietarios" and
  "listados de plantas tóxicas" -> rule: an ingredient on INVIMA's toxic-plant list = red flag; unregistered (no RSAD/SD code
  in our listings) = "sin registro INVIMA visible" caution; claims outside Res 3096's accepted list = "afirmación no autorizada".
- Third-party seals (USADA 2026 review): recognised banned-substance programmes = NSF Certified for Sport, Informed SPORT (NOT
  Informed Choice), BSCG Drug Free, Eurofins Clean Sport, TruShield; quality/label-accuracy seals = USP Verified, NSF/ANSI 173
  Contents Certified. Certification is risk REDUCTION, not proof of safety/efficacy, and is per LOT -> positive flag
  "Certificado por tercero (NSF/USP/Informed Sport)" only when the seal is on the label/listing; never call it "seguro".
  Sports supplements (pre-workouts, "quemadores", testosterone boosters) without such seal get an adulteration-risk note
  (links to our Invima-alert matches: GMN/Megaplex/Isopure fakes seen in cpdb.alert_matches).
- Baby food (WHO Europe NPPM as adopted in UK voluntary guidelines, Aug 2025; review Maternal & Child Nutrition 2025): no added
  sugars or sweeteners under 36 months; no confectionery, sweet snacks, juices or sweetened milks marketed to <36 m; savoury
  snacks >15% energy from sugars not for <36 m; "high sugar" front-of-pack when fruit/veg purees, desserts, dry fruit snacks
  >30% energy from total sugars, dairy >40%; minimum age 6 m; pouches with spouts need "use a spoon"; name must reveal sweet/fruit
  content; most health/nutrition claims removed. -> baby-food rules implemented as checklist items with exact thresholds.
- Pet food: FEDIAF Nutritional Guidelines Sept 2025 (min/max nutrient levels; complete vs complementary food; complementary
  treats must state role in daily ration) -> "Alimento completo" vs "complementario/snack" badge; nutrient checks vs FEDIAF
  min/max per 100 g DM where label allows; pet-toxic flags unchanged (xylitol, grapes/raisins, onion/garlic, chocolate/theobromine,
  macadamia, alcohol).
=> Changes: INVIMA toxic-plant + authorised-ingredient lists to import, claim check vs Res 3096, per-programme seal recognition,
   baby-food NPPM thresholds, FEDIAF complete/complementary badge.

## Round 16 - additive risk classes, pass 2 (status Dec 2026)
- US synthetic dyes: Red No. 3 (E127 erythrosine) authorization REVOKED Jan 2025, out of US food by 15 Jan 2027 (drugs 18 Jan 2028);
  Orange B revoked (Sept 2026); Citrus Red No. 2 revocation proposed (not final). Red 40 (E129), Yellow 5 (E102), Yellow 6 (E110),
  Blue 1 (E133), Blue 2 (E132), Green 3 (E143) still AUTHORISED; FDA relies on voluntary pledges to remove them by end-2027
  (32 pledges, 12 complete, Oct 2026). EU: E102/E110/E129 etc. carry the "may have an adverse effect on activity and attention in
  children" warning (Southampton). -> class rules: E127 = A3 (revoked in US, regulators moved); E102/E110/E129/E122/E124/E104 = A2
  with children's-attention note; E133/E132/E143 = A1-A2 (weaker evidence, mainly regulatory direction). Don't overclaim "banned".
- Sweeteners, EFSA 2024-2026 re-evaluations: sucralose E955 ADI 15 mg/kg bw unchanged, no concern at authorised uses (Feb 2026),
  BUT could not confirm safety for baking (chlorinated compounds) -> note "evita hornear con sucralosa" on baking products;
  acesulfame-K E950 ADI revised to 15 mg/kg (2025); aspartame ADI 40 reconfirmed (Sept 2026, E962 opinion) - no causal link to
  cancer at current exposure, while IARC 2B (2023) remains -> aspartame = A1 with "IARC posible (2B), EFSA sin preocupación a la
  dosis actual" two-line context (hazard vs risk). Saccharin re-evaluated 2024, erythritol 2023, neotame 2025. Sorbitol, mannitol,
  cyclamates, isomalt, maltitol, lactitol, xylitol re-evaluations still ongoing. Sweeteners overall: WHO NSS guideline (not for
  weight control) handled in conditions layer, not as toxicity.
- Classification principle confirmed: our A-class = weight of evidence from authorities (EFSA/JECFA/FDA/IARC) + regulatory actions,
  each with its date; show the newest authority opinion first; never present IARC hazard alone without dose context.
=> Changes: dye table updated with legal status & dates, sucralose-baking note, aspartame two-line context, re-evaluation dates stored per additive.

## Round 17 - Colombian context / golden set, pass 2
- Diet reality (ENSIN 2015 via PLOS GPH 2024): ultra-processed = 19.2% of energy, processed 14.4%, natural/minimally processed 59.2%;
  UPF and processed rising 2005->2015. Icesi PROESA (Sept 2026): <10% of people meet all five food groups; sweetened drinks
  consumed by ~63-77%, sweets 50-64%, processed meats 13-27%. Adults pre-tax: 84% drank taxed beverages, 63% from the >=9 g/100 ml tier.
- Health taxes (Ley 2277/2022 art. 54; Estatuto Tributario 513-x): IBUA on sugary drinks by added sugar per 100 ml - 2025 tiers
  <5 g = $0, 5-<9 g = $38, >=9 g = $65 per 100 ml (indexed to UVT from 2026); ICUI 20% (from 2025) on listed ultra-processed foods
  high in added sugar/sodium/sat fat (artisan arequipe, bocadillo, bread excluded). Repeal bills 201/223/224 of 2026 in Congress.
  Effects: drink sugar median fell 8.9 -> 4.8 g/100 ml (2015-2024, BMC Med 2025: 32 of 38 drinks reformulated under the 5 g line);
  food sodium median 400 -> 296 mg/100 g; prevalence of SSB drinkers did not fall (63 -> 67%, Externado Dec 2026) though daily
  heavy drinking fell. -> New calibration anchors: many Colombian drinks now sit just under 5 g sugar but use sweeteners -> our
  score must catch the sugar->sweetener swap (octagon "contiene edulcorantes"); reformulation means OLD label photos/data may be
  outdated -> prefer newest source date for nutrition, flag nutrition older than ~2023 for drinks as "puede haber cambiado".
- Golden-set additions (Colombia-specific, ~40 of the 200): gaseosas regular vs zero vs <5 g; maltas; jugos de caja (Hit, Tutti
  Frutti) vs 100% jugo; avena líquida; kumis/yogur con azúcar; arequipe y bocadillo (artisan, untaxed); salchichas/salchichón;
  pan tajado; arepas empacadas; papas/chicharrones de paquete; galletas Festival/Saltín; chocolate de mesa con/sin azúcar;
  panela; café 3-en-1; leche en polvo; compotas; Milo/Chocolisto; atún en agua vs aceite; consomés/caldo en cubo (sodium).
=> Calibration gains Colombian anchors + "reformulated / outdated label" rule + sweetener-swap check.

## Round 18 - Colombian seals (front-of-pack), pass 3 (status 3 Dec 2026)
- In force: Res 810/2021 as rewritten by Res 2492/2022 (corrected 254/2023) - five black octagons "EXCESO EN" sodio / azúcares /
  grasas saturadas / grasas trans + "CONTIENE EDULCORANTES" (any amount); thresholds: sodium >= 1 mg/kcal and/or >= 300 mg/100 g
  (non-caloric drinks >= 40 mg/100 ml; raw salted meat 300 mg/100 g only), free sugars >= 10% energy, sat fat >= 10% energy,
  trans >= 1% energy. NEW since 23 Apr 2026 (Res 2066/2024): the trans-fat seal counts ONLY industrially produced trans fats
  (dairy/ruminant trans no longer trigger it) -> our seal calculator must not seal butter/cheese for natural trans fat.
  INVIMA circular (3 Aug 2026): complementary stickers allowed without prior authorisation.
- Seals apply only when the nutrient/sweetener was ADDED in processing (art. 32) -> plain milk, 100% juice without added sugar,
  nuts: no sugar seal even if natural sugars are high; our "would carry a seal" calculation needs the added-vs-intrinsic check.
- Draft (MinSalud, Apr 2026; consultation; no final text as of 3 Dec 2026): repeals 810; keeps octagons; adds rectangular
  "ADVERTENCIA ULTRAPROCESADO" warning (any ultra-processed ingredient and/or "cosmetic" additive; mandatory fortification of
  Decreto 380/2026 excluded); numbered micro-seals (1-6) for packs < 5 cm²; voluntary green round "ALIMENTO SALUDABLE" seal for
  unprocessed/minimally processed foods without added sugar/fat/sodium as first ingredient and no sweeteners; label stock run-off
  requests to INVIMA until 31 Oct 2026, run-off max 15 Aug 2027; in force 6 months after publication.
  -> Prepare: our NOVA/UPF-marker engine already computes "would be ULTRAPROCESADO"; store a seal_version so we can switch rules
  on publication; show the official seal the product SHOULD carry next to what the label shows (mismatch = "etiqueta
  desactualizada o incorrecta").
=> New: industrial-trans-only rule, added-nutrient condition, draft's UPF/micro/healthy seals, seal_version design. Not clean.

## Round 19 - additives / sweeteners / UPF evidence, pass 3 (status 20 Dec 2026)
- Sweetener ADIs now (EFSA): acesulfame K 15 (since Apr 2025; was 9), saccharin 9 as free imide (Nov 2024), neotame 10 (Jul 2025),
  neohesperidine DC 20 (JECFA Jun 2026 only temporary 0-3.8), sucralose 15 unchanged (Feb 2026; no conclusion for baking/frying),
  aspartame 40 (restated), salt of aspartame-acesulfame E962 no concern (10 Sep 2026). Pending: cyclamates (EFSA by Jun 2027, ADI 7),
  six polyols (from 2027). JECFA Jun 2026: steviol 4 confirmed; monk fruit temporary 0-10 (children's exposure may exceed).
  -> update our additive KB numbers (ace-K 15 not 9); keep "no conclusion when heated" note on sucralose in baked goods;
  keep acesulfame impurity note (5-chloro-acesulfame) as "dato pendiente", not a risk claim.
- WHO draft Food Profiling Model (industry comments due 11 Dec 2026): flavours, colours and sweeteners act as regulatory triggers
  even though WHO says that "does not imply that these ingredients are unsafe". -> our scoring keeps those as UPF markers in the
  processing dimension, NOT as safety penalties; wording must say "marcador de ultraprocesado", not "riesgo".
- UPF evidence, both sides (Dec 2026): Br J Nutr Rev / Nutr Res Rev critical review (5 Dec 2026): none of Bradford Hill's 9
  viewpoints fully met; HRs 1.10-1.30; several E-values < 1.5 -> association may partly reflect diet quality/socioeconomics.
  ARIC 30-y cohort (Oct 2026): total UPF not linked to mortality (HR 0.99), but UPF meats +11%, spirits +12%, UPF cereals -13%.
  NIH-AARP-type cohort (Frontiers May 2026): highest vs lowest quarter +10% all-cause; better diet quality attenuates it.
  UK Biobank markers study (Neatic, Dec 2026): flavours, sweeteners, sugars varieties, flavour enhancers, colours linked to mortality;
  processing aids, modified oils, protein isolates, added fibre not.
  -> Design consequence (important): do NOT score all NOVA 4 the same. Processing dimension = weighted markers (flavour, sweetener,
  sugar varieties, enhancer, colour) + subgroup (processed meat heavier; whole-grain UPF cereal lighter); nutrition stays the main
  driver (60%+); evidence badge on the UPF line says "asociación en estudios observacionales".
- Nutri-Score 2026-27 scientific work list: legumes in FVL, processing in FVL, sugars component discrimination + sweeteners in solids,
  salt/saturates for canned veg and cheese. -> keep our NS2023 base but parametrise these components so a 2027 revision is a config change.
- Colombia: MinSalud draft (Apr 2026, repeals Res 810) still a project; no final resolution found as of 20 Dec 2026.
=> Changes: ADI table update, markers-not-safety wording, weighted UPF markers + subgroups, NS components parametrised. Not clean.

## Round 20 - condition rules, pass 3 (status 20 Dec 2026)
- Re-checked: 2025 AHA/ACC hypertension guideline: sodium <2,300 mg/d, ideal <1,500 (1/A); DASH pattern; potassium-based salt
  substitutes useful (2a/A) EXCEPT CKD or potassium-retaining drugs. KDIGO 2024 CKD: sodium <2 g/d (2C); protein 0.8 g/kg/d in G3-G5,
  avoid >1.3; limit bioavailable potassium (processed foods) in G3-G5 with hyperkalaemia history. Unchanged vs pass 2 (confirmed).
- New this pass: KDOQI commentary (AJKD Nov 2026) - avoid potassium salts in CKD 3-5D because 85-90% is absorbed; KDIGO 2026 diabetes+CKD
  guideline (Apr 2026): same sodium/protein targets, pattern high in vegetables/whole grains/legumes, lower in processed meats, refined
  carbs, sweetened drinks. ASN 2025: phosphorus additives have no benefit -> limit for ALL CKD users; potassium additives probably fine
  in G1-3 low-risk.
  -> Rules: (a) CKD profile: flag "cloruro de potasio / sal light" ingredients as conflict (already designed) - wording now cites KDOQI;
  (b) phosphate additives (E338-E343, E450-E452) flagged for every CKD user regardless of stage; (c) potassium additives flagged only
  if the user marks "potasio alto" or advanced stage; (d) processed-meat subgroup penalty also for diabetes+CKD profile.
  Gluten: "sin gluten" claim = <20 ppm (Codex/FDA) - Colombia follows Codex for the claim; we show the claim, never certify it.
=> Learned (KDOQI potassium-salt wording, KDIGO 2026 DKD pattern) -> not clean, but close to stable.

## Round 21 - calibration / validation, pass 3 (status 20 Dec 2026)
- NS2023 validation keeps growing: BMJ Public Health (Sep 2026): 408,399 products in 14 EU countries, consistent with dietary guidelines
  (>90% frozen fruit/veg and >95% pulses in A/B; >90% chocolate/sweet biscuits D/E); residual issues whole-grain pasta/rice.
  NutriNet-Santé (Sci Rep Nov 2026): worse NS2023 diet index -> T2D HR 1.30, cancer 1.10, CVD 1.18; Eur J Nutr (Mar 2026): weight gain,
  overweight HR 1.33, obesity 1.29. AJCN meta-analysis: Nutri-Score is the only NPS with "substantial" criterion validity.
  -> confirms NS2023 as our nutrition base; add whole-grain pasta/rice as a known-weak subgroup in our golden set.
- Benchmarks for our calibration targets: NS2023 vs WHO-Europe kappa 0.65 (87% agreement); NS vs HSR 0.63, NS vs Chilean warnings 0.64
  (6 NPMs on 3,811 USDA products, Dec 2026); HSR vs dietary guidelines 75-76%, HSR vs Nova only 57-65% (offsetting lets UPF score well).
  Canadian CFSS convergent validity rho 0.78 food-level. -> concrete targets: our score vs Colombian GABA core/discretionary >= 80%
  agreement; vs Chilean/Colombian seals kappa >= 0.6; Spearman rho >= 0.7 vs expert panel ranking; report per category, never only overall.
- HSR "offsetting" lesson: positive points (fibre/protein/FVL) must not lift a discretionary UPF into the top band -> our UPF-marker cap
  (WHO "moderación") is the guard; add golden-set cases: protein bars, fortified sweet cereals, flavoured yogurts.
- Marketing-to-children study (Eur J Nutr Jul 2026): NS C-E vs WHO-EURO 84% agreement, but NS let ice creams with sweeteners through;
  extra criteria for sweeteners/added sugar in beverages fixed it -> our child/teen view adds those criteria.
=> Learned (targets with numbers, offsetting golden cases) -> not clean.

## Round 22 - baby food, pet food, supplements, pass 3 (status 20 Dec 2026)
- Baby food: WHO-Europe NPPM (6-36 months) still the 2022 model; UK test of 91 infant/toddler snacks (Food Active, Jul 2026): 81% fail
  added/free sugar (fruit-juice concentrates hidden as "naturally occurring sugars"), 37% total sugar, 86% naming, 97% on-pack claims;
  fat 96% and sodium 95% pass. -> our baby rules: juice concentrates/purees counted as free sugar (already in design), claims like
  "sin azúcar añadida" checked against ingredients, naming/claim checks shown as info (not score).
- Pet food: FEDIAF Sep 2025 edition is current (2025 changes editorial only; no nutrient-level changes). New: AAFCO Aug 2026 adopted cat
  phosphorus max 5 g/1,000 kcal ME, of which <=1 g from highly soluble phosphates, Ca:P >= 1:1 (enforcement deferred during label
  modernisation). Complete food without life stage = must meet growth/reproduction levels; dog chews need no validation.
  -> pet rules: "completo" vs "complementario" first; missing life stage -> judged as all-life-stages; cat food with sodium tripolyphosphate
  / monosodium phosphate high in the list -> info note (soluble phosphate); never score treats as complete food.
- Supplements: INVIMA keeps issuing fraud alerts (e.g. Alerta 357-2026 DIALUX, 21 Oct 2026: sold as supplement with drug claim to control
  blood sugar, no sanitary registration; Alerta 302-2026, 18 Sep 2026: fraudulent supplements in e-commerce, multi-part). Rule (Decreto
  3249/2006 arts 2, 20, 21): supplements cannot claim to treat/prevent disease. -> supplement page: (1) registration check first (no
  registro = red banner), (2) disease-claim detector on name/label text ("controla el azúcar", "cura", "baja la presión") -> "afirmación
  no permitida", (3) link INVIMA consulta registro. Our invima_alerts table already ingests these alerts daily.
=> Learned (AAFCO cat P limit, claim detector rule) -> not clean.
