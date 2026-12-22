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
