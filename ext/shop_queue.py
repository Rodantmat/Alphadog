"""Work the never-crawled 'crawl' queue of cpdb.domain_registry, Colombian sites first, without waiting for the discovery loop.
Shopify / WooCommerce stores are read through their public storefront JSON (much faster, carries barcode/SKU and the
description with ingredients); anything else goes to page_crawl.py. robots.txt respected, ~1 req/s per site, honest UA.
A 403, 429 or bot challenge ends that site at once (marked in the registry, never retried another way).

Usage: python shop_queue.py <out_dir> [minutes=240] [parallel=5] [site_minutes=75]
"""
import gzip, html, json, os, re, subprocess, sys, time, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import psycopg, requests

OUT = sys.argv[1]
END = time.time() + 60 * float(sys.argv[2] if len(sys.argv) > 2 else 240)
PAR = int(sys.argv[3]) if len(sys.argv) > 3 else 5
SITE_S = 60 * float(sys.argv[4] if len(sys.argv) > 4 else 75)
HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
DB = os.environ["DATABASE_URL"]
DENY = re.compile(r"rappi|mercadolibre|amazon|farmatodo|drogueriasanjorge|fitia|exito\.com|carulla\.com|zapatoca|pricesmart|"
                  r"surtimax|superinter|recetas", re.I)
CO = r"(domain ~ '\.co


def note(dom, text, status=None):
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute("update cpdb.domain_registry set note=%s, status=coalesce(%s,status) where domain=%s", (text[:300], status, dom))


class Blocked(Exception):
    pass


class Site:
    def __init__(self, dom):
        self.dom, self.base = dom, "https://" + dom
        self.S = requests.Session(); self.S.headers.update({"User-Agent": UA})
        self.end = min(END, time.time() + SITE_S)
        self.rp = urllib.robotparser.RobotFileParser(); self.rp.parse([])
        r = self.req(self.base + "/robots.txt", check=False)
        self.rp.parse(r.text.splitlines() if r is not None and r.status_code == 200 else [])
        if not self.rp.can_fetch("ClaudeBot", self.base + "/") or not self.rp.can_fetch(UA, self.base + "/"):
            raise Blocked("robots.txt disallows")

    def req(self, u, check=True):
        if check and not (self.rp.can_fetch(UA, u) and self.rp.can_fetch("*", u)):
            return None
        for _ in range(2):
            try:
                r = self.S.get(u, timeout=40)
                time.sleep(1.0)
            except requests.RequestException:
                time.sleep(5); continue
            if r.status_code in (403, 429) or "cf-chl" in r.text[:3000] or "<title>Just a moment" in r.text[:3000]:
                raise Blocked(f"HTTP {r.status_code}")
            return r
        return None

    def json(self, path):
        r = self.req(self.base + path)
        if r is None or r.status_code != 200:
            return None
        try:
            return r.json()
        except ValueError:
            return None


def gtin_ok(x):
    d = [int(c) for c in x]
    return (10 - sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(reversed(d[:-1]))) % 10) % 10 == d[-1]


def gtin(x, least=8):
    x = str(x or "").strip()
    return x if x.isascii() and x.isdigit() and least <= len(x) <= 14 and gtin_ok(x) else None


