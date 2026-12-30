"""Label photos for barcodes whose Open Food Facts record has a photo of the label, or a typed foreign table that waits for proof (off_nutrition.py HELD).
Shop photos with label text first (local label), then the record's own nutrition / ingredients photo. Same output as label_pack.py.
Usage: python off_photo_pack.py <off_nut.jsonl.gz> <out> [per_batch]   Env: DATABASE_URL"""
import concurrent.futures as cf, gzip, json, os, sys
import label_pack as lp
import off_nutrition as on

src, out = sys.argv[1], sys.argv[2]; per = int(sys.argv[3]) if len(sys.argv) > 3 else 40
con = lp.Conn(); lp.ob.load_refused(con)
R = {r["ean"]: r for r in (json.loads(l) for l in gzip.open(src, "rt", encoding="utf-8"))}
E = list(R)
P = {}
for i in range(0, len(E), 1000):
    for e, n, b, q, ni, nn, st in con.execute("""SELECT p.ean, p.name, p.brand, p.quantity, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition), coalesce((SELECT n_stores FROM cpdb.price_summary s WHERE s.ean = p.ean), 0)
          FROM cpdb.products p JOIN cpdb.product_flags g USING (ean) WHERE p.ean = ANY(%s) AND g.domain IN ('food','supplement')""", (E[i:i + 1000],)).fetchall():
        P[e] = (n or "", b, q, ni, nn, st)
want, no = [], {}
for e, r in R.items():
    if e not in P or not P[e][4]:
        continue
    w = on.wrong_product(r, P[e][0], P[e][1])
    if w:
        no[w] = no.get(w, 0) + 1; continue
    want.append(e)
shop = {}
for i in range(0, len(want), 1000):
    for e, us in con.execute("""SELECT ean, (array_agg(image_url ORDER BY length(result->>'ocr_text') DESC))[1:2] FROM cpdb.label_reads l WHERE ean = ANY(%s) AND result->>'ocr_text' ~* %s
          AND result->>'gate' IS DISTINCT FROM 'shared_image' AND image_url !~ 'openfoodfacts' AND NOT EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean = l.ean AND l.image_url = ANY(v.image_urls)) GROUP BY 1""", (want[i:i + 1000], lp.NUT + "|" + lp.ING)).fetchall():
        shop[e] = us
for i in range(0, len(want), 1000):
    for e, links in con.execute("SELECT ean, array_remove(array[img1,img2,img3], NULL) FROM cpdb.products WHERE ean = ANY(%s)", (want[i:i + 1000],)).fetchall():
        for x in links:
            lp.KIN.setdefault((e, lp.pic_id(x)), []).append(x)
jobs = []
for e in want:
    ph = R[e].get("photos") or {}
    us = [(u, "shop") for u in shop.get(e, [])] + [(ph[k + "_aws"], "off") for k in ("nutrition", "ingredients") if k + "_aws" in ph and (k == "nutrition" or P[e][3])]
    if us:
        jobs.append((e, us))
jobs.sort(key=lambda j: (-P[j[0]][5], j[0]))
print("OFFP want", len(want), "refused", no, "with shop label photo", len(shop), "jobs", len(jobs), flush=True)


def grab(j):
    r = []
    for u, w in j[1]:
        if w == "shop":
            r.append((u, w, lp.get(u, j[0]))); continue
        im = lp.get(u[0])
        r.append((u[0], w, im.rotate(-u[1], expand=True) if im is not None and u[1] % 360 else im))
    return r


with cf.ThreadPoolExecutor(6) as ex:
    got = list(ex.map(grab, jobs))
b, batch, pics, n = 0, [], 0, 0
for (e, _), ims in zip(jobs, got):
    ims = [x for x in ims if x[2] is not None]
    if not ims:
        continue
    os.makedirs(f"{out}/{b:03d}", exist_ok=True); files = []
    for k, (u, w, im) in enumerate(ims):
        im.thumbnail((1300, 1300)); fn = f"{len(batch):02d}_{e}_{k}.jpg"; im.save(f"{out}/{b:03d}/{fn}", quality=78); files.append([fn, u]); pics += 1
    nm, br, q, ni, nn, st = P[e]
    batch.append(dict(ean=e, name=nm, brand=br, quantity=q, off_name=R[e].get("name"), need=[x for x, y in (("ingredients", ni), ("nutrition", nn)) if y], stores=st, files=files)); n += 1
    if len(batch) == per:
        json.dump(batch, open(f"{out}/{b:03d}/list.json", "w"), ensure_ascii=False, indent=0); b += 1; batch = []
if batch:
    json.dump(batch, open(f"{out}/{b:03d}/list.json", "w"), ensure_ascii=False, indent=0); b += 1
why = {}
for g in got:
    for u, w, im in g:
        if im is None:
            why[(u.split("/")[2], lp.ob.FETCH_WHY.get(u) or "?")] = why.get((u.split("/")[2], lp.ob.FETCH_WHY.get(u) or "?"), 0) + 1
print("OFFP packed", n, "pictures", pics, "batches", b, "missed", sorted(why.items(), key=lambda t: -t[1])[:12], flush=True)
