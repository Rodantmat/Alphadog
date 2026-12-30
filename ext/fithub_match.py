"""Fithub pages ("Mostaza Clasica - Hacienda Gourmet x 380 g") carry the list and the table per 100 g but no barcode.
Finds the barcode by strict words: same brand AND exactly the same product words (type, flavour, variant) after stop words;
a different word on either side is another product. name_match_all.py lost these titles: it cut everything after the dash, the brand.
Writes reader-style rows for vision_apply.py, so the usual gates decide.
  python ext/fithub_match.py <out.jsonl> [--show N]     (DATABASE_URL, reads only)"""
import collections, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
_a, sys.argv = sys.argv, sys.argv[:1]
from name_match_all import norm_text, sizes, words  # noqa: E402
sys.argv = _a
from match_guards import process_conflict  # noqa: E402

SYN = {"yogurt": "yogur", "yoghurt": "yogur", "cream": "crema", "chocolat": "chocolate", "cookie": "galleta", "bar": "barra", "strawberry": "fresa", "vanilla": "vainilla",
       "peanut": "mani", "sin_azucar_anadida": "sin_azucar", "stevia": "stevia", "proteina": "protein", "yogures": "yogur", "bio": "organico", "organica": "organico", "integrale": "integral"}
FILL = {"gluten", "free", "libre", "pack", "display", "doypack", "bote", "vidrio", "plastico", "importado", "nuevo", "promo", "bebida"}   # says nothing about the recipe on its own
ROW = {"calorías (kcal)": "energy_kcal", "grasa total": "fat_g", "grasa saturada": "saturated_fat_g", "grasa trans": "trans_fat_g", "carbohidratos totales": "carbohydrates_g",
       "fibra dietaria": "fiber_g", "azúcares totales": "sugars_g", "azúcares añadidos": "added_sugars_g", "proteína": "protein_g", "sodio": "sodium_mg"}


# a food named in the title has to be in the list (the shop pasted a cashew list on a veggie sausage, "corvina" on tilapia, biscuits on cashews)
MUST = {r"tilapia": r"tilapia", r"salmon": r"salmon", r"\batun": r"atun", r"trucha": r"trucha", r"camaron": r"camaron", r"maranon": r"maranon|cashew|anacardo", r"almendra": r"almendra|almond", r"pistacho": r"pistacho",
        r"\bmani\b": r"\bmani\b|cacahuate|peanut", r"avellana": r"avellana", r"\bcoco\b": r"\bcoco", r"\bavena": r"avena", r"\byuca": r"yuca|tapioca", r"platan|patacon": r"platano", r"\barroz": r"arroz", r"quin[uo]a": r"quin[uo]", r"\bmaiz|choclo|crispeta|nacho": r"maiz|\bmasa|maran|almendr|yuca",
        r"lenteja": r"lenteja", r"garbanzo|hummus": r"garbanzo", r"chia": r"chia", r"linaza": r"linaza", r"\bpapas?\b": r"papa|patata", r"salchicha|jamon|hamburguesa|chorizo|mortadela|tocineta": r"carne|cerdo|pollo|pavo|res\b|soya|soja|proteina|lenteja|garbanzo|frijol|champin",
        r"yogur|kefir|kumis|\bqueso|quesito|mozzarella|parmesano": r"leche|milk|suero|coco|almendra|maranon|lacteo|queso", r"chocolat|cacao|cocoa": r"cacao|cocoa|chocolate", r"\bcafe\b": r"cafe", r"huevo": r"huevo"}


def fits(name, ing):
    from listing_ingredients_job import fold
    n, i = fold(re.sub(r"sabor (?:a )?\w+", " ", name)), fold(ing or "")
    if re.search(r"ingredientes\s*:", i) or re.search(r"surtid", n) or re.search(r"deslactosad", n) and re.search(r"\blactosa", i) and "lactasa" not in i or re.search(r"gallet", n) and not re.search(r"harina|avena|almendra|arroz|trigo|sagu|maiz|yuca|coco", i):
        return False
    return all(re.search(v, i) for k, v in MUST.items() if re.search(k, n))


def split_title(name):
    """-> (product words, brand, size text)"""
    t = re.sub(r"\s*\|\s*Fithub.*$", "", name or "").strip()
    m = re.match(r"(.+)\s*[-–—]\s+(.+?)\s*[xX]\s*(\d.*)$", t) or re.match(r"(.+?)\s+[-–—]\s*(.+?)()$", t)
    return (m.group(1).strip(" -–—"), m.group(2).strip(), m.group(3)) if m else (None, None, None)


def line(text, brand):
    b = set(re.findall(r"[a-z]+", norm_text(brand)))
    w = {SYN.get(x, x) for x in words(re.sub(r"['’`]", "", text or ""), b)}
    return frozenset(w - {SYN.get(x, x) for x in b} - {x.rstrip("s") for x in b} - FILL)


def squeeze(t):
    return re.sub(r"[^a-z0-9]", "", norm_text(t))


