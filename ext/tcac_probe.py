import re, requests
from urllib.robotparser import RobotFileParser
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
S = requests.Session(); S.headers["User-Agent"] = UA
r = S.get("https://www.minsalud.gov.co/robots.txt", timeout=60); print("ROB", r.status_code)
rp = RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 else [])
u = "https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/INEC/IETS/tabla-de-composicion-alimentos-colombianos-2015.pdf"
print("ALLOWED", rp.can_fetch(UA, u)); assert rp.can_fetch(UA, u)
r = S.get(u, timeout=240); print("GET", r.status_code, len(r.content), r.headers.get("content-type")); r.raise_for_status()
assert r.content[:4] == b"%PDF", "not a pdf"
open("/tmp/t.pdf", "wb").write(r.content)
import pdfplumber
with pdfplumber.open("/tmp/t.pdf") as p:
    ts = [pg.extract_text() or "" for pg in p.pages]
print("PAGES", len(ts), "with text", sum(len(t) > 200 for t in ts))
az = [i for i, t in enumerate(ts) if re.search(r"az[uú]cares", t, re.I)]
print("AZUCARES pages", az[:40])
for i in az[:6]:
    for l in ts[i].split("\n"):
        if re.search(r"az[uú]cares", l, re.I): print("AZ", i, l[:200])
seen = 0
for i, t in enumerate(ts):
    if re.search(r"\bPera\b|Manzana", t) and len(re.findall(r"\d", t)) > 400 and seen < 5:
        seen += 1; print("PG", i)
        for l in t.split("\n")[:45]: print("T|", l[:220])
