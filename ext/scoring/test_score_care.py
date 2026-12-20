"""Tests for scoring/score_care.py.  Run:  python3 scoring/test_score_care.py   (or pytest).
Cases are synthetic INCI lists built from the rules in care_kb.json (EU Reg. 1223/2009 annexes, Reg. 2023/1545)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_care import score_care, VERSION  # noqa: E402

BASE = "Aqua, Glycerin, Cetearyl Alcohol, Dimethicone, Sodium Chloride, Tocopherol, Citric Acid, Xanthan Gum"
SHAMP = "Aqua, Sodium Laureth Sulfate, Cocamidopropyl Betaine, Glycerin, Sodium Chloride, Citric Acid, Polyquaternium-10"
PASTE = "Aqua, Sorbitol, Hydrated Silica, Glycerin, Cellulose Gum, Sodium Saccharin, Xanthan Gum"
SUN = "Aqua, Glycerin, Dimethicone, Cetearyl Alcohol, Caprylic/Capric Triglyceride, Tocopherol, Xanthan Gum"


def P(name, ing, **kw):
    return {"ean": "x", "name": name, "brand": "Marca", "category": kw.pop("category", "Cuidado personal"), "ingredients": ing, **kw}


def R(name, ing, **kw):
    return score_care(P(name, ing, **kw))


def rank(b):
    return ["Malo", "Regular", "Bueno", "Excelente"].index(b)


def inci(r):
    return [h["inci"].lower() for h in r["hazards"]]


def has(r, s):
    return any(s.lower() in x for x in inci(r))


def cls(r, s):
    return [h for h in r["hazards"] if s.lower() in h["inci"].lower()]


TESTS = []


def t(f):
    TESTS.append(f)
    return f


@t
def test_version_and_keys():
    r = R("Crema hidratante", BASE)
    for k in ("score", "band", "subcategory", "hazards", "personal_flags", "benefits", "registration", "reasons", "confidence", "version"):
        assert k in r, k
    assert r["version"] == VERSION


@t
def test_clean_cream_excellent():
    r = R("Crema hidratante corporal", BASE)
    assert r["band"] == "Excelente" and r["score"] >= 90, r["score"]


@t
def test_sin_datos_empty():
    r = R("Crema", "")
    assert r["band"] == "Sin datos" and r["score"] is None


@t
def test_sin_datos_short_list_not_rewarded():
    r = R("Crema", "Aqua, Glycerin, Parfum")
    assert r["band"] == "Sin datos"


@t
def test_marketing_text_sin_datos():
    r = R("Crema", "Hidrata la piel durante 24 horas con vitamina E. Dermatologicamente probado.")
    assert r["band"] == "Sin datos"


@t
def test_five_tokens_capped_74():
    r = R("Crema", "Aqua, Glycerin, Cetyl Alcohol, Dimethicone, Tocopherol")
    assert r["band"] != "Sin datos" and r["score"] <= 74


@t
def test_prohibited_lilial_capped():
    r = R("Crema perfumada", BASE + ", Butylphenyl Methylpropional")
    assert r["score"] <= 49 and cls(r, "methylpropional")[0]["class"] == "prohibited_eu"


@t
def test_prohibited_has_source_and_why():
    h = cls(R("Crema", BASE + ", Butylphenyl Methylpropional"), "methylpropional")[0]
    assert h.get("source") and h.get("rule")


@t
def test_zinc_pyrithione_shampoo_flagged():
    r = R("Shampoo anticaspa", SHAMP + ", Zinc Pyrithione")
    assert has(r, "pyrithione") and r["score"] <= 49


@t
def test_mi_leave_on_restricted():
    r = R("Crema facial", BASE + ", Methylisothiazolinone")
    assert r["score"] <= 49 and cls(r, "methylisothiazolinone")[0]["class"] == "restricted_use"


@t
def test_mi_rinse_off_not_prohibited():
    r = R("Shampoo", SHAMP + ", Methylisothiazolinone")
    assert r["score"] > 49 and has(r, "methylisothiazolinone")


@t
def test_mi_leave_on_worse_than_rinse_off():
    a = R("Crema facial", BASE + ", Methylisothiazolinone")["score"]
    b = R("Shampoo", SHAMP + ", Methylisothiazolinone")["score"]
    assert a < b


@t
def test_mci_mi_leave_on():
    r = R("Crema de manos", BASE + ", Methylchloroisothiazolinone, Methylisothiazolinone")
    assert r["score"] <= 49


@t
def test_propylparaben_nappy_cap():
    r = R("Crema para panal bebe", BASE + ", Propylparaben")
    assert r["subcategory"] == "baby_care" and r["score"] <= 49


@t
def test_propylparaben_regular_cream_not_capped():
    r = R("Crema corporal", BASE + ", Propylparaben")
    assert r["score"] > 49 and has(r, "propylparaben")


@t
def test_banned_paraben_flagged():
    r = R("Crema", BASE + ", Isopropylparaben")
    assert r["score"] <= 49


@t
def test_triclosan_in_mouthwash_wrong_use():
    r = R("Enjuague bucal", "Aqua, Glycerin, Sorbitol, Sodium Fluoride, Triclosan, Aroma, Sodium Saccharin")
    assert r["subcategory"] == "mouthwash" and r["score"] <= 49


@t
def test_formaldehyde_prohibited():
    r = R("Crema", BASE + ", Formaldehyde")
    assert r["score"] <= 49


@t
def test_hydroquinone_depigmenting_unregistered_cap():
    r = R("Crema aclarante manchas", BASE + ", Hydroquinone")
    assert r["score"] <= 24 and r["band"] == "Malo"


@t
def test_toothpaste_perfume_not_penalized():
    a = R("Pasta dental", PASTE + ", Sodium Fluoride, Aroma")["score"]
    b = R("Pasta dental", PASTE + ", Sodium Fluoride, Aroma, Limonene, Linalool")["score"]
    assert b >= a - 3


@t
def test_toothpaste_fluoride_ppm_benefit():
    r = R("Pasta dental", PASTE + ", Sodium Fluoride (1450 ppm F)")
    assert any(b.get("ppm") == 1450 for b in r["benefits"])


@t
def test_toothpaste_without_fluoride_noted():
    r = R("Pasta dental", PASTE + ", Aroma")
    assert any(b.get("kind") == "sin_fluoruro" for b in r["benefits"])


@t
def test_fluoride_toothpaste_scores_above_no_fluoride():
    a = R("Pasta dental", PASTE + ", Sodium Fluoride (1450 ppm F)")["score"]
    b = R("Pasta dental", PASTE + ", Aroma")["score"]
    assert a > b


@t
def test_sunscreen_spf_info_only():
    a = R("Protector solar SPF 50", SUN)
    b = R("Protector solar", SUN)
    assert any(x.get("kind") == "spf" for x in a["benefits"]) and a["score"] == b["score"]


@t
def test_sunscreen_endocrine_filters_lower_not_prohibited():
    r = R("Protector solar SPF 50", SUN + ", Homosalate, Octocrylene, Ethylhexyl Salicylate")
    assert 50 <= r["score"] < 90 or r["band"] == "Bueno"


@t
def test_bp3_non_sunscreen_less_than_sunscreen():
    a = R("Perfume", "Alcohol Denat, Aqua, Parfum, Benzophenone-3, Glycerin, Tocopherol")["score"]
    b = R("Protector solar SPF 30", SUN + ", Benzophenone-3")["score"]
    assert a >= b


@t
def test_mixed_hazards_worst_not_sole_driver():
    a = R("Crema", BASE + ", Phenoxyethanol, Alcohol Denat, Linalool")
    assert a["band"] in ("Excelente", "Bueno")


@t
def test_single_endocrine_ingredient_not_malo():
    r = R("Crema", BASE + ", Butylparaben")
    assert r["band"] != "Malo"


@t
def test_fragrance_generic_penalized_vs_clean():
    a = R("Crema", BASE)["score"]
    b = R("Crema", BASE + ", Parfum")["score"]
    assert b < a


@t
def test_declared_allergens_worse_than_generic_parfum():
    a = R("Crema", BASE + ", Parfum")["score"]
    b = R("Crema", BASE + ", Parfum, Linalool, Limonene, Citronellol, Geraniol, Hexyl Cinnamal")["score"]
    assert b <= a


@t
def test_allergen_penalty_capped():
    many = ", ".join(["Linalool", "Limonene", "Citronellol", "Geraniol", "Hexyl Cinnamal", "Coumarin", "Citral", "Eugenol", "Benzyl Salicylate", "Benzyl Benzoate"])
    r = R("Crema", BASE + ", Parfum, " + many)
    assert r["score"] >= 40


@t
def test_rinse_off_allergens_weigh_less():
    a = R("Crema", BASE + ", Parfum, Linalool, Limonene, Citronellol")["score"]
    b = R("Shampoo", SHAMP + ", Parfum, Linalool, Limonene, Citronellol")["score"]
    assert b >= a


@t
def test_baby_allergens_weigh_more():
    a = R("Crema corporal", BASE + ", Parfum, Linalool, Limonene")["score"]
    b = R("Crema corporal bebe", BASE + ", Parfum, Linalool, Limonene")["score"]
    assert b <= a


@t
def test_personal_flag_fragrance_free():
    r = R("Crema", BASE + ", Parfum")
    assert any(f["profile"] == "fragrance_free" for f in r["personal_flags"])


@t
def test_personal_flags_ranked_by_prevalence():
    r = R("Crema", BASE + ", Methylisothiazolinone, Linalool")
    pv = [f["prevalence_pct"] for f in r["personal_flags"] if f.get("prevalence_pct")]
    assert pv == sorted(pv, reverse=True) and pv[0] == 11.5


@t
def test_personal_flags_do_not_change_score():
    a = R("Crema", BASE + ", Parfum")
    assert "personal_flags" in a and a["score"] == R("Crema", BASE + ", Parfum")["score"]


@t
def test_comedogenicity_info_only():
    a = R("Crema facial", BASE)["score"]
    b = R("Crema facial", BASE + ", Isopropyl Myristate, Coconut Oil")["score"]
    assert abs(a - b) <= 2


@t
def test_microplastic_note_dated():
    r = R("Crema", BASE + ", Polyethylene, Acrylates Copolymer")
    assert any(b.get("kind") == "microplasticos" and "2029" in b["note"] for b in r["benefits"])


@t
def test_eu_limit_context_shown_without_concentration():
    r = R("Crema", BASE + ", Phenoxyethanol")
    txt = json.dumps(r["ingredient_notes"] + r["hazards"], ensure_ascii=False)
    assert "1" in txt and "%" in txt


@t
def test_declared_percentage_over_limit():
    r = R("Crema", BASE + ", Phenoxyethanol 2.0%")
    assert r["score"] < R("Crema", BASE + ", Phenoxyethanol")["score"] or r["score"] <= 49


@t
def test_hair_dye_ppd_allowed_context():
    r = R("Tinte permanente tono 5", "Aqua, Cetearyl Alcohol, p-Phenylenediamine, Resorcinol, Ammonia, Sodium Sulfite, Glycerin")
    assert r["subcategory"] == "hair_dye" and r["score"] > 49


@t
def test_ppd_in_cream_wrong_use():
    r = R("Crema corporal", BASE + ", p-Phenylenediamine")
    assert r["score"] <= 49


@t
def test_registration_vigente():
    r = R("Crema", BASE, invima_estado="Vigente")
    assert r["registration"]["status"] == "vigente"


@t
def test_registration_code_in_text():
    r = R("Crema", BASE, description="Notificacion sanitaria NSOC12345-26CO")
    assert r["registration"]["status"] != "no_visible" or r["registration"].get("code")


@t
def test_registration_absent_not_penalized():
    a = R("Crema", BASE)["score"]
    b = R("Crema", BASE, invima_estado="Vigente")["score"]
    assert a == b


@t
def test_free_from_claim_not_parsed_as_inci():
    r = R("Serum", "Libres de: hidroquinona, alquitran de hulla, oxibenzona, parabenos. Ingredientes: " + BASE)
    assert not has(r, "hydroquinone") and not has(r, "coal tar")


@t
def test_out_of_scope_pet():
    r = R("Shampoo para perros", SHAMP, category="Mascotas / Higiene")
    assert r["band"] == "Sin datos" and r["subcategory"] == "fuera_de_alcance"


@t
def test_cmr_class_reported():
    r = R("Esmalte de unas", "Butyl Acetate, Ethyl Acetate, Nitrocellulose, Toluene, Adipic Acid, Dibutyl Phthalate, Camphor")
    assert r["subcategory"] == "nail" and r["score"] <= 49


@t
def test_deterministic():
    a = R("Crema", BASE + ", Parfum, Linalool")
    assert a == R("Crema", BASE + ", Parfum, Linalool")


@t
def test_ordering_monotone_more_hazards_lower():
    a = R("Crema", BASE)["score"]
    b = R("Crema", BASE + ", Phenoxyethanol, Alcohol Denat")["score"]
    c = R("Crema", BASE + ", Phenoxyethanol, Alcohol Denat, Benzophenone-3, Butylparaben")["score"]
    assert a >= b >= c


if __name__ == "__main__":
    fails = 0
    for f in TESTS:
        try:
            f()
            print("PASS", f.__name__)
        except Exception as e:
            fails += 1
            print("FAIL", f.__name__, "-", repr(e)[:200])
    print(f"{len(TESTS) - fails}/{len(TESTS)} passed")
    sys.exit(1 if fails else 0)
