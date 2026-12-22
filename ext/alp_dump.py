"""Dump Alpina product-page nutrition/ingredient text. 1 req/s, honest UA, respects robots, stops on 403/429."""
import re, json, time, sys
import requests
from urllib import robotparser
from html import unescape
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
BASE = "https://alpina.com"
START = int(sys.argv[1]) if len(sys.argv) > 1 else 0
MAXN = int(sys.argv[2]) if len(sys.argv) > 2 else 500
rp = robotparser.RobotFileParser(); rp.set_url(BASE + "/robots.txt")
try: rp.read()
except Exception: pass
sm = requests.get(BASE + "/media/sitemap/sitemap_alpinabogota.xml", headers=H, timeout=40).text
urls = [u for u in re.findall(r"<loc>([^<]+)</loc>", sm) if u.rstrip("/").count("/") == 3]
print("ALP_META " + json.dumps({"urls": len(urls)}))
n = 0
for u in urls[START:START + MAXN]:
    if not rp.can_fetch(UA, u):
        continue
    time.sleep(1.0)
    try:
        r = requests.get(u, headers=H, timeout=40)
    except Exception as e:
        print("ALP " + json.dumps({"url": u, "err": type(e).__name__})); continue
    if r.status_code in (403, 429):
        print("ALP " + json.dumps({"stopped": r.status_code})); break
    if r.status_code != 200:
        continue
    html = r.text
    ld = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S)
    name = sku = gtin = ""
    for blk in ld:
        try:
            d = json.loads(blk)
        except Exception:
            continue
        for o in (d if isinstance(d, list) else [d]):
            if isinstance(o, dict) and o.get("@type") == "Product":
                name = o.get("name", ""); sku = str(o.get("sku", "")); gtin = str(o.get("gtin13") or o.get("gtin") or "")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    t = unescape(re.sub(r"<[^>]+>", "\n", t))
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", " | ", t)
    m = re.search(r"(Informaci[oó]n nutricional|Tama[nñ]o (?:de la )?porci[oó]n).{0,1400}", t, re.I)
    ing = re.search(r"Ingredientes?\s*[:|]\s*(.{10,500}?)(?:\s\|\s[A-ZÁÉÍÓÚ][a-záéíóú ]{3,30}\s\|)", t)
    n += 1
    imgs = sorted(set(re.findall(r'(?:src|data-src|href|content)="([^"]+\.(?:png|jpe?g|webp|pdf))"', html, re.I)))
    nimgs = [i for i in imgs if re.search(r"nutri|tabla|etiqueta|label|ficha", i, re.I)]
    print("ALP " + json.dumps({"url": u, "name": name, "sku": sku, "gtin": gtin, "has_ld": bool(ld), "n_imgs": len(imgs), "nutri_imgs": nimgs[:4], "tab_words": bool(re.search(r"Calor[ií]as|Tama[nñ]o (?:de la )?porci", t)), "ingr": ing.group(1) if ing else ""}, ensure_ascii=False))
print("ALP_DONE " + json.dumps({"fetched": n}))
