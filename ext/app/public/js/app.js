import { $, h, icon, mount, toast, add } from './util.js';
import { detect, setLang, t, lang } from './i18n.js';
import { store } from './state.js';
import * as api from './api.js';
import { CONFIG } from './config.js';
import { isIOS, isStandalone } from './scanner.js';
import { openSheet, closeAllSheets, sheetsOpen } from './views/common.js';
import { openProduct } from './views/result.js';
import { renderWelcome } from './views/welcome.js';
import { renderOnboarding } from './views/onboarding.js';
import { renderScan, openCode } from './views/scan.js';
import { renderHome, renderSearch, renderHistory } from './views/home.js';
import { renderSettings } from './views/settings.js';
import * as sess from './session.js';

const TABS = [['#/inicio', 'i-home', 'nav.home'], ['#/buscar', 'i-search', 'nav.search'], ['#/escanear', 'i-scan', 'nav.scan'], ['#/historial', 'i-list', 'nav.history'], ['#/ajustes', 'i-user', 'nav.profile']];
let cleanup = null, deferred = null, suppressPop = false;

const ctx = {
  go(hash) { if (location.hash === hash) render(); else location.hash = hash; },
  open(ean, opts) { const onScan = location.hash === '#/escanear'; if (!onScan && !sheetsOpen()) history.pushState({ sheet: 1 }, ''); openProduct(ean, ctx, opts || {}); },
  demo() { ctx.open(CONFIG.demoEan); },
  applyTheme,
  async reloadLang() { await setLang(detect(store.settings().lang)); document.title = t('app.name'); render(); },
  install,
  afterScan(n) { if (n === 2 && deferred) setTimeout(() => install(), 1200); },
  offerPasskey() {
    openSheet({ title: t('pk.title'), drawer: true, body: (b, a) => add(b, h('p', null, t('pk.body')), h('button', { class: 'btn primary block', type: 'button', onclick: async () => { const r = await sess.passkeyRegister(); a.close(); toast(r.status === 'ok' ? t('set.passkey_ok') : r.status === 'cancel' ? t('pk.cancel') : t('login.error')); } }, icon('i-key'), t('set.passkey_create')), h('button', { class: 'btn text block', type: 'button', onclick: () => a.close() }, t('common.later'))) });
  },
  onSheetClosed() { const sc = $('#app')._scan; if (sc && sc.resume && location.hash === '#/escanear') sc.resume(); },
};
ctx.afterScanHook = ctx.afterScan;
globalThis.__ads = ctx;

function install() {
  if (deferred) { deferred.prompt(); deferred.userChoice.finally(() => { deferred = null; }); return; }
  openSheet({ title: t('inst.title'), drawer: true, body: (b) => add(b, h('p', null, isIOS() ? t('inst.ios') : t('inst.generic')), isIOS() ? h('ol', null, ['1', '2', '3'].map((k) => h('li', null, t('inst.ios' + k)))) : null) });
}
window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); deferred = e; });

