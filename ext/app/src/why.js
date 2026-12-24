// "Por qué este puntaje": razones en lenguaje sencillo, cada una con su fuente. Solo EXPLICA lo que el motor ya calculó
// (no cambia puntajes) y nunca mira la marca. Textos en es-CO.
import CLEAN_KB from "./scoring/clean_kb.json" with { type: "json" };

export const SOURCES = {
  nutriscore: { label: "Método Nutri-Score 2023 (Santé publique France)", url: "https://www.santepubliquefrance.fr/en/nutri-score" },
  seals: { label: "Res. 2492 de 2022, MinSalud", url: "https://www.minsalud.gov.co/Normatividad_Nuevo/Resoluci%C3%B3n%20No.%202492de%202022.pdf" },
  additives: { label: "Clasificación de aditivos (EFSA, IARC y reguladores)", url: "https://www.efsa.europa.eu/en/topics/topic/food-additives" },
  upf: { label: "Ultraprocesados y salud, revisión BMJ 2024", url: "https://www.bmj.com/content/384/bmj-2023-077310" },
  method: { label: "Regla de nuestro método", url: null },
  list: { label: "Lista de ingredientes del empaque", url: null },
  vet: { label: "Referencias de toxicología veterinaria", url: null },
  S1: { label: "Res. 810 de 2021, MinSalud", url: "https://www.minsalud.gov.co/Normatividad_Nuevo/Resoluci%C3%B3n%20No.%20810de%202021.pdf" },
  S2: { label: "Límites máximos IOM/NASEM", url: null },
  S3: { label: "Límites máximos EFSA", url: "https://www.efsa.europa.eu/sites/default/files/2024-05/ul-summary-report.pdf" },
  S4: { label: "Decreto 3249 de 2006", url: null },
  S5: { label: "INVIMA, plantas tóxicas (2025)", url: "https://invima.gov.co/invima_website/static/attachments/medicamentos_sala_especializada_fitoterapicos_homeopaticos_suplementos/listado_de_plantas_toxicas_-_marzo_de_2025.pdf" },
  S6: { label: "Alertas sanitarias INVIMA", url: "https://www.invima.gov.co/alertas-sanitarias" },
};

const EVIDENCE = { regulatory: "decisión de un regulador", observational: "estudios observacionales", ext: "decisión de un regulador" };
const SEAL_WORD = [["EDULCOR", "Contiene edulcorantes"], ["TRANS", "Exceso en grasas trans"], ["SATURAD", "Exceso en grasas saturadas"], ["SODIO", "Exceso en sodio"], ["AZ", "Exceso en azúcares"]];
const sealWord = (s) => (SEAL_WORD.find(([k]) => String(s).toUpperCase().includes(k)) || [null, String(s)])[1];
const MARKER = { flavour: "saborizantes", sweetener: "edulcorantes", colour: "colorantes", flavour_enhancer: "potenciadores de sabor", sugar_variety: "varios tipos de azúcar",
  hydrogenated_or_modified_oil: "aceites modificados", emulsifier_stabilizer: "emulsionantes o estabilizantes", modified_starch: "almidón modificado", protein_isolate: "proteína aislada", added_fibre: "fibra añadida" };
const hostOf = (u) => { const m = /^https?:\/\/(?:www\.)?([^/]+)/.exec(String(u || "")); return m ? m[1] : null; };
const linkSource = (u, fallback = SOURCES.method) => (hostOf(u) ? { label: hostOf(u), url: u } : fallback);
const fmt = (v) => String(Math.round(v * 10) / 10).replace(".", ",");
const item = (tone, title, detail, source, weight = 0) => ({ tone, title, detail: detail || null, source: source || null, weight });

/** scored | unrated (faltan datos) | info (medicamento) | not_applicable (no se califica). */
export function whyStatus(score) {
  if (score.score !== null && score.score !== undefined) return "scored";
  if (score.band === "Informacion") return "info";
  const d = score.detail || {};
  if (score.band === "No aplica" || score.model === "none" || d.out_of_scope || d.kind === "fuera_de_alcance" || d.subcategory === "fuera_de_alcance" || String(d.subcategory || "").endsWith("_otro")) return "not_applicable";
  return "unrated";
}

