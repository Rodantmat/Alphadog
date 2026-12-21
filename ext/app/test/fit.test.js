import { describe, it, expect } from "vitest";
import { applyProfile, passesHardFilters, DOCTOR_LINE } from "../src/fit.js";

const flags = {
  al_milk: ["contains", ["leche"]], al_peanuts: ["traces", ["trazas de maní"]], al_soy: ["not_detected", []], al_eggs: ["unknown", []], al_gluten: ["free", ["declaración"]],
  in_lactose: ["contains", ["leche"]], in_msg_glutamate: ["not_detected", []],
  d_vegan: ["no", ["leche"]], d_vegetarian: ["caution", ["gelatina"]], d_keto: ["likely", []],
  c_diabetes: ["avoid", ["azúcar"]], c_hypertension: ["caution", ["sodio"]], c_celiac: ["avoid", ["trigo"]], c_gout: ["ok", []],
};
describe("applyProfile", () => {
  it("allergy contains -> danger with the headline wording, hard fail", () => {
    const r = applyProfile(flags, { allergies: [{ key: "al_milk", severity: "grave" }] });
    expect(r.rows[0]).toMatchObject({ level: "danger", headline: "¡Ojo! Tiene leche" });
    expect(r.hard_fail).toBe(true); expect(r.summary).toBe("No apto para ti");
  });
  it("traces are danger for severe allergy, notice for intolerance/preference or when traces do not matter", () => {
    expect(applyProfile(flags, { allergies: [{ key: "al_peanuts", severity: "grave" }] }).rows[0].level).toBe("danger");
    expect(applyProfile(flags, { allergies: [{ key: "al_peanuts", severity: "intolerancia" }] }).rows[0].level).toBe("notice");
    expect(applyProfile(flags, { allergies: [{ key: "al_peanuts", severity: "grave" }], traces_matter: false }).rows[0].level).toBe("notice");
  });
  it("not_detected never says safe; asks to check the package", () => {
    const r = applyProfile(flags, { allergies: [{ key: "al_soy" }] }).rows[0];
    expect(r.level).toBe("check"); expect(r.headline).toMatch(/No encontramos soya/); expect(r.headline).toMatch(/Revisa siempre el empaque/); expect(r.headline).not.toMatch(/seguro|apto/i);
  });
  it("unknown stays grey and is never presented as safe", () => {
    const r = applyProfile(flags, { allergies: [{ key: "al_eggs" }] });
    expect(r.rows[0].level).toBe("unknown"); expect(r.hard_fail).toBe(false); expect(r.summary).toBe("Faltan datos para tu perfil");
  });
  it("conditions are ignored without health consent and carry the doctor line with it", () => {
    const p = { conditions: ["c_diabetes", "c_hypertension"] };
    expect(applyProfile(flags, p, { healthConsent: false }).rows).toHaveLength(0);
    const r = applyProfile(flags, p, { healthConsent: true });
    expect(r.rows.every((x) => x.note === DOCTOR_LINE)).toBe(true);
    expect(r.hard_fail).toBe(false);                       // diabetes "avoid" is amber, not a hard stop
  });
  it("celiac avoid is a hard stop", () => {
    expect(applyProfile(flags, { conditions: ["c_celiac"] }, { healthConsent: true }).hard_fail).toBe(true);
  });
  it("diets and intolerances map to warning / check / ok", () => {
    const r = applyProfile(flags, { diets: ["d_vegan", "d_vegetarian", "d_keto"], intolerances: ["in_lactose", "in_msg_glutamate"] });
    const by = Object.fromEntries(r.rows.map((x) => [x.key, x.level]));
    expect(by).toMatchObject({ d_vegan: "warning", d_vegetarian: "check", d_keto: "ok", in_lactose: "warning", in_msg_glutamate: "ok" });
  });
  it("all fits -> reassurance with package line; rows sorted by severity", () => {
    const r = applyProfile(flags, { allergies: [{ key: "al_gluten" }], diets: ["d_keto"] });
    expect(r.summary).toMatch(/^Encaja con tu perfil\. Revisa siempre el empaque/);
    const r2 = applyProfile(flags, { allergies: [{ key: "al_gluten" }, { key: "al_milk" }], diets: ["d_vegan"] });
    expect(r2.rows.map((x) => x.level)).toEqual(["danger", "warning", "ok"]);
  });
  it("custom free-text avoid terms match ingredients", () => {
    const r = applyProfile({}, { custom_avoid: ["sucralosa"] }, { ingredients: "Agua, Sucralosa, sal" });
    expect(r.rows[0].layer).toBe("custom");
  });
  it("empty profile gives no summary", () => { expect(applyProfile(flags, {}).summary).toBeNull(); });
});
describe("passesHardFilters", () => {
  it("rejects contains, strict traces, unknown for strict allergies and diet 'no'", () => {
    expect(passesHardFilters(flags, { allergies: [{ key: "al_milk" }] })).toBe(false);
    expect(passesHardFilters(flags, { allergies: [{ key: "al_peanuts" }] })).toBe(false);
    expect(passesHardFilters(flags, { allergies: [{ key: "al_eggs" }] })).toBe(false);
    expect(passesHardFilters(flags, { allergies: [{ key: "al_peanuts", severity: "preferencia" }] })).toBe(true);
    expect(passesHardFilters(flags, { diets: ["d_vegan"] })).toBe(false);
    expect(passesHardFilters(flags, { conditions: ["c_celiac"] })).toBe(false);
    expect(passesHardFilters(flags, { allergies: [{ key: "al_gluten" }], diets: ["d_keto"] })).toBe(true);
  });
});
