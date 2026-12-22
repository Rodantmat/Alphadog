"""Polite probe of a store's public sitemap + a few product pages. No writes.
usage: store_probe.py <sitemap_url> [N]  -> prints one JSON line.
Honest UA, 1 req/s, robots.txt respected, stops on 403/429."""
import sys, re, json, time, random, urllib.robotparser as rp
import requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA, "Accept": "text/html,application/xml,application/json"}
sm = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 20
base = re.match(r"https?://[^/]+", sm).group(0)
r = rp.RobotFileParser(); r.set_url(base + "/robots.txt")
try: r.read()
except Exception: pass
out = {"sitemap": sm, "pages": 0}
def get(u):
    from urllib.parse import urljoin
    for _ in range(5):
        time.sleep(1.0)
        try:
            x = requests.get(u, headers=H, timeout=30, allow_redirects=False)
        except Exception as e:
            class _R: status_code = 0; text = ""; ok = False
            print("ERR", u, type(e).__name__, str(e)[:120]); return _R()
        if x.status_code in (301, 302, 307, 308) and x.headers.get("Location"):
            u = urljoin(u, x.headers["Location"]); continue
        return x
    return x
x = get(sm); out["sitemap_http"] = x.status_code
urls = re.findall(r"<loc>([^<]+)</loc>", x.text) if x.ok else []
subs = [u for u in urls if u.endswith(".xml")]
if subs and not [u for u in urls if "/producto" in u or "/p/" in u]:
    out["sub_sitemaps"] = len(subs)
    x = get(subs[0]); out["sub_http"] = x.status_code
    urls = re.findall(r"<loc>([^<]+)</loc>", x.text) if x.ok else []
prod = [u for u in urls if not u.endswith(".xml")]
out["urls_in_first"] = len(prod)
random.seed(1); random.shuffle(prod)
res = []
for u in prod[:N]:
    if not r.can_fetch(UA, u): res.append({"robots": "disallow"}); continue
    p = get(u)
    d = {"http": p.status_code}
    if p.status_code in (403, 429): res.append(d); out["stopped"] = p.status_code; break
    t = p.text
    d["len"] = len(t); d["jsonld"] = "application/ld+json" in t
    d["gtin"] = bool(re.search(r'"gtin\d*"\s*:\s*"?\d{8,14}', t))
    d["ingred"] = bool(re.search(r"ingredientes", t, re.I))
    d["nutri"] = bool(re.search(r"informaci[oó]n nutricional|calor[ií]as", t, re.I))
    res.append(d)
out["pages"] = len(res)
for k in ("jsonld", "gtin", "ingred", "nutri"):
    out[k] = sum(1 for d in res if d.get(k))
out["http_codes"] = sorted({d.get("http", 0) for d in res})
print(json.dumps(out))
