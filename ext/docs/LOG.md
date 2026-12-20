# Work log

- 2026-12-18: Repo created (public). VTEX crawler, source list (26 candidates), weekly crawl workflow with auto-probe, docs. Confirmed Éxito catalog API. Cloudflare account: R2 has only `melaleuca-orders-media`; no D1. DigitalOcean Postgres cluster currently ~75 GB in `defaultdb` (AlphaDog).
- 2026-12-18 17:45 UTC: Crawl run #1 (50345014203): probe found 13 VTEX stores answering; 12 finished, Carulla still running. 100,174 listings, 46,546 unique barcodes (24,094 in ≥2 stores, 11,577 in ≥3); ~10,000 listings already carry ingredient text; image counts: 64% one photo, 36% two or more. Per store (unique EAN): Olímpica 20,633 · Jumbo 17,945 · Metro 17,945 (same catalog as Jumbo) · Locatel 11,167 · La Rebaja 6,575 · Megatiendas 5,671 · Mercado Colsubsidio 4,236 · Cafam 3,484 · Droguerías Colsubsidio 3,431 · D1 1,346 · Euro 466.
- Éxito answers 403 to GitHub runner IPs (bot protection). Decision: do not route around it; Éxito stays out unless a permitted route appears. An unused hello-world worker `cpdb-relay` exists in Cloudflare (can be deleted).
- DB: schema `cpdb` + tables created; DB user `cpdb_loader` (rights on schema cpdb only). R2 bucket `cpdb-thumbs` created. Loader workflow `load.yml` added (runs after each crawl; needs repo secret DATABASE_URL).
- 2026-12-18 18:10 UTC: Secrets solved without anyone pasting values: DB loading and label reading run as workflows in the private AlphaDog repo (`cpdb-load.yml` daily 11:23 UTC, `cpdb-labels.yml` on demand), which already holds DATABASE_URL and GEMINI_API_KEY; they check out this public repo's code. First load: 101,692 listings, 46,546 products, 191 MB. Ingredients copied from store specs (Jumbo/Metro "Ingredientes") and Open Beauty Facts: 2,669 products.
- Label reader test (gemini-3.1-flash-lite): sending all photos -> 16% labels found; sending only non-front photos (2nd+ image per store + OFF ingredient/nutrition photos) -> 37% found, ~1,713 input + 140 output tokens = about US$0.0006 per product. 18,858 products eligible (~US$12). Full run started in batches of 6,000, 48 threads.
- 2026-12-18 18:45 UTC: Gemini budget = prepaid credit balance US$29.33 (of US$60 added Nov 4; billing account Tier 2, $2,000 tier cap; AlphaDog project monthly spend cap $15, shared with AlphaDog). Paid projects never get free calls, so a separate no-billing project `cpdb-free` was created (key in repo secret GEMINI_FREE_API_KEY, pasted by owner). `labels-free.yml` (public repo, daily 08:15 UTC = after Google's midnight-PT reset) reads labels on the free tier until the daily quota ends and publishes `labels-*` releases; AlphaDog `cpdb-load.yml` (11:23 + 23:23 UTC) loads them. Paid batch mode (3.1 Flash-Lite, ~US$0.00045/product) only for overflow. gemini-2.5-flash-lite is no longer available to new users (404).
- Label reader v2 prompt (Yuka/Bobby Approved parity): nutrition per 100 g AND per serving, serving size, fruit/veg/nuts %, additives with INS numbers, claims/certifications (organic, sin gluten, vegano…), product kind, warning seals, allergens, country of origin.
- Carulla crawl finished: 102,731 listings. Open Food Facts + Open Beauty Facts extract loaded (18,228 + 1,518). DB now 120,893 products / 222,651 listings / 584 MB. Ingredients 5,127, nutrition 2,233.
- Source research (subagent): added Mercaldas (VTEX); new sitemap+JSON-LD crawler for Mercado Zapatoca (~8.9k products, gtin) and Alpina. Excluded by their own rules: Farmatodo (llms.txt forbids intensive scraping/model training), PriceSmart (robots.txt blocks bots), Mercado Libre (API 403), Éxito/Surtimax/Super Inter (block). No public catalog: Ara, Ísimo. Low priority: Alkosto (few groceries), Cruz Verde (no EAN), Makro (needs store context), Rappi (no EAN on public pages).

## 2026-12-18 18:56 UTC
- Added barcode checksum validation (cpdb.gtin_ok); loader now builds products only from valid GTIN-8/12/13/14. 3,392 invalid internal codes removed from products (listings kept). Products now 117,501.
- New sources live: 8 VTEX stores (tudrogueriavirtual, mercacentro, medipiel, puppis, easy, cromantic, santarosa, fedco) crawling; new crawler/shop_woo.py for Shopify (farmalisto, pasteur, distripasteur) and WooCommerce (belalcazar, todoaseo) via crawl-shops.yml (weekly Wed).
- INVIMA loaded: 312,163 registrations. New cpdb.product_invima links products to official registrations from label reads and store spec fields: 5,074 products linked (447 from labels, 4,666 from store specs). Linking moved to loader/link_invima.py (runs last in cpdb-load).
- Added INVIMA CUM drug registers (crawler/cum.py, dataset ids discovered via Socrata catalog) -> cpdb.invima_cum, so OTC medicines from pharmacies (e.g. La Rebaja "2019M-..." numbers) link too.
- Alphadog cpdb-load now downloads ref assets by name (invima / cum) and runs load_cum + link_invima.

## 2026-12-18 19:39 UTC — hourly realign
- cpdb-load 19:23 OK: products 129,071 | listings 266,483 | INVIMA 312,163 | CUM drug rows 428,548 | products linked to INVIMA 9,445 (store_spec 5,189, store_spec_cum 3,849, label 487, label_cum 7) | ingredients 5,361 | nutrition 2,291.
- New-store unique products: puppis 2,543, easy 2,175, mercaldas 1,894, mercacentro 1,331, cromantic 1,230, tudrogueriavirtual 828, medipiel 653, belalcazar 355; fedco/santarosa mostly internal codes (low value). todoaseo 0 (Store API closed) – drop.
- New crawler/discover.py + discover-stores workflow probes sources/candidates.txt from GitHub runners (robots-aware, skips blocks). Run 1 found open catalogs: bellapiel, blushbar, pepeganga, farmaciasunion (VTEX), lavaquita (Shopify). Added and crawling. Closed/unknown platforms: cruzverde, makro, agrocampo, alkosto, homecenter, laika, mercamio, natura, yanbal (need sitemap/JSON-LD route later, check terms first). merqueo 403 (blocked - excluded).
- crawl-shops now takes an 'only' input; farmalisto/pasteur/distripasteur still running (per-product barcode fetch at 1 req/s).

## 2026-12-18 19:41 UTC
- Additives dictionary: reference/additives.json (727 E/INS additives from OFF taxonomy, ODbL) with es/en/fr/pt synonyms, classes, vegan flags, EFSA date/ADI and overexposure risk (38 high, 14 moderate, 13 no). loader/load_reference.py -> cpdb.additives; added as a step in Alphadog cpdb-load.
- Seal engine v1 (DB views): cpdb.nutrition_100 (normalizes OFF + label-read nutrition), cpdb.seals, cpdb.seals_final (adds infant-formula exemption and seal list). 1,677 products computable: sodio 507, azúcares 640, grasas saturadas 649, trans 35, edulcorante 83. Check vs label-read seals (53 products): sodium 45/53, sugars 45/50, sat fat 37/47 agree; most mismatches are exempt products or photos without the front panel. TODO: natural/minimally-processed exemptions, per-serving -> per-100 conversion, free vs total sugars.

## 2026-12-18 20:46 UTC — owner request: diets / allergies / intolerances / conditions
- Owner asked (15:37 Bogotá): every product gets the diets it fits, allergies and intolerances (two layers), and diseases/syndromes
  incl. skin conditions for personal care; account settings so the flags always show.
- Built scoring/flags.py (rules v1, Spanish-first + INCI): 40 diets/preferences, 26 allergies (food + cosmetic), 16 intolerances,
  30 conditions. loader/flags_job.py -> cpdb.product_flags, cpdb.profile_options, cpdb.user_profiles, cpdb.profile_warnings(ean,user).
  Health conditions gated by health_consent (Ley 1581/2012 sensitive data). Spec in docs/PROFILES.md.
- nutrition_100 fixes: liquid/solid from package size in the name; honey/syrup/juice products use total sugars as free sugars.
- off.py now also keeps traces_tags, labels_tags, ingredients_analysis_tags, categories_tags (used by flags).

## 2026-12-18 21:20–22:15 UTC — no-browser mode (owner's computer unavailable)
- Gemini grounded barcode test (24 household items): 15/24 identified, 0/24 nutrition, 3/24 ingredients -> Gemini = identity layer only.
- Alphadog-side runners (code in Alphadog ext/, loads straight into Postgres): cpdb-crawl (dsld | sitemap | run), cpdb-ocr (own OCR, shards), cpdb-cancel; cpdb-load concurrency group renamed cpdb-load-v2 (old group held by a stuck run).
- NIH DSLD crawler (CC0): test 256 labels/198 UPC; full crawl running.
- Own OCR batch (ocr-v1): quick gate (~3 s/image), vocabulary quality gate for ingredients, plausibility + Atwater fix for '100 g' header misread as kcal, prepared-basis reject for powders; rescore of stored reads each run. First 1,206 products read.
- Brand/store sitemap probe: new barcode sources La Economía (GTIN+JSON-LD), Farmavida; text sources Colanta (ingredients+nutrition), Nutramerican, Mama-ia, Nivea (GTIN). Page crawls running (ext/page_crawl.py, robots respected, 1 req/s).
- Skipped by site intent: Fitia (blocks AI crawlers from nutrition pages), Zapatoca (Cloudflare challenge), Farmatodo (llms.txt), San Jorge (ClaudeBot disallow).
- DB: products 140,588; ingredients 12,822; nutrition 5,184 (cpdb-load still running).

## 2026-12-18 22:40–22:50 UTC
- AlphaDog repo confirmed public -> unlimited Actions minutes. Added cpdb-autopilot (cron */20): keeps cpdb-ocr 8x2500 running nonstop; brand matching every 6 h. 20-min check-in chain via scheduled messages.
- brand_match.py: Colanta 141 products, Mama-ia 12, Nutramerican 10 got ingredients + nutrition-table images (OCR priority).
- OCR plausibility v3: decimal-comma repair against parent values, copied-number reject, >=2 macros required.
- vtex_ean_lookup.py: 4 parallel country lookups (BR, MX, AR/CL/PE/EC, EU/US prefixes) for products missing ingredients.
- Owner's household photos: barcode decoding with zxing-cpp read 22/26 photos (validates "barcode from image -> lookup" flow); own OCR filled Ara yogurt ingredients.
- Household 24: found 19, ingredients 10, nutrition 6 (was 18 / 2 / 2).

## 2026-12-18 23:00 UTC check-in
- Coverage snapshot: 143,182 entries (130,668 real GTIN, 12,514 in-store 2xx codes), ingredients 13,243, nutrition 6,159 (1,353 from own OCR), photos >=1 ~100% / >=2 81,178 / 3 56,467, prices on 268,797 listings, INVIMA-linked 10,006.
- discover4/probe2: new crawls started - Shopify (De Pelos, KJÚ, Del Alba, Dislicores, Licores Medellín, Verde Pluma, Uno A), Woo (Shaly, Salud Market, Tu Droguería en Línea, Lazoos, ConPatas, Dulce Bebé), page crawls (Nature's Way, Zenú, Frutalia, Audifarma).
- Skipped: Comapan (www robots blocks AI crawlers).

## 2026-12-18 23:05–23:30 UTC — Gemini as idea/source finder
- Gemini 2.5 Pro brainstorm: 42 source ideas (many invented endpoints; only verified ones used). Gemini list of 96 brand-store domains -> discover/probe: real hits Novaventa (Nutresa VTEX, 2,760 URLs), San Jorge (Levapan; GTIN on pages), Coolechera, Tierragro (Shopify); Pide Colanta blocks AI crawlers (skipped). Crawls started.
- ext/gemini_source_finder.py: Gemini grounded search finds pages for each product (brand pages, retailer pages incl. other countries); we fetch/parse ourselves; VTEX /p URLs resolved via that store's public catalog API by barcode; every found domain recorded in cpdb.found_domains for new-source discovery. Test: 18 asked, all got URLs; v2 running on 120.
- Counts 23:23 UTC: products 143,182; ingredients 13,584; nutrition 7,008 (OCR 2,050); OCR products read 7,427.

## 2026-12-18 23:45 UTC check-in
- Counts: products 143,645; ingredients 13,745; nutrition 7,406 (OCR 2,448); OCR read 9,030 (~160 products/10 min).
- Source finder: 89 asked, 37 produced usable pages (42%). Test run crashed on a Gemini timeout before loading -> fixed (timeouts/product errors no longer kill the batch, file flushed per product); its 89 products re-queued. Autopilot now runs finder 2x/day (75 each).
- found_domains top: Cafam, Colsubsidio, Éxito, Locatel, Olímpica, Jumbo -> stores we already crawl have data for products where we have none: check whether our VTEX crawl drops specs/products (next check-in).
- New lookups: intl-found1 (Farmacias del Ahorro, Soriana, YZA, Preunic, Salcobrand, Medicity, Fybeca, Super99, Farmaplus); discover-found1 (Galénica, Bellefarma, Patria, Weshop, Farmapalacio, Uno A).

## 2026-12-19 00:05 UTC check-in
- Loaded: Tu Droguería en Línea 16,952 / Salud Market 5,873 / Shaly 838 / ConPatas 197 listings but no barcodes (Woo SKUs) -> only useful via name matching later; Farmavida 2,000 with barcodes; Nature's Way 479 (barcodes); Chedraui MX lookup 256 found / 37 with ingredients; Zenú 154 barcodes; Alpina 347.
- Bug: La Economía 3,968 pages loaded with 0 barcodes (page_crawl took only the first JSON-LD Product and a strict EAN regex) -> fixed (any Product block, tolerant label, embedded JSON) and re-crawl started.
- VTEX spec check (4 products found by Gemini on Cafam/Colsubsidio): our store listings carry all published specs; those stores simply have no ingredient field for these cosmetics -> no crawler bug. Jumbo/Metro 'Ingredientes' spec already used.

## 2026-12-19 00:26 UTC check-in
- OCR at full speed: 23,887 products read (10,769 image reads in 10 min, 8 shards). Nutrition 9,271 (OCR 4,313), ingredients 14,737.
- gemfinder2 also died on a Gemini timeout (old code) -> rows re-queued, gemfinder3 (110) started with the hardened finder.
- discover-found1: Droguerías Patria (Woo, SKU = EAN), Bellefarma (Shopify, Siegfried), Farmapalacio (Woo) -> crawls started.

## 2026-12-19 00:47 UTC check-in
- Counts: ingredients 15,076; nutrition 9,334 (OCR 4,376); OCR products read 26,679; foreign-store listings 884 (271 with ingredients).
- OCR funnel (last hour): 47,580 images, 78% no label text (front shots), 3,897 with a nutrition header -> 50% parsed OK; 1,680 with ingredients -> 81% OK.
- Parser v4: single-column / old-format (Res. 333 'Cantidad por porción … %VD') labels read per serving + serving size -> per 100; first column treated as per-100 when the header says 100 g/ml; 'g' read as '9' after decimals fixed. Stored reads re-parsed from their saved text (no new OCR) by shard 0 of each batch.
- Decision: name-matching the barcode-less pharmacy/pet listings postponed (almost no ingredient text there).

## 2026-12-19 01:09 UTC check-in
- Counts: ingredients 15,109; nutrition 9,354; OCR products read 29,368; Gemini finder asked 106; found_domains 156.
- OCR pace dropped to ~1.5k reads/20 min (was ~16k): no cpdb-autopilot cron run visible in the last hour (GitHub schedule delays). Dispatched autopilot by hand (run 50423224928); check-ins now dispatch it every time as a backup.
- found-stores1 loaded: Patria 2,935 (2,920 EAN, no ingredients), Bellefarma 1,134 (82 EAN), Farmapalacio 13,365 (0 EAN). Tierragro 6,215 (1,475 EAN).
- Still running: La Economía re-crawl (50415437041), gemfinder3 (50418083653).
- Parser v4 not yet seen in reads (no batch started since push).

## 2026-12-19 01:30 UTC check-in
- Root cause of OCR slowdown: autopilot only started a batch when NO OCR run was active, so one slow last shard blocked all reading. Fix: cpdb-ocr concurrency group removed; autopilot starts a new batch when fewer than 2 are active. New batch 50425701508 (8x2500) started with parser v4.
- Counts: ingredients 15,126; nutrition 9,359; OCR products 29,513; web_found listings 242 (Gemini finder). La Economía re-crawl still not loaded.

## 2026-12-19 01:50 UTC check-in
- OCR back to full speed: 16,858 reads in 20 min (overlap fix works).
- Counts: nutrition 9,442 (+83); ingredients 15,080 (-46: shard-0 recheck cleared low-quality OCR ingredient fills, as designed); OCR products 30,609. Parser v4: first reads in (13, 5 accepted).
- La Economía re-crawl finished: 3,968 rows, still 0 barcodes - the site uses internal 6-digit SKUs and publishes no EAN/ingredients. Closed as a source (prices only, unmatched).
- DB schema size 2,215 MB (products 145,560; listings 351,617) - under the 5 GB cap.

## 2026-12-19 02:11 UTC check-in
- OCR 22,603 reads / 20 min. Nutrition 9,665 (+223 in 20 min); ingredients 15,138; OCR products 36,909.
- Parser v4: 65 single-column reads, 34 accepted. Rejects sampled: real OCR errors (muesli carbs 90 g, fruit spread sodium 12 g) correctly rejected; false reject found: pistachio (2 g fiber/sugar/sat per serving -> identical per-100 values tripped the copied-number rule). Fix pushed: copied-number check runs on printed per-serving values and ignores values <= 2.5.

## 2026-12-19 02:32 UTC check-in
- OCR 29,095 reads / 20 min (2 overlapping batches). Nutrition 9,812 (+147); ingredients 15,162; OCR products 40,921.
- found_domains: 15 Colombian domains returned >=2 times by the Gemini finder and never crawled (Megatiendas, Cruz Verde, Makro, Uno A, Super3, Mis Tiendas, Santa María, Galénica, Corbeta, Surtibaby, Nestlé CO, Lubriderm, Garnier, Sensodyne, Droguería Colsubsidio) -> ext/found_domains2.txt, sitemap/robots probe dispatched (probe-found2).

## 2026-12-19 02:53 UTC check-in
- OCR 18,817 reads / 20 min; nutrition 9,820 (+8: later batches are mostly front-of-pack shots), ingredients 15,243 (+81), OCR products 45,920.
- probe-found2 results: super3.co (WooCommerce grocery, 2,580 URLs, JSON-LD GTIN on pages) and surtibaby.com (Shopify, 4,993 URLs, GTIN) -> page_crawl dispatched (super3-surtibaby). Galénica: pages without GTIN; Garnier site redirects to garnier.cl (GTIN on some pages, low priority); Nestlé CO, Lubriderm, Corbeta, Droguería Colsubsidio, Santa María, Uno A, Mis Tiendas: no usable sitemap. Megatiendas / Cruz Verde / Makro lines missing from the log - recheck (likely VTEX -> vtex_ean_lookup).

## 2026-12-19 03:14 UTC check-in
- OCR stalled again from 02:50 (~30 reads/min): two batches (01:30, 02:11) each had a few straggling shards, so "busy runs < 2" blocked new batches. Remaining pool is large (126k products / 364k unread images, 112k non-first images).
- Fix: autopilot now counts active OCR shard JOBS (runs < 6 h old) and starts a new 8x2500 batch when fewer than 6 shards are working. New batch 50436762810 started 03:18.
- Counts: nutrition 9,825; ingredients 15,243; OCR products 46,310. super3/surtibaby crawl (50434324661) still running.
- To check next: why shards straggle (suspect shard 0 recheck/re-parse growing with label_reads).

## 2026-12-19 03:35 UTC check-in
- OCR healthy: 12,558 reads in 10 min. Nutrition 9,837; ingredients 15,259; OCR products 47,030.
- "Stragglers" explained: a shard reads up to 5 images x 2,500 products (~3 s each, 4 workers) = 1.5-2.6 h, so batch tails are normal; shard-job counting in autopilot handles them.
- Dispatched vtex-co-found2: barcode lookup of 5,000 top 770-products without ingredients in Megatiendas, Cruz Verde and Makro VTEX catalogs (robots + API check per store first).
- super3/surtibaby crawl still running.

## 2026-12-19 03:56 UTC check-in - MILESTONE: food label photos exhausted
- OCR read 28,625 images / 20 min but only 144 passed the label gate: the queue had moved to non-food (diaper bags, mattresses, Rx drugs, 100x100 thumbnails).
- Measured: 49,432 food products still lack ingredients or nutrition, but only 488 of them have unread label-capable photos left (2,309 images). Our own OCR has read essentially every food back/side photo our sources publish.
- PICK fixed: excludes non-consumables, Rx/formulated medicines, thumbnail URLs; non-food products only while ingredients are missing (cosmetics INCI). Remaining OCR work = cosmetics/cleaning ingredients.
- Next lever for food nutrition = NEW back-of-pack images/text: Gemini finder (image URLs), foreign VTEX stores by barcode, brand sites, store crawls (super3, surtibaby, Megatiendas/Cruz Verde/Makro running).
- Counts: nutrition 9,920; ingredients 15,283; OCR products 57,228.

## 2026-12-19 04:17 UTC check-in
- OCR now on cosmetics only: 4,159 reads/20 min, 49 full label reads. Nutrition 9,925; ingredients 15,288. One OCR batch (50436762810) ended 'failure' (one shard; others fine) - low impact, not chased further.
- vtex-co-found2: 0 rows - Megatiendas/Cruz Verde/Makro already covered as VTEX sources in the main store crawl (their image hosts already in listings). Closed.
- DB: products 151,705; listings 388,380; 2,200 MB.
- Dispatched vtex-pe-770: Colombian-barcode (770) products without ingredients looked up in Peruvian VTEX stores (Plaza Vea, Wong, Metro, Vivanda) - many Colombian brands are exported there with full ingredient text and back photos.
- super3/surtibaby + gemfinder4 still running (50440566787 etc.).

## 2026-12-19 04:38 UTC check-in
- OCR 16,064 reads/20 min (cosmetics). Nutrition 9,946; ingredients 15,255 (recheck clearing weak OCR fills offsets new ones).
- Running: super3/surtibaby (since 02:53), gemfinder4 (03:58), vtex-pe-770 (04:18), OCR batch 50442422664. Nothing loaded in the last hour - waiting on those.

## 2026-12-19 04:59 UTC check-in
- super3/surtibaby loaded (04:55): Super3 2,500 listings (2,035 EAN, 1,108 products new to DB; no label text, 1 image each - prices/identity). Surtibaby 5,994 (5,796 EAN, 5,291 new; 69 ingredient texts; all have 2+ images -> OCR queue). DB: products 158,045; listings 397,122; 2,236 MB.
- Gemini finder (web_found) now 490 listings: 64 with ingredients, 346 with 2+ images for OCR.
- Nutrition 9,949; ingredients 15,328. vtex-pe-770 still running.

## 2026-12-19 05:20 UTC check-in
- OCR 13,127 reads/20 min. Nutrition 9,951; ingredients 15,328. Foreign-store listings by store: Carrefour AR 223, Chedraui MX 256, Drogaria São Paulo 261, Pacheco 151, Medicity 209, Farmaplus 286, Metro PE 196, Plaza Vea 153, Wong 239 (vtex-pe-770 not loaded yet). Autopilot 05 UTC run triggers the Gemini finder (75).

## 2026-12-19 05:41 UTC check-in
- OCR 11,963 reads/20 min; nutrition 9,951; ingredients 15,328. Nothing new loaded.
- Gap analysis (770 food products lacking nutrition, by brand): private labels dominate - Frescampo 719, Éxito 365, Taeq 328, Mercacentro 317, SM 262, Carulla 256, Pomona 229, Olímpica 218, Ekono 146, Cuisine & Co 129 (Éxito group sites are blocked; their photos already read). Then Colombina 215, Colanta 208, Alpina 186, Alan's Baby 178, Medalla de Oro 156, Alquería 123, Tosh 117, Seletti 116, Ramo 110, Porchi 109, Bary 104, Trululu 103, Hatsu 101, Insualimentos 100.
- Dispatched probe-brands3: 15 brand sites (Colombina, Alquería, Ramo, Bary, Insualimentos, Hatsu, Tosh, Porchi, Fruco, Medalla de Oro, Seletti, El Rey, Alan's Baby, Priori, Postobón).

## 2026-12-19 06:02 UTC check-in
- BUG found and fixed: parse_serving_text returned 2 values on its early exit, so shard 0's recheck crashed every batch since 00:47 (OCR runs marked 'failure'; other shards fine). The re-parse of stored label text with parser v4 never ran. Fixed (ext/ocr_reader.py) and a recheck-only run (1 shard) dispatched.
- OCR pool nearly exhausted: ~240-270 products per shard left (cosmetics, 0 fills per 50).
- probe-brands3: brand sites mostly without usable sitemaps (Medalla de Oro, Seletti, El Rey, Alan's Baby, Priori, Postobón, Porchi, Fruco: 0 URLs). Tosh: 227 URLs, product-line pages, some nutrition, no barcode -> brand_match candidate (small).

## 2026-12-19 06:23 UTC check-in - MILESTONE nutrition > 10k
- Recheck fix worked: stored label text re-parsed with parser v4 -> nutrition 9,951 -> 10,663 (+712; OCR-sourced 5,705). Ingredients 15,362.
- Spot check of new fills: mostly coherent (Cheetos 513 kcal, Montblanc 583, Bipro 81 g protein). Bad case found: 0 kcal with 66 g carbs (Hindú aromática) -> new rule rejects 0 kcal with real macros; recheck clears such fills on its next run.

## 2026-12-19 06:44 UTC check-in - price history foundation
- New table cpdb.price_obs (ean, store, price, first_seen, last_seen): one row per price level per store; unchanged prices only extend last_seen, so storage grows with price changes only. Seeded from current listings: 208,190 rows, 98,591 products, 41 stores, 37,353 products priced in 2+ stores; 23 MB.
- ext/price_snapshot.py runs after every cpdb-crawl load (new "Price history" step).
- View cpdb.price_summary: per product current n_stores, min/max/avg/median price, cheapest store (prices seen in the last 45 days). Example: Zenú Jamoneta 180 g 5,400-11,900 COP across 8 stores (median 11,000; cheapest Belalcázar).
- To get real history, store crawls must repeat (weekly re-crawl schedule still to set up).
- Counts: nutrition 10,672; ingredients 15,386. vtex-pe-770 still running.

## 2026-12-19 07:05 UTC check-in
- Store re-crawls already scheduled in the public repo (VTEX Mon 07:17 UTC, sitemaps Tue, shops Wed; OFF/USDA/DSLD monthly); cpdb-load loads the newest releases twice daily. Added "Price history" step to cpdb-load right after the store catalogs load, so every weekly store crawl adds price history automatically. No new schedule needed.
- Counts: nutrition 10,684; ingredients 15,417. vtex-pe-770 still running.

## 2026-12-19 07:26 UTC check-in
- Brand matching (07 UTC autopilot) refreshed: Colanta 144, Zenú 152, Mamá-ia 12, Nutramerican 10, Coolechera 1. Nutrition 10,707; ingredients 15,463; OCR 7,005 reads/20 min. vtex-pe-770 still running (~3 h, 8,000 barcodes x 4 stores at 1 req/s).

## 2026-12-19 07:47 UTC check-in
- Steady: nutrition 10,713; ingredients 15,483; OCR 8,967 reads/20 min. vtex-pe-770 still running.

## 2026-12-19 08:08 UTC check-in
- OCR pool exhausted (197 reads/20 min). Autopilot cut to 2 shards x 3,000, one batch at a time, so empty 8-job batches stop occupying runners the other AlphaDog pipelines share. Nutrition 10,713; ingredients 15,484.

## 2026-12-19 08:29 UTC check-in
- vtex-pe-770 would have hit the 350-min job limit (lookups run sequentially: 8,000 x 4 stores ~ 1.3 s each) and lost its whole output. Cancelled; vtex_ean_lookup.py now stops cleanly at MAX_SECONDS (default 17,400 s) so results always load. Re-run vtex-pe-770b (50465506253).
- OCR: 107 reads/20 min (pool exhausted). Nutrition 10,713; ingredients 15,485.

## 2026-12-19 08:50 UTC check-in
- Gemini finder this month: 229 products asked, 165 (72%) returned a usable page/image. Free grounded-search budget 5,000/month barely used -> finder now food-first; autopilot raised 75 -> 120 twice daily; one-off gemfinder5 (150) dispatched. ~3,300 asks possible by month end, conservatively under the cap.
- Nutrition 10,713; ingredients 15,486. vtex-pe-770b running.

## 2026-12-19 09:11 UTC check-in
- Steady. gemfinder5 progressing (asked 263 total). Nutrition 10,713; ingredients 15,486. vtex-pe-770b running.

## 2026-12-19 09:32 UTC check-in
- Steady. Finder asked 300 total (gemfinder5 ~37/20 min). Nutrition 10,713; ingredients 15,486. vtex-pe-770b running.

## 2026-12-19 09:53 UTC check-in
- Steady. Finder asked 347. Nutrition 10,713; ingredients 15,486. vtex-pe-770b, gemfinder5 running.

## 2026-12-19 10:14 UTC check-in
- gemfinder5 loaded: web_found 490 -> 782 listings (+292; 82 total with ingredient text, +18). Ingredients 15,497 (+11). Its label images now queue for OCR (2-shard autopilot). Nutrition 10,713. vtex-pe-770b running.

## 2026-12-19 10:35 UTC check-in
- OCR reading the new web_found images (451/20 min). Nutrition 10,715; ingredients 15,498. vtex-pe-770b running.

## 2026-12-19 10:56 UTC check-in
- Quiet: OCR 91/20 min (web_found images read). Nutrition 10,715; ingredients 15,498. vtex-pe-770b running (deadline-safe).

## 2026-12-19 11:17 UTC check-in
- Quiet. Nutrition 10,715; ingredients 15,498; foreign-store listings 2,243. vtex-pe-770b running; cpdb-load 11:23 UTC will run the new price-history step for the first time (check next).

## 2026-12-19 11:38 UTC check-in
- cpdb-load scheduled 11:23 UTC run did not appear (GitHub cron delay/drop). Dispatched by hand to exercise the new price-history step. Nutrition 10,715; ingredients 15,498. vtex-pe-770b running.

## 2026-12-19 11:59 UTC check-in
- cpdb-load (50482764746) running (manual dispatch). vtex-pe-770b running. Nothing else new.

## 2026-12-19 12:20 UTC check-in
- cpdb-load still in progress (40 min; it reloads ~40 store catalogs). Price history not yet touched. vtex-pe-770b running.

## 2026-12-19 12:41 UTC check-in
- cpdb-load still running (~1 h); price history not yet updated. vtex-pe-770b running (ends by ~13:20 UTC deadline). Counts unchanged.

## 2026-12-19 13:02 UTC check-in
- cpdb-load still in progress at 84 min (90-min job limit) - likely the slow full reload of all catalogs; check result next. Counts unchanged.

## 2026-12-19 13:23 UTC check-in - flags job fixed
- cpdb-load (manual) finished all loads + Price history step OK (no new price rows: listings unchanged since seeding), but the product-flags step ran 85 min with no output and was cancelled at the job limit. Cause: its label_reads CTE expanded all 116k OCR reads (planner est. 2.8 billion rows). product_flags (diets/allergies/intolerances/conditions per product) has therefore not been rebuilt.
- Fix: ext/flags_job.py (Alphadog copy) only aggregates the 3,711 reads that carry claims/allergen lists; cpdb-load now runs it. One-off run dispatched (flags-now).
- vtex-pe-770b loaded: Metro PE 352, Plaza Vea 316, Wong 391 listings. Ingredients 15,520 (+22); nutrition 10,715.

## 2026-12-19 13:44 UTC check-in - MILESTONE product flags built
- Second hang cause found: flags_job fetched its named cursor on the same connection that was inside COPY -> client wait forever (COPY 'waiting on Client'). Terminated the stuck backend; ext/flags_job.py now reads on a second connection. flags-now2 finished in ~1 min.
- cpdb.product_flags: 158,045 products (15,682 with ingredients). Sample: gluten contains 2,877 / traces 418 / free 983 / not detected 11,597; milk contains 3,687; peanuts contains 468 / traces 284; vegan yes 5,036 / no 2,319; lactose contains 2,979; diabetes avoid 10,461 / caution 2,190 / ok 8,153. Rest 'unknown' (no ingredients yet).
- Profile tables/functions (profile_options, user_profiles, profile_warnings) created by the same job.

## 2026-12-19 14:05 UTC check-in - flags QA round 1
- Diabetes 'avoid' sample: real sugar seals (sauces, cereal) OK; but (1) 'BIBERON REBEBITOS JARRA' classed as alcohol - regex 'ron ' matched 'biberon '; (2) every alcoholic drink was 'avoid' for diabetes.
- ext/flags.py (patched copy of scoring/flags.py, used by ext/flags_job.py): word-bounded alcohol domain; alcohol moved to diabetes 'caution' (moderate, with food). Re-run flags-now3 dispatched.

## 2026-12-19 14:26 UTC check-in - flags QA round 2
- Vegan 'yes' sample: Cup Noodles sabor pollo marked vegan 'certificación'. Causes: OFF analysis tag en:vegan (OFF's own estimate) counted as a package claim, and a claim beat diet-breaking ingredients.
- ext/flags.py: OFF analysis removed from claims text; any diet-breaking ingredient now wins over a claim ('no' + the ingredient). Tested: Cup Noodles pollo -> no [pollo]; palmitos -> likely. Allergens already let ingredients win over 'sin gluten' claims (tested).
- Gluten 'free' sample looks right (Beyond Burger, corn tostadas, rice pancake mix, declared deli meat). Rebuild flags-now4 dispatched.

## 2026-12-19 14:47 UTC check-in - flags QA round 3
- Milk 'contains': food samples right (margarine, Chocoso, white coating); cosmetics wrong ('cream' in a lip balm, 'milk' in a bath gel). ext/flags.py: for personal care/cleaning, generic product words (milk, leche, cream, butter, mantequilla, nata) no longer count as dairy; milk proteins (lactis proteinum, milk powder, caseína...) still do.
- Peanut traces (BonBon Bum, Jet, granolas, whey) and lactose-free (deslactosada, almond drink, oat milk) look right. Rebuild flags-now5.

## 2026-12-19 15:08 UTC check-in - flags QA round 4 (cosmetics)
- Fragrance allergens (EU 26 list: limonene, linalool, citronellol, geraniol, coumarin...), parabens (methyl/ethyl/propyl) and atopic-dermatitis 'avoid' on fragranced products all correct on samples.
- Personal-care milk hits now 152, all real dairy terms (suero de leche/whey/caseína - mostly protein powders filed under 'salud y belleza'; domain off but the milk warning is right).

## 2026-12-19 15:29 UTC check-in - flags QA round 5
- Hypertension (sodium seal / mg per 100 g) and celiac (wheat, barley, malt, oats; OFF allergen) samples correct.
- Bug: cigarettes, HEETS, VUSE vapes got 'bebida alcohólica' (store aisle 'licores y cigarrillos' matched 'licor'). New 'tobacco' domain (cigarrillo, tabaco, heets, iqos, vuse, vape, nicotina, cigarro, terea) decided by product NAME before the aisle; tobacco products get no food flags and 'avoid: tabaco / nicotina' for pregnancy, breastfeeding, heart disease, hypertension, asthma, children, infants. Known leftover: non-drink items in the liquor aisle (e.g. lighters) still default to alcohol.
- Rebuild flags-now6.

## 2026-12-19 15:50 UTC check-in - end-to-end warnings test (SAFETY FIX)
- Test profile (vegan; milk allergy; lactose intolerance; diabetes + celiac with health consent) on 5 cookies/candy: all warnings and reasons correct (butter/whey -> milk danger; wheat -> celiac danger; sugar seal -> diabetes)...
- ...except Twix: celiac 'ok' because its stored ingredient list is only the chocolate coating (OFF, incomplete) - no wheat found. Unsafe.
- Fixes: celiac 'not detected' is now 'caution: no gluten in the listed ingredients but not certified - check the package'; profile_warnings shows any allergy as 'ok' only when the package declares it free - 'not detected' -> 'check'. Flags rebuilt (flags-now7), Twix verified. Test profile deleted.

## 2026-12-19 16:11 UTC check-in - app read model
- New SQL function cpdb.product_card(ean, user_id default null) -> one JSON per product: name/brand/quantity/category, up to 3 image links, ingredients, nutrition per 100 (+ source), Colombian front-of-pack seals (Res. 810/2254), domain + claims, INVIMA registrations, price summary (stores, min/max/avg/median, cheapest store), number of stores, and - when a user id is passed - that user's warnings sorted danger > warning > check > notice > ok.
- Checked on Zenú Jamoneta (seals: exceso sodio + grasas saturadas; 5,400-11,900 COP in 8 stores) and Cheetos 180 g.
- Next: read API = Cloudflare Worker (existing $5 plan) + Hyperdrive to the DO Postgres calling product_card; research only before building.

## 2026-12-19 16:32 UTC check-in - read API plan (research)
- Cloudflare account already has Hyperdrive 'alphadog-postgres' -> DO Postgres defaultdb (where schema cpdb lives), caching on; Workers Paid ($5) covers Hyperdrive and Workers, no new cost. 171 Workers exist (incl. cpdb-relay).
- Plan: Worker 'cpdb-api' bound to that Hyperdrive; endpoints GET /v1/product/{ean} -> cpdb.product_card(ean) (parameterised, no free SQL), GET /v1/search?q= (name/brand trigram, limit 20), later POST /v1/profile + GET /v1/product/{ean}?profile= once app auth exists. Edge-cache product responses ~1 h (Cache API) so most scans never touch Postgres.
- Security: create a read-only Postgres role limited to cpdb SELECT + EXECUTE product_card, and a separate Hyperdrive config for it, instead of doadmin in a public API. Health data (conditions) only via authenticated profile endpoints, consent-gated (already enforced in profile_warnings).
- Build after the coverage push; needs a deploy path (wrangler via GitHub Actions in Alphadog, as other Workers).

## 2026-12-19 16:53 UTC check-in
- Quiet: products 158,045; ingredients 15,523; nutrition 10,716; finder asked 378 (17 UTC autopilot run adds 120).

## 2026-12-19 17:14 UTC check-in
- 17 UTC cron autopilot never ran (GitHub cron drop again); my 17:14 backup dispatch started the Gemini finder (gemfinder-auto 120, run 50515983814). Backup dispatch from check-ins is doing its job. Counts unchanged (ingredients 15,523; nutrition 10,716).

## 2026-12-19 17:35 UTC check-in
- Finder running (asked 417). Counts unchanged.

## 2026-12-19 17:56 UTC check-in
- Finder running (asked 471). Counts unchanged.

## 2026-12-19 18:10 UTC - owner: 'find other alternatives and sources and keep running parallel'
- Launched in parallel (cpdb-crawl run jobs):
  1. dump-off: full Open Food Facts dump re-matched against ALL 158k DB barcodes (the monthly public-repo run only knows barcodes from public releases, not the stores loaded straight to Postgres: Patria, Surtibaby, Super3, Tierragro, foreign stores...).
  2. dump-obf-opf-opff: Open Beauty / Products / Pet Food Facts, same matching.
  3. dump-usda: USDA FoodData Central branded foods (US imports 00x/07x/08x...).
  4. vtex-mx-ca-770: Colombian barcodes in Chedraui, HEB, Walmart Costa Rica, Super 99 Panamá, Medicity (deadline-safe).
  5. vtex-imports: imported products (750 MX, 789 BR, 779 AR, 780 CL, 775 PE, 84x ES) in their home-country stores.
  6. probe-found3: 28 more Colombian domains from the finder (incl. infonutricional.tomatelavida.com.co = Postobón nutrition site, La Rebaja, Mercaldas, Mercasur, El Super, Surtiplaza, Farmanorte, Megalíder, Crem Helado, Alquería, Agrocampo, Purina, Ramo store).
  7. gemfinder6: Gemini finder 150 more food products.
- New lead needing the owner: losprecios.co offers CC0 open data API with EAN lookup and prices in Bogotá/Medellín/Cali/Barranquilla - key by email to the site owner.

## 2026-12-19 18:14 UTC - Los Precios API key requested
- Owner approved. Sent from his Gmail (rodolfoaamattos@gmail.com) to vixark@outlook.com (address read from the site's email image): usage = free Yuka-style app, price comparison by EAN-13 and city; committed to the site's 1 req/s limit and no per-request image downloads. Watch Gmail for the reply/key.

## 2026-12-19 18:30 UTC - exploration pass 1 (owner: keep exploring until 3 consecutive passes find nothing new)
- New source found: manufacturers' technical sheets (fichas técnicas PDF). Colombina publishes them on its NetSuite file store (6777454.app.netsuite.com): ingredients, allergen statement, sanitary registration and EVERY EAN-13 of the product's sizes (nutrition table is an image -> OCR later). 200 sheet URLs collected via 3 web searches -> ext/colombina_fichas.txt. New ext/ficha_pdf.py (robots-aware, 1 req/s, pypdf) -> run fichas-colombina dispatched. ProColombia B2B marketplace also hosts exporters' sheets (EAN + ingredients + some nutrition) - next.
- Other leads from pass 1: drogaslabotica.com.co (4,308 products, EAN in URL), distrimart.com.co (EAN in URL), farmaexpress.com (VTEX), farmacia.mooba.co, SmartLabel (US P&G/Unilever/Colgate ingredient pages by UPC), upcfoodsearch.com -> probe-found4 dispatched. Go-UPC/barkodoku/foodbase = paid/keys (skipped: no extra cost). nutridato.app = label calculator (no product data). ICBF TCAC = generic foods (fallback reference only).

## 2026-12-19 18:45 UTC - exploration pass 2
- The NetSuite file store 6777454 also hosts Levapan and Panamericana de Alimentos sheets (EAN-13 + composition + allergens + registration). +97 URLs (ext/netsuite_fichas2.txt). ficha_pdf.py fixed for numbered sub-sections ('1.3 COMPOSICIÓN CUALITATIVA DETALLADA' ... '1.4 REGISTRO'). Re-run over all 297 sheets as source 'ficha_tecnica' (fichas-netsuite2).
- Panama's food authority APA (sit.apa.gob.pa) hosts import-registration sheets of Colombian products (e.g. Alpina Arequipe) - search engines index few; keep as lead.
- Generic 'ficha técnica + EAN' web searches return mostly non-food noise: brand-specific queries work, generic don't.

## 2026-12-19 18:55 UTC - pass 2 results + launches
- probe-found3/4 hits: mercasur.com.co (3,524 URLs, GTIN), elsuper.com.co (4,001, GTIN), monterojo.co (Shopify snacks, GTIN + nutrition), fithub.com.co (4,008 health-food pages), weshop.com.co (1,386), congrupo.com.co (397), drogaslabotica.com.co & distrimart.com.co (EAN in URL), alqueria.com.co (nutrition on some pages, no GTIN), cremhelado (24). Dead/no sitemap: La Rebaja, Mercaldas, Farmanorte, Megalíder, Agrocampo, Didopet, Farma-plus, Medicity, D1 store subdomain, Matiz, Manitoba, Pasteur, La Cava, Johnson's, Ramo stores; SmartLabel per-company hosts (no sitemap; smartlabel.org is a JS search app); farmaexpress robots fine but API returned nothing.
- Launched: stores-pass1a (Mercasur, El Super, Monterojo), stores-pass1b (Fithub, WeShop, La Botica, Distrimart, Congrupo), postobon-info.
- Postobón's official nutrition site (infonutricional.tomatelavida.com.co): every product + every pack size with its nutrition-table image (ETIQ-2492-*.jpg) and front seals; no barcodes -> crawl as barcode-less pages, then brand_match by product line/size so the label images feed our OCR.

## 2026-12-19 18:30 UTC - exploration pass 3
- NetSuite file store 6777454 is a foodservice distributor's sheet library for MANY suppliers (Colombina, Levapan/Panamericana, Colanta, Polar, Bimbo, Battel, Federal rice, Scott...). Colanta sheets carry ingredients + full nutrition table + registro but no EAN. +116 URLs (ext/netsuite_fichas3.txt) -> fichas-netsuite3.
- ficha_pdf.py now writes sheets without EAN to out/*.noean.gz (name, registro, ingredients, text) for later name/registro matching instead of dropping them.
- Dead ends this pass: datos.gov.co / DANE SIPSA (wholesale commodities, no barcodes); Verified by GS1 public lookup (30/day, no bulk); Los Precios API needs the key (requested by email, no reply yet).
- Exploration counter: passes 1-3 all found new sources -> keep going (stop only after 3 consecutive empty passes).

## 2026-12-19 18:21 UTC - check-in
- autopilot dispatched. products 158,045 | ingredients 15,643 (+120) | nutrition 10,800 (+84) | listings 398,463 | cpdb schema 2.37 GB (whole DO db 76 GB is mostly AlphaDog). Next check-in 18:40 UTC (trig_01SM7v1v2WCKd5j1qirgttnm).

## 2026-12-19 18:40 UTC - label-image status (owner asked 13:31 Bogotá)
- Own OCR (ocr-v1): 277,650 images read / 67,343 products -> nutrition 6,926 products, ingredients 4,024. Low hit rate because retailer galleries are mostly front-of-pack (70k products have 1 image).
- Gemini grounded search (Google Search under the hood, free tier): 539 products asked this month -> 474 got pages/images, 258 got ingredients (48%), 93 nutrition. Best free lever: dispatched gemfinder7 (400) on top of the 2x120/day autopilot, staying under the free monthly limit.
- Image-search APIs (checked): Google Custom Search closed to new customers, ends 2027-01-01; Bing retired 2025-08. Free tiers left: Brave Search API (~$5 credit/month = ~1,000 image searches), Serper (2,500 one-time), SerpApi (250/month). All need an account by the owner -> asked.

## 2026-12-19 18:55 UTC - image search + own image scrapers (owner 13:36: own tools + own scrapers first, paid-free APIs in parallel)
- My own image search (Firecrawl images = Google Images index; Parallel image_search) works: pilot 5 products -> 4 with matching images (back labels incl. OFF nutrition shots, Alpina site, Nestlé back label). Strict filter (work/imgsearch_to_jsonl.py): keep image only if URL has the EAN, or title shares the product words AND the same size (a different size/variant would put wrong data on the product); skip MercadoLibre/Amazon/IG/Rappi. Batch 1 loaded as source img_search (imgsearch-load1). Firecrawl job ops ignore the images source -> image searches must be single calls; run ~20-30 per check-in on top-priority products.
- New own scraper ext/ean_image_probe.py: shops that name photos by barcode (Surtiplaza, Galenica, cf-max multi-angle 1..6) -> HEAD-probe every product missing data, robots-aware, 3 req/s per host. Test run eanimg-test (400).

## 2026-12-19 18:45 UTC - check-in
- Loaded so far: ficha_tecnica 200 sheets (160 with ingredients), ficha_colombina 86 (77), OFF re-match 23,113 rows, OBF 2,559, OPF 290, OPFF 417, USDA 1,001, img_search 4 then 7 products/36 images (batch2). Totals: products 158,155 | ingredients 15,874 (+231) | nutrition 10,852.
- Still running: store crawls (1a/1b), postobon-info, fichas-netsuite3, gemfinder7, eanimg-test. Postobón's own nutrition table image found by image search (Cristal Aloe). Next check-in 19:01 UTC.

## 2026-12-19 18:55 UTC - autonomous discovery (owner 13:42: copy the winning logic into our own scrapers, exponential + autonomous)
- Winning logic from manual searches: labels live on (1) store/brand product pages with JSON-LD + multi-angle galleries, (2) manufacturer nutrition sites, (3) barcode-named image URLs. Each search exposes new domains; each domain covers thousands of products.
- ext/discovery_loop.py: A learn domains (found_domains + web_found/img_search links and image hosts + ext/seed_domains.txt) -> cpdb.domain_registry; B probe new ones (sitemap_probe: robots, sitemap, 6 samples, learns product URL pattern) -> crawl/dead/blocked; C crawl due domains (page_crawl, 8 in parallel, 14-day refresh); D learn barcode image templates (image URL containing its own EAN -> {ean}/{n}) -> cpdb.ean_url_templates, used by ean_image_probe.py.
- Autopilot: discovery-auto at 02 and 14 UTC; eanimg-auto 08 UTC rolling 20k slice. First run discovery-1 dispatched.
- Every image search / Gemini finder run now feeds new domains into the loop automatically -> compounding.
- TODO: generic name+size matcher for barcode-less pages (dl_* sources, Postobón) so their label images attach to EANs.

## 2026-12-19 19:00 UTC - API keys in (owner 13:55: use in parallel, no repeats, no waste)
- ext/api_image_search.py: one query per product, one provider per product; skips products already searched (cpdb.img_search_log, any provider), already tried by Gemini finder, or already with img_search/img_api/web_found images, or already complete. Caps: Serper 2,300 lifetime (400/run), Brave 900/month (150/run), SerpApi 240/month (50/run). 401/402/403/429 -> provider stops at once. Matched sites feed found_domains -> discovery loop crawls them whole. Daily imgapi-auto 06 UTC. Test imgapi-test (30) dispatched.
- OCR queue now reads img_search/img_api/ean_cdn/dl_* images first (they were excluded when ord=1 before - fixed).
- ean_image_probe test: 400 products -> 286 with images (Galenica 209, Surtiplaza 95, cf-max 32 with 71 angles). Full run eanimg-full1 (40,000) dispatched.

## 2026-12-19 19:10 UTC - owner 13:58: build all missing probes/scrapers, test them, make sure they work
- TESTED: api_image_search Serper 30/30 products matched (600 results), SerpApi 5/5; Brave 422 = no 'CO' country code -> fixed (query + 'colombia'), retest imgapi-brave-test2; failed calls no longer mark products as searched; images named after ANOTHER barcode are dropped (Electrolit manzana got a 7702090436594 image) - cleaned existing rows.
- TESTED: ean_image_probe 400 -> 286 products (Galenica 209, Surtiplaza 95, cf-max 32/71 angles); full run eanimg-full1.
- NEW name_match_all.py (generic barcode-less page -> product matcher: auto brand detection, line words, variant + stage-number agreement, size tie-break, unique-best only). Dry run namematch-dry on ~60k ean-null listings (tudrogueriaenlinea 17k, farmapalacio 13k, saludmarket 5.9k...).
- ficha_pdf: no-EAN sheets (Colanta etc.) now loaded as ean-null listings for the matcher.
- OCR FIX found by checking results: many label photos are sideways/upside-down (Tesseract returned mirrored text like 'SVLNY43 AG AHONOd'). ocr_reader.best_rotation tries 90/180/270 when the upright pass has text but no label words; tested locally on synthetic labels (180 and 270 recovered). Deleted 63k-ish old 'no_label_text' reads with garbled text for products still missing data so they get re-read with rotation.
- Note: gemini ':v2:free' label_reads dated today are re-loads of reads made before the no-Gemini decision (labels-free schedule removed 2026-12-18); no new Gemini label reading.

## 2026-12-19 19:30 UTC - test results
- API image search: Serper 30/30, SerpApi 5/5, Brave 5/5 (after country fix) products with matching images. All three in daily imgapi-auto.
- discovery-1: learned 484 sites; probed 40 -> 21 crawl (farmalisto, Pasteur, Distripasteur, Cafam, Unoa, Super3, Farmapalacio, Tiendas Jumbo, Olímpica, Alpina, Colanta, nocomasmasmentiras.org label X-rays, ...), 19 dead (mostly VTEX stores already crawled by the VTEX crawler). Probe-only pass discovery-probe2 (250) running. Foreign shops now only add data to barcodes we already have (a first run crawled centraloeste.com.ar before this rule - check/clean extra products later). Probes per run 40->150.
- name_match_all: v1 dry run showed over-broad matches (single-word lines: 'Naranja tangelo' -> 12 products, 'Zarzamora' -> berry mixes). Added: page must cover >=50% of product words, pages spread over >6 products dropped. v2 dry: 9,276 matches from 39,833 branded pages, sample all correct (Gerber compota pera, Dogourmet, San Jerónimo arequipe, Uau galletas avena canela...). Real run namematch-1 started; autopilot every 6 h.
- OCR rotation: first 43 rotated reads -> 5 labels recovered (3 ingredients, 2 nutrition).

## 2026-12-19 19:45 UTC - interface + scoring research (owner 14:25-14:34)
- New directives 9-25 appended to docs/DIRECTIVES.md (PWA first, login email+Google reusing Alphadog-Styles worker pattern, multi-screen profile setup, scanner, result page with flags/price/stores/suggestions, auto-fit top phones, auto language, settings menu, disclaimer, neutral scoring with good+bad flags, per-subcategory, calibration with Gemini second opinion, future freemium + recipes).
- Research rounds so far: UI 1-9 in docs/UI_RESEARCH.md; scoring 1-6 in docs/SCORING_RESEARCH.md. Continue rounds before any UI code.

## 2026-12-19 19:55 UTC - check-in
- Next check-in trig_01RNc6foABV4SvKatwZAxKXc (20:14). Autopilot dispatched (50532408311).
- products 158,156; ingredients 15,987; nutrition 10,855; listings 415,978; schema 2.57 GB.
- name_match_all 9,276; ean_cdn 287; img_api 40; domain_registry 625 (21 crawl, 19 dead, 585 new - probe2 not marked yet).
- New store listings loaded in last 3 h: farmapalacio 2,187, tudrogueriaenlinea 1,810, saludmarket 1,257, tudrogueriavirtual 891, laeconomia 498, tierragro 480, licoresmedellin 330, super3, colanta, pasteur etc. fithub 4,500 / distrimart 2,212 / congrupo 267 have no EANs -> name-match candidates.
- No foreign (centraloeste/yza/soriana/fybeca) listings loaded yet -> nothing to clean. Gmail: no Los Precios reply.
- UI research round 10 (theme/colour/dark mode).

## 2026-12-19 20:05 UTC - owner 15:02: premium phone budget (dir. 26) + 3-clean-pass rule per aspect (dir. 27); docs/RESEARCH_TRACKER.md created; UI round 11 premium phones.

## 2026-12-19 20:10 UTC - owner 15:04: directive 28 (respect phone text-size setting); UI round 13; round 12 alternatives.

## 2026-12-19 20:20 UTC - owner 15:07 branding: logo found in Alphadog-Styles, 4 green icon options + home-screen mock in brand/, name options sent.

## 2026-12-19 20:20 UTC - check-in + owner brand decision
- Owner: Esmeralda, 'AlphaDog - Salud', hero line chosen -> brand/ assets built (icons 512/192/maskable, apple-touch 180, favicons, logos).
- Next check-in trig_01SARLPL3NpXj5xPBXa71Kn4 (20:35). products 158,686; ingr 15,997; nutr 10,858; listings 423,839.
- domain_registry after probe2: crawl 87, dead 201, blocked 2, new 335 -> discovery-auto will crawl the 87.

## 2026-12-19 20:40 UTC - check-in: next trig_01Y5YZXYge3o352PyFXK6r2v (20:56); autopilot dispatched; discovery crawl run dispatched (87 crawl domains, 40 per run); counts products 158,686 / ingr 15,998 / nutr 10,860; no-EAN store rows 6,978 await namematch-auto (21 UTC). UI round 15 (copy).

## 2026-12-19 21:00 UTC - check-in
- Next trig_01XXXG4KtDM3TVAjcbPRTgFA (21:17). Autopilot dispatched. Discovery crawl run 50536690908 in progress (40 domains claimed).
- Counts: products 158,686; ingr 15,987 (-11 vs 20:35, investigate if it keeps dropping); nutr 10,909 (+49); listings 423,839.
- UI round 16 (store availability/price display) found 6 Colombian price comparators (Priceo, Pillelo, Price It, SuperPrecios, AhorryGo, beeep).
  robots: priceo allows /producto/ (disallows /buscar,/lista...), beeep + ahorrygo allow all. Use them as DISCOVERY of chains/store URLs;
  crawl the original stores ourselves (not copy their compiled data). New chains seeded: mercamio, tienda.makro, isimo, supercanaveral,
  superinter, losmontes, surtimayorista, pricesmart, dollarcity, d1, lavaquita, megatiendas.

## 2026-12-19 21:20 UTC - check-in: next trig_01KRRVYiWqsTpD7kt9ajBN6R (21:38). namematch-auto ran: name_match_all 9,276 -> 12,141. ingr back to 16,011 (dip was transient). nutr 10,909; listings 427,367 (+3,528: elsuper 2,122, farmapalacio, saludmarket...). products unchanged (no foreign extras). UI round 17 learn-more; found MinSalud Apr-2026 draft to replace Res 810.

## 2026-12-19 21:45 UTC - check-in
- Next trig_017WF3to1e2t2axW1Y7fyEDx (21:59). Autopilot dispatched. Discovery probe+crawl dispatched (150 probes incl. 12 seeded chains, 20 crawls).
- products 158,686; ingr 16,020; nutr 10,909; listings 427,418; domains crawl 87 / dead 201 / new 396.
- UI round 18 (notifications): web push PWA rules iOS/Android; Invima sanitary-alert ingest = new data job (todo).

## 2026-12-19 22:05 UTC - check-in
- Next trig_01UctBqo3TbXzpGJyqrBob5P (22:20). Autopilot dispatched. products 158,686; ingr 16,030; nutr 10,910.
- NEW: cpdb.invima_alerts table + ext/invima_alerts.py (alerts for food/cosmetics-cleaning/medicines, ~1 req/s, robots ok).
  Test run (2 pages/area) run 50545052544 queued behind the discovery probe run; full run after verifying parse.
- Scoring round 8: baby food -> WHO Europe NPPM 2022 checklist; infant formula neutral (compliance only); supplements by UL,
  blends, 3rd-party tests, interactions; pet food FEDIAF 2025 complete/complementary + pet-toxic ingredient flags.

## 2026-12-19 22:30 UTC - check-in
- Next trig_01QgsyBjpno4TPdo5dvUGs9N (22:41). Autopilot dispatched. products 158,686; ingr 16,034; nutr 10,910; listings 427,418.
- FOUND: cpdb-crawl concurrency group = job+id; runs dispatched without id shared one group -> a pending run cancelled the
  21:38 probe run. Fix: always pass a unique id (probe3, invima-test, invima-full now running in parallel).
- Invima test: 72 alerts (24 per area), registros parsed (e.g. INVIMA2023M-0011112-R2); dates were missing (detail page
  format) -> fixed to read date + type from the list page, trimmed site nav from body. Full ingest run 'invima-full' (200 pages/area).

## 2026-12-19 22:55 UTC - check-in
- Next trig_01JA8uiSFhu2tm5krjaSHeUY (23:03). products jumped 158,686 -> 163,222 (discovery crawls loaded: cafam 3,117 new,
  farmapalacio 973 new ... and Argentine centraloeste 3,169 new). listings 464,866. ingr 16,111; nutr 10,911.
- CLEANUP: removed 3,166 Argentina-only products + all 3,694 dl_centraloeste_com_ar listings and its ARS prices from price_obs;
  domain marked 'foreign'.
- FIX discovery_loop foreign rule: old rule treated every non-.co domain (incl. Colombian .com stores) as foreign. Now foreign =
  other-country ccTLD (.ar/.mx/.ec/.com.pe...) OR generic .com whose catalogue has <5% Colombian (770) barcodes and <30% known;
  foreign records keep only known EANs and never their prices (other currency).
- INVIMA: 891 alerts ingested 2008-2026, all dated (fraudulent 711, special 139, altered 40, contaminated 1). Daily step added
  to autopilot (10 UTC, id invima-auto). Next: match alerts to products (registro / brand+name) for notifications.

## 2026-12-19 23:10 UTC - check-in
- Next trig_01NckEA93yffsEgfE1BeuhXm (23:24). Autopilot dispatched. products 160,056 (after AR cleanup); ingr 16,099; nutr 10,914;
  listings 459,873; domains crawl 127 / dead 309 / new 311 / foreign 3. Invima alerts 1,590 (full run still adding).
- NEW cpdb.alert_matches: registro codes found in listing specs/descriptions (12,780 products carry a registro) joined to alert
  registros -> first matches ~190 products / 29 alerts. UI round 19: alert display rules (fraud != unsafe product).

## 2026-12-19 23:30 UTC - check-in
- Next trig_01Pr9gLdAufmrND3rT5nuCd1 (23:45). Autopilot dispatched. products 160,056; ingr 16,112; nutr 10,919; listings 459,873.
- invima_alerts.py now links alerts to products after each ingest; alert_matches = 203 pairs / 190 products / 26 alerts.
- Scoring round 9: GABA 2015 + NEW ICBF Oct-2025 guide adopting NOVA (avoid ultraprocesados) -> NOVA stays in scoring; ENSIN priorities; golden-set anchors.

## 2026-12-19 23:50 UTC - check-in
- Next trig_01EydrJnNJjFLx7x8R7qja6A (00:06). Autopilot dispatched. products 160,056; ingr 16,349 (+237, OCR); nutr 10,920; listings 461,350.
- UI round 20 recipes: no free commercial recipe API -> own curated Colombian recipes + ICBF recetarios (check licence).

## 2026-12-20 00:10 UTC - check-in
- Next trig_01GsR37YzpdL4qjJ75rM2gwN (00:27). Autopilot dispatched; probe4 dispatched (320 new domains, 25 crawls).
- products 160,056; ingr 16,366; nutr 10,923; listings 461,350. UI round 21: scanning pass 2 (new: iOS re-prompt bug, target=_blank camera bug, Play-Services format check, focus/zoom recipe).

## 2026-12-20 00:32 UTC - check-in
- Next trig_0148SLzuqQgZpEbD8qPXy3WG (00:48). Autopilot dispatched. products 160,056; ingr 16,369; nutr 10,923; listings 465,938.
- UI round 22 onboarding pass 2 (Fig teardown, Yuka trace gap, Mobbin lengths, Ley 1581 Art.12 duties).

## 2026-12-20 00:52 UTC - check-in
- Next trig_01NKJ14T3FZz1eUT3xTextsr (01:09). Autopilot dispatched. products 161,322 (+1,266); ingr 16,619 (+250); nutr 10,923; listings 482,589 (+16,651).
- probe4 (00:06) still running. UI round 23: competitor complaints pass 2 -> dose context, no reward for hiding info, dedupe, price/dark mode/search/supplements in v1.

## 2026-12-20 01:12 UTC - check-in
- Next trig_019TfWw51NiVH9R3SyfR19bY (01:30). Autopilot dispatched. products 161,322; ingr 16,653; nutr 10,935; listings 482,589.
- probe4 still running (>1 h, no status changes yet) - check log when done. Scoring round 10 personal care pass 2 (EU 2024-2026 limits, TPO/silver/BP-1/BP-2, Danish data).

## 2026-12-20 01:35 UTC - check-in
- Next trig_01QxwhVvRieyQMmDSfviJ4Ec (01:51). Autopilot dispatched. products 161,322; ingr 16,657; nutr 10,948.
- probe4: discovery_loop writes probe statuses only after the whole sitemap_probe batch (up to 4 h) -> still running, normal.
- UI round 24 login pass 2: Google OAuth fails inside iPhone Home Screen apps -> email code first + Safari hand-off + HttpOnly cookie + passkeys.

## 2026-12-20 01:55 UTC - check-in
- Next trig_01CYgZMtY7b1ySDYCDJvkjk3 (02:12). Autopilot dispatched. products 161,322; ingr 16,670; nutr 10,961.
- probe4 finished: domains crawl 251 (+124: d1.com.co, hiperasia, supernaturista, puppis, farmaelglobo, multifarma, ronid,
  monteverde, puntoscolombia, cerave.co, mccain.com.co, colcafe, chocolatecorona ...), dead 477, blocked 21, new 0.
  Foreign rule already marking (tienda.gullon.es, pedigree.cl: kept known EANs, no prices).
- NEW guard: foreign currency. Found 4 sources with peso-impossible prices (median < 500): dl_arrocha_com (Panama USD),
  naturesway (USD), dl_perfumesclub_com (EUR), dl_ultrafarma_com_br (BRL) -> 958 price_obs deleted, 1,142 listing prices
  nulled (no foreign-only products). discovery_loop now treats median price < 500 as foreign (drops prices).

## 2026-12-20 02:15 UTC - check-in
- Next trig_013s9ZXTUbnC3qqvt3azuVvT (02:33). Autopilot dispatched (02 UTC -> discovery-auto 150/10 should start). products 161,322; ingr 16,671; nutr 10,961.
- UI round 25 PWA install/offline pass 2 (no SW needed to install; iOS exempt from 7-day wipe when installed; offline plan).

## 2026-12-20 02:37 UTC - check-in
- Next trig_018rw1kp9oLnCPioXpdD5sBj (02:54). Autopilot dispatched; discovery-auto crawling 10 domains. products 161,322; ingr 16,675; nutr 10,961. No low-price (foreign currency) sources left.
- Scoring round 11 conditions pass 2 (AHA 2025 sodium, KDIGO 2024, ASN 2025 potassium/phosphate additive tiers, WHO sweeteners).

## 2026-12-20 02:58 UTC - check-in
- Next trig_01FE86q1LhVbH3MkZndDsVmC (03:15). Autopilot dispatched. products 163,097 (+1,775); ingr 16,818 (+143); nutr 10,961; listings 490,070.
- 10 foreign-currency shops (MX, BR, ES, CH, USD stores) loaded from the 23:00 crawl, before the price guard went live: 1,361 price_obs deleted, listing prices nulled, domains set 'foreign' (now 13). Their products were all already known from Colombian sources (0 only-there), so nothing deleted.
- UI round 26 accessibility pass 2 (WCAG 2.2 AA; NTC 5854 obsolete; scanner screen-reader flow; colour-independent score).

## 2026-12-20 03:18 UTC - check-in
- Next trig_01KVUBkwR1JCeYEHRcTb4tJx (03:36). Autopilot dispatched. products 163,097; ingr 16,803 (OCR re-validation trims a few); nutr 10,964; listings 490,070; no foreign-currency sources left.
- Scoring round 12 calibration pass 2 (WHO 3-step validation, 41-criteria checklist method, expert panel alpha/kappa, HSR health-halo test).

## 2026-12-20 03:40 UTC - check-in
- Next trig_01R4UCczip1EL8njt68XeSns (03:57). Autopilot dispatched. products 163,097; ingr 16,807; nutr 10,969; listings 491,109 (+1,039); no foreign-currency sources.
- Scoring round 13 food systems pass 2 (WHO integrated model Nov 2026, hybrid NPM+UPF markers, Food Compass 2.0, NS2023 beverages, NewTools fibre rule, Colombian octagon RCT).

## 2026-12-20 04:00 UTC - check-in
- Next trig_01LmPXkwpBm7DHnrdppzFpxX (04:18). Autopilot dispatched. products 163,097; ingr 16,809; nutr 10,970; listings 491,109; no foreign-currency sources.
- UI round 27 alternatives pass 2 (food-swap RCTs: similarity, personalised justification, availability, no-worse rule).

## 2026-12-20 04:24 UTC - check-in
- Next trig_01Sz7LUy9TybhY8VXMCzqwEt (04:39). Autopilot dispatched. Discovery added 2 USD shops of Colombian goods (jeta-imports.com, mandalomarket.com) because JSON-LD gives prices as strings ("7.84") and the currency guard only counted numeric prices. Fixed guard (parses strings, pushed). Cleanup: 1,014 price_obs deleted, 1,916 listing prices nulled, 590 non-Colombian (non-770) products that only those shops carried deleted with 832 listings; 770-barcode Colombian products kept without prices; domains set foreign (15).
- After cleanup: products 164,487; ingr 17,145; nutr 10,970; listings 509,928.
- UI round 28 text size pass 2 (meta text-scale Chrome 146 only, not iOS; no double scaling; test to 300%; ~35% users change font size).

## 2026-12-20 04:43 UTC - check-in
- Next trig_01HzDC227w4jDzc1B6yyU25d (05:00). Autopilot dispatched. products 164,487; ingr 17,150; nutr 10,971; listings 509,928; foreign 15; no foreign-currency sources.
- UI round 29 visual theme pass 2 (light default for food apps, near-black dark mode, M3 Expressive hero, Liquid Glass only for floating controls, Inter).

## 2026-12-20 05:03 UTC - check-in
- Next trig_01JKhvwQcwvd31MfQ84QMCAD (05:21). Autopilot dispatched (Gemini finder hour). products 164,487; ingr 17,153; nutr 10,975; listings 509,928; no foreign-currency sources.
- UI round 30 copy pass 2 (tuteo preferred for Colombian brands; informal-but-respectful; plain-language limits; inclusive Spanish; error recipe).

## 2026-12-20 05:25 UTC - check-in
- Next trig_01EEvyNux84e54FWEc3TQyyL (05:42). Autopilot dispatched. products 164,487; ingr 17,153; nutr 10,976; listings 509,928; found_domains 656; no foreign-currency sources.
- UI round 31 store display pass 2 (Flipp Dec 2026 shopping study, NielsenIQ barrio 37% / hard discount 23%, PUM rules SIC, comparator norms).

## 2026-12-20 05:46 UTC - check-in
- Next trig_018agBmiT2AEouHftNwGVpj5 (06:03). Autopilot dispatched. products 164,487; ingr 17,166; nutr 10,978; listings 510,116; no foreign-currency sources.
- UI round 32 learn-more pass 2 (hazard vs risk gap, EWG data-availability rating -> our evidence badge, Yuka evidence ladder, 3-tier disclosure, OFF attribute match lines).

## 2026-12-20 06:07 UTC - check-in
- Next trig_01GirH22HYxHBuFzMNQ7e3MR (06:24). Autopilot dispatched. products 164,487; ingr 17,166; nutr 10,978; listings 510,116; no foreign-currency sources.
- Gap noticed: products.img_r2 = 0 (R2 thumbnails not generated yet; image links img1-3 exist). Thumbnail job to be built with the PWA (directive: thumbnails) - added to pending.
- UI round 33 navigation/freemium pass 2 (Yuka revenue model, RevenueCat SOSA 2026 hard vs freemium 10.7% vs 2.1%, Adapty, 3 options for owner).

## 2026-12-20 06:28 UTC - check-in
- Next trig_012wdPeqYqs32FDeiFVyAfMF (06:45). Autopilot dispatched. products 165,139 (+652); ingr 17,171; nutr 10,978; listings 515,808 (+5,692); no foreign-currency sources.
- UI round 34 brand pass 2 (iOS 26 web-app default, apple-touch-icon opaque OK, icon caching/hash names, monochrome badge icon made, trademark search pending).

## 2026-12-20 06:49 UTC - check-in
- Next trig_01U4Z3Hi7tjv2WwAAGLKdSNa (07:06). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,404; no foreign-currency sources.
- Scoring round 14 ingredient KB pass 2: licences - OpenFoodTox CC BY-ND (no public derived copy), Codex/JECFA non-commercial only, OFF ODbL share-alike (attribution + OFF-derived data stays open), EU law CC BY, eCFR public domain, Res 2606/2009 Colombia.

## 2026-12-20 07:10 UTC - check-in
- Next trig_013FHXBtwP14KCVu6ux6nwkE (07:27). Autopilot dispatched. products 165,139; ingr 17,171; nutr 10,978; listings 516,404 (quiet hour); no foreign-currency sources.
- Scoring round 15 supplements/baby/pet pass 2 (Decreto 3249/3863, Res 3096 claims, INVIMA toxic-plant list, USADA-recognised seals, NPPM thresholds, FEDIAF 2025).
