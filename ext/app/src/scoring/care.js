// JS port of scoring/score_care.py (score_care-v1-2026-12-20).  Tables: care_data.json (tools/export_scoring_data.py), KB: care_kb.json.
import RAW from "./care_data.json" with { type: "json" };
import KBJ from "./care_kb.json" with { type: "json" };
import { pyRound, pyFixed, normAscii as norm, revive, htmlUnescape, pyStrip } from "./pyutil.js";

const D = revive(RAW);
export const VERSION = D.VERSION;
const BANDS = D.BANDS;
const { K_SCALE, DIMINISH, ALLERGEN_CAP, FRAG_FLOOR, WRONG_USE_BASE, WRONG_USE_SOFT, LIMITS, MARKER, TAIL, INCI_PAT, NSO_RX, CLASS_PRIORITY } = D;
const BENIGN = new Set(D.BENIGN);
const EXPO_LEAVE = 1.0, EXPO_RINSE = 0.4, EXPO_SWALLOW = 1.5, EXPO_CHILD = 1.5, EXPO_SPRAY = 1.3, EXPO_MAX = 3.0;
const CAP_LEGAL = 49, CAP_SHORT = 74, CAP_DEPIG = 24, MIN_TOKENS = 4, MIN_FULL = 6, TOOTHPASTE_BASE = 94.0, FLUORIDE_BONUS = 6.0, FLUORIDE_NOPPM = 3.0;
const pyStr = (x) => (Number.isInteger(x) ? x.toFixed(1) : String(x));

// ---- KB
const KB = (() => {
  const exact = new Map(), rx = [];
  for (const e of KBJ.entries) {
    for (const s of e.syn) { if (!exact.has(s)) exact.set(s, []); exact.get(s).push(e); }
    for (const r of e.rx || []) rx.push([new RegExp(r), e]);
  }
  return { version: KBJ.version, entries: KBJ.entries, exact, rx, by_id: Object.fromEntries(KBJ.entries.map((e) => [e.id, e])), sources: KBJ.sources };
})();

const rxc = new Map();
const has = (text, rx) => { let r = rxc.get(rx); if (!r) { r = new RegExp(rx); rxc.set(rx, r); } return r.test(text); };
const truthy = (o) => Boolean(o) && Object.keys(o).length > 0;

