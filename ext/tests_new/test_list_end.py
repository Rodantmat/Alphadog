"""2026-12-31: a list goes on after '[contiene niacina ...]'; the allergen notice still ends it."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ocr_reader.py"), encoding="utf-8").read()
import unicodedata
ns = {"re": re, "strip_acc": lambda s: "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))}
exec(src[src.index("STOP = r"):src.index("    m = re.search(r\"contiene\\s*:?", src.index("def parse_text"))] + "\n    return out\n", ns)
ing = lambda t: ns["parse_text"](t).get("ingredients")


def test_bracket_is_part_of_the_list():
    r = ing("INGREDIENTES: Azúcar, harina de trigo fortificada [contiene niacina, tiamina, hierro], grasa vegetal de palma, sal yodada. INFORMACIÓN ALERGÉNICA: CONTIENE TRIGO")
    assert r.startswith("Azúcar, harina") and "sal yodada" in r and "TRIGO" not in r


def test_lost_bracket():
    assert "azúcar, sal" in ing("INGREDIENTES: Harina de trigo fortificada contiene niacina, hierro, azúcar, sal. Contiene gluten.")


def test_allergen_notice_still_ends_it():
    assert ing("INGREDIENTES: Leche entera, sal, cuajo. Contiene leche. Puede contener soya") == "Leche entera, sal, cuajo"
