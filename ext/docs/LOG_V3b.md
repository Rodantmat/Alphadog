# AlphaDog Salud data log V3b (continuation of LOG_V3.md, Dec 22 2026, UTC)

Read together with LOG_V3.md, LOG_V2.md and GROWTH.md as one document.

## Pharmacy / OTC compositions (helpers ing-B1 .. ing-B59)
- Method: a helper picks 30 random branded 770-EAN pharmacy-category products with empty ingredients, searches Colombian pharmacy pages, and saves a composition into cpdb.agent_facts (status pending). Only a page tied to the product is accepted (EAN on page, or brand + name + strength; the evidence field says which). Non-medicines (devices, cosmetics, condoms, lubricants, kits, veterinary) are skipped.
- After each report, pending rows are applied to products.ingredients only where it is NULL (rows from agent ing-A are excluded).
- Yields per batch (saved / tried real medicines): B33 14/17, B34 15/19, B35 19/28, B36 19/22, B37 19/25, B38 14/19, B39 13/22, B40 16/19, B41 18/24, B42 19/22, B43 13/19, B44 14/19, B45 15/22, B46 13/20, B47 17/22, B48 16/21, B49 12/23, B50 14/21, B51 12/17, B52 11/23, B53 12/21, B54 20/22, B55 16/24, B56 14/17, B57 9/12, B58 11/20.
- Overall yield 50-90%. About 3,900 pharmacy products were still unsearched at 18:35 UTC.
- Weak-evidence saves (brand + name + strength only) are kept but flagged in agent_facts.evidence.

## Pet food (helpers pet-P1 .. pet-P9)
- P1 8/11, P2 8/14, P3 6/14, P4 3/10, P5 11/24, P6 8/17, P7 13/30, P8 16/27. Yield around 30-60%.
- The helper query excludes croquetas de yuca (human food), toys, litter and shampoo.

## Other findings
- Back-of-pack photo test: a sample of 12 listings with 3 or more images showed the extra photos are mostly duplicates, store logos or unrelated, not back labels. Not scaled.
- Open Food Facts family (off, obf, opf, opff) is already fully synced by ext/off_colombia_sync.py (about 23,158 source=off listings). No new products available from it. INVIMA open data has registry numbers but no barcodes.
- Postobon Manzana 2 L nutrition (per 100 ml) applied from an exact-EAN Open Food Facts page, source agent-web, quality verified. Other agent rows had only per-serving values and were not used for nutrition.
- Search tool limits: the Parallel search tool returned 402 (no credit) from about 18:20 UTC; helpers moved to the Parallel_Search server, which rate-limits parallel calls (Too Many Requests). New helper prompts ask for one or two calls at a time.

## Growth at about 18:35 UTC (baseline Dec 21)
- Products 179,247 (+7.5%), ingredients about 21,500 (+21%, baseline 17,756), nutrition 11,379 (+2.6%), pictures 175,589, label reads about 660,000 (+37%), listings 646,822 (+21.7%).
- Products and listings flat since about 06:22 UTC: store crawls are saturated.

## Policy
- Quality is not lowered: a wrong value is worse than none. Partial or estimated nutrition tables (option C) need Rodo's decision and were not done.
- No block (403 or captcha) is worked around; helpers skip that source.

## 2026-12-23 about 05:50 UTC - price audit and status check
- price_snapshot.py fix (commit 23d6011) was committed but the view was not yet in the database: cpdb.price_summary replaced by hand with the script's view. Old view: latest price per (ean, source), 45 days, no filters.
- Before -> after in price_summary: EANs 120,475 -> 119,979; with 2+ stores 51,859 -> 39,825 (mirror source ids merged); min under COP 100: 19 -> 0; spread over 10x: 1,202 -> 152; spread over 4x (mostly two-store cases): 1,804 -> 350; of which in products 110,450.
- price_obs (313,743 rows, first seen since Dec 18, latest Dec 23) is not stale: every (ean, source) pair was seen within 5 days. Nothing was deleted. It still holds rows the view ignores, and 6,194 rows with non-EAN store codes.
- The view is owned by doadmin. The script now keeps running if its role cannot replace the view (test added). Which role the workflow uses was not verified.
- Open: ext/app/src/price.js reads cpdb.listings directly and applies none of these filters, so a product page can still show a foreign-currency or per-gram price.
- Not done: R2 thumbnails (products.img_r2 = 0, bucket cpdb-thumbs exists); backup copy to the owner's D: drive (no job or log entry found; his computer was not touched).
- Nutrition counted over both key formats (per_100): products 180,453; nutrition 11,453; ingredients 22,213; both 5,287; energy 10,246; all seven 7,291; listings 661,306; cpdb schema 3,417 MB.

## 2026-12-24 04:25 UTC - scheduled check
- listings 913744, products 190564, ingredients 27539, nutrition 12034, no photo 4293, suspect nutrition 1072 (hidden in app), 0 waiting locks. cpdb-autopilot dispatched.
- Photo download (laptop, 23:25 local): saved 62520, failed 2901, waiting 261685, 2.70 GB. Still the first script version; restart needed later to load remaining lists and retry failures.
- Suspect nutrition hidden in the live app (commit on main, deployed from branch hide-suspect). Audits: 4% / 3% errors, bad rows re-hidden.

## 2026-12-24 05:00 UTC - photos moved to R2
- Owner chose R2: bucket cpdb-photos (private). App deployed (r2-photos 1cfd4eb, main 6e3cfb2; tests pass): /photo/<ean>/<n>?v=sha1(link), R2 key p/<ab>/<sha1>; a picture not yet stored is fetched and saved on first view; store link stays as backup. Live check: 200 image/jpeg.
- Laptop: D:\Rodo\Projects\AlphaDog_Salud\photos_all\start_move_to_r2.cmd (rclone + owner-typed key) moves photos to R2 and deletes each only after upload; codes recorded in moved.txt so the downloader skips them. Waiting for owner to run it.

## 2026-12-24 05:28 UTC - check
- listings 913744, products 190564, ingredients 27661 (+122), nutrition 12126 (+92), suspect 922 (-150), shown 11204 (+242), no_photo 4293, waiting locks 0.
- Laptop: downloader saved 106049, failed 3913, waiting 217145, 4.66 GB. R2 mover uploaded 9308 at 00:26 local, rclone.log empty.
- Refused hosts now include cavastowns.com, riovet.es: add to app photo.js REFUSED (needs deploy yes).
- cpdb-autopilot dispatched. Helper a58798520b65adc47 finished.

## 2026-12-24 06:52 UTC - owner approved the four pending items
- App deployed from main 6a11ea7 (two more refused photo hosts, foreign price source drop). Live checks 200.
- flags_job no longer falls back to a reverted Open*Facts ingredient list; flags rebuilt 06:27.
- ios-why-you-lists merged; native tests passed (run 51526725814); release ios-latest is 1.1.4.
- Counts: listings 913744, products 190564, ingredients 27686, nutrition 12278 (suspect 921), no_photo 4293.
- Laptop: saved 164786, R2 uploaded 53501 at 01:34 local, rclone.log empty. New refused hosts www.agrocampo.com.co, laika.com.co (not yet in app list, needs deploy yes).

## 2026-12-24 08:01 UTC - check
- listings 915093 (+1349), products 190564, ingredients 27870 (+184), nutrition 12359 (suspect 921, shown 11438), no_photo 4289, waiting locks 0.
- Laptop: saved 231069, failed 13927, waiting 82110 (this list load), 9.65 GB; R2 uploaded 109260 at 02:59 local, rclone.log empty.
- Refused hosts not yet in app list: www.agrocampo.com.co, laika.com.co, de2kqc9pq55cj.cloudfront.net, www.movil.farmaciasguadalajara.com (deploy needs owner yes).
- cpdb-autopilot dispatched.

