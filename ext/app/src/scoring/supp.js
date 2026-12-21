// JS port of scoring/score_supp.py (score_supp-v1-2026-12-20): supplement label-safety score + medicine information card.
// Tables/regexes come from supp_data.json (tools/export_scoring_data.py).
import RAW from "./supp_data.json" with { type: "json" };
import { pyRound, fmtG, htmlUnescape, pyStrip, revive } from "./pyutil.js";

const D = revive(RAW);
export const VERSION = D.VERSION;
const BANDS = D.BANDS, DISCLAIMER = D.DISCLAIMER, AGES = D.AGES, NUT = D.NUT, MINERALS = new Set(D.MINERALS), STOP = new Set(D._STOP), PLAIN = new Set(D.PLAIN_ELEMENT_ALIASES);
const g = (r) => new RegExp(r.source, r.flags.includes("g") ? r.flags : r.flags + "g");
const fmt0 = (x) => String(pyRound(x, 0));
const rxFromTermsRx = (rx) => rx;

export function norm(s) {
  s = String(s ?? "").replace(/\u00b5/g, "u").replace(/\u03bc/g, "u");
  return s.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/\s+/g, " ");
}
const bandOf = (s) => { for (const [lo, b] of BANDS) if (s >= lo) return b; return "Malo"; };

// alias regexes (one per alias, longest first; stable like Python's sorted)
import { rxFromTerms } from "./pyutil.js";
const ALIAS_ITEMS = Object.entries(D.ALIASES).flatMap(([k, al]) => al.map((a) => [a, k])).sort((a, b) => b[0].length - a[0].length);
const ALIAS_RX = ALIAS_ITEMS.map(([a, k]) => [a, k, rxFromTerms([a])]);
const NUM = D._NUM;

const numOf = (s) => {
  s = s.trim();
  if (/^\d{1,3}([.,]\d{3})+$/.test(s) && !s.startsWith("0")) return parseFloat(s.replace(/[.,]/g, ""));
  const f = Number(s.replace(",", "."));
  if (Number.isNaN(f) || s === "") throw new Error("ValueError");
  return f;
};

function splitTop(s, seps = ";,") {
  const out = []; let depth = 0, cur = [];
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if ("([{".includes(ch)) depth++; else if (")]}".includes(ch)) depth = Math.max(0, depth - 1);
    if (depth === 0 && seps.includes(ch)) {
      if (ch === "," && i > 0 && i + 1 < s.length && /\p{Nd}/u.test(s[i - 1]) && /\p{Nd}/u.test(s[i + 1])) { cur.push(ch); continue; }
      out.push(cur.join("")); cur = [];
    } else cur.push(ch);
  }
  out.push(cur.join(""));
  return out.map((x) => x.trim()).filter(Boolean);
}
function headInner(tok) {
  const head = [], inner = []; let depth = 0, buf = [];
  for (const ch of tok) {
    if ("([{".includes(ch)) { if (depth === 0) buf = []; else buf.push(ch); depth++; }
    else if (")]}".includes(ch)) { depth = Math.max(0, depth - 1); if (depth === 0) { inner.push(buf.join("")); buf = []; } else buf.push(ch); }
    else if (depth === 0) head.push(ch); else buf.push(ch);
  }
  if (depth > 0 && buf.length) inner.push(buf.join(""));
  return [head.join("").trim(), inner];
}
function matchNutrient(text) { const t = norm(text); for (const [a, k, r] of ALIAS_RX) if (r.test(t)) return [k, a]; return [null, null]; }
function classify(name) {
  const t = norm(name);
  if (new RegExp("^(?:" + D.MACRO_RX.source + ")$").test(pyStrip(t, " :")) || /^(calorias|calories|total fat|total carbohydrates|saturated fat|trans fat|dietary fiber|cholesterol|sodium|sugar|protein)/.test(t)) return "macro";
  if (D.PROBIOTIC_RX.test(t)) return "probiotic";
  if (D.AMINO.test(t)) return "amino_acid";
  if (D.BOTANICALS.test(t)) return "botanical";
  return "other";
}
function amount(text) {
  const m = D.AMT_RX.exec(text);
  if (!m) return null;
  if (/^\s*\/\s*\d*\s*(ml|l\b|100)/i.test(text.slice(m.index + m[0].length))) return null;
  let v; try { v = numOf(m[1]); } catch { return null; }
  return [v, m[2].toLowerCase().replace("units", "unit"), (m[3] || "").toLowerCase()];
}
const UMAP = { ug: "mcg", gramos: "g", gramo: "g", grams: "g", gram: "g", gr: "g", iu: "ui", "u.i.": "ui" };
function canon(key, v, u, qual, formText) {
  const f = norm(formText);
  u = UMAP[u] ?? u;
  if (u === "g") { v *= 1000; u = "mg"; }
  const nut = key ? NUT[key] : null;
  if (key === "beta_carotene") { if (u === "ui") return [v * 0.15, "mcg RAE"]; return [u === "mg" ? v * 1000 : v, "mcg"]; }
  if (key === "vit_a") {
    if (u === "ui") return [v * (/caroten/.test(f) ? 0.15 : 0.3), "mcg RAE"];
    if (u === "mcg" || u === "mg") return [u === "mg" ? v * 1000 : v, "mcg RAE"];
  }
  if (key === "vit_d") { if (u === "ui") return [v / 40.0, "mcg"]; if (u === "mcg") return [v, "mcg"]; if (u === "mg") return [v * 1000, "mcg"]; }
  if (key === "vit_e") {
    if (u === "ui") return [v * (/\bdl\b|sintetic|synthetic/.test(f) ? 0.45 : 0.67), "mg"];
    if (u === "mg" || u === "mcg") return [u === "mcg" ? v / 1000 : v, "mg"];
  }
  if (key === "folate") { if (u === "mcg") return [qual === "dfe" ? v / 1.7 : v, "mcg folic acid"]; if (u === "mg") return [v * 1000, "mcg folic acid"]; }
  if (nut) {
    const cu = nut.unit;
    if (cu === "mg" && (u === "mg" || u === "mcg")) return [u === "mcg" ? v / 1000.0 : v, "mg"];
    if (cu === "mcg" && (u === "mcg" || u === "mg")) return [u === "mg" ? v * 1000.0 : v, "mcg"];
  }
  return null;
}

