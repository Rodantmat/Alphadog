"""Match the FULL Open Food/Beauty/Products/Pet Food Facts dumps against every barcode in cpdb.products and fill
empty ingredients / nutrition behind strict gates (a wrong value is worse than none). Never overwrites; every fill is
logged (cpdb.ingredients_fill_log, cpdb.nutrition_fill_log). Matched records are upserted into cpdb.listings with the
canonical keys (ingredients_text, nutriments) present ONLY when they pass the gates, so the generic loader fill
cannot pick up a rejected value.
  python ext/dump_match_job.py <0|1 apply>      (DATABASE_URL). ODbL data: attribution + share-alike."""
import collections, gzip, io, json, multiprocessing as mp, os, re, sys, urllib.request
from datetime import datetime, timezone
import psycopg

UA = "colombia-product-db/1.0 (github.com/Rodantmat/colombia-product-db)"
DUMPS = {"off": "https://static.openfoodfacts.org/data/openfoodfacts-products.jsonl.gz",
         "obf": "https://static.openbeautyfacts.org/data/openbeautyfacts-products.jsonl.gz",
         "opf": "https://static.openproductsfacts.org/data/openproductsfacts-products.jsonl.gz",
         "opff": "https://static.openpetfoodfacts.org/data/openpetfoodfacts-products.jsonl.gz"}
NUT = ["energy-kcal_100g", "fat_100g", "saturated-fat_100g", "trans-fat_100g", "carbohydrates_100g", "sugars_100g",
       "added-sugars_100g", "fiber_100g", "proteins_100g", "salt_100g", "sodium_100g"]
REQ = ["energy-kcal_100g", "fat_100g", "saturated-fat_100g", "carbohydrates_100g", "sugars_100g", "proteins_100g"]


def key(code):
    return (code or "").strip().lstrip("0")


def gtin_ok(x):
    d = [int(c) for c in x]
    return (10 - sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(reversed(d[:-1]))) % 10) % 10 == d[-1]


def gate_ing(p):
    """Spanish or English full list only, list-shaped, not visibly cut."""
    t = (p.get("ingredients_text_es") or "").strip()
    if not t:
        if (p.get("ingredients_lc") or p.get("lang")) not in ("es", "en"):
            return None
        t = (p.get("ingredients_text") or "").strip()
    t = re.sub(r"\s+", " ", t.replace("_", "")).strip(" .;-:*")
    t = re.sub(r"(?i)^(ingredients?|ingredientes)\s*:\s*", "", t)
    if not 20 <= len(t) <= 4000 or t.count("(") != t.count(")") or t.count("[") != t.count("]"):
        return None
    if re.search(r"(?i)https?:|www\.|\?\?|�|\.\.\.|…|nutrition facts|informaci[oó]n nutricional|[<>{}]", t) or t.endswith(","):
        return None
    if len([x for x in re.split(r"[,;•·]", t) if x.strip()]) < 3:
        return None
    return t


def gate_nut(p):
    if p.get("nutrition_data_per") not in (None, "100g"):
        return None
    n = p.get("nutriments") or {}
    if any(k.endswith("_modifier") and v for k, v in n.items()) or n.get("nutrition-score-fr_estimated"):
        return None
    out = {}
    for k in NUT:
        try:
            v = float(n[k])
        except (KeyError, TypeError, ValueError):
            continue
        if v == v and v >= 0:
            out[k] = v
    if any(k not in out for k in REQ) or ("salt_100g" not in out and "sodium_100g" not in out):
        return None
    kcal, fat, sat, carb, sug, pro = (out[k] for k in REQ)
    if kcal > 920 or max(fat, carb, pro) > 100 or fat + carb + pro > 105 or sat > fat + .05 or sug > carb + .05:
        return None
    if out.get("sodium_100g", 0) > 40 or out.get("salt_100g", 0) > 100:
        return None
    calc = 4 * pro + 4 * carb + 9 * fat + 2 * out.get("fiber_100g", 0)
    if (kcal > 20 or calc > 20) and abs(kcal - calc) / max(kcal, calc) > .25:
        return None
    if kcal == 0 and fat + carb + pro >= .5:
        return None
    return out


