# AlphaDog – Salud · BUILD SPEC (draft 1, 2026-12-20)

Status: **DRAFT**. Assembled from the research done so far, without any new research. Do not start the build until
research is complete (directive 22/27: 3 consecutive clean passes per topic) and the owner has decided the items in §9.

Source tags used below:
- `Dir n` = docs/DIRECTIVES.md item n (binding).
- `UI Rn` = docs/UI_RESEARCH.md round n. `UI V2 Rn` = UI_RESEARCH_V2.md round n. `W1-W5` / `U1-U5` = parallel rounds in V2/V3.
- `SC Rn` = docs/SCORING_RESEARCH.md round n. `SC V2 R23-25 / S4A-C` = SCORING_RESEARCH_V2.md.
- `PROF` = docs/PROFILES.md. `FLAGS` = ext/flags.py (flags-v2.1-2026-12-20). `BRAND` = brand/BRAND.md.

---------------------------------------------------------------------------------------------------------------------

## 1. Product scope and non-goals

### 1.1 What it is
A Colombian food, personal-care and cleaning **scanner and explainer**. The user scans a barcode and gets three things:
- a neutral general **score** with ONE verdict word;
- **their own fit**: allergies, intolerances, diets, health conditions (optional, with consent);
- the **main good and bad points**, **prices** (cheapest store, range, average), **where to find it**, and **better
  alternatives**.

Plus learn-more pages, alerts, settings and family profiles.
[Dir 9-21, 24]

- **Name:** es-CO "AlphaDog - Salud". en "AlphaDog Health", pt "AlphaDog Saúde", fr "AlphaDog Santé".
- **Install label:** short_name "AlphaDog". [Dir 30, BRAND, UI R14/R34]
- **Colour:** Esmeralda #107A57 (icon gradient to #09523A); cream ink #F7F3E8 (4.8:1 on Esmeralda). [Dir 30, BRAND]
- **Login hero line:** "Lo que la etiqueta no te dice, te lo decimos nosotros." [Dir 30]
- **Delivery:** PWA first (installable web app); native Android later. [Dir 10]
- **Languages:** auto-detected; es-CO first, then en, pt, fr. [Dir 15]
- **Neutrality:** 100% neutral. No brand variable in any rule, no paid placement, no sponsored alternatives.
  Trust line on screen: "Sin publicidad pagada. Ninguna marca paga por aparecer." [Dir 19, SC Principles 1, UI V2 R44, W4]

### 1.2 Differentiators (keep visible in the product)
1. **Personal flags come first** after the verdict. Allergy danger is never paywalled. [UI R1, R33]
2. **Colombian octagon seals** are computed even when the label lacks them. Shown in the official black-and-white look,
   never recoloured. [UI R6, R10, W4]
3. **Prices:** cheapest store, range, average, unit price (PUM), all dated. [UI R9, R16, R31, R48, W3, W4]
4. **Published method** ("¿Cómo calculamos?"). Every point traces to a rule and a source; every result shows a breakdown
   of what costs points. [SC Principles, W1, U4]
5. **Dose and evidence context** on every ingredient concern, not just "presence = danger". [UI R23, R32, R49, SC R7]
6. **Data the competitors skip:** supplements, baby food, pet food, honey, cosmetics per subcategory, cleaning products.
   [UI R23, SC R8, R15, R22]

### 1.3 Non-goals (v1)
- **No medical advice.**
  - Small-print disclaimer everywhere it matters. [Dir 18]
  - Every condition message ends with "Consulta a tu médico o nutricionista". [SC R4]
- **No user-typed product data as the main path.** We fix data ourselves through OCR and sources; user reports take one
  tap. [UI R23]
- **No gamification:** no streaks, no celebration screens. [UI R1]
- **No ads, no paid ranking.** [UI R12, R33]
- **No SMS login** (cost). [W2]
- **Recipes:** future feature, designed but not built in v1. [Dir 21, UI R20/R35/R52, W5, U5]
- **User reviews:** not in v1. If added later, keep them visibly separate from our score (Yuka Dec 2026 pattern). [U1]
- **No Gemini for reading label images.** Gemini may give second opinions in calibration. [Dir 25, owner rule]
- **Never** show the official Nutri-Score logo without Santé publique France's exceptional-use permission. [U4]

---------------------------------------------------------------------------------------------------------------------

## 2. Architecture

### 2.1 Budget constraints (hard)
- Cloudflare: $5/month plan.
- GitHub: $4/month plan.
- DigitalOcean Postgres: owner's DB, schema `cpdb`, kept under ~5 GB.
- R2 free tier: 10 GB stored, 1 M writes, 10 M reads per month.
- No other paid services without the owner's OK.
[Dir 4, 5; ARCHITECTURE]

### 2.2 Components
```
Phone (PWA: HTML/CSS/JS, service worker, IndexedDB)
   |  HTTPS, same origin
Cloudflare Worker  "cpdb-app"   (Workers Paid $5: 10 M req, 30 M CPU-ms/month included)          [U2]
   |-- /api/p/{ean}        product + flags + seals + prices  (KV hot cache; optional D1 edge copy)
   |-- /api/search         name/brand search
   |-- /api/alt/{ean}      alternatives for the current profile
   |-- /api/auth/*         email code, Google OAuth (redirect + GIS/FedCM), WebAuthn passkeys
   |-- /api/me/*           profile, consent records, lists, history, alerts, family profiles
   |-- /api/push/*         VAPID web push subscribe / unsubscribe
   |-- Hyperdrive --> DigitalOcean Postgres (schema cpdb)  -- source of truth
Cloudflare R2: 160/320 px WebP thumbnails (4th image fallback)                                    [UI R8, Dir 4]
GitHub Actions (public repo, unlimited minutes): crawlers, OCR, flags_job, seals, prices, alerts, thumbnails,
   calibration suite, screenshot/a11y tests                                                       [ARCHITECTURE]
```
- Postgres is the master. D1 (5 GB, 25 bn reads, 50 M writes/month on the $5 plan) and KV (10 M reads, 1 M writes, 1 GB)
  serve only as an edge cache. The ~166k products plus flags fit comfortably. [U2]
