"""Own label reader (no paid AI): OCR (Tesseract spa+eng for text, RapidOCR boxes for table layout) + rule parser.
Extracts ingredients, allergen statements (contains / may contain), sanitary registration, warning seals, claims,
nutrition per 100 g/ml and per serving (inline text form and two-column table form), serving size, net quantity.
Usage (library): parse_image(path_or_bytes) -> dict ; CLI: python ocr_reader.py img1.jpg [img2 ...]
"""
import re
import sys
import unicodedata

import cv2
import numpy as np
import pytesseract

try:
    from rapidocr_onnxruntime import RapidOCR
    _RAPID = RapidOCR()
except Exception:  # table parsing degrades to text-only
    _RAPID = None


def strip_acc(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def flatten(a):
    """Any decoded image -> 8-bit BGR. Transparent PNGs (very common on maker sites) are put on WHITE:
    reading them as plain colour turns the transparent background black and the dark label text vanishes."""
    if a.dtype != np.uint8:
        a = (a / 257).astype(np.uint8) if a.dtype == np.uint16 else cv2.convertScaleAbs(a)
    if a.ndim == 2:
        return cv2.cvtColor(a, cv2.COLOR_GRAY2BGR)
    if a.shape[2] == 4:
        alpha = a[:, :, 3:4].astype(np.float32) / 255.0
        rgb = a[:, :, :3].astype(np.float32)
        return (rgb * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
    if a.shape[2] == 2:  # gray + alpha
        alpha = a[:, :, 1:2].astype(np.float32) / 255.0
        g = a[:, :, :1].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)
        return cv2.cvtColor(g.astype(np.uint8), cv2.COLOR_GRAY2BGR)
    return a[:, :, :3]


def load(img, side=2000):
    if isinstance(img, (bytes, bytearray)):
        a = cv2.imdecode(np.frombuffer(img, np.uint8), cv2.IMREAD_UNCHANGED)
    else:
        a = cv2.imread(img, cv2.IMREAD_UNCHANGED)
    if a is None:
        return None
    a = flatten(a)
    h, w = a.shape[:2]
    s = side / max(h, w)
    return cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)


def ocr_text(a):
    g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    txt = pytesseract.image_to_string(g, lang="spa+eng", config="--psm 3")
    # white-on-dark labels: also try inverted and keep the richer result
    inv = pytesseract.image_to_string(255 - g, lang="spa+eng", config="--psm 3")
    return txt if len(re.findall(r"[a-zA-Z]{3,}", txt)) >= len(re.findall(r"[a-zA-Z]{3,}", inv)) else inv


# ---------------------------------------------------------------- nutrient vocabulary
NUTR = [  # key, regex on accent-free lowercase label
    ("energy_kcal", r"calor[i1]as|energ[i1]a|kcal|calories"),
    ("fat_g", r"grasa total|grasa(?! sat| trans| mono| poli)|total fat|lipidos|fat\b"),
    ("saturated_fat_g", r"saturad|sat\.? fat|grasa sat"),
    ("trans_fat_g", r"trans"),
    ("carbohydrates_g", r"c?arbohidrat|carb\.|hidratos de carbono|carbohydrate"),
    ("fiber_g", r"fibra|fiber|fibre"),
    ("sugars_g", r"azucares totales|azucar(?!es anad)|total sugars|sugars"),
    ("added_sugars_g", r"anadid|added sugar"),
    ("protein_g", r"prote[i1]na|protein|rote[i1]na"),
    ("sodium_mg", r"sodio|sodium"),
    ("polyols_g", r"polialcohol|sugar alcohol"),
    ("cholesterol_mg", r"colesterol|cholesterol"),
]
NUM = r"(?P<lt><\s*)?(?P<v>\d{1,4}(?:[.,]\d{1,3})?)\s*(?P<u>mg|g|kcal|kj|ug|µg|mcg)?"