def scan(args):
    source, wanted = args
    out, n = [], 0
    req = urllib.request.Request(DUMPS[source], headers={"User-Agent": UA})
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with urllib.request.urlopen(req, timeout=300) as resp:
        for line in io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace"):
            n += 1
            try:
                p = json.loads(line.replace("\\u0000", ""))
            except ValueError:
                continue
            code = str(p.get("code") or "").strip()
            ean = wanted.get(key(code))
            if not ean or not code.isdigit():
                continue
            ing, nut = gate_ing(p), gate_nut(p)
            raw = p.get("ingredients_text_es") or p.get("ingredients_text")
            if not (ing or nut or raw):
                continue
            specs = {"quantity": p.get("quantity"), "allergens": p.get("allergens_tags"), "nutriscore": p.get("nutriscore_grade"),
                     "nova": p.get("nova_group"), "additives": p.get("additives_tags"), "traces": p.get("traces_tags"),
                     "labels": p.get("labels_tags"), "analysis": p.get("ingredients_analysis_tags"),
                     "categories_tags": p.get("categories_tags"),
                     "sold_in_colombia": "en:colombia" in (p.get("countries_tags") or [])}
            if ing:
                specs["ingredients_text"] = ing
            elif raw:
                specs["ingredients_raw"] = raw
            if nut:
                specs["nutriments"] = nut
            host = {"off": "openfoodfacts", "obf": "openbeautyfacts", "opf": "openproductsfacts", "opff": "openpetfoodfacts"}[source]
            out.append(dict(source=source, code=code, ean=ean, name=p.get("product_name_es") or p.get("product_name") or None,
                            brand=(p.get("brands") or "").split(",")[0].strip() or None, categories=p.get("categories_tags") or [],
                            link=f"https://world.{host}.org/product/{code}", specs=specs, ing=ing, nut=nut, at=now))
    print(f"[{source}] scanned {n:,} matched {len(out):,}", flush=True)
    return out


def read_usda(path, wanted):
    """Output of crawler/usda.py (US labels, English), passed through the same gates."""
    out = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line.replace("\\u0000", ""))
            ean = wanted.get(key(r.get("ean")))
            if not ean:
                continue
            sp = dict(r["specs"])
            raw, rawn = sp.pop("ingredients_text", None), sp.pop("nutriments", None)
            ing = gate_ing({"ingredients_text": raw or "", "lang": "en"})
            nut = gate_nut({"nutriments": rawn or {}})
            if ing:
                sp["ingredients_text"] = ing
            elif raw:
                sp["ingredients_raw"] = raw
            if nut:
                sp["nutriments"] = nut
            out.append(dict(source="usda", code=r["source_sku_id"], ean=ean, name=r.get("name"), brand=r.get("brand"),
                            categories=r.get("categories") or [], link=r.get("link"), specs=sp, ing=ing, nut=nut, at=r.get("crawled_at")))
    return out


def main():
    apply_ = len(sys.argv) > 1 and sys.argv[1] == "1"
    db = os.environ["DATABASE_URL"]
    with psycopg.connect(db) as con:
        rows = con.execute("SELECT ean, coalesce(ingredients,'')='', cpdb.nut_missing(nutrition) FROM cpdb.products "
                           "WHERE ean ~ '^[0-9]{8,14}$' AND NOT (length(ean)=13 AND left(ean,1)='2')").fetchall()
    wanted = {key(e): e for e, a, b in rows if (a or b) and len(key(e)) >= 7 and gtin_ok(e)}
    need = {e: (a, b) for e, a, b in rows}
    print("barcodes missing ingredients or nutrition:", len(wanted), flush=True)
    if len(sys.argv) > 3 and sys.argv[2] == "usda":
        res = [read_usda(sys.argv[3], wanted)]
    else:
        with mp.Pool(4) as pool:
            res = pool.map(scan, [(s, wanted) for s in DUMPS])
    recs = [r for x in res for r in x]
    best_i, best_n = {}, {}
    for r in recs:  # off first, then obf, opf, opff
        if r["ing"] and need[r["ean"]][0]:
            best_i.setdefault(r["ean"], r)
        if r["nut"] and need[r["ean"]][1] and r["source"] in ("off", "obf", "usda"):
            best_n.setdefault(r["ean"], r)
    for s in sorted({r["source"] for r in recs}):
        print(f"YIELD {s}: matched {sum(r['source']==s for r in recs)}, new ingredients {sum(r['source']==s for r in best_i.values())}, "
              f"new nutrition {sum(r['source']==s for r in best_n.values())}", flush=True)
    for r in list(best_i.values())[:8]:
        print("SAMPLE", r["ean"], r["name"], "|", r["ing"][:160])
    if not apply_:
        return
    with psycopg.connect(db) as con:
        con.execute("CREATE TABLE IF NOT EXISTS cpdb.nutrition_fill_log (ean text, old_nutrition jsonb, new_nutrition jsonb, source text, applied_at timestamptz DEFAULT now())")
        con.commit()
        cols = "source,source_sku_id,source_product_id,ean,name,brand,categories,link,images,specs,crawled_at"
        for i in range(0, len(recs), 500):
            con.cursor().executemany(
                f"INSERT INTO cpdb.listings ({cols}) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'{{}}',%s,%s) ON CONFLICT (source, source_sku_id) "
                "DO UPDATE SET specs = cpdb.listings.specs || EXCLUDED.specs, crawled_at = EXCLUDED.crawled_at",
                [(r["source"], r["code"], r["code"], r["ean"], r["name"], r["brand"], r["categories"], r["link"],
                  json.dumps(r["specs"], ensure_ascii=False).replace("\\u0000", ""), r["at"]) for r in recs[i:i + 500]])
            con.commit()
        ni = nn = 0
        items = sorted(best_i.items())
        for i in range(0, len(items), 100):
            for ean, r in items[i:i + 100]:
                old = con.execute("SELECT ingredients FROM cpdb.products WHERE ean=%s AND coalesce(ingredients,'')='' FOR UPDATE", (ean,)).fetchone()
                if old and not con.execute("SELECT 1 FROM cpdb.ingredients_fill_log WHERE ean=%s AND source_key LIKE 'revert%%' AND old_ingredients=%s LIMIT 1", (ean, r["ing"])).fetchone():
                    con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,'full_dump')",
                                (ean, old[0], r["ing"], r["source"]))
                    con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s", (r["ing"], ean))
                    ni += 1
            con.commit()
        items = sorted(best_n.items())
        for i in range(0, len(items), 100):
            for ean, r in items[i:i + 100]:
                new = json.dumps({"per_100": r["nut"], "source": r["source"]})
                # an empty slot takes any table; a table the app cannot score is replaced only by one it can
                if con.execute("SELECT 1 FROM cpdb.products WHERE ean=%s AND (nutrition IS NULL OR (cpdb.nut_missing(nutrition) "
                               "AND coalesce(nutrition->>'quality','') <> 'suspect' AND NOT cpdb.nut_missing(%s::jsonb))) FOR UPDATE", (ean, new)).fetchone():
                    con.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source) SELECT ean, nutrition, %s, %s FROM cpdb.products WHERE ean=%s", (new, r["source"] + ":full_dump", ean))
                    con.execute("UPDATE cpdb.products SET nutrition=%s, updated_at=now() WHERE ean=%s", (new, ean))
                    nn += 1
            con.commit()
        print(f"APPLIED ingredients {ni} nutrition {nn}", flush=True)


if __name__ == "__main__":
    main()