export function parseFacts(text, name = "") {
  if (!text) return [[], ""];
  let t = String(text).replace(/<\/(p|div|li|tr|td|th|h[1-6]|ul|ol)>|<br\s*\/?>/gi, ";");
  t = htmlUnescape(t.replace(/<[^>]{1,400}>/g, " "));
  t = t.replace(/(?<=[0-9a-zA-Z])\s*\/\s*(?=[A-Za-z]{4})/g, "; ");
  t = t.replace(/\{\s*unit\(s\)\s*\}/gi, " units");
  t = t.replace(/(?<=[A-Za-z])\(s\)/g, "s");
  let other = "";
  const m = D.OTHER_SPLIT.exec(t);
  if (m) { other = t.slice(m.index + m[0].length); t = t.slice(0, m.index); }
  t = t.replace(D.FACT_PREFIX, "");
  const rows = [];
  const handle = (tok, parent = null, depth = 0) => {
    let [head, inner] = headInner(tok);
    const innerTxt = inner.join(" ");
    head = pyStrip(head, " :-.*\u2020\u2021\u2022");
    if (!head && inner.length) { for (const sub of splitTop(innerTxt, ";,")) handle(sub, parent, depth + 1); return; }
    const np = D.NP_RX.test(head);
    let am = np ? null : amount(head);
    if (am === null && !np && inner.length && depth < 3) am = inner.length === 1 && !splitTop(inner[0], ";,").slice(1).length ? amount(inner[0]) : null;
    let [key, alias] = matchNutrient(head);
    const formN = norm(innerTxt);
    if (key === "vit_a" && (formN + " " + norm(head)).includes("caroten")) key = "beta_carotene";
    if (key === "niacin" && /amid/.test(formN + " " + norm(head))) key = "niacinamide";
    const cls = (key && key in NUT && NUT[key].unit && key !== "caffeine" && key !== "melatonin" && ["vit", "b", "folate", "niac", "biotin", "choline", "beta"].some((p) => key.startsWith(p))) ? "vitamin"
      : (["calcium", "iron", "zinc", "magnesium", "copper", "selenium", "iodine", "manganese", "chromium", "molybdenum", "boron", "phosphorus", "potassium"].includes(key) ? "mineral" : classify(head));
    const clsFinal = key === "caffeine" || key === "melatonin" ? "other" : cls;
    const isBlend = D.BLEND_RX.test(norm(head)) && !key;
    const childAmounts = inner.length > 0 && inner.some((x) => D.AMT_RX.test(x) || D.NP_RX.test(x));
    const row = { name: head.slice(0, 80), key, cls: isBlend ? "blend" : clsFinal, amount: null, unit: null, amount_raw: null, unit_raw: null, np, form: inner.length && !childAmounts ? innerTxt.slice(0, 100) : "",
      parent, blend: isBlend, basis: "label" };
    if (am) {
      const [v, u, q] = am;
      row.amount_raw = v; row.unit_raw = u + (q ? " " + q.toUpperCase() : "");
      if (row.cls === "probiotic" || (["ufc", "cfu", "billon", "billones", "billion", "millones", "unit"].includes(u) && (v >= 1e6 || ["ufc", "cfu", "billon", "billones", "billion"].includes(u)))) {
        const mult = { billones: 1e9, billion: 1e9, millones: 1e6 }[u] ?? 1.0;
        row.amount = v * mult; row.unit = "CFU"; row.cls = "probiotic";
      } else if (key) {
        const salt = alias ? D.SALT_FRAC[alias] : null;
        const plain = alias ? PLAIN.has(alias) : true;
        if (!plain && !salt && MINERALS.has(key)) row.basis = "compound_unknown_fraction";
        else if (plain && MINERALS.has(key) && !salt) {
          const wordsOf = (s) => new Set(s.match(/[a-z]+/g) || []);
          const extra = [...wordsOf(norm(head))].filter((w) => !wordsOf(alias || "").has(w) && !STOP.has(w));
          if (extra.length) row.basis = "compound_unknown_fraction";
        }
        const c = canon(key, v, u, q, row.form + " " + head + " " + innerTxt);
        if (c && row.basis === "compound_unknown_fraction") { row.amount = null; row.unit = null; }
        else if (c) {
          let [val, unit] = c;
          if (salt && salt[0] === key) { val = val * salt[1]; row.basis = "estimated_from_salt"; }
          row.amount = pyRound(val, 4); row.unit = unit;
        }
      } else if (["mg", "mcg", "g", "ug", "ml"].includes(u)) {
        const u2 = { ug: "mcg", gramos: "g", gramo: "g", gr: "g", grams: "g", gram: "g" }[u] ?? u;
        if (u2 === "g") { row.amount = v * 1000; row.unit = "mg"; } else { row.amount = v; row.unit = u2; }
      }
    }
    rows.push(row);
    if (childAmounts && (isBlend || np || am === null || key === null)) { for (const x of inner) for (const sub of splitTop(x, ";,")) handle(sub, head.slice(0, 60), depth + 1); }
    else if (childAmounts && row.amount !== null) { for (const x of inner) for (const sub of splitTop(x, ";,")) handle(sub, head.slice(0, 60), depth + 1); }
  };
  for (const tok of splitTop(t, ";,\n|")) for (const part of tok.split(/\s\+\s/)) if (part.trim()) handle(part.trim());
  const clean = rows.filter((r) => r.name && (r.key || r.amount !== null || r.np || ["probiotic", "blend", "amino_acid", "botanical", "macro"].includes(r.cls) || r.name.length > 3));
  return [clean, other];
}