def plain(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</h\d>|</div>", "\n", h)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def section(t, rx, n):
    m = re.search(rx, t, re.I)
    if not m:
        return None
    s = t[m.end():m.end() + n].lstrip(" :\n")
    s = re.split(r"\n\s*\n\s*\n|modo de (uso|empleo)|instrucciones|advertencias?:|precauci[oó]n|recomendaciones|beneficios", s, flags=re.I)[0]
    s = " ".join(s.split())
    return s if len(s) >= 15 else None


def record(sid, sku, pid, code, name, brand, cats, link, imgs, body, price):
    t = plain(body)
    if not code:
        m = re.search(r"(?:EAN|GTIN|UPC|C[oó]digo de barras)\W{0,20}(\d{12,14})\b", t, re.I)
        code = gtin(m.group(1)) if m else None
    return {"source": sid, "source_sku_id": str(sku), "source_product_id": str(pid), "ean": code, "name": html.unescape(name or ""),
            "brand": brand, "categories": cats, "link": link, "images": imgs[:12], "description": t[:4000] or None,
            "specs": {"ingredients_text": section(t, r"ingredientes\s*:|composici[oó]n\s*:|ingredients\s*:", 1500),
                      "nutrition_text": section(t, r"informaci[oó]n nutricional|tabla nutricional|supplement facts", 1200)},
            "measurement_unit": None, "unit_multiplier": None, "price_cop": price, "seller": sid,
            "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def shopify(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 100:
        data = s.json(f"/products.json?limit=250&page={page}")
        items = (data or {}).get("products") or []
        if not items:
            return
        for p in items:
            if time.time() >= s.end:
                return
            full = (s.json(f"/products/{p['handle']}.json") or {}).get("product") or p   # only this one has the barcode
            imgs = [i.get("src") for i in full.get("images") or [] if i.get("src")]
            for v in full.get("variants") or []:
                title = (full.get("title") or "") + ("" if v.get("title") in (None, "Default Title") else f" - {v.get('title')}")
                out.append(record(sid, v.get("id"), full.get("id"), gtin(v.get("barcode")) or gtin(v.get("sku"), 12), title,
                                  full.get("vendor"), [full["product_type"]] if full.get("product_type") else [],
                                  f"{s.base}/products/{full.get('handle')}", imgs, full.get("body_html"), v.get("price")))
        page += 1


def woo(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 200:
        items = s.json(f"/wp-json/wc/store/v1/products?per_page=50&page={page}")
        if not isinstance(items, list) or not items:
            return
        for p in items:
            pr = p.get("prices") or {}
            price = int(pr["price"]) / (10 ** int(pr.get("currency_minor_unit") or 0)) if pr.get("price") else None
            if price is not None and pr.get("currency_code") not in (None, "COP"):
                price = None
            brands = p.get("brands") or []
            out.append(record(sid, p.get("id"), p.get("id"), gtin(p.get("sku"), 12), p.get("name"),
                              brands[0].get("name") if brands else None, [c.get("name") for c in p.get("categories") or []],
                              p.get("permalink"), [i.get("src") for i in p.get("images") or [] if i.get("src")],
                              (p.get("short_description") or "") + "\n" + (p.get("description") or ""), price))
        page += 1


def fallback(s, sid, dom, rx, path):
    env = dict(os.environ, CRAWL_END=str(s.end))
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "page_crawl.py"), sid, dom, rx, path, "3000"],
                       env=env, timeout=max(60, s.end - time.time()) + 600)
    except subprocess.TimeoutExpired:
        pass
    recs = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                recs.append(json.loads(line))
    except (OSError, EOFError, ValueError):   # missing or cut short: keep the complete lines
        pass
    return recs


