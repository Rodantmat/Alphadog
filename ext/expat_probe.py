"""Shops abroad that sell Colombian food (EU law makes them publish ingredients and nutrition values): robots check, platform, sitemap size. Never goes past a refusal.
Usage: python expat_probe.py domain [domain ...]"""
import re, sys, time, requests
import robots_rules as RR
H = {"User-Agent": RR.UA, "Accept-Language": "es,en"}
def get(u):
    try:
        r = requests.get(u, headers=H, timeout=25); return r.status_code, r.text, r.headers.get("content-type", "")
    except Exception as e: return 0, type(e).__name__, ""
for d in sys.argv[1:]:
    b = "https://" + d; s, t, _ = get(b + "/robots.txt")
    if s in (401, 403, 429, 503, 0): print("PROBE", d, "robots", s, t[:40].replace("\n", " ")); continue
    rp = RR.parse(t if s == 200 else ""); ok = RR.allowed(rp, b + "/producto/x"); time.sleep(1)
    if not ok: print("PROBE", d, "refused by robots"); continue
    sm = re.findall(r"(?im)^sitemap:\s*(\S+)", t if s == 200 else "") or [b + "/sitemap.xml"]; urls, todo, seen = [], sm[:3], 0
    while todo and seen < 12:
        u = todo.pop(0); s2, x, _ = get(u); seen += 1; time.sleep(1)
        L = re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]]+)", x) if s2 == 200 else []
        for l in L: (todo if re.search(r"\.xml(\?|$)", l) else urls).append(l.strip())
        todo.sort(key=lambda l: 0 if re.search("product", l) else 1)
        if s2 != 200: print("  sitemap", u, s2)
    p = [u for u in urls if re.search(r"/(product|producto|products|shop|tienda)s?/|\d", u)]; s3, h, _ = get(b); time.sleep(1)
    plat = [k for k in ("woocommerce", "cdn.shopify", "prestashop", "shopware", "magento", "wix") if k in h.lower()]
    s4, j, _ = get(b + "/wp-json/wc/store/v1/products?per_page=2") if "woocommerce" in plat else (get(b + "/products.json?limit=2") if "cdn.shopify" in plat else (0, "", ""))
    print("PROBE", d, "home", s3, plat, "urls", len(urls), "product-like", len(p), "api", s4, j[:120].replace("\n", " "), "| ex", p[:2])
