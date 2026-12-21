import { describe, it, expect, beforeEach } from "vitest";
import { createHandler } from "../src/router.js";
import { b64u, fromB64u, randomCode, randomToken, signToken, verifyToken, timingSafeEqual, sha256Hex, hmacHex } from "../src/lib/crypto.js";
import { parseCookies, setCookie, corsHeaders, checkCsrf, readJson, SECURITY_HEADERS } from "../src/lib/http.js";
import { rateLimit, memoryLimit, _clearMemoryLimits } from "../src/lib/ratelimit.js";
import { parsePgArray } from "../src/lib/db.js";
import { ResendMailer, GmailMailer, createMailer, codeEmail, LogMailer } from "../src/auth/mailer.js";
import { mockSql, ENV, req } from "./helpers.js";

beforeEach(() => _clearMemoryLimits());

describe("crypto", () => {
  it("base64url round trip, random code is 6 digits, tokens differ", () => {
    const b = Uint8Array.of(251, 255, 0, 1); expect([...fromB64u(b64u(b))]).toEqual([...b]);
    for (let i = 0; i < 50; i++) expect(randomCode(6)).toMatch(/^\d{6}$/);
    expect(randomToken()).not.toBe(randomToken());
  });
  it("signed tokens expire and cannot be forged", async () => {
    const t = await signToken("s".repeat(32), { u: 1 }, 60);
    expect((await verifyToken("s".repeat(32), t)).u).toBe(1);
    expect(await verifyToken("other".repeat(8), t)).toBeNull(); expect(await verifyToken("s".repeat(32), t + "x")).toBeNull();
    expect(await verifyToken("s".repeat(32), await signToken("s".repeat(32), { u: 1 }, -5))).toBeNull();
  });
  it("timingSafeEqual and hashing", async () => {
    expect(timingSafeEqual("abc", "abc")).toBe(true); expect(timingSafeEqual("abc", "abd")).toBe(false); expect(timingSafeEqual("abc", "ab")).toBe(false);
    expect(await sha256Hex("abc")).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    await expect(hmacHex(undefined, "x")).rejects.toThrow(/secret/);
  });
});

describe("http helpers", () => {
  it("cookies", () => {
    expect(parseCookies(new Request("https://x", { headers: { cookie: "a=1; b=hello%20w" } }))).toEqual({ a: "1", b: "hello w" });
    expect(setCookie("__Host-sid", "t", { maxAge: 5 })).toBe("__Host-sid=t; Path=/; Secure; SameSite=Lax; HttpOnly; Max-Age=5");
  });
  it("CORS only echoes configured origins and allows credentials", () => {
    const h = corsHeaders(req("/x", { origin: "https://salud.example.com" }), ENV);
    expect(h["access-control-allow-origin"]).toBe("https://salud.example.com"); expect(h["access-control-allow-credentials"]).toBe("true");
    expect(corsHeaders(req("/x", { origin: "https://evil.example" }), ENV)).toEqual({}); expect(corsHeaders(req("/x"), ENV)).toEqual({});
  });
  it("CSRF: GET free; foreign origin blocked; non-JSON without header blocked", () => {
    expect(() => checkCsrf(req("/x"), ENV)).not.toThrow();
    expect(() => checkCsrf(req("/x", { method: "POST", body: { a: 1 }, origin: "https://evil.example" }), ENV)).toThrow();
    expect(() => checkCsrf(new Request("https://salud.example.com/x", { method: "POST", headers: { "content-type": "text/plain" }, body: "a" }), ENV)).toThrow();   // no Origin, no marker
    expect(() => checkCsrf(new Request("https://salud.example.com/x", { method: "DELETE", headers: { origin: "https://salud.example.com" } }), ENV)).not.toThrow();
    expect(() => checkCsrf(new Request("https://salud.example.com/x", { method: "POST", headers: { "x-requested-with": "fetch" }, body: "a" }), ENV)).not.toThrow();
    expect(() => checkCsrf(req("/x", { method: "POST", body: { a: 1 }, origin: "https://salud.example.com" }), ENV)).not.toThrow();
  });
  it("readJson: size cap, non-object and invalid JSON", async () => {
    await expect(readJson(new Request("https://x", { method: "POST", body: "[1]" }))).rejects.toMatchObject({ code: "invalid_json" });
    await expect(readJson(new Request("https://x", { method: "POST", body: "{bad" }))).rejects.toMatchObject({ code: "invalid_json" });
    await expect(readJson(new Request("https://x", { method: "POST", body: "x".repeat(40000) }))).rejects.toMatchObject({ status: 413 });
    expect(await readJson(new Request("https://x", { method: "POST", body: "" }))).toEqual({});
  });
  it("parsePgArray handles text[] literals", () => {
    expect(parsePgArray('{a,"b c","d,e"}')).toEqual(["a", "b c", "d,e"]); expect(parsePgArray("{}")).toEqual([]); expect(parsePgArray(["x"])).toEqual(["x"]); expect(parsePgArray(null)).toEqual([]);
  });
});

