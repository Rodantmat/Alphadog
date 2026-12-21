# CPDB log, part 2 (continuation of LOG.md; read both as one document)

## 2026-12-20 07:10 UTC - check-in
- Next trig_013FHXBtwP14KCVu6ux6nwkE (07:27). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,404 (quiet hour); no foreign-currency sources.
- Scoring round 15 supplements/baby/pet pass 2 (Decreto 3249/3863, Res 3096 claims, INVIMA toxic-plant list, USADA-recognised seals, NPPM thresholds, FEDIAF 2025).

## 2026-12-20 07:31 UTC - check-in
- Next trig_01EPZM2m7ZdmVrt6ZwrToFTB (07:48). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,405; no foreign-currency sources.
- Watch item: OCR is active (8,407 label_reads in last 3 h, 331,216 total) but ingredient/nutrition product counts flat for ~1 h -> recent reads likely hit products already filled or fail the quality gate; check yield next check-in.
- Scoring round 16 additive classes pass 2 (FDA dye status Dec 2026, EFSA sweetener re-evaluations 2024-2026, aspartame/sucralose context).
- LOG.md reached the 64 KB push limit; this file continues it.

## 2026-12-20 07:55 UTC - check-in
- Next trig_01AGcK75LkcafkaexHpyEt9Z (08:10). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,405; no foreign-currency sources.
- OCR yield check: last 3 h 4,962 reads -> only 21 with ingredients, 0 with nutrition (0.4%). Samples: front-of-pack photos, medicine boxes, a shop favicon, a banner. Shard-0 queue: 17,833 products, only 99 have label-named photos, 6,040 already failed 3+ times.
- Fix pushed (ext/ocr_batch.py): skip logo/favicon/banner/menu/placeholder URLs; order = label-named photos first, then products with <3 failed reads, food first, fewer failures first. Will compare yield next check-ins.

## 2026-12-20 08:14 UTC - check-in
- Next trig_016QDtYPrZmuXsKK1J4Vee3q (08:31). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,405; no foreign-currency sources.
- OCR after queue fix: only 144 reads since 07:58 (0 hits yet) - too early; re-check next.
- UI round 35 recipes pass 2 (no free commercial recipe API; Spoonacular/Edamam terms; FDC CC0 for nutrients; ICBF recetarios no stated licence -> own recipes).

## 2026-12-20 08:35 UTC - check-in
- Next trig_01VDAmJ8pXecwRDSELMmJKrS (08:52). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,405; no foreign-currency sources.
- OCR after fix: 332 reads since 07:58, 229 "no_label_text", 0 ingredients/nutrition -> the existing photo pool is exhausted of back labels; gains now depend on NEW back-of-pack images (img_api found 596 at 06 UTC; img_search last 06:31). Next: research how to source back-label photos at scale with own tools.
- Scoring round 17 Colombian context pass 2 (ENSIN UPF 19% energy, health taxes IBUA/ICUI 2025 tiers + repeal bills, reformulation 8.9->4.8 g/100 ml, golden-set Colombian anchors).

## 2026-12-20 08:56 UTC - check-in
- Next trig_01BRMYhpdNGyaQnY7xhAdyzz (09:13). Autopilot dispatched. products 165,139; ingr 17,201 (+30); nutr 10,980; listings 516,405; food products still missing ingredients ~26,283; no foreign-currency sources.
- OCR yield by source (all time): best D1 11.7%, colsubsidio_mercado 10.6%, puppis 7.9%, colsubsidio 7.4%; carulla 2.8% (78k reads); shopify dl_ shops <1%. Nutrition from OCR is rare (olimpica/metro/d1 only).
- Data sources pass 5 (back-label sourcing): manufacturer VTEX shops publish specs/ingredients and back photos (e.g. tiendaramo.com.co linked from OFF). Our sitemap probe had marked tiendaramo "dead" (no GTIN in sitemap) but VTEX's public catalog search by EAN works without sitemap GTIN. Dispatched cpdb-crawl id=vtex-co-makers: vtex_ean_lookup over 770/771 barcodes missing ingredients against 10 Colombian maker/VTEX candidates (robots + API check per store, 1 req/s).

## 2026-12-20 09:18 UTC - check-in
- Next trig_01Ry6RvBoBsbPiqKKs5WLUBK (09:34). Autopilot dispatched. products 165,139; ingr 17,206; nutr 10,985; listings 516,405; no foreign-currency sources.
- OCR after the queue fix is now faster and better: 10,458 reads in the last hour with 151 ingredient hits (1.4%, up from 0.4%); most hits land on products that had ingredients but lacked nutrition, so the product count moves slowly.
- vtex-co-makers run: 0 usable stores (no Colombian maker candidate answered the VTEX catalog API). Probe: tiendaramo.com.co no longer resolves in DNS (the page OFF links to is gone; a search engine still has it cached) -> registry "dead" was correct. Maker-shop route closed for now; back-label sourcing stays: retailer photo sets (D1/Olímpica/Metro best yields) + img_api/img_search daily + manufacturer PDF fichas.