def table(txt):
    """'Por 100g / Por porción' columns -> (per_100, per_serving, serving_g, unit, basis, footnote). '-' is left out: only the label's own footnote makes it 0."""
    L = [x.strip() for x in (txt or "").splitlines() if x.strip()]
    if not any(re.fullmatch(r"Por 100\s?(g|ml)", x, re.I) for x in L):
        return None
    unit = "ml" if any(re.fullmatch(r"Por 100\s?ml", x, re.I) for x in L) else "g"
    h, ps = {}, {}
    for i, x in enumerate(L[:-2]):
        k = ROW.get(x.lower())
        if not k or k in h or k in ps:
            continue
        for d, v in ((h, L[i + 1]), (ps, L[i + 2])):
            m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(kcal|g|mg|mcg|μg)?", v, re.I)
            want = {"energy_kcal": (None, "kcal"), "sodium_mg": ("mg",)}.get(k, ("g",))
            if m and (m.group(2) or "").lower() in [(w or "") for w in want]:
                d[k] = float(m.group(1))
    s = re.search(r"Tama[nñ]o de la porci[oó]n:[^\n(]*\((\d+(?:[.,]\d+)?)\s*(g|ml)\)", txt)
    foot = next((x for x in L if re.match(r"(?i)not a significant source|no es (una )?fuente", x)), "")
    if "energy_kcal" not in h:
        return None
    return {"per_100": h, "per_serving": ps, "serving_g": float(s.group(1).replace(",", ".")) if s else None, "serving_unit": s.group(2).lower() if s else unit,
            "basis": "100" + unit, "not_significant": foot}


def main():
    import psycopg
    show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 25
    con = psycopg.connect(os.environ["DATABASE_URL"])
    pages = con.execute("SELECT name, link, specs->>'ingredients_text', specs->>'nutrition_text' FROM cpdb.listings WHERE source='fithub' AND coalesce(specs->>'matched_by','')='' "
                        "AND (specs->>'ingredients_text' IS NOT NULL OR specs->>'nutrition_text' IS NOT NULL)").fetchall()
    prods = con.execute("SELECT p.ean, p.name, coalesce(p.brand,''), coalesce(p.ingredients,'')='', cpdb.nut_missing(p.nutrition) FROM cpdb.products p WHERE p.name IS NOT NULL").fetchall()
    sq = [(squeeze(n) + "|" + squeeze(b)) for _, n, b, _, _ in prods]
    by = collections.defaultdict(list); st = collections.Counter(pages=len(pages))
    for name, link, ing, nut in pages:
        l, b, s = split_title(name)
        if b and len(squeeze(b)) >= 3 and l:
            by[squeeze(b)].append((l, b, name, link, ing, nut))
    out = []
    for q, pg in by.items():
        idx = [i for i, t in enumerate(sq) if q in t]
        for i in idx:
            ean, pname, pb, no_ing, no_nut = prods[i]
            want = line(pname, pg[0][1])
            hits = [p for p in pg if want and line(p[0], p[1]) == want and not process_conflict(pname, p[2])]
            if not hits:
                continue
            st["same product"] += 1; ps = sizes(pname)
            hits.sort(key=lambda p: (not (ps & sizes(p[2])), not p[5], p[3]))
            t = [table(p[5]) for p in hits]; full = [x for x in t if x]
            if len({x["per_100"]["energy_kcal"] for x in full}) > 1 and not (ps & sizes(hits[0][2])):
                st["pages disagree"] += 1; continue
            if not (no_ing or no_nut):
                st["already complete"] += 1
                if "--trust" in sys.argv:
                    old = con.execute("SELECT nutrition->'per_100', ingredients, nutrition->>'source' FROM cpdb.products WHERE ean=%s", (ean,)).fetchone(); x = t[0]
                    if x and old[0]:
                        g = lambda k: old[0].get(k); a, b = x["per_100"], {"energy_kcal": g("energy-kcal_100g"), "fat_g": g("fat_100g"), "carbohydrates_g": g("carbohydrates_100g"), "protein_g": g("proteins_100g"), "sodium_mg": (g("sodium_100g") or 0) * 1000}
                        bad = [k for k in b if b[k] is not None and abs(a.get(k, 0) - float(b[k])) > max(1.5 if k != "sodium_mg" else 15, .08 * float(b[k]))]
                        st["trust: " + ("same" if not bad else "one differs" if len(bad) == 1 else "differs")] += 1
                        if bad: print("TRUST", ean, pname[:40], old[2], hits[0][2][:40], {k: (a.get(k), b[k]) for k in bad}, flush=True)
                    if hits[0][4] and old[1]:
                        from listing_ingredients_job import similar
                        z = similar(hits[0][4], old[1]); st["list: " + ("same" if z >= .7 else "close" if z >= .45 else "differs")] += 1
                        if z < .45: print("LISTDIFF", ean, pname[:40], "| FH", hits[0][4][:150], "| HAVE", old[1][:150], flush=True)
                continue
            p, x = hits[0], t[0] or {}
            na = x.get("per_100", {}).get("sodium_mg")
            if na is not None and 0 < na < 1 or x and x["per_100"].get("trans_fat_g", 0) > max(0.0, x["per_100"].get("fat_g", 0) - x["per_100"].get("saturated_fat_g", 0)) + .5:
                st["typing error in the table"] += 1; x = {}   # grams typed as milligrams
            r = {"ean": ean, "urls": [p[3]], "match": "yes", "src": "store-page:fithub", "ingredients": p[4] if p[4] and fits(pname, p[4]) and not re.search(r"(?i)debe consumirse|ha sido desarrollada|es una? (?:leche|bebida|producto)|se recomienda", p[4]) else None, "note": "", **x}
            out.append(r); st["needs data"] += 1; st["with table"] += bool(x); st["with list"] += bool(r["ingredients"]); st["list does not fit"] += bool(p[4]) and not r["ingredients"]
            if len(out) <= show or len(out) % 25 == 0:
                if p[4] and not r["ingredients"]: print("NOFIT", pname, "|", p[4][:90], flush=True)
                print("PAIR", ean, "|", pname, "|", pb, "<-", p[2], "|", x.get("per_100"), "|", (p[4] or "")[:80], flush=True)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in out)
    print("FM", dict(st))


if __name__ == "__main__":
    main()