def to_num(s):
    s = s.replace(",", ".")
    if s.count(".") > 1:
        s = s.replace(".", "", s.count(".") - 1)
    try:
        return float(s)
    except ValueError:
        return None


def norm_unit(key, val, unit):
    if val is None:
        return None
    unit = (unit or "").lower()
    if key.endswith("_mg"):
        return val * 1000 if unit == "g" else val
    if key.endswith("_g"):
        return val / 1000 if unit == "mg" else val
    if key == "energy_kcal" and unit == "kj":
        return round(val / 4.184, 1)
    return val


def parse_inline(txt):
    """'Información Nutricional (100 g): Calorías 292 kcal, Grasa 20 g, ...' and the (porción) twin."""
    t = strip_acc(txt).lower().replace("\n", " ")
    out = {}
    m100 = re.search(r"(informacion nutricional|nutrition facts)\s*\(?\s*(100\s*(g|ml)|por 100)", t)
    mpor = re.search(r"(informacion nutricional|nutrition facts)\s*\(?\s*porci", t)
    segs = []
    if m100:
        end = mpor.start() if mpor and mpor.start() > m100.start() else len(t)
        segs.append(("per_100", t[m100.end():end][:600]))
    if mpor:
        segs.append(("per_serving", t[mpor.end():][:600]))
    for name, seg in segs:
        d = {}
        for key, rx in NUTR:
            m = re.search(r"(" + rx + r")[^0-9<]{0,20}" + NUM, seg)
            if m:
                v = norm_unit(key, to_num(m.group("v")), m.group("u") or ("mg" if key.endswith("_mg") else "g"))
                if v is not None:
                    d[key] = v
        if len(d) >= 3:
            out[name] = d
    return out


def parse_serving_text(txt):
    """Single-column labels (old Res. 333 'Cantidad por porción ... Grasa Total 4 g 6%' and new ones whose
    per-100 column was lost): read the FIRST value after each nutrient label as the per-serving amount.
    Returns (per_serving dict, serving_g)."""
    t = strip_acc(txt).lower().replace("\n", " ")
    t = re.sub(r"(\d+[.,]\d)9(?=[\s|%]|$)", r"\1g", t)        # OCR reads 'g' as '9' after a decimal ('5,79' -> '5,7g')
    m = re.search(r"(informacion nutricional|nutrition facts|datos de nutricion)", t)
    if not m:
        return {}, None, None
    seg = t[m.end():m.end() + 1500]
    sg = None
    ms = re.search(r"porcion[^()]{0,40}?\((?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml)\s*\)", seg) \
        or re.search(r"porcion\s*:?\s*(\d+[.,]?\d*)\s*(g|ml)\b", seg)
    if ms:
        sg = to_num(ms.group(1))
    d = {}
    m_e = re.search(r"\((\d{1,4})\s*kcal\)", seg) or re.search(r"calorias(?! de grasa)(?! \(kcal\) —)[^0-9]{0,25}(\d{1,4})\b", seg)
    if m_e:
        d["energy_kcal"] = float(m_e.group(1))
    for key, rx in NUTR:
        if key == "energy_kcal":
            continue
        for m in re.finditer(r"(" + rx + r")[^0-9<%]{0,25}" + NUM, seg):
            if m.group("u") in (None, "kcal", "kj"):
                continue
            v = norm_unit(key, to_num(m.group("v")), m.group("u"))
            if v is not None:
                d[key] = v
            break
    # new-format labels put the per-100 column FIRST: then these first values are per 100 g/ml
    basis = "per_100" if re.search(r"\b100\s*(g|ml)\b|por 100", seg[:300]) else "per_serving"
    return (d if len(d) >= 3 else {}), sg, basis


HEADER_RX = re.compile(r"100\s*(g|ml)|por\s*100|porci|porcn|prcion|serving|%\s*vd|% dv")
VAL_RX = re.compile(r"(?P<lt><\s*)?(?P<v>\d{1,4}(?:[.,]\d{1,3})?)\s*(?P<u>mg|g|kcal|kj|ug|µg|μg|mcg)?", re.I)


