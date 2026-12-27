import { json, notFound } from "./lib/http.js";
import { loadProduct } from "./product.js";
import { buildPriceBlock, parseQuantity } from "./price.js";
import { ptypeOf } from "./ptype.js";

// "Similar products" for the price card: same product type only (other brands / sizes), with each chain's current price.
// No ranking by health here and no paid placement; the phone picks the ones sold at the shopper's store.
export const MAX_SIMILAR = 40;

function sizeOk(curQ, candQ) {
  const a = parseQuantity(curQ), b = parseQuantity(candQ);
  if (!a || !b || a.unit !== b.unit) return true;
  const r = b.amount / a.amount;
  return r >= 0.25 && r <= 4;
}

export function buildSimilar(current, candidates, listings, now = Date.now()) {
  const type = ptypeOf(current);
  const by = new Map();
  for (const l of listings) { if (!by.has(l.ean)) by.set(l.ean, []); by.get(l.ean).push(l); }
  const out = [];
  for (const c of candidates) {
    if (c.ean === current.ean || !sizeOk(current.quantity, c.quantity)) continue;
    if (type) { const t = ptypeOf(c); if (!t || t.key !== type.key) continue; }
    const block = buildPriceBlock(by.get(c.ean) || [], c.quantity, {}, now);
    const stores = (block?.stores || []).filter((s) => s.status !== "stale").map((s) => ({ store: s.store, price: s.price, days: s.days }));
    if (stores.length) out.push({ ean: c.ean, name: c.name, brand: c.brand, quantity: c.quantity, stores });
  }
  return out.slice(0, MAX_SIMILAR);
}

export async function similarHandler(ctx, eanRaw) {
  const p = await loadProduct(ctx.sql, eanRaw);
  if (!p) throw notFound("product_not_found");
  const type = ptypeOf(p);
  let rows = [];
  if (type) rows = await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category from cpdb.product_ptype t join cpdb.products p on p.ean = t.ean
    where t.ptype = ${type.key} and p.ean <> ${p.ean} order by p.n_sources desc nulls last limit 150`;
  if (!rows.length && p.category) rows = await ctx.sql`select p.ean, p.name, p.brand, p.quantity, p.category from cpdb.products p
    where p.category = ${p.category} and p.ean <> ${p.ean} order by p.n_sources desc nulls last limit 150`;
  const listings = rows.length ? await ctx.sql`select ean, source, price_cop, crawled_at from cpdb.listings
    where ean = any(string_to_array(${rows.map((r) => r.ean).join(",")}, ',')) and price_cop > 0 and crawled_at > now() - interval '15 days'` : [];
  return json({ ean: p.ean, items: buildSimilar(p, rows, listings) }, 200, { "cache-control": "public, max-age=3600" });
}
