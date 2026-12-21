import { h, icon, mount, debounce, add } from '../util.js';
import { t } from '../i18n.js';
import { store } from '../state.js';
import * as api from '../api.js';
import { normalizeGtin } from '../gtin.js';
import { BAND_ICON, bandOf } from '../score.js';
import { thumb, bandWord, emptyState } from './common.js';
import { openCode } from './scan.js';

const imgsOf = (x) => { const i = x.image || {}; return x.images || [...(i.fallbacks || []), i.thumb].filter(Boolean).concat(x.img ? [x.img] : []); };
export function productRow(it, ctx, extra) {
  const band = it.band || bandOf(it.score);
  return h('li', null, h('div', { class: 'lrow' },
    h('button', { class: 'lrow grow', type: 'button', style: 'padding:0;min-height:3.5rem', onclick: () => ctx.open(it.ean) }, thumb(imgsOf(it), 'thumb'),
      h('div', { class: 't' }, h('b', null, it.name), h('span', { class: 'small muted' }, [it.brand, it.quantity].filter(Boolean).join(' · '))),
      it.band || it.score != null ? h('span', { class: 'badge', 'data-band': band }, icon(BAND_ICON[band] || 'i-help'), it.score != null ? `${it.score}` : bandWord(band)) : null),
    extra));
}

export function renderHome(root, ctx) {
  const prof = store.profile(), n = Object.keys(prof.allergies).length + prof.intolerances.length + prof.diets.length + (store.consent() ? prof.conditions.length : 0);
  const hist = store.history().slice(0, 8);
  mount(root, h('div', { class: 'stack' },
    h('header', { class: 'home-head' }, h('div', { class: 'grow' }, h('p', { class: 'small muted' }, t('home.hello')), h('h1', null, t('home.title'))), h('img', { src: '/icons/icon-192.png', width: 56, height: 56, alt: '' })),
    h('button', { class: 'searchbar', type: 'button', onclick: () => ctx.go('#/buscar') }, icon('i-search'), h('span', null, t('search.ph_short'))),
    h('section', { class: 'cta-card' }, h('div', { class: 'grow' }, h('h2', null, t('home.cta_t')), h('p', null, t('home.cta_b'))), h('button', { class: 'btn cta', type: 'button', onclick: () => ctx.go('#/escanear') }, icon('i-scan'), t('nav.scan'))),
    h('section', { class: 'card', 'aria-labelledby': 'hp-h' }, h('h2', { id: 'hp-h' }, icon('i-user'), t('home.profile')),
      n ? h('p', null, t('home.filters', { n })) : h('p', { class: 'muted' }, t('home.noprofile')),
      h('button', { class: 'btn quiet', type: 'button', onclick: () => ctx.go('#/perfil') }, icon('i-gear'), n ? t('home.edit_profile') : t('alerts.cta'))),
    h('section', { class: 'stack-s', 'aria-labelledby': 'hr-h' }, h('div', { class: 'rowx', style: 'justify-content:space-between' }, h('h2', { id: 'hr-h' }, t('home.recent')), hist.length ? h('button', { class: 'link', type: 'button', onclick: () => ctx.go('#/historial') }, t('home.see_all')) : null),
      hist.length ? h('div', { class: 'carousel', role: 'list' }, hist.map((x) => h('button', { class: 'alt', type: 'button', role: 'listitem', onclick: () => ctx.open(x.ean) }, h('div', { class: 'top' }, thumb(imgsOf(x), 'thumb'), h('div', { class: 'grow' }, h('div', { class: 'nm' }, x.name), h('div', { class: 'small muted' }, x.brand || ''))), h('span', { class: 'badge', 'data-band': x.band || 'nodata' }, icon(BAND_ICON[x.band] || 'i-help'), x.score != null ? `${x.score} ${bandWord(x.band)}` : bandWord('nodata')))))
        : emptyState('empty', t('home.empty_t'), t('home.empty_b'), h('button', { class: 'btn primary', type: 'button', onclick: () => ctx.go('#/escanear') }, icon('i-scan'), t('welcome.scan')))),
    h('section', { class: 'note' }, icon('i-leaf'), h('div', null, h('b', null, t('home.tip_t')), h('p', null, t('home.tip_b'))))));
}

