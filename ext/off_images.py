"""Fill missing product pictures from Open Food Facts by barcode (open data, CC-BY-SA, linked not copied).
Polite: honest user agent, 1 request/s, stop on 403/429. Only touches products with NO image at all.
Usage: python off_images.py [max=5000]"""
import os, sys, time, requests, psycopg
MAXP = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
UA = {"User-Agent": "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"}
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
rows = con.execute("""select ean from cpdb.products where ean ~ '^\\d{8,14}$'
    and img1 is null and img2 is null and img3 is null and img_r2 is null
    order by (nutrition is not null) desc, n_sources desc, ean limit %s""", (MAXP,)).fetchall()
hit = miss = 0
for (ean,) in rows:
    try:
        r = requests.get(f"https://world.openfoodfacts.org/api/v2/product/{ean}.json",
                         params={"fields": "image_front_url,image_url,image_front_small_url"}, headers=UA, timeout=20)
    except requests.RequestException:
        time.sleep(2); continue
    if r.status_code in (403, 429):
        print("stop", r.status_code, flush=True); break
    if r.status_code == 200:
        p = (r.json() or {}).get("product") or {}
        url = p.get("image_front_url") or p.get("image_url")
        if url:
            con.execute("update cpdb.products set img1=%s, updated_at=now() where ean=%s and img1 is null", (url, ean)); hit += 1
        else:
            miss += 1
    else:
        miss += 1
    time.sleep(1.0)
print({"checked": hit + miss, "filled": hit, "no_image_at_off": miss}, flush=True)
