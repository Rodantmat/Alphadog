import { CONFIG } from '../config.js';
import { h, icon, $, mount, fmtCOP, fmtNum, fmtDate, toast, announce, add } from '../util.js';
import { t, lang } from '../i18n.js';
import { store } from '../state.js';
import * as api from '../api.js';
import { bandOf, BAND_ICON, level, benefitLevel, matchProfile, fromServerPersonal, DAILY, sodiumLimit, scoreState, confidenceOf, whoCapApplied } from '../score.js';
import { flagLabel, optEmoji, parseFlagKey } from '../options.js';
import { storeName, uniqueStores } from '../stores.js';
import { compareHere, locate, similarStore, pricesAround, similarAt, CHAINS } from '../nearby.js';
import { openSheet, scoreRing, bandWord, thumb, noteBox, disclaimer, emptyState } from './common.js';

let additives = null;
async function loadAdditives() { if (!additives) { try { additives = (await (await fetch('/data/additives.json')).json()).map((a) => ({ ...a, rx: new RegExp('(?:^|[^a-z0-9])(?:' + a.re + ')(?![a-z0-9])') })); } catch { additives = []; } } return additives; }
const norm = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const L = () => (lang() === 'es-CO' ? 'es' : 'en');

/** Divide la lista de ingredientes respetando paréntesis. */
export function splitIngredients(s) {
  const out = []; let d = 0, cur = '';
  for (const ch of String(s || '')) {
    if (ch === '(' || ch === '[') d++; if (ch === ')' || ch === ']') d = Math.max(0, d - 1);
    if ((ch === ',' || ch === ';' || (ch === '.' && d === 0)) && d === 0) { if (cur.trim()) out.push(cur.trim()); cur = ''; } else cur += ch;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

/* ---------- sellos octagonales (aspecto oficial blanco y negro; nunca se recolorean) ---------- */
const NS = 'http://www.w3.org/2000/svg';
const SEAL_TXT = { azucares: ['EXCESO EN', 'AZÚCARES'], sodio: ['EXCESO EN', 'SODIO'], grasas_sat: ['EXCESO EN', 'GRASAS', 'SATURADAS'], grasas_trans: ['EXCESO EN', 'GRASAS', 'TRANS'], edulcorantes: ['CONTIENE', 'EDULCORANTES'] };
export const SEAL_RULE_URL = 'https://www.minsalud.gov.co/Normatividad_Nuevo/Resoluci%C3%B3n%20No.%202492de%202022.pdf';
export function sealSvg(code) {
  const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 100 100'); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', t('seal.' + code));
  const mk = (tag, a, txt) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); if (txt) e.textContent = txt; svg.append(e); return e; };
  // Res. 2492/2022 (corr. 254/2023) art. 32.3: todo sello, también el de edulcorantes, es un octágono negro con borde blanco
  mk('polygon', { points: '30,2 70,2 98,30 98,70 70,98 30,98 2,70 2,30', fill: '#000', stroke: '#fff', 'stroke-width': 1 }); mk('polygon', { points: '31,8 69,8 92,31 92,69 69,92 31,92 8,69 8,31', fill: 'none', stroke: '#fff', 'stroke-width': 2 });
  const lines = SEAL_TXT[code] || [code.toUpperCase()];
  const y0 = 50 - ((lines.length - 1) * 11) / 2 + 3;
  lines.forEach((tx, i) => mk('text', { x: 50, y: y0 + i * 11, 'text-anchor': 'middle', fill: '#fff', 'font-family': 'Inter,Arial,sans-serif', 'font-weight': i === 0 && lines.length > 2 ? 600 : 800, 'font-size': i === 0 && lines.length > 2 ? 8 : (tx.length > 11 ? 8.5 : tx.length > 9 ? 10 : 12) }, tx));
  return svg;
}

/* ---------- utilidades de formato ---------- */
const NUT_ROWS = [
  ['energy_kcal', 'kcal', 'major'], ['fat_g', 'g'], ['saturated_fat_g', 'g', 'sub'], ['trans_fat_g', 'g', 'sub'], ['carbohydrates_g', 'g'], ['fiber_g', 'g', 'sub'], ['sugars_g', 'g', 'sub'], ['added_sugars_g', 'g', 'sub'],
  ['protein_g', 'g', 'major'], ['sodium_mg', 'mg', 'major'], ['vitamin_a_ug', 'µg'], ['vitamin_d_ug', 'µg'], ['iron_mg', 'mg'], ['calcium_mg', 'mg'], ['zinc_mg', 'mg'],
];
const n1 = (v) => fmtNum(v, lang(), v < 10 ? 1 : 0);
const daysTxt = (d) => (d == null ? '' : d === 0 ? t('price.today') : t('price.ago', { n: d }));
/** Quita la cantidad entre paréntesis al final del nombre ("Arequipe (500 gr)"): ya se muestra aparte. */
export function cleanName(name) { return String(name || '').replace(/\s*\(\s*\d+(?:[.,]\d+)?\s*(?:g|gr|grs|gramos|kg|ml|l|lt|cc|un|und|unds|uds)\.?\s*\)\s*$/i, '').replace(/\s{2,}/g, ' ').trim() || String(name || ''); }
function qtyFromName(name) { const m = String(name || '').match(/\(\s*(\d+(?:[.,]\d+)?)\s*(g|gr|grs|gramos|kg|ml|l|lt|cc|un|und|unds|uds)\.?\s*\)\s*$/i); return m ? `${m[1]} ${/^gr/i.test(m[2]) ? 'g' : m[2]}` : ''; }
const PUM = (u) => (u ? { value: u.value, per: /L$/.test(u.unit) ? 'L' : 'kg' } : null);

/* ---------- apertura ---------- */
let current = null;
export function openProduct(ean, ctx, opts = {}) {
  if (current) current.close(true);
  const prev = opts.fromScan;
  const sh = openSheet({ title: t('result.title'), big: true, cls: 'result', onClose: () => { current = null; store.setLast(null); ctx.onSheetClosed && ctx.onSheetClosed(); } });
  current = sh;
  mount(sh.body, h('div', { class: 'stack', 'aria-busy': 'true' }, h('div', { class: 'skel', style: 'height:5.5rem' }), h('div', { class: 'skel', style: 'height:8rem' }), h('div', { class: 'skel', style: 'height:6rem' }), h('div', { class: 'skel', style: 'height:6rem' })));
  announce(t('result.loading'));
  api.fetchProduct(ean).then((r) => {
    if (current !== sh) return;
    if (r.status === 'unknown' || r.status === 'offline') return renderUnknown(sh, ean, ctx, r.status === 'offline');
    if (r.status === 'error') return renderError(sh, ean, ctx);
    const vm = api.normalize(r.data);
    vm.cachedOffline = r.status === 'cached';
    store.setLast({ ean, t: Date.now() });
    renderResult(sh, vm, ctx, prev);
  });
  return sh;
}

function renderError(sh, ean, ctx) {
  mount(sh.body, emptyState('error', t('err.title'), t('err.body'), h('button', { class: 'btn primary', type: 'button', onclick: () => openProduct(ean, ctx) }, t('common.retry')), h('button', { class: 'btn quiet', type: 'button', onclick: () => sh.close() }, t('common.close'))));
}