## 2026-12-20 09:38 UTC - check-in
- Next trig_01AKPsyL2VnywR3B4zSZZE2j (09:55). Autopilot dispatched. products 165,139; ingr 17,438 (+232); nutr 10,986; listings 517,852 (+1,447); OCR 15,746 reads/h, 159 ingredient hits; no foreign-currency sources.
- UI round 36 scanning pass 3 (iOS camera re-prompt per launch + on hash/pushState; no-navigation scanner; barcode-detector ponyfill on zxing-wasm 3.1.8).

## 2026-12-20 09:59 UTC - check-in
- Next trig_01XnJ4wYuKfdtkSnPyEBGKog (10:16). Autopilot dispatched. products 165,139; ingr 17,441; nutr 10,989; listings 517,852; OCR 15,915 reads/h, 64 ingredient hits; no foreign-currency sources.
- UI round 37 onboarding pass 3 (median 3 screens vs Noom 93; payoff-before-signup; SIC: nothing conditioned on sensitive data; consent records).

## 2026-12-20 10:20 UTC - check-in
- Next trig_01FzFQ38neU7iVtBud3JdPKY (10:37). Autopilot dispatched (invima-auto hour). products 165,139; ingr 17,444; nutr 10,991; listings 517,852; OCR 14,290 reads/h, 21 ingredient hits (queue reaching low-yield items); no foreign-currency sources.
- UI round 38 login pass 3 (FIDO Passkey Index Oct 2026: 36% of sign-ins, 93% vs 78% success; passkey upgrade after email code; FedCM Chromium-only; Google redirect mode on iOS).

## 2026-12-20 10:41 UTC - check-in
- Next trig_01Vuc5jUAYhnbbgT1x8t9iFW (10:58). Autopilot dispatched. products 165,139; ingr 17,445; nutr 10,991; listings 517,852; OCR 10,231 reads/h, 18 hits; Invima alerts 1,590 (newest 2026-12-04, daily run fine); no foreign-currency sources.
- UI round 39 phones pass 3 (Q3 2026 shipments -22% from memory shortage -> older phones longer; 32-bit Chrome <8 GB; deviceMemory light mode; restore after kill). UI research now continues in docs/UI_RESEARCH_V2.md.

## 2026-12-20 11:02 UTC - check-in
- Next trig_01L4EEHqPbFxhK6i5RpD8aL2 (11:19). Autopilot dispatched. products 165,139; ingr 17,440; nutr 11,025 (+34); listings 517,852; OCR 9,575 reads/h, 45 hits; no foreign-currency sources.
- UI round 40 PWA pass 3 (Web Install API Chrome 158 desktop-only; Declarative Web Push for iOS alerts; persist(); IDB fixes in Safari 27).

## 2026-12-20 11:23 UTC - check-in
- Next trig_01JudUkmrv64UPkRqFaDCsdD (11:40). Autopilot dispatched; cpdb-load 11:23 (flags rebuild) due. products 165,139; ingr 17,450; nutr 11,027; listings 517,852; OCR 11,761 reads/h, 63 hits; no foreign-currency sources.
- UI round 41 accessibility pass 3 (WCAG 3 draft, APCA not adopted; older-adult studies: labelled icons, no truncation, warm-expert setup, Modo sencillo).

## 2026-12-20 11:44 UTC - check-in
- Next trig_011uSFkPHa61dUH5xcfQiBcD (12:01). Autopilot dispatched. products 165,139; ingr 17,463; nutr 11,041; listings 517,852; product_flags 158,045 (11:23 rebuild); OCR 77 ingredient hits/h; no foreign-currency sources.
- Scoring round 18 seals pass 3 (trans seal = industrial only since Apr 2026; seals only for added nutrients; Apr-2026 draft: ULTRAPROCESADO warning, micro-seals, green ALIMENTO SALUDABLE; no final text at 3 Dec 2026).

## 2026-12-20 12:05 UTC - check-in
- Next trig_011qKa2NrH9RjotgjWq5eUHX (12:22). Autopilot dispatched. products 165,139; ingr 17,477; nutr 11,055; listings 517,852 (discovery-auto at 14 UTC); OCR 76 hits/h; no foreign-currency sources.
- UI round 42 text size pass 3 (text-scale meta in CSS Fonts 5 WD Dec 2026; test scale-down 85% and Chrome page zoom; WebView note).

## 2026-12-20 12:26 UTC - check-in
- Next trig_01JwARY4PxQ2CqWAzXs4JzEd (12:43). Autopilot dispatched. products 165,139; ingr 17,480; nutr 11,056; listings 517,852; OCR 70 hits/h; no foreign-currency sources.
- UI round 43 notifications pass 3 (app push 53%/49% vs web push 6-13%; fatigue limits; Ley 2300 hours/holidays/1 per day for advertising).

## 2026-12-20 12:44 UTC - check-in
- Next trig_01TiWeUN7MSVmvzkg8PTkiHb (13:04). Autopilot dispatched. products 165,139; ingr 17,482; nutr 11,056; listings 517,852; OCR 63 hits/h; no low-price sources.
- UI round 44 competitor complaints pass 3 (dedupe, free custom allergens, score change log, a11y labels, trust line).

