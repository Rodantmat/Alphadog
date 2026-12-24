import { json, notFound } from "./lib/http.js";
import { loadProduct, imgChain, hideSuspect } from "./product.js";
import { scoreProduct } from "./scoring/index.js";
import { isBetterAlternative, cmpSortKey } from "./scoring/food.js";
import { applyProfile, passesHardFilters } from "./fit.js";
import { parseQuantity, freshness } from "./price.js";
import { ptypeOf, familyTypes, ptypeSqlFilter } from "./ptype.js";

// Eligibility (research rec. 6): strictly higher score, or the same displayed score with >= ALT_MIN_PRECAP_GAIN (3) more pre-cap points.
// Ordering ties are broken by rank_key (score, precap, nutri raw, additive penalty, markers, ean) so results are deterministic.
export const BIG_IMPROVEMENT = 20;     // "más saludable aún" badge
export const MIN_GAIN = 5;             // +1..+4 points is noise: needs >= 5 points or a band change (same-score needs >= 3 pre-cap points, see isBetterAlternative)
export const MIN_GAIN_BAND = 3;        // crossing a band edge counts only if it is also >= 3 points (24 -> 25 is not a recommendation)
export const GOOD_FROM = 50;           // "Good" band starts here; below it we always look for something better
export const MIN_GAIN_GENERAL = 10;    // a different product type must be clearly healthier to be suggested at all

const PRIORITY = { c_diabetes: "sugars_g", c_obesity: "sugars_g", c_fatty_liver: "sugars_g", c_hypertension: "sodium_mg", c_kidney_disease: "sodium_mg",
  c_high_cholesterol: "saturated_fat_g", c_heart_disease: "saturated_fat_g", d_low_sugar: "sugars_g", d_sugar_free: "sugars_g", d_low_sodium: "sodium_mg", d_dash: "sodium_mg", d_low_fat: "saturated_fat_g" };
const NUTRIENT_ES = { sugars_g: "azúcar", sodium_mg: "sodio", saturated_fat_g: "grasa saturada" };

export function priorityNutrients(profile, healthConsent) {
  const out = new Set();
  for (const d of profile?.diets || []) if (PRIORITY[d]) out.add(PRIORITY[d]);
  if (healthConsent) for (const c of profile?.conditions || []) if (PRIORITY[c]) out.add(PRIORITY[c]);
  return [...out];
}

let ptypeTable;   // undefined = unknown, true/false = cpdb.product_ptype present or not (per isolate)
export const __resetPtypeTable = () => { ptypeTable = undefined; };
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

const SAME = 2, FAMILY = 1, GENERAL = 0;
/** How close a candidate is to what was scanned: same product type > same family (arequipe ~ crema untable) > anything else. */
export function similarity(curType, current, c) {
  const ct = ptypeOf(c);
  if (curType && ct) {
    if (ct.key === curType.key) return SAME;
    if (curType.family && ct.family === curType.family) return FAMILY;
    return GENERAL;
  }
  if (!curType && current.category && c.category === current.category) return SAME;   // untyped product: same retailer leaf category
  return GENERAL;
}
const meaningful = (improvement, s, cs) => improvement >= MIN_GAIN || (improvement >= MIN_GAIN_BAND && s.band !== cs.band);

