// Google sign-in. (1) GIS / FedCM: the browser gets an ID token and POSTs it to /api/auth/google (server-issued single-use nonce).
// (2) Redirect (iOS Safari before install): /api/auth/google/start -> Google -> /api/auth/google/callback (authorization code + client secret).
import { json, bad, HttpError, parseCookies, setCookie, clearCookie } from "../lib/http.js";
import { randomToken, b64u, fromB64u, utf8 } from "../lib/crypto.js";
import { createSession } from "./session.js";

const JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs";
let jwksCache = { at: 0, keys: null };

async function getJwks(fetchFn) {
  if (jwksCache.keys && Date.now() - jwksCache.at < 3600_000) return jwksCache.keys;
  const r = await fetchFn(JWKS_URL);
  if (!r.ok) throw new HttpError(502, "google_unavailable");
  jwksCache = { at: Date.now(), keys: (await r.json()).keys };
  return jwksCache.keys;
}
export const _resetJwksCache = () => { jwksCache = { at: 0, keys: null }; };

export async function verifyGoogleIdToken(idToken, { clientId, nonce, fetchFn = fetch, now = Date.now() }) {
  if (!clientId) throw new HttpError(503, "google_not_configured");
  const parts = String(idToken || "").split(".");
  if (parts.length !== 3) throw bad("invalid_token");
  let header, claims;
  try { header = JSON.parse(new TextDecoder().decode(fromB64u(parts[0]))); claims = JSON.parse(new TextDecoder().decode(fromB64u(parts[1]))); } catch { throw bad("invalid_token"); }
  if (header.alg !== "RS256") throw bad("invalid_token");
  const jwk = (await getJwks(fetchFn)).find((k) => k.kid === header.kid);
  if (!jwk) throw bad("invalid_token");
  const key = await crypto.subtle.importKey("jwk", { ...jwk, alg: "RS256", ext: true }, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const okSig = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, fromB64u(parts[2]), utf8(`${parts[0]}.${parts[1]}`));
  if (!okSig) throw bad("invalid_token");
  const sec = Math.floor(now / 1000);
  if (!["accounts.google.com", "https://accounts.google.com"].includes(claims.iss)) throw bad("invalid_token");
  if (claims.aud !== clientId) throw bad("invalid_token");
  if (!(claims.exp > sec - 60) || (claims.iat && claims.iat > sec + 300)) throw bad("token_expired");
  if (!claims.sub || !claims.email || !(claims.email_verified === true || claims.email_verified === "true")) throw bad("email_not_verified");
  if (nonce !== undefined && claims.nonce !== nonce) throw bad("bad_nonce");
  return { sub: claims.sub, email: String(claims.email).toLowerCase(), name: claims.name || null };
}

async function putChallenge(sql, kind, value, ttlMin, extra = null) {
  const id = randomToken(24);
  await sql`insert into cpdb.auth_challenges (id, kind, value, extra, expires_at) values (${id}, ${kind}, ${value}, ${extra ? JSON.stringify(extra) : null}::text::jsonb, now() + ${ttlMin} * interval '1 minute')`;
  return id;
}
async function takeChallenge(sql, kind, id) {
  const [r] = await sql`delete from cpdb.auth_challenges where id = ${id} and kind = ${kind} and expires_at > now() returning value, extra`;
  return r || null;
}

/** Find or create the user for a verified Google identity. New users must confirm age. */
export async function signInWithGoogleIdentity(ctx, ident, over18, req) {
  let [link] = await ctx.sql`select user_id from cpdb.user_identities where provider = 'google' and subject = ${ident.sub}`;
  let userId = link?.user_id, created = false;
  if (!userId) {
    const [byMail] = await ctx.sql`select id from cpdb.users where email = ${ident.email}`;
    if (byMail) userId = byMail.id;
    else {
      if (!over18) throw new HttpError(400, "age_required", "¿Eres mayor de 18? Confírmalo para crear tu cuenta.");
      [{ id: userId }] = await ctx.sql`insert into cpdb.users (email, email_verified_at, adult_confirmed_at, webauthn_handle) values (${ident.email}, now(), now(), ${randomToken(32)}) returning id`;
      created = true;
    }
    await ctx.sql`insert into cpdb.user_identities (provider, subject, user_id, email) values ('google', ${ident.sub}, ${userId}, ${ident.email}) on conflict do nothing`;
  }
  const s = await createSession(ctx.sql, userId, req, "google");
  return { cookie: s.cookie, created };
}

