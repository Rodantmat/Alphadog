# Leak classes: data we hold or could read that does not reach the app
Checked daily by ext/leak_audit.py (table cpdb.leak_audit). Every class found gets: cause, fix, guard. Never fix one product only.

| # | Class (found 2026-12-27/28) | Cause | Fix | Guard |
|---|---|---|---|---|
| 1 | Table held but the app cannot score it, never mined again | "nutrition present" = done | one rule cpdb.nut_missing / nut_rules.py in every collector | audit C1 fails on any script with its own rule |
| 2 | "No es fuente significativa de ..." rows left empty | parser | filled as declared zero (Res. 810 art. 10.7) | nutrition.completed records it |
| 3 | Every food ingredient list rejected by the second reader (7 kept of 5,256) | Python 3.14 workers start without the parent's word list | ob.pool() hands state over | worker refuses to start without it; reader_probe.py known answers; audit Y1/Y2 |
| 4 | Foods filed as "other" (tables never read) | product row lost its category | flags_job takes the stores' category; food_by_name | every move logged in cpdb.domain_moves |
| 5 | Another product's data shown (store-internal codes reused) | code collision with foreign barcodes | identity_guard.py hides, backs up, locks (cpdb.data_block) | daily |
| 6 | Per-portion numbers stored as per 100 g | column mix-up | exact portion factor between sizes -> suspect | daily |
| 7 | Single-ingredient foods rejected | gate wants a comma list | single_ingredient.py | daily |
| 8 | Failed downloads counted as read (~50k) | no retry | 3 tries, 2 days apart | audit L6 |
| 9 | Rejected reads threw their text away | not stored | v6.ing_rejected / v6.nut_read kept | re-score without new downloads |
| 10 | Scanned products waited in the general queue | no priority | scan_rescue.py every 3 h | audit L10 |

Rejected idea: copying data between pack sizes. Measured: sizes of the "same" product agree only about 50% of the time.
Biggest open gap: L8, food with no table whose stores only publish front pictures (29,120). Needs new photo sources, not better reading.

