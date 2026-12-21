import { json, notFound } from "./lib/http.js";
import { loadProduct, imgChain } from "./product.js";
import { scoreProduct } from "./scoring/index.js";
import { isBetterAlternative, cmpSortKey } from "./scoring/food.js";
import { applyProfile, passesHardFilters } from "./fit.js";
import { parseQuantity, freshness } from "./price.js";

// Eligibility (research rec. 6): strictly higher score, or the same displayed score with >= ALT_MIN_PRECAP_GAIN (3) more pre-cap points.
// Ordering ties are broken by rank_key (score, precap, nutri raw, additive penalty, markers, ean) so results are deterministic.
export const BIG_IMPROVEMENT = 20;     // the one "más saludable aún" suggestion

const PRIORITY = { c_diabetes: "sugars_g", c_obesity: "sugars_g", c_fatty_liver: "sugars_g", c_hypertension: "sodium_mg", c_kidney_disease: "sodium_mg",
  c_high_cholesterol: "saturated_fat_g", c_heart_disease: "saturated_fat_g", d_low_sugar: "sugars_g", d_sugar_free: "sugars_g", d_low_sodium: "sodium_mg", d_dash: "sodium_mg", d_low_fat: "saturated_fat_g" };
const NUTRIENT_ES = { sugars_g: "azúcar", sodium_mg: "sodio", saturated_fat_g: "grasa saturada" };

export function priorityNutrients(profile, healthConsent) {
  const out = new Set();
  for (const d of profile?.diets || []) if (PRIORITY[d]) out.add(PRIORITY[d]);
  if (healthConsent) for (const c of profile?.conditions || []) if (PRIORITY[c]) out.add(PRIORITY[c]);
  return [...out];
}

const median = (a) => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
const escLike = (s) => s.replace(/[\\%_]/g, "\\$&");
export const parentCategory = (cat) => { const parts = String(cat || "").split("/").filter(Boolean); return parts.length > 1 ? "/" + parts.slice(0, -1).join("/") + "/" : null; };

function priceInfo(row, now) {
  if (!row.min_cop || !row.last_seen) return null;
  const f = freshness(row.last_seen, now);
  return { min: Number(row.min_cop), store: row.cheapest_store, n_stores: Number(row.n_stores) || 0, days: f.days, status: f.status };
}

function sizeOk(curQ, candQ) {
  const a = parseQuantity(curQ), b = parseQuantity(candQ);
  if (!a || !b || a.unit !== b.unit) return true;
  const r = b.amount / a.amount;
  return r >= 0.25 && r <= 4;
}

export function rankAlternatives({ current, currentScore, currentPrice, candidates, profile, healthConsent, mode = "easy", now = Date.now(), maxModest = 2 }) {
  const prio = priorityNutrients(profile, healthConsent);
  const curPer = current.nutrition?.per_100 || {};
  const curFit = profile ? applyProfile(current.flags || {}, profile, { healthConsent }) : null;
  const curWarn = curFit ? (curFit.counts.warning || 0) : 0;
  const scored = [];
  for (const c of candidates) {
    const s = scoreProduct(c, c.domain || "food");
    if (s.score === null || s.category_model !== currentScore.category_model) continue;
    if (!sizeOk(current.quantity, c.quantity)) continue;
    if (profile && !passesHardFilters(c.flags || {}, profile)) continue;
    const improvement = s.score - currentScore.score;
    if (!isBetterAlternative({ ...currentScore, ean: current.ean }, { ...s, ean: c.ean })) continue;
    const per = c.nutrition?.per_100 || {};
    // never fix one nutrient by worsening one the user prioritises
    if (prio.some((k) => Number(per[k]) > Number(curPer[k]) * 1.05)) continue;
    if (profile) { const f = applyProfile(c.flags || {}, profile, { healthConsent }); if ((f.counts.warning || 0) > curWarn) continue; }
    const price = priceInfo(c, now);
    const priceOk = price && currentPrice ? price.min <= currentPrice.min : false;
    const prioGain = prio.length ? Math.max(...prio.map((k) => (Number(curPer[k]) > 0 ? (Number(curPer[k]) - Number(per[k] ?? curPer[k])) / Number(curPer[k]) : 0))) : 0;
    scored.push({ c, s, improvement, price, priceOk, available: Boolean(price && price.status !== "stale"), prioGain, delta: price && currentPrice ? price.min - currentPrice.min : Infinity });
  }
  const cmpEasy = (a, b) => (b.priceOk - a.priceOk) || (b.available - a.available) || (b.prioGain - a.prioGain) || (a.delta - b.delta) || (b.s.score - a.s.score) || cmpSortKey(a.s, b.s);
  const cmpScore = (a, b) => (b.s.score - a.s.score) || (b.priceOk - a.priceOk) || (b.available - a.available) || (a.delta - b.delta) || cmpSortKey(a.s, b.s);
  const cmp = mode === "score" ? cmpScore : cmpEasy;
  const modest = scored.filter((x) => x.improvement < BIG_IMPROVEMENT && !x.parent).sort(cmp);
  const bigPool = scored.filter((x) => x.improvement >= BIG_IMPROVEMENT).sort(mode === "score" ? cmpScore : (a, b) => (b.s.score - a.s.score) || cmpSortKey(a.s, b.s) || cmpEasy(a, b));
  const picks = [];
  for (const m of modest.slice(0, maxModest)) picks.push({ ...m, tier: "similar" });
  const big = bigPool.find((x) => !picks.includes(x));
  if (big) picks.push({ ...big, tier: "mas_saludable" });
  // fill missing "similar" slots from the big pool so the set is never emptier than necessary
  for (const x of bigPool) { if (picks.length >= maxModest + 1) break; if (!picks.includes(x)) picks.push({ ...x, tier: "similar" }); }
  return { picks, curPer, prio };
}

