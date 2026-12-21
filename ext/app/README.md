# AlphaDog Salud - backend (Cloudflare Worker)

Worker `alphadog-salud`: JSON API under `/api/*` + R2 thumbnails under `/thumb/*`; the PWA in `public/` is served as static assets.
Plain JS modules, one dependency (`postgres`), no secrets in code. Stays inside the Cloudflare $5 plan (no KV/D1/Queues/Durable Objects used;
rate limits live in Postgres; bundle is about 153 KB gzipped (636 KB raw; care/clean KBs and supplement tables included)).

```
npm install
npm test                 # vitest, 141 tests, DB mocked
npx wrangler dev         # needs .dev.vars (see below) and a Hyperdrive/Postgres reachable from your machine
npx wrangler deploy --dry-run --outdir /tmp/out   # bundle check only
```

## Bindings (wrangler.toml)
| Binding | Type | Use |
|---|---|---|
| `HYPERDRIVE` | Hyperdrive | Postgres (DigitalOcean), schema `cpdb`. Already in wrangler.toml (id `f6c6e778...`). |
| `THUMBS` | R2 bucket `cpdb-thumbs` | 160/320 px WebP thumbnails (4th image fallback), served at `/thumb/<key>`. |
| `ASSETS` | static assets | `public/` (PWA shell). `/api/*` and `/thumb/*` run the Worker first. |

## Variables (plain, in wrangler.toml `[vars]`)
- `APP_ORIGIN` **(required, owner must set)**: exact public origin, e.g. `https://salud.alphadog.app`. Used for cookies, WebAuthn origin/RP ID, Google redirect URI, CSRF/CORS allow-list.
- `MAIL_PROVIDER`: `resend` (default) | `gmail` | `log` (dev only, nothing is sent).
- `RP_ID` (optional): WebAuthn RP ID if it is not the hostname of `APP_ORIGIN`. Changing it later orphans every passkey.
- `ALLOWED_ORIGINS` (optional): comma list of extra origins (local dev, native shell).

## Secrets (`wrangler secret put NAME`; for local dev put them in `.dev.vars`, which is git-ignored)
| Secret | Needed for |
|---|---|
| `SESSION_SECRET` | HMAC for email codes and the account-delete confirm token. 32+ random bytes (`openssl rand -base64 48`). **Required.** |
| `GOOGLE_CLIENT_ID` | Google sign-in (GIS/FedCM and redirect). **Owner input: create an OAuth Web client in Google Cloud Console.** Authorised JS origin = `APP_ORIGIN`; redirect URI = `APP_ORIGIN/api/auth/google/callback`. Until set, Google endpoints answer 503 `google_not_configured`. |
| `GOOGLE_CLIENT_SECRET` | Only for the redirect flow (iOS Safari). |
| `RESEND_API_KEY`, `MAIL_FROM` | Email codes via Resend (needs a verified sending domain). |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, `MAIL_FROM` | Alternative: send through the Gmail API (`gmail.send` scope refresh token). |

## Database
Migration `migrations/001_app_state.sql` (NOT executed by anything here; review, then `psql -f`). It creates only new `cpdb` tables:
`users, user_identities, sessions, email_codes, passkeys, auth_challenges, app_profiles, family_profiles, consents, deletion_log, scan_misses, rate_limits`
plus 4 read indexes (`listings(ean)`, `products(category)`, `price_obs(ean)`, `alert_matches(ean)`; check what exists first).
Existing tables read (SELECT only): `products, product_flags, seals_final, listings, price_obs, price_summary, alert_matches, invima_alerts, profile_options`.
The older `cpdb.user_profiles` / `profile_warnings()` are not used; the app has `app_profiles` (jsonb, allergy severity, consent-gated conditions).
Postgres arrays are read via `to_jsonb(...)` because the client runs with `fetch_types:false`.
Housekeeping SQL (expired rate limits/challenges/codes/sessions) is at the end of the migration; run it from a scheduled GitHub Action.

