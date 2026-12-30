"""Analysis only: Postobon, Nestle pages; and which Colombian sites show the table as a picture behind a link."""
import os, re, time, json, requests, psycopg, threading, robots_rules as rr
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit
S = requests.Session(); S.headers["User-Agent"] = rr.UA
def g(u):
    time.sleep(1); return S.get(u, timeout=40)
vis = lambda h: re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", h))
for b, ps in {"https://tomatelavida.com.co": ["/", "/gaseosas/pepsi-250ml", "/gaseosas"], "https://infonutricional.tomatelavida.com.co": ["/"], "https://www.babyandme.nestle.co": ["/", "/producto/nestum-trigo-miel"], "https://www.nestlefamilynes.co": ["/", "/producto/klim-nutriadvance"], "https://horeca.makro.com.co": ["/", "/ca/mercado-y-alimentos/despensa/CP_01/CP_01_02"]}.items():
    try:
        r = g(b + "/robots.txt"); rp = rr.parse(r.text if r.status_code == 200 and "<html" not in r.text[:400].lower() else ""); m = re.findall(r"(?i)sitemap:\s*(\S+)", r.text)
        x = g(m[0] if m else b + "/sitemap.xml"); L = re.findall(r"<loc>\s*([^<\s]+)", x.text); print("LOOK", b, r.status_code, "map", m[:2], x.status_code, len(L), L[:3], [u for u in L if "/producto/" in u][:3])
        for p in ps:
            if not rr.allowed(rp, b + p): print("LOOK refused by robots", p); continue
            x = g(b + p); t = vis(x.text); l = sorted(set(re.findall(r'href=["\'](/[^"\'#?]{3,}|' + re.escape(b) + r'[^"\'#?]{3,})', x.text)))
            i = re.search(r"(?i)por 100|100 ?ml|informaci[oó]n nutricional|ingredientes", t)
            print("LOOK page", p, x.status_code, x.url, len(x.text), len(t), "links", len(l), l[:45], "| TXT", t[max(0, i.start() - 150):i.start() + 900] if i else t[:250], flush=True)
    except Exception as e: print("LOOK ERR", b, str(e)[:150])
with psycopg.connect(os.environ["DATABASE_URL"]) as c:
    R = c.execute("""SELECT source, (array_agg(link ORDER BY md5(link)))[1:4], count(*) FROM cpdb.listings WHERE source LIKE 'dl\\_%%' AND split_part(link,'/',3) ~ ('[.]co' || chr(36)) AND split_part(link,'/',3) NOT IN (SELECT host FROM cpdb.refused_hosts) GROUP BY 1 HAVING count(*) >= 5""").fetchall()
print("SURVEY sites", len(R), flush=True)
def one(r):
    src, links, n = r; T = requests.Session(); T.headers["User-Agent"] = rr.UA; hit = []
    try:
        b = "https://" + urlsplit(links[0]).netloc; q = T.get(b + "/robots.txt", timeout=20); rp = rr.parse(q.text if q.status_code == 200 and "<html" not in q.text[:400].lower() else "")
        for u in links:
            if not rr.allowed(rp, u): return
            time.sleep(1); x = T.get(u, timeout=25)
            if x.status_code in (403, 429): return
            for a, t in re.findall(r'(?is)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.{0,300}?)</a>', x.text):
                if re.search(r"(?i)nutricional|ficha t[eé]cnica", vis(t)): hit.append(a[:140])
            hit += [y[:140] for y in re.findall(r'["\'(]([^"\'()\s]*(?:tabla|nutricional|nutri-?fact|ingredientes)[^"\'()\s]*\.(?:jpe?g|png|webp|pdf))', x.text, re.I)]
    except Exception: return
    if hit: print("HIT", src, n, len(hit), sorted(set(hit))[:4], flush=True)
with ThreadPoolExecutor(30) as ex: list(ex.map(one, R))
