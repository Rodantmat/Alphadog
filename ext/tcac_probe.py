import re, requests, subprocess
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
r = requests.get("https://www.icbf.gov.co/sites/default/files/tcac_web.pdf", headers={"User-Agent": UA}, timeout=180); r.raise_for_status()
open("/tmp/t.pdf", "wb").write(r.content)
import pdfplumber
with pdfplumber.open("/tmp/t.pdf") as p:
    lens = [len(pg.extract_text() or "") for pg in p.pages]
    print("LENS", lens)
    print("IMGS", [len(pg.images) for pg in p.pages])
    for i in (3, 20, 40, 45, 50, 60, 90):
        t = p.pages[i].extract_text() or ""
        print("PG", i, p.pages[i].width, p.pages[i].height, p.pages[i].rotation)
        for l in t.split("\n")[:16]: print("T|", l[:200])
