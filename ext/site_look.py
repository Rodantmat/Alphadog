"""Analysis only."""
import re, requests, time, json, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA
g = lambda u: (time.sleep(1), S.get(u, timeout=40))[1]
def show(tag, u, pats):
    x = g(u); print("LOOK", tag, x.status_code, len(x.text), u)
    for p in pats:
        for m in list(re.finditer(p, x.text))[:3]: print("LOOK    ", p[:22], "->", re.sub(r"\s+", " ", x.text[max(0, m.start() - 120):m.start() + 480]))
    return x.text
F = "https://www.farmatodo.com.co"
sm = re.findall(r"<loc>([^<]+)", g(F + "/sitemap-products.xml").text); print("LOOK farmatodo maps", len(sm))
a = re.findall(r"<loc>([^<]+)", g(sm[0]).text); b = re.findall(r"<loc>([^<]+)", g(sm[-1]).text); print("LOOK urls", len(a), len(b), a[:4], b[:3])
mk = re.findall(r"<loc>([^<]+)", g(F + "/sitemap-products-mkt.xml").text); print("LOOK mkt", len(mk), mk[:3])
food = [u for u in a + b if re.search(r"galleta|chocolate|yogur|leche|cereal|snack|bebida|suplement|formula", u)][:3]; print("LOOK food", food)
for u in food[:2]: show("farmatodo", u, [r"(?i)ingrediente", r"(?i)barcode", r"(?i)application/ld\+json", r"(?i)nutricional"])
print("LOOK robots", g(F + "/robots.txt").text[:900].replace("\n", " | "))
M = "https://tienda.makro.com.co"; print("LOOK makro robots", g(M + "/robots.txt").text[:700].replace("\n", " | "))
h = g(M + "/").text; L = sorted(set(re.findall(r'href="(/[^"#?]{3,})"', h))); print("LOOK makro links", len(L), L[:60])
t = show("makro", M + "/p/gomas-trululu-fresitas-100g-159284", [r"(?i)api[^\"']{3,60}", r"(?i)application/ld\+json", r"(?i)\"category"])
for c in [x for x in L if "/c/" in x or "categ" in x][:2]:
    y = g(M + c).text; print("LOOK cat", c, len(y), sorted(set(re.findall(r'/p/[a-z0-9-]+', y)))[:5], len(set(re.findall(r'/p/[a-z0-9-]+', y))))
C = "https://colombina.com/co-es/product/detail/7702011070869/index.html"; show("colombina", C, [r"(?i)ingredient", r"(?i)nutrici", r"(?i)\.json"])
q = re.findall(r"<loc>([^<]+)", g("https://colombina.com/sitemap.xml").text); print("LOOK colombina", [x for x in q if "co-es" in x][:20])
