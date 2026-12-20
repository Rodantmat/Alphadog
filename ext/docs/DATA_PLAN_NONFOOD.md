# Data plan: personal care, cleaning, supplements at food-level care

Written 2026-12-20. Read-only study: DB queried with SELECT only, nothing pushed, deployed or written. Every number below was measured on 2026-12-20 unless marked EST (estimate).
Directive anchor: DIRECTIVES.md items 1, 3, 19 (food, personal care and cleaning get the same treatment; supplements/vitamins added later by the owner on the same terms).

## 0. Findings that change the plan

1. The OCR queue is not starving non-food. Since 2026-12-18 it has made 155,589 reads on personal care (27,241 products) against 75,037 on food. The problem is yield per read, not share. Share of products that got ingredients: food 1,697 of 18,671 read (9.1%), personal care 943 of 27,241 (3.5%), cleaning 85 of 5,786 (1.5%), supplements 78 of 873 (8.9%).
2. 84% of non-food reads stop at the `no_label_text` gate: the listing photos are front-of-pack only. Products with at least 2 image URLs and no ingredients and never read: personal care 2,919, cleaning 1,224, supplements 64, food 4,711. The existing photo pool is almost spent. More OCR share cannot fix it; new back-label photos or new text sources can.
3. Where a label was read but nothing extracted (parser gap): personal care 3,761 products, cleaning 518, supplements 333, food 6,783. Their stored `ocr_text` contains an ingredient/composition heading for 112 PC, 20 cleaning, 5 supp; INCI tokens for 198 PC; supplement-facts markers (porción, %VD, supplement facts) for 140 supp, 144 cleaning, 334 PC. `parse_text()` only fires on the heading "ingredient(es)"; Colombian cleaning/hygiene labels use "COMPOSICIÓN:" and are never extracted.
4. `good_ingredients()` (>=70% of words in a vocabulary built from food ingredient lists) wrongly rejects real INCI and generic cleaning lists: 254 PC, 45 cleaning, 15 supp products still empty with a stored low-quality read, e.g. "Agua, Alquilbenceno sulfonato de sodio <20%, Lauret sulfato de sodio <20%" was rejected. Needs per-lane vocabularies.
5. The denominator is misleading. `product_flags.domain` includes non-formulated goods (combs, nail kits, sponges, bags). Name-regex estimate of formulated products (EST): personal care 29,801 (ingredients 4,100 = 13.8%), cleaning 3,106 (94 = 3.0%), supplements 577 flagged-name (85 = 14.7%). Supplement-like names also sit in other domains: personal_care 1,311, medicine 513, food 551, other 377, pet 130 (with ingredient gap 1,066 / 462 / 389 / 349 / 117). Domain tagging for supplements leaks and must be fixed before supplement coverage can be reported honestly.
6. Quantity is the cheapest big gap and is the same across domains: `products.quantity` is filled for about 1% of every domain, but a size/unit pattern is parseable from the product or listing name for personal care 30,791 of 49,651 (62%), cleaning 7,344 (62%), supplements 746 (65%), food 39,631 (83%). One SQL/regex backfill closes most of it.
7. Text we already crawled yields little but is free. Listings whose description/specs carry an explicit ingredients/composition label that `products.ingredients` lacks: personal care 460, cleaning 51, supplements 4 (upper bound; textile "Composición: 65% algodón" must be filtered). The `Ingredientes` spec arrays are already fully loaded (0 PC left). Descriptions often hold the list inside HTML (`Ingredientes:</strong></p><ul><li>Talco, Mica, ...`), so the parser must strip HTML first.
8. INVIMA open data has no ingredient column (see section 2). It is a bridge (NSO/RS number, titular, name), not an ingredient source.
9. Most Colombian retail pages do not publish INCI. Retailers with an ingredient field for PC/cleaning/supp EANs: OBF 651 of 1,987 matched, DSLD 155 of 155, Farmaplus AR 108 of 396, Marketing Farm AR 88 of 459, Pague Menos BR 54 of 63. Domestic drugstores: 7 to 8 of thousands. Real gains need manufacturer pages, technical sheets, and international EAN-sharing sources.
10. Barcode origin of the gap (products with no ingredients): PC 17,169 have GS1-770 (Colombian) codes, about 9,664 US-style UPC, 2,253 Mexican 750, 676 Brazilian 789. Imported/US-UPC items are reachable by global sources (OBF, DSLD, US pages); 770 items need Colombian manufacturer sources.

## 1. Measured gaps by domain (product_flags.domain joined to products)

