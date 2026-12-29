import { describe, it, expect } from "vitest";
import { buildProductResponse, sizeFromName } from "../src/product.js";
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
  it("coffee and tea say the values are for the plain drink", () => {
    const r = buildProductResponse({ ean: "7702032252121", name: "Café molido 500 g", ingredients: "Café", category: "", nutrition: { basis: "100ml", source: "usda_reference", per_100: { energy_kcal: 1, protein_g: 0.12, saturated_fat_g: 0.002, sugars_g: 0, sodium_mg: 2 } } }, bundle);
    expect(r.disclaimer).toContain("preparada solo con agua");
    expect(r.disclaimer).not.toContain("fresco");
  });
  it("a real label keeps its text", () => {
    const r = mk("ocr-v6");
    expect(r.score.confidence_label).toContain("del empaque");
    expect(r.nutrition.reference).toBe(false);
  });
});

describe("size from the name", () => {
  it("one clear size only", () => {
    expect(sizeFromName("Rosquillas Integral Naturela Arroz X 36g")).toBe("36 g"); expect(sizeFromName("Agua Brisa 1.5 Lt")).toBe("1.5 L"); expect(sizeFromName("Achiras BIMBO x6und (150  gr)")).toBeNull();
    expect(sizeFromName("Achiras Celio x 180 G x 6 Und")).toBeNull(); expect(sizeFromName("Arroz blanco")).toBeNull();
  });
});
