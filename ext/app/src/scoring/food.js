// Faithful JS port of scoring/score_food_cal4.py (score_food-v1-cal4-2026-12-21: cal3 rules + run-4 data-sanity guards; cal3 = seal rule, one sweetener deduction, drink cap 69,
// score_precap, rank_key). Tables come from food_data.json, exported from the Python file by tools/export_food_data.py. Behaviour is checked against Python by test/golden.
import D from "./food_data.json" with { type: "json" };

export const VERSION = D.VERSION, NS_VERSION = D.NS_VERSION, SEAL_VERSION = D.SEAL_VERSION;
const W_NUTRITION = 0.55, W_ADDITIVES = 0.25, W_PROCESSING = 0.20;
const CAP_A3 = 49, CAP_GATE = 74, CAP_PROCESSED_MEAT = 49, CAP_DISCRETIONARY = 49;
// calibration run 3 (research_seal_sweet_ties recs 1-9)
const DRINK_CAP_OWNER_PRECAUTION = false, CAP_DRINK_GATE_OWNER_PRECAUTION = 49;
const CAP_DRINK_GATE = DRINK_CAP_OWNER_PRECAUTION ? CAP_DRINK_GATE_OWNER_PRECAUTION : 69;
const SEAL_PENALTY = 5, SEAL_PENALTY_MAX = 10, OVERLAY_MAX = 15, SENSORY_DEDUCT = 5, SENSORY_DEDUCT_MAX = 10, CEILING_MARGIN = 10;
export const ALT_MIN_PRECAP_GAIN = 3.0;
export const SEAL_SWEETENER = "CONTIENE EDULCORANTES";
export const ADVISORY_CHILD_SWEETENER = "EDULCORANTES: no recomendable en niños";
const SEAL_MODE = "disagree";
const REGULATOR_A3 = new Set(D.REGULATOR_A3), NITRITES = new Set(D.NITRITES), OBSERVATIONAL = new Set(D.OBSERVATIONAL), REGULATORY_WARN = new Set(D.REGULATORY_WARN);
const BANDS = [[75, "Excelente"], [50, "Bueno"], [25, "Regular"], [0, "Malo"]];
const SAT_KJ_PER_G = 37, BEV_NNS_POINTS = 4;
const CUTS_GENERAL = [["A", 0], ["B", 2], ["C", 10], ["D", 18], ["E", 1e6]];
const CUTS_FATS = [["A", -6], ["B", 2], ["C", 10], ["D", 18], ["E", 1e6]];
const CUTS_BEV = [["B", 2], ["C", 6], ["D", 9], ["E", 1e6]];
const CLASS_SCORE = { A: [100, 85], B: [84, 70], C: [69, 50], D: [49, 25], E: [24, 0] };
const CLASS_RAW = {
  general: { A: [-15, 0], B: [1, 2], C: [3, 10], D: [11, 18], E: [19, 40] },
  fats: { A: [-15, -6], B: [-5, 2], C: [3, 10], D: [11, 18], E: [19, 40] },
  beverage: { A: [-15, 0], B: [-10, 2], C: [3, 6], D: [7, 9], E: [10, 40] },
};
const CLASS_ORDER = "ABCDE";
const GEN_SALT = D.GEN_SALT; // already rounded in Python

const ADD_DB = new Map(D.ADD_DB.map(([k, cls, name, note]) => [k, [cls, name, note]]));
const OUT_OF_SCOPE = D.OUT_OF_SCOPE;

/** Python round() (banker's rounding on exact ties) for ndigits >= 0. */
export function pyRound(x, nd = 0) {
  const k = 10 ** nd, scaled = x * k;
  if (Number.isInteger(x * 1024) && Math.abs(scaled - Math.trunc(scaled)) === 0.5) {
    const f = Math.floor(scaled);
    return (f % 2 === 0 ? f : f + 1) / k;
  }
  return Number(x.toFixed(nd));
}
const fmt0 = (x) => String(pyRound(x, 0));
const fmt1 = (x) => pyRound(x, 1).toFixed(1);
const fmtG = (x) => String(Number(Number(x).toPrecision(6))); // Python f"{x:g}" for |x| < 1e6

export function norm(s) {
  const t = String(s ?? "").normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase();
  return t.replace(/\s+/g, " ").trim();
}

function num(v) {
  if (v === null || v === undefined || typeof v === "boolean") return null;
  let f;
  if (typeof v === "string") { f = Number(v.replace(",", ".").trim()); if (v.trim() === "") return null; } else f = Number(v);
  return Number.isFinite(f) && f >= 0 ? f : null;
}
const pts = (value, thr) => thr.reduce((a, t) => a + (value > t ? 1 : 0), 0);
const fvlPts = (pct, table) => { for (const [lim, p] of table) if (pct > lim) return p; return 0; };

