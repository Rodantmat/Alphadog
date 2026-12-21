// Label parser for photos taken in the app (on-device OCR -> text lines with boxes). Pure functions, no I/O.
// Input photo: { lines: [{ t, x, y, w, h }] }  (x,y = box centre, 0..1 top-left origin)  and/or { text }.
// Output: { nutrition: {per_100, per_serving, serving_g, serving_size, basis, derived}, ingredients, allergens_contains[],
//           allergens_traces[], registro, seals[], claims[], net_quantity, servings_per_pack, issues[], domain_hint }
// Rejecting a doubtful table beats storing a wrong one: every table goes through sanity() and strict().

export const PARSER_VERSION = "label-js-v1";

export const strip = (s) => String(s ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[μµ]/g, "u").toLowerCase();

const NUTR = [
  ["energy_kcal", /calor[i1l]as|energ[i1l]a|\bkcal\b|calories|valor energetico/],
  ["fat_g", /grasa total|grasas totales|total fat|\blipidos\b|^grasas?\b(?! sat| trans| mono| poli)|^fat\b/],
  ["saturated_fat_g", /saturad|sat\.? fat|grasa sat/],
  ["trans_fat_g", /\btrans\b/],
  ["carbohydrates_g", /c?arbohidrat|hidratos de carbono|carbohydrate|^carb\b/],
  ["fiber_g", /fibra|fiber|fibre/],
  ["added_sugars_g", /anadid|added sugar/],
  ["sugars_g", /azucares totales|azucar(?:es)?\b(?! anadid)|total sugars|^sugars/],
  ["protein_g", /prote[i1l]na|protein|rote[i1l]na/],
  ["sodium_mg", /sodio|sodium/],
  ["polyols_g", /polialcohol|sugar alcohol|polioles/],
  ["cholesterol_mg", /colesterol|cholesterol/],
  ["calcium_mg", /^calcio|^calcium/],
  ["iron_mg", /^hierro|^iron/],
];
const SKIP_LABEL = /no es fuente|significativ|no contiene|valores diarios|porcentaje|% vd|%vd|% dv|calorias de grasa|calories from fat|energia de grasa/;
const NUM = /(<\s*)?(\d{1,4}(?:[.,]\d{1,3})?)\s*(mg|kcal|kj|ug|mcg|g)?(?![a-z])/g;
const HEAD100 = /por\s*100\s*(g|ml|gr|cc)|100\s*(g|ml|gr)\b|per\s*100/;
const HEADSERV = /por\s*porci|porcion|per\s*serving|por\s*medida|por\s*unidad|por\s*racion/;

const toNum = (s) => {
  let t = String(s).replace(",", ".");
  if ((t.match(/\./g) || []).length > 1) t = t.replace(/\./g, (m, i, a) => (i < t.lastIndexOf(".") ? "" : m));
  const v = parseFloat(t);
  return Number.isFinite(v) ? v : null;
};
function normUnit(key, v, unit) {
  if (v == null) return null;
  const u = (unit || "").toLowerCase();
  if (key.endsWith("_mg")) return u === "g" ? v * 1000 : (u === "ug" || u === "mcg") ? v / 1000 : v;
  if (key.endsWith("_g")) return u === "mg" ? v / 1000 : v;
  if (key === "energy_kcal" && u === "kj") return Math.round((v / 4.184) * 10) / 10;
  return v;
}

/** Group boxes into visual rows (tolerant to tilted photos) and sort left->right. */
export function toRows(lines) {
  const L = (lines || []).filter((l) => l && typeof l.t === "string" && l.t.trim() && Number.isFinite(l.x) && Number.isFinite(l.y))
    .map((l) => ({ t: strip(l.t).replace(/\s+/g, " ").trim(), raw: l.t, x: +l.x, y: +l.y, w: +l.w || 0.1, h: +l.h || 0.02 }));
  if (!L.length) return [];
  const hs = L.map((l) => l.h).sort((a, b) => a - b), mh = Math.max(hs[Math.floor(hs.length / 2)], 0.008);
  L.sort((a, b) => a.y - b.y);
  const gaps = [];
  for (let i = 1; i < L.length; i++) { const d = L[i].y - L[i - 1].y; if (d > 0.6 * mh) gaps.push(d); }
  gaps.sort((a, b) => a - b);
  const pitch = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 0;
  const tol = Math.max(0.55 * mh, Math.min(0.35 * pitch, 1.2 * mh));
  const rows = [];
  for (const b of L) {
    const r = rows.find((r) => Math.abs(r.y - b.y) < Math.max(tol, 0.55 * b.h));
    if (r) { r.boxes.push(b); r.y = r.boxes.reduce((s, q) => s + q.y, 0) / r.boxes.length; } else rows.push({ y: b.y, boxes: [b] });
  }
  rows.forEach((r) => r.boxes.sort((a, b) => a.x - b.x));
  rows.sort((a, b) => a.y - b.y);
  return rows;
}
const rowText = (r) => r.boxes.map((b) => b.t).join(" ");