def _split_concat(digits, ratio):
    """'483143' (per 100 | per serving glued together, no units): pick the split whose left/right ratio is closest to
    100/serving_g. Returns (left, right) or None."""
    best = None
    for i in range(1, len(digits)):
        l, r = digits[:i], digits[i:]
        if (len(l) > 1 and l[0] == "0") or (len(r) > 1 and r[0] == "0"):
            continue
        a, b = float(l), float(r)
        if b == 0:
            continue
        err = abs(a / b - ratio) / ratio
        if best is None or err < best[0]:
            best = (err, a, b)
    return (best[1], best[2]) if best and best[0] < 0.2 else None


def parse_table(a):
    """Two-column table ('Por 100 g' | 'Por porción') from RapidOCR boxes (2026-12-20 rewrite after the owner's test):
    - header boxes are never values (the old code read the '100' of 'Por 100 g' as kcal),
    - value columns come from where the numbers actually sit (headers are often merged into one box),
    - boxes holding two values ('110mg33mg', '3.9g1.2g', '483143') are split; unit-less glued numbers are split
      at the point whose ratio matches 100 / serving size,
    - Colombian Res. 810 tables put 'por 100 g' first (left) and 'por porción' second."""
    if _RAPID is None:
        return {}
    res, _ = _RAPID(a)
    if not res:
        return {}
    boxes = []
    for pts, text, conf in res:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        boxes.append(dict(raw=text, t=strip_acc(text).lower().replace("μ", "u").replace("µ", "u"), x=(min(xs) + max(xs)) / 2,
                          y=(min(ys) + max(ys)) / 2, h=max(ys) - min(ys), x0=min(xs), x1=max(xs)))
    r = {}
    # serving size from the boxes ('Tamano de porcion: Aprox.10 uds. (30 g)')
    sg = None
    for b in boxes:
        m = re.search(r"porci.n[^()]{0,40}\((?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml)\)", b["t"]) or \
            re.search(r"(?:tamano|porcion)[^0-9]{0,30}(\d+[.,]?\d*)\s*(g|ml)\b", b["t"])
        if m:
            sg = to_num(m.group(1)); r["serving_g"] = sg
            break
    # column headers are short ('Por 100 g', 'Por porción'); 'Tamaño de porción: ...' lines (often OCR'd without
    # their first letter, 'amano de porcion') carry a ':' or a quantity word and are not headers
    heads = [b for b in boxes if HEADER_RX.search(b["t"]) and not re.search(r"amano|umero|envase|:|paquete|uds|unid", b["t"])
             and len(b["t"]) <= 28]
    if not heads:
        return r
    head_y = min(b["y"] for b in heads)
    head_x0 = min(b["x0"] for b in heads)
    labels = []
    for key, rx in NUTR:
        # labels sit LEFT of the value columns (ingredient text printed beside the table also says 'aceite', 'sodio'...)
        for b in sorted(boxes, key=lambda b: b["y"]):
            if re.search(rx, b["t"]) and not re.match(r"^[<\d]", b["t"]) and b not in heads and b["y"] > head_y - 2 * b["h"] \
                    and b["x"] < head_x0:
                labels.append((key, b)); break
    if len(labels) < 3:
        return r
    lab_x1 = max(b["x1"] for _, b in labels if b["x1"] < a.shape[1] * 0.75) if labels else 0
    # value tokens: (x, y, h, value, unit, digits)
    toks = []
    for b in boxes:
        if b in heads or b["x0"] < lab_x1 - 10 or b["y"] < head_y - b["h"] or b["x0"] > max(h["x1"] for h in heads) + 150:
            continue
        found = list(VAL_RX.finditer(b["t"]))
        found = [m for m in found if m.group("v")]
        if not found or re.search(r"[a-z]{4,}", re.sub(r"kcal|mg|ug|mcg|er\b", "", b["t"])):
            continue
        w = b["x1"] - b["x0"]
        if len(found) >= 2 and not any(m.group("u") for m in found[:2]) and sg:
            # '4831 43' = '483|143' read with the space in the wrong place: re-split the joined digits by the ratio
            jd = "".join(m.group("v") for m in found[:2])
            a0, b0 = to_num(found[0].group("v")), to_num(found[1].group("v"))
            if jd.isdigit() and b0 and abs(a0 / b0 - 100.0 / sg) / (100.0 / sg) > 0.5:
                sp = _split_concat(jd, 100.0 / sg)
                if sp:
                    for i, v in enumerate(sp):
                        toks.append(dict(x=b["x0"] + w * (0.25 if i == 0 else 0.75), y=b["y"], h=b["h"], v=v, u="", lt=False, glued=False))
                    continue
        if len(found) >= 2:
            for i, m in enumerate(found[:2]):
                toks.append(dict(x=b["x0"] + w * (0.25 if i == 0 else 0.75), y=b["y"], h=b["h"], v=to_num(m.group("v")),
                                 u=(m.group("u") or "").lower(), lt=bool(m.group("lt")), glued=False))
        else:
            m = found[0]
            toks.append(dict(x=b["x"], y=b["y"], h=b["h"], v=to_num(m.group("v")), u=(m.group("u") or "").lower(),
                             lt=bool(m.group("lt")), glued=not m.group("u") and "." not in m.group("v") and "," not in m.group("v")
                             and len(m.group("v")) >= 4, digits=m.group("v"), x0=b["x0"], x1=b["x1"]))
    if not toks:
        return r
    # two value columns: largest gap in the sorted x of single tokens
    xs = sorted(t["x"] for t in toks if not t.get("glued"))
    col = None
    if len(xs) >= 4:
        gaps = [(xs[i + 1] - xs[i], i) for i in range(len(xs) - 1)]
        g, i = max(gaps)
        if g > 40:
            left = xs[:i + 1]; right = xs[i + 1:]
            col = (sum(left) / len(left), sum(right) / len(right))
    ratio = 100.0 / sg if sg else None
    out100, outpor = {}, {}
    # each value token belongs to the label row nearest to it in y (labels sit at their row's left; tilted photos
    # make a fixed y-window pick up the neighbouring row)
    lab_ys = [(lab["y"], key) for key, lab in labels]
    for t in toks:
        t["row"] = min(lab_ys, key=lambda ly: abs(ly[0] - t["y"]))[1]
    for key, lab in labels:
        tol = max(lab["h"], 30) * 1.2
        row = [t for t in toks if t["row"] == key and abs(t["y"] - lab["y"]) < tol]
        if key == "energy_kcal" and not row:      # values often sit one line under 'Calorías (kcal)'
            below = sorted((t for t in toks if 0 < t["y"] - lab["y"] < 2.5 * max(lab["h"], 30)), key=lambda t: t["y"])
            row = [t for t in below if abs(t["y"] - below[0]["y"]) < 30] if below else []
        vals = []
        for t in row:
            if t.get("glued") and ratio:
                sp = _split_concat(t["digits"], ratio)
                if sp:
                    vals.append((t["x0"] + (t["x1"] - t["x0"]) * 0.25, sp[0], t["u"])); vals.append((t["x0"] + (t["x1"] - t["x0"]) * 0.75, sp[1], t["u"]))
                    continue
            vals.append((t["x"], t["v"], t["u"]))
        if not vals:
            continue
        unit_default = "mg" if key.endswith("_mg") else ("kcal" if key == "energy_kcal" else "g")
        if col:
            v100 = min(vals, key=lambda v: abs(v[0] - col[0]))
            vpor = min(vals, key=lambda v: abs(v[0] - col[1]))
            if abs(v100[0] - col[0]) < abs(v100[0] - col[1]):
                out100[key] = norm_unit(key, v100[1], v100[2] or unit_default)
            if vpor is not v100 and abs(vpor[0] - col[1]) < abs(vpor[0] - col[0]):
                outpor[key] = norm_unit(key, vpor[1], vpor[2] or unit_default)
        else:
            vals.sort()
            out100[key] = norm_unit(key, vals[0][1], vals[0][2] or unit_default)
            if len(vals) > 1:
                outpor[key] = norm_unit(key, vals[1][1], vals[1][2] or unit_default)
    if len(out100) >= 3:
        r["per_100"] = out100
    if len(outpor) >= 3:
        r["per_serving"] = outpor
    return r


