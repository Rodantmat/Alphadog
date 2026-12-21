"""Shared ingredient / composition / supplement-facts parsing for personal care (INCI), cleaning (generic composition)
and supplements. Pure functions, no network, no DB. Used by reparse_listing_text.py (listing description/specs),
ocr_rescore.py (stored OCR text) and, after review, by ext/ocr_reader.py parse_text() and ext/ocr_batch.py good_ingredients().

Public API
  html_to_text(s)                 -> text with <li>/<br>/<p> turned into newlines, tags and entities removed
  extract(text, lane, source)     -> None | {ingredients, quality, heading, directions, active, inactive, n_items, ratio}
  good_ingredients_lane(t, lane)  -> (ok, ratio, quality)    per-lane vocabulary gate (replaces the food-only gate)
  parse_supp_facts(text)          -> None | dict matching SUPP_FACTS_SCHEMA
Lanes: 'pc' (personal care, INCI), 'clean' (cleaning/household, generic composition), 'supp' (supplements).
Honesty rule: ingredients come only from label/listing text found in our own stored data; nothing is invented, repaired
or translated. Rejecting beats storing a wrong list.
"""
import collections
import html as _html
import json
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------------------------------------- text utils
def fold(s):
    """Lower-case, accent-free, SAME LENGTH as the input (so offsets map back to the original text)."""
    out = []
    for ch in s:
        d = unicodedata.normalize("NFD", ch)
        b = d[0] if d and ord(d[0]) < 128 else ch
        out.append(b.lower() if len(b) == 1 else ch)
    return "".join(out)


