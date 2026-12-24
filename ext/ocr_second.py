"""Second reader (PP-OCRv6 small, ext/ocr_block.py) over photos the first reader saw label text on but produced
nothing storable. Fills only empty fields, with the ocr_batch gates unchanged plus ocr_block.strict for ingredients.
Each photo is tried once: the outcome is kept in cpdb.label_reads.result->'v6' (what was stored there can be traced
and undone). Benchmark 2026-12-23 (ext/ocr_bench.py): see commit message.
Usage: python ocr_second.py <shard> <nshards> <max_products> [minutes] [--dry]     Env: DATABASE_URL"""
import concurrent.futures as cf
import json, os, sys, time
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
os.environ.setdefault("ORT_THREADS", "1")   # one core per worker process: 4 workers x 4 ORT threads crawl
ARGS = [a for a in sys.argv[1:] if a != "--dry"]
DRY = "--dry" in sys.argv
sys.argv = [sys.argv[0], "0", "1", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, psycopg  # noqa: E401,E402
import ocr_batch as ob  # noqa: E402
import ocr_block  # noqa: E402
cv2.setNumThreads(1)

SHARD, NSH, MAXP = int(ARGS[0]), int(ARGS[1]), int(ARGS[2])
DEADLINE = time.time() + 60 * float(ARGS[3] if len(ARGS) > 3 else 300)

PICK = r"""
SELECT p.ean, p.name, f.domain, p.ingredients IS NULL, p.nutrition IS NULL OR p.nutrition->>'quality' = 'suspect',
       (array_agg(json_build_array(r.image_url,
          coalesce(r.result->>'ingredients_low_quality' = 'true' OR r.result->>'ocr_text' ~* 'ngredi|composici|composition|\minci\M', false),
          coalesce(f.domain IN ('food','pet','supplement') OR r.result->>'nutrition_rejected' = 'true'
                   OR r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|tabla nutricional', false))
          ORDER BY (r.result->>'ocr_text' ~* 'ngredient') DESC NULLS LAST, r.image_url))[1:6]
FROM cpdb.label_reads r JOIN cpdb.products p USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE r.model = 'ocr-v1' AND r.result->>'gate' IS NULL AND NOT (r.result ? 'error') AND NOT (r.result ? 'v6')
  AND (hashtext(p.ean) & 2147483647) %% %s = %s
  AND ((p.ingredients IS NULL AND (r.result->>'ingredients_low_quality' = 'true'
                                   OR r.result->>'ocr_text' ~* 'ngredi|composici|composition|\minci\M'))
    OR ((p.nutrition IS NULL OR p.nutrition->>'quality' = 'suspect') AND (f.domain IN ('food','pet','supplement')
                                   OR r.result->>'nutrition_rejected' = 'true'
                                   OR r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|tabla nutricional')))
GROUP BY p.ean, p.name, f.domain
ORDER BY bool_or(p.nutrition IS NULL AND f.domain IN ('food','pet','supplement')) DESC NULLS LAST, bool_or(coalesce(r.result->>'ingredients_low_quality', r.result->>'nutrition_rejected') = 'true') DESC, md5(p.ean)
LIMIT %s
"""


def read(job):
    ean, name, dom, need_ing, need_nut, urls = job
    lane, out = ob.lane_for(dom, name), []
    for u, has_ing, has_nut in urls:
        if time.time() > DEADLINE or not (need_ing or need_nut):
            break
        if not ((need_ing and has_ing) or (need_nut and has_nut)):
            continue
        t0, v, ing, nut = time.time(), {}, None, None
        try:
            b = ob.fetch(u)
            a = None if b is None else ocr_block.decode(b)
            if a is None:
                v["error"] = "download"
            else:
                if need_ing and has_ing:
                    cand, crop, _ = ocr_block.read_ingredients(a, "small")
                    if cand:
                        full, conf = cand[0][0], cand[0][1]
                        text = ocr_block.cut_tail(full)
                        if ocr_block.strict(text, crop[0][0] if crop else None, conf, ob.VOCAB, lane) and ob.good_ingredients(text, lane):
                            ing, need_ing = text, False
                            v["ingredients"], v["conf"] = text, round(conf, 3)
                if need_nut and has_nut:
                    r = ocr_block.read_nutrition(a)
                    if r.get("nutrition_per_100") and ob.plausible_rec(r, name):
                        nut = {"per_100": ob.clean_per100(r["nutrition_per_100"], name, r), "per_serving": r.get("nutrition_per_serving"),
                               "serving_size": r.get("serving_size"), "source": "ocr-v6",
                               "derived_from_serving": r.get("per_100_derived_from_serving", False)}
                        need_nut = False
                        v["nutrition"] = nut
        except Exception as e:  # never stop the batch
            v["error"] = str(e)[:200]
        v["secs"] = round(time.time() - t0, 1)
        v["tried"] = [k for k, on in (("ing", has_ing), ("nut", has_nut)) if on]
        out.append((u, v, ing, nut))
    return ean, out


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    cur = con.cursor()
    ob.build_vocab(cur)
    cur.execute(PICK, (NSH, SHARD, MAXP))
    jobs = cur.fetchall()
    print(f"second reader shard {SHARD}/{NSH}: {len(jobs)} products", flush=True)
    stats = {"products": 0, "images": 0, "ing": 0, "nut": 0}
    t0 = time.time()
    with cf.ProcessPoolExecutor(int(os.environ.get("WORKERS", "4"))) as ex:
        for fut in cf.as_completed([ex.submit(read, j) for j in jobs]):
            ean, out = fut.result()
            stats["products"] += bool(out)
            for url, v, ing, nut in out:
                stats["images"] += 1
                stats["ing"] += bool(ing); stats["nut"] += bool(nut)
                if DRY:
                    if ing or nut:
                        print("DRY", ean, (ing or "")[:200], json.dumps(nut and nut["per_100"]), flush=True)
                    continue
                if ing or nut:
                    cur.execute("""UPDATE cpdb.products SET ingredients=coalesce(ingredients, %s),
                        nutrition=CASE WHEN nutrition IS NULL OR nutrition->>'quality' = 'suspect' THEN coalesce(%s::jsonb, nutrition)
                                       ELSE nutrition END, updated_at=now() WHERE ean=%s""",
                                (ing, json.dumps(nut, ensure_ascii=False) if nut else None, ean))
                if v.get("error") != "download":
                    cur.execute("UPDATE cpdb.label_reads SET result = result || jsonb_build_object('v6', %s::jsonb) WHERE ean=%s AND image_url=%s",
                                (json.dumps(v, ensure_ascii=False).replace("\\u0000", ""), ean, url))
            if stats["products"] and stats["products"] % 25 == 0:
                print(stats, f"{time.time()-t0:.0f}s", flush=True)
    print("DONE", json.dumps(stats), f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