STOP = r"(contiene\b|puede contener|registro|reg\.? san|notificaci|fabricado|elaborado|importado|distribuido|conservese|consumase|" \
       r"informacion nutricional|nutrition|modo de|preparaci|lote|vence|industria colombiana|mantengase|advertencia|ingredients:)"


def parse_text(txt):
    raw = " ".join(txt.split())
    t = strip_acc(raw).lower()
    out = {}
    m = re.search(r"(?:^|[^a-z])[il1|]?ngredient(?:e?s)?\s*[:;.]?\s*", t)
    if m:
        rest = raw[m.end():m.end() + 1500]
        e = re.search(STOP, strip_acc(rest).lower())
        ing = rest[:e.start()] if e else rest[:600]
        ing = ing.strip(" .,:;")
        if len(ing) >= 8:
            out["ingredients"] = ing
    m = re.search(r"contiene\s*:?\s*([a-z ,y]{3,80}?)\.", t)
    if m:
        out["allergens_contains"] = [x.strip() for x in re.split(r",| y ", m.group(1)) if x.strip()]
    m = re.search(r"(puede contener( trazas de)?|elaborado en una planta (que|donde)[^.]{0,40}(procesa|usa|maneja)|se procesa en una planta que usa|"
                  r"manufacturado en una planta que procesa)\s*([^.]{3,160})\.", t)
    if m:
        out["allergens_traces"] = [x.strip() for x in re.split(r",| y ", m.group(5)) if x.strip()][:12]
    m = re.search(r"\b((?:rsa|nsa|rsaa|nsaa|psa|rsia|nsoc|nsoh|nsob|sd|invima)\s*[-]?\s*[a-z]?\d{2,8}(?:[-\s]\d{2,8})?(?:[-\s](?:\d{4}|\d{2}[a-z]{2}|[a-z]{2}))?(?:-r\d)?)\b", t)
    if m:
        out["registro_sanitario"] = m.group(1).upper().replace(" ", "")
    seals = re.findall(r"exceso en\s+(sodio|azucares|grasas saturadas|grasas trans)", t)
    if "contiene edulcorante" in t:
        seals.append("contiene edulcorante")
    if seals:
        out["warning_seals"] = sorted({("exceso en " + s) if not s.startswith("contiene") else s for s in seals})
    m = re.search(r"(cont(?:enido)?\.?\s*neto|peso neto|net wt)\s*:?\s*(\d+[.,]?\d*)\s*(kg|g|ml|l|oz)\b", t)
    if m:
        out["net_quantity"] = f"{m.group(2)} {m.group(3)}"
    m = re.search(r"(tamano de (la )?porcion|porcion|serving size)\s*:?\s*([^,;]{0,40}?\(?\s*(?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml)\)?)", t)
    if m:
        out["serving_size"] = m.group(3).strip()
        out["serving_g"] = to_num(m.group(4))
    m = re.search(r"(porciones por envase|numero de porciones|servings? per container|porciones)\s*:?\s*(aprox\.?\s*)?(\d+[.,]?\d*)", t)
    if m:
        out["servings_per_pack"] = to_num(m.group(3))
    claims = re.findall(r"(sin gluten|gluten free|sin lactosa|libre de lactosa|deslactosad\w*|sin azucar(?: anadida)?|sin sellos|sin conservantes|"
                        r"sin colorantes?(?: artificiales)?|sin edulcorantes?|sin soya|kosher|kasher|halal|organico|vegano|vegan|"
                        r"apto para diabeticos|free of:?[^.]{0,80}|libre de [a-z ]{3,30})", t)
    if claims:
        out["claims"] = sorted(set(c.strip() for c in claims))[:20]
    return out


