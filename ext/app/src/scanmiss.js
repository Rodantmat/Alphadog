import { json, bad } from "./lib/http.js";
import { gtinValid } from "./product.js";
import { rateLimit } from "./lib/ratelimit.js";
import { clientIp } from "./lib/http.js";
import { sha256Hex } from "./lib/crypto.js";

/** Unknown-barcode queue. Stores only the barcode (+ optional short note); no user id, no photo bytes (OCR photos go through a separate upload path). */
export async function scanMissHandler(ctx, body, req) {
  const ean = String(body.ean || "").replace(/\D/g, "");
  if (!gtinValid(ean)) throw bad("invalid_ean");
  const note = body.note ? String(body.note).slice(0, 200) : null;
  const ipKey = await sha256Hex(clientIp(req));
  await rateLimit(ctx.sql, `scanmiss:${ipKey.slice(0, 16)}`, 30, 3600);
  const [known] = await ctx.sql`select 1 as x from cpdb.products where ean = ${ean} limit 1`;
  if (known) return json({ queued: false, reason: "already_known", ean });
  const [row] = await ctx.sql`insert into cpdb.scan_misses (ean, note) values (${ean}, ${note})
    on conflict (ean) do update set n = cpdb.scan_misses.n + 1, last_seen = now(), note = coalesce(cpdb.scan_misses.note, excluded.note) returning n`;
  return json({ queued: true, ean, times_seen: Number(row?.n) || 1, message: "Gracias. Lo revisaremos y te avisamos cuando esté." }, 202);
}
