"""Pictures for products with no img1, by EXACT barcode only (a wrong picture is worse than none). Links only, nothing stored.
Stages (each writes candidates to cpdb.pic_candidates; only 'apply' touches cpdb.products):
  off    Open Food/Beauty/Products/Pet Food Facts dumps: selected FRONT photo of that barcode (old and new dump schema)
  vtex   public VTEX catalog search by EAN; the matched SKU's own ean must equal ours
  pages [hosts]  the store pages we already hold for the barcode (Shopify product .js, else product page showing the barcode)
  apply  download every candidate, reject non-images / tiny / shared pictures, back up, fill img1-3 where img1 is empty
  sheet [n] [source prefix]  print a contact sheet of n applied pictures as base64 lines (for a visual check from the run log)
robots.txt is respected; a host that answers 403/429 or a captcha is left alone for the rest of the run.
Env: DATABASE_URL."""
import base64, collections, concurrent.futures as cf, gzip, hashlib, html as H, io, json, multiprocessing as mp, os, re, sys, threading, time, urllib.request
from urllib.parse import urljoin, urlsplit
import psycopg, requests

UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
REFUSED = {l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt"))
           if l.strip() and not l.startswith("#")}
_REFUSED_RX = "^https?://(" + "|".join(re.escape(h) for h in sorted(REFUSED)) + ")(/|$)"
# no picture we can use: every slot is empty or points to a host that refuses us
NO_PIC = " and ".join(f"(coalesce(p.{c},'')='' or p.{c} ~* '{_REFUSED_RX}')" for c in ("img1", "img2", "img3"))
MISSING = NO_PIC + " and p.ean ~ '^\\d{8,14}$'"
CO_STORES = ["secure.carulla.com", "www.olimpica.com", "www.jumbocolombia.com", "www.locatelcolombia.com", "www.larebajavirtual.com",
             "www.megatiendas.co", "www.mercadocolsubsidio.com", "www.drogueriascolsubsidio.com", "www.drogueriascafam.com.co",
             "www.d1.com.co", "www.eurosupermercados.com.co", "www.mercacentro.com", "www.mercaldas.com"]
INTL = {"www.drogariasaopaulo.com.br": ("789", "790"), "www.drogariaspacheco.com.br": ("789", "790"), "www.paguemenos.com.br": ("789", "790"),
        "www.carrefour.com.ar": ("779",), "www.farmaplus.com.ar": ("779",), "www.farmaciasmedicity.com": ("779",),
        "www.chedraui.com.mx": ("750",), "www.plazavea.com.pe": ("775",), "www.wong.pe": ("775",), "www.metro.pe": ("775",),
        "www.walmart.co.cr": ("744",)}
LOCAL_INTL = tuple({p for v in INTL.values() for p in v})


def db():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute("""create table if not exists cpdb.pic_candidates (ean text not null, url text not null, source text not null,
                   rank int not null default 0, status text not null default 'new', md5 text, at timestamptz default now(), primary key (ean, url))""")
    if con.execute("select to_regclass('cpdb.refused_hosts')").fetchone()[0]:   # keep the rebuild guard's list in step
        for h in REFUSED:
            con.execute("insert into cpdb.refused_hosts (host) values (%s) on conflict do nothing", (h,))
    return con


def missing(con):
    return [r[0] for r in con.execute(f"select ean from cpdb.products p where {MISSING} order by (nutrition is not null) desc, n_sources desc, ean").fetchall()]


def save(con, lock, ean, urls, source):
    with lock:
        for i, u in enumerate(urls[:6]):
            con.execute("insert into cpdb.pic_candidates (ean,url,source,rank) values (%s,%s,%s,%s) on conflict do nothing", (ean, u, source, i))


def norm(code):
    return re.sub(r"\D", "", str(code or "")).lstrip("0")


# ---------------------------------------------------------------- Open *Facts dumps
FACTS = {"off": "openfoodfacts", "obf": "openbeautyfacts", "opf": "openproductsfacts", "opff": "openpetfoodfacts"}


def front_urls(src, code, p):
    u = p.get("image_front_url")
    if u:
        return [u]
    im = p.get("images")
    if not isinstance(im, dict):
        return []
    sel = (im.get("selected") or {}).get("front") or {}                     # new schema
    old = {k[6:]: v for k, v in im.items() if k.startswith("front_")}       # old schema
    if "front" in im:
        old[""] = im["front"]
    lang = str(p.get("lang") or "")
    for pool in (sel, old):
        for l in ["es", "en", lang] + sorted(pool):
            v = pool.get(l)
            if isinstance(v, dict) and v.get("rev"):
                c = code.zfill(13) if len(code) > 8 else code
                folder = f"{c[0:3]}/{c[3:6]}/{c[6:9]}/{c[9:]}" if len(c) > 8 else c
                return [f"https://images.{FACTS[src]}.org/images/products/{folder}/front{'_' + l if l else ''}.{v['rev']}.400.jpg"]
    return []


def dump_worker(src, want):
    con, lock = db(), threading.Lock()
    req = urllib.request.Request(f"https://static.{FACTS[src]}.org/data/{FACTS[src]}-products.jsonl.gz", headers={"User-Agent": UA})
    n = seen = hit = 0
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            for line in io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace"):
                n += 1
                try:
                    p = json.loads(line)
                except ValueError:
                    continue
                code = str(p.get("code") or "").strip()
                ean = want.get(code.lstrip("0"))
                if not ean or not code.isdigit():
                    continue
                seen += 1
                urls = front_urls(src, code, p)
                if urls:
                    save(con, lock, ean, urls, src); hit += 1
    finally:
        print(json.dumps({"dump": src, "scanned": n, "our_barcodes": seen, "with_front": hit}), flush=True)


def stage_off(con):
    want = {e.lstrip("0"): e for e in missing(con)}
    ps = [mp.Process(target=dump_worker, args=(s, want)) for s in FACTS]
    [p.start() for p in ps]; [p.join() for p in ps]
    if any(p.exitcode for p in ps):
        sys.exit("a dump failed")


# ---------------------------------------------------------------- polite HTTP
class Blocked(Exception):
    pass


class Host:
    def __init__(self, base):
        self.base, self.s, self.last = base, requests.Session(), 0.0
        self.s.headers["User-Agent"] = UA
        r = self.s.get(base + "/robots.txt", timeout=20)
        if r.status_code in (403, 429) or r.status_code >= 500:
            raise Blocked(f"robots.txt {r.status_code}")
        self.rules, agents, inrules, mine = [], [], False, False
        for line in (r.text if r.status_code == 200 else "").splitlines():
            k, _, v = line.split("#")[0].partition(":")
            k, v = k.strip().lower(), v.strip()
            if k == "user-agent":
                if inrules:
                    agents, inrules = [], False
                agents.append(v.lower())
                mine = "*" in agents or any("alphadogsalud" in a for a in agents)
            elif k in ("allow", "disallow"):
                inrules = True
                if mine and v:
                    rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in v.rstrip("$")) + ("$" if v.endswith("$") else "")
                    self.rules.append((len(v), k == "allow", re.compile(rx)))

    def allowed(self, path):
        m = [(n, a) for n, a, rx in self.rules if rx.match(path)]
        return not m or max(m)[1]

    def get(self, url, **kw):
        req = requests.Request("GET", url, **kw).prepare()
        p = urlsplit(req.url)
        if not self.allowed(p.path + ("?" + p.query if p.query else "")):
            return None
        time.sleep(max(0, self.last + 1.0 - time.time()))
        self.last = time.time()
        r = self.s.get(req.url, timeout=30)
        if r.status_code in (403, 429) or "cf-challenge" in r.text[:5000] or "g-recaptcha-response" in r.text[:3000]:
            raise Blocked(str(r.status_code))
        return r


def per_host(groups, fn):
    """groups: {host: [items]}; one thread per host, 1 request/second each."""
    deadline = time.time() + float(os.environ.get("MAX_SECONDS", "18000"))

    def run(host):
        items, done, hit, err = groups[host], 0, 0, 0
        try:
            h = Host("https://" + host)
            for it in items:
                if time.time() > deadline:
                    break
                try:
                    hit += bool(fn(h, host, it)); err = 0
                except (requests.RequestException, ValueError, AttributeError, TypeError, KeyError):
                    err += 1
                    if err >= 20:
                        print("too many errors, leaving", host, flush=True); break
                done += 1
                if done % 500 == 0:
                    print(host, done, "/", len(items), "found", hit, flush=True)
        except Blocked as e:
            print("blocked, host skipped:", host, e, flush=True)
        except requests.RequestException as e:
            print("unreachable:", host, type(e).__name__, flush=True)
        print(json.dumps({"host": host, "asked": done, "of": len(items), "found": hit}), flush=True)

    if groups:
        with cf.ThreadPoolExecutor(len(groups)) as ex:
            list(ex.map(run, groups))


def stage_vtex(con):
    lock = threading.Lock()
    eans = missing(con)
    groups = {h: eans for h in CO_STORES}
    for h, pfx in INTL.items():
        groups[h] = [e for e in eans if e[:3] in pfx or e[:3] not in LOCAL_INTL + ("770", "771")]
    path = "/api/catalog_system/pub/products/search"

    def one(h, host, ean):
        if not h.allowed(path):
            raise Blocked("robots.txt disallows the catalog search")
        r = h.get(h.base + path, params={"fq": f"alternateIds_Ean:{ean}"})
        if r is None or r.status_code not in (200, 206):
            return False
        for prod in r.json():
            for it in prod.get("items") or []:
                if norm(it.get("ean")) == ean.lstrip("0"):
                    urls = [i["imageUrl"] for i in it.get("images") or [] if i.get("imageUrl")]
                    if urls:
                        save(con, lock, ean, urls, "vtex:" + host)
                        return True
        return False

    per_host(groups, one)


# ---------------------------------------------------------------- store product pages
# whole words only for the short ones: "KILOGOPPA" is a product, not a logo
ASSET = re.compile(r"(^|[-_.])(logo|banner|icon|favicon|default|share|letrero)([-_.0-9]|$)|no.?disponible|no.?image|sin.?imagen|placeholder|medios.?de.?pago|whatsapp", re.I)


def ld_products(text):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', text, re.S | re.I):
        try:
            stack = [json.loads(m.group(1).strip())]
        except ValueError:
            continue
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                stack += [v for v in x.values() if isinstance(v, (dict, list))]
                t = x.get("@type")
                if t == "Product" or (isinstance(t, list) and "Product" in t):
                    yield x


def page_images(text, url, ean):
    bare = ean.lstrip("0")
    if not re.search(rf"(?<!\d)0*{bare}(?!\d)", url + " " + text):
        return []
    prods = list(ld_products(text))
    codes = lambda p: [norm(p.get(k)) for k in ("gtin", "gtin13", "gtin12", "gtin8", "gtin14", "sku", "mpn")]
    mine = [p for p in prods if bare in codes(p)]
    if not mine and len(prods) == 1 and not any(len(norm(prods[0].get(k))) >= 8 for k in ("gtin", "gtin13", "gtin12", "gtin8", "gtin14")):
        mine = prods
    found = []
    for p in mine:
        im = p.get("image")
        for x in im if isinstance(im, list) else [im]:
            found.append(x.get("url") or x.get("contentUrl") if isinstance(x, dict) else x)
    found += re.findall(r'data-large_image="([^"]+)"', text.split('class="related')[0])   # WooCommerce gallery of this product
    if mine or found:
        found += re.findall(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text)
    out = []
    for u in found:
        if isinstance(u, str) and u.strip():
            u = urljoin(url, H.unescape(u.strip()))
            if not ASSET.search(urlsplit(u).path.rsplit("/", 1)[-1]) and u not in out:
                out.append(u)
    return out


# krika answered 429 (and had no usable picture in the pages it did serve): leave it alone
SKIP_HOSTS = {"www.krika.co"} | REFUSED


def stage_pages(con, only=None):
    lock = threading.Lock()
    rows = con.execute(f"""select distinct l.ean, l.link from cpdb.listings l join cpdb.products p using(ean)
        where {MISSING} and l.link ~ '^https://' and l.link !~* '\\.pdf|netsuite|open(food|beauty|products|petfood)facts|nal\\.usda'
        and l.source !~ '^(off|obf|opf|opff|usda|ficha)'""").fetchall()
    groups = collections.defaultdict(list)
    for ean, link in rows:
        host = urlsplit(link).hostname
        if host not in CO_STORES and host not in INTL and host not in SKIP_HOSTS and (not only or host in only):
            groups[host].append((ean, link))

    def one(h, host, it):
        ean, link = it
        urls, bare = [], ean.lstrip("0")
        clean = link.split("?")[0].rstrip("/")
        if "/products/" in clean:   # Shopify's documented storefront product JSON
            r = h.get(clean + ".js")
            if r is not None and r.status_code == 200 and r.text.lstrip().startswith("{"):
                d = r.json()
                vs = d.get("variants") or []
                mine = [v for v in vs if bare in (norm(v.get("barcode")), norm(v.get("sku")))]
                if mine or (len(vs) == 1 and re.search(rf"(?<!\d)0*{bare}(?!\d)", clean)):
                    own = (mine[0].get("featured_image") or {}).get("src") if mine else None
                    imgs = [own] if own else (d.get("images") or []) if len(vs) == 1 else []
                    urls = [urljoin(link, u) for u in imgs if u]
        if not urls:
            r = h.get(link)
            if r is not None and r.status_code == 200:
                urls = page_images(r.text, link, ean)
        if urls:
            save(con, lock, ean, urls, "page:" + host)
        return bool(urls)

    per_host(groups, one)


# ---------------------------------------------------------------- verify and apply
def limit_group(host):
    """Hosts that share one rate limit, and the gap between our requests to them. The VTEX picture CDN answered 429 at
    one request a second per store name, so all store names share one queue at one request every 5 seconds."""
    return ("vtex-cdn", 5.0) if host.endswith(".vteximg.com.br") else (host, 1.0)


def cdn_off(host):
    """The VTEX picture CDN still answered 429 at one request every 5 seconds (2026-12-24), so these checks do not ask it."""
    return (host or "").endswith(".vteximg.com.br")


class Pace:
    """Polite picture download: a gap between requests; on 429 wait what the host asks (once) and slow down."""
    def __init__(self, gap=1.0):
        self.lock, self.gap, self.last = threading.Lock(), gap, 0.0

    def get(self, url):
        for attempt in (1, 2):
            time.sleep(max(0, self.last + self.gap - time.time()))
            self.last = time.time()
            r = requests.get(url, headers={"User-Agent": UA}, timeout=25)
            if r.status_code != 429 or attempt == 2:
                return r
            wait = r.headers.get("Retry-After", "")
            wait = int(wait) if wait.isdigit() else 60
            if wait > 300:
                return r
            self.gap *= 3
            print("asked to slow down:", urlsplit(url).hostname, "waiting", wait, flush=True)
            time.sleep(wait)


def stage_apply(con):
    from PIL import Image
    rows = con.execute("""select c.ean, c.url from cpdb.pic_candidates c join cpdb.products p using(ean)
        where """ + NO_PIC + """ and c.status='new' and not cpdb.img_is_junk(c.url, c.ean)""").fetchall()
    rows = [r for r in rows if urlsplit(r[1]).hostname not in REFUSED and not cdn_off(urlsplit(r[1]).hostname)]
    rows.sort(key=lambda r: r[1])
    blocked, slots, lock, have = {}, {}, threading.Lock(), collections.Counter()

    def check(row):
        ean, url = row
        host = urlsplit(url).hostname
        group, gap = limit_group(host)
        with lock:
            pace = slots.setdefault(group, Pace(gap))
        with pace.lock:   # one request at a time per image host, at least a second apart
            if group in blocked or have[ean]:   # one good picture per product is enough
                return ean, url, "new", None
            try:
                r = pace.get(url)
                if r.status_code in (403, 429):   # refused, or still limiting us after waiting: leave the host alone
                    blocked[group] = r.status_code
                    print("blocked, image host skipped:", host, r.status_code, flush=True)
                    return ean, url, "new", None
                if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
                    return ean, url, "broken", None
                im = Image.open(io.BytesIO(r.content))
                if min(im.size) < 150 or max(im.size) / min(im.size) > 3.5:
                    return ean, url, "badsize", None
                lo = im.convert("L").resize((32, 32)).getextrema()
                if lo[1] - lo[0] < 25:
                    return ean, url, "blank", None
                have[ean] += 1
                return ean, url, "ok", hashlib.md5(r.content).hexdigest()
            except Exception:
                return ean, url, "broken", None

    with cf.ThreadPoolExecutor(8) as ex:
        for ean, url, status, md5 in ex.map(check, rows):
            con.execute("update cpdb.pic_candidates set status=%s, md5=%s where ean=%s and url=%s", (status, md5, ean, url))
    # one picture answering for different barcodes is a placeholder or a site asset
    con.execute("""update cpdb.pic_candidates c set status='shared' where status='ok' and position(ltrim(ean,'0') in url)=0
        and (exists (select 1 from cpdb.pic_candidates d where d.md5=c.md5 and d.ean<>c.ean)
          or exists (select 1 from cpdb.pic_candidates d where d.url=c.url and d.ean<>c.ean))""")
    used = {r[0] for r in con.execute("""select cpdb.img_key(u) from cpdb.products p, unnest(array[img1,img2,img3]) u
        where u is not null and cpdb.img_key(u) in (select cpdb.img_key(url) from cpdb.pic_candidates where status='ok')""").fetchall()}
    good = collections.defaultdict(list)
    # store catalogue photos first (studio shots), then the store page, then the crowd-sourced photo
    for ean, url, key, md5 in con.execute("""select c.ean, c.url, cpdb.img_key(c.url), c.md5 from cpdb.pic_candidates c join cpdb.products p using(ean)
            where c.status='ok' and """ + NO_PIC + """
            order by c.ean, case when c.source like 'vtex:%' then 0 when c.source like 'page:%' then 1 else 2 end, c.rank, c.url""").fetchall():
        if urlsplit(url).hostname not in REFUSED and (key not in used or ean.lstrip("0") in url) and md5 not in [m for _, m in good[ean]] and len(good[ean]) < 3:
            good[ean].append((url, md5))
    good = {e: [u for u, _ in v] for e, v in good.items() if v}
    con.execute("""create table if not exists cpdb.img_bak_barcode_pics (ean text, img1 text, img2 text, img3 text, new_img1 text,
                   at timestamptz default now())""")
    n = 0
    for ean, u in good.items():
        u = u + [None] * (3 - len(u))
        with con.transaction():
            con.execute("""insert into cpdb.img_bak_barcode_pics (ean,img1,img2,img3,new_img1)
                           select p.ean,p.img1,p.img2,p.img3,%s from cpdb.products p where p.ean=%s and """ + NO_PIC, (u[0], ean))
            r = con.execute("""update cpdb.products p set img1=%s, img2=%s, img3=%s, updated_at=now()
                           where p.ean=%s and """ + NO_PIC + """ returning img1""", (*u, ean)).fetchone()
        n += bool(r and r[0])
    st = dict(con.execute("select status, count(*) from cpdb.pic_candidates group by 1").fetchall())
    left = con.execute("select count(*) from cpdb.products p where " + NO_PIC).fetchone()[0]
    print(json.dumps({"checked_now": len(rows), "candidate_status": st, "products_filled": n, "still_missing": left}), flush=True)


