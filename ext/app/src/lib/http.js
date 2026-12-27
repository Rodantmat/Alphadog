// HTTP helpers: JSON responses, CORS, security headers, cookies, body parsing.
export const SECURITY_HEADERS = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "strict-origin-when-cross-origin",
  "x-frame-options": "DENY",
  "strict-transport-security": "max-age=63072000; includeSubDomains; preload",
  "permissions-policy": "camera=(self), microphone=(), geolocation=(self), payment=(), publickey-credentials-get=(self), publickey-credentials-create=(self)",
  "cross-origin-opener-policy": "same-origin",
  "cross-origin-resource-policy": "same-origin",
  "content-security-policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
};

export class HttpError extends Error {
  constructor(status, code, detail) { super(code); this.status = status; this.code = code; this.detail = detail; }
}
export const bad = (code, detail) => new HttpError(400, code, detail);
export const unauthorized = (code = "unauthorized") => new HttpError(401, code);
export const forbidden = (code = "forbidden") => new HttpError(403, code);
export const notFound = (code = "not_found") => new HttpError(404, code);
export const tooMany = (retryAfter) => Object.assign(new HttpError(429, "rate_limited"), { retryAfter });

export function json(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers },
  });
}

export function allowedOrigins(env, reqUrl) {
  const list = (env.ALLOWED_ORIGINS || env.APP_ORIGIN || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (!list.length && reqUrl) list.push(new URL(reqUrl).origin);
  return list;
}

/** CORS only for configured origins (the PWA is same-origin; this is for local dev / future native shells). */
export function corsHeaders(req, env) {
  const origin = req.headers.get("origin");
  if (!origin || !allowedOrigins(env, req.url).includes(origin)) return {};
  return {
    "access-control-allow-origin": origin,
    "access-control-allow-credentials": "true",
    "access-control-allow-methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
    "access-control-allow-headers": "content-type,x-requested-with",
    "access-control-max-age": "600",
    vary: "Origin",
  };
}

export function withHeaders(res, extra) {
  const h = new Headers(res.headers);
  for (const [k, v] of Object.entries({ ...SECURITY_HEADERS, ...extra })) if (v !== undefined && !h.has(k)) h.set(k, v);
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}

/** CSRF defence for cookie-authenticated unsafe methods: Origin (when sent) must be allowed, and a JSON/custom header is required. */
export function checkCsrf(req, env) {
  if (["GET", "HEAD", "OPTIONS"].includes(req.method)) return;
  const origin = req.headers.get("origin");
  if (origin && !allowedOrigins(env, req.url).includes(origin)) throw forbidden("bad_origin");
  if (origin) return;     // browsers always send Origin on unsafe methods: an allowed one is the CSRF proof (SameSite=Lax cookie is the second layer)
  const ct = req.headers.get("content-type") || "";
  if (!ct.includes("application/json") && !req.headers.get("x-requested-with")) throw forbidden("csrf_header_required");
}

export async function readJson(req, maxBytes = 32768) {
  const text = await req.text();
  if (text.length > maxBytes) throw new HttpError(413, "too_large");
  if (!text) return {};
  try {
    const v = JSON.parse(text);
    if (v === null || typeof v !== "object" || Array.isArray(v)) throw 0;
    return v;
  } catch { throw bad("invalid_json"); }
}

export function parseCookies(req) {
  const out = {};
  for (const part of (req.headers.get("cookie") || "").split(";")) {
    const i = part.indexOf("=");
    if (i > 0) out[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
  }
  return out;
}

export function setCookie(name, value, { maxAge, httpOnly = true, sameSite = "Lax", path = "/" } = {}) {
  let c = `${name}=${encodeURIComponent(value)}; Path=${path}; Secure; SameSite=${sameSite}`;
  if (httpOnly) c += "; HttpOnly";
  if (maxAge !== undefined) c += `; Max-Age=${maxAge}`;
  return c;
}
export const clearCookie = (name) => setCookie(name, "", { maxAge: 0 });

export function clientIp(req) { return req.headers.get("cf-connecting-ip") || "0.0.0.0"; }