function renderUnknown(sh, ean, ctx, offline) {
  const note = h('textarea', { id: 'um-note', rows: 2, maxlength: 200, 'aria-describedby': 'um-h' });
  sh.setTitle(t('unknown.title'));
  const send = h('button', { class: 'btn primary block', type: 'button', onclick: async (e) => { e.currentTarget.disabled = true; const r = await api.scanMiss(ean, note.value.trim()); toast(r.ok ? t('unknown.thanks') : t('unknown.queued_offline')); sh.close(); } }, icon('i-plus'), t('unknown.notify'));
  mount(sh.body, h('div', { class: 'stack' },
    h('div', { class: 'verdict', 'data-band': 'nodata' }, scoreRing(null, 'nodata'), h('div', { class: 'vtxt' }, h('div', { class: 'vword' }, icon('i-help'), t('band.nodata')), h('p', { class: 'conf' }, offline ? t('unknown.offline') : t('unknown.body')))),
    h('p', { class: 'muted' }, t('unknown.code', { ean })),
    h('div', { class: 'field' }, h('label', { for: 'um-note' }, t('unknown.note')), note, h('p', { id: 'um-h', class: 'small muted' }, t('unknown.note_help'))), send,
    h('button', { class: 'btn quiet block', type: 'button', onclick: () => { sh.close(); ctx.go('#/buscar'); } }, icon('i-search'), t('unknown.search')),
    disclaimer()));
}

/* ---------- insignia de confianza y “sin calificar” ---------- */
const missingText = (list) => list.map((m) => t('missing.' + m)).join(t('missing.and'));
function confidenceBadge(vm) {
  const c = confidenceOf(vm);
  return h('button', { class: 'confbadge', type: 'button', 'data-level': c.level, 'aria-haspopup': 'dialog', onclick: () => confidenceDrawer(vm) }, icon(c.level === 'alta' ? 'i-check' : c.level === 'sin' ? 'i-help' : 'i-info'), h('span', null, t(c.key)));
}
function confidenceDrawer(vm) {
  const c = confidenceOf(vm);
  openSheet({ title: t('confd.title'), drawer: true, body: (b, a) => {
    add(b, h('p', null, h('b', null, t(c.key))), h('p', null, t('confd.' + c.level + (vm.kind === 'food' ? '' : '_other'))),
      c.missing.length ? h('p', null, t('confd.missing', { x: missingText(c.missing) })) : null,
      vm.dataQuality && vm.dataQuality.updated_at ? h('p', { class: 'small muted' }, t('confd.updated', { d: fmtDate(vm.dataQuality.updated_at, lang()) })) : null,
      c.contribute ? h('button', { class: 'btn primary block', type: 'button', onclick: () => { a.close(); contributeSheet(vm); } }, icon('i-plus'), t('contrib.cta')) : null);
  } });
}
function contributeSheet(vm) {
  const c = confidenceOf(vm);
  openSheet({ title: t('contrib.title'), drawer: true, body: (b, a) => {
    const ta = h('textarea', { id: 'ct-note', rows: 3, maxlength: 300 });
    add(b, h('p', null, t('contrib.body')), c.missing.length ? h('p', null, t('confd.missing', { x: missingText(c.missing) })) : null,
      h('p', { class: 'small muted' }, t('contrib.app')),
      h('div', { class: 'field' }, h('label', { for: 'ct-note' }, t('contrib.note')), ta),
      h('button', { class: 'btn primary block', type: 'button', onclick: async (e) => {
        e.currentTarget.disabled = true;
        const text = `[faltan datos: ${c.missing.join(',') || '-'}] ${ta.value}`.trim().slice(0, 500);
        const r = await api.sendReport(vm.ean, text);
        if (!r.ok) { const q = JSON.parse(localStorage.getItem('ads.reports') || '[]'); q.push({ ean: vm.ean, text }); localStorage.setItem('ads.reports', JSON.stringify(q)); }
        toast(r.ok ? t('contrib.thanks') : t('report.saved_local')); a.close();
      } }, t('contrib.send')));
  } });
}

/* ---------- ¿por qué este puntaje? ---------- */
const WHY_ICON = { bad: 'i-tri', good: 'i-check', info: 'i-info' };
function whyList(items) {
  return h('ul', { class: 'why-list' }, items.map((it) => h('li', { 'data-tone': it.tone }, icon(WHY_ICON[it.tone] || 'i-info'),
    h('div', null, h('b', null, it.title), it.detail ? h('p', null, it.detail) : null,
      it.source ? h('p', { class: 'small muted' }, t('why.source') + ' ', it.source.url && it.source.url.startsWith('https://') ? h('a', { href: it.source.url, target: '_blank', rel: 'noopener noreferrer' }, it.source.label) : it.source.label) : null))));
}
const langNote = () => (lang() === 'es-CO' ? null : h('p', { class: 'small muted' }, t('why.lang_note')));
function whyDrawer(items) { openSheet({ title: t('why.title'), drawer: true, body: (b) => { add(b, langNote(), whyList(items), h('p', { class: 'small muted' }, t('disc.neutral'))); } }); }
function renderWhy(vm) {
  const items = (vm.why && vm.why.items) || [];
  if (!items.length) return null;
  const card = h('section', { class: 'card', 'aria-labelledby': 'why-h' }, h('h2', { id: 'why-h' }, icon('i-info'), t(vm.score ? 'why.title' : 'why.title_info')), langNote(), whyList(items.slice(0, 3)));
  if (items.length > 3) card.append(h('button', { class: 'link', type: 'button', onclick: () => whyDrawer(items) }, icon('i-chev'), t('why.all', { n: items.length })));
  return card;
}