export async function googleNonce(ctx) {
  return json({ nonce: await putChallenge(ctx.sql, "google_nonce", "1", 10), client_id: ctx.env.GOOGLE_CLIENT_ID || null });
}

export async function googleCredential(ctx, body, req, fetchFn = fetch) {
  const nonce = String(body.nonce || "");
  if (!(await takeChallenge(ctx.sql, "google_nonce", nonce))) throw bad("bad_nonce");
  const ident = await verifyGoogleIdToken(body.credential, { clientId: ctx.env.GOOGLE_CLIENT_ID, nonce, fetchFn });
  const r = await signInWithGoogleIdentity(ctx, ident, body.over18 === true, req);
  return json({ ok: true, new_user: r.created, offer_passkey: true }, 200, { "set-cookie": r.cookie });
}

export async function googleStart(ctx, url) {
  const { GOOGLE_CLIENT_ID, APP_ORIGIN } = ctx.env;
  if (!GOOGLE_CLIENT_ID) throw new HttpError(503, "google_not_configured");
  const over18 = url.searchParams.get("over18") === "1";
  const state = randomToken(24), nonce = randomToken(24);
  await ctx.sql`insert into cpdb.auth_challenges (id, kind, value, extra, expires_at) values (${state}, 'google_state', ${nonce}, ${JSON.stringify({ over18 })}::text::jsonb, now() + interval '10 minutes')`;
  const q = new URLSearchParams({ client_id: GOOGLE_CLIENT_ID, redirect_uri: `${APP_ORIGIN}/api/auth/google/callback`, response_type: "code", scope: "openid email profile", state, nonce, prompt: "select_account" });
  return new Response(null, { status: 302, headers: { location: `https://accounts.google.com/o/oauth2/v2/auth?${q}`, "set-cookie": setCookie("__Host-gstate", state, { maxAge: 600 }), "cache-control": "no-store" } });
}

export async function googleCallback(ctx, url, req, fetchFn = fetch) {
  const { GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, APP_ORIGIN } = ctx.env;
  if (!GOOGLE_CLIENT_ID || !GOOGLE_CLIENT_SECRET) throw new HttpError(503, "google_not_configured");
  const state = url.searchParams.get("state") || "", code = url.searchParams.get("code");
  if (!code || parseCookies(req)["__Host-gstate"] !== state) throw bad("bad_state");   // binds the flow to this browser (login-CSRF)
  const ch = await takeChallenge(ctx.sql, "google_state", state);
  if (!ch) throw bad("bad_state");
  const tr = await fetchFn("https://oauth2.googleapis.com/token", {
    method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ code, client_id: GOOGLE_CLIENT_ID, client_secret: GOOGLE_CLIENT_SECRET, redirect_uri: `${APP_ORIGIN}/api/auth/google/callback`, grant_type: "authorization_code" }),
  });
  if (!tr.ok) throw new HttpError(502, "google_exchange_failed");
  const { id_token } = await tr.json();
  const ident = await verifyGoogleIdToken(id_token, { clientId: GOOGLE_CLIENT_ID, nonce: ch.value, fetchFn });
  const r = await signInWithGoogleIdentity(ctx, ident, Boolean(ch.extra?.over18), req);
  const h = new Headers({ location: "/?source=pwa&login=google", "cache-control": "no-store" });
  h.append("set-cookie", r.cookie); h.append("set-cookie", clearCookie("__Host-gstate"));
  return new Response(null, { status: 302, headers: h });
}
void b64u; void json;