describe("rate limiting", () => {
  it("DB counter: allows up to the limit then 429 with retry-after; fail-open vs fail-closed", async () => {
    let n = 0; const sql = mockSql([[/rate_limits/, () => [{ n: ++n }]]]);
    for (let i = 0; i < 3; i++) await rateLimit(sql, "k", 3, 60);
    await expect(rateLimit(sql, "k", 3, 60)).rejects.toMatchObject({ status: 429 });
    const broken = mockSql([[/rate_limits/, () => { throw new Error("db down"); }]]);
    await expect(rateLimit(broken, "k", 3, 60)).resolves.toBeUndefined();
    await expect(rateLimit(broken, "k", 3, 60, { failClosed: true })).rejects.toMatchObject({ status: 429 });
  });
  it("memory limiter windows", () => {
    memoryLimit("a", 2, 1000, 0); memoryLimit("a", 2, 1000, 1); expect(() => memoryLimit("a", 2, 1000, 2)).toThrow();
    expect(() => memoryLimit("a", 2, 1000, 2000)).not.toThrow();
  });
  it("router returns 429 + Retry-After when the per-IP limit is exceeded", async () => {
    const h = createHandler({ openSql: () => mockSql([[/./, []]]), fetch, mailer: null });
    let last;
    for (let i = 0; i < 61; i++) last = await h(req("/api/auth/logout", { method: "POST", origin: "https://salud.example.com", body: {}, headers: { "cf-connecting-ip": "9.9.9.9" } }), ENV, { waitUntil() {} });
    expect(last.status).toBe(429); expect(last.headers.get("retry-after")).toBeTruthy();
  });
});

describe("mailers", () => {
  it("Resend placeholder: posts to the API with a bearer key; missing config throws", async () => {
    let seen; const f = async (u, o) => { seen = { u, o }; return { ok: true }; };
    await new ResendMailer({ RESEND_API_KEY: "k", MAIL_FROM: "AlphaDog <a@x.co>" }, f).send({ to: "u@x.co", subject: "s", text: "t" });
    expect(seen.u).toBe("https://api.resend.com/emails"); expect(seen.o.headers.authorization).toBe("Bearer k"); expect(JSON.parse(seen.o.body).to).toEqual(["u@x.co"]);
    await expect(new ResendMailer({}, f).send({ to: "a" })).rejects.toThrow(/not_configured/);
    await expect(new ResendMailer({ RESEND_API_KEY: "k", MAIL_FROM: "f" }, async () => ({ ok: false, status: 500 })).send({ to: "a", subject: "s", text: "t" })).rejects.toThrow(/500/);
  });
  it("Gmail API: refresh-token exchange then messages.send with an RFC822 body and sanitised headers", async () => {
    const calls = []; const f = async (u, o) => { calls.push({ u, o }); return u.includes("oauth2") ? { ok: true, json: async () => ({ access_token: "AT" }) } : { ok: true }; };
    await new GmailMailer({ GMAIL_CLIENT_ID: "i", GMAIL_CLIENT_SECRET: "s", GMAIL_REFRESH_TOKEN: "r", MAIL_FROM: "a@x.co" }, f).send({ to: "u@x.co\r\nBcc: evil@x.co", subject: "Código", text: "hola" });
    expect(calls[1].u).toMatch(/gmail\.googleapis\.com/); expect(calls[1].o.headers.authorization).toBe("Bearer AT");
    const raw = new TextDecoder().decode(fromB64u(JSON.parse(calls[1].o.body).raw)); expect(raw).toMatch(/^To: u@x\.co Bcc: evil@x\.co/m); expect(raw).not.toMatch(/\r\nBcc:/);
  });
  it("provider selection and code email format", () => {
    expect(createMailer({ MAIL_PROVIDER: "gmail" })).toBeInstanceOf(GmailMailer); expect(createMailer({})).toBeInstanceOf(ResendMailer); expect(createMailer({ MAIL_PROVIDER: "log" })).toBeInstanceOf(LogMailer);
    const e = codeEmail("123456", "salud.example.com"); expect(e.subject).toContain("123456"); expect(e.text.trim().endsWith("@salud.example.com #123456")).toBe(true);
  });
});

