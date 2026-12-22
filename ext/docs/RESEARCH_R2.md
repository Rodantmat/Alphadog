# AlphaDog Salud - research round 2 (2026-12-22)

Status tags: VERIFIED = primary source read; UNVERIFIED = design recommendation or secondary source only.

## 1. Colombian front-of-pack seals (Res. 810/2021, amended by Res. 2492/2022)
Source: https://faolex.fao.org/docs/pdf/col214893.pdf (full text read).
- EXCESO EN SODIO, solids: sodium mg / kcal >= 1, or sodium >= 300 mg per 100 g. Liquids: sodium mg / kcal >= 1, or (non-caloric) >= 40 mg per 100 mL.
- EXCESO EN AZUCARES: free sugars g x 4 / kcal x 100 >= 10 % (free = added + sugars of fruit/vegetable juices, Res. 3803/2016). Do not use total sugars.
- EXCESO EN GRASAS SATURADAS: sat g x 9 / kcal x 100 >= 10 %.
- EXCESO EN GRASAS TRANS: trans g x 9 / kcal x 100 >= 1 % (9 kcal/g is UNVERIFIED).
- CONTIENE EDULCORANTES: any amount, detected from the ingredient list.
- The nutrient seal applies only if that nutrient was added. Exempt: infant formula, single-ingredient foods, plain tea/coffee, bulk, artisanal, unprocessed.
- OPEN: our food scorer exempts 100 % juice from the sugar seal; the text counts juice sugars as free sugars. Check before changing.

## 2. Additive evidence (neutral levels alto / moderado / bajo)
Rule: alto only with regulator/IARC genotoxicity, IARC 1/2A or withdrawal.
| Additive | Level | Source |
|---|---|---|
| Titanium dioxide E171 | alto | EFSA 2021 (genotoxicity not excluded; banned in EU food) |
| Nitrites E249/E250 | moderado | https://www.efsa.europa.eu/en/press/news/170615 |
| Nitrates E251/E252 | bajo-moderado | EFSA 2017 |
| Azo dyes (E102, E110, E122, E124, E129) | moderado | Southampton studies; EU warning label |
| Aspartame E951 | moderado | https://www.who.int/news/item/14-07-2023-aspartame-hazard-and-risk-assessment-results-released |
| Sucralose E955, acesulfame K E950 | bajo-moderado | EFSA / FDA |
| Sweeteners in general | moderado | WHO 2023 (no weight-control benefit) |
| MSG E620-625 | bajo | https://www.efsa.europa.eu/en/press/news/170712 |
| BHA E320 | moderado | EFSA 2011 ADI 1 mg/kg |
| BHT E321 | moderado | ADI 0.25 mg/kg (secondary) |
| Phosphates E338-452 | bajo-moderado | https://www.efsa.europa.eu/en/press/news/190612 |
UNVERIFIED (need primary sources before shipping): TBHQ, carrageenan, benzoates, sorbates, sulfites, palm oil, HFCS, caramel colour.

## 3. Alternatives logic (design, UNVERIFIED as "what Yuka does")
Same category and format class; score at least +10; no worse seal count; no new high-risk additive; price within +/-25 % when known; reason line = top 2 differences in Spanish; neutral wording ("mejor puntaje en esta app").