## 2026-12-20 13:05 UTC - check-in
- Next trig_01Wo4ipsXntnvZg2efx5iwme (13:25). Autopilot dispatched. products 165,139; ingr 17,485; nutr 11,057; listings 517,852; OCR 47 hits/h; no low-price sources. Los Precios: no reply yet.
- UI round 45 visual theme pass 3 (glass only on bar + reduced-transparency fallback; lightness-stepped colour-blind-safe score scale).

## 2026-12-20 13:26 UTC - check-in
- Next trig_01Qx6v3CneKD8Vz1nu5YjwnN (13:46). Autopilot dispatched. Los Precios: no reply.
- OCR yield check: reads 15-20k/h but ingredient hits ~60/h (0.3%). 15 photo hosts (drugstores/cosmetics/baby: surtibaby, farmalisto,
  unoa, distripasteur, farmavida, ...) used ~114k reads in 3 days for ~90 hits. ocr_batch.py now sends hosts with >=1500 reads and
  <0.3% hits (rolling 3 days) to the back of the queue (commit aad292ed). Watch hits/h next check-ins.
- UI round 46 copy pass 3 (anti-fearmongering banned words, every warning paired with an action, voice sheet).

## 2026-12-20 13:47 UTC - check-in
- Next trig_01DzRJeM6fzX1r5QXPu6U73J (14:07). Autopilot dispatched. ingredients 17,502 (+17 in 20 min). Los Precios: no reply.
- OCR after badhost demotion: 13:20 slot 3,603 reads / 25 hits (0.69%) vs 12:00-12:40 0.2-0.24%. Early sign of ~3x yield; keep watching.
- UI round 47 alternatives pass 3 (swaps on result screen, price-matched first, own-label twins, swaps only below subcategory median).

## 2026-12-20 14:08 UTC - check-in
- Next trig_01HEtEAA3AyqmaDkp9LSQ1VK (14:28). Autopilot dispatched. products 165,139; ingredients 17,514; listings 537,597 (+19,745: ean_cdn photo
  listings 20,000, maker sites zenu/colanta/mamaia/nutramerican, no prices). No low-price sources. Los Precios: no reply.
- OCR after badhost demotion: 13:20 0.69%, 13:40 0.59% (18/3,075) vs 0.2-0.24% before -> holding ~2.5-3x.
- UI round 48 store display pass 3 (SIC proof for "más barato", 14-day price staleness, PUM exemptions, food inflation 8.27%).

## 2026-12-20 14:29 UTC - check-in
- Next trig_01M1HGDEavLmwe2tiikRge14 (14:49). Autopilot dispatched (previous runs finished; reads pause between cycles 14:08-14:12, 14:18-14:28).
- products 165,139; ingredients 17,516; nutrition 11,065; listings 537,597. Domains: crawl 239, new 549, dead 477, blocked 21, foreign 15; found_domains 1,285. No low-price sources. Los Precios: no reply.
- OCR last 20 min 1,033 reads / 3 hits; 13:20-13:40 slots 0.6-0.7%. Yield fluctuates as the best photo stock is used up; keep watching.
- UI round 49 learn-more pass 3 (dose comparison first, common names first, myth card, lab-only evidence wording, 6th-grade reading level).

## 2026-12-20 14:50 UTC - check-in
- Next trig_01H9LuXQPT1tQtUvVaxH5fUh (15:10). products 165,139; ingredients 17,516; nutrition 11,067; listings 537,597. No low-price sources.
- OCR stall found: run 13:04 (cpdb-ocr 50628865189) still has shard 1 running; autopilot only starts a new batch at 0 active shards, so
  reads fell to 215 in the last 20 min. Fix: autopilot starts the next batch when <2 shards are active (max 3 at once) - commit bee6d6ba,
  dispatched. CORRECTION: that 13:04 batch checked out code BEFORE the badhost demotion (aad292ed, ~13:28), so the 13:20-13:40 yield
  bump was not from the demotion; the demotion takes effect from the next batch. Measure from 15:00 on.
- UI round 50 freemium pass 3 (prices of Yuka/Fig, RevenueCat 2026 conversion numbers, 3 options with numbers for owner).

## 2026-12-20 15:12 UTC - check-in
- Next trig_01SY9cRwXY2ggLGzCQqpvScM (15:31). Autopilot dispatched. ingredients 17,516; nutrition 11,069.
- BUG (mine): badhost commit aad292ed put a bare "%" in a SQL comment inside PICK; psycopg treats it as a placeholder, so every OCR
  batch started after ~13:28 failed instantly (14:50 batch 50639829465: ProgrammingError). Reads since 14:40: ~350. Fixed in
  fa0ff117 (comment reworded), full PICK query tested on Postgres (returns rows), OCR dispatched 2x3000 by hand.
  Lesson: any edit to a psycopg SQL string -> run a placeholder check (only %s and %%) before pushing.
- UI round 51 brand pass 3 (SIC 2026 fees, word mark ALPHADOG classes 9/42/44, "Salud" descriptive).

