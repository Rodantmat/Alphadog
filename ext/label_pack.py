"""Label photos our free reader saw but could not read, packed for a careful reader (2026-12-29: 7,351 foods). Pictures only from shops that serve them;
refused hosts and shared banners are never fetched. Writes <out>/<batch>/<n>_<ean>.jpg (long side <= 1500 px) and list.json.
Usage: python label_pack.py <out> <min_stores> <limit> <offset> [per_batch]   Env: DATABASE_URL"""
import concurrent.futures as cf, hashlib, io, json, os, re, sys, threading

import requests
from PIL import Image, ImageOps
_argv, sys.argv = sys.argv, [sys.argv[0], "0", "1", "1"]      # ocr_batch reads argv at import
import ocr_batch as ob  # noqa: E402
sys.argv = _argv
from db_retry import Conn  # noqa: E402

NUT = r"(tama[nñ]o (de )?(la )?porci|informaci.n nutri|nutrition(al)? (facts|info)|por(ci[oó]n)? 100 ?(g|ml)|serving size|carbohidrat|carbohydrate|prote[ií]nas?\M|tabla nutri)"
ING = r"(ingredient(es|s)? ?[:/.]|ingredientes)"
SQL = """WITH f AS (SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL no_ing, cpdb.nut_missing(p.nutrition) no_nut, coalesce(s.n_stores,0) st
   FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
   WHERE g.domain='food' AND coalesce(s.n_stores,0) >= %s AND coalesce(s.n_stores,0) <= %s AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition))
     AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean = p.ean)),
 r AS (SELECT f.*, l.image_url, l.result->>'ocr_text' t FROM f JOIN cpdb.label_reads l USING(ean) WHERE l.result ? 'ocr_text' AND l.result->>'gate' IS DISTINCT FROM 'shared_image'),
 g AS (SELECT *, (no_nut AND t ~* %s)::int n, (no_ing AND t ~* %s)::int i FROM r)
 SELECT ean, name, brand, quantity, no_ing, no_nut, st, (array_agg(image_url ORDER BY n+i DESC, length(t) DESC))[1:2] FROM g WHERE n+i > 0 GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, ean LIMIT %s OFFSET %s"""


# MODE=nolabel: several photos, no label text found by the free reader (small, turned or pale print): the photos with most text, front pictures last
SQL_NOLABEL = """WITH f AS (SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL no_ing, cpdb.nut_missing(p.nutrition) no_nut, coalesce(s.n_stores,0) st, p.img1
   FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
   WHERE g.domain='food' AND coalesce(s.n_stores,0) BETWEEN %s AND %s AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition)) AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean = p.ean)),
 r AS (SELECT f.*, l.image_url, coalesce(l.result->>'ocr_text','') t FROM f JOIN cpdb.label_reads l USING(ean) WHERE l.result->>'gate' IS DISTINCT FROM 'shared_image' AND l.image_url IS DISTINCT FROM f.img1),
 g AS (SELECT *, bool_or(t ~* %s OR t ~* %s) OVER (PARTITION BY ean) lab, row_number() OVER (PARTITION BY ean ORDER BY length(t) DESC) k FROM r)
 SELECT ean, name, brand, quantity, no_ing, no_nut, st, (array_agg(image_url ORDER BY k))[1:4] FROM g WHERE NOT lab GROUP BY 1,2,3,4,5,6,7 HAVING max(length(t)) >= 25 ORDER BY md5(ean) LIMIT %s OFFSET %s"""


# MODE=named: the shop itself named the file "tabla nutricional" / "ingredientes", our free reader got nothing usable, and no careful reader has seen that file (2026-12-30: 600 products)
SQL_NAMED = """WITH f AS (SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL no_ing, cpdb.nut_missing(p.nutrition) no_nut, coalesce(s.n_stores,0) st
   FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
   WHERE g.domain IN ('food','supplement') AND coalesce(s.n_stores,0) BETWEEN %s AND %s AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition))),
 r AS (SELECT DISTINCT f.*, x u, x ~* %s n, x ~* %s i FROM f JOIN cpdb.listings l USING(ean), unnest(l.images) x WHERE x !~* 'comparativ|tallas|medidas|naturales|clave|complementos-|suplementos-nut')
 SELECT ean, name, brand, quantity, no_ing, no_nut, st, (array_agg(u ORDER BY (n::int+i::int) DESC, length(u)))[1:6] FROM r
   WHERE (n OR i) AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean=r.ean AND r.u = ANY(v.image_urls)) GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, ean LIMIT %s OFFSET %s"""
NAMED_NUT, NAMED_ING = r"[^/]*(tabla.?(nutri|de.?nutri)|[_-]tabla[_.-]|nutricional|nutri.?(info|fact)|(supplement|nutrition).?facts)[^/]*$", r"[^/]*ingredient[^/]*$"


def one_size(us):
    """The same picture in several widths counts once (name-600x600.jpg, name_1024x1024.jpg, ?width=)"""
    seen, out = set(), []
    for u in us:
        k = re.sub(r"[-_](\d{2,4}x\d{0,4}|x\d{2,4})(?=\.\w+$)|-scaled(?=\.\w+$)", "", re.sub(r"\?.*$", "", u.rsplit("/", 1)[-1])).lower()
        if k not in seen:
            seen.add(k); out.append(u)
    return out[:3]


