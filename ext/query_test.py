"""Which search finds real labels? (2027-01-02) Same N best-selling foods without a list, four queries each:
A pictures "<name> ingredientes" (what we run now), B pictures "<name> informacion nutricional ingredientes tabla", C pictures "<barcode>", D web pages "<name>" ingredientes.
The pages behind every matching result are opened too (robots.txt, refused hosts and bot checks respected): written list + photo gallery.
Out: qtest.json, contact sheets q_NNN.jpg + meta_q.json. Every search is logged (providers brave, brave_b, brave_c, brave_web) and counts for the free cap.
Usage: python query_test.py <out dir> <n products>"""
import collections, concurrent.futures as cf, html as H, json, os, re, sys, time
from urllib.parse import urljoin, urlsplit
import requests
ARGS = sys.argv[1:]; sys.argv = [sys.argv[0], "x.gz"]
import api_image_search as a                         # noqa: E402
sys.argv = [sys.argv[0], "probe"]
import page_ingredients_job as pj, robots_rules, label_pack as lp, sheet_pack as sp   # noqa: E402
from shop_queue_deny import DENY                     # noqa: E402
from PIL import Image, ImageDraw                     # noqa: E402
import psycopg                                       # noqa: E402

OUT, N = ARGS[0], int(ARGS[1]); CAP = 900; KEY = os.environ["BRAVE_API_KEY"]
HD = {"X-Subscription-Token": KEY, "Accept": "application/json"}


def pictures(q):
    r = requests.get("https://api.search.brave.com/res/v1/images/search", headers=HD, params={"q": q, "search_lang": "es", "count": 50, "safesearch": "strict"}, timeout=30)
    if r.status_code != 200: return r.status_code, []
    return 200, [(x.get("title") or "", (x.get("properties") or {}).get("url") or "", x.get("url") or "", (x.get("properties") or {}).get("width"), (x.get("properties") or {}).get("height")) for x in r.json().get("results", [])]


def pages(q):
    r = requests.get("https://api.search.brave.com/res/v1/web/search", headers=HD, params={"q": q, "search_lang": "es", "count": 20}, timeout=30)
    if r.status_code != 200: return r.status_code, []
    return 200, [(x.get("title") or "", x.get("url") or "", re.sub("<[^>]+>", "", " ".join([x.get("description") or ""] + (x.get("extra_snippets") or [])))) for x in (r.json().get("web") or {}).get("results", [])]


def gallery(t, u):
    got = []
    for m in re.finditer(r'(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>', t):
        for x in re.findall(r'"image"\s*:\s*(\[[^\]]*\]|"[^"]*"|\{[^}]*\})', m.group(1)): got += re.findall(r'https?:[^"\s]+', x.replace("\\/", "/"))
    got += re.findall(r'data-large_image="([^"]+)"', t) + re.findall(r'data-zoom-image="([^"]+)"', t) + re.findall(r'data-zoom="([^"]+)"', t)
    m = re.search(r'"images"\s*:\s*(\[(?:"[^"]*",?)+\])', t)
    if m: got += re.findall(r'"([^"]+)"', m.group(1).replace("\\/", "/"))
    got += re.findall(r'<meta[^>]+og:image"[^>]+content="([^"]+)"', t)
    return list(dict.fromkeys(urljoin(u, H.unescape(x)) for x in got if not re.search(r"logo|placeholder|\.svg", x, re.I)))[:12]


