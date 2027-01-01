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
KEY = os.environ.get("GEMINI_API_KEY") or ""
if not KEY:
    sys.exit("No free Gemini key (secret GEMINI_FREE_KEY): the finder is off, nothing spent")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers.update({"User-Agent": UA})
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
BLOCK = re.compile(r"rappi|mercadolibre|amazon\.|facebook|instagram|tiktok|youtube|pinterest|twitter|(?:^|[/.])x\.com(?![.\w])|fitia|farmatodo|drogueriasanjorge|openfoodfacts|incibeauty|vtexassets|vteximg", re.I)
robots = {}


REFUSED = set()   # sites that refused or blocked us: never asked (ext/refused_hosts.txt, cpdb.refused_hosts, registry)


def site(h):
    return (h or "").lower().split("@")[-1].split(":")[0].rstrip(".").removeprefix("www.")


def refused(u):
    h = site(urlparse(u).netloc)
    return any(h == b or h.endswith("." + b) for b in REFUSED)


def load_refused(cur):
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt")) as f:
            REFUSED.update(site(x.strip()) for x in f if x.strip() and not x.startswith("#"))
    except OSError:
        pass
    for sql in ("SELECT host FROM cpdb.refused_hosts", "SELECT domain FROM cpdb.domain_registry WHERE status='blocked'"):
        cur.execute(sql)   # fails loudly: better no run than asking a site that said no
        REFUSED.update(site(r[0]) for r in cur.fetchall() if r[0])


def note_refusal(u, status):
    if status in (401, 403, 429):
        REFUSED.add(site(urlparse(u).netloc))   # stop asking this site for the rest of the run


def allowed(u):
    if refused(u):
        return False
    host = urlparse(u).scheme + "://" + urlparse(u).netloc
    if host not in robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = S.get(host + "/robots.txt", timeout=15)
            txt = r.text if r.status_code == 200 else ""
            note_refusal(u, r.status_code)
            if r.status_code in (401, 403, 429):
                robots[host] = None
                return False
        except requests.RequestException:
            txt = ""
        if re.search(r"user-agent:\s*(claudebot|anthropic-ai|ccbot|gptbot)\s*\n\s*disallow:\s*/\s*$", txt, re.I | re.M):
            robots[host] = None
        else:
            rp.parse(txt.splitlines()); robots[host] = rp
    rp = robots[host]
    return rp is not None and rp.can_fetch(UA, u)


LIMIT = [0]


def ask(name, brand, ean):
    prompt = (f"Find web pages that show the ingredient list and/or the nutrition facts table (información nutricional) "
              f"for this exact Colombian product: '{name}' brand '{brand}', barcode {ean}. Prefer the brand's own product page, "
              f"Colombian retailer product pages, and technical sheets (ficha técnica PDF). "
              f"Also find direct image URLs (jpg/png/webp) of the BACK of the package showing the ingredients or the nutrition table. "
              f"Reply ONLY with JSON: {{\"urls\": [\"...\"], \"images\": [\"...\"]}} with up to 5 page URLs and up to 5 image URLs. If none, empty lists.")
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0}}
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}", json=body, timeout=120)
    except requests.RequestException as e:
        print("gemini error", str(e)[:120], flush=True); return None, 0
    if r.status_code != 200:
        m = re.search(r'"message":\s*"([^"]+)', r.text)
        print("gemini", r.status_code, (m.group(1) if m else r.text)[:700].replace(KEY, "***"), flush=True)
        LIMIT[0] = LIMIT[0] + 1 if r.status_code == 429 else 0
        if LIMIT[0] >= 3:
            sys.exit("Gemini quota used up: stop (nothing is marked as asked)")
        return None, 0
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


VTEX_SEEN = {}


