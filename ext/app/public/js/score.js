// Lógica pura de presentación: bandas, niveles, sellos, precios, banderas personales. Se prueba en Node.
export const BANDS = [
  { id: 'excelente', min: 75 },
  { id: 'bueno', min: 50 },
  { id: 'regular', min: 25 },
  { id: 'malo', min: 0 },
];
export function bandOf(score) {
  if (score == null || Number.isNaN(+score)) return 'nodata';
  const s = Math.max(0, Math.min(100, Math.round(+score)));
  return BANDS.find((b) => s >= b.min).id;
}
export const BAND_ICON = { excelente: 'i-check', bueno: 'i-dot', regular: 'i-tri', malo: 'i-oct', noapto: 'i-oct', nodata: 'i-help', apto: 'i-check' };

/* ---- niveles de nutrientes por 100 g / 100 mL: 1 Bajo, 2 Moderado, 3 Alto, 4 Muy alto ---- */
const TH = {
  sugars_g: [5, 12.5, 22.5], saturated_fat_g: [1.5, 5, 10], fat_g: [3, 10, 20], sodium_mg: [120, 300, 600], trans_fat_g: [0.1, 0.5, 2],
};
export function level(key, v, liquid = false) {
  const th = TH[key];
  if (!th || v == null || Number.isNaN(+v)) return null;
  const k = liquid ? (key === 'sodium_mg' ? 0.4 : 0.5) : 1;
  const x = +v;
  if (x < th[0] * k) return 1;
  if (x < th[1] * k) return 2;
  if (x < th[2] * k) return 3;
  return 4;
}
export function benefitLevel(key, v) {
  if (v == null) return null;
  const th = key === 'fiber_g' ? [3, 6] : key === 'protein_g' ? [10, 20] : null;
  if (!th) return null;
  return v >= th[1] ? 3 : v >= th[0] ? 2 : 1;
}
/** good/bad derivados de la tabla cuando el servidor no los envía. Devuelve {id,key,lvl,v,unit}. Máx. 3 de cada lado. */
export function deriveGoodBad(p100 = {}, liquid = false) {
  const bad = [], good = [];
  for (const k of ['sodium_mg', 'sugars_g', 'saturated_fat_g', 'trans_fat_g', 'fat_g']) {
    const v = p100[k];
    const l = level(k, v, liquid);
    if (l == null) continue;
    const unit = k === 'sodium_mg' ? 'mg' : 'g';
    if (k === 'trans_fat_g') { if (l >= 3) bad.push({ key: k, lvl: l, v, unit }); else if (v === 0) good.push({ key: k, lvl: 1, v, unit }); continue; }
    if (l >= 3) bad.push({ key: k, lvl: l, v, unit });
    else if (l === 1 && k !== 'fat_g') good.push({ key: k, lvl: 1, v, unit });
  }
  for (const k of ['fiber_g', 'protein_g']) {
    const b = benefitLevel(k, p100[k]);
    if (b >= 2) good.push({ key: k, lvl: b, v: p100[k], unit: 'g' });
  }
  bad.sort((a, b) => b.lvl - a.lvl);
  return { good: good.slice(0, 3), bad: bad.slice(0, 3) };
}

/* ---- sellos octagonales ---- */
const SEAL_MAP = [[/azuc|sugar|az[uú]car/i, 'azucares'], [/sod|sal\b|salt/i, 'sodio'], [/satur/i, 'grasas_sat'], [/trans/i, 'grasas_trans'], [/edulc|sweet/i, 'edulcorantes']];
export function sealCodes(list) {
  const out = [];
  for (const x of Array.isArray(list) ? list : []) {
    const s = typeof x === 'string' ? x : x && (x.code || x.id || x.name) || '';
    const hit = SEAL_MAP.find(([re]) => re.test(s));
    if (hit && !out.includes(hit[1])) out.push(hit[1]);
  }
  return out;
}
const SWEET = /sucralosa|aspartamo|acesulfamo|sacarina|ciclamato|estevia|stevia|glic[oó]sidos de esteviol|neotamo|advantamo|e9(5[0-9]|6[0-9])\b/i;
/** Solo cuando el servidor no entrega sellos calculados. Umbrales Res. 810/2492 (azúcares libres solo si se añadieron). */
export function computeSeals(p100 = {}, ingredients = '', liquid = false) {
  const kcal = p100.energy_kcal, out = [];
  if (kcal > 0) {
    if (p100.added_sugars_g != null && (p100.added_sugars_g * 4) / kcal >= (liquid ? 0.05 : 0.10)) out.push('azucares');
    if (p100.saturated_fat_g != null && (p100.saturated_fat_g * 9) / kcal >= 0.10) out.push('grasas_sat');
    if (p100.trans_fat_g != null && (p100.trans_fat_g * 9) / kcal >= 0.01) out.push('grasas_trans');
  }
  if (p100.sodium_mg != null && (p100.sodium_mg >= (liquid ? 40 : 300) || (kcal > 0 && p100.sodium_mg / kcal >= 1))) out.push('sodio');
  if (SWEET.test(ingredients || '')) out.push('edulcorantes');
  return out;
}

