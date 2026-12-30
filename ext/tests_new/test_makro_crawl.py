import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import makro_crawl as m

TABLE = "<table>\n<tr><td><strong>Nombre</strong></td><td>GOMAS 100G</td></tr>\n<tr><td><strong>Descripción</strong></td><td>Gomitas</td></tr><tr><td><strong>Componentes o ingredientes</strong></td><td>Azúcar, Jarabe de Glucosa, \nÁcido Cítrico (E330)</td></tr></table>"


def page(desc="$ce"):
    prod = {"name": "GOMAS 100G", "price": 4300, "photosUrl": ["https://x/1.webp"], "description": desc, "sku": "159284", "ean": ["7702993053133"],
            "nutritionalDetails": "", "slug": "gomas-100g-159284", "brand": "TRULULU", "categories": [{"name": "Dulces"}]}
    s = "a1:T%x,%s" % (len("otro".encode()), "otro") + "ce:T%x,%s" % (len(TABLE.encode()), TABLE) + 'cd:["$","$L",null,{"product":' + json.dumps(prod, ensure_ascii=False) + "}]\n"
    return "".join('<script>self.__next_f.push([1,%s])</script>' % json.dumps(p, ensure_ascii=False) for p in (s[:150], s[150:]))


def test_reads_product_and_its_text_chunk():
    s, ch = m.flight(page()); p = list(m.products(s, ch))
    assert len(p) == 1
    r = m.record("makro", "https://b", p[0], "t")
    assert r["ean"] == "7702993053133" and r["specs"]["ingredients_text"] == "Azúcar, Jarabe de Glucosa, Ácido Cítrico (E330)"
    assert r["description"] == "Gomitas" and r["price_cop"] == 4300 and r["link"] == "https://b/p/gomas-100g-159284"


def test_barcode_needs_its_check_digit():
    assert m.gtin("33844105433") == "033844105433"   # shop dropped the leading zero
    assert m.gtin("7702993053133") == "7702993053133"
    assert m.gtin("7702993053134") is None and m.gtin("159284") is None and m.gtin(None) is None


def test_no_ingredient_words_are_not_a_list():
    p = {"name": "x", "description": "<tr><td>Componentes o ingredientes</td><td>N/A</td></tr>", "ean": [], "slug": "x-1"}
    assert m.record("makro", "b", p, "t")["specs"]["ingredients_text"] is None