function registrationOf(p, text) {
  let reg = p.registro || p.invima_registro || p.registro_sanitario, src = "campo";
  if (!reg) {
    const m = D.REG_FORMAT_RX.exec(text);
    if (m) { reg = m[1].toUpperCase(); src = "texto"; }
    else { const m2 = D.REG_RX.exec(text); if (m2 && /\d{4,}/.test(m2[1])) { reg = m2[1].toUpperCase().trim(); src = "texto"; } }
  }
  const claimed = D.INVIMA_WORD.test(text);
  const url = "https://consultaregistro.invima.gov.co/Consultas/consultas/consreg_encabcum.jsp";
  if (reg) return { status: "visible", number: String(reg).slice(0, 40), source: src, check_url: url, note: "Numero declarado en el listado; verificar en INVIMA (Decreto 3249/2006 art. 9)." };
  if (claimed) return { status: "mencionado", number: null, source: "texto", check_url: url, note: "El listado dice 'registro INVIMA' sin numero verificable." };
  return { status: "no_visible", number: null, source: null, check_url: url, note: "Sin registro sanitario visible en los datos; no prueba que no exista. Verifique en INVIMA." };
}

export function looksLikeSupplement(p) {
  const n = norm((p.name || "") + " " + (p.category || ""));
  if (D.PET_RX.test(n) || D.NONMED_ITEM.test(n) || D.INFANT_SPECIAL.test(n)) return false;
  const nm = norm(p.name);
  if (D.ALERT_BLOCKLIST.some(([r]) => r.test(nm))) return true;
  if (D.COSMETIC_RX.test(n) && !D.ORAL_FORM_RX.test(n)) return false;
  if ((D.VITAMIN_NAME_RX.test(n) || D.VITAMIN_STEM.test(n)) && !D.TOPICAL_RX.test(n)) return true;
  if ((D.WEIGHT_RX.test(n) || D.SEXUAL_RX.test(n) || D.MUSCLE_RX.test(n)) && D.ORAL_FORM_RX.test(n) && !D.TOPICAL_RX.test(n)) return true;
  return false;
}
export function guessDomain(p) {
  const d = String(p.domain || "").toLowerCase();
  if (d === "supplement" || d === "medicine") return d;
  const t = norm((p.name || "") + " " + (p.category || ""));
  return D.VITAMIN_NAME_RX.test(t) || D.VITAMIN_STEM.test(t) ? "supplement" : "medicine";
}
const ageKey = (profile) => (profile || {}).age_group || "19-50";
const empty = (kind, band, reasons, extra = {}) => ({ score: null, band, kind, facts: [], dose_checks: [], alerts: [], third_party_seals: [], registration: null, personal_flags: {}, reasons, confidence: 0.0, version: VERSION, disclaimer: DISCLAIMER, ...extra });

export function scoreSupp(product, profile = null) {
  const p = product || {};
  let domain = guessDomain(p);
  const name = norm(p.name), cat = norm(p.category);
  const ingRaw = p.ingredients || p.ingredients_text || "";
  const hay = `${name} ${cat}`;
  const fullText = norm([p.name || "", p.category || "", ingRaw, p.description || "", (p.claims || []).map(String).join(" "), (p.seals || []).map(String).join(" ")].join(" "));
  if (domain === "medicine" && !D.PET_RX.test(hay)) {
    const kb = D.MED_KB.filter(([r]) => r.test(name));
    if (kb.length && !(D.VITAMIN_NAME_RX.test(name) || D.VITAMIN_STEM.test(name))) return medicineCard(p, name, fullText, ingRaw);
  }
  const topical = domain === "supplement" && D.TOPICAL_RX.test(hay) && !/\boral\b|capsula|tableta|energetic|softgel|geles blandos|gel blando/.test(hay);
  if ((D.COSMETIC_RX.test(hay) && !/suplemento|capsulas|tabletas|\boral\b/.test(hay)) || topical) return empty("fuera_de_alcance", "Sin datos", ["Sin puntaje: parece un producto cosmetico, no un suplemento (el dominio fue mal asignado)."], { out_of_scope: "cosmetic" });
  if (D.INFANT_SPECIAL.test(hay)) return empty("fuera_de_alcance", "Sin datos", ["Sin puntaje: formula / alimento nutricional especial; su composicion esta regulada y no se ordena como suplemento."], { out_of_scope: "special_nutrition" });
  const isSuppText = D.VITAMIN_NAME_RX.test(hay) || D.VITAMIN_STEM.test(hay) || norm(String(ingRaw)).slice(0, 40).includes("supplement facts");
  if (D.PET_RX.test(hay) || D.NONMED_ITEM.test(hay)) return empty("fuera_de_alcance", "Sin datos", ["Sin puntaje: producto veterinario o articulo no alimentario/no medicamento (el dominio fue mal asignado)."], { out_of_scope: "not_in_scope" });
  if (D.FOOD_NOT_SUPP.test(hay) && !isSuppText) return empty("fuera_de_alcance", "Sin datos", ["Sin puntaje: parece un alimento corriente, no un suplemento ni un medicamento."], { out_of_scope: "food" });
  if (domain === "medicine") {
    const med = medicineCard(p, name, fullText, ingRaw);
    if (med !== null) return med;
    domain = "supplement";
  }
  return scoreSupplement(p, profile, name, cat, ingRaw, fullText);
}

