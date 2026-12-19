"""Manufacturers' technical sheets (fichas técnicas, PDF) -> listings with barcode(s), ingredients, allergen statement and
sanitary registration. Colombian makers publish these for distributors (e.g. Colombina on its NetSuite file store,
exporters on the ProColombia B2B marketplace); a sheet usually lists every EAN-13 of the product's pack sizes.
Polite: robots.txt respected per host, 1 request/second. Text PDFs only (nutrition tables are usually images: later OCR).

Usage: python ficha_pdf.py <source_id> <urls.txt> <out.jsonl.gz>
"""
import gzip, io, json, re, sys, time, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests
from pypdf import PdfReader

source, urls_file, out = sys.argv[1], sys.argv[2], sys.argv[3]
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
ROBOTS = {}

EAN = re.compile(r"(?<![\d])(7\d{12})(?![\d])")
SECTION_END = re.compile(r"\n\s*(?:\*\*)?\s*(DECLARACI[ÓO]N|CARACTER[ÍI]STICAS|AL[ÉE]RGENOS|INFORMACI[ÓO]N NUTRICIONAL|PROCESO|VIDA [ÚU]TIL|"
                         r"USO PREVISTO|USO NO PREVISTO|REGISTRO SANITARIO|INFORMACI[ÓO]N AL[ÉE]RG|PRESENTACI[ÓO]N|MATERIAL|ORIGEN|COMPOSICI[ÓO]N CUANTITATIVA|CONDICIONES|DESCRIPCI[ÓO]N|"
                         r"\d{1,2}\s*\.\s+[A-ZÁÉÍÓÚ]|\d{1,2}\.\d{1,2}\s+[A-ZÁÉÍÓÚ])", re.I)
ORIGIN_WORDS = re.compile(r"\b(Animal|Vegetal|Mineral|Bioqu[ií]mico|Sint[eé]tico|Colombia|USA|China|Jap[oó]n|Austria|Alemania|Espa[ñn]a|"
                          r"Canad[aá]|M[eé]xico|Brasil|Argentina|Chile|Per[uú]|India|Francia|Holanda|B[eé]lgica|Italia|Ecuador)\b")


def allowed(u):
    host = urlparse(u).netloc
    if host not in ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = S.get(f"https://{host}/robots.txt", timeout=20)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except requests.RequestException:
            rp.parse([])
        ROBOTS[host] = rp
    return ROBOTS[host].can_fetch(UA, u)


def section(txt, head_rx, maxlen=1500):
    m = re.search(head_rx, txt, re.I)
    if not m:
        return None
    rest = txt[m.end():]
    e = SECTION_END.search(rest)
    s = rest[:e.start()] if e else rest[:maxlen]
    s = re.sub(r"\s+", " ", s).strip(" :.-*")
    return s[:maxlen] or None


def clean_ingredients(s):
    if not s:
        return None
    s = re.sub(r"^(/\s*SUBINGREDIENTES|DEL PRODUCTO)\s*", "", s, flags=re.I)
    s = re.sub(r"\bINGREDIENTES\b\s*:?\s*", "", s, flags=re.I)
    s = re.sub(r"ORIGEN\s+GEOGR[AÁ]FICO|\bORIGEN\b", " ", s, flags=re.I)
    if len(ORIGIN_WORDS.findall(s)) >= 3:          # table layout "Azúcar Vegetal Colombia ..." -> drop origin columns
        s = ORIGIN_WORDS.sub(",", s)
        s = re.sub(r"\s*,[\s,]*", ", ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,.")
    return s if len(s) >= 15 else None


def main():
    urls = [l.strip() for l in open(urls_file) if l.strip() and not l.startswith("#")]
    n = kept = 0
    side = gzip.open(out.replace(".jsonl.gz", ".noean.gz"), "wt", encoding="utf-8")   # sheets without EAN: kept for name/registro matching, not loaded
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for u in urls:
            if not allowed(u):
                print("robots disallow", u[:80], flush=True); continue
            try:
                r = S.get(u, timeout=60); time.sleep(1.0)
                if r.status_code != 200 or not r.content[:5] == b"%PDF-":
                    continue
                txt = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages[:6])
            except Exception as e:  # noqa: BLE001 - one bad PDF must not stop the batch
                print("fail", u[:80], type(e).__name__, flush=True); continue
            n += 1
            eans = sorted(set(EAN.findall(txt)))
            name = section(txt, r"NOMBRE COMERCIAL(?: DEL ALIMENTO)?|NOMBRE DEL PRODUCTO", 200)
            ing = clean_ingredients(section(txt, r"INGREDIENTES(?:\s*/\s*SUBINGREDIENTES)?|COMPOSICI[ÓO]N CUALITATIVA(?: DETALLADA)?|COMPOSICI[ÓO]N", 2000))
            alg = section(txt, r"DECLARACI[ÓO]N\s+DE\s+AL[ÉE]RGENOS|AL[ÉE]RGENOS", 400)
            reg = re.search(r"\b((?:RSA|NSA|PSA|RSAE|NSAE)[-\s]?\d{4,8}[-\s]?\d{0,4}|RSA[A-Z]\d+[A-Z]\d+)\b", txt)
            if not eans:   # no barcode on the sheet: keep it as a barcode-less listing for name_match_all.py (and the sidecar)
                nm = name or section(txt, r"NOMBRE (?:DE )?FANTAS[ÍI]A|NOMBRE COMERCIAL", 200)
                side.write(json.dumps({"link": u, "name": nm, "registro": reg.group(1) if reg else None,
                                       "ingredients_text": ing, "allergens_text": alg, "text": txt[:6000]}, ensure_ascii=False) + "\n")
                if nm and ing:
                    f.write(json.dumps({"source": source, "source_sku_id": "noean:" + u.split("id=")[-1].split("&")[0], "source_product_id": u.split("id=")[-1].split("&")[0],
                                        "ean": None, "name": re.sub(r"\s+", " ", nm)[:200], "brand": None, "categories": [], "link": u, "images": [],
                                        "description": None, "specs": {"ingredients_text": ing, "allergens_text": alg, "registro_sanitario": reg.group(1) if reg else None,
                                                                       "doc_type": "ficha_tecnica"},
                                        "measurement_unit": None, "unit_multiplier": None, "price_cop": None, "seller": urlparse(u).netloc,
                                        "crawled_at": now}, ensure_ascii=False) + "\n"); kept += 1
                continue
            for e in eans:
                rec = {"source": source, "source_sku_id": e, "source_product_id": u.split("id=")[-1].split("&")[0], "ean": e,
                       "name": name, "brand": None, "categories": [], "link": u, "images": [],
                       "description": None,
                       "specs": {"ingredients_text": ing, "allergens_text": alg, "registro_sanitario": reg.group(1) if reg else None,
                                 "doc_type": "ficha_tecnica"},
                       "measurement_unit": None, "unit_multiplier": None, "price_cop": None, "seller": urlparse(u).netloc,
                       "crawled_at": now}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); kept += 1
    side.close()
    print(json.dumps({"pdfs_read": n, "records": kept}), flush=True)


if __name__ == "__main__":
    main()
