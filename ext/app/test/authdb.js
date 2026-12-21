// In-memory fake of the auth/profile tables, wired into mockSql via regex rules. Value order follows the template literals in src/.
import { mockSql } from "./helpers.js";
let seq = 0;
const uid = () => `00000000-0000-4000-8000-${String(++seq).padStart(12, "0")}`;

export function authDb() {
  const db = { users: [], codes: [], sessions: [], challenges: [], passkeys: [], identities: [], consents: [], profiles: new Map(), family: [], deletion: [], misses: [] };
  const sql = mockSql([
    [/insert into cpdb\.rate_limits/, [{ n: 1 }]],
    // users
    [/select id from cpdb\.users where email = \?$/, ([e]) => db.users.filter((u) => u.email === e).map((u) => ({ id: u.id }))],
    [/select id, email, webauthn_handle from cpdb\.users where id/, ([id]) => db.users.filter((u) => u.id === id)],
    [/insert into cpdb\.users .* returning id/, ([email, handle]) => { const u = { id: uid(), email, webauthn_handle: handle }; db.users.push(u); return [{ id: u.id }]; }],
    [/update cpdb\.users set (email_verified_at|last_login_at)/, []],
    [/delete from cpdb\.users where id/, ([id]) => { db.users = db.users.filter((u) => u.id !== id); db.sessions = db.sessions.filter((s) => s.user_id !== id); db.passkeys = db.passkeys.filter((p) => p.user_id !== id); db.profiles.delete(id); db.family = db.family.filter((f) => f.user_id !== id); db.consents = db.consents.filter((c) => c.user_id !== id); return []; }],
    [/insert into cpdb\.deletion_log/, ([h]) => { db.deletion.push(h); return []; }],
    [/delete from cpdb\.email_codes where email/, ([e]) => { db.codes = db.codes.filter((c) => c.email !== e); return []; }],
    // email codes
    [/update cpdb\.email_codes set consumed_at = now\(\) where email/, ([e]) => { db.codes.filter((c) => c.email === e && !c.consumed).forEach((c) => (c.consumed = true)); return []; }],
    [/insert into cpdb\.email_codes/, ([email, code_hash, over18]) => { db.codes.push({ id: db.codes.length + 1, email, code_hash, over18, attempts: 0, consumed: false }); return []; }],
    [/select id, code_hash, attempts, over18 from cpdb\.email_codes/, ([e]) => db.codes.filter((c) => c.email === e && !c.consumed).slice(-1)],
    [/update cpdb\.email_codes set attempts/, ([id]) => { db.codes.find((c) => c.id === id).attempts++; return []; }],
    [/update cpdb\.email_codes set consumed_at = now\(\) where id/, ([id]) => { db.codes.find((c) => c.id === id).consumed = true; return []; }],
    // sessions
    [/insert into cpdb\.sessions .* returning id/, ([user_id, token_hash, , , method]) => { const s = { id: uid(), user_id, token_hash, method, last_seen_at: new Date().toISOString() }; db.sessions.push(s); return [{ id: s.id }]; }],
    [/from cpdb\.sessions s join cpdb\.users u/, ([h]) => db.sessions.filter((s) => s.token_hash === h).map((s) => ({ id: s.id, user_id: s.user_id, last_seen_at: s.last_seen_at, email: db.users.find((u) => u.id === s.user_id)?.email }))],
    [/update cpdb\.sessions set last_seen_at/, []],
    [/delete from cpdb\.sessions where id = \? and user_id = \? returning/, ([id, u]) => { const had = db.sessions.filter((s) => s.id === id && s.user_id === u); db.sessions = db.sessions.filter((s) => !had.includes(s)); return had.map((s) => ({ id: s.id })); }],
    [/delete from cpdb\.sessions where id/, ([id]) => { db.sessions = db.sessions.filter((s) => s.id !== id); return []; }],
    [/select id, created_at, last_seen_at, expires_at, user_agent, method from cpdb\.sessions/, ([u]) => db.sessions.filter((s) => s.user_id === u)],
    // challenges
    [/insert into cpdb\.auth_challenges \(id, kind, value, user_id, extra/, ([id, kind, value, user_id]) => { db.challenges.push({ id, kind, value, user_id }); return []; }],
    [/insert into cpdb\.auth_challenges \(id, kind, value, extra, expires_at\) values \(\?, 'google_state'/, ([id, value, extra]) => { db.challenges.push({ id, kind: "google_state", value, extra: JSON.parse(extra) }); return []; }],
    [/insert into cpdb\.auth_challenges \(id, kind, value, extra/, ([id, kind, value, extra]) => { db.challenges.push({ id, kind, value, extra: extra ? JSON.parse(extra) : null }); return []; }],
    [/delete from cpdb\.auth_challenges where id/, ([id, kind]) => { const c = db.challenges.find((x) => x.id === id && x.kind === kind); db.challenges = db.challenges.filter((x) => x !== c); return c ? [c] : []; }],
    // passkeys
    [/select credential_id, transports from cpdb\.passkeys where user_id/, ([u]) => db.passkeys.filter((p) => p.user_id === u)],
    [/insert into cpdb\.passkeys/, ([user_id, credential_id, public_key, alg, sign_count, transports, label]) => { if (db.passkeys.some((p) => p.credential_id === credential_id)) throw Object.assign(new Error("dup"), { code: "23505" }); db.passkeys.push({ id: uid(), user_id, credential_id, public_key, alg, sign_count, transports, label }); return []; }],
    [/from cpdb\.passkeys p join cpdb\.users u/, ([cid]) => db.passkeys.filter((p) => p.credential_id === cid).map((p) => ({ ...p, webauthn_handle: db.users.find((u) => u.id === p.user_id).webauthn_handle }))],
    [/update cpdb\.passkeys set sign_count/, ([sc, id]) => { db.passkeys.find((p) => p.id === id).sign_count = sc; return []; }],
    [/select id, credential_id, label, created_at, last_used_at from cpdb\.passkeys/, ([u]) => db.passkeys.filter((p) => p.user_id === u)],
    [/delete from cpdb\.passkeys where id/, ([id, u]) => { const had = db.passkeys.filter((p) => p.id === id && p.user_id === u); db.passkeys = db.passkeys.filter((p) => !had.includes(p)); return had.map((p) => ({ id: p.id })); }],
    // google identities
    [/select user_id from cpdb\.user_identities/, ([sub]) => db.identities.filter((i) => i.subject === sub)],
    [/insert into cpdb\.user_identities/, ([subject, user_id, email]) => { db.identities.push({ subject, user_id, email }); return []; }],
    // profile
    [/select diets, allergies, intolerances, conditions, custom_avoid, traces_matter, updated_at from cpdb\.app_profiles/, ([u]) => (db.profiles.has(u) ? [db.profiles.get(u)] : [])],
    [/insert into cpdb\.app_profiles/, ([user_id, d, a, i, c, ca, tm]) => { db.profiles.set(user_id, { diets: JSON.parse(d), allergies: JSON.parse(a), intolerances: JSON.parse(i), conditions: JSON.parse(c), custom_avoid: JSON.parse(ca), traces_matter: tm, updated_at: "now" }); return []; }],
    [/update cpdb\.app_profiles set conditions = '\[\]'/, ([u]) => { const p = db.profiles.get(u); if (p) p.conditions = []; return []; }],
    [/update cpdb\.family_profiles set profile = profile - 'conditions'/, []],
    // consents
    [/select granted from cpdb\.consents where user_id = \? and scope = 'health'/, ([u]) => db.consents.filter((c) => c.user_id === u && c.scope === "health").slice(-1)],
    [/insert into cpdb\.consents/, ([user_id, scope, granted, text_version]) => { db.consents.push({ user_id, scope, granted, text_version, at: "now" }); return []; }],
    [/select distinct on \(scope\)/, ([u]) => db.consents.filter((c) => c.user_id === u)],
    [/select email, created_at, adult_confirmed_at from cpdb\.users/, ([id]) => db.users.filter((u) => u.id === id)],
    [/select scope, granted, text_version, at from cpdb\.consents/, ([u]) => db.consents.filter((c) => c.user_id === u)],
    [/select label, profile from cpdb\.family_profiles/, ([u]) => db.family.filter((f) => f.user_id === u)],
    // family
    [/select id, label, profile, created_at from cpdb\.family_profiles/, ([u]) => db.family.filter((f) => f.user_id === u)],
    [/select count\(\*\)::int as n from cpdb\.family_profiles/, ([u]) => [{ n: db.family.filter((f) => f.user_id === u).length }]],
    [/insert into cpdb\.family_profiles/, ([user_id, label, profile]) => { const f = { id: uid(), user_id, label, profile: JSON.parse(profile) }; db.family.push(f); return [{ id: f.id }]; }],
    [/update cpdb\.family_profiles set profile/, ([profile, label, id, u]) => { const f = db.family.find((x) => x.id === id && x.user_id === u); if (!f) return []; f.profile = JSON.parse(profile); if (label) f.label = label; return [{ id }]; }],
    [/delete from cpdb\.family_profiles where id/, ([id, u]) => { const had = db.family.filter((f) => f.id === id && f.user_id === u); db.family = db.family.filter((f) => !had.includes(f)); return had.map((f) => ({ id: f.id })); }],
  ]);
  return { db, sql };
}
export const cookieOf = (res) => (res.headers.get("set-cookie") || "").split(";")[0];
