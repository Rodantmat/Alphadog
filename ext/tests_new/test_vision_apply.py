import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("DATABASE_URL", "x")
import vision_apply as v
from nut_rules import not_significant
T = dict(energy_kcal=400, fat_g=10, saturated_fat_g=4, carbohydrates_g=70, sugars_g=20, fiber_g=2, protein_g=7, sodium_mg=300)
def test_good_table():
    n, w = v.build(dict(basis="100g", per_100=T), "Galletas"); assert w == "ok" and n["per_100"]["sugars_g"] == 20
def test_wrong_energy_refused():
    assert v.build(dict(per_100=dict(T, energy_kcal=120)), "Galletas")[0] is None
def test_serving_only():
    s = {k: x * 0.3 for k, x in T.items()}
    assert v.build(dict(per_serving=s, serving_g=30, serving_unit="g"), "Galletas")[1] == "ok"
    assert v.build(dict(per_serving=s, serving_g=5), "Galletas")[1].startswith("portion")
def test_incomplete_not_stored():
    t = dict(T); del t["sugars_g"]; assert v.build(dict(per_100=t), "Galletas")[1] == "incomplete: sugars_g"
def test_not_significant_fat():
    assert {"fat_g", "saturated_fat_g"} <= not_significant("No es fuente significativa de grasa total, grasa saturada, colesterol")
    assert "fat_g" not in not_significant("No es fuente significativa de grasa saturada, grasas trans")
def test_ingredients_cut():
    assert v.ingredients(dict(ingredients="Agua, azúcar (caña, ... "))[0] is None
def test_salt_and_printed_limit():
    t = dict(T); del t["sodium_mg"]; del t["sugars_g"]
    n, w = v.build(dict(per_100=t, note="Sugars <0.5 g; salt 0.15 g/100 g printed, no sodium. Brand not visible."), "Galletas")
    assert w == "ok" and n["per_100"]["sodium_mg"] == 60 and n["per_100"]["sugars_g"] == 0.5
    n, w = v.build(dict(per_100=t, note="Sugars '<0,5 g' left out; salt 0,07 g, no sodium."), "Galletas")
    assert w == "ok" and n["per_100"]["sodium_mg"] == 28
def test_readers_warnings_refuse():
    s = {k: x * 0.3 for k, x in T.items()}
    assert v.build(dict(per_serving=s, serving_g=30, note="Per serving is the prepared drink"), "x")[1] == "gate: values of the prepared product"
    assert v.build(dict(per_100=T, match="unsure", note="printed barcode differs from listed EAN"), "x")[1] == "gate: barcode differs"
    assert v.build(dict(per_100=T, match="yes", note="energy looks like a misprint"), "x")[1] == "gate: reader doubts the table"
    assert v.build(dict(per_100=T, match="yes", note="per 100 g de polvo; prepared column not used"), "x")[1] == "ok"
