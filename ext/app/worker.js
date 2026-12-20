import postgres from "postgres";

const J = (o, s = 200, h = {}) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...h } });

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const sql = postgres(env.HYPERDRIVE.connectionString, { max: 1, fetch_types: false, prepare: false });
    try {
      if (url.pathname === "/api/health") return J({ ok: true, t: Date.now() });

      const m = url.pathname.match(/^\/api\/product\/(\d{6,14})$/);
      if (m) {
        const ean = m[1].padStart(13, "0").replace(/^0{1,}(\d{8})$/, "$1");
        const [p] = await sql`select ean,name,brand,quantity,category,ingredients,nutrition,seals,allergens,img1,img2,img3,img_r2,updated_at from cpdb.products where ean in (${m[1]}, ${ean}) limit 1`;
        if (!p) return J({ found: false, ean: m[1] }, 404);
        const [f] = await sql`select flags,claims,version,has_ingredients from cpdb.product_flags where ean=${p.ean}`;
        const [s] = await sql`select sellos,kcal,is_liquid from cpdb.seals_final where ean=${p.ean}`;
        const prices = await sql`select source,price_cop,link,crawled_at from cpdb.listings where ean=${p.ean} and price_cop is not null order by price_cop asc limit 20`;
        return J({ found: true, product: p, flags: f || null, seals: s || null, prices });
      }

      if (url.pathname === "/api/search") {
        const q = (url.searchParams.get("q") || "").trim().slice(0, 80);
        if (q.length < 2) return J({ results: [] });
        const r = await sql`select ean,name,brand,quantity,category,img1,img_r2 from cpdb.products where name ilike ${"%" + q + "%"} or brand ilike ${"%" + q + "%"} order by n_sources desc nulls last limit 25`;
        return J({ results: r });
      }

      if (url.pathname === "/api/profile-options") {
        return J({ options: await sql`select layer,key,label_es,applies_to from cpdb.profile_options order by layer,key` });
      }

      if (url.pathname.startsWith("/thumb/")) {
        const o = await env.THUMBS.get(url.pathname.slice(7));
        if (!o) return new Response("not found", { status: 404 });
        return new Response(o.body, { headers: { "content-type": o.httpMetadata?.contentType || "image/webp", "cache-control": "public, max-age=31536000, immutable" } });
      }
      return J({ error: "not_found" }, 404);
    } catch (e) {
      return J({ error: "server", detail: String(e).slice(0, 200) }, 500);
    } finally {
      ctx.waitUntil(sql.end({ timeout: 2 }));
    }
  },
};
