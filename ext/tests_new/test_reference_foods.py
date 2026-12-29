import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import reference_foods as r
def fid(*a):
    m = r.match(*a); return m and m[0]
def test_fresh():
    assert fid("Pera importada x 12 un", "Pera") == 169118
    assert fid("HUEVO KIKES AA 30U PET", "Huevos") == 171287
    assert fid("Huevo de Codorniz Sol Naciente 24 Und", "Huevo de codorniz") == 172191
    assert fid("Lechuga romana ecológica x120gr", "Lechuga romana orgánica") == 169247
    assert fid("Mix Cebolla Cabezona Rodajas Tarrina 200 gr", "Cebolla cabezona blanca y roja") == 170000
    assert fid("CHAMPINON PORTOBELLO TAJADO 350 gr", "Champiñones portobello tajado") == 169255
    assert fid("Mango Congelado x500gr", "Mango") == 169910
    assert fid("Datiles INSUALIMENTOS 100 gr", "Dátiles", "/Bebidas, snacks y dulces/Frutos secos/Nueces") == 171726
def test_processed_refused():
    for a in [("Mango Biche Deshidratado x6", "Mango"), ("Mermelada SERI FOODS de fresa x250 g", "Fresa contenido: 250 gramos"), ("Tomates Mutti Picados En Botella x 690g", "Tomate"),
              ("Vinagre De Manzana x500mL Manzato", "100% pulpa de manzana."), ("Compota Nature Baby Manzana", "Pulpa de manzana"), ("Cilantro Badia Spices", "Cilantro"),
              ("Perejil El Rey Premium frasco x10g", "Perejil"), ("Aromática FRESCAMPO albahaca (15 gr)", "Albahaca"), ("CIRUELA SIN SEMILLA NOGAL 400G", "ciruela sin semilla"),
              ("Mix PapayaMango 300 gr", "papaya-mango"), ("Arandanos FLAVOR HOUSE (450 gr)", "Arándanos"), ("Aceite de Aguacate", "Aguacate"), ("Physalis", "Physalis"),
              ("Tomate Chonto", "Tomate, sal"), ("Yogurt", "fresa"), ("Huevos Oro DHA A-AA x 12 Und", "Huevos"), ("Lulo Bandeja", "Lulo"), ("Cebolla picada Mccormick x439g", "Cebolla picada")]:
        assert fid(*a) is None, a
def test_values_add_up():
    for _, f, d, v in r.FOODS:
        kcal, prot, fat, sat, trans, carb, fib, sug, na = v
        assert sug <= carb + 0.01 and sat <= fat and fib <= carb + 0.01, d
        assert abs(kcal - (4 * prot + 9 * fat + 4 * carb)) <= max(16, 0.35 * kcal), (d, kcal, 4 * prot + 9 * fat + 4 * carb)
