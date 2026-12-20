## 4. Scoring

### 4.1 Principles
[SC Principles, R3, R13, R19, V2 R23]
1. **Published method;** no brand variable.
2. **Dose and context** over presence.
3. **General vs personal kept separate.** The general score (nutrition + additives + processing) never mixes with
   personal fit. Personal flags show first and can turn the verdict into "No apto para ti" regardless of the score.
4. **Category- and subcategory-aware.** Never compare across families.
5. **Confidence.** No coloured score on missing data.
6. **No organic bonus** and no dietary ideology (seed oils, "natural flavours") inside the general score. Those are
   selectable preferences.
7. **Show which part moved** (nutrition vs additives vs processing), because removing one additive can change an app
   score without changing sugar, salt or fibre.

### 4.2 Foods and drinks (per 100 g / 100 mL) — draft v1 weights

**Nutrition ~55-60%: Nutri-Score 2023 algorithm** with category variants (general, cheese, red meat, fats/oils/nuts,
beverages).
- Components parametrised so the 2026-27 Nutri-Score revision is a config change.
- Beverages include milk, milkshakes and plant drinks.
- Sweeteners add +4 in beverages.
- Water is the only "A" drink.
- Juice sugar counts as free sugar.
- Refined low-fibre grains never reach A/B (NewTools fibre rule: arepas, pan, galletas, cereales).
- Nutrition stays the main driver (≥ 60% of the variance).
[SC R3, R13, R19, R21]

**Additives ~25%: risk classes A0-A3** weighted by ADI and list position.
- A0: no concern.
- A1: limited / context.
- A2: moderate / restricted.
- A3: high / banned or genotoxicity not excluded by a major regulator.
- One A3 additive caps the score at 49. (Yuka also caps at 49 for Nutri-Score D/E; we use the WHO cap below instead.)
- Current class decisions [SC R7, R16, R19, V2 R24, S4B]:

| Additive | Class and note |
|---|---|
| E171 TiO2 | A3 |
| E127 erythrosine | A3 |
| Nitrites/nitrates E249-E252 | A2-A3 in processed meat |
| Southampton colours E102, E104, E110, E122, E124, E129 | A2, with children's-attention note |
| E133, E132, E143 | A1-A2 |
| Aspartame | A1. Two-line context: "IARC posible (2B), EFSA sin preocupación a la dosis actual". PKU legend mandatory. |
| Sucralose | A1, with "evita hornear" note |
| Acesulfame K | A0-A1 (ADI 15) |
| Emulsifiers CMC E466, P80 E433, carrageenan E407, E471 | A1-A2, IBD note |
| Talc E553b | "revaluación EFSA en curso" note |
| Phthalates BBzP, DBP, DINP (IARC 2B, Jun 2026) | info only (packaging) |

- Never present an IARC hazard alone without dose context. Newest authority opinion first, with dates.
- Show "revaluación pendiente" honestly; about 1/3 of E-numbers are still pending.

**Processing ~20%: weighted UPF markers, not flat NOVA 4.**
- Markers: flavour, sweetener, sugar varieties, flavour enhancer, colour.
- Subgroups: processed meat heavier; whole-grain UPF cereal lighter. Processing aids, modified oils, protein isolates and
  added fibre weigh little.
- "Poco procesado" positive bonus (Food Compass 2.0).
- The sensory-additive marker lowers the score less when the nutrient profile is clean (CSPI comment on the WHO model).
- Wording: "marcador de ultraprocesado".
[SC R13, R19, V2 R23]

**WHO "moderación" gate (caps the best band).** Triggered when the product exceeds any of:
- sat fat > 10% energy;
- trans > 1% energy;
- free sugars > 10% energy (foods) / > 5% (beverages);
- sodium > 1 mg/kcal or > 300 mg/100 g (> 40 mg/100 mL non-caloric drinks);
- or it contains any flavour, colour or sweetener.

This also guards against "offsetting" (fibre/protein lifting a discretionary UPF, the HSR failure).
[SC R13, R21]

**Seals (computed, PAHO / Res. 810 as amended by 2492/2022, corrected 254/2023)**
- **Thresholds:**
  - sodium ≥ 1 mg/kcal and/or ≥ 300 mg/100 g (non-caloric drinks ≥ 40 mg/100 mL; raw salted meat 300 mg/100 g only);
  - free sugars ≥ 10% energy;
  - sat fat ≥ 10% energy;
  - trans ≥ 1% energy, **industrial trans only since 23 Apr 2026** (Res. 2066/2024): no seal on butter or cheese for
    natural trans;
  - "CONTIENE EDULCORANTES" for any amount (+ "No recomendable en niños").
