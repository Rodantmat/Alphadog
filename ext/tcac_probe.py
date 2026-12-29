import re, requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
r = requests.get("https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/INEC/IETS/tabla-de-composicion-alimentos-colombianos-2015.pdf", headers={"User-Agent": UA}, timeout=240); r.raise_for_status()
open("/tmp/t.pdf", "wb").write(r.content)
import pdfplumber
with pdfplumber.open("/tmp/t.pdf") as p:
    ts = [pg.extract_text() or "" for pg in p.pages]
last = None
for i, t in enumerate(ts):
    h = next((l for l in t.split("\n")[:3] if re.search(r"tabla|C\d+ ?-|contenido|ANEXO", l, re.I)), "")
    if h and h != last: print("SEC", i, h[:150]); last = h
for i in (256, 257, 258):
    for l in ts[i].split("\n"): print("SUG", i, l[:170])
rx = re.compile(r"(manzana|\bpera\b|mango|fresa|\bmora\b|\blulo|mandarina|piña,|papaya,|guan[aá]bana|uchuva|ar[aá]ndano|frambuesa|mangostino|aguacate|espinaca|\bapio|lechuga|piment[oó]n|pepino|tomate|cilantro|perejil|\bhuevo|yerbabuena|hierbabuena|habichuela|kiwi|durazno|lim[oó]n|naranja|d[aá]til|almendra|marañ[oó]n, nuez|macadamia|pistacho|nuez|uva pasa|ciruela|\bma[ií]z|frijol|fr[ií]jol|garbanzo|lenteja|arveja|avena|quinua|arroz|panela|miel|yuca|coco)", re.I)
seen = set()
for i, t in enumerate(ts):
    if i in (256, 257, 258) or i < 100: continue
    if not re.search(r"proximal|mineral|graso|saturad", t[:900], re.I): continue
    kind = "PROX" if "proximal" in t[:300] else "MIN" if "mineral" in t[:300].lower() else "FAT"
    if kind == "FAT" and "FATH" not in seen: seen.add("FATH"); print("FATHEAD", i, " / ".join(t.split("\n")[:9])[:900])
    for l in t.split("\n"):
        if rx.search(l) and len(re.findall(r"\d", l)) > 6 and (kind, l) not in seen: seen.add((kind, l)); print(kind, i, l[:210])
