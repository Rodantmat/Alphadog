import { h, icon, mount, toast, add, debounce } from '../util.js';
import { t, lang, LANGS } from '../i18n.js';
import { store } from '../state.js';
import * as api from '../api.js';
import * as sess from '../session.js';
import { CONFIG } from '../config.js';
import { openSheet, noteBox } from './common.js';
import { isIOS, isStandalone } from '../scanner.js';

const STORES = ['D1', 'Ara', 'Olímpica', 'Éxito', 'Jumbo', 'Carulla', 'Alkosto', 'Makro', 'PriceSmart', 'Farmatodo', 'Cruz Verde'];

export function renderSettings(root, ctx) {
  const s = store.settings(), user = store.user(), prof = store.profile();
  const n = Object.keys(prof.allergies).length + prof.intolerances.length + prof.diets.length + (store.consent() ? prof.conditions.length : 0);
  const groups = [];
  const G = (id, title, ic, ...rows) => { groups.push({ id, el: h('section', { class: 'card settings-group', 'aria-labelledby': 'g-' + id, dataset: { g: id } }, h('h2', { id: 'g-' + id }, icon(ic), title), ...rows) }); };
  const row = (label, control, help, key) => h('div', { class: 'srow', dataset: { k: (label + ' ' + (help || '') + ' ' + (key || '')).toLowerCase() } }, h('div', { class: 'l' }, h('b', null, label), help ? h('span', { class: 'small muted' }, help) : null), control);
  const sw = (label, checked, onchange, help) => row(label, h('label', { class: 'switch' }, h('input', { type: 'checkbox', checked, 'aria-label': label, onchange: (e) => onchange(e.target.checked) })), help);
  const btn = (label, ic, fn, cls = 'quiet') => h('button', { class: 'btn ' + cls, type: 'button', onclick: fn }, ic ? icon(ic) : null, label);

  /* cabecera de perfil */
  const head = h('section', { class: 'profile-card' }, h('img', { src: '/icons/icon-192.png', width: 64, height: 64, alt: '' }),
    h('div', { class: 'grow' }, h('h1', null, user ? user.email : t('set.guest')), h('p', { class: 'small' }, n ? t('home.filters', { n }) : t('home.noprofile'))),
    user || !CONFIG.authEnabled ? null : btn(t('login.title'), 'i-user', () => ctx.go('#/bienvenida'), 'cta'));

  if (CONFIG.authEnabled) G('acct', t('set.account'), 'i-user',
    user ? row(t('set.email'), h('span', { class: 'muted' }, user.email)) : row(t('set.guest'), btn(t('login.title'), 'i-user', () => ctx.go('#/bienvenida')), t('set.guest_help')),
    user && sess.passkeySupported() ? row(t('set.passkey'), btn(t('set.passkey_create'), 'i-key', async () => { const r = await sess.passkeyRegister(); toast(r.status === 'ok' ? t('set.passkey_ok') : r.status === 'stub' ? t('login.stub') : t('login.error')); }), t('set.passkey_help')) : null,
    user ? row(t('set.sessions'), btn(t('set.sessions_view'), 'i-list', () => sessionsSheet())) : null,
    user ? row(t('set.logout'), btn(t('set.logout'), null, async () => { await sess.logout(); toast(t('set.logout_ok')); ctx.go('#/bienvenida'); })) : null);

  G('restr', t('set.restrictions'), 'i-leaf',
    row(t('set.my_filters'), btn(t('home.edit_profile'), 'i-gear', () => ctx.go('#/perfil')), n ? t('home.filters', { n }) : t('home.noprofile')),
    row(t('set.health_consent'), store.consent() ? btn(t('ob.cons.withdraw'), null, async () => { store.revokeConsent(); if (user) await api.auth.setConsent(false); toast(t('set.consent_off')); renderSettings(root, ctx); }, 'danger') : h('span', { class: 'muted' }, t('set.no_consent')), t('set.health_help')),
    row(t('set.family'), h('span', { class: 'muted' }, t('set.family_soon')), t('set.family_help')));

  G('notif', t('set.notifications'), 'i-bell',
    sw(t('set.n.safety'), true, () => {}, t('set.n.safety_help')),
    ...['price', 'alt', 'reform', 'tips'].map((k) => sw(t('set.n.' + k), !!s.alerts[k], (v) => store.saveSettings({ alerts: { ...store.settings().alerts, [k]: v } }), k === 'alt' || k === 'tips' ? t('set.n.limit') : null)),
    row(t('set.n.channel'), h('select', { 'aria-label': t('set.n.channel'), onchange: (e) => store.saveSettings({ channel: e.target.value }) }, ['email', 'push'].map((c) => h('option', { value: c, selected: s.channel === c }, t('set.n.ch.' + c))))),
    sw(t('set.n.quiet'), s.quiet, (v) => store.saveSettings({ quiet: v }), t('set.n.quiet_help')),
    row(t('set.n.push'), btn(t('set.n.push_btn'), 'i-bell', () => pushPrompt()), isStandalone() ? t('set.n.push_help') : t('set.n.push_install')));

  G('stores', t('set.stores'), 'i-store', h('p', { class: 'small muted' }, t('set.stores_help')), h('div', { class: 'chips', role: 'group', 'aria-label': t('set.stores') }, STORES.map((x) => h('button', { class: 'chip', type: 'button', 'aria-pressed': String(s.stores.includes(x)), onclick: (e) => { const cur = store.settings().stores; const nx = cur.includes(x) ? cur.filter((y) => y !== x) : [...cur, x]; store.saveSettings({ stores: nx }); e.currentTarget.setAttribute('aria-pressed', String(nx.includes(x))); } }, x))));

  G('lang', t('set.language'), 'i-globe', row(t('set.language'), h('select', { 'aria-label': t('set.language'), onchange: async (e) => { store.saveSettings({ lang: e.target.value }); await ctx.reloadLang(); } }, [h('option', { value: 'auto', selected: s.lang === 'auto' }, t('set.auto')), ...LANGS.map(([c, n2]) => h('option', { value: c, selected: s.lang === c }, n2))])));

  G('look', t('set.appearance'), 'i-moon',
    row(t('set.theme'), h('select', { 'aria-label': t('set.theme'), onchange: (e) => { store.saveSettings({ theme: e.target.value }); ctx.applyTheme(); } }, ['auto', 'light', 'dark'].map((v) => h('option', { value: v, selected: s.theme === v }, t('set.theme.' + v))))),
    sw(t('set.cb'), s.cb, (v) => { store.saveSettings({ cb: v }); ctx.applyTheme(); }, t('set.cb_help')),
    sw(t('set.simple'), s.simple, (v) => { store.saveSettings({ simple: v }); ctx.applyTheme(); }, t('set.simple_help')),
    sw(t('set.easy'), s.easy, (v) => { store.saveSettings({ easy: v }); ctx.applyTheme(); }, t('set.easy_help')),
    sw(t('set.beep'), !!s.beep, (v) => store.saveSettings({ beep: v })),
    row(t('set.textsize'), h('span', { class: 'small muted' }, t('set.textsize_help'))));

  G('priv', t('set.privacy'), 'i-lock',
    row(t('set.export'), btn(t('set.export_btn'), 'i-down2', () => exportData(user))),
    row(t('set.consents'), btn(t('set.consents_view'), 'i-list', () => consentsSheet(user)), t('set.consents_help')),
    deleteRow(user, ctx, root));

  G('help', t('set.help'), 'i-help',
    row(t('set.method'), btn(t('set.method_btn'), 'i-book', () => methodSheet())),
    row(t('set.legal'), btn(t('set.legal_btn'), 'i-info', () => legalSheet())),
    !isStandalone() ? row(t('set.install'), btn(t('set.install_btn'), 'i-down2', () => ctx.install()), isIOS() ? t('set.install_ios') : null) : null);

  const q = h('input', { id: 'sset', type: 'search', placeholder: t('set.search'), 'aria-label': t('set.search') });
  const empty = h('p', { class: 'muted', hidden: true }, t('set.search_none'));
  q.addEventListener('input', debounce(() => {
    const v = q.value.trim().toLowerCase(); let any = false;
    groups.forEach((g) => { let vis = 0; g.el.querySelectorAll('.srow').forEach((r) => { const m = !v || r.dataset.k.includes(v); r.hidden = !m; if (m) vis++; }); const showAll = !v; const t2 = g.el.querySelector('h2').textContent.toLowerCase().includes(v); g.el.hidden = !(showAll || vis || t2); if (t2 && v) g.el.querySelectorAll('.srow').forEach((r) => { r.hidden = false; }); if (!g.el.hidden) any = true; });
    empty.hidden = any;
  }, 120));
  mount(root, h('div', { class: 'stack' }, head, h('div', { class: 'searchbar solid' }, icon('i-search'), q), empty, ...groups.map((g) => g.el), h('p', { class: 'small muted', style: 'text-align:center' }, t('app.name') + ' · v0.1 (prueba interna)')));
}