function reasonLine(x, curPer, prio) {
  const per = x.c.nutrition?.per_100 || {};
  for (const k of prio) {
    const cur = Number(curPer[k]), now = Number(per[k]);
    if (cur > 0 && now >= 0) { const pct = Math.round(((cur - now) / cur) * 100); if (pct >= 10) return `${pct}% menos ${NUTRIENT_ES[k]} que el tuyo`; }
  }
  return `Mejor puntaje en esta categoría según nuestro método (${x.s.score} vs ${x.cur})`;
}

export async function alternativesHandler(ctx, eanRaw, url) {
  const mode = url.searchParams.get("mode") === "score" ? "score" : "easy";
  const p = await loadProduct(ctx.sql, eanRaw);
  if (!p) throw notFound("product_not_found");
  const now = Date.now();
  const [flRow] = await ctx.sql`select domain, flags from cpdb.product_flags where ean = ${p.ean}`;
  const domain = flRow?.domain || "food";
  const cur = scoreProduct(p, domain);
  let profile = null, consent = false;
  if (ctx.user) { const pr = await ctx.loadProfile(); profile = pr.profile; consent = pr.healthConsent; }
  const current = { ...p, flags: flRow?.flags || {} };
  const fit = profile ? applyProfile(current.flags, profile, { healthConsent: consent, ingredients: p.ingredients }) : null;
  if (cur.score === null) return json({ ean: p.ean, shown: false, reason: "sin_datos", alternatives: [], message: "Aún no hay datos suficientes para comparar." });

  const cat = p.category;
  const parent = parentCategory(cat);
  const cols = `p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags, ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores`;
  void cols;
  const leaf = cat ? await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
      ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
    from cpdb.products p left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
    where p.category = ${cat} and p.ean <> ${p.ean} and p.nutrition -> 'per_100' is not null and (f.domain is null or f.domain = ${domain})
    order by p.n_sources desc nulls last limit 80` : [];
  const near = parent ? await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
      ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
    from cpdb.products p left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
    where p.category like ${escLike(parent) + "%"} and p.category <> ${cat} and p.ean <> ${p.ean} and p.nutrition -> 'per_100' is not null and (f.domain is null or f.domain = ${domain})
    order by p.n_sources desc nulls last limit 60` : [];

  const leafScores = leaf.map((c) => scoreProduct(c, c.domain || "food")).filter((s) => s.score !== null).map((s) => s.score);
  const med = median([...leafScores, cur.score]);
  const below = med !== null && cur.score < med;
  const shown = Boolean(fit?.hard_fail) || below;
  if (!shown) return json({ ean: p.ean, shown: false, reason: "already_good", subcategory_median: med, alternatives: [] }, 200, { "cache-control": "private, no-store" });

  const [sumRow] = await ctx.sql`select min_cop, cheapest_store, last_seen, n_stores from cpdb.price_summary where ean = ${p.ean}`;
  const currentPrice = sumRow ? priceInfo(sumRow, now) : null;
  const { picks, curPer, prio } = rankAlternatives({ current, currentScore: cur, currentPrice, candidates: [...leaf, ...near], profile, healthConsent: consent, mode, now });
  const alternatives = picks.map((x) => ({
    ean: x.c.ean, name: x.c.name, brand: x.c.brand, quantity: x.c.quantity, category: x.c.category, image: imgChain(x.c), tier: x.tier,
    score: x.s.score, band: x.s.band, improvement: x.improvement,
    reason: reasonLine({ ...x, cur: cur.score }, curPer, prio),
    price: x.price ? { min: x.price.min, store: x.price.store, days: x.price.days, status: x.price.status, cheaper_by: x.price.status === "fresh" && currentPrice?.status === "fresh" && x.price.min < currentPrice.min ? currentPrice.min - x.price.min : 0 } : null,
    label: x.tier === "mas_saludable" ? "Más saludable aún" : null,
  }));
  return json({
    ean: p.ean, shown: true, mode, subcategory_median: med, personal_hard_fail: Boolean(fit?.hard_fail), alternatives,
    message: alternatives.length ? null : "No encontramos una opción mejor en esta categoría",
    neutrality: "Sin publicidad pagada. Ninguna marca paga por aparecer.",
  }, 200, { "cache-control": "private, no-store" });
}
