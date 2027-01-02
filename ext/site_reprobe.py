"""Second look at the Colombian sites our first probe called dead. The first probe wanted a sitemap, schema.org data or the exact text
"ingredientes:"; it missed shops with an empty sitemap (Makro), shops drawn by script (Fithub) and maker pages where
"Ingredientes" is a heading (Colanta, La Munecca). Reads up to 12 pages a site: home, links on it, sitemap samples.
  python ext/site_reprobe.py <out.json> <shard>/<shards> [minutes]   (DATABASE_URL)"""
import json, os, random, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit
import psycopg, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots_rules as rr
from shop_queue_deny import DENY

PLAT = {"instaleap": r"instaleap|ProductsRow_productsGrid", "vtex": r"vtexassets|vteximg|vtex\.com", "shopify": r"cdn\.shopify|/cdn/shop/", "woo": r"woocommerce",
        "magento": r"Magento_|mage/cookies", "prestashop": r"prestashop", "jumpseller": r"jumpseller", "tiendanube": r"tiendanube|nuvemshop", "wix": r"wixstatic|parastorage",
        "squarespace": r"squarespace", "shopstar": r"shopstar", "komercia": r"komercia", "next": r"__next_f|__NEXT_DATA__", "nuxt": r"__NUXT__", "odoo": r"o_wsale|/web/assets", "netsuite": r"netsuite"}
PROD = re.compile(r"(?i)/(p|ca|producto|productos|product|products|tienda|shop|catalogo|marcas?|linea|portafolio|item|detalle)(/|$)|/p$|\d{5,}|-\d+-?(g|gr|ml|kg|l|und)\b")


OTHER = os.environ.get("DOMSET") == "other"                   # 2027-01-02: dead sites outside .co (mercaboy.com: no sitemap, 0 pages seen, hundreds of label photos)
COL = re.compile(r"(?i)\bcolombia\b|\bCOP\b|bogot[aá]|medell[ií]n|(?<!\d)770\d{10}(?!\d)|\+57\b|wa\.me/57|phone=\+?57")


def visible(h):
    return re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>|<[^>]+>", " ", h))


def signals(h):
    t = visible(h); raw = h.replace('\\"', '"')
    ing = re.search(r"(?i)\bingredientes\b(?!\s*(para|de la receta))[\s:]{1,12}([^.]{25,300})", t)
    ok = bool(ing and ing.group(2).count(",") >= 2)
    tab = len(set(x.lower() for x in re.findall(r"(?i)grasa total|grasa saturada|carbohidratos? total|az[uú]cares a[nñ]adidos|sodio|prote[ií]na", t)))
    rawing = re.search(r"(?i)ingredientes[^,]{0,80}?([a-zá-ú][^\"<]{20,200},[^\"<]{3,200},)", raw)
    return {"txt": len(t), "ing": ing.group(2)[:120] if ok else None, "tab": tab, "rawing": rawing.group(1)[:120] if rawing and not ok else None,
            "ean": len(set(re.findall(r"(?<!\d)770\d{10}(?!\d)", raw))), "imgs": len(set(re.findall(r'(?i)[^"\'\s(]+?\.(?:jpe?g|png|webp)', h)))}


