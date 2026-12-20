# App interface research (owner request 2026-12-19 14:25 Bogotá)

Scope from the owner: web page installable to the home screen (PWA) first, real Android app later; email login + Google
sign-in (reuse setup from his other repos); multi-screen sign-up for conditions, diseases, allergies, intolerances, diets;
camera barcode scanning; result screen with his flags, price (average, range, cheapest supermarket), main nutrition
good/bad with short assertive reasons, Yuka-level clean; auto-fit to any phone (top 50 phones in Colombia); auto language
(es-CO first, en, pt, fr); thumbnails. Research exhaustively in rounds BEFORE coding; realign with DIRECTIVES.md/PROFILES.md.

## Round 1 - Yuka and competitors
- Yuka result hierarchy: photo + name + brand, big score 0-100 with ONE word (Excellent 75-100 dark green, Good 50-75 light
  green, Poor 25-50 orange, Bad 0-25 red); then two lists: **Negatives** and **Positives**, each row = custom line icon +
  nutrient + adverb ("Too sugary", "A bit too fatty", "Low salt", "Excellent amount of fibre") + value per 100 g; tap a
  row -> colour gauge (4 colour bands, Nutri-Score thresholds, separate drink scale). Additives row lists each additive
  with risk dot (red/orange/yellow/green) and sources. Alternatives ("better choices") when the score is poor.
- Why people like it: 1-second answer from colour + word; reasons right under; details only on tap (progressive
  disclosure); camera is the centre tab and opens immediately; camera permission asked only when the user taps scan.
- Complaints / gaps (reviews, Reddit, case studies):
  - a bare number (65/100) means little without the word and reasons;
  - users fear "presence not dose" (additive listed as hazard without amount) -> explain dose/context briefly;
  - EU-centric scoring on local products; scores that contradict common sense (natural pickles vs dyed) erode trust ->
    show WHY, and never hide the raw label;
  - actions (favourite, report, scoring method) buried below long ingredient list -> put them at the top;
  - history only of scans, can't clear in one tap; no "my list"; small product photos;
  - inaccurate/missing data is the #1 reason people abandon scanner apps (Foodvisor, Fooducate reviews) -> show data
    source/confidence and an easy "report / add photo" path;
  - gamification (streaks, celebration screens) annoys adults - avoid;
  - paywalls/trial billing anger users - keep core free;
  - cosmetics: users dislike fear-mongering; allergy/intolerance personalisation is the main value (Bobby Approved, Spoon Guru).
- Our differentiators vs Yuka: personal flags (allergy/intolerance/diet/condition) as the FIRST thing after the verdict,
  Colombian octagon seals, price range + cheapest store.

## Round 2 - Phones, screens and browsers in Colombia (Nov-Dec 2026)
- Market: Xiaomi/Redmi ~27-30% of shipments (Redmi Note 15 best seller; Redmi 14C/15C entry), Samsung ~22-25%
  (Galaxy A06/A07/A16/A17 4G = best-selling Androids), Motorola ~15% (Moto G04s/G15/G35/G67), OPPO ~11%, Honor 7-9%,
  Transsion (Tecno/Infinix/itel) ~10%, ZTE rising; Apple ~22% of users (iPhone 13-17, many second-hand).
  92% of phones sold cost < US$250 -> low-end CPUs, 4 GB RAM, 4G networks: keep the app light (small JS, lazy WASM,
  compressed images, no heavy animations).
- Mobile browsers Colombia (StatCounter Nov 2026): Chrome Android 72.8%, Safari iPhone 19.5%, Chrome iPhone 5.1%,
  Samsung Internet 1.6% -> design for Chrome Android first, fully test iOS Safari.
- CSS viewports Colombia (StatCounter): 414x896 15%, 384x832 5.2%, 390x844 4%, 360x800 3.7%, 393x873 3%, 412x915 2.1%;
  others 360x780/806/820, 393x852, 402x874, 430x932, 440x956. => fluid layout 320-480 px wide (min-tested 320x568),
  heights 640-960; use dvh/safe-area insets (notches, Android gesture bar); type scale with clamp(); test widths
  320, 360, 375, 384, 390, 393, 412, 414, 430, 440 and short screens (360x640) + Android font-scale 1.3.

## Round 3 - Barcode scanning in a web app (PWA)
- getUserMedia needs HTTPS. Native BarcodeDetector works on Chrome Android (Play services; EAN-13/8, UPC) - fast path;
  NOT on iOS Safari (flag only) -> fallback `barcode-detector` polyfill (zxing-wasm, MIT, active, ~1 MB wasm lazy-loaded
  only when needed). Gate on `BarcodeDetector.getSupportedFormats()`, never on constructor existence.
  html5-qrcode / ZXing-JS / qr-scanner are frozen - avoid. Quagga2 1D-only.
- iOS home-screen PWAs: camera permission is NOT remembered (WebKit bug 215884) and camera can be flaky in standalone ->
  on iOS ask camera only on tap, explain it, and offer: type the barcode digits, or take a photo of the barcode (file
  input capture=environment, decoded by zxing-wasm). Torch: `track.applyConstraints({advanced:[{torch:true}]})` Android only.
- Scan tips: rear camera, 1280x720 stream, decode a centre crop every ~100-150 ms, validate EAN check digit, vibrate +
  short beep on success, stop the camera when leaving the screen (battery), duplicate-scan guard.

## Round 4 - Onboarding for diets / allergies / intolerances / conditions + consent
- Best-in-class (Fig, Bobby Approved, Allergy Force, CheckWise, Allerwell, Samsung Food):
  - value first: 1 short welcome ("Escanea y entiende qué estás comprando") then the profile; let people skip and scan
    immediately; ask skipped questions again later, in context (on the result screen: "¿Tienes alguna alergia?").
  - one topic per screen: 1 Alergias -> 2 Intolerancias -> 3 Dieta/estilo -> 4 Condiciones de salud (separate consent) ->
    5 (personal care) Piel -> done; progress dots; "Omitir" on every step; back always works.
  - chips/tiles with icons for the top items (top 14 allergens), search box for the long tail; "Más opciones" expander;
    grouped options (Leche = all dairy; Mariscos = crustáceos + moluscos).
  - severity sheet per item (Fig: Severe/cross-contact not OK vs Intolerance vs Preference) -> maps exactly to our
    allergy (contains + traces = danger) vs intolerance (softer) layers. Ask "¿Te afectan las trazas?" per allergen.
  - family profiles ("¿Para quién compras?") - users shop for kids/partners; profile switcher on the result screen.
  - aha moment right after setup: open scanner with "¿No tienes un producto a mano? Prueba un ejemplo" demo scan that
    shows a red flag against the profile they just made.
- Consent (Ley 1581/2012 + Decreto 1377/2013, like GDPR art. 9): health conditions are SENSITIVE data -> explicit,
  separate, optional consent; say the purpose in one line, never pre-ticked, app works fully without it (conditions just
  hidden), revocable in one tap in Settings, view/edit/delete my data. Allergies/diets: keep them on the device by default
  (localStorage) and only sync to the account if the user signs in; conditions sync only with consent.
  Camera permission asked only when the scanner opens, with a one-line reason first. No notifications at start.
- Disclaimer once (and in Settings/footer): "Información del empaque y fuentes públicas; no reemplaza el consejo médico.
  Si tienes alergia severa, confirma siempre en la etiqueta."

## Round 5 - Visual accessibility rules (WCAG 2.2, Material, Apple HIG)
- Never color alone (WCAG 1.4.1): every verdict = colour + icon shape + word (e.g. red octagon/X + "Evitar",
  amber triangle/! + "Precaución", green check + "Apto", grey ? + "Sin datos"). Test with a colour-blind simulator.
- Contrast: body text >= 4.5:1, large/bold >= 3:1, icons/controls >= 3:1; check in light AND dark mode and in sunlight
  (supermarket aisles are bright) -> slightly heavier weights, no thin greys.
- Touch targets >= 48x48 px with 8 px gaps; primary actions in the thumb zone (bottom); body >= 16 px; respect user
  font scaling (rem units), never block zoom.
- Calm language and red only for real danger (allergen match, "Evitar"); amber for caution; health app tone = reassuring.