function numsOf(text) {
  const out = [];
  for (const m of text.matchAll(NUM)) {
    const after = text.slice(m.index + m[0].length, m.index + m[0].length + 2);
    if (/^\s*%/.test(after)) continue;                 // % daily value, not an amount
    out.push({ v: toNum(m[2]), unit: m[3] || "", lt: !!m[1], idx: m.index });
  }
  return out;
}
const matchKey = (label) => {
  const t = label.replace(/[^a-z0-9. %/]/g, " ").replace(/\s+/g, " ").trim();
  if (!t || SKIP_LABEL.test(t)) return null;
  for (const [k, rx] of NUTR) if (rx.test(t)) return k;
  return null;
};

/** Serving size ("Tamano de porcion: 1 unidad (23 g)") -> grams/ml. */
export function servingOf(text) {
  const t = strip(text).replace(/\s+/g, " ");
  const m = t.match(/(?:tamano de (?:la )?porcion|porcion|serving size|medida casera)[^()0-9]{0,30}(?:[\d/]+[^()]{0,25})?\((?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml|gr|cc)\)/)
    || t.match(/(?:tamano de (?:la )?porcion|porcion|serving size)\s*:?\s*(?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml|gr|cc)\b/)
    || t.match(/\((?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml)\)/);
  if (!m) return { g: null, size: null };
  const g = toNum(m[1]);
  return { g: g > 0 && g < 2000 ? g : null, size: m[0].replace(/^[^a-z0-9(]+/, "").slice(0, 60) };
}

/** Table/rows reading: one nutrient per row, values to the right of the label in x order. */
function readRows(rows, serving) {
  // column order from the header rows
  let order = null, headX = {};
  for (const r of rows) {
    for (const b of r.boxes) {
      if (HEAD100.test(b.t) && !/porci/.test(b.t.replace(HEAD100, ""))) headX.p100 = headX.p100 ?? b.x;
      else if (HEADSERV.test(b.t) && !/tamano|numero|envase/.test(b.t)) headX.ps = headX.ps ?? b.x;
    }
    const tx = rowText(r);
    if (HEAD100.test(tx) && HEADSERV.test(tx)) {
      const a = tx.search(HEAD100), b = tx.search(HEADSERV);
      if (order == null) order = a < b ? ["p100", "ps"] : ["ps", "p100"];
    }
  }
  if (!order && headX.p100 != null && headX.ps != null) order = headX.p100 < headX.ps ? ["p100", "ps"] : ["ps", "p100"];
  const p100 = {}, ps = {};
  const used = new Set();
  for (const r of rows) {
    // label = text before the first numeric-led box; values after it
    let label = "", vals = [];
    for (const b of r.boxes) {
      const lead = b.t.match(/^(?:[^0-9<]*?)(?=[<\d])/);
      const hasNum = /\d/.test(b.t);
      const isValueBox = hasNum && (/^[<\s]*\d/.test(b.t) || /^[a-z .()]{0,6}\d/.test(b.t) && /(mg|g|kcal|kj|%)\b/.test(b.t) && b.t.replace(/[^a-z]/g, "").length <= 6);
      if (!isValueBox || !label) {
        // label text, possibly with trailing numbers ("grasa total 5 g 7%")
        const m = b.t.match(/^(.*?[a-z)])\s*[:.\-]?\s*((?:<\s*)?\d.*)$/);
        if (m && !label.length ? matchKey(m[1]) : null) { label = m[1]; vals.push(...numsOf(m[2]).map((n) => ({ ...n, x: b.x + b.w * 0.25 }))); continue; }
        if (!hasNum || !label) { label += (label ? " " : "") + (m && matchKey(m[1]) ? m[1] : b.t); if (m && matchKey(m[1])) vals.push(...numsOf(m[2]).map((n) => ({ ...n, x: b.x + b.w * 0.25 }))); continue; }
      }
      const ns = numsOf(b.t);
      ns.forEach((n, i) => vals.push({ ...n, x: b.x + (ns.length > 1 ? b.w * (i === 0 ? -0.25 : 0.25) : 0) }));
    }
    const key = matchKey(label);
    if (!key || used.has(key) || !vals.length) continue;
    // drop the "kcal" calories-from-fat style second number: only the first value for energy rows with "(kj)"
    used.add(key);
    vals.sort((a, b) => a.x - b.x);
    const unitDefault = key.endsWith("_mg") ? "mg" : key === "energy_kcal" ? "kcal" : "g";
    const conv = (n) => normUnit(key, n.v, n.unit || unitDefault);
    if (key === "energy_kcal") {
      // 'Calorias 292 kcal 1222 kJ': pick kcal-labelled / the smaller of a kcal/kJ pair
      const k = vals.filter((n) => n.unit === "kcal"), j = vals.filter((n) => n.unit === "kj");
      if (k.length === 0 && j.length) { const e = conv(j[0]); (order && order[0] === "ps" ? ps : p100)[key] = e; continue; }
      if (k.length >= 2) { p100[key] = k[0].v; ps[key] = k[1].v; continue; }
      if (k.length === 1 && vals.length >= 2 && vals.every((n) => n.unit !== "kj")) {
        vals.splice(0, vals.length, ...vals.filter((n) => n.unit !== "kj"));
      }
    }
    const nv = vals.filter((n) => n.unit !== "kj" || key !== "energy_kcal");
    if (nv.length >= 2 && order) {
      const [first, second] = order;
      (first === "p100" ? p100 : ps)[key] = conv(nv[0]);
      (second === "p100" ? p100 : ps)[key] = conv(nv[1]);
    } else if (nv.length >= 2) {
      p100[key] = conv(nv[0]); ps[key] = conv(nv[1]);
    } else if (nv.length === 1) {
      // single value: which column?
      let col = order ? null : "ps";
      if (order && headX.p100 != null && headX.ps != null) col = Math.abs(nv[0].x - headX.p100) <= Math.abs(nv[0].x - headX.ps) ? "p100" : "ps";
      else if (headX.ps == null && headX.p100 != null) col = "p100";
      else if (!col) col = "ps";
      (col === "p100" ? p100 : ps)[key] = conv(nv[0]);
    }
  }
  return { p100, ps, order };
}