function deleteRow(user, ctx, root) {
  const slot = h('div', { class: 'srow', dataset: { k: 'eliminar borrar cuenta datos delete' } });
  let armed = false, token = null;
  const draw = () => {
    mount(slot, h('div', { class: 'l' }, h('b', null, user ? t('set.delete') : t('set.wipe')), h('span', { class: 'small muted' }, armed ? t('set.delete_confirm') : (user ? t('set.delete_help') : t('set.wipe_help')))),
      h('div', { class: 'rowx' }, armed ? h('button', { class: 'btn quiet', type: 'button', onclick: () => { armed = false; token = null; draw(); } }, t('common.cancel')) : null,
        h('button', { class: 'btn danger' + (armed ? ' solid' : ''), type: 'button', onclick: async () => {
          if (!armed) { // toque 1: pide la confirmación firmada (cuenta) y arma el botón
            if (user) { const r = await api.auth.deleteRequest(); if (!r.ok) { toast(t('login.error')); return; } token = r.data.confirm_token; }
            armed = true; draw(); return;
          }
          if (user) { const r = await api.auth.deleteConfirm(token); if (!r.ok) { toast(t('login.error')); armed = false; draw(); return; } }
          store.wipe(); toast(t('set.deleted')); ctx.go('#/bienvenida');
        } }, icon('i-trash'), armed ? t('set.delete_yes') : (user ? t('set.delete') : t('set.wipe')))));
  };
  draw(); void root; return slot;
}
async function exportData(user) {
  let data = store.exportAll();
  if (user) { const r = await api.auth.exportData(); if (r.ok) data = { local: data, account: r.data }; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })); a.download = 'alphadog-salud-mis-datos.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
