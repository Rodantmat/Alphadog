"""Second reader (PP-OCRv6 small, ext/ocr_block.py) over photos the first reader saw label text on but produced
nothing storable. Fills only empty fields, with the ocr_batch gates unchanged plus ocr_block.strict for ingredients.
Each photo is tried once: the outcome is kept in cpdb.label_reads.result->'v6' (what was stored there can be traced
and undone). Benchmark 2026-12-23 (ext/ocr_bench.py): see commit message.
Usage: python ocr_second.py <shard> <nshards> <max_products> [minutes] [--dry]     Env: DATABASE_URL"""
import concurrent.futures as cf
import json, os, re, sys, time
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
os.environ.setdefault("ORT_THREADS", "1")   # one core per worker process: 4 workers x 4 ORT threads crawl
ARGS = [a for a in sys.argv[1:] if a != "--dry"]
DRY = "--dry" in sys.argv
sys.argv = [sys.argv[0], "0", "1", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, psycopg  # noqa: E401,E402
from column_audit import conflicts
import ocr_batch as ob  # noqa: E402
import ocr_block, ing_lines_job  # noqa: E401,E402
from single_ingredient import single  # noqa: E402
cv2.setNumThreads(1)

SHARD, NSH, MAXP = int(ARGS[0]), int(ARGS[1]), int(ARGS[2])
DEADLINE = time.time() + 60 * float(ARGS[3] if len(ARGS) > 3 else 300)

# Reject-only checks from the 2026-12-23 picture review of ocr-v6 rows. They add to the ocr_batch gates, never relax them.
def valid_ean13(c):
    return len(c) == 13 and c.isdigit() and (10 - sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(c[:12])) % 10) % 10 == int(c[12])


def foreign_barcode(url, ean):
    """The picture's file name carries another product's barcode (and not this one's)."""
    name = url.split("?")[0].rsplit("/", 1)[-1]
    codes = [c for c in re.findall(r"(?<!\d)\d{13}(?!\d)", name) if valid_ean13(c)]
    return bool(codes) and str(ean).zfill(13) not in codes


def serving_grams(serving_size, fallback=None):
    """Grams or ml of one serving: the number in parentheses; the parser's own figure only when there is no text."""
    m = re.search(r"\(\s*(?:aprox\.?\s*)?(\d+(?:[.,]\d+)?)\s*(?:g|ml)\b", str(serving_size or ""), re.I)
    return float(m.group(1).replace(",", ".")) if m else (None if serving_size else fallback)


def column_reason(n100, serving, sg):
    """Why the two columns cannot both be right (swapped columns, '0 g' read as 60, 'g' read as 9)."""
    for k, v in (n100 or {}).items():
        if k.endswith("_g") and isinstance(v, (int, float)) and v >= 1:
            s = repr(float(v)).split(".")[1]
            if len(s) == 2 and s[1] == "9":
                return "unit_glued:" + k
    try:
        sg = float(sg)
    except (TypeError, ValueError):
        return None
    if not serving or sg <= 0:
        return None
    for k, s in serving.items():
        v = (n100 or {}).get(k)
        if not isinstance(v, (int, float)) or not isinstance(s, (int, float)):
            continue
        floor = 8.0 if k.endswith("_mg") or k == "energy_kcal" else 0.6
        if abs(v * sg / 100.0 - s) > max(0.15 * abs(s), floor):
            return "columns_disagree:" + k
    return None


