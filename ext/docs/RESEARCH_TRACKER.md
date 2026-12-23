# Research tracker (directive 27): 3 consecutive clean passes per aspect before it is "exhausted"
A pass is clean only if NOTHING new was learned. Columns: rounds done, consecutive clean passes, status.

| Aspect | Rounds | Clean streak | Status |
|---|---|---|---|
| Yuka/competitor anatomy & complaints | 6 | 0 | open (dedupe, custom allergens, score log) |
| Phones & viewports (mass + premium) | 6 | 0 | open (older phones + light mode) |
| Barcode scanning in a PWA | 7 | 0 | open (no _blank links, frame check, photo fallback) |
| Onboarding / profile screens / consent | 7 | 0 | open (screen 1 = scan; every question changes result) |
| Accessibility (WCAG) | 7 | 0 | open (EN 301 549 v4 user prefs, outline text, landscape) |
| Device text size (OS font scale) | 6 | 0 | open (in CSS Fonts 5 WD; test 85-300%) |
| Colombian seals & stores | 7 | 0 | open (draft still not final Dec 2026; trans rule changed) |
| Login (email + Google) | 7 | 0 | open (passkey as default path, FedCM flags) |
| PWA install / offline / i18n / images | 6 | 0 | open (Web Install desktop-only; declarative push) |
| Navigation / settings / freemium / price block | 6 | 0 | open (owner decision pending; numbers added) |
| Brand / name / icon / tone | 6 | 0 | open (SIC search ALPHADOG 9/42/44 before launch) |
| Visual theme / colour / dark mode / type | 6 | 0 | colour-blind score scale, glass fallback |
| Result-screen copy in es-CO (+en/pt/fr) | 7 | 0 | open (banned words, warning+action, voice sheet) |
| Alternatives / suggestions ranking | 7 | 0 | open (price-matched first, own-label, below-median only) |
| Store availability display | 6 | 2 | open (proof-on-tap, 14-day staleness, PUM exemptions) |
| Learn-more pages (nutrition, ingredients, fit) | 7 | 0 | open (dose comparison first, common names, reading level) |
| Notifications / alerts | 6 | 0 | open (Ley 2300 scheduler, alert budget) |
| Recipes (future) | 6 | 0 | open (USDA PD originals; MinCultura terms pending) |
| Scoring: food systems | 5 | 0 | open (WHO integrated model 2026) |
| Scoring: personal care / cleaning | 5 | 0 | open |
| Scoring: conditions | 5 | 0 | open |
| Scoring: calibration method | 5 | 0 | open |
| Scoring: ingredient knowledge base sources | 5 | 0 | open (licence split public/private) |
| Scoring: supplements / baby / pet | 5 | 0 | open |
| Scoring: additive risk classes (EFSA/IARC) | 5 | 0 | open (dye + sweetener status 2026) |
| Scoring: Colombian GABA guide / golden set | 5 | 0 | open (health taxes + reformulation anchors) |
| Data sources (exploration loop) | 6 | 0 | open (pass 5: maker VTEX shops none usable; OCR queue fix) |

- 2026-12-20 21:50 UTC: scoring topics pass 3 run in parallel (rounds 23-25, docs/SCORING_RESEARCH_V2.md): all not clean.
- 2026-12-20 22:55 UTC: all 18 UI/system topics got one more pass in 5 parallel rounds (W1-W5, UI_RESEARCH_V2): all not clean. Flag engine v2 applied scoring findings (rounds 23-25, W5 polyols).
- 2026-12-20 23:10 UTC: wave 2 (8 parallel rounds) - all 26 topics +1 pass. First clean passes: Device text size, Store availability (streak 1). Flags v2.1: migraine caution only alcohol/caffeine.

- 2026-12-20 23:35 UTC: wave 3 (S5A-C, V1-V5) - all topics +1 pass; only Store availability clean (streak 2); Device text size back to 0 (iOS Safari text-size-adjust). Findings in SCORING_RESEARCH_V2 / UI_RESEARCH_V3.
- 2026-12-23: result-screen pass (seals, copy, learn-more, alternatives): not clean. Learned: Res. 2492 art. 32.3 draws the sweetener seal as a black octagon too (with MINSALUD on printed labels); Yuka/Bobby Approved show sourced reasons plus better options. Implemented: why panel, confidence badge, "Sin calificar" contribute prompt, non-food handling.