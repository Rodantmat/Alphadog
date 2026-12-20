"""Regression check for the label reader: re-read N images whose earlier read gave a TRUSTED nutrition table
(ocr products not tagged suspect) with the current ext/ocr_reader.py + strict checks, and compare per-100 values.
Read-only: prints a report, writes nothing to the database.   Usage: python ocr_regress.py <N>   Env: DATABASE_URL"""
import json, os, sys
N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
sys.argv = [sys.argv[0], "0", "1", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg  # noqa: E402
import ocr_batch as ob  # noqa: E402
import importlib  # noqa: E402
ocr_reader = importlib.import_module(os.environ.get("READER", "ocr_reader_v2"))  # candidate under test (READER=ocr_reader for baseline)
print("READER", ocr_reader.__name__)

con = psycopg.connect(os.environ["DATABASE_URL"])
rows = con.execute("""
  SELECT DISTINCT ON (p.ean) p.ean, r.image_url, p.nutrition->'per_100'
  FROM cpdb.products p JOIN cpdb.label_reads r USING (ean)
  WHERE p.nutrition->>'source' LIKE 'ocr%%' AND coalesce(p.nutrition->>'quality','') <> 'suspect'
    AND jsonb_typeof(r.result->'nutrition_per_100') = 'object' AND NOT (r.result ? 'nutrition_rejected')
  ORDER BY p.ean, r.read_at DESC LIMIT %s""", (N * 3,)).fetchall()
import random  # noqa: E402
random.seed(7)
random.shuffle(rows)
rows = rows[:N]
keys = ["energy_kcal", "fat_g", "saturated_fat_g", "carbohydrates_g", "sugars_g", "fiber_g", "protein_g", "sodium_mg"]
stats = dict(images=0, download_fail=0, new_accepted=0, new_rejected=0, fields=0, same=0, changed=0, lost=0)
reasons = {}
examples = []
for ean, url, old in rows:
    b = ob.fetch(url)
    if b is None:
        stats["download_fail"] += 1
        continue
    stats["images"] += 1
    r = ocr_reader.parse_image(b)
    ok = ob.plausible_rec(r)
    if not ok:
        stats["new_rejected"] += 1
        why = r.get("nutrition_rejected_reason") or ("no_table" if not r.get("nutrition_per_100") else "plausible")
        reasons[why] = reasons.get(why, 0) + 1
        print("REJECTED", ean, why, json.dumps(r.get("nutrition_per_100")), json.dumps(r.get("nutrition_per_serving")),
              r.get("serving_g"), r.get("rapid_engine"), url)
    else:
        stats["new_accepted"] += 1
    new = r.get("nutrition_per_100") or {}
    for k in keys:
        if old.get(k) is None:
            continue
        stats["fields"] += 1
        nv = new.get(k) if ok else None
        if nv is None:
            stats["lost"] += 1
        elif abs(float(nv) - float(old[k])) <= max(0.05 * abs(float(old[k])), 0.05):
            stats["same"] += 1
        else:
            stats["changed"] += 1
            if len(examples) < 25:
                examples.append((ean, k, old[k], nv, url))
print("STATS", json.dumps(stats))
print("REJECT_REASONS", json.dumps(reasons))
for e in examples:
    print("CHANGED", e)
