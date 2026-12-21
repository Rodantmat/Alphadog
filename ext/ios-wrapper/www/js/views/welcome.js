import { CONFIG } from '../config.js';
import { h, icon, mount, toast, announce } from '../util.js';
import { t } from '../i18n.js';
import { store } from '../state.js';
import * as api from '../api.js';
import * as sess from '../session.js';

export function renderWelcome(root, ctx) {
  const msg = h('div', { role: 'status', 'aria-live': 'polite' });
  const age = h('input', { type: 'checkbox', id: 'age', required: true });
  const ageRow = h('label', { class: 'check', for: 'age' }, age, h('span', null, t('login.age')));
  const formBox = h('div');
  const note = (kind, text) => mount(msg, h('div', { class: 'note ' + (kind === 'info' ? '' : kind) }, icon(kind === 'good' ? 'i-check' : 'i-info'), h('div', { class: 'grow' }, text, h('div', null, h('button', { class: 'link', type: 'button', onclick: () => ctx.go('#/escanear') }, t('login.guest'))))));
  const needAge = () => { if (!age.checked) { mount(msg, h('div', { class: 'note warn' }, icon('i-tri'), h('div', null, t('login.age_need')))); age.focus(); return false; } store.saveProfile({ adult: true }); return true; };
  const done = async (user, _p, offer) => { await sess.finishLogin(); toast(t('login.welcome_back')); if (offer && sess.passkeySupported()) ctx.offerPasskey(); ctx.go(store.profile().done ? '#/inicio' : '#/perfil'); };

  async function google() {
    if (!needAge()) return;
    const r = await sess.googleSignIn(true);
    if (r.status === 'ok') return done(store.user(), null, r.offerPasskey);
    if (r.status === 'redirect') return;
    note('info', r.status === 'stub' ? t('login.stub') : t('login.error'));
  }
  async function passkey(auto) {
    if (!auto && !needAge()) return;
    const r = await sess.passkeyLogin(auto);
    if (r.status === 'ok') return done(store.user());
    if (auto || r.status === 'cancel') return;
    note(r.status === 'unsupported' ? 'info' : r.status === 'stub' ? 'info' : 'warn', r.status === 'unsupported' ? t('login.passkey_unsupported') : r.status === 'stub' ? t('login.stub') : t('login.error'));
  }
  function emailForm() {
    const em = h('input', { id: 'em', type: 'email', inputmode: 'email', autocomplete: 'username webauthn', required: true, placeholder: t('login.email_ph') });
    const f = h('form', { class: 'card', onsubmit: async (e) => {
      e.preventDefault(); if (!needAge()) return;
      const b = f.querySelector('button[type=submit]'); b.disabled = true;
      const r = await api.auth.emailStart(em.value.trim(), true); b.disabled = false;
      if (r.ok) return codeForm(em.value.trim());
      note('info', api.missing(r) || r.offline ? t('login.stub') : r.data && r.data.error === 'rate_limited' ? t('login.rate') : t('login.error'));
    } }, h('div', { class: 'field' }, h('label', { for: 'em' }, t('login.email')), em), h('button', { class: 'btn primary block', type: 'submit' }, icon('i-mail'), t('login.send_code')));
    mount(formBox, f); em.focus();
  }
  function codeForm(email) {
    const code = h('input', { id: 'cd', class: 'codebox', type: 'text', inputmode: 'numeric', autocomplete: 'one-time-code', pattern: '[0-9]{6}', maxlength: 6, required: true, 'aria-describedby': 'cd-h' });
    const f = h('form', { class: 'card', onsubmit: async (e) => {
      e.preventDefault(); const r = await api.auth.emailVerify(email, code.value.trim());
      if (r.ok) done(null, null, r.data && r.data.offer_passkey); else { mount(msg, h('div', { class: 'note bad', role: 'alert' }, icon('i-oct'), h('div', null, t('login.code_bad')))); code.focus(); }
    } }, h('div', { class: 'field' }, h('label', { for: 'cd' }, t('login.code_label', { email })), code, h('p', { id: 'cd-h', class: 'small muted' }, t('login.code_help'))), h('button', { class: 'btn primary block', type: 'submit' }, icon('i-check'), t('login.verify')),
      h('button', { class: 'btn text', type: 'button', onclick: emailForm }, t('login.other_email')));
    mount(formBox, f); code.focus();
  }

  mount(root, h('div', { class: 'stack welcome' },
    h('div', { class: 'hero' }, h('div', { class: 'hero-art', 'aria-hidden': 'true' }, h('img', { src: '/icons/logo-cream.png', width: 120, height: 120, alt: '' })), h('h1', null, t('app.name')), h('p', { class: 'line' }, t('app.line')), h('p', { class: 'sub' }, t('welcome.sub'))),
    h('button', { class: 'btn primary block lg', type: 'button', onclick: () => { store.saveSettings({ welcomed: true }); ctx.go('#/escanear'); } }, icon('i-scan'), t('welcome.scan')),
    h('button', { class: 'btn quiet block', type: 'button', onclick: () => { store.saveSettings({ welcomed: true }); ctx.demo(); } }, icon('i-search'), t('welcome.demo')),
    !CONFIG.authEnabled ? null : h('section', { class: 'card', 'aria-labelledby': 'lg-h' }, h('h2', { id: 'lg-h' }, icon('i-user'), t('login.title')), h('p', { class: 'muted' }, t('login.why')), ageRow,
      h('button', { class: 'btn block', type: 'button', onclick: google }, icon('i-g'), t('login.google')),
      h('button', { class: 'btn block', type: 'button', onclick: emailForm }, icon('i-mail'), t('login.email_btn')),
      h('button', { class: 'btn block', type: 'button', onclick: () => passkey(false) }, icon('i-key'), t('login.passkey')), formBox, msg),
    h('button', { class: 'btn text block', type: 'button', onclick: () => { store.saveSettings({ welcomed: true }); ctx.go('#/perfil'); } }, t('welcome.personalize')),
    h('p', { class: 'small muted', style: 'text-align:center' }, t('disc.short'))));
  if (store.user() && store.user().passkey) passkey(true);
  announce(t('app.name'));
}
