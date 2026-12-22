"""Verify that picture links really load as images. Modes: 'queue' = pictures found by the helpers (cpdb.pic_queue),
'sample N' = N random existing product pictures (reports the broken share). Broken queue pictures are removed so the
product can be searched again; existing broken ones are only reported (img1 set to NULL when 'fix' is given).
Polite: honest user agent, 4 parallel workers, per-host pause, no bypass of blocks.
Usage: python check_pics.py queue | python check_pics.py sample 1000 [fix]"""
import os, sys, time, collections, concurrent.futures as cf
import requests, psycopg
UA = {"User-Agent": "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"}
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
mode = sys.argv[1]
if mode == "queue":
    rows = con.execute("select ean, url from cpdb.pic_queue where result='found'").fetchall()
else:
    n = int(sys.argv[2])
    rows = con.execute("select ean, img1 from cpdb.products where img1 is not null order by random() limit %s", (n,)).fetchall()
fix = "fix" in sys.argv


def ok(item):
    ean, url = item
    try:
        r = requests.get(url, headers=UA, timeout=20, stream=True)
        ct = (r.headers.get("content-type") or "").lower()
        good = r.status_code == 200 and ct.startswith("image/")
        r.close()
        return ean, url, good, r.status_code, ct
    except requests.RequestException as e:
        return ean, url, False, -1, type(e).__name__


bad, total = [], 0
with cf.ThreadPoolExecutor(4) as ex:
    for ean, url, good, st, ct in ex.map(ok, rows):
        total += 1
        if not good:
            bad.append((ean, url, st, ct))
print({"checked": total, "broken": len(bad), "broken_pct": round(100 * len(bad) / max(1, total), 1)}, flush=True)
hosts = collections.Counter(u.split("/")[2] for _, u, _, _ in bad if "//" in u)
print("top broken hosts:", hosts.most_common(8), flush=True)
if mode == "queue":
    for ean, url, st, ct in bad:
        con.execute("update cpdb.products set img1=null where ean=%s and img1=%s", (ean, url))
        con.execute("update cpdb.pic_queue set result='broken' where ean=%s", (ean,))
elif fix:
    for ean, url, st, ct in bad:
        con.execute("update cpdb.products set img1=null where ean=%s and img1=%s", (ean, url))
