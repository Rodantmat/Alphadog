"""Stores label facts copied from photos by a careful reader (ext/vision_in/*.jsonl), through the SAME gates as our own reader (plausible_rec, strict_reason,
sanitize_per100, ingredient vocabulary). Only complete tables are stored (cpdb.nut_missing decides); a stored value is never replaced.
Every read and its verdict stay in cpdb.vision_reads. Usage: python vision_apply.py <batch prefix> [--apply]   Env: DATABASE_URL"""
import collections, copy, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
_argv, sys.argv = sys.argv, [sys.argv[0], "0", "1", "1"]
import ocr_batch as ob  # noqa: E402
sys.argv = _argv
from nut_rules import nut_missing  # noqa: E402

KEYS = ("energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "added_sugars_g", "protein_g", "sodium_mg", "polyols_g")
SOURCE = "vision-read"


def nums(t):
    if not isinstance(t, dict):
        return None
    out = {k: float(v) for k, v in t.items() if k in KEYS and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0}
    return out or None


def build(r, name):
    """-> (nutrition json or None, reason)"""
    h, ps, sg, unit = nums(r.get("per_100")), nums(r.get("per_serving")), r.get("serving_g"), r.get("serving_unit") or "g"
    sg = float(sg) if isinstance(sg, (int, float)) and sg > 0 else None
    basis = r.get("basis") if r.get("basis") in ("100g", "100ml") else ("100ml" if unit == "ml" else "100g")
    derived = False
    if not h:
        if not ps:
            return None, "no table"
        if not sg or sg < 15:
            return None, "portion too small to scale"            # 0.5 g rounding on a 5 g portion is a 10 g error per 100 g
        h = {k: round(v * 100 / sg, 2) for k, v in ps.items()}; derived = True
        basis = "100ml" if unit == "ml" else "100g"
    res = {"nutrition_per_100": copy.deepcopy(h), "nutrition_per_serving": ps, "serving_g": sg, "serving_size": f"{sg:g} {unit}" if sg else None,
           "label_text": r.get("not_significant") or "", "per_100_derived_from_serving": derived}
    if not ob.plausible_rec(res, name):
        return None, "gate: " + str(res.get("nutrition_rejected_reason") or "plausible")
    clean = ob.clean_per100(res["nutrition_per_100"], name, res)
    if not clean or res.get("nutrition_sanity_rules"):
        return None, "gate: sanity " + str(res.get("nutrition_sanity_rules"))
    nut = {"basis": basis, "source": SOURCE, "per_100": {k: v for k, v in clean.items() if k in KEYS}, "per_serving": ps, "serving_size": res["serving_size"], "derived_from_serving": derived}
    if res.get("completed"):
        nut["completed"] = res["completed"]
    if nut_missing(nut):
        return None, "incomplete: " + ",".join(k for k in ("energy_kcal", "sugars_g", "saturated_fat_g", "sodium_mg", "protein_g") if k not in nut["per_100"])
    return nut, "ok"


def ingredients(r):
    raw = str(r.get("ingredients") or "")
    t = " ".join(raw.split()).strip(" .:;")
    t = re.sub(r"^ingredientes?\s*[:/]\s*", "", t, flags=re.I)
    if len(t) < 3 or re.search(r"\[|\.\.\.|…|ilegible|\?\?", raw):
        return None, "none" if len(t) < 3 else "unreadable part"
    if t.count("(") > t.count(")") + 1:
        return None, "cut off"
    if len(t) >= 15 and len(ob.norm_words(t)) >= 3 and not ob.good_ingredients(t):
        return None, "gate: vocabulary"
    return t[:4000], "ok"


def main():
    from db_retry import Conn
    prefix, apply = sys.argv[1], "--apply" in sys.argv
    con = Conn(); ob.build_vocab(con)
    con.execute("CREATE TABLE IF NOT EXISTS cpdb.vision_reads (ean text, image_urls text[], batch text, result jsonb, verdict text, applied jsonb, read_at timestamptz DEFAULT now())")
    st = collections.Counter(); why = collections.Counter()
    for f in sorted(glob.glob(os.path.join(HERE, "vision_in", prefix + "*.jsonl"))):
        b = os.path.basename(f)[:-6]
        for line in open(f, encoding="utf-8"):
            r = json.loads(line); ean = r["ean"]
            row = con.execute("SELECT name, ingredients IS NULL, cpdb.nut_missing(nutrition), nutrition FROM cpdb.products WHERE ean=%s", (ean,)).fetchone()
            if not row:
                st["gone"] += 1; continue
            name, no_ing, no_nut, old = row
            st["products"] += 1; st["match " + str(r.get("match"))] += 1
            if r.get("match") != "yes":
                nut = ing = None; v1 = v2 = "not this product"
            else:
                (nut, v1), (ing, v2) = build(r, name or ""), ingredients(r)
            why["nut " + v1] += 1; why["ing " + v2] += 1
            nut = nut if no_nut else None; ing = ing if no_ing else None
            st["nutrition"] += bool(nut); st["ingredients"] += bool(ing); st["either"] += bool(nut or ing)
            if v1.startswith(("gate", "incomplete")) and why["nut " + v1] <= 3:
                print("VIS", ean, (name or "")[:38], v1, json.dumps(r.get("per_100") or r.get("per_serving"))[:230], r.get("serving_g"), flush=True)
            if v2.startswith("gate") and why["ing " + v2] <= 6:
                print("VISING", ean, (name or "")[:38], str(r.get("ingredients"))[:200], flush=True)
            if not apply or con.execute("SELECT 1 FROM cpdb.vision_reads WHERE ean=%s AND batch=%s", (ean, b)).fetchone():
                continue
            with con.con.transaction():
                c = con.con.cursor(); done = {}
                if nut:
                    c.execute("UPDATE cpdb.products SET nutrition=%s::jsonb, updated_at=now() WHERE ean=%s AND cpdb.nut_missing(nutrition)", (json.dumps(nut), ean))
                    if c.rowcount:
                        done["nutrition"] = True
                        c.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,%s,now())", (ean, json.dumps(old) if old is not None else None, json.dumps(nut), SOURCE))
                if ing:
                    c.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NULL", (ing, ean))
                    if c.rowcount:
                        done["ingredients"] = True
                        c.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) VALUES (%s,NULL,%s,%s,%s,now())", (ean, ing, SOURCE, b))
                c.execute("INSERT INTO cpdb.vision_reads (ean, image_urls, batch, result, verdict, applied) VALUES (%s,%s,%s,%s::jsonb,%s,%s::jsonb)", (ean, r.get("urls"), b, json.dumps(r, ensure_ascii=False), f"nut: {v1} | ing: {v2}", json.dumps(done)))
                st["written"] += bool(done)
    print("VIS why", json.dumps(why.most_common(30)), flush=True)
    print("VIS total", json.dumps(st), "applied" if apply else "dry", flush=True)


if __name__ == "__main__":
    main()
