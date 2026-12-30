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


# salt as printed in the languages of imported labels; '<' only for limits up to 0.1 g (the printed limit itself is used)
SALT = re.compile(r"\b(?:salt|sal|sel|salz|sale|zout|sol)\b\s*(?:\([^)]{0,20}\)\s*)?(?:is\s*|printed\s*(?:as\s*)?|only\s*)?[:=(]?\s*(?:<\s*(?=0[.,]0|0[.,]1\b))?(\d+(?:[.,]\d+)?)\s*g(?!\s*/\s*(?!100)\d)", re.I)


def nums(t):
    if not isinstance(t, dict):
        return None
    out = {k: float(v) for k, v in t.items() if k in KEYS and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0}
    return out or None


# the reader's own warnings are refusals, never footnotes
W_BARCODE = re.compile(r"(barcode|c[oó]digo|\bean\b)[^.;]{0,60}(differ|does not match|doesn't match|not match|no coincide|distint|diferente|otro)|(different|other|otro) (barcode|ean|c[oó]digo)", re.I)
W_TABLE = re.compile(r"misprint|implausib|inconsisten|contradict|garbled|do(?:es)? not agree|disagree|no coincide|not trust|doubtful|dudos|AI-generated|inveros[ií]mil", re.I)
W_PREPARED = re.compile(r"prepar(?:ed|ad[oa])|reconstitu|infusi[oó]n|as consumed|diluid|diluted|brewed", re.I)


def refused(r, derived):
    note = str(r.get("note") or "")
    if W_BARCODE.search(note) and r.get("match") != "yes":
        return "barcode differs"
    if W_TABLE.search(note):
        return "reader doubts the table"
    if W_PREPARED.search(note) and not re.search(r"dry[ -]?(?:mix|powder|product)?[ -]?column|powder column", note, re.I) and (derived or not (nums(r.get("per_100")) or {}).get("energy_kcal")):
        return "values of the prepared product"
    if r.get("match") != "yes" and not (nums(r.get("per_100")) or nums(r.get("per_serving")) or {}).get("energy_kcal"):
        return "all-zero table without a visible brand"
    return None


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
    no = refused(r, derived)
    if no:
        return None, "gate: " + no
    res = {"nutrition_per_100": copy.deepcopy(h), "nutrition_per_serving": ps, "serving_g": sg, "serving_size": f"{sg:g} {unit}" if sg else None,
           "label_text": r.get("not_significant") or "", "per_100_derived_from_serving": derived}
    h = res["nutrition_per_100"]
    note = str(r.get("note") or "")
    fixed = []
    # EU labels print salt; by law (Reg. 1169/2011, Annex I) salt = sodium x 2.5
    m = re.search(SALT, note)
    if "sodium_mg" not in h and m and not derived:
        h["sodium_mg"] = round(float(m.group(1).replace(",", ".")) * 400, 1); fixed.append("salt_to_sodium")
    # 'menos de 0,5 g': the printed limit itself is stored, never a guess below it
    for key, rx in (("sugars_g", r"(?:sugars?|az[uú]cares)"), ("saturated_fat_g", r"(?:saturated fat|saturates|saturad[ao]s?)"), ("fiber_g", r"(?:fib(?:er|re)|fibra)"), ("protein_g", r"prote[ií]n\w*")):
        m = re.search(rx + r"[^\d<;.]{0,14}<\s*(0?[.,]\d+|[01])\s*g", note, re.I)
        if key not in h and m and not derived and float(m.group(1).replace(",", ".")) <= 0.5:
            h[key] = float(m.group(1).replace(",", ".")); fixed.append("printed_limit:" + key)
    # a careful reader does not shift rows or drop decimal commas, so the text reader's repair rules are not used: the strict checks decide alone
    done = ob.complete_from_label(h, res["label_text"], ps)
    if done or fixed:
        res["completed"] = done + fixed
    if h.get("sodium_mg", 0) > 40000 or h.get("energy_kcal", 0) > 950:
        return None, "gate: impossible value"
    bad = ob.strict_reason(h, res)
    if bad:
        return None, "gate: " + bad
    clean = ob.clean_per100(res["nutrition_per_100"], name, res)
    if not clean or res.get("nutrition_sanity_rules"):
        return None, "gate: sanity " + str(res.get("nutrition_sanity_rules"))
    nut = {"basis": basis, "source": r.get("src") or SOURCE, "per_100": {k: v for k, v in clean.items() if k in KEYS}, "per_serving": ps, "serving_size": res["serving_size"], "derived_from_serving": derived}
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
    if re.search(r"[ăâîșşțţžėąęśłżźğőűřšč\u0400-\u04ff\u0600-\u06ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", t.lower()):
        return None, "language the allergen check cannot read"      # Spanish, English, Portuguese, French, Italian and German only
    if t.count("(") > t.count(")") + 1:
        return None, "cut off"
    if len(t) >= 15 and len(ob.norm_words(t)) >= 3 and sum(x in ob.VOCAB for x in ob.norm_words(t)) < 0.4 * len(ob.norm_words(t)):
        return None, "gate: vocabulary"          # 0.7 is for garbled OCR text; this reader copies whole words
    return t[:4000], "ok"


