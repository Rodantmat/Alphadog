# UI research, part 2 (continuation of UI_RESEARCH.md; read both as one document)

## Round 38 - login, pass 3
- Passkeys mainstream (FIDO Passkey Index Oct 2026, 15 big consumer services): 36% of successful sign-ins use a passkey (26% in
  2025); passkey sign-ins succeed 93% vs 78% for passwords/OTP, 2.8x faster (~27 s saved). FIDO consumer survey May 2026: 90%
  aware, 75% enabled on some account (survey had no LatAm country). WebAuthn L3 W3C Recommendation (Aug 2026).
  -> Upgrade the plan: after the first email-code sign-in, offer "Crea tu llave de acceso (huella/cara)" via conditional create
  (Chrome 136/142, Safari 18) so returning users sign in with fingerprint/face; keep passkey autofill on the email field
  (autocomplete="username webauthn" + mediation conditional; only one WebAuthn ceremony pending; abort before modal).
  Passkeys work inside iOS Home Screen web apps and keep the flow on our origin -> best fix for the iOS Google-OAuth problem.
- Google: FedCM/One Tap is Chromium-only (Safari/Firefox no); on iOS the Sign in with Google button needs REDIRECT mode (ITP);
  One Tap on Android Chrome must show on page load, not on a tap. -> Android: One Tap prompt on the welcome screen; iOS: email code
  + passkey first, Google redirect only in Safari tab before install.
- Email: one-time CODE (not only magic link) so iOS web-app users finish inside the app (confirms round 24).
- Signal API (Chrome 132, Safari 26): tell the OS when a passkey is deleted/renamed so stale passkeys don't linger.
=> Changes: passkey upgrade after first login (conditional create), passkey autofill, One Tap only on Android load, Signal API. Not clean.

## Round 39 - phones, pass 3
- Market shock: global shipments -22% YoY in Q3 2026 (IDC, Oct 2026) because a memory-chip shortage hit low-end Android hardest
  (Xiaomi -29%, OPPO -35%, vivo -32%; Samsung -6%, Apple -4%); in the US Apple rose to 57% (Counterpoint). -> In Colombia people
  will keep OLDER phones longer in 2027; our test matrix must keep 2-4-year-old budget Androids (3-4 GB RAM, Android 11-13), not
  only 2026 models. No Colombia-specific Q3 2026 brand table found this pass (round 11 data stays).
- Low RAM: Chrome on Android ships 64-bit only on phones with >= 8 GB RAM; below that it runs 32-bit (slower, less memory headroom).
  navigator.deviceMemory (Chromium, values 0.25-8 GB) lets the app adapt: on <= 4 GB load smaller thumbnails, keep the offline
  cache at ~100 products instead of 300, skip non-essential animations, always lazy-load the wasm decoder only on demand.
- Android LMK kills background apps first -> the PWA must restore scanner/result state after being killed (keep last result in
  IndexedDB, reopen on the same screen).
=> Changes: older-phone budget in the matrix, deviceMemory-based light mode, state restore after process kill. Not clean.

## Round 40 - PWA install / offline / push, pass 3
- Install APIs: Web Install API (navigator.install) + declarative <install> element are ON by default in Chrome/Edge 158 (Nov-Dec 2026)
  but DESKTOP only (Windows/macOS/Linux/ChromeOS); Android deferred, WebKit opposes, Firefox no signal. -> On Android phones we
  still use the deferred beforeinstallprompt + our own "Instalar AlphaDog" button; <install> element (with fallback content) only
  for desktop visitors; iOS: manual Share -> "Agregar a inicio" instructions (no API; iOS 26+ opens every added site as a web app,
  "Open as Web App" toggle must stay ON for push).
- Push on iOS: Home Screen web apps only; permission must come from a user tap; Declarative Web Push (iOS 18.4+) shows notifications
  from JSON without a service worker and avoids the "silent push" subscription penalty -> our alerts (Invima recall, price drop)
  send the declarative JSON payload, with the same JSON parsed by the service worker for Android/Chrome. Safari 27 (Sept 2026) had no
  push changes. Badging API (setAppBadge) usable for "1 alerta nueva".
