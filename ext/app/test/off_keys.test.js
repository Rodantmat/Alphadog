import { describe, it, expect } from "vitest";
import { scoreProduct, normalizeOffNutrition } from "../src/scoring/index.js";
describe("Open Food Facts keys", () => {
  const off = { ean: "1", name: "Mermelada Mora", category: "/Despensa/Mermeladas/", nutrition: { per_100: { "energy-kcal_100g": 267, fat_100g: 0, "saturated-fat_100g": 0, carbohydrates_100g: 66.7, sugars_100g: 53.3, proteins_100g: 0, fiber_100g: 0, sodium_100g: 0.288 } } };
  it("maps *_100g to standard keys, sodium g -> mg", () => {
    const p = normalizeOffNutrition(off).nutrition.per_100;
    expect(p.energy_kcal).toBe(267); expect(p.sugars_g).toBe(53.3); expect(p.sodium_mg).toBe(288);
  });
  it("does not overwrite standard keys", () => {
    const p = normalizeOffNutrition({ nutrition: { per_100: { sugars_g: 9, sugars_100g: 50 } } }).nutrition.per_100;
    expect(p.sugars_g).toBe(9);
  });
  it("an OFF-keyed product now gets a score instead of Sin datos", () => {
    expect(scoreProduct(off, "food").score).not.toBeNull();
  });
});
