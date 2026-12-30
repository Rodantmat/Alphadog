import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import off_nutrition as O

N = lambda **k: {a.replace("_", "-"): dict(value=v, unit=u) for a, (v, u) in k.items()}


def test_units_and_salt():
    t = O.typed({"nutrients": {**N(fat=(8, "g"), sodium=(135, "mg"), trans_fat=(120, "mg")), "energy-kcal": {"value": 162, "unit": "kcal"}}})
    assert t == {"fat_g": 8.0, "sodium_mg": 135.0, "trans_fat_g": 0.12, "energy_kcal": 162.0}
    assert O.typed({"nutrients": N(salt=(0.25, "g"))}) == {"sodium_mg": 100.0}
    assert O.typed({"nutrients": N(sodium=(0.1, "g"), salt=(9, "g"))}) == {"sodium_mg": 100.0}


def test_estimates_computed_and_limits_are_ignored():
    assert O.typed({"nutrients": {"fat": {"value": 5, "unit": "g", "modifier": "~"}, "sugars": {"value": 0.5, "unit": "g", "modifier": "<"}, "sodium": {"value_computed": 0.1, "unit": "g"}}}) == {}
    s = {"per": "100g", "source": "estimate", "nutrients": N(fat=(1, "g"), sugars=(1, "g"), proteins=(1, "g"))}
    assert O.columns({"nutrition": {"input_sets": [s]}}) is None
    assert O.columns({"nutrition": {"input_sets": [dict(s, source="packaging", preparation="prepared")]}}) is None


def test_columns_and_conflict():
    n = N(fat=(10, "g"), sugars=(20, "g"), proteins=(5, "g"), carbohydrates=(50, "g"))
    half = N(fat=(5, "g"), sugars=(10, "g"), proteins=(2.5, "g"), carbohydrates=(25, "g"))
    p = lambda b: {"nutrition": {"input_sets": [{"per": "100g", "source": "packaging", "preparation": "as_sold", "nutrients": n}, {"per": "serving", "per_quantity": 50, "per_unit": "g", "source": "packaging", "nutrients": b}]}}
    r = O.columns(p(half))
    assert r["serving_g"] == 50 and r["basis"] == "100g" and not O.conflict(r)
    assert O.conflict(O.columns(p(n)))