## 2026-12-20 15:32 UTC - check-in
- Next trig_01Wu7keB5Y3uwTVdpmB83Po2 (15:52). Autopilot dispatched. ingredients 17,522; nutrition 11,078. No low-price sources.
- OCR back (fixed code fa0ff117): 15:10 8,428 reads / 26 hits; 15:20 11,835 / 11. Demoted drugstore hosts ~0 reads (demotion works),
  but alpina.com 12k and super99.com 6.7k reads with 0 hits, all empty OCR text in 0.1-0.2 s.
- BUG FOUND (old, affects all transparent images): ocr_reader.load() decoded with IMREAD_COLOR, which drops alpha; transparent PNG/WebP
  backgrounds became black and dark label text vanished (synthetic test: old = '' / new = full label read, ingredients + nutrition parsed).
  Fix 3e0a6253: decode IMREAD_UNCHANGED and composite onto white (also 16-bit and gray+alpha). Deleted ~61k "no_label_text" reads with
  empty OCR text on .png/.webp/no-extension URLs (55k PNG, 23k products) so they are re-read; new OCR batch dispatched on the fixed code.
  The 15:12 batch (old code) is still finishing -> rerun the same cleanup after it ends.
- UI round 52 recipes pass 3 (USDA public domain originals only; MinCultura 1,989 recipes pending terms; ICBF link only).

## 2026-12-20 15:53 UTC - check-in
- Next trig_01XxBwJiVRFQEXRzfnDjB7ja (16:13). Autopilot dispatched. products 165,139; ingredients 17,550 (+28 in 20 min); nutrition 11,079;
  listings 537,608. No low-price sources.
- OCR: two batches running - 50644319231 (15:31, code 8183f8f9 = OLD reader) and 50644450968 (15:33, fixed reader 3e0a6253). Last 20 min
  alpina.com 4,064 reads / 0 text, super99.com 3,362 / 0 text; can't tell which batch wrote them. Sample URLs show the SAME guessed barcode
  (0000000200523) on alpina.com and super99.com -> these are ean_cdn template guesses, likely returning a placeholder image, not labels.
  Probe job dispatched (cpdb-crawl id pngprobe-1552, run 50646629993: http status, size, md5, alpha, OCR text per URL); still queued for a runner.
  Temporary helper ext/pngprobe.py - delete after the probe.
- Scoring round 19 pushed (sweetener ADI updates: ace-K 15; WHO draft profiling model; UPF evidence both sides -> weighted UPF markers).

## 2026-12-20 16:14 UTC - check-in
- Next trig_01JAy3eqiB8Exz5AgxPFfMw8 (16:34). Autopilot dispatched.
- PROBE RESULT (pngprobe-1552): super99.com guessed URLs -1 and -2 return the SAME image (md5 b07e8f8c59, 37 KB, 90% transparent) =
  "not found" placeholder; alpina.com guessed 0000000200523 = 141x85 placeholder; a real alpina image (7702001044450_1) is a front-of-pack
  photo and the PNG fix now reads its text (so fix 3e0a6253 works; those photos just have no label).
- ROOT CAUSE: ean_image_probe.py accepted any HTTP 200 image; Magento shops answer unknown barcodes with 200 + placeholder. It stored
  40,000 alpina URLs for 20,000 barcodes (Alpina sells ~350 products) and 42,924 super99 URLs (6,132 barcodes); 10.8k OCR reads -> 1 hit.
  FIX c2993d60: before probing, each template is asked for 3 impossible barcodes; if it still returns an image, its size+md5 become a
  placeholder signature and matching images are rejected (GET instead of HEAD on those templates). Unit-tested (real kept, placeholder
  rejected, honest-404 hosts unchanged).
  CLEANUP: removed alpina.com + super99.com URLs from ean_cdn listings, deleted ean_cdn listings left without images (listings 537,608 ->
  520,955; products unchanged), deleted their 10 learned templates. Real Alpina photos from alpina / dl_alpina_com sources kept.
  Other ean_cdn hosts look real (non-empty OCR text): storage.googleapis.com 89 hits, sucom 20, drogueriaspatria 26.
- Counts: products 165,139; ingredients 17,551; nutrition 11,081; no low-price sources. ext/pngprobe.py left in repo (harmless helper, no delete tool).
- Scoring round 20 (conditions pass 3: KDOQI potassium salts, KDIGO 2026 DKD, phosphate additives for all CKD).

## 2026-12-20 16:35 UTC - check-in
- Next trig_01DE4tJqZrWV4yYZdNB46zJP (16:55). Autopilot dispatched. products 165,139; ingredients 17,551; nutrition 11,081; listings 520,955; no low-price sources.
- OCR last 20 min: colsubsidio 245 reads / 69 ingredient hits, locatel 160 / 63, olimpica 50 / 9; alpina+super99 342 reads were already
  picked before the cleanup (no new ones). Hits are mostly on products that already had store-text ingredients (they were queued for
  missing nutrition): 147 of 148 hits in 30 min. "nutrition_per_100" keys seen in results were JSON null (no table found) - no apply bug.
- Scoring round 21 (calibration pass 3: NS2023 validation 2026, numeric agreement targets, HSR offsetting golden cases).

## 2026-12-20 16:56 UTC - check-in
- Next trig_01BxzSyiraV9eyF38deRRbB4 (17:16). Autopilot dispatched. products 165,139; ingredients 17,552; nutrition 11,082; listings 520,955;
  no low-price sources. OCR last 20 min only 471 reads (batches ending; next batch starts from this autopilot tick).
