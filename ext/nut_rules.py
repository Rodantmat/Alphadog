"""Rules shared by the label readers and the completion job (no OCR libraries needed here)."""
import re

REQUIRED = ("energy_kcal", "sugars_g", "saturated_fat_g", "sodium_mg", "protein_g")   # what the app needs to score a food
# SQL twin of nut_missing(): no table, hidden as suspect, old flat shape, or a required value absent (either key naming)
NUT_MISSING_SQL = """CREATE OR REPLACE FUNCTION cpdb.nut_missing(n jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT n IS NULL OR coalesce(n->>'quality', '') = 'suspect' OR jsonb_typeof(n->'per_100') IS DISTINCT FROM 'object' OR NOT (
        (n->'per_100' ? 'energy_kcal' OR n->'per_100' ? 'energy-kcal_100g')
    AND (n->'per_100' ? 'sugars_g' OR n->'per_100' ? 'sugars_100g')
    AND (n->'per_100' ? 'saturated_fat_g' OR n->'per_100' ? 'saturated-fat_100g')
    AND (n->'per_100' ? 'sodium_mg' OR n->'per_100' ? 'sodium_100g')
    AND (n->'per_100' ? 'protein_g' OR n->'per_100' ? 'proteins_100g')) $$"""
_NSIG = re.compile(r"(?:no\s+es\s+(?:una\s+)?fuente\s+significativa\s+de|not\s+a\s+significant\s+source\s+of)\s*:?\s*([^.]{3,260})", re.I)
_NSIG_MAP = (("saturated_fat_g", r"saturad|saturat"), ("trans_fat_g", r"\btrans\b"), ("added_sugars_g", r"az[uú]car(?:es)?\s+a[nñ]adid|added\s+sugar"),
             ("sugars_g", r"az[uú]car|sugar"), ("fiber_g", r"fibra|fiber"), ("sodium_mg", r"\bsodi"), ("protein_g", r"prote[ií]n"),
             ("fat_g", r"^(?:de\s+)?(?:las?\s+)?(?:grasas?(?:\s+total(?:es)?)?|total\s+fat|fat)$"), ("carbohydrates_g", r"^(?:de\s+)?(?:carbohidratos?(?:\s+total(?:es)?)?|total\s+carbohydrates?)$"))      # 2026-12-29


def not_significant(text):
    """Nutrients a label lists under 'No es fuente significativa de ...' (Res. 810/2021 art. 10.7 and table 2: an amount that
    small is declared as zero and may be left out of the table). -> set of our keys."""
    out = set()
    for m in _NSIG.finditer(" ".join(str(text or "").split())):
        for item in re.split(r",|;|\s+y\s+|\s+e\s+|\s+ni\s+|\s+and\s+|\s+or\s+", m.group(1)):
            item = item.strip().lower()
            if len(item) > 32 or re.search(r"\d", item):
                break                  # the list is over: what follows is other label text, never read as a nutrient
            if re.search(r"calor[ií]as|calories", item):
                continue
            for key, rx in _NSIG_MAP:
                if re.search(rx, item):
                    if key == "sugars_g" and re.search(r"a[nñ]adid|added", item):
                        continue
                    out.add(key)
                    break
    if "sugars_g" in out:
        out.add("added_sugars_g")     # added sugars are part of total sugars
    return out


def complete_from_label(n, text, ps=None):
    """Fill values the label itself settles but the table does not print. Never changes a value that was read.
    -> list of what was filled (stored with the table as 'completed')."""
    if not isinstance(n, dict):
        return []
    done = []
    for k in sorted(not_significant(text)):
        if n.get(k) is None:
            n[k] = 0; done.append("not_significant:" + k)
            if isinstance(ps, dict) and ps.get(k) is None:
                ps[k] = 0
    # added <= total sugars <= carbohydrate: when the outer two meet, the middle one is settled (Coca-Cola 7.4 / ? / 7.4)
    c, a_ = n.get("carbohydrates_g"), n.get("added_sugars_g")
    if n.get("sugars_g") is None and isinstance(c, (int, float)) and isinstance(a_, (int, float)) and c > 0 and 0 <= c - a_ <= max(0.1, 0.02 * c):
        n["sugars_g"] = c; done.append("added_equals_carbohydrate:sugars_g")
    for part, whole in (("saturated_fat_g", "fat_g"), ("trans_fat_g", "fat_g"), ("sugars_g", "carbohydrates_g"), ("added_sugars_g", "sugars_g")):
        if n.get(part) is None and n.get(whole) == 0:
            n[part] = 0; done.append(f"zero_{whole}:{part}")     # a part cannot exceed its whole
            if isinstance(ps, dict) and ps.get(part) is None and ps.get(whole) == 0:
                ps[part] = 0
    return done


OFF_KEYS = {"energy_kcal": "energy-kcal_100g", "fat_g": "fat_100g", "saturated_fat_g": "saturated-fat_100g", "carbohydrates_g": "carbohydrates_100g",
            "sugars_g": "sugars_100g", "protein_g": "proteins_100g", "sodium_mg": "sodium_100g"}


def complete_off(n):
    """The same arithmetic for tables that use the Open Food Facts / USDA names: a part of a whole that is 0 is 0, and sodium = salt / 2.5.
    Only when the stated energy agrees with the macros, so a 0 that means "not filled in" is not trusted. -> list of what was filled."""
    if not isinstance(n, dict) or not any(v in n for v in OFF_KEYS.values()):
        return []
    g = lambda k: n.get(OFF_KEYS[k]) if isinstance(n.get(OFF_KEYS[k]), (int, float)) else None
    e, f, c, p = (g(k) for k in ("energy_kcal", "fat_g", "carbohydrates_g", "protein_g"))
    done = []
    if g("sodium_mg") is None and isinstance(n.get("salt_100g"), (int, float)):
        n[OFF_KEYS["sodium_mg"]] = round(n["salt_100g"] / 2.5, 4); done.append("salt_over_2.5:sodium_mg")
    if None in (e, f, c, p) or abs(9 * f + 4 * c + 4 * p - e) > max(8, 0.15 * e):
        return done
    if e == 0 and not (f == c == p == 0):
        return done
    for part, whole, v in (("saturated_fat_g", "fat_g", f), ("sugars_g", "carbohydrates_g", c)):
        if v == 0 and g(part) is None:
            n[OFF_KEYS[part]] = 0; done.append(f"zero_{whole}:{part}")
    return done


def nut_missing(n):
    """Python twin of cpdb.nut_missing()."""
    h = (n or {}).get("per_100")
    if not isinstance(h, dict) or (n or {}).get("quality") == "suspect":
        return True
    alt = {"energy_kcal": "energy-kcal_100g", "sugars_g": "sugars_100g", "saturated_fat_g": "saturated-fat_100g", "sodium_mg": "sodium_100g", "protein_g": "proteins_100g"}
    return any(k not in h and alt[k] not in h for k in REQUIRED)