- Storage: best-effort by default; call navigator.storage.persist() after sign-in; iOS Home Screen apps get up to 60% of disk per
  origin (Safari tab 15%, but 7-day script-storage wipe applies to tabs, not installed apps); localStorage/IndexedDB are NOT copied
  from Safari to the installed app (only cookies, once) -> offline cache built after install; handle QuotaExceededError.
- Safari 27 fixed IndexedDB bugs (version-0 db after aborted upgrade, worker recovery, blocked transactions) -> still wrap IDB opens
  with retry and an "empty cache" fallback for iOS 26.
=> Changes: Android keeps beforeinstallprompt (Web Install is desktop-only), declarative push payload, persist() after sign-in, IDB retry. Not clean.

## Round 41 - accessibility, pass 3 (older adults + standards status)
- Standards: WCAG 3.0 still a Working Draft (10 Sept 2026, "several years" away, not before ~2028); APCA NOT in the draft (contrast
  algorithm "to be determined"). EN 301 549 (behind the European Accessibility Act) references WCAG 2.2 in its 2026 revision.
  -> Target stays WCAG 2.2 AA with 4.5:1 / 3:1 ratios; APCA only as a design aid for dark-mode/thin text, never claimed.
- Older adults (Frontiers Mar 2026 field study, 65+; JMIR systematic review; 132-study review): flat abstract icons without labels
  perform worst -> every icon gets a text label (bottom bar: icon + "Escanear", "Historial", "Perfil"); concrete, familiar icons;
  clear touchable boundaries (buttons look like buttons); linear navigation; error-tolerant flows; voice/audio feedback helps.
  Text-size settings are usually set FOR them by family ("warm experts") and many apps then truncate labels to 2-3 letters ->
  our labels must wrap, never truncate with ellipsis at large sizes; test the in-laws case (largest OS font) explicitly.
  Turning on OS accessibility features sometimes breaks app layouts -> test with bold text, increased contrast, reduced motion,
  reduced transparency ON.
- Family helper pattern: allow a relative to set up the profile for someone else (family profiles already planned) and a
  "Modo sencillo" (bigger result, fewer details) that the helper can switch on.
=> Changes: labelled icons everywhere, no truncation rule, OS-feature test matrix, Modo sencillo for older relatives. Not clean.

## Round 42 - device text size, pass 3
- Standardisation: <meta name="text-scale"> is now in the CSS Fonts Level 5 Working Draft (W3C, 2 Dec 2026) with keywords
  legacy|scale -> on the standards track, so Safari/Firefox support is likely later; still Chromium-mobile only today (HTMHell,
  19 Dec 2026). Also "legacy" can be declared explicitly (we will use "scale").
- Test SMALLER text too: with "scale", Android users who set the OS font BELOW default (e.g. ~0.85 -> 13.6 px) get smaller text;
  Chrome previously never scaled down (autosizer max()). -> test matrix 85%/100%/130%/200%/300%; minimum font floor for flag
  chips via max(0.875rem, 12px)? No - keep rem but never set body below 1rem; check tap targets stay >= 48 px at 85%.
- Chrome Android has its own "Default zoom" (Settings > Accessibility, page zoom per site) separate from OS font size; page zoom
  scales everything (layout width shrinks) -> layout must also survive 320 CSS px width at 200% page zoom (ties to reflow 1.4.10).
- Android WebView (if a future native wrapper/TWA is used): meta scale makes WebView behave like Chrome (no double scaling);
  fixed px text stays unscaled -> reinforces no-px rule.
=> New: scale-down testing (85%), page-zoom + reflow test, note for future Android wrapper. Not clean.

## Round 43 - notifications / alerts, pass 3
- Opt-in reality: installed-app push median 53.3% Android / 48.85% iOS (Airship 2026, 2025 data); health & fitness ~55-58%; but
  WEB push from a site averages only ~6-13% of visitors (PushPushGo 2025; PushEngage 2026: hard cold prompt ~9%, best two-step
  styled prompts ~38%). Browsers rate-limit/permanently block low-engagement senders. -> Ask only (1) after install, (2) from a
  tap on a soft pre-prompt with a concrete reason ("Te avisamos si INVIMA alerta un producto que escaneaste"), never cold;
  never on first launch; offer again only from the bell in Ajustes.