/** Plain-text fallback ('Calorias 292 kcal, Grasa 20 g ...'), used when no boxes or the row reader found too little. */
export function readText(text, serving) {
  const t = strip(text).replace(/\s+/g, " ");
  const m = t.search(/informacion nutricional|nutrition facts|datos de nutricion|tabla nutricional|nutricional/);
  const seg = m >= 0 ? t.slice(m, m + 1800) : t.slice(0, 1800);
  const i100 = seg.search(HEAD100), ips = seg.search(/por\s*porci|per\s*serving|por\s*medida|por\s*unidad|por\s*racion/);
  const two = i100 >= 0 && ips >= 0;                        // header names both columns -> two values per nutrient
  const order = two ? (i100 < ips ? ["p100", "ps"] : ["ps", "p100"]) : null;
  const base = !two && i100 >= 0 && (ips < 0) ? "p100" : "ps";
  const A = {}, B = {};                                        // first / second value per nutrient
  const take = (k, mm0, unitIdx) => {
    const vals = [];
    for (const n of numsOf(mm0)) { if (n.unit === "kj") continue; vals.push(normUnit(k, n.v, n.unit || (k.endsWith("_mg") ? "mg" : k === "energy_kcal" ? "kcal" : "g"))); }
    return vals;
  };
  for (const [k, rx] of NUTR) {
    const src = rx.source.replace(/\^/g, "").replace(/\(\?!?[^)]*\)/g, "");
    const re = new RegExp("(?:" + src + ")([a-z ]{0,18}?[^a-z]{0,12}?(?:<\\s*)?\\d{1,4}(?:[.,]\\d{1,3})?\\s*(?:mg|ug|mcg|kcal|g)?(?![a-z])(?:\\s*(?:\\(?[^a-z]{0,6}?)\\d{1,4}(?:[.,]\\d{1,3})?\\s*(?:mg|ug|mcg|kcal|g)?(?![a-z]))?)", "g");
    for (const mm of seg.matchAll(re)) {
      if (k === "fat_g" && /satur|trans/.test(mm[0])) continue;
      if (k === "sugars_g" && /anadid/.test(mm[0])) continue;
      if (k === "trans_fat_g" && !/trans/.test(mm[0])) continue;
      const vals = take(k, mm[1]);
      if (!vals.length) continue;
      A[k] = vals[0]; if (two && vals.length > 1) B[k] = vals[1];
      break;
    }
  }
  if (two) return order[0] === "p100" ? { p100: A, ps: B } : { p100: B, ps: A };
  return { p100: base === "p100" ? A : {}, ps: base === "ps" ? A : {} };
}

