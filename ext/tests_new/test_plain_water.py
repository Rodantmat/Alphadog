import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from plain_water import is_water as w


def test_water():
    for n, i in (("Agua Cristal Con Gas Botella X 600 Ml", "Agua potable tratada y gas carbónico."), ("Agua EXITO MARCA PROPIA  (600  ml)", None), ("Agua con Gas", None), ("Agua BRISA garrafa x6000 ml", "Etiquetado: Bebida No Carbonatada que Contiene : Agua Potable Tratada.")):
        assert w(n, i), n
    for n, i in (("AGUA CRISTAL 330ML ALOE", None), ("Agua Saborizada Brisa", None), ("Agua Micellar 1025 Dokdo", None), ("Bolsa Agua Ter Calor-Frio", None), ("Agua Estéril 10 ml Corpaul", None), ("Agua Brisa 600", "Agua, azúcar"), ("Agua tónica MIL 976", None)):
        assert not w(n, i), n
