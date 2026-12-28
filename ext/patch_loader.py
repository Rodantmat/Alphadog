"""Make the shared loader (repo colombia-product-db, not writable from here) touch only products whose listings are new.
Until 2026-12-28 every load rebuilt all 191,000 products and re-read every store text: 12 minutes per load, blocking the readers.
Usage: python patch_loader.py <path to load.py>"""
import ast, os, sys
HOURS = int(os.environ.get('LOAD_HOURS', '8'))
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
# this load, anything another load left behind in the last 8 hours, and any barcode still missing from the catalog
RECENT = ("ean IN (SELECT ean FROM cpdb.listings WHERE crawled_at > now() - interval '%d hours' UNION " % HOURS +
          "SELECT x.ean FROM cpdb.listings x WHERE NOT EXISTS (SELECT 1 FROM cpdb.products y WHERE y.ean = x.ean))")
pairs = [
    ("SELECT * FROM cpdb.listings WHERE cpdb.gtin_ok(ean)\n), best AS", f"SELECT * FROM cpdb.listings WHERE {RECENT} AND cpdb.gtin_ok(ean)\n), best AS"),
    ("FROM cpdb.listings WHERE ean IS NOT NULL AND cpdb.gtin_ok(ean)),\ns AS (SELECT DISTINCT ON (ean) ean, ing FROM c WHERE length",
     f"FROM cpdb.listings WHERE {RECENT} AND ean IN (SELECT ean FROM cpdb.products WHERE ingredients IS NULL) AND cpdb.gtin_ok(ean)),\ns AS (SELECT DISTINCT ON (ean) ean, ing FROM c WHERE length"),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
# Read and compute first (minutes, no locks), then write only the rows that change (seconds). Before, every reader waited for the whole read.
a, b = "INSERT INTO cpdb.products (ean, name, brand, category, img1, img2, img3, n_sources, updated_at)\nSELECT b.ean, b.name, b.brand, b.category, i.urls[1], i.urls[2], i.urls[3], n.n, now()\n", "JOIN nsrc n USING (ean)\nON CONFLICT"
assert s.count(a) == 1 and s.count(b) == 1 and s.count('REBUILD = """\nWITH l AS (') == 1
s = s.replace('REBUILD = """\nWITH l AS (', 'REBUILD = """\nCREATE TEMP TABLE rb ON COMMIT DROP AS WITH l AS (')
s = s.replace(a, "SELECT b.ean, b.name, b.brand, b.category, i.urls[1] img1, i.urls[2] img2, i.urls[3] img3, n.n n_sources\n")
s = s.replace(b, """JOIN nsrc n USING (ean);
INSERT INTO cpdb.products (ean, name, brand, category, img1, img2, img3, n_sources, updated_at)
SELECT rb.*, now() FROM rb LEFT JOIN cpdb.products p USING (ean)
WHERE p.ean IS NULL OR (p.name, p.brand, p.category, p.n_sources) IS DISTINCT FROM (rb.name, rb.brand, rb.category, rb.n_sources)
   OR (rb.img1 IS NOT NULL AND p.img1 IS DISTINCT FROM rb.img1) OR (rb.img2 IS NOT NULL AND p.img2 IS DISTINCT FROM rb.img2) OR (rb.img3 IS NOT NULL AND p.img3 IS DISTINCT FROM rb.img3)
ORDER BY rb.ean
ON CONFLICT""")
# The loader copied the first text after "Ingredientes:" unchecked (recipes, adverts, lists cut mid-phrase). listing_ingredients_job.py
# reads the same fields with checks, so the unchecked copy is off.
a = "WHERE length(coalesce(ing,''))>15"
assert s.count(a) == 1
s = s.replace(a, "WHERE false AND length(coalesce(ing,''))>15")
ast.parse(s); open(p, "w", encoding="utf-8").write(s)
print("loader patched: only products with new listings")
