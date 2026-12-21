"""Probe which keyless web-search / index sources answer plain requests from a GitHub runner (no evasion: a block = report and move on)."""
import re, sys, json, requests
from urllib.parse import quote, urlparse, unquote

Q = "harina de maiz colombiana tabla nutricional ingredientes"
UA = {"User-Agent": "Mozilla/5.0 (compatible; AlphaDogSaludBot/1.0; +https://github.com/Rodantmat/Alphadog)"}


def hosts(html):
    out = set()
    for m in re.findall(r'https?://[^\s"\'<>\\)]+', html):
        h = urlparse(unquote(m)).netloc.lower().split(":")[0]
        if "." in h:
            out.add(h[4:] if h.startswith("www.") else h)
    return out


TESTS = {
    "ddg_html": "https://html.duckduckgo.com/html/?q=" + quote(Q),
    "bing": "https://www.bing.com/search?q=" + quote(Q) + "&cc=co&setlang=es",
    "mojeek": "https://www.mojeek.com/search?q=" + quote(Q),
    "brave_html": "https://search.brave.com/search?q=" + quote(Q),
    "yahoo": "https://search.yahoo.com/search?p=" + quote(Q),
    "startpage": "https://www.startpage.com/do/dsearch?query=" + quote(Q),
    "ecosia": "https://www.ecosia.org/search?q=" + quote(Q),
    "yandex": "https://yandex.com/search/?text=" + quote(Q),
    "commoncrawl_cdx": "https://index.commoncrawl.org/CC-MAIN-2025-38-index?url=*.co&matchType=domain&filter=url:.*producto.*&limit=5&output=json",
    "ccindex_list": "https://index.commoncrawl.org/collinfo.json",
}
for name, url in TESTS.items():
    try:
        r = requests.get(url, headers=UA, timeout=25)
        hs = hosts(r.text)
        print(json.dumps({"engine": name, "status": r.status_code, "bytes": len(r.text), "hosts": len(hs), "sample": sorted(hs)[:8]}), flush=True)
    except Exception as e:
        print(json.dumps({"engine": name, "error": str(e)[:120]}), flush=True)