function nameRows(name) {
  const n = norm(name);
  const keys = new Set(ALIAS_RX.filter(([, , r]) => r.test(n)).map(([, k]) => k));
  if (keys.size !== 1) return [];
  const key = [...keys][0];
  const amRx = new RegExp("^(?:\\s+[a-z0-9]+){0,4}?\\s*" + NUM + "\\s*(mcg|ug|mg|ui|iu)\\b(?!\\s*/)");
  for (const [a, k, r] of ALIAS_RX) {
    if (k !== key) continue;
    for (const m of n.matchAll(g(r))) {
      const tail = n.slice(m.index + m[0].length, m.index + m[0].length + 42);
      const am = amRx.exec(tail);
      if (am) {
        const v = numOf(am[1]);
        const c = canon(key, v, am[2], "", n);
        if (c && key in NUT) return [{ name: String(name).slice(0, 80), key, cls: !MINERALS.has(key) ? "vitamin" : "mineral", amount: pyRound(c[0], 4), unit: c[1], amount_raw: v, unit_raw: am[2], np: false, form: "", parent: null, blend: false, basis: "name" }];
      }
    }
  }
  return [];
}

function medicineCard(p, name, fullText, ingRaw) {
  const vitName = D.VITAMIN_NAME_RX.test(name) || D.VITAMIN_STEM.test(name);
  if (D.NOT_MED_RX.test(name) && !vitName) return empty("fuera_de_alcance", "Sin datos", ["Sin puntaje: no es un medicamento."], { out_of_scope: "not_medicine" });
  const ing400 = norm(ingRaw).slice(0, 400);
  const hits = D.MED_KB.filter(([r]) => r.test(name) || r.test(ing400));
  const vitHits = ALIAS_RX.filter(([, , r]) => r.test(name));
  if (!hits.length && (vitName || vitHits.length)) return null;
  if (!hits.length) return empty("medicamento", "Informacion", ["Informacion limitada: no se identifico el principio activo en el nombre ni en el listado. " + DISCLAIMER],
    { medicine: { active_ingredients: [], rx: null, notes: "Principio activo no identificado; consulte el empaque o el INVIMA." }, registration: registrationOf(p, fullText) });
  const d0 = hits[0][1];
  const actives = hits.slice(0, 3).map(([, d]) => ({ name: d.name, max_adult_mg_day_otc_reference: d.max, pregnancy: d.preg, children: d.kids, contraindications: d.contra, note: d.note, rx_typical: d.rx }));
  const strengths = [];
  for (const m of (name + " " + norm(ingRaw).slice(0, 300)).matchAll(g(D.MED_STRENGTH))) { try { strengths.push([numOf(m[1]), m[2].toLowerCase()]); } catch { /* skip */ } }
  const str = strengths.length ? strengths[0] : null;
  let ref = null;
  if (str && (str[1] === "mg" || str[1] === "g") && d0.max) { const mg = str[0] * (str[1] === "g" ? 1000 : 1); if (mg > 0) ref = pyRound(d0.max / mg, 1); }
  const isRx = actives.some((a) => a.rx_typical) || D.RX_HINT.test(fullText);
  const pl = actives.map((a) => a.pregnancy);
  const flags = { pregnancy: [pl.includes("evitar") ? "avoid" : (pl.includes("consultar") ? "caution" : "ok"), actives.map((a) => a.name + ": " + a.pregnancy)],
    children: ["caution", actives.map((a) => a.children)], rx: [isRx ? "info" : "ok", [isRx ? "Suele requerir formula medica" : "Venta libre habitual"]] };
  if (hits.length > 1) flags.combination = ["info", ["producto combinado: " + actives.map((a) => a.name).join(", ")]];
  const reg = registrationOf(p, fullText);
  const reasons = ["Informacion del medicamento (no es puntaje): " + actives.map((a) => a.name).join("; ") + ".", DISCLAIMER];
  return { score: null, band: "Informacion", kind: "medicamento", facts: [], dose_checks: [], alerts: [], third_party_seals: [], registration: reg, personal_flags: flags, reasons, confidence: str ? 0.5 : 0.35,
    version: VERSION, disclaimer: DISCLAIMER,
    medicine: { active_ingredients: actives, strength_per_unit: str ? { value: str[0], unit: str[1] } : null, max_units_per_day_reference: ref, rx: isRx,
      sources: ["MedlinePlus (NLM, dominio publico) https://medlineplus.gov/druginformation.html", "Prospecto autorizado por INVIMA"], never_advice: true } };
}

