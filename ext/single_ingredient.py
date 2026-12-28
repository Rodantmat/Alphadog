"""Foods with ONE ingredient (coffee, panela, rice, beans, salt, sugar, honey...). The list gates want commas and three known
words, so a correct 'INGREDIENTES: Jugo de caña' was rejected. Strict: the clause right after the heading must be exactly a known
single ingredient AND the product's own name must be that kind of food AND not a mix/flavoured variant.
Library: single(text, name) -> clean text or None.   Job: python single_ingredient.py [--apply] (stored reads, no downloads)"""
import json, os, re, sys, unicodedata

CUT = re.compile(r"\b(registro|reg\.?\s*san|invima|rsa|nso|carrera|cra|calle|cll|producid|elaborad|fabricad|empacad|distribuid|importad|peso|contenido|cont|conserv|mantener|almacen|consum|lote|vence|industria|hecho en|producto|modo|prepar|informaci|tamano|puede contener|contiene|libre de|sin)\b|[.;:|]", re.I)
Q = r"(?:100\s*%\s*)?(?:puro|pura|natural|organic[oa]|seleccionad[oa]s?)?\s*"
KINDS = [   # (what the product name must say, what the ingredient clause must be, what the name must not say)
    (r"\bcafe\b", Q + r"cafe(?: puro| natural| organico| tostado| en grano| molido| y| 100\s*%| colombiano| excelso| de origen| liofilizado| soluble| instantaneo| arabica| especial| suave| de colombia| medio)*", r"leche|capuch|capuc|mocca|moka|latte|vainilla|saboriz|crema|chocolate|caramel|bebida|galleta|helado|dulce|licor|3 en 1|2 en 1|torrado|torrefacto|panela|azucar"),
    (r"\bpanela\b", Q + r"(?:jugo de cana(?: de azucar| panelera)?(?: deshidratado| evaporado| concentrado)?|panela(?: organica| pulverizada| granulada| en polvo)?)", r"limon|jengibre|sabor|canela|agua|bebida|te\b|maracuya|instant|cubos? de|aromat|queso|arequipe|cafe"),
    (r"\barroz\b", Q + r"arroz(?: blanco| integral| pulido| excelso| de grano largo| entero| largo)*", r"leche|cereal|galleta|snack|soya|harina|bebida|fideo|vitamin|fortif|sabor|pollo|preparad|coco|crispi|paella|mezcla|\by\b|con\b"),
    (r"\b(?:frijol|frijoles|frisol|lentejas?|garbanzos?|arvejas?|blanquillo|caraota|habas?)\b", Q + r"(?:grano seco|granos? secos?|(?:frijol(?:es)?|frisol|lentejas?|garbanzos?|arvejas?|caraotas?|habas?)(?: seco| secos| secas?| entera| verdes?| rojos?| negros?| cargamanto| bola roja| nima| calima| blancos?| partida)*)", r"lata|salsa|preparad|guisad|antioquen|tocino|cocid|agua|enlatad|precocid|sabor|mezcla|sopa|crema|con\b|harina|snack|pasta"),
    (r"\bmiel\b", Q + r"miel(?: pura)?(?: de abejas?)?(?: pura| 100\s*%| natural)*", r"mostaza|galleta|cereal|sabor|shampoo|jabon|propoleo|limon|jengibre|avena|yogur|con\b|dulce|caramelo|agave|maiz|\by\b"),
    (r"\bavena\b", Q + r"(?:avena|hojuelas de avena|avena en hojuelas)(?: integral| entera| en hojuelas| molida| laminada| precocida)*", r"bebida|leche|alpina|sabor|vainilla|canela|galleta|instantan|fortif|vitamin|barra|granola|polvo para|shampoo|jabon|crema|con\b|\by\b"),
    (r"\baceite\b.*\boliva\b", Q + r"aceite de oliva(?: extra)?(?: virgen| extra virgen| extravirgen)*", r"mezcla|atun|sardina|girasol|canola|soya|ajo|albahaca|trufa|sabor|jabon|crema|con\b|en aceite|\by\b"),
    (r"\bajonjoli\b|\bsesamo\b|\bchia\b|\blinaza\b|\bquinua\b|\bquinoa\b", Q + r"(?:semillas? de )?(?:ajonjoli|sesamo|chia|linaza|quinua|quinoa)(?: natural| entera| molida| blanca?| tostad[oa]| en grano| real)*", r"galleta|barra|mezcla|pan\b|snack|bebida|aceite|salsa|con\b|\by\b|sabor|tostada|granola|cereal"),
]


def plain(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def single(text, name):
    """text = what follows the INGREDIENTES heading."""
    raw = " ".join(str(text or "").split())
    raw = re.sub(r"^\W*(ingredientes?|ingredients?)\W*", "", raw, flags=re.I)
    if not raw or not name:
        return None
    head = raw[:90]
    m = CUT.search(unicodedata.normalize("NFKD", head).encode("ascii", "ignore").decode())
    clause = head[: m.start()].strip(" ,-*") if m else head.strip(" ,-*")
    if m is None and len(raw) > 90 or "," in clause or not 3 <= len(clause) <= 60:
        return None
    c, n = re.sub(r"\s+", " ", plain(clause)), plain(name)
    for need, is_, no in KINDS:
        if re.search(need, n) and not re.search(no, n) and re.fullmatch(is_, c.strip()):
            return clause[0].upper() + clause[1:]
    return None


def main():
    import psycopg
    apply_ = "--apply" in sys.argv
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = con.execute(r"""select r.ean, p.name, coalesce(r.result->'v6'->>'ing_rejected', r.result->>'ingredients',
               substring(r.result->>'ocr_text' from '(?i)ingredientes?\s*:?\s*(.{3,200})'))
        from cpdb.label_reads r join cpdb.products p using (ean) join cpdb.product_flags f using (ean)
        where p.ingredients is null and f.domain = 'food' and r.result->>'gate' is null and (r.result->>'barcode_mismatch') is distinct from 'true'
          and (r.result->'v6' ? 'ing_rejected' or r.result ? 'ingredients' or r.result->>'ocr_text' ~* 'ingredientes?')""").fetchall()
    got = {}
    for ean, name, t in rows:
        s = single(t, name)
        if s:
            got.setdefault(ean, (name, s))
    print("SINGLE", "APPLY" if apply_ else "DRY", json.dumps({"reads": len(rows), "products": len(got)}), flush=True)
    for e, v in list(got.items())[:40]:
        print("  ONE", e, v, flush=True)
    if apply_:
        for e, (_, s) in got.items():
            con.execute("update cpdb.products set ingredients = %s, updated_at = now() where ean = %s and ingredients is null", (s, e))
        print("APPLIED", flush=True)


if __name__ == "__main__":
    main()
