"""Own-OCR batch: read back/label photos of products that still lack ingredients or nutrition, store every read in
cpdb.label_reads (model 'ocr-v1', so no image is read twice) and fill cpdb.products only with plausible results.
No paid AI: Tesseract + RapidOCR via cpdb/labels/ocr_reader.py.

Usage: python ocr_batch.py <shard> <nshards> <max_products>     Env: DATABASE_URL
"""
import json, os, re, sys, time, concurrent.futures as cf
os.environ.setdefault("OMP_THREAD_LIMIT", "1")   # one core per worker process
import requests, psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # ext/ocr_reader.py (improved copy)
import ocr_reader  # noqa: E402
from nutrition_sanity import sanitize_per100  # noqa: E402
from single_ingredient import single, named  # noqa: E402
from match_guards import barcode_mismatch, bad_images  # noqa: E402
from db_retry import Conn  # noqa: E402

SHARD, NSH, MAXP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
MODEL = "ocr-v1"
# stop taking work before the job's timeout-minutes (330) kills it: 15:16 UTC run of 2026-12-23 ended "cancelled" that way
DEADLINE = time.time() + 60 * float(os.environ.get("OCR_MINUTES", "285"))
S = requests.Session()
S.headers.update({"User-Agent": "colombia-product-db/1.0 (+https://github.com/Rodantmat/colombia-product-db)"})

PICK = """
WITH need AS (
  SELECT p.ean, p.n_sources,
         -- lane = equal-share queue bucket (2026-12-20): pc / clean / supp / food get equal turns, everything else 0.25
         CASE WHEN f.domain = 'personal_care' THEN 'pc'
              WHEN f.domain = 'cleaning'      THEN 'clean'
              WHEN f.domain = 'supplement'
                   OR coalesce(p.name,'') ~* '(vitamin|omega|col[aá]geno|collagen|magnesio|probi[oó]tic|multivit|softgel|gomitas|suplemento|biotina|melatonina|ashwagandha|c[uú]rcuma|spirulina|creatina|whey)' THEN 'supp'
              WHEN f.domain = 'food'          THEN 'food'
              ELSE 'rest' END lane,
         CASE WHEN coalesce(p.category,'') ~* 'aliment|bebida|lacteo|despensa|snack|galleta|dulce|confit|cereal|panader|carne|embutido|enlatado|salsa|condimento|cafe|arroz|pasta|harina|leche|yogur|queso|jugo|gaseosa|chocolate|helado|congelado|suplement|vitamin|formula infantil|compota|papilla|mascota'
              OR coalesce(p.name,'') ~* 'leche|yogur|queso|galleta|cereal|jugo|salsa|arroz|pasta|chocolate|cafe|atun|avena|harina|bebida|gaseosa|snack|papas|mani|arequipe|mermelada|vitamina|proteina'
              THEN 0 ELSE 1 END food_pri
  FROM cpdb.products p LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
  WHERE (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition))
    AND (hashtext(p.ean) & 2147483647) %% %s = %s
        AND coalesce(p.name,'') !~* '(cepillo|pa[nñ]alera|colch[oó]n|cojin|morral|juguete|tetero|biber[oó]n|chupo|mordedor|term[oó]metro|tensi[oó]metro|gluc[oó]metro|nebulizador|coche|cuna|silla|ba[nñ]era|bac[ií]n|extractor|plancha|secador|afeitadora|cuchilla|prestobarba|pa[nñ]al|tamp[oó]n|l[aá]mpara|lonchera|tapabocas|guantes|jeringa|aguja|gasa|curita|esparadrapo|venda|algod[oó]n|toallas? higi|protectores diarios|preservativ|condon)'
    AND coalesce(p.category,'') !~* '(RX MEDICAMENTOS|medicamentos formulados|dormitorio|juguete|accesorios|electro|hogar y|ferreter|tecnolog)'

), need2 AS (
  -- non-food products have no nutrition table: only read them while ingredients are missing
  SELECT * FROM need n WHERE n.food_pri = 0 OR EXISTS (SELECT 1 FROM cpdb.products q WHERE q.ean = n.ean AND q.ingredients IS NULL)
), badhost AS (
  -- photo hosts that almost never carry a readable label (>=1500 reads in 3 days, under 0.3 percent ingredient hits) go last
  SELECT split_part(split_part(image_url,'://',2),'/',1) host FROM cpdb.label_reads
  WHERE read_at > now() - interval '3 days' GROUP BY 1
  HAVING count(*) >= 1500 AND count(*) FILTER (WHERE coalesce(result->>'ingredients','') <> '') < 0.003 * count(*)
), goodhost AS (
  -- photo hosts whose pictures often give a usable ingredient list (>=10 percent of real reads, last 3 days) go first
  SELECT split_part(split_part(image_url,'://',2),'/',1) host FROM cpdb.label_reads
  WHERE read_at > now() - interval '3 days' AND coalesce(result->>'gate','') <> 'shared_image' GROUP BY 1
  HAVING count(*) >= 50 AND count(*) FILTER (WHERE coalesce(result->>'ingredients','') <> ''
         AND (result->>'ingredients_low_quality') IS DISTINCT FROM 'true'
         AND (result->>'barcode_mismatch') IS DISTINCT FROM 'true') >= 0.1 * count(*)
), imgs AS (
  SELECT l.ean, u.url, u.ord, l.source,
         CASE WHEN split_part(split_part(u.url,'://',2),'/',1) IN (SELECT host FROM goodhost) THEN 0 ELSE 1 END goodpri,
         CASE WHEN split_part(split_part(u.url,'://',2),'/',1) IN (SELECT host FROM badhost) THEN 1 ELSE 0 END hostpri,
         CASE WHEN u.url ~* '(nutrition|ingredients|nutri|tabla|label|etiqueta|reverso|back|posterior)' THEN 0 ELSE 1 END pri,
         CASE WHEN l.source IN ('img_search','img_api','ean_cdn','web_found') OR l.source LIKE 'dl\\_%%' THEN 0 ELSE 1 END srcpri
  FROM cpdb.listings l JOIN need2 n USING (ean), unnest(l.images) WITH ORDINALITY u(url, ord)
  WHERE u.url !~* '-\\d{2,3}x\\d{2,3}\\.(jpe?g|png|webp)'
    -- never logos, favicons, banners, menus, placeholders (they never carry a label)
    AND u.url !~* '(favicon|logo|banner|_menu|menu_|icon|placeholder|sin[-_]?imagen|no[-_]?image|loader|sprite)'
    AND (u.ord >= 2 OR l.source IN ('off','obf','opf','opff','dsld','web_found','img_search','img_api','ean_cdn') OR l.source LIKE 'dl\\_%%' OR l.source LIKE 'intl\\_%%' OR l.specs->>'matched_by' = 'brand_match'
         -- front pictures of these two stores carry an ingredient list about 3 percent of the time (11 of 371 read, 2026-12-27)
         OR u.url LIKE 'https://colsubsidio.vteximg.com.br/%%' OR u.url LIKE 'https://locatelcolombia.vteximg.com.br/%%')
), fresh AS (
  SELECT i.* FROM imgs i
  -- a failed download or reader error is not a read: tried again 2 days apart, 3 tries in all
  WHERE NOT EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean = i.ean AND r.image_url = i.url
                    AND NOT (r.result ? 'error' AND r.read_at < now() - interval '2 days' AND coalesce((r.result->>'tries')::int, 1) < 3))
), tried AS (
  -- products whose earlier photos showed no label text go to the back of the queue (front-of-pack only)
  SELECT r.ean, count(*) n_fail FROM cpdb.label_reads r JOIN need2 USING (ean)
  WHERE r.result->>'gate' = 'no_label_text' OR r.result ? 'error' GROUP BY r.ean
), ranked AS (
  SELECT DISTINCT ON (ean, url) ean, url, pri, srcpri, hostpri, goodpri, ord, source FROM fresh ORDER BY ean, url, srcpri, pri, ord
), lanes AS (
  SELECT r.ean, n.lane, min(r.goodpri) goodpri,
         (array_agg(r.url ORDER BY r.goodpri, r.hostpri, r.pri, r.srcpri, r.ord, r.source))[1:6] urls,
         row_number() OVER (PARTITION BY n.lane
             ORDER BY min(r.goodpri), min(r.hostpri), min(r.pri), (coalesce(t.n_fail, 0) >= 3), n.food_pri, min(r.srcpri),
                      coalesce(t.n_fail, 0), n.n_sources DESC, r.ean) rn
  FROM ranked r JOIN need2 n USING (ean) LEFT JOIN tried t USING (ean)
  GROUP BY r.ean, n.lane, n.food_pri, n.n_sources, t.n_fail
)
-- equal share: rank inside each lane, then interleave by rank / weight (a lane that runs dry spills over automatically)
SELECT ean, urls, lane FROM lanes
ORDER BY goodpri, rn / (CASE lane WHEN 'rest' THEN 0.25 ELSE 1.0 END),
         CASE lane WHEN 'pc' THEN 0 WHEN 'clean' THEN 1 WHEN 'supp' THEN 2 WHEN 'food' THEN 3 ELSE 4 END
LIMIT %s
"""