export function detectContext(product, ingNorm = "") {
  const name = norm(product.name), cat = norm(product.category), hay = `${name} | ${cat}`;
  const claims = Array.isArray(product.claims) ? norm(product.claims.join(" ")) : "";
  const ctx = { keys: new Set(), out_of_scope: null, form: null, child: false, baby: false, lightening: false };
  const keys = ctx.keys;
  const cleaningHit = has(hay, D.R_CLEAN);
  if (has(hay, D.R_PET) && !has(name, "bebe|baby|nino|humano|persona")) ctx.out_of_scope = "producto para mascotas (otro modelo)";
  else if (has(name, D.R_SUPP) || has(cat, "suplement|nutricion deportiva|vitaminas")) ctx.out_of_scope = "suplemento (otro modelo)";
  else if (has(cat, "medicamento|farmaco|medicin") && !has(hay, "crema|shampoo|jabon")) ctx.out_of_scope = "medicamento (fuera del alcance)";
  let sub = null;
  if (cleaningHit && !has(name, "(dental|bucal|corporal|capilar|facial|manos|shampoo|champu|desodorante|intim|bebe|piel)")) {
    sub = "cleaning";
    for (const [f, rx] of D.CLEAN_FORMS) if (has(name, rx)) { ctx.form = f; break; }
    ctx.form = ctx.form || "surface";
  } else if (has(hay, D.R_TOOTH)) sub = "toothpaste";
  else if (has(hay, D.R_MOUTH)) sub = "mouthwash";
  else if (has(hay, D.R_NAIL) && !has(name, "crema|aceite para cuticula|serum")) sub = "nail";
  else if ((has(hay, D.R_DYE) && !has(name, "shampoo|champu|acondicionador|mascarilla")) || has(name, "(tinte|tintura|coloracion) ") ||
    ((ingNorm.match(/(p-phenylenediamine|toluene-2,5-diamine|p-aminophenol|m-aminophenol|2-methylresorcinol|hydroxyethyl-p-phenylenediamine|p-fenilendiamina|toluen-2,5-diamina)/g) || []).length >= 1 &&
      !has(name, "shampoo|champu|crema|locion|gel|jabon|desodorante|serum|mascarilla|acondicionador|protector|aceite"))) sub = "hair_dye";
  else if (has(hay, D.R_SUN) && !has(cat, "maquillaje|makeup") && !has(name, "\\bbase\\b|corrector|polvo|labial|bb cream")) sub = "sunscreen";
  else if (has(hay, D.R_DEO)) sub = "deodorant";
  else if (has(hay, D.R_PERF) && !has(name, "shampoo|crema|locion corporal|gel de ducha|jabon|desodorante")) sub = "perfume";
  else if (has(name, D.R_STYLE + "|leave.?in|crema (para )?(peinar|pentear)|creme de pentear|sin enjuague") && !has(name, "shampoo|champu")) sub = "hair_styling";
  else if (has(hay, D.R_SHAM)) sub = "shampoo";
  else if (has(hay, D.R_INTIM)) sub = "intimate";
  else if (has(hay, D.R_MAKEUP) || has(cat, "maquillaje|makeup|cosmetic(s|os)")) sub = "makeup";
  else if (has(hay, D.R_COND) && !has(name, "crema (facial|corporal|de manos)|hidratante|serum facial")) sub = has(name, D.R_STYLE) ? "hair_styling" : "conditioner";
  else if (has(hay, D.R_SOAP)) sub = "soap_gel";
  else if (has(hay, D.R_CREAM)) sub = "face_body_cream";
  else sub = "other_care";
  ctx.baby = has(hay, D.R_BABY) && sub !== "cleaning";
  ctx.child = ctx.baby;
  ctx.form = ctx.form || sub;
  if (ctx.baby && ["shampoo", "conditioner", "hair_styling", "soap_gel", "face_body_cream", "other_care", "perfume", "sunscreen", "deodorant", "intimate"].includes(sub)) { ctx.form = sub; sub = "baby_care"; }
  const form = ctx.form;
  const rinseForms = ["shampoo", "soap_gel", "toothpaste", "mouthwash", "hair_dye"];
  let rinse;
  if (form === "conditioner" && !has(hay, D.R_RINSE_CONDITION)) rinse = true;
  else if (rinseForms.includes(form)) rinse = true;
  else if (form === "face_body_cream" && has(name, D.R_FACE_WASH)) rinse = true;
  else if (form === "intimate" && has(name, "jabon|gel|wash|limpiador")) rinse = true;
  else if (form === "cleaning" || sub === "cleaning") rinse = null;
  else rinse = false;
  if (sub === "cleaning") { keys.add("cleaning"); keys.add("household"); keys.add("rinse_off_c"); }
  else { keys.add("personal_care"); keys.add(rinse ? "rinse_off" : "leave_on"); }
  keys.add(form); keys.add(sub);
  if (sub === "baby_care") keys.add("baby");
  if (ctx.child) keys.add("baby");
  if (sub === "toothpaste" || sub === "mouthwash") keys.add("oral");
  if (has(name, D.R_LIP) && ["makeup", "face_body_cream", "baby_care", "other_care"].includes(sub)) { keys.add("lip"); keys.add("oral"); }
  if (has(hay, D.R_SPRAY) || has(norm(product.ingredients), "\\b(butane|isobutane|propane|dimethyl ether|hfc-152a|propano|butano)\\b")) keys.add("spray");
  if (has(name, D.R_POWDER) && ["makeup", "face_body_cream", "baby_care", "other_care", "sunscreen"].includes(sub)) { keys.add("powder"); if (has(name, D.R_FACE) || sub === "makeup") keys.add("face_powder"); }
  if (has(hay, D.R_NAPPY)) keys.add("nappy");
  if (has(hay, "\\b(spf|fps)\\s?\\d") || has(norm(product.name), "protector|bloqueador|sunscreen")) keys.add("spf_claim");
  if (has(name, D.R_FACE) && !has(name, "corporal|cuerpo|body")) keys.add("face");
  if (has(name, "(corporal|cuerpo|\\bbody\\b)") || (sub === "sunscreen" && keys.has("spray") && !keys.has("face"))) keys.add("body");
  for (const s of ["soap_gel:soap", "deodorant:deodorant", "makeup:makeup", "perfume:perfume", "hair_dye:hair_dye"]) { const [a, b] = s.split(":"); if (sub === a) keys.add(b); }
  ctx.lightening = has(hay, D.R_DEPIG) || has(claims, D.R_DEPIG);
  ctx.sub = sub; ctx.rinse = rinse;
  return ctx;
}

export function exposureFactor(ctx) {
  const k = ctx.keys;
  const base = ctx.sub === "cleaning" ? 0.4 : k.has("rinse_off") ? EXPO_RINSE : EXPO_LEAVE;
  let f = base; const parts = [base === 0.4 ? "rinse-off 0.4" : "leave-on 1.0"];
  if (k.has("oral")) { f *= EXPO_SWALLOW; parts.push("tragado x1.5"); }
  if (k.has("baby")) { f *= EXPO_CHILD; parts.push("niños x1.5"); }
  if (k.has("spray")) { f *= EXPO_SPRAY; parts.push("aerosol x1.3"); }
  return [Math.min(f, EXPO_MAX), parts];
}

