import { describe, it, expect } from "vitest";
import { sealKey, buildSeals } from "../src/seals.js";
import { scoreFood, SEAL_SWEETENER, ADVISORY_CHILD_SWEETENER } from "../src/scoring/food.js";
const sweetCola = { name: "Gaseosa cero", category: "bebidas gaseosas", ingredients: "agua carbonatada, sucralosa, acesulfame de potasio, aroma", nutrition: { basis: "100ml", per_100: { energy_kcal: 0, sugars_g: 0, saturated_fat_g: 0, sodium_mg: 10, protein_g: 0 } } };
describe("seals (cal3: sweetener seal + separate child advisory)", () => {
  it("sweetener seal is 'CONTIENE EDULCORANTES', child warning is a separate advisory, and it does not feed the seal penalty", () => {
    const r = scoreFood(sweetCola);
    expect(r.seals).toContain(SEAL_SWEETENER); expect(r.seals.join("|")).not.toMatch(/NIÑOS/);
    expect(r.advisories).toEqual([ADVISORY_CHILD_SWEETENER]); expect(r.child_warning).toBe(true);
    expect(r.score).toBeLessThanOrEqual(69);   // drink gate cap is 69 (not 49) since cal3
    expect(sealKey(r.seals[0])).toBe("edulcorantes");
  });
  it("no sweetener -> no advisory", () => { const r = scoreFood({ ...sweetCola, ingredients: "agua, gas carbonico" }); expect(r.advisories).toEqual([]); expect(r.child_warning).toBe(false); });
});
describe("seals", () => {
  it("normalises accents and wording variants", () => {
    expect(sealKey("EXCESO EN AZÚCARES")).toBe("azucares"); expect(sealKey("EXCESO EN AZUCARES LIBRES")).toBe("azucares");
    expect(sealKey("CONTIENE EDULCORANTES - NO RECOMENDABLE EN NIÑOS")).toBe("edulcorantes"); expect(sealKey("EXCESO EN GRASAS TRANS")).toBe("grasas_trans");
    expect(sealKey("EXCESO EN GRASAS SATURADAS")).toBe("grasas_saturadas"); expect(sealKey("EXCESO EN SODIO")).toBe("sodio"); expect(sealKey("otro")).toBeNull();
  });
  it("matching printed/computed -> no mismatch", () => {
    const s = buildSeals({ printed: ["EXCESO EN AZUCARES"], computed: ["EXCESO EN AZÚCARES LIBRES"], hasNutrition: true });
    expect(s.mismatch).toBe(false); expect(s.version).toBe("res810-2492-2022");
  });
  it("computed overrides printed and flags the outdated label", () => {
    const s = buildSeals({ printed: [], computed: ["EXCESO EN SODIO"], hasNutrition: true });
    expect(s.mismatch).toBe(true); expect(s.note).toBe("etiqueta desactualizada o incorrecta");
  });
  it("no data -> no mismatch claim; no seals note", () => {
    expect(buildSeals({ printed: ["EXCESO EN SODIO"], computed: [], hasNutrition: false }).mismatch).toBe(false);
    expect(buildSeals({ printed: [], computed: [], hasNutrition: true }).no_seals_note).toMatch(/Sin sellos/);
  });
});
