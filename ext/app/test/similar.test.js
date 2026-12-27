import { describe, it, expect } from 'vitest';
import { buildSimilar } from '../src/similar.js';
import { locate, similarStore, pricesAround, similarAt } from '../public/js/nearby.js';

const pts = [['olimpica', 4.65, -74.06], ['d1', 4.66, -74.06]];
describe('location fallbacks', () => {
  it('uses the store, then the neighbourhood, then the city area', () => {
    expect(locate(pts, { lat: 4.6501, lon: -74.06, accuracy: 10 }).level).toBe('store');
    expect(locate(pts, { lat: 4.654, lon: -74.06, accuracy: 10 }).level).toBe('area');
    expect(locate(pts, { lat: 4.6501, lon: -74.06, accuracy: 3000 }).level).toBe('city');
    expect(locate(pts, { lat: 4.70, lon: -74.06, accuracy: 10 }).level).toBe('city');
    expect(locate(pts, { lat: 6.25, lon: -75.56, accuracy: 10 }).level).toBe('none');
  });
  it('finds a same-format store and prices around', () => {
    const prices = [{ store: 'd1', price: 4000, status: 'fresh' }, { store: 'jumbo', price: 5000, status: 'fresh' }, { store: 'exito', price: 1, status: 'stale' }];
    expect(similarStore(prices, 'olimpica').store).toBe('jumbo');
    expect(similarStore(prices, 'larebaja')).toBeNull();
    expect(pricesAround(prices, [{ chain: 'jumbo', m: 300 }])).toEqual([{ ...prices[1], m: 300 }]);
    expect(similarAt([{ ean: '1', stores: [{ store: 'ara', price: 900 }] }, { ean: '2', stores: [{ store: 'd1', price: 800 }] }], ['ara'])).toMatchObject([{ ean: '1', store: 'ara', price: 900 }]);
  });
  it('keeps only same-type products with a current price', () => {
    const now = Date.now(), cur = { ean: 'a', name: 'Leche entera 1 L', quantity: '1 L' };
    const cands = [{ ean: 'b', name: 'Leche entera otra 1 L', quantity: '1 L' }, { ean: 'c', name: 'Leche entera vieja 1 L', quantity: '1 L' }, { ean: 'd', name: 'Jabón de baño', quantity: '100 g' }];
    const l = (ean, days) => ({ ean, source: 'd1', price_cop: 4000, crawled_at: new Date(now - days * 86400000).toISOString() });
    expect(buildSimilar(cur, cands, [l('b', 1), l('c', 40), l('d', 1)], now).map((x) => x.ean)).toEqual(['b']);
  });
});
