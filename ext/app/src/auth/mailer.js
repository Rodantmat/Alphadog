// Mail sending behind a tiny interface: { send({to, subject, text, html}) }.
// Providers (env MAIL_PROVIDER): "resend" (default; RESEND_API_KEY + MAIL_FROM), "gmail" (Gmail API with an OAuth refresh token), "log" (dev only).
import { b64u, utf8 } from "../lib/crypto.js";

export class ResendMailer {
  constructor(env, fetchFn = fetch) { this.env = env; this.fetch = fetchFn; }
  async send({ to, subject, text, html }) {
    if (!this.env.RESEND_API_KEY || !this.env.MAIL_FROM) throw new Error("mail_not_configured");
    const r = await this.fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { authorization: `Bearer ${this.env.RESEND_API_KEY}`, "content-type": "application/json" },
      body: JSON.stringify({ from: this.env.MAIL_FROM, to: [to], subject, text, html }),
    });
    if (!r.ok) throw new Error(`mail_failed_${r.status}`);
  }
}

export class GmailMailer {
  constructor(env, fetchFn = fetch) { this.env = env; this.fetch = fetchFn; }
  async accessToken() {
    const { GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN } = this.env;
    if (!GMAIL_CLIENT_ID || !GMAIL_CLIENT_SECRET || !GMAIL_REFRESH_TOKEN) throw new Error("mail_not_configured");
    const r = await this.fetch("https://oauth2.googleapis.com/token", {
      method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ client_id: GMAIL_CLIENT_ID, client_secret: GMAIL_CLIENT_SECRET, refresh_token: GMAIL_REFRESH_TOKEN, grant_type: "refresh_token" }),
    });
    if (!r.ok) throw new Error(`gmail_token_${r.status}`);
    return (await r.json()).access_token;
  }
  async send({ to, subject, text }) {
    const from = this.env.MAIL_FROM;
    if (!from) throw new Error("mail_not_configured");
    const hdr = (v) => String(v).replace(/[\r\n]+/g, " ");
    const mime = [`From: ${hdr(from)}`, `To: ${hdr(to)}`, `Subject: =?UTF-8?B?${btoa(String.fromCharCode(...utf8(subject)))}?=`,
      "MIME-Version: 1.0", 'Content-Type: text/plain; charset="UTF-8"', "Content-Transfer-Encoding: base64", "",
      btoa(String.fromCharCode(...utf8(text)))].join("\r\n");
    const token = await this.accessToken();
    const r = await this.fetch("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", {
      method: "POST", headers: { authorization: `Bearer ${token}`, "content-type": "application/json" }, body: JSON.stringify({ raw: b64u(utf8(mime)) }),
    });
    if (!r.ok) throw new Error(`mail_failed_${r.status}`);
  }
}

export class LogMailer { constructor() { this.sent = []; } async send(m) { this.sent.push(m); } }

export function createMailer(env, fetchFn = fetch) {
  switch (env.MAIL_PROVIDER || "resend") {
    case "gmail": return new GmailMailer(env, fetchFn);
    case "log": return new LogMailer();
    default: return new ResendMailer(env, fetchFn);
  }
}

export function codeEmail(code, host) {
  const text = `Tu código de AlphaDog es ${code}\n\nVence en 10 minutos. Si no lo pediste, ignora este mensaje.\n\n@${host} #${code}`;
  const html = `<p>Tu código de AlphaDog es</p><p style="font-size:28px;letter-spacing:4px"><b>${code}</b></p><p>Vence en 10 minutos. Si no lo pediste, ignora este mensaje.</p>`;
  return { subject: `${code} es tu código de AlphaDog`, text, html };
}
