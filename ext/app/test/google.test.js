import { describe, it, expect, beforeEach } from "vitest";
import { createHandler } from "../src/router.js";
import { verifyGoogleIdToken, _resetJwksCache } from "../src/auth/google.js";
import { b64u, utf8 } from "../src/lib/crypto.js";
import { ENV, req } from "./helpers.js";
import { authDb, cookieOf } from "./authdb.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

const CID = ENV.GOOGLE_CLIENT_ID;
let keys, jwk;
async function setupKeys() {
  keys = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
  jwk = { ...(await crypto.subtle.exportKey("jwk", keys.publicKey)), kid: "k1", use: "sig", alg: "RS256" };
}
async function makeToken(claims, { kid = "k1", alg = "RS256", key } = {}) {
  const h = b64u(utf8(JSON.stringify({ alg, kid, typ: "JWT" })));
  const now = Math.floor(Date.now() / 1000);
  const p = b64u(utf8(JSON.stringify({ iss: "https://accounts.google.com", aud: CID, sub: "g-123", email: "G@Mail.com", email_verified: true, iat: now, exp: now + 3600, ...claims })));
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key || keys.privateKey, utf8(`${h}.${p}`));
  return `${h}.${p}.${b64u(sig)}`;
}
const fetchJwks = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
beforeEach(async () => { _resetJwksCache(); _clearMemoryLimits(); if (!keys) await setupKeys(); });

describe("verifyGoogleIdToken", () => {
  it("accepts a valid token and lower-cases the email", async () => {
    const r = await verifyGoogleIdToken(await makeToken({}), { clientId: CID, fetchFn: fetchJwks });
    expect(r).toMatchObject({ sub: "g-123", email: "g@mail.com" });
  });
  it("rejects wrong audience, issuer, expiry, unverified email, wrong nonce, unknown kid, tampered signature, wrong alg", async () => {
    const bad = async (claims, opts = {}, vopts = {}) => verifyGoogleIdToken(await makeToken(claims, opts), { clientId: CID, fetchFn: fetchJwks, ...vopts });
    await expect(bad({ aud: "other" })).rejects.toMatchObject({ status: 400 });
    await expect(bad({ iss: "https://evil.com" })).rejects.toMatchObject({ status: 400 });
    await expect(bad({ exp: Math.floor(Date.now() / 1000) - 3600 })).rejects.toMatchObject({ code: "token_expired" });
    await expect(bad({ email_verified: false })).rejects.toMatchObject({ code: "email_not_verified" });
    await expect(bad({ nonce: "a" }, {}, { nonce: "b" })).rejects.toMatchObject({ code: "bad_nonce" });
    await expect(bad({}, { kid: "nope" })).rejects.toMatchObject({ status: 400 });
    await expect(bad({}, { alg: "HS256" })).rejects.toMatchObject({ status: 400 });
    const other = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
    await expect(bad({}, { key: other.privateKey })).rejects.toMatchObject({ code: "invalid_token" });
    await expect(verifyGoogleIdToken("a.b", { clientId: CID, fetchFn: fetchJwks })).rejects.toMatchObject({ status: 400 });
  });
  it("503 when GOOGLE_CLIENT_ID is not configured (owner input needed)", async () => {
    await expect(verifyGoogleIdToken("a.b.c", { clientId: undefined })).rejects.toMatchObject({ status: 503, code: "google_not_configured" });
  });
});

describe("Google endpoints", () => {
  let c;
  beforeEach(() => { const { db, sql } = authDb(); c = { db, sql, handle: createHandler({ openSql: () => sql, fetch: fetchJwks, mailer: null }) }; });
  const call = (p, o) => c.handle(req(p, o), ENV, { waitUntil() {} });
  const O = "https://salud.example.com";
  it("GIS/FedCM flow: nonce -> credential -> session (single-use nonce, age gate for new users)", async () => {
    const { nonce } = await (await call("/api/auth/google/nonce")).json();
    const tok = await makeToken({ nonce });
    let r = await call("/api/auth/google", { method: "POST", body: { credential: tok, nonce }, origin: O });
    expect(r.status).toBe(400); expect((await r.json()).error).toBe("age_required");
    const n2 = (await (await call("/api/auth/google/nonce")).json()).nonce;
    r = await call("/api/auth/google", { method: "POST", body: { credential: await makeToken({ nonce: n2 }), nonce: n2, over18: true }, origin: O });
    expect(r.status).toBe(200); expect(r.headers.get("set-cookie")).toMatch(/^__Host-sid=/);
    expect((await call("/api/me", { headers: { cookie: cookieOf(r) } })).status).toBe(200);
    // replaying the same nonce fails
    r = await call("/api/auth/google", { method: "POST", body: { credential: await makeToken({ nonce: n2 }), nonce: n2, over18: true }, origin: O });
    expect(r.status).toBe(400);
    // existing identity signs in again without the age flag
    const n3 = (await (await call("/api/auth/google/nonce")).json()).nonce;
    r = await call("/api/auth/google", { method: "POST", body: { credential: await makeToken({ nonce: n3 }), nonce: n3 }, origin: O });
    expect(r.status).toBe(200); expect(c.db.users).toHaveLength(1);
  });
  it("redirect flow (iOS Safari): start sets a state cookie and redirects to Google; callback binds state to the browser", async () => {
    const env = { ...ENV, GOOGLE_CLIENT_SECRET: "s" };
    let savedNonce;
    const handle = createHandler({ openSql: () => c.sql, mailer: null, fetch: async (url) => (String(url).includes("token") ? { ok: true, json: async () => ({ id_token: await makeToken({ nonce: savedNonce }) }) } : fetchJwks()) });
    const s = await handle(req("/api/auth/google/start?over18=1"), env, { waitUntil() {} });
    expect(s.status).toBe(302); const loc = new URL(s.headers.get("location"));
    expect(loc.host).toBe("accounts.google.com"); expect(loc.searchParams.get("client_id")).toBe(CID); expect(loc.searchParams.get("redirect_uri")).toBe(`${O}/api/auth/google/callback`);
    const state = loc.searchParams.get("state"); savedNonce = loc.searchParams.get("nonce");
    const noCookie = await handle(req(`/api/auth/google/callback?code=abc&state=${state}`), env, { waitUntil() {} });
    expect(noCookie.status).toBe(400);
    const ok = await handle(req(`/api/auth/google/callback?code=abc&state=${state}`, { headers: { cookie: `__Host-gstate=${state}` } }), env, { waitUntil() {} });
    expect(ok.status).toBe(302); expect(ok.headers.get("location")).toBe("/?source=pwa&login=google"); expect(ok.headers.get("set-cookie")).toMatch(/__Host-sid=/);
  });
  it("not configured -> 503", async () => {
    const h = createHandler({ openSql: () => c.sql, fetch, mailer: null });
    expect((await h(req("/api/auth/google/start"), { ...ENV, GOOGLE_CLIENT_ID: undefined }, { waitUntil() {} })).status).toBe(503);
  });
});
