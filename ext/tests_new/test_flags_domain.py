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
