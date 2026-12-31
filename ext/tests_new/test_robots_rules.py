import os, re, sys
E = os.path.join(os.path.dirname(__file__), ".."); sys.path.insert(0, E)
import robots_rules as r

U = "https://x.co/products/a"


def test_claude_names_count_as_us():
    assert not r.allowed(r.parse("User-agent: *\nAllow: /\n\nUser-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"), U)
    assert not r.allowed(r.parse("User-agent: anthropic-ai\n\nDisallow: / # no AI\n"), U)
    assert not r.allowed(r.parse("User-agent: *\nDisallow: /products/\n"), U)


def test_open_shop():
    assert r.allowed(r.parse("User-agent: *\nDisallow: /cart\n\nUser-agent: AhrefsBot\nDisallow: /\n"), U)
    assert r.allowed(r.parse(""), U)


def test_crawlers_use_it():
    for f in ("page_crawl.py", "page_ingredients_job.py", "ean_image_probe.py", "photo_copy.py", "sitemap_probe.py"):
        assert re.search(r"robots_rules\.allowed", open(os.path.join(E, f), encoding="utf-8").read()), f


def test_soft_bot_check_is_a_refusal():
    assert r.is_challenge('<!DOCTYPE html><html lang="en"><head><meta charset="utf8"><title>One moment, please...</title>')
    assert r.is_challenge("<title>Just a moment...</title>")
    assert not r.is_challenge("<title>Galletas Ducales 294 g</title><p>One moment, please try our cookies</p>")
    assert not r.allowed(r.parse("<html><title>One moment, please...</title>"), "https://x.com/producto/a")
