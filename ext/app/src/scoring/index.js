// Domain router for the general score.  food/drink (score_food_cal3), personal care, cleaning and supplements/medicines are implemented;
// pet food (score_pet) is scored from the label; tobacco is not scored.  The model is chosen by routeProduct() from what the product IS, with product_flags.domain only as a hint.
import { scoreFood } from "./food.js";
import { scoreCare } from "./care.js";
import { scoreClean } from "./clean.js";
import { scoreSupp } from "./supp.js";
import { scorePet } from "./pet.js";
import { routeProduct } from "./route.js";

export { routeProduct };
const BUILTIN = new Map([["food", scoreFood], ["care", (p) => scoreCare(p)], ["clean", (p) => scoreClean(p)], ["supp", (p) => scoreSupp(p)], ["pet", (p) => scorePet(p)]]);
let scorers = new Map(BUILTIN);
export function registerScorer(model, fn) { scorers.set(model, fn); }
/** Restore the built-in scorer for a model (removes a test/plug-in override). */
export function unregisterScorer(model) { if (BUILTIN.has(model)) scorers.set(model, BUILTIN.get(model)); else scorers.delete(model); }
/** Remove a scorer entirely (the model then answers "Sin datos"). */
export function clearScorer(model) { scorers.delete(model); }
export const MODEL_FOR_DOMAIN = { food: "food", alcohol: "food", other: "food", supplement: "supp", personal_care: "care", cleaning: "clean", pet: "pet", medicine: "supp", tobacco: "none" };


/** Open Food Facts rows keep per-100 g values under *_100g keys (grams; sodium in g). Fill the standard keys the scorers read, never overwriting a standard value. */
const OFF_MAP = { "energy-kcal_100g": ["energy_kcal", 1], fat_100g: ["fat_g", 1], "saturated-fat_100g": ["saturated_fat_g", 1], "trans-fat_100g": ["trans_fat_g", 1], carbohydrates_100g: ["carbohydrates_g", 1],
  fiber_100g: ["fiber_g", 1], sugars_100g: ["sugars_g", 1], proteins_100g: ["protein_g", 1], sodium_100g: ["sodium_mg", 1000], salt_100g: ["salt_g", 1] };
export function normalizeOffNutrition(product) {
  const per = product?.nutrition?.per_100;
  if (!per || typeof per !== "object") return product;
  let out = null;
  for (const [k, [dst, mul]] of Object.entries(OFF_MAP)) {
    if (per[k] === undefined || per[k] === null || (per[dst] !== undefined && per[dst] !== null)) continue;
    const n = Number(per[k]); if (!Number.isFinite(n)) continue;
    out = out || { ...per }; out[dst] = Math.round(n * mul * 1000) / 1000;
  }
  return out ? { ...product, nutrition: { ...product.nutrition, per_100: out } } : product;
}

const NULL_PARTS = () => ({ nutrition: null, additives: null, processing: null });
function pending(model, why) {
  return { score: null, band: "Sin datos", nutri_class: null, parts: NULL_PARTS(), who_gate: false, seals: [], reasons: [why], confidence: 0, version: `${model}-pending`, category_model: null,
    nutri_points: null, caps: [], additives: [], markers: [], model, available: false, ean: null, advisories: [], child_warning: false };
}
const CONF = { alta: 0.85, media: 0.6, baja: 0.35, ninguna: 0 };
const capText = (c) => (typeof c === "string" ? c : c && c.code ? `${c.code}<=${c.cap}` : String(c));

/** Bring care/clean/supp outputs to the shape the product endpoint reads (score, band, parts, caps, reasons, confidence, model, version); native output stays in `detail`. */
function normalize(model, out, product) {
  const known = out.score !== null && out.score !== undefined;
  return {
    score: known ? out.score : null, band: out.band, nutri_class: null, parts: NULL_PARTS(), who_gate: false, seals: [], reasons: out.reasons || [],
    confidence: typeof out.confidence === "number" ? out.confidence : (CONF[out.confidence] ?? 0), version: out.version, category_model: out.subcategory ?? out.kind ?? null,
    nutri_points: null, caps: (out.caps || []).map(capText), additives: [], markers: [], ean: product?.ean ?? null, advisories: [], child_warning: false,
    detail: out, model, available: known,
  };
}

export function scoreProduct(product, domain = "food") {
  product = normalizeOffNutrition(product);
  const route = routeProduct(product, domain);
  const model = route.model;
  const fn = scorers.get(model);
  if (!fn) {
    const why = model === "none" ? "Sin puntaje: este tipo de producto no se califica." : `Sin puntaje por ahora: el modelo de ${({ care: "cuidado personal", clean: "limpieza", supp: "suplementos", pet: "mascotas" })[model] || model} está en preparación.`;
    return pending(model, why);
  }
  if (model === "food") { const out = fn(product); return { ...out, ean: out.ean ?? product?.ean ?? null, model, available: out.score !== null, route: route.why }; }
  const input = model === "supp" ? { ...product, domain: route.domain === "medicine" ? "medicine" : "supplement" } : product;
  const out = fn(input);
  if (out && out.model === undefined && out.band !== undefined && out.reasons && typeof out.version === "string" && out.parts && "nutrition" in (out.parts || {})) return { ...out, model, available: out.score !== null, route: route.why };
  return { ...normalize(model, out, product), route: route.why };
}

/** Verdict word shown on screen: personal hard fail wins over the general band. */
export function verdictFor(score, fit) {
  if (fit?.hard_fail) return { word: "No apto para ti", tone: "danger" };
  if (score.band === "Informacion") return { word: "Información", tone: "info" };
  if (score.band === "No aplica") return { word: "No aplica", tone: "unknown" };
  if (score.score === null) return { word: "Sin datos", tone: "unknown" };
  return { word: score.band, tone: { Excelente: "good", Bueno: "good", Regular: "warn", Malo: "bad" }[score.band] };
}
