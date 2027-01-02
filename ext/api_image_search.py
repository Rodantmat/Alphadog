"""Image search through the owner's API keys (Serper = Google Images, SerpApi = Google Images, Brave Images), used
sparingly: ONE query per product, ONE provider per product, never a product already searched by any provider or by
the Gemini finder, never a product that already has ingredients AND nutrition. Hard caps keep every provider inside
its free amount. Matching images (strict: URL holds the EAN, or title shares the product words AND the same size)
become listing images (source img_api) for our own OCR; their sites are fed to cpdb.found_domains so the discovery
loop crawls them whole.

Usage: python api_image_search.py <out.jsonl.gz> [max_products=500]"""
import os, re, sys, json, gzip, time, datetime, unicodedata
from urllib.parse import urlparse
import requests, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from found_pages import enrich  # noqa: E402

OUT = sys.argv[1]
MAXP = int(sys.argv[2]) if len(sys.argv) > 2 else 500
# provider -> (env key, cap per run, cap per period, period: 'month' | 'lifetime', seconds between calls)
PROV = {
    "serper":  ("SERPER_API_KEY", 400, 2300, "lifetime", 0.3),   # 2,500 free credits once
    "brave":   ("BRAVE_API_KEY", 150, 900, "month", 1.1),         # ~$5 free credit a month (~1,000)
    "serpapi": ("SERPAPI_KEY", 50, 240, "month", 1.0),            # 250 free a month
}
BLOCK = re.compile(r"instagram|facebook|mlstatic|mercadolibre|amazon|rappi|tiktok|pinterest|uber\.com|walmartimages|"
                   r"farmatodo|drogueriasanjorge|fitia|lookaside", re.I)
STOP = set("de con sin para por x und unidades gr g ml kg l lt la el los las y en a sabor un una".split())
FOODISH = re.compile(r"aliment|bebida|lacte|despensa|snack|galleta|dulce|cereal|congelad|panader|carne|fruver|bebe|"
                     r"pasabocas|enlatad|granos|aceite|cafe|chocolate|suplement|vitamin", re.I)


def norm(s): return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
def words(s): return {w for w in re.findall(r"[a-z]{3,}", norm(s)) if w not in STOP}
def sizes(s): return set(re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:g|gr|grs|ml|kg|l|lt|oz)\b", norm(s)))


def keep(ean, name, title, img, page, w, h):
    if not img or BLOCK.search(img) or BLOCK.search(page or ""):
        return False
    if w and h and min(w, h) < 300:
        return False
    if ean in img or ean in (page or ""):
        return True
    if re.search(r"(?<!\d)(?:7\d{12}|0\d{11,12})(?!\d)", img):   # image named after ANOTHER barcode -> other product
        return False
    W, S, tw = words(name), sizes(name), words(title)
    return bool(W) and len(W & tw) >= max(2, int(0.6 * len(W))) and (not S or bool(S & sizes(title)))


