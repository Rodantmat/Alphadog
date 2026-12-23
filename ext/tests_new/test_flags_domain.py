import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import flags
import inspect

def dom(name, cat=""):
    return flags.domain_of({"name": name, "category": cat, "description": ""})

def test_gaseosa_not_cleaning():
    assert dom("Gaseosa Coca Cola 1.5 L") != "cleaning"
def test_clorofila_not_cleaning():
    assert dom("Clorofila liquida 500 ml") == "supplement"
def test_perro_paseo_not_cleaning():
    assert dom("Arnés para Perro talla M") == "pet"
def test_detergente_cleaning():
    assert dom("Detergente en polvo Fab 1 kg") == "cleaning"
def test_agua_micelar_personal_care():
    assert dom("Agua micelar Garnier 400 ml") == "personal_care"
def test_colageno_supplement():
    assert dom("Colágeno hidrolizado 300 g") == "supplement"
def test_lavaloza_vitamina_e_cleaning():
    assert dom("Lavaloza vitamina E 500 ml") == "cleaning"
def test_pet_food_spirulina_not_supplement():
    assert dom("Alimento para perros adultos con spirulina 2 kg") != "supplement"
def test_cooking_oil_multiusos_not_cleaning():
    assert dom("Aceite multiusos de cocina 1 L") != "cleaning"
def test_toiletries_not_food_even_with_wrong_invima():
    for n in ["Shampoo H&S limpieza renovadora (375 ml)", "Crema dental ORALB 3d white (53 ml)", "Acondicionador Pantene 200 Ml",
              "Protector Labial Cero Frutti Mix", "Gel Antibacterial", "Toallitas Zeudkid Humedas 99.9% Agua 30 Und"]:
        assert flags.domain_of({"name": n, "category": "/Supermercado/", "invima_group": "ALIMENTOS"}) == "personal_care", n
    assert dom("Detergente liquido 1 L", "/supermercado/") == "cleaning"
def test_food_names_stay_food():
    for n in ["Dulce TOOTH BRUSH cepillo de dientes x13 g", "DULCE CEPILLO DE DIENTES *24", "Arroz La Colonia 500 g",
              "Blanqueador para cafe 400 g"]:
        assert dom(n, "/despensa/") == "food", n
def test_single_food_invima_still_wins():
    assert flags.domain_of({"name": "Avena en hojuelas", "category": "", "invima_group": "ALIMENTOS"}) == "food"


def test_cosmetic_cleansers_are_not_household_and_paint_is_not_a_nail_polish():
    for n in ["Limpiador facial PONDS fruity hydra fresh", "Cerave Limpiador Facial Espumoso 562Ml",
              "Limpiador de encías Rebebitos", "Limpiador De Brochas Masterly 250Ml"]:
        assert flags.domain_of({"name": n}) == "personal_care", n
    for n in ["Limpiapisos FABULOSO violeta", "LIMPIADOR 1000 ml", "Toallitas desinfectantes Sanytol (30 u)"]:
        assert flags.domain_of({"name": n}) == "cleaning", n
    assert flags.domain_of({"name": "Esmalte Sintético Interiores Exteriores Tabaco Claro x1gal"}) == "other"
    assert flags.domain_of({"name": "Esmalte Nude Puro X 13Ml"}) == "personal_care"
