import { describe, it, expect } from "vitest";
import { safeSwaps } from "../public/js/views/result.js";

const items = ["1", "2", "3", "4", "5"].map((ean) => ({ ean }));
const answers = {
  1: { personal: { rows: [{ key: "al_milk", level: "ok", status: "not_detected" }], hard_fail: false } },
  2: { personal: { rows: [{ key: "al_milk", level: "danger", status: "contains", layer: "allergy" }], hard_fail: true } },
  3: { personal: { rows: [{ key: "al_milk", level: "unknown" }], hard_fail: false } },
  4: null,
};

describe("healthier swaps for a guest with filters", () => {
  it("shows only the ones checked and free of clashes and unknowns", async () => {
    const out = await safeSwaps(items, async (ean) => { if (ean === "5") throw new Error("net"); return answers[ean]; });
    expect(out.map((a) => a.ean)).toEqual(["1"]);
  });
});
