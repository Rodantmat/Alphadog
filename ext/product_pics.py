"""Find a front-of-pack picture for products that have NO image at all, with Serper (Google Images, owner's free credits).
One query per product, strict match (same filter as api_image_search.keep), linked not copied. Products with a nutrition
table go first. Usage: python product_pics.py [max=400]"""
import os, sys, re, time, requests, psycopg
sys.argv = [sys.argv[0], "/dev/null"] + sys.argv[1:]
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import api_image_search as A

MAXP = int(sys.argv[2]) if len(sys.argv) > 2 else 400
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); q = con.execute
q("create table if not exists cpdb.pic_search_log (ean text primary key, searched_at timestamptz default now(), found boolean)")
used = q("select count(*) from cpdb.img_search_log where provider='serper'").fetchone()[0] + \
       q("select count(*) from cpdb.pic_search_log").fetchone()[0]
budget = max(0, min(MAXP, 2300 - used))
print("serper used", used, "this run", budget, flush=True)
key = os.environ.get("SERPER_API_KEY")
if not key or not budget:
    print("nothing to do"); sys.exit(0)
rows = q("""select ean, name, coalesce(brand,'') from cpdb.products p where ean ~ '^\\d{8,14}$' and length(coalesce(name,''))>=6
    and img1 is null and img2 is null and img3 is null and img_r2 is null
    and not exists (select 1 from cpdb.pic_search_log s where s.ean=p.ean)
    order by (nutrition is not null) desc, n_sources desc, ean limit %s""", (budget,)).fetchall()
hit = 0
for ean, name, brand in rows:
    res, st = A.call("serper", key, f"{name} {brand}".strip())
    if st != 200:
        print("stop", st, flush=True); break
    img = next((i for t, i, pg, w, h in res or [] if A.keep(ean, name, t or "", i or "", pg or "", w, h)), None)
    if img:
        q("update cpdb.products set img1=%s, updated_at=now() where ean=%s and img1 is null", (img, ean)); hit += 1
    q("insert into cpdb.pic_search_log (ean, found) values (%s,%s) on conflict do nothing", (ean, bool(img)))
    time.sleep(0.3)
print({"searched": len(rows), "filled": hit}, flush=True)