- **Conditions:**
  - Seals apply only when the nutrient was ADDED (art. 32): plain milk, 100% juice and nuts get no sugar seal.
  - The computed seal overrides the printed one; never read "no seal" as healthy.
  - Each seal subtracts within Nutrition.
- **Versioning:** keep a `seal_version` for the April 2026 draft (repeals 810), which adds:
  - a UPF rectangle "ADVERTENCIA ULTRAPROCESADO";
  - micro-seals for packs < 30 cm²;
  - a voluntary green "ALIMENTO SALUDABLE" (first ingredient not added sugar/fat/sodium, no sweeteners).
  Not final as of 20 Dec 2026.
[SC R18, S4A, W3, UI R6]

**Reformulation**
- Prefer the newest source date for nutrition.
- Drink nutrition older than ~2023: "puede haber cambiado".
- Catch the sugar → sweetener swap (drinks under the 5 g IBUA tier).
[SC R17, S4A]

**Bands:** Excelente 75-100 · Bueno 50-74 · Regular 25-49 · Malo 0-24. Personal hard fail → "No apto para ti".

### 4.3 Category-specific models
- **Infant formula (0-12 m):** composition is legally fixed, so no better/worse ranking. Show compliance facts,
  allergens, type (hydrolysed / AR / LF) and the WHO Code breastfeeding statement. [SC R8]
- **Baby and toddler foods (6-36 m): WHO Europe NPPM checklist.**
  - **Evitar:** any added free sugar or sweetener (incl. juice, honey, syrups, concentrates), artificial colour,
    artificial flavour, hydrogenated oil (Codex CCNFSDU45 direction).
  - Honey < 12 m = hard red.
  - Sugar limits: total sugar ≤ 15% energy (meals/snacks); "alto en azúcar" when > 30% energy in fruit purée/dessert or
    > 40% in dairy.
  - Sodium ≤ 50 mg/100 kcal (100 if cheese).
  - Fat ≤ 4.5 g/100 kcal.
  - Minimum energy density; minimum protein in meals.
  - Snacks ≤ 50 kcal per serving.
  - Age claims: minimum age 6 m; purées maximum 12 m.
  - Claims like "sin azúcar añadida" checked against the ingredients.
  - Naming/claims shown as info.
  - Calibration expectation: most commercial baby snacks score Regular/Malo.
  [SC R8, R15, R22, S4C]
- **Supplements.**
  - Dose vs EFSA/IOM UL per age.
  - Proprietary blend opacity flag.
  - Third-party seals (NSF Certified for Sport, Informed SPORT, BSCG, Eurofins Clean Sport, TruShield; USP Verified,
    NSF/ANSI 173) as a positive "Certificado por tercero", never "seguro".
  - INVIMA registration check (Decreto 3249/2006, Res. 3096/2007).
  - INVIMA toxic-plant list = red.
  - Disease-claim detector: "controla el azúcar", "cura", "baja la presión".
  - Sports supplements without a seal get an adulteration note.
  - Stimulants (caffeine > 400 mg/day).
  - Condition interactions (vit K / warfarin text, iron / kidney).
  [SC R3, R8, R15, R22]
- **Pet food.**
  - "Completo" vs "complementario / snack" badge first.
  - Life stage (missing = judged as all life stages).
  - FEDIAF Sep 2025 min/max per 100 g DM where the label allows.
  - AAFCO cat phosphorus ≤ 5 g/1,000 kcal (≤ 1 g soluble).
  - Additives (colours, BHA/BHT); protein source named.
  - Toxic list = "Evitar" for dogs: xylitol/E967/azúcar de abedul, grapes/raisins/sultanas/currants, tamarindo, cremor
    tártaro, ácido tartárico, bitartrato de potasio, E334/E336 (pet foods only), onion/garlic, chocolate/theobromine,
    macadamia, alcohol.
  - Treats are never scored as complete food.
  [SC R8, R15, R22, S4C]
- **Alcohol, plain sugar, panela, honey:** own handling, no Nutri-Score benefit. Panela = sugar. [SC R8, R9]

### 4.4 Personal care (per subcategory) and cleaning

**Subcategories:** toothpaste, mouthwash, shampoo, conditioner, soap/shower gel, deodorant, face/body cream, sunscreen,
baby care, makeup, hair dye, intimate care, nail.

