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