# A picture linked to more than 6 barcodes is a store placeholder (one tofu photo was on 234), not this product's label.
PICK = r"""
WITH shared AS MATERIALIZED (SELECT image_url FROM cpdb.label_reads GROUP BY image_url HAVING count(DISTINCT ean) > 6)
SELECT p.ean, p.name, f.domain, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition),
       (array_agg(json_build_array(r.image_url,
          coalesce(r.result->>'ingredients_low_quality' = 'true' OR r.result->>'ocr_text' ~* 'ngredi|composici|composition|\minci\M', false)
            AND NOT coalesce((r.result->'v6'->>'rv')::int >= 3 AND r.result->'v6'->'tried' ? 'ing', false),
          coalesce(f.domain IN ('food','pet','supplement') OR r.result->>'nutrition_rejected' = 'true'
                   OR r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|tabla nutricional', false)
            AND NOT coalesce(r.result->'v6' ? 'lines', false))
          ORDER BY (r.result->>'ocr_text' ~* 'ngredient') DESC NULLS LAST, r.image_url))[1:6]
FROM cpdb.label_reads r JOIN cpdb.products p USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean LEFT JOIN cpdb.price_summary ps ON ps.ean = p.ean
WHERE r.model = 'ocr-v1' AND r.image_url NOT IN (SELECT image_url FROM shared) AND r.result->>'gate' IS NULL AND NOT (r.result ? 'error')
  AND (NOT (r.result ? 'v6')
       -- tables read before the full rows were kept (2026-12-28): the old table parser lost most hard labels, read them once more
       OR (cpdb.nut_missing(p.nutrition) AND NOT (r.result->'v6' ? 'lines') AND f.domain IN ('food','pet','supplement')
           AND r.result->>'ocr_text' ~* 'nutrici|nutrition|calor|energ|grasa|carbohid|prote')
       -- 'rv' marks reads made since the word list reaches the workers; older failed ingredient attempts are repeated once
       OR (p.ingredients IS NULL AND coalesce((r.result->'v6'->>'rv')::int, 0) < 3 AND NOT (r.result->'v6' ? 'ingredients')
           AND f.domain IN ('food','pet') AND (r.result->>'ocr_text' ~* 'ngredi' OR r.result->'v6'->>'lines' ~* 'ngredi')))
  AND (hashtext(p.ean) & 2147483647) %% %s = %s
  AND ((p.ingredients IS NULL AND (r.result->>'ingredients_low_quality' = 'true'
                                   OR r.result->>'ocr_text' ~* 'ngredi|composici|composition|\minci\M'))
    OR ((cpdb.nut_missing(p.nutrition)) AND (f.domain IN ('food','pet','supplement')
                                   OR r.result->>'nutrition_rejected' = 'true'
                                   OR r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|tabla nutricional')))
GROUP BY p.ean, p.name, f.domain
ORDER BY max(coalesce(ps.n_stores, 0)) DESC, bool_or(cpdb.nut_missing(p.nutrition) AND f.domain IN ('food','pet','supplement')) DESC NULLS LAST, bool_or(coalesce(r.result->>'ingredients_low_quality', r.result->>'nutrition_rejected') = 'true') DESC, md5(p.ean)
LIMIT %s
"""


def print_of(a):
    """256-bit look of a picture: stores share the same photo under other addresses, reading it five times proves nothing."""
    g = cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY) if a.ndim == 3 else a, (16, 16), interpolation=cv2.INTER_AREA)
    return (g > g.mean()).flatten()


