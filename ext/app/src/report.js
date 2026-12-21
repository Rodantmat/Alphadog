import { json, bad, clientIp } from "./lib/http.js";
import { gtinValid } from "./product.js";
import { rateLimit } from "./lib/ratelimit.js";
import { sha256Hex } from "./lib/crypto.js";

/** "Esto está mal": reporte de datos de un producto. Guarda EAN + texto corto + usuario (si hay sesión); sin IP en claro, sin perfil, sin datos de salud. */
export async function reportHandler(ctx, body, req) {
  const ean = String(body.ean || "").replace(/\D/g, "");
  if (!gtinValid(ean)) throw bad("invalid_ean");
  const text = String(body.text || "").trim().slice(0, 500);
  if (text.length < 3) throw bad("text_required");
  const ipKey = (await sha256Hex(clientIp(req))).slice(0, 16);
  await rateLimit(ctx.sql, `report:${ipKey}`, 20, 3600);
  const [row] = await ctx.sql`insert into cpdb.product_reports (ean, user_id, text) values (${ean}, ${ctx.user ? ctx.user.userId : null}, ${text}) returning id`;
  return json({ ok: true, id: row?.id ?? null, message: "Gracias. Lo revisaremos." }, 201);
}