KEY = re.compile(r"ngredient|informaci.n nutricional|nutrition facts|supplement facts|calor|grasa|sodio|carbohidrat|prote|"
                 r"composici|registro sanitario|invima|rsa-|nsoc|contiene|kcal", re.I)


ROT = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def _gate_text(a):
    return pytesseract.image_to_string(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), lang="spa+eng", config="--psm 3")


def best_rotation(a):
    """Labels on bottles/bags are often photographed sideways or upside down: Tesseract then returns mirrored
    gibberish (e.g. 'SVLNY43 AG AHONOd'). If the upright pass finds no label words but the image clearly holds text,
    try 90/180/270 degrees and keep the first angle whose text has label words. Returns (angle, text)."""
    txt = _gate_text(a)
    if KEY.search(strip_acc(txt)):
        return 0, txt
    if len(re.findall(r"[A-Za-z]", txt)) < 12:          # no real text at all: not worth 3 more passes
        return 0, txt
    for ang, code in ROT.items():
        t = _gate_text(cv2.rotate(a, code))
        if KEY.search(strip_acc(t)):
            return ang, t
    return 0, txt


def quick_gate(img):
    """Cheap first look (small image, one Tesseract pass, rotations only when text looks sideways)."""
    a = load(img, 1100)
    if a is None:
        return False, ""
    ang, txt = best_rotation(a)
    return bool(KEY.search(strip_acc(txt))), txt