- Every external link inside the app opens same-tab or via the system share sheet, **never target=_blank** (iOS camera
  bug WebKit 332895). [UI V2 R53]

### 2.3 Auth (latest research)
- **Primary path: email one-time CODE (6 digits).**
  - No magic link only: links open the browser, not the installed app.
  - The field accepts paste and uses `autocomplete="one-time-code"`.
  - Sent via Resend (free 3k/month; needs a sending domain).
  [UI R24, V2 R38, R56]
- **Passkeys (WebAuthn): our own implementation on the Worker (SimpleWebAuthn).**
  - After the first sign-in, offer "Crea tu llave de acceso (huella/cara)" via conditional create.
  - Once a passkey exists, the sign-in screen opens straight into passkey autofill
    (`autocomplete="username webauthn"`, conditional mediation). Email code moves under "Usar otro método".
  - Use the Signal API to clean up stale passkeys.
  - Firebase Auth has no production passkeys and Supabase passkeys are beta, so **not** Firebase. Supabase is optional
    for email auth only.
  [UI V2 R38, R56, W2, U2]
- **Google sign-in:**
  - **Android/Chromium:** Google Identity Services with FedCM (`use_fedcm_for_prompt/button = true`). One Tap on page
    load, not in iframes.
  - **iOS:** redirect flow in a Safari tab BEFORE install. Inside the installed iOS app Google OAuth fails (WKWebView),
    so: email code + passkey, or a Safari hand-off showing a 6-digit code.
  - Reuse the Alphadog-Styles worker pattern (Google OAuth endpoints, state table with 10-min expiry).
  [UI R7, R24, V2 R38, R56]
- **Sessions:**
  - Server-set HttpOnly `__Host-` cookie, 30-day rolling.
  - "Sesiones activas" list in settings.
  - On iOS, install after login so the cookie is copied into the home-screen app (iOS 17.2+ copies cookies only).
  [UI R24]
- **Guest mode:** scanning works without any account. The account is offered only to save the profile or history across
  devices. [UI R9, R37, V2 R44]

### 2.4 PWA, offline, images
- **Manifest:**
  - name per language; short_name "AlphaDog"; id, scope, start_url `/?source=pwa`; display standalone.
  - theme/background colours; screenshots and description.
  - Separate `any` and `maskable` icons (192/512).
  - apple-touch-icon 180: opaque and full-bleed.
  - `apple-mobile-web-app-title` = "AlphaDog".
  - Icon URLs content-hashed (iOS never refreshes icons).
  - Monochrome badge icon (brand/badge-monochrome-96.png).
  - Lock the name before launch: Chromium treats a later rename as security-sensitive.
  [UI R8, R14, R25, R34; BRAND]
- **Install prompt:**
  - Android: deferred `beforeinstallprompt` with our "Instalar AlphaDog" button after the 2nd successful scan.
  - iOS: a one-time 3-step Share → "Agregar a inicio" hint in a Safari tab only, after login.
  - Desktop: `<install>` element / navigator.install (Chrome/Edge 158, desktop only).
  [UI R25, V2 R40]
- **Service worker (Workbox 7.4.x):**
  - App shell precached cache-first (hashed files).
  - Navigations network-first with shell fallback.
  - `/api/p/{ean}` stale-while-revalidate into IndexedDB: last ~300 products, or ~100 if `navigator.deviceMemory` ≤ 4.
    The user's profile rules are also cached, so allergy checks work offline for known products.
  - Thumbnails cache-first with an LRU cap of ~50 MB.
  - Auth/POST network-only.
  - Unknown barcode offline → "Sin conexión: lo guardamos y te avisamos" queue (Background Sync on Android; retry on next
    open on iOS).
  [UI R8, R25, V2 R39]
- **Storage:**
  - Call `navigator.storage.persist()` after sign-in.
  - Handle QuotaExceededError.
  - Wrap IndexedDB opens and writes with a timeout and one retry (iOS 26 IDB hang after a push subscription, WebKit 315804).
  - Never keep the only copy of user data on the device; the profile lives on the server once signed in.
  [UI V2 R40, U2]
- **State restore:** keep the last result in IndexedDB and reopen the same screen after the OS kills the app (Android
  low-memory killer). [UI V2 R39]
- **Images:**
  - 3 link fallbacks from different sources, then the R2 thumbnail.
  - 160/320 px WebP thumbs with srcset for DPR 3.
  - Fixed aspect boxes (no layout shift), lazy-load.
  - Neutral category placeholder icon.
  - Dim white photos slightly in dark mode.
  - JPEG XL later, only once Android Chrome support is confirmed.
  [Dir 4/16, UI R8, R10, W2]
- **i18n:**
  - Pick from navigator.languages: es-CO > es > pt-BR/pt > en > fr; default es-CO. Manual override in Settings.
  - Per-language JSON strings with 30% extra room for length.
  - Prices: `Intl.NumberFormat('es-CO',{style:'currency',currency:'COP',maximumFractionDigits:0})` → "$ 5.400".
  - Always pass timeZone "America/Bogota".
  - Ingredient text stays as printed.
  [UI R8, R30, W2]
