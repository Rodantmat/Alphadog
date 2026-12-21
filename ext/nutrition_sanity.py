"""Data-fault guards for a per-100 nutrition table (ocr key style: energy_kcal, fat_g, sodium_mg ...).

Python twin of the SQL in ext/sql/nutrition_100_view.sql and of the logged repairs in cpdb.nutrition_fix_log, so
that new loads (ocr_batch, load.py) never write the faults the view and the one-off repairs had to remove.
sanitize_per100(n, name, category, serving_g, serving_unit, is_liquid) -> (clean_table, [rules applied])
Never invents data: a value that cannot be repaired from the row itself is dropped (honest-missing).
"""
import re

SEASONING = re.compile(r"(^|[^a-z])(sal|sales|sazon\w*|condimento\w*|adobo|caldo|salsa\w*|sopa\w*|crema de|cubos?|mccormick|badia|tajin|"
                       r"aceitunas?|pepinill\w*|encurtido\w*|soya|soja|salmuera|vinagre|curry|seasoning|sauce|pepper|garlic|salt|broth|"
                       r"bouillon|consome|sazonador\w*)([^a-z]|$)", re.I)
WET = re.compile(r"(^|[^a-z])(leche|yogur|yogurt|kumis|jugo|n[eé]ctar|gaseosa|refresco|agua|bebida|avena)([^a-z]|$)", re.I)
NOT_WET = re.compile(r"snack|queso|deshidrat|pasaboca|arroz|pasta|chicharr|cereal|galleta", re.I)
DAIRYISH = re.compile(r"leche|yogur|yogurt|kumis|avena|soya|soja|almendra|caf[eé]|caldo|sopa|crema|kefir|malteada", re.I)
WATERTEA = re.compile(r"(agua|[^a-z]te[^a-z]|t[eé] |cafe|caf[eé]|infusi|arom[aá]tica|zero|sin az[uú]car|light)", re.I)
DENSE = re.compile(r"papas|papitas|snack|pasaboca|doritos|cheetos|galleta|chocolate|cereal|granola|chitos|chicharr|wafer|oblea|caramelo|gomas|"
                   r"bombon|ponqu[eé]|torta|barra|mani|nueces|cracker|tostada|pan |harina|avena|arroz|pasta|spaghetti", re.I)
NOT_DENSE = re.compile(r"bebida|leche|yogur|gaseosa|jugo|helado|polvo|mezcla|taza|quesito|queso", re.I)
MILK = re.compile(r"leche", re.I)
NOT_MILK = re.compile(r"polvo|klim|condensada|evaporada|crema|chocolat|sabor|queso|cereal|kumis|yogur|avena|almendra|soya|arroz|coco|milo|nido|formula|ensure|lactogeno|nan ", re.I)
G_KEYS = ("fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "sugars_g", "added_sugars_g", "fiber_g", "protein_g")


def _num(n, k):
    v = n.get(k)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def atwater(n):
    f, c, p = _num(n, "fat_g"), _num(n, "carbohydrates_g"), _num(n, "protein_g")
    return None if None in (f, c, p) else 9 * f + 4 * c + 4 * p


def _scale(n, factor):
    out = {}
    for k, v in n.items():
        out[k] = round(v * factor, 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "energy_kcal" else v
    a = atwater(out)
    if a is not None:
        out["energy_kcal"] = round(a)
    return out


def sanitize_per100(n, name="", category="", serving_g=None, serving_unit="g", is_liquid=False, per_serving_present=False):
    n = dict(n or {})
    rules = []
    nm = name or ""
    text = nm + " " + (category or "")
    # (d) per-serving values stored under per_100
    if serving_g and 5 <= serving_g <= 400 and not per_serving_present:
        a = atwater(n)
        if serving_unit == "g" and serving_g <= 80 and a is not None and a < 250 and DENSE.search(nm) and not NOT_DENSE.search(nm) \
                and 350 <= a * 100 / serving_g <= 650:
            n = _scale(n, 100.0 / serving_g)
            rules.append("per_serving_under_per_100")
        elif serving_unit == "ml" and 100 <= serving_g <= 400 and MILK.search(nm) and not NOT_MILK.search(nm) and is_liquid \
                and (_num(n, "protein_g") or 0) > 4.2:
            sc = _scale(n, 100.0 / serving_g)
            c0, c1 = _num(n, "carbohydrates_g"), _num(sc, "carbohydrates_g")
            if c0 is not None and 4 <= c0 <= 6 and c1 is not None and c1 < 3.5:      # lactose column already per 100 ml
                sc["carbohydrates_g"] = c0
                sc["energy_kcal"] = round(atwater(sc))
            if 0 <= (_num(sc, "fat_g") or 0) <= 4.5 and 2.8 <= (_num(sc, "protein_g") or 0) <= 3.8:
                n = sc
                rules.append("milk_per_serving_to_100")
    # impossible gram values
    for k in G_KEYS:
        v = _num(n, k)
        if v is not None and (v > 100 or v < 0):
            n.pop(k)
            rules.append("gram_value_over_100_nulled")
    # kJ typed in kcal
    k = _num(n, "energy_kcal")
    a = atwater(n)
    if k is not None and k > 950:
        if a and abs(k / 4.184 - a) / a <= 0.25:
            n["energy_kcal"] = round(k / 4.184)
            rules.append("kj_typed_in_kcal_converted")
        else:
            n.pop("energy_kcal")
            rules.append("kcal_over_950_nulled")
    # energy exactly 100 = OCR placeholder
    k = _num(n, "energy_kcal")
    if k == 100:
        a = atwater(n)
        if a is None:
            n.pop("energy_kcal"); rules.append("kcal100_unreliable_null")
        elif a >= 20 and abs(a - 100) > 15:
            n["energy_kcal"] = round(a); rules.append("kcal100_recomputed")
        elif a < 20:
            if WATERTEA.search(text):
                n["energy_kcal"] = 0; rules.append("kcal100_zero_macros_zero")
            else:
                n.pop("energy_kcal"); rules.append("kcal100_zero_macros_null")
    # sodium
    na = _num(n, "sodium_mg")
    if na is not None:
        seas = bool(SEASONING.search(text))
        wet = bool(WET.search(nm)) and not NOT_WET.search(nm)
        if na > 40000 or (na > 5000 and not seas) or (wet and not seas and na > 1000):
            n.pop("sodium_mg"); rules.append("sodium_implausible_nulled")
    # drink declaring 0 g sugar with energy
    k, s = _num(n, "energy_kcal"), _num(n, "sugars_g")
    if is_liquid and s == 0 and k is not None and 40 <= k <= 950 and (_num(n, "protein_g") or 0) <= 1.5 \
            and (_num(n, "fat_g") or 0) <= 1 and not DAIRYISH.search(nm):
        cand = max(_num(n, "carbohydrates_g") or 0, _num(n, "added_sugars_g") or 0)
        if cand > 0 and abs(4 * cand - k) / k <= 0.3:
            n["sugars_g"] = cand; rules.append("drink_sugar_from_carbs")
        else:
            n.pop("sugars_g"); rules.append("drink_sugar_zero_nulled")
    return n, rules