def parse_image(img):
    a = load(img)
    if a is None:
        return {"error": "unreadable"}
    ang, _ = best_rotation(load(img, 1100))
    if ang:
        a = cv2.rotate(a, ROT[ang])
    txt = ocr_text(a)
    out = parse_text(txt)
    nut = parse_inline(txt)
    if "per_100" not in nut:
        tab = parse_table(a)
        if tab.get("serving_g") and not out.get("serving_g"):
            out["serving_g"] = tab.pop("serving_g")
        tab.pop("serving_g", None)
        for k, v in tab.items():
            nut.setdefault(k, v)
    if nut.get("per_100"):
        out["nutrition_per_100"] = nut["per_100"]
    if nut.get("per_serving"):
        out["nutrition_per_serving"] = nut["per_serving"]
    if not out.get("nutrition_per_100") and not out.get("nutrition_per_serving"):
        ps, sg, basis = parse_serving_text(txt)
        if ps:
            out["parsed_single_column"] = basis
            if basis == "per_100":
                out["nutrition_per_100"] = ps
            else:
                out["nutrition_per_serving"] = ps
            if sg and not out.get("serving_g"):
                out["serving_g"] = sg
    if "nutrition_per_100" not in out and out.get("nutrition_per_serving") and out.get("serving_g"):
        f = 100.0 / out["serving_g"]
        out["nutrition_per_100"] = {k: round(v * f, 2) for k, v in out["nutrition_per_serving"].items()}
        out["per_100_derived_from_serving"] = True
    out["label_visible"] = bool(out.get("ingredients") or out.get("nutrition_per_100") or out.get("registro_sanitario"))
    out["ocr_chars"] = len(txt)
    if ang:
        out["rotated"] = ang
    out["ocr_text"] = " ".join(txt.split())[:4000]
    return out


if __name__ == "__main__":
    import json
    for p in sys.argv[1:]:
        r = parse_image(p)
        r.pop("ocr_text", None)
        print("=====", p)
        print(json.dumps(r, ensure_ascii=False, indent=1))
