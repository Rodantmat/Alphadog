import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nutrition_sanity import sanitize_per100 as S


def test_kcal100_placeholder_recomputed():
    n, r = S({"energy_kcal": 100, "fat_g": 2.9, "protein_g": 8.3, "carbohydrates_g": 4.5}, "Yogurt griego natural")
    assert n["energy_kcal"] == 77 and r == ["kcal100_recomputed"]


def test_kcal100_consistent_kept():
    n, r = S({"energy_kcal": 100, "fat_g": 1, "protein_g": 5, "carbohydrates_g": 17}, "Compota")
    assert n["energy_kcal"] == 100 and not r


def test_kcal100_zero_macros():
    n, r = S({"energy_kcal": 100, "fat_g": 0, "protein_g": 0, "carbohydrates_g": 0}, "Te verde")
    assert n["energy_kcal"] == 0
    n, r = S({"energy_kcal": 100, "fat_g": 0, "protein_g": 0, "carbohydrates_g": 0}, "Producto raro")
    assert "energy_kcal" not in n and r == ["kcal100_zero_macros_null"]
    n, r = S({"energy_kcal": 100, "fat_g": 3}, "x")
    assert "energy_kcal" not in n


def test_kj_in_kcal():
    n, r = S({"energy_kcal": 1240, "fat_g": 5, "protein_g": 8, "carbohydrates_g": 58}, "x")
    assert n["energy_kcal"] == 296 and r == ["kj_typed_in_kcal_converted"]
    n, r = S({"energy_kcal": 1240, "fat_g": 1, "protein_g": 1, "carbohydrates_g": 1}, "x")
    assert "energy_kcal" not in n


def test_impossible_values():
    n, r = S({"fat_g": 106, "protein_g": 74.4, "carbohydrates_g": 0, "sodium_mg": 563000}, "Queso")
    assert "fat_g" not in n and "sodium_mg" not in n
    n, r = S({"sodium_mg": 13000, "fat_g": 7.3, "protein_g": 13, "carbohydrates_g": 68, "energy_kcal": 377}, "Avena Quaker")
    assert "sodium_mg" not in n
    n, r = S({"sodium_mg": 19000, "fat_g": 0}, "Tajin Clasico")      # seasoning keeps a high sodium
    assert n["sodium_mg"] == 19000
    n, r = S({"sodium_mg": 1108}, "Leche entera Alpina")
    assert "sodium_mg" not in n
    n, r = S({"sodium_mg": 1121}, "Snack Alpina holandes deshidratado")
    assert n["sodium_mg"] == 1121


def test_snack_per_serving_converted():
    src = {"energy_kcal": 100, "fat_g": 7.9, "protein_g": 1.5, "carbohydrates_g": 14, "sodium_mg": 129}
    n, r = S(src, "Papas fritas Margarita Receta Clasica", serving_g=25)
    assert r[0] == "per_serving_under_per_100" and 480 <= n["energy_kcal"] <= 560
    assert n["sodium_mg"] == 516.0
    # a real low-density product with the same serving is left alone
    n, r = S({"energy_kcal": 70, "fat_g": 2, "protein_g": 1, "carbohydrates_g": 11}, "Rosquillas snack", serving_g=25)
    assert "per_serving_under_per_100" not in r or n["energy_kcal"] > 300


def test_milk_per_serving_converted():
    n, r = S({"energy_kcal": 100, "fat_g": 6.4, "protein_g": 6.5, "carbohydrates_g": 4.8, "sodium_mg": 115},
             "Leche Entera Colanta x 1000 ml", serving_g=200, serving_unit="ml", is_liquid=True)
    assert "milk_per_serving_to_100" in r and n["fat_g"] == 3.2 and n["carbohydrates_g"] == 4.8 and n["energy_kcal"] == 61


def test_drink_sugar_zero_but_kcal():
    n, r = S({"energy_kcal": 44, "sugars_g": 0, "added_sugars_g": 11, "carbohydrates_g": 11, "fat_g": 0, "protein_g": 0},
             "Gaseosa Coca Cola 600 ml", is_liquid=True)
    assert n["sugars_g"] == 11 and r == ["drink_sugar_from_carbs"]
    n, r = S({"energy_kcal": 44, "sugars_g": 0, "fat_g": 0, "protein_g": 0}, "Gaseosa X", is_liquid=True)
    assert "sugars_g" not in n
