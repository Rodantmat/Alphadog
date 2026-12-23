// Colombian octagon seals: computed set (seals_final / score engine) vs the printed set; mismatch flag.
export const SEAL_KEYS = ["sodio", "azucares", "grasas_saturadas", "grasas_trans", "edulcorantes"];

export function sealKey(label) {
  const t = String(label || "").normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase();
  if (t.includes("edulcor")) return "edulcorantes";
  if (t.includes("trans")) return "grasas_trans";
  if (t.includes("saturad")) return "grasas_saturadas";
  if (t.includes("sodio")) return "sodio";
  if (t.includes("azucar")) return "azucares";
  return null;
}
const keys = (arr) => [...new Set((arr || []).map(sealKey).filter(Boolean))].sort();

export function buildSeals({ printed, computed, hasNutrition }) {
  const c = keys(computed), p = keys(printed);
  // printed null/undefined = no tenemos la foto/lista de los sellos impresos: no se acusa a la etiqueta
  const mismatch = hasNutrition && Array.isArray(printed) && JSON.stringify(c) !== JSON.stringify(p);
  return {
    computed: c, printed: p, mismatch,
    note: mismatch ? "etiqueta desactualizada o incorrecta" : null,
    version: "res810-2492-2022",                    // seal_version: April-2026 draft not final, not shown
    no_seals_note: !c.length && hasNutrition ? "Sin sellos no siempre es más sano." : null,
  };
}