export async function renderResult(sh, vm, ctx, fromScan) {
  const profile = store.profile(), consent = !!store.consent();
  const adds = await loadAdditives();
  if (current !== sh) return;
  // la base de aditivos es de comida: no se aplica a cosméticos, aseo ni mascotas
  const food = vm.kind === 'food', state = scoreState(vm);
  const ingr = analyzeIngredients(vm, food ? adds : [], profile);
  let pm;
  const sel = Object.keys(profile.allergies).length + profile.intolerances.length + profile.diets.length + profile.custom.length + (consent ? profile.conditions.length : 0);
  if (vm.personal) pm = fromServerPersonal(vm.personal);
  else if (sel && !vm.cachedOffline) { const f = await api.fetchFit(vm.ean, profile, consent); if (current !== sh) return; pm = f && f.personal ? fromServerPersonal(f.personal) : matchProfile(vm.flags, profile, consent, vm.ingredients); }
  else pm = matchProfile(vm.flags, profile, consent, vm.ingredients);
  // el perfil de una persona no dice nada sobre comida de mascotas
  if (vm.kind === 'pet') pm = { rows: [], unknown: [], selected: 0, hardFail: false };
  const hasData = !!(vm.score || vm.hasNutrition || vm.hasIngredients);
  const gBand = vm.score ? vm.score.band : 'nodata';
  const band = pm.hardFail ? 'noapto' : gBand;
  sh.setTitle(t('result.title'));
  store.addHistory({ ean: vm.ean, name: vm.name, brand: vm.brand, band: gBand, score: vm.score ? vm.score.value : null, img: vm.images[0] || null });
  const nScan = fromScan ? store.bumpScans() : store.scans();
  if (fromScan && ctx.afterScan) ctx.afterScan(nScan);

  /* --- cabecera --- */
  const abtn = (cls, ic, label, extra) => h('button', { class: 'abtn ' + cls, type: 'button', ...extra }, icon(ic), h('span', null, label));
  const favBtn = abtn('', 'i-heart', store.isFav(vm.ean) ? t('act.saved') : t('act.save'), { 'aria-pressed': String(store.isFav(vm.ean)) });
  if (store.isFav(vm.ean)) { favBtn.classList.add('on'); }
  favBtn.addEventListener('click', () => {
    const on = store.toggleFav({ ean: vm.ean, name: vm.name, brand: vm.brand, band: gBand, score: vm.score ? vm.score.value : null, img: vm.images[0] || null });
    favBtn.setAttribute('aria-pressed', String(on)); favBtn.classList.toggle('on', on); mount(favBtn, icon('i-heart', on ? 'fill' : ''), h('span', null, on ? t('act.saved') : t('act.save'))); toast(on ? t('act.saved_toast') : t('act.removed_toast'));
  });
  if (store.isFav(vm.ean)) mount(favBtn, icon('i-heart', 'fill'), h('span', null, t('act.saved')));
  const shareBtn = abtn('', 'i-share', t('act.share'), { onclick: () => share(vm) });
  const listBtn = abtn('', 'i-list', t('act.list'), { onclick: () => listPicker(vm) });
  const repBtn = abtn('', 'i-flag', t('act.report'), { onclick: () => reportSheet(vm) });
  const dName = cleanName(vm.name), qty = vm.quantity || qtyFromName(vm.name);
  const head = h('header', { class: 'phead2' },
    h('div', { class: 'phead' }, thumb(vm.images, 'pic', dName), h('div', { class: 'grow stack-s' }, h('h1', null, dName), h('p', { class: 'meta' }, [vm.brand, qty].filter(Boolean).join(' · ')), food ? h('span', { class: 'src-chip' }, t('src.' + (vm.estimated && vm.score ? 'est' : vm.source === 'label' ? 'label' : vm.source === 'store' ? 'store' : 'none'))) : null)),
    h('div', { class: 'actions4', role: 'group', 'aria-label': t('act.group') }, favBtn, listBtn, shareBtn, repBtn));

  const offline = vm.cachedOffline ? noteBox('info', t('result.offline')) : null;

  /* --- veredicto --- */
  const methodLink = h('button', { class: 'link', type: 'button', onclick: () => methodDrawer(vm, pm, ingr) }, icon('i-info'), t('verdict.breakdown'));
  const word = pm.hardFail ? t('band.noapto') : (vm.score ? bandWord(gBand) : (state === 'info' ? t('verdict.info') : state === 'not_applicable' ? t('verdict.na') : t('band.nodata')));
  const verdict = h('section', { class: 'verdict', 'data-band': band, 'aria-labelledby': 'v-w' },
    scoreRing(vm.score ? vm.score.value : null, gBand),
    h('div', { class: 'vtxt' },
      h('div', { class: 'vword', id: 'v-w', 'data-band': band }, icon(BAND_ICON[band] || 'i-dot'), h('span', null, word)),
      pm.hardFail && vm.score ? h('p', { class: 'conf' }, t('verdict.general', { band: bandWord(gBand), n: vm.score.value })) : null,
      state === 'scored' || state === 'unrated' ? confidenceBadge(vm) : null,
      !vm.score && vm.why && vm.why.summary && lang() === 'es-CO' ? h('p', { class: 'conf' }, vm.why.summary) : null,
      whoCapApplied(vm.score) ? h('span', { class: 'cap-chip' }, icon('i-info'), t('verdict.cap')) : null),
    vm.score ? h('div', { class: 'vlink' }, methodLink) : null);
  if (state === 'unrated') verdict.append(h('div', { class: 'note', style: 'flex-basis:100%' }, icon('i-cam'), h('div', null, h('p', null, t('nodata.ask')), h('button', { class: 'btn primary', type: 'button', onclick: () => contributeSheet(vm) }, icon('i-plus'), t('contrib.cta')))));

  /* --- alertas personales --- */
  const alertCard = vm.kind === 'pet' ? null : renderAlerts(vm, pm, profile, consent, ctx, sh);

  /* --- sellos --- */
  const sealCard = food ? renderSeals(vm, ingr) : null;   // Res. 810/2492 solo aplica a alimentos
  const whyCard = renderWhy(vm);

  /* --- bueno / malo --- */
  const gbCard = food ? renderGoodBad(vm, ingr, hasData) : null;

  /* --- precio / tiendas --- */
  const priceCard = renderPrice(vm);
  const nearCard = renderNearby(vm, ctx, sel > 0);
  const whereCard = renderWhere(vm);

  /* --- alternativas --- */
  const altCard = h('section', { class: 'card', 'aria-labelledby': 'alt-h' }, h('h2', { id: 'alt-h' }, icon('i-leaf'), t('alt.title')), h('div', { class: 'skel', style: 'height:7rem' }));
  const needAlt = hasData && (['malo', 'regular'].includes(gBand) || pm.rows.length || pm.hardFail);
  if (needAlt) loadAlternatives(vm, altCard, ctx, sh, pm, sel); else altCard.hidden = true;

  /* --- ver más --- */
  const nutSec = food ? renderNutrition(vm, profile, consent) : null;
  const ingSec = renderIngredients(vm, ingr);
  const more = h('section', { class: 'card tight', 'aria-label': t('more.title') },
    state === 'not_applicable' || vm.kind === 'pet' ? null : h('button', { class: 'link', type: 'button', onclick: () => compatDrawer(vm, pm, profile, consent) }, icon('i-chev'), t(compatTitle(pm))),
    h('button', { class: 'link', type: 'button', onclick: () => methodDrawer(vm, pm, ingr) }, icon('i-chev'), t('more.method')));

  const recall = (vm.alerts || []).filter((a) => a.type === 'retiro');
  const topInv = recall.length ? renderInvima({ alerts: recall }) : null;
  const rest = (vm.alerts || []).filter((a) => a.type !== 'retiro');
  const inv = rest.length ? renderInvima({ alerts: rest }) : null;
  const colA = h('div', null, verdict, alertCard, sealCard, whyCard, gbCard);
  const colB = h('div', null, altCard, priceCard, nearCard, whereCard);
  mount(sh.body, h('div', { class: 'stack' }, head, offline, topInv,
    h('div', { class: 'rcols' }, colA, colB),
    h('div', { class: 'stack-s' }, nutSec, ingSec, inv, more),
    disclaimer(vm.attribution ? t('disc.off') : null)));
  announce(t('result.found', { name: vm.name, n: vm.score ? vm.score.value : '', band: vm.score ? bandWord(gBand) : t('band.nodata') }));
  sh.el.scrollTop = 0;
}
function openSec(d) { d.open = true; d.scrollIntoView({ block: 'start' }); const s = $('summary', d); if (s) s.focus({ preventScroll: true }); }

/* ---------- análisis de ingredientes ---------- */
export function analyzeIngredients(vm, adds, profile) {
  const items = splitIngredients(vm.ingredients).map((raw) => {
    const n = norm(raw);
    let add = adds.find((a) => a.rx.test(n)) || null;
    if (!add) { const sa = (vm.serverAdditives || []).find((x) => x.name && (n.includes(norm(x.name)) || (x.code && new RegExp('(^|[^a-z0-9])' + norm(x.code).replace(/[^a-z0-9]/g, '') + '([^a-z0-9]|$)').test(n.replace(/[^a-z0-9 ]/g, ''))))); if (sa) add = { id: 'srv-' + sa.code, cls: sa.cls, codes: sa.code, n: { es: sa.name, en: sa.name }, p: { es: sa.note || '', en: sa.note || '' }, ev: 'Moderada' }; }
    return { raw, add };
  });
  const flagged = [];
  for (const [k, f] of Object.entries(vm.flags || {})) if (k.startsWith('al_') && (f[0] === 'contains' || f[0] === 'traces')) (f[1] || []).forEach((r) => flagged.push(norm(r)));
  items.forEach((it) => { const n = norm(it.raw); it.allergen = flagged.some((f) => f && (n.includes(f) || f.includes(n))); });
  const worst = items.map((i) => i.add && i.add.cls).filter(Boolean).sort().reverse()[0] || null;
  return { items, worst, adds: items.filter((i) => i.add) };
}