- **Low-end phones:**
  - Small JS; zxing-wasm lazy-loaded only on demand.
  - On `deviceMemory` ≤ 4: smaller thumbs, fewer animations.
  - 92% of phones sold cost under US$250.
  [UI R2, V2 R39]

### 2.5 Barcode scanning
- **Decoder:**
  - Native `BarcodeDetector` only when `getSupportedFormats()` includes `ean_13` (Chrome/Samsung Internet on Android).
  - Otherwise the `barcode-detector` ponyfill (zxing-wasm ≥ 3.1.8, MIT), self-hosted .wasm, pinned, loaded lazily on the
    first Scan tap.
  - Never feature-detect by the constructor alone.
  [UI R3, R21, R36, V2 R53]
- **Formats:**
  - EAN-13 / UPC-A (main), EAN-8.
  - QR and DataMatrix: parse the GTIN from a GS1 Digital Link (`/01/<gtin14>`) or element string (AI 01) and normalise
    GTIN-14 to 13 digits. **Never open the Digital Link URL.**
  - A QR without a GTIN → "Escanea el código de barras, no el QR".
  - Validate the check digit.
  [UI R3, U2]
- **Stream:**
  - Rear camera (`facingMode` ideal 'environment'), ideal 1920x1080.
  - `focusMode` continuous and zoom 2x when available.
  - Downscale frames to ~800 px; decode every 100-150 ms.
  - Debounce repeats for 1-2 s.
  - Torch button only when `getCapabilities().torch` (Android and iOS ≥ 17.5).
  [UI R3, R21, U2]
- **Success cue:** vibration + optional beep + aria-live "Producto encontrado: <nombre>, puntaje <n>, <palabra>".
  [UI R26, U2]
- **iOS rules:**
  - The scanner lives on one document state: **no route, hash or pushState change while the camera is open**. The result
    shows as an overlay sheet on the same page.
  - Stop all tracks on `visibilitychange: hidden` / `pagehide` and when the sheet closes (`track.stop()`).
  - In standalone mode show a short pre-prompt every launch: "Tu iPhone pedirá permiso de cámara cada vez que abras la
    app; es una limitación de Apple".
  - If `getUserMedia` rejects in under 100 ms with NotAllowedError, show "Cierra la app y vuelve a abrirla" + manual entry.
  - If no frame arrives within 2 s (videoWidth 0 or muted track): restart once, then fall back to "Tomar foto del código"
    (file input `capture=environment`, decode the still).
  [UI R21, R36, V2 R53, W2]
- **Always one tap away:** "Escribir código" (manual digits) and "Foto del código". Error names (NotAllowed, NotFound,
  NotReadable) map to friendly es-CO text. Help tips: steady, light, tilt shiny packs, whole code visible.
  [UI R21, R26, U2]
- **Dev note:** Safari 26.4 lists cameras only on HTTPS, so phone tests need an HTTPS tunnel. [W2]

---------------------------------------------------------------------------------------------------------------------

## 3. Screens

### 3.0 Global UI rules

#### Layout and devices
- Fluid layout 320-480 px wide; 2 columns at ≥ 600 px (foldables, tablets).
- Breakpoints in **em or container queries, never px**.
- Use dvh/svh (not 100vh) and `env(safe-area-inset-*)`.
- Support both orientations (WCAG 1.3.4); the camera view adapts in landscape.
[UI R2, R11, V2 R55, W1]

#### OS text size (Dir 28)
- **Android/Chromium:** `<meta name="text-scale" content="scale">` (Chrome 146+); 1rem = the user's size.
- **iOS:** `font: -apple-system-body` on :root inside `@supports`.
- Do NOT combine with `calc(1rem*env(preferred-text-scale))` (double scaling). Use `env(preferred-text-scale)` only for
  layout tweaks: when it is ≥ 1.3, switch to a 1-column "big text" result; when ≥ 1.6, hide secondary chips.
- **Never** set a px font size on html/:root.
- All type and text-coupled spacing in rem/em; unitless line-height.
- min-height, never fixed height; no nowrap on text blocks.
- Labels wrap and **never truncate with an ellipsis**.
- `overflow-wrap:anywhere` for long ingredient words.
- The verdict word stays on one line (clamp with rem bounds, max ~2.5x min).
- Pinch-zoom always enabled.
- Design the result screen first at 200% text on a 360 px phone.
- CI lint: zero px font sizes, zero px breakpoints, no nowrap on text.
[UI R13, R28, V2 R42, W1]

#### Typography
- Inter variable, self-hosted (latin + latin-ext); 16 px = 1rem body base.
- Product name 20-22 px equivalent; verdict word 28+ px bold.
- Tabular figures for prices and nutrients.
[UI R10, R29, V2 R45]

