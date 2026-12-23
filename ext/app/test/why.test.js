import { describe, it, expect } from "vitest";
import fs from "node:fs";
import { buildWhy, whyStatus } from "../src/why.js";
import { scoreProduct } from "../src/scoring/index.js";
import { buildProductResponse } from "../src/product.js";
import { normalize } from "../public/js/api.js";
import { kindOf, scoreState, confidenceOf, whoCapApplied } from "../public/js/score.js";

const food = { ean: "1", name: "Galleta", brand: "Marca A", domain: "food", category: "/Despensa/Galletas/", ingredients: "harina de trigo, azúcar, aceite de palma, saborizante",
  nutrition: { per_100: { energy_kcal: 480, sugars_g: 35, saturated_fat_g: 9, sodium_mg: 400, protein_g: 5, fiber_g: 1, fat_g: 20 } } };
const respond = (p) => buildProductResponse({ seals: [], allergens: [], updated_at: null, flags: {}, ...p }, { flags: { domain: p.domain, flags: {} }, seals: null, listings: [], history: {}, alerts: [] }, { now: 0 });
const why = (p) => respond(p).why;
const rows = (f) => { const x = JSON.parse(fs.readFileSync(new URL(`./rows_${f}.json`, import.meta.url))); return Array.isArray(x) ? x : x.rows; };
const json = (f) => JSON.parse(fs.readFileSync(new URL(f, import.meta.url)));

