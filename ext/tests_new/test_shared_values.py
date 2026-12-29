import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shared_values as s
SOY = "Grano de soya. agua potable, Estabilizante Cloruro de Magnesio (E-511)"
def test_banner_on_unrelated_products():
    it = [("Aceite de Oliva con Ajo VAFIS 250 ml", "Vafis"), ("Vino Tinto Vicentino", "Vicentino"), ("Zaru Soba 300 g", ""), ("Aceitunas Kalamata", "Excelencia"), ("Tofu de soya y grano 500 g", "X")]
    assert s.judge_list(SOY, it) == {0, 1, 2, 3}
def test_sizes_of_one_drink_keep_it():
    it = [("Coca Cola sin azucar 250ml", ""), ("GASEOSA COCA COLA 235ML 6U SIN AZUCAR", "Coca Cola"), ("Coca-Cola Zero x 600 ml", ""), ("Bebida Coca Cola byte", "")]
    assert s.judge_list("Agua carbonatada, color caramelo, acidulante", it) == set()
def test_wines_keep_simple_list():
    it = [("Vino Tinto Gato Negro Cabernet", "Gato Negro"), ("Vino Catena Tinto", "Catena"), ("Vino Morande Cab", "Morande"), ("Vino Cerro Verde", "Cerro Verde")]
    assert s.judge_list("Vino tinto cabernet sauvignon, Sulfitos", it) == set()
def test_recipe():
    assert s.is_recipe("50 ml de ron blanco 10 hojas de menta fresca 20 ml de jugo de lima")
    assert s.is_recipe('<hr class="linea"/> 1 pepino 2 naranjas')
    assert not s.is_recipe("Agua, azúcar, jugo de manzana 10%, sal")
    assert not s.is_recipe("Harina de trigo, hojas de laurel, sal")
def test_one_brand_line_keeps_it():
    it = [("Endulzante Splenda 25 sobres", ""), ("SPLENDA X100 SOBRES", ""), ("Splenda granular", ""), ("ENDULZANTE SPLENDA 300U", "Splenda")]
    assert s.judge_list("Dextrosa, Maltodextrina, sucralosa", it) == set()
def test_active_ingredients_are_not_a_recipe():
    assert not s.is_recipe("Principios activos según INVIMA (CUM), por 100 ML DE SOLUCION ORAL: CLORURO DE CALCIO 0.03 g; 5 ml de agua 10 ml de sorbitol")
def test_nameless_products_are_not_judged():
    assert s.judge_list(SOY, [("Azúcar pulverizada", ""), ("", ""), (None, None), ("", "")]) == set()
