import { describe, it, expect } from "vitest";
import { buildProductResponse } from "../src/product.js";
const per_100 = { energy_kcal: 57, protein_g: 0.36, fat_g: 0.14, saturated_fat_g: 0.022, carbohydrates_g: 15.23, fiber_g: 3.1, sugars_g: 9.75, sodium_mg: 1 };
const bundle = { listings: [], history: [], alerts: [], flags: { domain: "food" }, seals: null };
const mk = (source) => buildProductResponse({ ean: "20588854", name: "Pera importada x 12 un", ingredients: "Pera", category: "/Frutas/", nutrition: { basis: "100g", source, per_100 } }, bundle);
describe("reference values", () => {
  it("never says the values come from the package", () => {
    const r = mk("usda_reference");
    expect(r.score.value).toBeGreaterThan(80);
    expect(r.score.confidence_label).toBe("Valor de referencia (USDA), no es de la etiqueta");
    expect(r.disclaimer).toContain("valores de referencia");
    expect(r.nutrition.reference).toBe(true);
  });
  it("a real label keeps its text", () => {
    const r = mk("ocr-v6");
    expect(r.score.confidence_label).toContain("del empaque");
    expect(r.nutrition.reference).toBe(false);
  });
});
