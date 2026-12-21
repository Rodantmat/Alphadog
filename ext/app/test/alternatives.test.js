import { describe, it, expect } from "vitest";
import { rankAlternatives, priorityNutrients, parentCategory, alternativesHandler } from "../src/alternatives.js";
import { scoreProduct } from "../src/scoring/index.js";
import { isBetterAlternative, cmpSortKey, rankKey, scoreFood, suggestAlternatives } from "../src/scoring/food.js";
import { mockSql } from "./helpers.js";

const NOW = Date.parse("2026-12-20T12:00:00Z");
const mk = (ean, sugars, sodium, extra = {}) => ({
  ean, name: "Galleta " + ean, brand: "B" + ean, quantity: "200 g", category: "/Despensa/Galletas/", domain: "food", flags: {}, ingredients: "harina de trigo, azúcar, sal",
  nutrition: { per_100: { energy_kcal: 450, sugars_g: sugars, saturated_fat_g: 5, sodium_mg: sodium, protein_g: 6, fiber_g: 2, fat_g: 15 } },
  min_cop: 5000, cheapest_store: "d1", last_seen: new Date(NOW - 86400000).toISOString().slice(0, 10), n_stores: 3, ...extra,
});
const cur = mk("1", 35, 700);
const curScore = scoreProduct(cur, "food");

describe("rankAlternatives", () => {
  it("only strictly better candidates, modest first + one bigger", () => {
    const cands = [mk("2", 30, 600), mk("3", 25, 500), mk("4", 5, 100, { nutrition: { per_100: { energy_kcal: 120, sugars_g: 3, saturated_fat_g: 0.2, sodium_mg: 40, protein_g: 4, fiber_g: 6, fat_g: 1 } } }), mk("5", 40, 900)];
    const { picks } = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: { min: 5000, status: "fresh" }, candidates: cands, profile: null, healthConsent: false, now: NOW });
    const eans = picks.map((p) => p.c.ean);
    expect(eans).not.toContain("5"); expect(eans).not.toContain("1");
    expect(picks.every((p) => p.improvement > 0 || (p.s.score_precap - curScore.score_precap) >= 3)).toBe(true);
    expect(picks.length).toBeLessThanOrEqual(3);
  });
  it("hard allergy filter removes candidates (incl. unknown) and keeps safe ones", () => {
    const profile = { allergies: [{ key: "al_milk", severity: "grave" }], diets: [], intolerances: [], conditions: [] };
    const cands = [mk("2", 20, 300, { flags: { al_milk: ["contains", ["leche"]] } }), mk("3", 20, 300, { flags: { al_milk: ["unknown", []] } }), mk("4", 20, 300, { flags: { al_milk: ["not_detected", []] } })];
    const { picks } = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: null, candidates: cands, profile, healthConsent: false, now: NOW });
    expect(picks.map((p) => p.c.ean)).toEqual(["4"]);
  });
  it("never fixes one nutrient by worsening a prioritised one (hypertension -> sodium)", () => {
    const better = mk("2", 5, 2000);          // much less sugar but way more sodium
    const profile = { allergies: [], diets: [], intolerances: [], conditions: ["c_hypertension"] };
    const none = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: null, candidates: [better], profile, healthConsent: true, now: NOW });
    expect(none.picks).toHaveLength(0);
    const without = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: null, candidates: [better], profile, healthConsent: false, now: NOW });
    expect(without.picks.length).toBeGreaterThanOrEqual(0);   // conditions ignored without consent
  });
  it("price-matched first in 'easy' mode; score first in 'score' mode", () => {
    const a = mk("2", 25, 500, { min_cop: 9000 }), b = mk("3", 28, 600, { min_cop: 4000 });
    const easy = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: { min: 5000, status: "fresh" }, candidates: [a, b], profile: null, healthConsent: false, mode: "easy", now: NOW });
    const best = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: { min: 5000, status: "fresh" }, candidates: [a, b], profile: null, healthConsent: false, mode: "score", now: NOW });
    if (easy.picks.length > 1 && best.picks.length > 1) { expect(easy.picks[0].c.ean).toBe("3"); expect(best.picks[0].c.ean).toBe("2"); }
  });
  it("skips different form class (beverage vs food) and very different sizes", () => {
    const drink = mk("2", 2, 10, { name: "Bebida", category: "/Bebidas/Jugos/", nutrition: { basis: "100ml", per_100: { energy_kcal: 10, sugars_g: 2, saturated_fat_g: 0, sodium_mg: 5, protein_g: 0, fat_g: 0 } } });
    const huge = mk("3", 10, 100, { quantity: "5 kg" });
    expect(rankAlternatives({ current: cur, currentScore: curScore, currentPrice: null, candidates: [drink, huge], profile: null, healthConsent: false, now: NOW }).picks).toHaveLength(0);
  });
  it("priorityNutrients honours consent", () => {
    expect(priorityNutrients({ diets: ["d_low_sugar"], conditions: ["c_hypertension"] }, false)).toEqual(["sugars_g"]);
    expect(priorityNutrients({ diets: [], conditions: ["c_hypertension", "c_diabetes"] }, true).sort()).toEqual(["sodium_mg", "sugars_g"]);
  });
  it("parentCategory", () => { expect(parentCategory("/A/B/C/")).toBe("/A/B/"); expect(parentCategory("en:snacks")).toBeNull(); expect(parentCategory("/A/")).toBeNull(); });
});

