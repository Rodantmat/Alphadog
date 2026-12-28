import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import flags as f

CASES = [("Crema Líquida Johnson's Original", "", "personal_care"), ("Mieltertos Jarabe para la Tos Niños x 180 ml", "", "medicine"), ("Alimento Húmedo Disugual Cat Digestivo 85g", "543683", "pet"), ("PAN PERRO INTEGRAL MULTIGRANOS X 360 GR", "Ingredientes de cocina", "food"),
         ("Salchicha perro 2000GM EKONO", "", "food"), ("Bipro Chocolate 2 lb - Megaplex", "/Salud y belleza/", "supplement"), ("Kotex Toalla Ultrafina Cuidado Puro Y Natural", "/Salud y belleza/", "personal_care"),
         ("Simparica Trio 1 Tableta para Perros 10-20 Kg", "/Perro/Salud", "pet"), ("Lengua de gato chocolate", "/Dulces/", "food"), ("Leche en polvo entera", "/Lacteos/", "food"), ("WHISKAS PAGUE 6 LLEVE 8 SURTIDO", "Alimento", "pet"), ("Whiskas Gatos Adultos", "Gato", "pet"), ("Snacks Cute Pets Galletas", "/Perro/Snacks/", "pet"), ("Champagne Shampoo", "/Salud y belleza/Cuidado capilar/", "personal_care"),
         ("Aceitunas SERPIS rellenas", "/Despensa/", "food"), ("Agua tónica SCHWEPPES", "/Vinos y licores/", "food"), ("Café Quindío Cápsulas", "/Desayuno/", "food"),
         ("Vinho Tarapacá", "Vinho", "alcohol"), ("Whisky Buchanans", "", "alcohol"), ("Chocolate en tableta LINDT", "/Dulces/", "food"), ("Sopa PURO VERDE", "", "food")]


def test_sections():
    for n, c, want in CASES:
        assert f.domain_of({"name": n, "category": c}) == want, n
