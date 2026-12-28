import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from column_audit import conflicts
T = "Tamaño de porción: 30 g | Citrato\nGrasa total | 19g | 5,8g\nGrasa saturada | 20g | 3,6g\nGrasa trans | 1130 mg | 340 mg\nCarbohidratos totales | 3g | 1g\nProteina | 19g | 5.7g\nSodio | 456 mg | 137mg"


def test_reyma():
    n = {"fat_g": 19, "saturated_fat_g": 2.0, "trans_fat_g": 1.13, "protein_g": 19, "sodium_mg": 456, "carbohydrates_g": 3}
    assert set(conflicts(n, T)) == {"saturated_fat_g"}
    assert conflicts({**n, "saturated_fat_g": 12}, T) == {}
