// Product pictures kept in R2. The key is the SHA-1 of the source link, so a changed link never shows the old picture.
import { createHash } from "node:crypto";

export const urlHash = (u) => createHash("sha1").update(String(u), "utf8").digest("hex");
export const photoKey = (h) => `p/${h.slice(0, 2)}/${h}`;

// Sites that refused our downloads are not fetched from here either.
const REFUSED = ["farmaciabaviera.es", "farmaciahilario.es", "cdn.tax-free.no", "farmaviesques.com", "acidmantle.com.co", "agrocampo.com.co", "alimentosdoria.com", "cafelabastilla.com", "cavastowns.com", "cdn.ultrafarma.com.br", "chocolatecorona.com", "chocolatesjet.com", "colcafe.com", "colgatepalmolive.com", "d38xrv9kw7sg9s.cloudfront.net", "de2kqc9pq55cj.cloudfront.net", "ecofarma.co", "ecofarmacias.cl", "farmaciadelmercat.es", "farmaciaolmos.es", "farmaciaonlinemarimon.es", "farmaciasenante.com", "farmacosta.com.co", "farmalisto.com.co", "festival.com.co", "flamingo.com.co", "fontainesante.com", "krika.co", "laika.com.co", "marimontcuidaonline.com", "movil.farmaciasguadalajara.com", "ranchera.com.co", "redbull.com", "resources.sanborns.com.mx", "riovet.es", "saltinnoel.com.co", "saludmarket.com.co", "soriana.com", "tienda.farmaciacarol.com", "tosh.com.co", "vitau.mx", "wella.com", "zenu.com.co"];
const bare = (host) => String(host).toLowerCase().replace(/^www\./, "");
export const isRefused = (host, more = []) => { const h = bare(host); return [...REFUSED, ...more.map(bare)].some((r) => r && (h === r || h.endsWith("." + r))); };
const MAX = 3 * 1024 * 1024;

function imageType(b) {
  if (b[0] === 0xff && b[1] === 0xd8) return "image/jpeg";
  if (b[0] === 0x89 && b[1] === 0x50) return "image/png";
  if (b[0] === 0x47 && b[1] === 0x49) return "image/gif";
  if (b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42) return "image/webp";
  if (b[4] === 0x66 && b[5] === 0x74 && b[6] === 0x79 && b[7] === 0x70) return "image/avif";
  return null;
}
const picture = (body, type) => new Response(body, { headers: { "content-type": type, "cache-control": "public, max-age=31536000, immutable", "cross-origin-resource-policy": "same-origin" } });
const missing = () => new Response(null, { status: 404, headers: { "cache-control": "no-store" } });

export async function photo(env, url, { openSql, fetch, execCtx, limit }) {
  const m = url.pathname.match(/^\/photo\/(\d{8,14})\/([123])$/);
  const h = url.searchParams.get("v") || "";
  if (!m || !/^[0-9a-f]{40}$/.test(h) || !env.PHOTOS) return missing();
  // copy=1: the copier (ext/photo_copy.py) only wants the picture saved; the answer carries no bytes.
  const copy = url.searchParams.get("copy") === "1";
  const kept = (how) => new Response(null, { status: 204, headers: { "cache-control": "no-store", "x-copy": how } });
  if (copy && (await env.PHOTOS.head(photoKey(h)))) return kept("stored");
  const stored = copy ? null : await env.PHOTOS.get(photoKey(h));
  if (stored) {
    const bytes = new Uint8Array(await stored.arrayBuffer());
    return picture(bytes, imageType(bytes) || "image/jpeg");
  }
  // Not stored yet: only a link the database has for this product is ever fetched.
  limit?.();
  const sql = openSql(env);
  try {
    const [p] = await sql`select img1, img2, img3,
        array(select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status = 'blocked') as refused
      from cpdb.products where ean = ${m[1]}`;
    const link = p?.[`img${m[2]}`];
    if (!link || urlHash(link) !== h) return missing();
    const src = new URL(link);
    if (!/^https?:$/.test(src.protocol) || isRefused(src.hostname, p.refused || [])) return missing();
    const r = await fetch(link, { signal: AbortSignal.timeout(15000) });
    // a redirect must not lead to a site that refused us
    if (r.url && isRefused(new URL(r.url).hostname, p.refused || [])) return missing();
    if (!r.ok) return new Response(null, { status: 404, headers: { "cache-control": "no-store", "x-source-status": String(r.status) } });
    if (Number(r.headers.get("content-length") || 0) > MAX) return missing();
    const bytes = new Uint8Array(await r.arrayBuffer());
    const type = imageType(bytes);
    if (!type || bytes.length <= 1000 || bytes.length > MAX) return missing();
    const save = env.PHOTOS.put(photoKey(h), bytes, { httpMetadata: { contentType: type } });
    if (copy) { await save; return kept("saved"); }
    if (execCtx?.waitUntil) execCtx.waitUntil(save); else await save;
    return picture(bytes, type);
  } catch {
    return missing();
  } finally {
    if (execCtx?.waitUntil) execCtx.waitUntil(Promise.resolve(sql.end?.({ timeout: 2 })).catch(() => {}));
  }
}
