# UI_RESEARCH V3 (continuation of UI_RESEARCH.md + UI_RESEARCH_V2.md — one document)

## Parallel round U1 (2026-12-20 23:10 UTC)
## Round U1 (2026-12-20) — competitors, phones, device text size, visual theme (extra pass)

### Yuka/competitor anatomy & complaints
- Yuka opened in Mexico in July 2026. It launched with about 500k products, grows from there, and has more than 6M worldwide (about 4M food and 2M cosmetics). It now operates in 15 countries, and Mexico is its first in Latin America. Premium is still its main revenue (direct search, personalised alerts, offline). The article gives no Mexican price and doesn't say how Yuka handles NOM-051 seals.
  -> Our Colombian head start is the local seals, prices and stores. Yuka can now reach Colombia through Mexico.
  https://www.vinetur.com/20260708104005/yuka-entra-en-mexico-con-500000-productos-evaluados-para-orientar-la-compra.html
- Yuka launched user reviews for all 2M personal-care products on 1 Dec 2026. Reviews are free in all 15 countries and sit in a separate tab beside the score tab. Each one has 5 stars, a required comment and optional photos. Reviews never change the 100-point ingredient score. Submissions are filtered automatically before posting, and users can report a review.
  -> Design note for the future: if we ever add reviews, keep them visibly apart from our score.
  https://www.webull.com/news/16019913635030016
- More copycat and AI scanners keep appearing in the App Store: You Scan, UPF AI (ultra-processed only), RealBite, FoodReveal, Toxiq, Peelback and Fineprint. Ultra-processed-only scanners are now a category of their own.
  -> Our UPF marker is expected and is not a differentiator. Local data and price are.
  https://apps.apple.com/app/id6793713907 · https://apps.apple.com/us/app/-/id6760148953 · https://alternativeto.net/software/purescan--ai-food-scanner/
- Verdict: **not clean**

### Phones & viewports (mass + premium)
- Colombia's Cyber Monday 2026 lists (Portafolio, 30 Nov 2026) feature models not yet in our test matrix: Xiaomi 18 Pro Max, Pixel 11, REDMI Note 17 Pro Max 5G and POCO X8 / F9 Pro. The lists also cover iPhone 16, iPhone 17 Pro and Galaxy S26 Ultra.
  -> Add REDMI Note 17 Pro Max and POCO X8 to the mass/mid set, and Pixel 11 and Xiaomi 18 Pro Max to the premium set. Our matrix only had Redmi Note 15 and Xiaomi 17.
  https://www.portafolio.co/tecnologia/iphone-samsung-xiaomi-o-google-pixel-los-celulares-en-oferta-del-cyber-monday-2026-y-sus-caracteristicas-507396
- These mid-range phones ship 8,000–9,200 mAh batteries. Battery saver therefore matters less, but long sessions are plausible, so camera scanning should stop the stream when the app goes to the background.
- Verdict: **not clean**

### Device text size (OS font scale)
- Checked the Chrome `env(preferred-text-scale)` intent: Chrome 138, Android and WebView only, and it returns 1 on desktop. This is already recorded in UI_RESEARCH rounds 13 and 28.
- Checked `meta name="text-scale"` (Chrome 146) and the CSS Fonts 5 WD. Also already recorded.
- One UI 8: the only scaling issue found is a beta bug from Aug 2025, where the UI shrank in full-screen landscape games. It is not about text and is not relevant.
  https://www.sammyfans.com/2025/08/03/one-ui-8-0-scaling-bug/
- Nothing new found for this topic in this pass.
- Verdict: **clean** (first clean pass; streak 1)

### Visual theme / colour / dark mode / type
- OKLCH token guidance gives concrete numbers we didn't have:
  - Semantic status tokens should differ by at least 15–20 OKLCH lightness points. A typical green-500 / red-500 pair is only about 7 points apart, which is too close for colour-blind users.
  - The test is to view the palette in deuteranopia and then grayscale (achromatopsia). In Chrome DevTools this is under Rendering > Emulate vision deficiencies.
  - Avoid colour-only pairs that blur: red/green, red/olive-brown, green/orange and blue/purple at similar lightness.
  - Use role-named tokens (status-good, status-bad) mapped to OKLCH primitives.
  -> Rule for the score badge: our 4-step score scale must vary in OKLCH lightness by at least 15 points per step, plus a text label and icon. It must pass the grayscale test.
  https://uiux-atlas.pages.dev/lessons/color/color-blindness-and-inclusive-color-design
