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


## Parallel round W1 (2026-12-20 22:55 UTC)
## Round 57 (2026-12-20) — competitors, phones, device text size, visual theme (pass 4/4/4/4)

### Yuka / competitor anatomy & complaints
- Copycat apps are trading on the Yuka name. "Yuka AI: Food & Cosmetic Scan" on the US App Store is from an unrelated developer (© 2026 Smartify). It charges $14.99/month or $34.99/year and has too few ratings to show a score. https://apps.apple.com/us/app/-/id6761550844
  -> We need a distinctive name in the stores, we never use "Yuka" as a store keyword, and the SIC trademark search before launch matters more now.
- FoodNavigator (9 Feb 2026) on Yuka:
  - 80M+ users in 14 countries; additives make up 30% of its score.
  - Yuka gives manufacturers a free formula-testing tool but refuses any other help. Makers complain they get no guidance on how to improve a score.
  - Critics say the score ignores additive "cocktail" effects and hyperpalatability, and they question the organic bonus.
  - https://www.foodnavigator.com/Article/2026/02/09/yuka-drives-reformulation-but-shuts-out-food-makers/
  -> Differentiator: every result shows a breakdown of what costs points and what would raise the score, for shoppers and makers alike.
- Diario Extra Ecuador (19 Nov 2026), Latin American nutrition-app roundup:
  - Fitia's barcode scanner is free. MyFitnessPal moved its scanner to Premium in 2024. Yazio's barcode coverage outside Europe is weak.
  - Yearly prices run about USD 40-80. Yuka is not mentioned at all.
  - https://www.extra.ec/noticia/tecnologia/mejores-apps-nutricion-2027-168353.html
  -> In Latin America free scanning is expected; Fitia is the Spanish-language reference to benchmark.
TOPIC: not clean

### Phones & viewports (mass + premium)
- Omdia, Latin America Q3 2026:
  - Shipments fell 26% YoY to 26.2M.
  - Samsung led at 41% (10.8M units), then Xiaomi 4.3M, Motorola 15% (3.8M), HONOR 2.2M, and Apple 1.5M in fifth.
  - Phones under USD 200 fell 56%. The average selling price rose 39% to a record USD 444.
  - Omdia forecasts a further 10% decline in 2027.
  - https://omdia.tech.informa.com/pr/2026/nov/latin-american-smartphone-shipments-fell-26percent-in-3q26-with-a-further-10percent-decline-forecast-for-2027
  -> Budget phones already in use will stay in use longer, and new buyers lean mid/high-end. The test list keeps 2-4-year-old budget Androids and the premium allowance stays.
- Colombia Q1 2026 shipments (TelecomLead):
  - Xiaomi 32%, Samsung 22%, TRANSSION 12%, Motorola 11%, HONOR 8%.
  - Most demand is at COP 0.7-2.5M. Key models: Galaxy A16 5G and A55, Redmi Note, Poco, Moto G, Infinix/Tecno.
  - https://telecomlead.com/smart-phone/colombia-smartphone-market-q1-2026-xiaomi-leads-as-samsung-transsion-motorola-and-honor-intensify-affordable-5g-competition-125925
  -> TRANSSION is larger than our earlier ~10%. Add an Infinix/Tecno phone with a 720p screen and a low-RAM model to the test list.
- StatCounter, Colombia, Nov 2026 (devices in use):
  - Apple 24.7%, Xiaomi 13.7%, Samsung 12.8%, Motorola 5.8%, Honor 3.1%, unknown 30%.
  - https://gs.statcounter.com/vendor-market-share/mobile/colombia
  -> Apple is about 25% of web traffic, above our 22% figure. iOS Safari has no text-scale meta, so iPhone testing at large text sizes needs extra weight.
TOPIC: not clean

### Device text size (OS font scale)
- Chrome's "Respect OS text scale" guide (updated 2 Nov 2026) adds rules we don't yet have:
  - Use em- or container-based breakpoints instead of pixel breakpoints.
  - Use unitless line heights.
  - Avoid fixed heights and nowrap on text blocks.
  - Never set a font size on :root or html.
  - Browsers without support fall back to 16 px.
  - https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/respect-os-text-scale
  -> Add em media queries and container queries to the layout rules, and lint for px breakpoints and nowrap.