def look(dom):
    S = requests.Session(); S.headers["User-Agent"] = rr.UA; end = time.time() + 240; base = "https://" + dom; ref = [0]

    def get(u):
        if time.time() > end or ref[0] >= 2:
            return None
        try:
            r = S.get(u, timeout=25); time.sleep(1)
        except requests.RequestException:
            return None
        if r.status_code in (403, 429) or "cf-chl" in r.text[:4000] or "Just a moment" in r.text[:4000] or rr.is_challenge(r.text):
            ref[0] += 1; return None
        return r if r.status_code == 200 else None
    out = {"d": dom}
    r = get(base + "/robots.txt"); rp = rr.parse(r.text if r is not None and "<html" not in r.text[:500].lower() else "")
    if not rr.allowed(rp, base + "/"):
        return {**out, "why": "robots"}
    h = get(base + "/")
    if h is None:
        return {**out, "why": "refused" if ref[0] else "no answer"}
    host = urlsplit(h.url).netloc; base = f"https://{host}"; out["host"] = host
    out["plat"] = [k for k, v in PLAT.items() if re.search(v, h.text, re.I)]; out["home"] = signals(h.text)
    if OTHER and not COL.search(h.text):                      # not a .co address: only sites that say Colombia are read further
        return {**out, "why": "not colombian"}
    links = {urljoin(h.url, x) for x in re.findall(r'href=["\']([^"\'#]+)', h.text)}
    maps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", r.text if r is not None else "") or [base + "/sitemap.xml"]
    sm, q, n = [], maps[:3], 0
    while q and n < 6:
        x = get(q.pop(0)); n += 1
        for f in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]]+)", x.text if x is not None else ""):
            (q if re.search(r"\.xml(\.gz)?($|\?)", f) else sm).append(f.strip())
    out["map"] = len(sm)
    good = [u for u in links | set(sm) if urlsplit(u).netloc == host and rr.allowed(rp, u) and not re.search(r"(?i)\.(jpe?g|png|webp|pdf|css|js|svg|ico|xml)($|\?)|carrito|login|cuenta|politica|terminos|blog|receta", u)]
    pr = [u for u in good if PROD.search(u)]; random.seed(dom); random.shuffle(pr); random.shuffle(good)
    seen, res, deep = set(), [], []
    for u in (pr[:6] + good[:3]):
        if u in seen or len(res) >= 10:
            continue
        seen.add(u); x = get(u)
        if x is None or "html" not in x.headers.get("content-type", "html"):
            continue
        res.append({"u": u[:160], **signals(x.text)})
        if not sm:   # no sitemap: one level deeper from the listing pages
            deep += [y for y in (urljoin(u, z) for z in re.findall(r'href=["\']([^"\'#]+)', x.text)) if urlsplit(y).netloc == host and y not in links and rr.allowed(rp, y)]
    random.shuffle(deep)
    for u in deep[:4]:
        x = get(u)
        if x is not None and "html" in x.headers.get("content-type", "html"):
            res.append({"u": u[:160], **signals(x.text)})
    out.update(pages=len(res), ing=sum(bool(p["ing"]) for p in res), tab=sum(p["tab"] >= 4 for p in res), rawing=sum(bool(p["rawing"]) for p in res),
               ean=sum(p["ean"] > 0 for p in res), shell=sum(p["txt"] < 400 for p in res), ex=[p for p in res if p["ing"] or p["tab"] >= 4 or p["rawing"] or p["ean"]][:3], refused=ref[0])
    return out


def main():
    i, n = map(int, sys.argv[2].split("/")); end = time.time() + 60 * float(sys.argv[3] if len(sys.argv) > 3 else 200)
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        doms = [d for (d,) in c.execute("SELECT domain FROM cpdb.domain_registry WHERE status='dead' AND domain " + ("!~" if OTHER else "~") + " ('[.]co' || chr(36)) "
                                        "AND domain NOT IN (SELECT host FROM cpdb.refused_hosts) ORDER BY md5(domain)").fetchall()]
    doms = [d for d in doms if not DENY.search(d)][i::n]; print("sites", len(doms), flush=True); L = threading.Lock(); done = []

    def one(d):
        if time.time() > end:
            return
        try:
            r = look(d)
        except Exception as e:  # noqa: BLE001
            r = {"d": d, "why": str(e)[:80]}
        with L:
            done.append(r); print("RP", json.dumps(r, ensure_ascii=False), flush=True)
            json.dump(done, open(sys.argv[1], "w"), ensure_ascii=False)
    with ThreadPoolExecutor(24) as ex:
        list(ex.map(one, doms))


if __name__ == "__main__":
    main()