**Hazard classes:**
- CMR (EU CLP harmonised, Annex II).
- Endocrine (edlists I-III, SCCS).
- Allergen (EU fragrance list 80+, Reg. 2023/1545: compliance 31 Jul 2026 new / 31 Jul 2028 on sale).
- Irritant.
- Environmental.

**Exposure factor:** leave-on 1.0 · rinse-off 0.4 · swallowed (oral) x1.5 · children x1.5 · spray/inhaled x1.3.
[SC R2, R3, R10, V2 R24]

**Rules**
1. **Prohibited in the EU** → red fact flag "Prohibido en la UE", dated by the Annex date (not the classification date).
2. **Restricted substance in the wrong product type or age group** → red (e.g. salicylic acid in baby leave-on;
   TPO in nails since Sep 2025).
3. **Concentration unknown** → show the EU limit as context, never an assumed overdose. Examples: BP-3 2.2%/6%,
   octocrylene 10%, homosalate 0.5%/7.34%, retinol 0.05%/0.3% + vitamin A notice, hexyl salicylate ≤ 2%,
   o-phenylphenol 0.2/0.15%.
4. **EDC** → orange, with the evidence level and the cocktail explanation.
5. **Fragrance allergens:** flag only for users with a sensitive-skin or allergy profile; mild info for others (60% of
   products contain perfume).
6. **Same ingredient, different weight** by subcategory and exposure:
   - TiO2 judged only in swallowed products;
   - perfume not penalised in toothpaste;
   - perfume + allergenic extracts worse in children's products.
7. **No reward** for shorter or vaguer INCI lists ("punishes transparency" complaint).

**Benefits**
- Fluoride ≥ 1000 ppm (1350-1500 ppm for ≥ 7 y) in toothpaste.
- SPF / UVA claim as information.
- Aluminium salts in deodorant = notice.
- Microplastics (EU 2023/2055): rinse-off from Oct 2027, leave-on 2029, make-up 2035, as a dated info note.
- PFAS: banned in France since Jan 2026, EU ban pending → info.

**Registration (Colombia):** INVIMA NSO notification visible = "notificado ante INVIMA" (CAN Decision 833/2018 for
cosmetics; Decision 706 / Res. 1370 / 2335 for household hygiene). INVIMA's 2026 cosmetic alerts are mostly fraudulent
products without a notification code, sold on social media.
[SC V2 R24, S4B]

**Cleaning**
- GHS hazards: corrosive, toxic, sensitiser.
- Respiratory sensitisers (quats → asthma).
- Bleach mixing warning (never with ammonia or acids).
- Phosphates (environment); fragrance allergens.
- Live-bacteria cleaners → "contiene microorganismos" flag.
- ED/PBT hazard classes from CLP only from 2028.
- For eczema and contact-dermatitis profiles, the personal flags matter more than the general score.
[SC R2, V2 R24]

### 4.5 Personal layer logic (from FLAGS v2.1)
**Allergies**
- contains / traces → danger. Traces count unless severity = Intolerancia / Preferencia.
- "free" only with a claim.
- not_detected → "No encontramos X" + "revisa el empaque".
- unknown → grey.
- Traces parsing includes "puede contener", "trazas de", "elaborado/procesado/manufacturado/fabricado en una planta /
  línea…", "en una planta que/donde (se) procesa…".

**Intolerances** → caution.
- Lactose cleared by lactasa / deslactosado / sin lactosa.

**Diets** → yes / likely / caution / no.
- Mediterranean is never "likely" for sweets (sugars ≥ 15 g or sugar first) or UPF; hydrogenated oil → caution.

**Conditions** (avoid / caution / ok), current rules:

| Condition | Avoid | Caution / notes |
|---|---|---|
| Diabetes | sugar seal; sugars ≥ 22.5 g/100; sugar as 1st ingredient | refined sugars/flours; erythritol/xylitol cardiovascular note (never Evitar); alcohol with food |
| Hypertension | sodium seal; ≥ 600 mg/100 g | ≥ 300 mg; MSG; alcohol. Salt substitute (KCl) = good for HTA but conflict for CKD/drug text |
| High cholesterol / heart | trans seal; partially hydrogenated oil | hydrogenated with ≤ 0.1 g trans declared; palm/coconut/lard/butter; sat-fat seal; erythritol/xylitol |
| CKD | phosphate additives (E338-E343, E450-E452; not ferric pyrophosphate fortificant); potassium additives; sodium seal | high protein. Potassium additives only when "potasio alto" or advanced stage (target design); stage asked optionally |
| Gout | high purines (organ meats, anchovy, sardine, herring, mussels, yeast/meat extract, beer, HFCS/fructose); sugary drinks | moderate purines (tuna, trout, cod, shrimp, salmon, red meat, pork, chicken); alcohol; crustaceans |
| Celiac | contains / traces | "free": "declarado sin gluten en el empaque (< 20 mg/kg)"; not_detected + short naturally gluten-free list → ok "ingredientes naturalmente sin gluten"; otherwise caution "verifique el empaque". Codex Jul 2026 "may contain" guidance (4 mg gluten) not adopted in Colombia |
| PKU | aspartame / E962 / "FENILCETONURICOS: CONTIENE FENILALANINA" legend | aspartame without legend → label issue "leyenda obligatoria ausente" |
| IBS | — | sorbitol, mannitol, maltitol, xylitol, isomalt (stronger wording if in the first 3 ingredients or polyols ≥ 10 g/100 g); FODMAPs; caffeine; spicy. Erythritol not flagged |
| GERD | never | fat ≥ 17.5 g, coffee, chocolate, mint, spicy, alcohol, citrus: "puede empeorar síntomas en algunas personas" |
| Migraine | — | only alcohol and high caffeine (> ~80 mg/serving energy drinks); MSG, aspartame, nitrites, tyramine, chocolate → info note "algunas personas reportan…" (flags v2.1 removed them from caution) |
| Pregnancy | alcohol; unpasteurised; high-mercury fish; energy drinks; liver/paté | caffeine (200 mg/day); herbs; saccharin/cyclamate; canned tuna ("limita porciones" + INVIMA mercury monitoring page); queso fresco/campesino/cuajada/doble crema ("cómelo cocido/caliente"). No salt restriction solely for pre-eclampsia |
| Infant < 1 y | honey, alcohol, caffeine, sweeteners, sodium/sugar seals | Southampton colours, spicy |
| Young children | alcohol, caffeine, energy drinks | sweeteners, Southampton colours, sugar seal, polyol laxative |
| ADHD | Southampton colours | — |
| Asthma | — | sulphites |
| Osteoporosis | — | phosphoric acid, caffeine, sodium, alcohol |
| Obesity | ≥ 2 seals; ≥ 400 kcal with seals | 1 seal; UPF |
| Fatty liver | fructose/HFCS, alcohol, sugar seal | sat-fat seal |
| Anxiety / insomnia | energy drinks | caffeine |

- Every condition message ends with the doctor/nutritionist line. [SC R4, R11, R20, V2 R25, S4C, FLAGS]
- Per-serving "% de tu límite diario" bars for sodium (2,300 / 1,500 HTA / 2,000 CKD). [SC R11]

### 4.6 Calibration (Dir 25), required before launch
[SC R5, R12, R21, V2 R23, S4A]
1. **Sample:** ≥ 3,000 products with full data, stratified (≥ 50 per subcategory incl. cosmetics, cleaning, supplements,
   baby).
2. **Distribution checks:**
   - Overkill: a subcategory > 80% "Evitar".
   - Underkill: soda, candy or processed meat > 20% "Bueno".
   - UPF-halo rate: % of NOVA-4 scoring Bueno, reported every run.
3. **Criteria suite:** 40-60 Colombian GABA/ICBF pass/fail tests, e.g.:
   - panela vs sugar;
   - leche saborizada < leche;
   - salted nuts < plain nuts;
   - sweetened drinks < water;
   - arepas, bocadillo, granola "fit", avena.
4. **Golden set (~200 items).**
   - **Panel:** 1-6 scale (Norwegian protocol); Cronbach alpha ≥ 0.8 per group; NS-class mapping A=6, B=5, C=3-4, D=2,
     E=1; report the large-disagreement share. Extra items for the problem groups: whole-grain vs refined, dairy and
     cheese fat, smoked fish, plant substitutes, oils, sauces, juices, plant milks, whole-grain pasta/rice, protein bars,
     fortified sweet cereals, flavoured yogurts.
   - **Colombian anchors:**
     - gaseosa regular / zero / < 5 g;
     - maltas; jugos de caja vs 100% jugo;
     - avena líquida, kumis;
     - arequipe, bocadillo;
     - salchicha, pan tajado, arepa empacada;
     - papas / chicharrones de paquete;
     - galletas Festival / Saltín;
     - chocolate de mesa;
     - café 3-en-1, leche en polvo;
     - compotas, Milo / Chocolisto;
     - atún en agua vs aceite;
     - caldo en cubo.
   - **NS2023 regrade checks:** Nesquik drink, cornflakes, Yfood, diet cola, chips, buttered toast, 12% sugar yogurt,
     olive oil B, butter E.
   - **The owner's 15 photographed products** (Dec 2026), already "owner_verified" in the DB, as live examples.
