import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fithub_match as f
import fithub_render as r

PAGE = "Descubre\nIngredientes\nVinagre, semillas de mostaza.\nInformación nutricional\nTamaño de la porción: 1 porción (10 g)\nPor 100g\nPor porción\nCalorías (Kcal)\n130\n13\nGrasa total\n7 g\n0.7 g\nGrasa saturada\n-\n-\nSodio\n-\n-\nProteína\n8 g\n0.8 g\nNot a significant source of Saturated fat, Sodium\nCalorías\n13.00 Kcal\nSodio\n0.00 mg\nOpciones similares\nMostaza Tipo Dijon"


def test_page_text():
    d = r.read(PAGE)
    assert d["ingredients_text"] == "Vinagre, semillas de mostaza." and "Opciones" not in d["nutrition_text"]
    t = f.table(d["nutrition_text"])
    assert t["per_100"] == {"energy_kcal": 130.0, "fat_g": 7.0, "protein_g": 8.0}   # '-' is never turned into 0 here
    assert t["serving_g"] == 10 and t["basis"] == "100g" and t["not_significant"].startswith("Not a significant")
    assert r.read("La página que buscas no se encuentra disponible") is None


def test_titles():
    assert f.split_title("Mostaza Clásica - Hacienda Gourmet x 380 g | Fithub - Supermercado Saludable")[:2] == ("Mostaza Clásica", "Hacienda Gourmet")
    assert f.split_title("Salsa Cilantro Gourmet – Piscú x 230g")[:2] == ("Salsa Cilantro Gourmet", "Piscú")
    assert f.split_title("Monk Fruit- Alulosa Sweet Swap - Huula Peach x 200 g")[1] == "Huula Peach"


def test_only_the_same_words_match():
    L = f.line
    assert L("Mostaza Hacienda Gourmet Clásica 380g", "Hacienda Gourmet") == L("Mostaza Clásica", "Hacienda Gourmet")
    assert L("Mostaza Hacienda Gourmet Hierbas 380g", "Hacienda Gourmet") != L("Mostaza Clásica", "Hacienda Gourmet")
    assert L("Yogurt Griego Natural San Martin 150g", "San Martín") != L("Yogurt Griego Vainilla", "San Martín")
    assert L("Salsa Tomate Sin Azucar Oz", "Oz") != L("Salsa Tomate", "Oz")


def test_with_and_without_are_two_products():
    assert f.line("Yogurt Griego sin Stevia", "Fithub") != f.line("Yogur griego c/stevia", "Fithub")
    assert f.line("Arepas de yuca con queso", "Joyfuds") != f.line("Arepas de Yuca sin Queso", "JoyFuds")
    assert f.line("Ghee s/sal", "Fithub") == f.line("Ghee sin Sal", "Fithub")


def test_list_must_contain_the_food_in_the_name():
    assert not f.fits("Salchicha Pietrán Veggie", "Marañón, Azucar, Glucosa, Panela pulverizada")
    assert not f.fits("FILETE TILAPIA ANTILLANA", "Pescado (corvina).")
    assert not f.fits("Marañones Monterojo Creme Brulee", "Harina de trigo, grasa vegetal, leche")
    assert f.fits("Yogurt Griego sin Stevia", "Leche descremada, fermentos lácticos") and f.fits("Granola Cocoa", "Avena, cacao")
    assert not f.fits("Leche Deslactosada Alpina", "Leche parcialmente descremada, Lactosa, Vitamina A") and f.fits("Leche Deslactosada Alpina", "Leche, enzima (lactasa)")
    assert not f.fits("Mini Galletas Chocolate UAU", "Agua carbonatada, cacao") and not f.fits("Yogurt griego surtido", "Leche, cultivos")