def html_to_text(s):
    if not s:
        return ""
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>|</tr>|</h[1-6]>|</ul>|</ol>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "\n", s)
    s = re.sub(r"(?i)</t[dh]>", " | ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = _html.unescape(s).replace("\xa0", " ").replace("\r", "\n")
    s = re.sub(r"[ \t\f\v]+", " ", s)
    s = re.sub(r"[ ]*\n[ ]*", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


# --------------------------------------------------------------------------------------------------- vocabularies
def _load(name):
    p = os.path.join(HERE, "vocab", name + ".txt")
    try:
        with open(p, encoding="utf-8") as f:
            return set(w.strip() for w in f if w.strip())
    except FileNotFoundError:
        return set()


V_PC, V_CLEAN, V_SUPP = _load("pc"), _load("clean"), _load("supp")
# 'inci-ish' tokens that mark nomenclature lists (Latin/English cosmetic names)
INCI_MARK = {"aqua", "water", "parfum", "fragrance", "glycerin", "dimethicone", "phenoxyethanol", "tocopherol", "extract",
             "sodium", "glycol", "alcohol", "acid", "oil", "stearate", "cetyl", "citric", "benzoate", "sorbate", "limonene",
             "linalool", "carbomer", "panthenol", "niacinamide", "hyaluronate", "betaine", "edta", "mica", "cl"}
LANE_VOCAB = {"pc": V_PC, "clean": V_CLEAN | V_PC, "supp": V_SUPP | V_PC}
LANE_MIN_RATIO = {"pc": 0.60, "clean": 0.50, "supp": 0.50}      # listing text: accepted but only >= confidence thresholds are loaded
GATE_RATIO = {"pc": 0.70, "clean": 0.60, "supp": 0.60}           # OCR gate used by good_ingredients_lane (stricter)
WORD = re.compile(r"[a-z]{3,}")


def words(t):
    return WORD.findall(fold(t))


# ---------------------------------------------------------------------------------------------------- headings
HEAD_RX = re.compile(
    r"(?:(?<=\n)|(?<=^)|(?<=[\s.;|•*\-–(\[/]))"
    r"(?P<h>(?:otros\s+|other\s+)?[il1|]ngred[il1]ent(?:e|es|s)?(?:\s+(?:activos?|inactivos?|inertes?|completos?|active|inactive))?"
    r"|ingredients?(?:\s+(?:activos?|inactivos?|active|inactive))?|inci(?:\s+ingredients?)?"
    r"|composicion(?:\s+(?:cualitativa|del\s+producto|completa|quimica|porcentual))?|formula\s+cualitativa(?:\s+(?:basica|secundaria))?"
    r"|componentes?|composition|supplement\s+facts|cada\s+(?:capsula|tableta|tableta\s+recubierta|softgel|gomita|sobre|scoop|porcion|ml|\d+\s*ml)\s+contiene)"
    r"\s*(?:\([^)\n]{0,40}\))?\s*(?::|(?=\s*\n))", re.I)
STOP_RX = re.compile(
    r"(?:\n\s*\n|\n\s*(?:modo\s+de|forma\s+de|como\s+(?:usar|se\s+usa)|advertenc|precauc|contraindic|beneficios?|presentacion|"
    r"caracteristicas?|descripcion|registro|nsoc|invima|fabricad|conserv|almacen|lote|vida\s+util|garantia|origen|marca|contenido|"
    r"indicaciones?|recomendaciones?|instrucciones?|informacion|ficha)\b"
    r"|\b(?:presentacion|presentaci[oó]n|consulte|modo\s+de\s+(?:uso|empleo)|forma\s+de\s+uso|instrucciones?(?:\s+de\s+uso)?|como\s+(?:usar|se\s+usa)|uso\s+recomendado|"
    r"precauci[oó]n(?:es)?|advertencias?|contraindicaci[oó]n(?:es)?|mantenga|manteng(?:a|ase)|fuera\s+del\s+alcance|conserv(?:e|ar|ese)|"
    r"almacen\w*|lote|vence|fabricad[oa]|elaborad[oa]|importad[oa]|distribuid[oa]|ubicad[oa]|hech[oa]\s+en|made\s+in|"
    r"registro\s+sanitario|notificaci[oó]n\s+sanitaria|nsoc?\w*|invima|contenido\s+neto|cont\.?\s*neto|net\s*(?:wt|content)|"
    r"directions?|warnings?|caution|beneficios?|basado\s+en|test(?:ado|ed)\s+dermat)\b)", re.I)
MARKETING = re.compile(
    r"\b(ayuda|ayudan|proporciona|brinda|permite|ideal|gracias|contribuy\w+|favorece|hidrata|nutre|protege|repara|estimula|"
    r"reduce|combate|disfruta|descubre|logra|ofrece|formulad[oa]|enriquecid[oa]|clinicamente|dermatologicamente|resultados?|"
    r"eficaz|eficacia|innovador|tecnologia|exclusiv[oa]|libre\s+de\s+(?:parabenos|sulfatos)|sin\s+(?:parabenos|sulfatos))\b")
TEXTILE = re.compile(r"\b(algodon|poliester|polyester|nylon|nailon|elastano|licra|lycra|spandex|viscosa|poliamida|lana|cuero|"
                     r"plastico|polipropileno|acero|madera|cartulina|papel|metal|vidrio|ceramica|microfibra)\b")
MEDICINE = re.compile(r"\b(excipiente|c\.?b\.?p\.?|cada\s+(?:capsula|tableta|comprimido|ml|\d+\s*ml|\d+\s*g)\s+contiene|"
                      r"principio\s+activo|mg\s+de|\d\s*mg\b.*\d\s*mg\b)")


def _clean_segment(seg):
    seg = seg.strip(" \n\t.,;:-–|•*")
    if "\n" in seg:
        lines = [l.strip(" \t•*-–") for l in seg.split("\n") if l.strip(" \t•*-–")]
        short = sum(len(l) <= 70 for l in lines)
        if len(lines) >= 2 and short == len(lines) and sum("," in l for l in lines) <= len(lines) // 2:
            seg = ", ".join(lines)
        else:
            seg = " ".join(lines)
    seg = re.sub(r"\s+", " ", seg)
    return seg.strip(" .,;:-–|")


def _split_items(seg):
    return [i.strip(" .") for i in re.split(r"\s*[,;]\s*|\s+[•·]\s+", seg) if i.strip(" .")]


def _trim_marketing(seg):
    """Cut a list at the first marketing sentence; None when the marketing starts inside the first items."""
    m = MARKETING.search(fold(seg))
    if not m:
        return seg, False
    head = seg[:m.start()]
    cut = max(head.rfind(","), head.rfind("."), head.rfind(";"))
    head = head[:cut] if cut > 0 else ""
    return (head.strip(" .,;"), True) if len(_split_items(head)) >= 3 else (None, True)


def _lane_check(seg, lane, domain_hint=None):
    """Return (ok, ratio, quality, reason). The segment may be shortened (see _trim_marketing): use check_segment()."""
    r = check_segment(seg, lane)
    return r[0], r[1], r[2], r[3]


def check_segment(seg, lane):
    f = fold(seg)
    seg, partial = _trim_marketing(seg)
    if seg is None:
        return False, 0.0, None, "marketing", None, False
    items = _split_items(seg)
    if len(items) < 2 or (len(items) < 3 and lane != "clean"):
        return False, 0.0, None, "few_items", None, False
    if sum(i.endswith(".") for i in re.split(r"\s*,\s*", seg)) * 2 > len(items) and len(items) <= 12:
        return False, 0.0, None, "key_actives_list", None, False     # 'Glicerina., Palmato..' = highlighted actives
    if re.search(r"(?i)\b(contiene una|mezcla balanceada|a base de|base (?:emoliente|crema)|lista completa|entre otros|product form|shelf life)\b", seg):
        return False, 0.0, None, "prose", None, False
    if sum(len(i) > 60 or len(i.split()) > 9 for i in items) > max(1, len(items) // 6):
        return False, 0.0, None, "long_items", None, False
    f = fold(seg)
    w = words(seg)
    if len(w) < 3:
        return False, 0.0, None, "few_words", None, False
    voc = LANE_VOCAB[lane]
    ratio = sum(x in voc for x in w) / len(w)
    if TEXTILE.search(f) and lane != "supp" and ratio < 0.8:
        return False, ratio, None, "textile", None, False
    if ratio < LANE_MIN_RATIO[lane]:
        return False, ratio, None, "vocab", None, False
    inci = sum(x in INCI_MARK or x in V_PC for x in w) / len(w)
    first = fold(items[0])
    q = "inci" if (re.match(r"(aqua|water|eau)", first) or inci >= 0.7) and re.search(r"[a-z]{4,}", f) and \
        not re.search(r"\b(agua|fragancia|colorante|tensoactivo|conservante)\b", f[:80]) else "generic"
    if MEDICINE.search(f):
        q = "medicine_composition"
    return True, ratio, q, "ok", seg, partial


def good_ingredients_lane(t, lane):
    """Drop-in per-lane replacement for ocr_batch.good_ingredients (lane in pc/clean/supp). Returns (ok, ratio, quality)."""
    if not t or len(t) < 12:
        return False, 0.0, None
    seg = re.sub(r"\s+", " ", t).strip()
    ok, ratio, q, why, _s, partial = check_segment(seg, lane)
    ok = ok and ratio >= GATE_RATIO[lane] and q != "medicine_composition" and not partial
    return ok, ratio, q if ok else why


def _truncate_at_stop(seg):
    p = re.search(r"\s\|\s", seg)            # HTML table cell boundary: the list ends here
    if p and p.start() > 6:
        seg = seg[:p.start()]
    m = STOP_RX.search(seg)
    if m and m.start() > 6:
        seg = seg[:m.start()]
    # quoted footnotes / sentence starts inside OCR lists end the list
    q = re.search(r'["“”]', seg)
    if q and q.start() > 6:
        seg = seg[:q.start()]
    return seg


def extract(text, lane, source="description"):
    """Find the best ingredient/composition list in listing text (HTML allowed). None when nothing trustworthy."""
    if not text or len(text) < 20:
        return None
    t = html_to_text(text) if "<" in text and ">" in text else text.replace("\xa0", " ").replace("\r", "\n")
    t = re.sub(r"[ \t]+", " ", t)
    ft = fold(t)
    best = None
    directions = None
    dm = re.search(r"(?:modo\s+de\s+(?:uso|empleo)|how\s+to\s+use|directions?|forma\s+de\s+uso)\s*:\s*([^\n]{10,300})", ft)
    if dm:
        directions = t[dm.start(1):dm.end(1)].strip()
    found = []
    for m in HEAD_RX.finditer(ft):
        start = m.end()
        raw = t[start:start + 1600].lstrip(" \n\t:")
        raw = _truncate_at_stop(raw)
        seg = _clean_segment(raw)
        if len(seg) < 12:
            continue
        found.append((m.group("h"), seg))
    # active + inactive (Colgate style) are joined
    act = next((s for h, s in found if re.match(r"(ingredientes?|ingredients?)\s+activ|active", fold(h))), None)
    ina = next((s for h, s in found if re.match(r"(ingredientes?|ingredients?)\s+inactiv|inactive|otros|other", fold(h))), None)
    for h, seg in found:
        ok, ratio, q, why, seg2, partial = check_segment(seg, lane)
        seg = seg2 or seg
        if ok and (best is None or len(seg) > len(best["ingredients"])):
            best = {"ingredients": seg, "quality": q, "partial": partial, "lane": lane, "heading": fold(h).strip(), "ratio": round(ratio, 3),
                    "n_items": len(_split_items(seg)), "directions": directions, "source_kind": source}
            best["confidence"] = confidence(best)
    if best and act and ina and act != ina:
        ok1, _, q1, _, _a, _p = check_segment(act, lane)
        ok2, _, q2, _, _b, _p2 = check_segment(ina, lane)
        if ok1 and ok2:
            best["active"], best["inactive"] = act, ina
            best["ingredients"] = "Activos: " + act + "; Inactivos: " + ina
    if best is None:
        best = _aqua_start(t, lane, directions, source)
    return best


def confidence(b):
    """high = safe to load; medium = shown in the CSV for review only (never in the generated SQL)."""
    q, n, r = b["quality"], b["n_items"], b["ratio"]
    if re.match(r"[^,;]{0,45}:", b["ingredients"]) and not b["ingredients"].startswith("Activos:"):
        return "medium"          # 'Multivitamínico y multimineral: ...' = category statement, not a label list
    if q == "medicine_composition":
        return "low"
    if b.get("partial"):
        return "medium"
    ocr = b.get("source_kind", "") in ("ocr", "ocr-v1")      # OCR text carries character noise: stricter vocabulary bar
    hi = 0.9 if ocr else 0.8
    if q == "inci" and n >= 8 and r >= hi:
        return "high"
    if q == "generic" and n >= (3 if b.get("lane") == "clean" else 4) and r >= (0.9 if ocr else 0.7) and b["heading"] != "(aqua-start)":
        return "high"
    if q == "generic" and b["heading"] == "(aqua-start)" and n >= 8 and r >= hi:
        return "high"
    return "medium"


def _aqua_start(t, lane, directions, source):
    """No heading: a comma list that starts with Aqua/Water/Agua/Eau and looks like a full list."""
    if lane not in ("pc", "clean"):
        return None
    for m in re.finditer(r"(?:(?<=^)|(?<=[\s:.;(]))(aqua|water|agua|eau)\b(?:\s*[/(]\s*(?:water|aqua|eau)\)?)?\s*,", fold(t), re.I):
        seg = _clean_segment(_truncate_at_stop(t[m.start():m.start() + 1400]))
        items = _split_items(seg)
        if len(items) < 6:
            continue
        ok, ratio, q, why, seg2, partial = check_segment(seg, lane)
        seg = seg2 or seg
        if ok and q != "medicine_composition":
            return {"ingredients": seg, "quality": q, "partial": partial, "lane": lane, "heading": "(aqua-start)", "ratio": round(ratio, 3),
                    "n_items": len(items), "directions": directions, "source_kind": source,
                    "confidence": confidence({"quality": q, "n_items": len(items), "ratio": round(ratio, 3), "heading": "(aqua-start)", "ingredients": seg, "source_kind": source, "partial": partial, "lane": lane})}
    return None


# ----------------------------------------------------------------------------------------- supplement facts table
SUPP_FACTS_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "supplement_facts",
    "type": "object",
    "required": ["type", "rows", "source"],
    "properties": {
        "type": {"const": "supplement_facts"},
        "serving_size": {"type": ["string", "null"]},
        "servings_per_container": {"type": ["number", "null"]},
        "rows": {"type": "array", "minItems": 1, "items": {
            "type": "object", "required": ["name", "amount", "unit"],
            "properties": {
                "name": {"type": "string"}, "form": {"type": ["string", "null"]},
                "amount": {"type": "number", "minimum": 0},
                "unit": {"enum": ["mg", "mcg", "g", "IU", "kcal", "ml", "CFU"]},
                "dv_pct": {"type": ["number", "null"]},
                "dv_basis": {"enum": ["computed", "not_established", None]},
                "dv_consistent": {"type": ["boolean", "null"]},
                "unit_repaired": {"type": "boolean"}}}},
        "other_ingredients": {"type": ["string", "null"]},
        "directions": {"type": ["string", "null"]},
        "warnings": {"type": ["string", "null"]},
        "rows_rejected": {"type": "integer"},
        "table_kind": {"enum": ["supplement", "micronutrient_panel"]},
        "confidence": {"enum": ["high", "medium"]},
        "source": {"enum": ["ocr-v1", "dsld", "page", "listing"]},
    },
}

TRIGGER = re.compile(r"supplement facts|datos de suplemento|informaci[oó]n suplementaria|tama[nñ]o de (?:la )?porci[oó]n|serving size|"
                     r"porciones por envase|servings? per container|cada (?:c[aá]psula|tableta|softgel|gomita|sobre|scoop|porci[oó]n)\s+(?:contiene|aporta)|"
                     r"%\s*(?:vd|vdr|dv|idr|valor diario|daily value)", re.I)
# canonical nutrient dictionary: (regex on folded name, canonical name, default unit family, reference DVs (new/old US, RIEN approx))
NUTRIENTS = [
    (r"vitamin(?:a)?\s*a\b|retinol|beta.?carotene", "Vitamina A", None),
    (r"vitamin(?:a)?\s*c\b|ascorb", "Vitamina C", (60, 90)),
    (r"vitamin(?:a)?\s*d\d?\b|colecalciferol|cholecalciferol", "Vitamina D", None),
    (r"vitamin(?:a)?\s*e\b|tocofer|tocopher", "Vitamina E", None),
    (r"vitamin(?:a)?\s*k\d?\b|fitonadiona", "Vitamina K", (80, 120)),
    (r"vitamin(?:a)?\s*b.?1\b|thiamin|tiamina", "Vitamina B1", (1.2, 1.5)),
    (r"vitamin(?:a)?\s*b.?2\b|riboflav", "Vitamina B2", (1.3, 1.7)),
    (r"vitamin(?:a)?\s*b.?3\b|niacin|niacina", "Vitamina B3", (16, 20)),
    (r"vitamin(?:a)?\s*b.?5\b|pantothen|pantot[eé]nico", "Vitamina B5", (5, 10)),
    (r"vitamin(?:a)?\s*b.?6\b|piridox|pyridox", "Vitamina B6", (1.7, 2)),
    (r"vitamin(?:a)?\s*b.?12\b|cobalamin|cobalamina", "Vitamina B12", (2.4, 6)),
    (r"biotin", "Biotina", (30, 300)),
    (r"folic|folat|folato|acido folico", "Folato", (400, 680)),
    (r"calcium|calcio", "Calcio", (1000, 1300)),
    (r"magnesium|magnesio", "Magnesio", (400, 420)),
    (r"\bzinc\b|\bcinc\b", "Zinc", (11, 15)),
    (r"\biron\b|hierro", "Hierro", (14, 18)),
    (r"iodine|yodo", "Yodo", (150, 150)),
    (r"seleni", "Selenio", (55, 70)),
    (r"copper|cobre", "Cobre", (0.9, 2)),
    (r"manganes", "Manganeso", (1.8, 2.3)),
    (r"chromium|cromo", "Cromo", (35, 120)),
    (r"molybden|molibden", "Molibdeno", (45, 75)),
    (r"potassium|potasio", "Potasio", (3500, 4700)),
    (r"sodium|sodio", "Sodio", (2400, 2300)),
    (r"phosph|f[oó]sforo", "Fosforo", (1000, 1250)),
    (r"creatin", "Creatina", None), (r"glutamin", "Glutamina", None), (r"leucin", "Leucina", None),
    (r"isoleucin", "Isoleucina", None), (r"valin", "Valina", None), (r"citrullin|citrulin", "Citrulina", None),
    (r"arginin", "Arginina", None), (r"beta.?alanin", "Beta-alanina", None), (r"bcaa", "BCAA", None),
    (r"caffein|cafeina", "Cafeina", None), (r"taurin", "Taurina", None), (r"protein|proteina", "Proteina", (50, 50)),
    (r"collagen|colageno", "Colageno", None), (r"omega", "Omega", None), (r"\bepa\b", "EPA", None), (r"\bdha\b", "DHA", None),
    (r"coq10|coenzima|coenzyme", "CoQ10", None), (r"curcum|turmeric|curcuma", "Curcuma", None), (r"ashwagandha", "Ashwagandha", None),
    (r"melatonin", "Melatonina", None), (r"probiotic|lactobac|bifidobac", "Probiotico", None), (r"fib(?:er|ra)", "Fibra", (25, 28)),
    (r"calories|calorias|energy|energia", "Calorias", None), (r"total fat|grasa total|grasas totales", "Grasa total", (65, 78)),
    (r"carbohydr|carbohidr", "Carbohidratos", (275, 300)), (r"sugars?|azucares", "Azucares", None), (r"cholesterol|colesterol", "Colesterol", (300, 300)),
]
NUT_RX = [(re.compile(p), n, ref) for p, n, ref in NUTRIENTS]
UNIT_MAP = {"mg": "mg", "ma": "mg", "mq": "mg", "mcg": "mcg", "µg": "mcg", "μg": "mcg", "ug": "mcg", "g": "g", "iu": "IU", "ui": "IU",
            "kcal": "kcal", "ml": "ml", "cfu": "CFU", "ufc": "CFU"}
MACRO = {"Calorias", "Grasa total", "Carbohidratos", "Azucares", "Colesterol", "Fibra", "Sodio", "Proteina"}
# units a nutrient can legitimately be printed in (rejects OCR unit slips such as 'Vitamina A 50 mg', 'Azucares 12 mcg')
UNIT_OK = {"Calorias": {"kcal"}, "Grasa total": {"g"}, "Carbohidratos": {"g"}, "Azucares": {"g"}, "Fibra": {"g"}, "Proteina": {"g"},
           "Colesterol": {"mg"}, "Sodio": {"mg", "g"}, "Potasio": {"mg", "g"}, "Calcio": {"mg"}, "Magnesio": {"mg"}, "Zinc": {"mg"},
           "Hierro": {"mg"}, "Fosforo": {"mg"}, "Cobre": {"mg", "mcg"}, "Manganeso": {"mg", "mcg"}, "Yodo": {"mcg"}, "Selenio": {"mcg"},
           "Cromo": {"mcg"}, "Molibdeno": {"mcg"}, "Vitamina A": {"mcg", "IU"}, "Vitamina C": {"mg"}, "Vitamina D": {"mcg", "IU"},
           "Vitamina E": {"mg", "IU"}, "Vitamina K": {"mcg"}, "Vitamina B1": {"mg"}, "Vitamina B2": {"mg"}, "Vitamina B3": {"mg"},
           "Vitamina B5": {"mg"}, "Vitamina B6": {"mg"}, "Vitamina B12": {"mcg"}, "Biotina": {"mcg", "mg"}, "Folato": {"mcg"}}
UNIT_REF = {("Vitamina A", "mcg"): (900, 800), ("Vitamina A", "IU"): (5000, 3000), ("Vitamina D", "mcg"): (20, 15, 10, 5),
            ("Vitamina D", "IU"): (800, 600, 400, 200), ("Vitamina E", "mg"): (15, 22.4, 30, 10), ("Vitamina E", "IU"): (30, 22.4)}
STRICT_ACTIVE_EXCL = MACRO | {"Calcio", "Potasio", "Hierro", "Fosforo", "Magnesio", "Zinc", "Cobre", "Manganeso", "Yodo", "Selenio", "Cromo", "Molibdeno"}
MAX_AMOUNT = {"g": 250, "mg": 25000, "mcg": 20000, "kcal": 900, "IU": 100000, "ml": 1000, "CFU": 1e12}
ROW_RX = re.compile(
    r"(?P<name>[A-Za-zÁÉÍÓÚÑáéíóúñ][A-Za-zÁÉÍÓÚÑáéíóúñ0-9()'’\-/ ,.]{1,90}?)\s+"
    r"(?P<amt>\d{1,5}(?:[.,]\d{1,3})?)\s*(?P<unit>mg|mcg|µg|μg|ug|g|iu|ui|kcal|ml|cfu|ufc|ma|mq)\b"
    r"(?:\s*(?P<dv>\d{1,5}(?:[.,]\d+)?)\s*%|\s*(?P<star>\*+|†|‡))?", re.I)
STOP_FACTS = re.compile(r"(?:other ingredients|otros ingredientes|ingredientes:|ingredients:|directions?|modo de uso|suggested use|"
                        r"uso sugerido|warnings?|advertencias?|precauci|mezclar|\*\s*daily value|\*\s*valor diario|"
                        r"storage|almacen)", re.I)


def _num(s):
    return float(s.replace(",", ".")) if s else None


def _canon(name):
    f = fold(name)
    best = None
    for rx, canon, ref in NUT_RX:
        m = rx.search(f)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), canon, ref, m)
    return best


