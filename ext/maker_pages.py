"""Fetches the product pages of makers' own sites (robots.txt first, one page a second a site, stops on 403/429) and keeps title, label text and every picture with its
file name and alt words, so pairing and reading can be worked on without asking the site again.   python ext/maker_pages.py <out_dir> [site ...]"""
import html as H, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# site: (brand words in our product names, product page rule)
SITES = {
    "delvecchio.com.co": ("del ?vecchio", r"/productos/."), "dulcesdelvalle.com": ("dulces del valle|del valle", r"/producto/"), "www.levapan.com": ("levapan|gel ?hada|san jorge", r"/productos/."),
    "colacteos.com": ("colacteos|colácteos", r"/productos/."), "huevoskikes.com": ("kikes", r"/productos/."), "coolechera.com": ("coolechera", r"/producto/"), "www.contigo.abbott": ("similac|pediasure|ensure|glucerna|pedialyte", r"/es-co/marca/."),
    "pastaslamuneca.com": ("mu[ñn]eca", r"/productos/."), "www.laconstanciacolombina.com": ("constancia", r"/productos/."), "comapan.com.co": ("comapan", r"/productos/."), "www.pollosbucanero.com": ("bucanero", r"/productos/."),
    "hazdeoros.com": ("haz de oros", r"/productos/."), "www.nestlefamilynes.co": ("klim|nestum|nestogeno|\\bnan\\b|gerber|cerelac|nescare|ascenda", r"/producto/"), "sary.com.co": ("sary", r"/producto/"), "servipan.com.co": ("servipan", r"/productos/."),
    "vitamar.com.co": ("vitamar", r"/producto/"), "www.casaluker.com": ("luker|sol\\b|la especial", r"/producto/"), "hatsu.co": ("hatsu", r"/producto/"), "www.incauca.com": ("incauca", r"/es/producto/"), "toning.com.co": ("toning", r"/[a-z-]+/[a-z0-9-]+"),
    "heladospopsy.com": ("popsy", r"/ecommerce/product/"),
}
WAVE = next((a for a in sys.argv if a.startswith('--wave')), None)
# second wave: sites found by asking for <brand>.com.co / .co / .com of every brand with gaps (site_look.py, 2026-12-30)
SITES.update({d: tuple(v) for d, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", WAVE.replace("--wave", "maker_sites_") + ".json"))).items()} if WAVE else {})
if WAVE:
    sys.argv.remove(WAVE); SITES = {d: v for d, v in SITES.items() if d in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", WAVE.replace("--wave", "maker_sites_") + ".json")))}
TAG = re.compile(r"(?is)<(script|style|noscript|header|footer|nav)[^>]*>.*?</\1>")
BLOCK = re.compile(r"(?i)</?(?:p|div|li|h\d|br|tr|table|section|dt|dd|summary|details|button)\b[^>]*>")


def text(html):
    t = BLOCK.sub("\n", TAG.sub(" ", html)); t = H.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(x for x in (" ".join(l.split()) for l in t.split("\n")) if x)


def pictures(html, base):
    out = {}
    for m in re.finditer(r"(?is)<(img|a)\b([^>]*)>", html):
        alt = re.search(r'(?i)\b(?:alt|title|aria-label)=["\']([^"\']*)', m.group(2)); alt = H.unescape(alt.group(1)) if alt else ""
        for u in re.findall(r'(?i)(?:src|data-[a-z-]*|href|srcset)=["\']([^"\']+)', m.group(2)):
            u = u.split(",")[-1].split(" ")[-2 if u.strip().endswith("w") and " " in u.split(",")[-1].strip() else 0] if "," in u and "w" in u[-2:] else u
            u = H.unescape(u.strip())
            if re.search(r"(?i)\.(jpe?g|png|webp)(\?|$)", u) and not u.startswith("data:"):
                out.setdefault(urljoin(base, u), alt)
    return [[u, a] for u, a in out.items()]


def one(d, out):
    import requests, robots_rules as rr
    T = requests.Session(); T.headers["User-Agent"] = rr.UA; b = "https://" + d; rule = re.compile(SITES[d][1])
    def g(u): time.sleep(1); return T.get(u, timeout=15)
    try:
        q = g(b + "/robots.txt"); rp = rr.parse(q.text if q.status_code == 200 and "<html" not in q.text[:400].lower() else "")
        maps = re.findall(r"(?i)sitemap:\s*(\S+)", q.text) or [b + "/sitemap.xml", b + "/sitemap_index.xml"]; L, seen = [], set()
        while maps and len(seen) < 40:
            m = maps.pop(0)
            if m in seen: continue
            seen.add(m)
            try: x = g(m)
            except Exception: continue
            for v in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]\s]+)", x.text):
                v = H.unescape(v); (maps if v.split("?")[0].endswith((".xml", ".gz")) else L).append(v)
        home = g(b + "/"); q = [urljoin(home.url, v) for v in re.findall(r'href=["\']([^"\'#?]+)', home.text)]; L += q
        todo = list(dict.fromkeys(v for v in L if urlsplit(v).netloc.replace("www.", "") == d.replace("www.", "") and rule.search(urlsplit(v).path) and rr.allowed(rp, v))); rows, i = [], 0
        t0 = time.time()
        while i < len(todo) and i < 500 and time.time() - t0 < 900:                      # one slow site must not hold the others
            u = todo[i]; i += 1
            try: x = g(u)
            except Exception: continue
            if x.status_code in (403, 429): print("MP", d, "refused", x.status_code, "after", i, flush=True); break
            if x.status_code != 200: continue
            for v in re.findall(r'href=["\']([^"\'#?]+)', x.text):
                v = urljoin(x.url, v)
                if urlsplit(v).netloc == urlsplit(x.url).netloc and rule.search(urlsplit(v).path) and v not in todo and not re.search(r"\.\w{2,4}$", v) and rr.allowed(rp, v): todo.append(v)
            h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", x.text) or re.search(r"(?is)<title>(.*?)</title>", x.text)
            rows.append({"site": d, "url": u, "title": text(h.group(1)) if h else "", "text": text(x.text)[:9000], "pics": pictures(TAG.sub(" ", x.text), x.url)[:80]})
        json.dump(rows, open(os.path.join(out, d.replace(".", "_") + ".jgz"), "w"), ensure_ascii=False); print("MP", d, "pages", len(rows), "with ingredient word", sum("ngrediente" in r["text"] for r in rows), "table pictures", sum(any(re.search(r"(?i)tabla|nutri", u.rsplit("/", 1)[-1] + a) for u, a in r["pics"]) for r in rows), flush=True)
    except Exception as e: print("MP", d, "ERR", type(e).__name__, str(e)[:120], flush=True)


