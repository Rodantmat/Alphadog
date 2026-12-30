import os, re

SRC = open(os.path.join(os.path.dirname(__file__), "..", "page_crawl.py"), encoding="utf-8").read()
NS = {"re": re}   # the crawler runs on import, so only its text functions are loaded
for a, b in (("def plain", "# a heading may"), ("ING_HEAD =", "\nPRODUCT_URL"), ("PRODUCT_URL =", "\nSKIP_URL"), ("def section(", "def products")):
    i = SRC.index(a); exec(SRC[i:SRC.index(b, i)], NS)


def ing(html):
    return NS["section"](NS["plain"](html), NS["ING_HEAD"])


def test_heading_without_colon_is_read_and_next_heading_ends_it():
    assert ing("<p><strong>Ingredientes</strong><br> Leche higienizada, sal, cuajo.</p> <p><strong>Características</strong></p><p>Fresco</p>") == "Leche higienizada, sal, cuajo."
    assert ing("<div>Ingredientes</div><div>AQUA, CETEARYL ALCOHOL, GLYCERIN</div><div>País de fabricación</div>") == "AQUA, CETEARYL ALCOHOL, GLYCERIN"


def test_colon_form_still_works_and_prose_does_not_match():
    assert ing("<p>Ingredientes: Azúcar, cacao, leche</p>") == "Azúcar, cacao, leche"
    assert ing("<p>Los mejores ingredientes para tu cocina</p>") is None


def test_product_addresses():
    for u in ("/producto/platano-130g/", "/p/x", "/galletas-festival-x-403-g/p", "/endulzantes/148123-panela.html"):
        assert NS["PRODUCT_URL"].search(u)
    for u in ("/nosotros", "/blog/por-que-comer-fibra", "/contacto"):
        assert not NS["PRODUCT_URL"].search(u)
