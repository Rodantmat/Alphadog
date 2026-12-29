"""Fresh fruit, vegetables and eggs without a nutrition table: reference values from USDA FoodData Central (SR Legacy 2018-04, public domain), per 100 g raw edible part.
Approved by the owner on 2026-12-29 for FRESH single foods only. Not a label: source 'usda_reference' + note. The name AND the one-item ingredient list must both
say the food, and any sign of processing (dried, jam, juice, canned, tea, spice) refuses it. Foods whose USDA row lacks a required value are not listed
(uchuva, lulo, yerbabuena, mangostino). Usage: python reference_foods.py [--apply]   Env: DATABASE_URL"""
import json, os, re, sys, unicodedata

import reference_staples as staples

K = ("energy_kcal", "protein_g", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "sodium_mg")
# word pattern -> (fdc_id, USDA name, values in the order of K; None = not given by USDA). First match wins.
FOODS = [
    (r"huevos? de codorniz", 172191, "Egg, quail, whole, fresh, raw", (158, 13.05, 11.09, 3.557, None, 0.41, 0, 0.4, 141)),
    (r"huevos?", 171287, "Egg, whole, raw, fresh", (143, 12.56, 9.51, 3.126, 0.038, 0.72, 0, 0.37, 142)),
    (r"manzanas?", 171688, "Apples, raw, with skin", (52, 0.26, 0.17, 0.028, 0, 13.81, 2.4, 10.39, 1)),
    (r"peras?", 169118, "Pears, raw", (57, 0.36, 0.14, 0.022, 0, 15.23, 3.1, 9.75, 1)),
    (r"mangos?", 169910, "Mangos, raw", (60, 0.82, 0.38, 0.092, 0, 14.98, 1.6, 13.66, 1)),
    (r"fresas?", 167762, "Strawberries, raw", (32, 0.67, 0.3, 0.015, 0, 7.68, 2.0, 4.89, 1)),
    (r"moras?", 173946, "Blackberries, raw", (43, 1.39, 0.49, 0.014, 0, 9.61, 5.3, 4.88, 1)),
    (r"frambuesas?", 167755, "Raspberries, raw", (52, 1.2, 0.65, 0.019, 0, 11.94, 6.5, 4.42, 1)),
    (r"arandanos?", 171711, "Blueberries, raw", (57, 0.74, 0.33, 0.028, 0, 14.49, 2.4, 9.96, 1)),
    (r"guanabanas?", 167761, "Soursop, raw", (66, 1.0, 0.3, 0.051, 0, 16.84, 3.3, 13.54, 14)),
    (r"mandarinas?", 169105, "Tangerines, (mandarin oranges), raw", (53, 0.81, 0.31, 0.039, 0, 13.34, 1.8, 10.58, 2)),
    (r"naranjas?", 169097, "Oranges, raw, all commercial varieties", (47, 0.94, 0.12, 0.015, 0, 11.75, 2.4, 9.35, 0)),
    (r"pinas?", 169124, "Pineapple, raw, all varieties", (50, 0.54, 0.12, 0.009, 0, 13.12, 1.4, 9.85, 1)),
    (r"papayas?", 169926, "Papayas, raw", (43, 0.47, 0.26, 0.081, 0, 10.82, 1.7, 7.82, 8)),
    (r"bananos?|bananes?", 173944, "Bananas, raw", (89, 1.09, 0.33, 0.112, 0, 22.84, 2.6, 12.23, 1)),
    (r"aguacates?", 171705, "Avocados, raw, all commercial varieties", (160, 2.0, 14.66, 2.126, 0, 8.53, 6.7, 0.66, 7)),
    (r"duraznos?", 169928, "Peaches, yellow, raw", (39, 0.91, 0.25, 0.019, 0, 9.54, 1.5, 8.39, 0)),
    (r"kiwis?", 168153, "Kiwifruit, green, raw", (61, 1.14, 0.52, 0.029, 0, 14.66, 3.0, 8.99, 3)),
    (r"sandias?|patillas?", 167765, "Watermelon, raw", (30, 0.61, 0.15, 0.016, 0, 7.55, 0.4, 6.2, 1)),
    (r"datil(?:es)?", 171726, "Dates, deglet noor", (282, 2.45, 0.39, 0.032, 0, 75.03, 8.0, 63.35, 2)),
    (r"espinacas?", 168462, "Spinach, raw", (23, 2.86, 0.39, 0.063, 0, 3.63, 2.2, 0.42, 79)),
    (r"apio", 169988, "Celery, raw", (14, 0.69, 0.17, 0.042, 0, 2.97, 1.6, 1.34, 80)),
    (r"kale", 168421, "Kale, raw", (35, 2.92, 1.49, 0.178, 0, 4.42, 4.1, 0.99, 53)),
    (r"lechugas? romana", 169247, "Lettuce, cos or romaine, raw", (17, 1.23, 0.3, 0.039, 0, 3.29, 2.1, 1.19, 8)),
    (r"lechugas? verde", 169249, "Lettuce, green leaf, raw", (15, 1.36, 0.15, 0.02, 0, 2.87, 1.3, 0.78, 28)),
    (r"zanahorias?", 170393, "Carrots, raw", (41, 0.93, 0.24, 0.032, 0, 9.58, 2.8, 4.74, 69)),
    (r"cebollas?", 170000, "Onions, raw", (40, 1.1, 0.1, 0.042, 0, 9.34, 1.7, 4.24, 4)),
    (r"tomates?", 170457, "Tomatoes, red, ripe, raw, year round average", (18, 0.88, 0.2, 0.028, 0, 3.89, 1.2, 2.63, 5)),
    (r"pepinos?(?: cohombro)?", 168409, "Cucumber, with peel, raw", (15, 0.65, 0.11, 0.037, 0, 3.63, 0.5, 1.67, 2)),
    (r"brocoli", 170379, "Broccoli, raw", (34, 2.82, 0.37, 0.114, 0, 6.64, 2.6, 1.7, 33)),
    (r"habichuelas?", 169961, "Beans, snap, green, raw", (31, 1.83, 0.22, 0.05, 0, 6.97, 2.7, 3.26, 6)),
    (r"cilantro", 169997, "Coriander (cilantro) leaves, raw", (23, 2.13, 0.52, 0.014, 0, 3.67, 2.8, 0.87, 46)),
    (r"perejil", 170416, "Parsley, fresh", (36, 2.97, 0.79, 0.132, 0, 6.33, 3.3, 0.85, 56)),
    (r"albahaca", 172232, "Basil, fresh", (23, 3.15, 0.64, 0.041, 0, 2.65, 1.6, 0.3, 4)),
    (r"champi\w+ portobellos?|portobellos?", 169255, "Mushrooms, portabella, raw", (22, 2.11, 0.35, 0.01, 0, 3.87, 1.3, 2.5, 9)),
    (r"champi\w+", 169251, "Mushrooms, white, raw", (22, 3.09, 0.34, 0.05, 0, 3.26, 1.0, 1.98, 5)),
]
# words that may stand beside the food in the ingredient list
PLAIN = r"(?:frescos?|frescas?|natural|naturales|organic[oa]s?|ecologic[oa]s?|roj[oa]s?|blanc[oa]s?|verdes?|jumbo|extra|mixtas?|baby|tiernas?|crespas?|crespo|lisas?|hidroponicas?|cabezona|y|de|fruta|enter[oa]s?|seleccionad[oa]s?|tajad[oa]s?|frecinettes|chonto|cohombro|portobello|codorniz|romana|100)"
PROCESSED = re.compile(r"deshidrat|\bsec[oa]s?\b|polvo|molid|granulad|mermelad|jugo|zumo|nectar|refresc|bebida|compota|pulpa congel|vinagre|aceite|salsa|enlatad|\blata\b|botella|pelad[oa]s|pasas?\b|chips|snack|croquet|francesa|precocid|cocid|asad|frit[oa]|liquid[oa]|clara|yema|dulce|almibar|caramel|chocolate|condiment|especia|infusi|aromatic|\bte\b|liofiliz|crujient|harina|almidon|helad|yogur|gelatina|torta|postre|picante|ahumad|encurtid|vinagreta|\bdha\b|selenio|omega|antiox|flavor house|one peace|frutos secos|badia|mccormick|el rey|\bmix\b(?! cebolla| paquete)|galleta|sabor|kit|adobad|sopa|crema|juguete|shampoo|jabon", re.I)
CAT_BAD = re.compile(r"condiment|especia|salsa|infusi|bebida|snack|frutos secos|beverage|vinagre|mermelad|aceite|helados", re.I)
CAT_OK_FROZEN = re.compile(r"congelad", re.I)


