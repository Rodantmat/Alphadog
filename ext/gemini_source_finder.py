"""Gemini (Google Search grounding) as a SOURCE FINDER - not a data source.
For products still missing ingredients/nutrition, ask Gemini to find web pages (brand site, retailer page,
technical sheet PDF) that show this exact product's label data. We then fetch those pages ourselves
(robots.txt respected) and extract the text/images with our own parsers; Gemini's own words are never stored.

Budget: Gemini 3 grounding free tier is 5,000 search requests/month (shared) -> default 150/day.
Usage: python gemini_source_finder.py <max_products> <out.jsonl.gz>    Env: DATABASE_URL, GEMINI_API_KEY
"""
import gzip, json, os, re, sys, time, urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urlparse, urljoin
import psycopg, requests

MAXP, OUT = int(sys.argv[1]), sys.argv[2]
KEY = os.environ["GEMINI_API_KEY"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
BLOCK = re.compile(r"rappi|mercadolibre|amazon\.|facebook|instagram|tiktok|youtube|pinterest|twitter|x\.com|fitia|farmatodo|drogueriasanjorge|openfoodfacts", re.I)
robots = {}


def allowed(u):
    host = urlparse(u).scheme + "://" + urlparse(u).netloc
    if host not in robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = S.get(host + "/robots.txt", timeout=15)
            txt = r.text if r.status_code == 200 else ""
        except requests.RequestException:
            txt = ""
        if re.search(r"user-agent:\s*(claudebot|anthropic-ai|ccbot|gptbot)\s*\n\s*disallow:\s*/\s*$", txt, re.I | re.M):
            robots[host] = None
        else:
            rp.parse(txt.splitlines()); robots[host] = rp
    rp = robots[host]
    return rp is not None and rp.can_fetch(UA, u)


def ask(name, brand, ean):
    prompt = (f"Find web pages that show the ingredient list and/or the nutrition facts table (información nutricional) "
              f"for this exact Colombian product: '{name}' brand '{brand}', barcode {ean}. Prefer the brand's own product page, "
              f"Colombian retailer product pages, and technical sheets (ficha técnica PDF). "
              f"Reply ONLY with JSON: {{\"urls\": [\"...\"]}} with up to 5 direct URLs. If none, {{\"urls\": []}}.")
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0}}
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}", json=body, timeout=90)
    if r.status_code != 200:
        print("gemini", r.status_code, r.text[:200], flush=True); return [], 0
    j = r.json(); c = (j.get("candidates") or [{}])[0]
    txt = "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
    urls = re.findall(r"https?://[^\s\"'\]\)<>]+", txt)
    gm = c.get("groundingMetadata") or {}
    urls += [g.get("web", {}).get("uri") for g in gm.get("groundingChunks", []) if g.get("web")]
    return [u for u in dict.fromkeys(urls) if u], len(gm.get("webSearchQueries") or [])


def resolve(u):
    if "vertexaisearch" not in u and "grounding-api-redirect" not in u:
        return u
    try:
        r = S.head(u, allow_redirects=False, timeout=20)
        return r.headers.get("location") or u
    except requests.RequestException:
        return None


def plain(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</td>|</div>", "\n", h)
    return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", h)).replace("&nbsp;", " ")


def section(t, rx, n=1500):
    m = re.search(rx, t, re.I)
    if not m:
        return None
    s = t[m.end():m.end() + n]
    s = re.split(r"\n\s*\n\s*\n|modo de (uso|empleo)|instrucciones|advertencias?:|precauci[oó]n|productos relacionados", s, flags=re.I)[0]
    s = " ".join(s.split())
    return s if len(s) >= 10 else None


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.source_finder (ean text PRIMARY KEY, asked_at timestamptz, urls text[], used text[], queries int)""")
    cur.execute("""SELECT p.ean, p.name, p.brand FROM cpdb.products p
                   WHERE (p.ingredients IS NULL OR p.nutrition IS NULL) AND NOT (left(p.ean,1)='2' AND length(p.ean)=13)
                     AND NOT EXISTS (SELECT 1 FROM cpdb.source_finder s WHERE s.ean=p.ean)
                   ORDER BY p.n_sources DESC, p.ean LIMIT %s""", (MAXP,))
    todo = cur.fetchall()
    print(f"{len(todo)} products to ask", flush=True)
    stats = {"asked": 0, "urls": 0, "pages": 0, "ing": 0, "nut_text": 0, "label_imgs": 0, "queries": 0}
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for ean, name, brand in todo:
            urls, q = ask(name, brand, ean); stats["asked"] += 1; stats["queries"] += q
            time.sleep(4)   # stay well under free-tier rate limits
            used = []
            for u in urls[:6]:
                u = resolve(u)
                if not u or BLOCK.search(u) or not allowed(u):
                    continue
                stats["urls"] += 1
                try:
                    r = S.get(u, timeout=30); time.sleep(1)
                except requests.RequestException:
                    continue
                if r.status_code != 200:
                    continue
                ctype = r.headers.get("content-type", "")
                if "pdf" in ctype:
                    rec_text, imgs = None, []
                    try:
                        import io, pypdf
                        rec_text = "\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(io.BytesIO(r.content)).pages[:6])
                    except Exception:
                        rec_text = None
                    t = rec_text or ""
                else:
                    t = plain(r.text)
                    imgs = [urljoin(u, x) for x in re.findall(r'(?:src|href|data-src)="([^"]+\.(?:jpe?g|png|webp))', r.text, re.I)
                            if re.search(r"nutri|tabla|label|etiqueta|ingred|reverso|back|trasera", x, re.I)]
                # the page must be about this product: barcode, or most name words present
                words = [w for w in re.findall(r"[a-záéíóúñ]{4,}", (name or "").lower())][:6]
                if ean.lstrip("0") not in t and sum(w in t.lower() for w in words) < max(2, len(words) // 2 + 1):
                    continue
                ing = section(t, r"ingredientes\s*:|ingredients\s*:|composici[oó]n\s*:")
                nut = section(t, r"informaci[oó]n nutricional|tabla nutricional|nutrition facts|supplement facts", 1200)
                if not (ing or nut or imgs):
                    continue
                stats["pages"] += 1; stats["ing"] += bool(ing); stats["nut_text"] += bool(nut); stats["label_imgs"] += bool(imgs)
                used.append(u)
                rec = {"source": "web_found", "source_sku_id": f"{ean}|{u[:200]}", "source_product_id": ean, "ean": ean,
                       "name": name, "brand": brand, "categories": [], "link": u, "images": [x for x in dict.fromkeys(imgs)][:6],
                       "description": None, "specs": {"ingredients_text": ing, "nutrition_text": nut, "found_by": "gemini_grounded_search"},
                       "measurement_unit": None, "unit_multiplier": None, "price_cop": None, "seller": urlparse(u).netloc, "crawled_at": now}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            cur.execute("INSERT INTO cpdb.source_finder VALUES (%s, now(), %s, %s, %s) ON CONFLICT (ean) DO UPDATE SET asked_at=now(), urls=EXCLUDED.urls, used=EXCLUDED.used",
                        (ean, urls[:10], used, q))
            if stats["asked"] % 25 == 0:
                print(stats, flush=True)
    print("DONE", json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