## Endpoints
| Method + path | Auth | Purpose |
|---|---|---|
| `GET /api/health` | - | liveness |
| `GET /api/product/:ean` (alias `/api/p/:ean`) | optional | product, score (engine router), verdict, personal flags (if signed in), seals (computed vs printed), price block (PUM, 7/14-day freshness, closed chains hidden), stores, nutrition, ingredients + additives, INVIMA alerts, learn-more refs |
| `POST /api/product/:ean/fit` | - | guest personal layer: body `{profile, health_consent}`, nothing stored |
| `GET /api/search?q=` | - | name/brand or barcode search |
| `GET /api/alternatives/:ean?mode=easy\|score` (alias `/api/alt/:ean`) | optional | 2 similar + 1 "mas saludable aun"; hard allergy/celiac/diet filters; priority-nutrient guard |
| `POST /api/scan-miss` | - | unknown barcode queue `{ean, note?}` |
| `GET /api/profile-options` | - | option lists for settings |
| `POST /api/auth/email/start`, `/verify` | - | 6-digit email code (10 min, 5 attempts, hashed with HMAC) |
| `GET /api/auth/google/nonce`, `POST /api/auth/google` | - | GIS/FedCM ID-token sign-in with single-use nonce |
| `GET /api/auth/google/start`, `/callback` | - | redirect flow for iOS Safari |
| `POST /api/auth/passkey/login/options`, `/login/verify` | - | discoverable passkey sign-in (UV required, counter check) |
| `POST /api/auth/passkey/register/options`, `/register/verify`; `GET /api/auth/passkeys`; `DELETE /api/auth/passkeys/:id` | session | own WebAuthn (ES256 + RS256, attestation none); list returns ids for the Signal API |
| `POST /api/auth/logout`; `GET /api/auth/sessions`; `DELETE /api/auth/sessions/:id` | session | active sessions |
| `GET /api/me`, `GET/PUT /api/me/profile`, `GET/POST /api/me/consents`, `GET/POST /api/me/family`, `PUT/DELETE /api/me/family/:id`, `GET /api/me/export` | session | profile + consent + family (adults only) + export |
| `POST /api/me/delete-request` then `POST /api/me/delete` | session | account deletion in 2 taps (signed 2-minute confirm token) |
| `GET /thumb/:key` | - | R2 thumbnail, immutable cache |

Errors are `{error: code, detail?}`; internals are never returned. New users must send `over18: true` (no accounts for minors).

## Scoring engine
`src/scoring/food.js` is a port of `scoring/score_food_cal.py` (v1-cal1). Tables are exported from the Python file (`npm run gen:food-data`), and
`test/golden_food.json` (600 products from `work/calib_sample.jsonl`, regenerate with `npm run gen:golden`) must match Python exactly (score, parts, caps, reasons, confidence).
`src/scoring/index.js` routes by `product_flags.domain`; `registerScorer("care" | "clean" | "supp", fn)` plugs the other models in later.
Until then those domains return band "Sin datos" with an explanatory reason (never an invented score).
`score_food_cal2.py` (calibration run 2) is newer than the version the task named; porting it is a table/branch refresh plus regenerating the golden file.

## Security notes
- Session: random 32-byte token in `__Host-sid` (HttpOnly, Secure, SameSite=Lax, 30-day rolling); only its SHA-256 is stored.
- CSRF: allowed `Origin` required on unsafe methods (or JSON / `X-Requested-With` when Origin is absent). CORS only for `APP_ORIGIN`/`ALLOWED_ORIGINS`.
- Rate limits: per-IP memory limiter on every API call, Postgres fixed-window counters on auth, fit and scan-miss (auth fails closed).
  Add one Cloudflare WAF rate-limiting rule on `/api/auth/*` as the real flood control (free plan allows one).
- Health data: `conditions` are stored and evaluated only while a `health` consent row (text version `health-2026-12-v1`) is the latest decision; revoking deletes them. Consent rows are append-only.
- No health data or profile in URLs or logs; guests send their profile in a POST body.

## Scoring engines (score router)
`src/scoring/index.js` routes by what the product is (`route.js`: name/category rules, `looksLikeSupplement`, nutrition table present or not); `product_flags.domain` is only a hint.
food/drink = `food.js` (port of `scoring/score_food_cal3.py`, tables in `food_data.json`), personal care = `care.js` (+`care_kb.json`, `care_data.json`),
cleaning = `clean.js` (+`clean_kb.json`), supplements and the medicine information card (band "Informacion", never a score) = `supp.js` (+`supp_data.json`).
Regenerate tables: `python3 tools/export_food_data.py`, `python3 tools/export_scoring_data.py`; goldens: `python3 tools/gen_golden.py` (food, 600 seeded rows of work/calib_sample.jsonl),
`python3 tools/gen_golden_nonfood.py` (care/clean/supp from the cached real DB rows `test/rows_*.json`, pulled with SELECT).
Ties/alternatives: `rankKey`/`sortKey`/`isBetterAlternative` in `food.js` (strictly higher score, or same score with >= 3 more pre-cap points).
