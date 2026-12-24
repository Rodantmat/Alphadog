"""Find a front-of-pack picture for products that have no usable picture, with Serper (Google Images, owner's free credits).
One query per product. Strict match: the barcode is in the image or page address, or the title has EVERY word of the product
name and the same size (a wrong picture is worse than none). Hits are only candidates (cpdb.pic_candidates, source
'serper'); 'barcode_pics.py apply' downloads, checks and applies them. Colombian barcodes go first.
Usage: python product_pics.py [max=400]"""
import os, sys, time, psycopg
from urllib.parse import urlsplit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv, sys.argv = sys.argv, [sys.argv[0], os.devnull]   # api_image_search reads argv when imported
import api_image_search as A
sys.argv = _argv
import barcode_pics as B

CAP = 2300   # lifetime Serper calls shared with api_image_search (2,500 free, keep a margin)


def strict(ean, name, title, img, page, w, h):
    if urlsplit(img or "").hostname in B.REFUSED or not A.keep(ean, name, title, img, page, w, h):
        return False
    if ean in img or ean in (page or ""):
        return True
    size = A.sizes(name)
    return bool(size & A.sizes(title)) and A.words(name) <= A.words(title)


def main():
    maxp = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    con = B.db(); q = con.execute
    q("create table if not exists cpdb.pic_search_log (ean text primary key, searched_at timestamptz default now(), found boolean)")
    used = q("select count(*) from cpdb.img_search_log where provider='serper'").fetchone()[0] + \
           q("select count(*) from cpdb.pic_search_log").fetchone()[0]
    budget = max(0, min(maxp, CAP - used))
    print("serper used", used, "this run", budget, flush=True)
    key = os.environ.get("SERPER_API_KEY")
    if not key or not budget:
        print("nothing to do"); return
    rows = q(f"""select p.ean, p.name, coalesce(p.brand,'') from cpdb.products p where {B.MISSING} and length(coalesce(p.name,''))>=6
        and p.ean !~ '^2' and not exists (select 1 from cpdb.pic_search_log s where s.ean=p.ean)
        and not exists (select 1 from cpdb.pic_candidates c where c.ean=p.ean and c.status in ('new','ok'))
        order by (p.ean ~ '^77[01]') desc, (p.nutrition is not null) desc, p.n_sources desc, p.ean limit %s""", (budget,)).fetchall()
    hit = done = 0
    for ean, name, brand in rows:
        res, st = A.call("serper", key, f"{name} {brand}".strip())
        if st != 200:
            print("stop", st, flush=True); break
        imgs = [i for t, i, pg, w, h in res or [] if strict(ean, name, t or "", i or "", pg or "", w, h)][:3]
        for rank, img in enumerate(imgs):
            q("insert into cpdb.pic_candidates (ean,url,source,rank) values (%s,%s,'serper',%s) on conflict do nothing", (ean, img, rank))
        hit += bool(imgs)
        q("insert into cpdb.pic_search_log (ean, found) values (%s,%s) on conflict do nothing", (ean, bool(imgs)))
        done += 1
        time.sleep(0.3)
    print({"searched": done, "with_candidate": hit}, flush=True)


if __name__ == "__main__":
    main()