function personal(dose, botanKeys, cafeMg, text) {
  const flags = {};
  const put = (k, st, reasons) => { flags[k] = [st, [...new Set(reasons)].sort().slice(0, 5)]; };
  const va = dose.vit_a, retinol = va || 0, vk = dose.vit_k || 0, vc = dose.vit_c || 0, ca = dose.calcium || 0, fe = dose.iron || 0, ve = dose.vit_e || 0, bio = dose.biotin || 0, iod = dose.iodine || 0;
  const liverText = /higado|liver|aceite de higado|cod liver/.test(text);
  let r = [], st = "ok";
  if (retinol && retinol > 3000) { st = "avoid"; r = [`vitamina A preformada ${fmt0(retinol)} mcg RAE/dia > 3000 (UL; riesgo teratogenico)`]; }
  else if ((retinol && retinol >= 1500) || liverText) { st = "caution"; r = ["vitamina A preformada alta o aceite de higado: evitar dosis altas en el embarazo"]; }
  if (cafeMg && cafeMg > 200) { st = "avoid"; r = r.concat([`cafeina ${fmt0(cafeMg)} mg/dia > 200 mg (limite en embarazo)`]); }
  const riskyPreg = botanKeys.filter((b) => ["st_johns_wort", "ginkgo", "kava", "black_cohosh", "dong_quai", "senna", "licorice", "ginseng", "yohimbe", "bitter_orange", "ashwagandha", "ephedra", "aloe"].includes(b));
  if (riskyPreg.length) { if (st === "ok") st = "caution"; r = r.concat(["hierbas sin datos de seguridad en embarazo: " + riskyPreg.join(", ")]); }
  if (iod && iod > 600) { if (st === "ok") st = "caution"; r.push("yodo > 600 mcg/dia (UL EFSA en embarazo)"); }
  put("pregnancy", (r.length || st !== "ok") ? st : "ok", r);
  put("lactation", (r.length && st !== "ok") ? "caution" : "ok", r.slice(0, 3));
  let rc = [], stc = "ok";
  if (cafeMg) { stc = "avoid"; rc = ["cafeina / estimulantes no recomendados en ninos"]; }
  if (["yohimbe", "ephedra", "bitter_orange", "kava", "st_johns_wort"].some((b) => botanKeys.includes(b))) { stc = "avoid"; rc.push("hierbas sin evaluacion pediatrica"); }
  if (fe && fe >= 30) { if (stc === "ok") stc = "caution"; rc.push("hierro: la sobredosis accidental es una causa grave de intoxicacion infantil"); }
  put("children", stc, rc);
  let rw = [], stw = "ok";
  if (vk && vk >= 25) { stw = "caution"; rw = [`vitamina K ${fmt0(vk)} mcg/dia: mantener ingesta constante con warfarina; consulte`]; }
  if (ve && ve >= 268) { stw = "caution"; rw = rw.concat(["vitamina E >= 400 UI: efecto anticoagulante"]); }
  const bleeders = botanKeys.filter((b) => ["ginkgo", "garlic", "ginger", "ginseng", "st_johns_wort", "turmeric", "fish_oil", "dong_quai", "green_tea"].includes(b));
  if (bleeders.length) { stw = "caution"; rw.push("puede interactuar con anticoagulantes: " + bleeders.join(", ")); }
  put("anticoagulants", stw, rw);
  let rk = [], stk = "ok";
  if (fe >= 18) { stk = "caution"; rk = ["hierro: la dosis en enfermedad renal la define el medico"]; }
  if ((dose.potassium || 0) >= 200 || (dose.phosphorus || 0) >= 250 || (dose.magnesium || 0) >= 100) { stk = "caution"; rk.push("potasio / fosforo / magnesio se acumulan en enfermedad renal"); }
  if (/creatina|creatine/.test(text)) { stk = "caution"; rk.push("creatina: consulte si tiene enfermedad renal"); }
  if (botanKeys.includes("aristolochia")) { stk = "avoid"; rk.push("acido aristolochico: nefrotoxico"); }
  put("kidney_disease", stk, rk);
  put("hemochromatosis", (fe >= 5 || (/hierro|iron/.test(text) && fe === 0 && "iron" in dose)) ? "avoid" : ((fe || vc >= 500) ? "caution" : "ok"),
    [fe ? "contiene hierro" : (vc >= 500 ? "vitamina C alta aumenta la absorcion de hierro" : "")]);
  let rs = [], sts = "ok";
  if (ca >= 500) { sts = "caution"; rs = [`calcio suplementario ${fmt0(ca)} mg/dia (riesgo de calculos)`]; }
  if (vc >= 1000) { sts = "caution"; rs.push("vitamina C >= 1000 mg/dia aumenta el oxalato urinario"); }
  put("kidney_stones", sts, rs);
  let rt = [], stt = "ok";
  if (bio >= 1000) { stt = "caution"; rt = ["biotina >= 1000 mcg puede alterar examenes de tiroides y troponina (aviso FDA 2017)"]; }
  if (iod >= 300 || botanKeys.includes("kelp")) { stt = "caution"; rt.push("yodo / algas: puede afectar la funcion tiroidea"); }
  put("thyroid", stt, rt);
  let rh = [], sth = "ok";
  const hyp = botanKeys.filter((b) => ["licorice", "yohimbe", "bitter_orange", "ephedra", "ginseng"].includes(b));
  if ((cafeMg && cafeMg >= 200) || hyp.length) { sth = "caution"; rh = ["estimulantes / regaliz pueden subir la presion"]; }
  put("hypertension", sth, rh);
  let rl = [], stl = "ok";
  const liv = botanKeys.filter((b) => ["kava", "green_tea", "ashwagandha", "turmeric", "germander", "chaparral"].includes(b));
  if (liv.length) { stl = "caution"; rl = ["hierbas con casos de dano hepatico: " + liv.join(", ")]; }
  if ((dose.niacin || 0) >= 500 || retinol > 3000) { stl = "caution"; rl.push("niacina / vitamina A en dosis altas"); }
  put("liver_disease", stl, rl);
  let rd = [], std = "ok";
  const dia = botanKeys.filter((b) => ["berberine", "cinnamon", "gymnema", "bitter_melon", "fenugreek"].includes(b));
  if (dia.length || (dose.chromium || 0) >= 200) { std = "caution"; rd = ["puede modificar la glucosa; consulte si usa antidiabeticos o insulina"]; }
  put("diabetes_medication", std, rd);
  let ri = [], sti = "ok";
  if (botanKeys.includes("st_johns_wort")) { sti = "avoid"; ri = ["hierba de San Juan: interactua con anticonceptivos, antidepresivos, anticoagulantes, inmunosupresores y antirretrovirales"]; }
  if (["kava", "ginkgo", "licorice"].some((b) => botanKeys.includes(b))) { if (sti === "ok") sti = "caution"; ri.push("hierbas con multiples interacciones"); }
  put("drug_interactions", sti, ri);
  put("surgery", (bleeders.length || ve >= 268) ? "caution" : "ok", (bleeders.length || ve >= 268) ? ["suspender suplementos que afectan la coagulacion segun indique el equipo medico"] : []);
  return flags;
}

