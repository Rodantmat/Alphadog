import { describe, it, expect } from "vitest";
import { parseQuantity, unitPrice, freshness, buildPriceBlock, validListing, storeId, PRICE_RULES, CLOSED_CHAINS } from "../src/price.js";
import { CLOSED_STORES, isClosedStore } from "../public/js/score.js";

const NOW = Date.parse("2026-12-20T12:00:00Z");
const ago = (d) => new Date(NOW - d * 86400000).toISOString();
describe("quantity / unit price (PUM)", () => {
  it("parses common Colombian pack sizes", () => {
    expect(parseQuantity("900 g")).toEqual({ amount: 0.9, unit: "kg" });
    expect(parseQuantity("1,5 L")).toEqual({ amount: 1.5, unit: "L" });
    expect(parseQuantity("500ml")).toEqual({ amount: 0.5, unit: "L" });
    expect(parseQuantity("2 kg")).toEqual({ amount: 2, unit: "kg" });
    expect(parseQuantity("180g (3 x 60g)")).toEqual({ amount: 0.18, unit: "kg" });
    expect(parseQuantity("6 x 250 ml")).toEqual({ amount: 1.5, unit: "L" });
    expect(parseQuantity("12 unidades")).toBeNull();
    expect(parseQuantity(null)).toBeNull();
  });
  it("unit price per kg / L", () => {
    expect(unitPrice(5400, "900 g")).toMatchObject({ value: 6000, unit: "COP/kg" });
    expect(unitPrice(3000, "1.5 L")).toMatchObject({ value: 2000, unit: "COP/L" });
    expect(unitPrice(0, "1 kg")).toBeNull();
  });
});
describe("freshness", () => {
  it("<=7 fresh, 8-14 recent, >14 stale", () => {
    expect(freshness(ago(7), NOW).status).toBe("fresh"); expect(freshness(ago(8), NOW).status).toBe("recent");
    expect(freshness(ago(14), NOW).status).toBe("recent"); expect(freshness(ago(15), NOW).status).toBe("stale");
  });
});
describe("buildPriceBlock", () => {
  const L = (source, price, d) => ({ source, price_cop: price, crawled_at: ago(d), link: `https://${source}.co/x` });
  it("range, average, cheapest with claim, PUM, hides closed chains and non-store sources", () => {
    const b = buildPriceBlock([L("d1", 5400, 2), L("ara", 6000, 3), L("exito", 9000, 1), L("colsubsidio_mercado", 100, 0), L("merqueo", 100, 0), L("spid", 100, 0), L("off", 1, 0), L("jumbo", 0, 0)], "900 g", { history_days: 45 }, NOW);
    expect(b.cheapest).toMatchObject({ store: "d1", price: 5400, days: 2, status: "fresh" });
    expect(b).toMatchObject({ min: 5400, max: 9000, avg: 6800, n_stores: 3, claim_cheapest_allowed: true, before_after_allowed: true, outdated: false });
    expect(b.unit_price).toMatchObject({ value: 6000, unit: "COP/kg" });
    expect(b.stores.map((s) => s.store)).toEqual(["d1", "ara", "exito"]);
    expect(b.savings_vs_avg).toBe(1400);
  });
  it("keeps only the latest observation per store", () => {
    const b = buildPriceBlock([L("d1", 7000, 1), L("d1", 5000, 10)], "1 kg", {}, NOW);
    expect(b.cheapest.price).toBe(7000);
    expect(buildPriceBlock([L("d1", 5000, 10), L("d1", 7000, 1)], "1 kg", {}, NOW).cheapest.price).toBe(7000);   // any input order
  });
  it("8-14 day price shown but no 'cheapest' claim; stale ignored when fresher stores exist", () => {
    const b = buildPriceBlock([L("d1", 5000, 10), L("ara", 6000, 20)], "1 kg", {}, NOW);
    expect(b.claim_cheapest_allowed).toBe(false); expect(b.n_stores).toBe(1);
  });
  it("all stale -> outdated, no claim", () => {
    const b = buildPriceBlock([L("d1", 5000, 30)], "1 kg", {}, NOW);
    expect(b.outdated).toBe(true); expect(b.claim_cheapest_allowed).toBe(false);
  });
  it("no history -> no before/after", () => { expect(buildPriceBlock([L("d1", 500, 1)], "1 kg", { history_days: 10 }, NOW).before_after_allowed).toBe(false); });
  it("no listings", () => { expect(buildPriceBlock([], "1 kg").available).toBe(false); });
});
describe("data rules shared with cpdb.price_summary", () => {
  const L = (source, price, d = 1) => ({ source, price_cop: price, crawled_at: ago(d), link: `https://${source}.co/x` });
  const names = (b) => b.stores.map((s) => s.store);
  it("closed stores are exactly the shared list; the Colsubsidio drugstores stay", () => {
    expect([...CLOSED_CHAINS].sort()).toEqual([...PRICE_RULES.closed_sources].sort());
    expect([...CLOSED_STORES].sort()).toEqual([...PRICE_RULES.closed_sources].sort());
    const b = buildPriceBlock([...PRICE_RULES.closed_sources.map((s) => L(s, 2000)), L("colsubsidio", 8000), L("d1", 9000)], "1 kg", {}, NOW);
    expect(names(b)).toEqual(["colsubsidio", "d1"]);
    for (const s of PRICE_RULES.closed_sources) expect(isClosedStore(s)).toBe(true);
    expect(isClosedStore("colsubsidio")).toBe(false);
  });
  it("foreign storefronts are never shown", () => {
    const foreign = [..."ar cl mx es pe".split(" ").map((c) => `dl_tienda_${c}`), ...PRICE_RULES.foreign_sources];
    const b = buildPriceBlock([...foreign.map((s) => L(s, 2000)), L("d1", 9000)], "1 kg", {}, NOW);
    expect(names(b)).toEqual(["d1"]);
    expect(validListing("dl_super3_co", 9000)).toBe(true);
  });
  it("per-ml / per-g prices under the minimum are not prices", () => {
    const b = buildPriceBlock([L("alpina", 5.5), L("ara", 99.99), L("d1", 100)], "1 L", {}, NOW);
    expect(names(b)).toEqual(["d1"]);
    expect(buildPriceBlock([L("alpina", 29.7)], "1 L", {}, NOW).available).toBe(false);
  });
  it("an invalid newer row does not hide the store's valid price", () => {
    const b = buildPriceBlock([L("alpina", 5.5, 1), L("alpina", 5200, 3)], "1 L", {}, NOW);
    expect(b.cheapest).toMatchObject({ store: "alpina", price: 5200, days: 3 });
  });
  it("mirrored source ids count once, latest observation wins", () => {
    const b = buildPriceBlock([L("metro", 9000, 2), L("jumbo", 9500, 1), L("dl_alpina_com", 8000, 1), L("alpina", 8200, 2), L("d1", 11000)], "1 kg", {}, NOW);
    expect(names(b)).toEqual(["alpina", "jumbo", "d1"]);
    expect(b).toMatchObject({ n_stores: 3, min: 8000, max: 11000, avg: 9500 });
    expect(storeId("constructor")).toBe("constructor");
  });
  it("drops outliers with 3+ stores, keeps the 4x boundary", () => {
    const edge = buildPriceBlock([L("d1", 10000), L("ara", 10000), L("exito", 40000)], "1 kg", {}, NOW);
    expect(edge.n_stores).toBe(3);
    const over = buildPriceBlock([L("d1", 10000), L("ara", 10000), L("exito", 40001)], "1 kg", {}, NOW);
    expect(over.n_stores).toBe(2);
    const box = buildPriceBlock([L("d1", 10000), L("ara", 11000), L("exito", 44000), L("locatel", 90000), L("olimpica", 9000)], "1 kg", {}, NOW);
    expect(names(box)).toEqual(["olimpica", "d1", "ara", "exito"]);
    const low = buildPriceBlock([L("d1", 2000), L("ara", 9000), L("exito", 10000)], "1 kg", {}, NOW);
    expect(names(low)).toEqual(["ara", "exito"]);
  });
  it("with only 2 stores nothing can be called an outlier", () => {
    expect(buildPriceBlock([L("olimpica", 2000), L("locatel", 20000)], "1 kg", {}, NOW).n_stores).toBe(2);
  });
  it("outliers are judged against every store in the 45-day window, not only the fresh ones", () => {
    const b = buildPriceBlock([L("d1", 1000, 1), L("ara", 9000, 20), L("exito", 10000, 30)], "1 kg", {}, NOW);
    expect(names(b)).toEqual(["ara", "exito"]);
    expect(b.outdated).toBe(true);
    const old = buildPriceBlock([L("d1", 1000, 1), L("ara", 9000, 60), L("exito", 10000, 60)], "1 kg", {}, NOW);
    expect(old.cheapest.store).toBe("d1");
  });
});