def call(prov, key, q):
    if prov == "serper":
        r = requests.post("https://google.serper.dev/images", headers={"X-API-KEY": key, "Content-Type": "application/json"},
                          json={"q": q, "gl": "co", "hl": "es", "num": 20}, timeout=30)
        if r.status_code != 200:
            print("serper answered", r.status_code, r.text[:200], flush=True)
            return None, r.status_code
        return [(x.get("title"), x.get("imageUrl"), x.get("link"), x.get("imageWidth"), x.get("imageHeight"))
                for x in r.json().get("images", [])], 200
    if prov == "serpapi":
        r = requests.get("https://serpapi.com/search.json", params={"engine": "google_images", "q": q, "gl": "co", "hl": "es",
                         "api_key": key}, timeout=60)
        if r.status_code != 200: return None, r.status_code
        return [(x.get("title"), x.get("original"), x.get("link"), x.get("original_width"), x.get("original_height"))
                for x in r.json().get("images_results", [])[:30]], 200
    if prov == "brave":
        r = requests.get("https://api.search.brave.com/res/v1/images/search", headers={"X-Subscription-Token": key, "Accept": "application/json"},
                         params={"q": q + " colombia", "search_lang": "es", "count": 50, "safesearch": "strict"}, timeout=30)
        if r.status_code != 200: return None, r.status_code
        out = []
        for x in r.json().get("results", []):
            p = x.get("properties") or {}
            out.append((x.get("title"), p.get("url"), x.get("url"), p.get("width"), p.get("height")))
        return out, 200


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); q = con.execute
    q("""CREATE TABLE IF NOT EXISTS cpdb.img_search_log (ean text, provider text, searched_at timestamptz DEFAULT now(),
         n_results int, n_kept int, status int, PRIMARY KEY (ean, provider))""")
    budget = {}
    for p, (env, per_run, cap, period, _) in PROV.items():
        if not os.environ.get(env):
            print("no key", p, flush=True); continue
        since = "date_trunc('month', now())" if period == "month" else "'2000-01-01'"
        used = q(f"select count(*) from cpdb.img_search_log where provider like %s and searched_at >= {since}", (p + '%',)).fetchone()[0]
        budget[p] = max(0, min(per_run, cap - used))
        print(p, "used", used, "this run", budget[p], flush=True)
    if os.environ.get("ONLY"):
        budget = {k: v for k, v in budget.items() if k == os.environ["ONLY"]}
    total = min(MAXP, sum(budget.values()))
    if not total:
        print("nothing to do"); return
    rows = q("""select ean, name, coalesce(category,''), ingredients is null from cpdb.products p left join cpdb.price_summary ps using (ean)
        where ean ~ '^\\d{8,14}$' and length(coalesce(name,'')) >= 6
          and (ingredients is null or cpdb.nut_missing(nutrition))
          and not exists (select 1 from cpdb.img_search_log s where s.ean = p.ean)
          and not exists (select 1 from cpdb.source_finder f where f.ean = p.ean)
          and not exists (select 1 from cpdb.listings l where l.ean = p.ean and l.source in ('img_search','img_api','web_found'))
        -- 2026-12-31: 3,100 best-selling foods without an ingredient list had never been searched: they go first
        order by (coalesce(ps.n_stores,0) >= 3 and ingredients is null and name !~* '\\m(huevos?|escritorio|silla|bolsa protex)\\M' and exists (select 1 from cpdb.product_flags g where g.ean = p.ean and g.domain = 'food')) desc,
                 (category ~* 'aliment|bebida|lacteo|despensa|snack|galleta|dulce|cereal|congelad|panader|carnes|bebe|despensa|pasabocas'
                  or name ~* 'leche|yogur|queso|galleta|cereal|jugo|salsa|arroz|pasta|chocolat|cafe|atun|avena|harina|bebida|gaseosa|snack|papas|mani|arequipe|mermelada|aceite|frijol|lenteja|salchich|jamon|mantequilla|helado|te |agua|cerveza|suero|vitamina|proteina|compota|formula') desc,
                 coalesce(ps.n_stores, 0) desc, n_sources desc, ean limit %s""", (total,)).fetchall()
    order = [p for p in ("serper", "brave", "serpapi") if budget.get(p)]
    last = {p: 0.0 for p in order}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    stats = {p: [0, 0] for p in order}
    errs, got = {}, {}
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for ean, name, cat, no_ing in rows:
            order = [p for p in order if budget[p] > 0]
            if not order:
                break
            p = max(order, key=lambda x: budget[x] / PROV[x][1])   # spread over providers by share of their per-run budget
            name_c = re.sub(r"\s+", " ", re.sub(r"[|—–]+.*$", "", name)).strip()
            qtext = f"{name_c} {'ingredientes' if no_ing or not FOODISH.search(cat + ' ' + name) else 'tabla nutricional'}"
            gap = PROV[p][4] - (time.time() - last[p])
            if gap > 0: time.sleep(gap)
            last[p] = time.time()
            try:
                res, st = call(p, os.environ[PROV[p][0]], qtext)
            except requests.RequestException:
                res, st = None, -1
            budget[p] -= 1; stats[p][0] += 1
            if st != 200:                                      # failed call: product is NOT marked searched
                errs[p] = errs.get(p, 0) + 1
                if st in (401, 402, 403, 422, 429) or errs[p] >= 3:   # out of credit / not allowed / broken: stop now
                    print("stop", p, st, flush=True); budget[p] = 0
                continue
            errs[p] = 0
            imgs, hosts, pgs = [], set(), []
            for title, img, page, w, h in res or []:
                if keep(ean, name, title or "", img or "", page or "", w, h):
                    imgs.append(img); hosts.add(urlparse(page or img).netloc.lower()); pgs.append(page or "")
            imgs = list(dict.fromkeys(imgs))[:8]
            q("""insert into cpdb.img_search_log (ean, provider, n_results, n_kept, status) values (%s,%s,%s,%s,%s)
                 on conflict do nothing""", (ean, p, len(res or []), len(imgs), st))
            for hst in hosts:
                if hst:
                    q("""insert into cpdb.found_domains (domain, hits) values (%s, 1)
                         on conflict (domain) do update set hits = cpdb.found_domains.hits + 1""", (hst,))
            if imgs:
                stats[p][1] += 1
                got[ean] = {"name": name, "images": imgs, "pages": [u for u in dict.fromkeys(pgs) if u.startswith("http")][:8], "by": p}
        try:                                                    # the pages behind the pictures: their galleries hold the back of the pack
            print("pages", enrich(con, got, lambda e, n, t: keep(e, n, t, "x", "", 999, 999)), flush=True)
        except Exception as e:                                  # the pictures are kept whatever happens to the pages
            print("pages failed", type(e).__name__, str(e)[:150], flush=True)
        for ean, g in got.items():
            f.write(json.dumps({"source": "img_api", "source_sku_id": ean, "source_product_id": ean, "ean": ean, "name": g["name"],
                "brand": None, "categories": [], "link": None, "images": g["images"], "description": None,
                "specs": {"found_by": f"image_search:{g['by']}"}, "measurement_unit": None, "unit_multiplier": None,
                "price_cop": None, "seller": None, "crawled_at": now}, ensure_ascii=False) + "\n")
    print(json.dumps({"searched_and_matched": stats}), flush=True)


if __name__ == "__main__":
    main()
