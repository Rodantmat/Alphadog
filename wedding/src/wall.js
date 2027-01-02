// TV wall made from guests' uploads: each photo is turned into a sharp TV copy, judged, and compared with what is already on the wall.
import { facesIn } from "./faces.js";
import { tvPage } from "./tv.js";
const MB = 1024 * 1024;
const PHOTO = /\.(jpe?g|png|gif|webp|avif|heic|heif)$/i;
const NOON_UTC = 17;                                  // 12:00 in Taganga (UTC-5, no summer time)
export const dayStart = (now = Date.now()) => { const d = new Date(now); d.setUTCHours(NOON_UTC, 0, 0, 0); return d.getTime() > now ? d.getTime() - 864e5 : d.getTime(); };
const getJson = async (env, k, d) => { const o = await env.MEDIA.get(k); return o ? o.json() : d; };
const putJson = (env, k, v) => env.MEDIA.put(k, JSON.stringify(v), { httpMetadata: { contentType: "application/json" } });
const b64 = buf => { const a = new Uint8Array(buf); let s = ""; for (let i = 0; i < a.length; i += 0x8000) s += String.fromCharCode.apply(null, a.subarray(i, i + 0x8000)); return btoa(s); };
const hex = n => [...crypto.getRandomValues(new Uint8Array(n))].map(x => x.toString(16).padStart(2, "0")).join("");

const noul = t => ({ type: "noul", instructions: t });
const QUESTIONS = {
  blurry: noul("Is the main subject of this photo blurry, out of focus or smeared by movement?"),
  eyes: noul("Does any main person in this photo have their eyes closed or caught mid-blink? Sunglasses and happy squinting while laughing do not count."),
  cut: noul("Is any main person badly cut off by the edge of the photo, for example part of the head or face is outside the frame?"),
  bad: noul("Is this a bad or accidental photo: very dark, washed out, a finger over the lens, the floor, or a strange unflattering moment?"),
  private: noul("Would this photo be inappropriate or embarrassing on a family TV at a wedding (nudity, vomiting, toilet, someone passed out)? Swimwear or bare chests at the beach, pool or while cooking on holiday are fine."),
  edge: noul("Is any person's head or face very close to the top or bottom edge of the photo?"),
  kind: { type: "choice", instructions: "What is this photo mainly of?", criteria: {
    people: "People: portraits, groups, dancing, smiles, celebration", scenery: "Landscape, beach, sea, sunset, mountains, town views",
    food_drink: "Food, drinks, cocktails, cake", details: "Wedding details: flowers, decorations, rings, dress, table setting",
    screenshot: "Screenshot, document, meme, poster, receipt or mostly text", other: "A random object or anything else" } },
  awkward: noul("Would a person in this photo be unhappy to see it on a big screen: a weird face, a strange or forced smile, mouth open mid-word or chewing, or an awkward pose?"),
  shop: noul("Is this mainly goods on sale in a shop or display case: price tags, shelves, packaging or a store aisle?"),
  paper: noul("Is this a phone screenshot, chat messages, a receipt, a ticket, a menu or a page of text, instead of a camera photo of people, a place, food or decorations? A wedding sign or a cake with writing does not count."),
  pix: noul("Is the picture quality very poor: visibly pixelated, broken into blocks, smeared or mushy, as if very low resolution or digitally zoomed in a lot? Ordinary night-photo grain does not count."),
  nice: { type: "score", instructions: "How good would this look on a big screen as a wedding memory?", criteria: ["poor", "fair", "good", "great"] },
};
const prob = a => typeof a === "number" ? a : a == null ? 0 : typeof a.noul === "number" ? a.noul : typeof a.probability === "number" ? a.probability : typeof a.value === "number" ? a.value : 0;
const picked = a => (a && (a.choice ?? a.value ?? a.answer ?? a.selected)) || "other";
const scored = a => typeof a === "number" ? a : a ? (a.score ?? a.value ?? 0) : 0;
const clef = async (env, images, state, questions) => {
  const r = await env.AI.run("@cf/cloudflare/clef-flash", { model: "clef-flash", state, images, questions });
  return (r.result || r).answers;
};

