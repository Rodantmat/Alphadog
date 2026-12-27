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

/** Price of this product at one chain against the rest. Prices older than 14 days ("stale") are never used. */
export function compareHere(priceStores, chain) {
  const live = (priceStores || []).filter((s) => s.status !== 'stale').sort((a, b) => a.price - b.price);
  const here = live.find((s) => s.store === chain) || null;
  const cheapest = live[0] || null;
  return { here, cheapest, isCheapest: !!here && here.price <= cheapest.price, diff: here ? here.price - cheapest.price : null };
}
