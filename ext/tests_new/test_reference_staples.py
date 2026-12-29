import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import reference_foods, reference_staples as s

P = reference_foods.plain
OK = [("Café Sello Rojo x 600 g", "100% puro café", "coffee"), ("Café NESCAFÉ tradicional x170 g", "café soluble (café colombiano y de otros orígenes).", "coffee_instant"),
      ("Arroz ROA x1000 g", "100% arroz blanco seleccionado, vitamina a, gelificante carboximetil celulosa", "rice"), ("Sal Refisal 1000 G", "cloruro de sodio, fluoruro de potasio, yoduro /yodato de potasio", "salt"),
      ("Aceite Premier Girasol x 900 ml", "aceite de girasol, antioxidante tbhq, sinergista acido citrico", "oil_sunflower"), ("AZUCAR INCAUCA 2500G MORENA", "", "sugar_brown"), ("Garbanzo Diana x 500 g", "", "chickpea"),
      ("Miel de abeja LA ABEJA DORADA x350 g", "miel de abejas", "honey"), ("Almendras MANITOBA naturales 200 g", "", "almond"), ("Aromática Hindú Manzanilla 18 G X20 Unds", "", "tea_chamomile"), ("Cúrcuma BADIA 56.7 Gr", "", "turmeric")]
NO = ["Almendra de Res Cuisine & Co", "Lentejas Crunchyroll", "MACADAMIA L/ESTELAR 2LT MIMOS 1240 gr", "Escritorio Elora, café claro, ideal para espacios", "Calcetin Novarix café hombre 15-20mmhg talla M", "Café intenso EDT 100ml mujer", "Porta airtag café",
      "Máquina de café Haceb con molino integrado", "Alfajor de café 60 g", "Turrón maxti café x144 g", "Arroz natuchips (140 gr)", "Arroz con coco Diana 1 kg", "Arroz chaufa Carulla (600 gr)", "Arroz de coliflor 200 gr", "Azúcar Incauca Life Blanca x 850 g",
      "Sal REFISAL ligera en sodio", "Aceite Riquísimo x 3000 cm3", "Aceite Corporal Athos Coco 250 Ml", "Atún aceite de oliva Carlo Forte 160 g", "TE HELADO SUNTEA 12G LIMON", "Maní La Especial Tajín x 40 g", "Marañon KJU tostado con sal x100 g", "Marañón Riovalle 100 g",
      "Harina de trigo Robinson leudante 1 kg", "Miel Maple De Bary", "Filete de Salmon Ancla y Viento x 400 g", "Café Juan Valdez liofilizado dulce de leche 95 g", "Lenteja MUNDO ORGANICO Petite Carmesí (250 gr)", "Panela pulverizada 500 g",
      "Azúcar riopaila senza cero 100 und x 2 g", "Frijoles Ducal rojos enteros sin preservantes", "Aceite de coco color – 1 por 15 ml", "Café Buendia anis amarillo 8 gr x 6 u"]


def test_plain_staples_match():
    for name, ing, key in OK:
        assert s.match(P(name), P(ing), "") == key, name


def test_other_things_do_not():
    for name in NO:
        assert s.match(P(name), "", "") is None, name


def test_a_list_that_names_something_else_refuses():
    for name, ing in [("Pimienta molida El Rey x 60 g", "pimienta, harina de arroz, sal"), ("Azúcar blanca 850 g", "azucar, stevia organica"), ("Café Colcafé clásico (50 gr)", "café soluble, sabor artificial a vainilla"), ("Aceite de oliva 500 ml", "aceite de girasol, aceite de oliva")]:
        got = s.match(P(name), P(ing), "")
        assert got is None, (name, got)


def test_oil_cut_with_another_oil():
    assert s.match("aceite de oliva 500 ml", "aceite de oliva, aceite de canola", "") is None


def test_every_table_is_complete_and_marked():
    for k in s.R:
        t = s.table(k)
        assert t["source"] == "usda_reference" and "no es de la etiqueta" in t["note"]
        assert all(x in t["per_100"] for x in ("energy_kcal", "sugars_g", "saturated_fat_g", "sodium_mg", "protein_g")), k
