// Flujos de sesión contra las rutas reales del Worker (email, Google, passkey). Sin contraseñas.
import * as api from './api.js';
import { store } from './state.js';
import { b64uToBuf, bufToB64u } from './util.js';
import { isIOS } from './scanner.js';

export async function finishLogin() {
  const me = await api.auth.me();
  if (!me.ok || !me.data) return null;
  const u = { id: me.data.user.id, email: me.data.user.email, passkey: !!(store.user() && store.user().passkey) };
  store.setUser(u);
  const local = store.profile();
  if (me.data.has_profile) {
    const pr = await api.auth.getProfile();
    if (pr.ok && pr.data) { const sp = api.fromServerProfile(pr.data.profile); store.saveProfile({ ...sp, done: true }); if (pr.data.health_consent && !store.consent()) store.giveConsent(); if (!pr.data.health_consent && store.consent()) store.revokeConsent(); }
  } else if (local.done) await api.auth.saveProfile(local, !!store.consent());
  return u;
}

export function loadGis() {
  return new Promise((res, rej) => {
    if (window.google && window.google.accounts) return res();
    const s = document.createElement('script'); s.src = 'https://accounts.google.com/gsi/client'; s.async = true; s.onload = () => res(); s.onerror = () => rej(new Error('gis'));
    document.head.append(s);
  });
}
/** Devuelve { status: 'ok'|'stub'|'redirect'|'error' }. iOS: redirección en Safari; Android/Chromium: GIS con FedCM. */
export async function googleSignIn(over18) {
  const n = await api.get('/api/auth/google/nonce');
  if (!n.ok || !n.data || !n.data.client_id) return { status: 'stub' };
  if (isIOS()) { location.href = api.auth.googleRedirect(over18); return { status: 'redirect' }; }
  try { await loadGis(); } catch { return { status: 'error' }; }
  return new Promise((resolve) => {
    window.google.accounts.id.initialize({ client_id: n.data.client_id, nonce: n.data.nonce, use_fedcm_for_prompt: true, use_fedcm_for_button: true, callback: async (resp) => {
      const r = await api.auth.googleCredential(resp.credential, n.data.nonce, over18);
      if (r.ok) { await finishLogin(); resolve({ status: 'ok', newUser: r.data.new_user, offerPasskey: r.data.offer_passkey }); } else resolve({ status: 'error', code: r.data && r.data.error });
    } });
    window.google.accounts.id.prompt((note) => { if (note.isNotDisplayed && note.isNotDisplayed()) { location.href = api.auth.googleRedirect(over18); resolve({ status: 'redirect' }); } });
  });
}

export const passkeySupported = () => !!(window.PublicKeyCredential && navigator.credentials);
export async function passkeyLogin(conditional) {
  if (!passkeySupported()) return { status: 'unsupported' };
  const o = await api.auth.passkeyLoginOptions();
  if (!o.ok || !o.data || !o.data.publicKey) return { status: api.missing(o) || o.offline ? 'stub' : 'error' };
  try {
    const pk = { ...o.data.publicKey, challenge: b64uToBuf(o.data.publicKey.challenge), allowCredentials: [] };
    const cred = await navigator.credentials.get({ publicKey: pk, mediation: conditional ? 'conditional' : undefined });
    const v = await api.auth.passkeyLoginVerify(o.data.challengeId, { id: cred.id, rawId: bufToB64u(cred.rawId), type: cred.type, response: { clientDataJSON: bufToB64u(cred.response.clientDataJSON), authenticatorData: bufToB64u(cred.response.authenticatorData), signature: bufToB64u(cred.response.signature), userHandle: cred.response.userHandle ? bufToB64u(cred.response.userHandle) : null } });
    if (!v.ok) return { status: 'error' };
    const u = await finishLogin(); if (u) store.setUser({ ...u, passkey: true });
    return { status: 'ok' };
  } catch (e) { return { status: e.name === 'NotAllowedError' ? 'cancel' : 'error' }; }
}
export async function passkeyRegister(label) {
  if (!passkeySupported()) return { status: 'unsupported' };
  const o = await api.auth.passkeyRegOptions();
  if (!o.ok || !o.data) return { status: api.missing(o) ? 'stub' : 'error' };
  try {
    const pk = o.data.publicKey;
    const opts = { ...pk, challenge: b64uToBuf(pk.challenge), user: { ...pk.user, id: b64uToBuf(pk.user.id) }, excludeCredentials: (pk.excludeCredentials || []).map((c) => ({ ...c, id: b64uToBuf(c.id) })) };
    const cred = await navigator.credentials.create({ publicKey: opts });
    const v = await api.auth.passkeyRegVerify(o.data.challengeId, { id: cred.id, rawId: bufToB64u(cred.rawId), type: cred.type, response: { clientDataJSON: bufToB64u(cred.response.clientDataJSON), attestationObject: bufToB64u(cred.response.attestationObject) }, transports: cred.response.getTransports ? cred.response.getTransports() : [] }, label);
    if (!v.ok) return { status: 'error' };
    const u = store.user(); if (u) store.setUser({ ...u, passkey: true });
    return { status: 'ok' };
  } catch (e) { return { status: e.name === 'NotAllowedError' ? 'cancel' : 'error' }; }
}
export async function logout() { await api.auth.logout(); store.setUser(null); }