export function rankAlternatives({ current, currentScore, currentPrice, candidates, profile, healthConsent, mode = "easy", now = Date.now(), maxModest = 2, allowGeneral = false }) {
  const prio = priorityNutrients(profile, healthConsent);
  const curPer = current.nutrition?.per_100 || {};
  const curType = ptypeOf(current);
  const curFit = profile ? applyProfile(current.flags || {}, profile, { healthConsent }) : null;
  const curWarn = curFit ? (curFit.counts.warning || 0) : 0;
  const scored = [];
  for (const c of candidates) {
    const sim = similarity(curType, current, c);
    if (sim === GENERAL && !allowGeneral) continue;
    const s = scoreProduct(c, c.domain || "food");
    if (s.score === null || s.category_model !== currentScore.category_model) continue;
    if (!sizeOk(current.quantity, c.quantity)) continue;
    if (profile && !passesHardFilters(c.flags || {}, profile)) continue;
    const improvement = s.score - currentScore.score;
    if (!isBetterAlternative({ ...currentScore, ean: current.ean }, { ...s, ean: c.ean })) continue;
    if (!meaningful(improvement, s, currentScore)) continue;
    if (sim === GENERAL && improvement < MIN_GAIN_GENERAL) continue;
    const per = c.nutrition?.per_100 || {};
    // never fix one nutrient by worsening one the user prioritises
    if (prio.some((k) => Number(per[k]) > Number(curPer[k]) * 1.05)) continue;
    if (profile) { const f = applyProfile(c.flags || {}, profile, { healthConsent }); if ((f.counts.warning || 0) > curWarn) continue; }
    const price = priceInfo(c, now);
    const priceOk = price && currentPrice ? price.min <= currentPrice.min : false;
    const prioGain = prio.length ? Math.max(...prio.map((k) => (Number(curPer[k]) > 0 ? (Number(curPer[k]) - Number(per[k] ?? curPer[k])) / Number(curPer[k]) : 0))) : 0;
    scored.push({ c, s, sim, improvement, price, priceOk, available: Boolean(price && price.status !== "stale"), prioGain, delta: price && currentPrice ? price.min - currentPrice.min : Infinity });
  }
  const cmpEasy = (a, b) => (b.sim - a.sim) || (b.priceOk - a.priceOk) || (b.available - a.available) || (b.prioGain - a.prioGain) || (a.delta - b.delta) || (b.s.score - a.s.score) || cmpSortKey(a.s, b.s);
  const cmpScore = (a, b) => (b.sim - a.sim) || (b.s.score - a.s.score) || (b.priceOk - a.priceOk) || (b.available - a.available) || (a.delta - b.delta) || cmpSortKey(a.s, b.s);
  const cmp = cmpScore;   // owner rule: always the healthiest similar options first
  const take = (pool, tier) => {
    // modest picks by the requested order, then the best-scoring one last (the "Best score" slot)
    const best = [...pool].sort(cmpScore)[0];
    const rest = pool.filter((x) => x !== best).sort(cmp).slice(0, maxModest);
    return best ? [best, ...rest].map((x) => ({ ...x, tier })) : [];
  };
  // similar = same type first; the family (arequipe ~ crema untable) only fills what the exact type cannot
  const same = scored.filter((x) => x.sim === SAME), fam = scored.filter((x) => x.sim === FAMILY);
  let picks = take(same.length >= maxModest + 1 ? same : [...same, ...fam], "similar");
  if (!picks.length && allowGeneral) picks = take(scored.filter((x) => x.sim === GENERAL), "general");
  return { picks, curPer, prio, curType };
}