def one(dom, rx, known):
    sid = "dl_" + re.sub(r"[^a-z0-9]+", "_", dom)[:40]
    path = os.path.join(OUT, sid + ".jsonl.gz")
    recs, how, blocked = [], "none", None
    try:
        s = Site(dom)
        if len(RATE_LIMITED) < 3 and (s.json("/products.json?limit=1") or {}).get("products"):
            how = "shopify"; shopify(s, sid, recs)
        elif isinstance(s.json("/wp-json/wc/store/v1/products?per_page=1"), list):
            how = "woocommerce"; woo(s, sid, recs)
        else:
            how = "pages"; recs = fallback(s, sid, dom, rx, path)
    except Blocked as e:
        blocked = str(e)
        if how == "shopify" and "429" in blocked:
            RATE_LIMITED.append(dom)
    except Exception as e:
        print(f"[{dom}] error {type(e).__name__}: {e}", flush=True)
    eans = [r["ean"] for r in recs if r.get("ean")]
    if not dom.endswith(".co") and len(eans) >= 50 and sum(e.startswith("770") for e in eans) < 0.05 * len(eans) \
            and sum(e.zfill(13) in known for e in eans) < 0.3 * len(eans):   # foreign shop: known barcodes only, no prices
        recs = [dict(r, price_cop=None) for r in recs if r.get("ean") and r["ean"].zfill(13) in known]
    if recs:
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
    elif os.path.exists(path):
        os.remove(path)
    st = {"domain": dom, "how": how, "skus": len(recs), "with_ean": sum(bool(r.get("ean")) for r in recs),
          "with_ingredients": sum(bool((r.get("specs") or {}).get("ingredients_text")) for r in recs), "stopped": blocked}
    note(dom, "queue: " + json.dumps({k: v for k, v in st.items() if k != "domain"}), "blocked" if blocked and not recs else None)
    print("SITE", json.dumps(st), flush=True)
    return st


def worker(known, done):
    while time.time() < END - 120:
        t = claim()
        if not t:
            return
        if not DENY.search(t[0]):
            done.append(one(t[0], t[1], known))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with psycopg.connect(DB) as c:
        known = {e for (e,) in c.execute("select ean from cpdb.products").fetchall()}
    done = []
    with ThreadPoolExecutor(PAR) as ex:
        list(ex.map(lambda i: worker(known, done), range(PAR)))
    print("TOTAL", json.dumps({"sites": len(done), "skus": sum(d["skus"] for d in done), "with_ean": sum(d["with_ean"] for d in done),
                              "with_ingredients": sum(d["with_ingredients"] for d in done),
                              "stopped": sum(bool(d["stopped"]) for d in done), "empty": sum(not d["skus"] for d in done)}))
 or domain ~* 'colombia|medellin|bogota' or origin is not distinct from 'lane-co')"
RATE_LIMITED = []   # Shopify hosts that answered 429: they share one platform, so after 3 we stop all Shopify reads
# "dead" mode: Colombian domains the sitemap probe rejected may still be Shopify/WooCommerce stores (platform check only)
DEAD = len(sys.argv) > 5 and sys.argv[5] == "dead"


def claim():
    where = f"status='dead' and {CO}" if DEAD else f"status='crawl' and ({CO} or (domain ~ '\\.com


def note(dom, text, status=None):
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute("update cpdb.domain_registry set note=%s, status=coalesce(%s,status) where domain=%s", (text[:300], status, dom))


class Blocked(Exception):
    pass


class Site:
    def __init__(self, dom):
        self.dom, self.base = dom, "https://" + dom
        self.S = requests.Session(); self.S.headers.update({"User-Agent": UA})
        self.end = min(END, time.time() + SITE_S)
        self.rp = urllib.robotparser.RobotFileParser(); self.rp.parse([])
        r = self.req(self.base + "/robots.txt", check=False)
        self.rp.parse(r.text.splitlines() if r is not None and r.status_code == 200 else [])
        if not self.rp.can_fetch("ClaudeBot", self.base + "/") or not self.rp.can_fetch(UA, self.base + "/"):
            raise Blocked("robots.txt disallows")

    def req(self, u, check=True):
        if check and not (self.rp.can_fetch(UA, u) and self.rp.can_fetch("*", u)):
            return None
        for _ in range(2):
            try:
                r = self.S.get(u, timeout=40)
                time.sleep(1.0)
            except requests.RequestException:
                time.sleep(5); continue
            if r.status_code in (403, 429) or "cf-chl" in r.text[:3000] or "<title>Just a moment" in r.text[:3000]:
                raise Blocked(f"HTTP {r.status_code}")
            return r
        return None

    def json(self, path):
        r = self.req(self.base + path)
        if r is None or r.status_code != 200:
            return None
        try:
            return r.json()
        except ValueError:
            return None


