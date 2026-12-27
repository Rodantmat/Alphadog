// "Price where you are": pure logic (no DOM). Position is matched to store points on the device only.
export const NEAR_M = 150;      // a shopper inside or at the door of a store; indoor GPS error is added up to the same amount
export const COARSE_M = 500;    // accuracy worse than this (approximate location) cannot tell one store from the next

export function distanceM(aLat, aLon, bLat, bLon) {
  const r = Math.PI / 180, x = (bLon - aLon) * r * Math.cos(((aLat + bLat) / 2) * r), y = (bLat - aLat) * r;
  return Math.sqrt(x * x + y * y) * 6371000;
}

/** Closest branch of each chain within reach, nearest first. points: [[chain, lat, lon], ...] */
export function nearbyChains(points, pos) {
  if (!pos || pos.accuracy > COARSE_M) return [];
  const reach = NEAR_M + Math.min(Math.max(pos.accuracy || 0, 0), NEAR_M);
  const best = new Map();
  for (const [chain, lat, lon] of points) {
    const m = distanceM(pos.lat, pos.lon, lat, lon);
    if (m <= reach && (!best.has(chain) || m < best.get(chain))) best.set(chain, m);
  }
  return [...best].map(([chain, m]) => ({ chain, m: Math.round(m) })).sort((a, b) => a.m - b.m);
}

export const AREA_M = 1500;     // neighbourhood
export const CITY_M = 10000;    // city area

function closest(points, pos, reach) {
  const best = new Map();
  for (const [chain, lat, lon] of points) {
    const m = distanceM(pos.lat, pos.lon, lat, lon);
    if (m <= reach && (!best.has(chain) || m < best.get(chain))) best.set(chain, m);
  }
  return [...best].map(([chain, m]) => ({ chain, m: Math.round(m) })).sort((a, b) => a.m - b.m);
}

/** Most precise level the position supports: the store itself, else the neighbourhood, else the city area. */
export function locate(points, pos) {
  if (!pos) return { level: 'none', chains: [] };
  const acc = Math.max(pos.accuracy || 0, 0);
  const store = nearbyChains(points, pos);
  if (store.length) return { level: 'store', chains: store };
  if (acc <= AREA_M) { const area = closest(points, pos, AREA_M); if (area.length) return { level: 'area', chains: area }; }
  const city = closest(points, pos, Math.max(CITY_M, acc));
  // with an approximate position the metres would be invented, so they are left out
  if (acc > COARSE_M) city.forEach((c) => { c.m = null; });
  return city.length ? { level: 'city', chains: city } : { level: 'none', chains: [] };
}

/** Chains of the same kind of store: a price there is the closest substitute when one has none. */
export const FORMATS = {
  discount: ['d1', 'ara', 'isimo'],
  market: ['exito', 'carulla', 'olimpica', 'jumbo', 'metro', 'alkosto', 'makro', 'surtimax', 'superinter', 'mercacentro', 'mercaldas', 'megatiendas', 'lavaquita'],
  pharmacy: ['larebaja', 'cruzverde', 'farmatodo', 'pasteur', 'cafam', 'colsubsidio', 'locatel', 'unoa'],
};
export const CHAINS = Object.values(FORMATS).flat();
const livePrices = (stores) => (stores || []).filter((s) => s.status !== 'stale').sort((a, b) => a.price - b.price);

export function similarStore(priceStores, chain) {
  const group = Object.values(FORMATS).find((g) => g.includes(chain)) || [];
  return livePrices(priceStores).find((s) => s.store !== chain && group.includes(s.store)) || null;
}

/** Prices of this product at the chains around, cheapest first. */
export function pricesAround(priceStores, chains) {
  const near = new Map(chains.map((c) => [c.chain, c.m]));
  return livePrices(priceStores).filter((s) => near.has(s.store)).map((s) => ({ ...s, m: near.get(s.store) }));
}

/** Other products of the same type sold at any of these chains, cheapest first. */
export function similarAt(items, chains, n = 3) {
  const want = new Set(chains);
  const out = [];
  for (const it of items || []) {
    const s = it.stores.filter((x) => want.has(x.store)).sort((a, b) => a.price - b.price)[0];
    if (s) out.push({ ean: it.ean, name: it.name, brand: it.brand, quantity: it.quantity, store: s.store, price: s.price });
  }
  return out.sort((a, b) => a.price - b.price).slice(0, n);
}

/** Price of this product at one chain against the rest. Prices older than 14 days ("stale") are never used. */
export function compareHere(priceStores, chain) {
  const live = (priceStores || []).filter((s) => s.status !== 'stale').sort((a, b) => a.price - b.price);
  const here = live.find((s) => s.store === chain) || null;
  const cheapest = live[0] || null;
  return { here, cheapest, isCheapest: !!here && here.price <= cheapest.price, diff: here ? here.price - cheapest.price : null };
}
