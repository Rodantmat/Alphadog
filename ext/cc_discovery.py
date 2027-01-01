"""Find Colombian online stores nobody told us about, from Common Crawl's public URL index (2026-12-28: the search-engine route
answered 429 after 7 queries a run, so new sites had gone flat at ~29 a day).
The index is sorted by reversed host name; cluster.idx says which blocks hold '.co' (3,000 URLs a block). Every block is read once, the
product-page addresses are counted per site, and a site is kept when several of its product names are things we cover.
New sites go to cpdb.found_domains -> discovery_loop.py checks robots.txt and probes them. No store is contacted here.
Usage: python cc_discovery.py [max_blocks=0 (all)] [--dry]    Env: DATABASE_URL"""
import collections, concurrent.futures as cf, gzip, json, os, re, sys, time
from urllib.parse import urlsplit, unquote
import psycopg, requests

ARG = [a for a in sys.argv[1:] if not a.startswith("--")]
MAXB, DRY = int(ARG[0]) if ARG else 0, "--dry" in sys.argv
S = requests.Session(); S.headers["User-Agent"] = "ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
PROD = re.compile(r"/(?:products?|productos?|tienda|shop|p|item|catalogo)/[^/?]{6,}|/[^/?]{8,}/p/?$|/[^/?]{10,}-\d{4,}(?:\.html)?$", re.I)
WORDS = re.compile(r"\b(leche|yogur\w*|queso|mantequilla|galletas?|chocolat\w*|caf[eé]|te|avena|granola|cereal|arroz|pasta|harina|aceite|salsa|atun|panela|miel|mermelada|snacks?|papas|mani|"
                   r"jugo|gaseosa|agua|cerveza|vino|ron|whisky|bebida|proteina|whey|creatina|colageno|vitaminas?|omega|suplemento|shampoo|champu|acondicionador|crema|jabon|desodorante|serum|"
                   r"protector|bloqueador|labial|perfume|maquillaje|tinte|dental|panales|panitos|detergente|suavizante|desinfectante|limpiador|lavaloza|ambientador|concentrado|perros?|gatos?|"
                   r"cachorro|alimento|purina|royal|tabletas|capsulas|jarabe|gotas|gel|pan|arepas?|salchich\w*|jamon|helado|dulce|arequipe|caramelos?|gomitas|especias|condimento|quinua|chia|stevia)\b", re.I)


# same list as discovery_loop.py: terms forbid it, they block bots, or they are not product sources
DENY = re.compile(r"sex-?shop|lovestore|erotic|juguetesex|placer|rappi|mercadolibre|mlstatic|amazon|facebook|instagram|tiktok|youtube|pinterest|twitter|(?:^|[/.])x\.com(?![.\w])|google|gstatic|"
                  r"googleapis|(?:^|[/.])bing\.com|wikipedia|fitia|farmatodo|drogueriasanjorge|incibeauty|openfoodfacts|vtexassets|vteximg|"
                  r"cloudfront|shopify\.com|wp\.com|uber\.com|walmartimages|cdn\.|lookaside|reddit|scribd|pdfcoffee|exito\.com|"
                  r"carulla\.com|zapatoca|comapan|pidecolanta|netsuite\.com", re.I)
NOT_OURS = re.compile(r"erotic|sex|moto|biker|hotel|inmobil|muebles|ferrete|autopart|repuesto|zapat|calzado|ropa|joyer|libro|blogspot|wordpress")


def get(url, **k):
    for i in range(5):
        try:
            r = S.get(url, timeout=120, **k)
            if r.status_code in (200, 206):
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(20 * (i + 1))
        except requests.RequestException:
            time.sleep(10)
    return None