export function renderSearch(root, ctx) {
  const list = h('ul', { class: 'list', 'aria-live': 'polite' });
  const status = h('div');
  const inp = h('input', { id: 'sq', type: 'search', inputmode: 'search', enterkeyhint: 'search', autocomplete: 'off', placeholder: t('search.ph'), 'aria-label': t('search.ph') });
  const run = debounce(async () => {
    const v = inp.value.trim();
    mount(list); mount(status);
    if (/^\d{8,14}$/.test(v)) {
      const c = normalizeGtin(v);
      if (c.ok) return mount(status, h('button', { class: 'btn primary block', type: 'button', onclick: () => openCode(v, ctx, {}) }, icon('i-scan'), t('search.open_code', { c: v })));
      return mount(status, h('p', { class: 'muted' }, c.reason === 'check' ? t('scan.bad_check') : t('scan.bad_len')));
    }
    if (v.length < 2) return mount(status, emptyState('search', t('search.start_t'), t('search.start_b')));
    mount(status, h('div', { class: 'skel', style: 'height:4rem' }));
    const r = await api.searchProducts(v); mount(status);
    if (inp.value.trim() !== v) return;
    if (r.offline) return mount(status, emptyState('offline', t('search.offline_t'), t('search.offline_b')));
    if (!r.results.length) return mount(status, emptyState('search', t('search.none_t'), t('search.none_b'), h('button', { class: 'btn quiet', type: 'button', onclick: () => ctx.go('#/escanear') }, icon('i-scan'), t('nav.scan'))));
    add(list, r.results.map((x) => productRow(x, ctx)));
  }, 250);
  inp.addEventListener('input', run);
  mount(root, h('div', { class: 'stack' }, h('h1', { class: 'vh' }, t('nav.search')), h('div', { class: 'searchbar solid' }, icon('i-search'), inp), status, list));
  run(); setTimeout(() => inp.focus(), 60);
}

export function renderHistory(root, ctx) {
  let tab = sessionStorage.getItem('ads.htab') || 'history';
  function draw() {
    sessionStorage.setItem('ads.htab', tab);
    const tabs = h('div', { class: 'tabs', role: 'tablist' }, ['history', 'favs', 'lists'].map((k) => h('button', { role: 'tab', type: 'button', 'aria-selected': String(tab === k), onclick: () => { tab = k; draw(); } }, t('hist.' + k))));
    const body = h('div', { class: 'stack' });
    if (tab === 'history') {
      const hs = store.history();
      if (!hs.length) add(body, emptyState('empty', t('hist.empty_t'), t('hist.empty_b'), h('button', { class: 'btn primary', type: 'button', onclick: () => ctx.go('#/escanear') }, icon('i-scan'), t('welcome.scan'))));
      else add(body, h('button', { class: 'btn quiet', type: 'button', onclick: () => { store.clearHistory(); draw(); } }, icon('i-trash'), t('hist.clear')), h('ul', { class: 'list' }, hs.map((x) => productRow(x, ctx, h('button', { class: 'btn icon text', type: 'button', 'aria-label': t('hist.delete', { x: x.name }), onclick: () => { store.removeHistory(x.ean); draw(); } }, icon('i-trash'))))));
    } else if (tab === 'favs') {
      const f = store.favs();
      if (!f.length) add(body, emptyState('empty', t('fav.empty_t'), t('fav.empty_b')));
      else add(body, h('ul', { class: 'list' }, f.map((x) => productRow(x, ctx, h('button', { class: 'btn icon text', type: 'button', 'aria-label': t('fav.remove', { x: x.name }), onclick: () => { store.toggleFav(x); draw(); } }, icon('i-heart', 'fill'))))));
    } else {
      store.lists().forEach((l) => add(body, h('section', { class: 'card' }, h('h2', null, l.name), l.items.length ? h('ul', { class: 'list' }, l.items.map((x) => productRow(x, ctx, h('button', { class: 'btn icon text', type: 'button', 'aria-label': t('hist.delete', { x: x.name }), onclick: () => { const all = store.lists(); const L2 = all.find((z) => z.id === l.id); L2.items = L2.items.filter((z) => z.ean !== x.ean); store.saveLists(all); draw(); } }, icon('i-trash'))))) : h('p', { class: 'muted' }, t('list.empty')))));
    }
    mount(root, h('div', { class: 'stack' }, h('h1', null, t('nav.history')), tabs, body));
  }
  draw();
}