const POOR = 0.6, POOR_WHY = "too low resolution or zoomed in";
export function verdict(a) {
  const kind = picked(a.kind);
  if (prob(a.private) > 0.6) return "not for the family TV";
  if (prob(a.shop) > 0.5) return "a shop display, not a wedding moment";
  if (kind === "screenshot" || prob(a.paper) > 0.5) return "screenshot or text";
  if (prob(a.blurry) > 0.6) return "blurry";
  if (prob(a.pix) > POOR) return POOR_WHY;
  if (prob(a.eyes) > 0.7) return "eyes closed";
  if (prob(a.cut) > 0.7) return "someone is cut off";
  if (prob(a.bad) > 0.7) return "bad or accidental shot";
  if (prob(a.awkward) > 0.7 || prob(a.weirdFace) > 0.75) return "awkward face or pose";
  if (prob(a.shutEyes) > 0.7) return "eyes closed";
  if (kind === "other") return "no people, view, food or wedding detail";
  return "";
}

const CLOSEUPS = {
  shutEyes: noul("These are close-ups of the faces in one photo. Does any of them have closed or half-closed eyes? Sunglasses and happy squinting while laughing do not count."),
  weirdFace: noul("These are close-ups of the faces in one photo. Does any of them have a strange, distorted or unflattering expression?"),
};
// Same person? InsightFace fingerprints of one person usually score well above this; strangers score near zero.
const SAME_PERSON = 0.42;
export const whoIs = (v, refs) => ["rodo", "jessi"].find(n => (refs[n] || []).some(r => cosine(v, r) >= SAME_PERSON)) || null;
export function knowPeople(faces, people, refs) {
  return faces.map(f => {
    const us = whoIs(f.v, refs); if (us) return us;
    let best = null, c = 0; for (const p of people) { const x = cosine(f.v, p.v); if (x > c) { c = x; best = p; } }
    if (c >= SAME_PERSON) return best.id;
    const id = "g" + (people.length + 1); people.push({ id, v: f.v }); return id;
  });
}

const unit = v => { const n = Math.hypot(...v) || 1; return v.map(x => Math.round(x / n * 127)); };
export const cosine = (a, b) => { let d = 0, x = 0, y = 0; for (let i = 0; i < a.length; i++) { d += a[i] * b[i]; x += a[i] * a[i]; y += b[i] * b[i]; } return d / (Math.sqrt(x * y) || 1); };
// "If it looks alike at all, don't show it": near-identical by the numbers, or the judge says it is the same shot again.
const SURE = 0.97, ASK = 0.85;
async function looksLike(env, me, dataUri, others) {
  const near = others.map(o => ({ o, c: cosine(me.vec, o.vec) })).filter(x => x.c >= ASK).sort((a, b) => b.c - a.c).slice(0, 4);
  if (!near.length) return { twin: null, near: 0 };
  if (near[0].c >= SURE) return { twin: near[0].o, near: near[0].c };
  for (const n of near) {
    const o = await env.MEDIA.get("wall/" + n.o.id); if (!o) continue;
    const a = await clef(env, [dataUri, "data:image/jpeg;base64," + b64(await o.arrayBuffer())], "Two photos from the same wedding.", {
      same: noul("Are these two photos near-duplicates: almost the same shot taken twice, with the same people in almost the same pose, or the same view from the same spot? Different poses, different people or a different moment are not duplicates.") });
    if (prob(a.same) > 0.65) return { twin: n.o, near: n.c };
  }
  return { twin: null, near: near[0].c };
}