## 2026-12-24 09:51 UTC - check
- listings 918149 (+3056), products 190986 (+422), ingredients 27993 (+123), nutrition 12495 (suspect 921, shown 11574), no_photo 4287, waiting locks 0.
- Laptop: downloader picked up the remaining lists (saved 327346, waiting 1374670, failed 21401, 12.78 GB). R2 uploaded 186143 at 04:48 local, rclone.log empty.
- Refused hosts not in app list (deploy needs owner yes): www.agrocampo.com.co laika.com.co de2kqc9pq55cj.cloudfront.net www.movil.farmaciasguadalajara.com www.wella.com farmaciasenante.com www.farmaciadelmercat.es cdn.ultrafarma.com.br farmaciaolmos.es.
- cpdb-autopilot dispatched.

## 2026-12-24 11:31 UTC - check
- listings 928856 (+10707), products 190986, ingredients 29113 (+1120), nutrition 12550 (suspect 921, shown 11629), no_photo 4287, waiting locks 0.
- Laptop: saved 402591, waiting 1298295, failed 22531, 16.20 GB. R2 uploaded 250231 at 06:28 local, rclone.log empty.
- New refused host www.soriana.com (10 now pending the app list; deploy needs owner yes).
- cpdb-autopilot dispatched.

## 2026-12-24 13:31 UTC - check
- listings 929849 (+993), products 190986, ingredients 29166 (+53), nutrition 12596 (suspect 921, shown 11675), no_photo 4142 (-145), waiting locks 0.
- Laptop: saved 470022, waiting 1229646, failed 23748, 19.50 GB. R2 uploaded 308959 at 08:27 local, rclone.log empty.
- Refused hosts unchanged; 10 still pending the app list (needs owner yes).
- cpdb-autopilot dispatched.

## 2026-12-24 13:45 UTC - flat window found and fixed
- discovery-auto 09:50 failed at load: a JSON-LD object in a text field stopped the COPY, so every file after it was not loaded. Added ext/clean_rows.py step to cpdb-crawl (64 tests pass), re-dispatched discovery-auto.
- GitHub cron for cpdb-autopilot barely fires, so collection only advances on check-ins: check-ins now hourly.

## 2026-12-24 15:52 UTC - check
- listings 929996, products 191061 (+75), ingredients 29192 (+26), nutrition 12611 (suspect 921, shown 11690), no_photo 4142, waiting locks 0.
- Laptop: saved 547777, waiting 1147742, failed 27899, 22.80 GB. R2 uploaded 392161 at 10:50 local, rclone.log empty.
- Long crawls (discovery, eanimg, ocr) still running; fixed discovery run is queued behind the 13:31 one. Re-check whether listings rise after it loads.

## 2026-12-24 16:40 UTC - check
- listings 930848, products 191061, ingredients 29252 (+60 since 15:52), locks 0.
- Laptop: saved 561620, waiting 1132739, failed 29059, 23.37 GB. R2 uploaded 411510 at 11:34 local, rclone.log empty.
- Discovery run with the row-cleaning fix (51595409100) is running since the earlier one finished; load not yet confirmed.
- cpdb-ocr "cancelled" runs = 330 min job limit reached during the second reader; reads are saved as they go, no change made.

## 2026-12-24 17:23 UTC - pictures from refused hosts (owner: "do not skip, find another way")
- 20 refused hosts: 5325 products touched, 2639 left with no usable picture (only 4 had another one in our listings).
- ext/refused_hosts.txt + barcode_pics.py now treat these as missing and search Open*Facts, store catalogs and store pages by exact barcode; old links backed up in cpdb.img_bak_barcode_pics. Run 51633757871 dispatched.

## 2026-12-24 18:07 UTC - check
- listings 930848, products 191061, ingredients 29288 (+36 since 16:40).
- Laptop: saved 587152, waiting 1104448, failed 31816, 24.50 GB (~17k/h, slower than the morning). R2 uploaded 444166 at 13:05 local, rclone.log empty.
- barcode-pics run 51633757871 still in the store-catalog stage (candidates so far: 105 store, 26 open databases). Image search waits for it.
- Fixed discovery run 51595409100 and eanimg run 51595263182 still running; load not confirmed yet.

## 2026-12-24 20:10 UTC - picture search results
- barcode-pics 51633757871: 19 filled. Store catalog matches for several hundred more were not verified: the check burst requests and each *.vteximg.com.br host was dropped after 403/429 (code not logged).
- apply now asks one picture per host per second, waits when told (429), stops on a refusal, logs the code. Run pics-apply dispatched: apply, image search (strict), apply.
- Laptop saved 696006, waiting 986776; R2 531764. New refused hosts added: farmacosta, vitau.mx, ecofarma.co.
- Next: after pics-apply, add a list file in photos_all\lists for the newly filled barcodes.

## 2026-12-24 21:40 UTC check
- pics-apply 51658488427: 20 pictures filled; VTEX picture CDN answered 429 on every store name; image search stopped on HTTP 400 (nothing marked as searched). Now: one shared queue for that CDN (1 request / 5 s), search prints the answer; re-run 51671287592 in progress. If the CDN still answers 429, leave it.
- A data rebuild had put refused-site links back over 36 filled pictures. Fixed with a database guard (ext/db/keep_good_pics.sql); links restored.
- 3 filled pictures checked by eye: all the right product.
- Laptop list c_fill_0001.tsv (1,906 pictures) added. New refused host: www.ecofarmacias.cl.
- Laptop 16:35 local: saved 777803, waiting 896483, failed 49134, 31.65 GB. R2 599241.
- listings 937295, products 191061, ingredients 29347.

## 2026-12-24 23:01 UTC check
- pics-apply 51671287592: 0 filled. VTEX picture CDN answered 429 even at 1 request / 5 s: picture checks no longer ask it (barcode_pics.cdn_off).
- Image search: Serper answered "Not enough credits" (HTTP 400). Stays off until the owner decides; Brave/SerpApi reset Jan 1.
- Filled pictures kept: 1850 of 1872, none reverted to a refused site since the guard. No new fills, so no new laptop list.
- Discovery 51658822771 still running.
- Laptop 18:01 local: saved 800982, waiting 871599, failed 50837, 32.58 GB. R2 630198.
- listings 937295, products 191061, ingredients 29352.

## 2026-12-25 02:08 UTC check
- Discovery 51658822771 loaded 1,937 rows. Why so few: all 10 sites crawled were foreign, so only already-known barcodes are kept (by design). Crawl queue now takes Colombian (.co) sites first (20 waiting).
- New discovery and listing-ingredient runs started. Filled pictures kept 1850/1872, none reverted to a refused site.
- Laptop 21:09 local: saved 839042, waiting 831377, failed 52998, 34.13 GB; R2 691780. About 12-13k/h (slower); it is in b_more_0025, a mix of small pharmacy/beauty sites. Cause not confirmed.
- listings 939395, products 191061, ingredients 29375.

## 2026-12-25 06:13 UTC check
- Discovery 51707128306 (started before the Colombian-first change) loaded 2,226 rows; dermamedical.com.co alone 724. Next discovery run is the first with the new order.
- Store pictures had replaced some verified ones on a rebuild: guard now keeps verified pictures; restored.
- Laptop 01:13 local: saved 1055340, waiting 604292, failed 63784, 43.38 GB; R2 867696. Speed back to about 53k/h. New hosts that refuse it are in ext/refused_hosts.txt.
- listings 941621, products 191140, ingredients 29414.

## 2026-12-25 12:16 UTC check
- Colombian-first works: discovery 51737864578 loaded 11,271 rows (previous 2,226), all 10 sites .co. About 10 .co sites left in the queue.
- Domains stuck in "probing" for more than 12 h put back to "new" so they get probed again.
- Laptop 07:17 local: saved 1392806, waiting 243140, failed 87471, 55.28 GB; R2 1085774, nothing waiting to upload.
- Filled pictures 1872/1872 in place. listings 951919, products 191202, ingredients 29501.