5. **Targets:**
   - vs GABA core/discretionary ≥ 80% agreement;
   - vs Colombian/Chilean seals kappa ≥ 0.6;
   - vs expert panel Spearman ρ ≥ 0.7;
   - discordance (≥ 2 quintiles apart) < 15%;
   - NS2023 benchmark ≈ 85% criteria met.
   - Report per category, never only overall.
6. **Second opinion:** product data (never images) + verdict → Gemini structured critique; aggregate, check against the
   literature, adjust, re-run.
7. **Neutrality test:** same recipe, different brands → equal score.
8. **Presentation check:** score shown as our method's opinion, lifestyle disclaimer present, no study links that read as
   endorsement (AGCM/Yuka lesson).
9. **Log:** every version and its metrics in docs/SCORING_CALIBRATION.md.

### 4.7 Ingredient knowledge base (`cpdb.ingredient_kb`)
**Fields:** canonical name, synonyms (es/en/INCI/E/INS), functional class, hazard classes, ADI, regulatory status
(INVIMA Res. 2606/2009 / EU / US), re-evaluation state + date, evidence level, plain-language explanation es/en/pt/fr,
sources.

**Licence split** [SC R6, R14, V2 R24, S4B]:

| Layer | Sources |
|---|---|
| Public | OFF taxonomies + Open Beauty Facts (ODbL, share-alike + attribution); EU law / CosIng 2.0 CSV export (CC BY 4.0 legal texts; CosIng info-only); US eCFR (public domain); Res. 2606 (public act); PubChem ids (treat as share-alike, ODbL per data.gov) |
| Private (never committed to the public repo) | EFSA OpenFoodTox (CC BY-ND: use for judgements, never republish restructured) |
| Link only | Codex GSFA / JECFA (non-commercial; cite per page) |

---------------------------------------------------------------------------------------------------------------------

## 5. Data pipeline contract (what the app reads)

**Database:** DigitalOcean Postgres, schema `cpdb`, < 5 GB. Data jobs run as GitHub Actions; the app is read-mostly.
[ARCHITECTURE, PROF]

### Tables

| Table / view | Used for | Key fields |
|---|---|---|
| `products` | header, nutrition, ingredients | `ean` (pk), `name`, `brand`, `quantity`, `category`, `ingredients`, `nutrition` jsonb `{source, quality, per_100{}, per_serving{}, serving_g, basis, label_issues[]}`, `seals[]`, `allergens[]`, `img1..img3`, `img_r2`, `n_sources`, `updated_at` |
| `nutrition_100` (view) | scoring/seals input | normalised per-100 nutrients; excludes `quality='suspect'` |
| `seals_final` | octagon block | computed seals + printed seals + mismatch flag |
| `product_flags` | personal layer | `ean`, `domain` (food/supplement/alcohol/personal_care/cleaning/other), `has_ingredients`, `claims[]`, `flags` jsonb `{key:[status,[reasons]]}`, `version` |
| `profile_options` | settings lists | `layer`, `key`, `label_es`, `applies_to[]` |
| `listings` | prices, stores, images | `source`, `source_sku_id`, `ean`, `name`, `brand`, `categories`, `link`, `images[]`, `price_cop`, `seller`, `specs` jsonb, `crawled_at` |
| price history (to build) | range, 30-day band, "antes/ahora" | per (ean, store, date) observation, kept 3 years; loyalty vs shelf price flag; PUM base |
| `label_reads` | OCR provenance | `ean`, `image_url`, `model`, `result` jsonb, `read_at` |
| `invima_alerts`, `alert_matches` | alert banners | alert number, type (fraudulento / retiro / incumplimiento), date, PDF url, matched `ean` / registro |
| `ingredient_kb` (to build) | learn-more ingredients | see §4.7 |
| `user_profiles` | personal layer | `user_id`, `diets[]`, `allergies[]` (+ severity), `intolerances[]`, `conditions[]`, `health_consent` |
| `profile_warnings(ean, user_id)` (function) | result alerts | rows: option, level (danger/warning/notice/check/ok), reasons; enforces `health_consent` |
| to build: users, sessions, passkeys, consents, family_profiles, lists, history, alerts_subscriptions, push_subscriptions, reports | app state | consent rows keep version, timestamp, scope, text version |

