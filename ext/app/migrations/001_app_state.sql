-- AlphaDog Salud app state (schema cpdb). NOT executed by this repo's tooling: review, then apply with psql.
-- Idempotent: safe to re-run. Existing cpdb.user_profiles / profile_warnings are left untouched (the app uses cpdb.app_profiles).
create schema if not exists cpdb;

create table if not exists cpdb.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,                       -- lower-cased; null only if deleted-in-progress
  email_verified_at timestamptz,
  adult_confirmed_at timestamptz,          -- "Eres mayor de 18" (no accounts for minors, Decreto 1377 art. 12)
  webauthn_handle text not null,           -- random 32 bytes, base64url (never the user id / email)
  locale text default 'es-CO',
  created_at timestamptz not null default now(),
  last_login_at timestamptz
);

create table if not exists cpdb.user_identities (
  provider text not null,                  -- 'google'
  subject text not null,
  user_id uuid not null references cpdb.users(id) on delete cascade,
  email text,
  created_at timestamptz not null default now(),
  primary key (provider, subject)
);
create index if not exists user_identities_user on cpdb.user_identities(user_id);

create table if not exists cpdb.sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references cpdb.users(id) on delete cascade,
  token_hash text not null unique,         -- sha256(token); the token itself only lives in the HttpOnly cookie
  created_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  expires_at timestamptz not null,
  user_agent text,
  method text                              -- email | google | passkey
);
create index if not exists sessions_user on cpdb.sessions(user_id);
create index if not exists sessions_expires on cpdb.sessions(expires_at);

create table if not exists cpdb.email_codes (
  id bigserial primary key,
  email text not null,
  code_hash text not null,                 -- hmac(secret, email|code)
  over18 boolean not null default false,
  attempts int not null default 0,
  expires_at timestamptz not null,
  consumed_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists email_codes_email on cpdb.email_codes(email, created_at desc);

create table if not exists cpdb.passkeys (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references cpdb.users(id) on delete cascade,
  credential_id text not null unique,      -- base64url
  public_key text not null,                -- COSE key bytes, base64url
  alg int not null,                        -- -7 ES256 | -257 RS256
  sign_count bigint not null default 0,
  transports jsonb,
  label text,
  created_at timestamptz not null default now(),
  last_used_at timestamptz
);
create index if not exists passkeys_user on cpdb.passkeys(user_id);

-- one-shot challenges: webauthn, google nonce/state, ...
create table if not exists cpdb.auth_challenges (
  id text primary key,
  kind text not null,
  value text not null,
  user_id uuid,
  extra jsonb,
  expires_at timestamptz not null
);
create index if not exists auth_challenges_exp on cpdb.auth_challenges(expires_at);

-- profile: allergies carry severity; conditions only with health consent (Ley 1581/2012, sensitive data)
create table if not exists cpdb.app_profiles (
  user_id uuid primary key references cpdb.users(id) on delete cascade,
  diets jsonb not null default '[]',
  allergies jsonb not null default '[]',   -- [{key:'al_milk', severity:'grave'|'intolerancia'|'preferencia'}]
  intolerances jsonb not null default '[]',
  conditions jsonb not null default '[]',
  custom_avoid jsonb not null default '[]',-- free-text ingredients to avoid
  traces_matter boolean not null default true,
  updated_at timestamptz not null default now()
);

create table if not exists cpdb.family_profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references cpdb.users(id) on delete cascade,
  label text not null,
  profile jsonb not null default '{}',     -- adults only; minors stay on the device
  created_at timestamptz not null default now()
);
create index if not exists family_profiles_user on cpdb.family_profiles(user_id);

-- consent log: one row per decision, never updated (history is evidence)
create table if not exists cpdb.consents (
  id bigserial primary key,
  user_id uuid not null references cpdb.users(id) on delete cascade,
  scope text not null,                     -- health | sync | research | contact_email | contact_push
  granted boolean not null,
  text_version text not null,
  at timestamptz not null default now(),
  ip_hash text
);
create index if not exists consents_user_scope on cpdb.consents(user_id, scope, at desc);

-- minimal accountability record after deletion (no personal data)
create table if not exists cpdb.deletion_log (
  id bigserial primary key,
  user_hash text not null,
  deleted_at timestamptz not null default now()
);

create table if not exists cpdb.scan_misses (
  ean text primary key,
  n int not null default 1,
  first_seen timestamptz not null default now(),
  last_seen timestamptz not null default now(),
  note text,
  status text not null default 'new'       -- new | ocr_queued | resolved | rejected
);

create table if not exists cpdb.rate_limits (
  k text primary key,
  n int not null,
  expires_at timestamptz not null
);
create index if not exists rate_limits_exp on cpdb.rate_limits(expires_at);

-- housekeeping (run from a scheduled GitHub Action, not the Worker):
--   delete from cpdb.rate_limits where expires_at < now();
--   delete from cpdb.auth_challenges where expires_at < now();
--   delete from cpdb.email_codes where expires_at < now() - interval '1 day';
--   delete from cpdb.sessions where expires_at < now();

-- helpful read indexes for the API (check first with \d; skip those that already exist)
create index if not exists listings_ean_idx on cpdb.listings(ean);
create index if not exists products_category_idx on cpdb.products(category);
create index if not exists price_obs_ean_idx on cpdb.price_obs(ean);
create index if not exists alert_matches_ean_idx on cpdb.alert_matches(ean);