// Between two takes of the same moment, keep the one the people in it would pick.
async function firstIsBetter(env, first, second) {
  const ask = async (one, two) => (await clef(env, [one, two], "Two takes of the same moment at a wedding.", { best: {
    type: "choice", instructions: "Which photo would the people in it rather see on a big screen: more of them facing the camera, eyes open, natural smiles, sharp and well framed?",
    criteria: { first: "The first photo is clearly better", second: "The second photo is clearly better", equal: "About the same" } } })).best?.probabilities || {};
  // asked both ways round, because the judge leans towards whichever it sees first
  const [a, b] = await Promise.all([ask(first, second), ask(second, first)]);
  return ((a.first || 0) + (b.second || 0)) / 2 > 0.55;
}

const MIN_FACE_SHARP = 9;
let queue = Promise.resolve(); // the face models take one photo at a time
const oneAtATime = f => (queue = queue.catch(() => {}).then(f));

async function look(env, f) {
  const base = { src: f.key, at: new Date(f.at).getTime(), user: f.key.split("/")[1] || "" };
  if (f.size > 20 * MB) return { ...base, ok: false, why: "file over 20 MB" };
  const obj = await env.MEDIA.get(f.key); if (!obj) return null;
  const file = await obj.arrayBuffer(), taken = takenAt(file.slice(0, 512 * 1024));
  if (taken && taken < WEDDING_FROM) return { ...base, ok: false, why: "taken before the wedding" };
  const jpg = await (await env.IMAGES.input(new Blob([file]).stream()).transform({ width: 1920, height: 1440, fit: "scale-down" }).output({ format: "image/jpeg", quality: 90 })).response().arrayBuffer();
  const { width: w, height: h } = await env.IMAGES.info(new Blob([jpg]).stream());
  const uri = "data:image/jpeg;base64," + b64(jpg);
  const [a, e] = await Promise.all([
    clef(env, [uri], "A photo a guest took at a wedding by the sea.", QUESTIONS),
    env.AI.run("@cf/google/embeddinggemma-2", { messages: [[{ role: "user", content: [{ type: "image_url", image_url: { url: uri } }] }]], dimensions: 256 }),
  ]);
  const faces = await oneAtATime(() => facesIn(env, jpg, env.FACE_WASM));
  if (faces.sheet) Object.assign(a, await clef(env, ["data:image/jpeg;base64," + b64(faces.sheet)], "Face close-ups from a wedding photo.", CLOSEUPS));
  const id = hex(10); await env.MEDIA.put("wall/" + id, jpg, { httpMetadata: { contentType: "image/jpeg" } });
  const why = Math.min(w, h) < 600 ? "too small to be sharp on a TV" : faces.sharp != null && faces.sharp < MIN_FACE_SHARP ? "blurry faces" : verdict(a), kind = picked(a.kind);
  return { ...base, id, w, h, kind, why, ok: !why, score: +scored(a.nice).toFixed(2), fill: w / h >= 1.25 && !(kind === "people" && prob(a.edge) > 0.4),
    vec: unit((e.result || e).data[0].embedding), pix: +prob(a.pix).toFixed(2), raw: a, n: faces.count, faces: faces.faces, sharp: faces.sharp };
}

