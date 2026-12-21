// Tiny postgres.js stand-in: sql`...` is a tagged template; rules match on the whitespace-normalised query text.
export function mockSql(rules = []) {
  const calls = [];
  const sql = async (strings, ...values) => {
    const text = strings.join("?").replace(/\s+/g, " ").trim();
    calls.push({ text, values });
    for (const r of sql.rules) if (r.re.test(text)) return typeof r.fn === "function" ? r.fn(values, text) : r.fn;
    throw new Error("unmocked query: " + text.slice(0, 160));
  };
  sql.rules = rules.map(([re, fn]) => ({ re, fn }));
  sql.calls = calls;
  sql.on = (re, fn) => { sql.rules.unshift({ re, fn }); return sql; };
  sql.end = async () => {};
  return sql;
}
export const ENV = { APP_ORIGIN: "https://salud.example.com", SESSION_SECRET: "test-secret-test-secret-test-secret-123", GOOGLE_CLIENT_ID: "cid.apps.googleusercontent.com", MAIL_PROVIDER: "log" };
export const req = (path, { method = "GET", body, headers = {}, origin } = {}) =>
  new Request("https://salud.example.com" + path, { method, headers: { ...(body ? { "content-type": "application/json" } : {}), ...(origin ? { origin } : {}), ...headers }, body: body ? JSON.stringify(body) : undefined });
