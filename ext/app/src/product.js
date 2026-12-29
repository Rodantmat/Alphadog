import { urlHash } from "./photo.js";
import { notFound, bad, json } from "./lib/http.js";
import { normalizeOffNutrition } from "./scoring/index.js";
import { scoreProduct, verdictFor } from "./scoring/index.js";
import { applyProfile } from "./fit.js";
import { buildPriceBlock, PRICE_RULES } from "./price.js";
import { buildSeals } from "./seals.js";
import { parsePgArray } from "./lib/db.js";
import { buildWhy, whyStatus } from "./why.js";
import { recordGap } from "./scanmiss.js";

/** Valid GTIN (8/12/13/14) check digit. */
export function gtinValid(d) {
  if (!/^\d{8}$|^\d{12,14}$/.test(d)) return false;
  const digits = d.split("").map(Number), check = digits.pop();
  let sum = 0;
  digits.reverse().forEach((n, i) => { sum += n * (i % 2 === 0 ? 3 : 1); });
  return (10 - (sum % 10)) % 10 === check;
}
/** DB keys are 13-digit EANs (UPC-A padded with 0) or 8-digit EAN-8. */
export function eanCandidates(raw) {
  const d = String(raw).replace(/\D/g, "");
  const out = new Set([d]);
  if (d.length === 14 && d.startsWith("0")) out.add(d.slice(1));
  if (d.length === 12) out.add("0" + d);
  if (d.length < 13 && d.length !== 8) out.add(d.padStart(13, "0"));
  return [...out];
}

export function imgChain(p) {
  // Each picture is tried from our own storage first (R2), then from the store's link.
  const urls = [p.img1, p.img2, p.img3].flatMap((u, i) => (u ? [`/photo/${p.ean}/${i + 1}?v=${urlHash(u)}`, u] : []));
  return { fallbacks: urls, thumb: p.img_r2 ? `/thumb/${p.img_r2}` : null };
}

const ALERT_SEV = (kind) => {
  const k = String(kind || "").toLowerCase();
  if (k.includes("fraud")) return "fraud";
  if (k.includes("retiro") || k.includes("alterad") || k.includes("recall")) return "recall";
  return "noncompliance";
};

export function splitIngredients(text) {
  if (!text) return [];
  return String(text).replace(/\s+/g, " ").split(/[,;](?![^(]*\))/).map((s) => s.trim()).filter((s) => s.length > 1).slice(0, 80);
}

/** Owner rule: a nutrition table marked suspect is hidden (not shown, not scored) until validated; the DB value is kept. */
export function hideSuspect(p) {
  return p?.nutrition?.quality === "suspect" ? { ...p, nutrition: null } : p;
}

export async function loadProduct(sql, eanRaw) {
  const cands = eanCandidates(eanRaw);
  const [p] = await sql`select ean, name, brand, quantity, category, ingredients, nutrition, to_jsonb(seals) as seals, to_jsonb(allergens) as allergens,
      img1, img2, img3, img_r2, n_sources, updated_at from cpdb.products where ean in (select unnest(string_to_array(${cands.join(",")}, ','))) limit 1`;
  return hideSuspect(p) || null;
}

export async function fetchProductBundle(sql, p) {
  const [fl, sf, listings, hist, alerts] = await Promise.all([
    sql`select domain, has_ingredients, claims, flags, version from cpdb.product_flags where ean = ${p.ean}`,
    sql`select to_jsonb(sellos) as sellos, kcal, is_liquid from cpdb.seals_final where ean = ${p.ean}`,
    sql`select source, price_cop, link, seller, crawled_at from cpdb.listings where ean = ${p.ean} and price_cop > 0 order by crawled_at desc limit 200`,
    sql`select (current_date - min(first_seen))::int as history_days from cpdb.price_obs where ean = ${p.ean}
      and price_cop >= ${PRICE_RULES.min_cop} and source !~ ${PRICE_RULES.foreign_suffix} and source <> all(string_to_array(${[...PRICE_RULES.foreign_sources, ...PRICE_RULES.closed_sources].join(",")}, ','))`,
    sql`select a.title, a.alert_date, a.kind, a.pdf_url, a.url from cpdb.alert_matches m join cpdb.invima_alerts a on a.url = m.url where m.ean = ${p.ean} order by a.alert_date desc limit 5`,
  ]);
  return { flags: fl[0] || null, seals: sf[0] || null, listings, history: hist[0] || {}, alerts };
}

const asArr = (v) => (Array.isArray(v) ? v : parsePgArray(v));