def gtin_ok(x):
    d = [int(c) for c in x]
    return (10 - sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(reversed(d[:-1]))) % 10) % 10 == d[-1]


def gtin(x, least=8):
    x = str(x or "").strip()
    return x if x.isascii() and x.isdigit() and least <= len(x) <= 14 and gtin_ok(x) else None


def plain(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</h\d>|</div>", "\n", h)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def section(t, rx, n):
    m = re.search(rx, t, re.I)
    if not m:
        return None
    s = t[m.end():m.end() + n].lstrip(" :\n")
    s = re.split(r"\n\s*\n\s*\n|modo de (uso|empleo)|instrucciones|advertencias?:|precauci[oó]n|recomendaciones|beneficios", s, flags=re.I)[0]
    s = " ".join(s.split())
    return s if len(s) >= 15 else None


def record(sid, sku, pid, code, name, brand, cats, link, imgs, body, price):
    t = plain(body)
    if not code:
        m = re.search(r"(?:EAN|GTIN|UPC|C[oó]digo de barras)\W{0,20}(\d{12,14})\b", t, re.I)
        code = gtin(m.group(1)) if m else None
    return {"source": sid, "source_sku_id": str(sku), "source_product_id": str(pid), "ean": code, "name": html.unescape(name or ""),
            "brand": brand, "categories": cats, "link": link, "images": imgs[:12], "description": t[:4000] or None,
            "specs": {"ingredients_text": section(t, r"ingredientes\s*:|composici[oó]n\s*:|ingredients\s*:", 1500),
                      "nutrition_text": section(t, r"informaci[oó]n nutricional|tabla nutricional|supplement facts", 1200)},
            "measurement_unit": None, "unit_multiplier": None, "price_cop": price, "seller": sid,
            "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def shopify(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 100:
        data = s.json(f"/products.json?limit=250&page={page}")
        items = (data or {}).get("products") or []
        if not items:
            return
        for p in items:
            if time.time() >= s.end:
                return
            full = (s.json(f"/products/{p['handle']}.json") or {}).get("product") or p   # only this one has the barcode
            imgs = [i.get("src") for i in full.get("images") or [] if i.get("src")]
            for v in full.get("variants") or []:
                title = (full.get("title") or "") + ("" if v.get("title") in (None, "Default Title") else f" - {v.get('title')}")
                out.append(record(sid, v.get("id"), full.get("id"), gtin(v.get("barcode")) or gtin(v.get("sku"), 12), title,
                                  full.get("vendor"), [full["product_type"]] if full.get("product_type") else [],
                                  f"{s.base}/products/{full.get('handle')}", imgs, full.get("body_html"), v.get("price")))
        page += 1


def woo(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 200:
        items = s.json(f"/wp-json/wc/store/v1/products?per_page=50&page={page}")
        if not isinstance(items, list) or not items:
            return
        for p in items:
            pr = p.get("prices") or {}
            price = int(pr["price"]) / (10 ** int(pr.get("currency_minor_unit") or 0)) if pr.get("price") else None
            if price is not None and pr.get("currency_code") not in (None, "COP"):
                price = None
            brands = p.get("brands") or []
            out.append(record(sid, p.get("id"), p.get("id"), gtin(p.get("sku"), 12), p.get("name"),
                              brands[0].get("name") if brands else None, [c.get("name") for c in p.get("categories") or []],
                              p.get("permalink"), [i.get("src") for i in p.get("images") or [] if i.get("src")],
                              (p.get("short_description") or "") + "\n" + (p.get("description") or ""), price))
        page += 1


def fallback(s, sid, dom, rx, path):
    env = dict(os.environ, CRAWL_END=str(s.end))
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "page_crawl.py"), sid, dom, rx, path, "3000"],
                       env=env, timeout=max(60, s.end - time.time()) + 600)
    except subprocess.TimeoutExpired:
        pass
    recs = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                recs.append(json.loads(line))
    except (OSError, EOFError, ValueError):   # missing or cut short: keep the complete lines
        pass
    return recs


