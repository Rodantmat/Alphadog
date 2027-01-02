"""Contact sheets: every different photo we hold of a product side by side, so a careful reader can point at the label photos our text reader missed.
2026-12-30: 3,112 foods sold in 3+ shops had 9 photos each (median) and nobody had ever looked at them.
Usage: python sheet_pack.py <out> <shard>/<shards> <min_stores> <max_stores>   Env: DATABASE_URL, DOMAINS (default food)"""
import concurrent.futures as cf, json, os, sys

from PIL import Image, ImageDraw
_a, sys.argv = sys.argv, [sys.argv[0], "x"]
import label_pack as lp  # noqa: E402
sys.argv = _a
from db_retry import Conn  # noqa: E402

SQL = """WITH f AS (SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL no_ing, cpdb.nut_missing(p.nutrition) no_nut, coalesce(s.n_stores,0) st
   FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
   WHERE g.domain = ANY(%s) AND coalesce(s.n_stores,0) BETWEEN %s AND %s AND (p.ingredients IS NULL OR (g.domain='food' AND cpdb.nut_missing(p.nutrition))) AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean=p.ean))
 SELECT ean, name, brand, quantity, no_ing, no_nut, st, array_agg(u ORDER BY n DESC) FROM (SELECT f.*, l.image_url u, coalesce(length(l.result->>'ocr_text'),0) n FROM f JOIN cpdb.label_reads l USING(ean) WHERE l.result->>'gate' IS DISTINCT FROM 'shared_image') q GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, ean"""
W, PER, COLS = 196, 6, 10


def dhash(im):
    g = im.convert("L").resize((13, 12), Image.LANCZOS); p = list(g.getdata())
    return sum(1 << i for i, (r, c) in enumerate((r, c) for r in range(12) for c in range(12)) if p[r * 13 + c] > p[r * 13 + c + 1])


def different(ims, d=14):
    """one of each photo: the same picture from ten shops counts once, the largest copy is kept"""
    out = []
    for u, im in sorted(ims, key=lambda t: -t[1].size[0] * t[1].size[1]):
        r = im.size[0] / im.size[1]; h = dhash(im)
        if not any(bin(h ^ h2).count("1") <= d and abs(r - r2) < .15 * r for _, _, h2, r2 in out):
            out.append((u, im, h, r))
    return [(u, im) for u, im, _, _ in out]


def main():
    out, (k, n), lo, hi = sys.argv[1], map(int, sys.argv[2].split("/")), int(sys.argv[3]), int(sys.argv[4])
    os.makedirs(out, exist_ok=True); con = Conn(); lp.ob.load_refused(con)
    if os.environ.get("SRC"):            # the photos ONE shop has (after its first one), for its foods still missing something
        rows = con.execute("""SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition), coalesce(s.n_stores,0) st, (SELECT array_agg(u ORDER BY o) FROM unnest(l.images) WITH ORDINALITY x(u,o) WHERE o>=3)
          FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
          WHERE l.source=%s AND cardinality(l.images)>=3 AND f.domain = ANY(%s) AND (p.ingredients IS NULL OR (f.domain='food' AND cpdb.nut_missing(p.nutrition))) ORDER BY st DESC, p.ean""", (os.environ["SRC"], os.environ.get("DOMAINS", "food").split(","))).fetchall()[k::n]
    elif os.environ.get("FOUND"):          # only the pictures the image search found since this date # only the pictures the image search found since this date, straight from its log (no waiting for the text reader)
        rows = con.execute("""SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition), coalesce(s.n_stores,0) st, array_agg(DISTINCT u) FROM cpdb.img_search_log g JOIN cpdb.products p USING(ean)
          LEFT JOIN cpdb.price_summary s USING(ean) JOIN cpdb.listings l ON l.ean=p.ean AND l.source='img_api' CROSS JOIN LATERAL jsonb_array_elements_text(to_jsonb(l.images)) u
          WHERE g.searched_at >= %s::timestamptz AND g.n_kept > 0 AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition)) GROUP BY 1,2,3,4,5,6,7 ORDER BY st DESC, p.ean""", (os.environ["FOUND"],)).fetchall()[k::n]
    else:
        rows = con.execute(SQL, (os.environ.get("DOMAINS", "food").split(","), lo, hi)).fetchall()[k::n]
    shared = {u for (u,) in con.execute("SELECT image_url FROM cpdb.label_reads WHERE image_url = ANY(%s) GROUP BY 1 HAVING count(DISTINCT ean) > 3", (sorted({u for r in rows for u in r[7]}),)).fetchall()}
    print("SHEET products", len(rows), "photos", sum(len(r[7]) for r in rows), flush=True)
    st = {"one photo": 0, "kept": 0, "photos": 0}; meta, row = [], []

    def work(r):
        ims = []
        for u in [u for u in r[7] if u not in shared][:30]:
            try: im = lp.get(u, r[0])
            except Exception: im = None
            if im is not None: ims.append((u, im))
        d = different(ims)
        order = {u: i for i, u in enumerate(r[7])}; d.sort(key=lambda t: order[t[0]])
        th = []
        for u, im in d[:COLS]:
            s = im.size; im = im.copy(); im.thumbnail((W - 4, W - 4)); th.append((u, s, im))
        return r, len(ims), th

    def flush():
        if not row: return
        s = len(meta) // PER; S = Image.new("RGB", (W * COLS, (W + 18) * len(row)), "white"); D = ImageDraw.Draw(S)
        for j, (r, th) in enumerate(row):
            i = len(meta); D.text((2, j * (W + 18) + 2), f"P{i}  {(r[1] or '')[:90]}", fill="red")
            for c, (u, sz, im) in enumerate(th):
                S.paste(im, (c * W, j * (W + 18) + 16)); D.rectangle((c * W, j * (W + 18) + 16, c * W + 16, j * (W + 18) + 30), fill="yellow"); D.text((c * W + 4, j * (W + 18) + 17), str(c), fill="black")
            meta.append(dict(p=i, sheet=s, ean=r[0], name=r[1], brand=r[2], quantity=r[3], no_ing=r[4], no_nut=r[5], stores=r[6], pics=[[u, *sz] for u, sz, _ in th]))
        S.save(f"{out}/s{k}_{s:03d}.jpg", quality=86); row.clear()

    with cf.ThreadPoolExecutor(24) as ex:
        for r, n_im, th in ex.map(work, rows):
            if len(th) < (1 if os.environ.get("FOUND") or os.environ.get("SRC") else 2):
                st["one photo"] += 1; continue
            st["kept"] += 1; st["photos"] += len(th); row.append((r, th))
            if len(row) == PER: flush()
    flush(); json.dump(meta, open(f"{out}/meta_{k}.json", "w"), ensure_ascii=False)
    print("SHEET done", st, lp.OWN, flush=True)


if __name__ == "__main__":
    main()
