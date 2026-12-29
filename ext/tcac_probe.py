import io, re, requests
from urllib.robotparser import RobotFileParser
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
S = requests.Session(); S.headers["User-Agent"] = UA
r = S.get("https://www.icbf.gov.co/robots.txt", timeout=60); print("ROB", r.status_code)
rp = RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 else [])
u = "https://www.icbf.gov.co/sites/default/files/tcac_web.pdf"
print("ALLOWED", rp.can_fetch(UA, u)); assert rp.can_fetch(UA, u)
r = S.get(u, timeout=180); print("GET", r.status_code, len(r.content), r.headers.get("content-type")); r.raise_for_status()
open("/tmp/t.pdf", "wb").write(r.content)
import pdfplumber
rx = re.compile(r"(manzana|pera\b|mango|fresa|mora\b|lulo|mandarina|pi[nñ]a|papaya|guan[aá]bana|uchuva|ar[aá]ndano|frambuesa|mangostino|aguacate|espinaca|apio|lechuga|piment[oó]n|pepino|kale|col rizada|tomate|cilantro|perejil|huevo|yuca|papa\b|pl[aá]tano|banano|uva|cereza|ciruela|d[aá]til|zanahoria|cebolla|br[oó]coli|yerbabuena|hierbabuena|habichuela|kiwi|durazno|sand[ií]a|mel[oó]n|lim[oó]n|naranja|maracuy|granadilla|pitah?aya|remolacha|champi)", re.I)
with pdfplumber.open("/tmp/t.pdf") as p:
    print("PAGES", len(p.pages))
    seen = 0
    for i, pg in enumerate(p.pages):
        t = pg.extract_text() or ""
        if re.search(r"Humedad", t) and re.search(r"L[ií]pidos", t) and seen < 2:
            seen += 1; print("HEAD page", i, "\n", "\n".join("H| " + l for l in t.split("\n")[:22]))
        for l in t.split("\n"):
            if rx.search(l) and len(re.findall(r"\d", l)) >= 8: print("ROW", i, l[:230])