- Chromium blink-dev PSA (M113, 2023): Android Chrome's default page zoom follows the OS font size. About 40% of Android users have a non-default font size, so window.innerWidth values shift and no site can opt out. WebView is not affected.
  - https://groups.google.com/a/chromium.org/g/blink-dev/c/rTNCw0lHmZk
  -> A figure for prioritising tests: 40% of Android users don't use the default text size. Layouts must not assume a 360-414 px width.
- Apple Developer Forums (9 Feb 2026): after iOS 26, the same HTML renders smaller in WKWebView. The thread is unanswered.
  - https://developer.apple.com/forums/thread/815108
  -> Flag for any future iOS wrapper: check text size against Safari.
TOPIC: not clean

### Visual theme / colour / dark mode / type
- iOS 26.2 extends the Liquid Glass controls again, letting users dial back the glass on the Lock Screen clock (TechCrunch, 12 Dec 2025; 9to5Mac, 15 Dec 2025).
  - https://techcrunch.com/2025/12/12/with-ios-26-2-apple-lets-you-roll-back-liquid-glass-again-this-time-on-the-lock-screen/
  - https://9to5mac.com/2025/12/15/ios-26-2-expands-liquid-glass-in-three-ways-heres-whats-new/
  -> Users keep getting more control over transparency. This confirms our rule: glass only on the bottom bar, with a solid fallback. No design change.
- Colour-blind scales: nothing new. Searches returned only general guidance (shape plus colour, never colour alone), already in round 45.
- Material 3 Expressive for the web: no new release or research found this pass.
TOPIC: not clean (minor: the iOS 26.2 transparency controls are new to our docs but change nothing)


## Parallel round W2 (2026-12-20 22:55 UTC)
# Round W2 (2026-12-20) — scanning, PWA install/offline/i18n/images, login, accessibility (system topics, new pass)

Checked against UI_RESEARCH.md + UI_RESEARCH_V2.md first. Already known and NOT repeated here: BarcodeDetector support
(Chrome Android only, Safari disabled), zxing-wasm 3.1.8, iOS 26 "every Home Screen site opens as a web app", Web Install API
desktop-only, FedCM mandatory for One Tap, passkey index numbers, Signal API, WCAG 3.0 draft status, EN 301 549 v4.1.1,
MinTIC Res. 1519/2020 = WCAG 2.1 AA for public bodies only.

## Barcode scanning in a PWA
- Safari 26.4 (24 Mar 2026): camera device lists (MediaDeviceInfo) are now only exposed on HTTPS pages. We are HTTPS-only
  anyway, but local dev testing over plain http on a phone will not list cameras -> use an https tunnel for device tests.
  https://webkit.org/?p=17862
- Safari 26.2: fix for the camera indicator staying on after camera access ends -> release the camera track explicitly when the
  scan sheet closes (track.stop()), still good practice on older iOS. https://webkit.org/?p=17640
- No change to BarcodeDetector status found this round.
Barcode scanning in a PWA: not clean

## PWA install / offline / i18n / images
- Images: Chrome announced JPEG XL decoding from Chrome 155 (post 6 Oct 2026); Firefox intent to ship (decoder for Firefox 157,
  Aug 2026, Rust decoder jxl-rs); Safari has had partial JXL since 2023 (no progressive). Our image plan stores links to shop
  images (mostly JPEG/PNG/WebP) and R2 thumbnails: keep thumbnails as WebP/AVIF for now; JXL is optional later once Android
  Chrome support is confirmed (the post does not say Android). https://developer.chrome.com/blog/jpeg-xl-in-chrome ,
  https://hacks.mozilla.org/?p=48385
- Safari 26.2: Navigation API shipped (SPA routing with real back/forward handling in Home Screen apps); field-sizing: content
  (auto-growing inputs, useful for the search box / custom-allergen field); full-width digits normalised in number inputs;
  fix for service-worker downloads; fix for audio not replaying when a Home Screen web app is reopened.
  https://webkit.org/?p=17640
