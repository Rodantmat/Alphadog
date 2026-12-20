"""Tests for scoring/score_supp.py.  Run:  python3 scoring/test_score_supp.py   (or pytest).
Reference values were taken from the sources cited in score_supp.py (IOM/NASEM, EFSA v11 2025, Res. 810/2021 table 9, INVIMA alerts)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_supp import (score_supp, parse_facts, _canon, _dose_checks, looks_like_supplement, NUT, ul_by_age, _split_top, VERSION)  # noqa: E402

REG = "RSAD12I12345"


def S(name, ing=None, **kw):
    d = {"ean": "x", "name": name, "ingredients": ing, "domain": "supplement"}
    d.update(kw)
    return d


def codes(o):
    return {a["code"] for a in o["alerts"]}


def row(o, key):
    return [d for d in o["dose_checks"] if d["key"] == key][0]


# ---------------------------------------------------------------- parser / units
def test_dsld_simple_row():
    r, other = parse_facts("Supplement Facts: Vitamin D3 2000 IU (Cholecalciferol). Other ingredients: Magnesium Citrate, Cellulose")
    assert r[0]["key"] == "vit_d" and abs(r[0]["amount"] - 50.0) < 1e-6 and r[0]["unit"] == "mcg"
    assert "Magnesium Citrate" in other


def test_vitamin_a_iu_retinol_and_carotene():
    assert _canon("vit_a", 10000, "ui", "", "retinyl palmitate") == (3000.0, "mcg RAE")
    v, u = _canon("vit_a", 10000, "ui", "", "beta carotene")
    assert abs(v - 1500) < 1e-6


def test_vitamin_e_iu_natural_vs_synthetic():
    assert abs(_canon("vit_e", 400, "ui", "", "d-alpha tocopheryl")[0] - 268) < 0.01
    assert abs(_canon("vit_e", 400, "ui", "", "dl-alpha tocopheryl")[0] - 180) < 0.01


def test_folate_dfe_to_folic_acid():
    assert abs(_canon("folate", 800, "mcg", "dfe", "")[0] - 470.588) < 0.01
    assert _canon("folate", 400, "mcg", "", "")[0] == 400


def test_decimal_comma_not_split():
    assert _split_top("Acido folico 1,5 mg, Zinc 15 mg") == ["Acido folico 1,5 mg", "Zinc 15 mg"]
    r, _ = parse_facts("Acido folico 1,5 mg, Zinc 15 mg")
    assert r[0]["amount"] == 1500 and r[1]["amount"] == 15


def test_thousands_dot_in_amount():
    r, _ = parse_facts("Vitamina D3 5.000 UI")
    assert abs(r[0]["amount"] - 125.0) < 1e-6


def test_probiotic_cfu_units():
    r, _ = parse_facts("Probiotics 0 NP (L. acidophilus DDS-1 strain 2500000000 {Unit(s)}; B. bifidum 2500000000 {Unit(s)})")
    cf = [x for x in r if x["unit"] == "CFU"]
    assert len(cf) == 2 and cf[0]["amount"] == 2.5e9
    r2, _ = parse_facts("Lactobacillus rhamnosus 10 billones UFC")
    assert r2[0]["unit"] == "CFU" and r2[0]["amount"] == 1e10


def test_np_not_counted_as_dose():
    o = score_supp(S("Blend", "Supplement Facts: Proprietary Blend 1 Gram(s) (Caffeine 0 NP; Taurine 0 NP)"))
    assert "caffeine" not in {d["key"] for d in o["dose_checks"]}


def test_html_and_entities_stripped():
    r, _ = parse_facts("<p>Vitamina C 500 mg</p><div class='RichTextEditor__block___2Vs_D RichTextEditor__paragraph___3NTf9'>Zinc 15 mg</div>")
    assert {x["key"] for x in r} >= {"vit_c", "zinc"}


def test_salt_fraction_when_head_is_compound():
    r, _ = parse_facts("Oxido de zinc 100 mg")
    assert r[0]["key"] == "zinc" and abs(r[0]["amount"] - 80) < 1e-6 and r[0]["basis"] == "estimated_from_salt"


def test_unknown_compound_not_used_for_ul():
    o = score_supp(S("Magnesium Aspartate", "Supplement Facts: Magnesium Aspartate 717 mg"))
    assert "magnesium" not in {d["key"] for d in o["dose_checks"]}


def test_niacin_form_decides_ul():
    o = score_supp(S("Complejo B", "Niacin 50 mg (Niacinamide)"))
    assert row(o, "niacinamide")["status"] != "supera_UL"
    o2 = score_supp(S("Niacina", "Niacina 50 mg"))
    assert row(o2, "niacin")["status"] == "supera_UL"


def test_nested_blend_children_have_parent():
    r, _ = parse_facts("Proprietary MethXanth Blend 1 Gram(s) (Caffeine 100 mg; Taurine 500 mg)")
    assert r[0]["blend"] and any(x["parent"] and x["key"] == "caffeine" and x["amount"] == 100 for x in r)


# ---------------------------------------------------------------- UL / VRN tables
def test_ul_table_values():
    assert NUT["vit_d"]["iom"]["19-50"] == 100 and NUT["vit_d"]["iom"]["1-3"] == 63 and NUT["vit_d"]["iom"]["4-8"] == 75
    assert NUT["calcium"]["iom"]["19-50"] == 2500 and NUT["calcium"]["iom"]["51+"] == 2000
    assert NUT["iron"]["iom"]["19-50"] == 45 and NUT["zinc"]["iom"]["19-50"] == 40 and NUT["b6"]["efsa"]["19-50"] == 12
    assert NUT["vit_a"]["iom"]["19-50"] == 3000 and NUT["vit_a"]["efsa"]["1-3"] == 800


def test_vrn_values_res810():
    assert NUT["vit_a"]["vrn"] == (300, 800) and NUT["vit_c"]["vrn"][1] == 83 and NUT["calcium"]["vrn"][1] == 1000
    assert NUT["iron"]["vrn"] == (11, 20) and NUT["vit_d"]["vrn"] == (15, 15) and NUT["zinc"]["vrn"][1] == 11


def test_pct_vrn_computed():
    o = score_supp(S("Calcio", "Calcio 500 mg"))
    assert abs(row(o, "calcium")["pct_vrn"] - 50.0) < 0.1


def test_child_vrn_used_for_child_profile():
    o = score_supp(S("Hierro", "Hierro 11 mg"), profile={"age_group": "1-3"})
    assert abs(row(o, "iron")["pct_vrn"] - 100.0) < 0.1


def test_vit_d_ul_exceeded_adult():
    o = score_supp(S("Vitamina D3 5000 UI", "Vitamina D3 5000 UI"))
    assert "ul_exceeded" in codes(o) and row(o, "vit_d")["status"] == "supera_UL"


def test_vit_d_within_ul():
    o = score_supp(S("Vitamina D3 2000 UI", "Vitamina D3 2000 UI"))
    assert "ul_exceeded" not in codes(o) and row(o, "vit_d")["pct_ul"] == 50.0


def test_equal_to_ul_is_not_exceeded():
    o = score_supp(S("Vit A", "Vitamina A 10000 UI (palmitato de retinol)"))
    assert row(o, "vit_a")["daily"] == 3000.0 and row(o, "vit_a")["status"] == "ok"


def test_efsa_only_exceedance_is_yellow():
    o = score_supp(S("Magnesio", "Magnesio 300 mg"))
    assert row(o, "magnesium")["status"] == "supera_UL_EFSA" and "ul_efsa" in codes(o) and "ul_exceeded" not in codes(o)


def test_ul_by_age_child_group_flags_what_adult_does_not():
    r = ul_by_age(S("Vitamina C", "Vitamina C 500 mg"))
    assert "vit_c" not in r["19-50"] and "vit_c" in r["1-3"]


def test_graded_ul_penalty_small_excess_less_severe():
    a = score_supp(S("B6", "Vitamina B6 105 mg"), )
    b = score_supp(S("B6", "Vitamina B6 500 mg"))
    assert a["score"] > b["score"] and a["score"] <= 49 and b["score"] <= 24


def test_serving_multiplier():
    o = score_supp(S("Zinc 20", "Zinc 20 mg", servings_per_day=3))
    assert row(o, "zinc")["daily"] == 60 and row(o, "zinc")["status"] == "supera_UL"


# ---------------------------------------------------------------- alerts / hard fails
def test_blocklist_adulterated_always_malo():
    o = score_supp(S("Vifer Max capsulas", registro=REG))
    assert o["band"] == "Malo" and "invima_alert" in codes(o)


def test_blocklist_sin_registro_needs_missing_registro():
    a = score_supp(S("Glyconorm", "Canela 300 mg"))
    b = score_supp(S("Glyconorm", "Canela 300 mg", registro=REG))
    assert a["band"] == "Malo" and b["band"] != "Malo"


def test_hidden_drug_in_name():
    o = score_supp(S("Capsulas con tadalafilo 20 mg", "Tadalafilo 20 mg"))
    assert o["band"] == "Malo" and "hidden_drug" in codes(o)


def test_hidden_drug_not_triggered_by_warning_text():
    o = score_supp(S("Resveratrol 325 mg", "Resveratrol 325 mg", description="no tomar con ibuprofeno ni dexametasona"))
    assert "hidden_drug" not in codes(o)


def test_toxic_plant_aristolochia():
    o = score_supp(S("Aristolochia te", "Aristolochia clematitis 500 mg"))
    assert o["band"] == "Malo" and "toxic_plant" in codes(o)


def test_disease_claim_detector():
    for txt in ("Baja la presion arterial", "cura la diabetes", "controla el azucar en la sangre", "previene el cancer", "elimina el colesterol"):
        assert "disease_claim" in codes(score_supp(S(txt, "Canela 500 mg"))), txt


def test_disease_claim_false_positive_guard():
    o = score_supp(S("Vitamina C 500 mg", "Vitamina C 500 mg", claims=["Contribuye al funcionamiento normal del sistema inmune"]))
    assert "disease_claim" not in codes(o)


def test_disease_claim_caps_at_49():
    assert score_supp(S("Suplemento que cura el cancer", "Canela 500 mg", registro=REG))["score"] <= 49


def test_caffeine_over_400_cap():
    o = score_supp(S("Pre entreno", "Supplement Facts: Caffeine 450 mg", registro=REG))
    assert "caffeine_high" in codes(o) and o["score"] <= 49


def test_caffeine_200_to_400_is_yellow_only():
    o = score_supp(S("Cafeina 300", "Cafeina 300 mg", registro=REG))
    assert "caffeine" in codes(o) and "caffeine_high" not in codes(o) and o["score"] >= 75 - 10


def test_melatonin_gummies_alert_and_penalty():
    a = score_supp(S("Melatonina gomitas", "Melatonina 5 mg", registro=REG))
    b = score_supp(S("Melatonina tabletas", "Melatonina 5 mg", registro=REG))
    assert "melatonin_gummies" in codes(a) and "melatonin_gummies" not in codes(b) and a["score"] < b["score"]


def test_weight_loss_without_registro_capped():
    o = score_supp(S("Quemador de grasa", "Te verde 300 mg"))
    assert "cat_weight_loss" in codes(o) and o["score"] <= 49


def test_weight_loss_with_registro_milder():
    a = score_supp(S("Quemador de grasa", "Te verde 300 mg"))
    b = score_supp(S("Quemador de grasa", "Te verde 300 mg", registro=REG))
    assert b["score"] > a["score"] and "cat_weight_loss" in codes(b)


def test_sexual_and_muscle_alerts():
    assert "cat_sexual" in codes(score_supp(S("Potenciador sexual", "Maca 500 mg")))
    assert "cat_muscle" in codes(score_supp(S("Test booster testosterona", "Tribulus 500 mg")))


def test_proprietary_blend_alert_and_cap():
    o = score_supp(S("Pre", "Supplement Facts: Proprietary Energy Blend 2 Gram(s) (Taurine 0 NP; Guarana extract 0 NP)", registro=REG))
    assert "proprietary_blend" in codes(o) and o["score"] <= 74


def test_stimulant_without_amount_flag():
    o = score_supp(S("Termogenico", "Extracto de guarana, naranja amarga", registro=REG))
    assert "stimulant_unquantified" in codes(o)


def test_plant_protein_note_no_penalty():
    a = score_supp(S("Proteina de soya aislada 1 kg", "Aislado de proteina de soya 100%", registro=REG))
    b = score_supp(S("Proteina whey 1 kg", "Proteina aislada de suero de leche", registro=REG))
    assert "heavy_metals_note" in codes(a) and "heavy_metals_note" not in codes(b) and a["score"] == b["score"]


def test_sport_without_seal_note():
    o = score_supp(S("Pre workout", "Caffeine 200 mg", registro=REG))
    assert "sport_no_seal" in codes(o)


# ---------------------------------------------------------------- seals / registration
def test_seals_split_content_vs_banned():
    o = score_supp(S("Creatina Informed Sport NSF/ANSI 173", "Creatina 5 g"))
    g = {s["id"]: s["group"] for s in o["third_party_seals"]}
    assert g["informed_sport"] == "banned" and g["nsf_173"] == "content"


def test_informed_choice_is_not_banned_seal():
    o = score_supp(S("Whey Informed Choice", "Proteina whey"))
    assert [s["group"] for s in o["third_party_seals"]] == ["other"]


def test_seal_never_says_seguro():
    o = score_supp(S("Vitamina C USP Verified", "Vitamina C 500 mg"))
    txt = " ".join(o["reasons"]).lower()
    assert "seguro" in txt and "no garantiza" in txt          # appears only inside the disclaimer


def test_seal_raises_score():
    base = S("Vitamina C 500 mg", "Vitamina C 500 mg. Other ingredients: Rojo 40, benzoato de sodio", registro=REG)
    a = score_supp(base)
    b = score_supp(dict(base, name="Vitamina C 500 mg USP Verified"))
    assert b["score"] > a["score"]


def test_registration_detection():
    assert score_supp(S("X", "Vitamina C 500 mg", registro="RSAD12I12345"))["registration"]["status"] == "visible"
    assert score_supp(S("X", "Vitamina C 500 mg. Registro sanitario INVIMA RSAD08I20101"))["registration"]["status"] == "visible"
    assert score_supp(S("X", "Vitamina C 500 mg"))["registration"]["status"] == "no_visible"


def test_missing_registration_caps_below_excelente():
    assert score_supp(S("Vitamina C", "Vitamina C 100 mg"))["score"] <= 74
    assert score_supp(S("Vitamina C", "Vitamina C 100 mg", registro=REG))["score"] >= 75


# ---------------------------------------------------------------- personal flags
def test_pregnancy_vitamin_a_avoid():
    assert score_supp(S("A", "Vitamina A (retinol) 5000 mcg RAE"))["personal_flags"]["pregnancy"][0] == "avoid"
    assert score_supp(S("A", "Vitamina A (retinol) 2000 mcg RAE"))["personal_flags"]["pregnancy"][0] == "caution"


def test_pregnancy_beta_carotene_not_flagged():
    assert score_supp(S("BC", "Vitamina A 5000 UI (beta caroteno)"))["personal_flags"]["pregnancy"][0] == "ok"


def test_pregnancy_caffeine_over_200():
    assert score_supp(S("C", "Cafeina 250 mg"))["personal_flags"]["pregnancy"][0] == "avoid"


def test_warfarin_vitamin_k_and_st_johns_wort():
    assert score_supp(S("K", "Vitamina K2 90 mcg"))["personal_flags"]["anticoagulants"][0] == "caution"
    o = score_supp(S("SJW", "Hierba de San Juan 300 mg"))
    assert o["personal_flags"]["drug_interactions"][0] == "avoid"


def test_iron_flags():
    o = score_supp(S("Fe", "Hierro 30 mg"))
    assert o["personal_flags"]["hemochromatosis"][0] == "avoid" and o["personal_flags"]["kidney_disease"][0] == "caution" and o["personal_flags"]["children"][0] == "caution"


def test_kidney_stones_calcium_and_vit_c():
    assert score_supp(S("Ca", "Calcio 600 mg"))["personal_flags"]["kidney_stones"][0] == "caution"
    assert score_supp(S("C", "Vitamina C 1000 mg"))["personal_flags"]["kidney_stones"][0] == "caution"
    assert score_supp(S("C", "Vitamina C 100 mg"))["personal_flags"]["kidney_stones"][0] == "ok"


def test_biotin_lab_interference_thyroid():
    assert score_supp(S("B", "Biotina 5000 mcg"))["personal_flags"]["thyroid"][0] == "caution"


# ---------------------------------------------------------------- out-of-scope guards / no data
def test_cosmetic_filed_as_supplement():
    o = score_supp(S("Serum Facial Vitamina C", domain="supplement"))
    assert o["score"] is None and o["band"] == "Sin datos" and o["out_of_scope"] == "cosmetic"


def test_topical_arnica_gel_not_toxic_plant():
    o = score_supp(S("Arnica Colageno Gel 100 mg", "Arnica montana"))
    assert o["score"] is None and "toxic_plant" not in codes(o)


def test_special_nutrition_no_ranking():
    assert score_supp(S("Pediasure Polvo Fresa 400 g"))["out_of_scope"] == "special_nutrition"


def test_pet_and_food_guards():
    assert score_supp(S("Suplemento para perro Omega 3"))["score"] is None
    assert score_supp(dict(name="Tableta Rocher Milk 90g", domain="medicine"))["band"] == "Sin datos"


def test_no_data_returns_sin_datos_not_zero():
    o = score_supp(S("Centrum Silver +50 x 100 tabletas"))
    assert o["score"] is None and o["band"] == "Sin datos" and o["confidence"] == 0.0


def test_no_data_still_surfaces_name_alerts():
    o = score_supp(S("Quemador termogenico capsulas"))
    assert o["score"] is None and "cat_weight_loss" in codes(o)


def test_dose_from_name_only_low_confidence():
    o = score_supp(S("Vitamina B12 Solgar 500 mcg x 100 tabletas"))
    assert row(o, "b12")["daily"] == 500 and o["confidence"] <= 0.4


def test_pack_weight_not_read_as_dose():
    o = score_supp(S("Gomas Vitamina C x 180 g"))
    assert not o["dose_checks"]


def test_two_nutrients_in_name_not_read_as_dose():
    assert not score_supp(S("Vitamina C + Zinc 500 mg 30 tabletas"))["dose_checks"]


def test_amounts_missing_caps_at_74_and_lowers_confidence():
    a = score_supp(S("Complejo", "Vitamina C, zinc, vitamina D", registro=REG))
    b = score_supp(S("Complejo", "Vitamina C 100 mg, zinc 5 mg, vitamina D 400 UI", registro=REG))
    assert a["score"] <= 74 < b["score"] and a["confidence"] < b["confidence"]


def test_additives_penalty_small():
    a = score_supp(S("C", "Vitamina C 100 mg. Other ingredients: Rojo 40, benzoato de sodio", registro=REG))
    b = score_supp(S("C", "Vitamina C 100 mg", registro=REG))
    assert 0 < b["score"] - a["score"] <= 9


def test_neutrality_brand_not_used():
    a = score_supp(S("Vitamina C 500 mg", "Vitamina C 500 mg", brand="Marca A", registro=REG))
    b = score_supp(S("Vitamina C 500 mg", "Vitamina C 500 mg", brand="Marca B", registro=REG))
    assert a["score"] == b["score"]


def test_output_contract_keys():
    o = score_supp(S("Vitamina C", "Vitamina C 100 mg"))
    for k in ("score", "band", "facts", "dose_checks", "alerts", "third_party_seals", "registration", "personal_flags", "reasons", "confidence", "version"):
        assert k in o
    assert o["version"] == VERSION and 0 <= o["confidence"] <= 1


def test_reasons_state_not_efficacy():
    o = score_supp(S("Vitamina C", "Vitamina C 100 mg"))
    assert any("NO mide eficacia" in r for r in o["reasons"])


# ---------------------------------------------------------------- medicines (OTC / pharmacy information card)
def med(name, ing=None):
    return score_supp({"ean": "m", "name": name, "ingredients": ing, "domain": "medicine"})


def test_medicine_is_information_never_scored():
    o = med("Dolex Rapida Accion Avanzado Tabletas 500 Mg Frasco X 24 Und", "1 tableta contiene Acetaminofen 500mg.")
    assert o["score"] is None and o["band"] == "Informacion" and o["kind"] == "medicamento"
    assert o["medicine"]["active_ingredients"][0]["name"].startswith("Acetaminofen")
    assert o["medicine"]["strength_per_unit"] == {"value": 500.0, "unit": "mg"} and o["medicine"]["max_units_per_day_reference"] == 8.0


def test_medicine_pregnancy_and_children_flags():
    o = med("Ibuprofeno 400 mg x 10 tabletas")
    assert o["personal_flags"]["pregnancy"][0] == "avoid" and o["personal_flags"]["children"][0] == "caution"
    o2 = med("Aspirina 100 mg")
    assert "Reye" in " ".join(o2["personal_flags"]["children"][1])


def test_medicine_rx_flag():
    assert med("Atorvastatina 20 mg x 30 tabletas")["personal_flags"]["rx"][0] == "info"
    assert med("Isotretinoina 10 mg capsulas")["personal_flags"]["pregnancy"][0] == "avoid"


def test_medicine_no_advice_wording_and_disclaimer():
    o = med("Loratadina 10 mg")
    assert o["medicine"]["never_advice"] is True and "no es una recomendacion" in o["disclaimer"]
    low = " ".join(o["reasons"]).lower()
    assert "debe tomar" not in low and "tome " not in low


def test_medicine_unknown_active_is_honest():
    o = med("Zorvex 25 mg tabletas")
    assert o["band"] == "Informacion" and o["medicine"]["active_ingredients"] == [] and o["confidence"] < 0.5


def test_medicine_brand_names_resolve():
    assert med("Advil Max dolor fuerte capsulas")["medicine"]["active_ingredients"][0]["name"].startswith("Ibuprofeno")
    assert med("Dolex Ninos jarabe")["medicine"]["active_ingredients"][0]["name"].startswith("Acetaminofen")


def test_vitamin_filed_as_medicine_routes_to_supplement():
    o = med("Vitamina B12 Solgar 500Mcg X 100 Tabletas")
    assert o["kind"] == "suplemento" and o["score"] is not None


def test_topical_medicine_not_dropped_as_cosmetic():
    o = med("Virex Aciclovir 5 % Ungüento Tubo 15 g")
    assert o["kind"] == "medicamento"


def test_misfiled_in_medicine_pet_and_razor():
    assert med("Advantix Antiparasitario Perros Pipeta")["band"] == "Sin datos"
    assert med("Cuchilla de afeitar MACH 3")["band"] == "Sin datos"


# ---------------------------------------------------------------- routing helper
def test_looks_like_supplement_routing():
    assert looks_like_supplement({"name": "VITAFER-L"}) and looks_like_supplement({"name": "Gomitas Vitamina D x60"})
    assert looks_like_supplement({"name": "Melatonina 5 mg Sleep Gummies 60 Gomas"})
    assert not looks_like_supplement({"name": "Shampoo con vitamina E"}) and not looks_like_supplement({"name": "Pediasure Polvo 400 g"})
    assert not looks_like_supplement({"name": "Dr. Teals Melatonina Crema Corporal"})


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for k, f in tests:
        try:
            f()
        except Exception as e:  # noqa: BLE001
            fails += 1
            import traceback
            print("FAIL", k, repr(e)[:300])
            traceback.print_exc(limit=2)
    print(f"{len(tests) - fails}/{len(tests)} passed")
    sys.exit(1 if fails else 0)
