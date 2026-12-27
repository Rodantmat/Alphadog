import { photo } from "./photo.js";
import { json, HttpError, corsHeaders, withHeaders, checkCsrf, readJson, notFound, clientIp, forbidden } from "./lib/http.js";
import { memoryLimit, rateLimit } from "./lib/ratelimit.js";
import { sha256Hex } from "./lib/crypto.js";
import { resolveSession, requireUser, destroySession, logoutCookie, listSessions, revokeSession } from "./auth/session.js";
import { startEmail, verifyEmail } from "./auth/email.js";
import { googleNonce, googleCredential, googleStart, googleCallback } from "./auth/google.js";
import * as wa from "./auth/webauthn.js";
import { productHandler, fitHandler } from "./product.js";
import { searchHandler } from "./search.js";
import { alternativesHandler } from "./alternatives.js";
import { similarHandler } from "./similar.js";
import { scanMissHandler } from "./scanmiss.js";
import { contributeHandler } from "./contribute.js";
import { reportHandler } from "./report.js";
import * as prof from "./profile.js";
import { appConfigHandler } from "./appconfig.js";
import { storePointsHandler } from "./stores.js";

const EAN = "(\\d{6,14})", UUID = "([0-9a-f-]{36})";
const rx = (p) => new RegExp(`^${p}$`);

