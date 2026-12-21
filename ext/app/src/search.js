import { json, bad } from "./lib/http.js";
import { imgChain, gtinValid, eanCandidates } from "./product.js";

const escLike = (s) => s.replace(/[\\%_]/g, "\\$&");

export async function searchHandler(ctx, url) {
  const q = (url.searchParams.get("q") || "").trim().replace(/\s+/g, " ").slice(0, 80);
  const limit = Math.min(Math.max(parseInt(url.searchParams.get("limit") || "25", 10) || 25, 1), 50);
  if (q.length < 2) return json({ q, results: [] });
  let rows;
  if (/^\d{6,14}$/.test(q)) {
    if (!gtinValid(q) && q.length >= 8) throw bad("invalid_ean");
    rows = await ctx.sql`select ean, name, brand, quantity, category, img1, img2, img3, img_r2 from cpdb.products where ean in (select jsonb_array_elements_text(${JSON.stringify(eanCandidates(q))}::jsonb)) limit 5`;
  } else {
    const like = "%" + escLike(q) + "%";
    rows = await ctx.sql`select ean, name, brand, quantity, category, img1, img2, img3, img_r2 from cpdb.products
      where name ilike ${like} or brand ilike ${like} order by n_sources desc nulls last limit ${limit}`;
  }
  return json({ q, results: rows.map((r) => ({ ean: r.ean, name: r.name, brand: r.brand, quantity: r.quantity, category: r.category, image: imgChain(r) })) },
    200, { "cache-control": "public, max-age=60" });
}
