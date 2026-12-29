import ast, os, sys
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, D)
import store_gate as g
def R(names, pre="770", price="12000"):
    return [{"ean": f"{pre}{i:010d}", "name": n, "price_cop": price} for i, n in enumerate(names)]
FOOD = [f"Galletas de avena {i} 200 g" for i in range(40)]
def test_normal_shop():
    r = R(FOOD); assert g.judge("mercadito.com.co", r, set())[:2] == ("ok", r)
def test_weapon_and_adult():
    assert g.judge("x.com", R(FOOD[:10] + ["Funda pistola Glock 19"] * 20), set())[0] == "weapon"
    assert g.judge("x.com", R(["Vibrador rosa"] * 25), set())[0] == "adult"
def test_records_shop_keeps_only_ours():
    r = R([f"Banda {i} - Disco LP" for i in range(60)] + FOOD[:2], pre="888"); v, keep, _ = g.judge("discos.com.co", r, set())
    assert v == "mixed" and len(keep) == 2
def test_foreign():
    r = R(FOOD, pre="750"); v, keep, _ = g.judge("tienda.com.mx", r, {r[0]["ean"]})
    assert v == "foreign" and len(keep) == 1 and "price_cop" not in keep[0]
    assert g.judge("shopcolombia.com", R(FOOD, price="7.99"), set())[0] == "foreign"
def test_no_undefined_names():
    """the bug of Dec 28: a module used in a function but never imported"""
    import builtins, subprocess
    for f in ("discovery_loop.py", "store_gate.py", "ocr_batch.py", "db_retry.py", "page_crawl.py", "quarantine_source.py", "cc_hosts.py", "shared_values.py", "reference_foods.py"):
        out = subprocess.run([sys.executable, "-m", "pyflakes", os.path.join(D, f)], capture_output=True, text=True).stdout
        assert "undefined name" not in out, out
def test_artesanal_is_not_adult():
    assert g.judge("snacks.com.co", R([f"Arequipe artesanal {i} 200 g" for i in range(30)]), set())[0] == "ok"
def test_colombian_barcodes_stay():
    r = R([f"EST LOVE IS {i} x 36 G" for i in range(30)]); v, keep, _ = g.judge("adro.com.co", r, set()); assert len(keep) == 30
def test_colombian_com_with_pesos():
    assert g.judge("perfumesarabescolombia.com", R([f"Perfume Oud {i} EDP 100ml" for i in range(60)], pre="629", price="250000"), set())[0] == "ok"
def test_unclear_names_stay():
    r = R([f"Toque Seco {i}" for i in range(30)] + FOOD[:4], pre="888"); assert g.judge("garnier.com.co", r, set())[0] == "ok"