def vtex_lookup(u, ean):
    """Found URL is a VTEX product page (/p): ask that store's public catalog API for the barcode instead of
    parsing the client-rendered page. Returns (ingredients, nutrition_text, images, name) or None."""
    host = urlparse(u).scheme + "://" + urlparse(u).netloc
    api = f"{host}/api/catalog_system/pub/products/search"
    if not allowed(api + "?fq=alternateIds_Ean:" + ean):
        return None
    for v in dict.fromkeys([ean, ean.lstrip("0")]):
        try:
            r = S.get(api, params={"fq": f"alternateIds_Ean:{v}"}, timeout=25); time.sleep(1)
            note_refusal(api, r.status_code)
            if refused(api):
                return None
            js = r.json() if r.status_code in (200, 206) else []
        except (requests.RequestException, ValueError):
            js = []
        if js:
            break
    if not js:
        return None
    p = js[0]; ing = nut = None
    for g in p.get("allSpecifications") or []:
        val = p.get(g); txt = " ".join(val) if isinstance(val, list) else str(val or "")
        if not ing and re.search(r"ingredient|composi|inci|componentes|f[oó]rmula", g, re.I) and len(txt) > 15:
            ing = txt
        if not nut and re.search(r"nutri|tabla|tabela", g, re.I) and len(txt) > 15:
            nut = txt
    desc = re.sub(r"<[^>]+>", " ", p.get("description") or "")
    if not ing:
        m = re.search(r"(?:ingredientes|ingredients|composici[oó]n)\s*:?\s*(.{15,1500})", desc, re.I | re.S)
        ing = m.group(1).strip() if m else None
    imgs = [im.get("imageUrl") for it in p.get("items") or [] for im in it.get("images") or [] if im.get("imageUrl")]
    return ing, nut, [x for x in dict.fromkeys(imgs) if not refused(x)][:10], p.get("productName")


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.source_finder (ean text PRIMARY KEY, asked_at timestamptz, urls text[], used text[], queries int)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.found_domains (domain text PRIMARY KEY, hits int DEFAULT 0, first_seen timestamptz DEFAULT now())""")
    load_refused(cur)
    cur.execute("""SELECT p.ean, p.name, p.brand FROM cpdb.products p LEFT JOIN cpdb.price_summary ps ON ps.ean = p.ean
                   WHERE (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition)) AND NOT (left(p.ean,1)='2' AND length(p.ean)=13)
                     AND NOT EXISTS (SELECT 1 FROM cpdb.source_finder s WHERE s.ean=p.ean)
                   ORDER BY CASE WHEN coalesce(p.category,'') ~* 'aliment|bebida|lacteo|despensa|snack|galleta|dulce|cereal|carne|embutido|enlatado|salsa|condimento|cafe|arroz|pasta|harina|leche|yogur|queso|jugo|gaseosa|chocolate|helado|congelado|suplement|vitamin|formula infantil|compota|mascota'
                                 OR coalesce(p.name,'') ~* 'leche|yogur|queso|galleta|cereal|jugo|salsa|arroz|pasta|chocolate|cafe|atun|avena|harina|bebida|gaseosa|snack|arequipe|mermelada|vitamina|proteina'
                            THEN 0 ELSE 1 END, coalesce(ps.n_stores, 0) DESC, p.n_sources DESC, p.ean LIMIT %s""", (MAXP,))
    todo = cur.fetchall()
    print(f"{len(todo)} products to ask", flush=True)
    stats = {"asked": 0, "urls": 0, "pages": 0, "ing": 0, "nut_text": 0, "label_imgs": 0, "queries": 0}
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for ean, name, brand in todo:
            try:
                urls, q = ask(name, brand, ean)
                if urls is None:
                    continue   # transient error: not recorded, asked again next run
                stats["asked"] += 1; stats["queries"] += q
                img_urls = [x for x in urls if re.search(r"\.(jpe?g|png|webp)(\?|$)", x, re.I) and not BLOCK.search(x)]
                urls = [x for x in urls if x not in img_urls]
                ok_imgs = [x for x in img_urls if allowed(x)][:5]
                if ok_imgs:
                    stats["label_imgs"] += 1
                    f.write(json.dumps({"source": "web_found", "source_sku_id": f"{ean}|images", "source_product_id": ean, "ean": ean,
                                        "name": name, "brand": brand, "categories": [], "link": None, "images": ok_imgs, "description": None,
                                        "specs": {"found_by": "gemini_grounded_search_images"}, "measurement_unit": None, "unit_multiplier": None,
                                        "price_cop": None, "seller": "web", "crawled_at": now}, ensure_ascii=False) + "\n")
                time.sleep(4)   # stay well under free-tier rate limits
                used = []
                for u in urls[:6]:
                    u = resolve(u)
                    if not u or BLOCK.search(u) or not allowed(u):
                        continue
                    stats["urls"] += 1
                    cur.execute("INSERT INTO cpdb.found_domains (domain, hits) VALUES (%s, 1) ON CONFLICT (domain) DO UPDATE SET hits = cpdb.found_domains.hits + 1",
                                (urlparse(u).netloc.lower().removeprefix("www."),))
                    if re.search(r"/p(?:$|[?#])", u):
                        vt = vtex_lookup(u, ean)
                        if vt and (vt[0] or vt[1] or vt[2]):
                            ing, nut, imgs, pname = vt
                            stats["pages"] += 1; stats["ing"] += bool(ing); stats["nut_text"] += bool(nut); stats["label_imgs"] += bool(imgs)
                            used.append(u)
                            f.write(json.dumps({"source": "web_found", "source_sku_id": f"{ean}|{u[:200]}", "source_product_id": ean, "ean": ean,
                                                "name": pname or name, "brand": brand, "categories": [], "link": u, "images": imgs,
                                                "description": None, "specs": {"ingredients_text": ing, "nutrition_text": nut, "found_by": "gemini_grounded_search+vtex_api"},
                                                "measurement_unit": None, "unit_multiplier": None, "price_cop": None,
                                                "seller": urlparse(u).netloc, "crawled_at": now}, ensure_ascii=False) + "\n")
                        continue
                    try:
                        r = S.get(u, timeout=30); time.sleep(1)
                    except requests.RequestException:
                        continue
                    note_refusal(u, r.status_code); note_refusal(r.url, r.status_code)
                    if refused(r.url) or r.status_code != 200:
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
                        allimg = [urljoin(u, x) for x in re.findall(r'(?:src|href|data-src|content)="([^"]+?\.(?:jpe?g|png|webp))(?:\?[^"]*)?"', r.text, re.I)
                                  if not re.search(r"logo|icon|sprite|banner|favicon|avatar|payment|flag", x, re.I)]
                        imgs = sorted(dict.fromkeys(allimg), key=lambda x: 0 if re.search(r"nutri|tabla|label|etiqueta|ingred|reverso|back|trasera|posterior", x, re.I) else 1)[:10]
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
                           "name": name, "brand": brand, "categories": [], "link": u, "images": [x for x in dict.fromkeys(imgs) if not refused(x)][:6],
                           "description": None, "specs": {"ingredients_text": ing, "nutrition_text": nut, "found_by": "gemini_grounded_search"},
                           "measurement_unit": None, "unit_multiplier": None, "price_cop": None, "seller": urlparse(u).netloc, "crawled_at": now}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                cur.execute("INSERT INTO cpdb.source_finder VALUES (%s, now(), %s, %s, %s) ON CONFLICT (ean) DO UPDATE SET asked_at=now(), urls=EXCLUDED.urls, used=EXCLUDED.used",
                            (ean, urls[:10], used, q))
                f.flush()
                if stats["asked"] % 25 == 0:
                    print(stats, flush=True)
            except Exception as e:  # never lose the batch
                print('product error', ean, str(e)[:150], flush=True)
    print("DONE", json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
