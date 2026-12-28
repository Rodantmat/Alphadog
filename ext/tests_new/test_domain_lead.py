import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import flags as f

CASES = [("WHISKAS PAGUE 6 LLEVE 8 SURTIDO", "Alimento", "pet"), ("Whiskas Gatos Adultos", "Gato", "pet"), ("Snacks Cute Pets Galletas", "/Perro/Snacks/", "pet"), ("Champagne Shampoo", "/Salud y belleza/Cuidado capilar/", "personal_care"),
         ("Aceitunas SERPIS rellenas", "/Despensa/", "food"), ("Agua tónica SCHWEPPES", "/Vinos y licores/", "food"), ("Café Quindío Cápsulas", "/Desayuno/", "food"),
         ("Vinho Tarapacá", "Vinho", "alcohol"), ("Whisky Buchanans", "", "alcohol"), ("Chocolate en tableta LINDT", "/Dulces/", "food"), ("Sopa PURO VERDE", "", "food")]


def test_sections():
    for n, c, want in CASES:
        assert f.domain_of({"name": n, "category": c}) == want, n