- Fatigue: "too many messages" is the #1 opt-out reason (51%), irrelevance #2 (40%); shopping apps send ~4.5/week; transactional/
  personal-trigger alerts tolerated far more than promotions. -> our budget: safety alerts (Invima/recall on a scanned or saved
  product) always; price-drop on a favourite max 2/week; tips/weekly digest max 1/week, opt-in only; no pure promotions.
- Law 2300 de 2023 ("Dejen de fregar", Colombia): ADVERTISING contacts only Mon-Fri 07:00-19:00, Sat 08:00-15:00, never Sundays/
  holidays; max once per day; only through the channel the person authorised; transactional messages exempt. -> any promotional
  or price push obeys those hours (Bogotá time, holiday calendar) and 1/day; safety/recall alerts are informational (send any time,
  but quiet hours 21:00-07:00 by default unless "urgente"). Store per-channel consent (push, email) with timestamp.
=> Changes: two-step prompt after install, alert budget per type, Ley 2300 scheduler (hours, holidays, 1/day, channel consent). Not clean.

## Round 44 - competitor complaints, pass 3 (Nov-Dec 2026 reviews)
- Yuka (Google Play, 120 of last 500 reviews, Nov 2026): top complaints = missing products (8%), paywall blocks basic use (7%),
  forced email/login (5%), score feels wrong ("1.5 g saturated fat as a hazard", 5%), wants dark mode (6%); duplicates of the
  same product with different scores (Play review 27 Nov 2026). Most praised: instant, simple score (30%).
- ACSH article (3 Dec 2026): Yuka's additive pages cite mouse/in-vitro studies and Medical Hypotheses as "sources"; ignores dose;
  scares on cheap staples. -> confirms our evidence badge + hazard-vs-dose design; NEVER cite a non-peer-reviewed or animal-only
  study as main evidence; show "nivel de evidencia" per claim.
- Bobby Approved (OnClarity, 17 Dec 2026): products losing ratings after updates, no audio/labelled images for blind users,
  "commercialised" suspicion, scan errors, duplicate listings, contradictory approved/not-approved states.
- IngrediCheck (Play, Sep-Oct 2026): 1-scan paywall -> deleted; allergen list only from presets (custom allergy behind paywall chatbot).
- Calorie scanners (MyNetDiary scorecard Oct 2026): paying for barcode scanning is a top objection; cancellation trouble.
=> New for us: (1) dedupe by EAN + same-name merge so one product never shows two scores; (2) free-text custom allergen/
   ingredient to avoid (free tier); (3) score change log ("por qué cambió") so updates never silently drop scores; (4) screen-reader
   labels on every image + scan success sound/vibration; (5) "sin publicidad pagada, sin marcas pagando" trust line; (6) never
   gate guest scan behind login. Not clean.

## Round 45 - visual theme, pass 3
- Liquid Glass status Dec 2026: NN/g "Liquid Glass Is Cracked" (Oct 2025); iOS 26.1 added Clear/Tinted choice; Reduce
  Transparency / Increase Contrast change the glass; Apple: glass only for controls/navigation, never content; dim layer 35%
  under clear controls over bright content; compatibility opt-out ignored from iOS 27 SDK. Alan Dye interview (3 Dec 2026):
  "couple of years to reach the vision". => confirms our rule: glass ONLY on the floating bottom bar, solid surfaces for score,
  flags, nutrition; honour prefers-reduced-transparency / prefers-contrast: more -> solid bar.
- Material 3 Expressive research (46 studies, 18k people): key action found up to 4x faster; 45+ users on par; a strong minority
  prefers calmer versions. => expressive emphasis only on the 1-2 key actions (Escanear, Ver alternativas); calm default.
- Android 18 Beta 1 (4 Dec 2026): makers can swap the default system font -> we self-host Inter; test with other system fonts too.
- Colour blindness: red/amber/green at similar lightness is among the weakest sets (deuteranopia score 8.5); dark red + pale
  green, or blue + orange, survive; WCAG 1.4.1 = never colour alone. => score scale must step in LIGHTNESS (dark red -> pale
  green), always with word + icon (Excelente/Bueno/Regular/Malo + shape), and Esmeralda #107A57 vs danger tested in deuteranopia/
  protanopia simulators; add an optional "modo daltónico" (blue/orange scale) in Ajustes.
=> Changes: lightness-stepped score palette, word+shape always, colour-blind mode, reduced-transparency fallback. Not clean.

