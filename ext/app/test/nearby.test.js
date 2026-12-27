import { describe, it, expect } from "vitest";
import { nearbyChains, compareHere, distanceM } from "../public/js/nearby.js";
import { storePointsHandler } from "../src/stores.js";
import { mockSql } from "./helpers.js";

const P = [["olimpica", 4.65, -74.06], ["d1", 4.6505, -74.06], ["d1", 4.7, -74.06], ["exito", 4.66, -74.06]];
describe("nearby store", () => {
  it("measures metres", () => { expect(Math.round(distanceM(4.65, -74.06, 4.651, -74.06))).toBe(111); });
  it("returns one entry per chain within reach, nearest first", () => {
    expect(nearbyChains(P, { lat: 4.6501, lon: -74.06, accuracy: 20 }).map((x) => x.chain)).toEqual(["olimpica", "d1"]);
  });
  it("finds nothing far from any store, or with only approximate location", () => {
    expect(nearbyChains(P, { lat: 4.68, lon: -74.06, accuracy: 20 })).toEqual([]);
    expect(nearbyChains(P, { lat: 4.65, lon: -74.06, accuracy: 3000 })).toEqual([]);
  });
  it("compares only current prices", () => {
    const s = [{ store: "d1", price: 900, status: "stale" }, { store: "ara", price: 1000, status: "fresh" }, { store: "olimpica", price: 1200, status: "recent" }];
    expect(compareHere(s, "olimpica")).toMatchObject({ diff: 200, isCheapest: false, cheapest: { store: "ara" } });
    expect(compareHere(s, "ara").isCheapest).toBe(true);
    expect(compareHere(s, "d1").here).toBeNull();
    expect(compareHere([], "d1")).toMatchObject({ here: null, cheapest: null });
  });
  it("serves points compactly and cacheable", async () => {
    const r = await storePointsHandler({ sql: mockSql([[/from cpdb\.store_points/, [{ chain: "d1", lat: 4.6, lon: -74.1 }]]]) });
    expect(r.headers.get("cache-control")).toMatch(/86400/);
    expect((await r.json()).points).toEqual([["d1", 4.6, -74.1]]);
  });
});
