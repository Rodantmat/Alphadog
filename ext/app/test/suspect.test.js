import { describe, it, expect } from "vitest";
import { hideSuspect, loadProduct, buildProductResponse } from "../src/product.js";

const prod = { ean: "7702011074294", name: "Galletas", category: "/Galletas/", ingredients: "Harina de trigo, azúcar",
  nutrition: { source: "ocr-v6", quality: "suspect", per_100: { energy_kcal: 400, sugars_g: 30, saturated_fat_g: 8, sodium_mg: 300, protein_g: 6, fat_g: 15, fiber_g: 2, carbohydrates_g: 60 } } };

describe("suspect nutrition is hidden until validated", () => {
  it("drops only a suspect table", () => {
    expect(hideSuspect(prod).nutrition).toBeNull();
    const ok = { ...prod, nutrition: { ...prod.nutrition, quality: "verified" } };
    expect(hideSuspect(ok)).toBe(ok);
    expect(hideSuspect(null)).toBeNull();
    expect(hideSuspect(undefined)).toBeUndefined();
  });
  it("loadProduct returns no table, so nothing is shown or scored from it", async () => {
    const p = await loadProduct(async () => [prod], prod.ean);
    expect(p.nutrition).toBeNull();
    const r = buildProductResponse(p, { flags: { domain: "food", flags: {} }, seals: null, listings: [], history: {}, alerts: [] });
    expect(r.nutrition.per_100).toEqual({});
    expect(r.score.value).toBeNull();
    expect(r.data_quality.missing).toContain("tabla nutricional");
  });
});
