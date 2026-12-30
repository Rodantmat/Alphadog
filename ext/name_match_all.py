"""Generic matcher: attach EVERY barcode-less page (discovery-loop sites dl_*, Postobón nutrition site, brand sites,
technical sheets without EAN) to barcoded products - so their ingredients text and label images reach real products.

Same safe rule as brand_match.py, but the brand is found automatically:
  1. the page title (or its site name) must contain a known product brand (brands with >= 3 products in cpdb.products);
  2. candidate products = that brand's products;
  3. a product matches the page's product line when it holds every line word (type + flavour) and no variant word the
     page does not have (light, deslactosado, zero...);
  4. only a unique best match is kept - ambiguous products are skipped (better no data than wrong data).
Ingredients and per-100 nutrition are the same across pack sizes of one line, so size is not required, but a page
that names a size conflicting with the product's size is rejected for nutrition-table images.

Usage: python name_match_all.py [source_like=%] [max_pages=200000]     Env: DATABASE_URL
"""
import json, os, re, sys, unicodedata
from collections import defaultdict
import psycopg

from match_guards import process_conflict
from listing_ingredients_job import extract
from shared_values import JUNK as NOT_LIST, key as shelf_key, shelf_texts


def clean_list(ing):
    """Page text goes through the same gate as every other ingredient source before it reaches a product (it was stored as found until 2026-12-30)."""
    got, _ = extract("Ingredientes: " + " ".join((ing or "").split()).strip(" .:") + ".")
    return got

SRC_LIKE = sys.argv[1] if len(sys.argv) > 1 else "%"
DRY = os.environ.get("DRY") == "1"
MAXPAGES = int(sys.argv[2]) if len(sys.argv) > 2 else 200000
STOP = set("""de del la el los las con sin y en por para x und unds unidad unidades sabor sabores vaso bolsa garrafa botella
caja pet lata doypack sachet display pack paquete tarro frasco tetra pak ml l lt g gr grs kg cc oz mg porcion presentacion
nuevo nueva tradicional original surtido surtidos marca producto productos compra comprar precio oferta tienda online envio""".split())
VARIANT = set("""light slight deslactosado deslactosada griego griega descremado descremada semidescremado semidescremada entero entera
kids nino ninos protein proteina zero cero diet fit sin_azucar sin_lactosa organico organica integral finesse bebible batido
polvo instantaneo condensada evaporada tajado rallado bloque crema doble picante natural clasico clasica""".split())


def norm_text(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"&[a-z]+;", " ", t)
    return t.replace("sin azucar", "sin_azucar").replace("sin lactosa", "sin_lactosa")


def words(t, brand_words=()):
    t = norm_text(t)
    # "sin stevia" and "con stevia" are two products; both small words were dropped before 2026-12-30
    t = re.sub(r"\bs/\s*(?=[a-z])", "sin ", t); t = re.sub(r"\bc/\s*(?=[a-z])", "con ", t)
    t = re.sub(r"\bsin (?:anadir |adicion de )?([a-z]{3,})", r"sin_\1", t)
    t = re.sub(r"\d+([.,]\d+)?\s*(ml|l|lt|g|gr|grs|kg|cc|oz|mg|und|unds|un)\b", " ", t)   # sizes/counts only
    t = re.sub(r"\bx\s*\d+\b", " ", t)
    out = {"n" + d for d in re.findall(r"\b\d{1,3}\b", t)}   # stage/variant numbers (Klim 1+, etapa 3) must agree
    for w in re.findall(r"[a-z_]+", t):
        if len(w) > 2 and w not in STOP and w not in brand_words:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 and not w.endswith("ss") else w)
    return out