function food(score, per100) {
  const out = [], pts = score.nutri_points || {}, caps = score.caps || [];
  const cls = score.nutri_class;
  if (cls) out.push(item(cls <= "B" ? "good" : cls === "C" ? "info" : "bad", `Nutrición: clase ${cls} de Nutri-Score`,
    "Compara calorías, azúcar, grasa saturada y sal contra fibra, proteína y frutas o verduras, por 100 g o 100 mL.", SOURCES.nutriscore, 100));
  const nut = [["sugars", "sugars_g", "Azúcar", "g"], ["sat_fat", "saturated_fat_g", "Grasa saturada", "g"], ["salt", "sodium_mg", "Sodio", "mg"], ["energy", "energy_kcal", "Calorías", "kcal"]];
  for (const [p, k, label, unit] of nut) {
    const v = Number(per100?.[k]);
    if ((pts[p] || 0) >= 4 && Number.isFinite(v)) out.push(item("bad", `${label}: te pesa en contra`, `Trae ${fmt(v)} ${unit} por 100 g o mL.`, SOURCES.nutriscore, 60 + pts[p]));
  }
  for (const [p, k, label] of [["fibre", "fiber_g", "Fibra"], ["protein", "protein_g", "Proteína"]]) {
    const v = Number(per100?.[k]);
    if ((pts[p] || 0) >= 3 && Number.isFinite(v)) out.push(item("good", `${label}: suma a favor`, `Trae ${fmt(v)} g por 100 g o mL.`, SOURCES.nutriscore, 30 + pts[p]));
  }
  if (score.seals?.length) out.push(item("bad", "Le corresponden sellos de advertencia", [...new Set(score.seals.map(sealWord))].join(", ") + ".", SOURCES.seals, 90));
  for (const a of score.additives || []) {
    if (a.cls !== "A2" && a.cls !== "A3") continue;
    const ev = EVIDENCE[a.evidence];
    out.push(item("bad", `${a.cls === "A3" ? "Aditivo de riesgo alto" : "Aditivo de riesgo moderado"}: ${a.name}`, [a.note, ev ? `Evidencia: ${ev}.` : null].filter(Boolean).join(". ").replace(/\.\./g, "."), SOURCES.additives, a.cls === "A3" ? 95 : 70));
  }
  const hasIng = score.parts?.additives !== null && score.parts?.additives !== undefined;
  if (hasIng && !(score.additives || []).some((a) => a.cls !== "A0")) out.push(item("good", "Sin aditivos de riesgo", "No encontramos aditivos preocupantes en la lista.", SOURCES.additives, 20));
  const marks = (score.markers || []).map((m) => MARKER[m]).filter(Boolean);
  if (marks.length) out.push(item("bad", "Tiene señales de ultraprocesado", `Vimos: ${marks.join(", ")}.`, SOURCES.upf, 55));
  if (!hasIng) out.push(item("info", "No revisamos aditivos", "Nos falta la lista de ingredientes, así que este puntaje es menos seguro.", SOURCES.method, 80));
  // un tope solo se menciona si de verdad frenó el puntaje (la resta sensorial puede bajarlo hasta 5 puntos más)
  const binding = (c) => !c.includes("<=") || (score.score ?? 0) >= Number(c.split("<=")[1]) - 5;
  for (const c of caps.filter(binding)) {
    if (c === "A3<=49") out.push(item("info", "Puntaje topado en 49", "Con un aditivo de riesgo alto no pasa de ahí.", SOURCES.method, 85));
    else if (c === "who_gate<=74") out.push(item("info", "No puede quedar en “Excelente”", "Se pasa en azúcar, sal o grasas según el modelo de la OPS que usa Colombia.", SOURCES.seals, 84));
    else if (c === "drink_gate<=49") out.push(item("info", "Bebida topada en 49", "Las bebidas endulzadas o con aditivos de sabor o color no pasan de ahí.", SOURCES.method, 83));
    else if (c.startsWith("discretionary<=")) out.push(item("info", `Puntaje topado en ${c.split("<=")[1]}`, "Es un producto para de vez en cuando, no para todos los días.", SOURCES.method, 82));
    else if (c.startsWith("sensory_deduction-")) out.push(item("info", `Le restamos ${c.split("-")[1]} puntos`, "Por edulcorantes, saborizantes o colorantes.", SOURCES.method, 40));
  }
  return out;
}

