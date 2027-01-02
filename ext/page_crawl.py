"""Polite product-page crawler for brand/store sites that publish sitemaps (robots.txt respected, ~1 req/s).
Reads schema.org Product JSON-LD when present, plus the page text: barcode, ingredients text, nutrition-table text,
gallery images (back/label shots feed our own OCR). Pages without a barcode are kept (ean null) for name matching.

Usage: python page_crawl.py <source_id> <domain> <url_regex> <out.jsonl.gz> [max_pages]
"""
import gzip, json, re, sys, time
from datetime import datetime, timezone
from urllib.parse import urljoin
import requests

import robots_rules

source, dom, rx, out = sys.argv[1], sys.argv[2], re.compile(sys.argv[3], re.I), sys.argv[4]
MAX = int(sys.argv[5]) if len(sys.argv) > 5 else 30000
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
base = dom if dom.startswith("http") else "https://" + dom
now = datetime.now(timezone.utc).isoformat(timespec="seconds")


STATUS = {}
HIT = [0]; SM_FETCHED = [0]; SM_CAP = 80   # product URLs found / sitemap files fetched / max sitemap files per run


BLOCKS = [0]   # 403/429 in a row: after 3 the site is left alone for the rest of the run
END = float(__import__("os").environ.get("CRAWL_END") or 0)


def get(u):
    if BLOCKS[0] >= 3 or (END and time.time() > END):
        return None
    for i in range(3):
        try:
            r = S.get(u, timeout=40)
            time.sleep(1.0)
            STATUS[r.status_code] = STATUS.get(r.status_code, 0) + 1
            if r.status_code in (403, 429) or ("html" in r.headers.get("content-type", "") and robots_rules.is_challenge(r.text)):
                BLOCKS[0] += 1; return None
            if r.status_code == 200:
                BLOCKS[0] = 0
                return r
            if r.status_code in (500, 502, 503):
                time.sleep(15 * (i + 1)); continue
            return None
        except requests.RequestException:
            time.sleep(5)
    return None


def locs(u, depth=0):
    r = get(u)
    if not r:
        return []
    b = r.content
    if u.endswith(".gz"):
        try:
            b = gzip.decompress(b)
        except OSError:
            pass
    urls = []
    for f in re.findall(rb"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]]+?)\s*(?:\]\]>)?\s*</loc>", b):
        f = f.decode("utf-8", "ignore")
        if HIT[0] >= MAX or SM_FETCHED[0] >= SM_CAP:   # enough product URLs, or sitemap budget spent: stop walking
            break
        if depth < 3 and (f.split("?")[0].endswith((".xml", ".xml.gz")) or "sitemap" in f.lower()):
            SM_FETCHED[0] += 1
            urls += locs(f, depth + 1)
        else:
            urls.append(f)
            if rx.search(f):
                HIT[0] += 1
    return urls