const rxCache = new Map();
function termRx(t) {
  let r = rxCache.get(t);
  if (!r) { r = new RegExp("(?<![a-z0-9])" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?![a-z0-9])"); rxCache.set(t, r); }
  return r;
}
const has = (text, terms) => terms.some((t) => termRx(t).test(text));
const first = (text, terms) => terms.find((t) => termRx(t).test(text)) ?? null;
void first;

const E_RX = /(?<![a-z0-9])(?:e|ins)[\s-]?(\d{3,4})\s*(?:\(?([ivx]{1,3})\)?)?([a-d])?(?![0-9a-z])/g;
const COLOUR_CODE_RX = /(?<![a-z0-9])(?:e|ins)[\s-]?1\d\d[a-z]?(?![0-9])/;
const ADD_NAMES = [...D.ADD_NAMES].sort((a, b) => b[0].length - a[0].length); // stable, like Python

function per100(product) {
  let n = product.nutrition;
  if (typeof n === "string") { try { n = JSON.parse(n); } catch { n = null; } }
  if (!n || typeof n !== "object" || Array.isArray(n)) n = {};
  let p = n.per_100;
  if (!p || typeof p !== "object") p = product.per_100 && typeof product.per_100 === "object" ? product.per_100 : {};
  return [p, n];
}

function fixMissing(p) {
  const keys = ["energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "added_sugars_g", "protein_g", "sodium_mg"];
  const v = {}; for (const k of keys) v[k] = num(p[k]);
  const inferred = [];
  if (v.sodium_mg === null && num(p.salt_g) !== null) { v.sodium_mg = num(p.salt_g) * 400.0; inferred.push("sodio desde sal"); }
  if (v.saturated_fat_g === null && v.fat_g === 0) { v.saturated_fat_g = 0.0; inferred.push("grasa saturada = 0 (grasa total 0)"); }
  if (v.sugars_g === null && v.carbohydrates_g === 0) { v.sugars_g = 0.0; inferred.push("azúcares = 0 (carbohidratos 0)"); }
  if (v.energy_kcal === null && v.fat_g !== null && v.carbohydrates_g !== null && v.protein_g !== null) {
    v.energy_kcal = 9 * v.fat_g + 4 * v.carbohydrates_g + 4 * v.protein_g; inferred.push("energía calculada de macronutrientes");
  }
  return [v, inferred];
}

// ---- run 4: data-sanity guards (mirror of score_food_cal4._sanity) ----
const SALTY_OK = ["sal", "salt", "sazon", "condimento", "adobo", "caldo", "cubo", "consome", "salsa", "sauce", "tajin", "aceituna", "encurtido", "pepinillo", "alcaparra", "pickle", "seasoning", "marinade", "marinada", "soya", "shoyu", "miso", "anchoa", "mezcla", "especias", "pimienta", "lemon pepper", "garlic", "ajo"];
const SODIUM_MAX_MG = 40000.0, SODIUM_MAX_PLAIN_MG = 5000.0, SODIUM_MAX_DRINK_MG = 1000.0;
const ENERGY_PLACEHOLDER = 100.0, ENERGY_PLACEHOLDER_TOL = 0.15, DRINK_SUGAR_RATIO = 0.5, DRINK_MIN_KCAL = 15.0;
const DRINK_WORDS = ["gaseosa", "gaseosas", "refresco", "bebida", "jugo", "soda", "cola", "malta", "energizante", "hidratante", "nectar", "limonada", "te", "agua", "coca cola", "pepsi"];
const NOT_DRINK_SUGAR = ["salsa", "aderezo", "sopa", "caldo", "vinagre", "mezcla", "sirope", "jarabe", "leche", "yogur", "yogurt", "kumis"];
function sanity(v, hay) {
  const notes = [];
  for (const k of ["fat_g", "saturated_fat_g", "carbohydrates_g", "sugars_g", "fiber_g", "protein_g", "added_sugars_g", "trans_fat_g"]) {
    const x = v[k];
    if (x !== null && x !== undefined && (x < 0 || x > 100.0)) { v[k] = null; notes.push(`${k} imposible (${fmtG(x)}) descartado`); }
  }
  const f = v.fat_g, c = v.carbohydrates_g, pr = v.protein_g;
  const e = v.energy_kcal;
  if (e !== null && e !== undefined && (e < 0 || e > 950.0)) {
    const atw = f !== null && c !== null && pr !== null ? 9.0 * f + 4.0 * c + 4.0 * pr : null;
    if (e > 950.0 && atw && atw >= 20.0 && Math.abs(atw - e / 4.184) / atw <= 0.25) { v.energy_kcal = pyRound(e / 4.184, 1); notes.push("energía en kJ convertida a kcal"); }
    else { v.energy_kcal = null; notes.push("energía imposible descartada"); }
  }
  if (v.energy_kcal === ENERGY_PLACEHOLDER && f !== null && c !== null && pr !== null) {
    const atw = 9.0 * f + 4.0 * c + 4.0 * pr;
    if (atw < 20.0 || Math.abs(atw - ENERGY_PLACEHOLDER) / atw > ENERGY_PLACEHOLDER_TOL) { v.energy_kcal = pyRound(atw, 1); notes.push("energía de 100 kcal no coincide con los macronutrientes: recalculada"); }
  }
  const na = v.sodium_mg;
  if (na !== null && na !== undefined) {
    if (na < 0 || na > SODIUM_MAX_MG) { v.sodium_mg = null; notes.push("sodio imposible descartado"); }
    else if (na > SODIUM_MAX_PLAIN_MG && !has(hay, SALTY_OK)) { v.sodium_mg = null; notes.push("sodio descartado (error de unidad probable)"); }
    else if (na > SODIUM_MAX_DRINK_MG && has(hay, ["leche", "yogur", "yogurt", "jugo", "gaseosa", "bebida", "refresco", "kumis", "avena liquida", "te frio", "agua"]) && !has(hay, ["caldo", "sopa", "consome", "salsa", "suero"])) { v.sodium_mg = null; notes.push("sodio descartado (error de unidad probable)"); }
  }
  if (v.saturated_fat_g !== null && v.fat_g !== null && v.saturated_fat_g > v.fat_g + 0.5) { v.fat_g = v.saturated_fat_g; notes.push("grasa total ajustada a la saturada"); }
  return notes;
}

function ingredientList(text) {
  return norm(text).replace(/\b(contiene|puede contener|trazas de)\b.*$/, "");
}

function detectAdditives(ing, processedMeat) {
  const found = new Map();
  const n = Math.max(ing.length, 1);
  const add = (code, pos) => {
    if (found.has(code)) { const f = found.get(code); f.pos = Math.min(f.pos, pos); return; }
    const rec = ADD_DB.get(code);
    if (rec) {
      let [cls, name, note] = rec;
      if (NITRITES.has(code)) cls = processedMeat ? "A3" : "A2";
      else if (cls === "A3" && !REGULATOR_A3.has(code)) cls = "A2";
      const evidence = (REGULATOR_A3.has(code) || (NITRITES.has(code) && processedMeat) || REGULATORY_WARN.has(code)) ? "regulatory"
        : (OBSERVATIONAL.has(code) || NITRITES.has(code)) ? "observational" : "technological";
      found.set(code, { code: "E" + code.toUpperCase(), name, cls, note, pos, known: true, evidence });
    } else found.set(code, { code: "E" + code.toUpperCase(), name: "E" + code.toUpperCase(), cls: "A0", note: "sin clasificar", pos, known: false, evidence: "unknown" });
  };
  for (const m of ing.matchAll(E_RX)) {
    const num_ = m[1], rom = m[2] || "", sfx = m[3] || "";
    const cands = [num_ + rom + sfx, num_ + sfx, num_ + rom, num_];
    const code = cands.find((c) => ADD_DB.has(c)) ?? num_ + sfx;
    add(code, m.index / n);
  }
  for (const [name, code] of ADD_NAMES) {
    const m = termRx(name).exec(ing);
    if (m) add(code, m.index / n);
  }
  return [...found.values()].sort((a, b) => a.pos - b.pos);
}

function fvlPercent(ing, nutrition, categoryText) {
  void categoryText;
  if (nutrition && typeof nutrition === "object" && num(nutrition.fvl_pct) !== null) return [Math.min(num(nutrition.fvl_pct), 100.0), "dato"];
  if (!ing) return [0.0, "sin ingredientes"];
  if (/100\s*%\s*(jugo|zumo|fruta|natural|puro)/.test(ing) || /(jugo|zumo) 100\s*%/.test(ing)) return [100.0, "100% jugo"];
  let tot = 0.0;
  for (const m of ing.matchAll(/([a-z][a-z ]{2,40}?)\s*\(?\s*(\d{1,3}(?:[.,]\d+)?)\s*%/g)) {
    const words = m[1], val = parseFloat(m[2].replace(",", "."));
    if (has(words, D.FRUIT_VEG_LEG) && !has(words, D.FVL_EXCLUDE)) tot += val;
  }
  for (const m of ing.matchAll(/(\d{1,3}(?:[.,]\d+)?)\s*%\s*(?:de\s+)?([a-z][a-z ]{2,40})/g)) {
    const val = parseFloat(m[1].replace(",", ".")), words = m[2];
    if (has(words, D.FRUIT_VEG_LEG) && !has(words, D.FVL_EXCLUDE)) tot += val;
  }
  if (tot > 0) return [Math.min(tot, 100.0), "porcentaje declarado"];
  const parts = ing.split(/[,;.]/).map((x) => x.trim()).filter(Boolean);
  if (parts.length) {
    const f = parts[0];
    if (has(f, D.FRUIT_VEG_LEG) && !has(f, D.FVL_EXCLUDE)) {
      if (parts.length <= 2) return [100.0, "ingrediente único (heurística)"];
      return [50.0, "primer ingrediente (heurística)"];
    }
  }
  return [0.0, "ninguno"];
}

const classify = (cuts, raw) => { for (const [letter, hi] of cuts) if (raw <= hi) return letter; return "E"; };
function nutritionScore(cls, raw, model) {
  const [hi, lo] = CLASS_SCORE[cls], [rLo, rHi] = CLASS_RAW[model][cls];
  if (rHi === rLo) return hi;
  const x = Math.min(Math.max(raw, rLo), rHi);
  return hi - ((hi - lo) * (x - rLo)) / (rHi - rLo);
}
const bandOf = (score) => { for (const [lim, name] of BANDS) if (score >= lim) return name; return "Malo"; };
const classRank = (c) => CLASS_ORDER.indexOf(c);
const signed = (n) => (n >= 0 ? "+" : "-") + Math.abs(n);

export function whoGateHard(gateReasons) {
  return gateReasons.some((r) => r.includes("grasa") || r.includes("azúcares") || r.includes("sodio"));
}

export function scoreFood(product) {
  product = product || {};
  const name = norm(product.name), category = norm(product.category);
  const ingRaw = product.ingredients || product.ingredients_text || "";
  const ing = ingredientList(ingRaw);
  const hasIng = ing.length >= 3;
  const hay = `${name} ${category}`;
  const reasons = [], seals = [], caps = [], advisories = [];
  const [p, nutr] = per100(product);
  const [v, inferred0] = fixMissing(p);
  const inferred = inferred0.concat(sanity(v, hay));

  const base = { score: null, band: "Sin datos", nutri_class: null, parts: { nutrition: null, additives: null, processing: null },
    who_gate: false, seals: [], reasons, confidence: 0.0, version: VERSION, ns_version: NS_VERSION, seal_version: SEAL_VERSION,
    category_model: null, nutri_points: null, caps, additives: [], markers: [], score_precap: null, additive_penalty: null, ean: product.ean ?? null,
    advisories, child_warning: false };

  for (const [k, why] of OUT_OF_SCOPE) {
    if (hay.includes(k)) { reasons.push(`Sin puntaje: ${why}.`); return base; }
  }
  if (has(hay, D.ALCOHOL) && !has(hay, ["sin alcohol", "0.0", "cero alcohol", "malta", "alcohol free"])) {
    reasons.push("Sin puntaje: bebida alcohólica (fuera del alcance de Nutri-Score).");
    return base;
  }

  const required = ["energy_kcal", "sugars_g", "saturated_fat_g", "sodium_mg", "protein_g"];
  const missing = required.filter((k) => v[k] === null);
  if (missing.length) {
    reasons.push("Sin datos: falta información nutricional (" + missing.join(", ") + "). No se muestra puntaje de color.");
    base.confidence = 0.0;
    return base;
  }

  const kcal = v.energy_kcal, kj = kcal * 4.184;
  let sugars = v.sugars_g; const sat = v.saturated_fat_g, prot = v.protein_g, sodiumMg = v.sodium_mg;
  const saltG = (sodiumMg * 2.5) / 1000.0;
  const fatTotal = v.fat_g;
  const trans = v.trans_fat_g || 0.0;
  let confidence = 1.0;
  if (inferred.length) confidence -= 0.05;
  let fibre = v.fiber_g;
  if (fibre === null) { fibre = 0.0; confidence -= 0.08; reasons.push("Fibra no declarada: se asume 0 (menor confianza)."); }

  let ingNs = ing;
  for (const ph of D.NO_SUGAR_PHRASES) ingNs = ingNs.split(ph).join(" ");
  const addedSugarEvidence = hasIng && has(ingNs, D.ADDED_SUGAR);
  const sweetenerSpecific = hasIng && has(ing, D.NNS_TERMS);
  const sweetenerGeneric = hasIng && has(ing, D.GENERIC_SWEETENER);
  const polyol = hasIng && has(ing, D.POLYOLS);
  const nns = Boolean(sweetenerSpecific || (sweetenerGeneric && !polyol));
  const anySweetener = Boolean(nns || polyol || sweetenerGeneric);
  const ingFl = ing.replace(/\b(?:added )?for (?:flavor|flavour)(?: and balance)?|para dar sabor|para sabor/g, " ");
  const flavour = hasIng && has(ingFl, D.FLAVOUR);
  const colourCodes = hasIng && COLOUR_CODE_RX.test(ing);
  const colour = hasIng && (has(ing, D.COLOUR) || colourCodes);
  const enhancer = hasIng && has(ing, D.ENHANCER);
  const processedMeat = has(hay, D.PROCESSED_MEAT) || (hasIng && has(ing, ["nitrito", "nitrito de sodio", "sal curante", "e250", "e249", "ins 250"]) && has(hay, [...D.RED_MEAT, "carne", "pollo", "pavo"]));
  const addList = hasIng ? detectAdditives(ing, processedMeat) : [];

  const nbasis = norm(nutr.basis);
  const liquidFlag = ["ml", "100ml", "per_100ml", "100 ml"].includes(nbasis);
  const nameLead = name.split(" ").filter(Boolean).slice(0, 2).join(" ");
  let isBev = liquidFlag || ((has(category, D.BEVERAGE_CAT) || has(nameLead, D.BEVERAGE_CAT)) && !has(hay, D.NOT_BEVERAGE));
  if (hay.includes("leche") && has(hay, ["en polvo", "condensada", "evaporada", "polvo"])) isBev = false;
  if (has(hay, ["sopa", "caldo", "gazpacho", "crema de"]) && !liquidFlag) isBev = false;
  let isWater = false;
  if (isBev && has(hay, D.WATER_WORDS) && !has(hay, D.WATER_NOT)) {
    const sweetish = nns || flavour || sugars > 0 || kcal > 0 || anySweetener;
    isWater = !sweetish && (!hasIng || has(ing, ["agua", "sales minerales", "minerales", "dioxido de carbono", "co2", "carbonatada", "e290", "water", "carbon dioxide", "artesian", "mineral"]));
  }
  if (isBev && has(hay, DRINK_WORDS) && !has(hay, NOT_DRINK_SUGAR) && kcal >= DRINK_MIN_KCAL && prot <= 1.5 && (fatTotal || 0.0) <= 1.0 && !polyol) {
    const estSugar = (kcal - 4.0 * prot - 9.0 * (fatTotal || 0.0)) / 4.0;
    if (estSugar > 0 && sugars < DRINK_SUGAR_RATIO * estSugar) {
      inferred.push(`azúcares estimados de la energía (${fmt1(estSugar)} g; el valor declarado ${fmtG(sugars)} g no cuadra con las calorías)`);
      sugars = pyRound(estSugar, 1);
      isWater = false;
    }
  }
  const isCheese = !isBev && has(hay, D.CHEESE_CAT) && !has(hay, D.NOT_CHEESE);
  let isFats = false;
  if (!isBev && !isCheese) {
    if (has(hay, D.FAT_CAT) && !has(hay, D.NOT_FAT)) isFats = true;
    else if (fatTotal !== null && fatTotal >= 80) isFats = true;
  }
  let isRed = false;
  if (!(isBev || isCheese || isFats)) {
    const meaty = has(hay, D.RED_MEAT) && !has(hay, D.POULTRY_FISH);
    let meatyIng = false;
    if (hasIng && has(hay, ["embutido", "salchicha", "jamon", "carne", "chorizo", "mortadela", "hamburguesa", "salchichon", "tocineta"])) {
      const lead = ing.split(/[,;.]/).slice(0, 2).join(" ");
      meatyIng = has(lead, D.RED_MEAT) && !has(lead.split(",")[0], D.POULTRY_FISH);
    }
    isRed = Boolean(meaty && (meatyIng || !hasIng || has(hay, ["res", "cerdo", "cordero", "tocineta", "tocino", "jamon", "chorizo", "carne de res", "ternera"])));
    if (has(hay, ["enlatad", "conserva", "lata"]) && has(hay, D.POULTRY_FISH)) isRed = false;
  }
  const model = isBev ? "beverage" : isFats ? "fats" : "general";
  const variant = isBev ? "beverage" : isFats ? "fats" : isCheese ? "cheese" : isRed ? "red_meat" : "general";
  base.category_model = variant;

  let [fvlPct, fvlMethod] = fvlPercent(ing, nutr, category);
  if (isFats && hasIng && has(ing, ["aceite de oliva", "aceite de aguacate", "oliva virgen", "aceite de oliva virgen"]) && typeof nutr.fvl_pct !== "number") {
    if (/^\s*(aceite de (oliva|aguacate)|oliva)/.test(ing) || name.split(" ").slice(0, 3).includes("oliva")) { fvlPct = 100.0; fvlMethod = "aceite de oliva/aguacate"; }
  }
  if (fvlPct > 0 && fvlMethod.endsWith("(heurística)")) confidence -= 0.04;

  const P_ = {};
  let N, P, raw, cls, cuts;
  if (model === "beverage") {
    P_.energy = pts(kj, D.BEV_ENERGY_KJ); P_.sugars = pts(sugars, D.BEV_SUGARS); P_.sat_fat = pts(sat, D.GEN_SATFAT);
    P_.salt = pts(saltG, GEN_SALT); P_.nns = nns ? BEV_NNS_POINTS : 0;
    N = Object.values(P_).reduce((a, b) => a + b, 0);
    P_.protein = pts(prot, D.BEV_PROTEIN); P_.fibre = pts(fibre, D.GEN_FIBRE); P_.fvl = fvlPts(fvlPct, D.BEV_FVL);
    P = P_.protein + P_.fibre + P_.fvl;
    raw = N - P; cuts = CUTS_BEV;
    cls = isWater ? "A" : classify(cuts, raw);
  } else {
    if (model === "fats") {
      P_.energy_sat = pts(sat * SAT_KJ_PER_G, D.FAT_ENERGY_SAT_KJ);
      const ratio = fatTotal ? (100.0 * sat) / fatTotal : 0.0;
      P_.sat_ratio = D.FAT_SAT_RATIO.reduce((a, t) => a + (ratio >= t ? 1 : 0), 0);
    } else { P_.energy = pts(kj, D.GEN_ENERGY_KJ); P_.sat_fat = pts(sat, D.GEN_SATFAT); }
    P_.sugars = pts(sugars, D.GEN_SUGARS); P_.salt = pts(saltG, GEN_SALT);
    N = Object.values(P_).reduce((a, b) => a + b, 0);
    P_.protein = pts(prot, D.GEN_PROTEIN);
    if (variant === "red_meat") P_.protein = Math.min(P_.protein, 2);
    P_.fibre = pts(fibre, D.GEN_FIBRE); P_.fvl = fvlPts(fvlPct, D.GEN_FVL);
    const nLimit = model === "fats" ? 7 : 11;
    if (variant === "cheese" || N < nLimit) P = P_.protein + P_.fibre + P_.fvl;
    else { P = P_.fibre + P_.fvl; reasons.push("Puntos de proteína no contados (puntos negativos altos, regla Nutri-Score 2023)."); }
    raw = N - P; cuts = model === "fats" ? CUTS_FATS : CUTS_GENERAL;
    cls = classify(cuts, raw);
  }
  base.nutri_points = { ...P_, N, P, raw };

  const grain = !isBev && has(hay, D.REFINED_GRAIN_CAT) && !has(hay, D.WHOLE_GRAIN) && !(hasIng && has(ing.split(",")[0], D.WHOLE_GRAIN));
  if (grain && fibre < 3.0 && classRank(cls) < 2) {
    cls = "C"; reasons.push("Grano refinado con poca fibra: no llega a A/B (regla de fibra)."); caps.push("refined_grain_C");
  }
  let nutScore = nutritionScore(cls, raw, model in CLASS_RAW ? model : "general");
  if (isWater) nutScore = 100.0;
  if (cls === "C" && caps.includes("refined_grain_C")) nutScore = Math.min(nutScore, CLASS_SCORE.C[0]);

  const sodiumPerKcal = kcal > 0 ? sodiumMg / kcal : sodiumMg > 0 ? 999 : 0;
  const nonCaloricDrink = isBev && kcal <= 5;
  const sodiumHigh = nonCaloricDrink ? sodiumMg >= 40 : sodiumPerKcal >= 1.0 || sodiumMg >= 300;
  let freeSugar, fsSrc;
  if (v.added_sugars_g !== null) { freeSugar = v.added_sugars_g; fsSrc = "declarado"; }
  else if (isBev && (has(hay, D.JUICE) || (hasIng && has(ing, D.JUICE)))) { freeSugar = sugars; fsSrc = "jugo (azúcar del jugo cuenta como libre)"; }
  else if (addedSugarEvidence) { freeSugar = sugars; fsSrc = "estimado: ingredientes con azúcar añadido"; }
  else { freeSugar = 0.0; fsSrc = "sin azúcar añadido"; }
  const pct = (g, k) => (kcal > 0 ? ((g * k) / kcal) * 100.0 : 0.0);
  const freePct = pct(freeSugar, 4), satPct = pct(sat, 9), transPct = pct(trans, 9);
  const sodiumAdded = Boolean((hasIng && has(ing, D.SALT_ADDED)) || (!hasIng && sodiumMg >= 300));
  const fatAdded = Boolean(hasIng && has(ing, D.FAT_ADDED));
  const industrialTrans = Boolean(hasIng && (has(ing, D.HYDROGENATED) || ing.includes("hidrogenad")));
  const juice100 = fsSrc.startsWith("jugo") && !addedSugarEvidence;

  if (freePct >= 10.0 && ((v.added_sugars_g !== null && v.added_sugars_g > 0) || addedSugarEvidence) && !juice100) seals.push("EXCESO EN AZÚCARES LIBRES");
  if (satPct >= 10.0 && fatAdded) seals.push("EXCESO EN GRASAS SATURADAS");
  if (transPct >= 1.0 && industrialTrans) seals.push("EXCESO EN GRASAS TRANS");
  if (sodiumHigh && sodiumAdded) seals.push("EXCESO EN SODIO");
  const nNutrientSeals = seals.length;
  if (anySweetener) { seals.push(SEAL_SWEETENER); advisories.push(ADVISORY_CHILD_SWEETENER); }
  if (freePct >= 10.0 && juice100) reasons.push("Azúcar del jugo cuenta como libre para la moderación, pero no lleva sello (sin azúcar añadido).");
  let sealPen;
  if (SEAL_MODE === "disagree") sealPen = ["A", "B", "C"].includes(cls) ? Math.min(SEAL_PENALTY_MAX, SEAL_PENALTY * nNutrientSeals) : 0;
  else sealPen = 0;
  nutScore = Math.max(0.0, nutScore - sealPen);
  if (seals.length) reasons.push("Sellos calculados: " + seals.join("; ") + (sealPen ? ` (sellos de nutrientes restan ${sealPen} puntos de Nutrición).` : " (se muestran; no restan puntos)."));

  const gateReasons = [];
  if (satPct > 10.0) gateReasons.push(`grasa saturada ${fmt0(satPct)}% de la energía (>10%)`);
  if (transPct > 1.0) gateReasons.push(`grasa trans ${fmt1(transPct)}% de la energía (>1%)`);
  const fsLimit = isBev ? 5.0 : 10.0;
  if (freePct > fsLimit) gateReasons.push(`azúcares libres ${fmt0(freePct)}% de la energía (>${fmt0(fsLimit)}%)`);
  if (nonCaloricDrink) { if (sodiumMg > 40) gateReasons.push("sodio >40 mg/100 mL"); }
  else if (sodiumPerKcal > 1.0 || sodiumMg > 300) gateReasons.push("sodio >1 mg/kcal o >300 mg/100 g");
  if (anySweetener) gateReasons.push("contiene edulcorante");
  if (flavour) gateReasons.push("contiene saborizante/aroma");
  if (colour) gateReasons.push("contiene colorante");
  const whoGate = gateReasons.length > 0 && !isWater;
  const gateNutrient = whoGate && whoGateHard(gateReasons);
  const nSensory = [anySweetener, flavour, colour].filter(Boolean).length;
  if (whoGate && gateNutrient) reasons.push("Moderación (OMS): " + gateReasons.join("; ") + ". La mejor banda queda bloqueada.");
  else if (whoGate) reasons.push("Moderación (OMS, solo sensorial): " + gateReasons.join("; ") + ". Resta puntos; no bloquea la banda.");

  let addPen = 0.0, a3 = false, unknownAdd = 0;
  const obs = [];
  const addView = [];
  for (const a of addList) {
    const w = 1.0 - 0.5 * a.pos;
    addPen += D.CLASS_PENALTY[a.cls] * w;
    addView.push({ code: a.code, name: a.name, cls: a.cls, note: a.note, evidence: a.evidence });
    if (a.cls === "A3") { a3 = true; reasons.push(`Aditivo de riesgo alto (A3, evidencia regulatoria): ${a.name}. ${a.note}`.trim()); }
    else if (a.cls === "A2") reasons.push(`Aditivo de riesgo moderado (A2): ${a.name}. ${a.note}`.trim());
    if ((a.cls === "A1" || a.cls === "A2") && a.evidence === "observational") obs.push(a.name);
    if (!a.known) unknownAdd += 1;
  }
  if (obs.length) reasons.push("Evidencia solo observacional (cohortes): " + obs.join(", ") + ". Resta puntos de Aditivos, sin tope.");
  const additivesPart = hasIng ? Math.max(0.0, 100.0 - addPen) : null;
  if (unknownAdd) confidence -= Math.min(0.1, 0.03 * unknownAdd);

  const markers = {};
  let processingPart = null;
  const PW = D.PROC_WEIGHTS;
  if (hasIng) {
    if (flavour) markers.flavour = PW.flavour;
    if (nns || polyol || sweetenerGeneric) markers.sweetener = nns || sweetenerGeneric ? PW.sweetener : 10;
    if (colour) markers.colour = PW.colour;
    if (enhancer) markers.flavour_enhancer = PW.enhancer;
    const sv = D.SUGAR_VARIETIES.filter((t) => termRx(t).test(ingNs));
    if (sv.length) markers.sugar_variety = Math.min(2, new Set(sv).size) * PW.sugar_variety;
    if (has(ing, [...D.HYDROGENATED, ...D.INTERESTERIFIED])) markers.hydrogenated_or_modified_oil = PW.hydrogenated_or_modified_oil;
    if (has(ing, D.THICK_EMULS) || addList.some((a) => ["E471", "E466", "E433", "E407", "E322", "E472"].includes(a.code))) markers.emulsifier_stabilizer = PW.emulsifier_stabilizer;
    if (has(ing, D.MOD_STARCH)) markers.modified_starch = PW.modified_starch;
    if (has(ing, D.PROTEIN_ISOLATE)) markers.protein_isolate = PW.protein_isolate;
    if (has(ing, D.ADDED_FIBRE)) markers.added_fibre = PW.added_fibre;
    let mult = 1.0;
    if (processedMeat) mult = 1.5;
    else if ((grain && has(ing, D.WHOLE_GRAIN)) || (has(hay, ["cereal", "cereales", "hojuelas"]) && has(ing.split(",")[0], D.WHOLE_GRAIN))) mult = 0.6;
    const sensory = new Set(["flavour", "sweetener", "colour", "flavour_enhancer"]);
    const cleanProfile = (cls === "A" || cls === "B") && !whoGateHard(gateReasons);
    const sensMult = cleanProfile ? 0.7 : 1.0;
    let totalPen = 0.0;
    for (const [k, wgt] of Object.entries(markers)) totalPen += wgt * (mult * (sensory.has(k) ? sensMult : 1.0));
    const nIng = ing.split(/[,;]/).filter((x) => x.trim()).length;
    const poco = Object.keys(markers).length === 0 && nIng <= 5 && addPen <= 5 && !a3;
    processingPart = Math.max(0.0, Math.min(100.0, 90.0 - totalPen + (poco ? 10.0 : 0.0)));
    if (Object.keys(markers).length) reasons.push("Marcadores de ultraprocesado: " + Object.keys(markers).sort().join(", ") + ".");
    if (poco) reasons.push("Poco procesado: lista corta sin marcadores de ultraprocesado.");
  }

  const parts = { nutrition: pyRound(nutScore, 1), additives: additivesPart === null ? null : pyRound(additivesPart, 1), processing: processingPart === null ? null : pyRound(processingPart, 1) };
  if (!hasIng) { confidence -= 0.30; reasons.push("Sin lista de ingredientes: aditivos y procesamiento no evaluados (menor confianza)."); }
  const drinkSweet = Boolean(isBev && !isWater && gateReasons.some((r) => r.includes("azúcares") || r.includes("edulcorante") || r.includes("saborizante") || r.includes("colorante")));
  let capD = null;
  if (!isWater && (processedMeat || has(hay, D.DISCRETIONARY_TERMS))) capD = processedMeat ? CAP_PROCESSED_MEAT : CAP_DISCRETIONARY;
  const ctx = { nut: nutScore, add: additivesPart, proc: processingPart, cls, isWater, a3, whoGate, gateNutrient, nSensory, drinkSweet, capD,
    nns: Boolean(nns), flavour: Boolean(flavour), colour: Boolean(colour), isBev: Boolean(isBev), sealPen,
    waterClean: !(addList.length && addList.some((a) => a.cls !== "A0")) };
  const [score, newCaps] = finalize(ctx);
  caps.push(...newCaps);

  reasons.unshift(`Nutri-Score 2023 (modelo ${variant}): clase ${cls} (puntos ${signed(raw)}).`);
  if (fvlPct > 0) reasons.push(`Fruta/verdura/legumbre ≈ ${fmt0(fvlPct)}% (${fvlMethod}).`);
  if (inferred.length) reasons.push("Datos inferidos: " + inferred.join("; ") + ".");
  if (isWater) reasons.push("Agua: única bebida clase A.");

  Object.assign(base, { score, band: bandOf(score), nutri_class: cls, parts, who_gate: whoGate, seals,
    confidence: pyRound(Math.max(0.05, Math.min(1.0, confidence)), 2), additives: addView, markers: hasIng ? Object.keys(markers).sort() : [] });
  Object.assign(base, { score_precap: ctx.scorePrecap, additive_penalty: pyRound(addPen, 2), ean: product.ean ?? null, advisories, child_warning: advisories.length > 0 });
  return base;
}

/** Combine the three parts and apply the ceiling, deductions and caps (port of _finalize). w = [nutrition, additives, processing] weights. */
export function finalize(ctx, w = null) {
  const [wn, wa, wp] = w || [W_NUTRITION, W_ADDITIVES, W_PROCESSING];
  const { nut, cls, isWater } = ctx;
  const caps = [];
  let wsum = wn, tot = wn * nut;
  if (ctx.add !== null) { wsum += wa; tot += wa * ctx.add; }
  if (ctx.proc !== null) { wsum += wp; tot += wp * ctx.proc; }
  let score = tot / wsum;
  ctx.scorePrecap = pyRound(score, 1);
  const ceiling = Math.min(CLASS_SCORE[cls][0], nut + CEILING_MARGIN);
  if (score > ceiling && !isWater) { score = ceiling; caps.push(`nutrition_ceiling<=${fmt0(ceiling)}`); }
  const sweetDed = ctx.nns && !ctx.isBev ? SENSORY_DEDUCT : 0;
  const sensOnly = ctx.whoGate && !ctx.gateNutrient;
  const fcDed = sensOnly ? SENSORY_DEDUCT * (Number(Boolean(ctx.flavour)) + Number(Boolean(ctx.colour))) : 0;
  const ded = Math.min(sweetDed + fcDed, SENSORY_DEDUCT_MAX, Math.max(0, OVERLAY_MAX - (ctx.sealPen || 0)));
  if (ded) { score -= ded; caps.push(`sensory_deduction-${ded}`); }
  if (ctx.a3) { score = Math.min(score, CAP_A3); caps.push("A3<=49"); }
  if (ctx.whoGate) {
    if (ctx.gateNutrient) { score = Math.min(score, CAP_GATE); caps.push("who_gate<=74"); }
    if (ctx.drinkSweet && score > CAP_DRINK_GATE) { score = CAP_DRINK_GATE; caps.push("drink_gate<=49"); }
  }
  if (ctx.capD !== null && score > ctx.capD) { score = ctx.capD; caps.push(`discretionary<=${ctx.capD}`); }
  score = pyRound(Math.max(0.0, Math.min(100.0, score)), 0);
  if (isWater) score = ctx.waterClean ? 100 : score;
  if (ctx.a3) score = Math.min(score, CAP_A3);
  if (ctx.whoGate && ctx.gateNutrient) score = Math.min(score, CAP_GATE);
  return [score, caps];
}

/** Tie-break key (research rec. 5): [score, score_precap 1dp, nutri raw, additive penalty, #markers, ean]. */
export function rankKey(r) {
  const np = r.nutri_points || {};
  return [r.score, r.score_precap == null ? null : pyRound(r.score_precap, 1), np.raw ?? null, r.additive_penalty ?? null, (r.markers || []).length, String(r.ean ?? "")];
}

/** Ascending-sortable best-first key (unscored last). Compare with cmpSortKey. */
export function sortKey(r) {
  const [s, pc, raw, ap, mk, ean] = rankKey(r);
  if (s === null || s === undefined) return [1, 0, 0, 0, 0, 0, ean];
  return [0, -s, -(pc || 0.0), raw ?? 99, ap || 0.0, mk, ean];
}
export function cmpSortKey(a, b) {
  const x = sortKey(a), y = sortKey(b);
  for (let i = 0; i < x.length; i++) { if (x[i] < y[i]) return -1; if (x[i] > y[i]) return 1; }
  return 0;
}

/** Rec. 6: strictly higher score, or same score with >= ALT_MIN_PRECAP_GAIN more pre-cap points. */
export function isBetterAlternative(current, c) {
  if (current.score == null || c.score == null) return false;
  if (c.ean != null && c.ean === current.ean) return false;
  return c.score > current.score || (c.score === current.score && (c.score_precap || 0) - (current.score_precap || 0) >= ALT_MIN_PRECAP_GAIN);
}
export function suggestAlternatives(current, candidates, limit = 5) {
  return candidates.filter((c) => isBetterAlternative(current, c)).sort(cmpSortKey).slice(0, limit);
}