## 2026-12-25 17:10 UTC check
- Discovery 51783796964 loaded 6,955 rows (all .co). The .co queue is now empty, so 62 Colombian store candidates were added to seed_domains.txt for probing.
- Laptop 12:10 local: saved 1595070, waiting 20072, failed 108277, 62.44 GB; all uploaded to R2 (nothing waiting).
- Filled pictures 1872/1872 in place. listings 959196, products 191236, ingredients 29520.

## 2026-12-26 04:00 UTC check
- Of the new store candidates, 1 passed the probe (tul.com.co, 2014 rows loaded); 59 dead (many guessed addresses or no readable product codes).
- Discovery 51819971901 loaded 3455 rows. listings 966521, products 191289, ingredients 29626; filled pictures 1872/1872.
- Laptop downloader FINISHED (saved 1613144, failed 110068); R2 waiting 0.
- Failed analysis: 52176 on refused sites (not retried); 20906 had a literal {width} template in the link: fixed list c_fill_0002 running via photos_all/retry_photos.ps1 (reads lists_retry only, refused hosts blocked). Mover to be started after it finishes.
- 111 products had a store/brand logo as picture: backed up in cpdb.img_bak_logo_pics, cleared; trigger zz_drop_logo_pics keeps them out.

## 2026-12-26 05:10 UTC
- Laptop retry FINISHED: saved_total 1,634,037 (retry 20,658 of 20,906). failed.tsv: 85 rows, all www.supplementhills.com 404. Refused sites not re-asked.
- R2 mover restarted 04:57 UTC; uploading in batches of 2,000.
- listings 966,521; products 191,289; ingredients 29,640. crawl/autopilot green, 2 ocr runs in progress.
- Store search: regional chains found (Mercacentro, Mercamio, Euro, Megatiendas, Canaveral) are already in domain_registry, most dead (no readable barcodes). Added canastto.com (multi-store marketplace named by Portafolio) as a new seed.

## 2026-12-26 06:02 UTC
- R2 mover: see r2_progress.txt (checked 06:01 UTC).
- listings 967,052; products 191,289; ingredients 29,655. crawl/autopilot green, discovery and 2 ocr runs in progress; nothing re-dispatched.
- canastto.com probed: dead (no barcodes).

## 2026-12-26 09:10 UTC
- listings 968,160; products 191,290; ingredients 29,683. crawl green, 2 ocr runs in progress; autopilot re-dispatched.
- Why products are flat: of 968,160 listings, 333,698 have no barcode and 16,355 carry store codes; products = every valid GTIN in listings (loader REBUILD), ~3 listings per product. Top 20 sources in last 24h: barcoded listings were already known (49 exceptions, dl_cruzpet_com_co).
- Next growth source for new barcodes: app scan-miss/contribute flow (exists) once there are users.

## 2026-12-26 13:16 UTC
- listings 968,687; products 191,290; ingredients 29,710; nutrition 12,805; label_reads 961,146.
- OCR had no run in progress (both hit the time limit); dispatched 2x3000 (run 51952464731, in progress). crawl green; autopilot dispatched.
- OCR yield is low: about 2% of picture reads produce ingredient text (last 14 h). Next check: look at yield by picture source/position and prioritise the productive ones.

## 2026-12-26 17:16 UTC check — photo reading order
- Crawl and autopilot green; OCR run 51952464731 in progress. Listings 969,658; products 191,290; ingredients 29,725; nutrition 12,805.
- Earlier "about 2% of reads give ingredient text" counted shared-picture skips as reads. Without them: openbeautyfacts 35%, colsubsidio 18%, locatel 16%, openfoodfacts 16% (3 days).
- ocr_batch.py: hosts with >=10% usable ingredient reads now go first (goodhost). Real gain is small: about 500 products with unread non-first photos on colsubsidio/locatel. Their other ~8,800 unread are first (front) pictures, still excluded; no quality gate changed.
- ocr_batch.py: a 403 or 429 now stops that host for the rest of the batch (not recorded as read); hosts in refused_hosts.txt are never asked.
- Tested: fetch rules (200/404/403/429/refused), 71 tests pass, selection query run read-only.

## 2026-12-26 21:24 UTC check
- Crawl, autopilot, load green. OCR run 51993474044 (18:58 UTC, includes 6f6035a) in progress; DONE line not yet available. So far 68 ingredient reads from 3,361 real reads; priority hosts 5 of 78. Refused hosts (farmacosta, flamingo, zenu) are skipped as intended (logged as download).
- Listings 971,703; products 191,290; ingredients 29,733; nutrition 12,808.
- Suspect nutrition: 917 rows. Tried putting them first in PICK; read-only test showed only 2 of 600 picks (shard 0) are suspect, so they have almost no eligible unread picture. Change NOT applied. They need new label photos (picture-search credits return Jan 1) or an evidence-based change to the first-picture rule.

## 2026-12-27 01:29 UTC check
- Crawl, autopilot, load green. OCR run 52019881696 in progress.
- Run 51993474044 DONE ing 10 + 21 = 31 (previous run 62, earlier 71 and 98). colsubsidio/locatel non-first photos were largely read in the previous window (406 reads then, 82 now); likely pool depletion, not proven.
- Listings 977,994; products 191,291; ingredients 29,769; nutrition 12,810.
- Front (first) pictures of colsubsidio/locatel already read by other paths: 11 of 371 real reads had ingredients (3%), above the run average (1.5%). ocr_batch.py PICK now includes them (8,614 unread, 7,786 products without ingredients; expected ~200-250 lists). Quality gates and shared-picture skip unchanged. 71 tests pass.
- 2026-12-27 03:30 UTC growth push (owner: growth flat; mine more label photos; realign):
  - Store-page ingredients: probed 232 hosts, applied 10 sources: +330 lists (ingredients 29,769 -> 30,104; nutrition 12,819). 7 more sources applying; all added to the periodic list. Heading word repeated as first item is now removed.
  - First pictures of Colsubsidio/Locatel now OCR-eligible (about 3% yield measured); effect not yet verified.
  - Store photo galleries: ~170 WooCommerce pages had a gallery, none had a second picture. Method closed. The test asked saludmarket (a refused site) once, got 403 and stopped; the test now skips refused sites.
  - Food: most pictures of products lacking data are already read; growth needs new pictures or text sources. Three helpers researching store brands, beauty brands, food makers.
  - DIRECTIVES.md updated to item 49 with a compliance table.
- 2026-12-27 04:10 UTC: found that spec fields NAMED for the list (Carulla/Medipiel/D1 "Componentes") were never read. Fixed (80 dry-run samples checked, emoji adverts and analysis tables rejected): +1,029 lists. Ingredients 31,154; nutrition 12,828. Store-page run 2: +18.
  - Helper scouting: Exito/Carulla/Olimpica/Megatiendas/Mercacentro, Magna already covered. New: samycosmetics.com (VTEX, robots allows) - crawl "samy" dispatched; check listings + ingredients after it ends. Food makers: sites that refused robots (Corona, Doria, Tosh, Zenu, Jet) stay skipped.
  - Helpers reported a few fetches on refused/disallowed paths (Carulla /s once; some brand pages before the block showed); nothing from them was stored.
  - To check: more spec keys/sources with unread named fields; Kroma crawl status.


## 2026-12-27 07:35 UTC check
- Since 01:29 UTC: listings 977,994 -> 981,906; products 191,291 -> 191,363; ingredients 29,769 -> 31,513 (only +9 since 04:47); nutrition 12,810 -> 12,834.
- OCR run 52043839247 (first with colsubsidio/locatel front pictures): no crash seen; shard 0 DONE ing 6 + second reader 7 (earlier shards gave 31 and 62). Front-picture reads with ingredients: colsubsidio 95/1875, locatel 139/4780; 0 and 1 download errors. 5 stored values spot-checked against product names: plausible, nothing reverted.
- Why flat: 118,825 of 159,850 products without ingredients already have a photo read, so re-reading gives little; new photos/sources are needed. 102 of 270 products with an ingredient read since 01:40 still have none (check which gate rejects them before touching any gate).
- Re-dispatched cpdb-autopilot (last tick 02:22): started OCR, webdisc, gemfinder, brandmatch. eanimg-auto 52043856288 still in its crawl step after 5 h; eanimg-wide waits for it.