| Domain | Products | Ingredients | Nutrition/facts JSON | Img1 | >=3 img URLs (listings) | Priced | Brand | Quantity col | Qty parseable from name (EST) | R2 thumb |
|---|---|---|---|---|---|---|---|---|---|---|
| food | 48,006 | 8,340 (17.4%) | 9,850 (20.5%) | 45,599 (95%) | 17,290 | 27,515 (57%) | 45,725 (95%) | 477 | 39,631 (83%) | 0 |
| personal_care | 49,651 | 5,535 (11.1%) | 281 (0.6%) | 49,549 (99.8%) | 24,320 | 21,792 (44%) | 49,189 (99%) | 281 | 30,791 (62%) | 0 |
| cleaning | 11,884 | 249 (2.1%) | 123 | 11,829 (99.5%) | 5,120 | 7,509 (63%) | 11,668 (98%) | 43 | 7,344 (62%) | 0 |
| supplement | 1,154 | 312 (27.0%) | 155 (13.4%) | 1,123 (97%) | 698 | 844 (73%) | 1,030 (89%) | 25 | 746 (65%) | 0 |
| medicine | 8,977 | 280 | 31 | 8,963 | 6,930 | 8,436 | 8,700 | 32 | n/a | 0 |
| pet | 7,882 | 1,233 | 133 | 7,841 | 4,474 | 6,331 | 7,653 | 26 | n/a | 0 |

Images and prices are not a non-food gap (cover and price rates are at or above food). Real gaps: ingredients/INCI, supplement facts, quantity, and R2 thumbnails (0 everywhere, outside this study).
Seals/allergens columns are food-specific (non-food seals 1 to 7 rows).

Image URLs available to OCR (listings with at least one usable URL, ingredients still NULL): PC 43,822; cleaning 11,530; supp 807; food 37,679. Of these, never read at all: PC 20,364; cleaning 5,868; supp 187; food 22,262, but most of those are front-only URLs that the PICK filter (u.ord >= 2 or trusted sources) already refuses. Queue actually served by the current PICK filters (unread image URLs after the filters), measured with the new lane query of section 3:

| Lane | Products in OCR queue now |
|---|---|
| pc | 5,176 |
| food | 4,179 |
| clean | 744 |
| supp (supp-like names, any domain) | 567 |
| rest (pet/medicine/other) | 8,888 |

OCR history per domain (ocr-v1, 2026-12-18 to 12-20): reads, products read, gated as no label text, products with ingredient text accepted.

| Domain | Reads | Products | Gated products | Ingredients accepted | Low-quality rejects still empty |
|---|---|---|---|---|---|
| personal_care | 155,589 | 27,241 | 26,038 | 590 ok + 413 low-q | 254 |
| food | 75,037 | 18,671 | 16,025 | 1,286 ok + 485 low-q | 280 |
| cleaning | 25,424 | 5,786 | 5,557 | 29 ok + 59 low-q | 45 |
| supplement | 6,041 | 873 | 782 | 59 ok + 24 low-q | 15 |

Throughput: about 212k reads on 12-19 and 231k on 12-20, so the existing pool is exhausted within a day or two.

## 2. Sources researched and ranked by expected added products with ingredients (non-food)

Yield figures are EST (bounded by measured pools). "Match" = how we link to our EANs.

