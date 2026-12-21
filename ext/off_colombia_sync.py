"""Colombian products of the Open *Facts dumps vs cpdb: count, load the missing, fill empty ingredients/nutrition.

Usage: python ext/off_colombia_sync.py <dir with off/obf/opf/opff .jsonl.gz made by crawler/off.py (no eans file)> <apply:0|1> <path to cpdb/loader/load.py>
Env: DATABASE_URL.  Prints a JSON report (no secrets).
"""
import gzip, json, os, subprocess, sys, random
import psycopg

d, apply_, loader = sys.argv[1], sys.argv[2] == "1", sys.argv[3]
sys.path.insert(0, os.path.dirname(loader))
from load import gtin_norm, gtin_ok  # noqa

SRC = ["off", "obf", "opf", "opff"]
dump = {}
for s in SRC:
    recs = {}
    with gzip.open(os.path.join(d, s + ".jsonl.gz"), "rt", encoding="utf-8") as f:
        for l in f:
            r = json.loads(l.replace("\\u0000", "").replace("\x00", ""))
            sp = r.get("specs") or {}
            e = (r.get("ean") or "").strip()
            n = gtin_norm(e)
            recs[r["source_sku_id"]] = dict(
                ean=n, valid=bool(n and n.isdigit() and 8 <= len(n) <= 14 and gtin_ok(n)),
                co=bool(sp.get("sold_in_colombia")), p770=e.startswith("770"),
                ing=len((sp.get("ingredients_text") or "").strip()) > 15,
                nut=bool(sp.get("nutriments")), name=r.get("name"), brand=r.get("brand"))
    dump[s] = recs


def snapshot(cur):
    cur.execute("SELECT source, source_sku_id FROM cpdb.listings WHERE source = ANY(%s)", (SRC,))
    lst = {(a, b) for a, b in cur.fetchall()}
    cur.execute("SELECT ean, ingredients IS NOT NULL AND ingredients<>'', nutrition IS NOT NULL AND coalesce(nutrition->'per_100','{}'::jsonb)<>'{}'::jsonb FROM cpdb.products")
    prod = {e: (i, n) for e, i, n in cur.fetchall()}
    return lst, prod


def report(tag, lst, prod):
    out = {}
    tot = dict(found=0, valid_gtin=0, invalid_gtin=0, in_products=0, missing_products=0, missing_listing=0,
               dump_with_ing=0, dump_with_nut=0, prod_ing_empty_but_dump_has=0, prod_nut_empty_but_dump_has=0)
    best = {}
    for s, recs in dump.items():
        o = dict(found=len(recs), co_tag=sum(r["co"] for r in recs.values()), only_770=sum((not r["co"]) and r["p770"] for r in recs.values()),
                 valid_gtin=0, invalid_gtin=0, in_products=0, missing_products=0, missing_listing=0)
        for sku, r in recs.items():
            if (s, sku) not in lst:
                o["missing_listing"] += 1
            if not r["valid"]:
                o["invalid_gtin"] += 1
                continue
            o["valid_gtin"] += 1
            if r["ean"] in prod:
                o["in_products"] += 1
            else:
                o["missing_products"] += 1
            b = best.setdefault(r["ean"], dict(ing=False, nut=False))
            b["ing"] |= r["ing"]; b["nut"] |= r["nut"]
        out[s] = o
    u = len(best)
    in_p = sum(1 for e in best if e in prod)
    ing_gap = sum(1 for e, b in best.items() if e in prod and b["ing"] and not prod[e][0])
    nut_gap = sum(1 for e, b in best.items() if e in prod and b["nut"] and not prod[e][1])
    out["_unique_valid_eans_all_four"] = dict(total=u, in_products=in_p, missing_products=u - in_p,
                                              prod_ing_empty_but_dump_has=ing_gap, prod_nut_empty_but_dump_has=nut_gap)
    print(tag, json.dumps(out, indent=1), flush=True)
    return out, best


