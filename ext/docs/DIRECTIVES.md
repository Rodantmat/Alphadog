# Owner's original directives (Rodo, 2026-12-18)

Re-read every hour; all work must stay aligned with this file.

1. Build our own database of Colombian grocery products: **food, personal care and cleaning** (everything a supermarket sells in those areas). Aim for **millions of products if possible**; minimum coverage like Yuka in the US, and go further.
2. Use **all possible sources** on the internet (supermarkets, discounters, pharmacies, wholesalers, delivery apps, brand sites). Éxito, Ara, Olímpica are only examples. No scanning product by product and no waiting for crowd contributions.
3. Gather **all data and photos**: barcode, name, brand, categories, ingredients, nutrition facts, warning seals, and anything else important.
4. Storage must be **free**:
   - Code + docs: public GitHub repo `Rodantmat/colombia-product-db` (free Actions minutes).
   - Facts: his DigitalOcean database. Cap raised to **10 GB** (owner, 2026-12-21).
   - Photos: never stored in the database, only links. **Each product keeps 3 photo link sources, each falling back to the next.** UPDATED 2026-12-23 late night (owner; replaces the earlier same-day "no R2" line): **photo storage is paid Cloudflare R2** (bucket cpdb-photos), phone/tablet resolution; the app reads from R2 and new pictures go there; laptop picture copies deleted.
   - A **full backup copy on his computer** (D: drive) that he can upload elsewhere.
5. Stay within his paid plans: Cloudflare $5/month, GitHub $4/month, no extra costs. Gemini runs on his Paid Tier 2 billing account (usage is billed; measure cost before big runs).
6. After the ingredient/nutrition database exists: internal scoring and app features (later phase).
7. Work **continuously and autonomously**: create tasks, schedule checks, never stop; answer reports when asked but keep working. Document all structure, work, data, sources and specifics. **Realign with this file and the docs every hour.**
8. Claude may create structure, configs, tokens, keys and secrets through his logged-in Chrome or APIs (GitHub, Cloudflare, DigitalOcean).

# App / interface directives (Rodo, 2026-12-19 14:25-14:32 Bogotá)
9. Keep all data collection running continuously while the app is designed.
10. First a web page installable to the home screen (PWA) that behaves like an app; native Android app later.
11. Login with email + automatic Google sign-in (reuse the setup already in his other repos).
12. Sign-up = several screens: conditions/diseases, allergies, intolerances, diets/preferences (all PROFILES.md layers).
13. Scan screen with camera barcode scanning; very appealing, Yuka-level clean: main facts, short assertive reasons, no overload.
14. Result page: score + the user's own flags (diet/allergy/condition fit), price (average, range, cheapest supermarket),
    stores where it is easy to find, main nutrition good/bad; links ("learn more") to nutrition facts, ingredients (good /
    bad and why), how/why it fits each of the user's filters; suggestions of better products when it does not fit.
15. Auto-fit to any phone (top 50 phones in Colombia); auto language from the phone: Colombian Spanish first, English,
    Portuguese, French.
16. Product thumbnails/images handled properly.
17. Top menu: settings (phone number, alerts, notifications, conditions/diets/all profile settings) + any other useful
    area; informative, rich, appealing, yet simple and intuitive.
18. Small-print disclaimer: information only; diseases/allergies/diets should be supervised by a doctor or nutritionist.
19. Scoring: research extensively (Bobby Approved, Yuka and other strong systems/articles) and build our own, stronger,
    more complete, 100% NEUTRAL (no brand favoured). Ingredient database + nutrition, per category AND subcategory
    (e.g. personal care -> toothpaste, shampoo... each treated properly), diets and conditions understood.
20. Future: free profile (about 3-4 scans) vs paid profile (unlimited) - design for it, not needed now.
21. Future: easy recipes that fit the user's diet.
22. Research exhaustively in rounds BEFORE coding the interface; realign with all directives first.
23. (14:34) All these app directives ADD to the original and additional ones; every realignment covers ALL of them.
24. Show good flags and bad flags, not just a score.
25. Calibrate the scoring: run it over a large sample across categories and subcategories, simulate, check for
    over-penalising (overkill) and under-penalising (underkill), paired with online research; Gemini may be used as a
    second opinion for insight/validation (not for reading label images).

## Added 2026-12-19 15:02 Bogotá (owner)
26. Device budget: reserve a deliberate share of the "top phones" target list for PREMIUM phones (people who care
    about eating well skew higher-income; we sell and reach). Not exclusion - mass phones stay covered too.