function cleanText(t) {
  t = htmlUnescape(String(t ?? "")).replace(/<[^>]*>/g, " ");
  t = t.replace(/\r/g, " ").replace(/\n/g, " ").replace(/\u00a0/g, " ").replace(/•/g, ",").replace(/·/g, ",").split(" | ").join(",");
  return t.replace(/\s+/g, " ").trim();
}
const NW = "[^\\p{L}\\p{N}_]";
export function extractInci(raw) {
  let t = cleanText(raw);
  const meta = { marker: false, dropped: 0, pre_actives: [] };
  if (!t) return [[], meta];
  if (/\b(libres? de|free (of|from)|no contiene|livre de)\b/i.test(t)) t = t.replace(/\b(libres? de|libre de|free (of|from)|no contiene|sin|exento de|livre de|sem)\b[^.]{0,400}\.?/gi, " ");
  const ms = [...t.matchAll(new RegExp(MARKER.source, "gi"))];
  if (ms.length) {
    for (const m of ms) {
      const seg = t.slice(m.index + m[0].length);
      if ((seg.match(/,/g) || []).length >= 3 || ms.length === 1) {
        const pre = t.slice(0, m.index);
        if (pre.includes("%") && pre.length < 260) meta.pre_actives = pre.split(/[,;]/).filter((x) => x.includes("%"));
        t = seg; meta.marker = true; break;
      }
    }
  }
  const tm = TAIL.exec(t);
  if (tm && tm.index > 15) t = t.slice(0, tm.index);
  if ((t.match(/,/g) || []).length < 3) { t = t.replace(/\s[.\u2022\u00b7\-\u2013]\s/g, ","); t = t.replace(/\s{2,}/g, ","); }
  t = t.replace(/\s*[(\[]\s*(and|y|et|e)\s*[)\]]\s*/gi, ", ");
  const parts = t.split(/[,;]/);
  const toks = [], seen = new Set();
  for (let p of [...parts, ...meta.pre_actives]) {
    p = pyStrip(p, " .:-–_*\"'[]");
    p = p.replace(new RegExp("^" + NW + "+", "u"), "");
    p = p.replace(new RegExp("[^\\p{L}\\p{N}_%)]+$", "u"), "");
    if ((p.match(/\(/g) || []).length < (p.match(/\)/g) || []).length) p = p.replace(/\)+$/, "");
    if (!p) continue;
    const nWords = p.split(/\s+/).filter(Boolean).length;
    if (p.length > 80 || nWords > 9) { meta.dropped++; continue; }
    let pct = null;
    const m = /(\d+(?:[.,]\d+)?)\s*%/.exec(p);
    if (m) {
      const f = parseFloat(m[1].replace(",", ".")); pct = Number.isNaN(f) ? null : f;
      p = pyStrip(p.replace(/\(?\d+(?:[.,]\d+)?\s*%\)?/g, ""), " :-");
    }
    let n = norm(p);
    n = n.replace(/^(and|y|e|\+)\s+/, "");
    n = pyStrip(n.replace(/["']/g, ""), " .");
    if (n.length < 2 || seen.has(n)) continue;
    seen.add(n);
    toks.push({ raw: p, norm: n, pct });
  }
  return [toks, meta];
}
export const inciLike = (n) => BENIGN.has(n) || (INCI_PAT.test(n) && n.split(/\s+/).filter(Boolean).length <= 7);

export function matchToken(tok, kb = KB) {
  const n = tok.norm;
  const stripped = n.replace(/\s*\([^)]*\)/g, "").trim();
  const inner = [...n.matchAll(/\(([^)]*)\)/g)].map((m) => m[1]);
  const cands = [n, stripped, ...inner.map((x) => x.trim()), n.replace("(", "").replace(")", ""), n.split(" - ").join(""), n.split(" - ").join("-")];
  if (n.includes("/")) cands.push(...n.split("/").map((x) => x.trim()));
  const hits = [], ids = new Set();
  for (const c of cands) for (const e of kb.exact.get(c) || []) if (!ids.has(e.id)) { ids.add(e.id); hits.push([e, c === n || c === stripped ? 0.95 : 0.85]); }
  if (!hits.length) for (const [rx, e] of kb.rx) if (rx.test(stripped) || rx.test(n)) if (!ids.has(e.id)) { ids.add(e.id); hits.push([e, 0.8]); }
  if (!hits.length && /\s(and|y|e|et)\s/.test(n)) {
    for (let part of n.split(/\s(?:and|y|e|et)\s/)) {
      part = part.trim();
      if (part.length < 4) continue;
      for (const e of kb.exact.get(part) || []) if (!ids.has(e.id)) { ids.add(e.id); hits.push([e, 0.8]); }
      for (const [rx, e] of kb.rx) if (!ids.has(e.id) && rx.test(part)) { ids.add(e.id); hits.push([e, 0.75]); }
    }
  }
  return hits;
}