- Verdict: **not clean**

## Parallel round U2 (2026-12-20 23:10 UTC)
# Round U2 (2026-12-20) — extra pass: scanning, PWA, login, accessibility (new angles only)

## Barcode scanning in a PWA
- GS1 2D-at-retail guideline v1.1 (Dec 2025) says the date is "Ambition 2027", a goal for POS scanners, not a hard cutoff. Three 2D formats count: QR with a GS1 Digital Link URI, Data Matrix with a Digital Link URI, and GS1 DataMatrix (element strings). The linear EAN/UPC stays on pack until 90% of POS can read 2D, and it coexists "as long as there are uses".
  -> The scanner must read EAN-13/UPC-A (main), plus QR and DataMatrix. For a 2D code, parse the GTIN (AI 01) from the Digital Link URL (/01/<gtin14>) or element string, and normalise GTIN-14 to 13 digits. Never open the Digital Link URL itself.
  https://ref.gs1.org/guidelines/2d-in-retail/1.1.0/GS1-2DRetailPOS-Guideline-i1.1-r-2025-12-15
- The LATAM QR guide (Consumer Goods Forum DDVC, with a Bogotá contact) says Digital Link QR on packs is voluntary in the region. It sits within about 50 mm of the linear code and coexists "for several years". Some brands start with plain dynamic QRs (a brand URL with no GTIN).
  -> When the QR has no GTIN, fall back to the linear code ("escanea el código de barras, no el QR").
  https://www.theconsumergoodsforum.com/app/uploads/2026/07/DDVC_QR-GUIA-2026-LATAM.pptx.pdf
- Torch: WebKit bug 243075 (the torch constraint was ignored on iOS) is resolved. Support was added and a reporter saw it working from iOS 17.5.1.
  -> Show a flashlight button when track.getCapabilities().torch is true, on Android and iOS, and hide it otherwise.
  https://bugs.webkit.org/show_bug.cgi?id=243075
- Verdict: Barcode scanning in a PWA: not clean

## PWA install / offline / i18n / images
- iOS 26: WebKit bug 315804 (fixed 22 Jun 2026). In an installed home-screen app, after a push subscription, the first IndexedDB readwrite transaction could hang for about 30 minutes. Users on unpatched iOS 26.x builds still hit it.
  -> Wrap IndexedDB writes in a timeout, retry once in a new transaction, and keep the scan history write tiny.
  https://bugs.webkit.org/show_bug.cgi?id=315804
- Apple developer forum: on iOS PWAs the push endpoint can change after a restart (getSubscription returns null). Old endpoints still return 201, so users can get duplicate or silent pushes. navigator.permissions.query always says 'prompt', and indexedDB can be undefined when a push wakes the service worker.
  -> The server de-duplicates subscriptions per user and device, the app re-syncs the subscription on every open, the app reads Notification.permission (not permissions.query), and the push handler must not depend on IndexedDB.
  https://developer.apple.com/forums/thread/769794
- Workbox: latest stable is 7.4.1 per the GitHub releases page, with no maintenance-change notice. Workbox 7 is the service-worker library.
  https://github.com/GoogleChrome/workbox/releases
- Cloudflare Workers Paid ($5) includes per month:
  - 10 M requests and 30 M CPU-ms;
  - D1: 25 billion rows read, 50 M rows written, 5 GB storage;
  - KV: 10 M reads, 1 M writes, 1 GB.

  -> A D1 product cache (about 166k rows plus flags) and a KV hot cache fit easily. Workers may serve the app API, but the main DB stays on DO Postgres; D1 is an optional edge cache.
  https://developers.cloudflare.com/workers/platform/pricing/
- Verdict: PWA install / offline / i18n / images: not clean

## Login (email + Google)
- Supabase Auth passkeys launched in beta on 28 May 2026, not GA. The JS API is experimental, needs an opt-in, and may change. The relying-party ID must be a bare domain, with up to 5 origins. Native/mobile flows are still asking for feedback.
  -> Two options. Supabase passkeys (beta) carry a break risk. Our own WebAuthn on Cloudflare Workers (SimpleWebAuthn) is stable and inside the $5 plan. Recommend our own WebAuthn plus Supabase or our own email-code login, and revisit when Supabase passkeys reach GA.
  https://supabase.com/changelog/46458-passkeys-for-supabase-auth-beta
  https://supabase.com/docs/guides/auth/passkeys
