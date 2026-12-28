"""How many label photos does the quick first look wrongly throw away? Takes a random sample of pictures the gate marked
'no_label_text' (products that still lack data), runs the FULL reader on them and counts what it finds. Writes nothing.
Usage: python gate_audit.py [n=400]     Env: DATABASE_URL"""
import concurrent.futures as cf, json, os, sys, time
import psycopg

N = int(sys.argv[1]) if len(sys.argv) > 1 else 400
sys.argv = [sys.argv[0], "0", "1", "0"]            # ocr_batch reads argv when imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_batch as ob  # noqa: E402
import ocr_reader  # noqa: E402

SQL = """
SELECT r.ean, r.image_url, p.name, f.domain, (r.read_at < '2026-12-21') old, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition)
FROM cpdb.label_reads r TABLESAMPLE SYSTEM (3) JOIN cpdb.products p USING (ean) JOIN cpdb.product_flags f USING (ean)
WHERE r.result->>'gate' = 'no_label_text' AND f.domain = ANY(%s) AND r.read_at {cmp} '2026-12-21'
  AND (p.ingredients IS NULL OR (f.domain IN ('food','supplement','pet') AND cpdb.nut_missing(p.nutrition)))
ORDER BY random() LIMIT %s"""


def one(job):
    ean, url, name, dom, old, need_ing, need_nut = job
    b = ob.fetch(url)
    if b is None:
        return job, None
    try:
        r = ocr_reader.parse_image(b)
    except Exception as e:
        return job, {"error": str(e)[:80]}
    out = {"nut": bool(r.get("nutrition_per_100")) and ob.plausible_rec(r, name or ""),
           "nut_complete": False, "ing": ob.good_ingredients(r.get("ingredients"), ob.lane_for(dom, name)),
           "mismatch": bool(ob.barcode_mismatch(ean, r.get("ocr_text")))}
    if out["nut"]:
        out["nut_complete"] = not ob.nut_missing({"per_100": r["nutrition_per_100"]})
    return job, out


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ob.load_refused(con)
    cur = con.cursor()
    ob.build_vocab(cur)
    jobs = []
    for cmp in ("<", ">="):
        for doms in (["food", "supplement", "pet"], ["personal_care", "cleaning"]):
            cur.execute(SQL.format(cmp=cmp), (doms, N // 4))
            jobs += cur.fetchall()
    print("sample:", len(jobs), flush=True)
    stats, t0, shown = {}, time.time(), 0
    with cf.ProcessPoolExecutor(4) as ex:
        for job, out in ex.map(one, jobs, chunksize=2):
            key = ("old" if job[4] else "new") + ":" + ("food" if job[3] in ("food", "supplement", "pet") else "care")
            s = stats.setdefault(key, {"n": 0, "unreadable": 0, "gain_nut": 0, "gain_nut_complete": 0, "gain_ing": 0, "any_gain": 0})
            s["n"] += 1
            if not out or out.get("error"):
                s["unreadable"] += 1; continue
            if out["mismatch"]:
                continue
            gn, gi = out["nut"] and job[6] and key.endswith("food"), out["ing"] and job[5]
            s["gain_nut"] += bool(gn); s["gain_nut_complete"] += bool(gn and out["nut_complete"]); s["gain_ing"] += bool(gi)
            s["any_gain"] += bool(gn or gi)
            if (gn or gi) and shown < 25:
                shown += 1; print("MISSED", job[0], job[1][:140], "nut" if gn else "", "ing" if gi else "", flush=True)
    print("GATE_AUDIT", json.dumps(stats), f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
