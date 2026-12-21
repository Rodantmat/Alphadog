import { describe, it, expect, beforeEach } from "vitest";
import { createHandler } from "../src/router.js";
import { decodeCbor, decodeFirst } from "../src/auth/cbor.js";
import { derToRaw } from "../src/auth/webauthn.js";
import { b64u, fromB64u, sha256, utf8 } from "../src/lib/crypto.js";
import { LogMailer } from "../src/auth/mailer.js";
import { ENV, req } from "./helpers.js";
import { authDb, cookieOf } from "./authdb.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

// ---- tiny CBOR encoder for building authenticator output
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let p = 0; for (const x of a) { o.set(x, p); p += x.length; } return o; };
const head = (major, n) => (n < 24 ? Uint8Array.of((major << 5) | n) : n < 256 ? Uint8Array.of((major << 5) | 24, n) : Uint8Array.of((major << 5) | 25, n >> 8, n & 255));
function enc(v) {
  if (v instanceof Uint8Array) return cat(head(2, v.length), v);
  if (typeof v === "string") { const b = utf8(v); return cat(head(3, b.length), b); }
  if (typeof v === "number") return v >= 0 ? head(0, v) : head(1, -1 - v);
  if (v instanceof Map) return cat(head(5, v.size), ...[...v].flatMap(([k, x]) => [enc(k), enc(x)]));
  throw new Error("enc");
}
const be32 = (n) => Uint8Array.of(n >>> 24, (n >> 16) & 255, (n >> 8) & 255, n & 255);
const ORIGIN = "https://salud.example.com", RP = "salud.example.com";

async function authenticator(alg = -7) {
  const kp = alg === -7
    ? await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"])
    : await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: Uint8Array.of(1, 0, 1), hash: "SHA-256" }, true, ["sign", "verify"]);
  const jwk = await crypto.subtle.exportKey("jwk", kp.publicKey);
  const cose = alg === -7
    ? new Map([[1, 2], [3, -7], [-1, 1], [-2, fromB64u(jwk.x)], [-3, fromB64u(jwk.y)]])
    : new Map([[1, 3], [3, -257], [-1, fromB64u(jwk.n)], [-2, fromB64u(jwk.e)]]);
  const credId = crypto.getRandomValues(new Uint8Array(32));
  let counter = 0;
  return {
    credId, id: b64u(credId), alg,
    async create(challenge, { origin = ORIGIN, rp = RP, flags = 0x45 } = {}) {
      const authData = cat(await sha256(rp), Uint8Array.of(flags), be32(counter), new Uint8Array(16), Uint8Array.of(0, credId.length), credId, enc(cose));
      const att = enc(new Map([["fmt", "none"], ["attStmt", new Map()], ["authData", authData]]));
      const cd = utf8(JSON.stringify({ type: "webauthn.create", challenge, origin, crossOrigin: false }));
      return { id: b64u(credId), response: { clientDataJSON: b64u(cd), attestationObject: b64u(att) } };
    },
    async get(challenge, { origin = ORIGIN, rp = RP, flags = 0x05, handle, der = false, bump = true } = {}) {
      if (bump) counter += 1;
      const authData = cat(await sha256(rp), Uint8Array.of(flags), be32(counter));
      const cd = utf8(JSON.stringify({ type: "webauthn.get", challenge, origin }));
      const signed = cat(authData, await sha256(cd));
      let sig = new Uint8Array(await crypto.subtle.sign(alg === -7 ? { name: "ECDSA", hash: "SHA-256" } : "RSASSA-PKCS1-v1_5", kp.privateKey, signed));
      if (alg === -7 && der) {
        const i = (x) => { let v = x; while (v.length > 1 && v[0] === 0) v = v.slice(1); if (v[0] & 0x80) v = cat(Uint8Array.of(0), v); return cat(Uint8Array.of(2, v.length), v); };
        const body = cat(i(sig.slice(0, 32)), i(sig.slice(32)));
        sig = cat(Uint8Array.of(0x30, body.length), body);
      }
      return { id: b64u(credId), response: { clientDataJSON: b64u(cd), authenticatorData: b64u(authData), signature: b64u(sig), userHandle: handle } };
    },
  };
}

let c, mailer;
beforeEach(() => {
  _clearMemoryLimits();
  const { db, sql } = authDb(); mailer = new LogMailer();
  c = { db, sql, handle: createHandler({ openSql: () => sql, fetch, mailer }) };
});
const call = (p, o) => c.handle(req(p, o), ENV, { waitUntil() {} });
async function loginEmail() {
  await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: ORIGIN });
  const code = /(\d{6})/.exec(mailer.sent.at(-1).text)[1];
  return cookieOf(await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code }, origin: ORIGIN }));
}
async function register(auth, cookie, opts) {
  const o = await (await call("/api/auth/passkey/register/options", { method: "POST", headers: { cookie }, origin: ORIGIN, body: {} })).json();
  const credential = await auth.create(o.publicKey.challenge, opts);
  return { o, res: await call("/api/auth/passkey/register/verify", { method: "POST", headers: { cookie }, origin: ORIGIN, body: { challengeId: o.challengeId, credential, label: "Mi teléfono" } }) };
}
async function loginPk(auth, opts = {}, tamper) {
  const o = await (await call("/api/auth/passkey/login/options", { method: "POST", origin: ORIGIN, body: {} })).json();
  const credential = await auth.get(o.publicKey.challenge, opts);
  if (tamper) tamper(credential);
  return call("/api/auth/passkey/login/verify", { method: "POST", origin: ORIGIN, body: { challengeId: o.challengeId, credential } });
}

