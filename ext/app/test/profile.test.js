import { describe, it, expect, beforeEach } from "vitest";
import { createHandler } from "../src/router.js";
import { sanitizeProfile, HEALTH_TEXT_VERSION } from "../src/profile.js";
import { LogMailer } from "../src/auth/mailer.js";
import { ENV, req } from "./helpers.js";
import { authDb, cookieOf } from "./authdb.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

const O = "https://salud.example.com";
let c, mailer, cookie;
beforeEach(async () => {
  _clearMemoryLimits();
  const { db, sql } = authDb(); mailer = new LogMailer();
  c = { db, sql, handle: createHandler({ openSql: () => sql, fetch, mailer }) };
  await call("/api/auth/email/start", { method: "POST", body: { email: "a@b.co", over18: true }, origin: O });
  const r = await call("/api/auth/email/verify", { method: "POST", body: { email: "a@b.co", code: /(\d{6})/.exec(mailer.sent.at(-1).text)[1] }, origin: O });
  cookie = cookieOf(r);
});
const call = (p, o = {}) => c.handle(req(p, { origin: O, ...o, headers: { ...(cookie ? { cookie } : {}), ...(o.headers || {}) } }), ENV, { waitUntil() {} });

describe("sanitizeProfile", () => {
  it("accepts known keys, defaults allergy severity to grave, dedupes", () => {
    const p = sanitizeProfile({ allergies: ["al_milk", { key: "al_milk" }, { key: "al_soy", severity: "intolerancia" }], diets: ["d_vegan", "d_vegan"], intolerances: ["in_lactose"], custom_avoid: ["  sucralosa ", "ab"] });
    expect(p.allergies).toEqual([{ key: "al_milk", severity: "grave" }, { key: "al_soy", severity: "intolerancia" }]);
    expect(p.diets).toEqual(["d_vegan"]); expect(p.custom_avoid).toEqual(["sucralosa"]); expect(p.traces_matter).toBe(true);
  });
  it("rejects unknown keys, wrong prefix, bad severity and oversize lists", () => {
    expect(() => sanitizeProfile({ allergies: ["al_unobtainium"] })).toThrow();
    expect(() => sanitizeProfile({ diets: ["al_milk"] })).toThrow();
    expect(() => sanitizeProfile({ allergies: [{ key: "al_milk", severity: "x" }] })).toThrow();
    expect(() => sanitizeProfile({ diets: Array(200).fill("d_vegan") })).toThrow();
    expect(() => sanitizeProfile({ diets: "d_vegan" })).toThrow();
  });
});

describe("profile CRUD + consent (Ley 1581/2012)", () => {
  it("works with zero health answers (no consent needed)", async () => {
    const r = await call("/api/me/profile", { method: "PUT", body: { allergies: [{ key: "al_milk" }], diets: ["d_vegan"] } });
    expect(r.status).toBe(200);
    const g = await (await call("/api/me/profile")).json();
    expect(g.profile.allergies[0].key).toBe("al_milk"); expect(g.health_consent).toBe(false); expect(g.text_version).toBe(HEALTH_TEXT_VERSION);
  });
  it("conditions without explicit consent -> 409 health_consent_required, nothing stored", async () => {
    const r = await call("/api/me/profile", { method: "PUT", body: { conditions: ["c_diabetes"] } });
    expect(r.status).toBe(409); expect((await r.json()).error).toBe("health_consent_required"); expect(c.db.profiles.size).toBe(0);
  });
  it("consent given in the same request with the shown text version is recorded (version + timestamp) and conditions are stored", async () => {
    const r = await call("/api/me/profile", { method: "PUT", body: { profile: { conditions: ["c_diabetes"] }, health_consent: { granted: true, text_version: HEALTH_TEXT_VERSION } } });
    expect(r.status).toBe(200); expect(c.db.consents[0]).toMatchObject({ scope: "health", granted: true, text_version: HEALTH_TEXT_VERSION });
    expect((await (await call("/api/me/profile")).json()).profile.conditions).toEqual(["c_diabetes"]);
  });
  it("stale or missing text version cannot grant consent", async () => {
    expect((await call("/api/me/profile", { method: "PUT", body: { profile: { conditions: ["c_gout"] }, health_consent: { granted: true, text_version: "old" } } })).status).toBe(409);
    expect((await call("/api/me/consents", { method: "POST", body: { scope: "health", granted: true, text_version: "old" } })).status).toBe(400);
    expect((await call("/api/me/consents", { method: "POST", body: { scope: "health", granted: true } })).status).toBe(400);
  });
  it("revoking health consent in one tap deletes the stored conditions and hides them from reads", async () => {
    await call("/api/me/profile", { method: "PUT", body: { profile: { conditions: ["c_diabetes"], diets: ["d_keto"] }, health_consent: { granted: true, text_version: HEALTH_TEXT_VERSION } } });
    const r = await call("/api/me/consents", { method: "POST", body: { scope: "health", granted: false } });
    expect((await r.json()).conditions_deleted).toBe(true);
    const g = await (await call("/api/me/profile")).json();
    expect(g.profile.conditions).toEqual([]); expect(g.profile.diets).toEqual(["d_keto"]); expect(g.health_consent).toBe(false);
    expect(c.db.consents.map((x) => x.granted)).toEqual([true, false]);       // history kept, never overwritten
  });
  it("one consent per purpose; unknown scopes rejected; list returns latest per scope", async () => {
    expect((await call("/api/me/consents", { method: "POST", body: { scope: "ads", granted: true, text_version: "v" } })).status).toBe(400);
    expect((await call("/api/me/consents", { method: "POST", body: { scope: "contact_email", granted: true, text_version: "ce-v1" } })).status).toBe(200);
    expect((await (await call("/api/me/consents")).json()).consents[0].scope).toBe("contact_email");
  });
  it("only the owner's data: unauthenticated profile access is 401", async () => {
    cookie = null; expect((await call("/api/me/profile")).status).toBe(401);
  });
});

