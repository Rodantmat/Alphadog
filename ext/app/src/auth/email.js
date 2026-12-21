// Email one-time code (6 digits): the primary path. Anti-enumeration: start always answers the same way.
import { json, bad, readJson, HttpError, clientIp } from "../lib/http.js";
import { randomCode, hmacHex, timingSafeEqual, randomToken, sha256Hex } from "../lib/crypto.js";
import { rateLimit } from "../lib/ratelimit.js";
import { createMailer, codeEmail } from "./mailer.js";
import { createSession } from "./session.js";

export const CODE_TTL_MIN = 10, MAX_ATTEMPTS = 5;
const EMAIL_RX = /^[^\s@]{1,64}@[^\s@]{1,255}\.[^\s@]{2,}$/;
export const normEmail = (e) => String(e || "").trim().toLowerCase();

const codeHash = (env, email, code) => hmacHex(env.SESSION_SECRET, `${email}|${code}`);

export async function startEmail(ctx, body, req, mailer = createMailer(ctx.env)) {
  const email = normEmail(body.email);
  if (!EMAIL_RX.test(email)) throw bad("invalid_email");
  const ip = (await sha256Hex(clientIp(req))).slice(0, 16);
  await rateLimit(ctx.sql, `email:ip:${ip}`, 20, 3600, { failClosed: true });
  await rateLimit(ctx.sql, `email:addr:${await sha256Hex(email)}`, 5, 3600, { failClosed: true });
  const [existing] = await ctx.sql`select id from cpdb.users where email = ${email}`;
  const over18 = body.over18 === true;
  if (!existing && !over18) return json({ ok: false, error: "age_required", message: "¿Eres mayor de 18? Confírmalo para crear tu cuenta." }, 400);
  const code = randomCode(6);
  await ctx.sql`update cpdb.email_codes set consumed_at = now() where email = ${email} and consumed_at is null`;
  await ctx.sql`insert into cpdb.email_codes (email, code_hash, over18, expires_at) values (${email}, ${await codeHash(ctx.env, email, code)}, ${over18 || Boolean(existing)}, now() + ${CODE_TTL_MIN} * interval '1 minute')`;
  const host = new URL(ctx.env.APP_ORIGIN || req.url).host;
  try { await mailer.send({ to: email, ...codeEmail(code, host) }); }
  catch { throw new HttpError(502, "mail_failed", "No pudimos enviar el correo. Inténtalo otra vez."); }
  return json({ ok: true, expires_in: CODE_TTL_MIN * 60 });
}

export async function verifyEmail(ctx, body, req) {
  const email = normEmail(body.email);
  const code = String(body.code || "").replace(/\s/g, "");
  if (!EMAIL_RX.test(email) || !/^\d{6}$/.test(code)) throw bad("invalid_code");
  const ip = (await sha256Hex(clientIp(req))).slice(0, 16);
  await rateLimit(ctx.sql, `emailv:ip:${ip}`, 30, 3600, { failClosed: true });
  const [row] = await ctx.sql`select id, code_hash, attempts, over18 from cpdb.email_codes
    where email = ${email} and consumed_at is null and expires_at > now() order by created_at desc limit 1`;
  if (!row || row.attempts >= MAX_ATTEMPTS) throw new HttpError(400, "invalid_code", "Código incorrecto o vencido.");
  const ok = timingSafeEqual(await codeHash(ctx.env, email, code), row.code_hash);
  if (!ok) {
    await ctx.sql`update cpdb.email_codes set attempts = attempts + 1 where id = ${row.id}`;
    throw new HttpError(400, "invalid_code", "Código incorrecto o vencido.");
  }
  await ctx.sql`update cpdb.email_codes set consumed_at = now() where id = ${row.id}`;
  let [user] = await ctx.sql`select id from cpdb.users where email = ${email}`;
  let created = false;
  if (!user) {
    if (!row.over18) throw new HttpError(400, "age_required");
    [user] = await ctx.sql`insert into cpdb.users (email, email_verified_at, adult_confirmed_at, webauthn_handle) values (${email}, now(), now(), ${randomToken(32)}) returning id`;
    created = true;
  } else await ctx.sql`update cpdb.users set email_verified_at = coalesce(email_verified_at, now()) where id = ${user.id}`;
  const s = await createSession(ctx.sql, user.id, req, "email");
  return json({ ok: true, new_user: created, offer_passkey: true }, 200, { "set-cookie": s.cookie });
}