with psycopg.connect(os.environ["DATABASE_URL"]) as con:
    cur = con.cursor()
    lst, prod = snapshot(cur)
    cur.execute("SELECT count(*), count(*) FILTER (WHERE ingredients IS NOT NULL AND ingredients<>''), count(*) FILTER (WHERE nutrition IS NOT NULL AND coalesce(nutrition->'per_100','{}'::jsonb)<>'{}'::jsonb) FROM cpdb.products")
    print("BEFORE products/ingredients/nutrition:", cur.fetchone())
    rb, best = report("BEFORE", lst, prod)
    missing = sorted(e for e in best if e not in prod)

if apply_:
    files = [os.path.join(d, s + ".jsonl.gz") for s in SRC]
    subprocess.run([sys.executable, loader] + files, check=True)
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        cur = con.cursor()
        cur.execute("""UPDATE cpdb.products SET ingredients=NULL WHERE ingredients IS NOT NULL AND btrim(ingredients)=''""")
        cur.execute("""
        WITH c AS (SELECT ean, coalesce(specs->>'ingredients_text','') ing FROM cpdb.listings
                   WHERE source IN ('off','obf','opf','opff') AND ean IS NOT NULL AND cpdb.gtin_ok(ean)),
        s AS (SELECT DISTINCT ON (ean) ean, left(btrim(ing),4000) ing FROM c WHERE length(btrim(ing))>15 ORDER BY ean, length(ing) DESC)
        UPDATE cpdb.products p SET ingredients=s.ing, updated_at=now() FROM s WHERE p.ean=s.ean AND p.ingredients IS NULL""")
        print("ingredients filled (extra pass):", cur.rowcount)
        cur.execute("""
        WITH s AS (SELECT DISTINCT ON (ean) ean, specs->'nutriments' n, source AS src FROM cpdb.listings
          WHERE source IN ('off','obf','opf','opff','usda') AND jsonb_typeof(specs->'nutriments')='object' AND specs->'nutriments'<>'{}'::jsonb
            AND ean IS NOT NULL AND cpdb.gtin_ok(ean)
          ORDER BY ean, CASE source WHEN 'off' THEN 1 WHEN 'usda' THEN 2 WHEN 'opff' THEN 3 ELSE 4 END)
        UPDATE cpdb.products p SET nutrition=jsonb_build_object('per_100', s.n, 'source', s.src), updated_at=now()
        FROM s WHERE p.ean=s.ean AND (p.nutrition IS NULL OR coalesce(p.nutrition->'per_100','{}'::jsonb)='{}'::jsonb)""")
        print("nutrition filled (extra pass):", cur.rowcount)
        con.commit()
        lst, prod = snapshot(cur)
        cur.execute("SELECT count(*), count(*) FILTER (WHERE ingredients IS NOT NULL AND ingredients<>''), count(*) FILTER (WHERE nutrition IS NOT NULL AND coalesce(nutrition->'per_100','{}'::jsonb)<>'{}'::jsonb) FROM cpdb.products")
        print("AFTER products/ingredients/nutrition:", cur.fetchone())
        report("AFTER", lst, prod)
        cur.execute("SELECT pg_size_pretty(sum(pg_total_relation_size(oid))) FROM pg_class WHERE relnamespace='cpdb'::regnamespace")
        print("cpdb schema size:", cur.fetchone()[0])
        cur.execute("SELECT count(*) FROM (SELECT ean FROM cpdb.products GROUP BY ean HAVING count(*)>1) x")
        print("duplicate product eans:", cur.fetchone()[0])
        cur.execute("SELECT count(*) FROM (SELECT source, source_sku_id FROM cpdb.listings WHERE source IN ('off','obf','opf','opff') GROUP BY 1,2 HAVING count(*)>1) x")
        print("duplicate off-family listings:", cur.fetchone()[0])
        random.seed(7)
        sample = random.sample(missing, min(10, len(missing))) if missing else []
        print("SPOT CHECK of newly added products:")
        for e in sample:
            cur.execute("SELECT p.ean, p.name, p.brand, p.category, left(p.ingredients,60), p.nutrition->'per_100'->>'energy-kcal_100g', p.img1, p.n_sources FROM cpdb.products p WHERE p.ean=%s", (e,))
            print("  ", cur.fetchone())