/** Sanity: fixes only safe things, returns {ok, issues}. Mirrors the Python plausible()/strict_reason() used by the crawler OCR. */
export function sanity(n, { strictText = false } = {}) {
  const issues = [];
  const num = (k) => (typeof n[k] === "number" ? n[k] : null);
  for (const k of Object.keys(n)) if (typeof n[k] !== "number" || n[k] < 0) delete n[k];
  const fat = num("fat_g"), carb = num("carbohydrates_g"), prot = num("protein_g");
  const have = [fat, carb, prot].filter((v) => v != null).length;
  if (have < 2) return { ok: false, issues: ["missing_macro"] };
  for (const k of ["fat_g", "carbohydrates_g", "protein_g", "sugars_g", "saturated_fat_g", "fiber_g"]) if (num(k) != null && n[k] > 100.5) return { ok: false, issues: ["over_100g_" + k] };
  if ((fat ?? 0) + (carb ?? 0) + (prot ?? 0) > 100.5) return { ok: false, issues: ["macros_over_100"] };
  for (const [part, whole] of [["saturated_fat_g", "fat_g"], ["trans_fat_g", "fat_g"], ["sugars_g", "carbohydrates_g"], ["fiber_g", "carbohydrates_g"], ["added_sugars_g", "sugars_g"]]) {
    if (num(part) != null && num(whole) != null && n[part] > n[whole] + 0.5) { if (part === "added_sugars_g") delete n[part]; else return { ok: false, issues: [part + "_over_parent"] }; }
  }
  const kcal = num("energy_kcal");
  if (kcal != null && (kcal > 950 || kcal < 0)) return { ok: false, issues: ["kcal_range"] };
  if (num("sodium_mg") != null && n.sodium_mg > 10000) delete n.sodium_mg;
  if (strictText && (Object.keys(n).length < 6 || kcal == null || fat == null || carb == null || prot == null)) return { ok: false, issues: ["text_read_incomplete"] };
  if (fat != null && carb != null && prot != null) {
    const pol = num("polyols_g") || 0, fib = num("fiber_g") || 0;
    const est = 9 * fat + 4 * (carb - pol - fib) + 2.4 * pol + 2 * fib + 4 * prot, estS = 9 * fat + 4 * carb + 4 * prot;
    if (kcal == null) { n.energy_kcal = Math.round(estS); issues.push("energy_estimated"); }
    else if (kcal > 0 && Math.min(Math.abs(kcal - est), Math.abs(kcal - estS)) / kcal > (strictText ? 0.15 : 0.25) && estS > 20) return { ok: false, issues: ["energy_mismatch"] };
    else if (kcal < 5 && estS > 40) return { ok: false, issues: ["energy_zero_with_macros"] };
  }
  return { ok: true, issues };
}

/** Per-serving column -> per 100 using the serving size (exact arithmetic, flagged derived). */
export function scaleTo100(ps, g) {
  const out = {};
  for (const [k, v] of Object.entries(ps)) if (typeof v === "number") out[k] = Math.round((v * 100 / g) * 100) / 100;
  return out;
}
/** When both columns exist they must agree with the serving size; returns the corrected serving grams or null if they disagree. */
export function agreeServing(p100, ps, g) {
  const keys = Object.keys(p100).filter((k) => /_g$|_mg$|kcal$/.test(k) && p100[k] > 0.5 && typeof ps[k] === "number" && ps[k] > 0);
  if (keys.length < 3) return { ok: true, g };
  const rs = keys.map((k) => ps[k] / p100[k]).sort((a, b) => a - b);
  const med = rs[Math.floor(rs.length / 2)];
  let good = 0;
  for (const r of rs) if (Math.abs(r - med) <= 0.3 * med + 0.02) good++;
  if (good < Math.ceil(keys.length * 0.6)) return { ok: false, g };
  const gOk = g && Math.abs(g / 100 - med) <= 0.25 * med;
  return { ok: true, g: gOk ? g : Math.round(med * 1000) / 10, inferred: !gOk };
}