def main():
    os.makedirs(OUT, exist_ok=True); con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); q = con.execute
    con2 = sp.Conn(); lp.ob.load_refused(con2)
    used = q("select count(*) from cpdb.img_search_log where provider like 'brave%%' and searched_at >= date_trunc('month', now())").fetchone()[0]
    print("QT used", used, flush=True); assert used + 4 * N <= CAP
    bad = {d for (d,) in q("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'").fetchall()}
    rows = q("""select p.ean, p.name from cpdb.products p join cpdb.price_summary s using(ean) join cpdb.product_flags f using(ean) where f.domain='food' and s.n_stores>=3 and p.ingredients is null
        and p.ean ~ '^77\\d{11}$' and length(p.name)>=10 and not exists (select 1 from cpdb.img_search_log g where g.ean=p.ean) and p.name !~* 'huevo|surtid|combo|oferta| x ?[2-9] ?un' order by md5(p.ean) limit %s""", (N,)).fetchall()
    R, last, stop = [], 0, set()
    for ean, name in rows:
        n = re.sub(r"\s+", " ", re.sub(r"[|—–]+.*$", "", name)).strip(); rec = dict(ean=ean, name=name, A=[], B=[], C=[], D=[])
        for k, prov, fn, text in (("A", "brave", pictures, n + " ingredientes colombia"), ("B", "brave_b", pictures, n + " información nutricional ingredientes tabla"), ("C", "brave_c", pictures, ean), ("D", "brave_web", pages, n + " ingredientes")):
            if k in stop: continue
            time.sleep(max(0, 1.1 - (time.time() - last))); last = time.time(); st, res = fn(text)
            if st != 200:
                print("QT stop", k, st, flush=True); stop.add(k); continue
            if k == "D": rec[k] = [(t, u, s[:700]) for t, u, s in res if not a.BLOCK.search(u) and a.keep(ean, name, t + " " + s, u, u, 999, 999)][:6]
            else: rec[k] = [(t, i, p) for t, i, p, w, h in res if a.keep(ean, name, t, i, p, w, h)][:8]
            q("insert into cpdb.img_search_log (ean,provider,n_results,n_kept,status) values (%s,%s,%s,%s,200) on conflict do nothing", (ean, prov, len(res), len(rec[k])))
        R.append(rec)
    # the pages
    by = collections.defaultdict(dict)
    for r in R:
        for k in "ABCD":
            for x in r[k]:
                u = x[2] if k != "D" else x[1]; h = urlsplit(u).netloc.lower(); b = h[4:] if h.startswith("www.") else h
                if u.startswith("http") and not (b in bad or h in bad or any(b.endswith("." + d) for d in bad) or DENY.search(h) or a.BLOCK.search(u)): by[h][u] = None
    def host(item):
        h, us = item; s = requests.Session(); s.headers["User-Agent"] = pj.UA; got = {}
        try:
            z = s.get(f"https://{h}/robots.txt", timeout=20)
            if z.status_code in (401, 403, 429) or robots_rules.is_challenge(z.text): return got
            rp = robots_rules.parse(z.text if z.status_code == 200 else "")
            for u in list(us)[:12]:
                if not robots_rules.allowed(rp, u, pj.UA): continue
                x = s.get(u, timeout=30); time.sleep(1)
                if x.status_code in (403, 429) or robots_rules.is_challenge(x.text): break
                if x.status_code != 200 or "html" not in x.headers.get("content-type", ""): continue
                t = x.text; got[u] = dict(ean_in=None, lst=pj.page_lists(t)[0], pics=gallery(t, u), title=(re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0][:150], text=t)
        except requests.RequestException: pass
        return got
    P = {}
    with cf.ThreadPoolExecutor(16) as ex:
        for g in ex.map(host, by.items()): P.update(g)
    print("QT hosts", len(by), "pages asked", sum(map(len, by.values())), "opened", len(P), flush=True)
    meta, sheets = [], []
    for r in R:
        pics = collections.defaultdict(set); r["pages"] = []
        for k in "ABC":
            for t, i, p in r[k]: pics[i].add(k)
        for k in "ABCD":
            for x in r[k]:
                u = x[2] if k != "D" else x[1]; g = P.get(u)
                if not g: continue
                ok = r["ean"] in g["text"] or a.keep(r["ean"], r["name"], g["title"], "x", "", 999, 999)
                if u not in [y["u"] for y in r["pages"]]: r["pages"].append(dict(u=u, k=k, ok=ok, ean=r["ean"] in g["text"], title=g["title"], lst=g["lst"]))
                else: [y for y in r["pages"] if y["u"] == u][0]["k"] += k
                if ok:
                    for i in g["pics"]: pics[i].add("g" + k)
        ims = []
        for i in list(pics)[:40]:
            try: im = lp.get(i)
            except Exception: im = None
            if im is not None: ims.append((i, im))
        d = sp.different(ims)[:12]; r["pics"] = [(i, sorted(pics[i]), list(im.size)) for i, im in d]
        W = 300; S = Image.new("RGB", (W * 6, 20 + (W + 4) * 2), "white"); D = ImageDraw.Draw(S); D.text((4, 4), f"P{len(meta)} {r['ean']} {r['name'][:110]}", fill="red")
        for c, (i, im) in enumerate(d):
            im = im.copy(); im.thumbnail((W - 4, W - 4)); x, y = (c % 6) * W, 20 + (c // 6) * (W + 4); S.paste(im, (x, y)); D.rectangle((x, y, x + 20, y + 14), fill="yellow"); D.text((x + 3, y + 2), str(c), fill="black")
        meta.append(r); sheets.append(S)
    for j in range(0, len(sheets), 2):
        g = sheets[j:j + 2]; S = Image.new("RGB", (1800, sum(x.size[1] for x in g)), "white"); y = 0
        for x in g: S.paste(x, (0, y)); y += x.size[1]
        S.save(f"{OUT}/q_{j // 2:03d}.jpg", quality=86)
    json.dump(meta, open(f"{OUT}/meta_q.json", "w"), ensure_ascii=False)
    for k in "ABCD": print("QT", k, "products with a match", sum(bool(r[k]) for r in R), "of", len(R), flush=True)
    print("QT pages with a clean list on a proven page", sum(any(p["ok"] and p["lst"] for p in r["pages"]) for r in R), flush=True)


if __name__ == "__main__":
    main()