export function doseChecks(dose, age) {
  const out = []; let worst = 0.0;
  for (const key of Object.keys(dose).sort()) {
    const daily = dose[key], nut = NUT[key];
    if (!nut) continue;
    const iom = nut.iom && Object.keys(nut.iom).length ? nut.iom[age] ?? null : null;
    const efsa = nut.efsa && Object.keys(nut.efsa).length ? nut.efsa[age] ?? null : null;
    const vrn = nut.vrn[age === "inf" || age === "1-3" ? 0 : 1];
    const pctVrn = vrn ? pyRound(100.0 * daily / vrn, 1) : null;
    let st = "ok", pctUl = null;
    if (iom) { pctUl = pyRound(100.0 * daily / iom, 1); if (daily > iom) st = "supera_UL"; }
    if (st === "ok" && efsa && daily > efsa) st = "supera_UL_EFSA";
    if (!iom && !efsa) st = "sin_UL";
    out.push({ key, name: nut.es, daily: pyRound(daily, 3), unit: nut.unit, ul: iom, ul_efsa: efsa, pct_ul: pctUl, vrn, pct_vrn: pctVrn, status: st, age_group: age, note: nut.ul_note ?? "" });
    if (pctUl) worst = Math.max(worst, pctUl);
  }
  return [out, worst];
}

