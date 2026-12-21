import { tooMany } from "./http.js";

/**
 * Fixed-window counter in Postgres (cpdb.rate_limits). One upsert per check, no extra Cloudflare product.
 * check() throws a 429 HttpError when the limit is exceeded. On DB failure it fails OPEN for reads but callers of
 * sensitive endpoints pass failClosed=true.
 */
export async function rateLimit(sql, key, limit, windowSec, { failClosed = false } = {}) {
  try {
    const bucket = Math.floor(Date.now() / 1000 / windowSec);
    const k = `${key}:${bucket}`;
    const [row] = await sql`insert into cpdb.rate_limits (k, n, expires_at) values (${k}, 1, now() + ${windowSec + 60} * interval '1 second')
      on conflict (k) do update set n = cpdb.rate_limits.n + 1 returning n`;
    if (Number(row.n) > limit) throw tooMany(windowSec - (Math.floor(Date.now() / 1000) % windowSec));
  } catch (e) {
    if (e?.status === 429) throw e;
    if (failClosed) throw tooMany(60);
  }
}

/** Best-effort per-isolate limiter for cheap read endpoints (no DB write per request). Real flood control: Cloudflare WAF rate-limit rule (see README). */
const mem = new Map();
export function memoryLimit(key, limit, windowMs, now = Date.now()) {
  const e = mem.get(key);
  if (!e || now - e.t > windowMs) { mem.set(key, { t: now, n: 1 }); if (mem.size > 5000) for (const [k, v] of mem) if (now - v.t > windowMs) mem.delete(k); return; }
  if (++e.n > limit) throw tooMany(Math.ceil((windowMs - (now - e.t)) / 1000));
}
export const _clearMemoryLimits = () => mem.clear();