## 2026-12-28: raw data that was held and thrown away
| Class | What happened | Fix | Measured |
|---|---|---|---|
| L12 table parser | The words were read, the values dropped: only one table layout was understood. 21-label bench, the 11 with photos: 31 of 77 values | `nutri_parse2.py`: every nutrient name takes its numbers; unit read as 9, lost points, % daily value, both columns and the energy sum decide the meaning; sideways and upside-down photos; running text; old portion labels | 72 of 77 right, 5 absent, 0 wrong |
| L13 readings judged one by one | Klim read correctly five times and refused five times | `consensus_job.py`: all readings of a product together; one photo = one vote | 380 products filled; 95-98 % agreement per nutrient on 270 known tables |
| L14 store ingredient fields | Carulla "Componentes" refused for a missing full stop or a short list | field rules in `listing_ingredients_job.py` | 1,251 lists |
| L15 raw rows not kept | Only parsed values were stored, so a better parser needed the photo again | second reader stores every printed row in `v6.lines` | from now on |
| L16 maker pages | Coca-Cola Colombia publishes every table as text | `maker_cocacola.py`, weekly | 127 tables, 119 lists |
Zooming into the table was tested and did not help (same misses): not used.
| L17 best-seller photos never opened | The queue ranked by photo site; 9,109 second-or-later photos of 1,181 widely sold foods were never read | `wide_reader.py`, ordered by number of stores, 8 shards, never idle | about 1 in 5 shows a label |
| L18 ingredient reader | About 1,700 label photos searched, 3 lists kept (list ran into the next text, one-letter slips) | `ing_lines_job.refine`: natural end, letter repair, same order in two readings | first 46 photos: 6 clean lists, all right |
| L19 new stores went flat | Search engine answers 429 after 7 queries; 29 new sites a day | `cc_discovery.py`: Common Crawl's public index of .co addresses | 886 new sites, 485 usable |
| L20 store probe one at a time | A time-out lost the whole list | 16 side by side, saved as they finish | 860 sites in under an hour |
| L21 every load rebuilt all products | 12 minutes a load, readers blocked | `patch_loader.py`: only products changed in 3 days | |
| L22 old code overwrote a shared function | A run started before the fix put the faulty nut_missing() back; counts fell from 10,226 to 630, data intact | run stopped, function restored, daily check C2 | |
| L23 wrong section | One word decided: olives in toiletries, tonic water and Ginebras coffee in alcohol, coffee capsules in medicines | food names that start with a food; tests in tests_new/test_domain_lead.py | about 700 moved |
| L24 recheck cleared one-word lists silently | 'Orégano' is a complete list | kept, and everything cleared goes to cpdb.cleared_log | |
| L25 one bad price stopped 35 stores | A shop wrote "59,500"; the load stopped and 3,310 new barcodes never reached the catalog | prices read by rule in clean_rows.py; a failing file is loaded apart from the rest; daily check L25 | |
| L27 loads blocked every reader | A load kept the catalog locked while it read all listings (20+ min, three at once) | compute first, write only changed rows, in order | |
| L28 same slip in two readings | Zucaritas 6,660 mg sodium, a rice with 32 g fiber, Queso Reyma 2 g saturated fat: two readings agreed on a slip | column_audit.py: every stored value is compared with the portion column; also a gate before storing | 23 of 559 checkable tables hidden |
| L26 unchecked ingredient copy | The loader stored the first text after "Ingredientes:" as is (adverts, half lists) | switched off; listing_ingredients_job.py reads the same fields with checks, and now rejects lists that end on a joining word | |
| L29 photos never at reading size | Shopify template links "_{width}x" never opened (13,623 photos, 10,035 products); 38,637 photos read as thumbnails (14,290 products) | ob.full_url in every reader; wide_reader RESIZE=1 re-reads them | first 1,366: 5% show a label |
| L30 failed downloads without a reason | 37,968 failures said only "download" | result.why keeps status / refused / network | |
| L31 stored lists that run on or stop | Packaging text after the list, or a list cut mid-phrase, or the nutrition table as list | ing_clean_stored.py | 418 trimmed, 302 hidden, old text in the log |
| L32 out-of-scope store | An adult shop from the web index: 4,778 products, 284 filed as food | moved to cpdb.quarantine_*, store blocked, names checked before loading | |
| L33 new stores mostly cosmetics | First 250 new stores added 650 foods | food-like store names first | |
| L34 readers going round in circles | Photos that cannot be opened again, or equal one already read, were never marked finished: ~3,400 products reopened every 20 min, nothing found, 20 heavy searches at once on the database | every ended read is stored; readers start every 3 h | L29 correction: only ~4,150 thumbnails were truly unread copies, 12 tables/lists came out |
| L35 whole crawl lost by one slow store | A store that reached the 4-hour limit left a cut file; three runs of 35 stores ended without loading | whole_lines() keeps the complete rows, each store fails alone | 192 stores put back in the queue |
| L36 plain water shown as 'Sin datos' | Water has no table by law | plain_water.py daily, strict names | 185 products now score 100 |

**L37 – One banner or 'related products' block stored on many products.** Shop banners (tofu menu photo, avocado box) were read before the picture reached the "seen on more than 6 products" limit, so the tofu table sat on 53 oils/wines and its list on 217. Fix: `ext/shared_values.py` compares groups of identical stored values by product name, hides unrelated ones and recipes; runs daily with identity-auto. Checked and kept: Adro chocolates (each has its own table photo).

**L38 – Raw file of a foreign shop loaded unfiltered.** A discovery run cut by the time limit uploads its raw files; the "foreign shop: keep only known barcodes" filter had not run. A Spanish gun shop, three country copies of an import site, one Mexican and one Chilean shop got in: 6,151 products moved to quarantine (reversible). Fix: foreign addresses are crawled in a temp folder and moved after filtering; weapon shops (12% of names) refused like adult shops.

**L39 – Section rules.** 'puro' alone meant tobacco (149 soaps, oils, spices), 'pasta de dientes' food, 'eau de parfum' and yogurt "other". Name rules added in flags.py domain_of with tests; flags recompute every 8 h instead of 24 h.

