import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from single_ingredient import staple

N = "Valor de referencia. USDA FoodData Central (SR Legacy) %d: x."


def test_plain_foods():
    assert staple(N % 171890, "Cafe Sello Rojo Paquete De 10 Sobres X50g") == "Café"
    assert staple(N % 172420, "Lenteja Mercacentro 500 g") == "Lenteja"
    assert staple(N % 170931, "Pimienta LA GRANJA en grano x15 g") == "Pimienta"
    assert staple(N % 171413, "Aceite Il Casolare oliva extra virgen x500ml") == "Aceite de oliva"


def test_left_out():
    assert staple(N % 170923, "Comino Molido Mercasur") is None            # ground: may carry flour
    assert staple(N % 168877, "Arroz SUPREMO") is None                      # may be fortified
    assert staple(N % 173468, "Sal FRESCAMPO") is None                      # iodine, fluoride
    assert staple(N % 173227, "Té La Tetera Azul Earl Grey 20Und") is None
    assert staple(N % 171890, "Café con leche instantáneo") is None
    assert staple(N % 171413, "Aceite de oliva suave Gourmet") is None      # refined oils may carry an antioxidant
    assert staple(None, "Café") is None
