"""Analysis only: makers of the best sellers with a gap. For each site: robots, sitemap, 14 product-like pages, share with label text or a table picture."""
import re, time, random, requests, collections, robots_rules as rr
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, unquote
vis = lambda h: re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", h))
import os, psycopg, unicodedata
from shop_queue_deny import DENY
with psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on -c statement_timeout=600000") as c:
    B = c.execute("""SELECT lower(brand), count(*) FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) WHERE brand IS NOT NULL AND ((f.domain='food' AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition))) OR (f.domain IN ('personal_care','cleaning','pet','supplement') AND p.ingredients IS NULL)) GROUP BY 1 HAVING count(*) >= 2 ORDER BY 2 DESC""").fetchall()
    DONE = {re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", b).encode("ascii", "ignore").decode()) for (b,) in c.execute("SELECT lower(brand) FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) WHERE f.domain='food' AND brand IS NOT NULL AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition)) GROUP BY 1 HAVING count(*) >= 6").fetchall()}
    BAD = {h for (h,) in c.execute("SELECT host FROM cpdb.refused_hosts")} | {h for (h,) in c.execute("SELECT domain FROM cpdb.domain_registry WHERE status='blocked'")}
import sys; K, N = map(int, sys.argv[1].split('/')); G = collections.Counter()
for b, n in B:
    k = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", b).encode("ascii", "ignore").decode())
    if len(k) >= 4 and k not in DONE: G[k] += n
C = [k + t for k, n in [x for n, x in enumerate(G.most_common()) if n % N == K] for t in (".com.co", ".co", ".com")]
C = [d for d in C if d not in BAD and "www." + d not in BAD and not DENY.search(d)]
print("LOOK brands", len(G), "addresses", len(C), flush=True)
def one(d):
    T = requests.Session(); T.headers["User-Agent"] = rr.UA
    def g(u): time.sleep(1); return T.get(u, timeout=12)
    b = "https://" + d
    try:
        q = g(b + "/robots.txt"); rp = rr.parse(q.text if q.status_code == 200 and "<html" not in q.text[:400].lower() else "")
        h = g(b + "/")
        if h.status_code != 200: return
        maps = re.findall(r"(?i)sitemap:\s*(\S+)", q.text)[:4] or [b + "/sitemap.xml", b + "/sitemap_index.xml"]; L = []; seen = set()
        while maps and len(seen) < 6:
            m = maps.pop(0)
            if m in seen: continue
            seen.add(m)
            try: x = g(m)
            except Exception: continue
            u = [v.replace("&amp;", "&") for v in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]\s]+)", x.text)]
            subs = [v for v in u if v.split("?")[0].endswith((".xml", ".gz"))]; maps += sorted(subs, key=lambda v: "product" not in v)[:8]; L += [v for v in u if v not in subs]
        if not L: L = [urljoin(h.url, v) for v in set(re.findall(r'href=["\']([^"\'#?]+)', h.text)) if urlsplit(urljoin(h.url, v)).netloc == urlsplit(h.url).netloc]
        P = [v for v in L if re.search(r"(?i)/product|/p$|/tienda/|/marca|/portafolio", v)] or L; dirs = collections.Counter(urlsplit(v).path.split("/")[1] if "/" in urlsplit(v).path else "" for v in L).most_common(5)
        random.seed(5); S = random.sample(P, min(8, len(P))); ing = nut = pic = 0; ex = ""; px = ""
        for u in S:
            if not rr.allowed(rp, u): continue
            try: x = g(u)
            except Exception: continue
            if x.status_code in (403, 429): ex = "BLOCK %d" % x.status_code; break
            t = vis(x.text); m = re.search(r"(?i)ingredientes?\s*:?\s", t); ing += bool(m and t[m.end():m.end() + 250].count(",") >= 3); nut += bool(re.search(r"(?i)(calor[ií]as|energ[ií]a).{0,120}(grasa|prote)", t))
            p = re.findall(r'(?i)["\'(]([^"\'()\s]*(?:tabla|nutri|ingredientes)[^"\'()\s]*\.(?:jpe?g|png|webp|pdf))', x.text); pic += bool(p); px = px or (p[0][:110] if p else "")
            if m and not ex: ex = u + " >> " + t[m.start():m.start() + 130]
        if not (ing or nut or pic) or not re.search(r"(?i)colombia|bogot|medell|\bcali\b|\+57|invima|[.]com[.]co", h.text): return
        print("LOOK", G[d.split(".")[0]], d, h.url, "urls", len(L), "prod-like", len(P), dirs, "| read", len(S), "ing", ing, "nut", nut, "pic", pic, px, "|", ex[:330] or S[:2], flush=True)
    except Exception: return
with ThreadPoolExecutor(100) as ex: list(ex.map(one, C))
