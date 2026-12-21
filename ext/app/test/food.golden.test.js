import { describe, it, expect } from "vitest";
import golden from "./golden_food.json";
import { scoreFood, pyRound, VERSION } from "../src/scoring/food.js";

describe("scoreFood parity with score_food_cal3.py", () => {
  it("matches Python on every golden product (score, score_precap, band, class, parts, seals, advisories, caps, reasons, confidence, additive_penalty)", () => {
    const bad = [];
    for (const { p, e } of golden) {
      const got = JSON.parse(JSON.stringify(scoreFood(p)));
      if (JSON.stringify(got) !== JSON.stringify(e)) {
        const diff = Object.keys(e).filter((k) => JSON.stringify(got[k]) !== JSON.stringify(e[k]));
        bad.push({ ean: p.ean, diff, got: diff.map((k) => got[k]), exp: diff.map((k) => e[k]) });
      }
    }
    expect(bad.slice(0, 3)).toEqual([]);
    expect(bad.length).toBe(0);
  });
  it("is version cal3 and covers all bands, the sweetener seal, sensory deductions and the 69 drink cap", () => {
    expect(VERSION).toBe("score_food-v1-cal3-2026-12-20");
    const bands = new Set(golden.map((g) => g.e.band));
    for (const b of ["Excelente", "Bueno", "Regular", "Malo", "Sin datos"]) expect(bands.has(b)).toBe(true);
    expect(golden.some((g) => g.e.seals.includes("CONTIENE EDULCORANTES") && g.e.advisories.length === 1)).toBe(true);
    expect(golden.some((g) => g.e.caps.some((c) => c.startsWith("sensory_deduction")))).toBe(true);
    expect(golden.some((g) => g.e.caps.includes("drink_gate<=49"))).toBe(true);
    expect(golden.every((g) => g.e.score === null || g.e.score_precap !== null)).toBe(true);
  });
});

describe("pyRound", () => {
  it("rounds half to even like Python", () => {
    expect(pyRound(0.5)).toBe(0); expect(pyRound(1.5)).toBe(2); expect(pyRound(2.5)).toBe(2); expect(pyRound(74.5)).toBe(74);
    expect(pyRound(0.25, 1)).toBe(0.2); expect(pyRound(2.675, 2)).toBe(2.67); expect(pyRound(3.14159, 2)).toBe(3.14);
  });
});