describe("router basics", () => {
  const h = createHandler({ openSql: () => mockSql([[/./, []]]), fetch, mailer: null });
  const run = (p, o) => h(req(p, o), ENV, { waitUntil() {} });
  it("health + security headers on every response, unknown API route 404, non-API 404 JSON", async () => {
    const r = await run("/api/health"); expect(r.status).toBe(200);
    for (const k of Object.keys(SECURITY_HEADERS)) expect(r.headers.get(k)).toBeTruthy();
    expect(r.headers.get("strict-transport-security")).toMatch(/max-age/);
    expect((await run("/api/nope")).status).toBe(404); expect((await run("/zzz")).status).toBe(404);
  });
  it("OPTIONS preflight: allowed origin 204 with CORS, others 403", async () => {
    const ok = await run("/api/me", { method: "OPTIONS", origin: "https://salud.example.com" }); expect(ok.status).toBe(204); expect(ok.headers.get("access-control-allow-origin")).toBe("https://salud.example.com");
    expect((await run("/api/me", { method: "OPTIONS", origin: "https://evil.example" })).status).toBe(403);
  });
  it("errors never leak internals", async () => {
    const boom = createHandler({ openSql: () => { throw new Error("password=hunter2"); }, fetch, mailer: null });
    const r = await boom(req("/api/search?q=abc"), ENV, { waitUntil() {} });
    expect(r.status).toBe(500); expect(JSON.stringify(await r.json())).not.toMatch(/hunter2/);
  });
  it("thumb route reads R2, blocks traversal", async () => {
    const env = { ...ENV, THUMBS: { get: async (k) => (k === "a.webp" ? { body: "x", httpMetadata: { contentType: "image/webp" } } : null) } };
    expect((await h(req("/thumb/a.webp"), env, {})).headers.get("cache-control")).toMatch(/immutable/);
    expect((await h(req("/thumb/..%2Fx"), env, {})).status).toBe(404); expect((await h(req("/thumb/nope"), env, {})).status).toBe(404);
  });
  it("public read routes are wired: search, product, alternatives, scan-miss, profile-options", async () => {
    const sql = mockSql([[/from cpdb\.profile_options/, [{ layer: "diet", key: "vegan" }]], [/ilike/, []], [/from cpdb\.products where ean in/, []], [/rate_limits/, [{ n: 1 }]], [/select 1 as x/, []], [/insert into cpdb\.scan_misses/, [{ n: 1 }]]]);
    const hh = createHandler({ openSql: () => sql, fetch, mailer: null });
    const go = (p, o) => hh(req(p, o), ENV, { waitUntil() {} });
    expect((await (await go("/api/profile-options")).json()).options).toHaveLength(1);
    expect((await go("/api/search?q=leche")).status).toBe(200);
    expect((await go("/api/product/7702011074294")).status).toBe(404); expect((await go("/api/p/7702011074294")).status).toBe(404);
    expect((await go("/api/alternatives/7702011074294")).status).toBe(404); expect((await go("/api/alt/7702011074294")).status).toBe(404);
    expect((await go("/api/scan-miss", { method: "POST", body: { ean: "7702011074294" }, origin: "https://salud.example.com" })).status).toBe(202);
  });
});
