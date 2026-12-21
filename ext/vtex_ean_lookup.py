"""Look up our products that still lack ingredients in other countries' VTEX stores, by barcode.
Imported goods keep the maker's barcode (789 Brazil, 750 Mexico, 779 Argentina, 780 Chile, 775 Peru), and those
stores often publish the full ingredient / INCI list, nutrition text and back-of-pack photos.
Polite: robots.txt respected, 1 request/second per store; one search per barcode per store.

Usage: python vtex_ean_lookup.py <prefixes comma> <stores comma> <out.jsonl.gz> [max]     Env: DATABASE_URL
"""
import gzip, json, os, re, sys, time, urllib.robotparser
from datetime import datetime, timezone
import psycopg, requests

PFX, STORES, OUT = sys.argv[1].split(","), sys.argv[2].split(","), sys.argv[3]
MAX = int(sys.argv[4]) if len(sys.argv) > 4 else 5000
# stop cleanly before the 350-min job limit so the output file is closed and gets loaded
DEADLINE = time.time() + float(os.environ.get("MAX_SECONDS", "17400"))
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
ING = re.compile(r"ingredient|composi|inci|f[oó]rmula|componentes", re.I)
NUT = re.compile(r"nutri|tabela|tabla|informaci[oó]n nutricional|informa[cç][aã]o nutricional", re.I)


def ok_store(base):
    try:
        r = S.get(base + "/robots.txt", timeout=20)
        rp = urllib.robotparser.RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        test = base + "/api/catalog_system/pub/products/search?fq=alternateIds_Ean:7891000000000"
        if not rp.can_fetch(UA, test):
            print("robots disallow", base, flush=True); return False
        t = S.get(test, timeout=20)
        return t.status_code in (200, 206) and t.text.strip().startswith("[")
    except requests.RequestException:
        return False


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"]); cur = con.cursor()
    # 2026-12-21: skip barcodes already looked up in any intl_* VTEX store (so reruns move on to new barcodes)
    cur.execute("""SELECT p.ean FROM cpdb.products p WHERE p.ingredients IS NULL AND left(p.ean, 3) = ANY(%s)
                   AND NOT EXISTS (SELECT 1 FROM cpdb.listings l WHERE l.ean = p.ean AND l.source LIKE 'intl\\_%%')
                   ORDER BY p.n_sources DESC LIMIT %s""", (PFX, MAX))
    eans = [r[0] for r in cur.fetchall()]
    con.close()
    stores = [("https://" + s.strip()).rstrip("/") for s in STORES if s.strip()]
    stores = [s for s in stores if ok_store(s)]
    print(f"{len(eans)} barcodes, usable stores: {stores}", flush=True)
    n = hit = 0
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for i, ean in enumerate(eans):
            if time.time() > DEADLINE:
                print(f"time limit reached after {i} barcodes", flush=True); break
            for base in stores:
                variants = [ean, ean.lstrip("0")] if ean.startswith("0") else [ean]
                prods = []
                for v in variants:
                    try:
                        r = S.get(f"{base}/api/catalog_system/pub/products/search", params={"fq": f"alternateIds_Ean:{v}"}, timeout=30)
                        time.sleep(1.0)
                        if r.status_code in (200, 206):
                            prods = r.json()
                    except (requests.RequestException, ValueError):
                        prods = []
                    if prods:
                        break
                if not prods:
                    continue
                p = prods[0]
                specs, ing, nut = {}, None, None
                for g in p.get("allSpecifications") or []:
                    val = p.get(g)
                    txt = " ".join(val) if isinstance(val, list) else str(val or "")
                    specs[g] = txt[:3000]
                    if not ing and ING.search(g) and len(txt) > 15:
                        ing = txt
                    if not nut and NUT.search(g) and len(txt) > 15:
                        nut = txt
                desc = re.sub(r"<[^>]+>", " ", p.get("description") or "")
                if not ing:
                    m = re.search(r"(?:ingredientes|ingredients|composi[cç][aã]o|composici[oó]n)\s*:?\s*(.{15,1500})", desc, re.I | re.S)
                    ing = m.group(1).strip() if m else None
                imgs = []
                for it in p.get("items") or []:
                    for im in it.get("images") or []:
                        u = im.get("imageUrl")
                        if u and u not in imgs:
                            imgs.append(u)
                specs["ingredients_text"] = ing; specs["nutrition_text"] = nut
                dom = base.split("//")[1]
                rec = {"source": "intl_" + re.sub(r"[^a-z0-9]+", "_", dom.replace("www.", "")).strip("_"),
                       "source_sku_id": str(p.get("productId")), "source_product_id": str(p.get("productId")), "ean": ean,
                       "name": p.get("productName"), "brand": p.get("brand"), "categories": p.get("categories") or [],
                       "link": p.get("link"), "images": imgs[:10], "description": desc[:4000] or None, "specs": specs,
                       "measurement_unit": None, "unit_multiplier": None, "price_cop": None, "seller": dom, "crawled_at": now}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); hit += 1
                if ing:
                    n += 1
                    break   # one store with ingredients is enough for this barcode
            if (i + 1) % 200 == 0:
                print(f"{i+1}/{len(eans)} barcodes, {hit} found, {n} with ingredients", flush=True)
    print(json.dumps({"barcodes": len(eans), "found": hit, "with_ingredients": n}), flush=True)


if __name__ == "__main__":
    main()