- Verdict: Login (email + Google): not clean

## Accessibility (WCAG)
- Scandit web SDK accessibility notes:
  - start/stop scanning with a real button (Enter/Space);
  - aria-label on the camera preview ("Vista de cámara para escanear el código de barras");
  - scan results announced through aria-live="polite";
  - 4.5:1 / 3:1 contrast on overlays;
  - short instruction hints ("acerca el código").

  Not covered there, and our own additions: haptic and sound cue on success, a manual-entry fallback always visible (WCAG 2.5.x / 3.2.6 consistent help), and no time limit on aiming.
  https://www.scandit.com/blog/accessibility-compliance-scandit-web-sdk/
- Verdict: Accessibility (WCAG): not clean

## Summary
- All 4 topics: not clean (round U2).

## Parallel round U3 (2026-12-20 23:10 UTC)
# Round U3 (2026-12-20): onboarding/consent, navigation/freemium, brand, seals & stores (next pass after W3)

## Onboarding / profile screens / consent
- **Minors' data: Decreto 1377/2013 art. 12 (now quoted in full in our docs).** Processing a child's or teen's personal data is banned except for public data. It is allowed only when it serves the child's best interest and respects their fundamental rights. Then the legal representative authorizes it, after the minor has been heard according to their maturity.
  For us:
  - Family profiles ("¿Para quién compras?") for children are minors' data, and a child's allergies or conditions are minors' sensitive data. The adult account holder must authorize them as legal representative, with a separate checkbox.
  - Child profiles should stay on the device by default and hold only what the result screen needs (allergies, age band). No account sign-up for under-18s.
  - The age question at sign-up should be "¿Eres mayor de 18?". Under 18 gets the app without an account or sync.
  https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=53646
- **Art. 6 restated: no service may be conditioned on giving sensitive data.** The holder must be told that answering is optional and which data are sensitive, and why. This confirms the existing rule (works fully without conditions) and adds a wording requirement: the condition screen must literally say it's optional and name the data as "sensibles".
- **SIC enforcement (Feb 2026).** Administrative orders against a hospital and an EPS for disclosing a health record. A 2026 opinion piece by a data-protection lawyer argues that generic "autorizo" checkboxes do not meet the prior, express and specific standard. That supports one specific consent per purpose (conditions, sync, research), never a bundled checkbox.
  https://www.asuntoslegales.com.co/analisis/andrea-garzon-cardenas-4116220/proteccion-de-datos-sensibles-un-reto-cada-vez-mayor-4387560
TOPIC: not clean

## Navigation / settings / freemium / price block
- **Google Play fees (from Jun 2026, first in the US, UK and EEA).** Google split its fee into a service fee of about 9-20% depending on the app type and programme, plus a 5% billing fee charged only when Google's payment system is used. External payments skip the 5%. A global rollout was announced but with no date or country list, so Colombia is unconfirmed.
  For us: if the PWA is later wrapped as a Play app, re-check the Colombian terms then. The web subscription (option B/C) has no store fee at all.
  https://www.infobae.com/tecno/2026/06/27/google-play-rompe-una-de-sus-reglas-historicas-asi-cambiaran-los-pagos-dentro-de-las-aplicaciones/
  https://developer.android.com/blog/posts/a-new-era-for-choice-and-openness?hl=es-419
- **Recurring payments without cards: Bre-B automatic debits.** Since Jul 2026, fintech DRUO is the first provider. The user links a Bre-B key once and later charges are approved automatically. Uses listed include subscriptions; the cap is 1,000 UVB, and more providers are due "in coming months". No fee is published.
  For us: a COP web subscription can be card + PSE (one-off per period) now, and Bre-B automatic debit when a gateway offers it. That matters because many Colombians have no credit card.
  https://www.vanguardia.com/colombia/2026/07/22/colombia-avanza-hacia-los-pagos-automaticos-bre-b-habilitara-debitos-recurrentes-sin-tarjetas/
  https://www.elheraldo.co/economia/2026/05/06/a-traves-de-bre-b-se-podran-programar-pagos-automaticos/