export function applyTheme() {
  const s = store.settings(), r = document.documentElement;
  const dark = s.theme === 'dark' || (s.theme === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  r.dataset.theme = dark ? 'dark' : 'light';
  s.cb ? (r.dataset.cb = '1') : delete r.dataset.cb; s.simple ? (r.dataset.simple = '1') : delete r.dataset.simple; s.easy ? (r.dataset.easy = '1') : delete r.dataset.easy;
  document.querySelectorAll('meta[name=theme-color]').forEach((m) => { m.content = dark ? '#121715' : '#F7F3E8'; });
}
function measureText() {
  const k = parseFloat(getComputedStyle(document.documentElement).fontSize) / 16, r = document.documentElement;
  k >= 1.3 ? (r.dataset.big = '1') : delete r.dataset.big; k >= 1.6 ? (r.dataset.big2 = '1') : delete r.dataset.big2;
}

function chrome(screenEl, { nav = true, scanMode } = {}) {
  const top = nav ? h('header', { class: 'topbar' }, h('a', { class: 'brand', href: '#/inicio', 'aria-label': t('app.name') }, h('img', { src: '/icons/icon-192.png', width: 36, height: 36, alt: '' }), h('span', null, t('app.name'))),
    h('button', { class: 'btn icon text', type: 'button', 'aria-label': t('menu.open'), onclick: menu }, icon('i-menu'))) : null;
  const bar = nav ? h('nav', { class: 'tabbar', 'aria-label': t('nav.main') }, TABS.map(([hash, ic, key]) => h('a', { class: 'tab' + (hash === '#/escanear' ? ' scan' : ''), href: hash, 'aria-current': location.hash === hash ? 'page' : null }, hash === '#/escanear' ? h('span', { class: 'disc' }, icon(ic)) : icon(ic), h('span', null, t(key))))) : null;
  void scanMode; return [top, screenEl, bar];
}
function menu() {
  openSheet({ title: t('menu.title'), drawer: true, body: (b, a) => {
    const item = (ic, label, fn) => h('li', null, h('button', { class: 'lrow', type: 'button', onclick: () => { a.close(); fn(); } }, icon(ic), h('div', { class: 't' }, h('b', null, label)), icon('i-chev')));
    add(b, h('ul', { class: 'list' }, item('i-gear', t('menu.settings'), () => ctx.go('#/ajustes')), item('i-leaf', t('menu.restrictions'), () => ctx.go('#/perfil')), item('i-book', t('menu.method'), () => ctx.go('#/ajustes')), item('i-info', t('menu.legal'), () => ctx.go('#/ajustes')), isStandalone() ? null : item('i-down2', t('set.install'), install)));
  } });
}

function render() {
  if (cleanup) { cleanup(); cleanup = null; }
  const route = (location.hash || '').replace(/^#/, '') || '/';
  const app = $('#app'); app._scan = null;
  const s = store.settings();
  let r = route;
  if (r === '/' || r === '') r = !s.welcomed && !store.user() && !store.profile().done ? '/bienvenida' : '/inicio';
  const m = r.match(/^\/p\/(\d{6,14})$/);
  if (m) { ctx.go('#/inicio'); setTimeout(() => ctx.open(m[1]), 0); return; }
  const el = h('main', { id: 'main', class: 'screen', tabindex: '-1' });
  const navless = ['/bienvenida', '/perfil'].includes(r);
  if (navless) el.classList.add('nonav');
  mount(app, ...chrome(el, { nav: !navless }));
  if (r === '/bienvenida') renderWelcome(el, ctx);
  else if (r === '/perfil') { const o = renderOnboarding(el, ctx); cleanup = () => o.destroy(); }
  else if (r === '/escanear') { const sc = renderScan(el, ctx); app._scan = sc; cleanup = () => sc.destroy(); }
  else if (r === '/buscar') renderSearch(el, ctx);
  else if (r === '/historial') renderHistory(el, ctx);
  else if (r === '/ajustes') renderSettings(el, ctx);
  else renderHome(el, ctx);
  const boot = $('#boot'); if (boot) { boot.classList.add('gone'); setTimeout(() => boot.remove(), 400); }
  if (!window.__first) { window.__first = true; } else window.scrollTo(0, 0);
}

window.addEventListener('hashchange', () => { if (!suppressPop) { closeAllSheets(); render(); } });
window.addEventListener('popstate', (e) => { if (sheetsOpen() && !(e.state && e.state.sheet)) { suppressPop = true; closeAllSheets(); setTimeout(() => { suppressPop = false; }, 0); } });
window.addEventListener('resize', measureText); window.addEventListener('orientationchange', measureText);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', applyTheme);
window.addEventListener('online', () => api.flushQueue());

(async function boot() {
  store.saveSettings({}); // normaliza claves
  await setLang(detect(store.settings().lang));
  document.title = t('app.name'); applyTheme(); measureText();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
  if (navigator.storage && navigator.storage.persist && store.user()) navigator.storage.persist();
  render();
  api.flushQueue();
  const me = store.user() ? await api.auth.me().catch(() => null) : null; if (me && me.status === 401) store.setUser(null);
  const last = store.last(); if (last && Date.now() - last.t < 30 * 60 * 1000 && !location.hash.includes('escanear')) ctx.open(last.ean);
  void openCode;
})();