- Scoring round 22 (baby food: juice concentrates as free sugar; pet food: AAFCO Aug 2026 cat phosphorus; supplements: INVIMA fraud alerts ->
  registration check + disease-claim detector).

## 2026-12-20 17:17 UTC - check-in
- Next trig_01EQ4idzQYF65CANCES7sLCY (17:37). Autopilot dispatched. products 165,139; ingredients 17,553; nutrition 11,082; listings 520,955; no low-price sources.
- OCR STALL #2: no new cpdb-ocr batch since 15:33. Autopilot saw "active shard jobs=2" = the two straggler shards of the 15:31/15:33
  batches, reading ~180 images per 20 min. Cause: fielo.co downloads all fail and fetch() did 3 tries x 30 s timeout + 2/4/6 s sleeps
  (up to ~100 s per URL). Fixes: (1) ocr_batch.py 31faf2ef - 15 s timeout, 2 tries, per-process circuit breaker: a host with 5 failed
  downloads in a row is skipped for the rest of the batch; (2) autopilot b9c6381d - only shard jobs started in the last 2 h count as
  active, so stragglers cannot block new batches. New OCR batch dispatched by hand (2x3000).
- UI round 53 scanning pass 4 (BarcodeDetector status unchanged; zxing-wasm 3.1.8; WebKit 332895 target=_blank trigger -> no _blank
  links, fast-reject help, black-video frame check, photo fallback).

## 2026-12-20 17:38 UTC - check-in
- Next trig_01M6Wegr6eeNW4RR7cRUDSMW (17:58). Autopilot dispatched. products 165,139; ingredients 17,560 (+7); nutrition 11,087 (+5);
  listings 521,079; no low-price sources.
- OCR back to full speed after the circuit-breaker fix: 10,721 reads in 20 min (was 179), 28 ingredient + 14 nutrition hits, 48 download
  errors (breaker skipping dead hosts).
- UI round 54 onboarding pass 4 (screen 1 = scan, every question must change the result, sensitive-question pattern, consent screen).

## 2026-12-20 17:59 UTC - check-in
- Next trig_016qJVLN3yWS1yBfj9uDogy9 (18:19). Autopilot dispatched. products 165,139; ingredients 17,580 (+20); nutrition 11,090 (+3);
  listings 521,079; no low-price sources. OCR 5,321 reads / 49 ingredient + 29 nutrition hits in 20 min (yield 0.9% ingredients).
- UI round 55 accessibility pass 4 (EN 301 549 v4.1.1 clause 9.7 user preferences, Android 16 outline text, landscape, tap targets).

## 2026-12-20 18:20 UTC - check-in
- Next trig_01Rx81oQL9579P9UuvdCNJ9C (18:40). Autopilot dispatched. products 165,139; ingredients 17,581; nutrition 11,095 (+5);
  listings 521,079; no low-price sources. OCR 4,820 reads / 31 ingredient + 12 nutrition hits in 20 min.
- UI round 56 login pass 4 (FIDO Passkey Index 2026: 36% of sign-ins; passkey default path; GIS FedCM flags; one-time-code autocomplete).

## 2026-12-20 18:45 UTC - owner test: Vitad mini brownies (7707823642624) + Taeq mini galleta (7701001962894)
- Both already in DB (Vitad: metro/jumbo/carulla/OFF, COP 12,890-14,000; Taeq: carulla COP 2,175) but WITHOUT ingredients.
  Vitad nutrition came from Open Food Facts and was WRONG (556.7 kcal, 0 g sat fat vs label 353 kcal, 2.1 g).
- Our own reader on the owner's photos: Vitad ingredients -> rejected by the gate (hand-lettered all-caps font); Vitad table -> mixed
  per-100 and per-portion columns (sat 0.6, carbs 24) and read the "Por 100 g" header as 100 kcal; Taeq ingredients -> only the sanitary
  number; Taeq table -> columns swapped, fat 4831 "repaired" to 48.3. plausible() ACCEPTED both broken tables.
- Data written from the owner's photos (manual transcription, source owner_label_photo_2026-12-20): full ingredients, per-100 and
  per-serving nutrition, allergens (contains / may contain), seals, quantity; label issues stored (Vitad per-serving 162 kcal vs 106 kcal
  computed; Taeq 16 g sugars with 0 added and no polyol line). Flags recomputed with flags.py and written to product_flags.
- AUDIT: of 6,009 OCR nutrition records, 3,940 are now tagged nutrition.quality='suspect' (energy_estimated 1,876; missing macro 928;
  energy_estimated+decimal_repaired 451; decimal_repaired+missing 364; decimal_repaired 321). Nothing deleted; reads kept in label_reads.
- Golden set started: ocr_golden/truth.json (ground truth for these 2 products; photos kept in the workspace, not in the public repo).
- Flag engine issues seen: c_celiac says "certificado sin gluten" for a plain claim (should say "declaración"); "hidrogenad" -> heart
  "avoid" although trans = 0 mg and Colombia limits trans (fully hydrogenated = saturated, should be caution); polyols > 10% need a
  laxative note (Vitad 14 g per portion); d_mediterranean "likely" on a sweetened cookie is too generous.
- NEXT (OCR calibration, in this order): (1) two-column table parser: detect column headers' x-positions ("100 g" / "porción") and read
  each row by column, cross-check per-serving = per-100 x serving/100; reject when they disagree; (2) plausible(): reject instead of
  "repair" when the repaired value breaks the per-serving cross-check or energy (Atwater) by >20%; never accept 2-macro tables;
  (3) ingredients gate: adaptive threshold + 2x upscale + psm 6 retry for display/hand-lettered fonts; (4) run the golden set on every
  change; (5) re-run fixed reader on the 3,940 suspect products.

## 2026-12-20 18:43 UTC - check-in (OCR calibration started)
- Next trig_011jaJRQ38d2EyMTqg3EcNyb (19:03). Autopilot dispatched. products 165,139; ingredients 17,597; nutrition 11,098 of which
  7,158 not suspect; listings 521,079; no low-price sources. OCR 5,704 reads / 40 ingredient hits in 20 min.
- STRICT nutrition checks pushed (ocr_batch.py f61f8db0, strict_reason()): reject missing macro, any decimal "repair", energy not read
  (header read as kcal), macros > 100 g, part > parent, energy vs Atwater > 25% (with and without polyol/fibre factors), per-serving
  column disagreeing with per-100 x serving. Golden test: both owner photos (broken reads) now rejected (energy_not_read / missing_macro);
  both true tables accepted.
- cpdb.nutrition_100 view now skips nutrition.quality='suspect' (6,544 rows feed flags/seals instead of 9,9xx) -> those products show
  "unknown" until re-read correctly. Reversible (drop the last WHERE condition).
- Research rounds paused this check-in in favour of OCR calibration (owner priority).

## 2026-12-20 19:35 UTC — OCR calibration round 2 (owner's 20 photos, 13 products)
- Owner sent 20 more label photos (tuna, sardines, 2 bocadillos, Instacrem, Prowhey Plus, Nescafé, Toning granola, 2 mustards,
  Karavansay quinoa flour, Alpina arequipe, Naturela rosquillas). 12/13 were already in the DB; Lonja Roja bocadillo (7707301470602) is new.
- Ground truth written by hand from the photos -> work/golden2.json (not in the public repo: owner photos stay in the workspace).
  All 13 upserted with nutrition.source='owner_label_photo_2026-12-20', quality='owner_verified' (replaced 3 'suspect' OCR reads).
- Benchmark work/bench2.py (nutrients matched within 5 percent, both columns): live reader 49/240 -> candidate 125/240; golden v1 still 37/38.
- Root causes found: Tesseract on whole phone photos misses small text; sideways tables picked the wrong rotation; white-on-dark
  labels failed the gate; value columns drift a row off on curved cups/bags; '52g' read '529'; '2.3' read '23'; 3-column tables.
- Fixes in ext/ocr_reader_v2.py (candidate): RapidOCR view (best of 0/90/270 + small deskew), per-column order-preserving alignment
  of values to labels with a fitted y offset, 3-column (21 g | 32 g | 100 g) handling by header, g->9 and lost-decimal repair via the
  100 g : portion ratio, footnote 'no es fuente significativa de grasas trans' no longer a label, gate also tries inverted + RapidOCR.
- Regression on trusted products dispatched (cpdb-crawl id ocr-regress-v2-2). Push live only if no regressions.
- Still failing: curved inline paragraphs (tuna can, Comapan jar), red-on-yellow Instacrem, ingredient lists on sideways bags.

## 2026-12-20 20:05 UTC — check-in
- Counts: products 166,645; ingredients 17,650; nutrition 11,087 (trusted 6,553); OCR last 20 min 10,803 reads / 54 ingredient hits / 3 strict rejections.
- Regression ocr-regress-v2-2 sat queued 30+ min (runner slots busy with OCR shards + NBA jobs); superseded by ocr-regress-v2-3.
- Tested rapidocr 3.x (PP-OCRv6 multilingual): keeps accents and reads Instacrem red-on-yellow (0 -> 16/18) but alone lost the
  Vitad/Taeq golden (37 -> 27). Candidate now runs BOTH engines and keeps the read whose 100 g and portion columns agree best
  (_quality). Owner-photo bench 125 -> 148/240, golden v1 37/38, ingredients 6/13. Cost ~2x per label image; gate's RapidOCR
  fallback runs at 0.75 scale to keep front-of-pack images cheap.
- Curved inline labels (tuna can, Comapan jar) still 0: text detection breaks on bowed lines; needs dewarping. Next.

## 2026-12-20 20:35 UTC — check-in
- First regression (ocr-regress-v2-2, older candidate, 80 trusted images): 48 accepted / 32 rejected by strict checks
  (serving_column_disagrees 15, plausible 8, decimal_repaired 6); fields same 324, changed 28, lost 226. Most CHANGED were
  old energy 100 kcal (the old 'Por 100 g' header bug) now read as the real value -> fixes, not regressions. The 32 rejections
  need a baseline: same 80 images re-read with the LIVE reader (ocr-regress-base-1) vs newest candidate (ocr-regress-v2-4,
  with REJECTED lines printed). Not live until the candidate is at least as good as the live reader.
