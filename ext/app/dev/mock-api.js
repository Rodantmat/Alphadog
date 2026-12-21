// Servidor de desarrollo: sirve app/public y simula /api con respuestas de forma real (usa buildProductResponse del backend).
// Uso: node dev/mock-api.js [puerto]   (sin base de datos, sin red)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildProductResponse, gtinValid } from '../src/product.js';
import { applyProfile } from '../src/fit.js';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public');
const GOLD = JSON.parse(fs.readFileSync(path.join(ROOT, '..', '..', 'work', 'golden2.json'), 'utf8'));
const PORT = Number(process.argv[2] || process.env.PORT || 8787);
const DAY = 86400000, now = Date.now(), ago = (d) => new Date(now - d * DAY).toISOString();

// ---- reglas simples de banderas a partir de ingredientes (solo para el mock)
const RULES = { al_milk: /leche|lact|suero|caseín|mantequilla|queso/i, al_gluten: /trigo|harina|gluten|cebada|centeno|avena/i, al_soy: /soya|soja|lecitina de soya/i, al_peanuts: /man[ií]\b|cacahuate/i, al_eggs: /huevo/i, al_fish: /pescado|at[uú]n|sardina/i, al_sesame: /ajonjol/i, al_tree_nuts: /almendra|nuez|nueces|avellana/i };
function mkFlags(ing, allergens = []) {
  const f = {}; const text = String(ing || '');
  for (const [k, re] of Object.entries(RULES)) f[k] = [re.test(text) ? 'contains' : (text ? 'not_detected' : 'unknown'), re.test(text) ? ['en ingredientes'] : []];
  for (const a of allergens) { const m = String(a).match(/^(contains|traces):(.+)$/); if (m) { const key = { pescado: 'al_fish', leche: 'al_milk', soya: 'al_soy', trigo: 'al_gluten' }[m[2]]; if (key) f[key] = [m[1], ['declarado']]; } }
  f.in_lactose = [f.al_milk[0] === 'contains' ? 'contains' : 'not_detected', []];
  f.d_vegan = [/leche|huevo|at[uú]n|carne|miel|gelatina/i.test(text) ? 'no' : (text ? 'likely' : 'unknown'), []];
  f.d_gluten_free = [f.al_gluten[0] === 'contains' ? 'no' : 'likely', []];
  return f;
}
const IMG = (n) => `/dev-img/${n}.svg`;
const items = {};
for (const [ean, g] of Object.entries(GOLD)) {
  items[ean] = { p: { ean, name: g.name, brand: g.brand, quantity: g.quantity || (g.serving_g ? `${g.serving_g * 6} g` : '400 g'), category: g.category || '/alimentos/despensa/', ingredients: g.ingredients, nutrition: { per_100: g.per_100, per_serving: g.per_serving, serving_g: g.serving_g, basis: 'g', source: 'label', label_issues: [] }, seals: [], allergens: g.allergens || [], img1: IMG(ean.slice(-2)), updated_at: ago(3) }, domain: 'food', listings: [], alerts: [] };
}
const base = Object.keys(items);
const listing = (source, price, days) => ({ source, price_cop: price, link: `https://example.test/${source}`, seller: source, crawled_at: ago(days) });
base.forEach((e, i) => { items[e].listings = [listing('exito', 5200 + i * 700, 1 + (i % 5)), listing('ara', 4600 + i * 650, 2), listing('d1', 4900 + i * 600, i % 3 === 0 ? 30 : 6)]; });
// ids de tienda crudos como llegan del crawler (duplicados dl_*/alias) para probar el nombre legible y la deduplicación
if (items['7702001082131']) items['7702001082131'].listings = [['dl_alpina_com', 12353, 1], ['alpina', 12900, 2], ['carulla', 13200, 3], ['metro', 13500, 2], ['jumbo', 13800, 4], ['olimpica', 14100, 2], ['colsubsidio_mercado', 14500, 5], ['mercacentro', 15000, 3], ['mercaldas', 15200, 3], ['lavaquita', 15900, 6], ['dl_mercasur_com_co', 16100, 2], ['mercasur', 16300, 2], ['larebaja', 16900, 4], ['megatiendas', 17500, 5], ['tudrogueriavirtual', 18200, 6]].map(([s, p, d]) => listing(s, p, d));
// extras para estados
const extra = (ean, o) => { items[ean] = o; };
extra('7702004000019', { domain: 'food', p: { ean: '7702004000019', name: 'Gaseosa Cola Zero 1.5 L', brand: 'Marca Demo', quantity: '1.5 L', category: '/alimentos/bebidas/gaseosas/', ingredients: 'Agua carbonatada, colorante caramelo (E150d), acidulante (ácido fosfórico E338), edulcorantes (aspartamo E951, acesulfame K E950), cafeína, saborizantes.', nutrition: { per_100: { energy_kcal: 0.4, fat_g: 0, saturated_fat_g: 0, trans_fat_g: 0, carbohydrates_g: 0, sugars_g: 0, protein_g: 0, sodium_mg: 12 }, per_serving: null, serving_g: 250, basis: 'ml', source: 'label', label_issues: [] }, seals: ['edulcorantes'], allergens: [], img1: IMG('cola'), updated_at: ago(2) }, listings: [listing('exito', 6900, 3), listing('olimpica', 7400, 20)], alerts: [] });
extra('7702004000026', { domain: 'food', p: { ean: '7702004000026', name: 'Galletas de chocolate rellenas', brand: 'Marca Demo', quantity: '300 g', category: '/alimentos/snacks/galletas/', ingredients: 'Harina de trigo, azúcar, aceite de palma, cacao, jarabe de maíz, leche en polvo, lecitina de soya, saborizante artificial.', nutrition: { per_100: { energy_kcal: 482, fat_g: 22, saturated_fat_g: 11, trans_fat_g: 0.3, carbohydrates_g: 66, fiber_g: 2, sugars_g: 33, protein_g: 5.5, sodium_mg: 410 }, per_serving: { energy_kcal: 120, sodium_mg: 100 }, serving_g: 25, basis: 'g', source: 'label', label_issues: [] }, seals: ['azucares', 'grasas_sat'], allergens: ['contains:leche', 'contains:soya', 'contains:trigo'], img1: IMG('galleta'), updated_at: ago(1) }, listings: [listing('exito', 8900, 2), listing('ara', 7800, 5)], alerts: [{ title: 'Alerta sanitaria: lote con posible contaminación', alert_date: ago(40), kind: 'retiro', pdf_url: 'https://example.test/a.pdf', url: 'https://example.test/a' }] });
extra('7702004000033', { domain: 'food', p: { ean: '7702004000033', name: 'Producto sin tabla nutricional', brand: 'Marca Demo', quantity: '500 g', category: '/alimentos/otros/', ingredients: null, nutrition: null, seals: [], allergens: [], img1: null, updated_at: ago(30) }, listings: [], alerts: [] });
extra('7702004000040', { domain: 'care', p: { ean: '7702004000040', name: 'Champú hidratante sin sulfatos', brand: 'Marca Demo', quantity: '400 mL', category: '/cuidado-personal/cabello/', ingredients: 'Aqua, Cocamidopropyl Betaine, Glycerin, Parfum, Sodium Benzoate, Panthenol, Citric Acid.', nutrition: null, seals: [], allergens: [], img1: IMG('champu'), updated_at: ago(4) }, listings: [listing('exito', 21900, 3)], alerts: [] });
extra('7702004000057', { domain: 'clean', p: { ean: '7702004000057', name: 'Limpiador multiusos limón', brand: 'Marca Demo', quantity: '900 mL', category: '/aseo-hogar/limpiadores/', ingredients: 'Agua, tensoactivos no iónicos, fragancia, limoneno, conservante (metilisotiazolinona).', nutrition: null, seals: [], allergens: [], img1: IMG('limpiador'), updated_at: ago(4) }, listings: [listing('ara', 9800, 2)], alerts: [] });
extra('7702004000064', { domain: 'supp', p: { ean: '7702004000064', name: 'Vitamina D3 2000 UI (60 cápsulas)', brand: 'Marca Demo', quantity: '60 caps', category: '/suplementos/vitaminas/', ingredients: 'Colecalciferol, aceite de oliva, gelatina, glicerina.', nutrition: null, seals: [], allergens: [], img1: IMG('vitd'), updated_at: ago(5) }, listings: [listing('exito', 32500, 6)], alerts: [] });
for (const e of Object.keys(items)) { const it = items[e]; it.flagsRow = { domain: it.domain, flags: mkFlags(it.p.ingredients, it.p.allergens), claims: [], has_ingredients: !!it.p.ingredients, version: 'mock' }; }

