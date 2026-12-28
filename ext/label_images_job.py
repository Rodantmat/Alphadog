"""Back-of-pack photo LINKS (nutrition table / ingredient list) for food, pet and supplement products without nutrition,
so the existing OCR job can read them. EXACT barcode only. Nothing is downloaded into the database and nothing existing
is changed: the only table written is cpdb.label_images (insert only). Read by the first pick of ext/ocr_batch.py.

Source: selected "nutrition" and "ingredients" photos in the Open Food/Beauty/Products/Pet Food Facts dumps (CC-BY-SA,
linked not copied). The older store loads kept none for most barcodes (current dump layout not read).

  off [limit]   stream the four dumps and add links (limit = at most N products, for a trial; 0 = all)
  dry [limit]   same, writes nothing
  gallery [n]   read-only test: n one-picture WooCommerce listing pages per store, count the product's own gallery pictures
Undo one run:  DELETE FROM cpdb.label_images WHERE run_id = '<run id printed by the run>';
robots.txt must be readable and allow the path, else the source is skipped. Env: DATABASE_URL.
"""
import concurrent.futures as cf, gzip, io, json, multiprocessing as mp, os, re, sys, urllib.request
from urllib.parse import urlsplit
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from barcode_pics import FACTS, UA, Host, Blocked   # noqa: E402

KINDS = ("nutrition", "ingredients")


def exact_code(e):
    """True only for a real, globally unique GTIN: valid check digit, no in-store / coupon / short internal codes."""
    if not (e.isdigit() and len(e) in (8, 12, 13, 14)) or len(e.lstrip("0")) < 8:
        return False
    if sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(e[:-1]))) % 10 != (10 - int(e[-1])) % 10:
        return False
    short = e.lstrip("0")
    if len(short) == 8 and (short[0] == "2" or short == "77032812"):   # in-store codes, often zero-padded to 13 digits:
        return False                                                  # stores and Open Food Facts reuse them for other products
    if len(e) == 8:
        return e[0] not in "02"
    return not e.zfill(13).startswith(("2", "02", "04"))


def label_urls(src, code, p):
    """[(kind, url)] for the selected nutrition / ingredients photos of one dump record (new and old image layout)."""
    im = p.get("images")
    if not isinstance(im, dict):
        return []
    c = code.zfill(13) if len(code) > 8 else code
    folder = f"{c[0:3]}/{c[3:6]}/{c[6:9]}/{c[9:]}" if len(c) > 8 else c
    lang, out = str(p.get("lang") or ""), []
    for kind in KINDS:
        sel = (im.get("selected") or {}).get(kind) or {}
        old = {k[len(kind) + 1:]: v for k, v in im.items() if k.startswith(kind + "_")}
        if kind in im:
            old[""] = im[kind]
        found = None
        for pool in (sel, old):
            for l in ["es", "en", "pt", lang] + sorted(pool):
                v = pool.get(l)
                if isinstance(v, dict) and v.get("rev"):
                    found = (f"{kind}_{l}" if l else kind, v["rev"])
                    break
            if found:
                break
        if found:   # full size: the 400 px copy is too small to read a table
            out.append((kind, f"https://images.{FACTS[src]}.org/images/products/{folder}/{found[0]}.{found[1]}.full.jpg"))
    return out


def allowed(host, path):
    try:
        return Host("https://" + host).allowed(path)
    except Exception as e:  # robots.txt unreadable or refused: do not use the site
        print(f"[{host}] robots.txt not checkable: {type(e).__name__} {e}", flush=True)
        return False


