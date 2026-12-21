// Nombres legibles de tiendas. Los ids del servidor vienen crudos (dl_alpina_com, colsubsidio_mercado...).
const MAP = {
  d1: 'D1', ara: 'Ara', olimpica: 'Olímpica', exito: 'Éxito', jumbo: 'Jumbo', carulla: 'Carulla', alkosto: 'Alkosto', ktronix: 'Ktronix', makro: 'Makro',
  pricesmart: 'PriceSmart', farmatodo: 'Farmatodo', cruzverde: 'Cruz Verde', metro: 'Metro', la14: 'La 14', alpina: 'Alpina', colsubsidio: 'Colsubsidio',
  mercacentro: 'Mercacentro', mercaldas: 'Mercaldas', lavaquita: 'La Vaquita', mercasur: 'Mercasur', larebaja: 'La Rebaja', megatiendas: 'Megatiendas',
  tudrogueriavirtual: 'Tu Droguería Virtual', rappi: 'Rappi', merqueo: 'Merqueo', justo: 'Justo&Bueno', homecenter: 'Homecenter', locatel: 'Locatel', drogueriascafam: 'Cafam',
};
/** Clave canónica: minúsculas, sin prefijo dl_/www, sin sufijos de dominio/ciudad (_com_co, _com, _mercado). */
export function storeKey(raw) {
  let k = String(raw || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
  k = k.replace(/^(dl|www|tienda|shop)[_.\-\s]+/, '').replace(/[_.\-\s]+(com|co|net|org)(?=[_.\-\s]|$)/g, '').replace(/[_.\-\s]+(mercado|supermercados?|tienda|virtual_?store)$/, '');
  k = k.replace(/[^a-z0-9]+/g, '');
  return k;
}
const titleCase = (s) => s.replace(/[_\-.]+/g, ' ').replace(/\s+/g, ' ').trim().replace(/(^|\s)(\p{L})/gu, (m, a, b) => a + b.toUpperCase());
export function storeName(raw) {
  const k = storeKey(raw);
  if (MAP[k]) return MAP[k];
  const base = String(raw || '').replace(/^dl[_.\-]/i, '').replace(/[_.\-](com|co|net)(?=[_.\-]|$)/gi, '').replace(/[_.\-](mercado|supermercados?)$/i, '');
  return titleCase(base) || String(raw || '');
}
/** Quita duplicados (dl_mercasur_com_co y mercasur son la misma tienda) conservando el orden. */
export function uniqueStores(list) {
  const seen = new Set(), out = [];
  for (const raw of list || []) { const k = storeKey(raw); if (!k || seen.has(k)) continue; seen.add(k); out.push({ key: k, name: storeName(raw), raw }); }
  return out;
}