### API
- `GET /api/p/{ean}` returns header, score object (`score`, `band`, `parts{nutrition, additives, processing}`, `caps[]`,
  `confidence`), seals, good[], bad[], flags (general), prices summary, alerts.
- Personal flags are computed per profile (server, or on-device for the family profiles held locally).

### Data rules
- **Photos:** links only; 3 fallbacks + R2 thumbnail.
- **Nutrition sources:** owner label photos ("owner_verified") > label OCR passing the strict checks > OFF / stores.
  Suspect reads never feed the score.
- **Freshness:** newest source date wins for nutrition.
- **Closed chains:** Colsubsidio supermarkets, Spid and Merqueo listings are never shown as available.
- **Attribution:** the OFF-derived part stays ODbL, with the attribution line in the UI. [SC R14]

---------------------------------------------------------------------------------------------------------------------

## 6. Privacy and legal (Colombia)

### Ley 1581/2012 + Decreto 1377/2013 (health = sensitive data) [UI R4, R22, R37, W3, U3]
- **Consent:** explicit, separate, optional, never pre-ticked, one per purpose, stored and retrievable (version,
  timestamp, scope, text), revocable in one tap. Revoking deletes the condition data.
- **No conditioning:** no service is conditioned on giving sensitive data. The app works fully with zero health answers.
- **The asking screen states:** the purpose, that the data are "sensibles", that answering is "opcional", the user's
  rights and channels, and the controller's identity and contact.
- **Minimisation:** collect only what is needed.
- **Program:**
  - a written data-treatment policy specific to health data;
  - an internal access log;
  - no sharing of health data (SIC actively enforced this in 2026).
- **AI:** if personalisation ever uses AI, a plain-language "cómo personalizamos" note (SIC Circular 002/2024).
- **Contacts:** never import contact lists for invites. [W3]
- **Optional privacy upgrade:** encrypt the health profile with a WebAuthn PRF key only the user's passkey unlocks. [W2]

### Minors (Decreto 1377 art. 12) [U3]
- A child's data needs the legal representative's separate authorisation, in the child's best interest.
- Child profiles stay on the device by default and hold only what the result needs (allergies, age band).
- No account for under-18s; "¿Eres mayor de 18?" at sign-up.

### Ley 2300/2023 (commercial contacts)
Contact hours, 1 per day / 1 per week per channel, authorised channel only, per-channel consent, a separate written
authorisation for contact outside hours. Requested information is exempt (§3.9). [UI V2 R43, W5]

### SIC consumer and advertising rules (Ley 1480)
[UI V2 R48, W3, W4]
- **Health warnings can count as advertising:** claro, veraz, suficiente, source on tap.
- **No superlatives as fact.** Fines go up to 2,000 SMMLV.
- **Price claims:**
  - "más barato / menor precio" needs a dated observation behind it (≤ 7 days for the claim);
  - compare only same-need products of the same quality, said explicitly;
  - "antes/ahora" only from ≥ 30 days of history.
- **PUM (COP per kg/L/m):** next to food prices. The Bogotá court (Feb 2026) and the SIC (Mar 2026) extended it to
  e-commerce and apps. The exemption list for snacks and cosmetics needs re-checking (§9).
- **Nutri-Score logo:** not used without permission; text "calculado con el método Nutri-Score" only. [U4]

### Other
- **Disclaimer** (Dir 18).
- **Data credits:** OFF ODbL; Open Beauty Facts; images CC BY-SA credit.
- **Accessibility target:** WCAG 2.2 AA (Colombia binds only public bodies via MinTIC Res. 1519/2020, WCAG 2.1 AA). The
  "Lectura fácil" mode is a reasonable-accommodation duty (Ley 1996/2019). [UI R26, V2 R55, W2, W4]
- **Trademark:** SIC background search for ALPHADOG before launch. See the 2026 SIC fees and classes in §9.
  [UI V2 R51, W3]

---------------------------------------------------------------------------------------------------------------------

## 7. Freemium (Dir 20) — OWNER DECISION PENDING (presented neutrally)
Common to all options [UI R33, V2 R50, W3, U3]:
- Safety info (allergens, INVIMA alerts) always free.
- Guest scan never gated behind login.
- Yearly plan shown per month in COP; 14-day trial; one price, no weekly plans.
- Paywall in context, echoing the user's goal ("Para tu hipertensión…").

