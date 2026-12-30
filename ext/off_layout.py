"""Prints the nutrition layout of Colombian records in the current Open Food Facts dump (analysis only)."""
import gzip, json, sys, requests, collections
r = requests.get("https://static.openfoodfacts.org/data/openfoodfacts-products.jsonl.gz", stream=True, timeout=60, headers={"User-Agent": "AlphaDogSalud/1.0 (Colombian product database)"})
c = collections.Counter(); shown = 0
for i, l in enumerate(gzip.GzipFile(fileobj=r.raw)):
    if i > 400000: break
    if b'"en:colombia"' not in l: continue
    p = json.loads(l); n = p.get("nutrition"); old = p.get("nutriments")
    c[("schema", p.get("schema_version"))] += 1
    c[("old", bool(old), "new", bool(n), "agg", bool((n or {}).get("aggregated_set")))] += 1
    if n and shown < 6:
        shown += 1; print("OFFL", p.get("code"), json.dumps(n)[:2500])
print("OFFL total", i, c)