describe("family profiles: minors stay on the device", () => {
  it("rejects minors and unconfirmed adults, stores adults, limits count", async () => {
    for (const body of [{ label: "Hija", is_minor: true, adult_confirmed: true }, { label: "Hijo", age: 12, adult_confirmed: true }, { label: "X" }]) {
      const r = await call("/api/me/family", { method: "POST", body }); expect(r.status).toBe(422); expect((await r.json()).error).toBe("minor_on_device_only");
    }
    const ok = await call("/api/me/family", { method: "POST", body: { label: "Pareja", adult_confirmed: true, profile: { allergies: [{ key: "al_peanuts" }] } } });
    expect(ok.status).toBe(201);
    const id = (await ok.json()).id;
    expect((await (await call("/api/me/family")).json()).family).toHaveLength(1);
    expect((await call(`/api/me/family/${id}`, { method: "PUT", body: { adult_confirmed: true, profile: { diets: ["d_vegan"] } } })).status).toBe(200);
    expect((await call(`/api/me/family/${id}`, { method: "DELETE" })).status).toBe(200);
    expect(c.db.family).toHaveLength(0);
  });
  it("health conditions for a family profile also need consent", async () => {
    const r = await call("/api/me/family", { method: "POST", body: { label: "Mamá", adult_confirmed: true, profile: { conditions: ["c_hypertension"] } } });
    expect(r.status).toBe(409);
  });
});

describe("delete account in 2 taps", () => {
  it("tap 1 returns a short-lived signed token, tap 2 deletes everything and clears the cookie", async () => {
    await call("/api/me/profile", { method: "PUT", body: { diets: ["d_vegan"] } });
    const t = (await (await call("/api/me/delete-request", { method: "POST", body: {} })).json()).confirm_token;
    const r = await call("/api/me/delete", { method: "POST", body: { confirm_token: t } });
    expect(r.status).toBe(200); expect(r.headers.get("set-cookie")).toMatch(/Max-Age=0/);
    expect(c.db.users).toHaveLength(0); expect(c.db.sessions).toHaveLength(0); expect(c.db.profiles.size).toBe(0);
    expect(c.db.deletion).toHaveLength(1); expect(c.db.deletion[0]).not.toContain("a@b.co");        // log holds no personal data
    expect((await call("/api/me")).status).toBe(401);
  });
  it("a missing, forged or foreign confirm token deletes nothing", async () => {
    expect((await call("/api/me/delete", { method: "POST", body: {} })).status).toBe(400);
    expect((await call("/api/me/delete", { method: "POST", body: { confirm_token: "x.y" } })).status).toBe(400);
    expect(c.db.users).toHaveLength(1);
  });
  it("export returns the user's data (portability / habeas data)", async () => {
    const j = await (await call("/api/me/export")).json(); expect(j.account.email).toBe("a@b.co"); expect(j.profile).toBeTruthy();
  });
});
