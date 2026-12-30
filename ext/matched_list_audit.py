"""Lists that reached a product through page matching before 2026-12-30 were stored as found. Which would fail today's gate?
  python ext/matched_list_audit.py [--apply]   (--apply: replace by the gated text, or take the list back; every change logged)"""
import collections, os, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listing_ingredients_job import extract, similar
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); st = collections.Counter(); shown = collections.Counter()
rows = con.execute("""SELECT DISTINCT ON (p.ean) p.ean, p.name, p.ingredients, l.source, f.domain FROM cpdb.listings l JOIN cpdb.products p USING(ean) LEFT JOIN cpdb.product_flags f USING(ean)
  WHERE l.specs->>'matched_by' IN ('name_match_all','brand_match') AND length(l.specs->>'ingredients_text')>=15 AND left(p.ingredients,2000)=left(l.specs->>'ingredients_text',2000)
  AND NOT EXISTS (SELECT 1 FROM cpdb.ingredients_fill_log g WHERE g.ean=p.ean AND g.new_ingredients=p.ingredients) ORDER BY p.ean""").fetchall()
for ean, name, ing, src, dom in rows:
    got, why = extract("Ingredientes: " + " ".join(ing.split()).strip(" .:") + ".")
    k = "ok" if got and similar(got, ing) > .95 else "shorter" if got else why; st[f"{dom}:{k}"] += 1; shown[k] += 1
    if shown[k] <= (3 if k == "ok" else 14):
        print("ML", k, src, ean, (name or "")[:50], "|", ing[:330].replace("\n", " "), "||", (got or "")[-60:], flush=True)
    if "--apply" in sys.argv and k != "ok":
        con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients=%s", (got, ean, ing))
        con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,%s)", (ean, ing, got, src, "revert:matched_ungated" if not got else "matched_regated"))
print("ML total", len(rows), dict(st))
