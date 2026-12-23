"""'Por 100 g' must never become kcal=100 (ocr_reader + ocr_reader_live text parsers, strict gate)."""
import importlib
import os
import sys
import types

import pytest

for _m in ("cv2", "numpy", "pytesseract"):
    try:
        importlib.import_module(_m)
    except ImportError:
        s = types.ModuleType(_m)
        s.ROTATE_90_CLOCKWISE = s.ROTATE_180 = s.ROTATE_90_COUNTERCLOCKWISE = 0
        sys.modules[_m] = s
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
READERS = [importlib.import_module(n) for n in ("ocr_reader", "ocr_reader_live")]
ROWS = "Grasa total 3 g Carbohidratos totales 13 g Proteina 3,1 g Sodio 36 mg"


@pytest.mark.parametrize("r", READERS)
def test_header_is_not_calories_single_column(r):
    d, _, basis = r.parse_serving_text("Informacion Nutricional Porcion 1 vaso (150 g) Calorias (kcal) Por 100 g " + ROWS)
    assert basis == "per_100"
    assert "energy_kcal" not in d


@pytest.mark.parametrize("r", READERS)
def test_value_after_header_is_read(r):
    d, _, basis = r.parse_serving_text("Informacion Nutricional Calorias (kcal) Por 100 g 91 " + ROWS)
    assert (basis, d["energy_kcal"]) == ("per_100", 91.0)


@pytest.mark.parametrize("r", READERS)
@pytest.mark.parametrize("cal", ["Calorias 45 g", "Calorias 30 ml", "Calorias (kcal) Por 100 ml", "Calorias (kcal) Por 1009"])
def test_gram_or_ml_figure_is_not_calories(r, cal):
    d, _, _ = r.parse_serving_text("Informacion Nutricional " + cal + " " + ROWS)
    assert "energy_kcal" not in d


@pytest.mark.parametrize("r", READERS)
def test_inline(r):
    out = r.parse_inline("Informacion Nutricional (100 g): Calorias (kcal) Por 100 g 91, " + ROWS)
    assert out["per_100"]["energy_kcal"] == 91
    out = r.parse_inline("Informacion Nutricional (100 g): Calorias (kcal) Por 100 g, " + ROWS)
    assert "energy_kcal" not in out["per_100"]


@pytest.mark.parametrize("r", READERS)
def test_kcal_100_needs_macro_proof(r):
    assert "energy_kcal" not in r.drop_unproven_kcal100({"energy_kcal": 100, "fat_g": 3, "carbohydrates_g": 13, "protein_g": 3.1})
    assert "energy_kcal" not in r.drop_unproven_kcal100({"energy_kcal": 100, "fat_g": 3})
    assert r.drop_unproven_kcal100({"energy_kcal": 100, "fat_g": 0, "carbohydrates_g": 24, "protein_g": 1})["energy_kcal"] == 100


def test_strict_gate():
    n = {"energy_kcal": 100, "fat_g": 3, "carbohydrates_g": 13, "protein_g": 3.1}
    assert READERS[0]._strict_ok({"nutrition_per_100": n}) is False