## Round 6 - Colombian context
- Octagon seals (Res. 810/2021 mod. 2492/2022): black octagon, white border, white ARIAL BOLD caps "EXCESO EN AZÚCARES /
  SODIO / GRASAS SATURADAS / GRASAS TRANS" and "CONTIENE EDULCORANTES" (+ "No recomendable en niños"), word MINSALUD.
  Colombians recognise them instantly (95% have seen them; octagon most trusted/understood in RCTs) -> show OUR copy of
  the seals on the result screen in the same black-octagon language (instant recognition) - computed from nutrition
  with PAHO thresholds when the photo/label is missing.
- Shopping: discounters D1 and Ara are the most preferred chains, then Mercamío, Éxito, Alkosto, La Vaquita, Olímpica;
  price/savings dominate conversation -> price block is a real differentiator; name stores the way people say them.
- Existing local tools: Los Precios (price comparison, Google login), no strong Colombian label scanner -> open field.

## Round 7 - Login already built in his repos (reuse)
- Rodantmat/Alphadog-Styles `store/worker/index.js` (Cloudflare Worker + D1): email one-time code login (Resend,
  RESEND_API_KEY + MAIL_FROM) and OAuth sign-in for Google (GOOGLE_CLIENT_ID/SECRET, accounts.google.com/o/oauth2/v2/auth
  -> oauth2.googleapis.com/token -> userinfo, verified email only), Facebook, Apple; state table with 10-min expiry;
  session token = random 32 bytes, stored hashed, 30-day expiry; `/api/auth/oauth/<prov>/(start|callback)`.
  => Reuse this exact pattern in a `cpdb-app` Worker (users/sessions/profiles in Postgres via the existing Hyperdrive,
  or D1). Needs: the new redirect URL added to the existing Google OAuth client (or a new client) - owner's Google Cloud
  console. Email codes need a Resend sending domain (free 3k/month) - else Google-only at first.

## Round 8 - PWA install, offline, i18n, images
- Installable on Android Chrome with manifest (name, 192+512 icons incl. maskable, start_url, display standalone, id,
  scope, theme/background colour, screenshots + description for the richer Android install sheet); custom "Instalar"
  button via beforeinstallprompt (Android only). iOS: no prompt -> show a one-time "Compartir -> Agregar a inicio" hint in
  Safari only (never inside the installed app); iOS 26 opens every home-screen site as a web app; apple-touch-icon 180,
  apple-mobile-web-app-title, status-bar style, startup image.
- Service worker per request type: app shell precache/cache-first (hashed files); HTML network-first with offline
  fallback; product API stale-while-revalidate (last scans work offline in the aisle); thumbnails cache-first with a
  size cap; auth/profile writes network-only. Call navigator.storage.persist(); iOS may evict storage -> profile also
  kept server-side once signed in.
- Language: pick from navigator.languages (es-CO > es > pt-BR/pt > en > fr; default es-CO), manual override in Settings,
  all strings in per-language JSON, Intl.NumberFormat('es-CO',{style:'currency',currency:'COP'}) for prices
  ("$ 5.400"), decimals with comma in es/pt/fr. Ingredient text stays as printed (Spanish).
- Images: product photo via our 3-link fallback + R2 thumbnail; serve 160/320 px WebP thumbs from R2 (built by a GitHub
  Action, free tier), lazy-load, fixed aspect boxes (no layout jump), neutral placeholder icon by category.

## Round 9 - app structure, freemium, settings, price block
- Navigation (Yuka redesign studies, Pawka, Fig): 3-5 tabs with Scan in the centre and always reachable: Inicio (history,
  favourites, my lists), Buscar, ESCANEAR (centre, big), Mis listas, Perfil. Top-right menu: Ajustes.
- Trust: show the method ("¿Cómo calculamos?") and each criterion; 83% of testers asked where a score came from.
- Value before sign-up: guest mode can scan before any account (Pawka: mandatory sign-up was the worst friction);
  account only to save profile across devices/history. Future freemium (directive 20): free = limited scans
  (owner: ~3-4; market: Fig 5/month, Pawka 5/day guest, Yuka-redesign 7/day), paid = unlimited + lists + offline +
  family profiles; soft paywall on the scan screen, never hide safety warnings behind it (allergy danger always shown).
- Settings (grouped, searchable, current value on the right): Cuenta (nombre, correo, teléfono), Perfiles (yo + familia),
  Mis restricciones (alergias, intolerancias, dietas, condiciones + consentimiento), Notificaciones/alertas (recalls
  INVIMA, precio bajó), Idioma, Apariencia (claro/oscuro/auto, tamaño de letra), Privacidad (descargar/borrar mis
  datos, revocar consentimiento), Cómo calculamos, Ayuda/reportar un error, Legal, Cerrar sesión.
- Price block (grocery UI research: price first, one loud thing): "Desde $ 5.400 en D1" (cheapest store, bold) +
  "Rango $ 5.400 - 11.900 · promedio $ 7.800 · 8 tiendas" + tap -> list of stores with price and date; "dónde
  encontrarlo" chips (D1, Ara, Éxito...). Always show last-seen date (prices change).

## Round 10 - visual theme, colour, dark mode
- Yuka nutrient gauges: 4 levels (dark green, light green, orange, red), each paired with a plain adverb
  ("Bajo", "Impacto bajo", "Un poco alto", "Demasiado"); limits per nutrient follow Nutri-Score, with separate
  drink scales. Additives use 4 risk dots (none/limited/moderate/high). => We copy the *pattern* (level + word),
  not their brand: our 5 verdict levels = Excelente / Bueno / Regular / Malo / Evitar, Nutri-Score-like hues.
- Verdict palette must be colour-blind safe: pair every colour with an icon shape (check, dot, triangle, octagon-like
  stop) and a word; use blue-leaning green and orange-leaning red so deuteranopes still separate them; never small
  thin coloured text - colour goes on bold text and large areas (Apple HIG).
- Contrast: body 4.5:1 minimum, aim 7:1 for small text (bright supermarket lighting mutes colours);
  bold/large text 3:1 minimum. Test every token in light, dark and high-contrast.
- Dark mode: follow the phone setting (prefers-color-scheme), no separate app toggle by default (Apple guidance);
  dim white product photos slightly in dark mode; warning red/orange get lighter variants on dark backgrounds.
- Neutral brand base (off-white / near-black + one accent), so the verdict colours are the only loud colours on the
  result screen. Colombian octagon seals keep their official black-and-white look (never recoloured).
- Typography: system font stack (fast, no download, renders Spanish accents), min 16 px body, product name 20-22 px,
  verdict word 28+ px bold; numbers in tabular figures for prices/nutrients.

## Round 11 - premium phone set (directive 26)
- Colombia 2025: ~10.5 M phones sold, ~80% under US$200 (Samsung/Valora). iOS ~22% share in 2026 (IDC) - the
  premium buyer base. Samsung premium (S series) grew from 7% to 10% of its units; S26 FE is its best-selling
  premium model, buyers mostly 25-44. Galaxy S26 Ultra was the best-selling Android globally in Q2 2026.
- Premium models on sale in Colombia now: iPhone 18 Pro / 18 Pro Max, iPhone 17 / 17 Pro / 17 Pro Max, iPhone Air,
  iPhone 16 family, 15 family; Galaxy S26 / S26+ / S26 Ultra / S26 FE, S25 family, Z Fold/Flip; Xiaomi 17 / 17T /
  17 Ultra; Motorola Edge 70; HONOR 600 Elite; vivo V70.
- iPhone CSS viewports: 375 (SE 3), 390 (14, 16e), 393 (15, 15 Pro, 16), 402 (16 Pro, 17, 17 Pro, 18 Pro),
  420 (Air), 430 (15 Pro Max, 16 Plus), 440 (16/17/18 Pro Max); all DPR 3 except SE (2). Dynamic Island + home bar
  => env(safe-area-inset-*) mandatory; Safari URL bar changes height => use dvh/svh, not 100vh.
- Foldables (Z Fold inner screen ~ 600-700 px wide, Z Flip ~ 360-412 px tall-narrow) need a 2-column layout at
  >= 600 px and no fixed max height.
