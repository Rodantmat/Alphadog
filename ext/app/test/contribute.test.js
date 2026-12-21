import { describe, it, expect, beforeEach } from "vitest";
import { contributeHandler, retakeHint } from "../src/contribute.js";
import { mockSql, req } from "./helpers.js";
import { _clearMemoryLimits } from "../src/lib/ratelimit.js";

const EAN = "7702011074294";
const text = "Información Nutricional Tamaño de porción: 1 unidad (30 g) Por 100 g Por porción Calorías 480 kcal 144 kcal Grasa total 20 g 6 g Grasa saturada 9 g 2.7 g Carbohidratos totales 64 g 19.2 g Azúcares totales 28 g 8.4 g Proteína 6 g 1.8 g Sodio 400 mg 120 mg INGREDIENTES: Harina de trigo, azúcar, grasa de palma, sal. CONTIENE: TRIGO.";
const stored = { ean: EAN, name: "Galleta X", brand: null, quantity: null, category: null, ingredients: "Harina de trigo, azúcar, grasa de palma, sal.",
  nutrition: { source: "app-vision-v1", per_100: { energy_kcal: 480, fat_g: 20, saturated_fat_g: 9, carbohydrates_g: 64, sugars_g: 28, protein_g: 6, sodium_mg: 400 }, per_serving: null, serving_g: 30 },
  seals: null, allergens: ["trigo"], img1: null, img2: null, img3: null, img_r2: null, n_sources: 1, updated_at: new Date().toISOString() };
function sqlWith({ existing = null } = {}) {
  let inserted = false;
  return mockSql([
    [/insert into cpdb\.rate_limits/, [{ n: 1 }]],
    [/insert into cpdb\.label_reads/, []],
    [/from cpdb\.products where ean in/, () => (existing || inserted ? [existing || stored] : [])],
    [/from cpdb\.listings where ean = \? and coalesce/, []],
    [/insert into cpdb\.products/, () => { inserted = true; return []; }],
    [/update cpdb\.products set ingredients/, []],
    [/from cpdb\.product_flags/, []], [/from cpdb\.seals_final/, []], [/from cpdb\.listings where ean/, []], [/from cpdb\.price_obs/, [{}]], [/from cpdb\.alert_matches/, []],
  ]);
}
beforeEach(() => _clearMemoryLimits());
describe("contribute", () => {
  it("creates a product from a label photo and returns a scored result", async () => {
    const sql = sqlWith();
    const r = await contributeHandler({ sql }, { ean: EAN, name: "Galleta X", photos: [{ text }] }, req("/api/contribute", { method: "POST" }));
    const b = await r.json();
    expect(b.ok).toBe(true); expect(b.got).toEqual({ nutrition: true, ingredients: true });
    expect(b.result.found).toBe(true); expect(b.result.score.value).not.toBeNull(); expect(b.result.nutrition.per_100.fat_g).toBe(20);
    expect(sql.calls.some((c) => /insert into cpdb\.products/.test(c.text))).toBe(true);
    expect(sql.calls.some((c) => /insert into cpdb\.label_reads/.test(c.text))).toBe(true);
  });
  it("unreadable photo stores the read for the crawler, creates no product, and asks for a retake", async () => {
    const sql = sqlWith();
    const b = await (await contributeHandler({ sql }, { ean: EAN, photos: [{ text: "lorem ipsum borroso" }] }, req("/x"))).json();
    expect(b.ok).toBe(false); expect(b.retake).toContain("nutrition");
    expect(sql.calls.some((c) => /insert into cpdb\.products/.test(c.text))).toBe(false);
  });
  it("does not overwrite an existing label table (update only fills gaps)", async () => {
    const sql = sqlWith({ existing: stored });
    await contributeHandler({ sql }, { ean: EAN, photos: [{ text }] }, req("/x"));
    const up = sql.calls.find((c) => /update cpdb\.products set ingredients/.test(c.text));
    expect(up.text).toMatch(/case when nutrition is null or nutrition->>'quality' = 'suspect'/);
  });
  it("validates ean, photo count and rate limit", async () => {
    await expect(contributeHandler({ sql: sqlWith() }, { ean: "123", photos: [{ text }] }, req("/x"))).rejects.toMatchObject({ status: 400 });
    await expect(contributeHandler({ sql: sqlWith() }, { ean: EAN, photos: [] }, req("/x"))).rejects.toMatchObject({ status: 400 });
    const sql = mockSql([[/insert into cpdb\.rate_limits/, [{ n: 26 }]]]);
    await expect(contributeHandler({ sql }, { ean: EAN, photos: [{ text }] }, req("/x"))).rejects.toMatchObject({ status: 429 });
  });
  it("hints", () => { expect(retakeHint(["no_nutrition_table", "no_ingredients"])).toEqual(["nutrition", "ingredients"]); });
});
