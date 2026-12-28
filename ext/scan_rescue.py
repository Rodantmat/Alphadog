"""Fast lane: every product a user scanned that still lacks data (cpdb.scan_misses) gets ALL its photos read now, instead of
waiting in the general queues. Same reader and same gates as ocr_second.py. A photo is read once per reader version.
Usage: python scan_rescue.py [max_products=60]     Env: DATABASE_URL"""
import json, os, sys
MAXN = int(sys.argv[1]) if len(sys.argv) > 1 else 60
sys.argv = [sys.argv[0], "0", "1", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg  # noqa: E402
import ocr_second as s  # noqa: E402
ob = s.ob

SQL = """
select p.ean, p.name, f.domain, p.ingredients is null, f.domain in ('food','supplement','pet') and cpdb.nut_missing(p.nutrition),
  array(select distinct u from (
     select unnest(l.images) u from cpdb.listings l where l.ean = p.ean
     union all select unnest(array[p.img1, p.img2, p.img3])
     union all select li.url from cpdb.label_images li where li.ean = p.ean) x
   where coalesce(u,'') ~ '^https?://' and not exists (select 1 from cpdb.label_reads r where r.ean = p.ean and r.image_url = u
         and (r.result->'v6' ? 'rv' or r.result->>'barcode_mismatch' = 'true')))
from cpdb.scan_misses m join cpdb.products p using (ean) left join cpdb.product_flags f using (ean)
where p.ingredients is null or (f.domain in ('food','supplement','pet') and cpdb.nut_missing(p.nutrition))
order by m.last_seen desc limit %s"""


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ob.load_refused(con)
    cur = con.cursor()
    cur.execute(ob.NUT_MISSING_SQL)
    ob.build_vocab(cur)
    cur.execute(SQL, (MAXN,))
    rows = cur.fetchall()
    bad = ob.bad_images(cur, [(r[0], u) for r in rows for u in r[5]])
    jobs = [(e, n, d, i, t, [[u, True, True] for u in us if (e, u) not in bad][:30]) for e, n, d, i, t, us in rows]
    print("RESCUE", json.dumps({"scanned_without_data": len(rows), "photos": sum(len(j[5]) for j in jobs)}), flush=True)
    if not any(j[5] for j in jobs):
        return
    with ob.pool() as ex:
        for ean, out in ex.map(s.read, jobs):
            got = {"ean": ean, "photos": len(out), "ing": None, "table": None}
            for url, v, ing, nut in out:
                if ing or nut:
                    js = json.dumps(nut, ensure_ascii=False) if nut else None
                    cur.execute("""update cpdb.products set ingredients = coalesce(ingredients, %s),
                        nutrition = case when cpdb.nut_missing(nutrition) and (nutrition is null or nutrition->>'quality' = 'suspect' or not cpdb.nut_missing(%s::jsonb))
                                         then coalesce(%s::jsonb, nutrition) else nutrition end, updated_at = now() where ean = %s""", (ing, js, js, ean))
                    got["ing"], got["table"] = got["ing"] or ing, got["table"] or (nut and nut["per_100"])
                if v.get("error") != "download":
                    cur.execute("""insert into cpdb.label_reads (ean, image_url, model, result) values (%s,%s,%s,jsonb_build_object('v6', %s::jsonb))
                        on conflict (ean, image_url) do update set result = cpdb.label_reads.result || excluded.result""",
                                (ean, url, ob.MODEL, json.dumps(v, ensure_ascii=False).replace("\\u0000", "")))
            print("  ", json.dumps(got, ensure_ascii=False)[:600], flush=True)
    cur.execute("""update cpdb.scan_misses m set status = 'resolved' from cpdb.products p left join cpdb.product_flags f using (ean)
                   where p.ean = m.ean and p.ingredients is not null and (coalesce(f.domain,'') <> 'food' or not cpdb.nut_missing(p.nutrition))""")
    print("now complete:", cur.rowcount, flush=True)


if __name__ == "__main__":
    main()
