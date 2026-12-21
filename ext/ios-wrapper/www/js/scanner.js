// Cámara + lectura de códigos. BarcodeDetector nativo solo si soporta ean_13; si no, decodificador propio por líneas.
import { decodeImage } from './decoder.js';

const WANT = ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'qr_code', 'data_matrix'];
let nativeFormats = null;
export async function nativeFormatsSupported() {
  if (nativeFormats) return nativeFormats;
  nativeFormats = [];
  try { if ('BarcodeDetector' in window) { const f = await window.BarcodeDetector.getSupportedFormats(); if (f.includes('ean_13')) nativeFormats = WANT.filter((x) => f.includes(x)); } } catch { /* sin soporte */ }
  return nativeFormats;
}
export const isIOS = () => /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
export const isStandalone = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

export class Scanner {
  constructor({ video, onCode, onEvent }) { this.video = video; this.onCode = onCode; this.onEvent = onEvent || (() => {}); this.stream = null; this.timer = 0; this.running = false; this.torchOn = false; this.restarted = false; this.canvas = document.createElement('canvas'); }
  async start() {
    if (this.running) return; this.running = true;
    const t0 = performance.now();
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } } });
    } catch (e) { this.running = false; this.onEvent({ type: 'error', name: e.name, fast: performance.now() - t0 < 100 }); return; }
    this.video.srcObject = this.stream; this.video.setAttribute('playsinline', ''); this.video.muted = true;
    try { await this.video.play(); } catch { /* el usuario ya tocó el botón */ }
    const track = this.stream.getVideoTracks()[0], caps = (track.getCapabilities && track.getCapabilities()) || {};
    try { const adv = []; if (caps.focusMode && caps.focusMode.includes('continuous')) adv.push({ focusMode: 'continuous' }); if (caps.zoom) adv.push({ zoom: Math.min(2, caps.zoom.max || 1) }); if (adv.length) await track.applyConstraints({ advanced: adv }); } catch { /* opcional */ }
    this.onEvent({ type: 'ready', torch: !!caps.torch });
    this.native = (await nativeFormatsSupported()).length ? new window.BarcodeDetector({ formats: await nativeFormatsSupported() }) : null;
    this.watch = setTimeout(() => this.checkFrames(), 2000);
    this.loop();
  }
  checkFrames() {
    if (!this.running) return;
    const tr = this.stream && this.stream.getVideoTracks()[0];
    if (this.video.videoWidth === 0 || (tr && tr.muted)) {
      if (!this.restarted) { this.restarted = true; this.stop(); this.start(); } else this.onEvent({ type: 'noframes' });
    }
  }
  loop() {
    if (!this.running) return;
    this.timer = setTimeout(async () => {
      try { if (this.video.readyState >= 2 && !this.paused) await this.tick(); } catch { /* frame perdido */ }
      this.loop();
    }, 130);
  }
  async tick() {
    if (this.native) {
      const r = await this.native.detect(this.video);
      if (r && r.length) this.onCode(r[0].rawValue, r[0].format);
      return;
    }
    const vw = this.video.videoWidth, vh = this.video.videoHeight; if (!vw) return;
    const w = Math.min(800, vw), h = Math.round((vh * w) / vw);
    this.canvas.width = w; this.canvas.height = h;
    const ctx = this.canvas.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(this.video, 0, 0, w, h);
    const res = decodeImage(ctx.getImageData(0, 0, w, h), { rows: 15, span: [0.3, 0.7] });
    if (res && res.votes >= 2) this.onCode(res.text, 'ean');
  }
  async setTorch(on) {
    const tr = this.stream && this.stream.getVideoTracks()[0]; if (!tr) return false;
    try { await tr.applyConstraints({ advanced: [{ torch: !!on }] }); this.torchOn = !!on; this.onEvent({ type: 'torch', on: !!on }); return true; } catch { return false; }
  }
  /** Libera la cámara por completo: apaga la linterna de forma explícita ANTES de parar cada pista (en Android/iOS parar la pista no siempre la apaga). */
  stop() {
    this.running = false; clearTimeout(this.timer); clearTimeout(this.watch);
    const stream = this.stream; this.stream = null;
    if (stream) stream.getTracks().forEach((tr) => {
      try { if (tr.kind === 'video' && tr.readyState === 'live') tr.applyConstraints({ advanced: [{ torch: false }] }).catch(() => {}); } catch { /* sin linterna */ }
      try { tr.stop(); } catch { /* ya parada */ }
    });
    this.torchOn = false;
    if (this.video) { try { this.video.pause(); } catch { /* nada */ } this.video.srcObject = null; this.video.removeAttribute('src'); }
    this.onEvent({ type: 'torch', on: false });
  }
}

/** Foto del código: intenta el detector nativo y, si no, las líneas de escaneo en varios tamaños y giros. */
export async function decodePhoto(file) {
  let bmp;
  try { bmp = await createImageBitmap(file, { imageOrientation: 'from-image' }); } catch { bmp = await createImageBitmap(file); }
  try {
    const f = await nativeFormatsSupported();
    if (f.length) { const r = await new window.BarcodeDetector({ formats: f }).detect(bmp); if (r.length) return r[0].rawValue; }
  } catch { /* sigue con el decodificador propio */ }
  const cv = document.createElement('canvas'), ctx = cv.getContext('2d', { willReadFrequently: true });
  for (const maxW of [1600, 1000, 640]) {
    const sc = Math.min(1, maxW / Math.max(bmp.width, bmp.height)); cv.width = Math.round(bmp.width * sc); cv.height = Math.round(bmp.height * sc);
    ctx.drawImage(bmp, 0, 0, cv.width, cv.height);
    const img = ctx.getImageData(0, 0, cv.width, cv.height);
    for (const tr of [false, true]) { const r = decodeImage(img, { rows: 31, transpose: tr, span: [0.05, 0.95] }); if (r) return r.text; }
  }
  return null;
}
let actx;
export function beep() { try { actx = actx || new (window.AudioContext || window.webkitAudioContext)(); const o = actx.createOscillator(), g = actx.createGain(); o.frequency.value = 1040; g.gain.value = 0.08; o.connect(g); g.connect(actx.destination); o.start(); o.stop(actx.currentTime + 0.09); } catch { /* sin audio */ } }