/* ---- precios ---- */
// same ids as closed_sources in src/price_rules.json; drogueriascolsubsidio.com ('colsubsidio') is open
export const CLOSED_STORES = ['colsubsidio_mercado', 'spid', 'merqueo'];
export const STORE_NAMES = { d1: 'D1', ara: 'Ara', olimpica: 'Olímpica', exito: 'Éxito', jumbo: 'Jumbo', carulla: 'Carulla', alkosto: 'Alkosto', ktronix: 'Ktronix', makro: 'Makro', pricesmart: 'PriceSmart', farmatodo: 'Farmatodo', cruzverde: 'Cruz Verde', locatel: 'Locatel', la14: 'La 14', surtimax: 'Surtimax', metro: 'Metro', colsubsidio: 'Colsubsidio', spid: 'Spid', merqueo: 'Merqueo', rappi: 'Rappi', isimo: 'Ísimo' };
export function storeKey(source) { return String(source || '').toLowerCase().replace(/[^a-z0-9]/g, ''); }
export function storeName(source) {
  const k = storeKey(source).replace(/(com|co)$/, '');
  return STORE_NAMES[k] || STORE_NAMES[storeKey(source)] || String(source || '').replace(/\.(com|co)(\.co)?$/i, '').replace(/^./, (c) => c.toUpperCase());
}
export function isClosedStore(source) { const k = storeKey(source); return CLOSED_STORES.some((c) => k === storeKey(c)); }
export function daysSince(iso, now = Date.now()) {
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return null;
  return Math.max(0, Math.floor((now - t) / 86400000));
}
/** "350 g", "1 L", "6 x 330 ml", "1,5 L" -> {amount (g o mL), kind:'kg'|'L'} */
export function parseQty(s) {
  if (!s) return null;
  const m = String(s).toLowerCase().replace(',', '.').match(/(?:(\d+)\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kg|g|gr|grs|ml|cc|l|lt|lts|litro|litros)\b/);
  if (!m) return null;
  const n = m[1] ? +m[1] : 1, a = +m[2], u = m[3];
  if (u === 'kg') return { amount: n * a * 1000, kind: 'kg' };
  if (['g', 'gr', 'grs'].includes(u)) return { amount: n * a, kind: 'kg' };
  if (['l', 'lt', 'lts', 'litro', 'litros'].includes(u)) return { amount: n * a * 1000, kind: 'L' };
  return { amount: n * a, kind: 'L' };
}
export function unitPrice(price, qty) {
  if (!qty || !qty.amount || !price) return null;
  return { value: Math.round((price / qty.amount) * 1000), per: qty.kind };
}
/** Resume listados: frescos (<=14 d) para mín/máx/promedio; reclamo "más barato" solo con <=7 d. */
export function summarizePrices(rows = [], now = Date.now()) {
  const items = rows
    .filter((r) => r && r.price_cop > 0)
    .map((r) => ({ ...r, store: storeName(r.source), closed: isClosedStore(r.source), days: daysSince(r.crawled_at, now) }))
    .map((r) => ({ ...r, state: r.closed ? 'closed' : r.days == null ? 'stale' : r.days <= 7 ? 'fresh' : r.days <= 14 ? 'aging' : 'stale' }));
  const usable = items.filter((r) => !r.loyalty && (r.state === 'fresh' || r.state === 'aging')).sort((a, b) => a.price_cop - b.price_cop);
  const loyalty = items.filter((r) => r.loyalty && r.state !== 'closed' && r.state !== 'stale');
  const sorted = [...items].sort((a, b) => (a.state === 'closed') - (b.state === 'closed') || (a.state === 'stale') - (b.state === 'stale') || a.price_cop - b.price_cop);
  if (!usable.length) return { items: sorted, usable, loyalty, n: 0 };
  const prices = usable.map((r) => r.price_cop);
  const avg = Math.round(prices.reduce((a, b) => a + b, 0) / prices.length);
  return { items: sorted, usable, loyalty, n: usable.length, min: prices[0], max: prices[prices.length - 1], avg, cheapest: usable[0], claimOk: usable[0].state === 'fresh' };
}