- Safari 26.4 i18n: Intl.DateTimeFormat throws RangeError for legacy non-IANA time zones (always pass "America/Bogota");
  Intl.NumberFormat now honours min/max fraction digits for currency/compact -> COP prices with maximumFractionDigits:0 now
  render the same on iOS as on Android. https://webkit.org/?p=17862
- Safari 26.4 text zoom: line-height in font-relative units now scales correctly under text zoom -> use unitless or em
  line-heights (fits the OS text-size directive 28).
PWA install / offline / i18n / images: not clean

## Login (email + Google)
- Supabase free plan (pricing page, read 20 Dec 2026): 50,000 auth MAU + 50,000 third-party MAU, 500 MB DB, 5 GB egress,
  2 active projects, free projects PAUSE after 1 week of inactivity (a launched app with daily users will not pause, but a
  test/staging project will). Pro from 25 USD/month incl. 100,000 MAU. https://supabase.com/pricing.md
- Firebase Auth (Logto summary, July 2026 prices): email/social/anonymous free to 50,000 MAU on Spark and Blaze; SMS never
  free (needs Blaze, from 0.01 USD/SMS); with Identity Platform enabled the free Spark tier caps 3,000 daily active users;
  NO production passkey support in Firebase Auth as of mid-2026 (emulator mock only). https://blog.logto.io/firebase-authentication-pricing
  -> Consequence: our passkey-first plan (email code -> passkey upgrade) cannot run on Firebase Auth today; Supabase Auth or
  our own WebAuthn on Cloudflare Workers (owner already pays Cloudflare 5 USD) are the candidates. Both stay inside budget at
  launch scale (<50k MAU). Avoid SMS login entirely (cost).
- Safari 26.4 adds the WebAuthn PRF extension (passkey-bound secrets) - not needed now; could later encrypt a user's health
  profile with a key only their passkey unlocks (strong privacy story for Ley 1581 sensitive data). https://webkit.org/?p=17862
- Safari 26.2 brings CHIPS (partitioned cookies) back as opt-in and Storage Access API fixes - relevant only if login ever
  runs in an embedded iframe; our redirect flow is unaffected. https://webkit.org/?p=17640
Login (email + Google): not clean

## Accessibility (WCAG)
- Colombia check (Colombia Compra Eficiente follow-up report, Sep 2026): Res. 1519/2020 Annex 1 still requires WCAG 2.1 AA
  for "sujetos obligados" (Ley 1712/2014); NTC 5854 (2011) is still cited; no new MinTIC resolution in 2026. Agencies are
  voluntarily moving to WCAG 2.2. Nothing binds private apps -> our WCAG 2.2 AA bar stands.
  https://www.colombiacompra.gov.co/wp-content/uploads/2026/09/Informe-Seguimiento-NTC-5854-2026.pdf
- Safari 26.2: aria-colindextext / aria-rowindextext supported (human-readable labels for the nutrition table cells, e.g.
  "por 100 g" / "por porción" read by VoiceOver); accent-color auto-adjusts for legibility in light/dark (our Esmeralda
  checkboxes/toggles); Voice Control labels work in iframes; hidden=until-found content auto-expands in find-in-page (useful
  for collapsed learn-more sections). https://webkit.org/?p=17640
- Safari 26.4: VoiceOver no longer lists hidden aria-controls/aria-expanded elements in the Form Controls menu (cleaner
  expanders). https://webkit.org/?p=17862
Accessibility (WCAG): not clean


## Parallel round W3 (2026-12-20 22:55 UTC)
# Round W3 (2026-12-20): onboarding/consent, navigation/freemium/price, brand, Colombian seals & stores

## Onboarding / profile screens / consent
- SIC enforcement action on health data, 13 Apr 2026. The SIC ordered a departmental hospital and an Indigenous health promoter (AIC EPSI) to build a full data-protection programme with specific controls for sensitive health data. It found that health data had been shared without prior, express, informed consent. The SIC is actively enforcing the sensitive-data rule in health. This confirms our design (separate, explicit, revocable consent screen for conditions, with no sharing of health data). It also adds two items: a written data-treatment policy specific to health data, and an internal access log.
  https://sedeelectronica.sic.gov.co/comunicado/mediante-orden-administrativa-la-sic-busca-blindar-el-tratamiento-de-la-informacion-relacionada-con-la-salud-y-las-decisiones
