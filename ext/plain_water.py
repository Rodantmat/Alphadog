"""Plain drinking water carries no table by law, so the app said 'Sin datos'. Water has no energy, sugar, fat or protein: store that.
Only names that are water plus a known water brand (or nothing else), with no flavour word, and a list that is empty or only water and gas.
Usage: python plain_water.py [--apply]     Env: DATABASE_URL. Logged in cpdb.nutrition_fill_log / ingredients_fill_log (source plain_water)."""
import json, os, re, sys, unicodedata

BRANDS = "brisa|cristal|manantial|exito|taeq|frescampo|carulla|tronest|mercacentro|olimpica|evian|perrier|genesis|glacial|inn|sol|ohra|omi|vida ?7|zalva|oasis|nacimiento|nashi|san jose|activos|super inter|tayrona|hatsu|cielo|tai|mercado"
NAME = re.compile(rf"^(?:agua|bolsa agua cristal|bolsa agua brisa) (?:potable |normal |natural |con gas |sin gas |mineral )*(?:{BRANDS})\b|^agua(?: potable)?(?: tratada)?(?: con gas| sin gas)?(?: x? ?\d+.{{0,14}})?$")
NOT = re.compile(r"coco|sabor|saboriz|tonic|limon|lima\b|manzana|maracuy|toron|naranja|mandarina|fresa|frut|pepino|menta|jengibre|h2o|aloe|sabila|rosas|panela|vitam|prote|electro|hidrat|alcalin|ph\b|micel|oxigen|suero|destil|esteril|cola\b|soda|mora|uva|sandia|pina|durazno|melocot|mango|jamaica|infus|energ|michel|perro|gato|vaso|termo|filtro|dispens|\+|&|combo|gratis|keratin|cleansing")
LIST = re.compile(r"^\W*(?:etiquetado:.*contiene ?: ?)?agua(?: (?:potable|natural|pura|de manantial|mineral|tratada|purificada|carbonatada|filtrada|con gas))*\W*(?:(?:y|,|con)? ?(?:gas carbonico|dioxido de carbono|gas|co2|ozono)(?: .{0,8})?)?\W*$")
TABLE = {"basis": "100ml", "source": "plain_water", "per_100": {k: 0 for k in ("energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "added_sugars_g", "protein_g", "sodium_mg")},
         "note": "agua sola: sin calorias ni nutrientes; el sodio natural es minimo"}


def plain(s):
    s = "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[()]", " ", s)).strip()


def is_water(name, ingredients):
    n = plain(name)
    return bool(NAME.search(n) and not NOT.search(n) and (not ingredients or LIST.match(plain(ingredients))))


def main():
    import psycopg
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = con.execute("""select p.ean, p.name, p.ingredients, p.nutrition from cpdb.products p join cpdb.product_flags f using (ean)
        where f.domain = 'food' and cpdb.nut_missing(p.nutrition) and p.name ~* 'agua'""").fetchall()
    hit = [r for r in rows if is_water(r[1], r[2])]
    print("WATER found", len(hit), [r[1] for r in hit][:30], flush=True)
    for ean, _, ing, old in hit if "--apply" in sys.argv else []:
        with con.transaction():
            con.execute("update cpdb.products set nutrition=%s::jsonb, ingredients=coalesce(ingredients,'Agua'), updated_at=now() where ean=%s", (json.dumps(TABLE), ean))
            con.execute("insert into cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) values (%s,%s::jsonb,%s::jsonb,'plain_water',now())", (ean, json.dumps(old) if old else None, json.dumps(TABLE)))
            if not ing:
                con.execute("insert into cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) values (%s,null,'Agua','plain_water','name',now())", (ean,))


if __name__ == "__main__":
    main()
