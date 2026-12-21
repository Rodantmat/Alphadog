import postgres from "postgres";

/** One short-lived postgres.js client per request (Hyperdrive pools upstream). Closed via ctx.waitUntil in the worker. */
export function openSql(env) {
  return postgres(env.HYPERDRIVE.connectionString, { max: 1, fetch_types: false, prepare: false });
}

/** postgres.js without fetch_types returns text[] as "{a,b}" text. Prefer to_jsonb(col) in SQL; this is the fallback. */
export function parsePgArray(v) {
  if (Array.isArray(v)) return v;
  if (v === null || v === undefined) return [];
  const s = String(v).trim();
  if (s === "{}" || s === "") return [];
  const out = []; let cur = "", q = false, esc = false;
  for (const ch of s.slice(1, -1)) {
    if (esc) { cur += ch; esc = false; }
    else if (ch === "\\") esc = true;
    else if (ch === '"') q = !q;
    else if (ch === "," && !q) { out.push(cur); cur = ""; }
    else cur += ch;
  }
  out.push(cur);
  return out.map((x) => (x === "NULL" ? null : x));
}

/** Arrays are passed to SQL as JSON text and unpacked with jsonb_array_elements_text (works with fetch_types:false). */
export const jsonParam = (v) => JSON.stringify(v ?? null);