/** Strip web residue (tags, escaped tags, entities) that crawlers left in ingredient text. */
export function cleanIngredientText(t) {
  if (t === null || t === undefined) return t;
  return String(t).replace(/&lt;\/?[a-zA-Z][^&]{0,30}&gt;/g, " ").replace(/<\/?[a-zA-Z][^>]{0,40}>/g, " ").replace(/&nbsp;/g, " ").replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'").replace(/&amp;/g, "&").replace(/&lt;|&gt;/g, " ").replace(/\s+/g, " ").trim();
}

/** "Rosquillas ... X 36g" -> "36 g": the app takes the size out of the name and shows it on its own. Packs ("6 x 40 g") and two sizes stay out. */
export function sizeFromName(name) {
  const m = [...String(name || "").matchAll(/(?<![\d.,])(\d+(?:[.,]\d+)?)\s?(kg|grs|gr|g|gramos|ml|cc|lt|litros?|l)\b/gi)];
  if (m.length !== 1 || /\d\s*(?:x|un|und|unds|unidades|u)\b/i.test(name)) return null;
  const u = m[0][2].toLowerCase();
  return `${m[0][1]} ${u === "kg" ? "kg" : /^g/.test(u) ? "g" : u === "ml" || u === "cc" ? "ml" : "L"}`;
}

export function buildProductResponse(p, bundle, { profile = null, healthConsent = false, now = Date.now() } = {}) {
  const domain = bundle.flags?.domain || "food";
  p = { ...p, ingredients: cleanIngredientText(p.ingredients) };
  const score = scoreProduct({ ...p, ingredients: p.ingredients }, domain);
  const rawFlags = bundle.flags?.flags || {};
  // the human diet / allergy / condition profile does not apply to pet food (a person's allergy says nothing about the animal)
  const fit = profile && score.model !== "pet" ? applyProfile(rawFlags, profile, { healthConsent, ingredients: p.ingredients }) : null;
  const per100 = normalizeOffNutrition(p)?.nutrition?.per_100 || {};
  const hasNutrition = score.model === "food" && score.score !== null;
  const price = buildPriceBlock(bundle.listings, p.quantity, bundle.history, now);
  const sealsBlock = buildSeals({ printed: asArr(p.seals).length ? asArr(p.seals) : null, computed: bundle.seals?.sellos ? asArr(bundle.seals.sellos) : score.seals, hasNutrition });
  const verdict = verdictFor(score, fit);
  const source = p.nutrition?.source || null;
  const status = whyStatus(score);
  const reference = source === "usda_reference";   // plain food without a table: public reference values, never "del empaque"
  const confidenceLabel = reference && score.score !== null ? "Valor de referencia (USDA), no es de la etiqueta" : score.score === null ? (score.band === "Informacion" ? "Información de referencia" : "Sin datos") : score.model === "pet" ? (score.confidence >= 0.7 ? "Basado en ingredientes y análisis garantizado" : "Basado en la lista de ingredientes") : score.confidence >= 0.8 ? (score.model === "food" ? "Basado en ingredientes y tabla nutricional del empaque" : "Basado en la lista de ingredientes del empaque")
    : score.confidence >= 0.5 ? "Datos incompletos" : "Dato estimado";
  // data-quality block: what the score rests on and what is missing (a missing value is "no listado", never 0)
  const missing = [];
  if (!p.ingredients) missing.push("ingredientes");
  if (score.model === "food" && !Object.keys(per100).length) missing.push("tabla nutricional");
  if (status === "unrated" && score.model === "food" && !missing.length) missing.push("datos de la tabla nutricional");
  const dataQuality = { level: score.score === null ? "sin_datos" : score.confidence >= 0.8 ? "alta" : score.confidence >= 0.5 ? "media" : "baja", missing, updated_at: p.updated_at ?? null,
    can_contribute: missing.length > 0 && status !== "not_applicable" && status !== "info" };
  const disclaimer = score.model === "pet" ? "Información de la etiqueta; no reemplaza a tu veterinario. Es una opinión informativa y otras apps pueden calificar distinto."
    : score.band === "Informacion" ? "Información de referencia; no reemplaza la consulta con tu médico o farmacéutico. Verifica el registro en INVIMA."
    : reference ? (p.nutrition?.basis === "100ml" ? "Valores de la bebida preparada solo con agua, sin azúcar ni leche. " : "") + "Alimento sin tabla propia en nuestros datos: usamos valores de referencia públicos (USDA FoodData Central) para ese alimento natural; los de esta marca pueden variar. No reemplaza el consejo médico."
    : "Información del empaque y fuentes públicas; no reemplaza el consejo médico. Es una opinión informativa y otras apps pueden calificar distinto. Si tienes alergia severa, confirma siempre en la etiqueta.";
  const alerts = (bundle.alerts || []).map((a) => {
    const ageDays = Math.floor((now - new Date(a.alert_date).getTime()) / 86400000);
    return { title: a.title, date: a.alert_date, kind: a.kind, severity: ALERT_SEV(a.kind), pdf: a.pdf_url, url: a.url, learn_more_only: ageDays > 730 };
  });
  return {
    found: true,
    product: { ean: p.ean, name: p.name, brand: p.brand, quantity: p.quantity || sizeFromName(p.name), category: p.category, domain, image: imgChain(p), data_source: source, updated_at: p.updated_at },
    score: { value: score.score, band: score.band, nutri_class: score.nutri_class, parts: score.parts, caps: score.caps, who_gate: score.who_gate, confidence: score.confidence,
      confidence_label: confidenceLabel, model: score.model, version: score.version, reasons: score.reasons.slice(0, 12), detail: score.detail ?? null },
    verdict,
    personal: fit,
    why: buildWhy(score, { per100, missing }),
    flags: { version: bundle.flags?.version || null, has_ingredients: bundle.flags?.has_ingredients ?? null, claims: bundle.flags?.claims || [], raw: rawFlags },
    seals: sealsBlock,
    price,
    stores: price.stores.filter((s) => s.days <= 60).map((s) => s.store),   // availability = seen in the last 60 days
    nutrition: { per_100: per100, per_serving: p.nutrition?.per_serving || null, serving_g: p.nutrition?.serving_g ?? null, basis: p.nutrition?.basis ?? null, label_issues: p.nutrition?.label_issues || [], reference },
    ingredients: { text: p.ingredients || null, list: splitIngredients(p.ingredients), additives: score.additives, markers: score.markers, allergens_declared: asArr(p.allergens) },
    alerts,
    learn_more: {
      nutrition: `/p/${p.ean}/nutricion`, ingredients: `/p/${p.ean}/ingredientes`, why_you: `/p/${p.ean}/para-ti`, method: "/metodo",
      alternatives: `/api/alternatives/${p.ean}`, report: `/api/scan-miss`,
    },
    data_quality: dataQuality,
    disclaimer,
    attribution: p.nutrition?.source && /off|openfoodfacts/i.test(p.nutrition.source) ? "Contiene datos de Open Food Facts (ODbL)" : null,
    neutrality: "Sin publicidad pagada. Ninguna marca paga por aparecer.",
  };
}

