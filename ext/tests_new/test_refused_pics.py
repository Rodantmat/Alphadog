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


class _R:
    def __init__(self, code, headers=None):
        self.status_code, self.headers = code, headers or {}


def test_picture_download_waits_when_asked_and_stops_on_refusal(monkeypatch):
    import barcode_pics as B
    slept, answers = [], [_R(429, {"Retry-After": "7"}), _R(200)]
    monkeypatch.setattr(B.time, "sleep", slept.append)
    monkeypatch.setattr(B.requests, "get", lambda *a, **k: answers.pop(0))
    assert B.Pace().get("https://h.example/a.jpg").status_code == 200 and 7 in slept
    answers[:] = [_R(403)]
    assert B.Pace().get("https://h.example/a.jpg").status_code == 403 and not answers
    answers[:] = [_R(429, {"Retry-After": "3600"})]
    assert B.Pace().get("https://h.example/a.jpg").status_code == 429 and not answers


def test_store_cdn_names_share_one_slow_queue():
    import barcode_pics as B
    a, b = B.limit_group("carulla.vteximg.com.br"), B.limit_group("metroio.vteximg.com.br")
    assert a == b and a[1] >= 5
    assert B.limit_group("images.openfoodfacts.org") == ("images.openfoodfacts.org", 1.0)


def test_store_picture_cdn_is_left_alone():
    import barcode_pics as B
    assert B.cdn_off("carulla.vteximg.com.br")
    assert not B.cdn_off("images.openfoodfacts.org")
