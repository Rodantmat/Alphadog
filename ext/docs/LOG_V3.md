# LOG V3 (continuation of LOG_V2; the pair is one document)

## 2026-12-22 picture waves (Claude helpers, Sonnet, Parallel image_search)
- 62 helper batches of 60 branded products without a picture. Find rate 15-35%, best 56/60 on Chile/Argentina EANs (Open Food Facts path = EAN). No-picture products 4,915 -> ~3,670.
- Accept rule: (a) EAN/UPC in image or page URL, or (b) same brand + all distinctive name words, >=300px, single product shot. Bad hosts: mlstatic, mercadolibre, amazon, social sites, rappi, walmartimages, shopify cdn.
- Pass 2 on 'none' rows (brand sites/retailers): 16/120 = 13%. Not scaled.
- LESSON: ext/check_pics.py runs from GitHub IPs that stores block; it reported false "broken" links. Never use it to delete pictures.
- LESSON: parallel agents must claim rows with FOR UPDATE SKIP LOCKED.

## Source probes for ingredients/nutrition (30 products each)
- Pharmacy/OTC compositions from Colombian pharmacy pages that show the EAN: ~50% -> scaled.
- Supplements: 17-25%. Pet food: pet-store pages 3 of 13 real products; scaling with pet-P agents.
- Personal care web search 2/30, food brand sites 1/30, cleaning ~0: stopped.
- Label-photo reading by Claude vision: ~5% tables (front-of-pack photos). Stopped.
- Applied only to NULL fields; agent_facts.agent is now text.

## Standing
- No block workarounds (403/captcha). A wrong value is worse than none.
- Growth 1222 16:42 UTC: products 179,247; nutrition 11,378; ingredients 20,481 (+88 pharmacy after); products/listings flat since 06:22 UTC (crawls saturated).