function care(d) {
  const out = [];
  for (const h of d.hazards || []) {
    const banned = h.class === "prohibited_eu";
    if (!(h.penalty > 0) && !banned && h.class !== "restricted_use") continue;
    const minor = !banned && h.class !== "restricted_use" && !(h.penalty >= 1.5);
    out.push(item(minor ? "info" : "bad", banned ? `Prohibido en la Unión Europea: ${h.canonical}` : h.canonical, h.why, linkSource(h.source?.[0], SOURCES.list), banned ? 100 : 40 + (h.penalty || 0)));
  }
  for (const b of d.benefits || []) out.push(item(b.kind === "fluoruro" && !b.warning ? "good" : "info", b.kind === "fluoruro" ? "Flúor" : "Ten en cuenta", b.note, SOURCES.list, 15));
  if ((d.caps || []).includes("legal<=49")) out.push(item("info", "Puntaje topado en 49", "Tiene un ingrediente restringido o prohibido por norma.", SOURCES.method, 90));
  if (!(d.hazards || []).length) out.push(item("good", "No vimos ingredientes preocupantes", "Ojo: eso no garantiza que sea 100% seguro para tu piel.", SOURCES.list, 20));
  return out;
}

function clean(d) {
  const out = [];
  const plain = (t) => String(t || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  for (const h of d.hazards || []) {
    const named = h.class === "generic_list" || plain(h.label).includes(plain(h.ingredient));
    out.push(item(h.points > 1.5 ? "bad" : "info", named ? h.label : `${h.label}: ${h.ingredient}`, h.why, linkSource(h.source_urls?.[0], SOURCES.list), 40 + (h.points || 0)));
  }
  for (const c of d.caps || []) if (c.why) out.push(item("info", `Puntaje topado en ${c.cap}`, c.why, SOURCES.method, 30));
  for (const w of d.warnings || []) out.push(item(w.level === "danger" ? "bad" : "info", w.level === "danger" ? "¡Cuidado al usarlo!" : "Ten en cuenta", w.text,
    linkSource(CLEAN_KB.sources?.[Array.isArray(w.source) ? w.source[0] : w.source]?.u, SOURCES.list), w.level === "danger" ? 95 : 10));
  if (!(d.hazards || []).length) out.push(item("good", "No vimos ingredientes de riesgo", "Según la lista que declara el empaque.", SOURCES.list, 20));
  return out;
}

function supp(score, d) {
  const out = [];
  for (const a of d.alerts || []) {
    const src = String(a.source || "").split(",").map((s) => SOURCES[s.trim()]).find(Boolean) || SOURCES.list;
    out.push(item(a.level === "rojo" || a.level === "naranja" ? "bad" : "info", a.level === "rojo" ? "Alerta importante" : "Ten en cuenta", a.text, src, a.level === "rojo" ? 90 : a.level === "naranja" ? 60 : 20));
  }
  if (score.score !== null) out.push(item("info", "Qué mide este puntaje", "Seguridad y claridad de la etiqueta. No dice si el suplemento funciona.", SOURCES.method, 70));
  return out;
}

function pet(d) {
  const out = (d.alerts || []).map((a) => item(a.level === "amarillo" ? "info" : "bad", a.level === "rojo" ? "¡Ojo con tu mascota!" : "Ten en cuenta", a.text || a.message, SOURCES.vet, a.level === "rojo" ? 90 : 50));
  out.push(item("info", "Qué mide este puntaje", "Lo que dice la etiqueta. No reemplaza a tu veterinario.", SOURCES.method, 10));
  return out;
}

const NOT_APPLICABLE = "Este tipo de producto no lo calificamos.";

/** score = salida de scoreProduct; per100 = tabla por 100 g/mL; missing = datos que faltan (data_quality). */
export function buildWhy(score, { per100 = {}, missing = [] } = {}) {
  const status = whyStatus(score), kind = score.model || "food", d = score.detail || {};
  let items = [], summary = null;
  if (status === "not_applicable") summary = NOT_APPLICABLE;
  else if (status === "unrated") summary = missing.length ? `Sin calificar: nos ${missing.length > 1 || missing[0].startsWith("datos") ? "faltan" : "falta"} ${missing.join(" y ")}.` : "Sin calificar: nos faltan datos para hacerlo bien.";
  else if (status === "info") summary = "Es un medicamento: te damos información, no un puntaje.";
  if (status === "scored" || status === "info") {
    if (kind === "food") items = food(score, per100);
    else if (kind === "care") items = care(d);
    else if (kind === "clean") items = clean(d);
    else if (kind === "supp") items = supp(score, d);
    else if (kind === "pet") items = pet(d);
  } else if (status === "unrated") {
    // aunque no haya puntaje, las alertas de seguridad se muestran
    if (kind === "clean") items = clean(d).filter((x) => x.tone === "bad");
    else if (kind === "supp") items = supp(score, d);
    else if (kind === "pet") items = pet(d).filter((x) => x.tone === "bad");
  }
  items.sort((a, b) => b.weight - a.weight);
  return { status, kind, summary, items: items.slice(0, 12).map(({ weight, ...x }) => x) };
}
