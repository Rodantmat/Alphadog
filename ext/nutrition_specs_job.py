"""Nutrition from the Jumbo/Metro product "spec" fields into EMPTY products (no per_100 and no flat table).

The specs never say their basis: most are per serving, some per 100 g/ml. A row is applied only when the basis is
settled, and skipped when two checks disagree:
  portion_100     the stated portion is 100 g/ml (both readings are the same numbers)
  label_per100    our stored label read of the same barcode has a per-100 column equal to specs*100/portion
  label_serving   the label read's per-serving column equals the specs and states the same portion size
  label_both      the label text prints both kcal figures (portion and per 100) plus a second nutrient pair
A label column equal to the specs as they are does NOT apply a row (label reads can take the portion column for the
per-100 one), it only vetoes a "per serving" verdict. A portion larger than the pack, and a dry mix whose numbers are
those of the prepared drink or dessert, are rejected.
Then: required fields, Atwater check, mass limits and nutrition_sanity (any repair needed = reject).
Every write is logged with the old value in cpdb.nutrition_fill_log (source jumbo_specs:<rule>).

  python ext/nutrition_specs_job.py [--dry] [--show N]        (DATABASE_URL)
"""
import collections, json, os, re, sys
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from nut_rules import nut_missing  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nutrition_sanity import sanitize_per100

FIELDS = {"energy_kcal": "Energía (kCal)", "fat_g": "Grasas Totales (g)", "saturated_fat_g": "Grasas Saturadas (g)",
          "trans_fat_g": "Grasas trans (g)", "carbohydrates_g": "Hidratos de Carbono disponibles (g)",
          "sugars_g": "Azúcares totales (g)", "fiber_g": "Fibra (g)", "protein_g": "Proteínas (g)", "sodium_mg": "Sodio (mg)"}
MACROS = ("fat_g", "carbohydrates_g", "protein_g")
PREPARED = re.compile(r"(?i)polvo|\bmezcla|gelatina|instant|en sobres?\b|para preparar|frutiño")
CHECK = ("fat_g", "carbohydrates_g", "protein_g", "sugars_g", "saturated_fat_g", "sodium_mg")


