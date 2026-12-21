// Small WebCrypto helpers (Workers + Node 20+).
const enc = new TextEncoder();
export const utf8 = (s) => enc.encode(s);

export function b64u(bytes) {
  const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let s = ""; for (const b of u8) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
export function fromB64u(str) {
  const s = String(str).replace(/-/g, "+").replace(/_/g, "/");
  const bin = atob(s + "=".repeat((4 - (s.length % 4)) % 4));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}
export const randomBytes = (n) => crypto.getRandomValues(new Uint8Array(n));
export const randomToken = (n = 32) => b64u(randomBytes(n));
export const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
export async function sha256(data) { return new Uint8Array(await crypto.subtle.digest("SHA-256", typeof data === "string" ? utf8(data) : data)); }
export const sha256Hex = async (data) => hex(await sha256(data));

export async function hmacHex(secret, message) {
  if (!secret) throw new Error("missing secret binding");
  const key = await crypto.subtle.importKey("raw", utf8(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, utf8(message)));
}

export function timingSafeEqual(a, b) {
  const x = typeof a === "string" ? utf8(a) : a, y = typeof b === "string" ? utf8(b) : b;
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}

/** Uniform 6-digit code without modulo bias. */
export function randomCode(digits = 6) {
  const max = 10 ** digits, limit = Math.floor(0x100000000 / max) * max;
  for (;;) {
    const n = new Uint32Array(1); crypto.getRandomValues(n);
    if (n[0] < limit) return String(n[0] % max).padStart(digits, "0");
  }
}

/** HMAC-signed short-lived token: base64url(payload).sig  (used for the 2-tap account-deletion confirm). */
export async function signToken(secret, payload, ttlSec) {
  const body = b64u(utf8(JSON.stringify({ ...payload, exp: Math.floor(Date.now() / 1000) + ttlSec })));
  return `${body}.${await hmacHex(secret, body)}`;
}
export async function verifyToken(secret, token) {
  const [body, sig] = String(token || "").split(".");
  if (!body || !sig || !timingSafeEqual(sig, await hmacHex(secret, body))) return null;
  try {
    const p = JSON.parse(new TextDecoder().decode(fromB64u(body)));
    return p.exp > Math.floor(Date.now() / 1000) ? p : null;
  } catch { return null; }
}