const NOT_DOMAIN = { food: 'alimentos' };
function respond(ean, { profile = null, consent = false } = {}) {
  const it = items[ean]; if (!it) return null;
  const bundle = { flags: it.flagsRow, seals: null, listings: it.listings, history: { history_days: 40 }, alerts: it.alerts };
  return buildProductResponse(it.p, bundle, { profile, healthConsent: consent, now });
}
const send = (res, code, obj, headers = {}) => { res.writeHead(code, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers }); res.end(JSON.stringify(obj)); };
const readBody = (req) => new Promise((ok) => { let b = ''; req.on('data', (c) => (b += c)); req.on('end', () => { try { ok(JSON.parse(b || '{}')); } catch { ok({}); } }); });
let session = null; let profileStore = null; let consents = [];
const SVG = (bg, t) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><rect width="200" height="200" fill="${bg}"/><circle cx="100" cy="92" r="46" fill="rgba(255,255,255,.55)"/><text x="100" y="186" font-size="20" text-anchor="middle" fill="#0008" font-family="sans-serif">${t}</text></svg>`;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.woff2': 'font/woff2' };

http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://x'); const p = u.pathname;
  try {
    if (p.startsWith('/dev-img/')) { const n = p.slice(9, -4); const bg = ['#F6D9A8', '#CFE8D8', '#F3C6C0', '#D6D9F3', '#F0E4B8'][n.length % 5 + (n.charCodeAt(0) % 5 === 0 ? 0 : 0)] || '#EEE'; res.writeHead(200, { 'content-type': 'image/svg+xml' }); return res.end(SVG(bg, '')); }
    if (p.startsWith('/api/')) {
      let m;
      if ((m = p.match(/^\/api\/(?:product|p)\/(\d+)$/)) && req.method === 'GET') { const r = respond(m[1], session ? { profile: profileStore?.profile, consent: !!profileStore?.consent } : {}); if (!r) return send(res, 404, { found: false, gtin_valid: gtinValid(m[1]) }); if (!session) r.personal = null; return send(res, 200, r); }
      if ((m = p.match(/^\/api\/product\/(\d+)\/fit$/)) && req.method === 'POST') { const b = await readBody(req); const it = items[m[1]]; if (!it) return send(res, 404, { found: false }); const prof = b.profile || {}; const fit = applyProfile(it.flagsRow.flags, prof, { healthConsent: !!b.health_consent, ingredients: it.p.ingredients }); return send(res, 200, { personal: fit, verdict: respond(m[1], { profile: prof, consent: !!b.health_consent }).verdict }); }
      if (p === '/api/search') { const q = (u.searchParams.get('q') || '').toLowerCase().trim(); const results = Object.values(items).map((i) => i.p).filter((x) => !q || x.name.toLowerCase().includes(q) || (x.brand || '').toLowerCase().includes(q) || x.ean.includes(q)).slice(0, 20).map((x) => ({ ean: x.ean, name: x.name, brand: x.brand, quantity: x.quantity, category: x.category, image: x.img1 })); return send(res, 200, { results }); }
      if ((m = p.match(/^\/api\/alternatives\/(\d+)$/))) { const cur = items[m[1]]; const list = Object.values(items).filter((x) => x.p.ean !== m[1] && x.domain === cur?.domain).slice(0, 5).map((x, i) => { const r = respond(x.p.ean); return { ean: x.p.ean, name: x.p.name, brand: x.p.brand, quantity: x.p.quantity, image: x.p.img1, tier: i === 0 ? 'big' : 'modest', score: r.score.value, band: r.score.band, reason: 'Menos sodio y menos aditivos', price: r.price.available ? { min: r.price.min, store: r.price.stores[0]?.store, days: r.price.stores[0]?.days, status: r.price.stores[0]?.status, cheaper_by: i % 2 ? 900 : null } : null, label: i === 0 ? 'Más saludable aún' : 'Fácil de encontrar' }; }); return send(res, 200, { shown: list.length, reason: list.length ? null : 'none_better', alternatives: list, message: null }); }
      if (p === '/api/scan-miss' || p === '/api/report') { await readBody(req); return send(res, p === '/api/report' ? 201 : 200, { ok: true }); }
      if (p === '/api/me') return session ? send(res, 200, { user: session, health_consent: !!profileStore?.consent, has_profile: !!profileStore }) : send(res, 401, { error: 'unauthorized' });
      if (p === '/api/me/profile') { if (!session) return send(res, 401, { error: 'unauthorized' }); if (req.method === 'PUT') { const b = await readBody(req); profileStore = { profile: b.profile, consent: b.health_consent?.granted }; return send(res, 200, { ok: true }); } return send(res, 200, { profile: profileStore?.profile || {} }); }
      if (p === '/api/me/consents') { if (req.method === 'POST') { const b = await readBody(req); consents.push({ ...b, at: new Date().toISOString() }); return send(res, 200, { ok: true }); } return send(res, 200, { consents }); }
      if (p === '/api/auth/email/start') { await readBody(req); return send(res, 200, { ok: true }); }
      if (p === '/api/auth/email/verify') { const b = await readBody(req); if (b.code !== '123456') return send(res, 400, { error: 'bad_code' }); session = { id: 'u1', email: b.email }; return send(res, 200, { ok: true, user: session }); }
      if (p === '/api/auth/google/nonce') return send(res, 200, { nonce: 'dev', client_id: null });
      if (p.startsWith('/api/auth/passkey')) return send(res, 501, { error: 'not_in_mock' });
      if (p === '/api/auth/logout') { session = null; return send(res, 200, { ok: true }); }
      if (p === '/api/auth/sessions') return send(res, 200, { sessions: session ? [{ id: 's1', current: true, created_at: ago(0), ua: 'Mock' }] : [] });
      if (p === '/api/auth/passkeys') return send(res, 200, { passkeys: [] });
      if (p === '/api/me/delete-request') return send(res, 200, { confirm_token: 'tok' });
      if (p === '/api/me/delete') { session = null; profileStore = null; return send(res, 200, { ok: true }); }
      if (p === '/api/me/export') return send(res, 200, { user: session, profile: profileStore });
      return send(res, 404, { error: 'not_found' });
    }
    let f = path.join(ROOT, path.normalize(p).replace(/^(\.\.[/\\])+/, ''));
    if (!f.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(ROOT, 'index.html');
    res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-cache' }); fs.createReadStream(f).pipe(res);
  } catch (e) { console.error(e); send(res, 500, { error: String(e.message || e) }); }
}).listen(PORT, '127.0.0.1', () => console.log(`mock en http://127.0.0.1:${PORT}`));