def val(x):
    """One spec value (string or one-item list) as a float; None when absent or not a plain number."""
    if isinstance(x, list):
        x = x[0] if len(x) == 1 else None
    if not isinstance(x, (str, int, float)) or isinstance(x, bool):
        return None
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(?:g|gr|grs|ml|mg|kcal)?\.?\s*", str(x), re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def num(d, k):
    v = d.get(k) if isinstance(d, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def near(a, b, rel, abs_=0.0):
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def agrees(ref, got):
    """kcal within 4 % and at least two other non-zero nutrients within 8 %, with no clear contradiction."""
    k = num(ref, "energy_kcal")
    if k is None or "energy_kcal" not in got or not near(k, got["energy_kcal"], 0.04, 1.5):
        return False
    hits = 0
    for f in CHECK:
        a, b = num(ref, f), got.get(f)
        if a is None or b is None:
            continue
        floor = 5.0 if f == "sodium_mg" else 0.5
        if near(a, b, 0.08, floor):
            hits += a > 0 and b > 0
        elif not near(a, b, 0.25, 4 * floor):
            return False
    return hits >= 2


def numbers_in(text):
    return [(float(m.group().replace(",", ".")), m.start()) for m in re.finditer(r"(?<![\d.,])\d+(?:[.,]\d+)?", text)]


def label_both(text, spec, scaled, portion):
    """The label prints the portion kcal AND the per-100 kcal near the energy word, one more nutrient pair,
    a '100 g/ml' header and the portion size."""
    if not text or 0.87 < 100 / portion < 1.15:
        return False
    if not re.search(r"(?<!\d)100\s?(g|ml)\b", text, re.I):
        return False
    p = ("%g" % portion).replace(".", "[.,]")
    if not re.search(r"(?<![\d.,])" + p + r"\s?(g|gr|ml)\b", text, re.I):
        return False
    nums = numbers_in(text)
    words = [m.start() for m in re.finditer(r"kcal|calor|energ", text, re.I)]

    def present(x, rel, near_energy=False):
        return any(near(v, x, rel, 0.051) and (not near_energy or any(abs(i - w) <= 90 for w in words)) for v, i in nums)

    k, k100 = spec.get("energy_kcal"), scaled.get("energy_kcal")
    if not k or k < 15 or k100 < 15 or not (present(k, 0.005, True) and present(k100, 0.02, True)):
        return False
    return any(spec.get(f, 0) >= 2 and scaled.get(f, 0) >= 2 and present(spec[f], 0.005) and present(scaled[f], 0.02)
               for f in CHECK)


def net_content(specs, name):
    """Net grams / millilitres of the pack from the name (only when the name states exactly one size)."""
    found = set()
    for m in re.finditer(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(kg|gr|grs|g|ml|lt|l)\b", name or "", re.I):
        v = float(m.group(1).replace(",", "."))
        found.add(v * 1000 if m.group(2).lower() in ("kg", "lt", "l") else v)
    return found.pop() if len(found) == 1 else None


def scale(spec, factor):
    return {k: round(v * factor, 2) for k, v in spec.items()}


def plausible(p100, name, category):
    k = p100.get("energy_kcal")
    if k is None or k <= 0 or k > 900 or sum(1 for m in MACROS if m in p100) == 0:
        return "no energy or macros"
    if any(v < 0 or (key.endswith("_g") and v > 100) for key, v in p100.items()) or sum(p100.get(m, 0) for m in MACROS) > 101:
        return "over mass limits"
    if 0 < p100.get("sodium_mg", 0) < 1:
        return "sodium looks like grams"
    atw = 9 * p100.get("fat_g", 0) + 4 * p100.get("carbohydrates_g", 0) + 4 * p100.get("protein_g", 0)
    if not near(atw, k, 0.20, 20):
        return "atwater"
    if p100.get("saturated_fat_g", 0) > p100.get("fat_g", 100) + 0.5 or p100.get("trans_fat_g", 0) > p100.get("fat_g", 100) + 0.5:
        return "fat parts exceed fat"
    if p100.get("sugars_g", 0) > p100.get("carbohydrates_g", 100) + 0.5:
        return "sugars exceed carbohydrates"
    fixed, rules = sanitize_per100(dict(p100), name or "", category or "", None, None, None)
    if rules:
        return "sanity"
    return None


def decide(spec, portion, reads, name, specs):
    """-> (per_100, rule) or (None, reason). reads = stored label-read results for this barcode."""
    votes = {}                                  # basis -> rule ("serving": specs are per portion; "100": per 100)
    if portion == 100:
        votes["100"] = "portion_100"
    else:
        scaled = scale(spec, 100 / portion)
        same = 0.87 < 100 / portion < 1.15      # the two readings are too close to tell apart by the label
        for r in reads:
            n100, ns = r.get("nutrition_per_100"), r.get("nutrition_per_serving")
            sg = val(r.get("serving_g"))
            if not same and agrees(n100, scaled):
                votes.setdefault("serving", "label_per100")
            if not same and agrees(ns, spec) and sg and near(sg, portion, 0.03):
                votes.setdefault("serving", "label_serving")
            if not same and agrees(n100, spec):
                votes.setdefault("100", "label_is_100")
            if label_both(r.get("ocr_text"), spec, scaled, portion):
                votes.setdefault("serving", "label_both")
    if not votes:
        return None, "basis not settled"
    if len(votes) > 1:
        return None, "checks disagree"
    basis, rule = votes.popitem()
    if rule == "label_is_100":
        return None, "only a same-numbers label column"
    p100 = scale(spec, 100 / portion) if basis == "serving" else dict(spec)
    net = net_content(specs, name)
    if net and portion > 1.05 * net:
        return None, "portion larger than the pack"
    if PREPARED.search(name or "") and p100.get("energy_kcal", 0) < 200:
        return None, "dry mix with prepared values"
    return p100, rule


SELECT = """
WITH c AS (
  SELECT DISTINCT ON (l.ean) l.ean, l.specs, p.name, p.category
  FROM cpdb.listings l JOIN cpdb.products p ON p.ean = l.ean
  WHERE l.source IN ('jumbo','metro','intl_jumbocolombia_com') AND l.specs ? 'Energía (kCal)'
    AND cpdb.nut_missing(p.nutrition)
  ORDER BY l.ean, l.source, l.crawled_at DESC)
SELECT c.ean, c.specs, c.name, c.category,
       coalesce((SELECT jsonb_agg(r.result) FROM cpdb.label_reads r WHERE r.ean = c.ean), '[]'::jsonb)
FROM c ORDER BY c.ean
"""


def main():
    import psycopg
    from psycopg.types.json import Jsonb
    dry, show = "--dry" in sys.argv, int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    stats, shown, done = collections.Counter(), collections.Counter(), 0
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as con:
        rows = con.execute(SELECT).fetchall()
        for ean, specs, name, category, reads in rows:
            spec = {k: v for k, v in ((k, val(specs.get(s))) for k, s in FIELDS.items()) if v is not None}
            portion = val(specs.get("Porción"))
            if not portion or not spec.get("energy_kcal") or portion < 1 or portion > 1000:
                stats["skip: no portion or energy"] += 1
                continue
            p100, rule = decide(spec, portion, [r for r in reads if isinstance(r, dict)], name, specs)
            if p100 is None:
                stats["skip: " + rule] += 1
                continue
            bad = plausible(p100, name, category)
            if bad:
                stats["skip: " + bad] += 1
                continue
            new = {"source": "jumbo_specs", "per_100": p100, "serving_size": "%g g/ml" % portion, "confirmed_by": rule}
            if portion != 100:
                new["per_serving"] = spec
                new["derived_from_serving"] = True
            if shown[rule] < show:
                shown[rule] += 1
                print("SPEC", rule, ean, name[:60], "portion=%g" % portion, json.dumps(spec), "->", json.dumps(p100))
            stats["apply: " + rule] += 1
            if dry:
                continue
            with con.transaction():
                old = con.execute("SELECT nutrition FROM cpdb.products WHERE ean=%s AND cpdb.nut_missing(nutrition) "
                                  "AND coalesce(nutrition->>'quality','') <> 'suspect' FOR UPDATE", (ean,)).fetchone()
                if old is None:
                    continue
                merged = {**(old[0] or {}), **new}
                if isinstance((old[0] or {}).get("per_100"), dict) and nut_missing(merged):
                    continue       # a table the app cannot score is replaced only by one it can
                con.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) "
                            "VALUES (%s,%s,%s,%s,now())",
                            (ean, None if old[0] is None else Jsonb(old[0]), Jsonb(merged), "jumbo_specs:" + rule))
                con.execute("UPDATE cpdb.products SET nutrition=%s, updated_at=now() WHERE ean=%s", (Jsonb(merged), ean))
                done += 1
    print("nutrition_specs_job: candidates=%d written=%d dry=%s %s" % (len(rows), done, dry, dict(stats)))


if __name__ == "__main__":
    main()
