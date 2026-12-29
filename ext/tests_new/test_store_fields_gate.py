"""Full store lists that looked like prose (2026-12-29); shortened ones stay refused."""
import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import listing_ingredients_job as L


GOOD = ("Agua Tomate triturado en cubitos Cebolla Vinagre Sal Ajo granulado Cilantro Pimienta negra Harina de almendras huevos chocolate min masa cacao maltitol manteca "
        "emulsionante lecitina soya mantequilla sin sal maltodextrina carbonatada acidulante acido citrico sabores artificial y natural edulcorantes artificiales acesulfame "
        "sucralosa conservante benzoato sodio colorantes trigo enriquecida vitamina niacina hierro azucar cocoa grasa vegetal palma avena naturales carne cerdo tocino "
        "proteina animal especias mezcla para saborizar acentuador sabor extractos aromas cafeina aspartamo acesulfamo zinc colina vitaminas minerales maiz")


@pytest.fixture(autouse=True)
def vocab(monkeypatch):
    monkeypatch.setattr(L, "VOCAB", set(L.re.findall(r"[a-z]{3,}", L.fold(GOOD))))


def ok(text, name="x", domain="food"):
    return L.check_field(text, name, domain)[1] == "ok"


@pytest.mark.parametrize("t", [
    "Agua 50%, Tomate triturado 20%, Tomate en cubitos 15%, Cebolla 5%, Vinagre 2%, Sal <1%, Ajo granulado < 1%, Cilantro < 1%, Pimienta negra <1%",
    "Harina de almendras, huevos, chocolate 58% mín (masa de cacao, maltitol, manteca de cacao, emulsionante lecitina de soya), mantequilla sin sal, maltodextrina",
    "Agua carbonatada, acidulante (ácido cítrico), sabores (artificial y natural), edulcorantes artificiales (acesulfame k y sucralosa), conservante (benzoato de sodio) y colorantes artificiales"])
def test_full_lists_pass(t):
    assert ok(t)


@pytest.mark.parametrize("t", [
    "['DHA', 'ARA', 'Zinc', 'Hierro', 'Colina', 'Vitaminas', 'Minerales', 'Prebióticos (galactooligosacáridos y polidextrosa)']",
    "Acidulantes, Edulcorantes, Aspartamo y Acesulfamo K, Aromas (cafeína, extractos y aromas naturales).",
    "CARNE DE CERDO, AGUA Y TOCINO DE CERDO, PROTEÍNA ANIMAL, SAL, ESPECIAS, MEZCLA PARA SABORIZAR, HARINA DE TRIGO, ACENTUADOR DE SABOR ETC.",
    "Agua, Avena, Sabores naturales", "Ver etiqueta", "MAIZ",
    "Harina de trigo enriquecida (vitamina B1, vitamina B2, niacina, hierro), azúcar, sal, harina de soya, cocoa, grasa vegetal (palma), le"])
def test_shortened_lists_stay_out(t):
    assert not ok(t)


def test_plain_wheat_pasta():
    assert ok("Harina de Trigo", "Pasta Rioka Espaguetti 250 G")
    assert not ok("Harina de Trigo", "Pasta rellena de carne")