const STOP = /(contiene\b|puede contener|registro|reg\.? san|notificaci|fabricado|elaborado|importado|distribuido|conservese|consumase|informacion nutricional|nutrition|modo de|preparaci|lote|vence|industria colombiana|mantengase|advertencia|ingredients:|tabla nutricional|consumir preferiblemente)/;
export function ingredientsOf(rows, fullText) {
  const joined = rows.length ? rows.map(rowText).join(" ") : fullText || "";
  const raw = rows.length ? rows.map((r) => r.boxes.map((b) => b.raw).join(" ")).join(" ") : fullText || "";
  const t = strip(joined);
  const m = t.match(/(?:^|[^a-z])[il1|]?ngredient(?:e?s)?\s*[:;.]?\s*/);
  if (!m) return null;
  const start = m.index + m[0].length;
  const restN = t.slice(start, start + 1600);
  const e = restN.match(STOP);
  const len = e ? e.index : Math.min(restN.length, 700);
  // map back to the un-stripped raw text by proportional offset (accent stripping keeps length for ASCII-folded text)
  const rawRest = raw.replace(/\s+/g, " ").slice(start, start + len);
  const ing = (strip(rawRest).length === rawRest.length ? rawRest : restN.slice(0, len)).trim().replace(/^[\s:;.,-]+|[\s:;.,-]+$/g, "");
  return ing.length >= 8 ? ing : null;
}

export function ingredientsLookReal(txt) {
  if (!txt || txt.length < 12) return false;
  const words = strip(txt).match(/[a-z]{3,}/g) || [];
  if (words.length < 3) return false;
  const letters = (txt.match(/[a-zA-ZáéíóúñÁÉÍÓÚÑ]/g) || []).length;
  return letters / txt.length > 0.6;
}

function labelExtras(text) {
  const t = strip(text).replace(/\s+/g, " ");
  const out = {};
  let m = t.match(/contiene\s*:?\s*([a-z ,y]{3,80}?)\./);
  if (m) out.allergens_contains = m[1].split(/,| y /).map((s) => s.trim()).filter(Boolean);
  m = t.match(/(puede contener( trazas de)?|elaborado en una planta (?:que|donde)[^.]{0,40}(?:procesa|usa|maneja)|se procesa en una planta que usa)\s*([^.]{3,160})\./);
  if (m) out.allergens_traces = m[3].split(/,| y /).map((s) => s.trim()).filter(Boolean).slice(0, 12);
  m = t.match(/\b((?:rsa|nsa|rsaa|nsaa|psa|rsia|nsoc|nsoh|nsob|sd|invima)\s*[-]?\s*[a-z]?\d{2,8}(?:[-\s]\d{2,8})?(?:[-\s](?:\d{4}|\d{2}[a-z]{2}|[a-z]{2}))?(?:-r\d)?)\b/);
  if (m) out.registro = m[1].toUpperCase().replace(/\s+/g, "");
  const seals = [...t.matchAll(/exceso en\s+(sodio|azucares|grasas saturadas|grasas trans)/g)].map((x) => "exceso en " + x[1]);
  if (/contiene edulcorante/.test(t)) seals.push("contiene edulcorante");
  if (seals.length) out.seals = [...new Set(seals)];
  m = t.match(/(cont(?:enido)?\.?\s*neto|peso neto|net wt)\s*:?\s*(\d+[.,]?\d*)\s*(kg|g|ml|l|oz)\b/);
  if (m) out.net_quantity = `${m[2].replace(",", ".")} ${m[3]}`;
  m = t.match(/(?:porciones por envase|numero de porciones|servings? per container)\s*:?\s*(?:aprox\.?\s*)?(\d+[.,]?\d*)/);
  if (m) out.servings_per_pack = toNum(m[1]);
  const claims = [...t.matchAll(/(sin gluten|gluten free|sin lactosa|libre de lactosa|deslactosad\w*|sin azucar(?: anadida)?|sin conservantes|sin colorantes?(?: artificiales)?|sin edulcorantes?|kosher|halal|organico|vegano|vegan|apto para diabeticos)/g)].map((x) => x[1]);
  if (claims.length) out.claims = [...new Set(claims)];
  return out;
}

