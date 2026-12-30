"""Attach barcode-less brand-site pages (e.g. Colanta, Nutramerican, Mama-ia) to the barcoded products of that brand.

A brand page describes one product line (e.g. "Yogur Entero Colanta Guanábana") whose ingredients and per-100
nutrition are the same for every pack size. A product matches a line when it carries the line's type and flavour
words and no conflicting variant word (light, deslactosado, griego...). Each match is written as a listing row
(source = brand site, ean = matched product) carrying the page's ingredients text and its label/table images
(table images after the main photo so the own-OCR batch reads them first). Ambiguous products are skipped.

Usage: python brand_match.py <source> <brand regex>      Env: DATABASE_URL
"""
import json, os, re, sys, unicodedata
import psycopg

from match_guards import process_conflict
from listing_ingredients_job import extract

SRC, BRAND = sys.argv[1], sys.argv[2]
STOP = set("""de del la el los las con sin y en por para x und unds unidad unidades sabor sabores vaso bolsa garrafa botella
caja pet lata doypack sachet display pack paquete tarro frasco tetra pak ml l lt g gr grs kg cc oz mg porcion presentacion
nuevo nueva tradicional original surtido surtidos colanta montefrio sabe mas campo""".split())
VARIANT = set("""light slight deslactosado deslactosada griego griega descremado descremada semidescremado semidescremada entero entera
kids nino ninos protein proteina zero cero diet fit sin_azucar sin_lactosa organico organica integral finesse bebible batido
pasteurizado ultrapasteurizado uht polvo instantaneo condensada evaporada light tajado rallado bloque crema doble""".split())
SYN = {"yogurt": "yogur", "yoghurt": "yogur", "kumis": "kumis", "kumys": "kumis", "quesito": "queso", "quesillo": "queso",
       "arequipe": "arequipe", "manjar": "arequipe", "jugo": "jugo", "refresco": "refresco", "leches": "leche"}


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"&[a-z]+;", " ", t)
    t = t.replace("sin azucar", "sin_azucar").replace("sin lactosa", "sin_lactosa")
    t = re.sub(r"\d+([.,]\d+)?\s*(ml|l|lt|g|gr|grs|kg|cc|oz|und|unds|un)?\b", " ", t)
    out = []
    for w in re.findall(r"[a-z_]+", t):
        w = SYN.get(w, w)
        if len(w) > 2 and w not in STOP:
            out.append(w[:-1] if w.endswith("s") and len(w) > 4 and not w.endswith("ss") else w)
    return set(out)


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    cur = con.cursor()
    cur.execute("""SELECT source_sku_id, name, link, images, specs->>'ingredients_text', description
                   FROM cpdb.listings WHERE source=%s AND ean IS NULL""", (SRC,))
    pages = []
    for sku, name, link, imgs, ing, desc in cur.fetchall():
        title = re.split(r"\s+(?:&mdash;|—|-|\|)\s+", name or "")[0]
        L = norm(title)
        if len(L) >= 2:
            pages.append((sku, title, link, imgs or [], ing, L))
    cur.execute("SELECT ean, name FROM cpdb.products WHERE brand ~* %s OR name ~* %s", (BRAND, BRAND))
    prods = cur.fetchall()
    best = {}
    for ean, pname in prods:
        P = norm(pname)
        cands = []
        for pg in pages:
            L = pg[5]
            Lc = L - {"entero", "entera", "tradicional"}   # the default variant is often omitted in store names
            if Lc <= P and (P & VARIANT) <= (L & VARIANT) and not process_conflict(pname, pg[1], pg[4]):
                cands.append(pg)
        if not cands:
            continue
        top = max(len(c[5]) for c in cands)
        tops = [c for c in cands if len(c[5]) == top]
        if len(tops) == 1:
            best[ean] = (pname, tops[0])
    print(f"[{SRC}] pages {len(pages)}, brand products {len(prods)}, matched {len(best)}", flush=True)
    n = 0
    for ean, (pname, (sku, title, link, imgs, ing, L)) in best.items():
        tables = [u for u in imgs if re.search(r"tabla|nutri|label|etiqueta", u, re.I)]
        main = [u for u in imgs if u not in tables and not re.search(r"favicon|logo|receta|fondo|montanita|sello", u, re.I)]
        images = main[:1] + tables[:6] + main[1:8]   # every product photo goes to own OCR (it skips non-label photos)
        specs = {"ingredients_text": ing, "matched_line": title, "matched_by": "brand_match"}
        cur.execute("""INSERT INTO cpdb.listings (source, source_sku_id, source_product_id, ean, name, brand, categories, link, images,
                         description, specs, price_cop, seller, crawled_at)
                       VALUES (%s,%s,%s,%s,%s,%s,'{}',%s,%s,NULL,%s,NULL,%s,now())
                       ON CONFLICT (source, source_sku_id) DO UPDATE SET ean=EXCLUDED.ean, images=EXCLUDED.images, specs=EXCLUDED.specs, crawled_at=now()""",
                    (SRC, f"{link}#{ean}", sku, ean, title, BRAND.split("|")[0].strip("()").title(), link, images, json.dumps(specs, ensure_ascii=False), SRC))
        got = extract("Ingredientes: " + " ".join(ing.split()).strip(" .:") + ".")[0] if ing and len(ing) >= 15 else None   # same gate as every source
        if got:
            cur.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NULL", (got[:4000], ean))
            if cur.rowcount:
                cur.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,NULL,%s,%s,'brand_match')", (ean, got[:4000], SRC))
        n += 1
        if n <= 15:
            print(f"  {ean} {pname!r} <- {title!r}", flush=True)
    print(f"[{SRC}] wrote {n} matched listings", flush=True)


if __name__ == "__main__":
    main()