def block(j):
    base, f, off, ln = j
    r = get(f"{base}{f}", headers={"Range": f"bytes={off}-{off + ln - 1}"})
    out = collections.defaultdict(lambda: [0, set(), 0, set()])
    if r is None:
        return None
    for l in gzip.decompress(r.content).decode("utf-8", "replace").splitlines():
        if not l.startswith("co,"):
            continue
        i = l.find("{")
        try:
            d = json.loads(l[i:])
        except ValueError:
            continue
        u = d.get("url", "")
        if d.get("status") != "200":
            continue
        p = urlsplit(u)
        if PROD.search(p.path):
            h = p.netloc.lower().split(":")[0].removeprefix("www.")
            o = out[h]; o[0] += 1
            slug = re.sub(r"[-_/+%0-9]+", " ", unquote(p.path))
            m = {w.lower() for w in WORDS.findall(slug)}
            if m:
                o[2] += 1; o[3] |= m
                if len(o[1]) < 40:
                    o[1].add(slug.strip()[-60:])
    return {h: (n, list(s), f, list(w)) for h, (n, s, f, w) in out.items()}


def main():
    c = S.get("https://index.commoncrawl.org/collinfo.json", timeout=60).json()
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute("create table if not exists cpdb.cc_runs (crawl text primary key, blocks int, hosts int, kept int, new_domains int, at timestamptz default now())")
    seen = {r[0] for r in con.execute("select crawl from cpdb.cc_runs").fetchall()}
    cid = next((x["id"] for x in c if x["id"] not in seen), None)
    if not cid:
        print("every published crawl was already read"); return
    base = f"https://data.commoncrawl.org/cc-index/collections/{cid}/indexes/"
    r = get(base + "cluster.idx", stream=True)
    if r is None:
        sys.exit("cluster.idx not available")
    jobs, prev = [], None
    for l in r.iter_lines(decode_unicode=False):
        a = l.decode("utf-8", "replace").split("\t")
        k = a[0]
        if k.startswith("co,"):
            if prev and not jobs:
                jobs.append(prev)                          # the block before may end with the first .co addresses
            jobs.append((base, a[1], int(a[2]), int(a[3])))
        elif k > "co-" and jobs:
            break
        prev = (base, a[1], int(a[2]), int(a[3]))
    r.close()
    total = len(jobs)
    if MAXB:
        jobs = jobs[:: max(1, total // MAXB)][:MAXB]
    print(cid, "blocks with .co addresses:", total, "reading", len(jobs), flush=True)
    H = collections.defaultdict(lambda: [0, set(), 0, set()]); bad = 0; t0 = time.time()
    with cf.ThreadPoolExecutor(6) as ex:
        for n, o in enumerate(ex.map(block, jobs), 1):
            if o is None:
                bad += 1; continue
            for h, (k, s, f, w) in o.items():
                H[h][0] += k; H[h][2] += f; H[h][3].update(w)
                if len(H[h][1]) < 60:
                    H[h][1].update(s)
            if n % 200 == 0:
                print(n, "blocks", len(H), "hosts", f"{time.time()-t0:.0f}s", flush=True)
    keep = {h: v for h, v in H.items() if len(v[1]) >= 3 and len(v[3]) >= 3 and v[2] >= 0.2 * v[0] and not NOT_OURS.search(h)}   # at least a fifth of its products are in our field
    ref = {l.strip().lower().removeprefix('www.') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'refused_hosts.txt')) if l.strip() and l[0] != '#'} | {x[0] for x in con.execute("select host from cpdb.refused_hosts").fetchall()}
    keep = {h: v for h, v in keep.items() if not DENY.search(h) and not any(h == b or h.endswith('.' + b) for b in ref)}
    known = {x[0] for x in con.execute("select domain from cpdb.domain_registry").fetchall()}
    new = {h: v for h, v in keep.items() if h not in known}
    print("DONE", json.dumps({"crawl": cid, "blocks": len(jobs), "failed": bad, "hosts_with_products": len(H), "in_our_field": len(keep), "new": len(new)}), flush=True)
    for h, v in sorted(new.items(), key=lambda x: -x[1][0])[:40]:
        print("  NEW", h, v[0], "|", " ; ".join(sorted(v[1])[:3])[:150], flush=True)
    if DRY:
        return
    for h, v in new.items():
        con.execute("insert into cpdb.domain_registry (domain, origin, note) values (%s,'common-crawl',%s) on conflict do nothing", (h, f"cc product pages={v[0]} in field={v[2]}"))
    if not MAXB:
        con.execute("insert into cpdb.cc_runs values (%s,%s,%s,%s,%s,now()) on conflict do nothing", (cid, total, len(H), len(keep), len(new)))


if __name__ == "__main__":
    main()
