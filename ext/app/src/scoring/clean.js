// JS port of scoring/score_clean.py (score_clean-v1-2026-12-20).  Knowledge base: clean_kb.json (copied from scoring/).
import KB from "./clean_kb.json" with { type: "json" };
import { pyRound, pyFixed, fmtG, normAscii as norm, escapeRe } from "./pyutil.js";

export const VERSION = "score_clean-v1-2026-12-20";
const BANDS = [[75, "Excelente"], [50, "Bueno"], [25, "Regular"], [0, "Malo"]];
const GENERIC_PEN = 10, SENSITISER_CAP = 64, ACUTE_CAP = 49, RESP_CAP = 74, AIR_MULT = 2.5, SPRAY_MULT = 1.3, POWDER_ENZ_MULT = 1.5, DISH_DERM_MULT = 1.2;
const ALLERGEN_PTS = 2, ALLERGEN_CAP = 8, FRAG_GENERIC = 6;
const SENSITISER_CLASSES = ["isothiazolinone", "formaldehyde_releaser", "formaldehyde", "glutaraldehyde", "fragrance_banned", "nonylphenol"];
const RESP_CLASSES = ["quat_disinfectant"], ACUTE_CLASSES = ["solvent_cmr", "naphthalene_pdcb", "organophosphate_carbamate"];

const termRx = (t) => new RegExp("(?<![a-z0-9])" + escapeRe(t).replace(/ /g, "[\\s-]*") + "(?![a-z0-9])", "g");
const POOL = [];
for (const g of KB.ingredients) for (const t of g.terms) POOL.push([t, "class", g.class_, termRx(norm(t))]);
for (const a of KB.eu_fragrance_allergens) for (const t of a.terms) POOL.push([t, "allergen", a.name, termRx(norm(t))]);
for (const t of KB.benign) POOL.push([t, "benign", null, termRx(norm(t))]);
POOL.sort((a, b) => b[0].length - a[0].length);
const GENERIC = new Set(KB.generic.map(norm));
const SUB = Object.fromEntries(Object.entries(KB.subcats).map(([k, v]) => [k, new RegExp(v.rx)]));
const NOT_CLEAN = new RegExp(KB.not_cleaning_rx), NOT_CLEAN_ING = new RegExp(KB.not_cleaning_ing_rx);
const CUT = /(precaucion|modo de uso|instrucciones|advertencia|primeros auxilios|almacen|contenido neto|manejo|conserve|mantener|mantenga|no mezclar|no mezcle|primer auxilio|uso:|usos:|antidoto|en caso de)/;
const SPRAY = /aerosol|spray|atomizador|gatillo|\bmist\b|trigger|\baer\b|pulverizador/, POWDER = /polvo|powder|\bpolvos\b/;
const MKT = /elimina el|gérmenes|germenes|inspirado|fórmula avanzada|formula avanzada|ayuda a|garantiza|brinda|protege|deja tu/;

const bandOf = (s) => { for (const [lim, b] of BANDS) if (s >= lim) return b; return "Malo"; };

function cleanIngredients(raw) {
  let t = String(raw ?? "").replace(/<[^>]+>/g, " ").replace(/&[a-z]+;/g, " ");
  t = norm(t).replace(/^\W*(ingredientes?|ingredients?|composicion|componentes?|formula)\s*[:.]?\s*/, "");
  const m = CUT.exec(t);
  if (m && m.index > 15) t = t.slice(0, m.index);
  return t.replace(/^[ .,;:]+|[ .,;:]+$/g, "");
}

function scan(text) {
  const hits = []; let buf = text;
  for (const [term, kind, ref, rx] of POOL) {
    for (const m of [...buf.matchAll(rx)]) {
      hits.push([norm(term), kind, ref, m.index, m.index + m[0].length]);
      buf = buf.slice(0, m.index) + " ".repeat(m[0].length) + buf.slice(m.index + m[0].length);
    }
  }
  return hits.sort((a, b) => a[3] - b[3]);
}