export async function processUploads(env, list, budgetMs = 45000) {
  const t0 = Date.now(), lock = await getJson(env, "private/wall-lock.json", { until: 0 });
  if (lock.until > t0) return { busy: true };
  await putJson(env, "private/wall-lock.json", { until: t0 + 90000 });
  const status = { at: t0, done: 0, waiting: 0, error: "" };
  try {
    const idx = await getJson(env, "private/photos.json", []), fails = await getJson(env, "private/photo-fails.json", {});
    const have = new Set(idx.map(x => x.src));
    const people = await getJson(env, "private/people.json", []), refs = await getJson(env, "private/refs.json", {});
    const todo = (await list(env, "uploads/")).filter(f => PHOTO.test(f.key) && !have.has(f.key) && (fails[f.key] || 0) < 5).sort((a, b) => new Date(a.at) - new Date(b.at));
    status.waiting = todo.length;
    while (todo.length && Date.now() - t0 < budgetMs) {
      const got = await Promise.all(todo.splice(0, 4).map(f => look(env, f).catch(e => { fails[f.key] = (fails[f.key] || 0) + 1; status.error = String(e.message).slice(0, 200); return null; })));
      for (const p of got.filter(Boolean).sort((a, b) => (b.score || 0) - (a.score || 0))) {
        if (p.ok && !p.video) {
          const jpg = await env.MEDIA.get("wall/" + p.id);
          try {
            const uri = "data:image/jpeg;base64," + b64(await jpg.arrayBuffer());
            const { twin, near } = await looksLike(env, p, uri, idx.filter(x => x.ok && x.vec));
            p.near = +near.toFixed(3);
            if (twin) {
              const old = p.n && dayStart(p.at) === dayStart(twin.at) ? await env.MEDIA.get("wall/" + twin.id) : null;
              if (old && await firstIsBetter(env, uri, "data:image/jpeg;base64," + b64(await old.arrayBuffer()))) { twin.ok = false; twin.why = "a better similar photo replaced it"; }
              else { p.ok = false; p.why = "looks like one already on the wall"; }
            }
          } catch (e) { fails[p.src] = (fails[p.src] || 0) + 1; status.error = String(e.message).slice(0, 200); continue; }
        }
        if (p.ok) p.who = knowPeople(p.faces || [], people, refs);
        idx.push(p); status.done++;
      }
      await putJson(env, "private/photos.json", idx); await putJson(env, "private/people.json", people);
    }
    status.waiting = todo.length;
    // photos judged before a newer check existed get that check too, a few at a time
    const unchecked = idx.filter(x => x.ok && x.id && !x.video && x.pix === undefined);
    for (let i = 0; i < unchecked.length && Date.now() - t0 < budgetMs; i += 6) {
      await Promise.all(unchecked.slice(i, i + 6).map(async p => {
        try {
          const o = await env.MEDIA.get("wall/" + p.id); if (!o) return;
          const a = await clef(env, ["data:image/jpeg;base64," + b64(await o.arrayBuffer())], "A photo a guest took at a wedding by the sea.", { pix: QUESTIONS.pix });
          p.pix = +prob(a.pix).toFixed(2); if (p.pix > POOR) { p.ok = false; p.why = POOR_WHY; }
        } catch (e) { status.error = String(e.message).slice(0, 200); }
      }));
      await putJson(env, "private/photos.json", idx);
    }
    await putJson(env, "private/photo-fails.json", fails);
    await putJson(env, "private/wall-status.json", status);
    await rebuild(env);
  } finally { await putJson(env, "private/wall-lock.json", { until: 0 }); }
  return status;
}

// the same order all day, so the TVs don't see a "new" list every time they ask
const rank = (id, seed) => { let h = seed >>> 0; for (const c of id) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0; return h; };
export const WEDDING_FROM = Date.parse("2026-12-22T00:00:00-05:00");
// newest date the camera wrote into the file, if it wrote any
export const takenAt = bytes => { const all = new TextDecoder("latin1").decode(bytes).match(/(?:19|20)\d\d:[01]\d:[0-3]\d [0-2]\d:[0-5]\d:[0-5]\d/g) || []; return all.length ? Math.max(...all.map(d => Date.parse(d.slice(0, 10).replace(/:/g, "-") + "T" + d.slice(11) + "-05:00") || 0)) : 0; };
export function choose(photos, over, now = Date.now()) {
  const since = dayStart(now), on = photos.filter(p => p.id && (over[p.id] ?? p.ok) && !p.video && p.user !== "TEST" && !(p.at < WEDDING_FROM)); // only what guests upload for this wedding
  const fresh = on.filter(p => p.at >= since).sort((a, b) => a.at - b.at);
  if (fresh.length >= HAND) return fresh;
  const seed = since / 36e5, older = on.filter(p => p.at < since).sort((a, b) => rank(a.id, seed) - rank(b.id, seed)).slice(0, HAND - fresh.length);
  return [...older, ...fresh];
}

