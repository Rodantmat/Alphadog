"""Calibrate the Worker's JS label parser (app/src/labelparse.js, text path) against label reads the crawler OCR already accepted.
Usage: python calibrate_labelparse.py [N=2500]. Prints coverage and per-key agreement; never writes to the DB."""
import json, os, subprocess, sys, collections
import psycopg
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
cur = con.cursor()
cur.execute("""SELECT ean||'|'||left(md5(image_url),6), result->>'ocr_text', result->'nutrition_per_100', result->'nutrition_per_serving', result->>'ingredients'
  FROM cpdb.label_reads WHERE result ? 'ocr_text' AND result ? 'nutrition_per_100' AND coalesce(result->>'nutrition_rejected','') = ''
   AND length(result->>'ocr_text') BETWEEN 120 AND 3000 AND coalesce(result->>'per_100_derived_from_serving','false')='false'
  ORDER BY md5(ean||image_url) LIMIT %s""", (N,))
rows = cur.fetchall()
print("rows", len(rows))
jobs = [{"id": r[0], "text": r[1]} for r in rows]
p = subprocess.run(["node", os.path.join(os.path.dirname(__file__), "app/tools/parse_cli.mjs")], input=json.dumps(jobs), capture_output=True, text=True, timeout=600)
if p.returncode:
    print(p.stderr[:2000]); sys.exit(1)
res = {x["id"]: x for x in json.loads(p.stdout)}
cov = agree = total = 0
prod_keys = prod_ok = tbl_all_ok = tbl_n = 0
per_key = collections.defaultdict(lambda: [0, 0])
bad = []
ing_ok = ing_n = 0
for (rid, txt, truth, tps, ing) in rows:
    r = res[rid].get("result") or {}
    nut = (r.get("nutrition") or {})
    got = nut.get("per_100") or {}
    if got:
        cov += 1
        shared = [k for k in (truth or {}) if k in got and isinstance(truth[k], (int, float)) and not k.startswith('_')]
        ok = [k for k in shared if abs(got[k] - truth[k]) <= max(0.02 * abs(truth[k]), 0.15)]
        prod_keys += len(shared); prod_ok += len(ok)
        if shared:
            tbl_n += 1; tbl_all_ok += (len(ok) == len(shared))
    for k, v in (truth or {}).items():
        if not isinstance(v, (int, float)) or k.startswith("_") or k in ("energy_estimated", "decimal_repaired"): continue
        total += 1; per_key[k][1] += 1
        g = got.get(k)
        if g is not None and abs(g - v) <= max(0.02 * abs(v), 0.15):
            agree += 1; per_key[k][0] += 1
        elif got and len(bad) < 12: bad.append((rid, k, v, g))
    if ing:
        ing_n += 1
        if r.get("ingredients") and r["ingredients"][:25].lower().replace(" ", "") == ing[:25].lower().replace(" ", ""): ing_ok += 1
print(f"coverage {cov}/{len(rows)} = {cov/max(len(rows),1):.1%}; key agreement {agree}/{total} = {agree/max(total,1):.1%}; ingredients start-match {ing_ok}/{ing_n}")
for k, (a, t) in sorted(per_key.items(), key=lambda x: -x[1][1])[:14]: print(f"  {k}: {a}/{t} = {a/t:.0%}")
print(f"PRECISION when a table is produced: keys {prod_ok}/{prod_keys} = {prod_ok/max(prod_keys,1):.1%}; tables fully right {tbl_all_ok}/{tbl_n} = {tbl_all_ok/max(tbl_n,1):.1%}")
print("sample disagreements (rid, key, truth, got):")
for b in bad: print("  ", b)