export function detectSubcategory(name, category = null) {
  const n = norm(name), c = norm(category);
  if (NOT_CLEAN.test(n) && !/detergente|desinfect|lavaplatos|lavaloza|suaviz|insectic|ambientador|blanqueador|multiuso|destapa|limpia ?(pisos|vidrios|bano)|quitagrasa|desengras/.test(n)) return "no_aplica";
  if (/toallitas desinf|toallitas.*(clorox|lysol)/.test(n)) return "disinfectant";
  for (const [idx, src] of [n, c].entries()) {
    for (const k of KB.subcat_order) {
      if (SUB[k].test(src)) {
        if (idx === 1 && NOT_CLEAN.test(c) && !/aseo del hogar|limpieza|detergente/.test(c)) continue;
        return k;
      }
    }
  }
  return null;
}

function pctNear(text, term) {
  const i = text.indexOf(term);
  if (i < 0) return null;
  const vals = [...text.slice(i + term.length, i + term.length + 32).matchAll(/(\d+(?:[.,]\d+)?)\s*%/g)].map((m) => parseFloat(m[1].replace(",", ".")));
  return vals.length ? Math.min(...vals) : null;
}

function implied(sub, nameN) {
  const imp = {};
  if (sub === "bleach") imp.hypochlorite = "tipo de producto: blanqueador";
  if (sub === "drain") imp.corrosive_strong = "tipo de producto: destapacanerias";
  if (sub === "insecticide") imp.pyrethroid = "tipo de producto: insecticida (activo no identificado)";
  if (/amoniaco|muriatico|sarro|quitasarro|desincrust/.test(nameN)) imp[nameN.includes("amoniaco") ? "ammonia" : "corrosive_moderate"] = "el nombre indica amoniaco/acido";
  if (/pino|pinol/.test(nameN)) imp.pine_oil_phenol = "producto tipo pino";
  return imp;
}

