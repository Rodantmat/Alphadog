// Wedding: (1) private guest uploads to R2, resumable; (2) Instagram wall for the hotel TVs. Two separate features, one Worker.
import { guestPage } from "./guest.js";
import { adminPage } from "./admin.js";
import { tvPage } from "./tv.js";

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

// ---- Instagram wall -------------------------------------------------------------------------------------------
const F = "id,media_type,media_url,permalink,timestamp,username,caption,thumbnail_url";
export async function ingest(env) {
  const cfg = await getJson(env, "private/ig.json", null); if (!cfg || !cfg.token) return { skipped: true };
  const base = env.IG_BASE || "https://graph.instagram.com";
  const call = async (p, q) => { const r = await fetch(`${base}/${p}?` + new URLSearchParams({ ...q, access_token: cfg.token })); const b = await r.json().catch(() => ({})); if (!r.ok) throw new Error((b.error && b.error.message) || "HTTP " + r.status); return b; };
  const status = { at: Date.now(), ok: true, added: 0 }; let changed = false;
  try {
    if (Date.now() - (cfg.refreshed || 0) > 7 * 864e5) { try { const t = await call("refresh_access_token", { grant_type: "ig_refresh_token" }); if (t.access_token) cfg.token = t.access_token; } catch {} cfg.refreshed = Date.now(); changed = true; }
    if (!cfg.username) { cfg.username = (await call("me", { fields: "username" })).username; changed = true; }
    if (changed) await putJson(env, "private/ig.json", cfg);
    const idx = await getJson(env, "private/wall.json", []); const have = new Set(idx.map(x => x.src));
    let after = "", fresh = [];
    for (let page = 0; page < 5; page++) {
      const q = { limit: "50", ...(after && { after }) }; let b;
      try { b = await call("me/tags", { ...q, fields: F + ",children{media_type,media_url,thumbnail_url}" }); } catch { b = await call("me/tags", { ...q, fields: F }); }
      const news = (b.data || []).filter(m => !have.has(m.id)); fresh.push(...news);
      after = b.paging && b.paging.next && b.paging.cursors && b.paging.cursors.after; if (!after || !news.length) break;
    }
    for (const m of fresh.reverse().slice(0, 25)) {                         // oldest first; the rest arrive next minute
      const kids = m.children && m.children.data && m.children.data.length ? m.children.data : [m]; let n = 0, got = 0, seen = 0;
      for (const c of kids) {
        const src = c.media_type === "VIDEO" ? c.thumbnail_url : c.media_url || c.thumbnail_url; if (!src) continue; seen++;
        const r = await fetch(src); if (!r.ok || !/^image\//.test(r.headers.get("content-type") || "")) continue;
        const id = (await sha(m.id + ":" + n++)).slice(0, 20); // copied, because Instagram's own image links expire
        await env.MEDIA.put("wall/" + id, await r.arrayBuffer(), { httpMetadata: { contentType: r.headers.get("content-type") } });
        idx.push({ id, src: m.id, user: m.username || "", text: (m.caption || "").slice(0, 160), at: m.timestamp, link: m.permalink || "" }); got++;
      }
      if (got) { status.added += got; await putJson(env, "private/wall.json", idx); }
    }
  } catch (e) { status.ok = false; status.error = e.message.replaceAll(cfg.token, "***").slice(0, 200); }
  await putJson(env, "private/ig-status.json", status); return status;
}
// Hashtag posts through Walls.io, which has Instagram's approval for hashtags. Pictures are copied, so they stay even after the service ends.
export async function ingestWalls(env) {
  const cfg = await getJson(env, "private/walls.json", null); if (!cfg || !cfg.token) return { skipped: true };
  const status = { at: Date.now(), ok: true, added: 0, seen: 0, noPicture: 0 };
  try {
    const q = new URLSearchParams({ access_token: cfg.token, limit: "300", fields: "id,type,comment,external_name,external_fullname,post_image,post_image_cdn,created,permalink,state" });
    const r = await fetch(`${env.WALLS_BASE || "https://api.walls.io/v1"}/posts?${q}`); const b = await r.json().catch(() => ({}));
    if (!r.ok || !Array.isArray(b.data)) throw new Error((b.error && (b.error.message || b.error)) || b.message || "HTTP " + r.status);
    const idx = await getJson(env, "private/wall.json", []), have = new Set(idx.map(x => x.src));
    const ok = b.data.filter(p => !p.state || p.state === "visible"); status.seen = ok.length;
    for (const p of ok.filter(p => !have.has("walls" + p.id)).reverse()) {
      if (status.added >= 25) break; const src = p.post_image_cdn || p.post_image; if (!src) { status.noPicture++; continue; }
      const im = await fetch(src); if (!im.ok || !/^image\//.test(im.headers.get("content-type") || "")) { status.noPicture++; continue; }
      const id = (await sha("walls" + p.id)).slice(0, 20); await env.MEDIA.put("wall/" + id, await im.arrayBuffer(), { httpMetadata: { contentType: im.headers.get("content-type") } });
      idx.push({ id, src: "walls" + p.id, user: (p.external_name || p.external_fullname || "").replace(/^@/, ""), text: (p.comment || "").slice(0, 160), at: p.created || "", link: p.permalink || "" }); status.added++;
      await putJson(env, "private/wall.json", idx);
    }
  } catch (e) { status.ok = false; status.error = String(e.message).replaceAll(cfg.token, "***").slice(0, 200); }
  await putJson(env, "private/walls-status.json", status); return status;
}
async function wall(env) {
  const [idx, hidden, cfg, wl] = await Promise.all([getJson(env, "private/wall.json", []), getJson(env, "private/hidden.json", []), getJson(env, "private/ig.json", {}), getJson(env, "private/walls.json", {})]);
  const hint = wl.token && wl.tag ? "Post with #" + wl.tag : cfg.username ? "Tag @" + cfg.username : "";
  const h = new Set(hidden); return { account: cfg.username || "", hint, items: idx.filter(x => !h.has(x.id)).map(({ id, user, text, at }) => ({ id, user, text, at })) };
}

// ---- the couple's own computer copies everything down and frees the cloud when it gets full
async function mover(req, env, url, a) {
  if (!same(await sha(req.headers.get("x-mover") || ""), env.MOVER_HASH)) return json({ error: "key" }, 403);
  if (a === "list") { const f = await listAll(env, "uploads/"); return json({ total: f.reduce((s, o) => s + o.size, 0), files: f }); }
  if (a === "file") { const k = url.searchParams.get("key") || ""; return k.startsWith("uploads/") ? serve(req, env, k, "no-store") : json({ error: "key" }, 400); }
  if (a === "delete" && req.method === "POST") {                       // only if the computer reports the exact same size
    const { key, size } = await req.json(); if (typeof key !== "string" || !key.startsWith("uploads/")) return json({ error: "key" }, 400);
    const o = await env.MEDIA.head(key); if (!o) return json({ ok: true }); if (o.size !== +size) return json({ error: "size differs, kept" }, 409);
    await env.MEDIA.delete(key); usage.at = 0; return json({ ok: true });
  }
  return json({ error: "?" }, 404);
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
  if (a === "delete" && req.method === "POST") { const { keys } = await req.json(); const ok = (keys || []).filter(k => typeof k === "string" && k.startsWith("uploads/")).slice(0, 1000); if (ok.length) await env.MEDIA.delete(ok); usage.at = 0; return json({ deleted: ok.length }); }
  if (a === "wall") return json({ ...(await wall(env)), hidden: await getJson(env, "private/hidden.json", []), status: await getJson(env, "private/ig-status.json", null), walls: await getJson(env, "private/walls-status.json", null), connected: !!(await env.MEDIA.head("private/ig.json")) });
  if (a === "hide" && req.method === "POST") { const { id } = await req.json(); const h = await getJson(env, "private/hidden.json", []); if (!h.includes(id)) h.push(id); await putJson(env, "private/hidden.json", h); return json({ ok: true }); }
  if (a === "tvurl" && req.method === "POST") { const { url: t } = await req.json(); if (t && !/^https:\/\/[^\s]+$/.test(t)) return json({ error: "Paste a full https:// address." }, 400); await putJson(env, "private/tv.json", { url: t || "" }); return json({ ok: true }); }
  if (a === "walls" && req.method === "POST") { const { token, tag } = await req.json(); await putJson(env, "private/walls.json", { token: (token || "").trim(), tag: (tag || "").replace(/[^\p{L}\p{N}_]/gu, "") }); return json(await ingestWalls(env)); }
  if (a === "clearwall" && req.method === "POST") { await putJson(env, "private/hidden.json", [...new Set([...(await getJson(env, "private/hidden.json", [])), ...(await getJson(env, "private/wall.json", [])).map(x => x.id)])]); return json({ ok: true }); }
  if (a === "token" && req.method === "POST") { const { token } = await req.json(); await putJson(env, "private/ig.json", { token: (token || "").trim(), refreshed: Date.now() }); return json(await ingest(env)); }
  return json({ error: "?" }, 404);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url), p = url.pathname.split("/").filter(Boolean);
    try {
      if (!p.length || p[0] === "g") return html(guestPage(env.NAMES));
      if (p[0] === "api" && p[1] === "wall") return json(await wall(env), 200, { "access-control-allow-origin": "*" });
      if (p[0] === "api") return await guestApi(req, env, url, p[1]);
      if (p[0] === "admin" && p[1] === "api") return await adminApi(req, env, url, p[2]);
      if (p[0] === "admin" || p[0] === "setup") return html(adminPage(env.NAMES));
      if (p[0] === "tv") { const ext = (await getJson(env, "private/tv.json", {})).url; return ext ? Response.redirect(ext, 302) : html(tvPage(env.NAMES)); }
      if (p[0] === "mover") return await mover(req, env, url, p[1]);
      if (p[0] === "w" && /^[0-9a-f]{20}$/.test(p[1] || "")) { if ((await getJson(env, "private/hidden.json", [])).includes(p[1])) return new Response("not found", { status: 404 }); return serve(req, env, "wall/" + p[1], "public, max-age=86400"); }
      if (p[0] === "robots.txt") return new Response("User-agent: *\nDisallow: /\n");
      return new Response("Please scan the QR code again.", { status: 404 });
    } catch (e) { console.error(e.stack); return json({ error: "retry" }, 500); }
  },
  async scheduled(_e, env, ctx) { ctx.waitUntil((async () => { await ingest(env); await ingestWalls(env); })()); },
};