/* ---------- alertas ---------- */
function renderAlerts(vm, pm, profile, consent, ctx, sh) {
  const card = h('section', { class: 'card', 'aria-labelledby': 'al-h' }, h('h2', { id: 'al-h' }, icon('i-tri'), t('alerts.title')));
  if (!pm.selected) {
    card.classList.add('promo');
    card.append(h('p', { class: 'muted' }, t('alerts.empty')), h('button', { class: 'btn primary', type: 'button', onclick: () => { sh.close(); ctx.go('#/perfil'); } }, icon('i-user'), t('alerts.cta')));
    return card;
  }
  const anyCond = pm.rows.some((r) => r.kind === 'condition');
  pm.rows.forEach((r) => {
    const lab = r.kind === 'custom' ? '' : flagLabel(r.key, lang());
    const det = (r.reasons || []).length ? t('alerts.found', { x: r.reasons.slice(0, 3).join(', ') }) : null;
    let head, cls, ic;
    if (r.kind === 'custom') { head = t('alerts.custom', { x: (r.reasons && r.reasons[0]) || '' }); cls = 'warn'; ic = 'i-tri'; }
    else if (r.kind === 'allergy') { head = r.status === 'contains' ? t('alerts.al.contains', { x: lab }) : t('alerts.al.traces', { x: lab }); cls = r.lvl === 'danger' ? 'danger' : 'warn'; ic = 'i-oct'; }
    else if (r.kind === 'intolerance') { head = t('alerts.in.' + r.status, { x: lab }); cls = 'warn'; ic = 'i-tri'; }
    else if (r.kind === 'diet') { head = r.status === 'no' ? t('alerts.d.no', { x: lab }) : t('alerts.d.caution', { x: lab }); cls = 'check'; ic = 'i-info'; }
    else { head = r.status === 'avoid' ? t('alerts.c.avoid', { x: lab }) : t('alerts.c.caution', { x: lab }); cls = r.lvl === 'danger' ? 'danger' : 'warn'; ic = r.lvl === 'danger' ? 'i-oct' : 'i-tri'; }
    if (r.headline && lang() === 'es-CO') head = r.headline;
    card.append(h('div', { class: 'flagrow ' + cls, role: 'group' }, icon(ic), h('div', { class: 'ft' }, h('strong', null, head), det ? h('span', null, det) : null, r.kind === 'condition' ? h('span', { class: 'small muted' }, t('alerts.doctor')) : null)));
  });
  if (pm.unknown.length) card.append(h('div', { class: 'flagrow unk' }, icon('i-help'), h('div', { class: 'ft' }, h('strong', null, t('alerts.unknown', { n: pm.unknown.length })), h('span', null, vm.hasIngredients ? t('alerts.unknown_why') : t('alerts.unknown_noing')))));
  if (!pm.rows.length && !pm.unknown.length) card.append(h('div', { class: 'flagrow ok' }, icon('i-check'), h('div', { class: 'ft' }, h('strong', null, t('alerts.fits')), h('span', null, t('alerts.check_pack')))));
  const al = Object.keys(profile.allergies || {}).filter((k) => vm.flags && vm.flags['al_' + k] && ['not_detected', 'free'].includes(vm.flags['al_' + k][0]));
  if (al.length) card.append(h('p', { class: 'small muted' }, t('alerts.notfound', { x: al.map((k) => flagLabel('al_' + k, lang()).toLowerCase()).join(', ') })));
  if (anyCond) card.append(h('p', { class: 'small muted' }, t('alerts.doctor')));
  return card;
}

/* ---------- sellos ---------- */
function renderSeals(vm, ingr) {
  const card = h('section', { class: 'card', 'aria-labelledby': 'se-h' }, h('h2', { id: 'se-h' }, icon('i-oct'), t('seals.title')));
  if (vm.seals.length) {
    card.append(h('div', { class: 'seals', role: 'list' }, vm.seals.map((c) => h('figure', { class: 'seal', role: 'listitem', style: 'margin:0' }, sealSvg(c), h('figcaption', null, t('seal.' + c))))));
    card.append(h('p', { class: 'small muted' }, t('seals.computed') + ' ', h('a', { href: SEAL_RULE_URL, target: '_blank', rel: 'noopener noreferrer' }, t('why.see_rule'))));
  } else if (vm.hasNutrition) {
    card.append(h('p', null, t('seals.none')));
    if (vm.noSealsNote) card.append(noteBox('info', t('seals.nosafe')));
  } else card.append(h('p', { class: 'muted' }, t('seals.nodata')));
  if (vm.sealsMismatch) card.append(noteBox('warn', t('seals.mismatch')));
  return card;
}

/* ---------- bueno / malo ---------- */
function gbText(side, it) {
  if (it.text) return { text: it.text, val: it.value || '' };
  const unit = it.unit === 'mg' ? 'mg' : 'g';
  return { text: t(`gb.${side}.${it.key}.${it.lvl}`), val: `${n1(it.v)} ${unit}` };
}
function renderGoodBad(vm, ingr, hasData) {
  const bad = (vm.bad || []).slice(), good = (vm.good || []).slice();
  const extra = ingr.adds.filter((a) => ['A2', 'A3'].includes(a.add.cls)).sort((a, b) => b.add.cls.localeCompare(a.add.cls));
  extra.slice(0, 2).forEach((a) => bad.unshift({ text: t('gb.bad.additive', { x: a.add.n[L()] }), value: '' }));
  if (vm.hasIngredients && !extra.length && !ingr.adds.some((a) => a.add.cls === 'A1')) good.push({ text: t('gb.good.no_additives'), value: '' });
  const card = h('section', { class: 'card', 'aria-labelledby': 'gb-h' }, h('h2', { id: 'gb-h' }, icon('i-check'), t('gb.title')));
  if (!hasData || (!good.length && !bad.length)) { card.append(h('p', { class: 'muted' }, t('gb.none'))); return card; }
  const col = (side, list, ic, title) => list.length ? h('div', { class: side }, h('h3', null, title), h('ul', null, list.slice(0, 3).map((it) => { const x = gbText(side, it); return h('li', null, icon(ic), h('span', null, h('b', null, x.text), x.val ? h('span', { class: 'val' }, '· ' + x.val) : null)); }))) : null;
  card.append(h('div', { class: 'gb' }, col('good', good, 'i-check', t('gb.good')), col('bad', bad, 'i-tri', t('gb.bad'))));
  return card;
}

