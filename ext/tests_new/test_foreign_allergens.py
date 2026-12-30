import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import flags as F


def al(t, name="Chocolate"):
    f = F.compute(dict(ean="1", name=name, category="Alimentos", ingredients=t))["flags"]
    return {k[3:] for k, v in f.items() if k.startswith("al_") and v[0] == "contains"}


BIG = {"milk", "tree_nuts", "gluten", "eggs"}


@pytest.mark.parametrize("t", [
    "sucre, lait entier en poudre, beurre de cacao, noisettes, farine de blé, œufs", "zucchero, latte intero, nocciole, farina di frumento, uova",
    "Zucker, Vollmilchpulver, Haselnüsse, Weizenmehl, Eier", "sugar, whole milk powder, hazelnuts, wheat flour, eggs", "açúcar, leite em pó, avelãs, farinha de trigo, ovos"])
def test_big_four_in_six_languages(t):
    assert BIG <= al(t)


@pytest.mark.parametrize("t,no", [
    ("sucre, beurre de cacao, lait de coco, noix de coco", {"milk", "tree_nuts"}), ("Zucker, Kakaobutter, Buchweizenmehl, Milchsäure", {"milk", "gluten"}),
    ("azúcar, leche de coco, manteca de cacao, nuez moscada", {"milk", "tree_nuts"}), ("butternut squash, water, salt", {"milk", "tree_nuts"}),
    ("agua, azúcar, sal, polvo de hornear, emulsionante solu- ble", {"gluten", "molluscs"})])
def test_no_false_alarm(t, no):
    assert not (no & al(t))


def test_more():
    assert "peanuts" in al("arachides, sel") and "soy" in al("Emulgator: Sojalecithin") and "sulphites" in al("vin blanc, sulfites") and "fish" in al("Thunfisch, Wasser") and "mustard" in al("eau, graines de moutarde")
