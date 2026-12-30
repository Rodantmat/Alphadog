"""Analysis only."""
import re, requests, time, json, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA
g = lambda u: (time.sleep(1), S.get(u, timeout=40))[1]
M = "https://tienda.makro.com.co"
def prods(t):
    u = t.replace('\\"', '"'); return sorted(set(re.findall(r'"slug":"([a-z0-9-]+-\d{5,7})"', u)))
for x in ("/ca/bebidas/CP_03", "/c/bebidas/CP_03", "/bebidas/CP_03", "/ca/bebidas/cervezas-vinos-y-licores/CP_03/CP_03_02", "/ca/despensa/CP_01", "/ca/despensa/CP_01?page=2", "/search?name=galletas", "/search?name=galletas&page=2"):
    r = g(M + x); q = prods(r.text); m = re.search(r'"total(?:Count|Items|Products|)":\s*(\d+)', r.text.replace('\\"', '"')); print("LOOK mk", x, r.status_code, len(q), m and m.group(0), q[:2], q[-1:])
sm = g(M + "/sitemap.xml"); print("LOOK sm2", sm.headers.get("content-type"), sm.text[:300].replace("\n", " "))
p = g(M + "/p/gomas-trululu-fresitas-100g-159284").text.replace('\\"', '"')
print("LOOK ean", [p[max(0, m.start()-60):m.start()+60] for m in re.finditer(r"7702993053133", p)][:3])
h = g(M + "/").text.replace('\\"', '"'); c = sorted(set(re.findall(r'"slug":"([a-z0-9/-]*(?:CP|CT)_[\w/]+)"', h))); print("LOOK cats", len(c), c)
F = "https://fithub.com.co"; print("LOOK llms", g(F + "/llms.txt").text[:6000].replace("\n", " | "))
f = g(F + "/p/mostaza-clasica-hacienda-gourmet-x-380-g/").text; print("LOOK fhld", [x[:1500] for x in re.findall(r'(?s)<script type="application/ld\+json">(.*?)</script>', f)])
