import { CONFIG } from './config.js';
import { store } from './state.js';
import { deriveGoodBad, parseQty, kindOf, isLiquid } from './score.js';

const TIMEOUT = 9000;
async function req(method, path, body, { timeout = TIMEOUT } = {}) {
  if (!CONFIG.authEnabled && /^\/api\/(me|auth)(\/|$)/.test(path)) return { ok: false, status: 0, data: null, error: 'auth_disabled' };
  const ctl = new AbortController(); const id = setTimeout(() => ctl.abort(), timeout);
  try {
    const r = await fetch(path, { method, signal: ctl.signal, credentials: 'same-origin', headers: body ? { 'content-type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined });
    let data = null; const ct = r.headers.get('content-type') || '';
    if (ct.includes('json')) { try { data = await r.json(); } catch { /* vacío */ } }
    return { ok: r.ok, status: r.status, data };
  } catch (e) { return { ok: false, status: 0, data: null, offline: true, error: String(e) }; } finally { clearTimeout(id); }
}
export const get = (p, o) => req('GET', p, null, o);
export const post = (p, b, o) => req('POST', p, b || {}, o);
export const put = (p, b) => req('PUT', p, b || {});
export const del = (p) => req('DELETE', p);
/** Endpoint ausente (404 sin cuerpo del API, 405, 501, 503 no configurado): se avisa y se sigue como invitado. */
export const missing = (r) => !r.ok && ([405, 501].includes(r.status) || (r.status === 404 && !(r.data && r.data.error)) || (r.status === 503 && r.data && /not_configured/.test(r.data.error || '')));

export const HEALTH_TEXT_VERSION = 'health-2026-12-v1';
const SEV = { severe: 'grave', intolerance: 'intolerancia', preference: 'preferencia' };
/** Perfil local -> formato del servidor (claves con prefijo, severidades en español). Las condiciones solo con consentimiento. */
export function toServerProfile(p, consent) {
  return {
    allergies: Object.entries(p.allergies || {}).map(([k, s]) => ({ key: 'al_' + k, severity: SEV[s] || 'grave' })),
    intolerances: (p.intolerances || []).map((k) => 'in_' + k), diets: (p.diets || []).map((k) => 'd_' + k),
    conditions: consent ? (p.conditions || []).map((k) => 'c_' + k) : [], custom_avoid: (p.custom || []).filter((s) => s.length >= 3), traces_matter: true,
  };
}
export function fromServerProfile(sp) {
  const strip = (k) => String(k).replace(/^(al|in|d|c)_/, '');
  const back = { grave: 'severe', intolerancia: 'intolerance', preferencia: 'preference' };
  const allergies = {}; (sp.allergies || []).forEach((a) => { allergies[strip(a.key)] = back[a.severity] || 'severe'; });
  return { allergies, intolerances: (sp.intolerances || []).map(strip), diets: (sp.diets || []).map(strip), conditions: (sp.conditions || []).map(strip), custom: sp.custom_avoid || [] };
}

/* ---------- producto ---------- */
export async function fetchProduct(ean) {
  const r = await get(`/api/product/${ean}`);
  if (r.offline) { const c = store.cached(ean); return c ? { status: 'cached', data: c } : { status: 'offline' }; }
  if (r.ok && r.data && r.data.found !== false) { const { personal, ...pub } = r.data; store.cacheProduct(ean, pub); return { status: 'ok', data: r.data }; }
  if (r.status === 404) return { status: 'unknown', gtin: r.data && r.data.gtin_valid };
  return { status: 'error', code: r.status };
}
/** Capa personal para invitados: el perfil viaja por POST y el servidor no guarda nada. */
export async function fetchFit(ean, profile, consent) {
  const r = await post(`/api/product/${ean}/fit`, { profile: toServerProfile(profile, consent), health_consent: !!consent });
  return r.ok && r.data ? r.data : null;
}
export async function searchProducts(q) {
  const r = await get('/api/search?q=' + encodeURIComponent(q));
  if (r.offline) return { offline: true, results: [] };
  return { results: (r.data && r.data.results) || [] };
}
export async function fetchAlternatives(ean, mode) {
  const r = await get(`/api/alternatives/${ean}?mode=${mode === 'score' ? 'score' : 'easy'}`);
  if (r.ok && r.data) return { ok: true, data: r.data };
  return { ok: false, missing: missing(r), offline: !!r.offline };
}
export async function fetchSimilar(ean) {
  const r = await get(`/api/similar/${ean}`);
  return r.ok && r.data ? { ok: true, data: r.data } : { ok: false };
}
export async function scanMiss(ean, note) {
  const r = await post('/api/scan-miss', { ean, note: note || undefined });
  if (!r.ok) { const q = JSON.parse(localStorage.getItem('ads.queue') || '[]'); if (!q.includes(ean)) q.push(ean); localStorage.setItem('ads.queue', JSON.stringify(q)); }
  return r;
}
export async function flushQueue() {
  let q; try { q = JSON.parse(localStorage.getItem('ads.queue') || '[]'); } catch { q = []; }
  if (!q.length || !navigator.onLine) return;
  const left = [];
  for (const e of q) { const r = await post('/api/scan-miss', { ean: e }); if (!r.ok && !(r.status >= 400 && r.status < 500)) left.push(e); }
  localStorage.setItem('ads.queue', JSON.stringify(left));
}
export const sendReport = (ean, text) => post('/api/report', { ean, text });

/* ---------- normalización de /api/product/:ean ---------- */
const stripAcc = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
export const bandKey = (b) => { const k = stripAcc(b).replace(/\s+/g, ''); return ['excelente', 'bueno', 'regular', 'malo'].includes(k) ? k : 'nodata'; };
const SEAL_KEY = { grasas_saturadas: 'grasas_sat', grasas_sat: 'grasas_sat' };
const ALERT_TYPE = { recall: 'retiro', fraud: 'fraudulento', noncompliance: 'incumplimiento' };

export function normalize(resp) {
  const p = resp.product || {}, nut = resp.nutrition || {}, p100 = nut.per_100 || {}, pServ = nut.per_serving || {};
  const hasNutrition = Object.keys(p100).length > 0;
  const ing = resp.ingredients || {};
  const liquid = isLiquid(p.quantity, p.name);
  const sc = resp.score || {};
  const score = sc.value != null ? { value: Math.round(sc.value), band: bandKey(sc.band), parts: sc.parts || null, caps: sc.caps || [], confidence: sc.confidence, label: sc.confidence_label, reasons: sc.reasons || [] } : null;
  const d = hasNutrition ? deriveGoodBad(p100, liquid) : { good: [], bad: [] };
  const img = p.image || {};
  const images = [...(img.fallbacks || [])]; if (img.thumb) images.push(img.thumb);
  const sealsB = resp.seals || {};
  return {
    ean: String(p.ean || resp.ean), name: p.name || '', brand: p.brand || '', quantity: p.quantity || '', category: p.category || '', domain: p.domain || 'food', images,
    ingredients: ing.text || '', ingList: ing.list || [], serverAdditives: ing.additives || [], allergens: ing.allergens_declared || [],
    p100, pServ, servingG: nut.serving_g || null, basis: nut.basis || '', labelIssues: nut.label_issues || [], liquid, hasNutrition, hasIngredients: !!(ing.text && String(ing.text).trim()),
    flags: (resp.flags && resp.flags.raw) || null, claims: (resp.flags && resp.flags.claims) || [],
    seals: (sealsB.computed || []).map((k) => SEAL_KEY[k] || k), sealsPrinted: sealsB.printed || [], sealsMismatch: !!sealsB.mismatch, sealsNote: sealsB.note || null, noSealsNote: sealsB.no_seals_note || null,
    kind: kindOf((resp.why && resp.why.kind) || sc.model, p.domain), why: resp.why || null, dataQuality: resp.data_quality || null,
    score, verdict: resp.verdict || null, good: d.good, bad: d.bad, personal: resp.personal || null,
    price: resp.price && resp.price.available ? resp.price : null, stores: resp.stores || [],
    alerts: (resp.alerts || []).filter((a) => !a.learn_more_only).map((a) => ({ type: ALERT_TYPE[a.severity] || 'incumplimiento', title: a.title, date: a.date, url: a.pdf || a.url })),
    source: p.data_source ? (/off|openfood/i.test(p.data_source) ? 'store' : 'label') : (hasNutrition ? 'store' : 'none'),
    estimated: sc.confidence != null && sc.confidence < 0.5, disclaimer: resp.disclaimer || null, attribution: resp.attribution || null, qty: parseQty(p.quantity || p.name),
  };
}

/* ---------- autenticación (rutas reales del Worker) ---------- */
export const auth = {
  me: () => get('/api/me'),
  emailStart: (email, over18) => post('/api/auth/email/start', { email, over18: over18 === true }),
  emailVerify: (email, code) => post('/api/auth/email/verify', { email, code }),
  googleNonce: () => get('/api/auth/google/nonce'),
  googleCredential: (credential, nonce, over18) => post('/api/auth/google', { credential, nonce, over18: over18 === true }),
  googleRedirect: (over18) => `/api/auth/google/start?over18=${over18 ? 1 : 0}`,
  passkeyLoginOptions: () => post('/api/auth/passkey/login/options', {}),
  passkeyLoginVerify: (challengeId, credential) => post('/api/auth/passkey/login/verify', { challengeId, credential }),
  passkeyRegOptions: () => post('/api/auth/passkey/register/options', {}),
  passkeyRegVerify: (challengeId, credential, label) => post('/api/auth/passkey/register/verify', { challengeId, credential, label }),
  passkeys: () => get('/api/auth/passkeys'),
  sessions: () => get('/api/auth/sessions'),
  logout: () => post('/api/auth/logout', {}),
  getProfile: () => get('/api/me/profile'),
  saveProfile: (profile, consent) => put('/api/me/profile', { profile: toServerProfile(profile, consent), health_consent: consent ? { granted: true, text_version: HEALTH_TEXT_VERSION } : undefined }),
  setConsent: (granted) => post('/api/me/consents', { scope: 'health', granted, text_version: granted ? HEALTH_TEXT_VERSION : 'revoked' }),
  family: () => get('/api/me/family'),
  deleteRequest: () => post('/api/me/delete-request', {}),
  deleteConfirm: (confirm_token) => post('/api/me/delete', { confirm_token }),
  exportData: () => get('/api/me/export'),
};