- Test matrix budget: ~60% mass Android (Redmi Note, Galaxy A, Moto G, OPPO A, Honor X), ~40% premium (6 iPhone
  widths incl. Pro Max, Galaxy S26 Ultra/S26/FE, Z Fold open + Flip, Xiaomi 17). Premium polish: 120 Hz-smooth
  scroll/animations, high-DPR (3x) thumbnails (srcset), haptics on Android (navigator.vibrate) for scan success.

## Round 12 - alternatives / suggestions (pass 1)
- Yuka ranks alternatives by (1) same narrow category (e.g. strawberry biscuits, lip balm), (2) availability in
  stores, (3) rating Good/Excellent only; default sort = availability, optional sort = rating; no paid placement.
- Field study (FoodNavigator 2019): alternatives often fail because they are not in the store, sit in a far aisle,
  or feel "too different"; some shoppers keep the product as a "treat" when the issue is sugar/fat/salt (additive
  warnings move them more). Some feel loss of autonomy -> tone must inform, not scold.
- SwapSHOP RCT (JMIR 2024): swaps ranked inside the same category by size of improvement in the chosen nutrient;
  barriers = swap not stocked in that store, missing store brands, swaps not matching household diet.
- Evidence: swap offers improve basket healthiness (IJBNPA 2021 RCT, effect larger than Nutri-Score label alone;
  Nutrition Reviews 2026 systematic review: 10/11 studies effective; PLOS Med 2026 RCT). A *justification* raises
  acceptance, and a *personalised* one (compares the nutrient the user cares about, e.g. "40% menos sodio") beats
  a generic "más saludable" (Electronic Commerce Research 2025, N=871).
