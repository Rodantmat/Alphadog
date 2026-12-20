# Research tracker (directive 27): 3 consecutive clean passes per aspect before it is "exhausted"
A pass is clean only if NOTHING new was learned. Columns: rounds done, consecutive clean passes, status.

| Aspect | Rounds | Clean streak | Status |
|---|---|---|---|
| Yuka/competitor anatomy & complaints | 4 | 0 | open (dedupe, custom allergens, score log) |
| Phones & viewports (mass + premium) | 4 | 0 | open (older phones + light mode) |
| Barcode scanning in a PWA | 5 | 0 | open (no _blank links, frame check, photo fallback) |
| Onboarding / profile screens / consent | 5 | 0 | open (screen 1 = scan; every question changes result) |
| Accessibility (WCAG) | 5 | 0 | open (EN 301 549 v4 user prefs, outline text, landscape) |
| Device text size (OS font scale) | 4 | 0 | open (in CSS Fonts 5 WD; test 85-300%) |
| Colombian seals & stores | 4 | 0 | open (draft still not final Dec 2026; trans rule changed) |
| Login (email + Google) | 5 | 0 | open (passkey as default path, FedCM flags) |
| PWA install / offline / i18n / images | 4 | 0 | open (Web Install desktop-only; declarative push) |
| Navigation / settings / freemium / price block | 4 | 0 | open (owner decision pending; numbers added) |
| Brand / name / icon / tone | 4 | 0 | open (SIC search ALPHADOG 9/42/44 before launch) |
| Visual theme / colour / dark mode / type | 4 | 0 | colour-blind score scale, glass fallback |
| Result-screen copy in es-CO (+en/pt/fr) | 4 | 0 | open (banned words, warning+action, voice sheet) |
| Alternatives / suggestions ranking | 4 | 0 | open (price-matched first, own-label, below-median only) |
| Store availability display | 4 | 0 | open (proof-on-tap, 14-day staleness, PUM exemptions) |
| Learn-more pages (nutrition, ingredients, fit) | 4 | 0 | open (dose comparison first, common names, reading level) |
| Notifications / alerts | 4 | 0 | open (Ley 2300 scheduler, alert budget) |
| Recipes (future) | 4 | 0 | open (USDA PD originals; MinCultura terms pending) |
| Scoring: food systems | 3 | 0 | open (WHO integrated model 2026) |
| Scoring: personal care / cleaning | 3 | 0 | open |
| Scoring: conditions | 3 | 0 | open |
| Scoring: calibration method | 3 | 0 | open |
| Scoring: ingredient knowledge base sources | 3 | 0 | open (licence split public/private) |
| Scoring: supplements / baby / pet | 3 | 0 | open |
| Scoring: additive risk classes (EFSA/IARC) | 3 | 0 | open (dye + sweetener status 2026) |
| Scoring: Colombian GABA guide / golden set | 3 | 0 | open (health taxes + reformulation anchors) |
| Data sources (exploration loop) | 5 | 0 | open (pass 5: maker VTEX shops none usable; OCR queue fix) |

- 2026-12-20 21:50 UTC: scoring topics pass 3 run in parallel (rounds 23-25, docs/SCORING_RESEARCH_V2.md): all not clean.
- 2026-12-20 22:55 UTC: all 18 UI/system topics got one more pass in 5 parallel rounds (W1-W5, UI_RESEARCH_V2): all not clean. Flag engine v2 applied scoring findings (rounds 23-25, W5 polyols).
