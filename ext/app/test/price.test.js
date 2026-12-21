import { describe, it, expect } from "vitest";
import { parseQuantity, unitPrice, freshness, buildPriceBlock } from "../src/price.js";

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
    const b = buildPriceBlock([L("d1", 5400, 2), L("ara", 6000, 3), L("exito", 9000, 1), L("colsubsidio", 100, 0), L("merqueo", 100, 0), L("off", 1, 0), L("jumbo", 0, 0)], "900 g", { history_days: 45 }, NOW);
    expect(b.cheapest).toMatchObject({ store: "d1", price: 5400, days: 2, status: "fresh" });
    expect(b).toMatchObject({ min: 5400, max: 9000, avg: 6800, n_stores: 3, claim_cheapest_allowed: true, before_after_allowed: true, outdated: false });
    expect(b.unit_price).toMatchObject({ value: 6000, unit: "COP/kg" });
    expect(b.stores.map((s) => s.store)).toEqual(["d1", "ara", "exito"]);
    expect(b.savings_vs_avg).toBe(1400);
  });
  it("keeps only the latest observation per store", () => {
    const b = buildPriceBlock([L("d1", 7000, 1), L("d1", 5000, 10)], "1 kg", {}, NOW);
    expect(b.cheapest.price).toBe(7000);
  });
  it("8-14 day price shown but no 'cheapest' claim; stale ignored when fresher stores exist", () => {
    const b = buildPriceBlock([L("d1", 5000, 10), L("ara", 6000, 20)], "1 kg", {}, NOW);
    expect(b.claim_cheapest_allowed).toBe(false); expect(b.n_stores).toBe(1);
  });
  it("all stale -> outdated, no claim", () => {
    const b = buildPriceBlock([L("d1", 5000, 30)], "1 kg", {}, NOW);
    expect(b.outdated).toBe(true); expect(b.claim_cheapest_allowed).toBe(false);
  });
  it("no history -> no before/after", () => { expect(buildPriceBlock([L("d1", 5, 1)], "1 kg", { history_days: 10 }, NOW).before_after_allowed).toBe(false); });
  it("no listings", () => { expect(buildPriceBlock([], "1 kg").available).toBe(false); });
});