=> Our rule: candidates = same leaf subcategory + same form/size class + must pass ALL user hard filters
   (allergens, diet, intolerances) + verdict strictly better; rank by: (a) availability (stores where we saw it,
   near the user's chosen stores first), (b) improvement on the user's own priority nutrient/condition,
   (c) price delta (show "y cuesta $X menos" when cheaper), (d) score. Each card shows ONE concrete reason line.
   Include store brands (D1, Ara, Éxito own labels). Never show an alternative that breaks a profile rule.
   No paid placement, ever (neutrality).

## Round 13 - honouring the phone's text-size setting (directive 28), pass 1
- Browsers ignore the OS font size by default (to protect old fixed-pixel sites). Opt-in now exists:
  `<meta name="text-scale" content="scale">` (CSS Fonts 5, W3C draft Dec 2026; supported in Chrome/Edge on Android).
  With it, 1rem = the user's preferred size, so everything sized in rem/em scales automatically; Chrome then also
  skips its own text-autosizing guesswork. Do NOT also multiply by env(preferred-text-scale) (double scaling).
- `env(preferred-text-scale)` gives the factor itself (e.g. 1.0, 1.3, 2.0) - use only for selective tweaks
  (e.g. switch the result card to a 1-column "big text" layout when factor >= 1.3). Android clamps factors < 1 in
  the autosizer; the env value exposes them.
- iPhone Safari: does not apply Dynamic Type ("Larger Text") to normal pages; a page follows it only through Apple's
  system font keyword `font: -apple-system-body` on body (Roselli 2026 recipe, guarded with @supports so it only
  runs on iOS). Safari users can also use "aA" page zoom, which scales layout too. Firefox Android follows OS size
  by default.
- Rules for us: never set a px font size on :root/html; all type and text-coupled spacing in rem/em; unitless
  line-height; no fixed heights on buttons/cards (min-height + padding); media/container queries in em so the layout
  changes when text grows, not only when the screen is narrow; icons sized in em next to text; long Spanish words
  must wrap (overflow-wrap:anywhere for ingredient names); verdict word and score scale but stay on one line
  (clamp with rem bounds, max ~2.5x min).
- Design "mobile + scaled-up first" (Tumath 2026): design the result screen first at 200% text on a 360 px phone,
  then enrich for normal size. At large sizes: 1 column, nutrient rows become stacked label/value, secondary info
  collapses behind "Ver más", scanner button stays fixed and reachable.
- Test matrix: every key screen at text 85%, 100%, 130%, 150%, 200% (WCAG 1.4.4) and reflow at 320 px (1.4.10),
  on Android (Chrome, Samsung Internet, Firefox) and iPhone (Larger Text on/off, aA zoom 125-150%); automated
  screenshot checks for horizontal scroll, clipped text, overlaps.

## Round 14 - brand, icon, name, tone (directive 29), pass 1
- Logo source: Alphadog-Styles store/logo.png (black angel-dog on transparent, 750 px). Recoloured cream on green.
  Mockups in brand/ (4 greens). Cream-on-green contrast: Esmeralda #107A57 4.8:1, Bosque #1F5C3D 7.1:1,
  Salvia #568A68 3.6:1 (fails small text), Menta #00806E 4.4:1. Icons must be maskable (logo inside 80% safe zone),
  plus 192/512 PNG, apple-touch-icon 180, favicon 32/16 + SVG.
- Home-screen label: Chrome recommends short_name <= 12 chars; "AlphaDog " already uses 9, so "AlphaDog Sano"
  etc. get cut ("AlphaDog Sa..."), worse with large system text. => install name (manifest name, <=45) = full
  "AlphaDog <word>", short_name = "AlphaDog" (or the word alone) so the label never truncates.
- es-CO informal vocabulary checked: "¡Pilas!" (be alert / heads up, everyday Colombian), "sanito" (warm diminutive,
  "comer sanito"), "juicioso" (responsible/well-behaved), "bacano/chévere" (cool). Avoid "chimba" (vulgar sense).
- Tone: tú (not usted) in app copy, short punchy lines, light Colombian flavour, never slang that excludes older users.

## Round 15 - copy / microcopy es-CO (pass 1)
- Yuka Spanish: verdict words Excelente / Bueno / Mediocre / Malo with score /100; nutrient lines "Bastante dulce",
  "Bastante calórico", "Demasiado ..."; cosmetics "1 disruptor endocrino potencial", "5 alérgenos", "4 irritantes".
  Its own press notes admit limits: scores a product, not a diet; a bad score is not "prohibido"; compare similar foods.
  Any red additive caps its food score at 49/100.
- LatAm tone research (MultiLingual 2025, Rappi/Cabify/Despegar): users prefer informal + respectful, clarity first
  (>60% rated the most direct variant clearest); BUT Colombian and Peruvian users flagged *excessive* informality as
  unprofessional -> our register: "tú", warm, short, light Colombian flavour only in hero/marketing lines
  ("¡Pilas!"), plain clear Spanish in health facts and warnings.
- Nubank: Colombia says "cuotas", "documento", "cédula de extranjería" - localise vocabulary per country, not just
  translate. Food words to localise for CO: "nevera" (not refrigerador), "mecato" (snacks), "gaseosa", "tinto",
  "domicilio", "D1/Ara/Éxito" store names; prices "$ 5.400".
- Material/Apple/Microsoft writing rules: speak as "tú", app voice = "nosotros" only when the app acts; never mix
  "yo/mi" with "tú" in one sentence; errors: no blame, say what to do next; no fake "¡Ups!"; humour never in stressful
  moments (allergy alerts, errors, health warnings).
- Health copy must not shame: describe the product, not the person ("Este producto tiene mucha azúcar", never
  "No deberías comer esto"); always pair a bad flag with context ("para de vez en cuando") or an alternative; condition
  messages end with the doctor/nutritionist note.
=> Draft lexicon (to validate): verdict Excelente / Bueno / Regular / Malo / Evítalo; nutrient levels
   "Bajo" / "Moderado" / "Alto" / "Muy alto" + plain noun ("Muy alto en azúcar"); good flags start with a verb-less
   positive ("Fuente de fibra", "Sin aditivos de riesgo"); personal alert headline "¡Ojo! Tiene leche" (allergy) in
   red with icon, never softened.

## Round 16 - store availability & price display (pass 1)
- Colombian price comparators found (2026): Priceo (28 supermarkets, daily, shows date per price, "Más barato" tag,
  same-size brand swaps with savings in $ and %), Pillelo (20 stores live, price per kg/L, alerts), Price It (6 chains,
  best price highlighted green, store + date shown), SuperPrecios (7 chains, 26 cities, max 6 h old, barcode scan),
  AhorryGo (30-48 chains incl. D1/Ara/Isimo/Zapatoca/PriceSmart/Mercaldas/Surtiplaza; prices from public info +
  community receipts/in-store confirmations with XP), beeep (43 stores, barcode scan, 30-day history "buen precio /
  normal / alto" indicator), Los Precios (history chart, min price).
- Shared best practices: list stores cheapest first with "Más barato" badge; ALWAYS show the date each price was taken
  and say prices can change in store; mark stale prices as outdated instead of showing them as today's (AhorraYa
  methodology: "a stale price shown as current is worse than none"); only compare identical size/presentation; show
  unit price (per kg/L/unidad) when sizes differ; difference = max-min among stores that have it that day, never vs a
  "precio de lista"; no paid ranking.
- Price-history judgement (beeep) = useful compact signal: "Buen precio / Normal / Alto" vs last 30 days.
=> Our price block: "Desde $ 5.400 en D1 · visto hace 2 días"; range bar min-avg-max; "Normal para este producto"
   (30-day band) when history exists; tap -> list of stores (logo, price, unit price, date, 'desactualizado' after
   N days); city filter later. Availability = stores where we saw it in the last 60 days, ordered by price then
   freshness.
- NEW DATA-SOURCE LEADS (exploration loop): priceo.co, pillelo.com.co, priceit.com.co, superprecios.app,
  ahorrygo.com, beeep.site - check robots.txt/terms + whether product pages expose EAN; partnership/API emails
  like Los Precios.

## Round 17 - learn-more pages (pass 1)
- Nutrition page should mirror the Colombian label people already know (Res. 810/2021 Art. 27-30): title
  "Información Nutricional", serving size + servings per pack, two columns "Por 100 g / 100 mL" and "Por porción";
  rows: Calorías, Grasa total, Grasa saturada, Grasa trans, Carbohidratos, Fibra, Azúcares totales, Azúcares
  añadidos, Proteína, Sodio, Vit A, Vit D, Hierro, Calcio, Zinc. Law bolds Calorías, Grasa saturada, Grasa trans,
  Azúcares añadidos, Sodio at 1.3x size -> we bold the same rows and add our level chip (Bajo/Moderado/Alto) beside
  each; reconstituted products show "por porción preparada".
- REGULATORY CHANGE TO TRACK: MinSalud published (Apr 2026) a draft resolution that would REPEAL Res. 810/2021 (+2492/
  2022, 254/2023) and set a new nutrition + front-of-pack labelling regulation. Our seal thresholds and table logic must
  follow whichever is in force; add a watcher (monthly) for its final adoption.
- EWG Skin Deep pattern worth copying for cosmetics/cleaning: two-part rating per ingredient = hazard (low/mod/high)
  + DATA AVAILABILITY (none/limited/fair/good/robust); "low hazard + little data" is not shown as safe. => our
  ingredient rows: risk chip + "evidencia: sólida / limitada / poca" + 1-line why + source link.
- Open Food Facts pattern: per-nutrient low/moderate/high with traffic colour, quantity adjuster (per portion /
  per package), NOVA group, additive list with links, analysis chips (sin aceite de palma, no vegano...).
- Progressive disclosure (NN/g): result screen holds only what most people need; "Ver más" links must say exactly
  what opens ("Ver tabla nutricional", "Ver los 23 ingredientes", "¿Por qué no es para ti?").
=> Learn-more set: (1) Nutrición (label-style table + chips + per-portion toggle), (2) Ingredientes (in label order,
   each with chip, evidence, why, source; allergens highlighted), (3) "¿Por qué sí / por qué no para ti?" (one row per
   profile filter: diet, allergy, intolerance, condition -> fits / doesn't fit / unsure + reason), (4) Cómo calculamos.

## Round 18 - notifications / alerts (pass 1)
- Web push works on Android in the browser (Chrome/Edge/Firefox, no install needed). On iPhone/iPad it works ONLY in a
  Home Screen web app (iOS 16.4+); since iOS 26 "Add to Home Screen" opens as web app by default (manifest still
  recommended; display: standalone needed on iOS 16.4-18). Permission prompt must come from a tap inside the app;
  every push must show a visible notification or WebKit revokes the subscription after 3 silent ones. Declarative
  Web Push (iOS 18.4+) shows notifications straight from a JSON payload. Sender: VAPID keys from our Worker (free).
- Best practice: don't ask on first launch; ask in context after value is shown (e.g. after scanning, "¿Te avisamos si
  este producto baja de precio o tiene una alerta del Invima?"); state exactly what we'll send; in-app settings to turn
  each type on/off; ~60% of push prompts get blocked when asked badly; keep frequency low (retail averages up to
  ~2 dozen/month at the high end - we aim far below); never disapproving tone in health nudges.
- Alert types ranked by value: (1) SAFETY - Invima sanitary alert / recall matching a product the user scanned or
  saved (Invima publishes alerts by area: alimentos, medicamentos, cosméticos/aseo; searchable by product, lote,
  registro sanitario, titular) -> new data job to ingest and match by brand/name/registro; (2) price drop on saved
  products (optional); (3) better alternative now available at your store (optional, max weekly); (4) product
  reformulated (ingredients changed). No marketing pushes without separate opt-in.
- iPhone users who haven't installed the app: email fallback for safety alerts (they already gave email at login).

## Round 19 - how to show Invima alerts (pass 1, from our own matched data)
- First registro-based match (cpdb.alert_matches): ~190 products / 29 alerts, mostly sports supplements (GMN, Megaplex,
  Isopure, Nutramerican - Aug-2026 alert "alimentos con incumplimientos") and counterfeit-medicine alerts (Buscapina
  Compositum lote F0537A). Most alerts are "Producto fraudulento" (711/891): the GENUINE product is fine, a fake or
  misused registro circulates. One registro often covers a whole product family.
=> Display rules: never paint the genuine product as dangerous. Type-specific copy:
   fraudulento: "Invima alertó sobre versiones falsas de este producto (lote F0537A). Cómpralo en tiendas confiables y
   revisa el lote." ; alterado/contaminado/retiro: red alert "Retirado del mercado - lotes X" ; incumplimiento:
   "Invima encontró incumplimientos en el etiquetado/registro de este producto (ago 2026)". Always link to the Invima PDF
   and show the date; alerts older than 2 years shown only in the learn-more page. Score is NOT changed by a
   'fraudulento' alert; recalls of specific lots are shown but don't change the product score either (lot-specific).

## Round 20 - recipes (future feature, pass 1)
- No free recipe API allows commercial use as of Dec 2026: Edamam free = personal/non-profit only (Basic USD 9/mo,
  10k calls, attribution badge, no instructions for web recipes); TheMealDB free = dev only, paid for app release;
  Spoonacular free 50 points/day, backlink, commercial use not stated, cache max 1 h; FatSecret basic unclear.
  USDA FDC (CC0) and Open Food Facts (ODbL) are free commercially but hold food/product data, not recipes.
- Colombian sources: ICBF "Recetario Étnico de Colombia" PDFs per region (Cesar, La Guajira, Huila, San Andrés, Chocó,
  Antioquia, Amazonas, Tolima, Vaupés...) + ICBF 2025 guide recipes (biodiversity / real food) -> licence to check
  (government publication; ask ICBF if reuse allowed with credit).
=> Plan (future, matches owner's 'easy recipes for the selected diet'): own small curated set of simple Colombian
   recipes (written by us, nutrition computed from USDA FDC/our own DB, tagged with the same diet/allergen/condition
   rules as products), filter by user profile, link ingredients to products in our DB with good scores + price.
   No paid API needed; optional Edamam Basic later only if owner approves cost (he wants no extra costs).

## Round 21 - barcode scanning, pass 2 (new details)
- Still true Dec 2026: native BarcodeDetector only in Chrome/Samsung Internet on Android (needs Google Play Services;
  phones without it report an EMPTY format list -> check getSupportedFormats() includes ean_13, not just the class).
  Safari iOS 17-27: behind a flag, off; reported broken on iOS 18+ (WebKit 281848). => zxing-wasm fallback (~1 MiB
  wasm, load lazily on first Scan tap, SELF-HOST the .wasm - no CDN, works offline / strict networks).
- iPhone Home Screen web apps re-prompt for camera on EVERY launch (WebKit bug 327237, Oct 2026, status NEW); a
  target=_blank link inside the app can make getUserMedia fail instantly until force-quit (WebKit 332895, iOS 27.2.1)
  -> open external links (Invima PDF, store page) carefully (same-tab or via location), show a short priming line each
  time on iPhone, and offer "Escribir código" + "Foto del código" (file input capture) as instant alternatives.
- Scanner quality recipe (field-tested write-ups): ask 1920x1080 as ideal (not exact); apply focusMode 'continuous' and
  zoom 2x when getCapabilities() offers them (2x zoom makes people hold the pack 20-30 cm away = in focus); downscale
  frame to ~800 px long side before decoding; decode every 100-150 ms (not every frame); debounce repeats 1-2 s;
  confirm with vibration + sound/flash; torch button when 'torch' capability exists (Android back camera; iOS ~17+);
  stop tracks when leaving the scanner; facingMode 'environment' as ideal (exact throws on laptops); map getUserMedia
  errors (NotAllowedError, NotFoundError, NotReadableError) to friendly es-CO messages; help tips: steady, light,
  avoid glare (tilt shiny packs), whole code visible. ImageCapture.grabFrame available on iOS 26+.

## Round 22 - onboarding / profile setup, pass 2 (new details)
- Fig (closest competitor for profiles, ~35k installs/mo, ~US$80k/mo): starts with "what's been hardest for you?";
  chip picker of 2,900 diets/conditions; tapping a restriction opens a severity sheet: Severe (cross-contact NOT ok) /
  Intolerance / Preference; asks egg white vs yolk; "responsible friction" confirm modal when choosing Severe;
  loading screen "Identifying 303,596 products you can eat" (abundance framing); up to 5 family profiles ("Figs")
  switchable in the scanner sheet; one-tap "I can eat this" feedback when a rating is wrong; allergen disclaimer
  checkbox; camera permission asked with its reason. Their mistakes: notification + tracking prompts on screens 1-2.
- Yuka's alerts cover only gluten, lactose, sulfites, soy, palm oil + vegetarian/vegan/pork-free and IGNORE "may contain
  traces" -> a clear gap we fill: contains vs may-contain stored separately, severity decides if traces trigger.
- Onboarding length (Mobbin, 986 apps, Jul 2026): average 25 screens; Health & Fitness 35.8; Food & Drink 18.8; web flows
  ~21% shorter than iOS. Apple: "fast, fun and optional"; Google: break into steps + show progress. Best rule: count what
  must be collected; every step skippable; permissions only at the moment of use.
- Colombian law (Ley 1581 Art. 6 & 12; SIC concept on health data): health data = sensitive; needs EXPLICIT authorization;
  at the moment of asking we must state (a) purpose and treatment, (b) that answering questions about sensitive data
  (and about minors) is OPTIONAL ("facultativo"), (c) user rights, (d) controller identity + contact. Collect only what
  is necessary for the stated purpose.
- Allergen data model (Newly 2026): product allergen facts are product data; a user's allergy is personal data - say
  plainly on the asking screen that we store it; never call a product "safe" -> wording "No encontramos <X> en los
  ingredientes" + "Revisa siempre el empaque".
=> Our flow (target <= 10 screens incl. login, all skippable): welcome value + hero line -> login -> "¿Para quién
   compras?" (yo / familia) -> allergies chips + severity sheet (Grave: también trazas / Intolerancia / Preferencia) ->
   intolerances -> diet -> conditions (separate explicit consent screen with the 4 legal points, 'opcional' visible) ->
   skin/hair (cosmetics) -> "Listo: X productos para ti" -> demo scan. Feedback button "Esto está mal" on every result.

## Round 23 - competitor complaints, pass 2 (Nov 2026 reviews, Reddit, Trustpilot, tests)
- Yuka Google Play sample (Nov 2026, 120 reviews): most praised = instant, easy-to-understand score (30%); top complaints =
  incomplete database / manual entry (8%), paywall blocks basic use incl. search (7%), score feels wrong (5%: "1.5 g
  saturated fat is a hazard"), missing features: dark mode, translation, honey, supplements, PRICE COMPARISON (6%).
- Recurring criticisms: presence instead of dose (sweetener = boilerplate verdict regardless of amount); "suspected"
  risk treated as strong negative; no portion context; moralising good/bad tone; duplicated products with different
  ratings; flavours of same brand 54 vs 87; stale data after reformulation; error reports put work on paying users;
  cosmetics: concentration/rinse-off/frequency ignored, a brand gamed the score by DISCLOSING LESS ("punishes
  transparency"); experts (Hercberg/Nutri-Score team, CLCV) say the additive 30% is not scientifically validated.
- Market now: Bobby Approved, Olive, Oasis, Scout, Tallow, Exposr, Seed Oil Scout (US, seed-oil/contaminant angle);
  same product scored wildly differently by apps (butter 30 vs 100) -> neutrality + published method is a real
  differentiator, not just a slogan.
=> Changes to our plan: (1) every flag shows DOSE context where known ("contiene sucralosa - dentro del límite diario
   aceptado") and evidence level; (2) never reward hiding info - incomplete ingredient lists get a "datos incompletos"
   confidence badge, not a better score; (3) dedupe products by EAN + merge variants; (4) we fix data ourselves
   (OCR + sources) instead of asking users to type; user reports are one tap; (5) price comparison, dark mode, search,
   supplements and honey are in scope from v1 (directly answer top complaints); (6) free tier must allow scanning +
   safety/allergy info (never paywall allergy danger).

## Round 24 - login, pass 2 (IMPORTANT for directive 'email + automatic Google sign-in')
- iPhone Home Screen web apps run in a WKWebView with storage ISOLATED from Safari. Google refuses OAuth in embedded
  webviews (disallowed_user_agent, policy since 2016); popup flows open real Safari but cannot hand the result back
  (separate storage) -> "Sign in with Google" inside the installed iPhone app fails or gets stuck on about:blank
  (Firebase issue #77, still open-ended in 2026 write-ups). Android (WebAPK/Chrome) shares Chrome's storage -> Google
  sign-in works normally; Google GIS uses FedCM on Chromium (One Tap auto-shown on load, not on a tap).
- iOS 17.2+ copies Safari's COOKIES (not localStorage/IndexedDB) into the web app at "Add to Home Screen" -> a user
  who signs in in Safari first arrives signed in, IF the session is an HttpOnly server cookie. Afterwards the two
  sessions diverge.
- Email magic links open in the default browser, not the installed app -> use one-time CODES (6 digits) typed in the
  app, optionally link+code.
- Passkeys (WebAuthn) work in iOS Home Screen apps (iOS 13+) and are stored in iCloud Keychain, shared with Safari ->
  the most robust re-login on iPhone.
=> Login design: (1) Android + any browser tab: Google button (GIS/FedCM) + email code. (2) iPhone installed app:
   email code first; Google button opens sign-in in Safari via window.open and shows a 6-digit hand-off code to type in
   the app (or detect and say "Toca aquí para continuar"); (3) install prompt on iPhone comes AFTER login in Safari, so
   the cookie is copied; (4) sessions = server-set HttpOnly __Host- cookie, 30 days rolling (Chromium caps 400 days;
   WebKit caps JS cookies at 7 days -> must be server-set); (5) offer passkey creation after first login (optional);
   (6) "sesiones activas" list in settings (each installed copy is its own session). Reuse Alphadog-Styles worker
   (Resend email code + Google OAuth) but add the iOS hand-off path.

## Round 25 - PWA install & offline, pass 2 (new details)
- Chromium no longer needs a service worker to install or to fire beforeinstallprompt (since 108/112; 2026 source has no
  SW check); Chrome Android install => WebAPK (real app entry, shares Chrome storage). Samsung Internet also WebAPK +
  beforeinstallprompt. Firefox Android: shortcut only, no event. iOS/iPadOS: no API at all; since iOS 26 any site added
  to Home Screen opens as web app, manifest optional (keep it for name/icons/start_url; apple-touch-icon preferred).
  Install detection: display-mode media query, navigator.standalone (iOS), ?source=pwa marker in start_url.
- iOS storage: Home Screen web apps get ~60% of disk per origin (no 50 MB cap - folklore) and are EXEMPT from Safari's
  7-day script-storage wipe (own use counter); Safari-tab users can lose everything after 7 days without visits ->
  installation matters for offline history; call navigator.storage.persist(); never keep the only copy of user data on
  the device (profile lives on server).
- iOS lacks Background Sync / Periodic Sync / Background Fetch, manifest shortcuts, share target; Badging + Web Push only
  when installed. Android Chrome has them all.
=> Offline plan: app shell + fonts/icons precached (cache-first, hashed files); navigations network-first with cached
   shell fallback; product API (/api/p/{ean}) stale-while-revalidate into IndexedDB for the last ~300 scanned/saved
   products + user's profile rules (so allergy checks work offline for known products); thumbnails cache-first with
   LRU limit (~50 MB); unknown barcode offline -> "Sin conexión: lo guardamos y te avisamos" queue (Background Sync on
   Android, retry on next open on iOS); auth/POST network-only. Manifest shortcuts ("Escanear", "Mis listas") for
   Android. Install prompt: Android after 2nd successful scan via beforeinstallprompt; iPhone: 3-step Share sheet hint
   after login (so the session cookie is copied).

## Round 26 - accessibility, pass 2 (WCAG 2.2 AA on phones)
- Standard: WCAG 2.2 AA applies to mobile web/PWA the same as desktop. Colombia: NTC 5854 is now marked "no vigente" (SIC, May 2026);
  the live reference is Res. MinTIC 1519/2020 Annex 1 (WCAG 2.1 AA, binding on public entities only) -> we target WCAG 2.2 AA anyway.
- Touch targets: AA floor 24x24 CSS px; build to 48 px (Android 48dp / Apple 44pt) with 8 px gaps, especially menu icons, chips,
  "ver más" links (2.5.8). Actions fire on finger-up, never touch-down (2.5.2).
- No swipe-only actions: swipe-to-delete history, carousel of alternatives, drag sliders (price range bar) all need tap buttons (2.5.1/2.5.7).
- Reflow at 320 CSS px with no sideways scroll (1.4.10) and text to 200% (1.4.4) -> joins round 13 text-size plan; 1.4.12 spacing.
- Sticky header / bottom scan button must never fully cover a focused field (2.4.11) -> scroll-padding equal to bar heights.
- Score never by colour alone (1.4.1): letter/number + word ("Bueno"/"Malo") + shape icon (check / triangle / octagon) besides
  the colour; flags in lists use icon + text. Our Esmeralda/red/amber palette checked with a colour-blind simulator before ship.
- Screen readers (VoiceOver / TalkBack): scanner screen announces "Cámara lista, apunta al código de barras"; on detect: short
  vibration + optional beep + aria-live polite "Producto encontrado: <nombre>, puntaje <n>, <palabra>". Manual barcode entry
  field always one tap away (also covers low vision & bad lighting). Every icon button has an accessible name with the action
  ("Abrir menú", "Ver alternativas"), not the icon name. Announce result order: puntaje -> tus alertas -> precio.
- Login code: 6-digit field allows paste & OS autofill (one-time-code), no puzzles (3.3.8).
- Both orientations supported (1.3.4); camera view adapts in landscape.
- Test protocol: real phones, VoiceOver + TalkBack swipe-through, largest system text, rotation, 24/48 px measurement.
=> New vs pass 1: NTC 5854 obsolete, concrete scanner screen-reader flow, colour-independent score design, gesture alternatives. Not clean.

## Round 27 - alternatives, pass 2 (food-swap trials 2019-2026)
- Swaps work: systematic review (Nutrition Reviews, Oct 2026) - all but 1 grocery swap study changed behaviour; healthier basket,
  less sat fat, sodium, sugary-drink calories. Acceptance ranges 13% (simple calorie swaps) to 23% (UPF swap, low income Italy)
  to ~49-56% (sugary drinks for kids; personalised just-in-time nudges).
- Similarity matters: similar alternatives accepted ~2x more than dissimilar (OR 2.2); in a mixed list users picked the similar
  one 65% of the time -> show 2 close matches (same leaf subcategory) + 1 "más saludable aún" from a nearby subcategory
  (30% of accepted salt swaps came from a different subcategory and gave double the benefit).
- Say WHY, personally: a detailed, personalised justification ("40% menos sodio que el tuyo - cuida tu presión") beats a plain
  "es más saludable" and beats no reason; "healthier" framing beat "cheaper" (59.5% vs 52.7%). -> reason line names the user's
  priority nutrient with the exact difference; price shown as a fact, not the headline.
- Don't fix one nutrient by worsening another (SwapSHOP complaint) -> alternative must be better overall AND not worse on any
  of the user's hard filters/priority nutrients.
- Availability: swaps not in the user's store frustrate people; own-brand (D1, Ara, Éxito Ekono) products must be in the pool
  -> rank by "lo consigues en <store near / user's usual stores>".
- Swaps help most those with low label knowledge; health-literate users mostly don't need them -> never nag: show the block only
  when the product is not "Bueno" or conflicts with a filter.
- Older users accept more swaps (age positively linked) -> big-text mode keeps the alternatives block visible, not collapsed.
=> Changes: 2 similar + 1 stretch, personalised reason line with numbers, no-worse-on-any-priority rule, store availability first, health framing.

## Round 28 - device text size, pass 2
- Support status (caniuse / Chrome release notes): <meta name="text-scale" content="scale"> shipped in Chrome 146 (Mar 2026),
  Chrome Android, Edge, Opera, Android Browser; NOT Safari/iOS (27.x) nor Firefox. env(preferred-text-scale): Chrome 138+,
  Samsung Internet 30+, not Safari. -> Android users (~85% of Colombia) get OS text scale automatically with the meta tag;
  iPhone needs the -apple-system-body path (font: -apple-system-body on :root, then rem everywhere).
- Chrome guidance: do NOT combine meta text-scale with calc(1rem*env(preferred-text-scale)) -> double scaling. Leave root
  font-size alone; use env() only for non-text tweaks (e.g. hide secondary chips when scale >= 1.6).
- With the meta tag, fixed px font sizes stay unscaled -> lint rule: zero px font sizes in our CSS; rem/em only; min-height not height.
- Text autosizing is being deprecated in Chrome (crbug 391990606) -> the meta opt-in is the only future-proof route.
- Scale range to test: 200% to 300%+ on mobile (MDN warning), not just 85-200% -> test matrix extended to 300%.
- Usage: ~37% of Android and ~34% of iOS users change system font size (CSSWG explainer) -> big-text layout is a primary path,
  not an edge case (fits the in-laws example).
- Graceful fallback: unsupported browsers show 16px base + pinch-zoom stays enabled (never user-scalable=no).
=> Changes: platform split (meta tag Android / -apple-system-body iOS), no-px lint, test to 300%, never disable zoom.

## Round 29 - visual theme, pass 2
- Default light: shipped iOS apps (26k screens, Aug 2026) - only 9% of Food & drink and 25% of Health & fitness apps are dark;
  dark tracks content type (music 69%). -> Light default (cream #F7F3E8 + Esmeralda), follow the system's dark setting
  automatically (only ~16% of sites do) + manual override in Ajustes (web.dev pattern).
- Dark palette: near-black grey, not pure #000 (overlays and scroll edges unreadable); accents desaturated & lighter in dark
  (Esmeralda -> ~#3FBF8F for text on dark). Implement with CSS color-scheme + light-dark() tokens; JS listeners must react to
  prefers-color-scheme change events; theme-color meta per scheme (light & dark media) so the status bar matches.
- Material 3 Expressive (Google, 46 studies / 18k people): expressive hierarchy - bigger/heavier emphasized type, containers for
  key content, contrast between surface tones - users found key elements up to 4x faster, preferred across ages. -> Result
  screen: the score is the "hero moment" (large emphasized type in a container), flags grouped in cards.
- iOS 26 Liquid Glass: translucent material only for floating controls/navigation, never the content layer; respect
  "reduce transparency"/"increase contrast". -> Our bottom bar may use a light blur (backdrop-filter) with an opaque fallback
  under prefers-reduced-transparency / prefers-contrast: more; content cards stay solid.
- Web typography 2026: Inter is the most-loaded webfont (21.5%); median body 16 px, larger more common than smaller; one accent
  colour is the most common strategy (48%). -> Inter variable (self-hosted, latin + latin-ext subset for es/pt/fr accents),
  16 px = 1rem body base, single accent (Esmeralda) + semantic red/amber/green for flags only.
=> Changes: light default + system dark + override, near-black dark, light-dark() tokens, per-scheme theme-color, hero score container,
   opaque fallbacks for reduced transparency, Inter variable self-hosted.

## Round 30 - copy / UX writing in es-CO, pass 2
- Address form: Medellín study - Colombians prefer TUTEO from local brands (Bancolombia 63% tú, Juan Valdez 58%, Satena 69%,
  McDonald's 69%); usted expected from foreign/formal brands. -> AlphaDog - Salud uses TÚ everywhere, never mixes usted.
  Medellín locals also accept voseo, but tú is the safe nationwide choice.
- inDrive localisation study (2025): Latin Americans prefer informal-but-respectful; some users in COLOMBIA and Peru flagged
  excessive informality as unprofessional -> our "cool/informal" voice stays respectful: no slang overload, max one "parce"-style
  wink per screen, none in health warnings/errors/consent.
- Nutrition messaging review (Nutr Res Rev 2026): short, plain, gist not detail, ~3 points per message, empathetic & empowering
  (not prescriptive/authoritative), positive emotion; "emotional flow" (concern -> hope) persuades. -> Result: max 3 reasons
  per side; each bad flag paired with a hopeful next step ("Mira estas 3 opciones con menos azúcar").
- Plain language (Health Literacy Online): sentences <= 20 words, paragraphs <= 3 lines, active voice, context first
  ("Si tienes hipertensión, ..."), define a term inline the first time ("sodio (sal)"), need-to-know first, rest behind "Ver más".
- Inclusive Spanish without symbols: no "usuari@s"/"bienvenido/a"; use second person ("Configura tu perfil"), periphrasis
  ("quien use la app"), neutral words ("Te damos la bienvenida").
- Errors: say what happened + how to fix + keep the user's input; no "¡Ups!", no blame, no codes; Apple: avoid vague "we" in errors
  ("No pudimos cargar..." -> "No se pudo cargar el producto. Revisa tu conexión e inténtalo otra vez.").
- Buttons = verb + object ("Escanear producto", "Guardar perfil"); empty states give a first step ("Aún no has escaneado nada.
  Escanea tu primer producto"). Leave 30% extra room for pt/fr/es string length.
=> Voice rules written: tú-only, informal-respectful, 3-point messages, emotional flow, plain-language limits, inclusive forms, error recipe.

## Round 31 - store / price display, pass 2 (Colombian shopping reality 2025-2026)
- Where Colombians buy (Flipp, Dec 2026): hard discount D1/Ara 79% regular use, tiendas de barrio 68%, super/hiper 64%,
  plazas de mercado 39%, mayoristas (Makro/PriceSmart) 36%, droguerías 38%, delivery apps 12%. 68% changed stores in 2 years,
  36% of those moved to hard discount. 82% compare or are open to new stores; 98% try to save; "good value" (price+quality) beats
  lowest price (49%); 76% changed a purchase because of a promotion; 78% switch to a cheaper brand at least sometimes; 81% use a
  digital tool to plan; 59% check flyers; 51% compare prices.
- Market (NielsenIQ / ANDI 2025-26): tiendas de barrio still 37% of mass consumption, 92% of people visit them; hard discount
  23% (unique in LatAm, 4% elsewhere); D1 is #1 retailer (COP 21.6 tn, ~2,580-2,860 stores), Ara fastest growing (+18.4%);
  private labels 15% of basket (Ara 40%, Ísimo ~50%, Olímpica 20%), 25-53% cheaper by volume. Cencosud buying Makro (2026).
- -> Price block order: D1 / Ara / Olímpica / Éxito / Jumbo first; "Marca propia similar" chip linking to the store-brand twin
  (huge in Colombia, ties into alternatives); barrio stores have no online prices -> show "También en tiendas de barrio" for
  mass brands instead of a fake price; promotions labelled with end date when known.
- Unit price (PUM, SIC): legally COP per kg / litre / metre; required in Colombia for products sold by measure; exempt for many
  cosmetics, perfumery and pasabocas. -> show "$ X/kg" or "$ X/L" in the price block (same unit as shelf labels people know);
  skip PUM for exempt categories unless sizes differ among alternatives.
- Comparator UX norms (Pillelo guide, Oct 2026): compare the same product (brand+variant+size), by kg/L when sizes differ, only
  the stores people really use, recent dated prices (distrust undated or weeks-old), sort by price never by payment, alert when
  it drops. Real example: same 1 kg rice $4,800 Olímpica vs $6,870 Éxito (30% spread, same day) -> our "ahorras $2.070" line.
=> Changes: store order by real usage, store-brand twin chip, barrio fallback text, PUM in COP/kg-L, dated prices, never paid ranking, savings line.

## Round 32 - learn-more pages, pass 2
- Hazard vs risk is the #1 credibility gap (ACS Green Chemistry, May 2026): Yuka/EWG/Think Dirty score hazard, not dose/route;
  apps disagree wildly and never say so. -> every ingredient page states BOTH: "Qué es / para qué se usa" + "Riesgo real a la
  dosis usual" (route: comer vs piel vs inhalar; leave-on vs rinse-off), and a line when evidence is about occupational/animal
  high doses.
- EWG two-part rating: hazard + DATA AVAILABILITY (none/limited/fair/good/robust; half from curated data, half from PubMed study
  counts). -> our ingredient KB gets an "evidencia" field (Sólida / Moderada / Limitada / Sin datos) shown next to every concern,
  computed from source tier (EFSA/JECFA/SCCS opinion > review > single study) + PubMed count; low data is never shown as "seguro".
- Yuka evidence ladder: authority reports (EFSA, ANSES, IARC, JECFA, FDA, OEHHA) first, then meta-analyses > cohorts >
  case-control > animal > expert opinion; Klimisch quality for lab studies; cumulative exposure note (small amounts in many
  products). -> same ladder; cite the top source per claim with year + link; "exposición acumulada" note for additives in many
  everyday foods (e.g. nitrites, phosphates).
- Three-tier progressive disclosure (Food Additive Lens, RSC 2026): tier 1 one-sentence purpose in plain words; tier 2 expandable
  technical effect, other names (E-number, INCI, Spanish/English synonyms), regulatory status (INVIMA/EU/US); tier 3 links to the
  legal/scientific documents. -> our page structure exactly; also "En cuáles productos aparece" list from our DB.
- Open Food Facts "product attributes": each requirement returns a % match + a human sentence ("Este producto tiene Nutri-Score E,
  se recomienda reducir..."); traces count as 20% match for allergens. -> "Tu compatibilidad" page: one line per user filter
  with match level + plain reason; traces of a severe allergen = incompatible (stricter than OFF).
- Compare-to-category on nutrition page (OFF): "vs. similares" bar per nutrient + adjustable portion.
=> Changes: hazard vs real-dose wording, evidence badge, citation per claim, cumulative-exposure note, 3-tier pages, per-filter match lines.

## Round 33 - navigation / freemium, pass 2 (benchmarks 2025-2026)
- Yuka (2025 revenue USD 11.9 M, almost all Premium; ~1 M installs/month): soft paywall, scanning free and unlimited, no ads;
  Premium = search without scanning, offline mode, diet/preference ALERTS, unlimited history; "pay what you want" slider
  $10/$15/$20 per year framed as supporting independence; paywall shown in context (when the user tries search/preferences),
  after the first scan; email sign-up before the first scan; tab bar redesigned to 3: Inicio / Escanear (centre) / Biblioteca.
  A 2025 case study shows a variant capping free at 7 scans/day + 1 list.
- RevenueCat SOSA 2026: hard paywall 10.7% download-to-paid by day 35 vs freemium 2.1% (5x), similar year-1 retention (27% vs 28%);
  freemium wins when free users drive word of mouth / brand scale. Health & Fitness median 2.9% download-to-paid (top quartile
  6.2%), median year-1 revenue per payer $35.64; annual plans ~55-61% of revenue; >80% of trial starts on day 0; 54% of trials
  5-9 days; conversion much lower outside North America (down to 0.7%).
- Adapty 2026: onboarding paywall with trial converts best (1.78% install-to-paid); soft paywalls convert ~50% better view-to-pay,
  hard ones ~21% higher LTV -> test on revenue per install, not copy.
- Owner directive (future): free profile ~3-4 scans, paid unlimited = close to a hard paywall. Options to present to owner with
  numbers when we reach pricing: (A) 3-4 free scans then paywall with 7-day trial (hard-ish, highest conversion per RevenueCat);
  (B) unlimited free scans, paid = personal alerts/conditions/family/offline/history (Yuka model, best word of mouth);
  (C) hybrid: N free scans per day + paid personal features. Colombian pricing needs COP local tiers (annual-first). Decision is his.
- Navigation: 3-4 tabs max with a raised central Escanear; Historial and Listas under "Mis productos"; menu (top-right) for settings,
  as owner asked. Paywall never blocks a safety warning (allergy/alert) - health-safety info is always free.
=> Changes: contextual paywall placement, safety-info-always-free rule, 3 freemium options with benchmarks for owner, annual-first COP pricing.

## Round 34 - brand / icon / install name, pass 2
- iOS 26: every site added to the Home Screen opens as a web app by default (user can turn "Open as Web App" off); Safari reads
  name, short_name, start_url, scope, display, id, theme_color; apple-touch-icon TAKES PRECEDENCE over manifest icons and is never
  masked by "maskable" -> must be opaque, square, full-bleed, no rounded corners/transparency (ours: 180x180 RGB opaque - OK).
  Default Add-to-Home-Screen name = apple-mobile-web-app-title meta, else <title> -> set it to "AlphaDog" (short) so the label
  isn't truncated; full "AlphaDog - Salud" in <title>/name.
- iOS 26 lets users show icons dark / clear / tinted; the system auto-generates variants web apps can't supply -> our icon must
  stay recognisable when tinted (single strong silhouette - the angel-dog shape works; avoid thin detail).
- iOS never refreshes a Home Screen icon after it's added -> icon URLs must be immutable with a content hash in the file name;
  pick the final icon before launch.
- Android/Chrome: installability needs name/short_name, start_url, display standalone, an "any" icon >= 144 px (192 + 512);
  maskable icons: logo inside central 80% circle (ours at 62% - OK); ship separate files for any vs maskable (don't combine
  "any maskable"). Monochrome purpose is NOT used for Android themed icons today (WebAPK) - only notification badges, which are
  alpha-only -> created brand/badge-monochrome-96.png (white silhouette on transparent) for push badges.
- Safari 26 accepts SVG icons/favicons; keep PNGs for older iOS. Chromium treats a later name change of an installed app as
  security-sensitive (asks the user) -> lock "AlphaDog - Salud" before launch.
- Trademark: quick web search found no "AlphaDog" health/food app; a formal SIC (Colombia) and USPTO class 9/42/44 search is
  still needed before launch -> pending for owner (not doable reliably from here).
=> Changes: apple-mobile-web-app-title "AlphaDog", hashed icon file names, separate any/maskable, badge icon added, trademark check pending.

## Round 35 - recipes (future), pass 2
- Commercial recipe APIs (vendor pages read Nov-Dec 2026): no free recipe API is clearly licensed for commercial use.
  Spoonacular: free 50 points/day + backlink; Cook $29/mo; may store only recipe id/title/image URL (rest cached <= 1 h, needs
  written permission); forbids same-experience services. Edamam Recipe Search: no permanent free plan, Basic $9/mo (10k calls),
  attribution badge mandatory, web recipes have no instructions (link out), caching mostly not allowed; free version is
  personal/non-profit only. -> paid APIs conflict with owner's no-extra-cost rule and with offline/caching needs; not chosen.
- Free + commercial-OK data without recipes: USDA FoodData Central (CC0) and Open Food Facts (ODbL) -> use FDC for recipe nutrient
  computation (public domain composition per ingredient), our own Colombian composition table where available.
- ICBF publishes free PDF regional "Recetarios Étnicos" (Cesar, La Guajira, Huila, San Andrés, Chocó, Antioquia, Amazonas, Tolima)
  built with indigenous, raizal and afro communities; no reuse licence stated on the page -> treat as copyrighted government
  publication: can link to them, cite them, write our OWN adapted recipes inspired by traditional dishes (recipes' ideas aren't
  protected, the text/photos are), or ask ICBF for written permission to reproduce. Licence check still pending -> email ICBF later.
- Plan: own curated recipe set (written by us / nutritionist-reviewed), each tagged by diet/allergy/condition rules from the scoring
  engine, nutrients computed from USDA FDC + Colombian table, Colombian staples first (arepas, sancocho, ajiaco, frijoles, patacón
  al horno), photos our own or CC0. AI may draft, but a human checks every recipe for allergens and doses before publishing.
=> Recipes stay future scope; source decision = own recipes + FDC nutrients; no paid recipe API.

## Round 36 - barcode scanning, pass 3
- iOS Home Screen camera: re-prompts on EVERY launch (WebKit 327237, Oct 2026, still NEW) AND on hash-only/pushState navigation
  while capturing (WebKit 215884, 2020-2026, regressed again in iOS 26.3.1 per reporters). Stream open while the screen is locked
  also re-prompts on resume; stopping tracks before suspend avoids it.
  -> Scanner rules: scanner lives on its own document/state with NO route/hash/pushState change while the camera is open; result
  shown as an overlay sheet on the same page (not a navigation) while scanning continues; stop all tracks on visibilitychange
  'hidden' / pagehide; on iOS standalone show one short pre-prompt "Tu iPhone pedirá permiso de cámara cada vez que abras la app;
  es una limitación de Apple" + manual EAN entry; never advise allowing camera for all websites (security).
- Decoder: native BarcodeDetector = Chrome/Edge Android + ChromeOS/macOS only (not Windows/Linux desktop Chrome, not Firefox, Safari
  only behind a flag). Best wrapper: `barcode-detector` (Sec-ant) ponyfill implementing the standard API on zxing-wasm (3.1.8, Dec
  2026, MIT, ~6 M weekly downloads) -> one code path: use native when getSupportedFormats() has ean_13, else the ponyfill loaded
  lazily; self-host the .wasm (no CDN) and pin version.
- UX: request camera only when the user taps "Escanear" (not on load); stop camera when leaving the scanner (battery).
=> New: no-navigation scanner rule, stop-on-hidden, iOS pre-prompt copy, barcode-detector ponyfill choice. Not clean.

## Round 37 - onboarding, pass 3
- Length: median onboarding across 416 apps = 3 screens; health apps run long (Noom 93-113 screens, 29 questions, no sign-up
  until the end; Cal AI ~45 frames). Long works ONLY when every question visibly changes the output: Noom explains WHY on the
  same screen, shows progress ("sección 5 de 7"), gives reassurance right after sensitive answers, adapts follow-ups (diabetes
  -> type); Cal AI shows an editable personalised plan BEFORE the sign-in ("guarda tu progreso"). Rule (ScreensDesign 2026):
  drop any question whose answer changes nothing the user sees.
- -> Our flow: (1) value preview: scan or try a demo product immediately (guest), (2) 3-6 skippable screens: allergies (with
  severity), diets, intolerances, conditions (separate consent), each with a one-line "para qué" + progress bar, (3) show "Así se
  ve este producto PARA TI" - the same product re-scored with their filters (visible payoff), (4) then "Guarda tu perfil" =
  email code / Google. Supportive micro-copy after sensitive answers ("Gracias por contarnos, lo usamos solo para..."). Diabetes ->
  one follow-up (tipo 1/2/prediabetes), CKD -> optional stage, allergy -> severity.
- Law (SIC FAQ on Ley 1581): NO activity may be conditioned on the user giving sensitive data; must state the data is sensitive,
  that answering is optional, the purpose, rights and channels; consent must be explicit and retrievable (stored with timestamp
  and text version). -> app fully usable with zero health answers; conditions screen states "Es opcional"; we store consent
  records (version, timestamp, scope) and a "Retirar consentimiento" in Ajustes that deletes condition data.
- Conflict resolved with login research (round 24): guest first scan allowed in the browser; sign-in requested before iOS install
  only when the user wants to keep the profile (prompt explains the iOS cookie copy).
=> Changes: payoff screen before sign-in, guest first scan, follow-up questions, consent records + withdrawal. Not clean.

(continued in UI_RESEARCH_V2.md - the two files are one document)
