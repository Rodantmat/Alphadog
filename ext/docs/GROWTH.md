# AlphaDog Salud - growth tracking

Owner directive (2026-12-21): report and document growth % for products, nutrition facts, ingredients, photos, sources and every important aspect. The report can be requested at any time: always keep it current.

How it is measured: `cpdb.growth_snapshots` stores a JSON of counts per check (baseline = id 1). Every 20-minute check runs `ext/sql/growth_snapshot.sql` (param = label) and `ext/sql/growth_report.sql`, which gives per metric: baseline, now, delta, growth % and coverage % of all products. Tracked: products, nutrition, ingredients, both, photos (1 and 2+), thumbnails, allergens, seals, multi-source products, listings, listing sources, price observations, OCR label reads, flags computed, domains (total / crawl / new), found domains, schema size in MB (cap raised by owner to 10 GB).

## Baseline 2026-12-21 01:55 Bogota (before the aggressive expansion)
products 166,675 | nutrition 11,094 (6.7%) | ingredients 17,756 (10.7%) | both 4,837 (2.9%) | photo 161,522 (96.9%) | 2+ photos 108,950 (65.4%)
allergens 350 | seals 289 | multi-source 68,913 | listings 531,445 (187 sources) | price obs 257,320 | OCR reads 480,967 | domains 1,612 (crawl 313, new 320) | schema 2,537 MB

## Log (newest first; appended at every check)
