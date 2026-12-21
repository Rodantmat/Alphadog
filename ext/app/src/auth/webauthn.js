// Own WebAuthn (passkeys) implementation on Workers: attestation "none" policy, ES256 (-7) and RS256 (-257), discoverable credentials,
// user verification required at sign-in. Challenges are single-use rows in cpdb.auth_challenges.
import { json, bad, HttpError, notFound } from "../lib/http.js";
import { randomToken, b64u, fromB64u, sha256, timingSafeEqual } from "../lib/crypto.js";
import { decodeCbor, decodeFirst } from "./cbor.js";
import { createSession } from "./session.js";

export const RP_NAME = "AlphaDog Salud";
const FLAG_UP = 0x01, FLAG_UV = 0x04, FLAG_AT = 0x40;

export const rpIdOf = (env) => env.RP_ID || new URL(env.APP_ORIGIN).hostname;
const originsOf = (env) => (env.ALLOWED_ORIGINS || env.APP_ORIGIN || "").split(",").map((s) => s.trim()).filter(Boolean);

function parseClientData(b64, type, expectedChallenge, env) {
  let cd;
  try { cd = JSON.parse(new TextDecoder().decode(fromB64u(b64))); } catch { throw bad("bad_client_data"); }
  if (cd.type !== type) throw bad("bad_client_data_type");
  if (cd.challenge !== expectedChallenge) throw bad("bad_challenge");
  if (!originsOf(env).includes(cd.origin)) throw bad("bad_origin");
  if (cd.crossOrigin === true) throw bad("cross_origin");
  return cd;
}

export function parseAuthData(ad) {
  if (ad.length < 37) throw bad("bad_auth_data");
  const out = { rpIdHash: ad.slice(0, 32), flags: ad[32], signCount: new DataView(ad.buffer, ad.byteOffset + 33, 4).getUint32(0), rest: ad.slice(37) };
  return out;
}

async function putChallenge(sql, kind, userId, extra = null) {
  const id = randomToken(24), challenge = randomToken(32);
  await sql`insert into cpdb.auth_challenges (id, kind, value, user_id, extra, expires_at)
    values (${id}, ${kind}, ${challenge}, ${userId}, ${extra ? JSON.stringify(extra) : null}::text::jsonb, now() + interval '5 minutes')`;
  return { id, challenge };
}
async function takeChallenge(sql, kind, id) {
  const [r] = await sql`delete from cpdb.auth_challenges where id = ${String(id || "")} and kind = ${kind} and expires_at > now() returning value, user_id`;
  if (!r) throw bad("challenge_expired");
  return r;
}

// ---------------------------------------------------------------- registration
export async function registerOptions(ctx, user) {
  const [u] = await ctx.sql`select id, email, webauthn_handle from cpdb.users where id = ${user.userId}`;
  const existing = await ctx.sql`select credential_id, transports from cpdb.passkeys where user_id = ${user.userId}`;
  const { id, challenge } = await putChallenge(ctx.sql, "webauthn_reg", user.userId);
  return json({
    challengeId: id,
    publicKey: {
      challenge, rp: { id: rpIdOf(ctx.env), name: RP_NAME },
      user: { id: u.webauthn_handle, name: u.email, displayName: u.email },
      pubKeyCredParams: [{ type: "public-key", alg: -7 }, { type: "public-key", alg: -257 }],
      authenticatorSelection: { residentKey: "required", requireResidentKey: true, userVerification: "preferred" },
      attestation: "none", timeout: 60000,
      excludeCredentials: existing.map((c) => ({ type: "public-key", id: c.credential_id, transports: c.transports || undefined })),
    },
  });
}

export async function registerVerify(ctx, user, body) {
  const ch = await takeChallenge(ctx.sql, "webauthn_reg", body.challengeId);
  if (ch.user_id !== user.userId) throw bad("challenge_mismatch");
  const cred = body.credential || {};
  parseClientData(cred.response?.clientDataJSON, "webauthn.create", ch.value, ctx.env);
  let att;
  try { att = decodeCbor(fromB64u(cred.response?.attestationObject)); } catch { throw bad("bad_attestation"); }
  const authData = att instanceof Map ? att.get("authData") : null;
  if (!(authData instanceof Uint8Array)) throw bad("bad_attestation");
  const ad = parseAuthData(authData);
  if (!timingSafeEqual(ad.rpIdHash, await sha256(rpIdOf(ctx.env)))) throw bad("bad_rp");
  if (!(ad.flags & FLAG_UP) || !(ad.flags & FLAG_AT)) throw bad("bad_flags");
  const idLen = (ad.rest[16] << 8) | ad.rest[17];
  const credId = ad.rest.slice(18, 18 + idLen);
  const { value: cose, length } = decodeFirst(ad.rest.slice(18 + idLen));
  void length;
  const alg = cose.get(3);
  if (alg === -7) { if (cose.get(1) !== 2 || cose.get(-1) !== 1 || !cose.get(-2) || !cose.get(-3)) throw bad("unsupported_key"); }
  else if (alg === -257) { if (cose.get(1) !== 3 || !cose.get(-1) || !cose.get(-2)) throw bad("unsupported_key"); }
  else throw bad("unsupported_alg");
  const credIdB64 = b64u(credId);
  if (cred.id && cred.id !== credIdB64) throw bad("credential_id_mismatch");
  const pub = ad.rest.slice(18 + idLen, 18 + idLen + length);
  const label = String(body.label || "").slice(0, 60) || null;
  try {
    await ctx.sql`insert into cpdb.passkeys (user_id, credential_id, public_key, alg, sign_count, transports, label)
      values (${user.userId}, ${credIdB64}, ${b64u(pub)}, ${alg}, ${ad.signCount}, ${JSON.stringify(cred.response?.transports || null)}::text::jsonb, ${label})`;
  } catch (e) { if (String(e?.code) === "23505") throw new HttpError(409, "passkey_exists"); throw e; }
  return json({ ok: true, credential_id: credIdB64 });
}

