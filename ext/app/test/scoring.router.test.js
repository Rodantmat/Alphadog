import { describe, it, expect, afterEach } from "vitest";
import { scoreProduct, registerScorer, unregisterScorer, clearScorer, verdictFor, routeProduct } from "../src/scoring/index.js";

const water = { name: "Agua mineral", category: "Aguas", ingredients: "agua", nutrition: { per_100: { energy_kcal: 0, sugars_g: 0, saturated_fat_g: 0, sodium_mg: 1, protein_g: 0 }, basis: "100ml" } };
const per = { energy_kcal: 120, sugars_g: 3, saturated_fat_g: 1, sodium_mg: 50, protein_g: 4 };
describe("scoring router", () => {
  afterEach(() => { for (const m of ["care", "clean", "supp"]) unregisterScorer(m); });
  it("food domain uses the food engine", () => {
    const s = scoreProduct(water, "food");
    expect(s.model).toBe("food"); expect(s.available).toBe(true); expect(s.score).toBe(100); expect(s.band).toBe("Excelente");
  });
  it("without a registered scorer a model answers an honest Sin datos", () => {
    for (const m of ["care", "clean", "supp"]) clearScorer(m);
    for (const d of ["personal_care", "cleaning", "supplement"]) {
      const s = scoreProduct({ name: "Producto " + d }, d);
      expect(s.score).toBeNull(); expect(s.band).toBe("Sin datos"); expect(s.available).toBe(false); expect(s.reasons[0]).toMatch(/preparación/);
    }
  });
  it("registerScorer overrides a model and unregisterScorer restores the built-in", () => {
    registerScorer("care", () => ({ score: 61, band: "Bueno", reasons: [], seals: [], caps: [], additives: [], markers: [], parts: {}, confidence: 0.9, version: "x" }));
    const s = scoreProduct({ name: "Shampoo" }, "personal_care");
    expect(s.score).toBe(61); expect(s.model).toBe("care"); expect(s.available).toBe(true);
    unregisterScorer("care");
    expect(scoreProduct({ name: "Shampoo" }, "personal_care").version).toMatch(/^score_care/);
  });
  it("tobacco is never scored; pet food without ingredients has no score", () => {
    expect(scoreProduct(water, "tobacco").score).toBeNull();
    const pet = scoreProduct({ name: "Dog chow" }, "pet");
    expect(pet.score).toBeNull(); expect(pet.available).toBe(false);
  });
  it("verdict: personal hard fail overrides the band; no colour on missing data; medicines show Informacion", () => {
    expect(verdictFor({ score: 80, band: "Excelente" }, { hard_fail: true })).toEqual({ word: "No apto para ti", tone: "danger" });
    expect(verdictFor({ score: null, band: "Sin datos" }, null).tone).toBe("unknown");
    expect(verdictFor({ score: 30, band: "Regular" }, { hard_fail: false }).word).toBe("Regular");
    expect(verdictFor({ score: null, band: "Informacion" }, null)).toEqual({ word: "Información", tone: "info" });
    expect(verdictFor({ score: null, band: "No aplica" }, null).tone).toBe("unknown");
  });
});

describe("domain routing by what the product is", () => {
  const m = (p, d) => routeProduct(p, d).model;
  it("supplements filed under other / personal_care / medicine / cleaning are scored as supplements", () => {
    expect(m({ name: "Vitamina C 1000 mg tabletas masticables", category: "Salud" }, "other")).toBe("supp");
    expect(m({ name: "Melatonina gomitas 5 mg", category: "Cuidado personal" }, "personal_care")).toBe("supp");
    expect(m({ name: "Clorofila liquida 500 ml", category: "Aseo" }, "cleaning")).toBe("supp");
    expect(m({ name: "Vitamina D3 2000 UI capsulas" }, "medicine")).toBe("supp");
  });
  it("cleaning bucket: aseo/agua are not cleaners; real cleaners and misfiled care are", () => {
    expect(m({ name: "Agua mineral sin gas", category: "Aseo", nutrition: { per_100: per } }, "cleaning")).toBe("food");
    expect(m({ name: "Detergente liquido ropa", category: "Aseo del hogar" }, "cleaning")).toBe("clean");
    expect(m({ name: "Shampoo reparador 400 ml", category: "Aseo" }, "cleaning")).toBe("care");
  });
  it("misfiled products in food: only without a nutrition table", () => {
    expect(m({ name: "Detergente en polvo", category: "Hogar" }, "food")).toBe("clean");
    expect(m({ name: "Limpiador crema de leche", category: "Lacteos", nutrition: { per_100: per } }, "food")).toBe("food");
    expect(m({ name: "Galletas de avena", category: "Snacks", nutrition: { per_100: per } }, "food")).toBe("food");
  });
  it("personal_care default is care; medicine is the information card (band Informacion, no score)", () => {
    expect(m({ name: "Crema hidratante" }, "personal_care")).toBe("care");
    const s = scoreProduct({ name: "Acetaminofen 500 mg tabletas", category: "Medicamentos", ingredients: "acetaminofen 500 mg" }, "medicine");
    expect(s.model).toBe("supp"); expect(s.score).toBeNull(); expect(s.band).toBe("Informacion"); expect(s.available).toBe(false);
    expect(s.detail.medicine.active_ingredients[0].name).toMatch(/Acetaminofen/);
  });
  it("normalised output is what the product endpoint reads", () => {
    const s = scoreProduct({ ean: "1", name: "Detergente liquido ropa", category: "Aseo", ingredients: "agua, tensoactivo aniónico, fragancia, conservante" }, "cleaning");
    expect(s.model).toBe("clean"); expect(typeof s.confidence).toBe("number"); expect(Array.isArray(s.caps)).toBe(true); expect(s.parts).toEqual({ nutrition: null, additives: null, processing: null });
    expect(s.detail.parts).toBeDefined(); expect(s.ean).toBe("1");
  });
});