## 2026-12-27 09:40 UTC check
- Autopilot 09:26 ran; OCR 52075780058 and crawls (eanimg-wide, imgapi-auto, discovery-auto) active.
- "Ingredients read but empty" (108 products since 01:40): all flagged ingredients_low_quality; 8 samples were garbled or marketing text. Gate unchanged.
- First-reader yield since 07:30: 6 ingredient lists in 5,812 reads. Second reader is far more productive (shard 0 of 52043839247: ing 7, nut 10 from 800 products); 1,507 products were waiting for it, so cpdb-ocr-second was dispatched (400 x 4 shards).
- Text methods (listing_ingredients, page_ingredients) are already on the autopilot. No new source added yet; next candidate to verify: maker technical sheets / brand product pages (DATA_PLAN_NONFOOD 3.x, row 4).

## 2026-12-27 15:15 UTC check
- cpdb-ocr-second 52089562710: 1,158 products -> ing 27, nut 23.
- Brand-page adapters (crawler/brand_sites.py, config/brand_sites.json) and cosmetic/cleaning sheets (DATA_PLAN_NONFOOD B, C) were never built; only food sheets (ficha_tecnica, ficha_colombina).
- Probe (run 52128406947, ext/kipclin_fichas.txt, 21 distributor sheets, nothing loaded): barcodes on 4 sheets (5 codes; 4 are in products, all lacking ingredients); usable text mostly generic class lists; parser picks wrong sections on Berhlan/Blancox layouts. Not scaled.
- ProColombia sheets not probed yet (export catalogue; search result showed INCI but no barcode).
- Autopilot re-dispatched 15:13 (last GitHub cron run was 09:26); OCR and crawls active.

## 2026-12-27 20:25 UTC
- eanimg-wide 52122014847: success, 1,316 rows loaded.
- Found: ean_image_probe did not read the refused/blocked lists, so learned templates asked saludmarket.com.co (registry 'blocked'; 403 seen earlier), farmalisto.com.co and farmacosta.com.co (refused_hosts). Run 52166141421 cancelled.
- Fixed: probe skips refused/blocked sites (www/subdomain aware), stops a host at the first 403/429 (object-storage XML 403 = missing file); hosts added to refused_hosts.txt. Tested with fake responses. Links already stored were NOT removed (owner to decide).

## 2026-12-27 21:25 UTC
- Checked the other scheduled fetchers: gemini_source_finder did not read the refused/blocked lists (gemfinder-auto ran 21:01 without them); ocr_batch/ocr_second read only the txt file, not registry 'blocked'. Fixed all three and tested with fake responses (no requests to listed sites; source finder stops a site at 401/403/429).
- 21:17 check: OCR 52170924533 running (15:13 run succeeded), discovery-auto running, autopilot re-dispatched, waiting queue 163 (no second reader). Ingredients 31,646 (+76), nutrition 12,852 (+1), products 191,572. eanimg-wide 27000 still running.

## 2026-12-28 00:10 UTC
- Owner: pictures go to our own storage, nothing is dropped. Links from saludmarket/farmalisto/farmacosta and any stored copies are kept; no new downloads from them.
- photo.js now blocks the whole refused_hosts list (www/subdomain aware); 250 tests pass; NOT deployed.
- Gap: since the laptop copy finished, a new picture is stored in R2 only when first viewed. Copier to be built.
- Not deployed: location price + fallbacks, iOS 1.2.0 (run 52065948258), this photo.js change.

## 2026-12-28 00:40 UTC - deployed with owner's yes
- Web/Worker deployed (1d543ce): location price + fallbacks, allergy/diet check on suggested swaps for guests, refused-site blocking, picture copy mode.
- iOS 1.2.0 build 8 released to ios-latest (native run 52193528781, unit+UI tests passed).
- Picture copy: cpdb-photos-copy (run 52196081609, then every 6 h via autopilot); 397,138 unique links. Repo CF token cannot use R2, so it goes through the Worker; state in cpdb.photo_copy. Refused-site pictures not already stored need other sources (barcode_pics).
- New refusals: farmaciabaviera.es, farmaciahilario.es, cdn.tax-free.no, farmaviesques.com.

## 2026-12-28 01:45 UTC - owner's two scans traced (Alpina Parmesano 7702001012084, Fruco 7702047005330)
- Cause 1: every miner treated "nutrition present" as done, even when the app cannot score it (old flat shape, or a required
  value missing: energy, sugars, saturated fat, sodium, protein). Such products were never mined again. Now cpdb.nut_missing()
  (ext/nut_rules.py) is the rule in ocr_batch and ocr_second; a complete strict-passing table replaces an incomplete one.
- Cause 2: labels in the simplified format print "No es fuente significativa de ..." instead of a row (Res. 810/2021 art. 10.7,
  table 2: such amounts are declared as zero). The parser left those values empty. Now filled as 0 and recorded in
  nutrition.completed; also a part of a whole that is 0 (saturated when fat is 0). A read value is never changed.
- Applied to stored tables with no new reads (nutrition_complete_job.py, backup cpdb.nut_bak_complete): 1,557 incomplete,
  678 touched, 512 now scoreable. 6 samples and both sodium-zero cases checked against the label text.
- Second reader dry run on the newly eligible products: shard 1 gave 63 tables from 150 products. Real run started (1500/shard).
- exito.com answers a bot challenge (403): not used. Carulla carries the same group's label photos.
- Other miners still use the old rule (api_image_search, gemini_source_finder, label_images_job, ean_image_probe): to change next.

## 2026-12-28 03:05 UTC - leak hunt (see LEAKS.md)
- 14,484 categories restored from the stores; about 5,800 products left "other" (2,838 to food). 142 products had another product's data hidden, 19 per-portion tables marked suspect.
- Food scoreable: ~8,240 -> 8,969. Second reader 52206144120 (2,500/shard) still running: 2,204 products re-read so far, 295 tables, 109 ingredient lists.
- Alpina parmesano and Fruco score in the live app. Parmesan ingredients: none of our 24 photos show them.
- eanimg-wide 52166405233 hit the 350 min limit; 527 rows loaded; refused sites left out as intended.
- Edge cases to review: tonic water -> alcohol, dog pads -> personal care, pet medicine -> medicine.

## 2026-12-28 03:25 UTC check
- Ingredients 31,737 (+91 since 21:17 UTC), nutrition tables 12,861 (+9), foods with a scoreable table 8,988. Re-read so far: 2,870 products, 336 tables, 142 ingredient lists (52206144120 still running, so no second run added).
- Gate audit (600 discarded photos, 466 readable): 1 useful label missed. The quick first look is right; most pictures are fronts. Reading more of them will not grow coverage: new back-of-pack sources are needed (LEAKS.md, L8).
- OCR 52170924533 finished: 7,819 photos in two shards gave 94 ingredient lists and 7 tables, plus 8 and 6 from the second reader.
- eanimg-wide 37000 slice stopped: eanimg-auto was running against the same sites. Restart it when that ends.
- gemfinder-auto has not run since the blocked-site fix, so it is not yet verified live.

