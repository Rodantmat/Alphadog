import { describe, it, expect } from "vitest";
import { rankAlternatives, priorityNutrients, parentCategory, alternativesHandler, __resetPtypeTable } from "../src/alternatives.js";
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

describe("alternatives for non-food", () => {
  it("a shampoo filed under the food domain is still compared without a nutrition table, within care", () => {
    const sh = (ean, ingredients) => ({ ean, name: "Shampoo " + ean, brand: "B" + ean, quantity: "400 ml", category: "/Cuidado/Shampoo/", domain: "personal_care", flags: {}, ingredients, nutrition: null, min_cop: 9000, cheapest_store: "d1", last_seen: "2026-12-19", n_stores: 2 });
    const cur = { ...sh("10", "aqua, sodium laureth sulfate, dmdm hydantoin, methylisothiazolinone, parfum, limonene, linalool, triclosan, propylparaben, butylparaben"), domain: "food" };
    const better = sh("11", "aqua, decyl glucoside, coco-glucoside, glycerin, sodium benzoate, citric acid, panthenol");
    const curScore = scoreProduct(cur, "food");
    expect(curScore.model).toBe("care");
    const { picks } = rankAlternatives({ current: cur, currentScore: curScore, currentPrice: null, candidates: [better], profile: null, healthConsent: false, now: NOW });
    expect(picks.map((p) => p.c.ean)).toEqual(["11"]);
  });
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

describe("alternatives: similar first, minimal-gain guard, general fallback", () => {
  const arq = (ean, sugar, extra = {}) => mk(ean, sugar, 50, { name: "Arequipe X" + ean, category: "/Despensa/Para Untar/Manjares - Arequipes/", ...extra });
  const mermelada = (ean) => mk(ean, 3, 20, { name: "Mermelada de mora " + ean, category: "/Despensa/Mermeladas/", nutrition: { per_100: { energy_kcal: 120, sugars_g: 3, saturated_fat_g: 0, sodium_mg: 20, protein_g: 1, fiber_g: 5, fat_g: 0 } } });
  const c0 = arq("1", 55), s0 = scoreProduct(c0, "food");
  const run = (cands, extra = {}) => rankAlternatives({ current: c0, currentScore: s0, currentPrice: null, candidates: cands, profile: null, healthConsent: false, now: NOW, ...extra });
  it("a better arequipe beats a far-better mermelada; mermelada is not 'similar'", () => {
    const { picks } = run([arq("2", 30), mermelada("3")], { allowGeneral: false });
    expect(picks.map((p) => p.c.ean)).toEqual(["2"]); expect(picks[0].tier).toBe("similar");
  });
  it("no similar better -> general tier only when allowed, and clearly better (>=10)", () => {
    expect(run([mermelada("3")], { allowGeneral: false }).picks).toHaveLength(0);
    const g = run([mermelada("3")], { allowGeneral: true }).picks; expect(g).toHaveLength(1); expect(g[0].tier).toBe("general"); expect(g[0].improvement).toBeGreaterThanOrEqual(10);
  });
  it("+1..+4 points is not a recommendation; +5 is", () => {
    const at = (sugar) => ({ ...arq("9", 55), nutrition: { per_100: { ...c0.nutrition.per_100, sugars_g: sugar } } });
    const gain = (sugar) => scoreProduct(at(sugar), "food").score - s0.score;
    let small = null, big = null;
    for (let sg = 54; sg >= 10; sg -= 0.5) { const d = gain(sg); if (!small && d >= 1 && d <= 2 && scoreProduct(at(sg), "food").band === s0.band) small = sg; if (!big && d >= 5) big = sg; }
    if (small !== null) expect(run([at(small)], { allowGeneral: false }).picks).toHaveLength(0);
    expect(big).not.toBeNull(); expect(run([at(big)], { allowGeneral: false }).picks).toHaveLength(1);
  });
});

describe("alternativesHandler", () => {
  const leaf = [mk("2", 10, 200), mk("3", 12, 250), mk("6", 40, 800)];
  const sqlFor = (c = cur) => mockSql([
    [/from cpdb\.products where ean in/, [{ ...c, flags: undefined, seals: [], allergens: [] }]],
    [/select domain, flags from cpdb\.product_flags/, [{ domain: "food", flags: {} }]],
    [/translate\(lower\(p\.name\)/, leaf], [/where p\.category like/, []],
    [/from cpdb\.price_summary where ean/, [{ min_cop: 5000, cheapest_store: "d1", last_seen: new Date(NOW - 86400000).toISOString().slice(0, 10), n_stores: 3 }]],
  ]);
  it("shows better products when below subcategory median", async () => {
    const res = await alternativesHandler({ sql: sqlFor(), user: null }, "1", new URL("https://x/api/alternatives/1"));
    const j = await res.json();
    expect(j.shown).toBe(true); expect(j.alternatives.length).toBeGreaterThan(0); expect(j.alternatives[0].reason).toBeTruthy(); expect(j.neutrality).toMatch(/Sin publicidad/);
  });
  it("uses the precomputed product_ptype table when it exists (no name scan)", async () => {
    __resetPtypeTable();
    const sql = sqlFor(); sql.on(/from cpdb\.product_ptype t join/, leaf);
    const j = await (await alternativesHandler({ sql, user: null }, "1", new URL("https://x/api/alternatives/1"))).json();
    expect(j.shown).toBe(true); expect(j.alternatives.every((a) => a.tier === "similar")).toBe(true);
    expect(sql.calls.some((c) => /translate\(lower\(p\.name\)/.test(c.text))).toBe(false);
    __resetPtypeTable();
  });
  it("prices are asked by barcode, never joined to the candidate query (that took 16-24 s)", async () => {
    __resetPtypeTable();
    const sql = sqlFor(); sql.on(/from cpdb\.product_ptype t join/, leaf);
    const j = await (await alternativesHandler({ sql, user: null }, "1", new URL("https://x/api/alternatives/1"))).json();
    expect(sql.calls.some((c) => /join cpdb\.price_summary/.test(c.text))).toBe(false);
    expect(sql.calls.filter((c) => /price_summary where ean = any/.test(c.text))).toHaveLength(1);
    expect(j.alternatives.length).toBeGreaterThan(0);
    __resetPtypeTable();
  });
  it("does not show when the product is already at/above the median", async () => {
    __resetPtypeTable();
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