function ctxMult(entry, keys) {
  const c = entry.ctx || {};
  if (!Object.keys(c).length) return 1.0;
  let m = 1.0, seen = false;
  for (const [k, v] of Object.entries(c)) { if (k === "_default") continue; if (keys.has(k)) { m *= v; seen = true; } }
  if (!seen && "_default" in c) m *= c._default;
  return m;
}
const cond = (spec, keys) => spec.split("&").every((p) => keys.has(p));
function rules(entry, keys) {
  const out = [];
  for (const r of entry.rules || []) {
    const eff = r.effect;
    if (eff === "prohibited") out.push(r);
    else if (eff === "restricted_if") { if (r.if.some((x) => cond(x, keys))) out.push(r); }
    else if (eff === "restricted_unless") {
      let ok = false;
      for (const a of r.allowed) if (keys.has(a) && !(a === "deodorant" && keys.has("spray"))) ok = true;
      if (keys.has("personal_care") && !ok) out.push(r);
    } else if (eff === "dated_ban_if") { if (r.if.some((x) => cond(x, keys))) out.push(r); }
    else if (eff === "dated_ban") out.push(r);
  }
  return out;
}

export function registration(product) {
  let est = product.invima_estado; const inv = product.invima;
  if (!est && inv && typeof inv === "object" && !Array.isArray(inv)) est = inv.estado;
  const text = `${product.name || ""} ${product.ingredients || ""} ${product.description || ""}`;
  const m = NSO_RX.exec(text);
  if (est) {
    const e = norm(est);
    if (e.startsWith("vigente")) return { status: "vigente", code: m ? m[0] : null, label: "Notificado ante INVIMA (vigente)" };
    return { status: e.includes("vencid") ? "vencido" : "otro", code: m ? m[0] : null, label: `Notificación INVIMA ${String(est).toLowerCase()}` };
  }
  if (m) return { status: "codigo_en_texto", code: m[0], label: "Código NSO visible en el texto (no verificado en INVIMA)" };
  return { status: "no_visible", code: null, label: "sin notificación INVIMA visible" };
}

export function fluoridePpm(text) {
  const t = norm(text); let best = null;
  for (const m of t.matchAll(/(\d{3,4}(?:[.,]\d{3})?)\s*ppm/g)) {
    const v = parseInt(m[1].replace(/,/g, "").replace(/\./g, ""), 10);
    if (v >= 100 && v <= 6000) best = Math.max(best || 0, v);
  }
  let m = /(0[.,]\d{1,3})\s*%\s*(?:de\s*)?(?:f\b|fluor|fluoride|fluoruro)/.exec(t);
  if (m) best = Math.max(best || 0, pyRound(parseFloat(m[1].replace(",", ".")) * 10000));
  m = /(0[.,]\d{1,3})\s*%\s*(?:sodium monofluorophosphate|mfp|monofluorofosfato)/.exec(t);
  if (m) best = Math.max(best || 0, pyRound(parseFloat(m[1].replace(",", ".")) * 10000 * 0.1319));
  return best;
}
export function spfInfo(text) {
  const t = norm(text);
  const m = /\b(?:spf|fps|fp)\s?[-:]?\s?(\d{1,3})\s?\+?/.exec(t);
  return [m ? parseInt(m[1], 10) : null, /(uva|pa\+|amplio espectro|broad spectrum|uva circle|espectro amplio|protecao uva|proteccion uva)/.test(t)];
}
const bandOf = (s) => { for (const [lim, n] of BANDS) if (s >= lim) return n; return "Malo"; };
const primaryClass = (cls) => { for (const c of CLASS_PRIORITY) if (cls.includes(c)) return c; return cls[0]; };
const srcUrls = (entry, kb) => (entry.src || []).map((s) => (s in kb.sources ? kb.sources[s] : s));

