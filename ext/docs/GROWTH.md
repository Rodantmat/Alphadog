# AlphaDog Salud - growth tracking

Owner directive (2026-12-21): report and document growth % for products, nutrition facts, ingredients, photos, sources and every important aspect. The report can be requested at any time: always keep it current.

How it is measured: `cpdb.growth_snapshots` stores a JSON of counts per check (baseline = id 1). Every 20-minute check runs `ext/sql/growth_snapshot.sql` (param = label) and `ext/sql/growth_report.sql`, which gives per metric: baseline, now, delta, growth % and coverage % of all products. Tracked: products, nutrition, ingredients, both, photos (1 and 2+), thumbnails, allergens, seals, multi-source products, listings, listing sources, price observations, OCR label reads, flags computed, domains (total / crawl / new), found domains, schema size in MB (cap raised by owner to 10 GB).

## Baseline 2026-12-21 01:55 Bogota (before the aggressive expansion)
products 166,675 | nutrition 11,094 (6.7%) | ingredients 17,756 (10.7%) | both 4,837 (2.9%) | photo 161,522 (96.9%) | 2+ photos 108,950 (65.4%)
allergens 350 | seals 289 | multi-source 68,913 | listings 531,445 (187 sources) | price obs 257,320 | OCR reads 480,967 | domains 1,612 (crawl 313, new 320) | schema 2,537 MB

## Log (newest first; appended at every check)
- 2026-12-23 05:50 UTC (vs baseline): products 180,453 (+8.3%) | nutrition 11,453 (+3.2%; 6.3% of products; all seven values 7,291, counting both key formats) | ingredients 22,213 (+25.1%; 12.3%) | both 5,287 (+9.3%) | photo 176,869 (+9.5%) | 2+ photos 124,836 (+14.6%) | 3 photos 100,452 | R2 thumbnails 0 | label reads 704,346 (+46.4%) | listings 661,306 (+24.4%) | price obs 313,743 (+21.9%) | cpdb schema 3,417 MB.
- 2026-12-22 02:55 UTC check 34: products 179,245 | nutrition 11,221 | ingredients 20,390 | label reads 610,754 | listings 639,404 | schema 2,891 MB. Since check 33 (22:01 UTC): +9 products, +3,054 reads, +14,242 listings. Nutrition +23 vs 01:53 (Alqueria manufacturer fill, 20 rows).
- 2026-12-22 sources closed (no bulk nutrition): Alpina (PDFs claims/legal; pages no tables), Colombina (EAN only), Nestle FamilyNes (per prepared portion), D1 PDFs (~10-15 clean tables, one-off), Farmatodo/Exito/Postobon info site (blocked, left alone). Done: Alqueria (20 rows).
- 2026-12-21 22:01 UTC check 33: products 179,236 | label reads 607,700 | listings 625,162.
- 2026-12-21 19:05 UTC check 28 and 14:38 UTC check 22 stored in cpdb.growth_snapshots.
