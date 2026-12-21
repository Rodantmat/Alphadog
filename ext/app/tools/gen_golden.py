"""Regenerate test/golden_food.json: Python score_food_cal outputs for a seeded sample of work/calib_sample.jsonl."""
import sys, json, random, os
here = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(here, "..", "..", "scoring"))
import score_food_cal4 as m
rows = [json.loads(l) for l in open(os.path.join(here, "..", "..", "work", "calib_sample.jsonl"))]
random.seed(7)
sel = random.sample(rows, 600)
def _p(name, cat, ing, **n):
    return {"ean": "g-" + name[:12], "name": name, "brand": "Marca", "category": cat, "ingredients": ing, "allergens": [], "nutrition": {"per_100": n}}
# run-4 data-sanity guard cases (energy placeholder, impossible sodium/sugar, kJ typed as kcal, cola with 0 sugar but 44 kcal, sauce control)
EXTRA = [
    _p("Té verde", "Bebidas / Té", "Té verde.", energy_kcal=100, fat_g=0, saturated_fat_g=0, carbohydrates_g=0, sugars_g=0, protein_g=0, sodium_mg=2, fiber_g=0),
    _p("Compota manzana", "Alimentos / Compotas", "Manzana, azúcar.", energy_kcal=100, fat_g=0.2, saturated_fat_g=0, carbohydrates_g=22, sugars_g=18, protein_g=0.3, sodium_mg=5, fiber_g=1),
    _p("Avena en hojuelas", "Despensa / Cereales", "Avena.", energy_kcal=377, fat_g=7, saturated_fat_g=1.3, carbohydrates_g=60, sugars_g=1, protein_g=13, sodium_mg=13000, fiber_g=10),
    _p("Sal marina", "Despensa / Sal", "Sal.", energy_kcal=0, fat_g=0, saturated_fat_g=0, carbohydrates_g=0, sugars_g=0, protein_g=0, sodium_mg=38000, fiber_g=0),
    _p("Leche entera", "Lácteos / Leches", "Leche.", energy_kcal=61, fat_g=3.3, saturated_fat_g=2.1, carbohydrates_g=4.8, sugars_g=4.8, protein_g=3.2, sodium_mg=1108, fiber_g=0),
    _p("Queso gouda", "Lácteos / Quesos", "Leche, sal.", energy_kcal=1240, fat_g=27, saturated_fat_g=17, carbohydrates_g=2, sugars_g=0, protein_g=25, sodium_mg=800, fiber_g=0),
    _p("Yogurt", "Lácteos / Yogures", "Leche, azúcar.", energy_kcal=100, fat_g=2.9, saturated_fat_g=1.8, carbohydrates_g=4.5, sugars_g=629, protein_g=8.3, sodium_mg=64, fiber_g=0),
    _p("Gaseosa Coca Cola botella 600 ml", "Bebidas / Gaseosas", "Agua carbonatada, azúcar, color caramelo, ácido fosfórico.", energy_kcal=44, fat_g=0, saturated_fat_g=0, carbohydrates_g=None, sugars_g=0, protein_g=0, sodium_mg=15, fiber_g=0),
    _p("Salsa picante", "Despensa / Salsas", "Agua, chile, vinagre.", energy_kcal=37, fat_g=0, saturated_fat_g=0, carbohydrates_g=6, sugars_g=0.6, protein_g=0, sodium_mg=900, fiber_g=0),
    _p("Arequipe ALPINA vaso (500 gr)", "Dulces / Arequipe", "Leche, azúcar, bicarbonato de sodio, sorbato de potasio, almidón, sal.", energy_kcal=319, fat_g=7.8, saturated_fat_g=5.6, carbohydrates_g=56, sugars_g=52, added_sugars_g=45, protein_g=6.3, sodium_mg=166, fiber_g=0),
]
sel = sel + EXTRA
json.dump([{"p": r, "e": m.score_food(r)} for r in sel], open(os.path.join(here, "..", "test", "golden_food.json"), "w"), ensure_ascii=False)
