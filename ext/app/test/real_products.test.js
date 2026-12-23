// Productos reales de cpdb (ios-native/fixtures/real_*.json, generados con buildProductResponse). La app de iPhone prueba los mismos.
import { describe, it, expect } from "vitest";
import fs from "node:fs";
import { normalize } from "../public/js/api.js";
import { fromServerPersonal, matchProfile, scoreState, confidenceOf, isLiquid } from "../public/js/score.js";
import { buildWhy } from "../src/why.js";

const load = (n) => JSON.parse(fs.readFileSync(new URL(`../../ios-native/fixtures/real_${n}.json`, import.meta.url)));
const vm = (n) => normalize(load(n));

describe("real products", () => {
  it.each([["petfood", "pet", "scored"], ["noing", "food", "scored"], ["nodata", "food", "unrated"], ["shampoo", "care", "unrated"], ["medicine", "supp", "info"],
    ["drink", "food", "scored"], ["oreo", "food", "unrated"], ["cleaning", "clean", "scored"], ["supplement", "supp", "scored"]])("%s: kind and state", (n, kind, state) => {
    expect(vm(n).kind).toBe(kind);
    expect(scoreState(vm(n))).toBe(state);
  });
  it("missing data is asked for, never invented", () => {
    expect(confidenceOf(vm("noing")).missing).toEqual(["ingredients"]);
    expect(confidenceOf(vm("nodata")).missing).toEqual(["ingredients", "nutrition"]);
    expect(confidenceOf(vm("medicine")).missing).toEqual([]);
  });
  it("a drink without quantity is still measured as a liquid", () => {
    expect(load("drink").product.quantity).toBeFalsy();
    expect(vm("drink").liquid).toBe(true);
    expect(vm("noing").liquid).toBe(false);
    expect(isLiquid("500 g", "Salsa 500 ml")).toBe(false);
  });
  it("an allergen that is not in the ingredients is not a clash", () => {
    const pm = fromServerPersonal(load("fit_drink").personal);
    expect(pm).toMatchObject({ rows: [], unknown: [], selected: 1, hardFail: false, fits: true });
  });
  it("on-device matching treats PKU like the server: a hard stop", () => {
    expect(matchProfile({ c_pku: ["avoid", []] }, { conditions: ["pku"] }, true).hardFail).toBe(true);
  });
  it("grammar of the unrated sentence", () => {
    const unrated = { score: null, band: "Sin datos", model: "food", detail: {} };
    expect(buildWhy(unrated, { missing: ["datos de la tabla nutricional"] }).summary).toBe("Sin calificar: nos faltan datos de la tabla nutricional.");
    expect(buildWhy(unrated, { missing: ["tabla nutricional"] }).summary).toBe("Sin calificar: nos falta tabla nutricional.");
  });
});
