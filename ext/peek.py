"""Look at the structure of a few pages (title, h1, og, ld+json types, barcodes, image addresses). Usage: python peek.py <url> ...   robots.txt respected, one request a second."""
import re, sys, time
from urllib.parse import urlsplit
import requests, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA; R = {}
for u in sys.argv[1:]:
    b = "{0.scheme}://{0.netloc}".format(urlsplit(u))
    if b not in R:
        z = S.get(b + "/robots.txt", timeout=30); R[b] = rr.parse(z.text if z.status_code == 200 else "")
    if not rr.allowed(R[b], u): print("PEEK robots", u); continue
    r = S.get(u, timeout=40); t = r.text; time.sleep(1)
    print("PEEK", r.status_code, len(t), r.url, "challenge" if rr.is_challenge(t) else "")
    print("PEEK  title", re.findall(r"(?is)<title[^>]*>(.*?)</title>", t)[:1], "h1", [re.sub("<[^>]+>|\\s+", " ", x)[:80] for x in re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", t)[:2]], "og", re.findall(r'og:title"[^>]*content="([^"]+)', t)[:1], "ld", re.findall(r'"@type"\s*:\s*"(\w+)"', t)[:6])
    print("PEEK  ean", list(dict.fromkeys(re.findall(r"(?<!\d)770\d{10}(?!\d)", t)))[:5], "ing", bool(re.search("ingrediente", t, re.I)), "links", [x[:90] for x in dict.fromkeys(re.findall(r'href="([^"#]+)"', t)) if re.search(r"/p/|produ|/shop/|\d{3,}", x)][:12])
    print("PEEK  img", [x[:130] for x in dict.fromkeys(re.findall(r'(?:src|href|content|data-[\w-]+)="([^"]+?(?:\.(?:jpe?g|png|webp)|/web/image/)[^"]*)"', t))][:12])