export function scoreClean(product) {
  product = product || {};
  const name = product.name || "", category = product.category || "", nameN = norm(name);
  let sub = detectSubcategory(name, category);
  const out = { score: null, band: "Sin datos", subcategory: sub, subcategory_label: null, hazards: [], warnings: [], flags: {}, parts: { salud: 0, ambiente: 0, transparencia: 0 },
    reasons: [], confidence: "ninguna", caps: [], version: VERSION, kb_version: KB.version };
  if (sub !== null) out.subcategory_label = KB.subcats[sub]?.label ?? "No es un producto de limpieza";
  const ing = cleanIngredients(product.ingredients);
  if (sub === "no_aplica" || (ing && NOT_CLEAN_ING.test(ing) && !KB.subcat_order.includes(sub))) {
    Object.assign(out, { subcategory: "no_aplica", subcategory_label: "No es un producto de limpieza", band: "No aplica", confidence: "ninguna" });
    out.reasons.push("El producto no es un limpiador del hogar (alimento, higiene personal o accesorio mal clasificado): no se puntua.");
    return out;
  }
  if (sub === null && !ing) { out.reasons.push("Sin tipo de producto ni ingredientes: no se puede puntuar."); return out; }
  if (sub === null) { out.reasons.push("Tipo de producto no reconocido como limpiador del hogar: no se puntua (no se inventa)."); return out; }
  let spray = SPRAY.test(nameN);
  const powder = POWDER.test(nameN);
  const hits = ing ? scan(ing) : [];
  const nCls = hits.filter((h) => h[1] === "class" || h[1] === "allergen").length, nBen = hits.filter((h) => h[1] === "benign").length;
  const plausible = Boolean(ing) && (nCls >= 1 || nBen >= 2) && !(MKT.test(ing) && nCls + nBen < 4);
  const imp = implied(sub, nameN);
  const hay = norm(product.ingredients || "") + " " + nameN;
  const claims = Object.fromEntries(Object.entries(KB.claims).map(([k, v]) => [k, v.some((x) => hay.includes(norm(x)))]));

  const clsHits = new Map(); const allergens = [];
  for (const [term, kind, ref] of hits) {
    if (kind === "class") { if (!clsHits.has(ref)) clsHits.set(ref, []); if (!clsHits.get(ref).includes(term)) clsHits.get(ref).push(term); }
    else if (kind === "allergen" && !allergens.includes(ref)) allergens.push(ref);
  }
  if (clsHits.has("propellant")) spray = true;
  const W = KB.warnings;
  const warn = (code, level) => { if (!out.warnings.some((w) => w.code === code)) { const w = W[code]; out.warnings.push({ code, level, text: w.es, source: w.src }); } };
  const eff = new Set([...clsHits.keys(), ...(!plausible ? Object.keys(imp) : [])]);
  const cs = (c) => clsHits.has(c);
  if (eff.has("hypochlorite") || sub === "bleach") warn("mix_bleach", "danger");
  if (eff.has("ammonia") || (eff.has("corrosive_strong") && /clorhidric|muriatic|acid/.test([...(clsHits.get("corrosive_strong") || []), nameN].join(" "))) || (eff.has("corrosive_moderate") && sub === "bathroom") || /amoniaco|muriatico|quitasarro/.test(nameN)) warn("mix_acid_ammonia", "danger");
  if (eff.has("corrosive_strong") || sub === "drain") warn("corrosive", "danger");
  if (cs("quat_disinfectant")) warn("resp_quat", "caution");
  if (spray) warn("spray", "caution");
  if (cs("isothiazolinone")) warn("isothiazolinone", "caution");
  if (cs("formaldehyde_releaser") || cs("formaldehyde")) warn("formaldehyde_releaser", "caution");
  if (cs("phosphate")) warn("phosphates", "info");
  if (cs("nonylphenol")) warn("nonylphenol", "danger");
  if (allergens.length) warn("fragrance_allergens", "caution"); else if (cs("fragrance_generic")) warn("fragrance_undisclosed", "info");
  if (cs("microorganism")) warn("microorganism", "caution");
  if (spray && (["air_freshener", "insecticide", "polish"].includes(sub) || cs("propellant") || cs("solvent_flammable"))) warn("flammable", "caution");
  if (sub === "insecticide" || eff.has("pyrethroid") || cs("organophosphate_carbamate")) warn("insecticide", "danger");
  if (cs("solvent_cmr") || cs("naphthalene_pdcb")) warn("solvent_cmr", "danger");
  if (eff.has("pine_oil_phenol") || cs("essential_oil")) warn("pine_pets", "info");
  if (["bleach", "drain", "disinfectant", "bathroom", "insecticide", "dish", "laundry", "all_purpose", "floor"].includes(sub)) warn("keep_out", "info");

  out.flags = flags(eff, allergens, sub, spray, plausible);
  if (!plausible) {
    out.reasons.push(!ing ? "Sin lista de ingredientes utilizable (Colombia solo exige composicion cualitativa basica, Decision 706): no se calcula puntaje." : "La lista de ingredientes no es utilizable (texto de marketing o ilegible): no se calcula puntaje.");
    if (Object.keys(imp).length || sub) out.reasons.push("Las advertencias y banderas se basan solo en el tipo de producto (" + (out.subcategory_label || "?") + ").");
    out.confidence = "ninguna";
    return out;
  }

  const C = KB.classes;
  const parts = { salud: 0.0, ambiente: 0.0, transparencia: 0.0 };
  const detail = [];
  const mult = (cls) => {
    const tags = C[cls].tags; let m = 1.0;
    if (spray && tags.includes("resp")) m *= SPRAY_MULT;
    if (cls === "enzyme" && powder) m = POWDER_ENZ_MULT;
    if (sub === "air_freshener" && (cls === "propellant" || cls === "solvent_flammable" || cls.startsWith("fragrance"))) m *= AIR_MULT;
    if (sub === "dish" && tags.includes("derm")) m *= DISH_DERM_MULT;
    return m;
  };
  const put = (cls, pts, terms, note = null) => {
    pts = pyRound(pts, 1);
    parts[C[cls].part] += pts;
    detail.push({ ingredient: terms.slice(0, 3).join(", "), class: cls, label: C[cls].label, why: C[cls].why + (note ? " " + note : ""), source: C[cls].src,
      source_urls: C[cls].src.filter((s) => s in KB.sources).map((s) => KB.sources[s].u), points: pts });
  };
  const namedPres = ["isothiazolinone", "formaldehyde_releaser", "formaldehyde", "paraben_preservative", "phenolic_biocide"].some(cs);
  for (const [cls, terms] of clsHits) {
    let base = C[cls].pts;
    if (cls === "fragrance_generic") continue;
    if (cls === "preservative_unspecified" && namedPres) continue;
    if (cls === "antibacterial_unspecified" && (cs("quat_disinfectant") || cs("phenolic_biocide"))) continue;
    let note = null;
    if (cls === "corrosive_strong") {
      let p = null;
      const weak = ["laundry", "dish", "softener", "floor", "glass", "air_freshener", "polish", "all_purpose", "disinfectant"].includes(sub);
      for (const t of terms) if (t.includes("sodio") || t.includes("sodium") || t.includes("potasi") || t.includes("potass") || t.includes("soda")) p = pctNear(ing, t);
      if (p === null && weak) { base = 6; note = "(concentracion no declarada; en este tipo de producto suele ser regulador de pH)"; }
      if (p !== null) {
        if (p < 2) { base = 8; note = `(${pyFixed(p, 1)}% declarado: irritante, no corrosivo, segun limites CLP)`; }
        else if (p < 5) { base = 18; note = `(${pyFixed(p, 1)}% declarado)`; }
      }
    }
    if (cls === "hypochlorite") { const p = pctNear(ing, terms[0]); if (p !== null && p < 1) { base = 6; note = `(${pyFixed(p, 1)}% declarado)`; } }
    if (cls === "pyrethroid") base = Math.min(32, C[cls].pts + 5 * (terms.length - 1));
    if (cls === "phosphate" && claims.fosfatos_0 && !/(?<!0% )(?<!sin )(?<!libre de )fosfato/.test(ing.replace(/0\s*% fosfatos|sin fosfatos|libre de fosfatos/g, ""))) continue;
    if (cls === "surfactant_other" && terms.length > 1) base = 1.5;
    if (cls === "solvent_flammable" && sub === "disinfectant" && terms.length === 1 && terms[0] === "alcohol etilico") base = 1;
    put(cls, base * mult(cls), terms, note);
  }
  if (cs("fragrance_generic") || allergens.length) {
    let val = Math.max(cs("fragrance_generic") ? FRAG_GENERIC : 0, Math.min(ALLERGEN_CAP, ALLERGEN_PTS * allergens.length));
    if (val) {
      const cls = allergens.length ? "fragrance_allergen" : "fragrance_generic";
      const fp = pctNear(ing, "fragancia");
      if (fp !== null && fp >= 50) val *= 2;
      put(cls, val * (sub === "air_freshener" ? AIR_MULT : 1.0), allergens.length ? allergens.slice(0, 4) : (clsHits.get("fragrance_generic") || ["fragancia"]),
        allergens.length ? `(${allergens.length} alergeno(s) UE nombrado(s))` : null);
    }
  }
  const toks = hits.filter((h) => ["class", "benign", "allergen"].includes(h[1])).map((h) => h[0]);
  const genericN = toks.filter((t) => GENERIC.has(t) || ["tensoactivo", "conserva", "fragancia", "perfume"].some((g) => t.includes(g))).length;
  const share = toks.length ? genericN / toks.length : 1.0;
  let conf;
  if (toks.length >= 6 && share < 0.5) conf = "alta"; else if (toks.length < 3 || share >= 0.75) conf = "baja"; else conf = "media";
  if (toks.length) {
    const genPen = pyRound(GENERIC_PEN * share, 1);
    if (genPen >= 1) {
      parts.transparencia += genPen;
      detail.push({ ingredient: `${pyRound(share * 100)}% categorias genericas`, class: "generic_list", label: "Lista generica",
        why: "Decision 706 solo exige composicion cualitativa basica; una lista de categorias ('tensoactivos', 'conservante') no permite descartar sensibilizantes. No se premia la vaguedad.",
        source: ["DEC706"], source_urls: [KB.sources.DEC706.u], points: genPen });
    }
  }
  const total = parts.salud + parts.ambiente + parts.transparencia;
  let score = 100.0 - total;
  const caps = [];
  const subcap = KB.subcats[sub]?.cap ?? null;
  if (subcap !== null && score > subcap) caps.push({ code: "subcategory", cap: subcap, why: KB.subcats[sub].why_cap });
  if (ACUTE_CLASSES.some(cs) || detail.some((d) => d.class === "corrosive_strong" && d.points >= 18)) caps.push({ code: "acute", cap: ACUTE_CAP, why: `Peligro agudo (corrosivo fuerte / solvente CMR / organofosforado): techo ${ACUTE_CAP}.` });
  if (RESP_CLASSES.some(cs)) caps.push({ code: "respiratory", cap: RESP_CAP, why: `Amonio cuaternario desinfectante (asma ocupacional documentado): techo ${RESP_CAP}.` });
  if (SENSITISER_CLASSES.some(cs)) caps.push({ code: "sensitiser", cap: SENSITISER_CAP, why: `Sensibilizante de alta evidencia presente: techo ${SENSITISER_CAP} (no puede ser Excelente).` });
  if (cs("hydrocarbon_solvent")) caps.push({ code: "aspiration", cap: 59, why: "Destilado de petroleo (peligro por aspiracion H304): techo 59." });
  if (conf === "baja") caps.push({ code: "low_confidence", cap: 74, why: "Lista muy corta o casi toda generica (confianza baja): no alcanza 'Excelente'." });
  for (const c of caps) score = Math.min(score, c.cap);
  score = Math.max(0, Math.min(100, pyRound(score)));
  detail.sort((a, b) => b.points - a.points);
  for (const d of detail.slice(0, 4)) out.reasons.push(`-${fmtG(d.points)}: ${d.label} (${d.ingredient})`);
  for (const c of caps) out.reasons.push(c.why);
  if (!detail.length) out.reasons.push("No se detectan ingredientes de riesgo en la lista declarada.");
  if (claims.fosfatos_0) out.reasons.push("Declara 0% fosfatos.");
  if (product.nso) out.reasons.push(`Notificado ante INVIMA (NSO ${product.nso}).`);
  Object.assign(out, { score, band: bandOf(score), hazards: detail, confidence: conf, caps, parts: Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, pyRound(v, 1)])) });
  return out;
}

