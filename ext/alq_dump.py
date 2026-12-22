"""Dump Alqueria product-page nutrition text. 1 req/s, honest UA, respects robots, stops on 403/429."""
import re, json, time, sys
import requests
from urllib import robotparser
from html import unescape
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
BASE = "https://www.alqueria.com.co"
MAXN = int(sys.argv[1]) if len(sys.argv) > 1 else 400
rp = robotparser.RobotFileParser(); rp.set_url(BASE + "/robots.txt")
try: rp.read()
except Exception: pass
sm = requests.get(BASE + "/sitemap.xml", headers=H, timeout=40).text
urls = re.findall(r"<loc>([^<]+)</loc>", sm)
prod = [u for u in urls if re.search(r"/productos/[^/]+/[^/]+", u)]
from collections import Counter
print("ALQ_PATHS " + json.dumps(Counter("/".join(u.split("/")[3:5]) for u in urls).most_common(25)))
print("ALQ_META " + json.dumps({"urls": len(urls), "product_urls": len(prod)}))
n = 0
for u in prod[:MAXN]:
    if not rp.can_fetch(UA, u):
        continue
    time.sleep(1.0)
    try:
        r = requests.get(u, headers=H, timeout=40)
    except Exception as e:
        print("ALQ " + json.dumps({"url": u, "err": type(e).__name__})); continue
    if r.status_code in (403, 429):
        print("ALQ " + json.dumps({"stopped": r.status_code})); break
    if r.status_code != 200:
        continue
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", r.text, flags=re.S)
    t = unescape(re.sub(r"<[^>]+>", "\n", t))
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", r.text, re.S)
    title = re.sub(r"<[^>]+>", "", h1.group(1)).strip() if h1 else ""
    m = re.search(r"Tamaño por porci[oó]n.*?(?=Compra este producto|Referencia Porciones|$)", t, re.S)
    ing = re.search(r"Ingredientes?:?\s*(.{10,600}?)(?:\n|$)", t)
    n += 1
    print("ALQ " + json.dumps({"url": u, "title": title, "nutri": re.sub(r"\s+", " ", m.group(0))[:900] if m else "", "ingr": ing.group(1)[:500] if ing else ""}, ensure_ascii=False))
print("ALQ_DONE " + json.dumps({"fetched": n}))