| # | Source | URL / access | Licence and terms | Match | Expected yield (EST) | Risks |
|---|---|---|---|---|---|---|
| 1 | Re-parse of text we already hold (listings.description + specs) | DB only, zero network | our own crawled facts | EAN already attached | PC +250..500, cleaning +30..50, supp +1..5 (hard upper bounds 460/51/4 by label regex) | textile "Composición" false positives; marketing "ingredientes naturales" sentences; need HTML strip |
| 2 | OCR parser + per-lane vocab fixes (stored reads, no new OCR) | ext/ocr_reader.py, ext/ocr_batch.py | own code | EAN already attached | PC +150..350, cleaning +40..80, supp +20..60, plus supplement facts tables for about 140 supp and 144 cleaning/334 PC reads that show %VD/porción | wrong lists must be rejected; keep strict gates |
| 3 | Manufacturer brand sites (Colgate es-co, Palmolive .co, Cetaphil.com.co, Natura CO, Unilever brand CO sites, Garnier/L'Oréal/Nivea/Eucerin/CeraVe already in domain_registry as crawl) | colgate.com/es-co/sitemap.xml, palmolive.co/productos, cetaphil.com.co, natura.com.co (SFCC feed sitemap) | factual ingredient lists are facts; respect robots (Colgate: Crawl-delay 10, product pages allowed; Natura: product pages not in Disallow) | name+brand (Colgate page has no GTIN in HTML/JSON-LD; see test below) | PC +300..700, cleaning +100..250. Our top brands without ingredients: Dove 139, Rexona 114, Nivea 112, Colgate 107, Unilever Andina 94, Maybelline 93, L'Oréal 87+68, H&S 87, Elvive 75, Savital 73, Pantene 67, Clorox 66, Ariel 65 (about 1,500 products in the top 30 lines) | no GTIN means name matching with human-level false-match risk; per-site adapters; Unilever page 404 on the old "whats-in-our-products" URL; P&G latam page gives only generic ingredient families, not per-product lists |
| 4 | ProColombia B2B marketplace technical sheets (PDF) and other maker fichas | b2bmarketplace.procolombia.co/sites/default/files/products/*.pdf (cosmetics sheets with "Fórmula cualitativa ... INCI", NSO number, titular) | public exporter catalogue; respect robots; link, never republish the PDF | NSO/RS number to invima.rsynso to product_invima.ean; else name | PC +100..300, cleaning +50..150, supp +20..60 | no EAN on sheets; many exporters not sold locally; extractor exists for food (ext/ficha_pdf.py) and needs INCI headings |
| 5 | Open Beauty Facts / Open Products Facts / OPFF refresh | static.openbeautyfacts.org/data/openbeautyfacts-products.jsonl.gz, beauty.parquet on Hugging Face (81.3k rows), static.openproductsfacts.org csv.gz; API 15 req/min product, 10 req/min search | ODbL database + DbCL contents + CC BY-SA images; attribution and share-alike apply | EAN (all padding variants) | PC +100..300, cleaning +10..40 (already loaded: OBF 2,559, OPF 290, OPFF 417; Colombia-tagged OBF count today 539, OPF 90) | already mined once; ODbL share-alike on derived DB (UI attribution rule in work/round_S4B.md) |
| 6 | DSLD (NIH) bulk database | api.ods.od.nih.gov/dsld/s3/data/DSLD-full-database-JSON.zip (557 MB), CSV zip 88 MB; API v9 search-filter with quoted UPC, 1,000 req/h without key, 10,000 with | CC0 public domain, cite DSLD | UPC (spaced and plain variants) | supp +30..100 (pool: 351 supp-like items with US UPC, 155 already have a DSLD listing, 170 without ingredients); main value is the supplement-facts structure and ingredient dictionary for 214,790 labels | US products only; Colombian local brands never appear |
| 7 | Gemini grounded source finder (ext/gemini_source_finder.py), extended to all four lanes | 150/day within free grounding quota | we fetch pages ourselves, robots honoured; BLOCK list already bars incibeauty, rappi, mercadolibre, etc. | name to URL to our own parser | PC/cleaning +50..150 over weeks | quota 5,000 grounded searches/month shared |
| 8 | INVIMA RS/NSO open data | datos.gov.co ui32-p9f2 (15 columns: expediente, producto, nivelriesgo, usos, RS/NSO, fechas, estado, vida util, titular, modalidad, grupo, rol); supplements uqkt-7tia (16 columns, last data update 2024-04-02) | Socrata open data, CC BY-SA recorded in crawler/invima.py | RS/NSO already linked for PC 3,544, cleaning 385, supp 158, food 2,624 | 0 ingredients. Value: registered name, titular, validity, risk level; confirms cosmetic NSO requires a qualitative INCI formula filed but not published | none |
| 9 | CosIng (EU) | ec.europa.eu/growth/tools-databases/cosing; exports at api.tech.ec.europa.eu/cosing20/1.0/api/annexes/{II..VI}/export-csv (annex files only; the static inventory files were retired) | EU content CC BY 4.0, "informative purpose, no legal value" | ingredient identity (INCI, CAS, EC, function, annex) | 0 products; backbone of the ingredient KB, INCI vocabulary for the parser gate and flag rules (already in care_kb.json) | not a legal authority; refresh by schedule |
| 10 | Safer Choice (EPA) | data.epa.gov/efservice/t_safer_choice_and_design_for_the_environment/CSV | US government open data | product name + company only | 0 ingredient lists; use for a "certified" badge on matched US brands | little Colombian presence |
| 11 | SDS / HDS (hojas de datos de seguridad) for cleaning | Maker download pages (Reckitt US lookup rbnainfo.com by UPC for US items; Colombian makers publish PDFs on product pages or fichas) | public; check robots | name/maker | cleaning +50..150 EST, composition as ranges/CAS (hazardous components only, not full lists) | partial composition; no EAN; different value than a label |
| 12 | Retailers with INCI fields (LatAm VTEX/other already in intl_ and dl_ crawls) | intl_* sources | per site robots (already respected) | EAN | continue; no new work | share of EANs overlapping with Colombia is low outside US/MX/BR codes |
| X | EWG Skin Deep / Healthy Cleaning, INCIbeauty and similar | not used | EWG terms: personal, non-commercial use; no machine-readable derived DB | | excluded | terms violation |

Sources checked and their key facts:
- Open Beauty Facts data page: ODbL / DbCL / CC BY-SA licences, nightly JSONL/Mongo/Parquet/CSV exports, delta files for 14 days: https://world.openbeautyfacts.org/data
- Open Food Facts API rate limits (15 req/min product reads, 10 req/min search; use bulk exports for more than a few hundred products): https://openfoodfacts.github.io/documentation/docs/Product-Opener/api
- Hugging Face parquet with `beauty` split of 81.3k rows: https://huggingface.co/datasets/openfoodfacts/product-database
- DSLD API guide (endpoints, CC0 licence, full downloads) https://dsld.od.nih.gov/api-guide ; release history (214,790 labels, version 9.6.0, Nov 2026) https://dsld.od.nih.gov/release-history ; barcode search needs quoted, spaced or plain UPC (client notes) https://github.com/knorby/nih-dsld-client ; download sizes https://kghub.org/kg-registry/resource/dsld/dsld.html
- INVIMA RS/NSO dataset columns: https://www.datos.gov.co/Salud-y-Protecci-n-Social/INFORMACI-N-SOBRE-RS-Y-NSO-VIGENTES-Y-VENCIDAS/ui32-p9f2 ; supplements registry https://www.datos.gov.co/Salud-y-Protecci-n-Social/REGISTROS-SANITARIOS-DE-SUPLEMENTOS-DIETARIOS/uqkt-7tia ; INVIMA cosmetics guide (qualitative INCI formula required) https://www.invima.gov.co/invima_website/static/attachments/cosmeticos_preguntas_frecuentes/Guia_20cosmeticos_1.pdf
- Colgate Colombia product page with "Ingredientes inactivos" in Spanish: https://www.colgate.com/es-co/products/toothpaste/colgate-total-original-mint ; robots.txt (Crawl-delay 10, sitemap per locale incl. es-co): https://www.colgate.com/robots.txt ; es-co sitemap: https://www.colgate.com/es-co/sitemap.xml
- Natura Colombia robots (product paths allowed, SFCC feed sitemap): https://www.natura.com.co/robots.txt
- P&G LatAm ingredient page (families of ingredients, no per-product list): http://latam.pg.com/ingredientes-de-productos
- ProColombia B2B technical sheets with INCI and NSO: https://b2bmarketplace.procolombia.co/sites/default/files/products/f.t-cleanser-mind-naturals_0.pdf
- CosIng reuse and export notes: https://cosingchecker.com/blogs/how-to-download-cosing-data ; https://ec.europa.eu/growth/tools-databases/cosing/
- Safer Choice download: http://www.epa.gov/enviro/other-datasets
- EWG terms (non-commercial, no derived database): https://www.ewg.org/cleaners/content/disclaimer
- Cetaphil Colombia ingredient filters: https://www.cetaphil.com.co/ingredientes ; Palmolive Colombia product list https://www.palmolive.co/productos

Network note: from this sandbox direct requests to the brand sites were refused by the egress policy (403 CONNECT), so brand-site facts above come from search results and Firecrawl scrapes of robots.txt and a Colgate page, not from our own crawler. Probe before building (section 4, spec B).

Quality check of the first brand-site page: the Colgate es-co product page (fetched through Firecrawl) has no GTIN/EAN in HTML or JSON-LD (JSON-LD is only the Organization block) and carries ingredients as text under "Ingredientes / Ingredientes inactivos". So brand-site rows must be matched by name+brand+size, never by EAN, and flagged `matched_by=name`.

## 3. Queue and parser design

### 3.1 Equal-share queue (exact change to ext/ocr_batch.py)

Tested read-only against the DB on 2026-12-20 (queue sizes in section 1 come from it). Change: add a `lane` per product (join `cpdb.product_flags`), rank products per lane with the existing ordering, then interleave lanes by `rank / weight`. Equal weight for food, personal care, cleaning, supplements; pet/medicine/other at 0.25. A lane that runs dry spills over automatically (its `rn` stops, the others keep rising).

Patch 1, inside `need` (add the lane column and the join; keep all other filters verbatim):

```sql
WITH need AS (
  SELECT p.ean, p.n_sources,
         CASE WHEN f.domain = 'personal_care' THEN 'pc'
              WHEN f.domain = 'cleaning'      THEN 'clean'
              WHEN f.domain = 'supplement'
                   OR coalesce(p.name,'') ~* '(vitamin|omega|col[aá]geno|collagen|magnesio|probi[oó]tic|multivit|softgel|gomitas|suplemento|biotina|melatonina|ashwagandha|c[uú]rcuma|spirulina|creatina|whey)' THEN 'supp'
              WHEN f.domain = 'food'          THEN 'food'
              ELSE 'rest' END lane,
         CASE WHEN ... (unchanged food_pri expression) ... END food_pri
  FROM cpdb.products p LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
  WHERE (p.ingredients IS NULL OR p.nutrition IS NULL OR p.nutrition->>'quality' = 'suspect')
    AND (hashtext(p.ean) & 2147483647) %% %s = %s
    ... (name/category exclusions unchanged) ...
)
```

Patch 2, replace the final SELECT (everything after the `ranked` CTE):

```sql
, lanes AS (
  SELECT r.ean, n.lane,
         (array_agg(r.url ORDER BY r.hostpri, r.pri, r.srcpri, r.ord, r.source))[1:6] urls,
         row_number() OVER (PARTITION BY n.lane
             ORDER BY min(r.hostpri), min(r.pri), (coalesce(t.n_fail,0) >= 3), n.food_pri, min(r.srcpri),
                      coalesce(t.n_fail,0), n.n_sources DESC, r.ean) rn
  FROM ranked r JOIN need2 n USING (ean) LEFT JOIN tried t USING (ean)
  GROUP BY r.ean, n.lane, n.food_pri, n.n_sources, t.n_fail
)
SELECT ean, urls FROM lanes
ORDER BY rn / (CASE lane WHEN 'rest' THEN 0.25 ELSE 1.0 END),
         CASE lane WHEN 'pc' THEN 0 WHEN 'clean' THEN 1 WHEN 'supp' THEN 2 WHEN 'food' THEN 3 ELSE 4 END
LIMIT %s
```

`main()` unpacks `(ean, urls)`, which still holds. Add `lane` to the select and to `stats` only if the print is wanted (`SELECT ean, urls, lane`, then `j[0], j[1]`).

Shard ratios (workflow `cpdb-ocr.alphadog.yml` allows 1 to 4 shards; hash sharding stays): every shard runs the same interleave over its hash slice, so each shard gets about 1:1:1:1 (plus 0.25 rest). With 4 shards and `max_products=300`, expect per shard about 70 food, 70 pc, 70 clean/supp mixed until the small lanes empty (clean 744 and supp 567 products last about 2 days at that pace, then spill to pc/food). If a dedicated-lane run is wanted instead, replace the hash predicate by `CASE lane WHEN 'food' THEN 0 WHEN 'pc' THEN 1 WHEN 'clean' THEN 2 WHEN 'supp' THEN 2 ELSE 3 END = SHARD` (ratio 25/25/25 with clean+supp together/25 rest). The hash version is preferred: works for any shard count, no idle shard when a lane empties.

Make the queue useful again (new work, not more share):
- Add new image sources to feed the lanes: OBF/OPF `image_ingredients` (already priority 0 in `srcpri`), brand-site pack shots, ProColombia sheet images, DSLD label thumbnails, `ean_cdn`/`img_api` probes extended to the non-food EAN list. Without new back-label images, PC/cleaning yield stays below 1% per read.
- Raise priority of products with INVIMA RS/NSO matches (product_invima) in the same lane: they are real, registered, formulated products.
- Keep `lane` stats in the batch DONE line so equal share is auditable: `{"lane_images": {"pc":...,"food":...}}`.

### 3.2 Parser change 1: heading variants for ingredient/INCI lists (ext/ocr_reader.py `parse_text`, and reuse for description/specs)

Tested on sample strings from the DB (HTML list under "Ingredientes:", "Composición:" with generic substance names, "COMPOSICIÓN: Fragancia, alcohol, solvente y colorante", Colgate "Ingredientes inactivos"). Draft shared module `ext/inci_parse.py` (~30 lines):

```python
HEAD = re.compile(r"(?:^|[\n.;|•*\-–]\s*|\s)(?P<h>[il1|]ngred[il1]ent(?:e|es|s)?(?:\s+(?:activos?|inactivos?|active|inactive|principales))?"
  r"|ingredients?(?:\s+(?:activos?|inactivos?|active|inactive))?|inci(?:\s+ingredients?)?"
  r"|composici[oó0]n(?:\s+(?:cualitativa|del producto|completa))?|f[oó]rmula\s+cualitativa(?:\s+(?:b[aá]sica|secundaria))?"
  r"|componentes?|composition)\s*(?:\([^)]{0,30}\))?\s*[:;]\s*", re.I)
STOP = re.compile(r"(?:\n\s*\n|\b(?:modo\s+de\s+(?:uso|empleo)|forma\s+de\s+uso|instrucciones?(?:\s+de\s+uso)?|c[oó]mo\s+(?:usar|se\s+usa)"
  r"|uso\s+recomendado|precauci[oó]n(?:es)?|advertencias?|contraindicaci[oó]n(?:es)?|mant[eé]ng(?:a|ase)|fuera\s+del\s+alcance"
  r"|conserv(?:e|ar|ese)|almacen|lote|vence|fabricado|elaborado|importado|distribuido|hecho\s+en|made\s+in|registro\s+sanitario"
  r"|notificaci[oó]n\s+sanitaria|nsoc?\w*|invima|contenido\s+neto|cont\.?\s*neto|net\s*(?:wt|content)|directions?|warnings?|caution"
  r"|beneficios?|ingredientes?\s+(?:activos?|inactivos?))\b\s*[:.\-]?)", re.I)
```

Rules:
- Normalise first: strip HTML (`<br>`, `</p>`, `</li>` become newlines, drop other tags, unescape entities), then run the heading regex; collect all matches and keep the longest accepted segment; active and inactive lists (Colgate) are joined as "Activos: ...; Inactivos: ...".
- "modo de empleo/uso" separators end a list and are saved separately as `directions` (useful for care guidance and as a quality check: a list that ends at "modo de uso" is almost always complete).
- Accept only when the segment has at least 12 characters and at least 2 commas (or semicolons/slashes); reject marketing sentences ("con ingredientes naturales...").
- Domain guards: reject textile/material composition (`algodón|poliéster|nylon|microfibra|plástico... \d%`) for any domain other than supplement, and the whole "Composición" pattern for categories like accessories (the PICK name filter already drops combs, nail kits, etc.).
- Aqua-start fallback without a heading: a comma list starting `aqua|water|agua|eau` with at least 6 items and at least 50% of items present in the INCI vocabulary (CosIng + OBF/brand lists) is accepted with `ingredients_source='inci_pattern'`.
- Keep a `quality` tag: `inci` (INCI-nomenclature list), `generic` (qualitative Spanish list, e.g. "Fragancia, alcohol, solvente y colorante", valid for Colombian cleaning/hygiene which declare qualitative composition), `ocr_low` (stored but not applied).

### 3.3 Parser change 2: per-lane vocabulary gate (ext/ocr_batch.py `build_vocab`, `good_ingredients`)

Current vocabulary comes from all `products.ingredients` (food-dominated) and needs 70% hits. Replace with three vocabularies, built the same way (words in at least 3 known-good lists) but per lane, plus seeds:
- `VOCAB_PC`/`VOCAB_CLEAN`: INCI names from CosIng annex CSVs and OBF/brand lists (aqua, glycerin, parfum, sodium laureth sulfate, ...), Spanish generic terms (agua, fragancia, tensoactivo aniónico, colorante, conservante, hipoclorito de sodio, hidróxido de sodio, ...).
- `VOCAB_SUPP`: DSLD ingredient names plus Spanish vitamin/mineral names.
- Threshold 0.6 for INCI/generic lanes (many INCI tokens are rare multiword names), plus a structural test (at least 4 comma-separated items, average item length between 3 and 45 chars, no 'ºC|Fabricado|Distribuido' sentences). Re-run `recheck()` over the 254 PC / 45 cleaning / 15 supp stored low-quality reads (no new OCR).

### 3.4 Parser change 3: supplement-facts table (new `parse_supp_facts` in ocr_reader.py, also for DSLD/page text)

Triggers (any): `supplement facts|datos de suplemento|informaci[oó]n (nutricional|suplementaria)|tama[ñn]o de (la )?porci[oó]n|porciones por envase|cada (c[aá]psula|tableta|softgel|gomita|sobre|scoop|cucharada|\d+ ?ml|porci[oó]n) (contiene|aporta)|%\s*(VD|VDR|DV|IDR|valor diario)`.
Row grammar (per OCR line or table row, name left of values): `name  amount unit  [%VD]` with unit in `mg|mcg|µg|ug|g|UI|IU|kcal|ml|CFU|UFC|billones|millones`; forms in parentheses ("(como citrato)", "(as ...)"); `*`/`†` footnote markers as `dv_pct=null`; "no establecido"/"†" kept as `dv_basis='not_established'`.
Output (stored in `products.nutrition` as `{"type":"supplement_facts", ...}` or as `label_reads.result.supp_facts`; no schema change needed):

```json
{"type":"supplement_facts","serving_size":"1 cápsula","servings_per_container":60,
 "rows":[{"name":"Vitamina C","form":"ácido ascórbico","amount":500,"unit":"mg","dv_pct":556}],
 "other_ingredients":"gelatina, estearato de magnesio","directions":"...","warnings":"...","source":"ocr-v1|dsld|page"}
```

Plausibility checks (mirror food's strict rules): name must match a vitamin/mineral/botanical dictionary (DSLD names, Colombian RIEN names; verify the RIEN resolution number before citing), unit must be consistent with the nutrient (mcg for B12, mg for C), %VD must equal amount divided by the reference (tolerance 15%) when the nutrient has a reference, and no single number may repeat in 3 rows (existing copied-number guard).
Use DSLD's 214,790 labels to build the name/form dictionary and to unit-test the parser (known label, known rows).

### 3.5 Quick wins for all domains (no new sources)
- Quantity backfill: parse `\d+([.,]\d+)?\s*(ml|cc|g|gr|kg|l|lt|oz|un|und|tab|caps|mts|hojas)` from `products.name` or listing names (PC 30,791, cleaning 7,344, supp 746 parseable) into `products.quantity`; normalise to a (value, unit) pair for price per 100 g/ml.
- Supplement domain tagging: reclassify the 1,311 PC, 513 medicine, 551 food, 377 other, 130 pet supplement-like names to `supplement` when no medicine RS pattern (MH/MHS/INVIMA 20xxM) applies, so coverage and scoring can see them.
- Re-parse run (source 1) over listing text, then rescore stored OCR reads.

## 4. Ready-to-run crawler specs (top 5)

Common conventions (match the repo): Python 3, requests, polite 1 request per second per host unless robots says more (Colgate: 1 per 10 s), `robots.txt` honoured via the same `allowed()` helper as `ext/ficha_pdf.py`, user agent `colombia-product-db/1.0 (+https://github.com/Rodantmat/colombia-product-db)`, output one JSON line per listing in the same listing schema as `crawler/vtex.py`/`dsld.py` (keys: source, source_sku_id, source_product_id, ean, name, brand, categories[], link, images[], description, specs{}, measurement_unit, unit_multiplier, price_cop, seller, crawled_at), written as `out/<source>.jsonl.gz`, loaded by the existing loader. Never bypass robots, CAPTCHAs or 403s: a blocked host is logged as `blocked` in `docs/SOURCES.md` and skipped.

### A. `ext/reparse_listing_text.py` (DB read only, no network)
- Inputs: `DATABASE_URL`; optional `--domains personal_care,cleaning,supplement`.
- SQL: `SELECT l.source, l.source_sku_id, l.ean, l.description, l.specs, p.name, f.domain FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean) WHERE p.ingredients IS NULL AND f.domain IN (...) AND (l.description ~* '(ingredientes?|composici[oó]n|ingredients|\minci\M)' OR l.specs::text ~* 'ingredientes|composici')`.
- Logic: `inci_parse.extract()` on description and on each string/array spec value; domain guards (textile filter); lane vocabulary check; keep best candidate per EAN; also keep `directions` and active/inactive split.
- Output: `out/reparse_text.jsonl.gz`, one row per EAN: `{"source":"reparse_<origin_source>","source_sku_id":"<orig sku>","ean":..., "specs":{"ingredients_text":..., "ingredients_heading":"composición","ingredients_quality":"inci|generic","directions":...}}`. The loader fills `products.ingredients` with `coalesce`, never overwrites.
- Expected: PC 250..500, cleaning 30..50 (bounded above by 460/51). Run first; no cost, no risk.

### B. `crawler/brand_sites.py` (manufacturer pages, per-site adapters)
- Inputs: `config/brand_sites.json` entries `{id, base, sitemap, product_url_rx, delay_s, ingredient_selectors|heading_rx, brand, domain}`. First adapters: `colgate_co` (https://www.colgate.com/es-co/sitemap.xml, product rx `/es-co/products/(toothpaste|mouthwash|toothbrush|specialty)/`, delay 10 s from robots), `palmolive_co` (https://www.palmolive.co/productos, pages `/productos/<category>/<slug>`), `cetaphil_co` (https://www.cetaphil.com.co/ingredientes catalogue), `natura_co` (sitemap https://www.natura.com.co/on/demandware.store/Sites-NatColombia-Site/default/Feed-SiteMap), plus the registry `crawl` brands already handled by `sitemap_jsonld.py` (garnier.com.co, lorealparis.com.co, nivea.com.co, eucerin.com.co, cerave.co): verify first whether their listings carry INCI.
- First step (probe, 30 minutes of work): from a GitHub Actions runner, fetch robots + sitemap + 5 product pages per site; record `has_gtin`, `has_ingredients`, `selector`. Record results in `docs/SOURCES.md`; sites that block or forbid are marked skipped.
- Fetch: sitemap -> product URLs -> page; extract name, brand, size, images, description, ingredients (heading regex from 3.2, plus site selector), directions, price if shown; GTIN if present (JSON-LD `gtin*`), else null.
- Output schema: listing schema above with `source="brand_<id>"`, `specs={"ingredients_text":..., "ingredients_quality":..., "directions":..., "matched_by": null}`; EAN null when the page has none (the repo already stores `ean`-null listings from fichas for the matcher).
- Matching: `ext/name_match_all.py` / `ext/brand_match.py`: brand equal, size equal (parsed quantity), token-set name similarity >= 0.85; matches below that go to a review file `out/brand_unmatched.jsonl.gz`, not into products. Record `specs.matched_by='brand_match'` (the PICK already treats this tag as trusted for images).
- Rate/budget: Colgate es-co ~hundreds of pages at 10 s = under 2 hours; others at 1 req/s.
- Expected: PC 300..700, cleaning 100..250 after name matching (EST, to be corrected by the probe).

### C. `crawler/ficha_cosmetica.py` (extend `ext/ficha_pdf.py` to cosmetics/cleaning sheets)
- Inputs: `urls.txt` of PDF links, discovered from the ProColombia B2B product pages (`https://b2bmarketplace.procolombia.co/...`, PDFs under `/sites/default/files/products/`), via the Gemini source finder (lane `pc`/`clean`/`supp`) and maker sites' "ficha técnica" links; robots checked per host.
- Parse: text PDFs only (pypdf). Headings: `FÓRMULA CUALITATIVA`, `INGREDIENTES`, `COMPONENTES`, `COMPOSICIÓN`, `INCI`; ids: `NSO[A-Z]?\d{4,6}-\d{2}CO`, `RSA?-?...`, `Notificación Sanitaria`, `TITULAR`, `FABRICANTE`, `PRESENTACIÓN COMERCIAL`, EAN-13 (`7\d{12}`), net content, shelf life, `MODO DE USO`.
- Output: listing schema with `source="ficha_cosmetica"`, `ean` (if on sheet, else null), `specs={"ingredients_text", "nso", "titular", "fabricante", "presentacion", "ingredients_quality":"inci"}`; sheets without EAN go to `out/ficha_cosmetica.noean.gz` (same mechanism as food fichas).
- Matching bridge: `nso` -> `cpdb.invima.rsynso` -> `cpdb.product_invima.ean` (PC 3,544, cleaning 385, supp 158 already linked), else brand+name+size. Loader writes `products.ingredients` only on RS/NSO or EAN match.
- Expected: PC 100..300, cleaning 50..150, supp 20..60.

### D. `crawler/dsld_bulk.py` (offline join, replaces per-brand API calls for supplements)
- Inputs: `https://api.ods.od.nih.gov/dsld/s3/data/DSLD-full-database-JSON.zip` (557 MB, public domain CC0, refreshed with each release, currently 214,790 labels), `eans.txt` (all non-food EANs plus supplement-like names in any domain, from `ext/db_eans.py`).
- Process in a GitHub Actions job: download once, stream-parse labels, normalise `upcSku` (digits only, strip leading zeros, 12 and 13 digit forms), keep labels whose UPC matches `eans.txt` (including UPC-A vs EAN-13 with leading zero). Optional second pass: brand+product name fuzzy match for supplements (Nature's Bounty, Nature Made, Solgar...) flagged `matched_by=name`, only when strength/size agree.
- Output: reuse `rec_from()` from `crawler/dsld.py` (already builds `ingredient_rows`, `servings`, `otheringredients`, thumbnails) so rows are drop-in; add `specs.supp_facts` using the schema in 3.4.
- Expected: supp +30..100 products; the 214,790-label corpus also seeds the supplement dictionary used in 3.3 and 3.4.
- Credit line: "National Institutes of Health, Office of Dietary Supplements, Dietary Supplement Label Database" in the app's sources screen.

### E. `crawler/off.py` refresh for beauty/products (existing script, new inputs)
- Command (existing interface): `python crawler/off.py obf https://static.openbeautyfacts.org/data/openbeautyfacts-products.jsonl.gz out/obf.jsonl.gz eans_nonfood.txt`; likewise `opf` with `https://static.openproductsfacts.org/data/openproductsfacts-products.jsonl.gz` (verify the file name on /data) and `opff` for pet.
- Change: pass the full non-food EAN list (every padding variant is already handled by the `variant` map); keep Colombia-tagged and 770 products as today; also emit `image_ingredients` URLs as images (already done through the `images` dict branch) so the OCR queue can read them.
- Alternative (faster, no 81 GB-scale stream): DuckDB over `https://huggingface.co/datasets/openfoodfacts/product-database/resolve/main/beauty.parquet?download=true` with `WHERE code IN (...)`; same output schema.
- Cadence: monthly; ODbL attribution kept in the app; share-alike applies to the derived OBF-sourced rows.
- Expected: PC +100..300, cleaning +10..40. OBF API is only for single missed EANs (15 requests per minute per IP).

## 5. Order of work and checkpoints

1. Today, no network, no new data: parser fixes 3.2 to 3.4, per-lane vocab, `recheck()` over stored reads (rescore), quantity backfill, supplement re-tagging, spec A. Expected gain: PC about +400..850, cleaning +70..130, supp +20..65.
2. Deploy the lane interleave (3.1) with `lane_images` in the DONE line; confirm equal share in the next 3 batches.
3. Probe brand sites (spec B step 1) on a runner and log in `docs/SOURCES.md`; then specs D (DSLD) and E (OBF refresh), then C.
4. Add the lane-aware Gemini source finder (`pc`, `clean`, `supp` each 50 of the 150 daily searches) and extend `ean_cdn`/`img_api` probes to non-food EANs to bring back-label photos into the queue.
5. After each pass record counts per domain in `docs/RESEARCH_TRACKER.md` (directive 27: three clean passes without new learning before closing a source); re-measure with the section 1 queries.

Realistic ceiling (EST, honest): with all sources above, personal care ingredients move from 5,535 to about 7,000..8,500 products (11.1% to 14..17% of all, 25..30% of formulated), cleaning from 249 to 500..800, supplements from 312 to 400..550. Reaching food-level (17% of all products) for cleaning requires back-label photos or crowd scans; no legal public source publishes cleaning ingredient lists per Colombian EAN.

## 6. Open items and risks
- Direct fetches from this sandbox were blocked by network policy for brand sites (colgate.com, natura.com.co, dove.com, nivea.com.co, clorox.com, lbel.com ...); probing must run on GitHub Actions, and any site that blocks or refuses robots is skipped and logged, never worked around.
- Name matching creates false-positive risk; apply the 0.85 threshold, size equality, and keep `matched_by` for audit and rollback.
- Generic cleaning composition ("tensoactivo aniónico") is not INCI and must be scored with the cleaning KB differently (flag `ingredients_quality='generic'`).
- `product_flags.domain` is regex-derived; the formulated-product denominators above are name-regex estimates.
- Unverified (not researched to evidence): Genomma, Belcorp (Ésika, L'Bel, Cyzone), Avon, Quala, Familia, Kimberly-Clark, Henkel, Reckitt Colombia, Procaps and Tecnoquímicas pages; each needs the spec B probe before any claim.