function flags(eff, allergens, sub, spray, plausible) {
  const has = (...cs) => cs.filter((c) => eff.has(c));
  const basis = plausible ? "ingredientes" : "nombre";
  const R = {};
  const decide = (key, avoid, caution, extra = null) => {
    let reasons = [], st;
    if (avoid.length) { st = "avoid"; reasons = avoid.map((c) => KB.classes[c].label); }
    else if (caution.length) { st = "caution"; reasons = caution.map((c) => KB.classes[c].label); }
    else st = plausible ? "ok" : "unknown";
    if (extra && extra.length) { reasons = reasons.concat(extra); if (st === "ok" || st === "unknown") st = "caution"; }
    R[key] = { status: st, reasons: reasons.slice(0, 5), basis };
  };
  const sprayx = spray ? ["Se aplica como aerosol/atomizador"] : [];
  decide("asthma", has("ammonia", "hypochlorite", "glutaraldehyde", "solvent_cmr", "naphthalene_pdcb"),
    has("quat_disinfectant", "enzyme", "propellant", "essential_oil", "monoethanolamine", "solvent_flammable", "glycol_ether", "pyrethroid", "hydrocarbon_solvent", "microorganism", "fragrance_generic", "fragrance_allergen", "corrosive_strong"), sprayx);
  const allergC = allergens.length ? ["fragrance_allergen"] : [];
  decide("eczema", has("isothiazolinone", "formaldehyde", "formaldehyde_releaser", "corrosive_strong", "glutaraldehyde", "fragrance_banned", "nonylphenol"),
    has("fragrance_generic", "essential_oil", "quat_disinfectant", "hypochlorite", "phenolic_biocide", "paraben_preservative", "optical_brightener", "enzyme", "preservative_unspecified", "surfactant_anionic", "ammonia", "corrosive_moderate").concat(allergC.filter((c) => eff.has(c) || allergens.length)), null);
  decide("pregnancy", has("solvent_cmr", "naphthalene_pdcb", "organophosphate_carbamate"), has("pyrethroid", "hydrocarbon_solvent", "ammonia", "hypochlorite", "formaldehyde", "propellant", "essential_oil"), sprayx);
  decide("children", has("corrosive_strong", "hydrocarbon_solvent", "organophosphate_carbamate", "naphthalene_pdcb"), has("hypochlorite", "pyrethroid", "ammonia", "quat_disinfectant", "oxidizer", "corrosive_moderate"),
    ["bleach", "drain", "disinfectant", "bathroom", "insecticide", "dish", "laundry"].includes(sub) ? ["Mantener fuera del alcance de ninos"] : null);
  decide("pets", has("pine_oil_phenol", "phenolic_biocide", "naphthalene_pdcb", "organophosphate_carbamate"), has("pyrethroid", "essential_oil", "quat_disinfectant", "hypochlorite", "hydrocarbon_solvent", "propellant", "ammonia"),
    eff.has("pyrethroid") ? ["Gatos y peces son especialmente sensibles a piretroides"] : null);
  R.contact_dermatitis = R.eczema;
  return R;
}
