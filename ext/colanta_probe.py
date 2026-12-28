"""Look only: which official Colanta PDFs can we read (robots.txt first), and what is in their text."""
import re, sys, time, requests, io
from urllib.robotparser import RobotFileParser
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
S = requests.Session(); S.headers["User-Agent"] = UA
rp = RobotFileParser(); r = S.get("https://colanta.com/robots.txt", timeout=30); print("robots", r.status_code, r.text[:600].replace("\n", " | ")); rp.parse(r.text.splitlines())
B = "https://colanta.com/sabe-mas/wp-content/uploads/"
seen = set()
def get(u):
    if not rp.can_fetch(UA, u): print("robots says no", u); return None
    time.sleep(2); r = S.get(u, timeout=60); print("GET", r.status_code, len(r.content), u, flush=True); return r if r.status_code == 200 else None
for api in ("https://colanta.com/sabe-mas/wp-json/wp/v2/media?mime_type=application/pdf&per_page=100&page=1", "https://colanta.com/sabe-mas/wp-json/wp/v2/media?mime_type=application/pdf&per_page=100&page=2"):
    r = get(api)
    try:
        for m in (r.json() if r else []): seen.add(m["source_url"]); print("  MEDIA", m["date"][:10], m["source_url"])
    except Exception as e: print("api", e)
for n in ("pdf-Informacioon-nutricional.pdf", "ancheta-encanto-Colanta-2025.pdf", "informacion-rotulado-ancheta-compartir-colanta.pdf", "075544-V2-Etiqueta-posterior-ancheta-tradicion-2025.pdf", "yogurt-slight-fresa-mora-melocoto%cc%81n-y-barra-banano-.pdf"): seen.add(B + n)
from pypdf import PdfReader
for u in sorted(seen):
    if re.search(r"informe|gestion|estatut|politic|manual|contrat", u, re.I): continue
    r = get(u)
    if not r: continue
    try:
        t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
        n = len(re.findall(r"Informaci[oó]n\s+Nutricional", t, re.I)); print("  PDF chars", len(t), "tables", n, "lists", len(re.findall("ngredientes", t)))
        if n and "-v" in sys.argv: print(t[:6000])
    except Exception as e: print("  pdf error", e)