## Round 46 - copy / voice, pass 3
- JMIR-type content analysis (PubMed 43063485, Nov 2026): 78.5% of nutrition posts by top influencers were misinformation;
  themes = fearmongering/chemophobia, healthism, absolutist claims, "natural" appeals, product promotion. => our copy must be
  the opposite: no "tóxico/veneno/químicos", no absolutes ("nunca comas"), no "natural = bueno", no moralising ("culpa", "malo para
  ti"); talk about amount and frequency ("mejor de vez en cuando", "en porciones pequeñas").
- Fear appeals: work in smoking campaigns when paired with efficacy; SPSP: telling people to change their own behaviour raises
  defensiveness. => every warning carries a doable next step (a better alternative, a portion), never fear alone.
- Voice practice: write a one-page voice sheet with 3 words + "esto sí / esto no" pairs; facts first, mood after; no adjective
  piles; register must not jump between formal data labels and slang (keep labels plain tú-Spanish; slang only in light moments
  like empty states, max one colombianismo per screen, never in warnings or health text).
- Voice sheet words: "Claro, cercano, sin sustos". Sí: "Tiene mucha azúcar: 18 g por porción. Mira estas opciones con menos."
  No: "¡Cuidado! Este producto es veneno."
=> Changes: banned-word list + every warning paired with an action; voice sheet in docs. Not clean.

## Round 47 - alternatives / swaps, pass 3
- PLOS-type RCT (PMC13497253, Aug 2026, n=1,201 US online store): health swaps raised basket healthfulness +4.7/100;
  2.3-3.6 swaps offered per trip, 25-27% accepted; 85-87% approved of swaps + labels; effect same across age and health
  consciousness; authors flag price-matched swaps as likely to raise acceptance.
- Systematic review (Nutrition Reviews, Oct 2026, 11 studies): all swaps were SAME category, 1-2 options per product; swaps offered
  at the moment of choice beat swaps at checkout; most were no more expensive than the original.
- Jansen 2021 RCT: swap offer cut the nutrient-profile score 41.7% vs 16.6% for Nutri-Score label alone; explaining the health reason
  behind the swap helps credibility. SwapSHOP 2024: barriers = store not covered, swap not in that store, own-label products missing,
  swap not a true replacement, improving one nutrient while worsening another; users wanted overall-healthiness swaps.
- Yuka study (2019): swaps rejected when unavailable in store, in a distant aisle, or "too different" (cookie -> tartlet); some
  were pleasantly cheaper.
=> Confirms our design (same subcategory, 2 similar + 1 stretch, never worse on any priority, availability first). New:
   (1) show swaps right on the result screen, not later; (2) price-matched tag "mismo precio o menos" ranked first; (3) include
   store-brand twins (own-label); (4) one-line reason using the user's priority; (5) count "aceptadas" swaps to learn per user;
   (6) show swaps only when the score is below the subcategory median (Yuka rule) so good products don't get nagged. Not clean.

## Round 48 - store display / prices, pass 3
- SIC rules re-checked: any "más barato / menor precio / compared with other stores" claim needs documentary support; comparative
  claims only between products meeting the same need, on objective verifiable features; comparing different qualities without
  saying so is misleading; old-vs-new price showing a higher old price misleads. PUM = total price / net content (COP per kg, L or m);
  exempt: many cosmetics, perfumes, snacks ("pasabocas"), mixes needing preparation. With extra-content promos, PUM uses the base product.
  => "Más barato en X" only when we hold the dated observation (store, date, URL) behind it, shown on tap ("visto el 18 dic en d1.com.co");
     never strike-through "antes/ahora" from our own data; PUM shown for food/cleaning, hidden for exempt cosmetics/snacks unless net
     content is known; compare only same subcategory + similar size.
- Food inflation (DANE, Nov 2026): food +8.27% yoy vs 6.62% headline; potatoes +93%, tubers +67%, tomato +43%; sweets -17.7%,
  sugar -5.3%, coffee -5%. VISORIA weekly basket index shows store-to-store spread of 55% (milk), 82% (sliced bread), 97% (cola 1.5 L).
  => price spreads are big enough that a "dónde está más barato" line is a real draw; prices go stale fast -> show "hace N días" and
     grey out prices older than 14 days; never show a single stale price as "precio actual".
=> Changes: proof-on-tap for cheapest claims, 14-day staleness rule, PUM exemption list. Not clean.

## Round 49 - learn-more pages, pass 3
- Risk-perception gap (Food Food Ingr. J. Japan, Apr 2026): consumers read "safe" as zero risk, experts as acceptable risk;
  "hazard" vs "risk" confusion makes any presence look dangerous; fear is higher for children and unknown/uncontrollable risks;
  low trust in the messenger blocks even accurate info. => each additive page opens with the real-world dose comparison
  ("tendrías que comer X paquetes al día para llegar al límite") and says plainly what is known for kids.
- IFIC Spotlight (Jun 2026, n=1,004): 61% think natural additives are safer; under half trust approval; 32% want risk-vs-hazard
  explained, 28% want comparison to everyday exposures, 35% want independent research. => add "¿Natural es más seguro?" myth card
  and "comparado con..." line (e.g. citric acid = what is in a lemon).
- Familiar names lower fear (Aschemann-Witzel): show the common name first ("vitamina C (ácido ascórbico, E300)").
- Bearth 2016: a short explainer video on how additives are assessed raised knowledge and lowered unjustified fear. => one 45 s
  "cómo se aprueba un aditivo" explainer (animation, captioned) linked from every additive page; later work.
- Review (Crit Rev Food Sci Nutr, May 2026): microbiome/metabolism signals for some emulsifiers/sweeteners are limited and often not at
  real exposure; "hyper-palatability/addiction" claims lack support. => evidence badge must say "señal en estudios de laboratorio,
  no confirmada en personas" when that is the case.
- Numeracy, not reading, is the big barrier (Pakistan NVS 2026: 81% limited; arithmetic tasks 15-29% correct; technical terms 70%,
  time 64% as barriers). Ingredient lists are mostly 8th-grade+ reading level. => do the maths for the user (per portion, per day,
  % of limit as a bar), never ask them to compute; target 6th-grade reading level in Spanish (Fernández-Huerta >= 70).
=> Changes: dose comparison first, common name first, myth card, lab-only evidence wording, reading-level check in CI. Not clean.

## Round 50 - navigation / freemium, pass 3
- Market prices checked Nov 2026 (US stores): Yuka scan free, Premium yearly "open pricing" $10/$15/$20 (same features: search,
  offline, diet alerts, full history); Fig 5 free scans/month, Fig+ from $5.99/month or $39.99/year; Bobby, Open Food Facts,
  WISEcode fully free; several new apps sell weekly plans from $4.99.
- RevenueCat SOSA 2026: hard paywall 10.7% download-to-paid by day 35 vs freemium 2.1%, but year-one retention nearly the same;
  freemium is the right call when free users drive word of mouth. Health & Fitness: trial-to-paid median 37.7%; Latin America
  trial-to-paid ~20-23% median; LatAm test: showing yearly plan as "solo $X al mes" raised trial starts 30% and yearly take 10%.
  Trials 17-32 days convert better than 5-9 days; 82% of trials start on install day. H&F median prices $4.99 wk / $9.99 mo / $39.94 yr.
- Our case: growth depends on word of mouth in families and supermarket aisles, LatAm converts lower, and IngrediCheck's 1-scan
  paywall drew uninstall reviews. => keep the 3 options for the owner, now with numbers:
  A) 3-4 free scans/day then paywall + trial (closest to his idea; higher conversion, more 1-star risk);
  B) Yuka model: free unlimited scans + score, paid = search, offline, personal alerts, family profiles, history, price alerts;
  C) hybrid: unlimited score free, the personal layer (conditions/allergy matches, alternatives ranked for you) N times/day free.
  In all: safety info (allergens, INVIMA alerts) always free; yearly plan shown per month in COP; 14-day trial; one price, no weekly plans.