export function scoreCare(product) {
  product = product || {};
  const kb = KB;
  const reasons = [], caps = [], benefits = [], hazards = [], pflags = [], notes = [];
  const ingNorm = norm(cleanText(product.ingredients || product.ingredients_text || ""));
  const ctx = detectContext(product, ingNorm);
  const keys = ctx.keys, sub = ctx.sub;
  const reg = registration(product);
  const base = { score: null, band: "Sin datos", subcategory: sub, form: ctx.form, exposure: null, hazards, ingredient_notes: notes, personal_flags: pflags, benefits, registration: reg, reasons,
    confidence: 0.0, caps, n_ingredients: 0, n_recognized: 0, version: VERSION, kb_version: kb.version };
  if (ctx.out_of_scope) { reasons.push("Sin puntaje: " + ctx.out_of_scope + "."); base.subcategory = "fuera_de_alcance"; return base; }
  const raw = product.ingredients || product.ingredients_text || "";
  const [toks, meta] = extractInci(raw);
  const matched = toks.map((t) => [t, matchToken(t, kb)]);
  const nRecog = matched.filter(([t, hs]) => hs.length || inciLike(t.norm)).length;
  base.n_ingredients = toks.length; base.n_recognized = nRecog;
  if (!toks.length || nRecog < MIN_TOKENS || nRecog / Math.max(toks.length, 1) < 0.4) {
    reasons.push(`Sin datos: no hay lista INCI utilizable (${nRecog} ingredientes reconocidos). No se muestra puntaje de color.`);
    if (reg.status === "no_visible" && ctx.lightening) reasons.push("Producto aclarante sin notificación INVIMA visible: patrón de fraude conocido (mercurio, esteroides, hidroquinona).");
    return base;
  }
  const nBase = toks.filter((t) => BENIGN.has(t.norm) || /^(aqua|water|agua|eau)/.test(t.norm)).length;
  const nHazPro = matched.reduce((a, [, hs]) => a + hs.filter(([e]) => e.cls.includes("prohibited_eu") || e.cls.includes("cmr")).length, 0);
  if (nBase === 0 && nHazPro >= 3) { reasons.push("Sin datos: el texto parece una lista de 'libre de…' (declaraciones sin ingredientes reales), no una lista INCI."); return base; }
  const [expo, expoParts] = exposureFactor(ctx);
  base.exposure = { factor: pyRound(expo, 2), parts: expoParts };
  const pens = [], allergenRaw = [];
  let fragrancePresent = false; const allergenNames = [];
  let capLegal = false, microplasticHit = false, hasFluoride = false;
  const foodHits = [], comedo = [], uvFilters = [], mineralUv = [], mixWarn = [];
  const seenHazard = new Set();
  for (const [tok, hs] of matched) {
    for (const [e, conf] of hs) {
      const eid = e.id;
      if (seenHazard.has(eid)) continue;
      seenHazard.add(eid);
      const cls = e.cls, note = e.note || "", mult = ctxMult(e, keys);
      const confH = conf * (e.verified === "memory-unverified" ? 0.85 : 1.0);
      const trig = rules(e, keys);
      let ruleTxt = null, ruleCap = false, rulePen = null;
      for (const r of trig) {
        if (r.effect === "prohibited") { ruleTxt = e.why_es; ruleCap = true; rulePen = 30.0; break; }
        if (r.effect === "restricted_if" || r.effect === "restricted_unless") { ruleTxt = r.why; ruleCap = Boolean(r.cap); rulePen = ruleCap ? WRONG_USE_BASE : WRONG_USE_SOFT; break; }
        if (r.effect === "dated_ban_if" || r.effect === "dated_ban") { ruleTxt = r.why || e.why_es; ruleCap = false; rulePen = Math.max(e.sev, 3.0); }
      }
      const eu = e.eu || {};
      const h = { inci: tok.raw, kb_id: eid, canonical: e.inci, class_: null, classes: cls, why: e.why_es, source: srcUrls(e, kb), confidence: pyRound(confH, 2), penalty: 0.0,
        eu_limit: eu.limit || eu.reach || eu.note || null, limit_context: truthy(e.eu), rule: ruleTxt, verified: e.verified, evidence: e.evidence, status: e.status };
      if (tok.pct !== null && tok.pct !== undefined && eid in LIMITS && tok.pct > LIMITS[eid]) {
        h.rule = `Concentración declarada ${pyFixed(tok.pct, 2)} % supera el límite UE (${pyStr(LIMITS[eid])} %).`;
        rulePen = WRONG_USE_BASE; ruleCap = true; ruleTxt = h.rule;
      }
      if (note === "fluoride") hasFluoride = true;
      if (note === "uva_filter") uvFilters.push(["UVA", e.inci]);
      if (note === "mineral_uv") mineralUv.push(e.inci);
      if (note.startsWith("food_allergen:")) foodHits.push([note.split(":")[1], tok.raw]);
      if (note === "comedogenic") comedo.push(tok.raw);
      if (note.startsWith("mix_warning")) mixWarn.push(note.split(":")[1]);
      if (cls.includes("microplastic")) microplasticHit = true;
      if (cls.includes("allergen_fragrance") && e.id.startsWith("frag_")) allergenNames.push([tok.raw, e]);
      if (e.id === "fragrance_generic") fragrancePresent = true;
      if (e.id.includes("uv") || ["bp3", "octocrylene", "emhc", "avobenzone", "homosalate", "ethylhexyl_salicylate", "dhhb", "benzophenone_other"].includes(eid)) uvFilters.push(["UV", e.inci]);
      let pen, fact;
      if (rulePen !== null && ruleTxt) {
        pen = rulePen; fact = true;
        h.class_ = trig.some((r) => r.effect === "prohibited") ? "prohibited_eu" : (ruleCap || cls.includes("restricted_use") ? "restricted_use" : cls[0]);
        if (ruleCap) capLegal = true;
        if (e.status === "prohibited_eu_dated" || trig.some((r) => r.effect === "dated_ban_if" || r.effect === "dated_ban")) {
          h.class_ = "restricted_use"; fact = false; pen = Math.max(e.sev, 3.0) * mult * expo;
        }
      } else {
        const sev = primaryClass(cls) !== "info" ? e.sev : 0.0;
        pen = sev * mult; fact = false;
        if (e.id.startsWith("frag_")) { allergenRaw.push([h, pen]); continue; }
        pen *= expo;
        h.class_ = primaryClass(cls);
      }
      h.penalty = pyRound(pen, 2);
      if (h.class_ === null) h.class_ = primaryClass(cls);
      if (pen > 0 || h.class_ !== "info") {
        if (pen > 0 || h.class_ === "prohibited_eu" || h.class_ === "restricted_use") hazards.push(h); else notes.push(h);
      } else if (truthy(e.eu)) notes.push(h);
      if (pen > 0) pens.push([pen, fact]);
      const pat = e.patch, pers = e.personal || {};
      if (pat && e.id !== "fragrance_generic" && !e.id.startsWith("frag_")) {
        pflags.push({ profile: "contact_allergy", level: ruleCap && keys.has("leave_on") ? "avoid" : "caution", inci: tok.raw, prevalence_pct: pat.pct ?? null, basis: pat.what ?? null, source: pat.src ?? null,
          why: pat.pct ? "Alérgeno de contacto frecuente en pruebas de parche." : "Alérgeno de contacto conocido." });
      } else if (cls.some((c) => c === "allergen_preservative" || c === "sensitizer")) {
        pflags.push({ profile: "contact_allergy", level: "caution", inci: tok.raw, prevalence_pct: null, basis: "sensibilizante conocido (sin cifra de prevalencia verificada)", source: null, why: e.why_es });
      }
      if (pers.pregnancy) pflags.push({ profile: "pregnancy", level: pers.pregnancy, inci: tok.raw, prevalence_pct: null, basis: "vitamina A tópica", source: "reg2024_996", why: "Vitamina A (retinoides): la UE exige el aviso de ingesta diaria; en embarazo consulte a su médico." });
      if (["sls", "alcohol_denat", "propylene_glycol", "lanolin"].includes(eid)) pflags.push({ profile: "eczema_sensitive_skin", level: "caution", inci: tok.raw, prevalence_pct: null, basis: "irritante / sensibilizante frecuente", source: null, why: e.why_es });
    }
  }
  if (fragrancePresent && !allergenRaw.length && !keys.has("toothpaste")) {
    const fm = ctxMult(kb.by_id.fragrance_generic, keys) * ctxMult(kb.by_id.frag_linalool, keys);
    if (fm > 0) {
      pens.push([FRAG_FLOOR * fm * expo, false]);
      notes.push({ inci: "fragancia/parfum", kb_id: "fragrance_generic", canonical: "Parfum", class_: "allergen_fragrance", classes: ["allergen_fragrance"],
        why: "Fragancia sin alérgenos declarados: se aplica un piso pequeño para no premiar listas vagas (regla: sin premio por INCI corto o vago).", source: [], confidence: 0.7,
        penalty: pyRound(FRAG_FLOOR * fm * expo, 2), eu_limit: null, limit_context: false, rule: null, verified: "design", evidence: "design", status: "info" });
    }
  }
  if (allergenRaw.length) {
    const sumRaw = allergenRaw.reduce((a, [, p]) => a + p, 0);
    let tot = sumRaw;
    if (fragrancePresent) tot = Math.max(tot, FRAG_FLOOR);
    let scale = tot > 0 ? Math.min(1.0, ALLERGEN_CAP / tot) : 1.0;
    if (fragrancePresent && sumRaw < FRAG_FLOOR) scale = FRAG_FLOOR / sumRaw;
    for (const [h, p] of allergenRaw) {
      const pen = p * scale * expo;
      h.penalty = pyRound(pen, 2); h.class_ = "allergen_fragrance";
      if (pen > 0) pens.push([pen, false]);
      hazards.push(h);
    }
  }
  if (allergenNames.length) {
    const names = [...new Set(allergenNames.map(([n]) => n))].sort().slice(0, 6).join(", ");
    const pfPct = Math.max(...allergenNames.map(([, e]) => (e.patch || {}).pct || 0), 0);
    pflags.push({ profile: "sensitive_skin", level: "caution", inci: `alérgenos de fragancia (${allergenNames.length}): ${names}`, prevalence_pct: pfPct || null,
      basis: "mezcla de fragancias I 8,7 % (NACDG 2023-24); lista UE de 81 alérgenos", source: "nacdg_2023_24",
      why: `Contiene ${allergenNames.length} alérgenos de fragancia de declaración obligatoria en la UE; solo relevante para piel sensible o alérgica.` });
  }
  if (fragrancePresent || allergenNames.length) pflags.push({ profile: "fragrance_free", level: "avoid", inci: fragrancePresent ? "fragancia/parfum" : "alérgenos de fragancia", prevalence_pct: null, basis: "preferencia sin fragancia", source: null, why: "Contiene fragancia." });
  if (comedo.length) pflags.push({ profile: "acne_prone", level: "info", inci: comedo.slice(0, 4).join(", "), prevalence_pct: null, basis: "comedogenicidad (modelo de conejo; evidencia humana inconsistente)", source: "jaad_comedo", why: "Informativo: ingrediente con alta calificación comedogénica en el modelo animal; no se usa para puntuar." });
  for (const [fa, nm] of foodHits) pflags.push({ profile: "food_allergy:" + fa, level: "info", inci: nm, prevalence_pct: null, basis: "ingrediente de origen alimentario", source: null, why: "Ingrediente de origen alimentario (informativo para alergia alimentaria)." });
  if (keys.has("baby") && (fragrancePresent || allergenNames.length)) pflags.push({ profile: "children", level: "caution", inci: "fragancia en producto infantil", prevalence_pct: null, basis: "Kemiluppen: perfume + extractos alergénicos peor en productos infantiles", source: "kemiluppen", why: "Fragancia en producto para niños: se pondera x2 en la puntuación general." });

  const facts = pens.filter(([, f]) => f).map(([p]) => p).sort((a, b) => b - a);
  const risks = pens.filter(([, f]) => !f).map(([p]) => p).sort((a, b) => b - a);
  const total = facts.reduce((a, b) => a + b, 0) + K_SCALE * risks.reduce((a, p, k) => a + p * DIMINISH ** k, 0);
  let score = (sub === "toothpaste" ? TOOTHPASTE_BASE : 100.0) - total;
  const ftext = `${product.name || ""} ${raw} ${Array.isArray(product.claims) ? product.claims.join(" ") : ""}`;
  if (sub === "toothpaste") {
    const ppm = fluoridePpm(ftext);
    if (hasFluoride && ppm && ppm >= 1000) {
      score += FLUORIDE_BONUS;
      const lo = ppm <= 1500 ? "1000-1500 ppm" : "más de 1500 ppm (sobre el máx. UE de 1500 ppm de F)";
      benefits.push({ kind: "fluoruro", ppm, note: `Fluoruro declarado ${ppm} ppm: ${lo} (≥1000 ppm previene caries; 1350-1500 ppm para ≥7 años).` });
      if (ppm > 1500) benefits[benefits.length - 1].warning = true;
    } else if (hasFluoride && ppm) { score += FLUORIDE_NOPPM; benefits.push({ kind: "fluoruro", ppm, note: `Contiene fluoruro pero solo ${ppm} ppm (< 1000 ppm): beneficio anticaries limitado.` }); }
    else if (hasFluoride) { score += FLUORIDE_NOPPM; benefits.push({ kind: "fluoruro", ppm: null, note: "Contiene fluoruro; ppm no declarado (beneficio completo requiere ≥ 1000 ppm)." }); }
    else { benefits.push({ kind: "sin_fluoruro", ppm: null, note: "Sin fluoruro identificable: no se puede esperar efecto anticaries." }); reasons.push("Dentífrico sin fluoruro identificable (el beneficio anticaries requiere ≥ 1000 ppm)."); }
  }
  if (sub === "sunscreen" || keys.has("sunscreen") || has(norm(product.name), D.R_SUN)) {
    const [spf, uva] = spfInfo(ftext);
    if (spf || uva) benefits.push({ kind: "spf", spf, uva, note: `Declara SPF ${spf || "?"}${uva ? " y protección UVA" : ""} (información; no cambia el puntaje).` });
    if (sub === "sunscreen" && !uvFilters.length && !mineralUv.length) reasons.push("No se identifica ningún filtro UV en la lista: puede estar incompleta.");
  }
  if (keys.has("deodorant") && hazards.some((h) => h.kb_id === "aluminium_salts")) benefits.push({ kind: "aviso", note: "Contiene sales de aluminio (antitranspirante): aviso informativo; SCCS las considera seguras dentro de los límites." });
  if (microplasticHit) {
    const dd = keys.has("rinse_off") ? "16 oct 2027" : (keys.has("leave_on") && !keys.has("makeup") ? "16 oct 2029" : "16 oct 2035");
    benefits.push({ kind: "microplasticos", note: `Posible microplástico sintético (INCI no permite confirmarlo). Reg. UE 2023/2055: prohibido en este tipo de producto desde ${dd} (nota informativa).` });
  }
  for (const mw of [...new Set(mixWarn)].sort()) benefits.push({ kind: "advertencia_mezcla", note: `Producto con ${mw === "bleach" ? "cloro" : "ácido"}: nunca mezclar con amoníaco ni con otros limpiadores ácidos (libera gases tóxicos).` });
  score = Math.max(0.0, Math.min(100.0, score));
  if (capLegal && score > CAP_LEGAL) { score = CAP_LEGAL; caps.push("legal<=49"); }
  if (toks.length < MIN_FULL && score > CAP_SHORT) { score = CAP_SHORT; caps.push("lista_corta<=74"); reasons.push(`Lista de solo ${toks.length} ingredientes: no se puede asegurar que esté completa; no alcanza 'Excelente'.`); }
  if (ctx.lightening && ["no_visible", "vencido", "otro"].includes(reg.status) && hazards.some((h) => ["hydroquinone", "mercury", "kojic"].includes(h.kb_id))) {
    score = Math.min(score, CAP_DEPIG); caps.push("aclarante_sin_notificacion<=24");
    reasons.push("Producto aclarante con ingrediente restringido y sin notificación INVIMA vigente visible (patrón de fraude conocido).");
  } else if (ctx.lightening && reg.status === "no_visible") reasons.push("Producto aclarante sin notificación INVIMA visible: verifique el código NSO antes de usar.");
  score = pyRound(score);
  reasons.unshift(`Exposición ${pyStr(pyRound(expo, 2))} (${expoParts.join(", ")}).`);
  for (const h of hazards.filter((h) => h.class_ === "prohibited_eu")) reasons.push(`Prohibido en la UE: ${h.canonical}.`);
  for (const h of hazards.filter((h) => h.class_ === "restricted_use" && h.rule)) reasons.push(`Uso restringido: ${h.canonical} — ${h.rule}`);
  const top = hazards.filter((h) => h.penalty > 0 && h.class_ !== "prohibited_eu").sort((a, b) => b.penalty - a.penalty).slice(0, 3);
  if (top.length) reasons.push("Mayores aportes: " + top.map((h) => `${h.canonical} (${h.class_}, -${pyFixed(h.penalty, 1)})`).join("; ") + ".");
  if (allergenNames.length) reasons.push(`${allergenNames.length} alérgenos de fragancia declarados (aviso solo para piel sensible).`);
  if (!hazards.length) reasons.push(`No se identificaron ingredientes de preocupación en la base de conocimiento (no equivale a 'seguro': lista ${toks.length} ingredientes, ${nRecog} reconocidos).`);
  if (reg.status === "no_visible") reasons.push("Registro: " + reg.label + " (la base INVIMA enlazada es parcial; no se penaliza).");
  else reasons.push("Registro: " + reg.label + ".");
  const cov = nRecog / Math.max(toks.length, 1);
  let conf = 0.55 * cov + 0.3 * Math.min(1.0, toks.length / 15.0) + 0.15 * (sub === "other_care" ? 0.0 : 1.0);
  if (meta.dropped > 3) conf -= 0.1;
  conf = Math.max(0.05, Math.min(1.0, conf));
  hazards.sort((a, b) => (Number(b.class_ === "prohibited_eu") - Number(a.class_ === "prohibited_eu")) || (b.penalty - a.penalty));
  const lv = { avoid: 0, caution: 1, info: 2 };
  pflags.sort((a, b) => (-(a.prevalence_pct || 0) + (b.prevalence_pct || 0)) || ((lv[a.level] ?? 3) - (lv[b.level] ?? 3)));
  for (const h of [...hazards, ...notes]) { h.class = h.class_; delete h.class_; }
  Object.assign(base, { score, band: bandOf(score), confidence: pyRound(conf, 2) });
  return base;
}
