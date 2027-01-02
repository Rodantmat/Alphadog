// Wedding: (1) private guest uploads to R2, resumable; (2) a TV wall made from those uploads. Two separate features, one Worker.
import { guestPage } from "./guest.js";
import { adminPage } from "./admin.js";
import { tvPage } from "./tv.js";
import { processUploads, wallItems, rebuild, addRef, forgetRefs, shows } from "./wall.js";
import faceWasm from "../node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm";

// Only hashes live in the code. The real guest link and setup code are never committed.
const MB = 1024 * 1024;
const partSize = n => Math.max(5, Math.ceil(n / 9000 / MB)) * MB; // 5 MB is the smallest R2 allows: a dropped connection loses very little
const MAX_FILE = 100 * 1024 ** 3;
const TOTAL_CAP = 300 * 1024 ** 3;          // stops abuse from running up a storage bill
const OK_EXT = /\.(jpe?g|png|gif|webp|avif|heic|heif|dng|raw|tiff?|mp4|mov|m4v|qt|3gp|3g2|webm|mkv|avi|mts|hevc|insv|insp)$/i;
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const sha = async s => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
const same = (a, b) => { if (!a || !b || a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const rnd = n => hex(crypto.getRandomValues(new Uint8Array(n)));
const json = (o, s = 200, h = {}) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store", ...h } });
const html = b => new Response(b, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex", "referrer-policy": "no-referrer", "x-frame-options": "DENY", "x-content-type-options": "nosniff" } });

async function getJson(env, key, dflt) { const o = await env.MEDIA.get(key); return o ? o.json() : dflt; }
const putJson = (env, key, v) => env.MEDIA.put(key, JSON.stringify(v), { httpMetadata: { contentType: "application/json" } });

async function pbkdf(pw, salt) {
  const k = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 100000 }, k, 256));
}
async function mac(secret, msg) {
  const k = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, enc.encode(msg)));
}
async function cookieFor(auth) { const exp = Date.now() + 30 * 864e5; return `s=${exp}.${await mac(auth.secret, "" + exp)}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=2592000`; }
async function isAdmin(req, env) {
  const m = (req.headers.get("cookie") || "").match(/(?:^|; )s=(\d+)\.([0-9a-f]+)/); if (!m || +m[1] < Date.now()) return false;
  const auth = await getJson(env, "private/auth.json", null); return !!auth && same(m[2], await mac(auth.secret, m[1]));
}
let fails = [];

async function listAll(env, prefix) {
  const out = []; let cursor;
  do { const r = await env.MEDIA.list({ prefix, cursor, limit: 1000 }); for (const o of r.objects) out.push({ key: o.key, size: o.size, at: o.uploaded }); cursor = r.truncated ? r.cursor : null; } while (cursor);
  return out;
}
let usage = { at: 0, n: 0 };
async function used(env) { if (Date.now() - usage.at > 120e3) usage = { at: Date.now(), n: (await listAll(env, "uploads/")).reduce((a, o) => a + o.size, 0) }; return usage.n; }
const clean = (s, n) => (s || "").normalize("NFC").replace(/[^\p{L}\p{N} ._()-]/gu, "").replace(/\.{2,}/g, ".").trim().slice(0, n);

async function guestApi(req, env, url, action) {
  if (req.headers.get("x-guest") == null || !(env.GUEST_HASHES || "").split(",").includes(await sha(req.headers.get("x-guest")))) return json({ error: "link" }, 403);
  const q = url.searchParams, key = q.get("key") || "", up = q.get("u") || "";
  if (action === "start" && req.method === "POST") {
    const b = await req.json(); const size = +b.size, name = clean(b.name, 120) || "file";
    if (!OK_EXT.test(name)) return json({ error: "type" }, 415);
    if (!(size > 0) || size > MAX_FILE) return json({ error: "size" }, 413);
    if (await used(env) + size > TOTAL_CAP) return json({ error: "full" }, 507);
    const who = clean(b.guest, 40) || "Guest";
    const k = `uploads/${who}/${new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")}_${rnd(3)}_${name}`;
    const mp = await env.MEDIA.createMultipartUpload(k, { httpMetadata: { contentType: /^(image|video)\/[\w.+-]+$/.test(b.type || "") ? b.type : "application/octet-stream" } });
    return json({ key: k, u: mp.uploadId, part: partSize(size) });
  }
  if (!key.startsWith("uploads/")) return json({ error: "key" }, 400);
  if (action === "part" && req.method === "PUT") {
    const n = +q.get("n"); if (!(n >= 1 && n <= 10000)) return json({ error: "part" }, 400);
    const len = +req.headers.get("content-length"); if (!(len > 0 && len <= 20 * MB)) return json({ error: "length" }, 400);
    try { const p = await env.MEDIA.resumeMultipartUpload(key, up).uploadPart(n, req.body); return json({ etag: p.etag }); }
    catch (e) { return /does not exist|10024/.test(e.message) ? json({ error: "gone" }, 410) : json({ error: "retry" }, 503); }
  }
  if (action === "done" && req.method === "POST") {
    const { parts, size } = await req.json(); let o = null, msg = "";
    try { o = await env.MEDIA.resumeMultipartUpload(key, up).complete(parts); } catch (e) { msg = e.message; o = await env.MEDIA.head(key); } // a repeat of a finished one is fine
    if (!o) return /does not exist|10024|10025/.test(msg) ? json({ error: "gone" }, 410) : json({ error: "retry" }, 503);
    if (o.size !== +size) { await env.MEDIA.delete(key); return json({ error: "gone" }, 410); }
    usage.n += o.size; return json({ ok: true });
  }
  return json({ error: "?" }, 404);
}

