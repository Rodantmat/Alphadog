import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import vision_apply as V


def test_salt_words():
    f = lambda t: (V.SALT.search(t) or [None, None])[1]
    assert f("Sel 0,37 g/100 g") == "0,37" and f("Salz 1.2 g") == "1.2" and f("Sale: 0,08 g") == "0,08" and f("salt printed as 4 g") == "4"
    assert f("salt <0.01 g/100 ml") == "0.01" and f("sel < 0,1 g") == "0,1"
    assert f("salt <1 g") is None and f("Only salt printed (1 mg)") is None and f("sel 0,5 g/30 g") is None