function reasonLine(x, curPer, prio) {
  const per = x.c.nutrition?.per_100 || {};
  for (const k of prio) {
    const cur = Number(curPer[k]), now = Number(per[k]);
    if (cur > 0 && now >= 0) { const pct = Math.round(((cur - now) / cur) * 100); if (pct >= 10) return `${pct}% menos ${NUTRIENT_ES[k]} que el tuyo`; }
  }
  return x.tier === "general" ? `Más sano en general, aunque es otro tipo de producto (${x.s.score} vs ${x.cur})`
    : `Mismo tipo de producto y mejor puntaje según nuestro método (${x.s.score} vs ${x.cur})`;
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

  // food-like domains share one scorer; the rest (care/clean/supp) are scored from ingredients and need no nutrition table
  // decided by the model that actually scored it (a shampoo filed under "food" must not require a nutrition table from its peers)
  const foodish = cur.model === "food" ? "y" : "n";
  const NONFOOD_DOMAINS = { care: "personal_care", clean: "cleaning", supp: "supplement", pet: "pet" };
  const domains = foodish === "y" ? "food,other" : [...new Set([domain, NONFOOD_DOMAINS[cur.model]].filter(Boolean))].join(",");
  const cat = p.category;
  const parent = parentCategory(cat);
  const pt = ptypeOf(p);
  const COLS = `p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags, ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores`;
  void COLS;
  // 1) similar: same product type (+ its family) found by name keywords / category leaf; no index on name, so a single bounded scan
  let similar = [];
  if (pt) {
    const keys = [...new Set([pt.key, ...familyTypes(pt.family)])];
    // fast path: precomputed cpdb.product_ptype (migrations/003, tools/backfill_ptype.mjs) -> index lookup, no regex scan
    if (ptypeTable !== false) {
      try {
        similar = await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
            ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
          from cpdb.product_ptype t join cpdb.products p on p.ean = t.ean left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
          where t.ptype = any(string_to_array(${keys.join(",")}, ',')) and p.ean <> ${p.ean} and (${foodish} = 'n' or p.nutrition -> 'per_100' is not null)
            and (f.domain is null or f.domain = any(string_to_array(${domains}, ',')))
          order by p.n_sources desc nulls last limit 250`;
        ptypeTable = true;
      } catch (e) { if (e?.code === "42P01" || /product_ptype/.test(String(e?.message))) ptypeTable = false; similar = []; }
    }
    // slow path (table missing/not backfilled): bounded regex scan over names; the pattern is a superset, rows are re-checked below
    if (!similar.length) {
    const { pattern } = ptypeSqlFilter(keys);
    const catPat = pattern ? pattern.replace(/^\(\^\|\[\^a-z0-9\]\)/, "(^|[/ ])").replace(/\(\[\^a-z0-9\]\|\$\)$/, "([^/]*)/?$") : null;
    const leafSlug = pt.key.startsWith("cat:") ? pt.key.slice(4) : null;
    similar = await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
        ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
      from cpdb.products p left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
      where p.ean <> ${p.ean} and (${foodish} = 'n' or p.nutrition -> 'per_100' is not null) and (f.domain is null or f.domain = any(string_to_array(${domains}, ',')))
        and ((${pattern}::text is not null and translate(lower(p.name), 'áéíóúñü', 'aeiounu') ~ ${pattern})
          or (${catPat}::text is not null and p.category is not null and translate(lower(p.category), 'áéíóúñü', 'aeiounu') ~ ${catPat})
          or (${leafSlug}::text is not null and p.category is not null and trim(both '-' from regexp_replace(substring(translate(lower(p.category), 'áéíóúñü', 'aeiounu') from '([^/]*)/?$'), '[^a-z0-9]+', '-', 'g')) = ${leafSlug}))
      order by p.n_sources desc nulls last limit 250`;
    }
  } else if (cat) {
    similar = await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
        ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
      from cpdb.products p left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
      where p.category = ${cat} and p.ean <> ${p.ean} and (${foodish} = 'n' or p.nutrition -> 'per_100' is not null) and (f.domain is null or f.domain = any(string_to_array(${domains}, ',')))
      order by p.n_sources desc nulls last limit 80`;
  }
  // keep only what really is the same type / family (the SQL pattern is a superset)
  const curType = pt;
  similar = similar.map(hideSuspect).filter((c) => similarity(curType, p, c) > GENERAL);
  const loadNear = async () => (parent ? await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category, p.ingredients, p.nutrition, p.img1, p.img2, p.img3, p.img_r2, f.domain, f.flags,
      ps.min_cop, ps.cheapest_store, ps.last_seen, ps.n_stores
    from cpdb.products p left join cpdb.product_flags f on f.ean = p.ean left join cpdb.price_summary ps on ps.ean = p.ean
    where p.category like ${escLike(parent) + "%"} and p.category <> ${cat} and p.ean <> ${p.ean} and (${foodish} = 'n' or p.nutrition -> 'per_100' is not null) and (f.domain is null or f.domain = any(string_to_array(${domains}, ',')))
    order by p.n_sources desc nulls last limit 60`.then((rows) => rows.map(hideSuspect)) : []);

  const peerScores = (rows) => rows.map((c) => scoreProduct(c, c.domain || "food")).filter((s) => s.score !== null).map((s) => s.score);
  let near = null, scores = peerScores(similar);
  if (scores.length < 3) { near = await loadNear(); scores = [...scores, ...peerScores(near)]; }   // thin type: judge against the broader category
  const med = median([...scores, cur.score]);
  const below = med !== null && cur.score < med;
  // below its peers, or simply not good (< 50 = Regular/Malo): look for better ones; a product that is already the best of its kind says so
  const weak = cur.score < GOOD_FROM;
  const shown = Boolean(fit?.hard_fail) || below || weak;
  if (!shown) return json({ ean: p.ean, shown: false, reason: "already_good", subcategory_median: med, alternatives: [] }, 200, { "cache-control": "private, no-store" });

  const [sumRow] = await ctx.sql`select min_cop, cheapest_store, last_seen, n_stores from cpdb.price_summary where ean = ${p.ean}`;
  const currentPrice = sumRow ? priceInfo(sumRow, now) : null;
  const rk = (candidates, allowGeneral) => rankAlternatives({ current, currentScore: cur, currentPrice, candidates, profile, healthConsent: consent, mode, now, allowGeneral });
  let { picks, curPer, prio } = rk(similar, false);
  // owner rule: only very similar products (same type, family only to fill); never a different product type
  const alternatives = picks.map((x) => ({
    ean: x.c.ean, name: x.c.name, brand: x.c.brand, quantity: x.c.quantity, category: x.c.category, image: imgChain(x.c), tier: x.tier,
    score: x.s.score, band: x.s.band, improvement: x.improvement,
    reason: reasonLine({ ...x, cur: cur.score }, curPer, prio),
    price: x.price ? { min: x.price.min, store: x.price.store, days: x.price.days, status: x.price.status, cheaper_by: x.price.status === "fresh" && currentPrice?.status === "fresh" && x.price.min < currentPrice.min ? currentPrice.min - x.price.min : 0 } : null,
    label: x.tier === "general" ? "Más sano en general" : x.improvement >= BIG_IMPROVEMENT ? (cur.model === "food" ? "Más saludable aún" : "Mucho mejor puntaje") : "Similar y mejor",
    ptype: ptypeOf(x.c)?.key ?? null,
  }));
  if (!alternatives.length && !fit?.hard_fail && !below) return json({ ean: p.ean, shown: false, reason: "already_good", subcategory_median: med, alternatives: [] }, 200, { "cache-control": "private, no-store" });
  return json({
    ean: p.ean, shown: true, mode, ptype: pt?.key ?? null, subcategory_median: med, personal_hard_fail: Boolean(fit?.hard_fail), alternatives,
    message: alternatives.length ? null : "No encontramos una opción mejor en esta categoría",
    neutrality: "Sin publicidad pagada. Ninguna marca paga por aparecer.",
  }, 200, { "cache-control": "private, no-store" });
}