/* ---- banderas personales ---- */
export const LAYER_PREFIX = { allergies: 'al_', intolerances: 'in_', diets: 'd_', conditions: 'c_' };
const HARD_DIETS = new Set(['d_vegan', 'd_vegetarian', 'd_halal', 'd_kosher', 'd_gluten_free', 'd_dairy_free', 'd_lacto_vegetarian', 'd_ovo_vegetarian', 'd_pescatarian']);
/**
 * flags: {key:[status,[reasons]]} del servidor. profile: {allergies:{key:severity}, intolerances:[], diets:[], conditions:[]}.
 * consent: true si hay consentimiento de salud. Devuelve { rows, unknown:[keys], fits, hardFail }.
 */
export function matchProfile(flags, profile, consent, ingredients = '') {
  const rows = [], unknown = [];
  let hardFail = false, selected = 0, okCount = 0;
  const get = (k) => { const f = flags && flags[k]; return f ? { s: f[0], r: f[1] || [] } : { s: 'unknown', r: [] }; };
  for (const [key, sev] of Object.entries((profile && profile.allergies) || {})) {
    selected++;
    const k = 'al_' + key, { s, r } = get(k), severe = sev !== 'intolerance' && sev !== 'preference';
    if (s === 'contains') { rows.push({ lvl: 'danger', kind: 'allergy', key: k, reasons: r, status: s }); hardFail = true; }
    else if (s === 'traces') { rows.push({ lvl: severe ? 'danger' : 'warn', kind: 'allergy', key: k, reasons: r, status: s }); if (severe) hardFail = true; }
    else if (s === 'unknown') unknown.push(k);
    else okCount++;
  }
  for (const key of (profile && profile.intolerances) || []) {
    selected++;
    const k = 'in_' + key, { s, r } = get(k);
    if (s === 'contains' || s === 'traces') rows.push({ lvl: 'warn', kind: 'intolerance', key: k, reasons: r, status: s });
    else if (s === 'unknown') unknown.push(k); else okCount++;
  }
  for (const key of (profile && profile.diets) || []) {
    selected++;
    const k = 'd_' + key, { s, r } = get(k);
    if (s === 'no') { rows.push({ lvl: 'check', kind: 'diet', key: k, reasons: r, status: s }); if (HARD_DIETS.has(k)) hardFail = true; }
    else if (s === 'caution') rows.push({ lvl: 'check', kind: 'diet', key: k, reasons: r, status: s });
    else if (s === 'unknown') unknown.push(k); else okCount++;
  }
  if (consent) for (const key of (profile && profile.conditions) || []) {
    selected++;
    const k = 'c_' + key, { s, r } = get(k);
    if (s === 'avoid') { rows.push({ lvl: key === 'celiac' ? 'danger' : 'danger', kind: 'condition', key: k, reasons: r, status: s }); if (key === 'celiac' || key === 'pku') hardFail = true; }
    else if (s === 'caution') rows.push({ lvl: 'warn', kind: 'condition', key: k, reasons: r, status: s });
    else if (s === 'unknown') unknown.push(k); else okCount++;
  }
  const ing = String(ingredients || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  for (const c of (profile && profile.custom) || []) { selected++; const k = c.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim(); if (k.length >= 3 && ing.includes(k)) rows.push({ lvl: 'warn', kind: 'custom', key: 'custom:' + c, reasons: [c], status: 'contains' }); }
  const order = { danger: 0, warn: 1, check: 2 };
  rows.sort((a, b) => order[a.lvl] - order[b.lvl]);
  return { rows, unknown, selected, hardFail, fits: selected > 0 && !rows.length && !unknown.length };
}

export const DAILY = { energy_kcal: 2000, fat_g: 70, saturated_fat_g: 20, carbohydrates_g: 275, sugars_g: 50, fiber_g: 25, protein_g: 50, sodium_mg: 2300 };
export function sodiumLimit(profile, consent) {
  const c = consent ? (profile && profile.conditions) || [] : [];
  if (c.includes('hypertension')) return 1500;
  if (c.includes('kidney_disease')) return 2000;
  return 2300;
}

/** Capa personal del servidor ({rows:[{key,layer,status,level,reasons,hard}], hard_fail}) -> misma forma que matchProfile. */
export function fromServerPersonal(per) {
  const LV = { danger: 'danger', warning: 'warn', notice: 'warn', check: 'check' };
  const rows = [], unknown = []; let selected = 0;
  for (const r of (per && per.rows) || []) {
    selected++;
    if (r.level === 'unknown') { unknown.push(r.key); continue; }
    if (r.level === 'ok' || r.status === 'not_detected') continue; // "no lo encontramos" no es un choque
    rows.push({ lvl: LV[r.level] || 'check', kind: r.layer, key: r.key, status: r.status, reasons: r.reasons || [], headline: r.headline });
  }
  const order = { danger: 0, warn: 1, check: 2 };
  rows.sort((a, b) => order[a.lvl] - order[b.lvl]);
  return { rows, unknown, selected, hardFail: !!(per && per.hard_fail), fits: selected > 0 && !rows.length && !unknown.length, server: true };
}

/* ---- tipo de producto, estado del puntaje y confianza (pantalla de resultado) ---- */
const KIND_BY_DOMAIN = { personal_care: 'care', cleaning: 'clean', supplement: 'supp', medicine: 'supp', pet: 'pet', tobacco: 'none' };
/** food | care | clean | supp | pet | none. Manda el modelo del motor; el dominio es solo respaldo (datos en caché). */
/** Unidad de volumen en la cantidad; casi ningún producto la trae, así que entonces se mira el tamaño en el nombre. */
export function isLiquid(quantity, name) {
  const q = String(quantity || ''), n = String(name || '');
  if (q) return /\b(ml|l|lt|litros?)\b/i.test(q) && !/\b(kg|g|gr)\b/i.test(q);
  return /\d\s?(ml|l|lt|litros?|cc)\b/i.test(n) && !/\d\s?(kg|g|gr|grs|gramos)\b/i.test(n);
}
export function kindOf(model, domain) { return model || KIND_BY_DOMAIN[domain] || 'food'; }
/** scored | unrated | info | not_applicable */
export function scoreState(vm) {
  if (vm.score) return 'scored';
  if (vm.why && vm.why.status && vm.why.status !== 'scored') return vm.why.status;
  return vm.kind === 'none' ? 'not_applicable' : 'unrated';
}
/** El aviso "tope OMS" solo si ese tope de verdad frenó el puntaje. */
export function whoCapApplied(score) { return !!(score && (score.caps || []).includes('who_gate<=74') && score.value >= 69); }
/** Insignia de confianza: {level: alta|media|baja|sin, key: clave i18n, missing: [..], contribute: bool} */
export function confidenceOf(vm) {
  const state = scoreState(vm), dq = vm.dataQuality || {};
  const askable = state === 'scored' || state === 'unrated';
  const c = vm.score && vm.score.confidence;
  const full = vm.hasIngredients && (vm.hasNutrition || vm.kind !== 'food');
  const level = state !== 'scored' ? 'sin' : c == null ? (full ? 'alta' : 'media') : c >= 0.8 ? 'alta' : c >= 0.5 ? 'media' : 'baja';
  const missing = [];
  if (!vm.hasIngredients) missing.push('ingredients');
  if (vm.kind === 'food' && !vm.hasNutrition) missing.push('nutrition');
  if (state === 'unrated' && !missing.length) missing.push(vm.kind === 'food' ? 'nutrition_values' : 'ingredients_clear');
  return { level, key: 'badge.' + level, missing: askable ? missing : [], contribute: askable && (missing.length > 0 || dq.can_contribute === true) };
}