27. Research rule for EVERY aspect of directives 9-26 (each part of the system gets the same treatment): keep
    researching until 3 CONSECUTIVE CLEAN PASSES with nothing new learned. Anything new - even if it changes
    nothing in the plan - is still learning, so that pass is NOT clean. Track passes per aspect in
    docs/RESEARCH_TRACKER.md. After an aspect is exhausted, move to the next aspect; keep learning what works.
28. (15:04) The app must read the phone's own text-size setting (small / medium / large / very large - e.g. older
    relatives with big letters) and adapt so the screen still looks appealing and complete at every size.
29. (15:07) Branding: name "AlphaDog <word>" (US: AlphaDog Health; es-CO word to be chosen by owner from options);
    same AlphaDog logo (angel dog) recoloured in a health green; favicon + home-screen icon + name shown on install;
    logo on login screen; login screen cool with catchy phrases explaining the app; all copy cool, modern,
    informal, appealing - never formal/boring.
30. (15:14) DECIDED: green = Esmeralda #107A57; name es-CO "AlphaDog - Salud" (en AlphaDog Health);
    login hero line: "Lo que la etiqueta no te dice, te lo decimos nosotros." Assets in brand/ (BRAND.md).

# Added 2026-12-18 to 2026-12-26 (owner). Appended from his chat messages on 2026-12-26.
## Data
31. Full nutrition facts and full ingredients for every product they apply to - "no exceptions, no excuses". Then every diet, allergy and condition filter applied to all.
32. No Gemini for reading label pictures: our own OCR/parsing (Claude's own power welcome, at scale). Gemini is for insight, ideas and a second opinion.
33. A blocked source is not a dead end: find the same data somewhere else. (Standing limit: never work around a block, captcha, 403 or robots rule.)
34. Scope includes cleaning, personal care, supplements/vitamins, pet food and pharmacy; same level of care as food; every category scored.
35. Run many things in parallel, always: as many OCR runs as safe, plus every other technique. "Forever work", never drop or stop a method, improve it. When a source goes flat (no growth), adjust it or find another.
36. Paid search keys run in parallel without repeating products or wasting queries.
37. Price data and price analysis (average, range, cheapest store) are a main differential.
38. Data must be sharp. Any apparent issue: mine a new picture or source. Suspect data is hidden and validated first. Failed items get a retry or another source; nothing left behind.
39. Every probe/source also collects pictures; save them with a trackable code.
40. Report growth as percentages (products, nutrition, ingredients, photos, sources) whenever asked; keep it tracked.
41. 2026-12-26: growth looked flat - adjust and improve to cover what is left; keep mining label photos for products still lacking ingredients/nutrition, in parallel with all other techniques; maximize everything; document and realign with all directives.
## App and business
42. Native iPhone app (SideStore, free Apple ID), not a wrapped web app; tested before he installs; updates reach the app by themselves.
43. Test build with no login for now; login comes next. No freemium gating in the test build.
44. "Better options" = very similar products (same type) and the healthiest.
45. Unknown or incomplete product: ask the user for photos of the nutrition table and ingredients.
46. Public launch idea: Colombia app stores, freemium; a full free month first, then measure and price (5 scans a day and photo-contribution credits were discussed).
47. Company: Flipping Magic LLC, flippingmagic.sales@gmail.com, phone +57 (321) 229-1565 (app only), customers' rights respected; no lawyer - disclaimers and agreements.
## Working rules
48. Chat in English. No extra spend beyond Cloudflare $5 and GitHub $4 (R2 photo storage approved). Check free budgets yourself.
49. If another chat is using the computer, stop and wait. Check it yourself; do not ask him.

# Compliance check, 2026-12-26 (open = not done)
| Directives | State |
|---|---|
| 1-3, 31 data coverage | In progress: 191,291 products; ingredients 29,769 (15.6%); nutrition 12,810 (6.7%) - far from "every product" |
| 4 photos on R2 | Done. Full backup on D: of the data: **open** |
| 5, 48 budgets | Held |
| 7, 27 continuous, research passes | Running; research 3-clean-pass tracker not finished |
| 9-19, 24-25, 28-30 app | Test build live (web + iPhone), 4 languages, scan, scoring, price, disclaimer; login off by his choice (43) |
| 20, 46 free/paid | Not built (future) |
| 21 recipes | Not built (future) |
| 32-36, 41 mining | Running: OCR, store pages, barcode-named pictures, galleries (probe), source scouting |
| 40 growth report | ext/docs/GROWTH.md last entry is 2026-12-23: **stale** |
| 46-47 consent and policy inside the app | **open** (needs his deploy approval) |

50. 2026-12-28: Gemini uses the free budget only, never paid. When the free budget is used up it stops. He may give a separate key later to control the budget (secret GEMINI_FREE_KEY, from a project without billing).
