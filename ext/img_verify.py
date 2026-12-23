"""One-off check of removed pictures: fetch each blocklisted image once, make numbered contact sheets + index.tsv.
Hosts that refuse (401/403/429/451) are skipped for the rest of the run. Read-only on the database."""
import io, os, concurrent.futures as cf
import psycopg, requests
from PIL import Image, ImageDraw

SQL = """
WITH u AS (
  SELECT DISTINCT replace(x,'{width}','800') u FROM (
    SELECT unnest(array[img1,img2,img3]) x FROM cpdb.img_bak_dq_1223
    UNION ALL SELECT unnest(images) FROM cpdb.listings) s WHERE x IS NOT NULL),
k AS (SELECT DISTINCT ON (j.key) j.key, u.u url, j.n_products, j.reason FROM u JOIN cpdb.junk_images j ON j.key = cpdb.img_key(u.u)
      ORDER BY j.key, length(u.u)),
b AS (SELECT DISTINCT cpdb.img_key(replace(x,'{width}','800')) key, b.ean FROM cpdb.img_bak_dq_1223 b, unnest(array[img1,img2,img3]) x WHERE x IS NOT NULL),
a AS (SELECT b.key, count(*) affected, count(*) FILTER (WHERE p.img1 IS NULL) lost, (array_agg(p.name ORDER BY md5(p.ean)))[1:6] names
      FROM b JOIN cpdb.junk_images j USING (key) JOIN cpdb.products p USING (ean) GROUP BY b.key)
SELECT k.key, k.url, k.n_products, coalesce(a.affected,0), coalesce(a.lost,0), a.names
FROM k LEFT JOIN a USING (key) ORDER BY coalesce(a.lost,0) DESC, k.n_products DESC NULLS LAST, k.key
"""
S = requests.Session()
S.headers["User-Agent"] = "colombia-product-db/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
REFUSED = set()


def fetch(row):
    url = row[1]
    host = url.split("/")[2]
    if host in REFUSED:
        return None, "host_refused"
    try:
        r = S.get(url, timeout=15)
        if r.status_code in (401, 403, 429, 451):
            REFUSED.add(host)
            return None, str(r.status_code)
        if r.status_code != 200:
            return None, str(r.status_code)
        im = Image.open(io.BytesIO(r.content))
        size = im.size
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        t = bg.convert("RGB")
        t.thumbnail((156, 156))
        return (t, size), "ok"
    except Exception as e:
        return None, type(e).__name__


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        rows = con.execute(SQL).fetchall()
    print("keys with a url:", len(rows), flush=True)
    os.makedirs("iv", exist_ok=True)
    ok = []
    with cf.ThreadPoolExecutor(8) as ex, open("iv/index.tsv", "w") as f:
        for n, (row, (res, st)) in enumerate(zip(rows, ex.map(fetch, rows))):
            key, url, np_, aff, lost, names = row
            size = "%dx%d" % res[1] if res else ""
            f.write("\t".join([str(n), st, size, str(np_), str(aff), str(lost), url,
                               " | ".join((x or "").replace("\t", " ")[:60] for x in (names or []))]) + "\n")
            if res:
                ok.append((n, res[0]))
    for s in range(0, len(ok), 80):
        sheet = Image.new("RGB", (1600, 1376), (120, 120, 120))
        d = ImageDraw.Draw(sheet)
        for i, (n, t) in enumerate(ok[s:s + 80]):
            x, y = i % 10 * 160, i // 10 * 172
            d.rectangle([x + 1, y + 1, x + 158, y + 170], fill=(255, 255, 255))
            sheet.paste(t, (x + 2 + (156 - t.width) // 2, y + 14 + (156 - t.height) // 2))
            d.rectangle([x + 1, y + 1, x + 40, y + 13], fill=(0, 0, 0))
            d.text((x + 4, y + 2), str(n), fill=(255, 255, 0))
        sheet.save("iv/sheet_%02d.jpg" % (s // 80), quality=82)
    print("fetched", len(ok), "refused hosts", sorted(REFUSED))


main()
