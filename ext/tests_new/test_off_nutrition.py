import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import off_nutrition as O

N = lambda **k: {a.replace("_", "-"): dict(value=v, unit=u) for a, (v, u) in k.items()}


def test_units_and_salt():
    t = O.typed({"nutrients": {**N(fat=(8, "g"), sodium=(135, "mg"), trans_fat=(120, "mg")), "energy-kcal": {"value": 162, "unit": "kcal"}}})
    assert t == {"fat_g": 8.0, "sodium_mg": 135.0, "trans_fat_g": 0.12, "energy_kcal": 162.0}
    assert O.typed({"nutrients": N(salt=(0.25, "g"))}) == {"sodium_mg": 100.0}
    assert O.typed({"nutrients": N(sodium=(0.1, "g"), salt=(9, "g"))}) == {"sodium_mg": 100.0}


def test_estimates_computed_and_limits_are_ignored():
    assert O.typed({"nutrients": {"fat": {"value": 5, "unit": "g", "modifier": "~"}, "sugars": {"value": 0.5, "unit": "g", "modifier": "<"}, "sodium": {"value_computed": 0.1, "unit": "g"}}}) == {}
    s = {"per": "100g", "source": "estimate", "nutrients": N(fat=(1, "g"), sugars=(1, "g"), proteins=(1, "g"))}
    assert O.columns({"nutrition": {"input_sets": [s]}}) is None
    assert O.columns({"nutrition": {"input_sets": [dict(s, source="packaging", preparation="prepared")]}}) is None


def test_columns_and_conflict():
    n = N(fat=(10, "g"), sugars=(20, "g"), proteins=(5, "g"), carbohydrates=(50, "g"))
    half = N(fat=(5, "g"), sugars=(10, "g"), proteins=(2.5, "g"), carbohydrates=(25, "g"))
    p = lambda b: {"nutrition": {"input_sets": [{"per": "100g", "source": "packaging", "preparation": "as_sold", "nutrients": n}, {"per": "serving", "per_quantity": 50, "per_unit": "g", "source": "packaging", "nutrients": b}]}}
    r = O.columns(p(half))
    assert r["serving_g"] == 50 and r["basis"] == "100g" and not O.conflict(r)
    assert O.conflict(O.columns(p(n)))


def test_wrong_product():
    r = lambda e, n, b="": {"ean": e, "name": n, "brand": b}
    assert O.wrong_product(r("24043434", "Thunfisch Dose"), "ALCACHOFA X KG", None)
    assert O.wrong_product(r("7702535021729", "Coca cola sin azucar"), "Gaseosa Coca Cola Lata X 330 Ml", "Coca Cola")
    assert O.wrong_product(r("3222474768829", "Huile de tournesol"), "Chocolate blanco", "x")
    assert O.wrong_product(r("7702025142460", "Tosh Galletas de Arroz"), "Galletas TOSH arroz", None) is None
    assert O.wrong_product(r("3222477001992", "Confiture de cerises", "Casino"), "Mermelada CASINO (370 gr)", "CASINO") is None


def test_type_range():
    R = {"chocolatina": [450, 590]}
    assert O.outside_type({"per_100": {"energy_kcal": 250}}, "chocolatina", R)
    assert O.outside_type({"per_100": {"energy_kcal": 540}}, "chocolatina", R) is None
    assert O.outside_type({"per_100": {"energy_kcal": 540}}, "otro", R) == "type unknown"


def test_label_photos():
    p = {"code": "3222471110478", "lang": "fr", "images": {"selected": {"nutrition": {"fr": {"rev": "12"}}}, "ingredients_es": {"rev": 3, "imgid": "4", "angle": 90}, "1": {}}}
    assert O.label_photos(p) == {"nutrition": "https://images.openfoodfacts.org/images/products/322/247/111/0478/nutrition_fr.12.full.jpg",
                                 "ingredients": "https://images.openfoodfacts.org/images/products/322/247/111/0478/ingredients_es.3.full.jpg", "ingredients_aws": ["https://openfoodfacts-images.s3.eu-west-3.amazonaws.com/data/322/247/111/0478/4.jpg", 90]}
    assert O.label_photos({"code": "1", "images": None}) == {}


def test_contradicted():
    t = {"per_100": {"energy_kcal": 250, "fat_g": 12, "protein_g": 2}}
    assert O.contradicted(t, [{"match": "yes", "per_100": {"energy_kcal": 495, "fat_g": 23.3, "protein_g": 2}}]) == "label numbers differ"
    assert O.contradicted(t, [{"match": "no"}]) and O.contradicted(t, []) is None
    assert O.contradicted(t, [{"match": "yes", "per_100": {"energy_kcal": 252, "fat_g": 12}}]) is None