async function serve(req, env, key, cache) {
  const o = await env.MEDIA.get(key, { range: req.headers, onlyIf: undefined }); if (!o) return new Response("not found", { status: 404 });
  const h = new Headers({ "accept-ranges": "bytes", "cache-control": cache, "x-content-type-options": "nosniff", "content-security-policy": "sandbox" }); o.writeHttpMetadata(h);
  const asked = req.headers.get("range"), r = o.range;
  if (asked && r && r.length != null) { const st = r.offset || 0; h.set("content-range", `bytes ${st}-${st + r.length - 1}/${o.size}`); h.set("content-length", r.length); return new Response(o.body, { status: 206, headers: h }); }
  h.set("content-length", o.size); return new Response(o.body, { headers: h });
}

// ---- the couple's own computer copies everything down and frees the cloud when it gets full
async function mover(req, env, url, a) {
  if (!same(await sha(req.headers.get("x-mover") || ""), env.MOVER_HASH)) return json({ error: "key" }, 403);
  if (a === "judged") return json({ photos: (await getJson(env, "private/photos.json", [])).map(({ vec, ...p }) => p), wall: await wallItems(env), status: await getJson(env, "private/wall-status.json", null) });
  if (a === "run" && req.method === "POST") return json(await processUploads(env, listAll, 25000));
  if (a === "forget" && req.method === "POST") { const { srcs } = await req.json(), all = await getJson(env, "private/photos.json", []), gone = all.filter(p => (srcs || []).includes(p.src)); await dropFromWall(env, gone.map(p => p.src)); return json({ forgot: gone.length }); }
  if (a === "list") { const f = await listAll(env, "uploads/"); return json({ total: f.reduce((s, o) => s + o.size, 0), files: f }); }
  if (a === "file") { const k = url.searchParams.get("key") || ""; return k.startsWith("uploads/") ? serve(req, env, k, "no-store") : json({ error: "key" }, 400); }
  if (a === "delete" && req.method === "POST") {                       // only if the computer reports the exact same size
    const { key, size } = await req.json(); if (typeof key !== "string" || !key.startsWith("uploads/")) return json({ error: "key" }, 400);
    const o = await env.MEDIA.head(key); if (!o) return json({ ok: true }); if (o.size !== +size) return json({ error: "size differs, kept" }, 409);
    await env.MEDIA.delete(key); usage.at = 0; return json({ ok: true });
  }
  return json({ error: "?" }, 404);
}

async function dropFromWall(env, srcs) {
  const all = await getJson(env, "private/photos.json", []), gone = all.filter(p => srcs.includes(p.src));
  if (!gone.length) return;
  await putJson(env, "private/photos.json", all.filter(p => !srcs.includes(p.src))); 
  const ids = gone.filter(p => p.id).map(p => "wall/" + p.id); if (ids.length) await env.MEDIA.delete(ids);
  await rebuild(env);
}

