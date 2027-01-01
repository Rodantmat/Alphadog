"""2027-01-01: shop-internal codes are never filled from foreign databases."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import listing_ingredients_job as j


def test_internal():
    for e in ("24028134", "20686154", "2000000012345"):
        assert j.INTERNAL.match(e), e
    for e in ("7702011271075", "7501052473529", "8433329157537", "0022000012345"):
        assert not j.INTERNAL.match(e), e