# 2026-12-23: food / pet / supplement products with a photo, no nutrition and no read at all. PICK never reached them: it
# only looks at listings.images (never products.img1-3) and drops a store listing's first picture, often the only one.
# They go first; back photos (img2/img3) are read before the front one.
NUTGAP = r"""
SELECT p.ean, array_remove(array_remove(ARRAY[p.img2, p.img3, p.img1], NULL), ''),
       CASE f.domain WHEN 'food' THEN 'food' WHEN 'supplement' THEN 'supp' ELSE 'rest' END
FROM cpdb.products p JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE f.domain IN ('food','pet','supplement') AND cpdb.nut_missing(p.nutrition) AND coalesce(p.img1,'') <> ''
  AND (hashtext(p.ean) & 2147483647) %% %s = %s
  AND NOT EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean = p.ean)
  AND coalesce(p.name,'') !~* '(cepillo|pa[nñ]alera|colch[oó]n|cojin|morral|juguete|tetero|biber[oó]n|chupo|mordedor|cuna|pa[nñ]al|l[aá]mpara|lonchera)'
ORDER BY (coalesce(p.img2,'') <> '' OR coalesce(p.img3,'') <> '') DESC, (f.domain = 'pet'), random()   -- random: overlapping batches rarely read the same product
LIMIT %s
"""


# 2026-12-23: label-photo links added by ext/label_images_job.py (exact barcode; nutrition / ingredients side of the pack).
# NUTGAP skips products that already have a read and PICK only looks at listings.images, so these have their own pick.
ADDED = r"""
SELECT p.ean, (array_agg(li.url ORDER BY (li.kind <> 'nutrition'), li.url))[1:6],
       CASE f.domain WHEN 'food' THEN 'food' WHEN 'supplement' THEN 'supp' ELSE 'rest' END
FROM cpdb.label_images li JOIN cpdb.products p ON p.ean = li.ean JOIN cpdb.product_flags f ON f.ean = li.ean
WHERE (cpdb.nut_missing(p.nutrition) OR p.ingredients IS NULL)
  AND (hashtext(p.ean) & 2147483647) %% %s = %s
  AND NOT EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean = li.ean AND r.image_url = li.url)
GROUP BY p.ean, f.domain
ORDER BY random()
LIMIT %s
"""