# Our own storage first (2026-12-29: 1,996 foods had a label photo on store servers that now refuse us, while the copy we made earlier was never read).
APP = "https://alphadog-salud.rodolfoaamattos.workers.dev"
KIN, OWN, LOCAL = {}, {"own": 0, "store": 0}, threading.local()


def pic_id(u):
    """The same picture under another link: VTEX id without size and version, else the path without the query."""
    m = re.search(r"/arquivos/ids/(\d+)", u or "")
    return "vtex:" + m.group(1) if m else re.sub(r"^https?:|\?.*$", "", u or "")


def own_copy(ean, u):
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
    for link in dict.fromkeys([u, *KIN.get((ean, pic_id(u)), [])]):
        try:
            r = LOCAL.s.get(f"{APP}/photo/{ean}/1", params={"v": hashlib.sha1(link.encode()).hexdigest()}, timeout=30)
        except requests.RequestException:
            continue
        if r.status_code == 200 and len(r.content) > 1000:
            return r.content
    return None


def get(u, ean=None):
    b = own_copy(ean, u) if ean else None
    OWN["own" if b else "store"] += 1
    b = b or ob.fetch(u)                                              # same rules as our reader: refused hosts are never asked, full-size copy first
    if not b:
        return None
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(b))).convert("RGB")
    except Exception:  # noqa: BLE001
        return None
    if max(im.size) < 350:
        return None
    im.thumbnail((1500, 1500)); return im


def main():
    out, st, limit, off = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    per = int(sys.argv[5]) if len(sys.argv) > 5 else 30
    con = Conn()
    con.execute("""CREATE TABLE IF NOT EXISTS cpdb.vision_reads (ean text, image_urls text[], batch text, result jsonb, verdict text, applied jsonb, read_at timestamptz DEFAULT now())""")
    ob.load_refused(con)
    named = os.environ.get('MODE') == 'named'
    rows = con.execute(SQL_NAMED if named else SQL_NOLABEL if os.environ.get('MODE') == 'nolabel' else SQL, (st, int(os.environ.get('MAX_STORES', '999')), NAMED_NUT if named else NUT, NAMED_ING if named else ING, limit, off)).fetchall()
    if named:
        rows = [(*r[:7], one_size(r[7])) for r in rows]
    shared = {u for (u,) in con.execute("SELECT image_url FROM cpdb.label_reads WHERE image_url = ANY(%s) GROUP BY 1 HAVING count(DISTINCT ean) > 3", (sorted({u for r in rows for u in r[7]}),)).fetchall()}
    jobs = [(r, [u for u in r[7] if u not in shared]) for r in rows]
    jobs = [j for j in jobs if j[1]]
    print("PACK products", len(rows), "with own picture", len(jobs), flush=True)
    for ean, links in con.execute("""SELECT p.ean, array_remove(array[p.img1,p.img2,p.img3] || coalesce((SELECT array_agg(x) FROM cpdb.listings l, unnest(l.images) x WHERE l.ean=p.ean), '{}'), NULL)
          FROM cpdb.products p WHERE p.ean = ANY(%s)""", ([j[0][0] for j in jobs],)).fetchall():
        for x in dict.fromkeys(links):
            KIN.setdefault((ean, pic_id(x)), []).append(x)
    with cf.ThreadPoolExecutor(12) as ex:
        ims = list(ex.map(lambda j: [(u, get(u, j[0][0])) for u in j[1]], jobs))
    print("PACK source", OWN, "sizes", sorted(max(im.size) for g in ims for _, im in g if im is not None)[::max(1, sum(1 for g in ims for _, im in g if im is not None) // 12)], flush=True)
    n = 0; batch = []; b = 0; pics = 0
    def flush():
        nonlocal batch, b
        if batch:
            json.dump(batch, open(f"{out}/{b:03d}/list.json", "w"), ensure_ascii=False, indent=0); b += 1; batch = []
    for (r, _), got in zip(jobs, ims):
        got = [(u, im) for u, im in got if im is not None]
        if not got:
            continue
        os.makedirs(f"{out}/{b:03d}", exist_ok=True)
        files = []
        for k, (u, im) in enumerate(got):
            fn = f"{len(batch):02d}_{r[0]}_{k}.jpg"; im.save(f"{out}/{b:03d}/{fn}", quality=82); files.append([fn, u]); pics += 1
        batch.append(dict(ean=r[0], name=r[1], brand=r[2], quantity=r[3], need=[x for x, y in (("ingredients", r[4]), ("nutrition", r[5])) if y], stores=r[6], files=files)); n += 1
        if len(batch) == per:
            flush()
    flush()
    why = {}
    for (r, us), got in zip(jobs, ims):
        for u, im in got:
            if im is None:
                k = (u.split("/")[2] if "://" in u else "", ob.FETCH_WHY.get(ob.full_url(u)) or ob.FETCH_WHY.get(u) or "small/unreadable"); why[k] = why.get(k, 0) + 1
    for k, v in sorted(why.items(), key=lambda t: -t[1])[:25]:
        print("PACK miss", v, *k, flush=True)
    print("PACK packed", n, "pictures", pics, "batches", b, flush=True)


if __name__ == "__main__":
    main()