def one(dom, rx, known):
    sid = "dl_" + re.sub(r"[^a-z0-9]+", "_", dom)[:40]
    path = os.path.join(OUT, sid + ".jsonl.gz")
    recs, how, blocked = [], "none", None
    try:
        s = Site(dom)
        if len(RATE_LIMITED) < 3 and (s.json("/products.json?limit=1") or {}).get("products"):
            how = "shopify"; shopify(s, sid, recs)
        elif isinstance(s.json("/wp-json/wc/store/v1/products?per_page=1"), list):
            how = "woocommerce"; woo(s, sid, recs)
        else:
            how = "pages"; recs = fallback(s, sid, dom, rx, path)
    except Blocked as e:
        blocked = str(e)
        if how == "shopify" and "429" in blocked:
            RATE_LIMITED.append(dom)
    except Exception as e:
        print(f"[{dom}] error {type(e).__name__}: {e}", flush=True)
    eans = [r["ean"] for r in recs if r.get("ean")]
    if not dom.endswith(".co") and len(eans) >= 50 and sum(e.startswith("770") for e in eans) < 0.05 * len(eans) \
            and sum(e.zfill(13) in known for e in eans) < 0.3 * len(eans):   # foreign shop: known barcodes only, no prices
        recs = [dict(r, price_cop=None) for r in recs if r.get("ean") and r["ean"].zfill(13) in known]
    if recs:
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
    elif os.path.exists(path):
        os.remove(path)
    st = {"domain": dom, "how": how, "skus": len(recs), "with_ean": sum(bool(r.get("ean")) for r in recs),
          "with_ingredients": sum(bool((r.get("specs") or {}).get("ingredients_text")) for r in recs), "stopped": blocked}
    note(dom, "queue: " + json.dumps({k: v for k, v in st.items() if k != "domain"}), "blocked" if blocked and not recs else None)
    print("SITE", json.dumps(st), flush=True)
    return st


def worker(known, done):
    while time.time() < END - 120:
        t = claim()
        if not t:
            return
        if not DENY.search(t[0]):
            done.append(one(t[0], t[1], known))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with psycopg.connect(DB) as c:
        known = {e for (e,) in c.execute("select ean from cpdb.products").fetchall()}
    done = []
    with ThreadPoolExecutor(PAR) as ex:
        list(ex.map(lambda i: worker(known, done), range(PAR)))
    print("TOTAL", json.dumps({"sites": len(done), "skus": sum(d["skus"] for d in done), "with_ean": sum(d["with_ean"] for d in done),
                              "with_ingredients": sum(d["with_ingredients"] for d in done),
                              "stopped": sum(bool(d["stopped"]) for d in done), "empty": sum(not d["skus"] for d in done)}))
 and score>=8))"
    with psycopg.connect(DB, autocommit=True) as c:
        return c.execute(f"""update cpdb.domain_registry set last_crawled=now() where domain =
          (select domain from cpdb.domain_registry where last_crawled is null and {where}
           order by {CO} desc, score desc nulls last, sitemap_urls desc nulls last limit 1 for update skip locked)
          returning domain, coalesce(url_rx,'.')""").fetchone()


def note(dom, text, status=None):
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute("update cpdb.domain_registry set note=%s, status=coalesce(%s,status) where domain=%s", (text[:300], status, dom))


class Blocked(Exception):
    pass


