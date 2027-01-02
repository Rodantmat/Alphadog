import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import flags as F


@pytest.mark.parametrize("n,b", [("Alacena April, Wengue, para Ubicar Alimentos y Elementos de Cocina", "RTA Design"), ("Tocador Zaha, Chocolate, con Espejo y Un Cajón Organizador X2", "Virtual Muebles X2"),
                                 ("Despensa Belleria Una Puerta, Blanco", "Tuhome Furniture"), ("Combo Brisa, Incluye una Mesa y 4 Sillas Color Blanco y Café Claro", ""), ("CONGELADOR HORIZONTAL 95L NEGRO ELECTRO", "ELECTROLUX")])
def test_furniture(n, b):
    assert F.domain_of({"name": n, "brand": b, "category": "Alimentos y despensa"}) == "other"


@pytest.mark.parametrize("n", ["Chocolate de mesa Corona 500 g", "Sal de mesa Refisal x 1000 g", "Vino de mesa tinto 750 ml", "Café Libertario grano 340g", "Galletas de mueble dulce 200 g", "Queso mesa La Alacena 250 g"])
def test_food_stays(n):
    assert F.domain_of({"name": n, "brand": "", "category": "Alimentos y despensa"}) != "other"
