import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import listing_ingredients_job as j
import ing_clean_stored as c


def test_verdicts():
    j.VOCAB = set("flor manzanilla hierbabuena sabor natural loto atun sal marina curante humo madera agua harina arroz fecula maiz almidon yuca camaron vitaminas azucar pasta almendra".split())
    assert c.verdict("atún, sal marina, sal curante, humo de madera natural. PRODUCTO LISTO PARA", "Atún", "food") == ("trim", "atún, sal marina, sal curante, humo de madera natural")
    assert c.verdict("Harina de arroz, fécula de maíz, sal, almidón de yuca, camarón y", "Crema", "food")[0] == "hide"
    assert c.verdict("Agua, azúcar, pasta de almendra, vitaminas A, D, E.", "Bebida", "food")[0] == "leave"
    for t in ("NUTRICIONAL Composición por porción de 50g", "Calorías 312 Kcal, Grasa total 24 g", "Informacién Nutricional Porciôn: 1 unidad (27 g)"):
        assert c.verdict(t, "Arroz Diana", "food")[0] == "hide", t
    assert c.verdict("Agua, azúcar, sal", "Agua", "food")[0] == "leave"