### 2026-12-28 ~05:15 UTC - raw data pass
Owner: "is obvious that we are wasting raw data". See LEAKS.md L12-L16. Before: 8,988 foods scoreable, 31,737 with ingredients, 1,666 of 7,011 widely sold foods complete.
Second reader now re-reads 10,087 products (19,810 photos) whose table was lost, most-sold first, never idle (autopilot); consensus every 6 h.
Searched for text tables at Postobon, PepsiCo/Quaker, Bimbo, Abbott, Colombina: none found, those need label photos.
### 2026-12-28 05:30 UTC - result of the pass
Scoreable foods 8,988 -> 9,676; ingredients 31,737 -> 33,079; widely sold foods (3+ stores) complete 1,666 -> 1,870 of 7,011.
Re-read: 546 of 10,087 products. Of the first 377 (the hardest, most-sold): 214 show a table, 34 solved by the reader alone, 163 photos have no table at all -> need other pictures.
Bench 72/77 right, 0 wrong (old parser 31/77). Consensus on 272 known tables: 95-98 % per nutrient, added sugars 93 %.
Picture copy: 364,931 links in our storage; 8,234 on sites that refuse us, 18,597 unusable, 4,928 robots. 384 'stopped' rows cleared for a new try.
### 2026-12-28 07:10 UTC - continuous mining widened
Scoreable foods 9,676 -> 10,908; ingredients 33,079 -> 33,169; widely sold complete 1,870 -> 2,090 of 7,107.
Running: second reader 12 shards (rv3, ingredients too), best-seller photos 8 shards, 10 store crawls (240 stores), heartbeat every 20 min.
Gemini source finder: stopped since 2026-12-23, project monthly spending cap reached (owner's setting). Serper credits used up; Brave and SerpApi reset 1 January.
91 pet snacks were in food for about 10 minutes (07:52-08:02 local tool time) after the section rule; corrected, test added.
### 2026-12-28 08:00 UTC - load step repaired
One price written "59,500" had stopped a load: 35 new stores, 3,310 barcodes waiting outside the catalog. Fixed, reloaded: products 191,761 -> 194,878.
Two full rebuilds from runs started on older code held the catalog for 20 minutes each; stopped (their store rows were already saved) and reloaded with the new loader.
Loader now touches new listings only, also in cpdb-load.yml. Price step 22 min -> 7 s. Unchecked ingredient copy switched off.
### 2026-12-28 09:25 UTC - closing numbers of this round
Products 191,761 -> 206,165. Foods with a usable table 9,676 -> 11,290 (38 with a value contradicted by the label's portion column hidden, see L28). Ingredients 33,079 -> 33,545.
Widely sold foods complete 1,870 of 7,011 -> 2,125 of 7,144. Most new products are cosmetics, pet and other goods: foods grew by about 650 only.
About 1,520 products moved to their right section (pet, protein powders, sanitary towels, hot-dog bread). 9 store crawls running, about 860 stores still to visit.
### 2026-12-28 11:35 UTC
New loader: five loads finished, no reader blocked. Leaks L29-L33 found and fixed (see LEAKS.md). Running: full-size re-read on 14 machines, eight store crawls with food stores first, photo copy.
### 2026-12-28 16:00 UTC
Full-size re-read finished: 4,154 photos, 7 tables, 5 lists (most thumbnails had a full copy already read). Five older web-index snapshots: 231 new addresses, 36 Colombian stores still to visit. Readers' endless loop closed (L34).
Colanta label PDFs (taken off the site, stored copies): 8 lists, 1 table, exact product matches only.
### 2026-12-28 20:10 UTC
Crawl loss (L35) and water (L36) fixed. Red Bull Colombia page: 9 products (table), fat/protein zero from the maker Mexico page and the calorie sum. Gatorade, Ensure Advance: no official Colombian table found online.
### 2026-12-29 00:20 UTC
Gemini: free budget only (directive 50); all cpdb workflows read GEMINI_FREE_KEY, finder off until that secret exists. Failed crawl discovery-e: 91 stores requeued. Mr Tea, Nescafe Tradicion, Monster: only foreign or third-party tables found, nothing stored. 142 widely sold single-ingredient foods (739 in all) have a list but no table: official ICBF composition table is an option, owner decision.

## 2026-12-29 05:15 UTC – ICBF check and shared values
- ICBF fill approved by the owner (fresh single foods). Findings: the 2018 PDF is page images only; the 2015 PDF (minsalud.gov.co, robots allow) has text: proximal p.114-156, minerals 158-192, fatty acids 226-250, sugars only in Annex A (p.256-258) for a few dozen foods, several per dry weight (banana 64 g, mango 47.6 g). No sugars for pear, apple, date, spinach, egg. Our rule needs sugars, so NOTHING was filled from ICBF. Asked the owner about USDA FoodData Central (public domain) instead.
- shared_values.py: 549 lists and 53 tables hidden (207 of the lists were recipes). Old values in the fill logs.

## 2026-12-29 05:45 UTC – USDA reference values for fresh foods (owner said yes 00:14 Bogota)
- reference_foods.py: 68 fresh foods filled (14 widely sold), source usda_reference, note in the table; daily with identity-auto. Only fresh fruit, vegetables, eggs and natural dates; processed items refused.
- Left empty, USDA row lacks a required value: uchuva, lulo, yerbabuena, mangostino.
- Prepared, NOT deployed: product.js says "Valor de referencia (USDA), no es de la etiqueta" instead of "del empaque". Needs the owner's yes.
- Seen: the WHO sodium-per-calorie gate caps spinach, celery, carrot, kale at 74 because they have so few calories. Scoring change, owner decision.

## 2026-12-29 07:15 UTC – new shop source, follow-up check
- Autopilot OK, Gemini step skipped (no free key). No crawl runs lost.
- cc_hosts.py: Common Crawl's public list of all domains (126,131,366) -> 7,853 unseen names with Colombia/a city outside .co; 1,553 with shop words go first. Weekly in autopilot. First 1,401 checked: 112 readable shops. 6,455 waiting.
- Quarantine and section fixes: LEAKS L38, L39.
- Counts after clean-up: products 213,875; foods 53,998; foods with table 11,748; lists 33,852; widely sold complete 2,165 of 7,254.
- Waiting for the owner: deploy of the USDA wording (product.js) and the sodium rule for vegetables.

## 2026-12-29 12:55 UTC – shop gate repaired
- 3,250 of 7,889 new sites checked, 186 readable; 4,639 waiting; five runs of 450 started with the working gate.
- LEAKS L40 (gate had crashed since Dec 28), L41 (database restart). 102 tests.
- Counts after the clean-up: products 207,998; foods 53,552; tables 11,755; lists 33,972; widely sold complete 2,174 of 7,254.

## 2026-12-29 15:05 UTC – label photos read by careful readers
- Owner: coverage grows too slowly. Finding: 7,351 foods had a label photo whose text our free reader saw but could not read into data.
- label_pack.py packs those photos; helpers (Sonnet) copy the label into ext/vision_in/*.jsonl under strict rules; vision_apply.py stores through our own strict checks, logs in cpdb.vision_reads. 17 of 17 sampled tables exact.
- First 1,886 products: about 540 tables and 160 lists stored. Reader warnings (prepared values, other barcode, misprint, all-zero without brand) refuse the value.
- vtex picture hosts refuse us: about 1,900 pictures not fetched, respected.
- App: USDA wording deployed 14:20 UTC on the owner's yes, verified live.
- 15:25 UTC: third pack (508 foods without a price) stored; 23 of 23 sampled tables exact. Pool of 2,385 widely sold foods with photos but no label text: sampled, almost all front-of-pack pictures, nothing to read. Next routes: photos of back labels, maker sources, USDA reference values for plain staples (about 6,600 foods, 730 widely sold; owner decision).

## 2026-12-29 16:00 UTC – plain staples from USDA (owner's yes, 10:31 Bogota)
- ext/reference_staples.py (rules + 60 USDA rows), used by reference_foods.py: 2,601 tables stored, 379 widely sold. Coffee and tea = plain drink per 100 ml.
- First dry run matched 2,994 names; reading them all removed about 390: "cafe" the colour (desks, socks, closets), beef "almendra", contact lenses, ice cream, dishes, flavoured or salted versions, a sweetener. Nuts need natural/raw/unsalted in the name.
- Left out (USDA lacks a value): panela, laurel, romero, chia, quinoa, cargamanto, arborio. Raw fish needs a one-item list. Raw meat not filled.
- Runs daily with identity-auto. App: disclaimer reworded (it said "Alimento fresco"), tested, NOT deployed: needs the owner's yes.
- Counts: products 211,047; foods 53,607; tables 15,193; lists 34,207; widely sold with table 4,134, complete 2,414 of 7,179.
- 15:40 check: shop gate runs without errors; new sites waiting 840; three extra runs started. Last 24 h: USDA 2,669, careful readers 816 tables / 221 lists, shop pages almost none: label photos are the source that matters.

## 2026-12-29 17:00 UTC – owner's phone: rosquillas 49 "too harsh?", "Sin conexion" in better options
- Score checked: label values right (271 mg / 36 g = 753 mg/100 g). Nutri-Score 2023: energy 4 + saturated fat 2 + salt 9 = 15, minus fibre 1 = 14 = D. Protein (15 g) does not count at 11+ points. Class D is capped at 49. Not changed.
- "Sin conexion" was a slow server: better options joined the price view (whole price history) to the candidates, 16-24 s; the app gives up at 12 s. Prices now asked by barcode (28 ms). 3 s cold on real data.
- Types: snacks typed as rice/cheese/salt/meat by ingredient or flavour, cooking cream as milk, ravioli as meat, spreads as salt. Fixed with tests; table refilled, index created (it was missing), daily refill (42,343 newer products had no type).
- iPhone app: a timeout no longer says "no connection"; names no longer end in "x"; size taken from the name when the shop gives none (server).
- NOT deployed: server and app release wait for the owner's yes.

## 2026-12-29 20:30 UTC – scheduled check
- Shop queue is empty (840 -> 0): products 211,248, tables 15,197, lists 34,216. New shops bring products, almost no labels.
- Label photos on hosts that serve us are used up: pack of 2,000 candidates gave 7 products (2 stored, 1 refused because the barcode on the label differs). About 1,990 label pictures sit on vtex hosts that refuse us.
- Copying a table from another size of the same brand+name: measured on 1,853 pairs, only 650 agree on all values (173 of 196 when the ingredient list is also equal). NOT done.
- Maker sites: Alpina pages print no ingredient list; Colanta already read; Zenu refuses; the Nutresa shop refuses ClaudeBot -> blocked (benet.com.co, tiendanutresaencasa.com). Its ~700 listings stay for now: owner decision.
- Leak fixed: page_crawl and four other crawlers asked robots.txt only for our own name. New ext/robots_rules.py (tests); 2,558 shops re-checked, 7 more refuse -> blocked.
- Waiting for the owner's yes: server deploy (better options speed, USDA text, types, sizes) and iPhone release.
- Leak: 58 products had a piece of the nutrition table as their ingredient list (Arroz Diana: "NUTRICIONAL Composicion por porcion"); the cleaner had no rule for lists that START as a table and was never on a schedule. Rule + test added, now daily with identity-auto. About 180 lists hidden (table pieces and cut-off lists), 7 trimmed; old text kept in ingredients_fill_log.

## 2026-12-29 evening: data we held but had not read (owner: "a lot of data that are useful but we did not parse properly")
- Label photos in our own storage never read: 2,483 products read by 21 careful readers (24 of 24 random checks equal to the label) -> 858 tables, 406 ingredient lists (batches e_000-e_062).
- Store "Componentes" fields: the gate refused full lists for harmless words ("<1%", "58% min", "para saborizar"). BENIGN rule only for lists of 8+ known words with all brackets closed; shortened lists stay out (tests) -> 68 lists.
- OFF/USDA tables: a part of a whole that is 0 is 0, sodium = salt/2.5, only when the energy agrees with the macros -> 179 tables completed.
- Jumbo portion fields: NOT used. Against careful label readings of the same barcode the fields themselves differ in about 1 of 3 (arveja 25 vs 90 kcal, sardines 109 vs 172), whatever the basis.
- Tables 15,198 -> 16,233 foods; widely sold with table 4,137 -> 4,331, complete 2,416 -> 2,574.
- 35,580 pictures of 14,422 foods without a table were never read by the machine reader: it dropped the first picture of every listing and gave up on shops that refuse us although we hold a copy. ocr_batch mode "own" reads them (run started 23:4x UTC, 10 shards). After it: label_pack + careful readers.
- Photos marked "no label text": 30 products checked by eye, 1 had a label. The verdict is right; those foods need a new source.
- 12 agents search the web as text for 480 best sellers without a table (/tmp/pk/web, batches g_).
- About 150 razors, body oils, toothpastes and towels sat among the foods: rule and tests in flags.py.

## 2026-12-29 night: Open Food Facts nutrition was coming in empty; web text search; release
- Since OFF schema 1003 the dump has no "nutriments"; values are in nutrition.input_sets. Our importer stored {} for 19,362 of 23,109 records. New ext/off_nutrition.py (tests), weekly in the autopilot. Of 8,296 records we need, 3,693 have a typed table.
- Gates: same barcode, no store-internal codes, shared name word, light/sugar-free must agree, columns must agree, energy inside the product type range, then the label gates. Against labels read by eye: Colombian records 13% differ on 2+ values, foreign records 19% -> Colombian stored, 804 foreign ones held (flag --abroad, owner decision).
- 12 web text agents, 480 best sellers: 214 pages certain, about 97 usable tables, 39 lists (batches g_). 79 of them came from Open Food Facts, which is how the leak was found. Paid Parallel search credit is used up.
- Released with the owner's yes (20:32 local): server deploy run 52655503188, iPhone 1.2.1 build 9 (native run 52655505757).
- To improve: better options for Oreo start with a pancake mix (product type too wide).

## 2026-12-29 22:45: local labels first, foreign tables second (owner, 21:20)
- Open Food Facts label photos: 2,405 products, 3,051 photos from their official bulk copy on AWS (the image server answered 429 and was left alone). 20 careful readers; 24 of 24 random checks equal to the photo. Stored 978 tables, 204 lists (batches h_). ext/off_photo_pack.py.
- 679 of the 800 held foreign tables had a label photo. Then 319 foreign tables stored for barcodes with no usable label (reading missing or incomplete); 22 stopped because the photo was another product or two values differed.
- New measure, typed table against its own label photo, foreign records: 422 same, 63 one value differs, 45 two or more differ (8.5% of 530). Better than the first estimate of 19% (that sample was 90 products and mixed label versions).
- Imported labels print salt: converter now knows sel/salz/sale/zout.
- Tables 17,112 -> 18,388 foods; lists 13,369 -> 13,473; widely sold with table 4,569 -> 4,688; complete 2,710 -> 2,777 of 7,165.
- 2026-12-29 23:20 Makro: the shop's sitemap is empty, so our probe called it dead. Its category pages carry name, barcode, price and the ingredient text of 50 products each (LEAKS L47). New crawler ext/makro_crawl.py. Farmatodo stays excluded (its llms.txt refuses intensive scraping).
- 2026-12-30 01:05 Makro crawl done: 4,212 products, 3,851 barcodes, 3,998 ingredient texts, 657 foods it can fill. Never-read pictures: 74k reads gave 464 label texts, 176 products packed and read (i_000-i_004), 12 of 12 checked equal.
- 2026-12-30 01:25 Night round. Lists 13,473 -> 14,921, foods with table and list 8,722 -> 10,189, widely sold complete 2,777 -> 3,013 of 7,336 (1,400 of it: one-food staples such as coffee, sugar, lentils, whose label needs no list; rice, salt, flour and refined oils left out). 176 label photos read (51 tables, 47 lists). 564 lists from shop fields never read before, 108 marketing texts exchanged for the real INCI list. Wrong lists stored without a gate were taken back (buffalo milk on Hatsu sodas etc.), logged with the old text. Makro: only lists with the label's own heading are used for foods (14 of 14 agree); buyers' summaries refused.
- Running: fithub_render (3 shards, until ~05:00 local), shop queue with 59 revived sites, galenica. Next: fithub_match.py -> vision_apply (check 25 pairs first), reprobe2 results, horeca.makro.
- 2026-12-30 04:25 Fithub (3 render shards, 1,256 pages with text) and Colanta's own tables (579 pictures, 30 needed and read, 6 of 6 checked equal) stored: 174 + 56 products, 108 tables, 204 lists. Fithub trust test on 128 products we already held: energy, fat, carbohydrate and protein agree in nearly all; lists need the "food in the name must be in the list" rule. con/sin error found in the pairs before storing; 40 old shop pages with that error unlinked.
- Autopilot check: identity-auto, flags-auto, namematch-auto, nutspecs-auto, webdisc-auto ran without errors. Next: other maker sites with a picture table behind a button (colanta_maker.py as the model), horeca.makro, nestlefamilynes (709 pages).

## 2026-12-30, 11:00 local: maker sites and pictures the shops named themselves
- `maker_pages.py` keeps title, label text and pictures of 21 maker sites (robots first, 15 minutes a site). Label data found on Nestle FamilyNes, Del Vecchio, Dulces del Valle (text) and Colacteos, Levapan (table pictures). Nothing usable: Comapan, Bucanero, Popsy, Toning, Servipan, Vitamar, Casa Luker, La Constancia, Hatsu, Sary, Haz de Oros, Abbott (pictures without a table).
- 101 products paired page by page (`maker_text_pairs.py`, exact words must / must not), all 21 table pictures read by eye: 100 written, 43 tables and 74 lists. The prepared-drink column was never used (Nestum, Klim, Nan: lists only). Pandeyuca and pandebono mixes left out: their table is of the baked product.
- `label_pack.py` MODE=named: 791 products whose shop named the file "tabla nutricional" or "ingredientes" and where our own reader got nothing. Read by careful readers, 12 of 12 checked equal, 82 written (36 tables, 46 lists). Most were supplements with portions under 15 g or pictures of another product.
- Galenica: 79 rows, 1 barcode, no lists. Blocked and left alone (403): Postobon (tomatelavida, infonutricional), alimentosdoria, yupi, manitoba, cremhelado.
- Foods 54,465; tables 18,692; lists 15,267; both 10,480. Sold in 3+ shops 7,320: table 4,818, complete 3,112 (04:25: 18,589 / 15,117 / 10,352 / 4,804 / 3,067).

## 2026-12-30, 11:35 local: second wave of maker sites, found by asking for the brand's own address
- `site_look.py` asked for <brand>.com.co / .co / .com of the 1,214 brands with 6+ incomplete foods (robots first, blocked hosts left out). About 75 Colombian sites carried label text or table pictures; most were never in domain_registry. `maker_pages.py --wave2` with `data/maker_sites_2.json`.
- Pairing (`maker_pair_wave2*.py`): exact words, plus near matches where only shop or pack words differ ("porcionado en tienda", "6 pack"). A text that stands on many pages of a site belongs to the page frame and is dropped (Alfresco showed one olive list on every page).
- 150 table pictures read by careful readers, 24 of 24 checked equal. Written: 156 products, 83 tables, 97 lists. Left out: surtidos, two different tables for one product (8), prepared values, Krima matcha (portions do not fit).
- Pictures in AVIF need pillow-avif-plugin (17 pictures looked broken).
- Foods 54,465; tables 18,756; lists 15,349; both 10,547. Sold in 3+ shops 7,320: table 4,823, complete 3,125.
- Next: same question for brands with 2 to 5 incomplete foods and for personal care, cleaning and pet brands; adro lists; barcode shops whose table picture hides on the page only.

## 2026-12-30 12:05-15:20 local: photos nobody had read, same recipe in another size, junk lists out
Order: "No! Mine and scrape data and image! There are tons of them, just find the proper way" (no e-mails to makers).
- Contact sheets (sheet_pack.py) -> a reader points at label photos -> full size (sheet_full.py, now also takes the shop's own larger file) -> second reader copies the label (RULES.md, TASKF/TASKI). Foods sold in 3+ shops (2,788 products) and in 2 shops, then personal care / pet / supplement / cleaning sold in 6+ shops (3,293).
- Direct route: ING_TEXT mode of sheet_full.py = photos where our text reader saw "ingredientes" while the product has no list.
- Stored: vision batches sheetf, sheetg, sheetb, makerp3, sheeta, sheetp, sheetc; makerw3 (62 lists). Every batch checked by eye against the photos, no difference found.
- LESSON: of 1,302 label photos 851 tables were good but only 62 were new: best sellers mostly miss the INGREDIENT LIST. Picks now only take photos that can fill what is missing.
- recipe_twin.py: same maker + same name words + identical 7-value table. Lists agree in ~98 % of 613 pairs (remaining differences are wording). 253 lists filled, source 'same-recipe'.
- ing_edit.py: 8,383 suspicious stored lists read one by one; adverts, recipes, other products' lists and broken readings hidden, tails trimmed. Old text in cpdb.ingredients_fill_log (source clean, key hidden:read:* / read:cut).
- DB trigger zy_keep_hidden_text: a hidden text never comes back; generic pet text and "naturales que..." starts are refused at the door.
- 15:30 local: filling a list from another size on the NAME alone was measured (1,652 pairs): 5-9 % real recipe differences (Lindt 70/85, Fitness, La Constancia). NOT done; only name + identical table is used.
- 15:15-17:00 local, second round: ING_TEXT with NEW_PHOTOS=1 (photos not yet seen by a reader, also of products already seen), sheets for personal care/pet/supplement/cleaning in 4-5 shops; batches sheetn (105 lists), sheetd (187 lists); recipe_twins2 (107 lists). Random read of stored lists: about 2 bad in 115 looked at.
- Best-selling foods without a list had 11,096 photo links never opened by our reader; two thirds sit at refused hosts (not asked), the rest were first pictures the picker drops. The allowed ones are queued in cpdb.label_images (run_id unread_1230); the reader takes them first.

## Dec 30, 17:50 - 19:10 local: one-shop foods, garbled lists repaired
- **Foods sold in 0-1 shops**: 1,320 sheets looked at, 1,474 products with a useful label photo read full size (batches sheetk, sheetl, sheeto): 245 tables and 372 lists stored. Personal care, pet, supplement, cleaning in 3 shops (sheetj): 151 lists. Photos whose text had 3+ nutrition words (new NUT_TEXT mode of sheet_full.py; sheeth) and new "ingredientes" photos (sheeti): 65 tables, 35 lists.
- **Garbled lists**: `ing_garbled.py` (reads the pack of ing_dump.py) finds stored lists with misread or glued words. 501 found outside personal care; 264 had a label photo of their own, read again by careful readers (REREAD mode of sheet_full.py): 181 replaced, 24 hidden (junk or another product's photo). Not covered yet: ~200 personal care lists and ~235 whose text came from a shop page.
- recipe_twin again: 25 + 16 lists. Never take a source list that ing_garbled.py flags.
- Queue of 4,644 unread photos: ~42 % read, almost all are fronts (4 with an ingredient text). Low value, runs in the background only.
- 775 foods lack a table only because of a small portion (448) or 1-3 missing values (327): needs the owner's decision (option C).
- Counts: foods with table 19,258 (+315), list 15,982 (+440), both 11,330 (+386); best sellers with list 4,122, both 3,344. Personal care lists 8,986, pet 3,129, supplement 1,082, cleaning 351.

## Dec 30, 21:10 local
- **Image search (Jan 1)**: `api_image_search.py` now takes best-selling foods without an ingredient list first (3,100 of 3,210 never searched) and searches "<name> ingredientes". Earlier searches gave a photo with readable text for 20 % (Brave) to 45 % (SerpApi) of products. Free budget: 900 + 240 a month.
- **Tried and dropped**: `recipe_ocr_twin.py` (take the list of another size when the partly readable text on the own label matches it). Even with 90 % of the words matching, only 78-80 % of the pairs had the same list, and it would fill fewer than 20 products. Do not use.
- **Not a food**: ~360 products (hot-water bags, baby bottles, desks, notebooks, chocolate moulds, coffee machines, hair oils) were classed as food because of one word in the name. New rules OBJECT_LEAD / HAIR_SKIN in flags.py (14 new test cases), flags_job run.
- Personal care, pet, supplement, cleaning in 2 shops: 651 sheets, 666 products with a label photo, 655 read: 198 lists, 6 tables stored (batch sheets_1231). Garbled lists second pass: 18 replaced, 2 trimmed (221 flagged, only 37 had an own label photo; most of the rest are correct Spanish INCI or shop texts).
- Counts 21:45: foods 54,325: table 19,259, list 16,008, both 11,353; best sellers 7,325: list 4,137, both 3,352. Lists: personal care 9,151, pet 3,172, supplement 1,101, cleaning 401.

## Dec 30, 23:35 local
- **New angle: importers abroad.** EU law makes web shops publish ingredients and nutrition values. Checked: jotajotafoods.com (best source, one data sheet per product, but it serves a bot check: blocked, left alone), latinbodeguitas.com (robots.txt 403: blocked), latinando.de (open; barcode, but German text and few Colombian products: not worth it), latinoshop.fr (no ingredients), mundofoods.com (barcode and name only), latinocravings.ca and thelatinchoice.co.uk (ingredient text, no barcode). Result: nothing usable for best sellers.
- **Soft bot checks**: a page "One moment, please..." with status 200 is now a refusal for every shop crawler (robots_rules.is_challenge), also when it comes back in place of robots.txt.
- Sheets of non-food products sold in 1 shop have the lowest yield so far (483 label photos in ~3,700 products; 2 shops: 666 in ~3,900). Shards 3-7 are low priority.

## Dec 31, 08:00 - 09:00 local: lists that were only a piece
- **Cut lists**: `ing_truncated.py` compares every stored list with the text on the product's own label. 30,833 lists checked (7,065 with label text), 813 candidates, 500 after removing bilingual labels. 428 photos read again by careful readers: 166 lists completed (101 best sellers, mostly Colombina, Zenu, Hill's), 172 were already full, the rest unreadable or another flavour.
- Hidden because nobody could complete them: 47 stubs (stubs_1231), 7 (cut_1231), 11 that still ended at an open bracket; 2 + 3 trimmed. Old texts are in cpdb.ingredients_fill_log.
- **Cause fixed at the source**: ocr_reader.py and ocr_reader_live.py ended a list at the word "contiene", also inside "[contiene niacina, ...]". New stop_at(); tests_new/test_list_end.py. The live app Worker is not touched by this.
- The database refuses a list that ends at an open bracket (trigger zy_keep_hidden_text).
- Other sizes of the same recipe: 8 lists (recipe_twins5, recipe_twins6). One salmon fillet taken back: the names were not the same (wrong candidate number typed; check the names in the file before --apply).
- Labels: 59 lists/tables from sheetv and sheetw (Dec 31 batches).

## Dec 31, 19:30 - 20:15 local: image search with the January credits
- imgapi-auto would only have run next morning (24 h timer): started by hand twice. Brave 300 searches (600 of the 900 monthly cap left), pictures found for 282 products. SerpApi answered 429 (its month has not renewed yet), Serper 400 (probably out of its free credits).
- New mode `FOUND=<date>` in sheet_pack.py: contact sheets straight from the found pictures. 300 searches -> 55 products with a label photo -> 41 read full size -> 12 stored (sheety_0101: 3 tables, 7 lists; sheetz_0101: 2 tables, 3 lists). That is 4 %: low, most found pictures are fronts. 8 doubtful reads (most of them infant formulas: stage or product not proven by the photo) not stored.
- Skip rule fixed (see L62); discovery-x started with the fixed rule.
- One cpdb-ocr shard and one autopilot tick failed in the day (runner lost; GitHub answered 500). Later runs passed.

## Jan 1 2027, 08:00 - 08:50 local
- Shops skipped by the x.com rule: villamax.com.co crawled (4,867 products, 345 foods, 11 foods nobody else had; its "Ingredientes" texts are selling text and are refused). dismedex, plastimax, tiendabitex, supermix.com.do: little. Others dead or blocked (mayoristahorroplus.com and supermercadoslacanasta.com refuse robots: left alone; superlosmontes.com has no product list).
- Found by the image search: distribucionesarrierovirtual.com (312 foods, 81 new), massnacks.com (291, 90 new), mercalatino.com, autoserviciolosportales.caxtor.co. mercasur.caxtor.co repeats mercasur.com.co.
- New platform_hosts.py: sub-addresses of a store platform from public archives. caxtor.co + merkahorro + elsuper: 11 new addresses handed to discovery, few of them food.
- Image search round 3 (Brave 150): 147 with pictures, 5 label photos fetched, 1 list stored (sheetaa_0101). Yield over 450 searches: 13 products. 450 searches left this month. To test before spending them: page search ("name + tabla nutricional") against picture search on the same 30 products.
- ing_clean_stored / listing_ingredients_job fixed (L63).

## Jan 1 2027, 20:00 - 20:50 local
- **Search test** (query_test.py, 30 best sellers without a list, 120 Brave searches): A "<name> ingredientes" pictures 29 products matched, B "informacion nutricional ingredientes tabla" 26, C barcode 11, D web pages 27 (1 clean list, of another product). Label photos: pictures alone A 2 products, B 2, C 1; **galleries of the pages behind the pictures: 5**. None of the six labels was complete enough to store (small photos, other sizes).
- So: the query stays, and the search now opens the pages behind its matching pictures (found_pages.py, called by api_image_search.py; robots, refused hosts and bot checks respected). First round: 60 searches, 158 pages opened, 114 proven, 191 more photos; 9 products with a label photo, 1 stored (sheetac_0102: Cafe Quindio caramels, list; the two tables read added nothing new).
- Brave: 630 of the 900 monthly cap used. Serper and SerpApi gave nothing.
- **Dead sites**: 6,841 of 9,645 "dead" sites only lacked a sitemap. Second look running for the dead sites outside .co (rpo0..5, DOMSET=other; only sites that mention Colombia are read beyond the home page). NEXT: read rpo*.json, set the good ones to status 'crawl'.
- crawlmb (mercaboy.com, by its links) and crawlsb (web.superboom.net, Odoo) running.
- Furniture out of food: flags run moved 402 food, 229 personal care, 123 cleaning, 39 alcohol listings to other. Food total goes down by about 400 for that reason.
- merkahorro copacabana/medellin: no shop there. Toning draws its pages by script and prints prepared-drink tables: nothing to take.

## Jan 1 23:45 - Jan 2 00:50 local
- **Second look at dead sites outside .co** (rpo0..5, 6,395 sites): about 1,700 read, 38 shops set back to status 'crawl' (superlosmontes, inverpos, saludsabor, droguerianueva, drogueriasunisanar, drogueriasfarmavida, drogueriaeldorado, ceragro, plazacampo, en1ya, detalshop, wohlpet, nutrition shops...). rpo0 and rpo3 hung past their limit and were stopped.
- **mercaboy.com**: 2,499 products, 2,490 with barcode; 452 foods without a list. Its second photo is the BACK of the pack. 315 foods read by four careful readers (sheetmb_0102): 64 lists and 30 tables stored, 84 products. 34 unsure dropped, 6 tables of the prepared drink/soup dropped. New mode SRC=<source> in sheet_pack.py. Full crawl (crawlmb2, 14,000 cap) and superlosmontes (crawllm) running.
- **Own mistake, repaired**: see L68. 153 products showed a wrong 2nd/3rd photo for about 3.5 hours; 7,148 readings moved to cpdb.label_reads_wrong_product; no list or table had been filled from them.
- page_crawl found no links on bebidasinn.com, fuxiorganicanutricion.com, farmaserdecolombia.com, donvillasnacks.com and no products on colombina.com (54 pages): look at why.
- NEXT: label photos of the rest of mercaboy, also personal care (89), cleaning (70), supplements (8): SRC=dl_mercaboy_com DOMAINS=personal_care,cleaning,supplement. Look for other shops whose second photo is the back of the pack.
