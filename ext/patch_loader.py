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
# The loader copied the first text after "Ingredientes:" unchecked (recipes, adverts, lists cut mid-phrase). listing_ingredients_job.py
# reads the same fields with checks, so the unchecked copy is off.
a = "WHERE length(coalesce(ing,''))>15"
assert s.count(a) == 1
s = s.replace(a, "WHERE false AND length(coalesce(ing,''))>15")
ast.parse(s); open(p, "w", encoding="utf-8").write(s)
print("loader patched: only products with new listings")
