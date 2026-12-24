import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import match_guards as g


def test_barcodes():
    assert g.printed_barcodes("x 7 702001 049103 y") == {"7702001049103"}
    assert g.printed_barcodes("Tel +57 602 393 51 72 NSA-0014986-2023 7702001049104") == set()
    assert not g.barcode_mismatch("7702001049103", "7702001049103")
    assert not g.barcode_mismatch("7702001049103", "sin codigo")
    assert g.barcode_mismatch("7700304998036", "7702001049103")


def test_process():
    assert g.process_conflict("Leche Entera Colanta UHT", "Leche entera pasteurizada")
    assert g.process_conflict("Leche Entera Colanta 1100 ml", "Leche entera", "Leche entera pasteurizada")
    assert not g.process_conflict("Leche larga vida", "Leche ultrapasteurizada")
    assert not g.process_conflict("Yogur fresa", "Yogur fresa", "leche pasteurizada, azucar")
    assert not g.process_conflict("Leche condensada", "Leche condensada")
    assert g.process_conflict("Crema UHT", "Crema pasteurizada")


def test_names():
    known = {"7702001049103", "7702001158768"}
    assert g.other_product_ean("7702001049103", "http://x/a/7702001158768_1.jpg?v=1", known)
    assert not g.other_product_ean("7702001049103", "http://x/a/7702001049103.jpg", known)
    assert not g.other_product_ean("7702001049103", "http://x/a/25389683/photo.jpg", known)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print(n, "ok")