async function adminApi(req, env, url, a) {
  if (req.method !== "GET" && req.headers.get("origin") !== url.origin) return json({ error: "origin" }, 403);
  if (a === "setup" && req.method === "POST") {
    const { code, password } = await req.json();
    if (await env.MEDIA.head("private/auth.json")) return json({ error: "Already set up. Just sign in." }, 409);
    if (!same(await sha(code || ""), env.SETUP_HASH)) return json({ error: "This setup link isn't right." }, 403);
    if (!password || password.length < 10) return json({ error: "Use at least 10 characters." }, 400);
    const salt = rnd(16), auth = { salt, hash: await pbkdf(password, salt), secret: rnd(32) };
    await putJson(env, "private/auth.json", auth); return json({ ok: true }, 200, { "set-cookie": await cookieFor(auth) });
  }
  if (a === "login" && req.method === "POST") {
    fails = fails.filter(t => t > Date.now() - 6e5); if (fails.length > 15) return json({ error: "Too many tries. Wait 10 minutes." }, 429);
    const { password } = await req.json(), auth = await getJson(env, "private/auth.json", null);
    if (!auth || !same(await pbkdf(password || "", auth.salt), auth.hash)) { fails.push(Date.now()); return json({ error: "Wrong password." }, 403); }
    return json({ ok: true }, 200, { "set-cookie": await cookieFor(auth) });
  }
  if (!(await isAdmin(req, env))) return json({ error: "signin" }, 401);
  if (a === "files") return json({ files: await listAll(env, "uploads/") });
  if (a === "file") { const k = url.searchParams.get("key") || ""; return k.startsWith("uploads/") ? serve(req, env, k, "private, max-age=3600") : json({ error: "key" }, 400); }
  if (a === "delete" && req.method === "POST") { const { keys } = await req.json(); const ok = (keys || []).filter(k => typeof k === "string" && k.startsWith("uploads/")).slice(0, 1000); if (ok.length) { await env.MEDIA.delete(ok); await dropFromWall(env, ok); } usage.at = 0; return json({ deleted: ok.length }); }
  if (a === "wall") { const over = await getJson(env, "private/override.json", {}), nums = await getJson(env, "private/nums.json", {}); return json({ photos: (await getJson(env, "private/photos.json", [])).filter(p => p.id).map(p => ({ id: p.id, num: nums[p.id], user: p.user, video: !!p.video, why: p.why, on: over[p.id] ?? shows(p) })), status: await getJson(env, "private/wall-status.json", null), tv: "/tv/" }); }
  if (a === "ref" && req.method === "POST") { const who = url.searchParams.get("who"); return who === "rodo" || who === "jessi" ? json(url.searchParams.has("forget") ? await forgetRefs(env, who) : await addRef(env, who, await req.arrayBuffer())) : json({ error: "who" }, 400); }
  if (a === "rejudge" && req.method === "POST") { await env.MEDIA.delete(["private/photos.json", "private/people.json", "private/photo-fails.json", "private/show.json"]); return json({ ok: true }); }
  if (a === "judged") return json({ nums: await getJson(env, "private/nums.json", {}), photos: (await getJson(env, "private/photos.json", [])).map(({ vec, faces, ...p }) => p), status: await getJson(env, "private/wall-status.json", null), refs: Object.fromEntries(Object.entries(await getJson(env, "private/refs.json", {})).map(([k, v]) => [k, v.length])), wall: await wallItems(env) });
  if (a === "show" && req.method === "POST") { const { id, on } = await req.json(); const o = await getJson(env, "private/override.json", {}); o[id] = !!on; await putJson(env, "private/override.json", o); await rebuild(env); return json({ ok: true }); }
  return json({ error: "?" }, 404);
}

export default {
  async fetch(req, env0) {
    const env = { ...env0, FACE_WASM: faceWasm };
    const url = new URL(req.url), p = url.pathname.split("/").filter(Boolean);
    try {
      if (!p.length || p[0] === "g") return html(guestPage(env.NAMES));
      if (p[0] === "api" && p[1] === "wall") return (env.GUEST_HASHES || "").split(",").includes(await sha(url.searchParams.get("k") || "")) ? json(await wallItems(env)) : json({ error: "link" }, 403);
      if (p[0] === "api") return await guestApi(req, env, url, p[1]);
      if (p[0] === "admin" && p[1] === "api") return await adminApi(req, env, url, p[2]);
      if (p[0] === "admin" || p[0] === "setup") return html(adminPage(env.NAMES));
      if (p[0] === "tv") return html(tvPage(env.NAMES));
      if (p[0] === "app") { const a = await env.MODELS.fetch("https://models/wall.apk"); return a.ok ? new Response(a.body, { headers: { "content-type": "application/vnd.android.package-archive", "content-disposition": "attachment; filename=jessirodo-wall.apk", "cache-control": "no-store" } }) : new Response("not built", { status: 404 }); }
      if (p[0] === "mover") return await mover(req, env, url, p[1]);
      if (p[0] === "w" && /^[0-9a-f]{20}$/.test(p[1] || "")) return serve(req, env, "wall/" + p[1], "private, max-age=86400");
      if (p[0] === "robots.txt") return new Response("User-agent: *\nDisallow: /\n");
      return new Response("Please scan the QR code again.", { status: 404 });
    } catch (e) { console.error(e.stack); return json({ error: "retry" }, 500); }
  },
  async scheduled(_e, env, ctx) { ctx.waitUntil(processUploads({ ...env, FACE_WASM: faceWasm }, listAll)); },
};
