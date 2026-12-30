"""Full-size copies of the photos pointed at on the contact sheets (ext/data/sheet_picks.json: [{ean,name,brand,quantity,need,stores,urls}]), in reader batches.
Usage: python sheet_full.py <out> [per_batch]   Env: DATABASE_URL"""
import concurrent.futures as cf, json, os, sys

_a, sys.argv = sys.argv, [sys.argv[0], "x"]
import label_pack as lp  # noqa: E402
sys.argv = _a
from db_retry import Conn  # noqa: E402

out, per = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30
con = Conn(); lp.ob.load_refused(con)
if os.environ.get("ING_TEXT"):          # photos where our text reader saw the word "ingredientes" while the product still has no list
    k, n = map(int, os.environ["ING_TEXT"].split("/"))
    R = con.execute("""WITH f AS (SELECT p.ean, p.name, p.brand, p.quantity, g.domain, coalesce(s.n_stores,0) st, cpdb.nut_missing(p.nutrition) nn FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
      WHERE p.ingredients IS NULL AND g.domain = ANY(%s) """ + ("" if os.environ.get("NEW_PHOTOS") else "AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean=p.ean)") + """)
      SELECT ean, name, brand, quantity, domain, st, nn, array_agg(u ORDER BY n DESC) FROM (SELECT f.*, l.image_url u, least(length(l.result->>'ocr_text'),1200) n FROM f JOIN cpdb.label_reads l USING(ean)
      WHERE l.result->>'ocr_text' ~* 'ingredient|\\mingr[a-z]{3,8}:|composici[oó]n' AND l.result->>'gate' IS DISTINCT FROM 'shared_image' AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean=f.ean AND v.image_urls::text LIKE '%%'||l.image_url||'%%')) q GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, ean""", (os.environ.get("DOMAINS", "food").split(","),)).fetchall()[k::n]
    P = [dict(ean=r[0], name=r[1], brand=r[2], quantity=r[3], domain=r[4], need=["ingredients"] + (["nutrition"] if r[6] and r[4] == "food" else []), stores=r[5], urls=r[7][:2]) for r in R]
elif os.environ.get("REREAD"):          # garbled stored lists (ext/data/<file>.json = {ean: stored text}): their own label photos, for a careful second reading
    B = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", os.environ["REREAD"] + ".json")))
    R = con.execute("""SELECT p.ean, p.name, p.brand, p.quantity, g.domain, coalesce(s.n_stores,0) st, array_agg(l.image_url ORDER BY least(length(l.result->>'ocr_text'),1200) DESC) FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean) JOIN cpdb.label_reads l USING(ean)
      WHERE p.ean = ANY(%s) AND l.result->>'ocr_text' ~* 'ingredient|\\mingr[a-z]{3,8}:|composici[oó]n|contiene' AND l.result->>'gate' IS DISTINCT FROM 'shared_image' GROUP BY 1,2,3,4,5,6 ORDER BY st DESC, ean""", (list(B),)).fetchall()
    P = [dict(ean=r[0], name=r[1], brand=r[2], quantity=r[3], domain=r[4], need=["ingredients"], stores=r[5], urls=r[6][:2]) for r in R]
elif os.environ.get("NUT_TEXT"):        # photos where our reader saw 3+ nutrition words (or "ingredientes") and the product still misses that part; never shown to a careful reader
    R = con.execute("""WITH m AS (SELECT p.ean, p.name, p.brand, p.quantity, coalesce(s.n_stores,0) st, cpdb.nut_missing(p.nutrition) nn, p.ingredients IS NULL ni FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
      WHERE f.domain='food' AND (cpdb.nut_missing(p.nutrition) OR p.ingredients IS NULL)), h AS (SELECT l.ean, l.image_url u, (l.result->>'ocr_text' ~* 'ingredient|composici[oó]n') hi, length(l.result->>'ocr_text') n,
      ((l.result->>'ocr_text' ~* 'grasa|fat')::int + (l.result->>'ocr_text' ~* 'sodio|sodium')::int + (l.result->>'ocr_text' ~* 'carbohid|carbohyd')::int + (l.result->>'ocr_text' ~* 'prote[ií]n')::int + (l.result->>'ocr_text' ~* 'calor[ií]a|kcal|energ')::int + (l.result->>'ocr_text' ~* 'porci[oó]n|serving')::int) w
      FROM cpdb.label_reads l JOIN m USING(ean) WHERE l.result->>'gate' IS DISTINCT FROM 'shared_image' AND length(l.result->>'ocr_text') > 60 AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean=l.ean AND l.image_url = ANY(v.image_urls)))
      SELECT ean, name, brand, quantity, st, nn, ni, array_agg(u ORDER BY w DESC, n DESC) FROM m JOIN h USING(ean) WHERE (nn AND w >= 3) OR (ni AND hi) GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, ean""").fetchall()
    P = [dict(ean=r[0], name=r[1], brand=r[2], quantity=r[3], domain="food", need=[x for x, y in (("ingredients", r[6]), ("nutrition", r[5])) if y], stores=r[4], urls=r[7][:2]) for r in R]
else:
    P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sheet_picks.json")))


BIG = []


def one(p):
    r = []
    for u in p["urls"]:
        try: im = lp.get(u, p["ean"])
        except Exception: im = None
        if im is None or max(im.size) < 1100:                    # our stored copy is small: the shop's own full-size file, where the shop serves it
            try: big = lp.get(u)
            except Exception: big = None
            if big is not None and (im is None or max(big.size) > max(im.size) * 1.15): im = big; BIG.append(u)
        if im is not None: r.append((u, im))
    return p, r


b = n = 0; L = []
with cf.ThreadPoolExecutor(16) as ex:
    for p, r in ex.map(one, P):
        if not r: continue
        d = f"{out}/{b:03d}"; os.makedirs(d, exist_ok=True); f = []
        for k, (u, im) in enumerate(r):
            fn = f"{len(L):02d}_{p['ean']}_{k}.jpg"; im.save(f"{d}/{fn}", quality=84); f.append([fn, u])
        L.append({**{k: v for k, v in p.items() if k != "urls"}, "files": f}); n += 1
        if len(L) == per: json.dump(L, open(d + "/list.json", "w"), ensure_ascii=False, indent=0); b += 1; L = []
if L: json.dump(L, open(f"{out}/{b:03d}/list.json", "w"), ensure_ascii=False, indent=0)
print("FULL products", n, "of", len(P), lp.OWN, 'larger from shop', len(BIG), flush=True)
