import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from clean_rows import price


def test_price():
    for v, want in (("59,500", 59500), ("59.500", 59500), ("$ 1.259.500", 1259500), ("59.500,00", 59500), ("59,500.00", 59500), ("59500.00", 59500), ("59500", 59500),
                    (59500, 59500), (2.77, None), ("29.7", None), ("10.000 - 20.000", None), ("", None), ("Agotado", None), (None, None), ({}, None)):
        assert price(v) == want, v