function scoreSupplement(p, profile, name, cat, ingRaw, fullText) {
  const reasons = [], alerts = [], caps = [];
  const ingText = String(ingRaw || "");
  const [rows, otherTxt] = parseFacts(ingText, p.name || "");
  const hasAmounts = rows.some((r) => r.amount !== null);
  const nameRowsV = hasAmounts ? [] : nameRows(p.name || "");
  const useRows = hasAmounts ? rows : rows.concat(nameRowsV);
  const spd = Number(p.servings_per_day || 1);
  const ingNorm = norm(ingText);
  const hasIng = ingNorm.length >= 8 && !/especificar si hay|de lo contrario omitir/.test(ingNorm);
  const hasList = useRows.length > 0;
  const amountsKnown = useRows.some((r) => r.amount !== null && r.cls !== "macro" && !/^(sodium|sodio|calor|total|protein|proteina|cholesterol)/.test(norm(r.name)));
  const fromNameOnly = !hasAmounts && nameRowsV.length > 0;
  const reg = registrationOf(p, fullText);
  const dose = {};
  for (const r of useRows) {
    if (r.key && r.amount !== null && r.np === false) {
      if (r.parent && r.cls === "probiotic") continue;
      dose[r.key] = (dose[r.key] || 0.0) + r.amount * spd;
    }
  }
  const cafeMg = dose.caffeine || 0.0;
  const botanKeys = D.BOT_KEYS.filter(([, r]) => r.test(fullText)).map(([k]) => k);
  const age = ageKey(profile);
  const [doseCh] = doseChecks(dose, age);
  const textAll = fullText;
  const claimHit = D.CLAIM_RX.exec(textAll) || D.CLAIM_RX2.exec(textAll);
  const claims = []; if (claimHit) claims.push(claimHit[0].slice(0, 60));
  const toxic = D.TOXIC_RX.filter(([r]) => r.test(textAll)).map(([, sci, src]) => [sci, src]);
  const hidden = [...new Set([...norm([p.name || "", ...useRows.map((r) => r.name)].join(" ")).matchAll(g(D.HIDDEN_DRUGS))].map((m) => m[1]))].sort();
  const block = [];
  for (const [r, typ, msg] of D.ALERT_BLOCKLIST) if (r.test(name) || (name.length < 3 && r.test(textAll))) block.push([typ, msg]);
  const seals = [];
  for (const [sid, r, grp, lab] of D.SEALS) if (r.test(textAll)) seals.push({ id: sid, group: grp, label: lab });
  const wl = D.WEIGHT_RX.test(name + " " + cat) || D.WEIGHT_RX.test(textAll);
  let sx = D.SEXUAL_RX.test(name + " " + cat); const ms = D.MUSCLE_RX.test(name + " " + cat);
  sx = sx || /sildenafil|tadalafil/.test(textAll);
  const melatonin = "melatonin" in dose || /melatonin/.test(name);
  const gummy = D.MELATONIN_GUMMY_RX.test(name + " " + cat + " " + norm(String(p.form || "")));
  const stim = D.STIM_RX.test(name + " " + cat) || cafeMg > 0 || /cafeina|caffeine|guarana|yohimbe|efedra|ephedra|sinefrina/.test(ingNorm);
  const sport = D.SPORT_RX.test(name + " " + cat) || ms;
  const plantProtein = D.PLANT_PROTEIN_RX.test(name + " " + ingNorm.slice(0, 200)) && D.PROTEIN_POWDER_RX.test(name + " " + cat);
  const blends = useRows.filter((r) => r.blend);
  const blendNp = useRows.filter((r) => r.parent && blends.some((b) => b.name.slice(0, 60) === r.parent) && r.amount === null);
  const noData = !hasList && !hasIng;
  const hardFlag = Boolean(claims.length || toxic.length || hidden.length || block.length);
  let score = 100.0;
  reasons.push("Puntaje de seguridad y transparencia de la etiqueta; NO mide eficacia.");
  for (const [typ, msg] of block) {
    if (typ === "adulterated" || reg.status === "no_visible") { alerts.push({ code: "invima_alert", level: "rojo", text: msg, source: "S6" }); caps.push("alerta_INVIMA<=24"); score = Math.min(score, 24); }
    else alerts.push({ code: "invima_alert_info", level: "amarillo", text: msg + " (el producto muestra registro; verifique en INVIMA)", source: "S6" });
  }
  if (hidden.length) {
    alerts.push({ code: "hidden_drug", level: "rojo", text: "Menciona un principio activo farmaceutico o sustancia prohibida en un suplemento: " + hidden.join(", ") + ". Los suplementos no pueden contener farmacos (Decreto 3249/2006).", source: "S4,S6" });
    caps.push("farmaco<=24"); score = Math.min(score, 24);
  }
  if (toxic.length) {
    alerts.push({ code: "toxic_plant", level: "rojo", text: "Contiene una planta del listado INVIMA de toxicidad comprobada o potencial: " + toxic.map(([s]) => s).join(", ") + (toxic.some(([, src]) => src === "S5") ? " (verificado en INVIMA mar-2025)" : " (lista complementaria; confirmar con INVIMA)"), source: "S5" });
    caps.push("planta_toxica<=24"); score = Math.min(score, 24);
  }
  if (claims.length) {
    alerts.push({ code: "disease_claim", level: "rojo", text: "Afirmacion de enfermedad no permitida para suplementos (trata, cura, previene o controla): \"" + claims[0] + "\". Decreto 3249/2006 y Res. 3096/2007.", source: "S4" });
    caps.push("afirmacion_enfermedad<=49"); score = Math.min(score - 25, 49);
  }
  let ulPen = 0.0, ulCap = 100;
  for (const dc of doseCh) {
    if (dc.status === "supera_UL") {
      const over = dc.pct_ul;
      const tier = over <= 150 ? 8 : (over <= 300 ? 15 : 25);
      ulPen += tier;
      ulCap = Math.min(ulCap, over <= 150 ? 49 : (over <= 300 ? 36 : 24));
      alerts.push({ code: "ul_exceeded", level: over > 300 ? "rojo" : "naranja", text: `${dc.name}: ${fmtG(dc.daily)} ${dc.unit}/dia = ${fmt0(over)}% del limite superior (UL ${fmtG(dc.ul)}). El Decreto 3249/2006 art. 3 fija el UL como maximo permitido.`, source: "S2,S4" });
      caps.push(`UL_${dc.key}<=${ulCap}`);
    } else if (dc.status === "supera_UL_EFSA") {
      alerts.push({ code: "ul_efsa", level: "amarillo", text: `${dc.name}: ${fmtG(dc.daily)} ${dc.unit}/dia supera el UL de EFSA (${fmtG(dc.ul_efsa)}) pero no el de IOM (${fmtG(dc.ul)}).`, source: "S3" });
      score -= 6;
    }
  }
  score -= Math.min(45.0, ulPen);
  score = Math.min(score, ulCap);
  if (blends.length) {
    const stimInBlend = blends.some((b) => /cafe|caffeine|guarana|yohimbe|efedra|ephedra|taurina|sinefrina/.test(norm([b.name, ...blendNp.map((r) => r.name)].join(" "))));
    alerts.push({ code: "proprietary_blend", level: "naranja", text: "Mezcla propietaria: la etiqueta no declara la cantidad de cada ingrediente" + (stimInBlend ? " y contiene estimulantes" : "") + ".", source: "S8" });
    score -= 15 + (stimInBlend ? 5 : 0); caps.push("mezcla<=74"); score = Math.min(score, 74);
  }
  if (hasList && !amountsKnown) { reasons.push("Cantidades no declaradas en el listado: no se pueden comparar con el UL (menor confianza, sin Excelente)."); caps.push("sin_dosis<=74"); score = Math.min(score, 74); }
  if (fromNameOnly) reasons.push("Dosis tomada del nombre del producto (no de la tabla de suplementos): confianza baja.");
  if (reg.status === "no_visible") {
    score -= 10; caps.push("sin_registro<=74"); score = Math.min(score, 74);
    reasons.push("Sin registro sanitario INVIMA visible en los datos (Decreto 3249/2006 art. 9): verifique en el sitio de INVIMA.");
  } else if (reg.status === "mencionado") score -= 4;
  for (const [flag, code, msg] of [[wl, "cat_weight_loss", "Categoria de adelgazamiento: la FDA encontro 40.9% de los productos adulterados (2007-16) en esta categoria"],
    [sx, "cat_sexual", "Categoria de potenciacion sexual: 45.5% de los productos adulterados por la FDA (2007-16); INVIMA retiro productos con sildenafil / tadalafilo"],
    [ms, "cat_muscle", "Categoria de aumento muscular / testosterona: 11.9% de los productos adulterados por la FDA (2007-16)"]]) {
    if (flag) {
      alerts.push({ code, level: "naranja", text: msg + (reg.status === "no_visible" ? ". Sin registro visible: riesgo mayor." : "."), source: "S8" });
      score -= reg.status !== "no_visible" ? 5 : 15;
      if (reg.status === "no_visible") { caps.push("categoria_sin_registro<=49"); score = Math.min(score, 49); }
    }
  }
  if (melatonin && gummy) { alerts.push({ code: "melatonin_gummies", level: "naranja", text: "Melatonina en gomitas: en un estudio JAMA 2023, 22 de 25 productos tenian una cantidad fuera de +/-10% de la etiqueta (hasta 347% de la declarada).", source: "S8" }); score -= 10; }
  else if (melatonin) alerts.push({ code: "melatonin", level: "info", text: "Melatonina: la cantidad real puede diferir de la etiqueta; no apta para ninos sin indicacion medica.", source: "S8" });
  if (cafeMg > 400) { alerts.push({ code: "caffeine_high", level: "rojo", text: `Cafeina ${fmt0(cafeMg)} mg/dia > 400 mg (limite de referencia en adultos).`, source: "S10" }); score = Math.min(score - 30, 49); caps.push("cafeina>400<=49"); }
  else if (cafeMg >= 200) { alerts.push({ code: "caffeine", level: "amarillo", text: `Cafeina ${fmt0(cafeMg)} mg/dia: sumada a cafe y bebidas puede acercarse a 400 mg; >200 mg no recomendado en embarazo.`, source: "S10" }); score -= 5; }
  else if (cafeMg === 0 && /pre.?entreno|pre.?workout|preworkout|quemador|termogenic|thermogenic|fat burner|dmaa|dmha/.test(name)) { alerts.push({ code: "stimulant_unquantified", level: "naranja", text: "Producto tipo pre-entreno / termogenico: suele contener estimulantes (cafeina u otros) y la cantidad no esta declarada en los datos.", source: "S10" }); score -= 6; }
  else if (stim && cafeMg === 0 && /guarana|yohimbe|efedra|ephedra|sinefrina|synephrine|cafe verde|green coffee|yerba mate|kola|naranja amarga|bitter orange|dmaa|dmha/.test(textAll)) { alerts.push({ code: "stimulant_unquantified", level: "naranja", text: "Contiene fuentes de estimulantes (guarana, yohimbe, naranja amarga, kola...) sin cantidad de cafeina declarada.", source: "S10" }); score -= 8; }
  const contentSeals = seals.filter((s) => s.group === "content"), bannedSeals = seals.filter((s) => s.group === "banned");
  if (sport && (ms || wl || stim) && !bannedSeals.length) { alerts.push({ code: "sport_no_seal", level: "amarillo", text: "Suplemento deportivo / estimulante sin sello de sustancias prohibidas (Informed Sport, NSF Certified for Sport, BSCG...): en un estudio, 12% de suplementos deportivos tenian una sustancia prohibida por la FDA y 40% no tenia el ingrediente anunciado.", source: "S8" }); score -= 5; }
  if (plantProtein) alerts.push({ code: "heavy_metals_note", level: "info", text: "Las proteinas vegetales en polvo suelen tener mas plomo y metales pesados que las de leche (Consumer Reports 2025); sin penalizacion salvo resultado de analisis.", source: "S9" });
  const addTxt = norm(otherTxt || ingText);
  const addHits = [...new Set([...[...addTxt.matchAll(g(D.COLOR_RX))].map((m) => m[1]), ...[...addTxt.matchAll(g(D.PRESERV_RX))].map((m) => m[1])])].sort();
  const sweetHits = [...new Set([...addTxt.matchAll(g(D.SWEET_RX))].map((m) => m[1]))].sort();
  if (addHits.length) { score -= Math.min(9, 3 * addHits.length); alerts.push({ code: "additives", level: "info", text: "Colorantes / conservantes: " + addHits.slice(0, 5).join(", "), source: "S11" }); }
  if (sweetHits.length && gummy) alerts.push({ code: "sugar_gummy", level: "info", text: "Gomita con azucar / edulcorante: " + sweetHits.slice(0, 3).join(", "), source: "S11" });
  if (contentSeals.length) { score += 6; reasons.push("Sello que verifica contenido (" + contentSeals.map((s) => s.id).join(", ") + "): reduce el riesgo, no garantiza que el lote sea seguro."); }
  if (bannedSeals.length) { score += 4; reasons.push("Sello de sustancias prohibidas (" + bannedSeals.map((s) => s.id).join(", ") + "): reduce el riesgo de dopaje, no prueba seguridad ni eficacia."); }
  if (noData && !hardFlag) {
    return { score: null, band: "Sin datos", kind: "suplemento", facts: [], dose_checks: [], alerts, third_party_seals: seals, registration: reg, personal_flags: {},
      reasons: ["Sin datos: no hay lista de ingredientes ni dosis legibles; no se muestra puntaje de color (sin datos no significa malo)."].concat(alerts.length ? ["Alertas por categoria / nombre disponibles aunque no haya puntaje."] : []),
      confidence: 0.0, version: VERSION, disclaimer: DISCLAIMER };
  }
  score = Math.max(0.0, Math.min(100.0, score));
  for (const cp of caps) { const m = /<=(\d+)$/.exec(cp); if (m) score = Math.min(score, parseFloat(m[1])); }
  score = pyRound(score);
  let conf = 0.9;
  if (!hasIng) conf -= 0.35;
  if (hasList && !amountsKnown) conf -= 0.25;
  if (fromNameOnly) conf -= 0.2;
  if (reg.status === "no_visible") conf -= 0.1;
  if (!hasList) conf -= 0.2;
  conf = pyRound(Math.max(0.05, Math.min(1.0, conf)), 2);
  const pers = personal(dose, botanKeys, cafeMg, textAll);
  const keep = ["name", "key", "cls", "amount", "unit", "amount_raw", "unit_raw", "np", "form", "parent", "blend", "basis"];
  const facts = useRows.map((r) => Object.fromEntries(keep.filter((k) => k in r).map((k) => [k, r[k]]))).slice(0, 60);
  if (!reasons.slice(1).length && score >= 75) reasons.push("Sin alertas de dosis, registro o afirmaciones en los datos disponibles.");
  return { score, band: bandOf(score), kind: "suplemento", facts, dose_checks: doseCh, alerts, third_party_seals: seals, registration: reg, personal_flags: pers, reasons, confidence: conf, version: VERSION, caps, claims,
    botanicals: botanKeys, servings_per_day_assumed: spd, age_group: age, disclaimer: DISCLAIMER, ref_versions: { vrn: "res810-2021/2492-2022", ul: "IOM-DRI + EFSA-v11-2025" } };
}

export function ulByAge(product) {
  const s = scoreSupp(product);
  const dose = Object.fromEntries((s.dose_checks || []).map((d) => [d.key, d.daily]));
  const res = {};
  for (const age of AGES) res[age] = doseChecks(dose, age)[0].filter((d) => d.status === "supera_UL").map((d) => d.key);
  return res;
}

export const PET_RX = D.PET_RX, ORAL_FORM_RX = D.ORAL_FORM_RX;