=> Owner decision still pending; numbers added. Not clean.

## Round 51 - brand / trademark, pass 3
- SIC 2026 fees (Res. 6167 of 30 Jan 2026), online: background search per sign COP 29,500 (+16,500 per extra class); application
  first class COP 1,347,500, each extra class 673,500; accredited MiPyme 970,000 / 485,000. Word mark, logo mark and mixed mark are
  separate filings. Decision 486: signs that only describe the product ("salud") are not distinctive - "AlphaDog" carries the
  distinctiveness, "Salud" is descriptive; Nice classes do not by themselves decide confusion.
- Classes to consider: 9 (downloadable app), 42 (SaaS/online non-downloadable software), 44 (health/nutrition information).
  Cheapest sensible start: word mark "ALPHADOG" in 9 + 42 (+44 later), after a SIC background search (~COP 46,000).
- Note: owner already uses "AlphaDog" for other projects (AlphaDog Styles, NBA app) -> one word-mark covering several classes
  helps all of them; check his existing filings first.
=> For owner (later, not blocking): run SIC background search for ALPHADOG in classes 9/42/44 (+USPTO knockout search) before launch.
   Not clean.

## Round 52 - recipes, pass 3
- Licences checked: USDA MyPlate Kitchen 1,072 recipes = US federal works, public domain (17 USC 105) incl. commercial; MyPlate.food's
  cleaned/translated edition needs a licence for commercial apps -> use the ORIGINAL USDA records only, credit USDA. MinCultura
  inventory of 1,989 traditional Colombian recipes (region, dept, municipality, preparation, use) - check reuse terms before use.
  ICBF Recetario Étnico (9 regional PDFs) - licence still unclear, ask ICBF or link only. Wikibooks Cookbook CC BY-SA 4.0 (share-alike:
  keep separate, credit). RecipeNLG / Recipe1M = research-only; Food.com "CC0" Kaggle labels are not trustworthy -> do not use.
