import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vision_apply as v


class C:
    def __init__(self, r): self.r = r
    def execute(self, *a): return self
    def fetchone(self): return self.r


def test_only_the_same_read_is_taken_back():
    assert v.same_read(C(("j_001",)), "1", "j_001")
    assert not v.same_read(C(("h_001",)), "1", "j_001")      # another photo had the table
    assert not v.same_read(C(None), "1", "j_001")