def read(job):
    ean, name, dom, need_ing, need_nut, urls = job
    lane, out, seen = ob.lane_for(dom, name), [], []
    for u, has_ing, has_nut in urls:
        if time.time() > DEADLINE or not (need_ing or need_nut):
            break
        if not ((need_ing and has_ing) or (need_nut and has_nut)):
            continue
        t0, v, ing, nut, r_why = time.time(), {}, None, None, {}
        try:
            if foreign_barcode(u, ean):
                v["rejected"] = "foreign_barcode"
                has_ing = has_nut = False
            b = ob.fetch(u) if has_ing or has_nut else None
            a = None if b is None else ocr_block.decode(b)
            if a is None:
                if "rejected" not in v:
                    v["error"] = "download"; v["why"] = ob.FETCH_WHY.get(u)
            else:
                fp = print_of(a)
                twin = next((o for f0, o, kinds, size in seen if int((f0 != fp).sum()) <= 3 and len(b) <= 1.25 * size and (not has_nut or kinds[1]) and (not has_ing or kinds[0])), None)
                if twin is not None:                       # the same picture from another store: same answer, no second vote
                    v.update({k: x for k, x in twin.items() if k in ("lines", "nut_read", "new_read", "rejected", "incomplete", "ing_rejected")}, twin=True)
                    has_ing = has_nut = False
                else:
                    seen.append((fp, v, (has_ing, has_nut), len(b)))          # a clearly larger copy is still read
                if need_ing and has_ing:
                    cand, crop, _ = ocr_block.read_ingredients(a, "small")
                    if cand:
                        full, conf = cand[0][0], cand[0][1]
                        text = ocr_block.cut_tail(full)
                        if ocr_block.strict(text, crop[0][0] if crop else None, conf, ob.VOCAB, lane) and ob.good_ingredients(text, lane):
                            ing, need_ing = text, False
                            v["ingredients"], v["conf"] = text, round(conf, 3)
                        elif conf >= 0.93 and dom == "food" and single(full, name):
                            ing, need_ing = single(full, name), False
                            v["ingredients"], v["conf"], v["single"] = ing, round(conf, 3), True
                        else:
                            alt = ing_lines_job.refine(full, crop[0][0] if crop else None, conf, name, dom, ob.VOCAB) if dom in ("food", "pet") else None
                            if alt and ob.barcode_mismatch(ean, full):
                                alt = None
                            if alt:
                                ing, need_ing = alt, False
                                v["ingredients"], v["conf"], v["refined"] = alt, round(conf, 3), True
                            else:
                                v["ing_rejected"], v["conf"] = full[:1500], round(conf, 3)
                if need_nut and has_nut:
                    r = ocr_block.read_nutrition(a)
                    v["lines"] = r.pop("lines", "") or ""
                    if r.get("new_read"):
                        v["new_read"] = r["new_read"]
                    if r.get("nutrition_per_100"):
                        v["nut_read"] = {k: r.get(k) for k in ("nutrition_per_100", "nutrition_per_serving", "serving_size", "serving_g", "per_100_derived_from_serving", "proven")}
                    good = bool(r.get("nutrition_per_100")) and ob.plausible_rec(r, name)
                    if r.get("nutrition_per_100") and not good:
                        r_why["why"] = r.get("nutrition_rejected_reason") or "implausible"
                    if good:
                        per100 = ob.clean_per100(r["nutrition_per_100"], name, r)
                        why = column_reason(per100, r.get("nutrition_per_serving"),
                                            serving_grams(r.get("serving_size"), r.get("serving_g")))
                        if why:
                            v["rejected"] = why
                        else:
                            nut = {"per_100": per100, "per_serving": r.get("nutrition_per_serving"),
                                   "serving_size": r.get("serving_size"), "source": "ocr-v6",
                                   "derived_from_serving": r.get("per_100_derived_from_serving", False),
                                   **({"completed": r["completed"]} if r.get("completed") else {})}
                            if ob.nut_missing(nut):
                                v["incomplete"] = [k for k in ob.REQUIRED if k not in per100]
                            need_nut = ob.nut_missing(nut)
                            v["nutrition"] = nut
        except Exception as e:  # never stop the batch
            v["error"] = str(e)[:200]
        v["secs"] = round(time.time() - t0, 1)
        if r_why.get("why"):
            v.setdefault("rejected", r_why["why"])
        v["rv"] = 3
        v["tried"] = [k for k, on in (("ing", has_ing), ("nut", has_nut)) if on]
        out.append((u, v, ing, nut))
    return ean, out


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ob.load_refused(con)
    cur = con.cursor()
    cur.execute(ob.NUT_MISSING_SQL)
    ob.build_vocab(cur)
    cur.execute(PICK, (NSH, SHARD, MAXP))
    jobs = cur.fetchall()
    print(f"second reader shard {SHARD}/{NSH}: {len(jobs)} products", flush=True)
    stats = {"products": 0, "images": 0, "ing": 0, "nut": 0}
    t0 = time.time()
    with ob.pool() as ex:
        for fut in cf.as_completed([ex.submit(read, j) for j in jobs]):
            ean, out = fut.result()
            stats["products"] += bool(out)
            for url, v, ing, nut in out:
                if nut and conflicts(nut["per_100"], v.get("lines") or ""):
                    nut = None                         # the label's own portion column says otherwise
                stats["images"] += 1
                stats["ing"] += bool(ing); stats["nut"] += bool(nut)
                if DRY:
                    if ing or nut:
                        print("DRY", ean, (ing or "")[:200], json.dumps(nut and nut["per_100"]), flush=True)
                    continue
                if ing or nut:
                    cur.execute("""UPDATE cpdb.products SET ingredients=coalesce(ingredients, %s),
                        nutrition=CASE WHEN nutrition IS NULL OR nutrition->>'quality' = 'suspect' OR (cpdb.nut_missing(nutrition) AND NOT cpdb.nut_missing(%s::jsonb)) THEN coalesce(%s::jsonb, nutrition)
                                       ELSE nutrition END, updated_at=now() WHERE ean=%s""",
                                (ing, *[json.dumps(nut, ensure_ascii=False) if nut else None] * 2, ean))
                # a read that ended without rows (same picture, foreign barcode, picture gone, host that refused us) is finished too: before
                # 2026-12-28 it came back every 20 minutes for ever
                final = v.get("error") != "download" or v.get("why") in ("refused_host", "400", "404", "410", "short")
                if final:
                    v.setdefault("lines", ""); v.setdefault("rv", 3)
                    cur.execute("UPDATE cpdb.label_reads SET result = result || jsonb_build_object('v6', %s::jsonb) WHERE ean=%s AND image_url=%s",
                                (json.dumps(v, ensure_ascii=False).replace("\\u0000", ""), ean, url))
            if stats["products"] and stats["products"] % 25 == 0:
                print(stats, f"{time.time()-t0:.0f}s", flush=True)
    print("DONE", json.dumps(stats), f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