- Ingredient lists on sideways bags: list lines may now run right of the heading (granola fixed). Owner bench: 148/240 nutrients,
  7/13 real ingredient lists.
- Curved cans/jars: tried thresholds, CLAHE, cropping, larger detector input on both engines - still only fragments. Parked;
  needs real dewarping (or the flat store image of the same product).

## 2026-12-20 21:10 UTC — check-in
- Regression, same 80 trusted images, old strict check:
  live reader 54 accepted / 385 fields same / 181 lost;  candidate (two engines) 48 / 318 / 223 -> candidate WORSE, not pushed live.
- Two findings: (1) the strict check rejected good tables whose serving size was misread (ham 0.30, camembert 0.17 ratio):
  ocr_batch now infers the serving size from a steady column ratio (a ratio of ~1 only when the label says ~100 g);
  this is live in ocr_batch.py. (2) each reader wins on different labels.
- New candidate = three readers (frozen previous reader ext/ocr_reader_live.py + RapidOCR v1 + v3); a read passing the
  strict checks beats one that does not; fast path returns the previous reader's read when it is already complete.
  Owner bench 148/240, golden 37/38 (unchanged). Regressions re-run under the new check: ocr-regress-base-2 vs ocr-regress-v2-5.

## 2026-12-20 22:05 UTC — NEW LABEL READER LIVE
- Regression, same 80 trusted images, new strict check (serving inferred from a steady column ratio):
  live (previous) reader 63 accepted / 447 values same / 12 changed / 119 lost;
  three-reader candidate 71 accepted / 476 same / 35 changed / 67 lost  -> better on every measure.
- Pushed live: ext/ocr_reader.py = three readers (ext/ocr_reader_live.py frozen previous reader + RapidOCR PP-OCRv3 + rapidocr 3.x
  PP-OCRv6 multilingual), strict-passing read wins. cpdb-ocr.yml now installs `rapidocr onnxruntime`.
- ocr_batch: products whose table is tagged 'suspect' are queued again (need = ingredients/nutrition missing OR suspect) and a
  strict-passing read replaces the suspect table (owner_verified and other sources untouched). Deleted the old cached
  label_reads of the 3,922 suspect products (15,507 rows, cache only) so they are picked up again.
- Watch next check-ins: ingredient hits / nutrition accepts per 20 min, runtime per batch (reader is ~2-3x slower per label image).

## 2026-12-20 22:45 UTC — first 20 min of the new reader
- Reads 2,000 / 20 min (was 10.8k), ingredient hits 19 (was 54), nutrition accepted 22 (was ~3), suspect 3,922 -> 3,912,
  trusted nutrition 6,553 -> 6,563. Errors 73, all image downloads.
- Throughput fell ~5x: the gate's RapidOCR fallback ran at 3 angles on every front-of-pack image, plus 3 full readers per
  label. Gate fallback cut to upright only (pushed; applies to batches started from now). Watch the next 20-min numbers:
  if ingredient hits stay below the old rate, add a time budget (live reader first, extra readers only when it fails).
- Owner asked if the interface is ready: answered no (research 26 topics, none at 3 clean passes; no UI code; data coverage
  11 percent ingredients / 4 percent trusted nutrition) and gave 3 options; awaiting his choice.

## 2026-12-20 23:10 UTC (check-in)
- Wave 3 research (S5A-C, V1-V5) merged into SCORING_RESEARCH_V2 / UI_RESEARCH_V3; tracker updated (only Store availability clean, streak 2; Device text size back to 0).
- Counts: products 166,645; ingredients 17,763; trusted nutrition 6,595; suspect 3,880.
- App skeleton pushed to ext/app (Worker over Hyperdrive alphadog-postgres + R2 cpdb-thumbs + placeholder search page). Deploy workflow cpdb-app-deploy.yml is manual-only; NOT deployed (owner: deploy only when complete).
- flags-v21-2 dispatched (flags-v2.1 recompute); previous flags-v21-1 had not applied.
- Next check-in scheduled 23:21 UTC.

## 2026-12-21 00:05 UTC (19:05 Bogota) check + hourly realignment
- Owner: internal test launch ASAP, full version, no freemium gate; research passes and data growth continue in the background, never blocking.
- Realigned with docs/DIRECTIVES.md (1-30). Drift found and fixed: I told the frontend agent to make an original logo; directive 29/30 says the AlphaDog angel dog recoloured Esmeralda (brand/BRAND.md). Correction sent.
- Counts: products 166,645; ingredients 17,779; trusted nutrition 6,683; label reads last 20 min 396, last 60 min 901 (low; OCR speed fix pending).
- Deployed placeholder app (test pipeline OK): https://alphadog-salud.rodolfoaamattos.workers.dev (search endpoint live).
- Pushed: food cal2 + cal3, cleaning, supplements/OTC (split in 2 parts), personal care (KB split in 3), data plan, research on seals/sweeteners/ties.
- Decisions applied from research (docs/RESEARCH_SEAL_SWEET_TIES.md): seal 5/each cap 10 only Nutri-Score A-C; one 5-pt sweetener deduction; drink cap 69; tie-break by precap+raw points.
- DB: created 12 new app tables in cpdb (users, sessions, passkeys, consents, profiles, etc.); big-table indexes skipped.
- Google login: store client lives in project 196124576206; the Chrome account has no access, so owner must add origin/redirect or create a new client. Email codes need a sender key.
- Running agents: OCR speed, app frontend (design), scorer port to JS, non-food parser fixes.

