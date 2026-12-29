import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nut_rules import complete_off


def test_zero_fat_and_salt():
    n = {"energy-kcal_100g": 40, "fat_100g": 0, "carbohydrates_100g": 10, "sugars_100g": 9, "proteins_100g": 0, "salt_100g": 0.1}
    assert complete_off(n) == ["salt_over_2.5:sodium_mg", "zero_fat_g:saturated_fat_g"]
    assert n["saturated-fat_100g"] == 0 and n["sodium_100g"] == 0.04


def test_zero_not_trusted_when_energy_disagrees():
    n = {"energy-kcal_100g": 500, "fat_100g": 0, "carbohydrates_100g": 50, "proteins_100g": 5, "sodium_100g": 0.1}
    assert complete_off(n) == [] and "saturated-fat_100g" not in n


def test_read_values_never_change():
    n = {"energy-kcal_100g": 0, "fat_100g": 0, "saturated-fat_100g": 0.1, "carbohydrates_100g": 0, "proteins_100g": 0}
    assert complete_off(n) == ["zero_carbohydrates_g:sugars_g"] and n["saturated-fat_100g"] == 0.1


def test_other_key_names_untouched():
    assert complete_off({"fat_g": 0, "energy_kcal": 0}) == []
