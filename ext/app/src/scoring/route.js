// Domain routing by WHAT THE PRODUCT IS.  product_flags.domain is only a hint: in the Dec-2026 DB supplements sit in 'other' / 'personal_care' /
// 'medicine', and the 'cleaning' regex catches aseo / agua / clorofila.  Returns { model, domain } where model is food|care|clean|supp|pet|none and
// domain is what the chosen scorer should be told (supp needs 'supplement' vs 'medicine').
import { looksLikeSupplement, PET_RX, ORAL_FORM_RX, norm } from "./supp.js";
import { detectSubcategory } from "./clean.js";
import { detectContext } from "./care.js";

const CARE_SPECIFIC = new Set(["toothpaste", "mouthwash", "nail", "hair_dye", "sunscreen", "deodorant", "shampoo", "perfume", "intimate", "soap_gel"]);
const hasNutrition = (p) => {
  let n = p.nutrition;
  if (typeof n === "string") { try { n = JSON.parse(n); } catch { n = null; } }
  const per = n && typeof n === "object" ? (n.per_100 && typeof n.per_100 === "object" ? n.per_100 : null) : null;
  return Boolean(per) && ["energy_kcal", "sugars_g", "sodium_mg", "fat_g"].some((k) => per[k] !== null && per[k] !== undefined && per[k] !== "");
};

export function routeProduct(product, flagDomain = "food") {
  const p = product || {};
  const d = String(flagDomain || "food").toLowerCase();
  if (d === "tobacco") return { model: "none", domain: d, why: "tabaco" };
  if (d === "pet") return { model: "pet", domain: d, why: "mascotas" };
  if (d === "alcohol") return { model: "food", domain: d, why: "alcohol" };
  if (d === "medicine") return { model: "supp", domain: "medicine", why: "medicamento: tarjeta informativa" };
  if (d === "supplement") return { model: "supp", domain: "supplement", why: "suplemento" };
  const nm = norm(p.name), cat = norm(p.category), hay = `${nm} ${cat}`;
  const nutri = hasNutrition(p);
  // supplement-like by name/category (any domain); in 'food' only when the name also carries an oral dosage form; a food-style nutrition table
  // without supplement words (mineral water, protein snack) keeps it out of the supplement model
  if (looksLikeSupplement(p) && (d !== "food" || ORAL_FORM_RX.test(hay)) && !(nutri && !/suplement|vitamin|capsula|tableta|gomita|softgel|comprimido/.test(hay))) return { model: "supp", domain: "supplement", why: "parece suplemento" };
  if (PET_RX.test(nm) && d !== "food") return { model: "pet", domain: d, why: "mascotas" };
  const cleanSub = detectSubcategory(p.name, p.category);
  const isClean = cleanSub !== null && cleanSub !== "no_aplica";
  const care = detectContext(p, "");
  const careSpecific = CARE_SPECIFIC.has(care.sub) && !care.out_of_scope;
  if (d === "cleaning") {
    if (isClean) return { model: "clean", domain: d, why: "limpiador" };
    if (careSpecific) return { model: "care", domain: d, why: "cuidado personal mal clasificado" };
    if (nutri) return { model: "food", domain: d, why: "alimento mal clasificado como limpieza" };
    return { model: "clean", domain: d, why: "limpieza sin tipo reconocido" };
  }
  if (d === "personal_care") {
    if (isClean && care.sub === "cleaning") return { model: "clean", domain: d, why: "limpiador mal clasificado" };
    return { model: "care", domain: d, why: "cuidado personal" };
  }
  if (d === "other") {
    if (isClean) return { model: "clean", domain: d, why: "limpiador" };
    if (careSpecific) return { model: "care", domain: d, why: "cuidado personal" };
    return { model: "food", domain: d, why: "otro" };
  }
  // food (or unknown)
  if (!nutri && isClean) return { model: "clean", domain: d, why: "limpiador mal clasificado como alimento" };
  if (!nutri && careSpecific) return { model: "care", domain: d, why: "cuidado personal mal clasificado como alimento" };
  return { model: "food", domain: d, why: "alimento" };
}
