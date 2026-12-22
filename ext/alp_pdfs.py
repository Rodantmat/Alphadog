"""List and sample Alpina's public nutrition PDFs linked from /productos-nutritivos (1 req/s, honest UA, stop on 403/429)."""
import re, io, json, time
import requests
from urllib.parse import unquote
from pypdf import PdfReader
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
r = requests.get("https://alpina.com/productos-nutritivos", headers=H, timeout=40)
print("ALPPDF_META " + json.dumps({"http": r.status_code, "len": len(r.text)}))
links = sorted(set(re.findall(r'https://[^\s"\')<>]+?\.pdf', r.text.replace("\\/", "/"))))
print("ALPPDF_LINKS " + json.dumps(links))
for u in links[:20]:
    time.sleep(1.0)
    try:
        p = requests.get(u, headers=H, timeout=60)
    except Exception as e:
        print("ALPPDF " + json.dumps({"url": u, "err": type(e).__name__})); continue
    if p.status_code in (403, 429):
        print("ALPPDF " + json.dumps({"stopped": p.status_code})); break
    if p.status_code != 200:
        print("ALPPDF " + json.dumps({"url": u, "http": p.status_code})); continue
    try:
        rd = PdfReader(io.BytesIO(p.content)); pages = len(rd.pages)
        t = " ".join((pg.extract_text() or "") for pg in rd.pages[:40])
    except Exception:
        pages, t = 0, ""
    t = re.sub(r"\s+", " ", t)
    print("ALPPDF " + json.dumps({"file": unquote(u.rsplit("/", 1)[-1])[:70], "bytes": len(p.content), "pages": pages, "text_len": len(t), "kcal_hits": len(re.findall(r"Calor[ií]as", t)), "head": t[:300]}, ensure_ascii=False))
