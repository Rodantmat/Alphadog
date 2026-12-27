import { json } from "./lib/http.js";

/** Store branch points (OpenStreetMap) for the chains we know. The app matches them against its own position on the phone,
 *  so no user location ever reaches the server. */
export async function storePointsHandler(ctx) {
  const rows = await ctx.sql`select chain, lat, lon from cpdb.store_points order by chain, lat`;
  return json({ attribution: "© colaboradores de OpenStreetMap (ODbL)", points: rows.map((r) => [r.chain, Number(r.lat), Number(r.lon)]) },
    200, { "cache-control": "public, max-age=86400" });
}
