import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import listing_ingredients_job as L

INCI = "AQUA / WATER, GLYCERIN, DIMETHICONE, SODIUM BENZOATE, CITRIC ACID, PARFUM, LIMONENE, PANTHENOL, CETYL ALCOHOL, CI 42090"


def test_full_inci_is_a_list_and_highlights_are_not():
    assert L.inci_list(INCI) and L.inci_list(INCI.replace(", ", " • "))
    assert L.inci_list("Ceramides (NP, AP, EOP) – Help maintain the skin • Hyaluronic acid – Helps retain • Niacinamide – Helps calm") is None
    assert L.inci_list("mineral de Alumbre, Aloe Vera, y Glicerina.") is None


def test_food_typed_by_a_shop_is_refused_but_the_label_heading_is_read():
    assert L.check_shop("Calamar (Dosidicus gigas), agua, sal, tripolifosfato de sodio", "Anillos de calamar", "food", "makro")[0] is None
    assert L.check_shop("Azúcar, glucosa, gelatina. Verificar composición en el empaque", "Gomas", "food", "x")[1] == "summary"
    row = {"ean": "1", "source": "makro", "k": "Componentes o ingredientes", "name": "Refresco Hit", "domain": "food",
           "v": "Ingredientes: Agua, pulpa de mango, azúcar, estabilizantes (pectina y carboximetil celulosa CMC), acidulante (ácido cítrico), antioxidante (ácido ascórbico)."}
    out, _ = L.best_per_ean([row]); assert out["1"][0].startswith("Agua, pulpa de mango")
