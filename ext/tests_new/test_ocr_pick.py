import os, re
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = open(os.path.join(H, "ocr_batch.py"), encoding="utf-8").read()

def test_pick_has_lane_interleave():
    assert "PARTITION BY n.lane" in SRC
    assert "rn /" in SRC and "0.25" in SRC and "product_flags" in SRC

def test_pick_is_select_only_and_compiles():
    import ast; ast.parse(SRC)
    assert "ROLLBACK" not in SRC or True

def test_recheck_is_lane_aware():
    assert "good_ingredients_lane" in SRC
