import { createHash } from "node:crypto";
import { describe, it, expect } from "vitest";
import { gtinValid, eanCandidates, buildProductResponse, productHandler, fitHandler, splitIngredients, loadProduct, fetchProductBundle } from "../src/product.js";
import { PRICE_RULES } from "../src/price.js";
import { mockSql } from "./helpers.js";

const NOW = Date.parse("2026-12-20T12:00:00Z");
const ago = (d) => new Date(NOW - d * 86400000).toISOString();
const prod = {
  ean: "7702011074294", name: "Gomas Acid", brand: "X", quantity: "900 g", category: "/Dulces/Gomas/", ingredients: "Azúcar, glucosa, leche en polvo, tartrazina E102, aroma artificial",
  nutrition: { source: "label", per_100: { energy_kcal: 375, sugars_g: 50, saturated_fat_g: 0, sodium_mg: 80, protein_g: 4, fat_g: 0, fiber_g: 0, carbohydrates_g: 90 } },
  seals: ["EXCESO EN AZUCARES"], allergens: ["leche"], img1: "https://i/1.jpg", img2: null, img3: "https://i/3.jpg", img_r2: "7702011074294.webp", updated_at: ago(1),
};
const bundle = {
  flags: { domain: "food", has_ingredients: true, claims: [], version: "flags-v2.1", flags: { al_milk: ["contains", ["leche"]], in_lactose: ["contains", ["leche"]] } },
  seals: { sellos: ["EXCESO EN AZÚCARES LIBRES"], kcal: 375, is_liquid: false },
  listings: [{ source: "d1", price_cop: 5400, crawled_at: ago(2), link: "u" }, { source: "ara", price_cop: 7000, crawled_at: ago(30), link: "u" }],
  history: { history_days: 40 },
  alerts: [{ title: "Alerta", alert_date: ago(10), kind: "Producto fraudulento", pdf_url: "p", url: "u" }, { title: "Vieja", alert_date: ago(900), kind: "Retiro del mercado", pdf_url: "p", url: "u2" }],
};
describe("gtin helpers", () => {
  it("validates check digits", () => {
    expect(gtinValid("7702011074294")).toBe(true); expect(gtinValid("7702011074295")).toBe(false); expect(gtinValid("4006381333931")).toBe(true);
    expect(gtinValid("12345")).toBe(false); expect(gtinValid("96385074")).toBe(true);
  });
  it("candidate keys for UPC-A / GTIN-14 / short", () => {
    expect(eanCandidates("073390008383")).toContain("0073390008383"); expect(eanCandidates("07702011074294")).toContain("7702011074294"); expect(eanCandidates("96385074")).toEqual(["96385074"]);
  });
  it("splits ingredient list ignoring commas in parentheses", () => {
    expect(splitIngredients("Azúcar, Grasa (palma, coco), sal")).toEqual(["Azúcar", "Grasa (palma, coco)", "sal"]);
  });
});
describe("buildProductResponse", () => {
  it("assembles product, score, seals, price (PUM, freshness), stores, nutrition, alerts, learn-more", () => {
    const r = buildProductResponse(prod, bundle, { now: NOW });
    expect(r.found).toBe(true);
    const h = (u) => createHash("sha1").update(u).digest("hex");
    expect(r.product.image).toEqual({ fallbacks: [`/photo/7702011074294/1?v=${h("https://i/1.jpg")}`, "https://i/1.jpg", `/photo/7702011074294/3?v=${h("https://i/3.jpg")}`, "https://i/3.jpg"], thumb: "/thumb/7702011074294.webp" });
    expect(r.score.value).not.toBeNull(); expect(r.score.model).toBe("food"); expect(r.score.who_gate).toBe(true);
    expect(r.verdict.word).toBe(r.score.band);
    expect(r.seals.computed).toEqual(["azucares"]); expect(r.seals.mismatch).toBe(false);
    expect(r.price.cheapest).toMatchObject({ store: "d1", price: 5400 }); expect(r.price.unit_price.unit).toBe("COP/kg");
    expect(r.price.claim_cheapest_allowed).toBe(true); expect(r.stores).toEqual(["d1", "ara"]); expect(r.price.stores.find((s) => s.store === "ara").status).toBe("stale");
    expect(r.nutrition.per_100.sugars_g).toBe(50);
    expect(r.ingredients.list.length).toBe(5); expect(r.ingredients.additives.some((a) => a.code === "E102")).toBe(true);
    expect(r.alerts[0]).toMatchObject({ severity: "fraud", learn_more_only: false }); expect(r.alerts[1]).toMatchObject({ severity: "recall", learn_more_only: true });
    expect(r.learn_more.alternatives).toBe("/api/alternatives/7702011074294");
    expect(r.flags.raw.al_milk[0]).toBe("contains"); expect(r.personal).toBeNull();
    expect(r.neutrality).toMatch(/Sin publicidad pagada/); expect(r.disclaimer).toMatch(/no reemplaza el consejo médico/);
  });
  it("personal layer: milk allergy -> No apto para ti; conditions need consent", () => {
    const profile = { allergies: [{ key: "al_milk", severity: "grave" }], conditions: ["c_diabetes"], diets: [], intolerances: [] };
    const r = buildProductResponse(prod, bundle, { profile, healthConsent: false, now: NOW });
    expect(r.verdict.word).toBe("No apto para ti"); expect(r.personal.conditions_evaluated).toBe(false); expect(r.personal.rows.some((x) => x.layer === "condition")).toBe(false);
  });
  it("missing nutrition -> Sin datos, no colour, no seals mismatch", () => {
    const r = buildProductResponse({ ...prod, nutrition: null }, { ...bundle, seals: null }, { now: NOW });
    expect(r.score.value).toBeNull(); expect(r.verdict.tone).toBe("unknown"); expect(r.seals.mismatch).toBe(false);
  });
  it("personal care domain returns Sin datos with the pending reason", () => {
    const r = buildProductResponse(prod, { ...bundle, flags: { ...bundle.flags, domain: "personal_care" } }, { now: NOW });
    expect(r.score.value).toBeNull(); expect(r.score.model).toBe("care");
  });
  it("ODbL attribution when the nutrition source is Open Food Facts", () => {
    expect(buildProductResponse({ ...prod, nutrition: { ...prod.nutrition, source: "off" } }, bundle, { now: NOW }).attribution).toMatch(/Open Food Facts/);
  });
});
describe("handlers", () => {
  const sqlFor = (found = true) => mockSql([
    [/from cpdb\.products where ean in/, found ? [prod] : []],
    [/from cpdb\.product_flags where ean/, [bundle.flags]], [/from cpdb\.seals_final/, [bundle.seals]], [/from cpdb\.listings/, bundle.listings],
    [/from cpdb\.price_obs/, [bundle.history]], [/from cpdb\.alert_matches/, bundle.alerts],
  ]);
  it("GET product: 200 + public cache for guests", async () => {
    const res = await productHandler({ sql: sqlFor(), user: null }, "7702011074294");
    expect(res.status).toBe(200); expect(res.headers.get("cache-control")).toMatch(/public/); expect((await res.json()).product.ean).toBe("7702011074294");
  });
  it("signed-in users get private no-store + personal block", async () => {
    const ctx = { sql: sqlFor(), user: { userId: "u" }, loadProfile: async () => ({ profile: { allergies: [{ key: "al_milk" }], diets: [], intolerances: [], conditions: [] }, healthConsent: false }) };
    const res = await productHandler(ctx, "7702011074294");
    expect(res.headers.get("cache-control")).toMatch(/private/); expect((await res.json()).personal.hard_fail).toBe(true);
  });
  const gaps = (sql) => sql.calls.filter((c) => /insert into cpdb\.scan_misses/.test(c.text)).map((c) => c.values);
  it("records an unknown barcode automatically (barcode and reason only)", async () => {
    const sql = sqlFor(false).on(/insert into cpdb\.scan_misses/, []);
    await productHandler({ sql, user: null }, "7702011074294");
    expect(gaps(sql)).toEqual([["7702011074294", "auto:unknown"]]);
  });
  it("records a found product with missing data", async () => {
    const sql = sqlFor().on(/insert into cpdb\.scan_misses/, []).on(/from cpdb\.products where ean in/, [{ ...prod, ingredients: null, nutrition: null }]);
    expect((await productHandler({ sql, user: null }, "7702011074294")).status).toBe(200);
    expect(gaps(sql)).toEqual([["7702011074294", "auto:no_data:ingredientes,tabla nutricional"]]);
  });
  it("does not record complete products or codes with a bad check digit", async () => {
    const full = sqlFor(); await productHandler({ sql: full, user: null }, "7702011074294"); expect(gaps(full)).toEqual([]);
    const bad = sqlFor(false); await productHandler({ sql: bad, user: null }, "7702011074295"); expect(gaps(bad)).toEqual([]);
  });
  it("still answers when recording fails", async () => {
    const sql = sqlFor(false).on(/insert into cpdb\.scan_misses/, () => { throw new Error("db down"); });
    expect((await productHandler({ sql, user: null }, "7702011074294")).status).toBe(404);
  });
  it("unknown product -> 404 with scan-miss hint", async () => {
    const res = await productHandler({ sql: sqlFor(false).on(/insert into cpdb\.scan_misses/, []), user: null }, "7702011074294");
    expect(res.status).toBe(404); expect(await res.json()).toMatchObject({ found: false, hint: "scan_miss" });
  });
  it("invalid ean -> 400", async () => { await expect(productHandler({ sql: sqlFor() }, "12")).rejects.toMatchObject({ status: 400 }); });
  it("guest fit endpoint computes the personal layer from a posted profile", async () => {
    const res = await fitHandler({ sql: sqlFor() }, "7702011074294", { profile: { allergies: [{ key: "al_milk", severity: "grave" }] } });
    const j = await res.json(); expect(j.verdict.word).toBe("No apto para ti"); expect(res.headers.get("cache-control")).toBe("no-store");
  });
  it("loadProduct passes ean candidates as one comma-separated text param (no jsonb/array params)", async () => {
    const sql = sqlFor(); await loadProduct(sql, "073390008383");
    expect(sql.calls[0].values[0].split(",")).toContain("0073390008383");
  });
});
describe("price history uses the same data rules", () => {
  it("skips per-unit and foreign rows when counting history days", async () => {
    const sql = mockSql([[/./, []]]);
    await fetchProductBundle(sql, { ean: "7700000000000" });
    const q = sql.calls.find((c) => /from cpdb\.price_obs/.test(c.text));
    expect(q.values).toEqual(["7700000000000", PRICE_RULES.min_cop, PRICE_RULES.foreign_suffix, [...PRICE_RULES.foreign_sources, ...PRICE_RULES.closed_sources].join(",")]);
  });
});