| Option | Free | Paid | Evidence / numbers |
|---|---|---|---|
| **A** (closest to owner's idea) | 3-4 scans per day, then paywall + trial | unlimited scans + everything | hard-ish paywall: 10.7% download-to-paid by day 35 vs 2.1% freemium (RevenueCat 2026), similar year-1 retention; LatAm trial-to-paid ~20-23%; IngrediCheck's 1-scan paywall drew uninstall reviews; more 1-star risk |
| **B** (Yuka model) | unlimited scans + score + safety | search, offline, personal alerts, family profiles, unlimited history, price alerts | Yuka ~US$7-12 M/yr mostly premium at $10/15/20 per year "pay what you want"; best word of mouth; Fitia also keeps scanning free in LatAm |
| **C** (hybrid) | unlimited score free; the personal layer (condition/allergy matches beyond safety, ranked alternatives) N times per day | unlimited personal layer + B's paid features | balances conversion and word of mouth |

Benchmarks:
- H&F median download-to-paid 2.9%; median prices $4.99/wk, $9.99/mo, $39.94/yr.
- Fig: 5 free scans/month, $39.99/yr.
- LatAm: showing the yearly plan "solo $X al mes" raised trial starts 30%.

Payments (web, no store fee):
- card + PSE now;
- Bre-B automatic debit when a gateway offers it (DRUO since Jul 2026);
- Wompi QR at 1% for yearly one-offs.

If the app is ever wrapped for Play: Google Play fee split (5% billing fee), Colombia unconfirmed. [U3]

---------------------------------------------------------------------------------------------------------------------

## 8. Test plan

### 8.1 Devices and browsers
- §3.11 matrix on real phones plus emulation.
- Each key screen (onboarding, scan, result, learn-more, settings) on: Chrome Android, Samsung Internet, Firefox Android,
  Safari iPhone (installed and in a tab).
- Automated screenshot checks: horizontal scroll, clipped text, overlaps, truncation.

### 8.2 Text size and zoom (Dir 28)
- OS text at **85%, 100%, 130%, 150%, 200%, 300%** on Android (meta text-scale) and iPhone (Larger Text on/off,
  -apple-system-body; aA zoom 125-150%).
- Chrome Android "Default zoom" 200% + reflow at 320 px (WCAG 1.4.4 / 1.4.10 / 1.4.12).
- Check: tap targets ≥ 48 px at 85%; labels wrap, never truncate; the in-laws case (largest OS font) explicitly.
[UI R13, R28, V2 R41, R42, W1]

### 8.3 Accessibility (WCAG 2.2 AA)
- VoiceOver and TalkBack swipe-through of all key screens. The scanner flow announces camera ready → found → score →
  alerts → price.
- Rotation. Measure 24/48 px targets.
- Forced colours, Android 16 Outline text, iOS Increase Contrast + Reduce Transparency, bold text, reduced motion.
- Colour-blind (deuteranopia, protanopia) + grayscale on the score palette (≥ 15 OKLCH L per step).
- Paste + autofill on the code field.
- Every icon labelled.
[UI R26, V2 R41, R55, U1, U2]

### 8.4 Scanner
- Low light + torch; glossy packs; 2x zoom distance 20-30 cm.
- iOS standalone: re-prompt each launch; target=_blank trap; black-video restart → photo fallback.
- QR / DataMatrix GTIN parse; QR without GTIN message; check-digit rejects.
- Offline unknown-barcode queue.
- Battery: stop on hidden.
[UI R21, R36, V2 R53, U2]

### 8.5 Auth and PWA
- Email code (paste, one-time-code); passkey create and autofill; Google One Tap (Android) / redirect (iOS Safari).
- iOS cookie copy at install; sessions list.
- Install prompts per platform; offline shell; IDB retry; persist(); state restore after process kill.
- Push: declarative payload, 429 handling, `'default'` permission handling, subscription re-sync.
[UI R24, R25, V2 R38-R40, R56, W2, W5, U2]

### 8.6 Scoring calibration (§4.6) — release gate
- All targets met per category.
- Criteria suite passes.
- Golden set documented.
- UPF-halo and overkill/underkill reports clean.
- Neutrality test passes.

### 8.7 Copy QA
- Voice sheet lint (banned words, colombianisms only in allowed places).
- Reading level in CI (Fernández-Huerta ≥ 70, INFLESZ ≥ 65).
- CDC CCI ≥ 90 per learn-more page.
- Lectura fácil validated with 3-5 readers.
- pt/fr/en string length (+30%).
[UI V2 R46, R49, W4, U4]

### 8.8 Legal QA
- Consent texts contain the 4 mandatory points + "sensibles" + "opcional".
- Consent records stored.
- Minors path.
- Ley 2300 scheduler test (hours, holidays, caps).
- Price claims carry dated proof.
- PUM shown.
- No Nutri-Score logo.

---------------------------------------------------------------------------------------------------------------------

## 9. OPEN ITEMS (must close before the build starts or before launch)

### 9.A Research still open (RESEARCH_TRACKER, Dir 27: 3 consecutive clean passes each)
All 26 topics are open as of 20 Dec 2026. Clean streak 1: Device text size, Store availability display. All others: 0.

1. Yuka/competitor anatomy & complaints (Yuka Mexico launch; copycat names).
2. Phones & viewports (new Cyber-Monday models added; Transsion share).
3. Device text size (streak 1).
4. Visual theme (OKLCH lightness rule just added).
5. Barcode scanning in a PWA (2D GTIN parsing, torch on iOS).
6. PWA install / offline / i18n / images (iOS IDB and push quirks).
7. Login (own WebAuthn vs Supabase beta; Resend domain).
8. Accessibility (EN 301 549 v4 citation pending).
9. Onboarding / consent (minors wording, per-purpose consents).
10. Navigation / settings / freemium / price block.
11. Brand / name / icon / tone.
12. Colombian seals & stores (draft resolution not final; store closures).
13. Result-screen copy (pt-BR ANVISA pending; FDA "healthy").
14. Alternatives ranking.
15. Store availability display (streak 1).
16. Learn-more pages (readability targets).
17. Notifications / alerts (INVIMA scraper design; openFDA match).
18. Recipes (future).
19. Scoring: food systems (Nutri-Score 2023 numeric parameter tables still not retrieved, S4A gap).
20. Scoring: calibration method.
21. Scoring: Colombian GABA / golden set (2027 IBUA tiers $42/$73 pending; health-tax repeal bills).
22. Scoring: personal care / cleaning (EU Detergents Regulation, CLP 2028).
23. Scoring: ingredient KB sources (PubChem licence page unverified).
24. Scoring: supplements / baby / pet (Codex CCNFSDU outcomes).
25. Scoring: additive risk classes (US dye phase-out moved to 2027; EFSA 1/3 pending).
26. Scoring: conditions.

Plus: Data sources (ongoing forever by owner instruction; not a build blocker).

### 9.B Owner decisions
27. Freemium option A / B / C (§7) and COP price points.
28. SIC trademark background search for ALPHADOG (classes 9 / 42 / 44; +31 / 35 if shared with AlphaDog Styles pet
    merch). Fees: search COP 29,500 + 16,500 per extra class; filing COP 1,347,500 first class (MiPyme 970,000).
29. Google OAuth: add the new redirect URL to the existing client (owner's Google Cloud console) or create a client.
30. Resend sending domain for email codes (or Google-only at first).
31. App domain (.co / .com.co) for the PWA origin and the passkey RP ID.
32. Whether to request the Nutri-Score exceptional-use logo permission (Santé publique France) or use text only.
33. Email ICBF / MinCultura about recipe and TCAC reuse (future recipes).
34. Whether to add the optional PRF-encrypted health profile.
35. Payment gateway choice for web subscriptions (card / PSE / Bre-B / Wompi QR).

### 9.C Design items still to settle (from research, not owner decisions)
36. Exact score weights (55/25/20) and cap values: to be fixed by calibration, not by guess.
37. PUM exemption list (snacks / cosmetics) vs the SIC Circular Única after the 2026 e-commerce ruling.
38. Thresholds for the price layout-change guard; the "Normal para este producto" band method.
39. Alert-match quality for INVIMA (registro + text) and the "registro falso / vencido" check design.
40. `seal_version` switch timing when MinSalud publishes the final labelling resolution.
41. Potassium-additive rule for CKD: current flags put potassium additives in "avoid" for all CKD. The target design
    flags them only with "potasio alto" or an advanced stage; this needs a stage/K answer in onboarding first.
42. Sweetener handling for weight and diabetes profiles (WHO NSS guideline): info vs caution wording.
43. Whether personal matching runs on the device (privacy) or the server (simplicity).
44. Lectura-fácil content scope and the reader-validation panel.

Total open items: 44 (26 research topics + 9 owner decisions + 9 design items).
