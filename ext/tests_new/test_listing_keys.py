import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import listing_ingredients_job as j


def run(k, v):
    j.NAMED_FIELDS = True
    j.VOCAB = set("hojuela avena maiz jarabe proteina soya salvado trigo sal agua azucar harina leche polvo conservante sorbato".split())
    return j.best_per_ean([{"ean": "1", "source": "carulla", "k": k, "v": v}])[0]


def test_named_field_is_read_without_heading():
    v = "Hojuela de avena (36%), hojuela de maíz (18%), jarabe de maíz (15%), proteína de soya (11%), salvado de trigo (5%), sal."
    assert run("Componentes", v)["1"][0].startswith("Hojuela de avena")


def test_other_field_still_needs_heading():
    assert not run("Recomendaciones", "Agua, sal, azúcar, leche en polvo, harina de trigo.")


def test_analysis_table_is_rejected():
    assert not run("Composición", "Proteína cruda min 25%, grasa min 12%, humedad max 10%, sal 1%, ceniza max 8%.")


def test_cut_off_value_is_rejected():
    assert not run("Componentes", "Agua, azúcar, harina de trigo, leche en polvo, sal, conservante sorbato de")


def test_emoji_advert_is_rejected():
    assert not run("Componentes", "🌿 Extracto de perejil, 🌿 Extracto de quinua, 🌿 Miel de abeja pura, 🌿 Extracto de arroz.")
