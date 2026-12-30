"""Applies checked edits to stored ingredient lists: fill (from the same recipe in another size), trim, hide. Every change is logged in cpdb.ingredients_fill_log with the old text,
and is only made while the product still holds the text that was checked. Input: ext/data/<file>.json = [{ean, old, new, source, key}] (old null = must be empty; new null = hide).
Usage: python ing_edit.py <file> [--apply]   Env: DATABASE_URL"""
import collections, json, os, sys
import psycopg
E = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", sys.argv[1] + ".json"))); A = "--apply" in sys.argv
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c = collections.Counter()
for i in range(0, len(E), 500):
    B = E[i:i + 500]; now = dict(con.execute("SELECT ean, ingredients FROM cpdb.products WHERE ean = ANY(%s)", ([e["ean"] for e in B],)).fetchall())
    for e in B:
        if e["ean"] not in now: c["gone"] += 1; continue
        if (now[e["ean"]] or None) != (e["old"] or None): c["changed meanwhile"] += 1; continue
        k = "fill" if not e["old"] else "trim" if e["new"] else "hide"
        if A:
            with con.transaction():
                n = con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NOT DISTINCT FROM %s", (e["new"], e["ean"], now[e["ean"]])).rowcount
                if n: con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) VALUES (%s,%s,%s,%s,%s,now())", (e["ean"], e["old"], e["new"], e["source"], e["key"]))
                k = k if n else "changed meanwhile"
        c[k] += 1
print("EDIT", sys.argv[1], len(E), dict(c), "applied" if A else "dry", flush=True)