- **Wompi (Bancolombia/Cibest), Sep 2026.** QR payment fee cut to 1%. A cheap one-off option for a yearly plan paid by QR.
  https://cambiocolombia.com/peso-a-peso-paso-a-paso/articulo/2026/9/wompi-amplia-los-pagos-sin-contacto-y-baja-al-uno-por-ciento-la-tarifa-de-los-pagos-con-qr
- **Yuka paywall library (Adapty, screenshots to Jun 2026).** Three "Premium Member" products at $10/$15/$20, matching what we already have. No COP price was findable, so this is nothing new beyond confirming the pay-what-you-want model persists through 2026.
  https://adapty.io/paywall-library/yuka/
TOPIC: not clean

## Brand / name / icon / tone
- **Store name check (web search only).** No app called "AlphaDog" or "AlphaDog Salud" showed up on Google Play or the App Store. The results are dog-training apps with similar "-dog" names (PawChamp, GoDog, Dobbie, AltuDog developer). The name looks free in the stores, but "dog" places it among pet apps in search, so the store listing needs a clear subtitle ("Salud - escáner de alimentos") and category Health & Fitness / Food. The SIC background search is still required.
  https://play.google.com/store/apps/developer?id=AltuDog
- **Tone of voice.** The SIC publishes its own "Guía del Lenguaje Claro". As the regulator that judges our health warnings as advertising, it is the most fitting reference for our style sheet, ahead of the Colombia Compra manual already noted.
  https://sigi.sic.gov.co/SIGI/files/mod_documentos/anexos/221/GUIA%20DEL%20LENGUAJE%20CLARO.pdf
TOPIC: not clean

## Colombian seals & stores
- **Cencosud closed all Spid stores in Colombia (announced 14 Jun 2026).** Jumbo, Metro and Easy continue, and Cencosud says it is not leaving Colombia. Any "spid" store label or listing source should map to closed; Jumbo/Metro sources stay valid.
  https://www.portafolio.co/negocios/empresas/cencosud-confirma-cierre-de-todas-las-tiendas-spid-en-colombia-y-reorganiza-su-operacion-local-496182
- **Merqueo (online grocer, later with physical stores) has shut down (reported Apr 2026).** Suppliers stopped deliveries over unpaid debts. Any Merqueo listings or prices are stale and must not show as "available". Both closures are attributed to competition from D1 and Ara.
  https://www.pulzo.com/economia/spid-merqueo-cierran-definitivamente-colombia-d1-ara-quedan-PP5140407
- The Aug 2026 "cadena cerró más de 100 locales" headlines recycle the Colsubsidio closure, which is already recorded. Nothing new there.
  https://www.canal26.com/economia/2026/08/19/oficial-y-confirmado-una-reconocida-cadena-de-supermercados-cerro-mas-de-100-locales/
- Seal regulation: no newer item found this pass beyond the Apr 2026 draft already recorded.
TOPIC: not clean

## Parallel round U4 (2026-12-20 23:10 UTC)
# Round U4 (2026-12-20) — copy, alternatives, store display, learn-more (new angles only)

## Result-screen copy in es-CO (+en/pt/fr)
- Nutri-Score logo is a registered mark: only food operators may put it on products. Software/app editors may use it to inform
  the public only after an "exceptional use" request by e-mail to the regulator (Santé publique France for several countries).
  Free of charge, but the logo must be reproduced unaltered, with no added text.
  -> We must NOT show the official Nutri-Score logo for our own computed grade without that permission. Use our own verdict
  scale and say "calculado con el método Nutri-Score" in text only, or request the exceptional-use right first.
  https://www.blv.admin.ch/dam/fr/sd-web/HGZNnGi-OQON/benutzerreglement-nutri-score-en.pdf
- US FDA "healthy" claim (final rule Dec 2024): effective 28 Apr 2025 after a freeze; 3-year compliance window; criteria = a
  food-group amount plus limits on added sugars, sodium, sat fat; the official "healthy" symbol is still NOT final.
  -> en-US copy: never use the word "healthy" as our verdict (it is a regulated claim there); use "Good choice"/"Fits your profile".
  https://www.fda.gov/food/hfp-constituent-updates/fda-finalizes-updated-healthy-nutrient-content-claim
