"""One-off: which parser path turned a 'Por 100 g' header into kcal=100? Re-reads a sample of the removed rows."""
import collections, os
import psycopg, requests
import ocr_reader, ocr_reader_live

S = requests.Session()
S.headers["User-Agent"] = "colombia-product-db/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
with psycopg.connect(os.environ["DATABASE_URL"]) as con:
    rows = con.execute("""SELECT DISTINCT ON (md5(b.ean), b.ean) b.ean, r.image_url FROM cpdb.nutrition_bak_dq_1223 b
        JOIN cpdb.label_reads r ON r.ean=b.ean AND (r.result->'nutrition_per_100'->>'energy_kcal')::numeric=100
        WHERE (b.nutrition->'per_100'->>'energy_kcal')::numeric=100 ORDER BY md5(b.ean), b.ean LIMIT 40""").fetchall()
HITS = []


def wrap(mod, fn):
    orig = getattr(mod, fn)

    def w(*a, **k):
        r = orig(*a, **k)
        for d in ([r[0]] if fn == "parse_serving_text" else [r.get("per_100"), r.get("per_serving")]):
            if d and d.get("energy_kcal") == 100:
                HITS.append(mod.__name__ + "." + fn)
        return r
    setattr(mod, fn, w)


for m in (ocr_reader, ocr_reader_live):
    for f in ("parse_inline", "parse_serving_text", "parse_table"):
        wrap(m, f)
tot, refused = collections.Counter(), set()
for ean, url in rows:
    host = url.split("/")[2]
    if host in refused:
        continue
    r = S.get(url, timeout=20)
    if r.status_code != 200:
        if r.status_code in (401, 403, 429, 451):
            refused.add(host)
        tot["download_%d" % r.status_code] += 1
        continue
    HITS.clear()
    out = ocr_reader.parse_image(r.content)
    final = (out.get("nutrition_per_100") or {}).get("energy_kcal")
    print(ean, "final_kcal", final, sorted(set(HITS)), flush=True)
    tot["final100" if final == 100 else "final_not100"] += 1
    for h in set(HITS):
        tot[h] += 1
print("TOTAL", dict(tot))