export async function productHandler(ctx, eanRaw) {
  const digits = String(eanRaw).replace(/\D/g, "");
  if (!gtinValid(digits) && !/^\d{6,14}$/.test(digits)) throw bad("invalid_ean");
  const p = await loadProduct(ctx.sql, digits);
  if (!p) await recordGap(ctx.sql, digits, null);
  if (!p) return json({ found: false, ean: digits, gtin_valid: gtinValid(digits), hint: "scan_miss" }, 404, { "cache-control": "public, max-age=60" });
  const bundle = await fetchProductBundle(ctx.sql, p);
  let profile = null, consent = false;
  if (ctx.user) { const pr = await ctx.loadProfile(); profile = pr.profile; consent = pr.healthConsent; }
  const body = buildProductResponse(p, bundle, { profile, healthConsent: consent });
  if (body.data_quality.can_contribute) await recordGap(ctx.sql, p.ean, body.data_quality.missing);
  return json(body, 200, { "cache-control": ctx.user ? "private, no-store" : "public, max-age=300, s-maxage=300" });
}

/** Guests keep their profile on the device: POST it here to get the personal layer. Nothing is stored or logged. */
export async function fitHandler(ctx, eanRaw, body) {
  const digits = String(eanRaw).replace(/\D/g, "");
  const p = await loadProduct(ctx.sql, digits);
  if (!p) throw notFound("product_not_found");
  const { sanitizeProfile } = await import("./profile.js");
  const profile = sanitizeProfile(body.profile || {});
  const bundle = await fetchProductBundle(ctx.sql, p);
  const full = buildProductResponse(p, bundle, { profile, healthConsent: body.health_consent === true });
  return json({ ean: p.ean, personal: full.personal, verdict: full.verdict }, 200, { "cache-control": "no-store" });
}
