#!/usr/bin/env python3
"""RESEARCH (owner 2026-12-05, placement page): which web URLs pre-fill a pick'em slip in the BROWSER for Underdog and Betr
(PrizePicks ?projections= and Sleeper onelink are already known). READ-ONLY: fetches public web pages / JS bundles, prints route
and query-parameter literals near pick / selection / share / prefill words, and follows the Betr referral link once. Writes nothing."""
import re, sys, json, base64, urllib.request, urllib.error, urllib.parse

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
      "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def get(url, timeout=40, follow=True, limit=8_000_000):
    op = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    try:
        with op.open(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(limit).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), (e.read(4000).decode("utf-8", "replace") if e.fp else "")
    except Exception as e:  # noqa
        return None, {}, str(e)[:200]

WORDS = re.compile(r"(pick|select|share|prefill|pre-fill|entry|slip|lineup|tail|copy|deeplink|deep_link|deepLink|cart|projection|option|over_under|higher|lower)", re.I)
QP = re.compile(r"[?&]([A-Za-z_][A-Za-z0-9_\[\]-]{1,40})=")
GETP = re.compile(r"(?:searchParams|query|params)\s*\.\s*get\(\s*[\"'`]([A-Za-z0-9_\-\[\]]{2,40})[\"'`]")
ROUTE = re.compile(r"[\"'`](/(?:[A-Za-z0-9_\-:{}$.]+/?){1,6}(?:\?[^\"'`]{0,120})?)[\"'`]")

def scan_site(name, roots):
    print(f"\n################ {name}", flush=True)
    bundles = []
    for root in roots:
        st, h, html = get(root)
        print(f"[{root}] {st} {len(html):,} bytes  server={h.get('Server') or h.get('server')}", flush=True)
        if st != 200: print("   body head:", html[:300].replace("\n", " ")); continue
        for s in re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html) + re.findall(r'<link[^>]+href=["\']([^"\']+\.js)["\']', html):
            u = urllib.parse.urljoin(root, s)
            if u not in bundles: bundles.append(u)
    seen, qps, gets, routes = set(), {}, {}, {}
    i = 0
    while i < len(bundles) and i < 260:
        u = bundles[i]; i += 1
        if u in seen: continue
        seen.add(u)
        st, _h, js = get(u, 60)
        if st != 200: continue
        base = u.rsplit("/", 1)[0] + "/"
        for c in set(re.findall(r'["\']((?:\./|/)?(?:static/js/|assets/|_next/static/chunks/)?[A-Za-z0-9_\-./]+\.(?:chunk\.)?js)["\']', js)):
            if len(c) < 140 and not c.startswith("http"):
                cu = urllib.parse.urljoin(base if not c.startswith("/") else u, c)
                if cu not in bundles and urllib.parse.urlparse(cu).netloc == urllib.parse.urlparse(u).netloc: bundles.append(cu)
        for m in QP.finditer(js):
            k = m.group(1); ctx = js[max(0, m.start() - 80): m.end() + 40]
            if WORDS.search(k) or WORDS.search(ctx): qps[k] = qps.get(k, 0) + 1
        for m in GETP.finditer(js): gets[m.group(1)] = gets.get(m.group(1), 0) + 1
        for m in ROUTE.finditer(js):
            r = m.group(1)
            if WORDS.search(r) and 3 < len(r) < 140: routes[r] = routes.get(r, 0) + 1
        for kw in ("prefill", "pre_fill", "preselect", "selectedOptions", "selected_options", "shareSlip", "share_slip", "entry_share", "copyEntry", "tail"):
            for m in re.finditer(kw, js):
                ctx = js[max(0, m.start() - 160): m.end() + 160].replace("\n", " ")
                print(f"   [{kw}] {u.rsplit('/',1)[-1][:40]}: ...{ctx}...", flush=True)
                break
    print(f"   bundles scanned: {len(seen)}", flush=True)
    print("   searchParams.get(...) keys:", sorted(gets.items(), key=lambda x: -x[1])[:80], flush=True)
    print("   query keys near pick words:", sorted(qps.items(), key=lambda x: -x[1])[:80], flush=True)
    print(f"   routes with pick words ({len(routes)}):", flush=True)
    for r in sorted(routes)[:200]: print("     ", r, flush=True)

def main():
    scan_site("underdog", ["https://app.underdogsports.com/", "https://app.underdogfantasy.com/", "https://underdogfantasy.com/"])
    scan_site("betr", ["https://picks.betr.app/", "https://betr.app/"])
    raw = "a:b:POINTS:MORE:REGULAR"
    link = "https://l.betr.app/referral?partner=alphadog&picks=" + urllib.parse.quote(base64.b64encode(raw.encode()).decode())
    for follow in (False, True):
        st, h, body = get(link, follow=follow)
        print(f"\n[betr link follow={follow}] {st} location={h.get('Location') or h.get('location')}", flush=True)
        print("   body head:", body[:1500].replace("\n", " "), flush=True)
    for wk in ("https://l.betr.app/.well-known/apple-app-site-association", "https://l.betr.app/.well-known/assetlinks.json",
               "https://app.underdogsports.com/.well-known/assetlinks.json", "https://app.underdogfantasy.com/.well-known/apple-app-site-association",
               "https://underdogfantasy.com/.well-known/apple-app-site-association"):
        st, _h, body = get(wk)
        print(f"\n[{wk}] {st}\n{body[:2500]}", flush=True)
    print("\nDONE", flush=True)

if __name__ == "__main__":
    sys.exit(main())
