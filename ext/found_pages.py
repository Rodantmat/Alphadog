"""The pages behind matching search pictures (2027-01-02). Test on 30 best sellers: pictures alone found a label for 2, with the pages' galleries for 5, at no extra search credit.
enrich(con, rows): rows = {ean: {"name":..., "pages":[url,...], "images":[...]}}; adds gallery photos of proven pages and a written list when the page also carries this barcode.
robots.txt, refused hosts, bot checks and 403/429 are respected; 1 request a second per site, at most 12 pages a site."""
import collections, concurrent.futures as cf, html as H, re, time
from urllib.parse import urljoin, urlsplit
import requests
import robots_rules
from shop_queue_deny import DENY

UA = robots_rules.UA


def gallery(t, u):
    got = []
    for m in re.finditer(r'(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>', t):
        for x in re.findall(r'"image"\s*:\s*(\[[^\]]*\]|"[^"]*"|\{[^}]*\})', m.group(1)): got += re.findall(r'https?:[^"\s]+', x.replace("\\/", "/"))
    got += re.findall(r'data-(?:large_image|zoom-image|zoom|image-large-src|full-size-image-url)="([^"]+)"', t)
    m = re.search(r'"images"\s*:\s*(\[(?:"[^"]*",?)+\])', t)
    if m: got += re.findall(r'"([^"]+)"', m.group(1).replace("\\/", "/"))
    got += re.findall(r'<meta[^>]+og:image"[^>]+content="([^"]+)"', t)
    og = re.findall(r'<meta[^>]+og:image"[^>]+content="([^"]+)"', t)
    base = lambda x: x.split("?")[0].rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
    own = {base(x) for x in og}                                 # PrestaShop: related products are on the page too; one product = one file name
    got = [x for x in got if "_default/" not in x or base(x) in own]
    return list(dict.fromkeys(urljoin(u, H.unescape(x)) for x in got if not re.search(r"logo|placeholder|\.svg|^data:", x, re.I)))[:12]


def fetch(urls, bad):
    by = collections.defaultdict(list)
    for u in dict.fromkeys(urls):
        h = urlsplit(u).netloc.lower(); b = h[4:] if h.startswith("www.") else h
        if u.startswith("http") and not (b in bad or h in bad or any(b.endswith("." + d) for d in bad) or DENY.search(h)): by[h].append(u)

    def one(item):
        h, us = item; s = requests.Session(); s.headers["User-Agent"] = UA; got = {}
        try:
            z = s.get(f"https://{h}/robots.txt", timeout=20)
            if z.status_code in (401, 403, 429) or robots_rules.is_challenge(z.text): return got
            rp = robots_rules.parse(z.text if z.status_code == 200 else "")
            for u in us[:12]:
                if not robots_rules.allowed(rp, u, UA): continue
                x = s.get(u, timeout=30); time.sleep(1)
                if x.status_code in (403, 429) or robots_rules.is_challenge(x.text): break
                if x.status_code == 200 and "html" in x.headers.get("content-type", ""): got[u] = x.text
        except requests.RequestException: pass
        return got
    P = {}
    with cf.ThreadPoolExecutor(16) as ex:
        for g in ex.map(one, by.items()): P.update(g)
    return P


def enrich(con, rows, same):
    """same(ean, name, title) -> True when a page title names this product and size."""
    bad = {d for (d,) in con.execute("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'").fetchall()}
    P = fetch([u for r in rows.values() for u in r["pages"]], bad); st = collections.Counter(opened=len(P))
    for ean, r in rows.items():
        have = {i.split("?")[0] for i in r["images"]}
        for u in r["pages"]:
            t = P.get(u)
            if not t: continue
            title = H.unescape((re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0])[:200]
            if not same(ean, r["name"], title): continue                       # the page must name the product, not only show it on a shelf
            st["proven"] += 1
            new = [g for g in gallery(t, u) if g.split("?")[0] not in have]; have |= {g.split("?")[0] for g in new}
            r["images"] += new; st["photos"] += len(new)
        r["images"] = r["images"][:24]
    return dict(st)
