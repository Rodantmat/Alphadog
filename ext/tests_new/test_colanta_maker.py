import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import colanta_maker as c


def test_table_picture_and_title():
    h = '<h1 class="x">Salchichón Fino Colanta</h1><div class="elementor-element campo-tabla elementor-widget" data-id="1"> <a class="elementor-button" href="https://colanta.com/wp-content/uploads/Salchichon-Fino-125-g-Tabla-1252-x-687-1.jpg"> <span>Ver tabla nutricional</span></a></div><div class="campo-tabla"> <a class="b" role="button">Ver</a></div>'
    assert c.page(h) == ("Salchichón Fino Colanta", [("Salchichon Fino 125 g", "https://colanta.com/wp-content/uploads/Salchichon-Fino-125-g-Tabla-1252-x-687-1.jpg")])


def test_same_words_only():
    k = c.core
    assert k("QUESO MOZARELLA COLANTA 250G") == k("Queso tipo Mozzarella Colanta") == k("QUESO MOZZARELLA COLANTA TAJADO 1KG")
    assert k("Queso mozzarella búfala Colanta x 450g") != k("Queso tipo Mozzarella Colanta")
    assert k("Yogurt de Mora Colanta x 150 g") != k("Yogur Kid Colanta de Mora")
    assert k("Leche Colanta Semidescremada Bolsa 900ml") != k("Leche UHT Deslactosada Colanta")
