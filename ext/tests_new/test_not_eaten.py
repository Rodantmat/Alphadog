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
