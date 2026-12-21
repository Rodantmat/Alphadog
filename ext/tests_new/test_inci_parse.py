"""Unit tests with REAL strings pulled by SELECT from cpdb (tests/real_strings.json, 2026-12-20)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import inci_parse as ip

R = json.load(open(os.path.join(HERE, "real_strings.json"), encoding="utf-8"))


def test_html_ul_list_inci_pc():
    r = R["listing_html_ul_inci"]
    g = ip.extract(r["description"], "pc", "description")
    assert g and g["quality"] == "inci" and g["confidence"] == "high"
    assert g["ingredients"].startswith("Water, Cocamidopropyl Betaine, Sodium Laureth Sulfate")
    assert "Modo" not in g["ingredients"] and "<" not in g["ingredients"]
    assert g["n_items"] >= 15 and g["directions"].startswith("Aplica sobre el cabello")


def test_html_ul_list_spanish_pc_stops_at_modo_de_uso():
    g = ip.extract(R["listing_html_ul_es"]["description"], "pc", "description")
    assert g and g["ingredients"].startswith("Talco, Mica, Zinc Estearato")
    assert g["ingredients"].endswith("Óxidos de Hierro")


def test_textile_composition_rejected():
    assert ip.extract(R["listing_textile"]["description"], "clean", "description") is None


def test_marketing_prose_rejected():
    assert ip.extract(R["listing_marketing"]["description"], "pc", "description") is None


def test_highlighted_actives_not_taken_as_full_list():
    # 'Oliva., Lavanda., Saponaria.' = key actives, not the INCI list
    g = ip.extract(R["listing_apivita_actives"]["description"], "clean", "description")
    assert g is None or g["confidence"] != "high"
    assert ip.extract(R["listing_reuzel_key_actives"]["description"], "pc", "description") is None


def test_composicion_heading_ocr_cleaning():
    g = ip.extract(R["ocr_composicion_tld"]["ocr"], "clean", "ocr")
    assert g and g["heading"] in ("composicion", "ingredientes")
    assert g["ingredients"] == "Fragancia, alcohol, solvente y colorante"
    assert g["quality"] == "generic" and g["confidence"] == "high"


def test_lane_gate_accepts_generic_cleaning_list_that_food_gate_rejected():
    # stored as ingredients_low_quality=true by the food-vocabulary gate (examples: Axion lavaplatos)
    r = R["ocr_axion_lowq"]
    assert r["lowq"] == "true"
    ok, ratio, q = ip.good_ingredients_lane("Agua, Alquilbenceno sulfonato de sodio <20%, Lauret sulfato de sodio <20%", "clean")
    assert ok and ratio >= 0.9 and q == "generic"


def test_lane_gate_rejects_garbage_and_prose():
    for junk in ("SOLGAR SCIENCE. YOUR HEALTH", "Fight Bad Breath in the Mouth and Gut Made with REAL Chicken 23 Pieces For SMALL Dogs",
                 "4 ke 48H NATURALES ? Visio aer", "Ansa Corera Hyooprates Payactutane Lp FESS don 3 Rsyocts Sukejate"):
        assert not ip.good_ingredients_lane(junk, "pc")[0]


def test_noisy_ocr_inci_is_not_high_confidence_unless_clean():
    g = ip.extract(R["ocr_inci_noisy"]["ocr"], "pc", "ocr")
    assert g is not None            # list is found
    # OCR needs ratio >= 0.9 for 'high'
    assert (g["confidence"] == "high") == (g["ratio"] >= 0.9 and g["n_items"] >= 8 and g["quality"] == "inci")


def test_medicine_composition_never_high():
    g = ip.extract(R["ocr_medicine_reminyl"]["ocr"], "pc", "ocr")
    assert g is None or g["confidence"] != "high"


def test_supp_facts_scoop_table_with_serving():
    sf = ip.parse_supp_facts(R["ocr_glutamine_facts"]["ocr"])
    # single-nutrient glutamine label has one row: not accepted as a table (needs >=2 rows)
    assert sf is None or ip.validate_supp_facts(sf)


def test_supp_facts_vitamin_table_real_ocr():
    sf = ip.parse_supp_facts(R["ocr_nuclear_facts"]["ocr"])
    assert sf and ip.validate_supp_facts(sf)
    assert sf["serving_size"].startswith("1 Scoop") and sf["servings_per_container"] == 15
    names = {r["name"]: r for r in sf["rows"]}
    assert names["Vitamina C"]["amount"] == 100 and names["Vitamina C"]["unit"] == "mg" and names["Vitamina C"]["dv_pct"] == 167
    assert names["Vitamina B3"]["amount"] == 35 and names["Vitamina B3"]["dv_consistent"] is True
    # OCR-damaged rows (B6 '5 ma', B12 '1667%') are rejected rather than guessed
    assert "Vitamina B6" not in names and "Vitamina B12" not in names
    assert sf["rows_rejected"] >= 1 and sf["confidence"] in ("medium", "low")


def test_supp_facts_macro_only_food_panel_rejected():
    txt = "Información Nutricional Tamaño de porción 1 vaso (200 ml) Calorías 90 kcal Grasa total 0 g Carbohidratos 25 g Azúcares 25 g Proteína 0 g Sodio 40 mg"
    assert ip.parse_supp_facts(txt) is None


def test_supp_facts_unit_slip_and_dv_mismatch_dropped():
    txt = "Supplement Facts Serving Size: 1 capsule Servings Per Container 30 Vitamin C 500 mg 556% Vitamin D 50 mg 250% Zinc 15 mg 136% Magnesium 100 mg 25%"
    sf = ip.parse_supp_facts(txt)
    assert sf and sf["rows_rejected"] >= 1                       # 'Vitamin D 50 mg' is an impossible unit
    assert "Vitamina D" not in {r["name"] for r in sf["rows"]}
    assert {"Vitamina C", "Zinc", "Magnesio"} <= {r["name"] for r in sf["rows"]}
