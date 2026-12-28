"""Own image scraper #1: stores that name product photos by barcode.
Several Colombian shops serve images at URLs built from the EAN (found via image search), e.g.
  surtiplaza.co/assets/catalogoproductos/<ean>.png, galenica.co/assets/productos/<ean>.webp,
  storage.googleapis.com/cf-max/items/igm/1500x1500/<ean>-<n>.png (several angles -> often the back label).
For every product still missing ingredients or nutrition we ask each template with a light HEAD request
(robots.txt respected, ~3 req/s per host, hosts in parallel; sites that refused or blocked us are never asked) and keep the URLs that exist as listing images
(source ean_cdn), so the OCR queue reads them.
Usage: python ean_image_probe.py <offset> <count> <out.jsonl.gz>"""
import os, sys, json, gzip, time, datetime, threading, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
import hashlib
import requests, psycopg

OFFSET, COUNT, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
DEADLINE = time.time() + float(os.environ.get("MAX_SECONDS", "19000"))
UA = "Mozilla/5.0 (compatible; cpdb-research/1.0; +https://github.com/Rodantmat/colombia-product-db)"
# host -> (list of url templates, multi-angle?)  multi-angle hosts: try -1, and only if it exists try -2..-6
TEMPLATES = {
    "www.surtiplaza.co": (["https://www.surtiplaza.co/assets/catalogoproductos/{ean}.png"], False),
    "galenica.co": (["https://galenica.co/assets/productos/{ean}.webp"], False),
    "storage.googleapis.com": (["https://storage.googleapis.com/cf-max/items/igm/1500x1500/{ean}-{n}.png"], True),
}
RATE = float(os.environ.get("PER_HOST_RPS", "3"))