// ---------------------------------------------------------------- authentication
export async function loginOptions(ctx) {
  const { id, challenge } = await putChallenge(ctx.sql, "webauthn_auth", null);
  return json({ challengeId: id, publicKey: { challenge, rpId: rpIdOf(ctx.env), allowCredentials: [], userVerification: "required", timeout: 60000 } });
}

async function importPublicKey(alg, pubB64) {
  const cose = decodeCbor(fromB64u(pubB64));
  if (alg === -7) {
    const jwk = { kty: "EC", crv: "P-256", x: b64u(cose.get(-2)), y: b64u(cose.get(-3)), ext: true };
    return crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
  }
  const jwk = { kty: "RSA", n: b64u(cose.get(-1)), e: b64u(cose.get(-2)), alg: "RS256", ext: true };
  return crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
}

/** ECDSA DER signature -> raw r||s (64 bytes) for WebCrypto. */
export function derToRaw(der) {
  let p = 2; if (der[1] & 0x80) p = 2 + (der[1] & 0x7f);
  const read = () => { if (der[p++] !== 0x02) throw bad("bad_signature"); let len = der[p++]; let v = der.slice(p, p + len); p += len; while (v.length > 32 && v[0] === 0) v = v.slice(1); const out = new Uint8Array(32); out.set(v, 32 - v.length); return out; };
  const r = read(), s = read();
  const raw = new Uint8Array(64); raw.set(r, 0); raw.set(s, 32); return raw;
}

export async function loginVerify(ctx, body, req) {
  const ch = await takeChallenge(ctx.sql, "webauthn_auth", body.challengeId);
  const cred = body.credential || {};
  const credId = String(cred.id || "");
  const [pk] = await ctx.sql`select p.id, p.user_id, p.public_key, p.alg, p.sign_count, u.webauthn_handle from cpdb.passkeys p join cpdb.users u on u.id = p.user_id where p.credential_id = ${credId}`;
  if (!pk) throw new HttpError(401, "unknown_credential");
  const cd = parseClientData(cred.response?.clientDataJSON, "webauthn.get", ch.value, ctx.env);
  void cd;
  const authData = fromB64u(cred.response?.authenticatorData || "");
  const ad = parseAuthData(authData);
  if (!timingSafeEqual(ad.rpIdHash, await sha256(rpIdOf(ctx.env)))) throw bad("bad_rp");
  if (!(ad.flags & FLAG_UP) || !(ad.flags & FLAG_UV)) throw new HttpError(401, "user_verification_required");
  const uh = cred.response?.userHandle;
  if (uh && uh !== pk.webauthn_handle) throw new HttpError(401, "user_mismatch");
  const clientHash = await sha256(fromB64u(cred.response.clientDataJSON));
  const signed = new Uint8Array(authData.length + 32); signed.set(authData); signed.set(clientHash, authData.length);
  const key = await importPublicKey(pk.alg, pk.public_key);
  const sig = fromB64u(cred.response?.signature || "");
  const ok = pk.alg === -7
    ? await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, sig.length === 64 ? sig : derToRaw(sig), signed)
    : await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, sig, signed);
  if (!ok) throw new HttpError(401, "bad_signature");
  const prev = Number(pk.sign_count);
  if ((ad.signCount !== 0 || prev !== 0) && ad.signCount <= prev) throw new HttpError(401, "cloned_credential");
  await ctx.sql`update cpdb.passkeys set sign_count = ${ad.signCount}, last_used_at = now() where id = ${pk.id}`;
  const s = await createSession(ctx.sql, pk.user_id, req, "passkey");
  return json({ ok: true }, 200, { "set-cookie": s.cookie });
}

// ---------------------------------------------------------------- management
export async function listPasskeys(ctx, user) {
  const rows = await ctx.sql`select id, credential_id, label, created_at, last_used_at from cpdb.passkeys where user_id = ${user.userId} order by created_at`;
  return json({ passkeys: rows, accepted_credential_ids: rows.map((r) => r.credential_id), rp_id: rpIdOf(ctx.env) });   // for Signal API allAcceptedCredentials
}
export async function deletePasskey(ctx, user, id) {
  const r = await ctx.sql`delete from cpdb.passkeys where id = ${id} and user_id = ${user.userId} returning id`;
  if (!r.length) throw notFound();
  return json({ ok: true });
}
