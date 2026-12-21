import { h, icon, $, add, mount } from '../util.js';
import { t } from '../i18n.js';
import { BAND_ICON } from '../score.js';

/* ---------- hojas modales (resultado, cajón, diálogos) ---------- */
const stack = [];
export function sheetsOpen() { return stack.length; }
export function closeAllSheets() { while (stack.length) stack[stack.length - 1].close(true); }
export function openSheet({ title, body, cls = '', drawer = false, big = false, onClose, label }) {
  const root = $('#sheets');
  const prevFocus = document.activeElement;
  const closeBtn = h('button', { class: 'btn icon text', type: 'button', 'aria-label': t('common.close') }, icon('i-close'));
  const head = h('div', { class: 'sheet-head' }, closeBtn, h('h2', { id: 'sh-t' + stack.length }, title || ''));
  const bodyEl = h('div', { class: 'sheet-body ' + cls });
  const sheet = h('div', { class: 'sheet' + (drawer ? ' drawer' : '') + (big ? ' big' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'sh-t' + stack.length, tabindex: '-1' }, head, bodyEl);
  const wrap = h('div', { class: 'sheet-wrap' }, sheet);
  wrap.addEventListener('click', (e) => { if (e.target === wrap) api.close(); });
  const api = {
    el: sheet, body: bodyEl, wrap, head,
    setTitle(x) { $('h2', head).textContent = x; },
    close(silent) {
      const i = stack.indexOf(api); if (i < 0) return; stack.splice(i, 1); wrap.remove();
      document.removeEventListener('keydown', key);
      if (!stack.length) { const app = $('#app'); if (app) app.inert = false; } else stack[stack.length - 1].wrap.inert = false;
      if (prevFocus && prevFocus.focus && document.contains(prevFocus)) prevFocus.focus({ preventScroll: true });
      if (!silent && onClose) onClose();
    },
  };
  const key = (e) => {
    if (stack[stack.length - 1] !== api) return;
    if (e.key === 'Escape') { e.preventDefault(); api.close(); }
    if (e.key === 'Tab') {
      const f = [...sheet.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select,textarea,summary,[tabindex]:not([tabindex="-1"])')].filter((x) => x.offsetParent !== null);
      if (!f.length) return; const a = f[0], z = f[f.length - 1];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    }
  };
  closeBtn.addEventListener('click', () => api.close());
  document.addEventListener('keydown', key);
  if (stack.length) stack[stack.length - 1].wrap.inert = true; else { const app = $('#app'); if (app) app.inert = true; }
  if (label) sheet.setAttribute('aria-label', label);
  stack.push(api); root.append(wrap);
  if (body) body(bodyEl, api);
  sheet.focus({ preventScroll: true });
  return api;
}

/* ---------- puntaje ---------- */
export function bandWord(band) { return t('band.' + band); }
export function scoreRing(value, band) {
  const r = 45, c = 2 * Math.PI * r, has = value != null;
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 100 100'); svg.setAttribute('aria-hidden', 'true');
  const mk = (cls) => { const e = document.createElementNS(NS, 'circle'); e.setAttribute('class', cls); e.setAttribute('cx', 50); e.setAttribute('cy', 50); e.setAttribute('r', r); return e; };
  const trk = mk('trk'), a = mk('arc');
  a.style.strokeDasharray = c; a.style.strokeDashoffset = c;
  svg.append(trk, a);
  requestAnimationFrame(() => requestAnimationFrame(() => { a.style.strokeDashoffset = has ? c * (1 - value / 100) : c; }));
  return h('div', { class: 'ring', 'data-band': band }, svg, h('div', { class: 'disc' }, has ? h('span', null, String(value), h('small', null, '/100')) : icon(BAND_ICON.nodata, 'big')));
}
export function bandBadge(band, text) { return h('span', { class: 'badge', 'data-band': band }, icon(BAND_ICON[band] || 'i-dot'), text || bandWord(band)); }

/* ---------- imágenes con cadena de respaldo (3 enlaces + miniatura R2) y marcador neutro ---------- */
export function thumb(images, cls = 'thumb', alt = '') {
  const box = h('div', { class: cls, 'aria-hidden': alt ? null : 'true' });
  const list = (images || []).slice();
  const ph = () => mount(box, icon('i-pkg'));
  if (!list.length) { ph(); return box; }
  const img = h('img', { alt, loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' });
  let i = 0;
  img.addEventListener('error', () => { i++; if (i < list.length) img.src = list[i]; else ph(); });
  img.src = list[0]; box.append(img);
  return box;
}
export function noteBox(kind, ...kids) {
  const ic = { warn: 'i-tri', bad: 'i-oct', good: 'i-check', info: 'i-info' }[kind] || 'i-info';
  return h('div', { class: 'note ' + (kind === 'info' ? '' : kind) }, icon(ic), h('div', { class: 'grow' }, ...kids));
}
export function disclaimer(extra) {
  return h('footer', { class: 'disclaimer' }, h('p', null, t('disc.short')), h('p', null, t('disc.neutral')), extra ? h('p', null, extra) : null);
}

/** Estados vacíos / error / sin conexión con la mascota del logo. */
export function emptyState(kind, title, body, ...actions) {
  return h('div', { class: 'empty ' + kind }, h('div', { class: 'empty-art', 'aria-hidden': 'true' }, h('img', { src: '/icons/icon-192.png', width: 88, height: 88, alt: '' }), h('span', { class: 'badge-ic' }, icon(kind === 'error' ? 'i-tri' : kind === 'offline' ? 'i-bolt' : kind === 'search' ? 'i-search' : 'i-leaf'))), h('h2', null, title), body ? h('p', { class: 'muted' }, body) : null, actions.length ? h('div', { class: 'rowx', style: 'justify-content:center' }, ...actions) : null);
}