def stage_sheet(con, n, src=""):
    from PIL import Image, ImageDraw
    rows = con.execute("""select distinct on (md5(p.ean)) md5(p.ean), p.ean, p.name, p.img1, c.source from cpdb.products p
        join cpdb.pic_candidates c on c.ean=p.ean and c.url=p.img1
        where c.source like %s order by md5(p.ean) limit %s""", (src + "%", n)).fetchall()
    cols, W, Ht = 5, 200, 215
    sheet = Image.new("RGB", (cols * W, Ht * ((len(rows) + cols - 1) // cols)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (_, ean, name, url, source) in enumerate(rows):
        x, y = (i % cols) * W, (i // cols) * Ht
        try:
            im = Image.open(io.BytesIO(requests.get(url, headers={"User-Agent": UA}, timeout=25).content)).convert("RGB")
            im.thumbnail((190, 185)); sheet.paste(im, (x + 5, y + 2))
        except Exception:
            pass
        d.text((x + 4, y + 190), f"{i} {ean}", fill="black")
        d.rectangle([x, y, x + W - 1, y + Ht - 1], outline="gray")
        print(f"ITEM {i} | {ean} | {(name or '')[:70]} | {source}", flush=True)
    b = io.BytesIO(); sheet.save(b, "JPEG", quality=55)
    s = base64.b64encode(b.getvalue()).decode()
    for i in range(0, len(s), 4000):
        print(f"SHEET{i // 4000:03d} {s[i:i + 4000]}", flush=True)


if __name__ == "__main__":
    con = db(); stage = sys.argv[1]
    if stage == "sheet":
        stage_sheet(con, int(sys.argv[2]) if len(sys.argv) > 2 else 25, sys.argv[3] if len(sys.argv) > 3 else "")
    elif stage == "auto":
        for f in (stage_off, stage_vtex, stage_pages, stage_apply):
            f(con)
    elif stage == "pages" and len(sys.argv) > 2:
        stage_pages(con, set(sys.argv[2].split(",")))
    else:
        {"off": stage_off, "vtex": stage_vtex, "pages": stage_pages, "apply": stage_apply}[stage](con)
