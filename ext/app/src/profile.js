// Profile CRUD, health consent (Ley 1581/2012), family profiles (adults only; minors stay on device), account deletion (2 taps).
import { json, bad, HttpError, notFound, clientIp } from "./lib/http.js";
import { DIETS, ALLERGIES, INTOLERANCES, CONDITIONS, SEVERITIES } from "./profile_keys.js";
import { signToken, verifyToken, sha256Hex } from "./lib/crypto.js";
import { clearCookie } from "./lib/http.js";
import { COOKIE } from "./auth/session.js";

export const HEALTH_TEXT_VERSION = "health-2026-12-v1";
export const CONSENT_SCOPES = ["health", "sync", "research", "contact_email", "contact_push"];
const MAX_LIST = 80;

const uniq = (a) => [...new Set(a)];
function listOf(v, allowed, name) {
  if (v === undefined) return [];
  if (!Array.isArray(v) || v.length > MAX_LIST) throw bad("invalid_" + name);
  const out = uniq(v.map(String));
  for (const k of out) if (!allowed.has(k)) throw bad("unknown_key", k);
  return out;
}

/** Validates and normalises a profile object. Unknown keys are rejected so junk never reaches the DB. */
export function sanitizeProfile(p) {
  const allergies = [];
  if (p.allergies !== undefined) {
    if (!Array.isArray(p.allergies) || p.allergies.length > MAX_LIST) throw bad("invalid_allergies");
    for (const a of p.allergies) {
      const key = typeof a === "string" ? a : a?.key;
      const severity = typeof a === "string" ? "grave" : a?.severity || "grave";
      if (!ALLERGIES.has(key)) throw bad("unknown_key", String(key));
      if (!SEVERITIES.includes(severity)) throw bad("invalid_severity");
      if (!allergies.some((x) => x.key === key)) allergies.push({ key, severity });
    }
  }
  const custom = p.custom_avoid === undefined ? [] : p.custom_avoid;
  if (!Array.isArray(custom) || custom.length > 20) throw bad("invalid_custom_avoid");
  return {
    diets: listOf(p.diets, DIETS, "diets"),
    allergies,
    intolerances: listOf(p.intolerances, INTOLERANCES, "intolerances"),
    conditions: listOf(p.conditions, CONDITIONS, "conditions"),
    custom_avoid: uniq(custom.map((s) => String(s).trim().slice(0, 60)).filter((s) => s.length >= 3)),
    traces_matter: p.traces_matter !== false,
  };
}

export async function hasHealthConsent(sql, userId) {
  const [r] = await sql`select granted from cpdb.consents where user_id = ${userId} and scope = 'health' order by at desc, id desc limit 1`;
  return r?.granted === true;
}

export async function loadProfile(sql, userId) {
  const [row] = await sql`select diets, allergies, intolerances, conditions, custom_avoid, traces_matter, updated_at from cpdb.app_profiles where user_id = ${userId}`;
  const healthConsent = await hasHealthConsent(sql, userId);
  const profile = row ? { diets: row.diets || [], allergies: row.allergies || [], intolerances: row.intolerances || [], conditions: healthConsent ? row.conditions || [] : [],
    custom_avoid: row.custom_avoid || [], traces_matter: row.traces_matter !== false } : { diets: [], allergies: [], intolerances: [], conditions: [], custom_avoid: [], traces_matter: true };
  return { profile, healthConsent, updated_at: row?.updated_at || null };
}

export async function getProfile(ctx, user) {
  const r = await loadProfile(ctx.sql, user.userId);
  return json({ profile: r.profile, health_consent: r.healthConsent, updated_at: r.updated_at, text_version: HEALTH_TEXT_VERSION });
}

async function recordConsent(ctx, userId, scope, granted, textVersion, req) {
  await ctx.sql`insert into cpdb.consents (user_id, scope, granted, text_version, ip_hash) values (${userId}, ${scope}, ${granted}, ${textVersion}, ${(await sha256Hex(clientIp(req))).slice(0, 16)})`;
}

export async function putProfile(ctx, user, body, req) {
  const p = sanitizeProfile(body.profile ?? body);
  const consentNow = await hasHealthConsent(ctx.sql, user.userId);
  if (p.conditions.length) {
    // explicit, specific, separate consent: either already on record, or granted in this same request with the shown text version
    if (!consentNow) {
      if (body.health_consent?.granted === true && body.health_consent.text_version === HEALTH_TEXT_VERSION) await recordConsent(ctx, user.userId, "health", true, HEALTH_TEXT_VERSION, req);
      else throw new HttpError(409, "health_consent_required", "Para guardar condiciones de salud necesitamos tu autorización expresa (dato sensible, opcional).");
    }
  }
  await ctx.sql`insert into cpdb.app_profiles (user_id, diets, allergies, intolerances, conditions, custom_avoid, traces_matter, updated_at)
    values (${user.userId}, ${JSON.stringify(p.diets)}::text::jsonb, ${JSON.stringify(p.allergies)}::text::jsonb, ${JSON.stringify(p.intolerances)}::text::jsonb,
            ${JSON.stringify(p.conditions)}::text::jsonb, ${JSON.stringify(p.custom_avoid)}::text::jsonb, ${p.traces_matter}, now())
    on conflict (user_id) do update set diets = excluded.diets, allergies = excluded.allergies, intolerances = excluded.intolerances,
      conditions = excluded.conditions, custom_avoid = excluded.custom_avoid, traces_matter = excluded.traces_matter, updated_at = now()`;
  return json({ ok: true, profile: p });
}