- SwapSHOP lesson applies: recipes must use products sold here (link ingredients to our Colombian product DB, prefer budget/store-brand).
=> Recipes stay a later feature: own recipes + USDA public-domain base, Colombian dishes from MinCultura only if terms allow. Not clean.

## Round 53 - scanning, pass 4 (status 20 Dec 2026)
- BarcodeDetector: still Chrome Android only (Chrome 159 supported); Safari iOS/macOS 17.0-27.3 "disabled by default"; Firefox none;
  desktop Chromium partial (macOS/ChromeOS). Feature-detect with getSupportedFormats(), never constructor presence (desktop Chromium/
  Electron expose a non-working constructor). Plan unchanged: native on Android, barcode-detector ponyfill (zxing-wasm) elsewhere.
- zxing-wasm 3.1.8 (24 Nov 2026) now bundles ZXing-C++ 3.2.0 incl. upstream security fixes -> pin 3.1.8+ (self-hosted wasm).
- iOS Home Screen camera: WebKit 327237 (Oct 2026) - permission lasts one launch, still NEW; WebKit 332895 (Nov 2026, iOS 27.2.1) -
  getUserMedia rejected silently (<50 ms, no prompt) after opening/closing a target=_blank link inside the web app, only force-quit
  clears it; 252465 black video (muted track) reports continue. Safari 26.1-27.3 beta release notes: no fix for any.
  Since iOS 26 every site added to the Home Screen opens as a web app by default (manifest or not).
  -> NEW rules: (1) never use target=_blank inside the app (open external links via a normal anchor with rel + system share, or
  same-tab); (2) if getUserMedia rejects in <100 ms with NotAllowedError in standalone mode, show "Cierra la app y vuelve a abrirla"
  help + manual barcode entry; (3) after start, check a frame arrives within 2 s (video.videoWidth > 0 and track not muted) else
  restart once, then fall back to "Tomar foto del código" (input capture) which decodes a still image.
=> Learned (332895 trigger, black-video check, photo fallback) -> not clean.

## Round 54 - onboarding, pass 4 (status 20 Dec 2026)
- Adapty State of Onboarding 2026 (Nov 2025-Oct 2026): median 5 screens; Health & Fitness 12 screens, lowest completion 65.1%;
  10.2% of sessions end on SCREEN 1 (5x any later screen), <=1.5% per screen after screen 3; 1-5 screens 89.7% completion vs 21+ 62.8%.
  Long flows earn more only when answers compute a real personal result. Stringers (166 apps, Dec 2026): scanners/"value after one try"
  apps -> median 6 screens, usually 0 questions, show one real output first; Everlove A/B (24k users): 28 -> 19 steps raised completion
  78% -> 87% but trial starts fell; net conversion tied. One "What is your height?" screen alone lost 11% in a fasting app.
  Only 19% of apps save onboarding answers; only 9% of paywalls echo the user's goal.
