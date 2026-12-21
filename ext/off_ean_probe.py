"""Probe: how many of our food products lacking nutrition exist on Open Food Facts by barcode (count only, no writes).
Usage: python off_ean_probe.py <n>   Env: DATABASE_URL.  Polite: 1 request per 0.7 s, identifying User-Agent."""
import json, os, sys, time
import psycopg, requests

N = int(sys.argv[1]) if len(sys.argv) > 1 else 200
UA = "colombia-product-db/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
con = psycopg.connect(os.environ["DATABASE_URL"]); cur = con.cursor()
cur.execute("""SELECT ean FROM cpdb.products WHERE left(ean,3)='770' AND (nutrition IS NULL OR nutrition='{}'::jsonb)
               AND category ~* '(aliment|bebida|supermerc|despensa|snack|lacteo|lácteo|galleta|dulce|cereal|cafe|café|jugo|gaseosa|pasta|enlatado)'
               ORDER BY random() LIMIT %s""", (N,))
eans = [r[0] for r in cur.fetchall()]
S = requests.Session(); S.headers["User-Agent"] = UA
found = nut = ing = 0
for e in eans:
    try:
        r = S.get(f"https://world.openfoodfacts.org/api/v2/product/{e}.json", params={"fields": "code,nutriments,ingredients_text"}, timeout=25)
        time.sleep(0.7)
        if r.status_code != 200:
            continue
        j = r.json()
        if j.get("status") != 1:
            continue
        p = j.get("product") or {}
        found += 1
        n = p.get("nutriments") or {}
        if n.get("energy-kcal_100g") is not None or n.get("proteins_100g") is not None:
            nut += 1
        if len((p.get("ingredients_text") or "").strip()) > 15:
            ing += 1
    except (requests.RequestException, ValueError):
        continue
print(json.dumps({"probed": len(eans), "on_off": found, "with_nutriments": nut, "with_ingredients": ing}))
