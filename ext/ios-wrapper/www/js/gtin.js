// Validación y normalización de códigos de barras (GS1). Módulo puro: se prueba en Node.
export function checkDigitOk(d) {
  if (!/^\d+$/.test(d) || ![8, 12, 13, 14].includes(d.length)) return false;
  const a = [...d].map(Number);
  const c = a.pop();
  let s = 0;
  a.reverse().forEach((x, i) => { s += x * (i % 2 === 0 ? 3 : 1); });
  return (10 - (s % 10)) % 10 === c;
}
export function checkDigitFor(body) {
  let s = 0;
  [...body].map(Number).reverse().forEach((x, i) => { s += x * (i % 2 === 0 ? 3 : 1); });
  return (10 - (s % 10)) % 10;
}
/** Devuelve { ok, ean, inStore, plu, reason }. ean = 8 o 13 dígitos. */
export function normalizeGtin(raw) {
  const d = String(raw || '').replace(/\s+/g, '');
  if (!/^\d+$/.test(d)) return { ok: false, reason: 'format' };
  if (![8, 12, 13, 14].includes(d.length)) return { ok: false, reason: 'length' };
  if (!checkDigitOk(d)) return { ok: false, reason: 'check' };
  let ean = d;
  if (d.length === 12) ean = '0' + d;
  if (d.length === 14) {
    // GTIN-14: quita el indicador y recalcula el dígito de control con los 12 dígitos internos.
    const inner = d.slice(1, 13);
    ean = d[0] === '0' ? d.slice(1) : inner + checkDigitFor(inner);
  }
  // Códigos de tienda (balanza / peso variable): prefijos 24-29 en EAN-13. No identifican un producto de marca.
  const inStore = ean.length === 13 && /^2[4-9]/.test(ean);
  return { ok: true, ean, inStore, plu: inStore ? ean.slice(2, 7) : null };
}
/** GTIN dentro de un GS1 Digital Link o una cadena de elementos (AI 01). Nunca abre la URL. */
export function parseGs1(text) {
  const s = String(text || '').trim();
  let m = s.match(/\/01\/(\d{14})(?:[/?#]|$)/);
  if (m) return m[1];
  m = s.replace(/^\][A-Za-z]\d/, '').match(/^\(01\)(\d{14})/) || s.replace(/^\][A-Za-z]\d/, '').match(/^01(\d{14})/);
  return m ? m[1] : null;
}
/** Clasifica lo que leyó la cámara: dígitos, Digital Link, o un QR sin GTIN. */
export function classifyScan(text) {
  const s = String(text || '').trim();
  if (/^\d{8,14}$/.test(s)) return normalizeGtin(s);
  const g = parseGs1(s);
  if (g) return normalizeGtin(g);
  return { ok: false, reason: 'no_gtin' };
}
/** Variantes para consultar la API cuando el código llega en otra forma (UPC-A con cero inicial). */
export function lookupVariants(ean) {
  const v = [ean];
  if (ean.length === 13 && ean[0] === '0') v.push(ean.slice(1));
  return v;
}