class Site:
    def __init__(self, dom):
        self.dom, self.base = dom, "https://" + dom
        self.S = requests.Session(); self.S.headers.update({"User-Agent": UA})
        self.end = min(END, time.time() + SITE_S)
        self.rp = urllib.robotparser.RobotFileParser(); self.rp.parse([])
        r = self.req(self.base + "/robots.txt", check=False)
        self.rp.parse(r.text.splitlines() if r is not None and r.status_code == 200 else [])
        if not self.rp.can_fetch("ClaudeBot", self.base + "/") or not self.rp.can_fetch(UA, self.base + "/"):
            raise Blocked("robots.txt disallows")

    def req(self, u, check=True):
        if check and not (self.rp.can_fetch(UA, u) and self.rp.can_fetch("*", u)):
            return None
        for _ in range(2):
            try:
                r = self.S.get(u, timeout=40)
                time.sleep(1.0)
            except requests.RequestException:
                time.sleep(5); continue
            if r.status_code in (403, 429) or "cf-chl" in r.text[:3000] or "<title>Just a moment" in r.text[:3000]:
                raise Blocked(f"HTTP {r.status_code}")
            return r
        return None

    def json(self, path):
        r = self.req(self.base + path)
        if r is None or r.status_code != 200:
            return None
        try:
            return r.json()
        except ValueError:
            return None


def gtin_ok(x):
    d = [int(c) for c in x]
    return (10 - sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(reversed(d[:-1]))) % 10) % 10 == d[-1]


def gtin(x, least=8):
    x = str(x or "").strip()
    return x if x.isascii() and x.isdigit() and least <= len(x) <= 14 and gtin_ok(x) else None


def plain(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h or "")
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</h\d>|</div>", "\n", h)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def section(t, rx, n):
    m = re.search(rx, t, re.I)
    if not m:
        return None
    s = t[m.end():m.end() + n].lstrip(" :\n")
    s = re.split(r"\n\s*\n\s*\n|modo de (uso|empleo)|instrucciones|advertencias?:|precauci[oó]n|recomendaciones|beneficios", s, flags=re.I)[0]
    s = " ".join(s.split())
    return s if len(s) >= 15 else None


def record(sid, sku, pid, code, name, brand, cats, link, imgs, body, price):
    t = plain(body)
    if not code:
        m = re.search(r"(?:EAN|GTIN|UPC|C[oó]digo de barras)\W{0,20}(\d{12,14})\b", t, re.I)
        code = gtin(m.group(1)) if m else None
    return {"source": sid, "source_sku_id": str(sku), "source_product_id": str(pid), "ean": code, "name": html.unescape(name or ""),
            "brand": brand, "categories": cats, "link": link, "images": imgs[:12], "description": t[:4000] or None,
            "specs": {"ingredients_text": section(t, r"ingredientes\s*:|composici[oó]n\s*:|ingredients\s*:", 1500),
                      "nutrition_text": section(t, r"informaci[oó]n nutricional|tabla nutricional|supplement facts", 1200)},
            "measurement_unit": None, "unit_multiplier": None, "price_cop": price, "seller": sid,
            "crawled_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def shopify(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 100:
        data = s.json(f"/products.json?limit=250&page={page}")
        items = (data or {}).get("products") or []
        if not items:
            return
        for p in items:
            if time.time() >= s.end:
                return
            full = (s.json(f"/products/{p['handle']}.json") or {}).get("product") or p   # only this one has the barcode
            imgs = [i.get("src") for i in full.get("images") or [] if i.get("src")]
            for v in full.get("variants") or []:
                title = (full.get("title") or "") + ("" if v.get("title") in (None, "Default Title") else f" - {v.get('title')}")
                out.append(record(sid, v.get("id"), full.get("id"), gtin(v.get("barcode")) or gtin(v.get("sku"), 12), title,
                                  full.get("vendor"), [full["product_type"]] if full.get("product_type") else [],
                                  f"{s.base}/products/{full.get('handle')}", imgs, full.get("body_html"), v.get("price")))
        page += 1


def woo(s, sid, out):
    page = 1
    while time.time() < s.end and page <= 200:
        items = s.json(f"/wp-json/wc/store/v1/products?per_page=50&page={page}")
        if not isinstance(items, list) or not items:
            return
        for p in items:
            pr = p.get("prices") or {}
            price = int(pr["price"]) / (10 ** int(pr.get("currency_minor_unit") or 0)) if pr.get("price") else None
            if price is not None and pr.get("currency_code") not in (None, "COP"):
                price = None
            brands = p.get("brands") or []
            out.append(record(sid, p.get("id"), p.get("id"), gtin(p.get("sku"), 12), p.get("name"),
                              brands[0].get("name") if brands else None, [c.get("name") for c in p.get("categories") or []],
                              p.get("permalink"), [i.get("src") for i in p.get("images") or [] if i.get("src")],
                              (p.get("short_description") or "") + "\n" + (p.get("description") or ""), price))
        page += 1


def fallback(s, sid, dom, rx, path):
    env = dict(os.environ, CRAWL_END=str(s.end))
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "page_crawl.py"), sid, dom, rx, path, "3000"],
                       env=env, timeout=max(60, s.end - time.time()) + 600)
    except subprocess.TimeoutExpired:
        pass
    recs = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                recs.append(json.loads(line))
    except (OSError, EOFError, ValueError):   # missing or cut short: keep the complete lines
        pass
    return recs


