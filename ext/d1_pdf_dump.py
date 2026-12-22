"""Dump text of all Tiendas D1 public nutrition PDFs (1 req/s, honest UA, stop on 403/429). One JSON line per PDF."""
import re, io, json, time
import requests
from urllib.parse import unquote
from pypdf import PdfReader
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
r = requests.get("https://www.d1.com.co/landing/informacion-nutricional", headers=H, timeout=40)
links = sorted(set(re.findall(r'https://stockimages\.tiendasd1\.com/[^\s"\')<>]+?\.pdf', r.text)))
for u in links:
    time.sleep(1.0)
    try:
        p = requests.get(u, headers=H, timeout=40)
    except Exception as e:
        print("D1PDF " + json.dumps({"url": u, "err": type(e).__name__})); continue
    if p.status_code in (403, 429):
        print("D1PDF " + json.dumps({"stopped": p.status_code})); break
    if p.status_code != 200:
        print("D1PDF " + json.dumps({"url": u, "http": p.status_code})); continue
    try:
        t = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages)
    except Exception:
        t = ""
    print("D1PDF " + json.dumps({"file": unquote(u.rsplit("/", 1)[-1]), "text": re.sub(r"\s+", " ", t)[:1500]}, ensure_ascii=False))