# 2026-12-29: 35,580 pictures of 14,422 foods without a table were never read: PICK drops the first picture of every store listing, and pictures
# on shops that refuse us were given up although we hold our own copy. mode "own": every picture of the product that has no good read yet.
PID = r"coalesce(substring({0} from '/arquivos/ids/(\d+)'), regexp_replace({0}, '^https?:|\?.*$', '', 'g'))"
OWN = r"""
WITH f AS (SELECT p.ean, p.img1, p.img2, p.img3, g.domain FROM cpdb.products p JOIN cpdb.product_flags g USING (ean)
   WHERE g.domain IN ('food','pet','supplement') AND cpdb.nut_missing(p.nutrition) AND (hashtext(p.ean) & 2147483647) %% %s = %s),
 i AS (SELECT ean, domain, u, ord FROM f, unnest(array[img1, img2, img3]) WITH ORDINALITY x(u, ord) WHERE coalesce(u, '') <> ''
   UNION ALL SELECT f.ean, f.domain, x.u, x.ord + 3 FROM f JOIN cpdb.listings l USING (ean), unnest(l.images) WITH ORDINALITY x(u, ord)
     WHERE x.u !~* '(favicon|logo|banner|_menu|menu_|icon|placeholder|sin[-_]?imagen|no[-_]?image|loader|sprite)'),
 k AS (SELECT ean, domain, """ + PID.format("u") + r""" k, (array_agg(u ORDER BY ord))[1] u, min(ord) ord FROM i GROUP BY 1, 2, 3),
 r AS (SELECT DISTINCT l.ean, """ + PID.format("l.image_url") + r""" k FROM cpdb.label_reads l JOIN f USING (ean)
   WHERE NOT (coalesce(l.result->>'error','') ~ '^(download|not enough)' AND coalesce((l.result->>'own_tries')::int, 0) < 1))
SELECT k.ean, (array_agg(k.u ORDER BY (k.ord = 1), k.ord))[1:8], CASE k.domain WHEN 'food' THEN 'food' WHEN 'supplement' THEN 'supp' ELSE 'rest' END
FROM k LEFT JOIN r USING (ean, k) WHERE r.k IS NULL
GROUP BY k.ean, k.domain ORDER BY md5(k.ean) LIMIT %s
"""


HOST_FAILS = {}   # per worker process: host -> consecutive download failures (dead/slow hosts must not stall a shard)


REFUSED = set()


def site(h):
    return (h or "").strip().lower().split("@")[-1].split(":")[0].rstrip(".").removeprefix("www.")


def load_refused(con=None):
    """Sites that refused or blocked us: ext/refused_hosts.txt plus, with a connection, the database lists."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt"), encoding="utf-8") as f:
        REFUSED.update(site(ln) for ln in f if ln.strip() and not ln.startswith("#"))
    if con is not None:
        for r in con.execute("SELECT host FROM cpdb.refused_hosts UNION SELECT domain FROM cpdb.domain_registry WHERE status='blocked'").fetchall():
            REFUSED.add(site(r[0]))
    REFUSED.discard("")


def is_refused(h):
    h = site(h)
    return any(h == b or h.endswith("." + b) for b in REFUSED)


FETCH_WHY = {}      # url -> why the last download failed (http status, refused, short, network)


def full_url(u):
    """The same picture at reading size. Shops link thumbnails (_75x75, -247x296, ids/123-64-64) or an unfilled template (_{width}x):
    2026-12-28: 13,623 template links never opened and 38,637 photos read at thumbnail size."""
    import re
    host_path, _, q = u.partition("?")
    if "/cdn/shop/" in host_path or "cdn.shopify.com" in host_path:
        size = r"_(?:\{(?:width|size)\}x?|%7B(?:width|size)%7Dx?|\d{1,4}x\d{0,4}|x\d{2,4}|pico|icon|thumb|small|compact|medium|large|grande|master)(?:_crop_\w+?)?(?:@\dx)?(?:\.progressive)?(?=\.\w{3,4}$)"
        path = re.sub(size, "", host_path, flags=re.I)
        path = re.sub(r"\.progressive(?=\.\w{3,4}$)", "", path)
        keep = [x for x in q.split("&") if x and not re.match(r"(?:width|height|crop)=", x)]
        return path + "?" + "&".join(keep + ["width=1600"])          # the shop's own resize parameter; never larger than the original
    if re.search(r"/arquivos/ids/\d+-", host_path):
        return re.sub(r"(/arquivos/ids/\d+)-(?:\d+|auto)-(?:\d+|auto)", r"\1", host_path) + (("?" + "&".join(x for x in q.split("&") if x.startswith("v="))) if "v=" in q else "")
    if "/wp-content/" in host_path:
        return re.sub(r"-\d{2,4}x\d{2,4}(?=\.\w{3,4}$)", "", host_path) + ("?" + q if q else "")
    return u


def fetch(url):
    """The picture at full size when the shop has it, else as linked."""
    big = full_url(url)
    b = _get(big)
    if b is None and big != url and "{" not in url and "%7B" not in url and FETCH_WHY.get(big) in ("404", "410", "400", "short"):
        b = _get(url)
        FETCH_WHY[url] = FETCH_WHY.get(url) or FETCH_WHY.get(big)
    elif b is None:
        FETCH_WHY[url] = FETCH_WHY.get(big)
    return b


APP = "https://alphadog-salud.rodolfoaamattos.workers.dev"


def own_copy(ean, url):
    """The copy of this picture in our own storage (saved when the shop still served it). Never contacts the shop."""
    import hashlib
    if not is_refused(url.split("/")[2] if "://" in url else ""):
        return None                       # our app would ask the shop for a picture it does not hold: only shops it never asks
    for i in range(3):
        try:
            r = S.get(f"{APP}/photo/{ean}/1", params={"v": hashlib.sha1(url.encode()).hexdigest()}, timeout=30)
        except requests.RequestException:
            return None
        if r.status_code == 429:          # our app's own limit per minute
            time.sleep(15); continue
        return r.content if r.status_code == 200 and len(r.content) > 1000 else None
    return None


def _get(url):
    host = url.split("/")[2] if "://" in url else ""
    FETCH_WHY.pop(url, None)
    if not REFUSED:
        load_refused()
    if is_refused(host):          # sites that refused us are never asked again
        FETCH_WHY[url] = "refused_host"; return None
    if HOST_FAILS.get(host, 0) >= 5:          # host gave 5 failures in a row: skip it for the rest of this batch
        FETCH_WHY[url] = "host_failing"; return None
    for i in range(2):
        try:
            r = S.get(url, timeout=15)
            if r.status_code == 200 and len(r.content) > 2000:
                HOST_FAILS[host] = 0
                return r.content
            FETCH_WHY[url] = "short" if r.status_code == 200 else str(r.status_code)
            if r.status_code in (403, 429):   # refused or told to slow down: leave this host alone for the rest of the batch
                HOST_FAILS[host] = 99
                return None
            if r.status_code in (400, 404, 410) or r.status_code == 200:
                return None
        except requests.RequestException as e:
            FETCH_WHY[url] = type(e).__name__
        time.sleep(2)
    HOST_FAILS[host] = HOST_FAILS.get(host, 0) + 1
    return None


VOCAB = set()
WORD = None


def build_vocab(cur):
    """Words seen in >=3 known-good ingredient lists (store text, OFF, USDA, DSLD) - an OCR ingredient list is kept
    only if most of its words are real ingredient words, so garbled OCR never reaches products."""
    import re, unicodedata
    global WORD
    WORD = re.compile(r"[a-z]{3,}")
    cur.execute("""SELECT w FROM (SELECT DISTINCT p.ean, w FROM cpdb.products p,
                   regexp_split_to_table(lower(cpdb.unaccent_safe(p.ingredients)), '[^a-z]+') w
                   WHERE p.ingredients IS NOT NULL AND length(w) >= 3
                     AND NOT EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean=p.ean AND r.model='ocr-v1')) x
                   GROUP BY w HAVING count(*) >= 3""")
    VOCAB.update(r[0] for r in cur.fetchall())
    print("ingredient vocabulary:", len(VOCAB), flush=True)


def init_worker(vocab, refused):
    """Runs in every worker process. Python 3.14 starts workers WITHOUT copying the parent's globals: until 2026-12-28 the
    second reader's workers had an empty word list and rejected every food ingredient list (7 kept of 5,256 tried)."""
    global WORD
    WORD = re.compile(r"[a-z]{3,}")
    VOCAB.update(vocab)
    REFUSED.update(refused)
    if len(VOCAB) < 500 or not REFUSED:
        raise RuntimeError(f"worker started without its word list ({len(VOCAB)}) or blocked-site list ({len(REFUSED)})")


