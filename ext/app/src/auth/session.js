import { randomToken, sha256Hex } from "../lib/crypto.js";
import { parseCookies, setCookie, clearCookie, unauthorized } from "../lib/http.js";

export const COOKIE = "__Host-sid";
export const SESSION_DAYS = 30;
const ROLL_AFTER_MS = 3600_000;

export async function createSession(sql, userId, req, method) {
  const token = randomToken(32);
  const hash = await sha256Hex(token);
  const ua = (req.headers.get("user-agent") || "").slice(0, 200);
  const [row] = await sql`insert into cpdb.sessions (user_id, token_hash, expires_at, user_agent, method)
    values (${userId}, ${hash}, now() + ${SESSION_DAYS} * interval '1 day', ${ua}, ${method}) returning id`;
  await sql`update cpdb.users set last_login_at = now() where id = ${userId}`;
  return { id: row.id, cookie: setCookie(COOKIE, token, { maxAge: SESSION_DAYS * 86400 }) };
}

/** Resolves the cookie to a user (30-day rolling expiry). Returns null for guests. */
export async function resolveSession(sql, req) {
  const token = parseCookies(req)[COOKIE];
  if (!token || token.length < 20) return null;
  const hash = await sha256Hex(token);
  const [s] = await sql`select s.id, s.user_id, s.last_seen_at, u.email from cpdb.sessions s join cpdb.users u on u.id = s.user_id
    where s.token_hash = ${hash} and s.expires_at > now()`;
  if (!s) return null;
  if (Date.now() - new Date(s.last_seen_at).getTime() > ROLL_AFTER_MS) {
    await sql`update cpdb.sessions set last_seen_at = now(), expires_at = now() + ${SESSION_DAYS} * interval '1 day' where id = ${s.id}`;
  }
  return { sessionId: s.id, userId: s.user_id, email: s.email };
}

export function requireUser(ctx) { if (!ctx.user) throw unauthorized(); return ctx.user; }

export async function destroySession(sql, sessionId) { await sql`delete from cpdb.sessions where id = ${sessionId}`; }
export const logoutCookie = () => clearCookie(COOKIE);

export async function listSessions(sql, userId, currentId) {
  const rows = await sql`select id, created_at, last_seen_at, expires_at, user_agent, method from cpdb.sessions where user_id = ${userId} and expires_at > now() order by last_seen_at desc limit 50`;
  return rows.map((r) => ({ id: r.id, created_at: r.created_at, last_seen_at: r.last_seen_at, user_agent: r.user_agent, method: r.method, current: r.id === currentId }));
}
export async function revokeSession(sql, userId, sessionId) {
  const r = await sql`delete from cpdb.sessions where id = ${sessionId} and user_id = ${userId} returning id`;
  return r.length > 0;
}
