import { tryJSON } from './util.js';
export const LANGS = [['es-CO', 'Español (Colombia)'], ['en', 'English'], ['pt', 'Português'], ['fr', 'Français']];
let dict = {}, base = {}, cur = 'es-CO';
export function detect(pref) {
  if (pref && pref !== 'auto' && LANGS.some(([c]) => c === pref)) return pref;
  const list = (typeof navigator !== 'undefined' && (navigator.languages || [navigator.language])) || ['es-CO'];
  for (const l of list) {
    const x = String(l || '').toLowerCase();
    if (x.startsWith('es')) return 'es-CO';
    if (x.startsWith('pt')) return 'pt';
    if (x.startsWith('en')) return 'en';
    if (x.startsWith('fr')) return 'fr';
  }
  return 'es-CO';
}
async function fetchDict(l) { const r = await fetch(`/i18n/${l}.json`); if (!r.ok) throw new Error('i18n'); return r.json(); }
export async function setLang(l) {
  cur = l;
  if (!Object.keys(base).length) base = await fetchDict('es-CO').catch(() => ({}));
  dict = l === 'es-CO' ? base : await fetchDict(l).catch(() => ({}));
  if (typeof document !== 'undefined') document.documentElement.lang = l === 'es-CO' ? 'es-CO' : l;
  return l;
}
export const lang = () => cur;
export function t(key, vars) {
  let k = key;
  if (vars && typeof vars.n === 'number') {
    const cat = new Intl.PluralRules(cur === 'es-CO' ? 'es' : cur).select(vars.n);
    const pk = key + '.' + (cat === 'one' ? 'one' : 'other');
    if (pk in dict || pk in base) k = pk;
  }
  let s = dict[k] ?? base[k] ?? key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (_, n) => (vars[n] != null ? vars[n] : `{${n}}`));
  return s;
}
export const appName = () => t('app.name');
export function setDictForTest(d, b = d) { dict = d; base = b; }
export function _unused() { return tryJSON; }