## 2026-12-21 (UTC) - data faults fixed at the source (loader/view layer), not in the scorer
- Read CALIBRATION_RUN4 section 2 (loader data faults). Repairs applied to cpdb.products.nutrition.per_100 (only rows visible
  to cpdb.nutrition_100), every change logged with old and new per_100 in new table cpdb.nutrition_fix_log (run_id fix-2026-12-20,
  reversible: ext/sql/nutrition_fix_revert.sql). Each repaired product also carries nutrition.data_fix = [rule, ...].
- Rows repaired (log rows, 402 incl. follow-ups; 387 distinct EANs): kcal=100 placeholder recomputed from macros 222, label re-read 5,
  zero-macro water/tea/coffee set to 0 kcal 28, zero-macro others nulled 22, no macros nulled 2; per-serving numbers under per_100
  converted with serving_g (snacks 32, milk 6 + Alpina leche); sodium typed in mg in the OFF sodium_100g (g) field 8; implausible
  sodium nulled 37 (5 legit and 4 label re-reads restored/replaced afterwards, +1 Alpina leche 54 mg from its own cached label read);
  gram values >100 nulled 19; kJ typed in kcal converted 2 / nulled 5; drinks with 0 g sugar but 40+ kcal 5 (3 sugar from carbs, 2 nulled).
- View cpdb.nutrition_100 redefined (ext/sql/nutrition_100_view.sql, same columns) with the same stateless guards, so a future load
  with the same faults is cleaned at read time. Python twin: ext/nutrition_sanity.py (8 tests in ext/tests_new), hooked into
  ext/ocr_batch.py (clean_per100) before nutrition is stored.
- View counts before -> after (6,843 -> 6,855 rows): energy=100 504 -> 192 (the rest agree with their macros within 15 kcal);
  kcal>950 7 -> 0; sodium>40,000 mg 8 -> 0; sodium>5,000 mg 90 -> 58 (all seasonings/salt blends); any gram value >100 14 -> 0;
  liquid with 0 g sugar, 40+ kcal, low protein/fat 17 -> 10 (no carbs to take the sugar from).
- Not detectable from the row: OFF rows with per-serving numbers and no serving size (Froot Loops 120 kcal, Doritos Megaqueso 200 g
  with no serving), 192 consistent 100-kcal rows kept, dairy-like Colanta sugar null. Needs label re-reads (OCR lane already re-queues suspect rows).
- Re-score, cal4 scorer (cal3 raw | cal4 raw | cal4 fixed): Alpina leche entera x6 12 Malo | Sin datos | 70 Bueno; Quaker avena 24 Malo | Sin datos | Sin datos
  (sodium 13,000 mg unrecoverable); Coca-Cola 600 ml 49 Regular | 22 Malo | 22 Malo; Yogurt griego natural Alpina 74 | 74 | 74 (now 77 kcal);
  Yox fresa 20 | 22 | 22 (81 kcal); Te TAEQ carambola 24 Malo | 49 | 49 (0 kcal); Doritos pizza 175 g unchanged; Colanta entera Sin datos (no sugars);
  Arequipe Alpina 24 unchanged. cal4 already guarded most of these in the scorer; the repair makes the stored data itself right.
- Pushed to Rodantmat/Alphadog. No secrets in logs.

## 2026-12-21 02:30 UTC - Colombian OFF-family dump completeness (workflow cpdb-off-colombia, ext/off_colombia_sync.py)
- Streamed the four live dumps (OFF 4,975,975 rows scanned, OBF 84,122, OPF 52,166, OPFF 16,446) keeping en:colombia OR barcode 770: OFF 15,654 (10,206 tagged + 5,448 by 770 prefix), OBF 829, OPF 162, OPFF 27 = 16,672 records; 16,128 unique valid GTINs (544 invalid/internal codes stay as listings only).
- Before: 16,098 of 16,128 already in cpdb.products; 30 missing (all OFF; 8-digit codes) + 5 listings missing. Loaded via the existing loader (load.py upsert, no duplicates). After: 16,128/16,128 in products, 0 missing listings, 0 duplicate eans, 0 duplicate off-family listings.
- Ingredients: no product had empty ingredients while the dump had them (0 filled). Nutrition: 57 products filled (extra pass also uses opf/opff and replaces empty per_100). Totals products 166,645 -> 166,675; ingredients 17,744 -> 17,760; nutrition 10,488 -> 10,545. cpdb schema 2,841 MB (< 5 GB).
- Caveat: the 30 new rows are Jumbo/Metro-style 8-digit internal codes that pass the GTIN-8 checksum (KOLLER, TAEQ...), no ingredients/images in OFF. Workflow note: own concurrency group (a queued run in cpdb-load-v2 blocked the first dispatch for 40 min).