- SIC Circular Externa 002, 15 Jan 2026 (political data, but its rules are general). Uploading contact lists to platform tools counts as processing and needs provable consent. Using bought or scraped databases is not allowed without verified authorisation. Any processing that uses AI must follow the SIC AI guidelines (Circular 002/2024) and must disclose the segmentation logic in plain language. For us: if the score or alternatives are ever personalised with AI using profile data, add a plain-language "cómo personalizamos" note, and never import contact lists for invites.
  https://sedeelectronica.sic.gov.co/sites/default/files/normativa/Circular%20externa%20002%20de%202026.pdf
- Lazyweb (Jul 2026): Health & Fitness quiz onboarding averages 6.2 question screens, median 4.5, max 21 (n=24), about 3x Education apps. This narrows our target of a profile in 4-6 questions, below Adapty's 12-screen Health & Fitness median, which counts all screens.
  https://design.lazyweb.com/blog/how-many-quiz-questions-health-fitness-apps.md
TOPIC: not clean

## Navigation / settings / freemium / price block
- PUM ruling extended to e-commerce. On 20 Feb 2026 a Bogotá civil court (popular action against ABM Domicilios) held that not showing the price per unit of measure for food and drinks sold online violates collective consumer rights. The SIC (notice of 20 Mar 2026) warns that every seller of food and drinks must show the PUM clearly, visibly and next to the total price, in person and in e-commerce, apps and catalogues.
  For us: our PUM-exemption idea for snacks and cosmetics needs re-checking against the Circular Única. Food PUM should always be shown next to any price we display. Showing other stores' prices does not make us the seller, but showing the PUM avoids a misleading-price claim.
  https://sedeelectronica.sic.gov.co/noticias/la-sic-publica-fallo-judicial-y-advierte-empresas-sobre-obligacion-de-informar-el-precio-por-unidad-de-medida-pum