**L40 – The shop checks had not run since Dec 28.** `whole_lines()` used gzip without importing it; every shop ended in "STORE FAILED NameError" and its raw file loaded unchecked (this, not the time limit, is the main cause of L38). Fix: `store_gate.py` judge() is the one gate, used by discovery_loop.py and as an audit of loaded shops; a shop that fails the gate is not loaded and is crawled again; a pyflakes test refuses undefined names. Audit of 1,200 shops: 10,543 products to quarantine (Spanish perfume shop 4,022, records 3,228, US supermarket 1,883...), 19,073 foreign-currency prices to cpdb.price_removed. The old adult rule matched "artesanal"; fixed, no shop had been blocked by it.

**L41 – A database restart ended long jobs.** 'terminating connection due to administrator command' about 08:35-08:50 UTC: two discovery and three label-reading runs lost. `db_retry.Conn` reconnects; used by discovery_loop.py, ocr_batch.py, store_gate.py.

**L42 – Pictures we hold were never read.** The reader asked only the shop; when the shop refused us the picture counted as unreachable although our copy was in storage, and the first picture of every store listing was skipped. Fix: ocr_batch `own_copy` + mode `own`; label_pack looks in our storage first.

**L43 – Full ingredient lists refused for harmless words.** See BENIGN in listing_ingredients_job.py; tests in test_store_fields_gate.py.

**L44 – Toiletries counted as food.** A nutrition line or "naranja" in the name was enough. Fix: NOT_EATEN / HOUSE_ITEM in flags.py.

**L45 – A source changed its file layout and we stored empty tables.** Open Food Facts moved nutrition to a new field; the importer reported success with {} for 84% of the records, and the log said "fully synced". Fix: off_nutrition.py. Rule: an import must report how many records carry a table and a list, and stop when the share falls.

**L46 – Allergens in French, Italian, German and Portuguese lists said "not detected".** Also English plurals (hazelnuts) and "oeufs" written with the ligature. 49 allergen warnings were missing in the app (15 milk, 23 nuts, 11 gluten), on fewer products because some lack more than one. Fix: FOREIGN terms in flags.py, tests in test_foreign_allergens.py, all flags recalculated (flags-v2.2). Lists in languages the check cannot read are refused.
| 47 | Sites called "dead" that have data: empty sitemap (Makro), pages drawn by script (Fithub: 5,000 pages stored with empty label fields), "Ingredientes" as a heading without a colon (Colanta, Novaventa) | the first probe asked for a sitemap, schema.org or "ingredientes:" | site_reprobe.py second look; makro_crawl.py, fithub_render.py; page_crawl reads headings and follows links when there is no sitemap | on every probe |
| 48 | Lists that reached products through page matching were stored without the gate: 100 % buffalo milk on Hatsu sodas, "materiales habituales: cerdas", capsule-shell text on honey | name_match_all / brand_match wrote the page text as found | same gate + shelf-text rule (one text on 3 unrelated pages of one shop) + "not a list" words; old ones taken back 2026-12-30 (logged, reversible) | daily (shared_values) |
| 49 | "Product - Brand x 250 g" titles lost the brand in name matching | the title was cut at the dash | brand looked for after the dash; fithub_match.py for exact-word matches | nightly |
| 50 | The field `ingredients_text` (every page-crawled shop) and Makro's "Componentes o ingredientes" were read only when the text itself began with "Ingredientes" | the field names were not in the list of fields | read now; typed food summaries refused after measuring them (shop_field_trust.py), full INCI lists accepted | daily (listing-ing) |
| 51 | Marketing text stored as the list of a cosmetic | old fills without a gate | junk_list_swap.py exchanges it for the shop's full INCI list | daily |
| 52 | A list hidden as wrong could be filled again the next night | only "revert" marks were respected | "hidden" marks count too | on every fill |
| 53 | "sin" and "con" were dropped before comparing names: 40 shop pages crossed (Agua con gas / sin gas, mantequilla con sal / sin sal); prices and photos, never a table or list | stop words | "sin X" is one word now; the 40 are unlinked (old barcode kept in specs.unmatched_from) | nightly |
| 54 | A maker's official table hidden behind a button as a picture (Colanta: 579 pictures) | only the page text was read | colanta_maker.py pairs by exact words and packs the pictures for reading | when a maker page says "Ver tabla nutricional" |

