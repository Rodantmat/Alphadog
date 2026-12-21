import { tryJSON } from './util.js';
import { CONFIG } from './config.js';
const mem = {};
const ls = (() => { try { localStorage.setItem('ads.t', '1'); localStorage.removeItem('ads.t'); return localStorage; } catch { return null; } })();
function get(k, d) { return ls ? tryJSON(ls.getItem(k), d) : (k in mem ? mem[k] : d); }
function set(k, v) { if (ls) { try { ls.setItem(k, JSON.stringify(v)); } catch { /* cuota */ } } else mem[k] = v; }
const listeners = new Set();
export const on = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
const emit = (what) => listeners.forEach((f) => f(what));

export const DEFAULT_PROFILE = { forWhom: 'me', adult: null, allergies: {}, intolerances: [], diets: [], conditions: [], diabetesType: '', ckdStage: '', highPotassium: false, custom: [], done: false };
export const store = {
  settings: () => ({ lang: 'auto', theme: 'auto', cb: false, simple: false, easy: false, stores: [], alerts: { safety: true, price: false, alt: false, reform: false, tips: false }, channel: 'email', quiet: true, ...get('ads.settings', {}) }),
  saveSettings(p) { const s = { ...this.settings(), ...p }; set('ads.settings', s); emit('settings'); return s; },
  profile: () => ({ ...DEFAULT_PROFILE, ...get('ads.profile', {}) }),
  saveProfile(p) { const s = { ...this.profile(), ...p }; set('ads.profile', s); emit('profile'); return s; },
  /** Consentimiento de datos sensibles (salud): propósito + versión + marca de tiempo. */
  consent: () => get('ads.consent', null),
  giveConsent() { const c = { scope: 'conditions', version: 'health-2026-12-v1', ts: new Date().toISOString() }; set('ads.consent', c); emit('consent'); return c; },
  revokeConsent() { set('ads.consent', null); this.saveProfile({ conditions: [], diabetesType: '', ckdStage: '', highPotassium: false }); emit('consent'); },
  user: () => (CONFIG.authEnabled ? get('ads.user', null) : null),
  setUser(u) { set('ads.user', u); emit('user'); },
  history: () => get('ads.history', []),
  addHistory(item) { const h = this.history().filter((x) => x.ean !== item.ean); h.unshift({ ...item, ts: Date.now() }); set('ads.history', h.slice(0, 200)); emit('history'); },
  removeHistory(ean) { set('ads.history', this.history().filter((x) => x.ean !== ean)); emit('history'); },
  clearHistory() { set('ads.history', []); emit('history'); },
  favs: () => get('ads.favs', []),
  isFav(ean) { return this.favs().some((x) => x.ean === ean); },
  toggleFav(item) { let f = this.favs(); if (f.some((x) => x.ean === item.ean)) f = f.filter((x) => x.ean !== item.ean); else f.unshift(item); set('ads.favs', f); emit('favs'); return f.some((x) => x.ean === item.ean); },
  lists: () => get('ads.lists', [{ id: 'compras', name: 'Mi lista de compras', items: [] }]),
  saveLists(l) { set('ads.lists', l); emit('lists'); },
  scans: () => get('ads.scans', 0),
  bumpScans() { const n = this.scans() + 1; set('ads.scans', n); return n; },
  pcache: () => get('ads.pcache', {}),
  cacheProduct(ean, data) { const c = this.pcache(); c[ean] = { t: Date.now(), d: data }; const keys = Object.keys(c).sort((a, b) => c[b].t - c[a].t).slice(0, 12); const o = {}; keys.forEach((k) => { o[k] = c[k]; }); set('ads.pcache', o); },
  cached: (ean) => (get('ads.pcache', {})[ean] || {}).d || null,
  last: () => get('ads.last', null),
  setLast(v) { set('ads.last', v); },
  wipe() { if (ls) Object.keys(ls).filter((k) => k.startsWith('ads.')).forEach((k) => ls.removeItem(k)); else Object.keys(mem).forEach((k) => delete mem[k]); emit('wipe'); },
  exportAll() { const o = {}; if (ls) Object.keys(ls).filter((k) => k.startsWith('ads.')).forEach((k) => { o[k] = tryJSON(ls.getItem(k)); }); return o; },
};
