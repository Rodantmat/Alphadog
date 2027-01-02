import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import found_pages as fp


def test_related_products_are_not_the_product():
    t = """<meta property="og:image" content="https://x.co/10493-large_default/te-hindu.jpg"/>
    <img data-image-large-src="https://x.co/10494-large_default/te-hindu.jpg"><img data-full-size-image-url="https://x.co/3861-large_default/salsa-queso.jpg">"""
    assert fp.gallery(t, "https://x.co/p") == ["https://x.co/10494-large_default/te-hindu.jpg", "https://x.co/10493-large_default/te-hindu.jpg"]


def test_page_crawl_rule():
    s = open(os.path.join(os.path.dirname(__file__), "..", "page_crawl.py"), encoding="utf-8").read(); i = s.index("def own_photos"); ns = {}
    exec(s[i:s.index("\n\ndef products(", i)], ns)
    g = ["https://x.co/2-large_default/a.jpg", "https://x.co/3-large_default/b.jpg", "https://x.co/cdn/shop/files/c.jpg"]
    assert ns["own_photos"](g, ["https://x.co/1-home_default/a.jpg"]) == [g[0], g[2]]
