import { describe, it, expect } from "vitest";
import care from "./golden_care.json";
import clean from "./golden_clean.json";
import supp from "./golden_supp.json";
import { scoreCare } from "../src/scoring/care.js";
import { scoreClean } from "../src/scoring/clean.js";
import { scoreSupp, looksLikeSupplement } from "../src/scoring/supp.js";

const check = (golden, fn) => {
  const bad = [];
  for (const { p, e } of golden) {
    const got = JSON.parse(JSON.stringify(fn(p)));
    if (JSON.stringify(sortKeys(got)) !== JSON.stringify(sortKeys(e))) bad.push({ ean: p.ean, name: p.name });
  }
  return bad;
};
const sortKeys = (o) => (Array.isArray(o) ? o.map(sortKeys) : o && typeof o === "object" ? Object.fromEntries(Object.keys(o).sort().map((k) => [k, sortKeys(o[k])])) : o);
const bands = (g) => new Set(g.map((x) => x.e.band));

describe("score_care parity with score_care.py (real DB rows)", () => {
  it(`matches Python on all ${care.length} rows`, () => { expect(care.length).toBeGreaterThanOrEqual(100); expect(check(care, scoreCare)).toEqual([]); });
  it("covers scored and unscored outcomes, prohibited-in-EU facts and several subcategories", () => {
    for (const b of ["Excelente", "Bueno", "Sin datos"]) expect(bands(care).has(b)).toBe(true);
    expect(care.some((x) => x.e.hazards.some((h) => h.class === "prohibited_eu"))).toBe(true);
    expect(new Set(care.map((x) => x.e.subcategory)).size).toBeGreaterThan(8);
  });
});
describe("score_clean parity with score_clean.py (real DB rows)", () => {
  it(`matches Python on all ${clean.length} rows`, () => { expect(clean.length).toBeGreaterThanOrEqual(100); expect(check(clean, scoreClean)).toEqual([]); });
  it("covers scored, Sin datos and No aplica", () => { for (const b of ["Excelente", "Bueno", "Sin datos", "No aplica"]) expect(bands(clean).has(b)).toBe(true); expect(clean.some((x) => x.e.caps.length)).toBe(true); });
});
describe("score_supp parity with score_supp.py (real DB rows)", () => {
  it(`matches Python on all ${supp.length} rows`, () => { expect(supp.length).toBeGreaterThanOrEqual(100); expect(check(supp, (p) => scoreSupp(p))).toEqual([]); });
  it("covers scored suplementos, medicine cards (Informacion, no score), Sin datos and alerts", () => {
    for (const b of ["Bueno", "Informacion", "Sin datos"]) expect(bands(supp).has(b)).toBe(true);
    expect(supp.filter((x) => x.e.band === "Informacion").every((x) => x.e.score === null)).toBe(true);
    expect(supp.some((x) => x.e.alerts.length)).toBe(true);
  });
  it("looksLikeSupplement agrees on obvious cases", () => {
    expect(looksLikeSupplement({ name: "Vitamina C 1000 mg tabletas" })).toBe(true);
    expect(looksLikeSupplement({ name: "Shampoo reparador" })).toBe(false);
    expect(looksLikeSupplement({ name: "Alimento para perros" })).toBe(false);
  });
});