- Brazil (pt-BR): ANVISA public consultation CP 1.358/2025 (open to 9 Mar 2026) revises RDC 429/2020: juices, fruit pulps and
  purées would count as added-sugar sources; unified rounding rules for energy, nutrients and %VD (affects when the "lupa" applies).
  No final rule found yet. -> pt copy keeps "ALTO EM" lupa wording; our added-sugar logic for pt-BR users must be versioned.
  https://idec.org.br/pdf/guia-participacao-cps_1357_2025_1358_2025_anvisa.pdf
- Experts quoted by NPR (May 2025) after scanning the same items with Yuka, ZOE, Bobby Approved and Open Food Facts: verdicts
  disagree widely (an almond butter 78/100 in one app, rejected in another for cane sugar); they ask apps to disclose data sources
  and how the rating is built. -> "¿Cómo calculamos esto?" link on every result + source chip (etiqueta / tienda / estimado).
  https://www.npr.org/2025/05/26/nx-s1-5391915/phone-apps-food-nutrition-health
- Uncertainty: PHAC 2025 review (Health Promotion and Chronic Disease Prevention in Canada, vol 45 no 10) and the web RCT on
  written uncertainty find that stating uncertainty plainly does not lower trust much and is preferred to hiding it.
  -> "Dato estimado" badge + one line why (e.g. "leído de la foto del empaque", "calculado de los ingredientes").
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12652265/  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7445603/
- Verdict: not clean

## Alternatives / suggestions ranking
- No new angle beyond recorded swap trials (rounds 27, 47, W4). One addition: the experts' disagreement point above means a swap
  must show WHY it is better in our method (same nutrient the user cares about), not just a higher number.
- Verdict: not clean (minor: reason line tied to method transparency)

## Store availability display
- Nothing new beyond W4 (7-day price-claim freshness) and W3 (online unit-price ruling). Searched price-history norms: already
  recorded (30-day "antes/ahora" rule).
- Verdict: clean (first clean pass for this topic)

## Learn-more pages (nutrition, ingredients, fit)
- INFLESZ (Spanish readability for patient texts, validated by Barrio-Cantalejo et al.): bands <40 very hard, 40-55 somewhat hard,
  55-65 normal, 65-80 fairly easy, >80 very easy; patient texts should score above 55.
  -> Add INFLESZ >= 65 ("bastante fácil") as our learn-more target next to Fernández-Huerta >= 70; check in CI.
  https://recyt.fecyt.es/index.php/ASSN/article/view/1953
- Label-format evidence: Bahrain online-grocery RCT (n=360, published May 2026): a multiple traffic light label alone did not
  improve basket quality; only 47% read it correctly; 64% named Nutri-Score the hardest to understand.
  -> Colour alone is not enough: our per-nutrient rows keep words ("Alto", "Bajo") + the amount, and the learn-more page explains
  the scale in one sentence with an example.
  https://mdpi-res.com/d_attachment/nutrients/nutrients-18-01645/article_deploy/nutrients-18-01645.pdf
- Verdict: not clean

## Parallel round U5 (2026-12-20 23:10 UTC)
# Round U5 (2026-12-20) — Notifications/alerts + Recipes (one more pass)

## Notifications / alerts

- **INVIMA alert source: a searchable website only, with no feed.** The alerts list (app.invima.gov.co now redirects to www.invima.gov.co/alertas-sanitarias) holds 6,344 documents from 2008 to 2026. It can be filtered by year and area (Alimentos y bebidas, Medicamentos, Dispositivos, Cosméticos/aseo/plaguicidas) and by type (alert or safety report). Free text searches product, lote, registro sanitario, titular and alert number.
  - Each entry shows the number (e.g. 424-2026), title, status (En seguimiento / Cerrada), date, reason (defectuoso / fraudulento) and a PDF.
  - The listing has no barcode, brand or lote field, and there is no RSS, export or API.
  - Matching to our products has to go through **registro sanitario** (we store INVIMA numbers) plus name and brand text from the PDF. An EAN match is not possible.
  - Many food alerts are about **fake registro numbers** (e.g. alert 55-2026: MULTIFORT powder "RSA-001772-2019 (Falso)"). This makes a "registro sanitario falso/vencido" check on scanned products a high-value feature.
  - We would need our own scheduled scraper over a public government page, following robots.txt and polite rate limits.
  - https://www.invima.gov.co/alertas-sanitarias
  - https://app.invima.gov.co/alertas/ckfinder/userfiles/files/ALERTAS%20SANITARIAS/Alimentos_Bebidas/2026/Marzo/Alerta%20No_%20%2355-2026%20-%20Alimento%20en%20Polvo%20denominado%20%E2%80%9CMULTIFORT%E2%80%9D%20con%20RSA-001772-2019%20(Falso)%20.pdf
