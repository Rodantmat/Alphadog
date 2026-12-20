"""Tests for scoring/score_food_cal3.py (run 2; 40 inherited + run-2 additions).  Run:  python3 scoring/test_score_food.py   (or pytest).
Label values are typical per-100 g/mL figures (not specific brands).  Nutri-Score points were hand-computed from the
2023 tables (see score_food.py header for sources)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_food_cal3 import score_food, _pts, GEN_SUGARS, GEN_SALT, BEV_SUGARS, BEV_ENERGY_KJ  # noqa: E402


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
    # run 2: a sweetener with an otherwise clean profile triggers the gate but is a POINTS DEDUCTION (no 74 cap); a nutrient trigger still caps 74
    q = P("Yogur de avena con edulcorante", "Lácteos / Yogures", "Avena, agua, sucralosa.", energy_kcal=30, fat_g=0, saturated_fat_g=0, sugars_g=0,
          protein_g=1, sodium_mg=10, fiber_g=2)
    r = score_food(q)
    assert r["who_gate"] and "who_gate<=74" not in r["caps"] and any(c.startswith("sensory_deduction") for c in r["caps"])
    plain = score_food(P("Yogur de avena", "Lácteos / Yogures", "Avena, agua.", energy_kcal=30, fat_g=0, saturated_fat_g=0, sugars_g=0,
                         protein_g=1, sodium_mg=10, fiber_g=2))
    assert r["score"] < plain["score"]
    n = P("Queso graso", "Lácteos / Quesos", "Leche, sal, cuajo.", energy_kcal=400, fat_g=33, saturated_fat_g=21, sugars_g=0.5, protein_g=25, sodium_mg=600, fiber_g=0)
    rn = score_food(n)
    assert rn["who_gate"] and "who_gate<=74" in rn["caps"] and rn["score"] <= 74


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


# ---------------------------------------------------------------- calibration run 2 -------------------------------------------------
import score_food_cal3 as M2  # noqa: E402

YOG = lambda ing: P("Yogur de avena", "Lácteos / Yogures", ing, energy_kcal=30, fat_g=0, saturated_fat_g=0, sugars_g=0, protein_g=1, sodium_mg=10, fiber_g=2)  # noqa: E731


def test_a3_only_regulator_grade():
    # every A3 in the table is regulator-grade; cohort-only classes (sweeteners, emulsifiers, gums) are never A3
    for code, (cls, _n, _note) in M2.ADD_DB.items():
        if cls == "A3":
            assert code in M2.REGULATOR_A3, code
    for code in M2.OBSERVATIONAL:
        assert M2.ADD_DB[code][0] != "A3", code


def test_cohort_only_additives_no_cap_and_tagged():
    r = score_food(YOG("Avena, agua, goma xantana, carragenina, polisorbato 80, mono y digliceridos, sucralosa."))
    assert not any(a["cls"] == "A3" for a in r["additives"]) and "A3<=49" not in r["caps"]
    assert {a["evidence"] for a in r["additives"] if a["cls"] in ("A1", "A2")} == {"observational"}
    assert any("observacional" in x for x in r["reasons"])
    assert r["parts"]["additives"] < 100          # still penalised, just not capped


def test_regulator_additives_still_cap():
    q = P("Gomitas", "Confitería", "Azúcar, glucosa, gelatina, rojo 2G E128.", energy_kcal=340, fat_g=0, saturated_fat_g=0, sugars_g=50, protein_g=5, sodium_mg=30, fiber_g=0)
    r = score_food(q)
    assert any(a["code"] == "E128" and a["cls"] == "A3" and a["evidence"] == "regulatory" for a in r["additives"]) and "A3<=49" in r["caps"] and r["score"] <= 49
    assert any(a["code"] == "E171" and a["evidence"] == "regulatory" for a in score_food(TIO2)["additives"])


def test_nitrite_a3_only_in_processed_meat():
    meat = score_food(HAM)
    assert any(a["code"] == "E250" and a["cls"] == "A3" and a["evidence"] == "regulatory" for a in meat["additives"])
    ch = P("Queso madurado", "Lácteos / Quesos", "Leche, sal, cuajo, nitrato de potasio.", energy_kcal=350, fat_g=28, saturated_fat_g=18, sugars_g=0.5,
           protein_g=22, sodium_mg=600, fiber_g=0)
    rc = score_food(ch)
    assert any(a["code"] == "E252" and a["cls"] == "A2" and a["evidence"] == "observational" for a in rc["additives"]) and "A3<=49" not in rc["caps"]


def test_sensory_gate_is_deduction_capped_at_max():
    one = score_food(YOG("Avena, agua, sucralosa."))
    three = score_food(YOG("Avena, agua, sucralosa, sabor artificial, colorante amarillo 5."))
    assert "sensory_deduction-5" in one["caps"] and "sensory_deduction-10" in three["caps"]       # 5 per trigger, max 10
    assert three["score"] < one["score"] < score_food(YOG("Avena, agua."))["score"]
    assert all("who_gate<=74" not in r["caps"] for r in (one, three))


def _with(attr, value, fn):
    old = getattr(M2, attr)
    setattr(M2, attr, value)
    try:
        return fn()
    finally:
        setattr(M2, attr, old)


def test_seal_modes():
    # cereal with a sugar seal but Nutri-Score class C (algorithms disagree) vs cola (class E, seals agree)
    cereal = P("Cereal integral", "Cereales", "Avena integral, azúcar, sal.", energy_kcal=370, fat_g=2, saturated_fat_g=0.5, sugars_g=11, added_sugars_g=11,
               protein_g=9, sodium_mg=350, fiber_g=7)
    base = _with("SEAL_MODE", "none", lambda: score_food(cereal))
    per = _with("SEAL_MODE", "per_seal", lambda: score_food(cereal))
    dis = _with("SEAL_MODE", "disagree", lambda: score_food(cereal))
    assert base["nutri_class"] == "C" and len(base["seals"]) == 2 and base["seals"] == per["seals"] == dis["seals"]      # seals always visible
    assert per["parts"]["nutrition"] == base["parts"]["nutrition"] - 10 and dis["parts"]["nutrition"] == per["parts"]["nutrition"]
    assert base["score"] > per["score"]
    cb = _with("SEAL_MODE", "none", lambda: score_food(COLA))
    cd = _with("SEAL_MODE", "disagree", lambda: score_food(COLA))
    assert cb["nutri_class"] == "E" and cd["parts"]["nutrition"] == cb["parts"]["nutrition"]    # no double count when class is already D/E
    assert M2.SEAL_MODE == "disagree"


def test_finalize_matches_score_and_weights_move_scores():
    ctx = {}
    r = score_food(YOG("Avena, agua, goma xantana, carragenina, polisorbato 80, mono y digliceridos."), _ctx=ctx)
    assert M2._finalize(ctx)[0] == r["score"]
    hi_add = M2._finalize(ctx, (0.45, 0.45, 0.10))[0]
    lo_add = M2._finalize(ctx, (0.70, 0.10, 0.20))[0]
    assert hi_add <= lo_add                           # this product has a weak additives part: more weight on it can only lower the score


def test_weights_default_sum_100():
    assert abs(M2.W_NUTRITION + M2.W_ADDITIVES + M2.W_PROCESSING - 1.0) < 1e-9


def test_energy_drink_name_and_mineral_water_flavor_phrase():
    e = P("Speed Max", "en:beverages", "", energy_kcal=25, fat_g=0, saturated_fat_g=0, sugars_g=5, protein_g=0, sodium_mg=15, fiber_g=0)
    re_ = score_food(e)
    assert re_["category_model"] == "beverage" and re_["score"] <= 49
    w = P("Agua con gas mineral", "Bebidas / Agua", "ARTESIAN WATER CARBON DIOXIDE AND SODIUM BICARBONATE ADDED FOR FLAVOR AND BALANCE", energy_kcal=0,
          fat_g=0, saturated_fat_g=0, carbohydrates_g=0, sugars_g=0, protein_g=0, sodium_mg=8, fiber_g=0)
    w["nutrition"]["basis"] = "ml"
    rw = score_food(w)
    assert rw["band"] == "Excelente" and "flavour" not in rw["markers"]
    # a real flavouring is still detected
    assert "flavour" in score_food(P("Agua saborizada", "Bebidas / Agua", "Agua, sabor artificial a limón.", energy_kcal=0, fat_g=0, saturated_fat_g=0,
                                     sugars_g=0, protein_g=0, sodium_mg=5, fiber_g=0))["markers"]


# ---------------------------------------------------------------- calibration run 3 -------------------------------------------------
YOGSUGAR = P("Yogurt azucarado", "Lácteos / Yogures", "Leche, azúcar, cultivos.", energy_kcal=95, fat_g=1.5, saturated_fat_g=1, carbohydrates_g=18,
             sugars_g=16, added_sugars_g=12, protein_g=4, sodium_mg=60, fiber_g=0)
PROTBAR = P("Barra proteína", "Snacks", "Proteína de suero, azúcar, grasa de palma, sal, jarabe de glucosa.", energy_kcal=380, fat_g=15, saturated_fat_g=9,
            carbohydrates_g=40, sugars_g=28, added_sugars_g=28, protein_g=25, sodium_mg=1000, fiber_g=8)
TEA = lambda ing: P("Té frío limón", "Bebidas / Té", ing, energy_kcal=1, fat_g=0, saturated_fat_g=0, carbohydrates_g=0.2, sugars_g=0, protein_g=0, sodium_mg=5, fiber_g=0)  # noqa: E731


def _cfg(**kw):
    class Ctx:
        def __enter__(self):
            self.old = {k: getattr(M2, k) for k in kw}
            for k, v in kw.items():
                setattr(M2, k, v)

        def __exit__(self, *a):
            for k, v in self.old.items():
                setattr(M2, k, v)
    return Ctx()


def test_cal3_version_and_seal_string_matches_res_2492():
    assert M2.VERSION == "score_food-v1-cal3-2026-12-20"
    r = score_food(DIET)
    assert "CONTIENE EDULCORANTES" in r["seals"] and not any("NIÑOS" in s for s in r["seals"])
    assert r["child_warning"] and M2.ADVISORY_CHILD_SWEETENER in r["advisories"]       # child warning kept as a separate advisory flag
    assert score_food(WATER)["advisories"] == [] and score_food(WATER)["child_warning"] is False


def test_seal_penalty_five_per_nutrient_seal_only_class_abc():
    r = score_food(YOGSUGAR)
    assert r["nutri_class"] == "C" and r["seals"] == ["EXCESO EN AZÚCARES LIBRES"]
    with _cfg(SEAL_MODE="none"):
        r0 = score_food(YOGSUGAR)
    assert r0["parts"]["nutrition"] - r["parts"]["nutrition"] == 5.0
    e = score_food(PROTBAR)                                   # class E with 3 nutrient seals: no penalty
    assert e["nutri_class"] == "E" and len(e["seals"]) == 3
    with _cfg(SEAL_MODE="none"):
        assert score_food(PROTBAR)["parts"]["nutrition"] == e["parts"]["nutrition"]


def test_seal_penalty_capped_at_10():
    with _cfg(SEAL_PENALTY=15):                              # one seal x 15 would be 15 -> capped to 10
        r = score_food(YOGSUGAR)
    with _cfg(SEAL_MODE="none"):
        r0 = score_food(YOGSUGAR)
    assert r0["parts"]["nutrition"] - r["parts"]["nutrition"] == 10.0
    assert M2.SEAL_PENALTY_MAX == 10


def test_edulcorantes_seal_not_in_seal_penalty_but_one_sweetener_deduction():
    q = P("Yogur de avena zero", "Lácteos / Yogures", "Avena, agua, sucralosa.", energy_kcal=30, fat_g=0, saturated_fat_g=0, sugars_g=0, protein_g=1,
          sodium_mg=10, fiber_g=2)
    r = score_food(q)
    assert r["seals"] == ["CONTIENE EDULCORANTES"] and r["nutri_class"] in ("A", "B", "C")
    with _cfg(SEAL_MODE="none"):
        assert score_food(q)["parts"]["nutrition"] == r["parts"]["nutrition"]    # seal penalty 0
    assert "sensory_deduction-5" in r["caps"]


def test_sweetener_deduction_once_no_molecule_stacking_polyols_excluded():
    one = score_food(YOG("Avena, agua, sucralosa."))
    two = score_food(YOG("Avena, agua, sucralosa, aspartame, acesulfame K."))
    assert "sensory_deduction-5" in one["caps"] and "sensory_deduction-5" in two["caps"]
    poly = score_food(YOG("Avena, agua, xilitol."))
    assert not any(c.startswith("sensory_deduction") for c in poly["caps"])
    assert "CONTIENE EDULCORANTES" in poly["seals"]                                  # seal still displayed (regulation)


def test_sweetener_deduction_also_when_nutrient_gate_fires():
    q = P("Yogurt azucarado zero", "Lácteos / Yogures", "Leche, azúcar, sucralosa.", energy_kcal=95, fat_g=1.5, saturated_fat_g=1, carbohydrates_g=18,
          sugars_g=16, added_sugars_g=12, protein_g=4, sodium_mg=60, fiber_g=0)
    r = score_food(q)
    assert r["who_gate"] and "who_gate<=74" in r["caps"] and "sensory_deduction-5" in r["caps"]


def test_sweetened_drinks_no_extra_deduction_and_cap_69_default_off_49():
    t = score_food(TEA("Agua, ácido cítrico, sucralosa, acesulfame K."))
    assert t["nutri_points"]["nns"] == 4 and not any(c.startswith("sensory_deduction") for c in t["caps"])
    assert M2.DRINK_CAP_OWNER_PRECAUTION is False and M2.CAP_DRINK_GATE == 69 and M2.CAP_DRINK_GATE_OWNER_PRECAUTION == 49
    assert t["score"] <= 69
    with _cfg(CAP_DRINK_GATE=49):                                                   # owner precaution switched on
        assert score_food(TEA("Agua, ácido cítrico, sucralosa, acesulfame K."))["score"] <= 49
    # a sugary non-cola drink is capped at the C top (69), not 49
    j = score_food(P("Néctar de mora", "Bebidas / Jugos", "Agua, pulpa de mora, azúcar.", energy_kcal=35, fat_g=0, saturated_fat_g=0, carbohydrates_g=9,
                     sugars_g=8.5, added_sugars_g=6, protein_g=0, sodium_mg=5, fiber_g=0.2))
    assert j["score"] <= 69


def test_combined_overlay_cap_15():
    ctx = dict(nut=70.0, add=70.0, proc=70.0, cls="C", is_water=False, a3=False, who_gate=True, gate_nutrient=False, n_sensory=3, drink_sweet=False,
               cap_d=None, water_clean=True, nns=True, flavour=True, colour=True, is_bev=False, seal_pen=10)
    _, caps = M2._finalize(dict(ctx))
    assert "sensory_deduction-5" in caps                                              # 10 seal + 5 = 15 max
    ctx["seal_pen"] = 0
    assert "sensory_deduction-10" in M2._finalize(dict(ctx))[1]                      # sweetener+flavour+colour capped at 10
    ctx["seal_pen"] = 5
    assert "sensory_deduction-10" in M2._finalize(dict(ctx))[1]                      # 5 + 10 = 15 ok


def test_precap_exposed_and_rank_key_breaks_ties_without_band_inversion():
    ctx = {}
    r = score_food(YOGSUGAR, _ctx=ctx)
    assert r["score_precap"] == ctx["score_precap"] and isinstance(r["score_precap"], float) and r["score_precap"] >= r["score"] - 0.5 - 10
    k = M2.rank_key(r)
    assert k[0] == r["score"] and k[1] == round(r["score_precap"], 1) and k[2] == r["nutri_points"]["raw"] and len(k) == 6
    a = dict(r, ean="2", score_precap=50.4)
    b = dict(r, ean="1", score_precap=47.0)
    c = dict(r, ean="0", score_precap=47.0, nutri_points=dict(r["nutri_points"], raw=r["nutri_points"]["raw"] - 1))
    d = dict(r, ean="3", score=r["score"] - 1, score_precap=90.0)
    order = sorted([b, a, d, c], key=M2.sort_key)
    assert [x["ean"] for x in order] == ["2", "0", "1", "3"]             # precap, then NS raw, then ean; lower score never jumps ahead
    assert M2.sort_key(dict(r, score=None))[0] == 1                       # unscored last


def test_rank_key_total_order_on_plateau():
    rs = [score_food(P(f"Gaseosa {i}", "Bebidas / Gaseosas", "Agua carbonatada, azúcar, sabor.", energy_kcal=35 + i, fat_g=0, saturated_fat_g=0,
                       carbohydrates_g=9 + i / 4, sugars_g=9 + i / 4, added_sugars_g=9 + i / 4, protein_g=0, sodium_mg=10, fiber_g=0)) for i in range(8)]
    for i, r in enumerate(rs):
        r["ean"] = str(i)
    keys = [M2.sort_key(r) for r in rs]
    assert len(set(keys)) == len(keys)                                    # ean makes every key unique
    assert [M2.sort_key(r)[1] for r in sorted(rs, key=M2.sort_key)] == sorted(M2.sort_key(r)[1] for r in rs)


def test_alternatives_strictly_higher_or_3_precap_points():
    cur = dict(ean="c", score=40, score_precap=44.0, nutri_points={"raw": 8}, markers=[], additive_penalty=0)
    cand = [dict(cur, ean="a", score=41, score_precap=41.0), dict(cur, ean="b", score=40, score_precap=47.0), dict(cur, ean="c2", score=40, score_precap=46.9),
            dict(cur, ean="d", score=39, score_precap=99.0), dict(cur, ean="e", score=None)]
    out = M2.suggest_alternatives(cur, cand)
    assert [x["ean"] for x in out] == ["a", "b"]
    assert M2.suggest_alternatives(dict(cur, score=None), cand) == []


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
