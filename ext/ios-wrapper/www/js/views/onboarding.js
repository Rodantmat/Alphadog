import { h, icon, mount, add } from '../util.js';
import { t, lang } from '../i18n.js';
import { store } from '../state.js';
import * as api from '../api.js';
import { LAYERS, optLabel, optEmoji } from '../options.js';
import { matchProfile } from '../score.js';
import { CONFIG } from '../config.js';
import { openSheet } from './common.js';

const STEPS = ['who', 'allergies', 'intolerances', 'diets', 'conditions', 'skin', 'payoff'];

export function renderOnboarding(root, ctx, startAt = 0) {
  let i = startAt, draft = JSON.parse(JSON.stringify(store.profile())), showMore = false, q = '';
  let consent = !!store.consent();
  let warnedSevere = false;
  const stepsActive = () => STEPS.filter((s) => s !== 'skin' || consent);
  const save = () => { store.saveProfile(draft); const u = store.user(); if (u) api.auth.saveProfile({ ...draft, conditions: consent ? draft.conditions : [] }, consent ? store.consent() : null); };
  const go = (n) => { save(); i = Math.max(0, Math.min(stepsActive().length - 1, n)); showMore = false; q = ''; draw(); window.scrollTo(0, 0); };
  const toggleIn = (arr, k) => { const ix = arr.indexOf(k); if (ix >= 0) arr.splice(ix, 1); else arr.push(k); };

  function chip(layer, key, selected, onToggle) {
    return h('button', { class: 'chip', type: 'button', 'aria-pressed': String(selected), onclick: onToggle }, h('span', { class: 'emoji', 'aria-hidden': 'true' }, optEmoji(layer, key)), optLabel(layer, key, lang()));
  }
  function severeSheet() { openSheet({ title: t('ob.severe_t'), drawer: true, body: (b, a) => add(b, h('p', null, t('ob.severe_b')), h('button', { class: 'btn primary block', type: 'button', onclick: () => a.close() }, t('ob.understood'))) }); }
  function layerStep(layer) {
    const L = LAYERS[layer];
    const sel = layer === 'allergies' ? Object.keys(draft.allergies) : draft[layer];
    const isSel = (k) => (layer === 'allergies' ? k in draft.allergies : draft[layer].includes(k));
    const toggle = (k) => {
      if (layer === 'allergies') { if (k in draft.allergies) delete draft.allergies[k]; else { draft.allergies[k] = 'severe'; if (!warnedSevere) { warnedSevere = true; severeSheet(); } } } else toggleIn(draft[layer], k);
      draw(true);
    };
    const keys = showMore || q ? [...L.top, ...L.more] : L.top;
    const shown = q ? keys.filter((k) => optLabel(layer, k, lang()).toLowerCase().includes(q.toLowerCase())) : keys;
    const search = h('div', { class: 'field' }, h('label', { for: 'ob-q' }, t('ob.search_more')), h('input', { id: 'ob-q', type: 'search', value: q, autocomplete: 'off', oninput: (e) => { q = e.target.value; draw(true, 'ob-q', e.target.selectionStart); } }));
    const chips = h('div', { class: 'chips', role: 'group', 'aria-label': t('ob.' + layer + '.title') }, shown.map((k) => chip(layer, k, isSel(k), () => toggle(k))), shown.length ? null : h('p', { class: 'muted' }, t('ob.none_found')));
    const more = !q && L.more.length ? h('button', { class: 'btn quiet', type: 'button', 'aria-expanded': String(showMore), onclick: () => { showMore = !showMore; draw(true); } }, icon(showMore ? 'i-chevl' : 'i-plus'), showMore ? t('ob.less') : t('ob.more')) : null;
    const extra = [];
    if (layer === 'allergies' && sel.length) {
      extra.push(h('section', { class: 'card', 'aria-labelledby': 'sev-h' }, h('h2', { id: 'sev-h' }, t('ob.severity')), h('p', { class: 'small muted' }, t('ob.traces_q')),
        h('div', { class: 'stack-s' }, sel.map((k) => h('div', { class: 'srow' }, h('label', { class: 'l', for: 'sev-' + k }, h('b', null, optEmoji(layer, k) + ' ' + optLabel(layer, k, lang()))),
          h('select', { id: 'sev-' + k, onchange: (e) => { draft.allergies[k] = e.target.value; if (e.target.value === 'severe') severeSheet(); } }, ['severe', 'intolerance', 'preference'].map((v) => h('option', { value: v, selected: draft.allergies[k] === v }, t('ob.sev.' + v)))))))));
      const cu = h('input', { id: 'cu', type: 'text', maxlength: 40, placeholder: t('ob.custom_ph') });
      extra.push(h('section', { class: 'card' }, h('div', { class: 'field' }, h('label', { for: 'cu' }, t('ob.custom')), cu),
        h('button', { class: 'btn quiet', type: 'button', onclick: () => { const v = cu.value.trim(); if (v && !draft.custom.includes(v)) { draft.custom.push(v); draw(true); } } }, icon('i-plus'), t('ob.custom_add')),
        draft.custom.length ? h('div', { class: 'chips' }, draft.custom.map((c) => h('button', { class: 'chip on', type: 'button', 'aria-label': t('ob.custom_remove', { x: c }), onclick: () => { draft.custom = draft.custom.filter((x) => x !== c); draw(true); } }, c, icon('i-close')))) : null));
    }
    return h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.' + layer + '.why')), search, chips, more, ...extra);
  }
  function whoStep() {
    return h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.who.why')),
      h('div', { class: 'chips', role: 'radiogroup', 'aria-label': t('ob.who.title') }, ['me', 'family'].map((v) => h('button', { class: 'chip', type: 'button', role: 'radio', 'aria-checked': String(draft.forWhom === v), 'aria-pressed': String(draft.forWhom === v), onclick: () => { draft.forWhom = v; draw(true); } }, t('ob.who.' + v)))),
      draft.forWhom === 'family' ? h('div', { class: 'note' }, icon('i-info'), h('div', null, t('ob.who.family_note'))) : null,
      !CONFIG.authEnabled ? null : h('label', { class: 'check', for: 'adult' }, h('input', { type: 'checkbox', id: 'adult', checked: draft.adult === true, onchange: (e) => { draft.adult = e.target.checked; } }), h('span', null, t('ob.adult'))),
      !CONFIG.authEnabled ? null : h('p', { class: 'small muted' }, t('ob.adult_help')));
  }
  function condStep() {
    const L = LAYERS.conditions;
    const consentBox = h('section', { class: 'card', 'aria-labelledby': 'cs-h' }, h('h2', { id: 'cs-h' }, icon('i-lock'), t('ob.cons.title')),
      h('ul', null, ['a', 'b', 'c', 'd'].map((k) => h('li', null, t('ob.cons.' + k, { who: CONFIG.controllerName, contact: CONFIG.controllerContact })))),
      h('label', { class: 'check', for: 'cons' }, h('input', { type: 'checkbox', id: 'cons', checked: consent, onchange: (e) => { consent = e.target.checked; if (consent) store.giveConsent(); else { store.revokeConsent(); draft.conditions = []; draft.diabetesType = ''; draft.ckdStage = ''; } draw(true); } }), h('span', null, t('ob.cons.check'))),
      h('button', { class: 'btn quiet', type: 'button', onclick: () => { consent = false; store.revokeConsent(); draft.conditions = []; go(i + 1); } }, t('ob.cons.prefer_not')));
    if (!consent) return h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.conditions.why')), consentBox, h('p', { class: 'small muted' }, t('ob.cons.optional')));
    const keys = showMore ? [...L.top, ...L.more] : L.top;
    const isSel = (k) => draft.conditions.includes(k);
    const sub = [];
    if (isSel('diabetes')) sub.push(h('div', { class: 'field' }, h('label', { for: 'dt' }, t('ob.diabetes_type')), h('select', { id: 'dt', onchange: (e) => { draft.diabetesType = e.target.value; } }, ['', 't1', 't2', 'gest', 'pre'].map((v) => h('option', { value: v, selected: draft.diabetesType === v }, t('ob.dt.' + (v || 'none')))))));
    if (isSel('kidney_disease')) sub.push(h('div', { class: 'field' }, h('label', { for: 'ck' }, t('ob.ckd_stage')), h('select', { id: 'ck', onchange: (e) => { draft.ckdStage = e.target.value; } }, ['', '1-2', '3', '4', '5'].map((v) => h('option', { value: v, selected: draft.ckdStage === v }, v ? t('ob.ckd.stage', { s: v }) : t('ob.dt.none'))))), h('label', { class: 'check', for: 'k' }, h('input', { type: 'checkbox', id: 'k', checked: draft.highPotassium, onchange: (e) => { draft.highPotassium = e.target.checked; } }), h('span', null, t('ob.potassium'))));
    return h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.conditions.why')), h('p', { class: 'note good' }, icon('i-check'), h('span', null, t('ob.cons.thanks'))),
      h('div', { class: 'chips', role: 'group', 'aria-label': t('ob.conditions.title') }, keys.map((k) => chip('conditions', k, isSel(k), () => { toggleIn(draft.conditions, k); draw(true); }))),
      h('button', { class: 'btn quiet', type: 'button', 'aria-expanded': String(showMore), onclick: () => { showMore = !showMore; draw(true); } }, icon(showMore ? 'i-chevl' : 'i-plus'), showMore ? t('ob.less') : t('ob.more')), ...sub,
      h('p', { class: 'small muted' }, t('ob.cons.revoke')), h('button', { class: 'link', type: 'button', onclick: () => { consent = false; store.revokeConsent(); draft.conditions = []; draw(true); } }, t('ob.cons.withdraw')));
  }
  function skinStep() {
    return h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.skin.why')), h('div', { class: 'chips', role: 'group', 'aria-label': t('ob.skin.title') }, LAYERS.conditions.skin.map((k) => chip('conditions', k, draft.conditions.includes(k), () => { toggleIn(draft.conditions, k); draw(true); }))));
  }
  function payoffStep() {
    const box = h('div', { class: 'stack' }, h('p', { class: 'why' }, t('ob.payoff.why')));
    const n = Object.keys(draft.allergies).length + draft.intolerances.length + draft.diets.length + (consent ? draft.conditions.length : 0);
    const demoSlot = h('div'); box.append(demoSlot);
    api.fetchProduct(CONFIG.demoEan).then((r) => {
      if (r.status === 'unknown' || r.status === 'offline') return;
      const vm = api.normalize(r.data); const pm = matchProfile(vm.flags, draft, consent);
      const lay = { allergy: 'allergies', intolerance: 'intolerances', diet: 'diets', condition: 'conditions' };
      add(demoSlot, h('section', { class: 'card' }, h('h2', null, t('ob.payoff.demo', { name: vm.name })),
        pm.selected ? [pm.rows.map((x) => h('div', { class: 'flagrow ' + (x.lvl === 'danger' ? 'danger' : x.lvl === 'warn' ? 'warn' : 'check') }, icon(x.lvl === 'danger' ? 'i-oct' : 'i-tri'), h('div', { class: 'ft' }, h('strong', null, optLabel(lay[x.kind], x.key.replace(/^(al|in|d|c)_/, ''), lang()))))), !pm.rows.length ? h('div', { class: 'flagrow ok' }, icon('i-check'), h('div', { class: 'ft' }, h('strong', null, t('alerts.fits')), h('span', null, t('alerts.check_pack')))) : null] : h('p', { class: 'muted' }, t('ob.payoff.none'))));
    });
    add(box, h('p', { class: 'note good' }, icon('i-check'), h('span', null, n ? t('ob.payoff.ready', { n }) : t('ob.payoff.ready0'))),
      h('button', { class: 'btn primary block lg', type: 'button', onclick: () => { draft.done = true; save(); ctx.go('#/escanear'); } }, icon('i-scan'), t('ob.payoff.scan')),
      h('button', { class: 'btn block', type: 'button', onclick: () => { draft.done = true; save(); ctx.go('#/bienvenida'); } }, icon('i-user'), t('ob.payoff.save')));
    return box;
  }
  function draw(keepScroll, focusId, caret) {
    const steps = stepsActive(), name = steps[i], y = window.scrollY;
    const body = { who: whoStep, allergies: () => layerStep('allergies'), intolerances: () => layerStep('intolerances'), diets: () => layerStep('diets'), conditions: condStep, skin: skinStep, payoff: payoffStep }[name]();
    const last = i === steps.length - 1;
    mount(root, h('div', { class: 'stack' },
      h('div', { class: 'stack-s' }, h('p', { class: 'small muted', 'aria-live': 'polite' }, t('ob.section', { i: i + 1, n: steps.length })), h('div', { class: 'progress', role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': steps.length, 'aria-valuenow': i + 1, 'aria-label': t('ob.progress') }, h('i', { style: `width:${((i + 1) / steps.length) * 100}%` }))),
      h('h1', null, t('ob.' + name + '.title')), body,
      last ? null : h('div', { class: 'ob-foot' }, i > 0 ? h('button', { class: 'btn quiet', type: 'button', onclick: () => go(i - 1) }, icon('i-chevl'), t('common.back')) : h('button', { class: 'btn quiet', type: 'button', onclick: () => { draft.done = true; save(); ctx.go('#/escanear'); } }, t('ob.exit')),
        h('button', { class: 'btn text', type: 'button', onclick: () => go(i + 1) }, t('common.skip')), h('button', { class: 'btn primary', type: 'button', onclick: () => go(i + 1) }, t('common.next'), icon('i-chev')))));
    if (keepScroll) window.scrollTo(0, y);
    if (focusId) { const el = document.getElementById(focusId); if (el) { el.focus(); try { el.setSelectionRange(caret, caret); } catch { /* search */ } } }
  }
  draw();
  return { destroy() {} };
}