- Noom teardown: explain WHY before sensitive health questions, thank-you/reassurance after, "I haven't decided yet" option,
  condition-specific follow-ups (diabetes type), results before email.
- mHealth consent study (arXiv 2610.23851): 93% of medical apps show no consent form; 69% request unrelated permissions.
=> Confirms guest-first scan (our "one real output" = first scanned product with score). New: (1) screen 1 must be the camera/scan or
   a one-tap "Escanear ahora" - no splash/carousel; (2) every profile question must visibly change the result ("Con esto marcamos..."),
   otherwise cut it; (3) conditions screen: reason line before, "Prefiero no decir" option, thank-you after, follow-ups only when relevant
   (diabetes: tipo 1/2/gestacional; ERC: etapa); (4) store answers (we do) and echo them later on the paywall ("Para tu hipertensión...");
   (5) explicit consent screen for health data (Ley 1581 sensitive data) - only with explicit authorisation, revocable. Not clean.

## Round 55 - accessibility, pass 4 (status 20 Dec 2026)
- EN 301 549 v4.1.1 (published 2 Sep 2026; EU citation still pending, expected 16 Dec 2026 - 22 Jan 2027): now maps 1:1 to WCAG 2.2
  A/AA (55 criteria) and treats mobile web apps as web pages. New clause 9.7 "User preferences": a web page must NOT override documented
  platform accessibility features (colour filters, contrast, text size, cursor) unless essential; the note names CSS forced-color-adjust
  as the kind of override limited to essential cases.
  -> rules: never set forced-color-adjust: none except the score badge/logo if essential; test with Windows High Contrast / forced-colors,
  Android 16 "Outline text" (replaces high-contrast text; Android 15- still high-contrast text), iOS Increase Contrast + Reduce
  Transparency, system text size 200%+.
- Colombia: MinTIC Res. 1519/2020 (WCAG 2.1 AA) binds public bodies only; private apps not bound, but WCAG 2.2 AA is our bar (already).
  DANE: 2.65 M people with disability aged 5+ (2020) - market reason. Spain RD 707/2026 (cognitive accessibility, Sep 2026): consent,
  identification and forms must be cognitively accessible -> our consent and login screens use plain language (already) + one step each.
- Mobile failure list re-checked (labels, fixed text, swipe-only, portrait lock, tiny close buttons, paste-blocking PIN): new for us -
  support landscape too (WCAG 1.3.4; mounted phones/tablets), single-tap alternatives for every swipe (alternatives carousel gets buttons),
  close buttons >= 44x44 pt tap area even if the icon is small.
=> Learned (EN 9.7 forced-colors rule, Android 16 outline text, landscape) -> not clean.

## Round 56 - login, pass 4 (status 20 Dec 2026)
- FIDO Passkey Index (Oct 2026, 15 consumer services incl. Google, Amazon, WhatsApp, TikTok, Mercari): 36% of successful sign-ins use a
  passkey (26% in 2025); 42% of eligible accounts enrolled; the enrolled-vs-used gap shrank 8 -> 2 points; next gains come from making the
  passkey the DEFAULT path for users who have one. Dashlane (Oct 2026): passkey logins doubled in a year; top domain (Google) 28%.
  -> confirms email-code -> passkey upgrade; new: once a user has a passkey, the sign-in screen opens straight into the passkey
  (conditional mediation / autofill first), email code only as "Usar otro método".
- Google Identity Services: FedCM is mandatory for One Tap / auto sign-in (old Google Sign-In library deprecated, new apps blocked).
  With FedCM the browser shows the prompt, no third-party cookies; auto sign-in for returning users without reconfirmation unless 3P
  cookies restricted; cross-origin iframes need allow="identity-credentials-get"; prompt position cannot be customised.
  -> use GIS with use_fedcm_for_prompt / use_fedcm_for_button = true; no iframes; do not design around a custom One Tap position.
  FedCM is Chromium-only -> keep the redirect flow for iOS Safari (already planned).
- WCAG 2.2 3.3.8 (accessible authentication) re-checked: allow paste + password managers, no puzzle -> email code field must accept paste
  and autocomplete="one-time-code".
=> Learned (passkey-default path, FedCM flags, one-time-code autocomplete) -> not clean.