- **US recalls for imported products: openFDA food enforcement API.** It is weekly, covers 2004 to now, and its records include `code_info`, which often holds "UPC No. …" plus lot and expiry. This allows a **barcode-level match for US-imported products sold in Colombia**. The `openfda` sub-object is empty for food. Terms are at open.fda.gov/terms (US government data).
  - https://open.fda.gov/apis/food/enforcement
  - https://api.fda.gov/food/enforcement.json?limit=1
- **EU recalls: the public RASFF Window is view-only.** Notification details need an authorised login, and there is no public export or API. Only third-party scrapers exist, so do not use them.
  - EU-imported products: use the national recall pages instead (later round) or skip.
  - https://webgate.ec.europa.eu/imsoc-guide/rasff-window-help/en/what-is-rasff-window-.html
- **Opt-in numbers refined (Airship 2026).**
  - The best Android category is Utility & Productivity, at 86.6% (90th percentile). Retail has the lowest iOS floor, at 18.1%.
  - Onboarding that explains the app's value lifts opt-in up to 40% above the category average. One educational-campaign case saw +23%.
  - There is still no LatAm or Colombia breakdown.
  - This supports positioning our push as a **utility (safety alerts)**, not retail/price, in the pre-prompt copy.
  - https://www.airship.com/mobile-app-push-notification-benchmarks-for-2026/
- **Email vs push for "alert me" items.** A back-in-stock alert provider measured 63% open and 10.2% click on 12.5M alert emails (Jul 2025 to Jun 2026). Push won on click-through in its 2024 comparison, but has since shrunk to a fraction of a percent of alert volume.
  - So offer **email as the default channel for price alerts** (it survives Chrome push throttling and iOS install limits), with push optional.
  - https://notify-me.io/reports/optimizing-notification-strategies-for-e-commerce-growth

Notifications / alerts: not clean

## Recipes (future)

- **ICBF 18 traditional preparations (2017, part of the TCAC).** It covers 18 regional dishes (ajiaco santafereño, bandeja paisa, mote de queso, sancocho valluno, tamal tolimense, lechona…). Each has standardized ingredient amounts per portion, steps, and composition per 100 g (proximal, fibre, minerals, vitamins, cholesterol, fatty acids).
  - The book prohibits reproduction without ICBF authorisation, so it is usable only as a **validation reference** for our recipe calculator, or after asking ICBF for permission.
  - https://www.icbf.gov.co/system/files/caracterizacion-composicion-18-preparaciones-tradicionales-icbf1_0.pdf
- **TCAC page updated 19 May 2025.** It offers a "versión descargable", but states no reuse licence ("Requisitos de Ley: ninguno" refers to requests, not reuse).
  - Treat it like the ICBF book: internal calculation is plausible as public-government data, but publishing TCAC rows needs a check or permission.
  - https://www.icbf.gov.co/tabla-de-composicion-de-alimentos-colombianos-tcac
- **Open Colombian dish list: Mendeley dataset of traditional Colombian preparations from Facebook surveys** (2023, CC BY 4.0). The page doesn't say whether it holds ingredient amounts.
  - It is a candidate seed list of dish names with attribution, needing a check of contents.
  - https://data.mendeley.com/datasets/kw7mkpf3zv
- **MinCultura "inventario de recetas de cocinas tradicionales" matrix (PDF).** It is an inventory of traditional recipes. Terms are still unverified (same open point as earlier rounds).
  - https://patrimonio.mincultura.gov.co:443/SiteAssets/Paginas/INVENTARIO-DE-RECETAS-DE-COCINAS-TRADICIONALES-COLOMBIANAS/Matriz%20inventario%20actualizada.pdf
- **Allergen-aware substitution research (2025 survey).** Datasets include Recipe1Msubs, Food.com-derived pairs (3,344 linked to USDA), Cook's Thesaurus (about 2,300 pairs) and a 704-substitution ground truth. Four published approaches target allergy-driven substitution. The survey gives no licences.
  - For the future recipes feature: start with a small hand-curated Spanish substitution table (milk, egg, wheat, peanut…) checked against these sources, not a model.
  - https://arxiv.org/html/2501.01958v1

Recipes (future): not clean