/** deps: { openSql(env), fetch, mailer } are injectable so every module is testable without Postgres or the network. */
export function createHandler(deps) {
  return async function handle(req, env, execCtx) {
    const url = new URL(req.url);
    const cors = corsHeaders(req, env);
    if (req.method === "OPTIONS") return withHeaders(new Response(null, { status: cors["access-control-allow-origin"] ? 204 : 403, headers: cors }), {});
    let sql = null;
    try {
      const path = url.pathname, m = req.method;
      if (m === "GET" && path === "/api/app-config") return withHeaders(appConfigHandler(), cors);
      if (path === "/api/health") return withHeaders(json({ ok: true, t: Date.now() }), cors);
      if (path.startsWith("/thumb/")) return withHeaders(await thumb(env, path), {});
      if (m === "GET" && path.startsWith("/photo/")) {
        const who = (await sha256Hex(clientIp(req))).slice(0, 16);
        return withHeaders(await photo(env, url, { openSql: deps.openSql, fetch: deps.fetch, execCtx, limit: () => memoryLimit(`p:${who}`, 120, 60_000) }), {});
      }
      if (!path.startsWith("/api/")) return withHeaders(json({ error: "not_found" }, 404), cors);

      const ip = await sha256Hex(clientIp(req));
      memoryLimit(`g:${ip.slice(0, 16)}`, m === "GET" ? 240 : 60, 60_000);
      sql = deps.openSql(env);
      const ctx = { sql, env, req, user: null, loadProfile: null, fetch: deps.fetch, mailer: deps.mailer };
      ctx.user = await resolveSession(sql, req);
      ctx.loadProfile = () => prof.loadProfile(sql, ctx.user.userId);
      checkCsrf(req, env);
      const body = async () => readJson(req);
      let r;
      let a;

      // ---------------- public read API
      if (m === "GET" && (a = path.match(rx(`/api/(?:product|p)/${EAN}`)))) r = await productHandler(ctx, a[1]);
      else if (m === "POST" && (a = path.match(rx(`/api/product/${EAN}/fit`)))) { await rateLimit(sql, `fit:${ip.slice(0, 16)}`, 120, 60); r = await fitHandler(ctx, a[1], await body()); }
      else if (m === "GET" && path === "/api/store-points") r = await storePointsHandler(ctx);
      else if (m === "GET" && (a = path.match(rx(`/api/similar/${EAN}`)))) { memoryLimit(`sim:${ip.slice(0, 16)}`, 60, 60_000); r = await similarHandler(ctx, a[1]); }
      else if (m === "GET" && path === "/api/search") { memoryLimit(`s:${ip.slice(0, 16)}`, 60, 60_000); r = await searchHandler(ctx, url); }
      else if (m === "GET" && (a = path.match(rx(`/api/(?:alternatives|alt)/${EAN}`)))) r = await alternativesHandler(ctx, a[1], url);
      else if (m === "POST" && path === "/api/scan-miss") r = await scanMissHandler(ctx, await body(), req);
      else if (m === "POST" && path === "/api/contribute") r = await contributeHandler(ctx, await readJson(req, 400000), req);
      else if (m === "POST" && path === "/api/report") r = await reportHandler(ctx, await body(), req);
      else if (m === "GET" && path === "/api/profile-options") {
        r = json({ options: await sql`select layer, key, label_es, to_jsonb(applies_to) as applies_to from cpdb.profile_options order by layer, key` }, 200, { "cache-control": "public, max-age=3600" });
      }
      // ---------------- auth
      else if (m === "POST" && path === "/api/auth/email/start") r = await startEmail(ctx, await body(), req, deps.mailer);
      else if (m === "POST" && path === "/api/auth/email/verify") r = await verifyEmail(ctx, await body(), req);
      else if (m === "GET" && path === "/api/auth/google/nonce") r = await googleNonce(ctx);
      else if (m === "POST" && path === "/api/auth/google") r = await googleCredential(ctx, await body(), req, deps.fetch);
      else if (m === "GET" && path === "/api/auth/google/start") r = await googleStart(ctx, url);
      else if (m === "GET" && path === "/api/auth/google/callback") r = await googleCallback(ctx, url, req, deps.fetch);
      else if (m === "POST" && path === "/api/auth/passkey/login/options") { await rateLimit(sql, `pklo:${ip.slice(0, 16)}`, 60, 3600); r = await wa.loginOptions(ctx); }
      else if (m === "POST" && path === "/api/auth/passkey/login/verify") { await rateLimit(sql, `pklv:${ip.slice(0, 16)}`, 30, 3600); r = await wa.loginVerify(ctx, await body(), req); }
      else if (m === "POST" && path === "/api/auth/passkey/register/options") r = await wa.registerOptions(ctx, requireUser(ctx));
      else if (m === "POST" && path === "/api/auth/passkey/register/verify") r = await wa.registerVerify(ctx, requireUser(ctx), await body());
      else if (m === "GET" && path === "/api/auth/passkeys") r = await wa.listPasskeys(ctx, requireUser(ctx));
      else if (m === "DELETE" && (a = path.match(rx(`/api/auth/passkeys/${UUID}`)))) r = await wa.deletePasskey(ctx, requireUser(ctx), a[1]);
      else if (m === "POST" && path === "/api/auth/logout") {
        if (ctx.user) await destroySession(sql, ctx.user.sessionId);
        r = json({ ok: true }, 200, { "set-cookie": logoutCookie() });
      }
      else if (m === "GET" && path === "/api/auth/sessions") { const u = requireUser(ctx); r = json({ sessions: await listSessions(sql, u.userId, u.sessionId) }); }
      else if (m === "DELETE" && (a = path.match(rx(`/api/auth/sessions/${UUID}`)))) { const u = requireUser(ctx); r = json({ ok: await revokeSession(sql, u.userId, a[1]) }); }
      // ---------------- account / profile
      else if (m === "GET" && path === "/api/me") {
        const u = requireUser(ctx);
        const pr = await prof.loadProfile(sql, u.userId);
        r = json({ user: { id: u.userId, email: u.email }, health_consent: pr.healthConsent, has_profile: pr.updated_at !== null });
      }
      else if (m === "GET" && path === "/api/me/profile") r = await prof.getProfile(ctx, requireUser(ctx));
      else if (m === "PUT" && path === "/api/me/profile") r = await prof.putProfile(ctx, requireUser(ctx), await body(), req);
      else if (m === "GET" && path === "/api/me/consents") r = await prof.listConsents(ctx, requireUser(ctx));
      else if (m === "POST" && path === "/api/me/consents") r = await prof.setConsent(ctx, requireUser(ctx), await body(), req);
      else if (m === "GET" && path === "/api/me/family") r = await prof.listFamily(ctx, requireUser(ctx));
      else if (m === "POST" && path === "/api/me/family") r = await prof.createFamily(ctx, requireUser(ctx), await body());
      else if (m === "PUT" && (a = path.match(rx(`/api/me/family/${UUID}`)))) r = await prof.updateFamily(ctx, requireUser(ctx), a[1], await body());
      else if (m === "DELETE" && (a = path.match(rx(`/api/me/family/${UUID}`)))) r = await prof.deleteFamily(ctx, requireUser(ctx), a[1]);
      else if (m === "GET" && path === "/api/me/export") r = await prof.exportData(ctx, requireUser(ctx));
      else if (m === "POST" && path === "/api/me/delete-request") r = await prof.deleteRequest(ctx, requireUser(ctx));
      else if (m === "POST" && path === "/api/me/delete") r = await prof.deleteConfirm(ctx, requireUser(ctx), await body());
      else throw notFound();

      return withHeaders(r, cors);
    } catch (e) {
      if (!(e instanceof HttpError)) console.error("server_error", e?.name, e?.code);
      const status = e instanceof HttpError ? e.status : 500;
      const extra = { ...cors, ...(e?.retryAfter ? { "retry-after": String(e.retryAfter) } : {}) };
      return withHeaders(json({ error: e instanceof HttpError ? e.code : "server", ...(e?.detail ? { detail: e.detail } : {}), ...(!(e instanceof HttpError) && env.DEBUG_ERRORS === "1" ? { debug: String(e?.stack || e).slice(0, 600) } : {}) }, status), extra);
    } finally {
      if (sql && execCtx?.waitUntil) execCtx.waitUntil(Promise.resolve(sql.end?.({ timeout: 2 })).catch(() => {}));
    }
  };
}

async function thumb(env, path) {
  const key = path.slice(7);
  if (!key || key.includes("..") || key.length > 200) return json({ error: "not_found" }, 404);
  const o = await env.THUMBS.get(key);
  if (!o) return json({ error: "not_found" }, 404);
  return new Response(o.body, { headers: { "content-type": o.httpMetadata?.contentType || "image/webp", "cache-control": "public, max-age=31536000, immutable", "cross-origin-resource-policy": "same-origin" } });
}
void forbidden;
