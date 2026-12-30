"""Analysis only."""
import re, requests, time, json, collections, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA
g = lambda u: (time.sleep(1), S.get(u, timeout=40))[1]
M = "https://tienda.makro.com.co"
print("LOOK map", g(M + "/sitemaps/makro/sitemap.xml").text[:300].replace("\n", " "))
print("LOOK llms", g(M + "/llms.txt").status_code)
h = g(M + "/").text; u = h.replace('\\"', '"')
print("LOOK home", len(h), "slug", len(re.findall(r'"slug":"', u)), sorted(set(re.findall(r'"slug":"([^"]{3,60})"', u)))[:40])
print("LOOK home hrefs", sorted(set(re.findall(r'"href":"(/[^"]{2,80})"', u)))[:60]); print("LOOK p", len(set(re.findall(r"/p/[a-z0-9-]+", u))), sorted(set(re.findall(r"/c/[a-z0-9-/]+", u)))[:30])
i = u.find("ategories"); print("LOOK cat ctx", u[i - 200:i + 700].replace("\n", " "))
p = g(M + "/p/gomas-trululu-fresitas-100g-159284").text.replace('\\"', '"')
print("LOOK prod links", sorted(set(re.findall(r'(?:href=|"href":)"(/[^"]{2,90})"', p)))[:50])
m = re.search(r'<script id="product-structured-data"[^>]*>(.*?)</script>', p, re.S); print("LOOK ld", m and m.group(1)[:2500].replace("\n", " "))
for x in ("/sitemap.xml", "/c/despensa", "/search?name=galletas"):
    r = g(M + x); print("LOOK try", x, r.status_code, len(r.text), len(set(re.findall(r"/p/[a-z0-9-]+", r.text))))
F = "https://fithub.com.co"
print("LOOK fh robots", g(F + "/robots.txt").text[:500].replace("\n", " | "), "llms", g(F + "/llms.txt").status_code)
f = g(F + "/p/mostaza-clasica-hacienda-gourmet-x-380-g").text; t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", f)
print("LOOK fh", len(f), re.sub(r"\s+", " ", t)[:900]); print("LOOK fh scripts", re.findall(r'src="([^"]+)"', f)[:12], re.findall(r"(?i)(ld\+json|__NEXT|__NUXT|self\.__next_f|remixContext|astro)", f)[:6])
L = re.findall(r"<loc>([^<]+)", g(F + "/sitemaps/products.xml").text); print("LOOK fh urls", len(L), L[:3], L[len(L)//2:len(L)//2+3])
f2 = g(L[len(L)//2]).text; print("LOOK fh2", len(f2), [re.sub(r"\s+", " ", f2[max(0, m.start()-80):m.start()+300]) for m in list(re.finditer(r"(?i)ingredient|nutri", f2))[:4]])
