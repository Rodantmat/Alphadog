import { describe, it, expect } from "vitest";
import { scorePet, parseAnalysis, petContext } from "../src/scoring/pet.js";
import { scoreProduct } from "../src/scoring/index.js";

const dog = (ing, name = "Alimento seco para perros adultos 8 kg") => ({ name, ingredients: ing });
describe("pet food scorer", () => {
  it("no ingredients -> no score, never a guess", () => {
    const s = scorePet({ name: "Dog chow adulto" });
    expect(s.score).toBeNull(); expect(s.band).toBe("Sin datos");
  });
  it("supplements / accessories are out of scope", () => {
    expect(scorePet({ name: "Shampoo para perros", ingredients: "agua, glicerina, aloe" }).score).toBeNull();
    expect(scorePet({ name: "Arena para gatos", ingredients: "bentonita" }).score).toBeNull();
  });
  it("toxic ingredients cap the score and raise a red alert", () => {
    const s = scorePet(dog("Harina de trigo, chocolate, azúcar, xilitol"));
    expect(s.score).toBeLessThanOrEqual(24); expect(s.alerts.some((a) => a.level === "rojo")).toBe(true); expect(s.band).toBe("Malo");
  });
  it("clean meat-first dog food scores well", () => {
    const s = scorePet(dog("Pollo, harina de pollo, arroz, grasa de pollo, tocoferoles mixtos. Alimento completo y balanceado. Proteína 26% min. Grasa 14% min. Humedad 10% max."));
    expect(s.score).toBeGreaterThanOrEqual(75); expect(s.species).toBe("perro"); expect(s.complete_claim).toBe(true);
  });
  it("cat food with low protein is held back and cereal-first is penalised more for cats", () => {
    const cat = scorePet({ name: "Alimento seco para gatos adultos", ingredients: "Maíz, harina de soya, subproductos de pollo, sal. Proteína 18% Grasa 6% Humedad 10%" });
    const dogS = scorePet(dog("Maíz, harina de soya, subproductos de pollo, sal. Proteína 18% Grasa 6% Humedad 10%"));
    expect(cat.score).toBeLessThan(dogS.score); expect(cat.score).toBeLessThanOrEqual(69);
  });
  it("propylene glycol is a red flag for cats but a smaller one for dogs", () => {
    const c = scorePet({ name: "Snack para gatos", ingredients: "Pollo, propilenglicol, glicerina" });
    const d = scorePet({ name: "Snack para perros", ingredients: "Pollo, propilenglicol, glicerina" });
    expect(c.score).toBeLessThanOrEqual(39); expect(d.score).toBeGreaterThan(c.score);
  });
  it("grape seed extract is not treated as whole grapes", () => {
    const s = scorePet(dog("Pollo, arroz, extracto de semilla de uva, tocoferoles"));
    expect(s.score).toBeGreaterThan(50);
  });
  it("treats are scored on ingredients only and say so", () => {
    const s = scorePet({ name: "Snack dental para perros", ingredients: "Harina de papa, glicerina, aceite de pescado. Proteína 6%" });
    expect(s.form).toBe("snack"); expect(s.reasons.join(" ")).toMatch(/snack|premio/i);
  });
  it("HTML residue in ingredients does not break parsing", () => {
    const s = scorePet(dog("&lt;strong&gt;Ingredientes:&lt;/strong&gt; Pollo, arroz, tocoferoles"));
    expect(s.score).not.toBeNull();
  });
  it("guaranteed analysis parser reads common label spellings", () => {
    expect(parseAnalysis("Pt 6% Gr 7% fibra 12% humedad 13% ceniza 5%")).toMatchObject({ protein: 6, fat: 7, fiber: 12, moisture: 13, ash: 5 });
    expect(parseAnalysis("Proteína cruda (mín.) 26,0 %")).toMatchObject({ protein: 26 });
  });
  it("calcium:phosphorus ratio is checked only when both are printed", () => {
    const bad = scorePet(dog("Pollo, arroz. Proteína 26% Grasa 14% Humedad 10% Calcio 0.4% Fósforo 1.2%"));
    expect(bad.reasons.join(" ")).toMatch(/calcio:fósforo/);
    const none = scorePet(dog("Pollo, arroz. Proteína 26% Grasa 14% Humedad 10%"));
    expect(none.reasons.join(" ")).not.toMatch(/calcio:fósforo/);
  });
  it("species and stage come from the name", () => {
    expect(petContext({ name: "Cachorros razas pequeñas 3kg" })).toMatchObject({ species: "perro", stage: "cachorro" });
    expect(petContext({ name: "Pouch pate gatos" })).toMatchObject({ species: "gato", form: "humedo" });
  });
  it("router sends pet domain to the pet scorer", () => {
    const s = scoreProduct({ name: "Alimento para perros", ingredients: "Pollo, arroz, tocoferoles" }, "pet");
    expect(s.model).toBe("pet"); expect(s.available).toBe(true); expect(typeof s.score).toBe("number");
  });
});

import { buildProductResponse, cleanIngredientText } from "../src/product.js";
describe("pet in the product response", () => {
  const bundle = { flags: { domain: "pet", flags: {}, version: "t" }, listings: [], history: [], alerts: [], seals: null };
  const profile = { diets: ["vegano"], allergies: ["leche"], intolerances: [], conditions: [] };
  it("human profile is not applied to pet food and the pet score is returned", () => {
    const r = buildProductResponse({ ean: "1", name: "Alimento para perros", ingredients: "&lt;b&gt;Pollo&lt;/b&gt;, arroz, leche en polvo", quantity: "1kg" }, bundle, { profile });
    expect(r.personal).toBeNull(); expect(r.score.model).toBe("pet"); expect(r.score.value).not.toBeNull();
    expect(r.ingredients.text).not.toMatch(/&lt;|<b>/);
  });
  it("cleanIngredientText", () => { expect(cleanIngredientText("a &amp; b &lt;/strong&gt; c")).toBe("a & b c"); expect(cleanIngredientText(null)).toBeNull(); });
});

describe("data quality block", () => {
  const bundle = { flags: { domain: "pet", flags: {} }, listings: [], history: [], alerts: [], seals: null };
  it("flags missing ingredients and lets the user contribute", () => {
    const r = buildProductResponse({ ean: "2", name: "Alimento para gatos", ingredients: null }, bundle, {});
    expect(r.data_quality.level).toBe("sin_datos"); expect(r.data_quality.missing).toContain("ingredientes"); expect(r.data_quality.can_contribute).toBe(true);
  });
  it("pet disclaimer mentions the vet", () => {
    const r = buildProductResponse({ ean: "3", name: "Alimento para perros", ingredients: "pollo, arroz" }, bundle, {});
    expect(r.disclaimer).toMatch(/veterinario/);
  });
});
