"""Fill EMPTY products.ingredients for cleaning products and pet food from store listing text already held (no network),
for the headings listing_ingredients_job.py does not read: "Componentes:" / "Composición:" (cleaning, usually a bullet
list) and pet "Composición" / "Ingredientes" glued to the list. Barcode listings only, never name-matched ones. Vague,
partial or actives-only lists are skipped; stores that contradict each other are skipped. Every write is logged with the
old value in cpdb.ingredients_fill_log.

  python ext/nonfood_composition_job.py [--dry]        (DATABASE_URL)
"""
import collections, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inci_parse import fold, html_to_text
from listing_ingredients_job import extract, similar

CLEAN = ("detergente", "lavaplatos", "ambientador", "limpiador", "suavizante", "blanqueador", "quitamanchas", "insecticida")
PET = ("mascota_perro", "mascota_gato")
HEAD = re.compile(r"(?i)\b(?:componentes|composici[oó]n|ingredientes)\s*:")
CHEM = re.compile(r"\b(agua|tensoactiv\w+|tensioactiv\w+|surfactante|hipoclorito|alcohol|cloruro|sulfato|carbonato|hidroxido|acido|"
                  r"silicona|solvente\w*|preservante|conservante|secuestrante|enzima\w*|\w+trina|benzoato|peroxido|amonio)\b")
VAGUE = re.compile(r"secundarios|entre otros|etc\b|recipiente|contenido en|polietileno|polipropileno|parafina|pabilo|\bactivos?\b")
PETFOOD = re.compile(r"\b(alimento|comida|snack|galletas?|croquetas?|concentrado|pate|premios?|treats?|adultos?|cachorros?|gatitos?|puppy|kitten)\b")
NOTFOOD = re.compile(r"\b(arena|shampoo|champu|jabon|spray|pipeta|collar|antipulgas|tabletas?|gotas|suspension|locion|juguete|suplemento|medicad)")


def clean_list(desc):
    """One component list after a heading -> "a, b, c" or None."""
    d = html.unescape(desc)
    out = []
    for m in HEAD.finditer(d):
        after = d[m.end():m.end() + 2500]
        ul = re.match(r"(?is)(?:\s|</?(?:strong|b|p|br|span)[^>]*>)*<ul[^>]*>(.*?)</ul>", after)
        if ul:
            items = [" ".join(re.sub(r"<[^>]+>", " ", x).split()).strip(" .;,") for x in re.findall(r"(?is)<li[^>]*>(.*?)</li>", ul.group(1))]
        else:
            first = next((l for l in html_to_text(after).split("\n") if l.strip(" :.-*")), "").strip(" :.-*")
            first = re.split(r"\.\s+(?=[A-ZÁÉÍÓÚ])", first)[0]
            items = [x.strip(" .;") for x in re.split(r",(?!\d)(?![^()]*\))|;| y (?=[a-z])", first)]
        items = [x for x in items if x]
        f = fold(", ".join(items))
        if (len(items) >= 3 and all(len(x) <= 90 and len(x.split()) <= 9 and ":" not in x for x in items)
                and len(CHEM.findall(f)) >= 2 and not VAGUE.search(f)):
            out.append(", ".join(items))
    return out[0] if out and len(set(out)) == 1 else None


def pet_list(desc):
    d = re.sub(r"(?:INGREDIENTES|Ingredientes|Composici[oó]n|COMPOSICI[OÓ]N)\s*:?\s*(?:</(?:strong|b)>)?\s*:?(?=\s*(?:<[^>]+>\s*)*[A-ZÁÉÍÓÚ][a-záéíóú ])",
               "\nIngredientes: ", html.unescape(desc))
    got, _ = extract(d)
    if got and len(got.split(",")) >= 5 and re.search(r"carne|pollo|pescado|harina|maiz|arroz|salmon|cerdo|cereal|caldo|proteina", fold(got)):
        return got
    return None


def main():
    import psycopg
    dry = "--dry" in sys.argv
    stats = collections.Counter()
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        rows = con.execute("""select l.ean, l.source, t.family, p.name, l.description from cpdb.listings l
            join cpdb.products p on p.ean = l.ean join cpdb.product_ptype t on t.ean = l.ean
            where t.family = any(%s) and coalesce(p.ingredients,'') = '' and coalesce(l.specs->>'matched_by','') = ''
              and l.description ~* '(componentes|composici|ingredientes)'""", (list(CLEAN + PET),)).fetchall()
        by = collections.defaultdict(list)
        for ean, src, fam, name, desc in rows:
            n = fold(name or "")
            if fam in PET:
                got = pet_list(desc) if PETFOOD.search(n) and not NOTFOOD.search(n) else None
            else:
                got = clean_list(desc)
            if got:
                by[ean].append((got, src, fam, name))
        for ean, c in sorted(by.items()):
            c.sort(key=lambda x: len(x[0]), reverse=True)
            if any(similar(c[0][0], x[0]) < 0.6 for x in c[1:]):
                stats["stores_disagree"] += 1
                continue
            text, src, fam, name = c[0]
            kind = "pet" if fam in PET else "clean"
            stats[kind] += 1
            if stats[kind] <= 40:
                print(kind.upper(), ean, src, (name or "")[:50], "||", text[:160], flush=True)
            if dry:
                continue
            old = con.execute("select ingredients from cpdb.products where ean=%s and coalesce(ingredients,'')='' for update", (ean,)).fetchone()
            if old:
                con.execute("update cpdb.products set ingredients=%s, updated_at=now() where ean=%s", (text[:3500], ean))
                con.execute("insert into cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) values (%s,%s,%s,%s,'composition')",
                            (ean, old[0], text[:3500], src))
    print("nonfood-composition: rows", len(rows), dict(stats), "dry" if dry else "applied", flush=True)


if __name__ == "__main__":
    main()
