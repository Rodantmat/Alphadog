// Small helpers that reproduce Python behaviour the scorers depend on (round, format, norm, regex revival, html.unescape).
export function pyRound(x, nd = 0) {
  const k = 10 ** nd, scaled = x * k;
  if (Number.isInteger(x * 1024) && Math.abs(scaled - Math.trunc(scaled)) === 0.5) { const f = Math.floor(scaled); return (f % 2 === 0 ? f : f + 1) / k; }
  return Number(x.toFixed(nd));
}
/** Python "%.{nd}f" / f"{x:.{nd}f}" */
export const pyFixed = (x, nd) => pyRound(x, nd).toFixed(nd);
/** Python f"{x:g}" (default precision 6). */
export function fmtG(x) {
  if (x === 0) return "0";
  if (!Number.isFinite(x)) return String(x);
  const exp = Math.floor(Math.log10(Math.abs(Number(x.toPrecision(6)))));
  if (exp < -4 || exp >= 6) {
    let [m, e] = Number(x).toExponential(5).split("e");
    if (m.includes(".")) m = m.replace(/0+$/, "").replace(/\.$/, "");
    const sign = e[0] === "-" ? "-" : "+"; e = e.replace(/^[+-]/, "").padStart(2, "0");
    return `${m}e${sign}${e}`;
  }
  let s = Number(x).toFixed(Math.max(0, 5 - exp));
  if (s.includes(".")) s = s.replace(/0+$/, "").replace(/\.$/, "");
  return s;
}
/** Python float().is_integer-safe int(round()) -> banker's */
export const pyInt = (x) => pyRound(x, 0);

export function normAscii(s) { return String(s ?? "").normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/\s+/g, " ").trim(); }

export const escapeRe = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** Python _rx(terms) used by score_supp (spaces match [\s-]+). */
export function rxFromTerms(terms) {
  const parts = [...new Set(terms.filter(Boolean))].sort((a, b) => b.length - a.length);
  return new RegExp("(?<![a-z0-9])(" + parts.map((t) => escapeRe(t).replace(/ /g, "[\\s-]+")).join("|") + ")(?![a-z0-9])");
}
/** Revive {"$re","i"} / {"$terms"} nodes produced by tools/export_scoring_data.py into RegExp objects. */
export function revive(o) {
  if (Array.isArray(o)) return o.map(revive);
  if (o && typeof o === "object") {
    if (o.$terms) return rxFromTerms(o.$terms);
    if (o.$re !== undefined) { let p = o.$re, i = o.i; if (p.startsWith("(?i)")) { p = p.slice(4); i = true; } return new RegExp(p, i ? "i" : ""); }
    const r = {}; for (const k of Object.keys(o)) r[k] = revive(o[k]); return r;
  }
  return o;
}

const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: "\u00a0", copy: "©", reg: "®", deg: "°", ordm: "º", ordf: "ª", middot: "·", bull: "•", hellip: "…", ndash: "–", mdash: "—",
  lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", euro: "€", trade: "™", plusmn: "±", micro: "µ", frac12: "½", times: "×", sect: "§", laquo: "«", raquo: "»", iexcl: "¡", iquest: "¿",
  aacute: "á", eacute: "é", iacute: "í", oacute: "ó", uacute: "ú", Aacute: "Á", Eacute: "É", Iacute: "Í", Oacute: "Ó", Uacute: "Ú", ntilde: "ñ", Ntilde: "Ñ", uuml: "ü", Uuml: "Ü", ouml: "ö", Ouml: "Ö",
  auml: "ä", Auml: "Ä", euml: "ë", iuml: "ï", agrave: "à", egrave: "è", igrave: "ì", ograve: "ò", ugrave: "ù", acirc: "â", ecirc: "ê", icirc: "î", ocirc: "ô", ucirc: "û", atilde: "ã", otilde: "õ",
  ccedil: "ç", Ccedil: "Ç", szlig: "ß", aring: "å", aelig: "æ", oslash: "ø" };
/** html.unescape (numeric + common named entities). */
export function htmlUnescape(s) {
  return String(s).replace(/&(#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);/g, (m, g) => {
    if (g[0] === "#") { const n = g[1] === "x" || g[1] === "X" ? parseInt(g.slice(2), 16) : parseInt(g.slice(1), 10); try { return n === 0 || n > 0x10ffff ? "\ufffd" : String.fromCodePoint(n); } catch { return m; } }
    return Object.prototype.hasOwnProperty.call(ENT, g) ? ENT[g] : m;
  });
}
/** Python str.strip(chars) */
export function pyStrip(s, chars) { let a = 0, b = s.length; while (a < b && chars.includes(s[a])) a++; while (b > a && chars.includes(s[b - 1])) b--; return s.slice(a, b); }
