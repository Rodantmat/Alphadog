import { describe, it, expect, beforeEach } from "vitest";
import { createHandler } from "../src/router.js";
import { LogMailer } from "../src/auth/mailer.js";
import { ENV, req } from "./helpers.js";
import { authDb, cookieOf } from "./authdb.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

let ctx;
beforeEach(() => {
  _clearMemoryLimits();
  const { db, sql } = authDb();
  const mailer = new LogMailer();
  ctx = { db, sql, mailer, handle: createHandler({ openSql: () => sql, fetch, mailer }) };
});
const call = (path, opts) => ctx.handle(req(path, opts), ENV, { waitUntil() {} });
const codeFromMail = () => /(\d{6})/.exec(ctx.mailer.sent.at(-1).text)[1];
const O = "https://salud.example.com";

describe("email one-time code login", () => {
  it("new user needs the age confirmation", async () => {
    const r = await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co" }, origin: O });
    expect(r.status).toBe(400); expect((await r.json()).error).toBe("age_required"); expect(ctx.mailer.sent).toHaveLength(0);
  });
  it("start -> mail with code (WebOTP line) -> verify -> HttpOnly __Host- cookie -> /api/me", async () => {
    let r = await call("/api/auth/email/start", { method: "POST", body: { email: " A@B.co ", over18: true }, origin: O });
    expect(r.status).toBe(200);
    const mail = ctx.mailer.sent.at(-1);
    expect(mail.to).toBe("a@b.co"); expect(mail.text).toMatch(/@salud\.example\.com #\d{6}$/);
    r = await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: codeFromMail() }, origin: O });
    expect(r.status).toBe(200);
    const sc = r.headers.get("set-cookie");
    expect(sc).toMatch(/^__Host-sid=/); expect(sc).toMatch(/HttpOnly/); expect(sc).toMatch(/Secure/); expect(sc).toMatch(/SameSite=Lax/); expect(sc).toMatch(/Max-Age=2592000/); expect(sc).toMatch(/Path=\//); expect(sc).not.toMatch(/Domain/);
    expect((await r.json()).new_user).toBe(true);
    const me = await call("/api/me", { headers: { cookie: cookieOf(r) } });
    expect(me.status).toBe(200); expect((await me.json()).user.email).toBe("a@b.co");
    // the token itself is never stored, only its hash
    expect(ctx.db.sessions[0].token_hash).not.toContain(cookieOf(r).split("=")[1]);
  });
  it("wrong code is rejected, attempts are capped at 5, then even the right code fails", async () => {
    await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O });
    const good = codeFromMail(); const bad = good === "000000" ? "111111" : "000000";
    for (let i = 0; i < 5; i++) expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: bad }, origin: O })).status).toBe(400);
    expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: good }, origin: O })).status).toBe(400);
  });
  it("code is single-use and a new code invalidates the previous one", async () => {
    await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O });
    const first = codeFromMail();
    await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O });
    expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: first }, origin: O })).status).toBe(400);
    const second = codeFromMail();
    expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: second }, origin: O })).status).toBe(200);
    expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: second }, origin: O })).status).toBe(400);
  });
  it("invalid email / malformed code -> 400", async () => {
    expect((await call("/api/auth/email/start", { method: "POST", body: { email: "nope" }, origin: O })).status).toBe(400);
    expect((await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: "12ab" }, origin: O })).status).toBe(400);
  });
  it("mail provider failure -> 502 with a friendly detail", async () => {
    const bad = createHandler({ openSql: () => ctx.sql, fetch, mailer: { send: async () => { throw new Error("x"); } } });
    const r = await bad(req("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O }), ENV, { waitUntil() {} });
    expect(r.status).toBe(502);
  });
});

describe("sessions", () => {
  async function login() {
    await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O });
    const r = await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: codeFromMail() }, origin: O });
    return cookieOf(r);
  }
  it("guests get 401 on protected routes", async () => {
    expect((await call("/api/me")).status).toBe(401); expect((await call("/api/me/profile")).status).toBe(401);
  });
  it("lists active sessions, revokes another one, logout clears the cookie", async () => {
    const c1 = await login(); const c2 = await login();
    const list = await (await call("/api/auth/sessions", { headers: { cookie: c1 } })).json();
    expect(list.sessions).toHaveLength(2); expect(list.sessions.filter((s) => s.current)).toHaveLength(1);
    const other = list.sessions.find((s) => !s.current);
    expect((await call(`/api/auth/sessions/${other.id}`, { method: "DELETE", headers: { cookie: c1 }, origin: O })).status).toBe(200);
    expect((await call("/api/me", { headers: { cookie: c2 } })).status).toBe(401);
    const out = await call("/api/auth/logout", { method: "POST", headers: { cookie: c1 }, origin: O, body: {} });
    expect(out.headers.get("set-cookie")).toMatch(/Max-Age=0/);
    expect((await call("/api/me", { headers: { cookie: c1 } })).status).toBe(401);
  });
  it("CSRF: foreign Origin on a cookie-authenticated write is rejected", async () => {
    const c = await login();
    const r = await call("/api/me/consents", { method: "POST", headers: { cookie: c }, origin: "https://evil.example", body: { scope: "sync", granted: true, text_version: "v1" } });
    expect(r.status).toBe(403);
  });
});
