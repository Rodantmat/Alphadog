"""Probe brand/store sites for a sitemap + schema.org Product route (the legal, polite alternative to blocked APIs).
For each domain: read robots.txt (respect Disallow for '*'), find sitemaps, sample up to 6 likely product URLs,
fetch them (1 req/s) and report whether pages carry JSON-LD Product data, a GTIN/EAN, nutrition or ingredients text.

Usage: python sitemap_probe.py domains.txt out.json
"""
import concurrent.futures as cf, gzip, json, os, re, sys, threading, time
import requests

import robots_rules

UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
AI_BLOCK = re.compile(r"user-agent:\s*(claudebot|anthropic-ai|ccbot|gptbot)\s*\n\s*disallow:\s*/\s*$", re.I | re.M)


LOCAL = threading.local()   # each site has its own thread (1 request a second to it) and at most 4 minutes


def get(u, t=25):
    if time.time() > getattr(LOCAL, "until", 9e18):
        return None
    try:
        r = S.get(u, timeout=t, allow_redirects=True)
        time.sleep(1.0)
        return r
    except requests.RequestException:
        return None


def locs(u, depth=0, cap=4000):
    r = get(u)
    if not r or r.status_code != 200:
        return []
    b = r.content
    if u.endswith(".gz"):
        try:
            b = gzip.decompress(b)
        except OSError:
            pass
    out = []
    for f in re.findall(rb"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]]+?)\s*(?:\]\]>)?\s*</loc>", b):
        f = f.decode("utf-8", "ignore")
        if depth < 2 and (f.split("?")[0].endswith((".xml", ".xml.gz")) or "sitemap" in f.lower()):
            if any(k in f.lower() for k in ("product", "produc", "sitemap_index", "sitemap-index", "sitemap.xml", "pages", "catalog")) or depth == 0:
                out += locs(f, depth + 1, cap)
        else:
            out.append(f)
        if len(out) >= cap:
            break
    return out


def jsonld_products(html):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            d = json.loads(m.group(1).strip())
        except ValueError:
            continue
        st = d if isinstance(d, list) else [d]
        while st:
            x = st.pop()
            if isinstance(x, dict):
                st += x.get("@graph", []) if isinstance(x.get("@graph"), list) else []
                t = x.get("@type")
                if t == "Product" or (isinstance(t, list) and "Product" in t):
                    yield x


def probe(dom):
    LOCAL.until = time.time() + 240
    base = dom if dom.startswith("http") else "https://" + dom
    rec = {"domain": dom}
    rb = get(base.rstrip("/") + "/robots.txt")
    txt = rb.text if rb is not None and rb.status_code == 200 else ""
    rec["ai_block"] = bool(AI_BLOCK.search(txt)) or not robots_rules.allowed(robots_rules.parse(txt), base + "/", UA)
    rp = robots_rules.parse(txt)
    smaps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", txt) or [base.rstrip("/") + "/sitemap.xml", base.rstrip("/") + "/sitemap_index.xml"]
    urls = []
    for sm in smaps[:6]:
        urls += locs(sm)
        if len(urls) > 3000:
            break
    rec["sitemap_urls"] = len(urls)
    cand = [u for u in urls if robots_rules.allowed(rp, u, UA) and re.search(r"/p$|/p/|product|producto|/tienda/|/shop/|\d{6,}|-\d+-?(g|gr|ml|kg|l)\b|/[a-z0-9-]{12,}$", u, re.I)]
    rec["candidates"] = len(cand)
    step = max(1, len(cand) // 6)
    sample = cand[::step][:6]
    hits = []
    for u in sample:
        r = get(u)
        if not r or r.status_code != 200:
            hits.append({"url": u, "status": getattr(r, "status_code", None)}); continue
        h = r.text
        ps = list(jsonld_products(h))
        plain = re.sub(r"<[^>]+>", " ", h)
        gt = None
        for p in ps:
            gt = p.get("gtin13") or p.get("gtin") or p.get("gtin12") or p.get("gtin8") or gt
        if not gt:
            m = re.search(r"(?:EAN|GTIN|UPC|C[oó]digo de barras)\W{0,20}(\d{8,14})\b", plain, re.I)
            gt = m.group(1) if m else None
        hits.append({"url": u, "jsonld": bool(ps), "gtin": gt,
                     "nutri": bool(re.search(r"informaci[oó]n nutricional|tabla nutricional|calor[ií]as|nutrition facts|supplement facts", plain, re.I)),
                     "ingr": bool(re.search(r"ingredientes?\s*:", plain, re.I)),
                     "imgs": len(set(re.findall(r'https?://[^"\'\s]+?\.(?:jpe?g|png|webp)', h)))})
    rec["sample"] = hits
    rec["score"] = sum(bool(x.get("gtin")) * 2 + bool(x.get("jsonld")) + bool(x.get("nutri")) + bool(x.get("ingr")) for x in hits)
    return rec


# 2026-12-28: one site at a time took hours and a time-out lost the whole list; now 16 sites side by side, saved as they finish
doms = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]
res = []
with cf.ThreadPoolExecutor(16) as ex:
    fut = {ex.submit(probe, d): d for d in doms}
    for f in cf.as_completed(fut):
        try:
            rec = f.result()
        except Exception as e:  # noqa: BLE001  one odd site never stops the list
            rec = {"domain": fut[f], "sample": [], "sitemap_urls": 0, "score": 0, "error": str(e)[:120]}
        print("PROBE", json.dumps(rec, ensure_ascii=False), flush=True)
        res.append(rec)
        json.dump(res, open(sys.argv[2] + ".tmp", "w"), ensure_ascii=False); os.replace(sys.argv[2] + ".tmp", sys.argv[2])