// The order the TVs play: about 35% Rodo and Jessi, 40% groups, 17% one or two people, 8% views, food and details,
// while no guest keeps coming back more than the others.
export const MIX = { us: 35, group: 40, small: 17, other: 8 };
export const bucket = p => (p.who || []).some(w => w === "rodo" || w === "jessi") ? "us" : p.n >= 3 ? "group" : p.n >= 1 || p.kind === "people" ? "small" : "other";
export function playlist(pool, max = 240, repeat = 3, shown = {}) {
  const by = {}; for (const p of pool) (by[bucket(p)] ||= []).push(p);
  const uses = new Map(), seen = {}, given = {}, out = [], gap = Math.min(12, Math.floor(pool.length / 2));
  while (out.length < max) {
    const recent = out.slice(out.length - gap).map(p => p.id);
    // nothing comes round again while other photos are still waiting; Rodo and Jessi's may be one turn ahead
    const least = Math.min(...pool.map(p => uses.get(p.id) || 0));
    const may = (k, strict) => by[k].filter(p => (uses.get(p.id) || 0) < (k === "us" && repeat > 1 ? 8 : repeat) && !recent.includes(p.id) && (!strict || (uses.get(p.id) || 0) <= (k === "us" ? Math.min(least + 1, ...by.us.map(q => uses.get(q.id) || 0)) : least)));
    const strict = Object.keys(by).some(k => may(k, true).length), free = k => may(k, strict);
    const open = Object.keys(by).filter(k => free(k).length); if (!open.length) break;
    const prev = out[out.length - 1], due = k => (given[k] || 0) / MIX[k];
    open.sort((a, b) => due(a) - due(b) || MIX[b] - MIX[a]);
    // don't play the same sort of picture twice running if another sort is nearly as due
    const k = prev && open[1] && open[0] === bucket(prev) && due(open[1]) - due(open[0]) < 0.12 ? open[1] : open[0];
    const guests = p => (p.who || []).filter(w => w !== "rodo" && w !== "jessi");
    const last3 = out.slice(-3);
    const alike = p => Math.max(0, ...last3.map(q => p.vec && q.vec ? cosine(p.vec, q.vec) : 0));          // similar scene just now
    const again = p => prev ? guests(p).filter(w => (prev.who || []).includes(w)).length + (p.user && p.user === prev.user ? 1 : 0) : 0; // same guest or same camera
    const cost = p => (uses.get(p.id) || 0) * 1000 + (shown[p.id] || 0) * 100 + guests(p).reduce((s, w) => s + (seen[w] || 0), 0) / Math.max(1, guests(p).length) + alike(p) * 20 + again(p) * 8;
    let p = null, low = Infinity;
    for (const q of free(k)) { const c = cost(q); if (c < low || (c === low && q.at > p.at)) { p = q; low = c; } }
    out.push(p); uses.set(p.id, (uses.get(p.id) || 0) + 1); given[k] = (given[k] || 0) + 1; for (const w of guests(p)) seen[w] = (seen[w] || 0) + 1;
    if (Object.keys(by).every(x => by[x].every(q => uses.get(q.id)))) if (out.length >= Math.min(max, 60)) break; // every photo has had a turn
  }
  // the TVs loop the list, so it must not end on what it starts with
  while (out.length > 2 && out.slice(0, Math.min(3, gap)).some(p => p.id === out[out.length - 1].id)) out.pop();
  return out;
}
// The TVs get one hand of photos at a time, about 5 minutes of it. Every 5 minutes, or when new photos arrive,
// a new hand is dealt that favours photos not shown yet today.
// Portrait photos with people may lose a strip of empty top or bottom so they show bigger. Returns [top, bottom] as parts of the height.
export function trim(p) {
  const f = p.faces || [];
  if (!f.length || !(p.h > p.w) || p.w < 750 || p.h < 1200) return null;
  const size = f.map(x => x.box[3] - x.box[1]), big = Math.max(...size);
  if (big > 0.3 || (p.raw && prob(p.raw.edge) > 0.3)) return null; // already close up
  const head = Math.min(...f.map((x, i) => x.box[1] - size[i])), feet = 1 - Math.max(...f.map((x, i) => x.box[3] + size[i] * 2.5));
  const top = Math.max(0, Math.min(0.08, head)), bottom = big >= 0.11 ? Math.max(0, Math.min(0.07, feet)) : 0; // small faces mean whole bodies: keep the feet
  return top + bottom >= 0.03 ? [+top.toFixed(3), +bottom.toFixed(3)] : null;
}
// every photo on the wall has a short number that never changes, so one can be named and taken off
export async function numbers(env, ids = []) {
  const n = await getJson(env, "private/nums.json", {}); let top = Math.max(0, ...Object.values(n)), added = false;
  for (const id of ids) if (!n[id]) { n[id] = ++top; added = true; }
  if (added) await putJson(env, "private/nums.json", n);
  return n;
}
export const SLOT = 300000, HAND = 300;
export async function rebuild(env, now = Date.now()) {
  const [photos, over] = await Promise.all([getJson(env, "private/photos.json", []), getJson(env, "private/override.json", {})]);
  const day = dayStart(now), slot = Math.floor(now / SLOT), pool = choose(photos, over, now);
  const sig = pool.map(p => p.id + (p.who || []).join("")).sort().join() + "/trim1/ids";
  const before = await getJson(env, "private/show.json", null), same = before && before.day === day;
  if (same && before.slot === slot && before.sig === sig) return;
  const shown = same ? before.shown || {} : {};
  if (same && before.slot !== slot) for (const id of new Set(before.items.map(x => x.id))) shown[id] = (shown[id] || 0) + 1;
  // every photo once per round; a video every few photos
  const videos = pool.filter(p => p.video).sort((a, b) => b.at - a.at), list = playlist(pool.filter(p => !p.video), HAND, 1, shown);
  videos.slice(0, 60).forEach((v, i) => list.splice(Math.min(list.length, 4 + i * 7), 0, v));
  const items = list.map(p => ({ id: p.id, user: p.user === "Guest" ? "" : p.user, crop: trim(p), at: p.at }));
  const nums = await numbers(env, items.map(x => x.id)); for (const x of items) x.num = nums[x.id];
  await putJson(env, "private/show.json", { day, slot, sig, shown, items });
}
const pageVersion = env => [...tvPage(env.NAMES)].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
export async function wallItems(env) {
  const s = await getJson(env, "private/show.json", { items: [] });
  return { v: pageVersion(env), hint: "", items: s.items };
}
// A photo of Rodo or Jessi alone teaches the wall what they look like.
// A tag that no longer matches its samples goes back to being an ordinary person.
async function retag(env, photos, people, refs) {
  for (const p of photos) if (p.who) p.who = p.who.map((w, i) => whoIs(p.faces[i].v, refs) || (w === "rodo" || w === "jessi" ? knowPeople([p.faces[i]], people, refs)[0] : w));
  await putJson(env, "private/photos.json", photos); await putJson(env, "private/people.json", people); await rebuild(env);
}
export async function forgetRefs(env, who) {
  const refs = await getJson(env, "private/refs.json", {}); delete refs[who]; await putJson(env, "private/refs.json", refs);
  await retag(env, await getJson(env, "private/photos.json", []), await getJson(env, "private/people.json", []), refs);
  return { ok: true };
}
export async function addRef(env, who, bytes) {
  const jpg = await (await env.IMAGES.input(new Blob([bytes]).stream()).transform({ width: 1280, height: 1280, fit: "scale-down" }).output({ format: "image/jpeg", quality: 90 })).response().arrayBuffer();
  const f = await oneAtATime(() => facesIn(env, jpg, env.FACE_WASM)); if (f.count !== 1) return { ok: false, faces: f.count };
  const refs = await getJson(env, "private/refs.json", {}); (refs[who] ||= []).push(f.faces[0].v); await putJson(env, "private/refs.json", refs);
  const photos = await getJson(env, "private/photos.json", []), people = await getJson(env, "private/people.json", []);
  await retag(env, photos, people, refs);
  return { ok: true, count: refs[who].length };
}