def sizes(t):
    return {float(a.replace(",", ".")) * (1000 if u in ("kg", "l", "lt") else 1)
            for a, u in re.findall(r"(\d+(?:[.,]\d+)?)\s*(ml|l|lt|g|gr|grs|kg|cc)\b", norm_text(t))}


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = con.cursor()
    cur.execute("""select lower(brand), count(*) from cpdb.products where brand is not null and length(brand) >= 3
                   group by 1 having count(*) >= 3""")
    brands = {}
    for b, n in cur.fetchall():
        nb = re.sub(r"[^a-z0-9 ]+", " ", norm_text(b)).strip()
        if len(nb) >= 3 and nb not in ("generico", "generica", "otros", "varios", "sin marca", "importado"):
            brands[nb] = n
    brand_rx = re.compile(r"\b(" + "|".join(sorted(map(re.escape, brands), key=len, reverse=True)) + r")\b")
    cur.execute("""select source, source_sku_id, name, link, images, specs->>'ingredients_text'
                   from cpdb.listings where ean is null and source like %s and coalesce(name,'') <> ''
                   and coalesce(specs->>'matched_by','') <> 'name_match_all' limit %s""", (SRC_LIKE, MAXPAGES))
    pages = cur.fetchall()
    print("pages", len(pages), "brands", len(brands), flush=True)
    shelf = shelf_texts([(p[0], p[5], p[2]) for p in pages if p[5]])   # one text on pages of unrelated products is never a product's list
    print("shelf texts left out", len(shelf), flush=True)
    pages = [p[:5] + (None if p[5] and ((p[0], shelf_key(p[5])) in shelf or NOT_LIST.search(p[5])) else p[5],) for p in pages]
    by_brand = defaultdict(list)
    for src, sku, name, link, imgs, ing in pages:
        title = re.split(r"\s+(?:&mdash;|—|–|-|\|)\s+", name)[0]
        m = brand_rx.search(re.sub(r"[^a-z0-9 ]+", " ", norm_text(title + " " + (link or "").split("/")[2] if link and link.count("/") >= 2 else title)))
        if not m:
            m = brand_rx.search(re.sub(r"[^a-z0-9 ]+", " ", norm_text(name)))
        if not m:
            continue
        b = m.group(1)
        part = re.split(r"\s+(?:&mdash;|—|–|-|\|)\s+", name)
        if len(part) > 1 and not re.search(r"\b" + re.escape(b) + r"\b", re.sub(r"[^a-z0-9 ]+", " ", norm_text(title))) and re.search(r"\b" + re.escape(b) + r"\b", re.sub(r"[^a-z0-9 ]+", " ", norm_text(part[1]))):
            title = title + " " + part[1]                       # "Mostaza Clasica - Hacienda Gourmet x 380 g": the brand stands after the dash
        L = words(title, set(b.split()))
        if len(L) >= 1:
            by_brand[b].append((src, sku, title, link, imgs or [], ing, L, sizes(name)))
    stats = {"pages_with_brand": sum(map(len, by_brand.values())), "matched": 0}
    cur.execute("select ean, name, brand from cpdb.products where name is not null")
    prods = cur.fetchall()
    by_b, by_w = defaultdict(list), defaultdict(list)          # one pass instead of one query per brand
    for i, (ean, pname, pb) in enumerate(prods):
        if pb:
            by_b[re.sub(r"[^a-z0-9 ]+", " ", norm_text(pb)).strip()].append(i)
        for w in set(re.findall(r"[a-z0-9]+", norm_text(pname))):
            by_w[w].append(i)
    for b, pgs in by_brand.items():
        first = b.split()[0]
        idx = set(by_b.get(b, [])) | {i for i in by_w.get(first, []) if re.search(r"\b" + re.escape(b) + r"\b", re.sub(r"[^a-z0-9 ]+", " ", norm_text(prods[i][1])))}
        best = {}
        for ean, pname in [prods[i][:2] for i in idx]:
            P = words(pname, set(b.split()))
            cands = [pg for pg in pgs if (pg[6] - {"entero", "entera", "tradicional", "clasico", "clasica"}) <= P
                     and len(pg[6] & P) >= 0.5 * len(P)          # the page must describe most of the product, not one word of it
                     and (P & VARIANT) <= (pg[6] & VARIANT)
                     and not process_conflict(pname, pg[2], pg[5])
                     and {w for w in P if w[:1] == "n" and w[1:].isdigit()} <= pg[6]]
            if not cands:
                continue
            top = max(len(c[6]) for c in cands)
            tops = [c for c in cands if len(c[6]) == top]
            if len(tops) > 1:          # same line in several pack sizes: prefer the page with this product's size
                ps = sizes(pname)
                same = [c for c in tops if ps and c[7] & ps]
                if len(same) == 1:
                    tops = same
                elif len({frozenset(c[6]) for c in tops}) == 1:   # identical line words -> same recipe, any size will do
                    tops = sorted(tops, key=lambda c: (not c[5], -len(c[4])))[:1]
            if len(tops) == 1:
                best[ean] = (pname, tops[0])
        per_page = defaultdict(int)
        for ean, (pname, pg) in best.items():
            per_page[pg[1]] += 1
        # one page spread over many products = too generic (e.g. 'Naranja tangelo' -> 12 products): drop it
        best = {e: v for e, v in best.items() if per_page[v[1][1]] <= 6}
        for ean, (pname, (src, sku, title, link, imgs, ing, L, S)) in best.items():
            ps = sizes(pname)
            same_size = not S or not ps or bool(S & ps)
            tables = [u for u in imgs if re.search(r"tabla|nutri|label|etiqueta|ingred|back|reverso", u, re.I)]
            main = [u for u in imgs if u not in tables and not re.search(r"favicon|logo|receta|fondo|sello|banner|icon", u, re.I)]
            # nutrition tables are per size on some sites: keep them only when sizes agree; ingredients/photos always
            images = main[:2] + (tables[:6] if same_size else []) + main[2:6]
            stats["matched"] += 1
            if stats["matched"] <= 20 or (DRY and stats["matched"] % 40 == 0):
                print(f"  [{src}] {ean} {pname!r} <- {title!r} imgs={len(images)} ing={bool(ing)}", flush=True)
            if DRY:
                continue
            specs = {"ingredients_text": ing, "matched_line": title, "matched_by": "name_match_all", "page_source": src}
            cur.execute("""INSERT INTO cpdb.listings (source, source_sku_id, source_product_id, ean, name, brand, categories, link, images,
                             description, specs, price_cop, seller, crawled_at)
                           VALUES (%s,%s,%s,%s,%s,%s,'{}',%s,%s,NULL,%s,NULL,%s,now())
                           ON CONFLICT (source, source_sku_id) DO UPDATE SET ean=EXCLUDED.ean, images=EXCLUDED.images, specs=EXCLUDED.specs, crawled_at=now()""",
                        (src, f"{sku}#{ean}", sku, ean, title, b.title(), link, images, json.dumps(specs, ensure_ascii=False), src))
            got = clean_list(ing) if ing and len(ing) >= 15 else None
            if got:
                cur.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NULL", (got[:4000], ean))
                if cur.rowcount:
                    stats["lists stored"] = stats.get("lists stored", 0) + 1
                    cur.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,NULL,%s,%s,'name_match')", (ean, got[:4000], src))
    print(json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