def same_read(con, ean, batch):
    """the stored table came from this very batch"""
    r = con.execute("SELECT batch FROM cpdb.vision_reads WHERE ean=%s AND (applied->>'nutrition')::boolean ORDER BY read_at DESC LIMIT 1", (ean,)).fetchone()
    return bool(r and r[0] == batch)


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
            if r.get("match") == "no":
                nut = ing = None; v1 = v2 = "not this product"
            else:
                (nut, v1), (ing, v2) = build(r, name or ""), ingredients(r)
            why["nut " + v1] += 1; why["ing " + v2] += 1
            if ing and W_BARCODE.search(str(r.get("note") or "")) and r.get("match") != "yes":
                ing, v2 = None, "barcode differs"
            # an earlier, softer rule let THIS read in: take it back. A read of another photo says nothing about it (2026-12-30: 11 good tables taken back and restored)
            if apply and v1 != "ok" and nut is None and (old or {}).get("source") == SOURCE and same_read(con, ean, b):
                prev = con.execute("SELECT old_nutrition FROM cpdb.nutrition_fill_log WHERE ean=%s AND source=%s ORDER BY applied_at DESC LIMIT 1", (ean, SOURCE)).fetchone()
                con.execute("UPDATE cpdb.products SET nutrition=%s::jsonb, updated_at=now() WHERE ean=%s AND nutrition->>'source'=%s", (json.dumps(prev[0]) if prev and prev[0] is not None else None, ean, SOURCE))
                con.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,'vision-taken-back',now())", (ean, json.dumps(old), json.dumps(prev[0]) if prev and prev[0] is not None else None))
                st["taken back"] += 1; print("VIS back", ean, (name or "")[:40], v1, str(r.get("note"))[:120], flush=True)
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
                        c.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,%s,now())", (ean, json.dumps(old) if old is not None else None, json.dumps(nut), r.get("src") or SOURCE))
                if ing:
                    c.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NULL", (ing, ean))
                    if c.rowcount:
                        done["ingredients"] = True
                        c.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) VALUES (%s,NULL,%s,%s,%s,now())", (ean, ing, r.get("src") or SOURCE, b))
                c.execute("INSERT INTO cpdb.vision_reads (ean, image_urls, batch, result, verdict, applied) VALUES (%s,%s,%s,%s::jsonb,%s,%s::jsonb)", (ean, r.get("urls"), b, json.dumps(r, ensure_ascii=False), f"nut: {v1} | ing: {v2}", json.dumps(done)))
                st["written"] += bool(done)
    print("VIS why", json.dumps(why.most_common(30)), flush=True)
    print("VIS total", json.dumps(st), "applied" if apply else "dry", flush=True)


if __name__ == "__main__":
    main()