- Yuka premium, re-checked Aug-Dec 2026 (third-party blog):
  - Price: US $10/$15/$20 a year at the buyer's choice; yuka.io sells at $15 or €15 a year; local currencies elsewhere.
  - Premium features: search without scanning, offline mode for the most-scanned products only, diet alerts, unlimited history.
  - 2024 premium revenue: about US$7.17 M (blog's figure from public filings).
  This adds a revenue anchor for option B (Yuka model): about 85 M installs give a low single-digit paying share.
  https://nutriscan.app/blog/posts/is-yuka-free-2026-premium-pricing-32eae3fdda
- Fitia (strong in LatAm): the free tier keeps barcode scanning, the verified database, targets and up to 4 meals a day. Premium carries planning, recipes, shopping lists, AI and photo logging, health-app sync and no ads.
  This supports keeping scanning free and selling the personal layer, as in options B and C.
  https://fitia.app/es/ayuda/articulos/free-vs-premium-fitia
TOPIC: not clean

## Brand / name / icon / tone
- No public SIC record for "AlphaDog" was findable by web search. The SIC database needs the paid background search (COP 29,500 per sign, already noted).
- 2026 SIC opposition decisions with animal names:
  - DOGO was registered despite opposition from DOGOURMET (Jul 2026).
  - LAIKA blocked DOGGIES (Jul 2026).
  - ALKIS HOT DOGS was registered despite opposition from ALKOSTO (Aug 2026).
  So the SIC weighs overall phonetic and visual similarity case by case. "Dog" alone is weak, while ALPHA+DOG as a whole should be compared with pet and health marks in classes 9/42/44.
  The background search remains a must before launch, and it should include classes 31 and 35 if the AlphaDog Styles pet merch shares the mark.
  https://www.asuntoslegales.com.co/pleitos/la-marca-dogo-logro-registrarse-ante-la-superindustria-pese-oposicion-de-dogourmet-3134160
  https://www.asuntoslegales.com.co/pleitos/laika-freno-el-registro-de-doggies-ante-la-superintendencia-de-industria-y-comercio-3553424
  https://www.asuntoslegales.com.co/pleitos/alkis-hot-dogs-obtuvo-registro-marcario-ante-la-superintendencia-de-industria-y-comercio-pese-a-oposicion-presentada-por-alkosto-3718960
TOPIC: not clean

## Colombian seals & stores
- Seal draft, details not in our docs before (draft of Apr 2026; comments closed 6 May 2026; no final text found as of 20 Dec 2026):
  - The ultra-processed seal is a rectangle with a triangle and exclamation mark and the word MINSALUD.
  - A product counts as ultra-processed if it contains at least one listed ultra-processed ingredient or a "cosmetic" additive.
  - The voluntary green "ALIMENTO SALUDABLE" seal requires that the first ingredient is not added sodium, fat or sugar, and that there are no sweeteners.
  - Proposed transition: 6 months after publication; existing label stock usable to 31 Oct 2026; stick-on labels for domestic products end 15 Jan 2027; non-compliant products withdrawn by 15 Aug 2027; returnable packaging gets 5 years (2031).
  Those dates were written before publication and will shift. Our seal_version switch stays on hold. Add the healthy-seal criteria (first-ingredient rule) to the "would carry" calculator as a draft rule.
  https://pluralidadz.com/tendencias/sello-de-ultraprocesados-microsellos-y-alimento-saludable-asi-seria-el-nuevo-etiquetado/
  https://www.minsalud.gov.co/Normatividad_Nuevo/PR%20Etiquetado%20Frontal.pdf
- Stores:
  - The SIC approved (2 Apr 2025) Ara (Jerónimo Martins) taking over 73 of the closing Colsubsidio supermarkets. The Colsubsidio supermarket chain (104 points) is closed.
  - Store display and source lists should map former Colsubsidio supermarket listings to "cerrado / ahora Ara".
  - Our "colsubsidio_mercado" source may be stale. Check its price dates before showing any price from it.
  https://www.larepublica.co/empresas/sic-aprobo-solicitud-para-que-ara-se-quede-con-la-operacion-de-tiendas-colsubsidio-4100840
  https://www.larepublica.co/empresas/abc-del-cierre-de-los-supermercados-colsubsidio-y-la-solicitud-de-integracion-con-ara-4033011
  Other 2026 headlines on chain closures (Cencosud Spid, "cadena cerró más de 100 locales" in Aug 2026) were not opened this round. Check them next round.
  https://www.noticiasrcn.com/economia/supermercados-spid-cencosud-cierra-1052045
  https://www.canal26.com/economia/2026/08/19/oficial-y-confirmado-una-reconocida-cadena-de-supermercados-cerro-mas-de-100-locales/
TOPIC: not clean


## Parallel round W4 (2026-12-20 22:55 UTC)
# Round W4 (2026-12-20): copy, alternatives, store display, learn-more (pass 4)

## Result-screen copy in es-CO (+en/pt/fr)
- SIC precedent, new to our docs: Res. 59176/2016 against Educar Consumidores (old case, reported by Asuntos Legales).
  - The SIC treated a health-information campaign about sugary drinks as advertising under Ley 1480 art. 5(12), because it sought to influence consumption.
  - It held that such messages must be "claro, veraz y suficiente".
  - The Constitutional Court later ordered the investigation closed because the content was mainly informative.
  - For us: health warnings on the result screen can be read as advertising when they push people towards a choice. Every warning must be verifiable (source on tap) and complete enough not to mislead. No absolute health claims.
  - https://www.asuntoslegales.com.co/consumidor/educar-consumidores-habria-caido-en-publicidad-enganosa-segun-afirmo-la-sic-2916356
- Superlatives (Asuntos Legales, May 2026): "el mejor" or "líder" claims stated as fact need prior evidence. SIC fines go up to 2,000 minimum monthly wages per breach, plus corrective ads.
  - For us: never use "la mejor opción" or "el más saludable" in alternatives copy. Say "mejor puntaje en esta categoría según nuestro método", linked to the method.
  - https://www.asuntoslegales.com.co/consumidor/autonombrarse-el-mejor-es-un-engano-para-el-consumidor-4397670
- Plain-language law (Asuntos Legales; ISO 24495-2:2025 issued Aug 2025):
  - In Colombia plain language is mandatory only for the public sector (CONPES 3785, Ley 1712).
  - For private firms it becomes a reasonable-accommodation duty towards people with disabilities (Ley 1996/2019 art. 3).
  - "Lectura fácil" (easy-to-read) is a separate, stricter level, required for people with cognitive disabilities (Ley 1712 art. 8, Ley 1996 art. 3.8).
  - For us: offer an optional "Lectura fácil" mode for health text, alongside the plain-language default.
  - https://www.asuntoslegales.com.co/consultorio/transformacion-de-la-comunicacion-juridica-un-nuevo-estandar-internacional-para-la-implementacion-del-lenguaje-claro-4234060
- Colombian public guides that can serve as our style references: Colombia Compra Eficiente "Manual de Lenguaje Claro e Incluyente 2025" (published Jan 2026) and MinCIT guía CR-DR-013.
  - https://www.colombiacompra.gov.co/wp-content/uploads/2026/01/Manual-de-Lenguaje-Claro-e-Incluyente-2025_Para-publicacion.pdf
- UNE 153101:2018 EX (Spain) is the reference method for easy-to-read text: drafting rules plus validation by readers with reading difficulties (UNE 153102 EX).
  - For us: validate the lectura-fácil mode with 3-5 real readers before launch.
  - https://en.tienda.aenor.com/al-dia/noticias/une-153101-une-153102-lectura-facil
- TOPIC: not clean

## Alternatives / suggestions ranking
- Yuka help centre (checked Dec 2026): Yuka ranks by (1) closest category, (2) availability, (3) only products rated "Good"/"Excellent". It sorts by availability by default, or by rating if the user switches, and says no brand pays for placement.
  - Suggestions appear only when the product is below average. "No recommendations" is shown honestly when no better product exists.
  - For us: (a) add a user toggle between "más fácil de encontrar" and "mejor puntaje"; (b) state in copy that no brand pays for placement; (c) write a clear empty state.
  - https://help.yuka.io/l/en/article/s71arvkw6u-selection-recommendations
  - https://help.yuka.io/l/en/article/dc4vmg886k-absence-of-recommendations
- Open Food Facts personal ranking: each user criterion is marked mandatory, "very important" (counts 2x) or "important".
  - A failed mandatory criterion turns the product red and removes it from results. Matching runs on the device, so preferences stay private.
  - For us: profile allergies and celiac act as mandatory filters (never suggest a failing product); conditions act as weights; consider computing the personal match on the device.
  - https://blog.openfoodfacts.org/en/news/choosing-the-best-food-becomes-personal-on-open-food-facts
- NAD decision (Jan 2026, Lidl vs Ahold): comparing a store brand to a national brand is not "the same product", and the difference must be disclosed.
  - For us: tag store-brand swaps "marca propia (producto similar)", never "el mismo".
  - https://www.kelleydrye.com/viewpoints/blogs/ad-law-access/nad-decision-provides-guidance-on-price-comparisons.md
- TOPIC: not clean

## Store availability display
- NAD (Jan 2026): price-comparison claims need checking within 7 days when prices change weekly. A date disclosure only helps if it is clear and prominent. Say whether the price is the base price or a loyalty/discount price.
  - For us: tighten the 14-day rule. "Más barato en X" only when the observation is 7 days old or less; between 8 and 14 days show the price with "hace N días" but no "más barato" claim; grey out after 14 days.
  - Label loyalty prices ("precio con tarjeta / Puntos Colombia") separately from the shelf price.
  - https://www.kelleydrye.com/viewpoints/blogs/ad-law-access/nad-decision-provides-guidance-on-price-comparisons.md
- CHOICE (Australia, Feb 2026):
  - "Was/now" discounts should be measured against a price held for at least 30 days. Keep pricing records for 3 years.
  - Produce should be priced per kg, because "per each" prices can't be compared.
  - Scraped prices go stale or wrong when site layouts change.
  - For us: never show "antes/ahora" unless we hold 30 days of price history; keep price observations for 3 years; run a layout-change check (sudden price jumps above X% flagged before display).
  - https://www.choice.com.au/wp-content/uploads/2026/02/2026-02-Improving_price_transparency_in_the_supermarkets_industry.pdf
- MinSalud labelling impact analysis (2026): 24% of drinks in small packs checked in Bogotá (FIAN, Oct 2025) carried no printed seal and relied on a QR code. Only 5 of those QR links led to product-specific warnings.
  - For us: when a small pack has no printed seal, the app should compute and show the seals itself, with a note that the label sends people to a QR code.
  - https://www.minsalud.gov.co/Normativa/SiteAssets/Paginas/analisis-de-impacto-normativo/Documento%20Analisis%20de%20Impacto%20Normativo%20Etiquetado_20260317143726.pdf
- TOPIC: not clean

## Learn-more pages (nutrition, ingredients, fit)
- CDC Clear Communication Index (page reviewed Apr 2023, republished Feb 2024): 20 yes/no items in 7 areas: main message and call to action, plain language, information design, state of the science, behavioural recommendations, numbers, risk. Pass mark is 90/100.
  - For us: adopt it as the scoring checklist for every learn-more page before publishing; aim for 90 or more, and log the score per page.
  - https://www.cdc.gov/ccindex/tool/faq.html
- MinSalud labelling analysis (2026): companies reformulate to sit just under the seal thresholds, often by adding sweeteners or flavour enhancers. In one snack example the ingredient list grew from 7 to more than 20 items between 2018 and 2025.
  - For us: a learn-more card "Sin sellos no siempre es más sano", shown when a product has no seals but carries sweeteners or many additives. This also matches the WHO/UPF marker work in the scoring research.
  - https://www.minsalud.gov.co/Normativa/SiteAssets/Paginas/analisis-de-impacto-normativo/Documento%20Analisis%20de%20Impacto%20Normativo%20Etiquetado_20260317143726.pdf
- TOPIC: not clean

## Verdicts
- Result-screen copy: not clean
- Alternatives ranking: not clean
- Store availability display: not clean
- Learn-more pages: not clean


## Parallel round W5 (2026-12-20 22:55 UTC)
# Round W5 (2026-12-20): notifications / alerts, recipes, FODMAP polyol cut-offs

## Notifications / alerts (pass 4)
- **Chrome push rate limits (new):** Chrome started rate-limiting the Push API in January 2026. It targets sites that send many pushes and prompts relative to the time users spend on them, with low engagement. A flagged site is capped and gets HTTP 429. The penalty escalates: 1 day, then 7, then 14+ days, and resets after 42 clean days. In-page Notifications API calls are not limited.
  -> Our alert budget (safety always; price at most 2 a week; tips at most 1 a week) already fits. Add: log any 429 from the push service and pause non-safety pushes for that day.
  Source: https://developer.chrome.com/blog/web-push-rate-limits
- **Chrome 155 Android quiet prompt (new, July 2026):** the permission prompt is now non-blocking and can time out. `requestPermission()` may resolve to `'default'`. Users can opt in later through Site Controls.
  -> Treat `'default'` as "not now", not "denied". Watch `navigator.permissions.query({name:'notifications'}).onchange` and subscribe as soon as it turns `'granted'`. Ask only in context (after a scan of a product with an Invima alert, or after saving a favourite).
  Source: https://developer.chrome.com/blog/notification-prompts-android?hl=en
- **Declarative Web Push status (update):**
  - In the W3C Push API Working Draft of 1 Dec 2025 as a normative section.
  - Safari: iOS 18.4 and macOS 15.5.
  - Firefox: a parsing bug is open (Mozilla bug 2068765) and Mozilla's standards position is "positive".
  - Chrome: no shipping signal.
  -> Keep sending the declarative JSON to all browsers. The service worker parses the same JSON where declarative isn't supported. No change to the plan.
  Sources: https://aimtell.com/blog/state-of-declarative-web-push-2026 ; https://bugzilla.mozilla.org/show_bug.cgi?id=2068765
- **Ley 2300/2023 details (new nuances):**
  - The same channel may contact a consumer only once a day and only once a week (per the 25 Aug 2026 analysis).
  - A consumer can authorise contact outside the legal hours, but only in a separate written authorisation, apart from the contract.
  - Messages carrying information the consumer requested are exempt.
  -> Price-drop and "tips" pushes count as commercial: at most 1 per channel per week (tighter than our earlier 2 a week). A price alert the user set up for a specific product is "information requested", so it is exempt but still kept within quiet hours. Add an optional "Recibir alertas fuera de horario" consent as its own screen with timestamp.
  Source: https://www.asuntoslegales.com.co/analisis/manuel-serrano-rey-3340544/principales-cambios-ley-2300-de-2023-sobre-comunicaciones-comerciales-3748648
- **SIC enforcement trend:** 2024-25 brought fewer consumer-protection sanctions but larger ones (255 vs 316, +17% in value). The SIC may push for higher caps under Estatuto del Consumidor art. 61; this is not enacted. No rule change for us, but it raises the cost of mistakes.
  Source: https://www.asuntoslegales.com.co/analisis/cesar-arturo-herrera-4320640/el-nuevo-rasero-sancionatorio-de-la-sic-en-proteccion-al-consumidor-4354610

Notifications / alerts: not clean

## Recipes (future) (pass 4)
- **GastroHerencia Colombia (new source):** a MinCultura + MinTIC platform launched Oct 2021 with more than 2,000 traditional preparations, a contributor model and a culinary map. No reuse licence is stated.
  -> Link only, or ask MinCultura for terms. This is the same status as the inventory matrix.
  Source: https://radionacional.co/cultura/gastronomia/cocina-colombiana-recetas-plataforma-gastroherencia
- **Recipe nutrition method (new):**
  - EuroFIR's harmonised rules apply the weight-yield factor (water/fat loss or gain) at recipe level and retention factors (nutrient losses on cooking) at ingredient level.
  - FAO/INFOODS publishes the matching procedure (Vásquez-Caicedo et al. 2007 recipe rules).
  -> Our future recipe calculator: sum ingredient nutrients × retention factor, then divide by the cooked weight (raw weight × yield factor). Show per 100 g and per portion. Use the USDA retention factor table (public domain).
  Sources: https://www.eurofir.org/report-on-collection-of-rules-on-use-of-recipe-calculation-procedures-including-the-use-of-yield-and-retention-factors-for-imputing-nutrient-values-for-composite-foods/ ; https://fao.org/uploads/media/vasquez-caicedo_et_al__2007_recipe_rulesD2.2.9_02.pdf

Recipes (future): not clean

## FODMAP polyol cut-offs (carried over from round C)
- **Monash/Gibson review in the Monash PDF (Varney et al. 2017 content):**
  - Numeric cut-offs are given only for fructans (>0.2 g per serve) and excess fructose (>0.5 g per 100 g, plus a ">3 g fructose per serve" load idea that hasn't been evaluated).
  - It gives no per-serve gram cut-off for sorbitol, mannitol, total polyols, GOS or lactose.
  - It says cut-offs "are not clearly defined" and that the total FODMAP load per meal matters more.
  Source: https://www.monash.edu/__data/assets/pdf_file/0006/1077666/jgh-fodmap-review.pdf
- **Monash polyols page:** only sorbitol and mannitol are treated as FODMAP polyols. Xylitol, maltitol and isomalt are named as added sweeteners with a laxative warning. Erythritol is not mentioned. Tolerance is individual.
  Source: https://monashfodmap.com/blog/what-are-polyols/
- -> Final design, with no gram thresholds from Monash available:
  - IBS profile: any sorbitol, mannitol (natural FODMAP polyols), maltitol, xylitol or isomalt in the ingredient list gives "Precaución".
  - Stronger wording when it is listed among the first three ingredients, or when the label declares polyols ≥ 10 g per 100 g. That 10 g mark is the EU laxative-warning level, which we already use.
  - Erythritol: not flagged for IBS. The note is only cardiovascular (round C).
  - No invented cut-offs.

FODMAP polyol cut-offs: not clean (resolved: no published per-serve polyol cut-off exists; design fixed as above)
