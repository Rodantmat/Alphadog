const NS = 'http://www.w3.org/2000/svg';
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
/** Constructor de nodos DOM. Nunca usa innerHTML: todo el texto va por textContent (sin XSS). */
export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === 'html') throw new Error('html no permitido');
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  add(el, kids);
  return el;
}
export function add(el, kids) {
  for (const k of (Array.isArray(kids) ? kids : [kids]).flat(Infinity)) {
    if (k == null || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return el;
}
export function icon(name, cls = '') {
  const s = document.createElementNS(NS, 'svg');
  s.setAttribute('class', 'i ' + cls); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
  const u = document.createElementNS(NS, 'use'); u.setAttribute('href', '#' + name); s.append(u);
  return s;
}
export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
export function mount(el, ...kids) { clear(el); return add(el, kids); }

let cop;
export function fmtCOP(n) {
  if (n == null || Number.isNaN(+n)) return '';
  cop = cop || new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
  return cop.format(Math.round(n)).replace(/\u00a0/g, ' ');
}
export function fmtNum(n, lang = 'es-CO', max = 1) {
  if (n == null || Number.isNaN(+n)) return '';
  return new Intl.NumberFormat(lang === 'es-CO' ? 'es-CO' : lang, { maximumFractionDigits: max }).format(+n);
}
export function fmtDate(iso, lang) {
  const d = new Date(iso);
  if (Number.isNaN(+d)) return '';
  return new Intl.DateTimeFormat(lang === 'es-CO' ? 'es-CO' : lang, { day: 'numeric', month: 'short', timeZone: 'America/Bogota' }).format(d);
}
export function debounce(fn, ms = 250) { let id; return (...a) => { clearTimeout(id); id = setTimeout(() => fn(...a), ms); }; }
export function toast(msg, ms = 3200) {
  const box = $('#toast'); if (!box) return;
  const d = h('div', null, msg); mount(box, d);
  clearTimeout(toast._t); toast._t = setTimeout(() => clear(box), ms);
}
export function announce(msg) {
  let r = $('#live'); if (!r) { r = h('div', { id: 'live', class: 'vh', 'aria-live': 'assertive', role: 'status' }); document.body.append(r); }
  r.textContent = ''; setTimeout(() => { r.textContent = msg; }, 30);
}
export const tryJSON = (s, d) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
export function b64uToBuf(s) { s = s.replace(/-/g, '+').replace(/_/g, '/'); s += '='.repeat((4 - (s.length % 4)) % 4); const b = atob(s); return Uint8Array.from(b, (c) => c.charCodeAt(0)).buffer; }
export function bufToB64u(buf) { let s = ''; new Uint8Array(buf).forEach((b) => { s += String.fromCharCode(b); }); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }
