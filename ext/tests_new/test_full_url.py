import os, re, sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pytest.importorskip("cv2")
_a, sys.argv = sys.argv, ["x", "0", "1", "1", "1"]
from ocr_batch import full_url as f  # noqa: E402
sys.argv = _a


def test_full_url():
    s = "https://a.co/cdn/shop/files/"
    for u in ("x_{width}x.progressive.png", "x_75x75_crop_center.png", "x_{size}.png", "x_32x32.png", "x_800x.png", "x_600x600@2x.progressive.png", "x_large.png", "x.png?width=100&height=5"):
        assert f(s + u) == s + "x.png?width=1600", u
    assert f(s + "x_{width}x.jpg?v=12") == s + "x.jpg?v=12&width=1600"
    assert f(s + "aceite_1000x_b675.png") == s + "aceite_1000x_b675.png?width=1600"
    assert f("https://c.vteximg.com.br/arquivos/ids/615218-800-450?v=6&width=800") == "https://c.vteximg.com.br/arquivos/ids/615218?v=6"
    assert f("https://b.com/wp-content/uploads/2024/a-247x296.png") == "https://b.com/wp-content/uploads/2024/a.png"
    assert f("https://b.com/other/a-247x296.png") == "https://b.com/other/a-247x296.png"
