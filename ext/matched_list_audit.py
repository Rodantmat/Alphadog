"""Lists that reached a product through page matching before 2026-12-30 were stored as found. Which would fail today's gate?
  python ext/matched_list_audit.py [--apply]   (--apply: replace by the gated text, or take the list back; every change logged)"""
import collections, os, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listing_ingredients_job import extract, similar
import re
JUNK = re.compile(r"(?i)materiales habituales|pued[ea]n? (contener una|contener bases|incluir)|suelen|familias generales|no alimenticio|ver m[aá]s|no aplica|seg[uú]n el uso|cerdas|pesta[nñ]as postizas|entre otros|\bver imagen|preparaci[oó]n|aclaraci[oó]n|registro|cucharad|\btazas?\b|procuramos|presentaci[oó]n|recomendad|modo de|\.\.\.|&#")


def keep(ing, why):
    """The gate was made for foods; long pet-food and cosmetics lists fail it although they are lists. Those stay when nothing but a list is in them."""
    items = [x for x in re.split(r"[,;]", ing) if x.strip()]
    return why in ("prose", "long_item", "brackets", "sentence_inside", "label_prefix") and len(items) >= 8 and not JUNK.search(ing) and len(ing) / len(items) < 45


con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); st = collections.Counter(); shown = collections.Counter()
from shared_values import JUNK as NOT_LIST, key, shelf_texts
shelf = shelf_texts(con.execute("SELECT source, specs->>'ingredients_text', coalesce(specs->>'matched_line', name) FROM cpdb.listings WHERE length(specs->>'ingredients_text')>=15").fetchall())
print("ML shelf texts", len(shelf), collections.Counter(s for s, _ in shelf).most_common(12))
rows = con.execute("""SELECT DISTINCT ON (p.ean) p.ean, p.name, p.ingredients, l.source, f.domain FROM cpdb.listings l JOIN cpdb.products p USING(ean) LEFT JOIN cpdb.product_flags f USING(ean)
  WHERE l.specs->>'matched_by' IN ('name_match_all','brand_match') AND length(l.specs->>'ingredients_text')>=15 AND left(p.ingredients,2000)=left(l.specs->>'ingredients_text',2000)
  AND NOT EXISTS (SELECT 1 FROM cpdb.ingredients_fill_log g WHERE g.ean=p.ean AND g.new_ingredients=p.ingredients) ORDER BY p.ean""").fetchall()
for ean, name, ing, src, dom in rows:
    got, why = extract("Ingredientes: " + " ".join(ing.split()).strip(" .:") + ".")
    k = "ok" if got and similar(got, ing) > .95 else "shorter" if got else "kept" if keep(ing, why) else why
    if (src, key(ing)) in shelf or NOT_LIST.search(ing):
        got, k = None, "shelf"
    st[f"{dom}:{k}"] += 1; shown[k] += 1
    if (dom == "food" and k != "ok" and shown[k] <= 60) or k == "kept" and shown[k] % 6 == 0 or k == "shelf" and shown[k] % 9 == 0:
        print("ML", k, src, ean, (name or "")[:50], "|", ing[:330].replace("\n", " "), "||", (got or "")[-60:], flush=True)
    if "--apply" in sys.argv and k not in ("ok", "kept"):
        con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients=%s", (got, ean, ing))
        con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,%s)", (ean, ing, got, src, "revert:matched_ungated" if not got else "matched_regated"))
print("ML total", len(rows), dict(st))