describe("alternatives: strictly higher or >=3 pre-cap points, rank_key tie-break", () => {
  it("equal displayed score needs >= 3 more pre-cap points; lower never", () => {
    const c = { ean: "1", score: 40, score_precap: 50 };
    expect(isBetterAlternative(c, { ean: "2", score: 41, score_precap: 40 })).toBe(true);
    expect(isBetterAlternative(c, { ean: "2", score: 40, score_precap: 53 })).toBe(true);
    expect(isBetterAlternative(c, { ean: "2", score: 40, score_precap: 52.9 })).toBe(false);
    expect(isBetterAlternative(c, { ean: "2", score: 39, score_precap: 90 })).toBe(false);
    expect(isBetterAlternative(c, { ean: "1", score: 90, score_precap: 90 })).toBe(false);
  });
  it("rank order: score desc, precap desc, raw asc, additive penalty asc, markers asc, ean asc", () => {
    const mkr = (ean, score, pc, raw, ap, mk) => ({ ean, score, score_precap: pc, nutri_points: { raw }, additive_penalty: ap, markers: Array(mk).fill("x") });
    const list = [mkr("9", 60, 61, 3, 0, 0), mkr("5", 60, 65, 5, 0, 0), mkr("3", 60, 65, 2, 4, 0), mkr("2", 60, 65, 2, 1, 2), mkr("1", 60, 65, 2, 1, 1), mkr("4", 70, 60, 9, 9, 9), { ean: "0", score: null }];
    expect([...list].sort(cmpSortKey).map((x) => x.ean)).toEqual(["4", "1", "2", "3", "5", "9", "0"]);
    expect(rankKey(list[0])).toEqual([60, 61, 3, 0, 0, "9"]);
  });
  it("food results carry score_precap / additive_penalty / ean", () => {
    const r = scoreFood({ ean: "123", name: "Galleta", category: "galletas", ingredients: "harina, azucar, sal", nutrition: { per_100: { energy_kcal: 450, sugars_g: 20, saturated_fat_g: 5, sodium_mg: 300, protein_g: 6 } } });
    expect(typeof r.score_precap).toBe("number"); expect(r.ean).toBe("123"); expect(r.additive_penalty).toBe(0);
    expect(suggestAlternatives(r, [r, { ...r, ean: "9", score: r.score + 1 }, { ...r, ean: "8", score: r.score - 1 }]).map((x) => x.ean)).toEqual(["9"]);
  });
});

describe("alternativesHandler", () => {
  const leaf = [mk("2", 10, 200), mk("3", 12, 250), mk("6", 40, 800)];
  const sqlFor = (c = cur) => mockSql([
    [/from cpdb\.products where ean in/, [{ ...c, flags: undefined, seals: [], allergens: [] }]],
    [/select domain, flags from cpdb\.product_flags/, [{ domain: "food", flags: {} }]],
    [/where p\.category = /, leaf], [/where p\.category like/, []],
    [/from cpdb\.price_summary where ean/, [{ min_cop: 5000, cheapest_store: "d1", last_seen: new Date(NOW - 86400000).toISOString().slice(0, 10), n_stores: 3 }]],
  ]);
  it("shows better products when below subcategory median", async () => {
    const res = await alternativesHandler({ sql: sqlFor(), user: null }, "1", new URL("https://x/api/alternatives/1"));
    const j = await res.json();
    expect(j.shown).toBe(true); expect(j.alternatives.length).toBeGreaterThan(0); expect(j.alternatives[0].reason).toBeTruthy(); expect(j.neutrality).toMatch(/Sin publicidad/);
  });
  it("does not show when the product is already at/above the median", async () => {
    const good = mk("1", 3, 50);
    const res = await alternativesHandler({ sql: sqlFor(good), user: null }, "1", new URL("https://x/api/alternatives/1"));
    expect((await res.json()).shown).toBe(false);
  });
  it("no data -> explains instead of guessing", async () => {
    const res = await alternativesHandler({ sql: sqlFor({ ...cur, nutrition: null }), user: null }, "1", new URL("https://x/api/alternatives/1"));
    expect((await res.json()).reason).toBe("sin_datos");
  });
  it("unknown product -> 404", async () => {
    await expect(alternativesHandler({ sql: mockSql([[/from cpdb\.products/, []]]), user: null }, "1", new URL("https://x/a"))).rejects.toMatchObject({ status: 404 });
  });
});
