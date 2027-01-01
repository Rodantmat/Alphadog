"""2026-12-31: the skip rule for x.com also dropped every shop whose name ends in x (villamax.com.co, achemex.com)."""
import os, re
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def rule(f, name):
    s = open(os.path.join(H, f), encoding="utf-8").read(); i = s.index(name + " = re.compile("); j = s.index("re.I)", i) + 5
    ns = {"re": re}; exec(s[i:j], ns); return ns[name]


RULES = [rule(f, n) for f, n in (("discovery_loop.py", "DENY"), ("cc_discovery.py", "DENY"), ("gemini_source_finder.py", "BLOCK"))]


def test_shops_ending_in_x_are_allowed():
    for r in RULES:
        for d in ("villamax.com.co", "achemex.com", "dolex.com.co", "supermix.com.do"):
            assert not r.search(d), d


def test_x_itself_and_blocked_shops_stay_out():
    for r in RULES:
        for d in ("x.com", "www.x.com", "farmatodo.com.co", "rappi.com.co", "mercadolibre.com.co"):
            assert r.search(d), d
