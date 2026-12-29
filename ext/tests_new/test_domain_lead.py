import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import flags as f

CASES = [("Crema Líquida Johnson's Original", "", "personal_care"), ("Mieltertos Jarabe para la Tos Niños x 180 ml", "", "medicine"), ("Alimento Húmedo Disugual Cat Digestivo 85g", "543683", "pet"), ("PAN PERRO INTEGRAL MULTIGRANOS X 360 GR", "Ingredientes de cocina", "food"),
         ("Salchicha perro 2000GM EKONO", "", "food"), ("Bipro Chocolate 2 lb - Megaplex", "/Salud y belleza/", "supplement"), ("Kotex Toalla Ultrafina Cuidado Puro Y Natural", "/Salud y belleza/", "personal_care"),
         ("Simparica Trio 1 Tableta para Perros 10-20 Kg", "/Perro/Salud", "pet"), ("Lengua de gato chocolate", "/Dulces/", "food"), ("Leche en polvo entera", "/Lacteos/", "food"), ("WHISKAS PAGUE 6 LLEVE 8 SURTIDO", "Alimento", "pet"), ("Whiskas Gatos Adultos", "Gato", "pet"), ("Snacks Cute Pets Galletas", "/Perro/Snacks/", "pet"), ("Champagne Shampoo", "/Salud y belleza/Cuidado capilar/", "personal_care"),
         ("Aceitunas SERPIS rellenas", "/Despensa/", "food"), ("Agua tónica SCHWEPPES", "/Vinos y licores/", "food"), ("Café Quindío Cápsulas", "/Desayuno/", "food"),
         ("Vinho Tarapacá", "Vinho", "alcohol"), ("Whisky Buchanans", "", "alcohol"), ("Chocolate en tableta LINDT", "/Dulces/", "food"), ("Sopa PURO VERDE", "", "food"),
         ("Colgate Triple Action pasta de dientes", "", "personal_care"), ("La Roche-Posay Lipikar Aceite Lavante AP+", "", "personal_care"), ("Armani Sì Eau de Parfum Recarga para mujer", "", "personal_care"),
         ("Siggi's Fat Free Mixed Berries & Acai Yogurt", "Dairy", "food"), ("Huevos Yemita Blancos Grandes 12 un.", "", "food"), ("Aceite de Oliva Andaluz Puro 250 ml", "PRODUCTOS NATURALES", "food"),
         ("Jabon Barra Puro Con Bicarbonato De 360g", "/Aseo del hogar/Detergentes, jabones y limpiadores/", "cleaning"), ("Sirope Bubols Frutos Amarillos 750ml", "/Vinos y licores/", "food"),
         ("Comino puro El Rey bolsa x25g", "/Despensa/", "food"), ("Cigarrillos Marlboro Gold", "", "tobacco"), ("Puro Cohiba habano", "", "tobacco"), ("Vaporizador VUSE", "", "tobacco"),
         ("Shampoo de huevo 500 ml", "", "personal_care"), ("Huevos de juguete para perro", "", "pet"), ("Champú tomate para gatos", "", "pet"), ("HILLS ADULTO SENSITIVE STOMACH & SKIN POLLO 15.5 LB", "", "pet"), ("N&D QUINOA CANINE ADULT SKIN PEIXE 10,1KG- FARMINA", "", "pet"), ("AGILITY GOLD POUCH CORDERO CACHORRO 100 GR", "", "pet"),
         ("Pro Plan Adulto Raza Mediana Optihealth 3Kg.", "", "pet"), ("Colmillo canino", "", "pet"), ("Pollo entero 2 kg", "/Carnes/", "food"), ("Nitro Tech 4 Libras Cookies & Cream", "", "supplement"),
         ("Vichy Détranspirant Intensif 72H Roll-On 50ml", "", "personal_care"), ("Aceite de romero puro para el cabello y difusor", "", "personal_care")]


def test_sections():
    for n, c, want in CASES:
        assert f.domain_of({"name": n, "category": c}) == want, n
