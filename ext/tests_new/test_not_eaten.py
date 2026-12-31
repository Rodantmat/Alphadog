import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import flags as F


@pytest.mark.parametrize("n,d", [
    ("ACEITE CORPORAL KALUx1000ml NARANJA", "personal_care"), ("Carga Mach 3 Gillette Simples", "personal_care"),
    ("Pasta de Dente Infantil Colgate Smiles", "personal_care"), ("Oral B Cepillo 123 Mediano x 1 Und.", "personal_care"),
    ("Espuma De Afeitar GILLETTE Sensitive Piel Sensible (56  gr)", "personal_care"), ("Toalla de Manos Glaceado 40x65cm 350gr Café", "other"),
    ("Servilletas FAVORITA cafetería x100 unds", "other")])
def test_not_food(n, d):
    assert F.domain_of({"name": n, "category": "Alimentos", "nutrition": {"kcal": 1}}) == d


@pytest.mark.parametrize("n", ["Dulce TOOTH BRUSH cepillo de dientes x13 g", "DULCE CEPILLO DE DIENTES *24", "Pan Beiruth árabe servilleta x 5 und x 400g",
                               "Miel de Abejas Panal El Mana x 510 ml", "Aceite de Coco extra virgen 500 ml"])
def test_food_stays(n):
    assert F.domain_of({"name": n, "category": "Alimentos", "nutrition": {"kcal": 1}}) == "food"


@pytest.mark.parametrize("n,d", [
    ("Bolsa de Agua Caliente 1 Litro - First", "other"), ("Escritorio Estelar Plus, Café Claro y Blanco", "other"), ("Chupo De Frutas 3P Violeta", "other"),
    ("Molde para Chocolate Cuernos de Unicornio X 15 Cavidades BWB", "other"), ("Cafetera moka 2 tazas – 100 ml", "other"), ("Aceite De Naranja Reductor 250 Ml Athos", "personal_care"),
    ("TRATAMIENTO CAPILAR PROKPILx40g CHOCOLATE", "personal_care"), ("Aceite Para Bebe De Calendula Valentina 60Ml", "personal_care"),
    ("Pan Olimpica Integral Molde 540 G", "food"), ("Agua Cristal bolsa 6 L", "food"), ("Aceite de Coco extra virgen 500 ml", "food"), ("Chupo chups fresa 12 g", "food"),
    ("JUGOSO AL SARTEN MAGGI AJO CEBOLLA 23.4G UND", "food"), ("Barquillo PIAZZA x10und + termo (117 gr)", "food")])
def test_objects_are_not_food(n, d):
    assert F.domain_of({"name": n, "category": "Alimentos"}) == d
