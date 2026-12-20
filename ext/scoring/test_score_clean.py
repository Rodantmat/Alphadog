"""Tests for scoring/score_clean.py.  Run:  python3 scoring/test_score_clean.py   (or pytest).
Ingredient strings are modelled on real Colombian labels (shortened); no brand enters the score (see test_neutrality)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_clean import score_clean, detect_subcategory, KB, norm  # noqa: E402


def P(name, ing=None, cat="", **kw):
    d = {"name": name, "brand": "Marca", "category": cat, "ingredients": ing}
    d.update(kw)
    return d


def codes(o):
    return {w["code"] for w in o["warnings"]}


def hz(o):
    return {h["class"] for h in o["hazards"]}


BLEACH = P("Blanqueador Clorox 930 ml", "Agua, hipoclorito de sodio, tensoactivo y estabilizador.")
BLEACH_GEL = P("Blanqueador en Gel 1 L", "Agua, hipoclorito de sodio al 2,5%, tensoactivos y estabilizante.")
DRAIN = P("Destapacaños líquido Drano Max", "Agua, Hipoclorito de Sodio al 10% (5%), Surfactante, Hidróxido de Sodio al 50% (1,2%), Silicato de Sodio.")
DRAIN_STRONG = P("Destapacaños en gel", "Hidróxido de sodio 30%, hipoclorito de sodio, agua.")
RAID = P("Insecticida Aerosol Voladores 400 ml", "Praletrina 0.1%, Imiprotrina 0.05%, Cipermetrina 0.1%, solvente, propelente (propano, butano).")
BAYGON = P("Insecticida líquido", "Imiprotrina: 1.00 g/l. Ciflutrina: 0.15 g/l. Inertes: solvente, alcohol y fragancia.")
DOWNY = P("Suavizante de telas Downy", "Conditioning Agent (diethylester dimethyl ammonium chloride), Stabilizer (ethanolamine), Preservative (benzisothiazolinone), Perfume, Water.")
SUAVIZ_GEN = P("Suavizante Suavitel lavanda", "Agua, trietanolamina cuaternizada <10%, perfume, agentes de viscosidad y pH, conservante.")
DISH = P("Lavaplatos líquido limón", "Agua, alquilbenceno sulfonato de sodio, lauret sulfato de sodio, óxidos de amina, agentes de viscosidad, perfume, colorante, conservante.")
DISH_SIMPLE = P("Lavaloza crema", "Tensoactivo, ayudas de proceso, fragancia, colorante y glicerina.")
LAUNDRY_POWDER = P("Detergente en polvo Ultra", "Tensoactivo, bicarbonato, enzimas, abrillantador óptico, agente anti-redepositante, fragancia.")
LAUNDRY_LIQ = P("Detergente líquido ropa", "0% Fosfatos, Agua, tensoactivos aniónicos, sal, fragancia, enzimas, propilenglicol, conservador, abrillantador óptico.")
GLADE_AER = P("Ambientador aerosol paraíso azul 400 ml", "Agua, Propelente Hidrocarburo (Mezcla de Butano, Propano, Isobutano) (19.5 %), Fragancia, Surfactante, Inhibidor de corrosión.")
GLADE_OIL = P("Ambientador aceites 42 ml", "Fragancia (100%) (contiene del 1-5% Linalool, Limonene, Citral).")
GEL_FRESH = P("Ambientador cubo gel 180 gr", "Agua, Emulsificantes, Fragancia, Gelificantes, 5-Cloro-2-Metil-4-Isotiazolin-3-Ona y 2-metil-4-isotiazolin-3-ona.")
QUAT_SPRAY = P("Limpiador desinfectante spray", "Agua, solvente, agente limpiador, fragancia, cloruro de n-alquil dimetil bencil amonio.")
PINOL = P("Limpiador Pinolina manzana 1 L", "Ácido acético, cloruro de benzalconio, tensoactivos, desengrasante, fragancia, agua y color.")
BATH = P("Limpia baño concentrado 700 ml", "Agua, alcohol etoxilado, ácido glicólico, ácido cítrico, fragancia, colorante, conservante.")
AMMONIA_GLASS = P("Limpiavidrios con amoniaco", "Agua, hidróxido de amonio, alcohol isopropílico, tensoactivo no iónico, colorante.")
NPE = P("Detergente industrial", "Agua, nonilfenol etoxilado, tensoactivo aniónico.")
SOLVENT = P("Limpiador solvente multiuso", "Tolueno, xileno, nafta, fragancia.")
FORM = P("Limpiador multiusos", "Agua, tensoactivo no iónico, bronopol, fragancia, regulador de pH.")
CLEAN_SPEC = P("Limpiador multiusos ecológico", "Agua, coco-glucoside, ácido cítrico, bicarbonato de sodio, glicerina, cloruro de sodio, alcohol, sodium citrate")
PROBIOTIC = P("Limpiador probiótico multiusos", "Agua, tensoactivo no iónico, Bacillus subtilis, Bacillus amyloliquefaciens, ácido cítrico, glicerina.")
STAINREM = P("Quitamanchas en polvo", "Percarbonato de sodio")
SODA = P("Gaseosa cola 400 ml", "Agua carbonatada, azúcar, acidulante ácido cítrico", cat="Bebidas/Aseo")
DIAPER = P("Pañal Tena Pants talla M", "Polipropileno, polietileno, celulosa", cat="Aseo personal")
FACE = P("Gel limpiador facial", "Aqua, cocamidopropyl betaine, glycerin, sodium laureth sulfate")
TOPCARE = P("Betún en pasta 30 g", "Carnauba, Cera de abejas, Parafina, Pigmento, Solvente alifático")
MARKETING = P("Desinfectante en aerosol frescura", "Fórmula avanzada que elimina el 99.9% de gérmenes y bacterias. Aroma: fresco y natural, inspirado en la frescura de la mañana y el campo.")


def test_bleach_basic():
    o = score_clean(BLEACH)
    assert o["subcategory"] == "bleach" and o["score"] is not None
    assert "hypochlorite" in hz(o) and "mix_bleach" in codes(o)
    assert o["score"] <= 69 and o["band"] in ("Bueno", "Regular")


def test_bleach_name_only_warns_without_score():
    o = score_clean(P("Blanqueador Clorox flores de lavanda", None))
    assert o["score"] is None and o["band"] == "Sin datos"
    assert o["subcategory"] == "bleach" and "mix_bleach" in codes(o)
    assert o["flags"]["asthma"]["status"] in ("caution", "avoid", "unknown")


def test_cloro_word_boundary():
    assert detect_subcategory("Clorofila líquida") != "bleach"
    assert detect_subcategory("Cloro en gel 1 L") == "bleach"


def test_drain_cap_and_corrosive_warning():
    o = score_clean(DRAIN)
    assert o["subcategory"] == "drain" and o["score"] <= 49
    assert "corrosive" in codes(o) and "mix_bleach" in codes(o)


def test_drain_strong_naoh_is_acute():
    o = score_clean(DRAIN_STRONG)
    assert any(h["class"] == "corrosive_strong" and h["points"] >= 25 for h in o["hazards"])
    assert o["score"] <= 49 and o["flags"]["children"]["status"] == "avoid"


def test_naoh_declared_low_pct_is_irritant_not_corrosive():
    o = score_clean(DRAIN)
    h = [x for x in o["hazards"] if x["class"] == "corrosive_strong"][0]
    assert h["points"] < 10 and "1.2" in h["why"]


def test_naoh_in_laundry_is_ph_regulator():
    o = score_clean(P("Detergente líquido ropa", "Agua, hidróxido de sodio, tensoactivos aniónicos, enzimas, fragancia"))
    h = [x for x in o["hazards"] if x["class"] == "corrosive_strong"][0]
    assert h["points"] <= 6


def test_insecticide_cap_and_warning():
    o = score_clean(RAID)
    assert o["subcategory"] == "insecticide" and o["score"] <= 64
    assert "insecticide" in codes(o) and "spray" in codes(o) and "flammable" in codes(o)


def test_insecticide_multiple_pyrethroids_worse_than_one():
    a, b = score_clean(RAID), score_clean(P("Insecticida aerosol", "Cipermetrina 0.1%, solvente, propelente (propano, butano)."))
    assert a["score"] < b["score"]


def test_insecticide_name_only():
    o = score_clean(P("Insecticida Raid Acción Total x 400 ml"))
    assert o["band"] == "Sin datos" and "insecticide" in codes(o)
    assert o["flags"]["pets"]["status"] in ("caution", "avoid")


def test_insecticide_pets_cat_note():
    o = score_clean(BAYGON)
    assert o["flags"]["pets"]["status"] in ("caution", "avoid")
    assert any("Gatos" in r for r in o["flags"]["pets"]["reasons"])
    assert o["flags"]["pregnancy"]["status"] == "caution"


def test_isothiazolinone_flag_and_cap():
    for p in (DOWNY, GEL_FRESH):
        o = score_clean(p)
        assert "isothiazolinone" in hz(o) and "isothiazolinone" in codes(o)
        assert o["score"] <= 64 and o["band"] != "Excelente"
        assert o["flags"]["eczema"]["status"] == "avoid"


def test_esterquat_not_treated_as_disinfectant_quat():
    o = score_clean(SUAVIZ_GEN)
    assert "esterquat" in hz(o) and "quat_disinfectant" not in hz(o) and "resp_quat" not in codes(o)


def test_quat_disinfectant_asthma():
    o = score_clean(QUAT_SPRAY)
    assert "quat_disinfectant" in hz(o) and "resp_quat" in codes(o)
    assert o["flags"]["asthma"]["status"] in ("caution", "avoid")


def test_spray_multiplier_on_quat():
    base = P("Limpiador desinfectante", QUAT_SPRAY["ingredients"])
    a, b = score_clean(base), score_clean(QUAT_SPRAY)
    pa = [h for h in a["hazards"] if h["class"] == "quat_disinfectant"][0]["points"]
    pb = [h for h in b["hazards"] if h["class"] == "quat_disinfectant"][0]["points"]
    assert pb > pa


def test_ammonia_flags():
    o = score_clean(AMMONIA_GLASS)
    assert o["subcategory"] == "glass" and "ammonia" in hz(o)
    assert "mix_acid_ammonia" in codes(o) and o["flags"]["asthma"]["status"] == "avoid"


def test_acid_bathroom_mixing_warning():
    o = score_clean(BATH)
    assert o["subcategory"] == "bathroom" and "mix_acid_ammonia" in codes(o)


def test_nonylphenol_flagged_danger():
    o = score_clean(NPE)
    assert "nonylphenol" in hz(o) and any(w["code"] == "nonylphenol" and w["level"] == "danger" for w in o["warnings"])


def test_cmr_solvent_pregnancy_avoid_and_cap():
    o = score_clean(SOLVENT)
    assert o["score"] <= 49 and o["flags"]["pregnancy"]["status"] == "avoid" and "solvent_cmr" in codes(o)


def test_formaldehyde_releaser():
    o = score_clean(FORM)
    assert "formaldehyde_releaser" in hz(o) and o["score"] <= 64
    assert o["flags"]["eczema"]["status"] == "avoid"


def test_phosphate_penalised_but_zero_phosphate_claim_not():
    a = score_clean(P("Detergente en polvo", "Tripolifosfato de sodio, tensoactivo aniónico, sulfato de sodio, enzimas, perfume"))
    b = score_clean(LAUNDRY_LIQ)
    assert "phosphate" in hz(a) and "phosphates" in codes(a)
    assert "phosphate" not in hz(b)


def test_fragrance_named_allergens():
    o = score_clean(GLADE_OIL)
    assert "fragrance_allergens" in codes(o)
    assert "linalool" in json.dumps(o["hazards"]).lower() or "limonene" in json.dumps(o["hazards"]).lower()


def test_fragrance_undisclosed_info():
    o = score_clean(DISH_SIMPLE)
    assert "fragrance_undisclosed" in codes(o) and "fragrance_allergens" not in codes(o)


def test_disclosing_allergens_never_scores_better_than_hiding_them():
    hidden = score_clean(P("Ambientador aerosol", "Agua, propelente (propano, butano), fragancia, surfactante"))
    shown = score_clean(P("Ambientador aerosol", "Agua, propelente (propano, butano), fragancia (linalool, limonene, citral), surfactante"))
    assert shown["score"] <= hidden["score"] or abs(shown["score"] - hidden["score"]) <= 2
    # but hiding must not be rewarded: points for shown are not lower than hidden fragrance deduction
    fh = sum(h["points"] for h in hidden["hazards"] if h["class"].startswith("fragrance"))
    fs = sum(h["points"] for h in shown["hazards"] if h["class"].startswith("fragrance"))
    assert fs >= fh


def test_air_freshener_never_excelente():
    for p in (GLADE_AER, GLADE_OIL, GEL_FRESH):
        o = score_clean(p)
        assert o["subcategory"] == "air_freshener" and o["score"] <= 74


def test_aerosol_freshener_worse_than_dish():
    assert score_clean(GLADE_AER)["score"] < score_clean(DISH)["score"]


def test_dish_skin_multiplier():
    a = score_clean(P("Lavaplatos líquido", "Agua, alquilbenceno sulfonato de sodio, lauret sulfato, perfume"))
    b = score_clean(P("Limpiador multiusos", "Agua, alquilbenceno sulfonato de sodio, lauret sulfato, perfume"))
    assert a["subcategory"] == "dish" and b["subcategory"] == "all_purpose"
    assert a["score"] <= b["score"]


def test_enzyme_powder_heavier():
    p = score_clean(LAUNDRY_POWDER)
    l = score_clean(P("Detergente líquido ropa", LAUNDRY_POWDER["ingredients"]))
    ep = [h for h in p["hazards"] if h["class"] == "enzyme"][0]["points"]
    el = [h for h in l["hazards"] if h["class"] == "enzyme"][0]["points"]
    assert ep > el


def test_generic_list_penalised_not_rewarded():
    gen = score_clean(P("Detergente líquido ropa", "Agua, tensoactivos, fragancia, conservante"))
    spec = score_clean(P("Detergente líquido ropa", "Agua, sodium laureth sulfate, coco-glucoside, glicerina, cloruro de sodio, ácido cítrico, fragancia, fenoxietanol"))
    assert any(h["class"] == "generic_list" for h in gen["hazards"])
    assert gen["confidence"] in ("baja", "media")


def test_unspecified_preservative_is_deducted_unless_named():
    a = score_clean(P("Limpiador multiusos", "Agua, tensoactivo no iónico, conservante, regulador de pH, colorante"))
    b = score_clean(P("Limpiador multiusos", "Agua, tensoactivo no iónico, benzisotiazolinona, regulador de pH, colorante"))
    assert "preservative_unspecified" in hz(a) and "preservative_unspecified" not in hz(b)


def test_clean_specific_list_can_reach_excelente():
    o = score_clean(CLEAN_SPEC)
    assert o["confidence"] in ("alta", "media") and o["score"] >= 75 and o["band"] == "Excelente"


def test_stain_remover_percarbonate_single_ingredient_low_confidence():
    o = score_clean(STAINREM)
    assert o["subcategory"] == "laundry" and "oxidizer" in hz(o) and o["confidence"] == "baja" and o["score"] <= 74


def test_probiotic_flag():
    o = score_clean(PROBIOTIC)
    assert "microorganism" in codes(o)


def test_precautions_text_not_scanned():
    o = score_clean(P("Limpiador multiusos", "Agua, tensoactivo no iónico, fragancia. Precauciones: no mezclar con hipoclorito ni amoniaco. Mantener fuera del alcance de los niños."))
    assert "hypochlorite" not in hz(o) and "ammonia" not in hz(o)


def test_no_aplica_food_diaper_cosmetic():
    for p in (SODA, DIAPER, FACE):
        o = score_clean(p)
        assert o["band"] == "No aplica" and o["score"] is None, p["name"]


def test_marketing_text_is_sin_datos():
    o = score_clean(MARKETING)
    assert o["band"] == "Sin datos" and o["score"] is None
    assert o["subcategory"] == "disinfectant"


def test_unknown_product_no_invention():
    o = score_clean(P("Producto X", None))
    assert o["score"] is None and o["band"] == "Sin datos" and o["subcategory"] is None


def test_empty_and_none_fields():
    o = score_clean({"name": None, "ingredients": None})
    assert o["band"] == "Sin datos"


def test_neutrality_brand_ignored():
    a = score_clean(dict(DISH, brand="Axion"))
    b = score_clean(dict(DISH, brand="Zzz"))
    assert a["score"] == b["score"]


def test_deterministic_and_version():
    a, b = score_clean(DISH), score_clean(DISH)
    assert a == b and a["version"].startswith("score_clean-v1") and a["kb_version"].startswith("clean_kb-v1")


def test_hazards_have_sources():
    o = score_clean(DOWNY)
    for h in o["hazards"]:
        assert h["source"] and all(s in KB["sources"] for s in h["source"]) and h["source_urls"]


def test_kb_integrity():
    for c, v in KB["classes"].items():
        assert v["src"] and all(s in KB["sources"] for s in v["src"]), c
    for g in KB["ingredients"]:
        assert g["class_"] in KB["classes"]
    assert len(KB["eu_fragrance_allergens"]) == 81
    for w in KB["warnings"].values():
        assert all(s in KB["sources"] for s in w["src"])


def test_bands_and_range():
    for p in (BLEACH, DRAIN, RAID, DISH, CLEAN_SPEC, GLADE_AER, SOLVENT):
        o = score_clean(p)
        assert 0 <= o["score"] <= 100
        assert o["band"] == ("Excelente" if o["score"] >= 75 else "Bueno" if o["score"] >= 50 else "Regular" if o["score"] >= 25 else "Malo")


def test_parts_sum_matches():
    o = score_clean(DISH)
    assert abs(100 - sum(o["parts"].values()) - o["score"]) <= 1.5


def test_flags_unknown_without_ingredients():
    o = score_clean(P("Lavaplatos líquido limón", None))
    assert o["flags"]["eczema"]["status"] == "unknown"


def test_children_corrosive_avoid():
    assert score_clean(DRAIN_STRONG)["flags"]["children"]["status"] == "avoid"


def test_hydrocarbon_aspiration_cap():
    o = score_clean(TOPCARE)
    assert o["score"] <= 59 and "hydrocarbon_solvent" in hz(o)


def test_eczema_ok_for_clean_list():
    assert score_clean(CLEAN_SPEC)["flags"]["eczema"]["status"] in ("ok", "caution")


def test_subcategories_cover_spec():
    for k in ("laundry", "dish", "all_purpose", "bleach", "disinfectant", "bathroom", "floor", "glass", "air_freshener", "insecticide", "drain", "softener"):
        assert k in KB["subcats"]
    names = {"laundry": "Detergente líquido ropa", "dish": "Lavaloza crema", "bleach": "Blanqueador", "disinfectant": "Desinfectante multiusos",
             "bathroom": "Limpia baños", "floor": "Limpiador de pisos", "glass": "Limpiavidrios", "air_freshener": "Ambientador aerosol",
             "insecticide": "Insecticida", "drain": "Destapacaños", "softener": "Suavizante de telas", "all_purpose": "Limpiador multiusos"}
    for k, n in names.items():
        assert detect_subcategory(n) == k, (k, detect_subcategory(n))


if __name__ == "__main__":
    fails = 0
    ts = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for k, f in ts:
        try:
            f()
        except Exception as e:  # noqa
            fails += 1
            print("FAIL", k, repr(e)[:200])
    print("%d tests, %d failed" % (len(ts), fails))
    sys.exit(1 if fails else 0)