def pool(workers=None):
    """The only way to start reader workers: state is handed over explicitly and checked."""
    return cf.ProcessPoolExecutor(workers or int(os.environ.get("WORKERS", "4")), initializer=init_worker,
                                  initargs=(frozenset(VOCAB), frozenset(REFUSED)))


def norm_words(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return WORD.findall(t)


SUPP_NAME = None


def lane_for(domain, name):
    """Python twin of the SQL lane CASE in PICK (keep in sync)."""
    import re
    global SUPP_NAME
    if SUPP_NAME is None:
        SUPP_NAME = re.compile(r"(vitamin|omega|col[aá]geno|collagen|magnesio|probi[oó]tic|multivit|softgel|gomitas|suplemento|biotina|melatonina|ashwagandha|c[uú]rcuma|spirulina|creatina|whey)", re.I)
    if domain == "personal_care":
        return "pc"
    if domain == "cleaning":
        return "clean"
    if domain == "supplement" or SUPP_NAME.search(name or ""):
        return "supp"
    return "food" if domain == "food" else "rest"


def good_ingredients(t, lane=None):
    """Per-lane gate (2026-12-20): personal care (INCI), cleaning (generic composition) and supplements use their own vocabularies
    (ext_new/inci_parse.py); food and the rest keep the food-list vocabulary below. lane = 'pc' | 'clean' | 'supp' | other."""
    if lane in ("pc", "clean", "supp"):
        import inci_parse
        return inci_parse.good_ingredients_lane(t, lane)[0]
    if not t or len(t) < 15:
        return False
    w = norm_words(t)
    if len(w) < 3:
        return False
    return sum(x in VOCAB for x in w) / len(w) >= 0.7


POWDER = None


def plausible(n, name=""):
    """Clean, then judge, a per-100 table read by OCR. Mutates n (fixes are stored with the read)."""
    import re
    if not n:
        return False
    # OCR often drops the decimal comma ("92,9" -> 929): a gram value over 100 per 100 g is impossible.
    # Main macros first (/10, /100), then dependent values must also fit under their parent
    # (sugars/fiber/added sugars <= carbohydrates, saturated/trans <= fat). Repairs are flagged.
    def fix(f, cap):
        v = n.get(f)
        if isinstance(v, (int, float)) and v > cap + 0.5:
            for d in (10, 100, 1000):
                if v / d <= cap + 0.5:
                    n[f] = round(v / d, 3); n["decimal_repaired"] = True
                    return
    for f in ("fat_g", "carbohydrates_g", "protein_g"):
        fix(f, 100)
    carb, fat = n.get("carbohydrates_g"), n.get("fat_g")
    for f in ("sugars_g", "added_sugars_g", "fiber_g", "polyols_g"):
        fix(f, carb if isinstance(carb, (int, float)) else 100)
    for f in ("saturated_fat_g", "trans_fat_g"):
        fix(f, fat if isinstance(fat, (int, float)) else 100)
    # copied-number check on the values as printed: small per-serving amounts (1 g, 2 g) legitimately repeat,
    # and scaling them to per 100 must not turn them into a false "copied" signal
    sg = n.get("_serving_g")
    vals = [round(v * sg / 100.0, 1) if sg else v for k, v in n.items()
            if k.endswith("_g") and isinstance(v, (int, float)) and v > 0]
    vals = [v for v in vals if v > 2.5]
    if len(vals) >= 3 and max(vals.count(v) for v in vals) >= 3:
        return False   # one number copied into many rows = OCR row/column mix-up
    if sum(n.get(k) is not None for k in ("fat_g", "carbohydrates_g", "protein_g")) < 2:
        return False
    if isinstance(n.get("sodium_mg"), (int, float)) and n["sodium_mg"] > 10000:
        n.pop("sodium_mg")
    if isinstance(n.get("energy_kcal"), (int, float)) and n["energy_kcal"] > 950:
        n["energy_kcal"] = round(n["energy_kcal"] / 10, 1); n["decimal_repaired"] = True
    macros = all(n.get(k) is not None for k in ("fat_g", "carbohydrates_g", "protein_g"))
    if macros:
        est = 9 * n["fat_g"] + 4 * n["carbohydrates_g"] + 4 * n["protein_g"] + 2 * (n.get("fiber_g") or 0) - 4 * (n.get("polyols_g") or 0) + 2.4 * (n.get("polyols_g") or 0)
        k = n.get("energy_kcal")
        # the '100 g' column header is often misread as the energy value; Colombian labels always state kcal,
        # so a missing/100 energy is replaced by the Atwater estimate (flagged) when the macros are coherent
        if (k is None or k == 100) and est > 0 and (k is None or abs(k - est) / est > 0.35):
            n["energy_kcal"] = round(est); n["energy_estimated"] = True
    elif n.get("energy_kcal") == 100:
        n.pop("energy_kcal")
    if n.get("added_sugars_g") is not None and n.get("sugars_g") is not None and n["added_sugars_g"] > n["sugars_g"] + 0.5:
        n.pop("added_sugars_g")
    if re.search(r"polvo|formula|f[oó]rmula|instant|deshidrat|cereal|galleta|harina|chocolate en|klim|milo|nesquik|ensure|pediasure|nan |nido", name or "", re.I) \
            and not re.search(r"\d\s*(ml|l|lt|cc)\b|listo para|liquid|l[ií]quid", name or "", re.I):
        macro = sum(n.get(k) or 0 for k in ("fat_g", "carbohydrates_g", "protein_g"))
        if (n.get("energy_kcal") or 999) < 200 and macro < 40:
            return False   # per 100 ml prepared, not per 100 g of the product
    """Reject per-100 tables that are physically impossible (OCR column mix-ups)."""
    if not n:
        return False
    g = [n.get(k) for k in ("fat_g", "carbohydrates_g", "protein_g", "sugars_g", "saturated_fat_g", "fiber_g")]
    if any(v is not None and (v < 0 or v > 100) for v in g):
        return False
    if (n.get("fat_g") or 0) + (n.get("carbohydrates_g") or 0) + (n.get("protein_g") or 0) > 105:
        return False
    if n.get("saturated_fat_g") and n.get("fat_g") is not None and n["saturated_fat_g"] > n["fat_g"] + 0.5:
        return False
    if n.get("sugars_g") and n.get("carbohydrates_g") is not None and n["sugars_g"] > n["carbohydrates_g"] + 0.5:
        return False
    kcal = n.get("energy_kcal")
    if kcal is not None:
        if kcal < 0 or kcal > 950:
            return False
        # 0 kcal with real macros (e.g. 66 g carbohydrate) = misread column
        if kcal < 5 and 9 * (n.get("fat_g") or 0) + 4 * (n.get("carbohydrates_g") or 0) + 4 * (n.get("protein_g") or 0) > 40:
            return False
        if all(n.get(k) is not None for k in ("fat_g", "carbohydrates_g", "protein_g")):
            est = 9 * n["fat_g"] + 4 * n["carbohydrates_g"] + 4 * n["protein_g"]
            if est > 20 and abs(kcal - est) / est > 0.35:
                return False
    return len([v for k, v in n.items() if isinstance(v, (int, float)) and not k.startswith("_")]) >= 3


from nut_rules import REQUIRED, NUT_MISSING_SQL, not_significant, complete_from_label, nut_missing  # noqa: E402,F401


def clean_per100(n, name, res):
    """Last guard before a per-100 table is stored: placeholder 100 kcal, kJ in kcal, impossible values, per-serving numbers."""
    sg = res.get("serving_g")
    unit = "ml" if re.search(r"ml\)?\s*$", str(res.get("serving_size") or ""), re.I) else "g"
    try:
        sg = float(sg) if sg else None
    except (TypeError, ValueError):
        sg = None
    out, rules = sanitize_per100(n, name, "", sg, unit, unit == "ml", bool(res.get("nutrition_per_serving")) or bool(res.get("per_100_derived_from_serving")))
    if rules:
        res["nutrition_sanity_rules"] = rules
    return out


def plausible_rec(res, name=""):
    """plausible() on a read's per-100 table, knowing when it was derived from a per-serving column,
    then STRICT checks (2026-12-20 owner test: column mix-ups and 'repaired' decimals were slipping through)."""
    n = res.get("nutrition_per_100")
    if not n:
        return False
    done = complete_from_label(n, res.get("ocr_text") or res.get("label_text"), res.get("nutrition_per_serving"))
    if done:
        res["completed"] = done
    if res.get("per_100_derived_from_serving") or res.get("parsed_single_column") == "per_serving":
        try:
            n["_serving_g"] = float(res.get("serving_g"))
        except (TypeError, ValueError):
            pass
    ok = plausible(n, name)
    n.pop("_serving_g", None)
    if ok:
        why = strict_reason(n, res)
        if why:
            res["nutrition_rejected_reason"] = why
            return False
    return ok


def strict_reason(n, res):
    """Return why a per-100 table must not be trusted, or None. Rejecting beats storing a wrong table."""
    num = lambda k: n.get(k) if isinstance(n.get(k), (int, float)) else None
    fat, carb, prot, kcal = num("fat_g"), num("carbohydrates_g"), num("protein_g"), num("energy_kcal")
    if None in (fat, carb, prot):
        return "missing_macro"
    if n.get("decimal_repaired"):
        return "decimal_repaired"            # a guessed decimal place is too often a column mix-up
    if n.get("energy_estimated") or kcal is None:
        return "energy_not_read"            # the '100 g' header was read as kcal -> columns are not trustworthy
    if kcal == 100 and abs(4 * prot + 4 * carb + 9 * fat - 100) > 5:
        return "kcal_100_unproven"          # covers every reader path and stored reads re-scored by recheck()
    if fat + carb + prot > 100.5:
        return "macros_over_100"
    for part, whole in (("saturated_fat_g", fat), ("sugars_g", carb), ("fiber_g", carb), ("polyols_g", carb)):
        v = num(part)
        if v is not None and v > whole + 0.5:
            return part + "_over_parent"
    pol = num("polyols_g") or 0
    fib = num("fiber_g") or 0
    est = 9 * fat + 4 * (carb - pol - fib) + 2.4 * pol + 2 * fib + 4 * prot
    est_simple = 9 * fat + 4 * carb + 4 * prot          # labels that count fibre/polyols as carbs at 4 kcal
    if kcal > 0 and min(abs(kcal - est), abs(kcal - est_simple)) / kcal > 0.25:
        return "energy_mismatch"
    ps, sg = res.get("nutrition_per_serving"), res.get("serving_g")
    if isinstance(ps, dict) and not res.get("per_100_derived_from_serving"):
        # the serving size is often misread (a kcal figure, '2 cdtas'): when the two columns keep one steady ratio
        # across several nutrients, that ratio IS the serving size (regression 2026-12-20: ham 0.30, camembert 0.17).
        # A ratio of ~1 is only believed when the label really says ~100 g, because a column read twice also gives 1.
        rs = sorted(ps[k] / v for k, v in n.items() if k.endswith(("_g", "_mg", "_kcal")) and isinstance(v, (int, float))
                    and v > 0.5 and isinstance(ps.get(k), (int, float)) and ps.get(k) > 0)
        if len(rs) >= 3 and rs[-1] / rs[0] <= 1.3:
            r = rs[len(rs) // 2]
            if abs(r - 1) > 0.05 or (isinstance(sg, (int, float)) and abs(sg - 100) <= 5):
                if not (isinstance(sg, (int, float)) and abs(sg / 100.0 - r) <= 0.25 * r):
                    res["serving_g_read"] = sg
                    res["serving_g"] = sg = round(100 * r, 1)
                    res["serving_g_inferred"] = True
    if isinstance(ps, dict) and isinstance(sg, (int, float)) and sg > 0 and not res.get("per_100_derived_from_serving"):
        good = bad = 0
        for k, v100 in n.items():
            v = ps.get(k)
            if k.endswith(("_g", "_mg", "_kcal")) and isinstance(v, (int, float)) and isinstance(v100, (int, float)) and v100 > 0.5:
                exp = v100 * sg / 100.0
                if abs(v - exp) <= max(0.25 * exp, 0.6):
                    good += 1
                else:
                    bad += 1
        if good + bad >= 3 and bad > good:
            return "serving_column_disagrees"
    return None


def read(job):
    ean, urls = job[0], job[1]
    out = []
    for u in urls:
        if time.time() > DEADLINE:   # unread photos stay unrecorded, the next batch picks them up
            break
        b = fetch(u)
        own = False
        if b is None:
            b = own_copy(ean, u); own = b is not None
        if b is None and HOST_FAILS.get(u.split("/")[2] if "://" in u else "", 0) >= 99:
            continue             # host stopped for this batch: not recorded as read, so it stays in the queue
        if b is None:
            out.append((ean, u, {"error": "download", "why": FETCH_WHY.get(u), "own_tries": 1}))
            continue
        try:
            t0 = time.time()
            keep, quick = ocr_reader.quick_gate(b)
            if keep:
                r = ocr_reader.parse_image(b)
            else:
                r = {"gate": "no_label_text", "label_visible": False, "ocr_text": " ".join(quick.split())[:600]}
            r["secs"] = round(time.time() - t0, 1)
            if own:
                r["own_copy"] = True
        except Exception as e:  # never stop the batch
            r = {"error": str(e)[:200], "own_tries": 1}
        out.append((ean, u, r))
        if r.get("ingredients") and r.get("nutrition_per_100") and not barcode_mismatch(ean, r.get("ocr_text")):
            break
    return out


def recheck(cur):
    """Undo earlier OCR fills that today's quality rules would reject (only products whose text came from ocr-v1)."""
    cur.execute("""SELECT p.ean, p.name, p.ingredients, p.nutrition, f.domain FROM cpdb.products p LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
                   WHERE p.nutrition->>'source' = 'ocr-v1'
                      OR EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean=p.ean AND r.model='ocr-v1' AND r.result->>'ingredients' = p.ingredients)""")
    fixed, rows = 0, cur.fetchall()
    cur.execute("CREATE TABLE IF NOT EXISTS cpdb.cleared_log (ean text, ingredients text, nutrition jsonb, at timestamptz DEFAULT now())")
    for ean, name, ing, nut, dom in rows:
        bad_ing = ing is not None and not good_ingredients(ing, lane_for(dom, name)) and _ocr_text_is(cur, ean, ing)
        if bad_ing and (single(ing, name) or named(ing, name)):
            bad_ing = False                     # one-ingredient foods are right with one word
        bad_nut = nut is not None and nut.get("source") == "ocr-v1" and not plausible(dict(nut.get("per_100") or {}), name)
        if bad_ing or bad_nut:                  # nothing disappears without a trace
            cur.execute("INSERT INTO cpdb.cleared_log (ean, ingredients, nutrition) VALUES (%s,%s,%s)", (ean, ing if bad_ing else None, json.dumps(nut) if bad_nut else None))
            cur.execute("""UPDATE cpdb.products SET ingredients = CASE WHEN %s THEN NULL ELSE ingredients END,
                           nutrition = CASE WHEN %s THEN NULL ELSE nutrition END, updated_at=now() WHERE ean=%s""",
                        (bad_ing, bad_nut, ean)); fixed += 1
    print("recheck: cleared", fixed, "earlier OCR fills", flush=True)
    # rescore stored reads with today's rules (no new OCR): fill products that still lack nutrition/ingredients
    cur.execute("""SELECT r.ean, r.image_url, r.result, p.name, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition), f.domain
                   FROM cpdb.label_reads r JOIN cpdb.products p USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
                   WHERE r.model='ocr-v1' AND (cpdb.nut_missing(p.nutrition) OR p.ingredients IS NULL)
                     AND (r.result ? 'nutrition_per_100' OR r.result ? 'ingredients'
                          OR (r.result->>'gate' IS NULL AND r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|composici.n *:|ingredient'))""")
    filled = 0
    stored = cur.fetchall()
    bad = bad_images(cur, [(r[0], r[1]) for r in stored])
    for ean, url, res, name, need_ing, need_nut, dom in stored:
        if (ean, url) in bad or barcode_mismatch(ean, res.get("ocr_text")):
            continue
        if need_nut and not res.get("nutrition_per_100") and res.get("ocr_text"):
            # stored text re-parsed with today's parsers (single-column / old-format labels), no new OCR
            ps, sg, basis = ocr_reader.parse_serving_text(res["ocr_text"])
            sg = res.get("serving_g") or sg
            if ps and basis == "per_100":
                res["nutrition_per_100"] = ps
            elif ps and sg:
                res["nutrition_per_serving"] = ps
                res["nutrition_per_100"] = {k: round(v * 100.0 / sg, 2) for k, v in ps.items()}
                res["per_100_derived_from_serving"] = True
        if need_ing and not res.get("ingredients") and res.get("ocr_text"):
            # stored text re-parsed with today's heading rules (COMPOSICION:, INCI, formula cualitativa), no new OCR
            res["ingredients"] = ocr_reader.parse_text(res["ocr_text"]).get("ingredients")
        # a rejected single-column per-serving table is re-parsed from its text (serving grams taken from the parentheses)
        if need_nut and res.get("nutrition_rejected") and res.get("ocr_text"):
            low = res["ocr_text"].lower()
            if re.search(r"cantidad por porci", low) and not re.search(r"100\s*(g|ml)\b|por 100", low):
                ps, sg, basis = ocr_reader.parse_serving_text(res["ocr_text"])
                if ps and sg and basis == "per_serving":
                    res = {k: v for k, v in res.items() if k != "nutrition_rejected_reason"}
                    res.update(serving_g=sg, serving_size=f"{sg:g} g", nutrition_per_serving=ps, per_100_derived_from_serving=True,
                               nutrition_per_100={k: round(v * 100.0 / sg, 2) for k, v in ps.items()})
        n = res.get("nutrition_per_100")
        nut = None
        if need_nut and n and plausible_rec(res, name):
            nut = json.dumps({"per_100": clean_per100(n, name, res), "per_serving": res.get("nutrition_per_serving"), "serving_size": res.get("serving_size"),
                              "source": MODEL, "derived_from_serving": res.get("per_100_derived_from_serving", False),
                              **({"completed": res["completed"]} if res.get("completed") else {})})
        ing = res.get("ingredients") if need_ing and good_ingredients(res.get("ingredients"), lane_for(dom, name)) else None
        if nut or ing:
            cur.execute("""UPDATE cpdb.products SET ingredients=coalesce(ingredients, %s), nutrition=CASE WHEN nutrition IS NULL OR nutrition->>'quality' = 'suspect' OR (cpdb.nut_missing(nutrition) AND NOT cpdb.nut_missing(%s::jsonb)) THEN coalesce(%s::jsonb, nutrition)
                                       ELSE nutrition END,
                           updated_at=now() WHERE ean=%s""", (ing, nut, nut, ean)); filled += 1
    print("rescore: filled", filled, "products from stored reads", flush=True)


def _ocr_text_is(cur, ean, ing):
    cur.execute("SELECT 1 FROM cpdb.label_reads WHERE ean=%s AND model='ocr-v1' AND result->>'ingredients' = %s LIMIT 1", (ean, ing))
    return cur.fetchone() is not None


def main():
    con = Conn()
    load_refused(con)
    cur = con.cursor()
    cur.execute("""CREATE OR REPLACE FUNCTION cpdb.unaccent_safe(t text) RETURNS text LANGUAGE sql IMMUTABLE AS
        $$ SELECT translate(t, 'áéíóúüñÁÉÍÓÚÜÑàèìòùâêîôûç', 'aeiouunAEIOUUNaeiouaeiouc') $$""")
    cur.execute(NUT_MISSING_SQL)
    build_vocab(cur)
    mode = os.environ.get("OCR_LANES", "").strip()
    if SHARD == 0 and mode not in ("nutgap", "own"):   # one shard re-checks and re-scores stored reads; the others go straight to new images
        recheck(cur)
    pick_sql = PICK
    if mode == "food":   # 2026-12-21: extra food-only runs (nutrition lives on food labels); default stays equal-share
        pick_sql = PICK.replace("SELECT ean, urls, lane FROM lanes\n", "SELECT ean, urls, lane FROM lanes WHERE lane = 'food'\n")
        print("food-only lane", flush=True)
    jobs = []
    if mode == "own":
        jobs = cur.execute(OWN, (NSH, SHARD, MAXP)).fetchall()
        print(f"never-read pictures: {len(jobs)} products", flush=True)
    elif cur.execute("SELECT to_regclass('cpdb.label_images')").fetchone()[0]:
        cur.execute(ADDED, (NSH, SHARD, MAXP))
        jobs = cur.fetchall()
    if mode != "own":
        print(f"added label photos first: {len(jobs)}", flush=True)
        cur.execute(NUTGAP, (NSH, SHARD, MAXP))
        seen = {j[0] for j in jobs}
        gap = [j for j in cur.fetchall() if j[0] not in seen][:MAXP - len(jobs)]
        jobs += gap
        print(f"nutrition-gap products next: {len(gap)}", flush=True)
    if mode not in ("nutgap", "own") and len(jobs) < MAXP:
        cur.execute(pick_sql, (NSH, SHARD, MAXP))
        seen = {j[0] for j in jobs}
        jobs += [j for j in cur.fetchall() if j[0] not in seen][:MAXP - len(jobs)]
    # store artwork / another product's picture: recorded so it is not picked again, the picture itself is kept
    bad = bad_images(cur, [(j[0], u) for j in jobs for u in j[1]])
    for ean, url in bad:
        cur.execute("""INSERT INTO cpdb.label_reads (ean, image_url, model, result) VALUES (%s,%s,%s,%s)
                       ON CONFLICT (ean, image_url) DO NOTHING""", (ean, url, MODEL, '{"gate": "shared_image"}'))
    jobs = [(e, [u for u in urls if (e, u) not in bad], lane) for e, urls, lane in jobs]
    jobs = [j for j in jobs if j[1]]
    print(f"skipped {len(bad)} shared or other-product pictures", flush=True)
    cur.execute("SELECT ean, name FROM cpdb.products WHERE ean = ANY(%s)", ([j[0] for j in jobs],))
    names = dict(cur.fetchall())
    print(f"shard {SHARD}/{NSH}: {len(jobs)} products to read", flush=True)
    stats = {"images": 0, "ing": 0, "nut": 0, "nut_rejected": 0, "reg": 0}
    lane_of = {j[0]: j[2] for j in jobs}                      # equal-share audit: images read per lane in the DONE line
    lane_images = {}
    t0 = time.time()
    with pool() as ex:
        for i, res in enumerate(ex.map(read, jobs, chunksize=2)):
            for ean, url, r in res:
                stats["images"] += 1
                lane_images[lane_of.get(ean, "?")] = lane_images.get(lane_of.get(ean, "?"), 0) + 1
                ok_nut = plausible_rec(r, names.get(ean, ""))
                if r.get("nutrition_per_100") and not ok_nut:
                    stats["nut_rejected"] += 1
                    r["nutrition_rejected"] = True
                cur.execute("""INSERT INTO cpdb.label_reads (ean, image_url, model, result) VALUES (%s,%s,%s,%s)
                    ON CONFLICT (ean, image_url) DO UPDATE SET model=EXCLUDED.model, read_at=now(),
                      result=EXCLUDED.result || CASE WHEN EXCLUDED.result ? 'error'
                        THEN jsonb_build_object('tries', coalesce((cpdb.label_reads.result->>'tries')::int, 1) + 1) ELSE '{}'::jsonb END""",
                            (ean, url, MODEL, json.dumps(r, ensure_ascii=False).replace("\\u0000", "")))
                if barcode_mismatch(ean, r.get("ocr_text")):   # the label of another product: keep the read, fill nothing
                    cur.execute("UPDATE cpdb.label_reads SET result = result || '{\"barcode_mismatch\": true}' WHERE ean=%s AND image_url=%s", (ean, url))
                    continue
                ing = r.get("ingredients") if good_ingredients(r.get("ingredients"), lane_of.get(ean)) else None
                if r.get("ingredients") and not ing:
                    r["ingredients_low_quality"] = True
                    cur.execute("UPDATE cpdb.label_reads SET result = result || '{\"ingredients_low_quality\": true}' WHERE ean=%s AND image_url=%s", (ean, url))
                nut = None
                if ok_nut:
                    nut = json.dumps({"per_100": clean_per100(r["nutrition_per_100"], names.get(ean, ""), r), "per_serving": r.get("nutrition_per_serving"),
                                      "serving_size": r.get("serving_size"), "source": MODEL,
                                      "derived_from_serving": r.get("per_100_derived_from_serving", False),
                                      **({"completed": r["completed"]} if r.get("completed") else {})})
                if ing or nut:
                    # a table tagged 'suspect' (failed the strict checks) is replaced by a strict-passing re-read
                    cur.execute("""UPDATE cpdb.products SET ingredients=coalesce(ingredients, %s),
                        nutrition=CASE WHEN nutrition IS NULL OR nutrition->>'quality' = 'suspect' OR (cpdb.nut_missing(nutrition) AND NOT cpdb.nut_missing(%s::jsonb)) THEN coalesce(%s::jsonb, nutrition)
                                       ELSE nutrition END, updated_at=now() WHERE ean=%s""", (ing, nut, nut, ean))
                    stats["ing"] += bool(ing); stats["nut"] += bool(nut)
                stats["reg"] += bool(r.get("registro_sanitario"))
            if (i + 1) % 25 == 0:
                print(f"{i+1}/{len(jobs)} products, {stats}, {time.time()-t0:.0f}s", flush=True)
    stats["lane_images"] = lane_images
    print("DONE", json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()