#### Colour and theme
- **Light default:** cream #F7F3E8 + Esmeralda.
- **Dark mode:** follow `prefers-color-scheme` automatically, with a manual override in Ajustes (Claro / Oscuro / Auto).
  - Near-black grey surfaces, never #000.
  - Desaturated, lighter accents (Esmeralda ≈ #3FBF8F for text on dark).
  - `color-scheme` + `light-dark()` tokens; theme-color meta per scheme.
- Single accent (Esmeralda); semantic red/amber/green only for flags.
[UI R10, R29, V2 R45]

#### Score palette
- Steps in **OKLCH lightness by ≥ 15 points per step** (dark red → pale green). Never red/green at similar lightness.
- Always **word + icon shape + colour**: check / dot / triangle / octagon-stop / grey "?".
- Must pass deuteranopia, protanopia and grayscale emulation (Chrome DevTools).
- Optional "Modo daltónico" (blue/orange scale) in Ajustes.
- Role-named tokens (status-good, status-bad).
[UI R5, R10, V2 R45, U1]

#### Glass
- Only on the floating bottom bar (light `backdrop-filter`).
- Solid fallback under `prefers-reduced-transparency` and `prefers-contrast: more`.
- Content cards (score, flags, nutrition) always solid.
- Expressive emphasis only on 1-2 key actions (Escanear, Ver alternativas); calm default otherwise.
[UI R29, V2 R45]

#### Contrast and touch
- Body text ≥ 4.5:1, aim 7:1 for small text (bright aisles); large/bold text and icons ≥ 3:1.
- Check in light, dark and high-contrast.
- Touch targets built to 48x48 px with 8 px gaps (AA floor 24 px); close buttons ≥ 44 pt tap area.
- Actions fire on finger-up.
- Every swipe has a tap alternative (alternatives carousel gets buttons; history delete gets a button).
- Sticky bars never cover a focused field (scroll-padding).
[UI R5, R26, V2 R55]

#### User preferences (EN 301 549 v4.1.1 §9.7)
- Never override platform accessibility features.
- `forced-color-adjust: none` only on the score badge or logo, and only if essential.
- Test with Windows forced colours, Android 16 "Outline text", iOS Increase Contrast / Reduce Transparency, bold text,
  reduced motion.
[UI V2 R55]

#### Icons
- Every icon has a text label ("Escanear", "Historial", "Perfil").
- Accessible names describe the action ("Abrir menú", "Ver alternativas").
- Concrete, familiar icons.
[UI R26, V2 R41]

#### Modes
- **"Modo sencillo"** (bigger result, fewer details), switchable by a helping relative. [UI V2 R41]
- **"Lectura fácil"** for health text (UNE 153101 EX method; validate with 3-5 real readers before launch). [W4]

#### Voice, es-CO (one-page voice sheet: "Claro, cercano, sin sustos")
- **Address:** tú everywhere, never usted, never mixed. Informal but respectful. [UI R14, R15, R30]
- **Colombianisms:** at most one per screen ("¡Pilas!", "sanito", "bacano"), only in light moments (hero, empty states).
  **Never** in warnings, errors, consent or health text. Avoid "chimba". [UI R14, R30, V2 R46]
- **Plain language:**
  - Sentences ≤ 20 words; paragraphs ≤ 3 lines; active voice; context first ("Si tienes hipertensión, …").
  - Define a term inline the first time ("sodio (sal)").
  - Do the maths for the user (per portion, % of daily limit as a bar).
  [UI R30, V2 R49]
- **Health copy:**
  - Describe the product, never the person: "Este producto tiene mucha azúcar", not "No deberías comer esto".
  - Every bad flag is paired with context or a doable next step ("Mira estas 3 opciones con menos azúcar").
  - Max 3 reasons per side.
  - Emotional flow: concern, then hope.
  [UI R15, R30, V2 R46]
- **Banned words:**
  - Fear words: "tóxico", "veneno", "químicos".
  - Absolutes: "nunca comas".
  - "natural = bueno".
  - "culpa", "malo para ti".
  - Superlatives as fact: "el mejor", "el más saludable", "la mejor opción". Use "mejor puntaje en esta categoría según
    nuestro método" instead.
  [UI V2 R46, W4]
- **Inclusive forms:** no "@" or "/a"; use second person or periphrasis ("Te damos la bienvenida"). [UI R30]
- **Errors:** say what happened + how to fix it, and keep the user's input. No "¡Ups!", no blame, no codes.
  Example: "No se pudo cargar el producto. Revisa tu conexión e inténtalo otra vez." [UI R30]
- **Buttons:** verb + object ("Escanear producto", "Guardar perfil"). Empty states give a first step. [UI R30]
- **Allergy alert headline:** "¡Ojo! Tiene leche", in red with icon, never softened. [UI R15]
- **"Safe" wording:**
  - Never say "seguro" or "apto" for allergens. Say "No encontramos <X> en los ingredientes. Revisa siempre el empaque."
  - Low data is never shown as "seguro".
  [UI R22, R32]
- **Health warnings count as advertising (SIC):** every warning is verifiable (source on tap), "claro, veraz y
  suficiente", with no absolute health claims. [W4]
- **Language-specific rules:**
  - en-US: never use "healthy" as a verdict (FDA regulated claim); use "Good choice" / "Fits your profile". [U4]
  - pt-BR: keep the "ALTO EM" lupa wording; version the added-sugar logic (ANVISA CP 1.358/2025 pending). [U4]
- **Readability targets (checked in CI):** Fernández-Huerta ≥ 70 and INFLESZ ≥ 65 for learn-more text. CDC Clear
  Communication Index ≥ 90/100 per learn-more page, score logged. [UI V2 R49, W4, U4]

#### Navigation
- Bottom bar with 3 tabs: **Inicio** (history, favourites, my lists) / **ESCANEAR** (centre, raised, always reachable) /
  **Mis productos** (history + lists).
- Top-right menu for Ajustes and the rest.
- Labelled icons.
- Search lives in Inicio. (Owner: Dir 17 top menu.)
[UI R9, R33, V2 R41]

### 3.1 Onboarding, login and consent (target ≤ 10 screens incl. login, every step skippable)
Flow and rules [UI R4, R22, R37, V2 R54, W3, U3]:

**Screen 1: camera/scan or a one-tap "Escanear ahora".**
- No splash, no carousel (10% of sessions die on screen 1).
- Includes a hero with the logo and the login line, and "¿No tienes un producto a mano? Prueba un ejemplo" (demo scan).
- Guest scan needs no account.

**Value preview.** The first real result (score + reasons). This is the "one real output" moment.

**Profile.** Up to 4-6 question screens, one topic each, progress bar ("sección 2 de 5"), "Omitir" on every step, back
always works. Each screen carries a one-line "para qué" and a visible effect ("Con esto marcamos…"). Any question whose
answer changes nothing visible is cut.
1. **"¿Para quién compras?"** — Yo / Mi familia (family profiles, see minors rules in §6).
2. **Alergias.**
   - Top-14 chips with icons, a search box for the long tail, and "Más opciones".
   - Grouped options (Leche = all dairy; Mariscos = crustáceos + moluscos).
   - Severity sheet per item: "Grave (también trazas)" / "Intolerancia" / "Preferencia". A "responsible friction"
     confirm appears on Grave.
   - "¿Te afectan las trazas?"
   - Free-text "custom ingredient to avoid" (free tier).
   [UI R4, R22, V2 R44]
3. **Intolerancias.**
4. **Dieta / estilo.**
5. **Condiciones de salud** — separate explicit consent screen, optional. Details below.
6. **Piel / cabello** (cosmetics conditions) — only if relevant.

**Condiciones de salud (screen 5) must:**
- State, literally:
  - (a) the purpose;
  - (b) that these are **"datos sensibles"** and answering is **"opcional (facultativo)"**;
  - (c) the user's rights;
  - (d) the controller's identity and contact.
- Offer "Prefiero no decir".
- Add one follow-up only when relevant: diabetes → tipo 1 / 2 / gestacional / prediabetes; ERC → etapa (optional);
  "potasio alto" checkbox.
- Show a thank-you / reassurance line after the answer ("Gracias por contarnos, lo usamos solo para…").
- Use one specific consent per purpose (conditions / sync / research). **Never a bundled checkbox.**

**Payoff.** "Así se ve este producto PARA TI": the same product re-scored with the user's filters, plus "Listo: X
productos para ti" (abundance framing).

**"Guarda tu perfil".** Email code / Google (Android) / passkey offer. Explain the iOS cookie copy before suggesting
install.

**Permissions.**
- Camera only when the scanner opens, with a one-line reason first.
- No notification or tracking prompts during onboarding.
- Notifications are asked only after install, in context (§3.9).

**Disclaimer (once, then in Settings/footer):** "Información del empaque y fuentes públicas; no reemplaza el consejo
médico. Si tienes alergia severa, confirma siempre en la etiqueta." [UI R4, Dir 18]

**Storage of answers.**
- Allergies and diets stay on the device (localStorage/IDB) until sign-in.
- Conditions sync only with consent.
- Consent records are stored (version, timestamp, scope, text version).
- Store the onboarding answers and echo them later (e.g. on the paywall: "Para tu hipertensión…"). [UI V2 R54]

**Age.** "¿Eres mayor de 18?". Under 18: app without account or sync. [U3]

**Login screen.** Cool and catchy (Dir 29): logo, hero line, "Escanea y entiende qué estás comprando".
- **Android:** Google One Tap on load + "Continuar con correo".
- **iOS installed app:** email code + passkey first. [§2.3]

### 3.2 Scan screen
- **Full-bleed camera** with a centre-crop guide and aria-label "Vista de cámara para escanear el código de barras".
- **Start/stop:** a real button.
- **Hint:** "acerca el código" (short).
- **Fallbacks:** the torch button (when available), "Escribir código" and "Foto del código" are always visible.
- **No time limit** on aiming.
- **Family profile switcher** chip ("Para: Yo ▾") in the sheet.
- **Result:** appears as an overlay sheet on the same document while scanning continues (iOS rule §2.5).
- **Unknown product:**
  - Copy: "Aún no tenemos este producto. ¿Nos ayudas con una foto de la etiqueta?"
  - One tap to the camera or file; the photo goes to the OCR queue.
  - Offline: add it to the queue and notify later.
[UI R3, R21, R26, R36, V2 R53, U2]

### 3.3 Result screen (overlay sheet; "hero moment")
Order (screen-reader order too: **puntaje → tus alertas → precio**) [UI R1, R9, R26, R29, Dir 14, 24]:

**1. Header**
- Photo (fallback chain), product name, brand, size.
- Data-source chip: "etiqueta" / "tienda" / "estimado".
- Top actions **at the top**: favourite, add to list, share, "Esto está mal" report, "¿Cómo calculamos?".
[UI R1, R22, U4]

**2. Verdict (hero container)**
- Score 0-100 + ONE word + icon:
  - Excelente (75-100)
  - Bueno (50-74)
  - Regular (25-49)
  - Malo (0-24)
  - Evítalo / "No apto para ti" when a personal hard filter fails
- Grey "Sin datos" when both ingredients and nutrition are missing: **no coloured score on missing data**.
- Confidence badge: "Basado en ingredientes y tabla nutricional del empaque" / "Datos incompletos" / "Dato estimado"
  (with one line why, e.g. "leído de la foto del empaque", "calculado de los ingredientes").
- Score breakdown link "Qué le resta puntos y qué lo mejoraría".
[UI R10, R15, SC R3, W1, U4]

**3. Tus alertas (personal flags, first after the verdict)**
- One row per selected profile option that is not "ok":
  - Danger (red): allergy contains, or traces when severity = Grave.
  - Warning (amber): intolerance or condition "Precaución".
  - Check: diet "no / caution".
- Plain reason with the matched ingredient. Allergy wording is never softened.
- When everything fits: "Encaja con tu perfil" + "Revisa siempre el empaque".
- Unsure states say so ("No sabemos: falta la lista de ingredientes").
[PROF, UI R15, R22]

**4. Sellos (Colombian octagons)**
- Black octagons the product carries or **should** carry (computed), official look.
- A mismatch shows "etiqueta desactualizada o incorrecta".
- Small packs relying on a QR instead of printed seals: computed seals + a note that the label sends people to a QR.
- Draft seals (UPF rectangle, healthy seal) are shown only once the regulation is final (`seal_version` switch).
[UI R6, SC R18, W3, W4, S4A]

**5. Lo bueno / Lo malo**
- Max 3 each, each row = icon + plain phrase + value per 100 g, e.g. "Muy alto en azúcar · 52 g", "Fuente de fibra",
  "Sin aditivos de riesgo".
- Nutrient levels: Bajo / Moderado / Alto / Muy alto. Words + amount always, never colour alone.
- Dose context where known ("contiene sucralosa — dentro del límite diario aceptado").
- UPF line wording: "marcador de ultraprocesado (asociación en estudios observacionales)", **not** "riesgo".
- "Sin sellos no siempre es más sano" card when there are no seals but sweeteners or many additives.
[UI R15, R23, U4, SC R19, W4]

**6. Precio**
- Line: "Desde $ 5.400 en D1 · visto hace 2 días". Range bar min–avg–max: "Rango $ 5.400 – 11.900 · promedio $ 7.800 ·
  8 tiendas".
- **PUM** ($/kg, $/L) next to every food price (SIC 2026 notice + Bogotá ruling Feb 2026; exemptions re-checked, see §9).
- "Ahorras $2.070" line; "Normal para este producto" 30-day band when history exists.
- Tap → full store list (§3.6).
[UI R9, R16, R31, R48, W3, W4]

**7. Dónde encontrarlo**
- Chips in real-usage order: D1, Ara, Olímpica, Éxito, Jumbo, …
- "Marca propia similar" chip linking to the store-brand twin.
- "También en tiendas de barrio" for mass brands with no online price.
[UI R31]

**8. Alternativas** (only when the verdict is below the subcategory median or a profile filter fails) — §3.5.

**9. Ver más links** with exact labels: "Ver tabla nutricional", "Ver los 23 ingredientes", "¿Por qué no es para ti?",
"¿Cómo calculamos?". [UI R17]

**10. INVIMA alerts** (type-specific copy, red only for recalls) [UI R19]:
- **Fraudulento:** "Invima alertó sobre versiones falsas de este producto (lote X). Cómpralo en tiendas confiables y
  revisa el lote."
- **Retiro / alterado:** red banner "Retirado del mercado — lotes X".
- **Incumplimiento:** amber text.
- Always the date + link to the Invima PDF.
- Alerts older than 2 years appear only in learn-more.
- Alerts do NOT change the score.
- Planned: a "registro sanitario falso / vencido" check (many food alerts concern fake registro numbers). [U5]
- Supplements: registration check first (no registro → red banner), and a disease-claim detector → "afirmación no
  permitida". [SC R22]

**11. Footer.** Disclaimer small print + "Sin publicidad pagada" + data credit "Contiene datos de Open Food Facts (ODbL)"
when applicable. [SC R14]

**States:**
- **Loading:** skeleton with fixed boxes; offline cached result marked "Sin conexión · datos guardados".
- **No data:** grey "Sin datos" + photo request.
- **Estimated:** "Dato estimado" badge + reason.
- **Big text (≥ 1.3):** 1 column; nutrient rows stacked label/value; secondary info behind "Ver más"; the alternatives
  block stays visible (older users accept more swaps).
[UI R13, R27]

### 3.4 Learn-more pages
Three-tier progressive disclosure [UI R17, R32, R49, W2, W4, U4].

#### (1) Nutrición
- Mirrors the Colombian label: "Información Nutricional", serving size + servings, columns "Por 100 g / 100 mL" and
  "Por porción".
- Rows: Calorías, Grasa total, Grasa saturada, Grasa trans, Carbohidratos, Fibra, Azúcares totales, Azúcares añadidos,
  Proteína, Sodio, Vit A, Vit D, Hierro, Calcio, Zinc.
- Bold the legally bolded rows at 1.3x.
- A level chip (Bajo/Moderado/Alto) next to each row.
- Per-portion toggle; "por porción preparada" when relevant.
- "vs. similares" bar per nutrient.
- "Esta porción = 35% de tu sodio diario" bars (condition references: sodium 2,300 general, 1,500 HTA, 2,000 CKD).
- `aria-colindextext` / `aria-rowindextext` for VoiceOver.
- One-sentence scale explainer with an example (colour-only labels are misread by 53%).

#### (2) Ingredientes
- In label order, allergens highlighted.
- Each row: common name first ("vitamina C (ácido ascórbico, E300)"), risk chip, **evidencia** (Sólida / Moderada /
  Limitada / Sin datos), one-line why, source link with year.
- **Tier 1:** purpose in plain words.
- **Tier 2:** technical effect, other names (E/INS/INCI/es/en), status INVIMA/EU/US, re-evaluation state ("revaluación
  EFSA pendiente" for ~1/3 of additives).
- **Tier 3:** legal and scientific documents.
- Opens with the real-dose comparison ("tendrías que comer X paquetes al día para llegar al límite").
- What is known for kids.
- Hazard vs risk by route (comer / piel / inhalar; leave-on vs rinse-off).
- "señal en estudios de laboratorio, no confirmada en personas" when that is the case.
- "exposición acumulada" note for additives found in many foods.
- Myth card "¿Natural es más seguro?".
- "En cuáles productos aparece" list from our DB.
- 45 s "cómo se aprueba un aditivo" explainer: later work.
- Evidence rule: never cite a non-peer-reviewed or animal-only study as the main evidence.
- `hidden=until-found` on collapsed sections.

#### (3) "¿Por qué sí / por qué no para ti?" (Tu compatibilidad)
- One line per user filter (diet, allergy, intolerance, condition): fits / doesn't fit / unsure, plus the plain reason.
- Traces of a severe allergen = incompatible.
- Ends with "Consulta a tu médico o nutricionista".

#### (4) ¿Cómo calculamos?
- Method, weights, each criterion with its source.
- The score as **our method's opinion**; the lifestyle disclaimer ("la dieta es una parte de la salud, junto con
  ejercicio, tabaco, estrés, alcohol"). [SC V2 R23 AGCM]
- Score change log "por qué cambió". [UI V2 R44]
- "Cómo personalizamos" note if any personalisation uses AI. [W3]

### 3.5 Alternatives
Rules [UI R12, R27, V2 R47, W4, U4]:

**Candidates**
- Same leaf subcategory + same form/size class.
- Must pass **all** hard filters (allergies incl. traces per severity, celiac, diets).
- Verdict strictly better, and **not worse on any of the user's priority nutrients or conditions**.
- Better overall (never fix one nutrient by worsening another).

**Shown**
- Only when the product is below the subcategory median or conflicts with a filter.
- 2 similar + 1 "más saludable aún" from a nearby subcategory.
- Right on the result screen.

**Ranking**
1. Price-matched "mismo precio o menos" first.
2. Availability ("lo consigues en <tus tiendas>").
3. Improvement on the user's priority nutrient or condition.
4. Price delta.
5. Score.

User toggle: "Más fácil de encontrar" / "Mejor puntaje". Conditions act as weights; allergies and celiac act as hard
filters (Open Food Facts mandatory-criterion pattern; personal match may be computed on-device).

**Card**
- Photo, name, verdict, ONE personalised reason line with numbers ("40% menos sodio que el tuyo — cuida tu presión"),
  price as a fact, "y cuesta $X menos".
- Store-brand swaps tagged "marca propia (producto similar)", never "el mismo".
- Tap buttons in addition to swipe.

**Empty state:** "No encontramos una opción mejor en esta categoría" (honest).

**Neutrality:** include store brands (D1, Ara, Ísimo, Éxito Ekono); count accepted swaps per user to learn; no paid
placement, ever.

### 3.6 Prices and stores (full list)
[UI R16, R31, R48, W3, W4]

**List**
- Stores sorted by price (never by payment): logo, price, PUM, date seen, source link ("visto el 18 dic en d1.com.co").
- Proof on tap.

**Freshness**
- ≤ 7 days: "Más barato en X" claim allowed.
- 8-14 days: price + "hace N días", no claim.
- > 14 days: greyed "desactualizado".
- Never show a stale price as "precio actual".

**Comparison rules**
- Compare identical brand + variant + size; PUM when sizes differ.
- Loyalty/card prices ("precio con tarjeta / Puntos Colombia") shown separately from the shelf price.
- "Antes / ahora" only with ≥ 30 days of history.
- Layout-change guard: sudden price jumps above a threshold are held for review before display.
- Keep price observations for 3 years.

**Availability**
- Stores where we saw the product in the last 60 days.
- Closed chains map to "cerrado": Colsubsidio supermarkets (now Ara), Spid, Merqueo. Their listings are never "available".
- City filter: later.

### 3.7 Settings / top menu (Dir 17)
Grouped, searchable, current value on the right [UI R9, V2 R40/R41/R43, W2, U3]:

**Cuenta**
- Nombre, correo, teléfono (optional; alerts only).
- Llaves de acceso (passkeys).
- Sesiones activas.
- Cerrar sesión.

**Perfiles**
- Yo + familia: up to 5 profiles.
- Children: on-device, adult authorisation.

**Mis restricciones**
- Alergias (with severity + custom ingredients), intolerancias, dietas.
- Condiciones (with the consent state; "Retirar consentimiento" deletes condition data).

**Notificaciones y alertas**
- Per type: INVIMA safety, price drop, better alternative, reformulation, tips.
- Channel per type: push / email.
- Quiet hours.
- "Recibir alertas fuera de horario" (separate consent).

**Tus tiendas** (preferred stores for ranking).

**Idioma** (Auto / es-CO / en / pt / fr).

**Apariencia**
- Claro / Oscuro / Auto.
- Modo daltónico.
- Modo sencillo.
- Lectura fácil.
- Text size: follows the phone, with a pointer to the OS setting.

**Privacidad**
- Download / delete my data.
- Consent records.
- Revoke consent.
- Data-treatment policy (health-specific).

**¿Cómo calculamos?** · **Ayuda / Reportar un error** · **Legal** (terms, privacy, disclaimer, data credits ODbL / CC BY).

**Instalar la app** (when not installed).

### 3.8 Profile layers (data the UI edits; keys from FLAGS v2.1)

**1. Diets / preferences** (`d_*`, 40). Status: yes / likely / caution / no / unknown. Halal, kosher, organic and
cruelty-free only count as "yes" with a claim.
- **Food (32):** vegan, vegetarian, lacto_vegetarian, ovo_vegetarian, pescatarian, no_red_meat, no_pork, halal, kosher,
  jain, gluten_free, dairy_free, keto, low_carb, paleo, whole30, mediterranean, dash, low_sodium, low_sugar, sugar_free,
  no_sweeteners, low_fat, high_protein, high_fiber, low_fodmap, alcohol_free, organic, non_gmo, palm_oil_free,
  no_ultra_processed, no_seed_oils.
- **Cosmetics (8):** clean_beauty, vegan_cosmetics, cruelty_free, fragrance_free, paraben_free, sulfate_free,
  silicone_free, mineral_oil_free.

**2. Allergies** (`al_*`, 26; strict). Status: contains / traces / reduced / free (claimed) / not_detected / unknown.
- **Food:** gluten, crustaceans, eggs, fish, peanuts, soy, milk, tree_nuts, celery, mustard, sesame, sulphites, lupin,
  molluscs, corn, coconut, latex_fruits.
- **Cosmetic:** fragrance_allergens (EU list 80+, Reg. 2023/1545), isothiazolinones, formaldehyde, parabens,
  ppd_hair_dye, lanolin, nickel, propylene_glycol, cocamidopropyl_betaine.

**3. Intolerances** (`in_*`, 15; softer): lactose (detects lactase / lactose-free), gluten_sensitivity, fructose, polyols,
histamine, sulphites, caffeine, msg_glutamate, artificial_colours, tartrazine, benzoates, nitrites, fodmap,
spicy_capsaicin, alcohol_food.

**4. Conditions** (`c_*`, 29; need `health_consent`). Status: avoid / caution / ok / unknown.
- **General:** diabetes, hypertension, high_cholesterol, heart_disease, kidney_disease, gout, celiac, pku, ibs, gerd,
  obesity, fatty_liver, pregnancy, breastfeeding, infant, young_children, adhd, migraine, osteoporosis, anxiety_insomnia,
  asthma.
- **Skin:** atopic_dermatitis, contact_dermatitis, psoriasis, rosacea, acne, sensitive_skin, photosensitivity,
  seborrheic_dermatitis.

**5. Pet profile** (planned): "Tengo perro / gato". Shows "Tóxico para perros" on human foods with xylitol, tartaric
acid or tamarind. [SC V2 R25, S4C]

**Profile → warning level mapping** (`cpdb.profile_warnings`): danger / warning / notice / check / ok + reasons. [PROF]

### 3.9 Notifications and alerts
[UI R18, V2 R43, W5, U5]

**Alert types and budget**
1. **SAFETY (always on):** INVIMA alert or recall on a product the user scanned or saved, or a US openFDA recall matched
   by UPC.
2. **Price drop** on a product the user set an alert for: counts as "requested information", so it is exempt from the
   Ley 2300 weekly cap, but still respects quiet hours.
3. **Better alternative** now at your store: commercial; **max 1 per channel per week**, opt-in.
4. **Product reformulated.**
5. **Tips / weekly digest:** opt-in, max 1 per week.

No pure promotions without a separate opt-in.

**Ley 2300/2023 scheduler (commercial messages)**
- Mon-Fri 07:00-19:00, Sat 08:00-15:00; never Sundays or holidays (Bogotá time, holiday calendar).
- Max 1 per day and 1 per week per channel.
- Only through the channel the user authorised.
- Per-channel consent stored with a timestamp.
- Safety alerts: any time, but quiet hours 21:00-07:00 by default unless "urgente".

**Channels**
- **Email:** default for price alerts.
- **Push:**
  - VAPID from the Worker.
  - Declarative Web Push JSON payload for all browsers; the service worker parses the same JSON.
  - Badging API for "1 alerta nueva".
  - Every push shows a visible notification.
  - Log push-service 429s and pause non-safety pushes that day (Chrome rate limits, Jan 2026).

**Permission**
- Ask only after install, from a tap on a soft two-step pre-prompt with a utility framing: "¿Te avisamos si INVIMA alerta
  un producto que escaneaste?".
- Chrome 155 quiet prompt: treat `'default'` as "not now"; read `Notification.permission` (not `permissions.query` on
  iOS); re-sync the subscription on every open; the server de-duplicates per user + device.
- Offer again only from the bell in Ajustes.

**iOS:** push only in the installed web app. Email fallback for users who have not installed.

### 3.10 Search, history, lists
- **Search** by name, brand or barcode (Inicio).
- **History:**
  - Clear in one tap; per-item delete via a button.
  - Unlimited or limited depending on the freemium decision (§7).
- **Lists:**
  - "Mis listas" (shopping lists); favourites.
  - Add to a list from the result header.
- **Duplicates:** dedupe by EAN + same-name merge so one product never shows two scores. [UI R1, R23, V2 R44]

### 3.11 Device test matrix (top-50 Colombian phones + premium share, Dir 15/26)
Budget: **~60% mass Android, ~40% premium.** Keep 2-4-year-old budget Androids (3-4 GB RAM, Android 11-13).
[UI R2, R11, V2 R39, W1, U1]

**Mass / mid**
- Xiaomi/Redmi: Redmi Note 15, Redmi Note 17 Pro Max 5G, Redmi 14C/15C, POCO X8 / F9 Pro.
- Samsung: Galaxy A06/A07, A16 (4G/5G), A17, A55.
- Motorola: Moto G04s/G15/G35/G67.
- OPPO A series.
- Honor X series.
- Transsion (Infinix/Tecno, 720p, low RAM): 12% of shipments.
- ZTE.

**Premium**
- iPhone SE 3 (375), 14/16e (390), 15/16 (393), 16 Pro/17/17 Pro/18 Pro (402), Air (420), 15 Pro Max/16 Plus (430),
  16/17/18 Pro Max (440). All DPR 3 except SE.
- Galaxy S26 / S26+ / S26 Ultra / S26 FE.
- Z Fold (open, 600-700 px), Z Flip.
- Xiaomi 17 / 18 Pro Max.
- Pixel 11.
- Motorola Edge 70, HONOR 600 Elite, vivo V70.

**Viewports:** widths 320, 360, 375, 384, 390, 393, 402, 412, 414, 420, 430, 440; short 360x640; foldable ≥ 600.

**Browsers**
- Chrome Android (72.8%), Safari iPhone (19.5%; Apple ≈ 25% of web traffic, so extra weight on iPhone at large text),
  Chrome iPhone, Samsung Internet, Firefox Android.

---------------------------------------------------------------------------------------------------------------------

