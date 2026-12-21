import { describe, it, expect } from "vitest";
import { parseLabel, toRows, servingOf, sanity } from "../src/labelparse.js";

// Build Vision-like boxes: a table with label column x~0.25, per-100 column x~0.6, per-serving column x~0.82
const box = (t, x, y, w = 0.12, h = 0.02) => ({ t, x, y, w, h });
function table(rows, { header = true, jitter = 0, order = ["100", "ps"], serving = "Tamaño de porción: 1 unidad (30 g)" } = {}) {
  const L = [box("INFORMACIÓN NUTRICIONAL", 0.5, 0.05, 0.5), box(serving, 0.4, 0.09, 0.6)];
  if (header) { const c = order[0] === "100" ? [0.6, 0.82] : [0.82, 0.6]; L.push(box("Por 100 g", order[0] === "100" ? 0.6 : 0.82, 0.13), box("Por porción", order[0] === "100" ? 0.82 : 0.6, 0.13)); }
  rows.forEach(([lab, a, b], i) => {
    const y = 0.17 + i * 0.04 + (jitter ? (i % 2 ? jitter : -jitter) : 0);
    L.push(box(lab, 0.22, y, 0.2));
    const vals = order[0] === "100" ? [a, b] : [b, a];
    if (vals[0] != null) L.push(box(vals[0], 0.6, y + (jitter ? 0.0006 * i : 0)));
    if (vals[1] != null) L.push(box(vals[1], 0.82, y));
  });
  return L;
}
const GALLETA = [["Calorías (kcal)", "480", "144"], ["Grasa total", "20 g", "6 g"], ["Grasa saturada", "9 g", "2.7 g"], ["Grasa trans", "0 g", "0 g"],
  ["Carbohidratos totales", "64 g", "19.2 g"], ["Fibra dietaria", "2 g", "0.6 g"], ["Azúcares totales", "28 g", "8.4 g"], ["Proteína", "6 g", "1.8 g"], ["Sodio", "400 mg", "120 mg"]];
const ING = [box("INGREDIENTES: Harina de trigo fortificada, azúcar, grasa vegetal de palma, sal, polvo de hornear.", 0.5, 0.7, 0.9), box("CONTIENE: TRIGO. PUEDE CONTENER TRAZAS DE LECHE.", 0.5, 0.75, 0.9), box("Reg. Sanitario INVIMA RSAA-123456-2020", 0.5, 0.8, 0.9)];

describe("labelparse - two column table", () => {
  it("reads 100 g and per-serving columns", () => {
    const r = parseLabel([{ lines: [...table(GALLETA), ...ING] }]);
    expect(r.nutrition.per_100).toMatchObject({ energy_kcal: 480, fat_g: 20, saturated_fat_g: 9, carbohydrates_g: 64, sugars_g: 28, protein_g: 6, sodium_mg: 400 });
    expect(r.nutrition.per_serving).toMatchObject({ energy_kcal: 144, fat_g: 6, sodium_mg: 120 });
    expect(r.nutrition.serving_g).toBe(30);
    expect(r.ingredients).toMatch(/^Harina de trigo fortificada/);
    expect(r.extras.allergens_contains).toEqual(["trigo"]);
    expect(r.extras.allergens_traces).toEqual(["leche"]);
    expect(r.extras.registro).toBe("RSAA-123456-2020");
    expect(r.issues).not.toContain("no_nutrition_table");
  });
  it("handles per-serving column first (old layout)", () => {
    const r = parseLabel([{ lines: table(GALLETA, { order: ["ps", "100"] }) }]);
    expect(r.nutrition.per_100.fat_g).toBe(20); expect(r.nutrition.per_serving.fat_g).toBe(6);
  });
  it("tolerates tilted photos (row y jitter)", () => {
    const r = parseLabel([{ lines: table(GALLETA, { jitter: 0.004 }) }]);
    expect(r.nutrition.per_100.protein_g).toBe(6); expect(r.nutrition.per_100.sodium_mg).toBe(400);
  });
  it("derives per 100 from a single per-serving column", () => {
    const rows = GALLETA.map(([l, , s]) => [l, null, s]);
    const lines = table(rows, { header: false }).filter((b) => b.x !== 0.6);
    const r = parseLabel([{ lines }]);
    expect(r.nutrition.derived_from_serving).toBe(true);
    expect(r.nutrition.per_100.fat_g).toBe(20); expect(r.issues).toContain("per_100_derived_from_serving");
  });
  it("rejects an impossible table instead of storing it", () => {
    const bad = GALLETA.map((r) => (r[0] === "Grasa total" ? [r[0], "200 g", "60 g"] : r));
    const r = parseLabel([{ lines: table(bad) }]);
    expect(r.nutrition).toBeNull();
    expect(r.issues.join()).toMatch(/rejected/);
  });
  it("splits glued values in one box ('400mg120mg')", () => {
    const lines = table(GALLETA).filter((b) => !(b.x === 0.6 && b.y > 0.48) && !(b.x === 0.82 && b.y > 0.48));
    lines.push(box("400mg120mg", 0.71, 0.17 + 8 * 0.04, 0.3));
    const r = parseLabel([{ lines }]);
    expect(r.nutrition.per_100.sodium_mg).toBe(400); expect(r.nutrition.per_serving.sodium_mg).toBe(120);
  });
  it("estimates missing kcal and flags it", () => {
    const rows = GALLETA.filter((r) => !/Calor/.test(r[0]));
    const r = parseLabel([{ lines: table(rows) }]);
    expect(r.nutrition.per_100.energy_kcal).toBeGreaterThan(400); expect(r.issues).toContain("energy_estimated");
  });
});

describe("labelparse - text fallback and multi photo", () => {
  it("reads inline text", () => {
    const r = parseLabel([{ text: "Información Nutricional (100 g): Calorías 292 kcal, Grasa total 20 g, Grasa saturada 8 g, Carbohidratos totales 25 g, Azúcares 4 g, Proteína 5 g, Sodio 300 mg" }]);
    expect(r.nutrition.per_100).toMatchObject({ energy_kcal: 292, fat_g: 20, saturated_fat_g: 8, carbohydrates_g: 25, protein_g: 5, sodium_mg: 300 });
  });
  it("combines nutrition from photo 1 and ingredients from photo 2", () => {
    const r = parseLabel([{ lines: table(GALLETA) }, { lines: ING }]);
    expect(r.nutrition.per_100.fat_g).toBe(20); expect(r.ingredients).toMatch(/azúcar/i);
  });
  it("no table, ingredients only (cosmetic) -> care domain", () => {
    const r = parseLabel([{ text: "INGREDIENTS: Aqua, Sodium Laureth Sulfate, Glycerin, Parfum, Cocamidopropyl Betaine, Citric Acid, Phenoxyethanol" }]);
    expect(r.nutrition).toBeNull(); expect(r.domain_hint).toBe("care"); expect(r.ingredients).toMatch(/Aqua/);
  });
  it("serving size parser", () => {
    expect(servingOf("Tamaño de porción: Aprox. 10 uds. (30 g)").g).toBe(30);
    expect(servingOf("Tamano de porcion: 200 ml").g).toBe(200);
  });
});