describe("why this score", () => {
  it("food: plain reasons, each with a source, bad and good tones", () => {
    const w = why(food);
    expect(w.status).toBe("scored");
    expect(w.items.length).toBeGreaterThan(1);
    expect(w.items.some((i) => i.title === "Le corresponden sellos de advertencia" && i.tone === "bad")).toBe(true);
    for (const i of w.items) { expect(i.title).toBeTruthy(); expect(i.detail).toBeTruthy(); expect(i.source.label).toBeTruthy(); expect(i.source.url === null || i.source.url.startsWith("https://")).toBe(true); expect(i).not.toHaveProperty("weight"); }
  });
  it("is brand-neutral: swapping the brand changes nothing", () => {
    for (const p of [food, ...["care", "clean", "supp"].flatMap((f) => rows(f).slice(0, 40))]) {
      const a = respond({ ...p, brand: "Marca A" }), b = respond({ ...p, brand: "Otra Marca Z" });
      expect(b.score.value).toBe(a.score.value);
      expect(b.why).toEqual(a.why);
    }
  });
  it.each(["care", "clean", "supp"])("%s rows: status matches the score and every item is sourced", (f) => {
    for (const p of rows(f)) {
      const s = scoreProduct(p, p.domain), w = buildWhy(s, {});
      expect(w.status).toBe(whyStatus(s));
      if (w.status === "scored") expect(w.items.length).toBeGreaterThan(0);
      if (w.status === "not_applicable") expect(w.items).toEqual([]);
      expect(JSON.stringify(w)).not.toMatch(/undefined|NaN|\[object/);
      for (const i of w.items) expect(i.source.label).toBeTruthy();
    }
  });
  it("a cap is only mentioned when it actually held the score back", () => {
    const base = { model: "food", band: "Mala", detail: {}, caps: ["who_gate<=74"] };
    const has = (score) => buildWhy({ ...base, score }).items.some((i) => i.title.includes("Excelente"));
    expect(has(19)).toBe(false);
    expect(has(74)).toBe(true);
  });
  it("status: unrated, medicine info, not applicable", () => {
    expect(whyStatus({ score: null, band: "Sin datos", model: "food", detail: {} })).toBe("unrated");
    expect(whyStatus({ score: null, band: "Informacion", model: "supp", detail: {} })).toBe("info");
    expect(whyStatus({ score: null, band: "No aplica", model: "care", detail: {} })).toBe("not_applicable");
    expect(whyStatus({ score: null, model: "none" })).toBe("not_applicable");
    expect(whyStatus({ score: 0, model: "food" })).toBe("scored");
  });
});

describe("result screen state", () => {
  it("unrated food asks for the missing data", () => {
    const r = respond({ ...food, ingredients: null, nutrition: null }), vm = normalize(r);
    expect(r.why.status).toBe("unrated");
    expect(r.why.summary).toMatch(/^Sin calificar/);
    expect(scoreState(vm)).toBe("unrated");
    const c = confidenceOf(vm);
    expect(c).toMatchObject({ level: "sin", key: "badge.sin", contribute: true });
    expect(c.missing).toEqual(["ingredients", "nutrition"]);
  });
  it("non-food never asks for a nutrition table and objects are not asked at all", () => {
    const shampoo = respond({ ean: "2", name: "Shampoo", brand: "x", domain: "personal_care", ingredients: null, nutrition: null });
    expect(confidenceOf(normalize(shampoo)).missing).toEqual(["ingredients"]);
    const bag = respond({ ean: "3", name: "Bolsa de basura", brand: "x", domain: "cleaning", category: "/Aseo/Bolsas/", ingredients: null, nutrition: null });
    expect(bag.why.status).toBe("not_applicable");
    expect(bag.data_quality.can_contribute).toBe(false);
    expect(confidenceOf(normalize(bag))).toMatchObject({ contribute: false, missing: [] });
  });
  it("kindOf trusts the engine model and falls back to the domain", () => {
    expect(kindOf("care", "food")).toBe("care");
    expect(kindOf(null, "medicine")).toBe("supp");
    expect(kindOf(null, "cleaning")).toBe("clean");
    expect(kindOf(undefined, undefined)).toBe("food");
  });
  it("confidence levels follow the engine confidence", () => {
    const vm = (confidence) => ({ score: { confidence }, kind: "food", hasIngredients: true, hasNutrition: true });
    expect([0.9, 0.6, 0.2].map((c) => confidenceOf(vm(c)).level)).toEqual(["alta", "media", "baja"]);
  });
});

describe("copy", () => {
  const langs = Object.fromEntries(["es-CO", "en", "pt", "fr"].map((l) => [l, json(`../public/i18n/${l}.json`)]));
  it("new keys exist in every language", () => {
    const keys = Object.keys(langs["es-CO"]).filter((k) => /^(badge|confd|missing|contrib|why|verdict|ing)\./.test(k));
    for (const k of ["badge.alta", "badge.media", "badge.baja", "badge.sin", "missing.ingredients", "missing.nutrition", "missing.nutrition_values", "missing.ingredients_clear", "verdict.info", "verdict.na"]) expect(keys).toContain(k);
    for (const [l, d] of Object.entries(langs)) for (const k of keys) expect(d[k], `${l} ${k}`).toBeTruthy();
  });
  it("app-config overrides point to real strings and say 'Sin calificar'", () => {
    const o = json("../src/app_config.json").strings["es-CO"];
    for (const k of Object.keys(o)) expect(langs["es-CO"], k).toHaveProperty([k]);
    expect(o["band.nodata"]).toBe("Sin calificar");
  });
});

describe("claims we cannot back", () => {
  it("no printed seals on record -> we never call the label wrong", () => {
    for (const seals of [null, []]) {
      const r = respond({ ...food, seals });
      expect(r.seals.computed.length).toBeGreaterThan(0);
      expect(r.seals.mismatch).toBe(false);
    }
    expect(respond({ ...food, seals: ["EXCESO EN SODIO"] }).seals.mismatch).toBe(true);
  });
  it("the WHO cap chip only shows when the cap held the score back", () => {
    expect(whoCapApplied({ value: 16, caps: ["who_gate<=74"] })).toBe(false);
    expect(whoCapApplied({ value: 74, caps: ["who_gate<=74"] })).toBe(true);
    expect(whoCapApplied({ value: 80, caps: [] })).toBe(false);
    expect(whoCapApplied(null)).toBe(false);
  });
});