async function consentsSheet(user) {
  const c = store.consent();
  openSheet({ title: t('set.consents'), drawer: true, body: async (b) => {
    add(b, c ? h('div', { class: 'note good' }, icon('i-check'), h('div', null, h('b', null, t('set.consent_health')), h('p', { class: 'small' }, `${c.version} · ${new Date(c.ts).toLocaleString(lang(), { timeZone: 'America/Bogota' })}`))) : h('p', { class: 'muted' }, t('set.no_consent')));
    if (user) { const r = await api.get('/api/me/consents'); if (r.ok) add(b, h('ul', { class: 'list' }, (r.data.consents || []).map((x) => h('li', null, h('div', { class: 'lrow' }, icon(x.granted ? 'i-check' : 'i-close'), h('div', { class: 't' }, h('b', null, x.scope), h('span', { class: 'small muted' }, `${x.text_version} · ${new Date(x.at).toLocaleString(lang(), { timeZone: 'America/Bogota' })}`))))))); }
    add(b, h('p', { class: 'small muted' }, t('ob.cons.d', { who: CONFIG.controllerName, contact: CONFIG.controllerContact })));
  } });
}
function methodSheet() { openSheet({ title: t('method.title'), drawer: true, body: (b) => add(b, h('p', null, t('method.intro')), h('p', null, t('method.how')), h('p', { class: 'small muted' }, t('method.opinion')), h('p', { class: 'small muted' }, t('method.lifestyle')), h('p', { class: 'small muted' }, t('disc.neutral'))) }); }
function legalSheet() { openSheet({ title: t('set.legal'), drawer: true, body: (b) => add(b, h('p', null, t('disc.short')), h('p', null, t('disc.neutral')), h('p', { class: 'small muted' }, t('legal.credits')), noteBox('info', t('legal.nutriscore'))) }); }
function pushPrompt() {
  if (!('Notification' in window)) return toast(t('set.n.unsupported'));
  openSheet({ title: t('set.n.pre_t'), drawer: true, body: (b, a) => add(b, h('p', null, t('set.n.pre_b')), h('button', { class: 'btn primary block', type: 'button', onclick: async () => { const p = await Notification.requestPermission(); a.close(); toast(p === 'granted' ? t('set.n.on') : t('set.n.off')); } }, icon('i-bell'), t('set.n.pre_go')), h('button', { class: 'btn text block', type: 'button', onclick: () => a.close() }, t('common.later'))) });
}

async function sessionsSheet() {
  const r = await api.auth.sessions();
  const list = r.ok && r.data.sessions ? r.data.sessions : [];
  openSheet({ title: t('set.sessions'), drawer: true, body: (b) => {
    if (!list.length) return add(b, h('p', { class: 'muted' }, t('set.sessions_none')));
    add(b, h('ul', { class: 'list' }, list.map((x) => h('li', null, h('div', { class: 'lrow' }, icon('i-lock'), h('div', { class: 't' }, h('b', null, x.current ? t('set.this_device') : t('set.other_device')), h('span', { class: 'small muted' }, new Date(x.last_seen_at || x.created_at).toLocaleDateString(lang()))))))));
  } });
}
