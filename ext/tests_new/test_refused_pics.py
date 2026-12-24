import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import barcode_pics as B


def test_refused_list_loaded_and_skipped():
    assert "zenu.com.co" in B.REFUSED and "www.krika.co" in B.SKIP_HOSTS
    assert B.REFUSED <= B.SKIP_HOSTS
    assert not any(h.startswith("#") or " " in h for h in B.REFUSED)


def test_refused_pattern_matches_exact_host_only():
    rx = re.compile(B._REFUSED_RX, re.I)
    assert rx.match("https://zenu.com.co/a.jpg")
    assert not rx.match("https://zenu.com.co.example.com/a.jpg")
    assert not rx.match("https://images.openfoodfacts.org/a.jpg")
    assert "img1" in B.MISSING and "img3" in B.MISSING


def test_search_result_must_be_the_same_product():
    import product_pics as P
    ean, name = "7701234567897", "Galletas Festival Fresa 403 g"
    page = "https://tienda.example/p"
    assert P.strict(ean, name, "x", f"https://cdn.example/{ean}.jpg", page, 600, 600)
    assert P.strict(ean, name, "Galletas Festival sabor Fresa 403 g", "https://cdn.example/a.jpg", page, 600, 600)
    assert not P.strict(ean, name, "Galletas Festival Chocolate 403 g", "https://cdn.example/a.jpg", page, 600, 600)
    assert not P.strict(ean, name, "Galletas Festival Fresa 200 g", "https://cdn.example/a.jpg", page, 600, 600)
    assert not P.strict(ean, name, "x", f"https://zenu.com.co/{ean}.jpg", page, 600, 600)