- **L55 (2026-12-30) A second photo wiped a good table.** `vision_apply` took a stored table back when ANY later read of the product had no table (a photo of the ingredients side). 15 tables lost that way, all restored from the fill log. Now only the same batch can take its own table back; test_vision_same_read.py.
- **L56 (2026-12-30) A regex join on products and price_summary ran 35 minutes a site** and looked like a slow web site. Read the tables plainly once and match in Python.
- L57 (2026-12-30) Adverts, dish recipes and other products' lists were stored as ingredients (shop fields named "Ingredientes" often hold sales copy). Found because a random look at stored lists had never been done. Fix: suspects read one by one, guard in the database. Rule: every week read a random 200 stored lists.
- L58 (2026-12-30) My new trigger used {0,260}; Postgres allows at most 255, so every write of an ingredient list failed from ~13:50 to ~14:10 local (cleanB, sheetaapp, ocr-second failed and were run again). Rule: after every trigger change, one refused and one accepted test write in the same minute.
- L59 (2026-12-30) One checker passed adverts as "ok" (500 texts in 4 steps). Found by testing the intake rule against the verdicts. Rule: compare the refusal share of each checker with the others; read again when it is far lower.
- **L60** Machine-read lists passed the vocabulary gate although 10-30 % of their words were misread ("Orasa de Cerdo, Bal"). Rule: run ing_dump.py + ing_garbled.py weekly; flagged lists with an own label photo are read again, unreadable ones are hidden.
- **L61** Lists stored as a piece ("Harina de trigo fortificada [") on best-selling cookies: the photo reader took "contiene" inside a bracket for the allergen notice. Fix: stop_at() in both readers, the trigger refuses an open-bracket ending. Rule: run ing_truncated.py weekly with ing_garbled.py.
- **L62** The skip rule "x.com" (meant for Twitter) matched every shop ending in x: villamax.com.co (20 hits), achemex.com, farmamix, dolex... about 30 known, more were dropped before being stored. Fixed in discovery_loop, cc_discovery, web_discovery, gemini_source_finder; test_shop_names_not_denied.py. Rule: a skip word needs a boundary.
- **L63** (a) listing_ingredients_job took Open Food Facts text for shop-internal codes (EAN-8 starting 2): chicken breast = a cereal's list. The data_block lock refused all 27, none was shown, but the log said "filled" every run. Now skipped at the source and only real fills are logged. (b) 6 broken lists stayed on screen because their trimmed version had been hidden before and the database kept the old text: now the original is hidden too. Rule: after an UPDATE, read back what was stored before logging it.
- **L64** Sites without a sitemap were filed as dead although page_crawl can follow links (mercaboy.com). Second look only covered .co. Now DOMSET=other. site_reprobe also called robots_rules under a name it did not have since Dec 30 (every site failed): fixed.
- **L65** PrestaShop (ean13, &quot;-encoded; /123-large_default/ photos) and Odoo (o_wsale_product_page, /web/image/product.*) pages lost their barcode and gallery in page_crawl; Odoo pages were skipped as "not a product". Fixed.
- **L66** The picture search kept the photo and threw the page away. The gallery behind it has the back of the pack more often than the search itself.
- **L67** Furniture counted as food ("Cafe Claro", "Chocolate" are colours). FURNITURE rules in flags.py, test_furniture.py.
- **L68** PrestaShop pages also carry the photos of "related products": the gallery rule of Jan 1 gave a chamomile tea the photo of a cheese sauce. All photos of one product share the file name: own_photos() in page_crawl.py, same rule in found_pages.py, test_own_photos.py. Rule: a new gallery rule is checked by eye on 10 products before the crawl is loaded.