def plain(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", str(s or "").lower()).encode("ascii", "ignore").decode()).strip(" .,;:")


def match(name, ingredients, category=""):
    """-> (fdc_id, usda name, values) or None"""
    n, i, c = plain(name), plain(ingredients), plain(category)
    if not n or not i or PROCESSED.search(n) or PROCESSED.search(i) or (CAT_BAD.search(c) and not (CAT_OK_FROZEN.search(c) and "helados" not in c) and not re.search(r"\bdatiles\b", n)):
        return None
    for rx, fid, desc, vals in FOODS:
        m = re.search(rf"\b(?:{rx})\b", i)
        if not m:
            continue
        rest = re.sub(rf"\b(?:{rx})\b", " ", i)
        if re.sub(rf"\b{PLAIN}\b|[^a-z]", "", rest):
            return None                                            # something else is in the list
        if re.search(rf"\b(?:{rx})\b", n) and sum(bool(re.search(rf"\b(?:{r})\b", n)) for r, f, *_ in FOODS if f not in (fid, 169251, 171287)) == 0:
            return fid, desc, vals
        return None
    return None


def table(fid, desc, vals):
    return {"basis": "100g", "source": "usda_reference", "per_100": {k: v for k, v in zip(K, vals) if v is not None},
            "note": f"Valor de referencia, no es de la etiqueta. USDA FoodData Central (SR Legacy) {fid}: {desc}."}


def main():
    import psycopg
    apply = "--apply" in sys.argv
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = con.execute("""SELECT p.ean, p.name, p.ingredients, p.category, p.nutrition, cpdb.nut_missing(p.nutrition), coalesce(s.n_stores,0) FROM cpdb.products p JOIN cpdb.product_flags f USING (ean) LEFT JOIN cpdb.price_summary s USING (ean)
        WHERE f.domain='food' AND cpdb.nut_missing(p.nutrition)""").fetchall()
    n = wide = done = 0; by = {}
    for ean, name, ing, cat, nut, _, st in rows:
        got = match(name, ing, cat) if ing and len(ing) < 45 else None
        key = None if got else staples.match(plain(name), plain(ing), plain(cat))
        if not got and not key:
            continue
        got = got or staples.R[key]
        n += 1; wide += st >= 3
        by[got[1][:38]] = by.get(got[1][:38], 0) + 1
        print("REF", ean, st, (name or "")[:58], "||", (ing or "")[:40], "->", key or got[1][:34], "| had", json.dumps((nut or {}).get("per_100"))[:60] if nut else "none", flush=True)
        if apply:
            new = staples.table(key) if key else table(*got)
            assert not con.execute("SELECT cpdb.nut_missing(%s::jsonb)", (json.dumps(new),)).fetchone()[0], got
            with con.transaction():
                if con.execute("UPDATE cpdb.products SET nutrition=%s::jsonb, updated_at=now() WHERE ean=%s AND cpdb.nut_missing(nutrition)", (json.dumps(new, ensure_ascii=False), ean)).rowcount:
                    done += 1
                    con.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,'usda_reference',now())", (ean, json.dumps(nut) if nut is not None else None, json.dumps(new, ensure_ascii=False)))
    print("REF by", json.dumps(by), flush=True)
    print("REF total", n, "widely sold", wide, "written", done, flush=True)


if __name__ == "__main__":
    main()