const INCI = /\b(aqua|water|parfum|fragrance|glycerin|sodium laureth|sodium lauryl|cetyl|stearyl|dimethicone|phenoxyethanol|tocopherol|panthenol|carbomer|propylene glycol|cocamidopropyl|citric acid|disodium edta|benzyl|limonene|linalool)\b/g;
const CLEAN = /\b(tensoactivo|surfactante|hipoclorito|blanqueador|desinfectante|detergente|suavizante|limpiador|enzimas|fosfonatos|cloro)\b/;
export function domainHint(ingredients, hasNutrition, name = "") {
  const t = strip(ingredients || "") + " " + strip(name);
  if (hasNutrition) return "food";
  const inci = (t.match(INCI) || []).length;
  if (inci >= 3) return "care";
  if (CLEAN.test(t)) return "clean";
  return ingredients ? "food" : null;
}

/** photos: [{lines?, text?}] -> merged parse result. */
export function parseLabel(photos, { productName = "" } = {}) {
  const issues = [];
  let best = null, ing = null, extras = {}, fullText = [];
  const per = [];
  for (const ph of photos || []) {
    const rows = toRows(ph.lines);
    const text = ph.text || rows.map(rowText).join("\n");
    fullText.push(text);
    const { g: sg, size } = servingOf(text);
    let { p100, ps, order } = rows.length ? readRows(rows, sg) : { p100: {}, ps: {}, order: null };
    let viaText = !rows.length;
    const nCols = (o) => Object.keys(o).length;
    if (nCols(p100) + nCols(ps) < 4) {                        // row reader found little: try plain text
      const t = readText(text, sg);
      if (nCols(t.p100) + nCols(t.ps) > nCols(p100) + nCols(ps)) { p100 = t.p100; ps = t.ps; viaText = true; }
    }
    const score = nCols(p100) + nCols(ps);
    per.push({ rows, text, sg, size, p100, ps, score, viaText });
    if (!best || score > best.score) best = per[per.length - 1];
    const i = ingredientsOf(rows, text);
    if (i && ingredientsLookReal(i) && (!ing || i.length > ing.length)) ing = i;
    extras = { ...labelExtras(text), ...extras };
  }
  const all = fullText.join("\n");
  const ex = labelExtras(all);
  extras = { ...ex, ...extras };
  const sv = servingOf(all);
  let nutrition = null;
  if (best && best.score >= 3) {
    let { p100, ps } = best;
    let g = best.sg ?? sv.g, derived = false, basis = null;
    const hasP100 = Object.keys(p100).length >= 3, hasPs = Object.keys(ps).length >= 3;
    if (hasP100 && hasPs && g) {
      const ag = agreeServing(p100, ps, g);
      if (!ag.ok) { issues.push("serving_column_disagrees"); ps = {}; } else if (ag.inferred) { issues.push("serving_g_inferred"); g = ag.g; }
    }
    if (!hasP100 && hasPs && g) { p100 = scaleTo100(ps, g); derived = true; issues.push("per_100_derived_from_serving"); }
    if (!hasP100 && hasPs && !g) issues.push("no_serving_size");
    const san = sanity(p100, { strictText: !!best.viaText });
    if (san.ok && Object.keys(p100).length >= 3) {
      basis = /\bml\b/.test(strip(best.size || sv.size || "")) ? "ml" : "g";
      nutrition = { per_100: p100, per_serving: Object.keys(ps).length >= 3 ? ps : null, serving_g: g ?? null, serving_size: best.size || sv.size || null, basis, derived_from_serving: derived };
      issues.push(...san.issues);
    } else {
      issues.push(...san.issues.map((x) => "rejected:" + x));
      if (!Object.keys(p100).length) issues.push("no_per_100");
    }
  } else issues.push("no_nutrition_table");
  if (!ing) issues.push("no_ingredients");
  const domain = domainHint(ing, !!nutrition, productName);
  return { version: PARSER_VERSION, nutrition, ingredients: ing, extras, issues, domain_hint: domain, serving: sv, n_photos: (photos || []).length };
}