def dump_worker(src, want, q):
    name = FACTS[src]
    res, n, seen = {}, 0, 0
    path = f"/data/{name}-products.jsonl.gz"
    if not (allowed(f"static.{name}.org", path) and allowed(f"images.{name}.org", "/images/products/")):
        q.put((src, {}, "skipped: robots.txt")); return
    status = "ok"
    try:
        req = urllib.request.Request(f"https://static.{name}.org{path}", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as resp:
            for line in io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace"):
                n += 1
                if '"images"' not in line:
                    continue
                try:
                    p = json.loads(line)
                except ValueError:
                    continue
                code = str(p.get("code") or "").strip()
                if not code.isdigit():
                    continue
                ean = want.get(code.lstrip("0"))
                if not ean:
                    continue
                seen += 1
                u = label_urls(src, code, p)
                if u:
                    res[ean] = u
    except Exception as e:  # refused or broken download: report, never retried another way
        status = f"failed: {type(e).__name__} {e}"
    print(json.dumps({"dump": src, "scanned": n, "our_barcodes": seen, "with_label_photo": len(res), "status": status}), flush=True)
    q.put((src, res, status))


def stage_dumps(con, limit, write):
    run_id = f"off-{os.environ.get('GITHUB_RUN_ID', 'local')}"
    rows = con.execute("""SELECT p.ean FROM cpdb.products p JOIN cpdb.product_flags f ON f.ean = p.ean
                          WHERE f.domain IN ('food','pet','supplement') AND cpdb.nut_missing(p.nutrition)""").fetchall()
    want = {e.lstrip("0"): e for (e,) in rows if exact_code(e)}
    print(json.dumps({"products_without_nutrition": len(rows), "with_exact_barcode": len(want)}), flush=True)
    q = mp.Queue()
    ps = [mp.Process(target=dump_worker, args=(s, want, q)) for s in FACTS]
    [p.start() for p in ps]
    results = [q.get() for _ in ps]
    [p.join() for p in ps]
    found = {}
    for src, res, _ in sorted(results, key=lambda r: list(FACTS).index(r[0])):
        for ean, urls in res.items():
            found.setdefault(ean, (src, urls))
    eans = sorted(found)[: limit or None]
    links = [(ean, url, kind, found[ean][0], run_id) for ean in eans for kind, url in found[ean][1]]
    print(json.dumps({"products_matched": len(found), "products_taken": len(eans), "links": len(links),
                      "nutrition_links": sum(l[2] == "nutrition" for l in links)}), flush=True)
    if not write:
        print("dry run: nothing written"); return
    con.execute("""CREATE TABLE IF NOT EXISTS cpdb.label_images (ean text NOT NULL, url text NOT NULL, kind text NOT NULL,
                   source text NOT NULL, run_id text NOT NULL, added_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (ean, url))""")
    before = con.execute("SELECT count(*) FROM cpdb.label_images").fetchone()[0]
    with con.cursor() as cur:
        cur.executemany("""INSERT INTO cpdb.label_images (ean, url, kind, source, run_id) VALUES (%s,%s,%s,%s,%s)
                           ON CONFLICT DO NOTHING""", links)
    after = con.execute("SELECT count(*) FROM cpdb.label_images").fetchone()[0]
    print(json.dumps({"run_id": run_id, "links_before": before, "links_after": after, "added": after - before}), flush=True)


def gallery_of(html):
    """Pictures of the page's own WooCommerce product gallery only (not related products, logos or banners)."""
    out = []
    for tag in re.findall(r'<div[^>]+class="[^"]*woocommerce-product-gallery__image[^"]*"[^>]*>.*?</div>', html, re.S):
        m = re.search(r'data-large_image="([^"]+)"', tag) or re.search(r'<a[^>]+href="([^"]+)"', tag)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def stage_gallery(con, n):
    rows = con.execute("""
        WITH t AS (SELECT p.ean FROM cpdb.products p JOIN cpdb.product_flags f ON f.ean = p.ean
                   WHERE f.domain IN ('food','pet','supplement') AND cpdb.nut_missing(p.nutrition)),
        c AS (SELECT l.source, l.link, count(*) OVER (PARTITION BY l.source) tot,
                     row_number() OVER (PARTITION BY l.source ORDER BY random()) rn
              FROM cpdb.listings l JOIN t USING (ean)
              WHERE cardinality(l.images) = 1 AND l.images[1] LIKE '%%/wp-content/uploads/%%' AND l.link LIKE 'https://%%')
        SELECT source, link, tot FROM c WHERE rn <= %s AND tot >= 100""", (n,)).fetchall()
    import page_ingredients_job as pj  # same refused-site list, so a site that said no is never asked
    kept, _ = pj.skip_refused([(s, t, link) for s, link, t in rows], {r[0] for r in con.execute("SELECT host FROM cpdb.refused_hosts UNION SELECT domain FROM cpdb.domain_registry WHERE status = 'blocked'").fetchall()})
    by = {}
    for s, link, tot in rows:
        by.setdefault((s, tot), []).append(link)

    def run(item):
        (source, tot), links = item
        stat = {"source": source, "one_picture_listings": tot, "pages": 0, "with_gallery": 0, "with_2plus": 0, "note": ""}
        try:
            p0 = urlsplit(links[0])
            host = Host(f"{p0.scheme}://{p0.netloc}")
            for link in links:
                r = host.get(link)
                if r is None:
                    stat["note"] = "robots.txt disallows"; continue
                if r.status_code != 200:
                    continue
                g = gallery_of(r.text)
                stat["pages"] += 1; stat["with_gallery"] += bool(g); stat["with_2plus"] += len(g) >= 2
        except Blocked as e:
            stat["note"] = f"blocked {e}, left alone"
        except Exception as e:
            stat["note"] = f"failed {type(e).__name__}"
        print(json.dumps(stat), flush=True)

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(run, by.items()))


if __name__ == "__main__":
    stage = sys.argv[1]
    arg = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    if stage in ("off", "dry"):
        stage_dumps(con, arg, stage == "off")
    elif stage == "gallery":
        stage_gallery(con, arg or 12)
    else:
        sys.exit("unknown stage " + stage)