export async function listConsents(ctx, user) {
  const rows = await ctx.sql`select distinct on (scope) scope, granted, text_version, at from cpdb.consents where user_id = ${user.userId} order by scope, at desc, id desc`;
  return json({ consents: rows, health_text_version: HEALTH_TEXT_VERSION });
}

/** One specific consent per purpose, revocable in one tap. Revoking "health" deletes the stored conditions. */
export async function setConsent(ctx, user, body, req) {
  const scope = String(body.scope || "");
  if (!CONSENT_SCOPES.includes(scope)) throw bad("invalid_scope");
  if (typeof body.granted !== "boolean") throw bad("invalid_granted");
  const textVersion = String(body.text_version || "").slice(0, 60);
  if (body.granted && !textVersion) throw bad("text_version_required");
  if (body.granted && scope === "health" && textVersion !== HEALTH_TEXT_VERSION) throw bad("stale_text_version");
  await recordConsent(ctx, user.userId, scope, body.granted, textVersion || "revoked", req);
  if (scope === "health" && !body.granted) {
    await ctx.sql`update cpdb.app_profiles set conditions = '[]'::jsonb, updated_at = now() where user_id = ${user.userId}`;
    await ctx.sql`update cpdb.family_profiles set profile = profile - 'conditions' where user_id = ${user.userId}`;
  }
  return json({ ok: true, scope, granted: body.granted, conditions_deleted: scope === "health" && !body.granted });
}

// ---------------------------------------------------------------- family profiles (adults only server-side)
export async function listFamily(ctx, user) {
  const rows = await ctx.sql`select id, label, profile, created_at from cpdb.family_profiles where user_id = ${user.userId} order by created_at`;
  return json({ family: rows });
}
function assertAdultFamily(body) {
  if (body.is_minor === true || (Number.isFinite(body.age) && body.age < 18) || body.adult_confirmed !== true) {
    throw new HttpError(422, "minor_on_device_only", "Los perfiles de menores se guardan solo en este dispositivo.");
  }
}
export async function createFamily(ctx, user, body) {
  assertAdultFamily(body);
  const label = String(body.label || "").trim().slice(0, 40);
  if (!label) throw bad("label_required");
  const [{ n }] = await ctx.sql`select count(*)::int as n from cpdb.family_profiles where user_id = ${user.userId}`;
  if (n >= 8) throw new HttpError(409, "family_limit");
  const p = sanitizeProfile(body.profile || {});
  if (p.conditions.length && !(await hasHealthConsent(ctx.sql, user.userId))) throw new HttpError(409, "health_consent_required");
  const [r] = await ctx.sql`insert into cpdb.family_profiles (user_id, label, profile) values (${user.userId}, ${label}, ${JSON.stringify(p)}::text::jsonb) returning id`;
  return json({ ok: true, id: r.id }, 201);
}
export async function updateFamily(ctx, user, id, body) {
  assertAdultFamily(body);
  const p = sanitizeProfile(body.profile || {});
  if (p.conditions.length && !(await hasHealthConsent(ctx.sql, user.userId))) throw new HttpError(409, "health_consent_required");
  const label = body.label === undefined ? null : String(body.label).trim().slice(0, 40);
  const r = await ctx.sql`update cpdb.family_profiles set profile = ${JSON.stringify(p)}::text::jsonb, label = coalesce(${label}, label) where id = ${id} and user_id = ${user.userId} returning id`;
  if (!r.length) throw notFound();
  return json({ ok: true });
}
export async function deleteFamily(ctx, user, id) {
  const r = await ctx.sql`delete from cpdb.family_profiles where id = ${id} and user_id = ${user.userId} returning id`;
  if (!r.length) throw notFound();
  return json({ ok: true });
}

// ---------------------------------------------------------------- account deletion: tap 1 asks, tap 2 confirms
export async function deleteRequest(ctx, user) {
  const token = await signToken(ctx.env.SESSION_SECRET, { u: user.userId, a: "delete" }, 120);
  return json({ confirm_token: token, expires_in: 120, message: "Se borrará tu cuenta, perfil, historial y sesiones. No se puede deshacer." });
}
export async function deleteConfirm(ctx, user, body) {
  const t = await verifyToken(ctx.env.SESSION_SECRET, body.confirm_token);
  if (!t || t.a !== "delete" || t.u !== user.userId) throw new HttpError(400, "bad_confirm_token");
  const hash = (await sha256Hex(`${user.userId}|${ctx.env.SESSION_SECRET}`)).slice(0, 32);
  if (user.email) await ctx.sql`delete from cpdb.email_codes where email = ${user.email}`;
  await ctx.sql`delete from cpdb.users where id = ${user.userId}`;     // cascades: sessions, identities, passkeys, profiles, family, consents
  await ctx.sql`insert into cpdb.deletion_log (user_hash) values (${hash})`;
  return json({ ok: true, deleted: true }, 200, { "set-cookie": clearCookie(COOKIE) });
}

export async function exportData(ctx, user) {
  const [u] = await ctx.sql`select email, created_at, adult_confirmed_at from cpdb.users where id = ${user.userId}`;
  const pr = await loadProfile(ctx.sql, user.userId);
  const consents = await ctx.sql`select scope, granted, text_version, at from cpdb.consents where user_id = ${user.userId} order by at`;
  const family = await ctx.sql`select label, profile from cpdb.family_profiles where user_id = ${user.userId}`;
  return json({ account: u, profile: pr.profile, consents, family });
}