def main():
    import psycopg
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); D = sys.argv[2:] or list(SITES)
    with psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on -c statement_timeout=600000") as c:      # one plain pass each, joined here: the joined regex took 35 minutes a site
        F = {e for (e,) in c.execute("SELECT ean FROM cpdb.product_flags WHERE domain <> 'medicine'")}; N = dict(c.execute("SELECT ean, n_stores FROM cpdb.price_summary").fetchall())
        R = c.execute("SELECT ean, name, brand, ingredients IS NULL, cpdb.nut_missing(nutrition) FROM cpdb.products").fetchall()
    P = {}
    import unicodedata
    SQ = lambda b: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', (b or '').lower()).encode('ascii', 'ignore').decode())
    for d in D:
        x = re.compile(SITES[d][0], re.I); P[d] = [[*r, N.get(r[0], 0)] for r in R if r[0] in F and (x.search(r[1] or "") or x.search(r[2] or "") or (WAVE == '--wave3' and SITES[d][0] == SQ(r[2])))]
        print("MP products", d, len(P[d]), "gaps", sum(r[3] or r[4] for r in P[d]), flush=True)
    json.dump(P, open(os.path.join(out, "products.jgz"), "w"), ensure_ascii=False)
    with ThreadPoolExecutor(110) as ex: list(ex.map(lambda d: one(d, out), D))


if __name__ == "__main__":
    main()