describe("cbor", () => {
  it("round-trips maps, ints, bytes, text and reports consumed length", () => {
    const m = new Map([[1, 2], [3, -7], [-1, Uint8Array.of(1, 2, 3)], ["k", "v"]]);
    const bytes = cat(enc(m), Uint8Array.of(9, 9));
    const { value, length } = decodeFirst(bytes);
    expect(length).toBe(bytes.length - 2); expect(value.get(3)).toBe(-7); expect([...value.get(-1)]).toEqual([1, 2, 3]); expect(value.get("k")).toBe("v");
    expect(decodeCbor(enc(300))).toBe(300); expect(decodeCbor(enc(-300))).toBe(-300);
  });
  it("rejects truncated / unsupported input", () => { expect(() => decodeCbor(Uint8Array.of(0x58, 10, 1))).toThrow(); expect(() => decodeCbor(Uint8Array.of(0xc1, 0))).toThrow(); });
  it("DER -> raw signature conversion", () => { const raw = derToRaw(Uint8Array.of(0x30, 8, 2, 2, 0, 0x81, 2, 2, 0x01, 0x02)); expect(raw).toHaveLength(64); expect(raw[31]).toBe(0x81); expect(raw[63]).toBe(2); });
});

describe("passkeys", () => {
  it("registration options: discoverable credential, no attestation, ES256 + RS256, rp id from APP_ORIGIN, opaque user handle", async () => {
    const cookie = await loginEmail();
    const o = await (await call("/api/auth/passkey/register/options", { method: "POST", headers: { cookie }, origin: ORIGIN, body: {} })).json();
    expect(o.publicKey.rp.id).toBe(RP); expect(o.publicKey.attestation).toBe("none"); expect(o.publicKey.authenticatorSelection.residentKey).toBe("required");
    expect(o.publicKey.pubKeyCredParams.map((p) => p.alg)).toEqual([-7, -257]); expect(o.publicKey.user.id).not.toContain("@");
  });
  it("requires a session to register", async () => {
    expect((await call("/api/auth/passkey/register/options", { method: "POST", origin: ORIGIN, body: {} })).status).toBe(401);
  });
  for (const alg of [-7, -257]) {
    it(`full flow alg ${alg}: register, then sign in with the passkey (session cookie), counter advances`, async () => {
      const auth = await authenticator(alg); const cookie = await loginEmail();
      const { res } = await register(auth, cookie); expect(res.status).toBe(200);
      expect(c.db.passkeys[0]).toMatchObject({ alg, label: "Mi teléfono", credential_id: auth.id });
      const r = await loginPk(auth, { handle: c.db.users[0].webauthn_handle, der: alg === -7 });
      expect(r.status).toBe(200); expect(r.headers.get("set-cookie")).toMatch(/^__Host-sid=/);
      expect(c.db.passkeys[0].sign_count).toBe(1);
      const me = await call("/api/me", { headers: { cookie: cookieOf(r) } }); expect((await me.json()).user.email).toBe("a@b.co");
    });
  }
  it("rejects wrong origin, wrong rpId, missing UP/UV, bad challenge, tampered signature, unknown credential", async () => {
    const auth = await authenticator(); const cookie = await loginEmail();
    expect((await register(auth, cookie, { origin: "https://evil.example" })).res.status).toBe(400);
    expect((await register(auth, cookie, { rp: "evil.example" })).res.status).toBe(400);
    expect((await register(auth, cookie, { flags: 0x41 & ~1 })).res.status).toBe(400);          // user presence missing
    expect((await register(auth, cookie)).res.status).toBe(200);
    expect((await loginPk(auth, { origin: "https://evil.example" })).status).toBe(400);
    expect((await loginPk(auth, { rp: "evil.example" })).status).toBe(400);
    expect((await loginPk(auth, { flags: 0x01 })).status).toBe(401);                          // UV missing
    expect((await loginPk(auth, {}, (cr) => { const s = fromB64u(cr.response.signature); s[10] ^= 1; cr.response.signature = b64u(s); })).status).toBe(401);
    expect((await loginPk(auth, {}, (cr) => { cr.id = "AAAA"; })).status).toBe(401);
    expect((await loginPk(auth, { handle: "someone-else" })).status).toBe(401);
    expect((await loginPk(auth, {}, (cr) => { cr.response.clientDataJSON = b64u(utf8(JSON.stringify({ type: "webauthn.get", challenge: "nope", origin: ORIGIN }))); })).status).toBe(400);
  });
  it("challenges are single-use and counters must increase (clone detection)", async () => {
    const auth = await authenticator(); const cookie = await loginEmail(); await register(auth, cookie);
    const o = await (await call("/api/auth/passkey/login/options", { method: "POST", origin: ORIGIN, body: {} })).json();
    const cr = await auth.get(o.publicKey.challenge);
    const body = { challengeId: o.challengeId, credential: cr };
    expect((await call("/api/auth/passkey/login/verify", { method: "POST", origin: ORIGIN, body })).status).toBe(200);
    expect((await call("/api/auth/passkey/login/verify", { method: "POST", origin: ORIGIN, body })).status).toBe(400);   // replay
    expect((await loginPk(auth, { bump: false })).status).toBe(401);                                                     // counter did not increase
  });
  it("duplicate credential -> 409; list and delete passkeys; accepted ids for the Signal API", async () => {
    const auth = await authenticator(); const cookie = await loginEmail();
    await register(auth, cookie); expect((await register(auth, cookie)).res.status).toBe(409);
    const l = await (await call("/api/auth/passkeys", { headers: { cookie } })).json();
    expect(l.accepted_credential_ids).toEqual([auth.id]); expect(l.rp_id).toBe(RP);
    expect((await call(`/api/auth/passkeys/${l.passkeys[0].id}`, { method: "DELETE", headers: { cookie }, origin: ORIGIN })).status).toBe(200);
    expect(c.db.passkeys).toHaveLength(0);
  });
});
