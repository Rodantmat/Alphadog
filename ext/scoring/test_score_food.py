"""Tests for scoring/score_food.py.  Run:  python3 scoring/test_score_food.py   (or pytest).
Label values are typical per-100 g/mL figures (not specific brands).  Nutri-Score points were hand-computed from the
2023 tables (see score_food.py header for sources)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_food import score_food, _pts, GEN_SUGARS, GEN_SALT, BEV_SUGARS, BEV_ENERGY_KJ  # noqa: E402


def P(name, category, ing, **n):
    return {"ean": "x", "name": name, "brand": "Marca", "category": category, "ingredients": ing, "allergens": [],
            "nutrition": {"per_100": n}}


def rank(b):
    return ["Malo", "Regular", "Bueno", "Excelente"].index(b)


WATER = P("Agua mineral natural", "Bebidas / Aguas", "Agua mineral natural.", energy_kcal=0, fat_g=0, saturated_fat_g=0, carbohydrates_g=0,
          sugars_g=0, protein_g=0, sodium_mg=2, fiber_g=0)
COLA = P("Gaseosa cola", "Bebidas / Gaseosas", "Agua carbonatada, azúcar, color caramelo clase IV, ácido fosfórico, sabores naturales, cafeína.",
         energy_kcal=42, fat_g=0, saturated_fat_g=0, carbohydrates_g=10.6, sugars_g=10.6, added_sugars_g=10.6, protein_g=0, sodium_mg=10, fiber_g=0)
DIET = P("Gaseosa cola zero", "Bebidas / Gaseosas", "Agua carbonatada, color caramelo IV, ácido fosfórico, aspartame, acesulfame K, sabores naturales.",
         energy_kcal=0.4, fat_g=0, saturated_fat_g=0, carbohydrates_g=0, sugars_g=0, protein_g=0, sodium_mg=12, fiber_g=0)
SODA_LOW = P("Gaseosa limón baja en azúcar", "Bebidas / Gaseosas", "Agua carbonatada, azúcar, ácido cítrico, sabor artificial a limón.",
             energy_kcal=17, fat_g=0, saturated_fat_g=0, carbohydrates_g=4.2, sugars_g=4.2, added_sugars_g=4.2, protein_g=0, sodium_mg=8, fiber_g=0)
MILK = P("Leche entera", "Lácteos / Leches", "Leche entera de vaca.", energy_kcal=61, fat_g=3.3, saturated_fat_g=2.1, carbohydrates_g=4.8,
         sugars_g=4.8, protein_g=3.2, sodium_mg=45, fiber_g=0)
SKIM = P("Leche descremada", "Lácteos / Leches", "Leche descremada de vaca.", energy_kcal=35, fat_g=0.1, saturated_fat_g=0.1, carbohydrates_g=5,
         sugars_g=5, protein_g=3.4, sodium_mg=46, fiber_g=0)
CHOCO_MILK = P("Leche saborizada chocolate", "Lácteos / Leches", "Leche, azúcar, cacao, saborizante artificial, carragenina, colorante.",
               energy_kcal=75, fat_g=2, saturated_fat_g=1.2, carbohydrates_g=11, sugars_g=10, added_sugars_g=6, protein_g=3, sodium_mg=50, fiber_g=0.3)
JUICE100 = P("Jugo 100% naranja", "Bebidas / Jugos", "Jugo de naranja 100%.", energy_kcal=45, fat_g=0, saturated_fat_g=0, carbohydrates_g=10.4,
             sugars_g=8.4, protein_g=0.7, sodium_mg=1, fiber_g=0.2)
NUTS_PLAIN = P("Maní sin sal", "Pasabocas / Frutos secos", "Maní tostado.", energy_kcal=600, fat_g=50, saturated_fat_g=8, carbohydrates_g=20,
               sugars_g=4, protein_g=25, sodium_mg=4, fiber_g=8)
NUTS_SALT = P("Maní salado", "Pasabocas / Frutos secos", "Maní, sal, aceite de palma.", energy_kcal=600, fat_g=50, saturated_fat_g=8,
              carbohydrates_g=20, sugars_g=4, protein_g=25, sodium_mg=400, fiber_g=8)
OLIVE = P("Aceite de oliva extra virgen", "Aceites", "Aceite de oliva extra virgen.", energy_kcal=884, fat_g=100, saturated_fat_g=14, sugars_g=0,
          protein_g=0, sodium_mg=0, fiber_g=0)
SUNFLOWER = P("Aceite de girasol", "Aceites", "Aceite de girasol.", energy_kcal=884, fat_g=100, saturated_fat_g=10, sugars_g=0, protein_g=0, sodium_mg=0)
BUTTER = P("Mantequilla con sal", "Lácteos / Mantequillas", "Crema de leche pasteurizada, sal.", energy_kcal=717, fat_g=81, saturated_fat_g=51, trans_fat_g=3,
           carbohydrates_g=0.1, sugars_g=0.1, protein_g=0.9, sodium_mg=600, fiber_g=0)
CORNFLAKES = P("Hojuelas de maíz azucaradas", "Cereales", "Maíz, azúcar, sal, extracto de malta, vitaminas y minerales.", energy_kcal=380, fat_g=0.8,
               saturated_fat_g=0.2, carbohydrates_g=84, sugars_g=8, protein_g=7, sodium_mg=600, fiber_g=3, added_sugars_g=8)
HAM = P("Jamón de cerdo", "Carnes frías / Embutidos", "Carne de cerdo, agua, sal, nitrito de sodio (E250), almidón modificado, sabor natural.",
        energy_kcal=120, fat_g=4, saturated_fat_g=1.5, carbohydrates_g=2, sugars_g=1, protein_g=18, sodium_mg=1000, fiber_g=0)
SAUSAGE = P("Salchicha de res", "Carnes frías / Embutidos", "Carne de res, grasa de cerdo, agua, sal, E250, E451, glutamato monosódico, colorante.",
            energy_kcal=250, fat_g=21, saturated_fat_g=8, carbohydrates_g=3, sugars_g=1, protein_g=12, sodium_mg=900, fiber_g=0)
CHEESE = P("Queso campesino", "Lácteos / Quesos", "Leche pasteurizada, sal, cuajo, cloruro de calcio.", energy_kcal=300, fat_g=24, saturated_fat_g=15,
           carbohydrates_g=2, sugars_g=1, protein_g=18, sodium_mg=600, fiber_g=0)
TUNA = P("Atún en agua", "Enlatados / Atún", "Atún, agua y sal.", energy_kcal=103, fat_g=0, saturated_fat_g=0, carbohydrates_g=0.7, sugars_g=0,
         protein_g=25, sodium_mg=347, fiber_g=0)
WHITE_BREAD = P("Pan tajado blanco", "Panadería / Pan", "Harina de trigo, agua, azúcar, grasa vegetal, levadura, sal, emulsificante.", energy_kcal=270,
                fat_g=4, saturated_fat_g=1, carbohydrates_g=50, sugars_g=5, protein_g=8, sodium_mg=450, fiber_g=2.5)
OATS = P("Avena en hojuelas", "Cereales", "Avena integral.", energy_kcal=370, fat_g=7, saturated_fat_g=1.2, carbohydrates_g=63, sugars_g=1, protein_g=13,
         sodium_mg=5, fiber_g=10)
LENTILS = P("Lentejas cocidas en lata", "Enlatados / Legumbres", "Lentejas (95%), agua, sal.", energy_kcal=100, fat_g=0.5, saturated_fat_g=0.1,
            carbohydrates_g=16, sugars_g=0.8, protein_g=7.5, sodium_mg=250, fiber_g=5)
CANDY = P("Dulces de goma", "Confitería / Dulces", "Azúcar, jarabe de glucosa, gelatina, ácido cítrico, sabor artificial, colorantes (E102, E129).",
          energy_kcal=350, fat_g=0, saturated_fat_g=0, carbohydrates_g=80, sugars_g=50, added_sugars_g=50, protein_g=5, sodium_mg=20, fiber_g=0)
PANELA = P("Panela en bloque", "Endulzantes", "Panela.", energy_kcal=370, fat_g=0, saturated_fat_g=0, carbohydrates_g=92, sugars_g=90, protein_g=0.5,
           sodium_mg=20, fiber_g=0)
YOGURT = P("Yogur natural", "Lácteos / Yogures", "Leche entera, cultivos lácticos.", energy_kcal=61, fat_g=3.3, saturated_fat_g=2.1, carbohydrates_g=4.7,
           sugars_g=4.7, protein_g=3.5, sodium_mg=46, fiber_g=0)
PLANT = P("Bebida de almendra", "Bebidas / Bebidas vegetales", "Agua, almendras (2%), sal.", energy_kcal=15, fat_g=1.1, saturated_fat_g=0.1, carbohydrates_g=0.3,
          sugars_g=0.1, protein_g=0.5, sodium_mg=40, fiber_g=0.2)
TRANS_BISC = P("Galletas rellenas", "Galletas", "Harina de trigo, azúcar, grasa vegetal parcialmente hidrogenada, jarabe de maíz, sabor artificial.",
               energy_kcal=480, fat_g=20, saturated_fat_g=9, trans_fat_g=2.5, carbohydrates_g=70, sugars_g=30, added_sugars_g=30, protein_g=5,
               sodium_mg=350, fiber_g=2)
TIO2 = P("Chicles", "Confitería / Chicles", "Goma base, sorbitol, aspartame, dióxido de titanio (E171), sabor.", energy_kcal=250, fat_g=0, saturated_fat_g=0,
         carbohydrates_g=65, sugars_g=0, protein_g=0, sodium_mg=5, fiber_g=0)
NOODLES = P("Sopa instantánea de pollo", "Sopas", "Fideos, sal, glutamato monosódico, saborizante, aceite de palma, colorante.", energy_kcal=430, fat_g=17,
            saturated_fat_g=8, carbohydrates_g=58, sugars_g=3, protein_g=9, sodium_mg=2200, fiber_g=2)
NODATA = {"ean": "1", "name": "Producto sin etiqueta", "category": "Snacks", "ingredients": "Harina, sal.", "nutrition": {}}


def test_water_A():
    r = score_food(WATER)
    assert r["nutri_class"] == "A" and r["band"] == "Excelente" and r["score"] == 100, r
    assert not r["who_gate"] and r["seals"] == []


def test_water_is_only_A_drink():
    # lowest-possible non-water drinks (sparkling flavoured with zero everything) stay below A
    r = score_food(P("Agua saborizada", "Bebidas / Aguas saborizadas", "Agua, sabor natural, ácido cítrico.", energy_kcal=0, fat_g=0, saturated_fat_g=0,
                     sugars_g=0, protein_g=0, sodium_mg=5, fiber_g=0))
    assert r["nutri_class"] != "A"


def test_cola_regular_E_and_seals():
    r = score_food(COLA)
    assert r["nutri_class"] == "E" and r["band"] == "Malo" and r["score"] <= 24, r
    assert r["nutri_points"]["energy"] == 3 and r["nutri_points"]["sugars"] == 9 and r["nutri_points"]["raw"] == 12
    assert "EXCESO EN AZÚCARES LIBRES" in r["seals"] and r["who_gate"]


def test_soda_under_5g_not_good():
    r = score_food(SODA_LOW)
    assert r["who_gate"] and rank(r["band"]) <= 1, r      # never Bueno/Excelente
    assert r["nutri_class"] in ("C", "D")


def test_diet_cola_C_with_nns_penalty():
    r = score_food(DIET)
    assert r["nutri_points"]["nns"] == 4 and r["nutri_class"] == "C" and r["nutri_points"]["raw"] == 4
    assert r["who_gate"] and any("EDULCORANTES" in s for s in r["seals"])
    assert rank(r["band"]) <= 1


def test_diet_cola_below_water():
    assert score_food(DIET)["score"] < score_food(WATER)["score"]


def test_plain_milk_beverage_model():
    r = score_food(MILK)
    assert r["category_model"] == "beverage" and r["nutri_class"] == "C", r      # whole milk = C under NS2023
    assert r["seals"] == []                                                      # lactose is not an added sugar
    assert r["band"] in ("Bueno", "Regular") and r["score"] <= 74


def test_skim_milk_B():
    r = score_food(SKIM)
    assert r["nutri_class"] == "B" and r["category_model"] == "beverage"


def test_flavoured_milk_worse_than_milk():
    assert score_food(CHOCO_MILK)["score"] < score_food(MILK)["score"]
    assert score_food(CHOCO_MILK)["who_gate"]


def test_juice_100_no_sugar_seal_but_gate():
    r = score_food(JUICE100)
    assert "EXCESO EN AZÚCARES LIBRES" not in r["seals"]
    assert r["who_gate"]                                       # juice sugar is free sugar for moderation
    assert r["nutri_points"]["fvl"] == 6                       # 100% juice: >80% FVL -> 6 beverage points
    assert r["score"] > score_food(COLA)["score"]


def test_plain_nuts_vs_salted():
    a, b = score_food(NUTS_PLAIN), score_food(NUTS_SALT)
    assert a["category_model"] == "fats" and a["nutri_class"] == "A", a
    assert b["score"] < a["score"] and b["nutri_class"] in ("B", "C")
    assert "EXCESO EN SODIO" in b["seals"] and "EXCESO EN SODIO" not in a["seals"]
    assert a["seals"] == []                                     # nuts: no sugar seal (not added)


def test_olive_oil_B():
    r = score_food(OLIVE)
    assert r["category_model"] == "fats" and r["nutri_class"] == "B", r
    assert r["nutri_points"]["energy_sat"] == 4 and r["nutri_points"]["sat_ratio"] == 1 and r["nutri_points"]["fvl"] == 5


def test_olive_better_than_sunflower_equal_or_better():
    assert score_food(OLIVE)["score"] >= score_food(SUNFLOWER)["score"]
    assert score_food(SUNFLOWER)["nutri_class"] == "C"


def test_butter_E():
    r = score_food(BUTTER)
    assert r["nutri_class"] == "E" and r["band"] == "Malo", r
    assert r["nutri_points"]["energy_sat"] == 10


def test_butter_natural_trans_no_seal():
    r = score_food(BUTTER)
    assert "EXCESO EN GRASAS TRANS" not in r["seals"]


def test_cornflakes_not_A_or_B():
    r = score_food(CORNFLAKES)
    assert r["nutri_class"] in ("C", "D") and rank(r["band"]) <= 2, r


def test_processed_meat_nitrite_capped():
    r = score_food(HAM)
    assert any(a["code"] == "E250" and a["cls"] == "A3" for a in r["additives"]), r["additives"]
    assert r["score"] <= 49 and r["band"] in ("Regular", "Malo"), r
    assert "A3<=49" in r["caps"]


def test_sausage_red_meat_and_bad():
    r = score_food(SAUSAGE)
    assert r["category_model"] == "red_meat" and r["nutri_points"]["protein"] <= 2
    assert r["score"] <= 49 and "EXCESO EN SODIO" in r["seals"]


def test_titanium_dioxide_cap():
    r = score_food(TIO2)
    assert r["score"] <= 49 and any(a["cls"] == "A3" for a in r["additives"])


def test_cheese_protein_always_counted():
    r = score_food(CHEESE)
    assert r["category_model"] == "cheese"
    assert r["nutri_points"]["N"] >= 11 and r["nutri_points"]["P"] == r["nutri_points"]["protein"] + r["nutri_points"]["fibre"] + r["nutri_points"]["fvl"]


def test_general_protein_dropped_when_N_ge_11():
    r = score_food(TRANS_BISC)
    assert r["nutri_points"]["N"] >= 11 and r["nutri_points"]["P"] == r["nutri_points"]["fibre"] + r["nutri_points"]["fvl"]


def test_missing_data_sin_datos():
    r = score_food(NODATA)
    assert r["band"] == "Sin datos" and r["score"] is None and r["nutri_class"] is None and r["confidence"] == 0.0
    r2 = score_food({"name": "x", "nutrition": {"per_100": {"energy_kcal": 100}}})
    assert r2["band"] == "Sin datos"
    r3 = score_food({"name": "x"})
    assert r3["band"] == "Sin datos"


def test_candy_malo():
    r = score_food(CANDY)
    assert r["band"] in ("Malo", "Regular") and r["nutri_class"] in ("D", "E") and r["score"] <= 49, r
    assert any(a["cls"] == "A2" for a in r["additives"]) and "EXCESO EN AZÚCARES LIBRES" in r["seals"]


def test_panela_is_sugar():
    r = score_food(PANELA)
    assert r["nutri_class"] in ("D", "E") and r["band"] in ("Malo", "Regular")


def test_trans_seal_industrial():
    r = score_food(TRANS_BISC)
    assert "EXCESO EN GRASAS TRANS" in r["seals"] and r["who_gate"]


def test_tuna_in_water_good():
    r = score_food(TUNA)
    assert r["nutri_class"] in ("A", "B") and rank(r["band"]) >= 2, r


def test_white_bread_not_A_or_B():
    r = score_food(WHITE_BREAD)
    assert r["nutri_class"] in ("C", "D", "E"), r


def test_oats_good():
    r = score_food(OATS)
    assert r["nutri_class"] == "A" and rank(r["band"]) >= 2, r


def test_lentils_fvl_and_good():
    r = score_food(LENTILS)
    assert r["nutri_points"]["fvl"] == 5 and r["nutri_class"] == "A"


def test_plain_yogurt_beverage_free_of_seals():
    r = score_food(YOGURT)
    assert r["seals"] == []                                    # no added sugar/sodium/fat
    assert r["who_gate"]                                       # whole-milk yogurt: sat fat 31% of energy (>10%)


def test_plant_drink_beverage():
    r = score_food(PLANT)
    assert r["category_model"] == "beverage" and r["nutri_class"] in ("B", "C")


def test_instant_soup_sodium_seal_and_enhancer():
    r = score_food(NOODLES)
    assert "EXCESO EN SODIO" in r["seals"] and r["who_gate"]
    assert "flavour_enhancer" in r["markers"] and r["parts"]["processing"] < 70
    assert rank(r["band"]) <= 1


def test_no_ingredients_lowers_confidence_and_keeps_nutrition():
    q = dict(COLA, ingredients="")
    r = score_food(q)
    assert r["parts"]["additives"] is None and r["parts"]["processing"] is None
    assert r["confidence"] < score_food(COLA)["confidence"]
    assert r["score"] is not None


def test_brand_neutrality():
    a = dict(MILK, brand="Alpina")
    b = dict(MILK, brand="Colanta")
    assert score_food(a) == score_food(b)


def test_who_gate_caps_best_band():
    # clean nutrition (A) but contains a sweetener: gate triggers, Excelente impossible
    q = P("Yogur de avena con edulcorante", "Lácteos / Yogures", "Avena, agua, sucralosa.", energy_kcal=30, fat_g=0, saturated_fat_g=0, sugars_g=0,
          protein_g=1, sodium_mg=10, fiber_g=2)
    r = score_food(q)
    assert r["who_gate"] and r["score"] <= 74


def test_table_boundaries():
    # "> threshold earns the point": equal values stay in the lower band (Nutri-Score 2023)
    assert _pts(3.4, GEN_SUGARS) == 0 and _pts(3.41, GEN_SUGARS) == 1 and _pts(51, GEN_SUGARS) == 14 and _pts(51.1, GEN_SUGARS) == 15
    assert _pts(0.2, GEN_SALT) == 0 and _pts(0.21, GEN_SALT) == 1 and _pts(4.0, GEN_SALT) == 19 and _pts(4.5, GEN_SALT) == 20
    assert _pts(0.5, BEV_SUGARS) == 0 and _pts(0.6, BEV_SUGARS) == 1 and _pts(11, BEV_SUGARS) == 9 and _pts(11.1, BEV_SUGARS) == 10
    assert _pts(30, BEV_ENERGY_KJ) == 0 and _pts(31, BEV_ENERGY_KJ) == 1 and _pts(391, BEV_ENERGY_KJ) == 10


def test_output_shape():
    r = score_food(COLA)
    for k in ("score", "band", "nutri_class", "parts", "who_gate", "seals", "reasons", "confidence"):
        assert k in r
    assert set(r["parts"]) == {"nutrition", "additives", "processing"}
    assert 0 <= r["score"] <= 100 and r["nutri_class"] in "ABCDE" and 0 <= r["confidence"] <= 1
    json.dumps(r, ensure_ascii=False)


def test_golden_products_run():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work", "golden2.json")
    if not os.path.exists(path):
        return
    g = json.load(open(path))
    n = 0
    for ean, d in g.items():
        if not isinstance(d, dict) or "per_100" not in d:
            continue
        r = score_food({"ean": ean, "name": d.get("name"), "brand": d.get("brand"), "category": "", "ingredients": d.get("ingredients"),
                        "nutrition": {"per_100": d["per_100"]}})
        assert r["band"] in ("Excelente", "Bueno", "Regular", "Malo", "Sin datos")
        n += 1
    assert n >= 10



def test_whole_milk_not_demoted_by_drink_cap():
    r = score_food(MILK)
    assert r["who_gate"] and "drink_gate<=49" not in r["caps"] and r["score"] > score_food(CHOCO_MILK)["score"]


def test_white_bread_not_excelente():
    assert score_food(WHITE_BREAD)["score"] < 75


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for k, f in tests:
        try:
            f()
            print("PASS", k)
        except Exception as e:  # noqa
            fails += 1
            print("FAIL", k, repr(e)[:600])
    print(f"{len(tests) - fails}/{len(tests)} passed")
    sys.exit(1 if fails else 0)
