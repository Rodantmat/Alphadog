import { json, bad } from "./lib/http.js";
import { clientIp } from "./lib/http.js";
import { sha256Hex } from "./lib/crypto.js";
import { rateLimit } from "./lib/ratelimit.js";
import { gtinValid, loadProduct, fetchProductBundle, buildProductResponse } from "./product.js";
import { parseLabel, ingredientsLookReal } from "./labelparse.js";
import { jsonParam } from "./lib/db.js";

const MAX_PHOTOS = 6, MAX_LINES = 500, MAX_TEXT = 12000;

function cleanPhotos(raw) {
  if (!Array.isArray(raw) || !raw.length) throw bad("no_photos");
  return raw.slice(0, MAX_PHOTOS).map((p) => {
    const lines = Array.isArray(p?.lines) ? p.lines.slice(0, MAX_LINES).map((l) => ({
      t: String(l?.t ?? "").slice(0, 300), x: +l?.x, y: +l?.y, w: +l?.w || 0.1, h: +l?.h || 0.02,
    })).filter((l) => l.t && Number.isFinite(l.x) && Number.isFinite(l.y)) : [];
    const text = p?.text ? String(p.text).slice(0, MAX_TEXT) : "";
    if (!lines.length && !text) throw bad("empty_photo");
    return { lines, text };
  });
}

/** What the shopper photographed -> product in the DB + the full result, immediately.
 *  Never overwrites a table we already hold from a label read; a new table must pass the same strict checks as the crawler OCR. */
export async function contributeHandler(ctx, body, req) {
  const ean = String(body.ean || "").replace(/\D/g, "");
  if (!gtinValid(ean)) throw bad("invalid_ean");
  const photos = cleanPhotos(body.photos);
  const name = body.name ? String(body.name).replace(/\s+/g, " ").trim().slice(0, 120) : "";
  const brand = body.brand ? String(body.brand).replace(/\s+/g, " ").trim().slice(0, 60) : "";
  const ipKey = (await sha256Hex(clientIp(req))).slice(0, 16);
  await rateLimit(ctx.sql, `contrib:${ipKey}`, 25, 3600);

  const parsed = parseLabel(photos, { productName: name });
  const nut = parsed.nutrition, ing = parsed.ingredients;
  const readId = (await sha256Hex(JSON.stringify(photos))).slice(0, 16);
  // keep the raw reads so the crawler pipeline can re-verify later (own OCR text + boxes; no image bytes)
  await ctx.sql`insert into cpdb.label_reads (ean, image_url, model, result) values (${ean}, ${"app://contrib/" + readId}, ${"app-vision-" + parsed.version},
      ${jsonParam({ source: "app", parsed, photos: photos.map((p) => ({ lines: p.lines.slice(0, 200), text: p.text.slice(0, 4000) })) })}::jsonb)
    on conflict (ean, image_url) do nothing`;

  let p = await loadProduct(ctx.sql, ean);
  const hadNutrition = !!p?.nutrition?.per_100 && Object.keys(p.nutrition.per_100).length >= 3;
  const got = { nutrition: !!nut, ingredients: !!ing };
  if (!nut && !ing) {
    return json({ ok: false, reason: "unreadable", issues: parsed.issues, retake: retakeHint(parsed.issues), found: !!p, ean }, 200);
  }
  const [lst] = p ? [null] : await ctx.sql`select name, brand, categories, images from cpdb.listings where ean = ${ean} and coalesce(name,'') <> '' order by crawled_at desc limit 1`;
  const nutJson = nut ? { source: "app-vision-v1", per_100: nut.per_100, per_serving: nut.per_serving, serving_size: nut.serving_size, serving_g: nut.serving_g, basis: nut.basis,
    derived_from_serving: nut.derived_from_serving, label_issues: parsed.issues.filter((x) => !x.startsWith("rejected")) } : null;
  const allergens = parsed.extras.allergens_contains?.length ? parsed.extras.allergens_contains : null;
  const seals = parsed.extras.seals?.length ? parsed.extras.seals : null;
  const ingText = ing && ingredientsLookReal(ing) ? ing : null;
  if (!p) {
    const nm = name || lst?.name || `Producto ${ean}`;
    await ctx.sql`insert into cpdb.products (ean, name, brand, quantity, category, ingredients, nutrition, allergens, seals, n_sources, updated_at)
      values (${ean}, ${nm}, ${brand || lst?.brand || null}, ${parsed.extras.net_quantity || null}, ${firstCat(lst?.categories)}, ${ingText}, ${nutJson ? jsonParam(nutJson) : null}::jsonb,
              ${allergens}, ${seals}, 1, now()) on conflict (ean) do nothing`;
  } else {
    // fill gaps only
    await ctx.sql`update cpdb.products set ingredients = coalesce(ingredients, ${ingText}),
        nutrition = case when nutrition is null or nutrition->>'quality' = 'suspect' then coalesce(${nutJson ? jsonParam(nutJson) : null}::jsonb, nutrition) else nutrition end,
        name = coalesce(nullif(name,''), ${name || null}), brand = coalesce(brand, ${brand || null}), updated_at = now() where ean = ${p.ean}`;
  }
  p = await loadProduct(ctx.sql, ean);
  if (!p) throw bad("store_failed");
  const bundle = await fetchProductBundle(ctx.sql, p);
  if (!bundle.flags) bundle.flags = { domain: parsed.domain_hint || "food", has_ingredients: !!p.ingredients, claims: parsed.extras.claims || [], version: "pending", flags: {} };
  let profile = null, consent = false;
  if (ctx.user) { const pr = await ctx.loadProfile(); profile = pr.profile; consent = pr.healthConsent; }
  const result = buildProductResponse(p, bundle, { profile, healthConsent: consent });
  return json({ ok: true, got, kept_existing_table: hadNutrition && !!nut, issues: parsed.issues, retake: retakeHint(parsed.issues), parsed_version: parsed.version, result }, 200);
}

function firstCat(c) {
  if (!c) return null;
  const s = Array.isArray(c) ? c[0] : String(c);
  return s ? String(s).slice(0, 200) : null;
}
export function retakeHint(issues) {
  const h = [];
  const has = (x) => issues.some((i) => i.includes(x));
  if (has("no_nutrition_table") || has("no_per_100")) h.push("nutrition");
  if (has("rejected:")) h.push("nutrition_sharper");
  if (has("no_ingredients")) h.push("ingredients");
  return h;
}