/* ---------- precio (bloque del servidor: PUM, frescura 7/14 días, cadenas cerradas ocultas) ---------- */
function priceStores(vm) {
  const seen = new Set(), out = [];
  for (const x of (vm.price && vm.price.stores) || []) { const k = uniqueStores([x.store])[0]; if (!k || seen.has(k.key)) continue; seen.add(k.key); out.push(x); }
  return out;
}
function renderPrice(vm) {
  const pr = vm.price;
  const card = h('section', { class: 'card pricecard', 'aria-labelledby': 'pr-h' }, h('h2', { id: 'pr-h' }, icon('i-tag'), t('price.title')));
  if (!pr) { card.append(h('p', { class: 'muted' }, t('price.none'))); return card; }
  if (pr.outdated) { card.append(h('p', { class: 'muted' }, t('price.stale_only')), storesBtn(vm)); return card; }
  const c = pr.cheapest, up = PUM(c.unit_price), name = storeName(c.store);
  const nStores = Math.min(pr.n_stores, priceStores(vm).length || pr.n_stores);
  card.append(h('div', { class: 'pricehead' }, h('span', { class: 'price-main' }, fmtCOP(c.price)), h('span', { class: 'muted small' }, (pr.claim_cheapest_allowed ? t('price.from', { s: name }) : t('price.last', { s: name })) + ' · ' + t('price.seen', { d: daysTxt(c.days) }))));
  if (up) card.append(h('p', { class: 'muted small' }, t('price.pum', { p: fmtCOP(up.value), u: up.per })));
  if (nStores > 1 && pr.max > pr.min) {
    const pos = (v) => ((v - pr.min) / (pr.max - pr.min)) * 100;
    if (pr.claim_cheapest_allowed && pr.savings_vs_avg >= 100) card.append(h('p', { class: 'pill-good' }, icon('i-check'), t('price.save', { s: fmtCOP(pr.savings_vs_avg) })));
    card.append(h('div', { class: 'range', role: 'img', 'aria-label': t('price.range_aria', { a: fmtCOP(pr.min), b: fmtCOP(pr.max), c: fmtCOP(pr.avg) }) }, h('i', { style: 'inset-inline-start:0' }), h('i', { class: 'avg', style: `inset-inline-start:calc(${pos(pr.avg)}% - .1875rem)` }), h('i', { style: 'inset-inline-end:0' })));
    card.append(h('div', { class: 'rangelbl' }, h('span', null, t('price.range', { a: fmtCOP(pr.min), b: fmtCOP(pr.max) })), h('span', null, t('price.avg', { c: fmtCOP(pr.avg), n: nStores }))));
  } else card.append(h('p', { class: 'small muted' }, t('price.one_store', { n: nStores })));
  card.append(storesBtn(vm));
  return card;
}
let storePoints = null;
async function loadStorePoints() { if (!storePoints) { const j = await (await fetch('/api/store-points')).json(); if (!j.points) throw new Error('no points'); storePoints = j.points; } return storePoints; }
const nearOn = () => { try { return localStorage.getItem('ads.near') === '1'; } catch { return false; } };
/** "Price where you are": asks for location only after a tap; afterwards it runs by itself. */
function renderNearby(vm, ctx, restricted) {
  const prices = vm.price ? vm.price.stores : [];
  const body = h('div', null);
  const card = h('section', { class: 'card', 'aria-labelledby': 'near-h' }, h('h2', { id: 'near-h' }, icon('i-store'), t('near.title')), body);
  let simReq = null;
  const loadSimilar = () => (simReq ||= api.fetchSimilar(vm.ean).then((r) => (r.ok ? r.data.items || [] : [])).catch(() => []));
  const muted = (text) => h('p', { class: 'small muted' }, text);
  const chip = (chain, fn) => h('button', { class: 'store more', type: 'button', onclick: fn }, storeName(chain));
  // similar products are not checked against the person's restrictions, so none are suggested when any are set
  const similar = (chains) => {
    const box = h('div', null);
    if (!restricted) loadSimilar().then((items) => {
      const found = similarAt(items, chains);
      if (found.length) mount(box, muted(t('near.similar')), h('ul', { class: 'list' }, found.map((a) => h('li', null, h('button', { class: 'lrow', type: 'button', onclick: () => openProduct(a.ean, ctx) },
        h('div', { class: 't' }, h('b', null, cleanName(a.name)), h('span', { class: 'small muted' }, [a.brand, a.quantity, storeName(a.store)].filter(Boolean).join(' · '))), h('b', { class: 'v', style: 'color:var(--ink)' }, fmtCOP(a.price)))))));
    });
    return box;
  };
  const picker = (label) => h('div', null, muted(t(label)), h('div', { class: 'stores' }, CHAINS.map((c) => chip(c, () => atStore([{ chain: c, m: null }], 0)))));
  const finish = (rows, retry) => mount(body, ...rows, retry ? h('button', { class: 'link', type: 'button', onclick: run }, t('near.retry')) : null, muted(t('near.osm')));
  const problem = (key) => finish([muted(t(key)), picker('near.pick')], true);

  function atStore(found, i) {
    const { chain, m } = found[i], c = compareHere(prices, chain), name = storeName(chain);
    const rows = [h('p', { class: 'small' }, m === null ? t('near.chosen', { s: name }) : t('near.here', { s: name, m }))];
    if (c.here) {
      rows.push(h('div', { class: 'pricehead' }, h('span', { class: 'price-main' }, fmtCOP(c.here.price))));
      rows.push(c.isCheapest ? h('p', { class: 'pill-good' }, icon('i-check'), t('near.cheapest')) : h('p', null, t('near.more', { x: fmtCOP(c.diff), s: storeName(c.cheapest.store), p: fmtCOP(c.cheapest.price) })));
      rows.push(muted(t('near.online', { d: daysTxt(c.here.days) })));
    } else {
      rows.push(h('p', null, t('near.noprice', { s: name })));
      const alike = similarStore(prices, chain);
      if (alike) rows.push(h('p', null, t('near.alike', { p: fmtCOP(alike.price), s: storeName(alike.store) })));
      if (c.cheapest && (!alike || alike.store !== c.cheapest.store)) rows.push(h('p', null, t('near.best', { p: fmtCOP(c.cheapest.price), s: storeName(c.cheapest.store) })));
      rows.push(similar([chain]));
    }
    if (m !== null && found.length > 1) rows.push(muted(t('near.other')), h('div', { class: 'stores' }, found.map((f, k) => (k === i ? null : chip(f.chain, () => atStore(found, k))))));
    finish(rows, m === null);
  }

  function around(level, chains) {
    const list = pricesAround(prices, chains);
    const rows = [muted(t('near.level.' + level))];
    if (list.length) {
      rows.push(h('ul', { class: 'list' }, list.slice(0, 5).map((s) => h('li', null, h('div', { class: 'lrow' }, h('div', { class: 't' }, h('b', null, storeName(s.store)), h('span', { class: 'small muted' }, [s.m === null ? null : fmtDist(s.m), t('price.seen', { d: daysTxt(s.days) })].filter(Boolean).join(' · '))), h('b', { class: 'v', style: 'color:var(--ink)' }, fmtCOP(s.price)))))));
      const best = prices.filter((s) => s.status !== 'stale').sort((a, b) => a.price - b.price)[0];
      if (best && best.price < list[0].price) rows.push(h('p', null, t('near.best', { p: fmtCOP(best.price), s: storeName(best.store) })));
    } else {
      rows.push(h('p', null, t('near.noprice_area')));
      const best = prices.filter((s) => s.status !== 'stale').sort((a, b) => a.price - b.price)[0];
      if (best) rows.push(h('p', null, t('near.best', { p: fmtCOP(best.price), s: storeName(best.store) })));
      rows.push(similar(chains.map((c) => c.chain)));
    }
    rows.push(muted(t('near.instore')), h('div', { class: 'stores' }, chains.slice(0, 8).map((c) => chip(c.chain, () => atStore([{ chain: c.chain, m: null }], 0)))));
    finish(rows, true);
  }

  function run() {
    mount(body, muted(t('near.locating')));
    if (!('geolocation' in navigator)) return problem('near.failed');
    navigator.geolocation.getCurrentPosition(async (g) => {
      try { localStorage.setItem('ads.near', '1'); } catch { /* private mode */ }
      const pos = { lat: g.coords.latitude, lon: g.coords.longitude, accuracy: g.coords.accuracy };
      try {
        const r = locate(await loadStorePoints(), pos);
        if (r.level === 'store') atStore(r.chains, 0); else if (r.level === 'none') problem('near.none'); else around(r.level, r.chains);
      } catch { problem('near.failed'); }
    }, (e) => problem(e && e.code === 1 ? 'near.denied' : 'near.failed'), { enableHighAccuracy: true, maximumAge: 60000, timeout: 12000 });
  }
  if (nearOn()) run();
  else mount(body, h('button', { class: 'link', type: 'button', onclick: run }, icon('i-store'), t('near.cta')), muted(t('near.privacy')));
  return card;
}
const fmtDist = (m) => (m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`);
function storesBtn(vm) { return h('button', { class: 'link', type: 'button', onclick: () => storesDrawer(vm) }, icon('i-store'), t('price.all')); }
function renderWhere(vm) {
  const names = uniqueStores(vm.stores && vm.stores.length ? vm.stores : (vm.price ? vm.price.stores.map((s) => s.store) : []));
  if (!names.length) return h('div', { hidden: true });
  const LIM = 8, chips = h('div', { class: 'stores' }, names.slice(0, LIM).map((s) => h('span', { class: 'store' }, s.name)));
  if (names.length > LIM) { const more = h('button', { class: 'store more', type: 'button', onclick: () => { more.remove(); names.slice(LIM).forEach((s) => chips.append(h('span', { class: 'store' }, s.name))); } }, t('where.more', { n: names.length - LIM })); chips.append(more); }
  return h('section', { class: 'card', 'aria-labelledby': 'wh-h' }, h('h2', { id: 'wh-h' }, icon('i-store'), t('where.title')), chips);
}
function storesDrawer(vm) {
  openSheet({ title: t('stores.title'), drawer: true, body: (b) => {
    const row = (i) => {
      const up = PUM(i.unit_price), stale = i.status === 'stale', nm = storeName(i.store);
      const meta = stale ? t('stores.stale') : `${t('price.seen', { d: daysTxt(i.days) })}${i.seen_at ? ' · ' + fmtDate(i.seen_at, lang()) : ''}`;
      return h('li', null, h('div', { class: 'lrow', style: stale ? 'opacity:.6' : '' }, icon('i-store'), h('div', { class: 't' }, h('b', null, nm), h('span', { class: 'small muted' }, meta + (up ? ` · ${fmtCOP(up.value)}/${up.per}` : '')), i.link && !stale ? h('a', { class: 'small', href: i.link, rel: 'noopener noreferrer' }, t('stores.source', { s: nm })) : null), h('b', { class: 'v', style: 'color:var(--ink)' }, fmtCOP(i.price))));
    };
    add(b, h('ul', { class: 'list' }, priceStores(vm).map(row)), h('p', { class: 'small muted' }, t('stores.rules')));
  } });
}

/* ---------- alternativas (GET /api/alternatives/:ean?mode=easy|score) ---------- */
/** Keeps only the swaps that were checked against the profile and have no clash and nothing left unknown. */
export async function safeSwaps(items, fit) {
  const ok = await Promise.all(items.map(async (a) => {
    const f = await fit(a.ean).catch(() => null);
    if (!f || !f.personal) return false;
    const pm = fromServerPersonal(f.personal);
    return !pm.hardFail && !pm.rows.length && !pm.unknown.length;
  }));
  return items.filter((_, i) => ok[i]);
}
async function loadAlternatives(vm, card, ctx, sh, pm, sel) {
  let mode = sessionStorage.getItem('ads.altmode') || 'easy';
  const signedIn = !!store.user();
  const body = h('div', { class: 'stack-s' });
  const toggle = h('div', { class: 'seg', role: 'group', 'aria-label': t('alt.mode') }, ['easy', 'score'].map((m) => h('button', { type: 'button', 'aria-pressed': String(mode === m), onclick: () => { mode = m; sessionStorage.setItem('ads.altmode', m); [...toggle.children].forEach((x, i) => x.setAttribute('aria-pressed', String(['easy', 'score'][i] === m))); draw(); } }, t('alt.mode.' + m))));
  mount(card, h('h2', { id: 'alt-h' }, icon('i-leaf'), t('alt.title')), toggle, body);
  async function draw() {
    mount(body, h('div', { class: 'skel', style: 'height:7rem' }));
    // Sin cuenta el servidor no conoce tu perfil: no ofrecemos cambios que podrían chocar con tus filtros.
    if (!signedIn && sel && (pm.hardFail || pm.rows.length)) { if (!CONFIG.authEnabled) { card.hidden = true; return; } mount(body, h('p', { class: 'muted' }, t('alt.need_account'))); return; }
    const r = await api.fetchAlternatives(vm.ean, mode); if (current !== sh) return;
    if (!r.ok) { mount(body, h('p', { class: 'muted' }, t('alt.' + (r.missing ? 'soon' : r.offline ? 'offline' : 'err')))); return; }
    let items = r.data.alternatives || [];
    // Sin cuenta el servidor no conoce tu perfil: cada cambio propuesto se revisa contra tus filtros antes de mostrarlo.
    if (!signedIn && sel && items.length) {
      items = await safeSwaps(items, (ean) => api.fetchFit(ean, store.profile(), !!store.consent()));
      if (current !== sh) return;
    }
    if (!r.data.shown && !items.length) { mount(body, h('p', null, r.data.reason === 'already_good' ? t('alt.already_good') : t('alt.empty'))); return; }
    if (!items.length) { mount(body, h('p', null, t('alt.empty'))); return; }
    const list = h('div', { class: 'carousel', role: 'list', tabindex: '0', 'aria-label': t('alt.title') }, items.map((a) => altCard(a, ctx)));
    const step = (dir) => list.scrollBy({ left: dir * Math.max(200, list.clientWidth * 0.8), behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
    mount(body, h('p', { class: 'small muted' }, t('alt.note')), h('div', { class: 'carousel-wrap' }, list), h('div', { class: 'carousel-nav' },
      h('button', { class: 'btn quiet icon', type: 'button', 'aria-label': t('alt.prev'), onclick: () => step(-1) }, icon('i-chevl')), h('button', { class: 'btn quiet icon', type: 'button', 'aria-label': t('alt.next'), onclick: () => step(1) }, icon('i-chev'))));
  }
  draw();
}
function altCard(a, ctx) {
  const band = bandOf(a.score);
  const img = a.image || {}; const imgs = [...(img.fallbacks || [])]; if (img.thumb) imgs.push(img.thumb);
  return h('button', { class: 'alt', type: 'button', role: 'listitem', 'data-band': band, onclick: () => openProduct(a.ean, ctx) },
    h('div', { class: 'top' }, thumb(imgs, 'thumb'), h('span', { class: 'sc', 'aria-label': `${a.score ?? ''} ${bandWord(band)}` }, h('b', null, a.score ?? '–'), h('small', null, bandWord(band)))),
    h('div', { class: 'nm' }, cleanName(a.name)), h('div', { class: 'small muted' }, a.brand || ''),
    a.label ? h('span', { class: 'src-chip' }, a.label) : null,
    a.reason ? h('p', { class: 'why small' }, a.reason) : null,
    a.price ? h('p', { class: 'aprice' }, h('b', null, fmtCOP(a.price.min)), a.price.cheaper_by ? h('span', { class: 'small pill-good sm' }, t('alt.cheaper', { s: fmtCOP(a.price.cheaper_by) })) : null) : null);
}

/* ---------- nutrición ---------- */
function renderNutrition(vm, profile, consent) {
  const d = h('details', { class: 'sec', id: 'sec-nut' }, h('summary', null, icon('i-list'), t('nut.title'), icon('i-down', 'chev')));
  const inner = h('div', { class: 'in' }); d.append(inner);
  if (!vm.hasNutrition) { inner.append(h('p', { class: 'muted' }, t('nut.none'))); return d; }
  const hasServ = Object.keys(vm.pServ || {}).length > 0;
  let mode = 'p100';
  const holder = h('div');
  const seg = hasServ ? h('div', { class: 'seg', role: 'group', 'aria-label': t('nut.basis') },
    h('button', { type: 'button', 'aria-pressed': 'true', onclick: (e) => set('p100', e.currentTarget) }, vm.liquid ? t('nut.per100ml') : t('nut.per100g')),
    h('button', { type: 'button', 'aria-pressed': 'false', onclick: (e) => set('serv', e.currentTarget) }, t('nut.perserving', { g: vm.servingG ? ` (${vm.servingG} ${vm.liquid ? 'mL' : 'g'})` : '' }))) : null;
  function set(m, btn) { mode = m; if (seg) [...seg.children].forEach((b) => b.setAttribute('aria-pressed', String(b === btn))); draw(); }
  function draw() {
    const src = mode === 'serv' ? vm.pServ : vm.p100;
    const rows = NUT_ROWS.filter(([k]) => src[k] != null);
    const sod = sodiumLimit(profile, consent);
    const tbl = h('table', { class: 'nut' },
      h('caption', null, t('nut.caption'), vm.basis ? h('span', { class: 'small muted' }, ' · ' + vm.basis) : null),
      h('thead', { class: 'vh' }, h('tr', null, h('th', { scope: 'col' }, t('nut.col_n')), h('th', { scope: 'col' }, t('nut.col_v')))),
      h('tbody', null, rows.map(([k, u, cls]) => {
        const v = src[k], lv = level(k, vm.p100[k], vm.liquid), ben = benefitLevel(k, vm.p100[k]);
        const ref = k === 'sodium_mg' ? sod : DAILY[k];
        const pct = ref && v != null ? Math.min(100, Math.round((v / ref) * 100)) : null;
        const chip = lv ? h('span', { class: 'lvl', 'data-l': lv }, t('lvl.' + lv)) : (ben && ben >= 2 ? h('span', { class: 'lvl', 'data-l': 1 }, t(ben === 3 ? 'lvl.high_good' : 'lvl.source')) : null);
        return h('tr', { class: cls || '' }, h('th', { scope: 'row' }, t('nut.' + k), chip), h('td', { class: 'n' }, `${fmtNum(v, lang(), v < 10 ? 1 : 0)} ${u}`, pct != null && mode === 'serv' ? [h('span', { class: 'dv', role: 'img', 'aria-label': t('nut.pct', { p: pct }) }, h('i', { style: `width:${pct}%` })), h('span', { class: 'small muted' }, t('nut.pct', { p: pct }))] : null));
      })));
    const sodPct = mode === 'serv' && vm.pServ.sodium_mg != null ? Math.round((vm.pServ.sodium_mg / sod) * 100) : null;
    mount(holder, tbl, sodPct != null ? h('p', { class: 'small' }, t('nut.sodium_share', { p: sodPct, l: fmtNum(sod, lang(), 0) })) : null);
  }
  draw();
  inner.append(seg, holder, h('p', { class: 'small muted' }, t('nut.explain')), vm.labelIssues.length ? h('p', { class: 'small muted' }, t('nut.issues')) : null);
  return d;
}

/* ---------- ingredientes ---------- */
function renderIngredients(vm, ingr) {
  const d = h('details', { class: 'sec', id: 'sec-ing' }, h('summary', null, icon('i-book'), t('ing.title', { n: ingr.items.length }), icon('i-down', 'chev')));
  const inner = h('div', { class: 'in' }); d.append(inner);
  if (!ingr.items.length) { inner.append(h('p', { class: 'muted' }, t('ing.none'))); return d; }
  inner.append(h('p', { class: 'small muted' }, t(vm.kind === 'food' ? 'ing.order' : 'ing.order_other')));
  const list = h('div', { class: 'ing' });
  ingr.items.forEach((it) => {
    const label = h('span', { class: it.allergen ? 'al' : '' }, it.raw);
    if (!it.add) { list.append(h('div', { class: 'ing-plain ing-i' }, label, it.allergen ? h('span', { class: 'rc A3' }, t('ing.allergen')) : null)); return; }
    const a = it.add;
    list.append(h('details', { class: 'ing-i' }, h('summary', null, label, h('span', { class: 'rc ' + a.cls }, t('rc.' + a.cls)), h('span', { class: 'small muted' }, a.n[L()] + (a.codes ? ' · ' + a.codes : ''))),
      h('div', { class: 'in' }, h('p', null, a.p[L()]), h('p', { class: 'small muted' }, t('ing.evidence', { e: t('ev.' + a.ev) })), lang() !== 'es-CO' && lang() !== 'en' ? h('p', { class: 'small muted' }, t('ing.lang_note')) : null)));
  });
  inner.append(list);
  if (vm.allergens && vm.allergens.length) inner.append(h('p', { class: 'small' }, h('b', null, t('ing.declared')), ' ', vm.allergens.map((x) => String(x).replace(':', ': ')).join(' · ')));
  return d;
}

/* ---------- INVIMA ---------- */
function renderInvima(vm, top) {
  const al = vm.alerts || [];
  if (!al.length) return null;
  const box = h('section', { class: 'stack-s', 'aria-label': t('inv.title') });
  al.forEach((a) => {
    const kind = a.type === 'retiro' ? 'retiro' : a.type === 'fraudulento' ? 'fraude' : 'incumple';
    box.append(h('div', { class: 'inv ' + kind, role: kind === 'retiro' ? 'alert' : 'group' }, icon(kind === 'retiro' ? 'i-oct' : 'i-tri'), h('div', { class: 'ft' },
      h('strong', null, t('inv.' + kind + '.h', { lote: a.lote || '' })), h('span', null, t('inv.' + kind + '.b', { lote: a.lote || '' })),
      h('span', { class: 'small' }, [a.date ? fmtDate(a.date, lang()) : '', a.url ? h('a', { href: a.url, rel: 'noopener noreferrer', style: 'color:inherit;margin-inline-start:.5rem' }, t('inv.link')) : ''].filter(Boolean)))));
  });
  void top; return box;
}

/* ---------- cajones ---------- */
const compatTitle = (pm) => (pm.hardFail || pm.rows.length ? 'more.why_not' : !pm.selected || pm.unknown.length ? 'more.why_unk' : 'more.why_yes');
function compatDrawer(vm, pm, profile, consent) {
  openSheet({ title: t(compatTitle(pm)), drawer: true, body: (b) => {
    const rows = [];
    const get = (k) => (vm.flags && vm.flags[k]) || ['unknown', []];
    const add1 = (k, label) => { const [s, r] = get(k); const kind = ['contains', 'avoid', 'no'].includes(s) ? 'bad' : ['traces', 'caution'].includes(s) ? 'warn' : s === 'unknown' ? 'unk' : 'ok'; rows.push({ label, kind, s, r }); };
    Object.keys(profile.allergies).forEach((k) => add1('al_' + k, flagLabel('al_' + k, lang())));
    profile.intolerances.forEach((k) => add1('in_' + k, flagLabel('in_' + k, lang())));
    profile.diets.forEach((k) => add1('d_' + k, flagLabel('d_' + k, lang())));
    if (consent) profile.conditions.forEach((k) => add1('c_' + k, flagLabel('c_' + k, lang())));
    if (!rows.length) { add(b, h('p', null, t('compat.none')), h('p', { class: 'small muted' }, t('alerts.doctor'))); return; }
    add(b, h('ul', { class: 'list' }, rows.map((r) => h('li', null, h('div', { class: 'lrow' }, icon(r.kind === 'ok' ? 'i-check' : r.kind === 'unk' ? 'i-help' : r.kind === 'bad' ? 'i-oct' : 'i-tri'), h('div', { class: 't' }, h('b', null, r.label), h('span', { class: 'small' }, t('compat.' + r.kind) + (r.r && r.r.length ? ': ' + r.r.slice(0, 3).join(', ') : ''))))))),
      h('p', { class: 'small muted' }, t('compat.traces')), h('p', { class: 'small' }, h('b', null, t('alerts.doctor'))));
  } });
}
function methodDrawer(vm, pm, ingr) {
  openSheet({ title: t('method.title'), drawer: true, body: (b) => {
    const why = (vm.why && vm.why.items) || [];
    if (['care', 'clean', 'supp', 'pet'].includes(vm.kind)) {
      add(b, h('p', null, t('method.intro_' + vm.kind)), why.length ? [h('h3', null, t('why.title')), langNote(), whyList(why)] : h('p', { class: 'muted' }, t('method.noparts')),
        h('p', { class: 'small muted' }, t('method.opinion')), h('p', { class: 'small muted' }, t('disc.neutral')));
      return;
    }
    add(b, h('p', null, t('method.intro')));
    if (vm.score && vm.score.parts) {
      const p = vm.score.parts;
      add(b, h('h3', null, t('method.parts')), h('div', { class: 'stack-s' }, ['nutrition', 'additives', 'processing'].filter((k) => p[k] != null).map((k) => h('div', null, h('div', { class: 'rowx', style: 'justify-content:space-between' }, h('span', null, t('method.part.' + k)), h('b', null, `${Math.round(p[k])}/100`)), h('span', { class: 'dv' }, h('i', { style: `width:${Math.max(0, Math.min(100, p[k]))}%` }))))));
    } else add(b, h('p', { class: 'muted' }, t('method.noparts')));
    const bad = (vm.bad || []).map((it) => gbText('bad', it).text);
    ingr.adds.filter((a) => ['A2', 'A3'].includes(a.add.cls)).forEach((a) => bad.push(t('gb.bad.additive', { x: a.add.n[L()] })));
    add(b, h('h3', null, t('method.costs')), bad.length ? h('ul', null, bad.map((x) => h('li', null, x))) : h('p', { class: 'muted' }, t('method.nocosts')));
    add(b, h('h3', null, t('method.improve')), h('p', null, bad.length ? t('method.improve_body') : t('method.improve_none')));
    if (why.length) add(b, h('h3', null, t('why.title')), langNote(), whyList(why));
    add(b, h('p', { class: 'small muted' }, t('method.opinion')), h('p', { class: 'small muted' }, t('method.lifestyle')), h('p', { class: 'small muted' }, t('disc.neutral')));
  } });
}
function share(vm) {
  const text = vm.score ? t('share.text', { name: vm.name, n: vm.score.value, band: bandWord(vm.score.band) }) : vm.name;
  if (navigator.share) navigator.share({ title: vm.name, text }).catch(() => {});
  else if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => toast(t('share.copied')), () => {});
}
function listPicker(vm) {
  openSheet({ title: t('list.add_to'), drawer: true, body: (b) => {
    const lists = store.lists();
    const refresh = () => {
      mount(b, h('ul', { class: 'list' }, store.lists().map((l) => { const has = l.items.some((x) => x.ean === vm.ean); return h('li', null, h('button', { class: 'lrow', type: 'button', 'aria-pressed': String(has), onclick: () => { const all = store.lists(); const L2 = all.find((x) => x.id === l.id); if (has) L2.items = L2.items.filter((x) => x.ean !== vm.ean); else L2.items.unshift({ ean: vm.ean, name: vm.name, brand: vm.brand, img: vm.images[0] || null }); store.saveLists(all); refresh(); }, }, icon(has ? 'i-check' : 'i-plus'), h('div', { class: 't' }, h('b', null, l.name), h('span', { class: 'small muted' }, t('list.count', { n: l.items.length }))))); })),
        h('form', { class: 'rowx', onsubmit: (e) => { e.preventDefault(); const v = e.target.elements.nm.value.trim(); if (!v) return; const all = store.lists(); all.push({ id: 'l' + Date.now(), name: v, items: [] }); store.saveLists(all); refresh(); } }, h('label', { class: 'vh', for: 'newlist' }, t('list.new')), h('input', { id: 'newlist', name: 'nm', type: 'text', placeholder: t('list.new'), maxlength: 40, class: 'grow' }), h('button', { class: 'btn', type: 'submit' }, icon('i-plus'), t('list.create'))));
    };
    void lists; refresh();
  } });
}
function reportSheet(vm) {
  openSheet({ title: t('report.title'), drawer: true, body: (b, a) => {
    const ta = h('textarea', { id: 'rep', rows: 4, maxlength: 500, 'aria-describedby': 'rep-h' });
    add(b, h('div', { class: 'field' }, h('label', { for: 'rep' }, t('report.label')), ta, h('p', { id: 'rep-h', class: 'small muted' }, t('report.help'))),
      h('button', { class: 'btn primary block', type: 'button', onclick: async (e) => { e.currentTarget.disabled = true; const r = await api.sendReport(vm.ean, ta.value); toast(r.ok ? t('report.thanks') : t('report.saved_local')); if (!r.ok) { const q = JSON.parse(localStorage.getItem('ads.reports') || '[]'); q.push({ ean: vm.ean, text: ta.value }); localStorage.setItem('ads.reports', JSON.stringify(q)); } a.close(); } }, t('report.send')));
  } });
}

/* ---------- códigos de tienda (peso variable, prefijos 24-29) ---------- */
export function openInStore(info, ctx) {
  openSheet({ title: t('instore.title'), drawer: true, body: (b, a) => {
    add(b, noteBox('info', h('p', null, t('instore.body'))), h('p', { class: 'muted' }, t('instore.code', { c: info.ean })),
      h('button', { class: 'btn primary block', type: 'button', onclick: () => { a.close(); ctx.go('#/buscar'); } }, icon('i-search'), t('instore.search')));
  } });
}
export { openSheet };
