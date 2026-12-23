// Price block: freshness rules (SIC / spec 3.6), unit price (PUM) per kg / L, closed-chain filter.
// Data rules (peso-only, minimum price, mirrored store ids, outliers) are shared with the view cpdb.price_summary
// (ext/price_snapshot.py) through price_rules.json.
import RULES from "./price_rules.json" with { type: "json" };

export const PRICE_RULES = RULES;
const FOREIGN_SUFFIX = new RegExp(RULES.foreign_suffix);
const FOREIGN_SOURCES = new Set(RULES.foreign_sources);
// exact source ids, shared with the view. "colsubsidio" (drogueriascolsubsidio.com, drugstores) is open; only the supermarket closed.
export const CLOSED_CHAINS = new Set(RULES.closed_sources);
export const NON_STORE_SOURCES = new Set(["off", "ean_cdn", "openfoodfacts"]);
export const FRESH_DAYS = 7, RECENT_DAYS = 14;
const DAY = 86400000;

/** "900 g", "1.5 L", "180g (3 x 60g)", "6 x 250 ml" -> {amount, unit:'kg'|'L'} in base units, or null. */
export function parseQuantity(text) {
  const s = String(text ?? "").toLowerCase().replace(",", ".").replace(/×/g, "x");
  const U = "(kg|kilos?|gr?|gramos?|mg|ml|cc|l|lt|lts|litros?)";
  const toBase = (n, u) => {
    if (/^(kg|kilos?)$/.test(u)) return { amount: n, unit: "kg" };
    if (/^(g|gr|gramos?)$/.test(u)) return { amount: n / 1000, unit: "kg" };
    if (u === "mg") return { amount: n / 1e6, unit: "kg" };
    if (/^(ml|cc)$/.test(u)) return { amount: n / 1000, unit: "L" };
    return { amount: n, unit: "L" };
  };
  const multi = s.match(new RegExp(`^\\s*(\\d+)\\s*x\\s*(\\d+(?:\\.\\d+)?)\\s*${U}\\b`));
  if (multi) { const b = toBase(parseFloat(multi[2]), multi[3]); return { amount: b.amount * parseInt(multi[1], 10), unit: b.unit }; }
  const one = s.match(new RegExp(`(\\d+(?:\\.\\d+)?)\\s*${U}\\b`));
  if (one) { const b = toBase(parseFloat(one[1]), one[2]); return b.amount > 0 ? b : null; }
  return null;
}

export function unitPrice(priceCop, quantityText) {
  const q = parseQuantity(quantityText);
  if (!q || !(priceCop > 0)) return null;
  return { value: Math.round(priceCop / q.amount), unit: q.unit === "kg" ? "COP/kg" : "COP/L", size: q.amount, size_unit: q.unit };
}

export function freshness(seenAt, now = Date.now()) {
  const days = Math.max(0, Math.floor((now - new Date(seenAt).getTime()) / DAY));
  const status = days <= FRESH_DAYS ? "fresh" : days <= RECENT_DAYS ? "recent" : "stale";
  return { days, status };
}

/** A real Colombian-peso shelf price: not a foreign storefront, not a per-ml / per-g figure. */
export function validListing(source, price) {
  return price >= RULES.min_cop && !FOREIGN_SUFFIX.test(source) && !FOREIGN_SOURCES.has(source);
}

export const storeId = (source) => (Object.hasOwn(RULES.aliases, source) ? RULES.aliases[source] : source);

/** With 3+ stores (seen within the window), drop prices over outlier_x times the median or under median / outlier_x. */
function dropOutliers(stores) {
  const recent = stores.filter((s) => s.days < RULES.window_days);
  const pool = (recent.length ? recent : stores).map((s) => s.price).sort((a, b) => a - b);
  if (pool.length < 3) return stores;
  const mid = pool.length >> 1;
  const med = pool.length % 2 ? pool[mid] : (pool[mid - 1] + pool[mid]) / 2;
  return stores.filter((s) => s.price >= med / RULES.outlier_x && s.price <= med * RULES.outlier_x);
}

/**
 * listings: [{source, price_cop, link, seller, crawled_at}] (any order). Keeps the latest valid observation per store
 * (mirrored source ids count as one store) and leaves out outliers.
 * Rules: stale (>14d) prices are never "current"; "cheapest" claim allowed only if the cheapest fresh store is <=7 days old.
 */
export function buildPriceBlock(listings, quantityText, history = {}, now = Date.now()) {
  const byStore = new Map();
  for (const l of listings || []) {
    const raw = String(l.source || "").toLowerCase();
    const src = storeId(raw);
    const price = Number(l.price_cop);
    if (!src || CLOSED_CHAINS.has(src) || NON_STORE_SOURCES.has(src) || !validListing(raw, price)) continue;
    const prev = byStore.get(src);
    if (!prev || new Date(l.crawled_at) > new Date(prev.seen_at) || (+new Date(l.crawled_at) === +new Date(prev.seen_at) && price < prev.price)) {
      byStore.set(src, { store: src, price, link: l.link || null, seen_at: l.crawled_at, seller: l.seller || null });
    }
  }
  const stores = dropOutliers([...byStore.values()].map((s) => ({ ...s, ...freshness(s.seen_at, now), unit_price: unitPrice(s.price, quantityText) })))
    .sort((a, b) => a.price - b.price || a.store.localeCompare(b.store));
  const live = stores.filter((s) => s.status !== "stale");
  const basis = live.length ? live : stores;
  if (!basis.length) return { available: false, stores: [], n_stores: 0, closed_chains_hidden: true };
  const prices = basis.map((s) => s.price);
  const cheapest = basis[0];
  const avg = Math.round(prices.reduce((a, b) => a + b, 0) / prices.length);
  const hist = history.history_days ?? null;
  return {
    available: true,
    outdated: live.length === 0,                       // every price is >14 days old: UI greys everything, no claims
    currency: "COP",
    cheapest: { store: cheapest.store, price: cheapest.price, link: cheapest.link, seen_at: cheapest.seen_at, days: cheapest.days, status: cheapest.status, unit_price: cheapest.unit_price },
    min: Math.min(...prices), max: Math.max(...prices), avg, n_stores: basis.length,
    unit_price: cheapest.unit_price,                   // PUM next to the headline price
    claim_cheapest_allowed: cheapest.status === "fresh",
    savings_vs_avg: avg - cheapest.price > 0 ? avg - cheapest.price : 0,
    before_after_allowed: (hist ?? 0) >= 30,
    history_days: hist,
    stores,
  };
}
