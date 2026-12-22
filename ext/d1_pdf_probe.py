"""Count Tiendas D1 public nutrition-table PDFs and sample a few (1 req/s, honest UA, stop on 403/429)."""
import re, io, json, time, random
import requests
from urllib.parse import unquote
from pypdf import PdfReader
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
PAGE = "https://www.d1.com.co/landing/informacion-nutricional"
out = {}
r = requests.get(PAGE, headers=H, timeout=40); out["page_http"] = r.status_code
links = sorted(set(re.findall(r'https://stockimages\.tiendasd1\.com/[^\s"\')<>]+?\.pdf', r.text)))
out["pdf_links"] = len(links)
out["links_with_ean_in_name"] = sum(1 for u in links if re.search(r"\d{13}", unquote(u)))
random.seed(7); random.shuffle(links)
ok = txt = nutr = 0; samples = []
for u in links[:20]:
    time.sleep(1.0)
    try:
        p = requests.get(u, headers=H, timeout=40)
    except Exception as e:
        samples.append({"err": type(e).__name__}); continue
    if p.status_code in (403, 429): out["stopped"] = p.status_code; break
    if p.status_code != 200: samples.append({"http": p.status_code}); continue
    ok += 1
    try:
        t = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages)
    except Exception as e:
        t = ""
    if len(t.strip()) > 40: txt += 1
    if re.search(r"calor|energ", t, re.I): nutr += 1
    if len(samples) < 3: samples.append({"name": unquote(u.rsplit("/", 1)[-1])[:60], "bytes": len(p.content), "text_len": len(t), "head": t[:160].replace("\n", " ")})
out.update({"downloaded": ok, "with_text_layer": txt, "mention_energy": nutr, "samples": samples})
print(json.dumps(out, ensure_ascii=False))