def _clean_row_name(raw):
    s = re.sub(r"\s+", " ", raw).strip(" ,.:-/|")
    # drop the Spanish translation tail of the previous row ('... (como Acido L-Ascórbico) Niacin ...')
    tails = list(re.finditer(r"\((?:como|de|as)\s[^)]*\)", s, re.I))
    if tails:
        s = s[tails[-1].end():].strip(" ,.:-/|") or s
    if "/" in s:                       # 'Magnesium / Magnesio' -> first language
        s = s.split("/")[0].strip()
    return s


def parse_supp_facts(text, source="ocr-v1"):
    """Parse a (possibly OCR-collapsed) supplement/nutrition facts block. None unless it passes the plausibility rules."""
    if not text:
        return None
    t = re.sub(r"\s+", " ", text)
    tm = TRIGGER.search(t)
    if not tm:
        return None
    ft = fold(t)
    out = {"type": "supplement_facts", "serving_size": None, "servings_per_container": None, "rows": [], "other_ingredients": None,
           "directions": None, "warnings": None, "rows_rejected": 0, "source": source}
    m = re.search(r"(?:serving size|tamano de (?:la )?porcion)\s*:?\s*([^/]{1,40}?\(?\s*\d+[.,]?\d*\s*(?:g|ml|mg)\)?)", ft)
    if m:
        out["serving_size"] = t[m.start(1):m.end(1)].strip(" :")
    else:
        m2 = re.search(r"(?:serving size|tamano de (?:la )?porcion)\s*:?\s*(\d+[^/]{0,24})", ft)
        if m2:
            out["serving_size"] = t[m2.start(1):m2.end(1)].strip(" :")
    m = re.search(r"(?:servings? per container|porciones? por envase)\s*:?\s*(?:aprox\.?\s*)?(\d{1,4})", ft)
    if m:
        out["servings_per_container"] = float(m.group(1))
    m = re.search(r"(?:other ingredients|otros ingredientes)\s*:\s*(.{5,400}?)(?:directions|modo de uso|warning|advertencia|precauci|$)", ft)
    if m:
        out["other_ingredients"] = t[m.start(1):m.end(1)].strip(" .;")
    m = re.search(r"(?:directions|modo de uso|suggested use|uso sugerido)\s*:?\s*(.{10,300}?)(?:warning|advertencia|precauci|store|almacen|$)", ft)
    if m:
        out["directions"] = t[m.start(1):m.end(1)].strip(" .;")
    block = t[tm.start():]
    sm = STOP_FACTS.search(ft[tm.start():])
    # only cut at 'other ingredients' style stops that come after at least some rows
    cut = None
    for sm in STOP_FACTS.finditer(ft[tm.start():]):
        if sm.start() > 120:
            cut = sm.start()
            break
    if cut:
        block = block[:cut]
    seen_amounts = []
    for m in ROW_RX.finditer(block):
        name = _clean_row_name(m.group("name"))
        hit = _canon(name)
        if not hit:
            out["rows_rejected"] += 1
            continue
        _, canon, ref, _m = hit
        unit_raw = m.group("unit").lower()
        unit = UNIT_MAP[unit_raw]
        amount = _num(m.group("amt"))
        row = {"name": canon, "form": None, "amount": amount, "unit": unit, "dv_pct": None, "dv_basis": None, "dv_consistent": None}
        if unit_raw in ("ma", "mq"):
            row["unit_repaired"] = True        # OCR 'mg' misread; only kept when the %VD agrees (below) or no %VD is printed
        fm = re.search(r"\((?:as|como|from|de)\s+([^)]{2,60})\)", name, re.I)
        if fm:
            row["form"] = fm.group(1).strip()
        if m.group("dv"):
            dv = _num(m.group("dv"))
            row["dv_pct"] = dv
            row["dv_basis"] = "computed"
            ref = UNIT_REF.get((canon, unit), ref)
            if dv > 1500:
                out["rows_rejected"] += 1
                continue
            if ref and dv and amount:
                implied = amount / (dv / 100.0)
                if canon in ("Vitamina B12", "Folato", "Biotina") and unit == "mg":
                    implied *= 1000
                okref = any(abs(implied - r) / r <= 0.15 for r in ref if r)
                row["dv_consistent"] = okref
                if not okref:
                    out["rows_rejected"] += 1
                    continue
        elif m.group("star"):
            row["dv_basis"] = "not_established"
        if unit_raw in ("ma", "mq") and row["dv_consistent"] is not True:
            out["rows_rejected"] += 1
            continue
        if canon in UNIT_OK and unit not in UNIT_OK[canon]:
            out["rows_rejected"] += 1                # unit slip (OCR)
            continue
        if amount > MAX_AMOUNT.get(unit, 1e12) or (canon not in MACRO and amount <= 0):
            out["rows_rejected"] += 1
            continue
        seen_amounts.append(amount)
        out["rows"].append(row)
    # same number copied into 3+ rows = column mix-up (same guard as the food reader)
    big = [a for a in seen_amounts if a > 2.5]
    if len(big) >= 3 and max(big.count(a) for a in set(big)) >= 3:
        return None
    # merge duplicates (bilingual repeats)
    uniq, keys = [], set()
    for r in out["rows"]:
        k = (r["name"], r["amount"], r["unit"])
        if k not in keys:
            keys.add(k)
            uniq.append(r)
    out["rows"] = uniq
    # one value per nutrient: a repeated name with a different amount is a column/row mix-up -> drop all of its rows
    names = collections.Counter(r["name"] for r in out["rows"])
    dup = {n for n, c in names.items() if c > 1}
    if dup:
        out["rows_rejected"] += sum(names[n] for n in dup)
        out["rows"] = [r for r in out["rows"] if r["name"] not in dup]
    active = [r for r in out["rows"] if r["name"] not in MACRO]
    if not active or len(out["rows"]) < 2:
        return None          # macro-only tables are food nutrition panels, handled by the food reader, not supplement facts
    strict = [r for r in out["rows"] if r["name"] not in STRICT_ACTIVE_EXCL]
    explicit = bool(re.search(r"supplement facts|datos de suplemento|informaci[oó]n suplementaria", t, re.I))
    if not explicit and len(strict) < 2:
        return None          # a food label with a trace of Vitamin A / iron is not a supplement-facts table
    out["table_kind"] = "supplement" if explicit else "micronutrient_panel"
    out["type"] = "supplement_facts"
    out["confidence"] = "high" if (explicit and out["rows_rejected"] == 0 and len(out["rows"]) >= 3 and out["serving_size"]) else "medium"
    return out


def validate_supp_facts(d):
    """Tiny schema check (no jsonschema dependency needed)."""
    if not isinstance(d, dict) or d.get("type") != "supplement_facts" or not d.get("rows"):
        return False
    for r in d["rows"]:
        if not isinstance(r.get("name"), str) or not isinstance(r.get("amount"), (int, float)) or r.get("unit") not in \
                ("mg", "mcg", "g", "IU", "kcal", "ml", "CFU"):
            return False
    return True


if __name__ == "__main__":
    print(json.dumps(SUPP_FACTS_SCHEMA, indent=1))