def plain(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</td>|</th>|</div>", "\n", h)
    t = re.sub(r"<[^>]+>", " ", h)
    t = re.sub(r"&nbsp;", " ", t); t = re.sub(r"&amp;", "&", t)
    return re.sub(r"[ \t]+", " ", t)


# a heading may stand alone on its line without a colon (Colanta, Novaventa, La Munecca): that form was never read before 2026-12-30
ING_HEAD = r"ingredientes\s*:|ingredients\s*:|composici[oó]n\s*:|(?:^|\n)[ \t]*(?:lista de |material o |componentes o )?(?:ingredientes|ingredients)[ \t]*(?:\n[ \t]*)+"
PRODUCT_URL = re.compile(r"(?i)/(p|producto|productos|product|products|tienda|shop|item|detalle)/.|/p$|\d{5,}|-\d+-?(g|gr|ml|kg|l|und)\b")
SKIP_URL = re.compile(r"(?i)\.(jpe?g|png|webp|gif|pdf|css|js|svg|ico|xml|zip)($|\?)|carrito|/cart|login|cuenta|account|politica|terminos|wishlist|compare|add-to-cart|[?&](orderby|filter|sort|order|q)=")


def walk(rp, cap):
    """No product pages in the sitemap: follow the shop's own links instead (same site, widest first)."""
    from urllib.parse import urlsplit
    host = urlsplit(base).netloc.replace("www.", ""); todo, seen, found, n = [base + "/"], {base + "/"}, [], 0
    while todo and n < 400 and len(found) < cap:
        u = todo.pop(0); r = get(u); n += 1
        if not r or "html" not in r.headers.get("content-type", "html"):
            continue
        for x in re.findall(r'href=["\']([^"\'#]+)', r.text):
            x = urljoin(r.url, x.replace("&amp;", "&"))
            if x in seen or urlsplit(x).netloc.replace("www.", "") != host or SKIP_URL.search(x) or not robots_rules.allowed(rp, x, UA):
                continue
            seen.add(x); (found if PRODUCT_URL.search(urlsplit(x).path) and rx.search(x) else todo).append(x)
            if PRODUCT_URL.search(urlsplit(x).path) and len(urlsplit(x).path.strip("/").split("/")) <= 2:
                todo.append(x)   # may be a list page too
    return found


def section(t, head_rx, n=1500):
    m = re.search(head_rx, t, re.I)
    if not m:
        return None
    s = t[m.end():m.end() + n].lstrip()
    s = re.split(r"\n\s*\n\s*\n|modo de (uso|empleo)|instrucciones|advertencias?:|precauci[oó]n|recomendaciones|condiciones de|productos relacionados|t[eé]rminos", s, flags=re.I)[0]
    ls, keep = [x.strip() for x in s.split("\n") if x.strip()], []
    for x in ls:   # the next heading ("Caracteristicas", "Pais de fabricacion") ends the list
        if keep and "," in " ".join(keep) and "," not in x and len(x.split()) <= 5 and x[:1].isupper() and not keep[-1].endswith((",", "(", "-", " y")):
            break
        keep.append(x)
    s = " ".join(" ".join(keep).split())
    return s if len(s) >= 10 else None


def section_all(t, head_rx, n):
    m = re.search(head_rx, t, re.I)
    s = " ".join(t[m.end():m.end() + n].split()) if m else ""
    return s if len(s) >= 10 else None


def own_photos(gal, first):
    """PrestaShop pages also carry the photos of "related products" (chamomile tea got a cheese sauce, 2027-01-02). All photos of ONE product share
    the file name (/10493-large_default/NAME.jpg, /10494-large_default/NAME.jpg): keep those with the name of the page's main photo."""
    base = lambda x: x.split("?")[0].rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
    own = {base(x) for x in first if x}
    return [x for x in gal if "_default/" not in x or base(x) in own]


def products(html):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            d = json.loads(m.group(1).strip())
        except ValueError:
            continue
        st = d if isinstance(d, list) else [d]
        while st:
            x = st.pop()
            if isinstance(x, dict):
                if isinstance(x.get("@graph"), list):
                    st += x["@graph"]
                t = x.get("@type")
                if t == "Product" or (isinstance(t, list) and "Product" in t):
                    yield x


rb = get(base.rstrip("/") + "/robots.txt")
rtxt = rb.text if rb else ""
rp = robots_rules.parse(rtxt)
smaps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", rtxt) or [base.rstrip("/") + "/sitemap.xml"]
urls = []
for sm in smaps:
    urls += locs(sm)
urls = [u for u in dict.fromkeys(urls) if rx.search(u) and robots_rules.allowed(rp, u, UA)][:MAX]
if not urls and BLOCKS[0] < 3:
    urls = [u for u in walk(rp, MAX) if robots_rules.allowed(rp, u, UA)][:MAX]
    print(f"[{source}] sitemap had no product pages, followed links: {len(urls)}", flush=True)
print(f"[{source}] {len(urls)} product URLs from {len(smaps)} sitemaps", flush=True)
n = n_ean = n_ing = n_nut = skipped = 0
with gzip.open(out, "wt", encoding="utf-8") as f:
    for i, u in enumerate(urls):
        r = get(u)
        if not r or "html" not in r.headers.get("content-type", "html"):
            continue
        h = r.text
        ps = list(products(h))
        p = ps[0] if ps else {}
        t = plain(h)
        code = ""
        for q in ps:   # any Product block on the page may carry the barcode
            code = str(q.get("gtin13") or q.get("gtin") or q.get("gtin12") or q.get("gtin8") or q.get("gtin14") or "").strip()
            if code:
                break
        if not code:
            flat = " ".join(t.split())
            m = re.search(r"(?:EAN|GTIN|UPC|C[oó]digo de barras|C[oó]digo EAN)\W{0,20}(\d{8,14})\b", flat, re.I) \
                or re.search(r'(?:"|&quot;)(?:gtin13|gtin|ean13|ean|EAN|barcode)(?:"|&quot;)\s*:\s*(?:"|&quot;)?(\d{8,14})', h)
            code = m.group(1) if m else ""
        name = p.get("name")
        if not name:
            m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', h) or re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
            name = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else None
        if not name:
            continue
        img = p.get("image"); imgs = img if isinstance(img, list) else ([img] if img else [])
        imgs = [x.get("url") if isinstance(x, dict) else x for x in imgs]
        og = re.findall(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', h)
        gal = re.findall(r'(?:https?:)?//[^"\'\s)]+?/(?:media/catalog/product|wp-content/uploads|cdn/shop/(?:files|products)|arquivos/ids)/[^"\'\s)?]+?\.(?:jpe?g|png|webp)', h, re.I)
        # PrestaShop (/6630-large_default/name.jpg) and Odoo (/web/image/product.image/12/...) galleries (2027-01-02)
        gal += re.findall(r'data-(?:image-large-src|zoom-image|large_image|full-size-image-url)=["\']([^"\']+)', h)
        m = re.search(r'(?is)(?:&quot;|")images(?:&quot;|")\s*:\s*\[(.{0,20000})', h) if "prestashop" in h[:60000].lower() else None
        gal += re.findall(r'https?:[^"&\s]+?-large_default/[^"&\s]+?\.(?:jpe?g|png|webp)', m.group(1).replace("\\/", "/")) if m else []
        gal += re.findall(r'/web/image/product\.(?:image|product|template)/\d+/image_(?:1024|1920)[^"\'\s)]*', h)[:12]
        gal = own_photos(gal, og or imgs)
        seen, allimg = set(), []
        for x in imgs + og + gal:
            if not x:
                continue
            x = urljoin(u, "https:" + x if x.startswith("//") else x)
            k = x.lower() if "/web/image/" in x or "_default/" in x else re.sub(r"-\d+x\d+(?=\.\w+$)", "", x.rsplit("/", 1)[-1].lower())
            if k not in seen and "logo" not in k:
                seen.add(k); allimg.append(x)
        ing = section(t, ING_HEAD)
        nut = section_all(t, r"informaci[oó]n nutricional|tabla nutricional|nutrition facts|supplement facts|datos nutricionales", 1200)
        if not ps and not code and not ing and not nut and not re.search(r'o_wsale_product_page|property="og:type"[^>]+content="(?:og:)?product|itemtype="https?://schema.org/Product"|id="product-details"', h):   # an article or an "about us" page is not a product
            skipped += 1
            continue
        br = p.get("brand"); br = br.get("name") if isinstance(br, dict) else br
        off = p.get("offers"); off = off[0] if isinstance(off, list) and off else off
        cat = p.get("category")
        rec = {"source": source, "source_sku_id": str(p.get("sku") or u), "source_product_id": str(p.get("productID") or p.get("sku") or u),
               "ean": code or None, "name": name, "brand": br, "categories": [cat] if isinstance(cat, str) else (cat or []),
               "link": u, "images": allimg[:12], "description": (p.get("description") or "")[:4000] or None,
               "specs": {"ingredients_text": ing, "nutrition_text": nut},
               "measurement_unit": None, "unit_multiplier": None,
               "price_cop": off.get("price") if isinstance(off, dict) else None, "seller": source, "crawled_at": now}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n += 1; n_ean += bool(code); n_ing += bool(ing); n_nut += bool(nut)
        if (i + 1) % 200 == 0:
            print(f"[{source}] {i+1}/{len(urls)} pages: {n} products, {n_ean} barcode, {n_ing} ingredients, {n_nut} nutrition text", flush=True)
stats = {"source": source, "base": base, "skus": n, "with_ean": n_ean, "with_ingredients": n_ing, "with_nutrition_text": n_nut, "not_products": skipped, "finished_at": now}
print(f"[{source}] http statuses: {STATUS}"); print(json.dumps(stats)); json.dump(stats, open(out + ".stats.json", "w"))
