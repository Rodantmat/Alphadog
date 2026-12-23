// Finds the faces in a photo and turns each into a short "fingerprint", so the wall knows Rodo, Jessi, and who keeps reappearing.
// Models: InsightFace buffalo_s (detector det_500m + recognizer w600k_mbf), shipped with the Worker as private assets.
import * as ort from "./ort-patched.mjs";
import factory from "./ort-factory-patched.mjs";
import jpeg from "jpeg-js";

let sessions = null;
export async function loadFaces(env, wasmModule) {
  if (sessions) return sessions;
  if (wasmModule) { // Workers may not compile wasm from bytes, so hand the runtime the ready-made module
    globalThis.__ortFactory = factory;
    const real = WebAssembly.instantiate.bind(WebAssembly), dummy = new ArrayBuffer(8);
    WebAssembly.instantiate = (bin, imports) => bin === dummy || (bin && bin.byteLength === 8) ? real(wasmModule, imports).then(instance => ({ instance, module: wasmModule })) : real(bin, imports);
    ort.env.wasm.wasmBinary = dummy;
  }
  ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;
  const get = async k => { const o = await env.MODELS.fetch("https://models/" + k); if (!o.ok) throw new Error("face model missing: " + k); return new Uint8Array(await o.arrayBuffer()); };
  const det = await ort.InferenceSession.create(await get("det_500m.onnx"));
  const rec = await ort.InferenceSession.create(await get("w600k_mbf.onnx"));
  return (sessions = { det, rec });
}

const at = (img, x, y, c) => { // bilinear sample, black outside
  const x0 = Math.floor(x), y0 = Math.floor(y), dx = x - x0, dy = y - y0; let v = 0;
  for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) { const X = x0 + i, Y = y0 + j; if (X >= 0 && Y >= 0 && X < img.width && Y < img.height) v += img.data[(Y * img.width + X) * 4 + c] * (i ? dx : 1 - dx) * (j ? dy : 1 - dy); }
  return v;
};

async function detect(det, img) {
  const N = 640, s = Math.max(img.width, img.height) / N, input = new Float32Array(3 * N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) for (let c = 0; c < 3; c++) input[c * N * N + y * N + x] = (at(img, (x + .5) * s - .5, (y + .5) * s - .5, c) - 127.5) / 128;
  const out = await det.run({ [det.inputNames[0]]: new ort.Tensor("float32", input, [1, 3, N, N]) });
  const o = det.outputNames.map(n => out[n].data), found = [];
  [8, 16, 32].forEach((stride, k) => {
    const score = o[k], box = o[k + 3], pts = o[k + 6], w = N / stride;
    for (let i = 0; i < score.length; i++) {
      if (score[i] < 0.5) continue;
      const cell = Math.floor(i / 2), cx = (cell % w) * stride, cy = Math.floor(cell / w) * stride;
      found.push({ score: score[i],
        box: [cx - box[i * 4] * stride, cy - box[i * 4 + 1] * stride, cx + box[i * 4 + 2] * stride, cy + box[i * 4 + 3] * stride].map(v => v * s),
        pts: [0, 1, 2, 3, 4].map(p => [(cx + pts[i * 10 + p * 2] * stride) * s, (cy + pts[i * 10 + p * 2 + 1] * stride) * s]) });
    }
  });
  found.sort((a, b) => b.score - a.score);
  const iou = (a, b) => { const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]); if (w <= 0 || h <= 0) return 0; const i = w * h; return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i); };
  return found.filter((f, i) => !found.slice(0, i).some(g => iou(f.box, g.box) > 0.4));
}

// where ArcFace expects the eyes, nose and mouth corners in a 112x112 face
const REF = [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]];
async function fingerprint(rec, img, pts) {
  const mean = a => a.reduce((m, p) => [m[0] + p[0] / a.length, m[1] + p[1] / a.length], [0, 0]);
  const ms = mean(REF), md = mean(pts); let a = 0, b = 0, d = 0; // similarity transform from the 112 square back into the photo
  for (let i = 0; i < 5; i++) { const x = REF[i][0] - ms[0], y = REF[i][1] - ms[1], u = pts[i][0] - md[0], v = pts[i][1] - md[1]; a += x * u + y * v; b += x * v - y * u; d += x * x + y * y; }
  a /= d; b /= d;
  const input = new Float32Array(3 * 112 * 112);
  for (let y = 0; y < 112; y++) for (let x = 0; x < 112; x++) {
    const X = md[0] + a * (x - ms[0]) - b * (y - ms[1]), Y = md[1] + b * (x - ms[0]) + a * (y - ms[1]);
    for (let c = 0; c < 3; c++) input[c * 12544 + y * 112 + x] = (at(img, X, Y, c) - 127.5) / 127.5;
  }
  const out = await rec.run({ [rec.inputNames[0]]: new ort.Tensor("float32", input, [1, 3, 112, 112]) });
  const v = Array.from(out[rec.outputNames[0]].data), n = Math.hypot(...v) || 1;
  return v.map(x => Math.round(x / n * 1000));
}

// Close-ups of the faces on one sheet, so the judge can really see eyes and expressions; plus how sharp the faces are.
function sheet(img, boxes) {
  const T = 224, cols = Math.min(4, boxes.length), rows = Math.ceil(boxes.length / 4), data = new Uint8Array(cols * T * rows * T * 4).fill(255), sharp = [];
  boxes.forEach((b, n) => {
    const cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2, side = Math.max(b[2] - b[0], b[3] - b[1]) * 1.4, g = new Float32Array(T * T);
    for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) {
      const X = cx - side / 2 + x * side / T, Y = cy - side / 2 + y * side / T, o = ((Math.floor(n / 4) * T + y) * cols * T + (n % 4) * T + x) * 4;
      for (let c = 0; c < 3; c++) data[o + c] = at(img, X, Y, c);
      g[y * T + x] = data[o] * .3 + data[o + 1] * .59 + data[o + 2] * .11;
    }
    let sum = 0, sq = 0, k = 0; // Laplacian variance over the middle of the face
    for (let y = 40; y < T - 40; y++) for (let x = 40; x < T - 40; x++) { const i = y * T + x, l = 4 * g[i] - g[i - 1] - g[i + 1] - g[i - T] - g[i + T]; sum += l; sq += l * l; k++; }
    sharp.push(sq / k - (sum / k) ** 2);
  });
  return { jpg: jpeg.encode({ data, width: cols * T, height: rows * T }, 90).data, sharp };
}

// Faces big enough to matter (not strangers far in the background), largest first.
export async function facesIn(env, jpgBytes, wasmModule, max = 12) {
  const { det, rec } = await loadFaces(env, wasmModule);
  const img = jpeg.decode(new Uint8Array(jpgBytes), { useTArray: true, formatAsRGBA: true, maxMemoryUsageInMB: 200 });
  const all = await detect(det, img), big = Math.max(0, ...all.map(f => f.box[3] - f.box[1]));
  const main = all.filter(f => f.box[3] - f.box[1] >= Math.max(img.height * 0.045, big * 0.35)).sort((a, b) => (b.box[3] - b.box[1]) - (a.box[3] - a.box[1]));
  const out = [];
  for (const f of main.slice(0, max)) out.push({ box: f.box.map((v, i) => +(v / (i % 2 ? img.height : img.width)).toFixed(3)), v: await fingerprint(rec, img, f.pts) });
  const s = main.length ? sheet(img, main.slice(0, 8).map(f => f.box)) : null;
  return { count: main.length, faces: out, sheet: s && s.jpg, sharp: s ? Math.round(Math.max(...s.sharp)) : null };
}
