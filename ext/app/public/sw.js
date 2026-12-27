/* AlphaDog - Salud service worker. Shell offline; API never cached except product reads (SWR). */
const V = 'ads-v2';
const SHELL = ['/', '/index.html', '/manifest.webmanifest', '/css/app.css', '/js/app.js', '/js/api.js', '/js/config.js', '/js/decoder.js', '/js/gtin.js', '/js/i18n.js', '/js/options.js', '/js/scanner.js', '/js/score.js', '/js/session.js', '/js/state.js', '/js/util.js',
  '/js/views/common.js', '/js/views/home.js', '/js/views/onboarding.js', '/js/views/result.js', '/js/views/scan.js', '/js/views/settings.js', '/js/views/welcome.js', '/js/nearby.js',
  '/i18n/es-CO.json', '/i18n/en.json', '/i18n/pt.json', '/i18n/fr.json', '/data/additives.json', '/fonts/inter-latin-wght-normal.woff2', '/icons/icon-192.png', '/icons/logo-cream.png', '/icons/logo-green.png', '/favicon.ico'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(V).then((c) => Promise.allSettled(SHELL.map((u) => c.add(u)))).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== V && k.startsWith('ads-')).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const r = e.request; const u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  if (u.pathname.startsWith('/api/')) {
    if (/^\/api\/(product|p)\/\d+$/.test(u.pathname)) {
      e.respondWith(caches.open(V + '-api').then(async (c) => { const hit = await c.match(r); const net = fetch(r).then((res) => { if (res.ok) c.put(r, res.clone()); return res; }).catch(() => hit); return hit || net; }));
    }
    return; // everything else: network only (auth, profile, search...)
  }
  if (r.mode === 'navigate') { e.respondWith(fetch(r).catch(() => caches.match('/index.html'))); return; }
  e.respondWith(caches.match(r).then((hit) => { const net = fetch(r).then((res) => { if (res.ok) caches.open(V).then((c) => c.put(r, res.clone())); return res; }).catch(() => hit); return hit || net; }));
});
