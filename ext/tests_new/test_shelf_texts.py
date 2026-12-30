import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shared_values import JUNK, key, shelf_texts


def test_shelf_text_on_unrelated_pages_is_found_and_flavours_are_not():
    b = "100% leche de búfala, Fermentos Lácteos, cuajo y sal."
    rows = [("v", b, "Soda Hatsu Sandía Albahaca"), ("v", b, "Yogurt Griego Vainilla"), ("v", b, "Queso Mozzarella"), ("v", b, "Crema de tomate")]
    rows += [("v", "Cera, pigmentos, aceite", f"Labial Humectante Samy tono {x}") for x in ("rojo", "rosa", "coral", "vino")]
    assert shelf_texts(rows) == {("v", key(b))}
    assert not shelf_texts([("a", b, "Queso"), ("b", b, "Soda"), ("c", b, "Pan")])      # three different shops prove nothing


def test_not_a_list():
    for t in ("materiales habituales: cerdas sintéticas, mango de plástico", "pueden contener una base de agua (aqua)", "AQUA, PARFUM, GUAR... Ver más País de fabricación Colombia",
              "Puede contener: aceites ligeros y emolientes, ceras"):
        assert JUNK.search(t)
    for t in ("Azúcar, cacao. Puede contener: maní", "Puede contener trazas de leche", "Harina de trigo, agua, sal"):
        assert not JUNK.search(t)