def site(h):
    h = (h or "").strip().lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def load_refused(con):
    """Sites that refused us (ext/refused_hosts.txt, cpdb.refused_hosts) or whose robots.txt blocks us (registry)."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt"), encoding="utf-8") as f:
        bad = {site(l) for l in f if l.strip() and not l.startswith("#")}
    for (h,) in con.execute("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'").fetchall():
        bad.add(site(h))
    return bad


def is_refused(h, bad):
    h = site(h)
    return any(h == b or h.endswith("." + b) for b in bad)


class Refused(Exception):
    """The site told us no (403) or to stop (429): leave it alone."""


def check_refusal(r, missing_403=False):
    if r.status_code == 429 or (r.status_code == 403 and not missing_403):
        raise Refused(r.status_code)


def robots_ok(host, path):
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = requests.get(f"https://{host}/robots.txt", headers={"User-Agent": UA}, timeout=20)
        if r.status_code in (401, 403, 429):
            return False
        if r.status_code >= 400:
            return True
        rp.parse(r.text.splitlines())
        return rp.can_fetch(UA, f"https://{host}{path}")
    except Exception:  # noqa: BLE001
        return True


def exists(sess, url, sig=None, missing_403=False):
    """True when the URL serves a real image. `sig` = placeholder signatures of this template (size, md5):
    many shop CDNs (Magento etc.) answer an unknown barcode with 200 + a generic 'no image' picture, so on those
    templates the bytes are fetched and anything matching the placeholder is a miss."""
    try:
        if sig:
            r = sess.get(url, headers={"User-Agent": UA}, timeout=20)
            check_refusal(r, missing_403)
            ct = r.headers.get("content-type", "")
            if r.status_code != 200 or not ct.startswith("image/") or len(r.content) <= 3000:
                return False
            return (len(r.content), hashlib.md5(r.content).hexdigest()) not in sig and \
                hashlib.md5(r.content).hexdigest() not in {m for _, m in sig}
        r = sess.head(url, headers={"User-Agent": UA}, timeout=20, allow_redirects=True)
        if r.status_code == 405:
            r = sess.get(url, headers={"User-Agent": UA, "Range": "bytes=0-0"}, timeout=20, stream=True)
        check_refusal(r, missing_403)
        ct = r.headers.get("content-type", "")
        size = int(r.headers.get("content-length") or 0)
        return r.status_code in (200, 206) and ct.startswith("image/") and (size == 0 or size > 3000)
    except Refused:
        raise
    except Exception:  # noqa: BLE001
        return False


FAKE_EANS = ["0000000000017", "9999999999994", "1234567000003"]   # barcodes no shop sells


def placeholder_sig(sess, tpl):
    """Ask the template for barcodes that cannot exist. If the host still returns an image, that image is its
    'not found' placeholder: return its signatures so real probing can reject it. None = honest 404s."""
    sig, missing_403 = set(), False
    for fe in FAKE_EANS:
        try:
            r = sess.get(tpl.format(ean=fe, n=1), headers={"User-Agent": UA}, timeout=20)
            # object storage answers a missing file with 403 and an XML error; any other 403 is a refusal
            if r.status_code == 403 and "xml" in r.headers.get("content-type", ""):
                missing_403 = True
            check_refusal(r, missing_403)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                sig.add((len(r.content), hashlib.md5(r.content).hexdigest()))
        except Refused:
            raise
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.4)
    return sig or None, missing_403


def probe_host(host, eans, found, stats):
    try:
        probe_templates(host, eans, found, stats)
    except Refused as e:
        print("refused, stopped", host, e, flush=True)


def probe_templates(host, eans, found, stats):
    tpls, multi = TEMPLATES[host]
    sample = tpls[0].format(ean="7702914159401", n=1)
    if not robots_ok(host, "/" + sample.split("/", 3)[3]):
        print("robots disallow", host, flush=True); return
    sess = requests.Session(); gap = 1.0 / RATE; last = 0.0
    checked = {t: placeholder_sig(sess, t) for t in tpls}
    sigs = {t: c[0] for t, c in checked.items()}
    for t, sg in sigs.items():
        if sg:
            print("placeholder host/template", host, t, sorted(sg)[:2], flush=True)
    for ean in eans:
        if time.time() > DEADLINE:
            break
        for t in tpls:
            if "{n}" not in t:
                cand = [t.format(ean=ean)]
            else:
                cand = [t.format(ean=ean, n=n) for n in range(1, 7)]
            hits = 0
            for k, u in enumerate(cand):
                wait = gap - (time.time() - last)
                if wait > 0:
                    time.sleep(wait)
                last = time.time(); stats[host] = stats.get(host, 0) + 1
                if exists(sess, u, sigs.get(t), checked[t][1]):
                    found.setdefault(ean, []).append(u); hits += 1
                elif multi and (hits or k >= 1):   # angles are numbered 1..n: stop at the first gap (or after 1-2 misses)
                    break


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = con.execute("""select ean, name from cpdb.products left join cpdb.price_summary ps using (ean)
        where ean ~ '^\\d{8,14}$' and (ingredients is null or cpdb.nut_missing(nutrition))
        order by (category ~* 'aliment|bebida|lacteo|despensa|snack|galleta|dulce|cereal|congelad|panader|carnes|fruver|bebe') desc,
                 (coalesce(ps.n_stores,0) >= 3) desc, n_sources desc, ean offset %s limit %s""", (OFFSET, COUNT)).fetchall()
    names = dict(rows); eans = [r[0] for r in rows]
    try:   # templates learned by discovery_loop.py (any image URL that contains its own barcode)
        for t, h in con.execute("select template, host from cpdb.ean_url_templates where hits >= 5 order by hits desc limit 60").fetchall():
            if h not in TEMPLATES:
                TEMPLATES[h] = ([t], "{n}" in t)
            elif t not in TEMPLATES[h][0]:
                TEMPLATES[h][0].append(t)
    except Exception as e:  # noqa: BLE001 - table may not exist yet
        print("no learned templates", type(e).__name__, flush=True)
    bad = load_refused(con)
    for h in list(TEMPLATES):
        tpls = [t for t in TEMPLATES[h][0] if not is_refused(t.split("/")[2], bad)]
        if is_refused(h, bad) or not tpls:
            print("left out (site refused or blocked us)", h, flush=True); del TEMPLATES[h]
        else:
            TEMPLATES[h] = (tpls, TEMPLATES[h][1])
    print("templates", {h: v[0] for h, v in TEMPLATES.items()}, flush=True)
    print("eans", len(eans), flush=True)
    found, stats = {}, {}
    with ThreadPoolExecutor(len(TEMPLATES)) as ex:
        for h in TEMPLATES:
            ex.submit(probe_host, h, eans, found, stats)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for ean, imgs in found.items():
            f.write(json.dumps({"source": "ean_cdn", "source_sku_id": ean, "source_product_id": ean, "ean": ean, "name": names.get(ean),
                                "brand": None, "categories": [], "link": None, "images": list(dict.fromkeys(imgs)), "description": None,
                                "specs": {"found_by": "ean_named_image"}, "measurement_unit": None, "unit_multiplier": None,
                                "price_cop": None, "seller": None, "crawled_at": now}, ensure_ascii=False) + "\n")
    print(json.dumps({"requests": stats, "products_with_images": len(found),
                      "images": sum(len(v) for v in found.values())}), flush=True)


if __name__ == "__main__":
    main()
