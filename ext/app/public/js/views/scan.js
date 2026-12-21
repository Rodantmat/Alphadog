import { h, icon, mount, toast, announce } from '../util.js';
import { t } from '../i18n.js';
import { store } from '../state.js';
import { classifyScan, normalizeGtin } from '../gtin.js';
import { Scanner, decodePhoto, isIOS, isStandalone, beep } from '../scanner.js';
import { openProduct, openInStore } from './result.js';
import { openSheet, sheetsOpen } from './common.js';

export function openCode(text, ctx, opts = {}) {
  const c = classifyScan(text);
  if (!c.ok) { toast(c.reason === 'no_gtin' ? t('scan.qr_nogtin') : c.reason === 'check' ? t('scan.bad_check') : t('scan.bad_code')); return false; }
  if (c.inStore) { openInStore(c, ctx); return true; }
  openProduct(c.ean, ctx, opts); return true;
}

export function renderScan(root, ctx) {
  let sc = null, started = false, destroyed = false, lastCode = '', lastAt = 0, errState = null;
  const video = h('video', { 'aria-label': t('scan.cam_label'), playsinline: '', muted: '', autoplay: '' });
  const state = h('div', { class: 'state' });
  const hint = h('div', { class: 'hint', hidden: true }, t('scan.hint'));
  const guide = h('div', { class: 'guide', hidden: true, 'aria-hidden': 'true' });
  const cam = h('div', { class: 'cam', role: 'region', 'aria-label': t('scan.cam_label') }, video, guide, hint, state);
  const torchBtn = h('button', { class: 'btn quiet', type: 'button', hidden: true, 'aria-pressed': 'false', onclick: async () => { const on = !sc.torchOn; if (await sc.setTorch(on)) torchBtn.setAttribute('aria-pressed', String(on)); } }, icon('i-torch'), t('scan.torch'));
  const photoIn = h('input', { type: 'file', accept: 'image/*', capture: 'environment', class: 'vh', id: 'photo-in', 'aria-label': t('scan.photo') });
  photoIn.addEventListener('change', async () => {
    const f = photoIn.files[0]; photoIn.value = ''; if (!f) return;
    if (sc) sc.stop(); // al tomar la foto la linterna no debe quedarse prendida
    toast(t('scan.reading'));
    const txt = await decodePhoto(f).catch(() => null);
    if (txt) openCode(txt, ctx, { fromScan: true }); else { toast(t('scan.photo_fail')); if (started && !destroyed && !sheetsOpen()) start(); }
  });
  photoIn.addEventListener('click', () => { if (sc) sc.stop(); }); // el selector de foto/cámara nativo toma la cámara: soltamos la nuestra y la linterna
  photoIn.addEventListener('cancel', () => { if (started && !destroyed && !sheetsOpen()) start(); });
  const actions = h('div', { class: 'scan-actions' }, torchBtn,
    h('button', { class: 'btn quiet', type: 'button', onclick: () => manual(ctx) }, icon('i-kbd'), t('scan.manual')),
    h('label', { class: 'btn quiet', for: 'photo-in', role: 'button', tabindex: '0', onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); photoIn.click(); } } }, icon('i-img'), t('scan.photo')), photoIn);
  const tips = h('details', { class: 'sec' }, h('summary', null, icon('i-info'), t('scan.tips_title'), icon('i-down', 'chev')), h('div', { class: 'in' }, h('ul', null, ['t1', 't2', 't3', 't4'].map((k) => h('li', null, t('scan.' + k))))));
  const demo = h('button', { class: 'link', type: 'button', onclick: () => ctx.demo() }, icon('i-chev'), t('scan.demo'));
  mount(root, h('div', { class: 'stack' }, h('h1', { class: 'vh' }, t('nav.scan')), cam, actions, demo, tips));

  function setState(kind, extra) {
    errState = kind;
    if (kind === 'ok') { state.hidden = true; hint.hidden = false; guide.hidden = false; return; }
    state.hidden = false; hint.hidden = true; guide.hidden = true;
    const btnStart = h('button', { class: 'btn primary', type: 'button', onclick: () => start() }, icon('i-cam'), t('scan.enable'));
    if (kind === 'pre') mount(state, h('h2', null, t('scan.pre_title')), h('p', null, t('scan.pre_body')), isIOS() && isStandalone() ? h('p', { class: 'small' }, t('scan.ios_note')) : null, btnStart);
    if (kind === 'loading') mount(state, h('p', null, t('scan.starting')));
    if (kind === 'denied') mount(state, h('h2', null, t('scan.err.denied_t')), h('p', null, extra && extra.fast && isIOS() ? t('scan.err.ios_fast') : t('scan.err.denied')), btnStart);
    if (kind === 'nocam') mount(state, h('p', null, t('scan.err.nocam')));
    if (kind === 'busy') mount(state, h('p', null, t('scan.err.busy')), btnStart);
    if (kind === 'noframes') mount(state, h('p', null, t('scan.err.noframes')), h('label', { class: 'btn primary', for: 'photo-in' }, icon('i-img'), t('scan.photo')));
    if (kind === 'unsupported') mount(state, h('p', null, t('scan.err.unsupported')));
  }
  async function start() {
    if (destroyed) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return setState('unsupported');
    setState('loading');
    if (!sc) sc = new Scanner({ video, onCode, onEvent: (e) => {
      if (e.type === 'ready') { setState('ok'); torchBtn.hidden = !e.torch; torchBtn.setAttribute('aria-pressed', 'false'); announce(t('scan.ready')); }
      if (e.type === 'torch') torchBtn.setAttribute('aria-pressed', String(!!e.on));
      if (e.type === 'error') setState(e.name === 'NotFoundError' || e.name === 'OverconstrainedError' ? 'nocam' : e.name === 'NotReadableError' ? 'busy' : 'denied', e);
      if (e.type === 'noframes') setState('noframes');
    } });
    started = true; await sc.start();
  }
  function onCode(text) {
    const now = Date.now();
    if (sheetsOpen()) return;
    if (text === lastCode && now - lastAt < 1800) return;
    lastCode = text; lastAt = now;
    const c = classifyScan(text);
    if (!c.ok) { if (c.reason === 'no_gtin') toast(t('scan.qr_nogtin')); return; }
    if (navigator.vibrate) navigator.vibrate(60);
    if (store.settings().beep) beep();
    // Código leído: soltamos la cámara y apagamos la linterna (se reabre al cerrar el resultado, con la linterna apagada).
    if (sc) sc.stop();
    openCode(text, ctx, { fromScan: true });
  }
  const onVis = () => { if (document.hidden) { if (sc) sc.stop(); } else if (started && !destroyed && errState === 'ok' && !sheetsOpen()) start(); };
  document.addEventListener('visibilitychange', onVis); const onHide = () => { if (sc) sc.stop(); };
  window.addEventListener('pagehide', onHide);
  // iOS pide permiso en cada apertura: mostramos siempre el aviso previo; en el resto se arranca solo si ya está concedido.
  (async () => {
    let granted = false;
    try { if (navigator.permissions && !isIOS()) granted = (await navigator.permissions.query({ name: 'camera' })).state === 'granted'; } catch { /* sin API */ }
    if (destroyed) return;
    if (granted) start(); else setState('pre');
  })();
  return { destroy() { destroyed = true; document.removeEventListener('visibilitychange', onVis); window.removeEventListener('pagehide', onHide); if (sc) sc.stop(); }, pause() { if (sc) sc.stop(); }, resume() { if (started && !destroyed) start(); } };
}

export function manual(ctx) {
  openSheet({ title: t('scan.manual'), drawer: true, body: (b, api) => {
    const inp = h('input', { id: 'mc', type: 'text', inputmode: 'numeric', autocomplete: 'off', pattern: '[0-9]*', maxlength: 14, 'aria-describedby': 'mc-h mc-e' });
    const err = h('p', { id: 'mc-e', class: 'small', style: 'color:var(--danger)', role: 'alert' });
    const form = h('form', { class: 'stack', onsubmit: (e) => {
      e.preventDefault(); const v = inp.value.replace(/\D/g, ''); const c = normalizeGtin(v);
      if (!c.ok) { err.textContent = c.reason === 'check' ? t('scan.bad_check') : t('scan.bad_len'); inp.focus(); return; }
      api.close(true); openCode(v, ctx, { fromScan: true });
    } }, h('div', { class: 'field' }, h('label', { for: 'mc' }, t('scan.manual_label')), inp, h('p', { id: 'mc-h', class: 'small muted' }, t('scan.manual_help')), err), h('button', { class: 'btn primary block', type: 'submit' }, icon('i-search'), t('scan.manual_go')));
    add2(b, form); setTimeout(() => inp.focus(), 50);
  } });
}
function add2(b, el) { b.append(el); }