## 4. Pricing
- Per-unit price (PUM): kg / litre / metre, same unit within a category (SIC; https://sic.gov.co/inconvenientes-con-el-precio) - VERIFIED.
- Ley 1480 art. 26: prices in COP with taxes included - VERIFIED. No "antes/ahora" without dated evidence (SIC).
- Outliers (Open Prices): a price is an outlier when its group has >= 3 prices and it is above 3x or below 1/3 of the median - VERIFIED (https://openfoodfacts.github.io/open-prices/topics/outlier-detection/). Our window: 30 days "reciente", 31-90 "puede haber cambiado", over 90 only in history (UNVERIFIED).
- Show a range only with >= 3 prices from >= 2 sources; otherwise "dato unico" with date. Badge text: "por debajo de la mediana reportada" (UNVERIFIED).
- Always show date, city, source and "precio reportado por usuarios, puede variar en tienda".

## 5. Location
- City/department chosen by the user by default; device geolocation only after a consent screen; do not persist coordinates (UNVERIFIED).
- Ley 1581/2012: consent prior, express, informed; no pre-ticked boxes; keep proof (VERIFIED, SIC FAQ). Whether precise geolocation is sensitive data: UNVERIFIED, confirm with a Colombian lawyer.
- Store locations: OpenStreetMap (ODbL, attribution + share-alike) - VERIFIED. Chain locators: check each chain's terms first.

## 6. Customer collaboration
- Contribution types: missing product (barcode + 3 photos), price report, report wrong data (reasons like Open Prices: wrong price, product, place, date, other).
- Fooducate: 3 photos, automatic extraction, user review - VERIFIED. Yuka: 15 automated checks, unreliable lists to manual transcription, brand data locked, bad-faith users banned - VERIFIED.
- Trust levels, two-user agreement, rate limits, non-cash rewards (badges, levels) - UNVERIFIED design.
- Photos: strip EXIF/GPS, reject photos with minors (Ley 1581 art. 7), retention period for raw photos.
- Consent text (es-CO) draft needs legal review; unticked checkbox, licence grant for photos, timestamped record. RNBD registration threshold: confirm with a lawyer.

## 7. Round 3 verified additions (EFSA / EU primary sources, 2026-12-22)
| Item | Level | Source |
|---|---|---|
| TBHQ E319 | bajo (ADI 0.7 mg/kg) | efsa.europa.eu/en/efsajournal/pub/4363 |
| Carrageenan E407 | bajo-moderado (temporary ADI 75 mg/kg, more data requested) | efsajournal/pub/5238 |
| Benzoates E210-213 | moderado (ADI 5 mg/kg; children may exceed) | efsajournal/pub/4433 |
| Sorbates E200/202 | bajo (group ADI 11 mg/kg) | efsajournal/pub/5625 |
| Sulfites E220-228 | moderado (ADI withdrawn 2022; allergen) | efsajournal/pub/7594 |
| Palm oil (3-MCPD, glycidyl esters) | alto for children/high consumers | efsajournal/pub/4426 |
| Erythritol | bajo-moderado | EFSA 2023 re-evaluation summary |
| BHT E321 | bajo (ADI 0.25 mg/kg) | efsajournal/pub/2588 |
Corrections: benzoate ADI is 5 mg/kg (not 20); sorbate group ADI 11 mg/kg since 2019.
Colombian seals VERIFIED: trans seal at >=1 % of energy (Res. 2492/2022 Tabla 17); sugar seal at >=10 % energy from free sugars incl. juice sugars; sweetener seal at any amount; products with a seal cannot carry health claims. UNVERIFIED: whether a juice with nothing added gets the sugar seal (see ABECE of Min. Salud).
Cosmetics VERIFIED (EU): butyl/propylparaben safe to 0.14 %; isopropyl/isobutyl/phenyl/benzyl/pentylparaben prohibited; MIT banned in leave-on; BP-3 max 2.2 % body / 6 % face; octocrylene to 10 %; formaldehyde warning from 0.001 % free formaldehyde. Andean Decision 833: no own annex; do not say "prohibido en Colombia" unless an SGCAN resolution says so (e.g. Res. 2548 bans TPO and DMPT).
Cleaning: use hazard flags (corrosivo, irritante, sensibilizante respiratorio, ambiental) plus a "no mezclar con cloro" notice rather than a numeric penalty.
## 8. New source candidates (round 2)
Ingest: lineaestetica.co (EAN in WooCommerce table), misvitaminas.com.co, tiendaambrosia.com, botanitas.com (Shopify), tienda.makro.com.co. Probe first: pricesmart.com/es-co, alkosto.com (food), farmatodo.com.co (ingredients, no EAN), cruzverde.com.co. Blocked: dermastore.com.co (robots Disallow /).