def one(dom, rx, known):
    sid = "dl_" + re.sub(r"[^a-z0-9]+", "_", dom)[:40]
    path = os.path.join(OUT, sid + ".jsonl.gz")
    recs, how, blocked = [], "none", None
    try:
        s = Site(dom)
        if len(RATE_LIMITED) < 3 and (s.json("/products.json?limit=1") or {}).get("products"):
            how = "shopify"; shopify(s, sid, recs)
        elif isinstance(s.json("/wp-json/wc/store/v1/products?per_page=1"), list):
            how = "woocommerce"; woo(s, sid, recs)
        else:
            how = "pages"; recs = fallback(s, sid, dom, rx, path)
    except Blocked as e:
        blocked = str(e)
        if how == "shopify" and "429" in blocked:
            RATE_LIMITED.append(dom)
    except Exception as e:
        print(f"[{dom}] error {type(e).__name__}: {e}", flush=True)
    eans = [r["ean"] for r in recs if r.get("ean")]
    if not dom.endswith(".co") and len(eans) >= 50 and sum(e.startswith("770") for e in eans) < 0.05 * len(eans) \
            and sum(e.zfill(13) in known for e in eans) < 0.3 * len(eans):   # foreign shop: known barcodes only, no prices
        recs = [dict(r, price_cop=None) for r in recs if r.get("ean") and r["ean"].zfill(13) in known]
    if recs:
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
    elif os.path.exists(path):
        os.remove(path)
    st = {"domain": dom, "how": how, "skus": len(recs), "with_ean": sum(bool(r.get("ean")) for r in recs),
          "with_ingredients": sum(bool((r.get("specs") or {}).get("ingredients_text")) for r in recs), "stopped": blocked}
    note(dom, "queue: " + json.dumps({k: v for k, v in st.items() if k != "domain"}), "blocked" if blocked and not recs else None)
    print("SITE", json.dumps(st), flush=True)
    return st


def worker(known, done):
    while time.time() < END - 120:
        t = claim()
        if not t:
            return
        if not DENY.search(t[0]):
            done.append(one(t[0], t[1], known))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with psycopg.connect(DB) as c:
        known = {e for (e,) in c.execute("select ean from cpdb.products").fetchall()}
    done = []
    with ThreadPoolExecutor(PAR) as ex:
        list(ex.map(lambda i: worker(known, done), range(PAR)))
    print("TOTAL", json.dumps({"sites": len(done), "skus": sum(d["skus"] for d in done), "with_ean": sum(d["with_ean"] for d in done),
                              "with_ingredients": sum(d["with_ingredients"] for d in done),
                              "stopped": sum(bool(d["stopped"]) for d in done), "empty": sum(not d["skus"] for d in done)}))
