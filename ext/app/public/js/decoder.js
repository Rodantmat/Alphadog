// Decodificador EAN-13 / EAN-8 / UPC-A por líneas de escaneo. Sin dependencias, ~3 KB. Se usa cuando el navegador
// no trae BarcodeDetector con EAN, y para la foto del código. Módulo puro (se prueba en Node con filas sintéticas).
import { checkDigitOk } from './gtin.js';

const L = ['3211', '2221', '2122', '1411', '1132', '1231', '1114', '1312', '1213', '3112'].map((s) => [...s].map(Number));
const G = ['1123', '1222', '2212', '1141', '2311', '1321', '4111', '2131', '3121', '2113'].map((s) => [...s].map(Number));
const PARITY = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];

function digit(w, unit, tables) {
  let best = -1, bt = '', be = 1e9;
  for (const [name, tb] of tables) {
    for (let d = 0; d < 10; d++) {
      let e = 0;
      for (let j = 0; j < 4; j++) e += Math.abs(w[j] / unit - tb[d][j]);
      if (e < be) { be = e; best = d; bt = name; }
    }
  }
  return be < 1.6 ? { d: best, t: bt } : null;
}
const near = (v, m, lo = 0.45, hi = 1.9) => v >= m * lo && v <= m * hi;

function tryAt(r, i) {
  const m = (r[i] + r[i + 1] + r[i + 2]) / 3;
  if (!near(r[i], m, 0.6, 1.5) || !near(r[i + 1], m, 0.6, 1.5) || !near(r[i + 2], m, 0.6, 1.5)) return null;
  if (i > 0 && r[i - 1] < m * 2) return null; // zona de silencio
  for (const len of [13, 8]) {
    const half = len === 13 ? 6 : 4;
    const need = 3 + half * 4 + 5 + half * 4 + 3;
    if (i + need > r.length) continue;
    let p = i + 3, left = '', right = '', par = '', ok = true;
    for (let k = 0; k < half && ok; k++, p += 4) {
      const w = r.slice(p, p + 4), unit = (w[0] + w[1] + w[2] + w[3]) / 7;
      if (!near(unit, m, 0.55, 1.7)) { ok = false; break; }
      const x = digit(w, unit, len === 13 ? [['L', L], ['G', G]] : [['L', L]]);
      if (!x) { ok = false; break; }
      left += x.d; par += x.t;
    }
    if (!ok) continue;
    for (let k = 0; k < 5; k++) if (!near(r[p + k], m, 0.45, 1.9)) { ok = false; break; }
    if (!ok) continue;
    p += 5;
    for (let k = 0; k < half && ok; k++, p += 4) {
      const w = r.slice(p, p + 4), unit = (w[0] + w[1] + w[2] + w[3]) / 7;
      if (!near(unit, m, 0.55, 1.7)) { ok = false; break; }
      const x = digit(w, unit, [['R', L]]);
      if (!x) { ok = false; break; }
      right += x.d;
    }
    if (!ok) continue;
    let code;
    if (len === 13) { const f = PARITY.indexOf(par); if (f < 0) continue; code = f + left + right; } else code = left + right;
    if (checkDigitOk(code)) return code;
  }
  return null;
}

/** Decodifica una fila en escala de grises (Uint8Array / Array). Devuelve el código o null. */
export function decodeRow(row) {
  const n = row.length;
  let mn = 255, mx = 0;
  for (let i = 0; i < n; i++) { const v = row[i]; if (v < mn) mn = v; if (v > mx) mx = v; }
  if (mx - mn < 28) return null;
  // umbral local (media móvil) para tolerar sombras y brillo desigual
  const pre = new Float64Array(n + 1);
  for (let i = 0; i < n; i++) pre[i + 1] = pre[i] + row[i];
  const rad = Math.max(8, Math.floor(n / 12));
  const runs = [];
  let cur = null, len = 0;
  for (let i = 0; i < n; i++) {
    const a = Math.max(0, i - rad), b = Math.min(n, i + rad + 1);
    const mean = (pre[b] - pre[a]) / (b - a);
    const bar = row[i] < mean * 0.93 && row[i] < mn + (mx - mn) * 0.62;
    if (cur === null) { cur = bar; len = 1; } else if (bar === cur) len++; else { runs.push([cur, len]); cur = bar; len = 1; }
  }
  runs.push([cur, len]);
  while (runs.length && !runs[0][0]) runs.shift();
  while (runs.length && !runs[runs.length - 1][0]) runs.pop();
  const r = runs.map((x) => x[1]);
  if (r.length < 43) return null;
  const rev = r.slice().reverse();
  for (const arr of [r, rev]) {
    for (let i = 0; i + 3 <= arr.length; i += 2) {
      const c = tryAt(arr, i);
      if (c) return c;
    }
  }
  return null;
}

/** Escanea varias filas de una imagen {data(RGBA), width, height}. Devuelve { text, votes } o null. */
export function decodeImage(img, { rows = 13, transpose = false, span = [0.12, 0.88] } = {}) {
  const { data, width: w, height: h } = img;
  const gray = (x, y) => { const o = (y * w + x) * 4; return (data[o] * 299 + data[o + 1] * 587 + data[o + 2] * 114) / 1000; };
  const votes = new Map();
  const W = transpose ? h : w, H = transpose ? w : h;
  for (let k = 0; k < rows; k++) {
    const y = Math.round(H * (span[0] + ((span[1] - span[0]) * k) / Math.max(1, rows - 1)));
    const row = new Float32Array(W);
    for (let x = 0; x < W; x++) row[x] = transpose ? gray(y, x) : gray(x, y);
    const c = decodeRow(row);
    if (c) votes.set(c, (votes.get(c) || 0) + 1);
  }
  let best = null;
  for (const [text, v] of votes) if (!best || v > best.votes) best = { text, votes: v };
  return best;
}
