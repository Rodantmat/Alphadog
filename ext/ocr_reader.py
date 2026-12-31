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

import os


class _RapidV3:
    """rapidocr >= 3 (PP-OCRv6 multilingual: keeps Spanish accents, reads coloured text far better than the old
    Chinese PP-OCRv3 model; owner photo test 2026-12-20) wrapped to the old (boxes, elapse) call shape."""

    def __init__(self):
        import logging
        from rapidocr import RapidOCR as _R
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        self.eng = _R()

    def __call__(self, img, **kw):
        r = self.eng(img)
        if r is None or r.boxes is None or r.txts is None:
            return None, None
        return [[b.tolist(), t, float(c)] for b, t, c in zip(r.boxes, r.txts, r.scores)], None


_ENGINES = []
try:
    from rapidocr_onnxruntime import RapidOCR
    _ENGINES.append(("v1", RapidOCR()))
except Exception:
    pass
if os.environ.get("CPDB_RAPID_V3", "1") == "1":
    try:
        _ENGINES.append(("v3", _RapidV3()))
    except Exception:
        pass
_RAPID = _ENGINES[0][1] if _ENGINES else None   # table parsing degrades to text-only without any engine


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


# "Por 100 g" is a column header, never an energy value (2026-12-23: ~200 stored tables had kcal=100 from it)
HDR100_RX = re.compile(r"(?:\b(?:por|per|cada)\s*)?\b100\s*(?:g|gr|grs|ml)\b|\b(?:por|per)\s*(?:1009|100\b(?!\s*k?cal))|\(\s*100\s?9\s*\)")
NOT_KCAL_AFTER = r"(?!\s*(?:g|gr|grs|ml|mg)\b)"


def drop_unproven_kcal100(d):
    """kcal=100 is only believed when the macros prove it: |4*protein + 4*carbs + 9*fat - 100| <= 5."""
    if d.get("energy_kcal") == 100:
        p, c, f = d.get("protein_g"), d.get("carbohydrates_g"), d.get("fat_g")
        if p is None or c is None or f is None or abs(4 * p + 4 * c + 9 * f - 100) > 5:
            del d["energy_kcal"]
    return d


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
            src = HDR100_RX.sub(" ", seg) if key == "energy_kcal" else seg   # basis is already known from the heading
            m = re.search(r"(" + rx + r")[^0-9<]{0,20}" + NUM, src)
            if m and key == "energy_kcal" and (m.group("u") in ("g", "mg", "ug", "mcg")
                                               or re.match(r"\s*(?:g|gr|grs|ml|mg)\b", src[m.end("v"):])):
                m = None
            if m:
                v = norm_unit(key, to_num(m.group("v")), m.group("u") or ("mg" if key.endswith("_mg") else "g"))
                if v is not None:
                    d[key] = v
        drop_unproven_kcal100(d)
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
    # basis first (new-format labels put the per-100 column FIRST: then the first values are per 100 g/ml)
    basis = "per_100" if re.search(r"\b100\s*(g|ml)\b|por 100", seg[:300]) else "per_serving"
    cal = HDR100_RX.sub(" ", seg)
    sg = None
    ms = re.search(r"porcion[^()]{0,40}?\((?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|ml)\s*\)", seg) \
        or re.search(r"porcion\s*:?\s*(\d+[.,]?\d*)\s*(g|ml)\b", seg)
    if ms:
        sg = to_num(ms.group(1))
    d = {}
    m_e = re.search(r"\d{1,5}\s*kj\s*/\s*(\d{1,4})\s*kcal", cal) or re.search(r"\((\d{1,4})\s*kcal\)", cal) or re.search(r"calorias(?! de grasa)(?! \(kcal\) —)[^0-9]{0,25}(\d{1,4})\b" + NOT_KCAL_AFTER, cal)
    if m_e:
        d["energy_kcal"] = float(m_e.group(1))
    for key, rx in NUTR:
        if key == "energy_kcal":
            continue
        for m in re.finditer(r"(" + rx + r")[^0-9<%]{0,25}" + NUM, seg):
            if m.group("u") in (None, "kcal", "kj"):
                continue
            if key == "trans_fat_g" and re.search(r"mono|poli", m.group(0)):
                break   # empty trans cell: the number belongs to the next row
            v = norm_unit(key, to_num(m.group("v")), m.group("u"))
            if v is not None:
                d[key] = v
            break
    drop_unproven_kcal100(d)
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


def parse_table(a, res=None):
    """Two-column table ('Por 100 g' | 'Por porción') from RapidOCR boxes (2026-12-20 rewrite after the owner's test):
    - header boxes are never values (the old code read the '100' of 'Por 100 g' as kcal),
    - value columns come from where the numbers actually sit (headers are often merged into one box),
    - boxes holding two values ('110mg33mg', '3.9g1.2g', '483143') are split; unit-less glued numbers are split
      at the point whose ratio matches 100 / serving size,
    - Colombian Res. 810 tables put 'por 100 g' first (left) and 'por porción' second."""
    if res is None:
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
                    and b["x"] < head_x0 and not re.search(r"no es fuente|significativ|no contiene", b["t"]) and len(b["t"]) <= 45:
                labels.append((key, b)); break
    if len(labels) < 3:
        return r
    lab_x1 = max([b["x1"] for _, b in labels if b["x1"] < head_x0 + 10] or [min(b["x1"] for _, b in labels)])
    lab_ymax = max(b["y"] for _, b in labels)
    head_x1 = max(h["x1"] for h in heads)
    head_w = max(h["x1"] - h["x0"] for h in heads)
    # value tokens: (x, y, h, value, unit, digits)
    toks = []
    for b in boxes:
        if b in heads or b["x0"] < lab_x1 - 10 or b["y"] < head_y - b["h"] or b["x0"] > head_x1 + min(150, 0.6 * head_w) \
                or b["y"] > lab_ymax + 3 * max(b["h"], 20):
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
        # three value columns (e.g. '2 medidas 21 g | porción 32 g | por 100 g'): take the column under the
        # '100 g' header as per-100 and the one under the 'porción' header as per-serving, drop the third
        cl, cur = [], [xs[0]]
        for v in xs[1:]:
            if v - cur[-1] > 40:
                cl.append(cur); cur = [v]
            else:
                cur.append(v)
        cl.append(cur)
        cl = [c for c in cl if len(c) >= 3]
        if len(cl) >= 3:
            cx = [sum(c) / len(c) for c in cl]
            h100 = [h for h in heads if re.search(r"100\s*(g|ml)|por\s*100", h["t"])]
            hpor = [h for h in heads if re.search(r"porci", h["t"]) and not re.search(r"100", h["t"])]
            if h100:
                c100 = min(cx, key=lambda c: abs(c - h100[0]["x"]))
                rest = [c for c in cx if c != c100]
                cpor = min(rest, key=lambda c: abs(c - hpor[0]["x"])) if hpor else min(rest, key=lambda c: abs(c - c100))
                col = (c100, cpor)
                keep = (c100, cpor)
                toks = [t for t in toks if t.get("glued") or min(cx, key=lambda c: abs(c - t["x"])) in keep]
    ratio = 100.0 / sg if sg else None
    out100, outpor = {}, {}
    # each value token belongs to the label row nearest to it in y (labels sit at their row's left; tilted photos
    # make a fixed y-window pick up the neighbouring row)
    lab_ys = [(lab["y"], key) for key, lab in labels]
    for t in toks:
        t["row"] = min(lab_ys, key=lambda ly: abs(ly[0] - t["y"]))[1]
    if col:
        # phone photos of cups, cans and bags: each value column sits a little higher or lower than its labels and the
        # shift drifts down the table, so nearest-y puts values one row off (owner photo test 2026-12-20). Align each
        # column to the labels in order (one value per row, never crossing), with a fitted y offset.
        labs = sorted(lab_ys)
        rh = max(min((labs[i + 1][0] - labs[i][0]) for i in range(len(labs) - 1)) if len(labs) > 1 else 30, 8)
        for ci in (0, 1):
            ct = sorted((t for t in toks if not t.get("glued") and abs(t["x"] - col[ci]) < abs(t["x"] - col[1 - ci])),
                        key=lambda t: t["y"])
            if len(ct) < 3:
                continue
            fa, fb = 0.0, 0.0
            for _ in range(3):
                n, m = len(ct), len(labs)
                INF = 1e18
                # D[i][j]: best cost with first i tokens placed and labels < j used
                D = [[INF] * (m + 1) for _ in range(n + 1)]
                B = [[None] * (m + 1) for _ in range(n + 1)]
                for j in range(m + 1):
                    D[0][j] = 0.0
                for i in range(1, n + 1):
                    ty = ct[i - 1]["y"]
                    for j in range(0, m + 1):
                        best, arg = D[i - 1][j] + 1.0, ("skip", j)          # token is noise
                        if j > 0:
                            if D[i][j - 1] < best:
                                best, arg = D[i][j - 1], ("lab", j - 1)       # label j-1 gets no value
                            ly = labs[j - 1][0]
                            c = D[i - 1][j - 1] + min(abs(ty - (ly + fa + fb * ly)) / rh, 1.0) ** 2
                            if c < best:
                                best, arg = c, ("take", j - 1)
                        D[i][j], B[i][j] = best, arg
                i, j, pairs = n, m, []
                while i > 0 and j >= 0:
                    op, jj = B[i][j]
                    if op == "skip":
                        i -= 1
                    elif op == "lab":
                        j = jj
                    else:
                        pairs.append((ct[i - 1], labs[jj])); i -= 1; j = jj
                if len(pairs) < 2:
                    break
                for t, l in pairs:
                    t["row"] = l[1]
                ds = [(l[0], t["y"] - l[0]) for t, l in pairs]
                mx = sum(d[0] for d in ds) / len(ds); my = sum(d[1] for d in ds) / len(ds)
                vx = sum((d[0] - mx) ** 2 for d in ds)
                fb = (sum((d[0] - mx) * (d[1] - my) for d in ds) / vx) if vx > 0 else 0.0
                fb = max(-0.08, min(0.08, fb))
                fa = my - fb * mx
            for t in ct:
                if t not in [p[0] for p in pairs]:
                    t["row"] = None
    for key, lab in labels:
        tol = max(lab["h"], 30) * 2.5
        row = [t for t in toks if t["row"] == key and abs(t["y"] - lab["y"]) < tol]
        if key == "energy_kcal" and not row:      # values often sit one line under 'Calorías (kcal)'
            below = sorted((t for t in toks if 0 < t["y"] - lab["y"] < 2.5 * max(lab["h"], 30)), key=lambda t: t["y"])
            row = [t for t in below if abs(t["y"] - below[0]["y"]) < 30] if below else []
        if key == "energy_kcal":      # a gram / mg figure is never the energy value
            row = [t for t in row if t["u"] not in ("g", "mg", "ug", "mcg")]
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
        if key.endswith("_g"):
            fixed = []
            for vx, vv, vu in vals:
                if not vu and vv is not None and vv >= 10 and float(vv).is_integer() and str(int(vv)).endswith("9") and \
                        (vv > 100 or (key != "energy_kcal" and len(vals) > 1 and any(o[1] and vv > 4 * o[1] * (ratio or 3.3) for o in vals if o[1] != vv))):
                    vv = float(str(int(vv))[:-1] or 0)            # '52g' read as '529'
                fixed.append((vx, vv, vu))
            vals = fixed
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
    if ratio:
        # a lost decimal point ('2.3' read as '23', '1.9g' as '199') shows as a 10x break of the 100 g : portion ratio
        for k in set(out100) & set(outpor):
            a0, b0 = out100[k], outpor[k]
            if not a0 or not b0:
                continue
            q = (a0 / b0) / ratio
            if 7 < 1 / q < 14:
                outpor[k] = round(b0 / 10, 3)
            elif 7 < q < 14:
                out100[k] = round(a0 / 10, 3)
    drop_unproven_kcal100(out100); drop_unproven_kcal100(outpor)
    if len(out100) >= 3:
        r["per_100"] = out100
    if len(outpor) >= 3:
        r["per_serving"] = outpor
    return r


STOP = r"(contiene\b|puede contener|registro|reg\.? san|notificaci|fabricado|elaborado|importado|distribuido|conservese|consumase|" \
       r"informacion nutricional|nutrition|modo de|preparaci|lote|vence|industria colombiana|mantengase|advertencia|ingredients:)"


def stop_at(rx, low):
    """First real end of a list. "contiene" inside an open bracket or before the flour vitamins belongs to the list:
    "harina de trigo fortificada [contiene niacina, ...], azucar, ..." was stored as "harina de trigo fortificada [" (2026-12-31)."""
    for e in re.finditer(rx, low):
        pre = low[:e.start()]
        if e.group().startswith("contiene") and (pre.count("(") + pre.count("[") + pre.count("{") > pre.count(")") + pre.count("]") + pre.count("}")
                                                 or re.match(r"contiene\W{0,3}(?:gluten,? )?(?:niacina|tiamina|hierro|vitamina|acido folico|riboflavina|fumarato)", low[e.start():])):
            continue
        return e
    return None


def parse_text(txt):
    raw = " ".join(txt.split())
    t = strip_acc(raw).lower()
    out = {}
    m = re.search(r"(?:^|[^a-z])[il1|]?ngredient(?:e?s)?\s*[:;.]?\s*", t)
    if m:
        rest = raw[m.end():m.end() + 1500]
        e = stop_at(STOP, strip_acc(rest).lower())
        ing = rest[:e.start()] if e else rest[:600]
        ing = ing.strip(" .,:;")
        if len(ing) >= 8:
            out["ingredients"] = ing
    if "ingredients" not in out:
        # 2026-12-20: Colombian cleaning/hygiene labels say 'COMPOSICION:' (never 'Ingredientes'); also INCI / formula cualitativa / components.
        m2 = re.search(r"(?:^|[^a-z])(?:composici[oó]n|composition|formula cualitativa|componentes|inci)\s*[:;]\s*", t)
        if m2:
            rest = raw[m2.end():m2.end() + 1200]
            e = stop_at("(?:" + STOP + r"|precauci|instruccion|hech[oa] en|ubicad[oa]|made in|directions|warning|advertencia|modo de uso|uso:)", strip_acc(rest).lower())
            ing = (rest[:e.start()] if e else rest[:500]).strip(" .,:;")
            if len(ing) >= 12 and ing.count(",") >= 1:
                out["ingredients"] = ing
                out["ingredients_heading"] = "composicion"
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
    m = re.search(r"(tamano de (la )?porcion|porcion|serving size)\s*:?\s*([^,;]{0,40}?\(?\s*(?:aprox\.?\s*)?(\d+[.,]?\d*)\s*(g|grs?|ml)\b\)?)", t)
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


BACK = re.compile(r"empresarial|fabricad|elaborad|industria colombiana|cundinamarca|notificaci|registro|lote\b|vence|conserv|"
                  r"consum|distribuid|importad|s\.a\.s|ltda|atencion al cliente|linea (nacional|gratuita)|servicio al cliente|edient|nutric",
                  re.I)


def quick_gate(img):
    """Cheap first look (small image, one Tesseract pass, rotations only when text looks sideways).
    Display / hand-lettered fonts often defeat Tesseract at this size, so back-of-pack markers (maker address,
    notificación sanitaria, 'conservar', customer-service line...) also send the image to the full read."""
    a = load(img, 1100)
    if a is None:
        return False, ""
    ang, txt = best_rotation(a)
    t = strip_acc(txt)
    if KEY.search(t) or BACK.search(t):
        return True, txt
    # white-on-dark or glossy labels: Tesseract on the inverted image, then RapidOCR at the three orientations
    g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    ti = pytesseract.image_to_string(255 - g, lang="spa+eng", config="--psm 3")
    if KEY.search(strip_acc(ti)) or BACK.search(strip_acc(ti)):
        return True, ti
    if _RAPID is not None:
        sm = cv2.resize(a, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA)   # cheap: most images here are fronts
        # upright only: the 3-angle version cut batch throughput ~5x (2026-12-20 22:40 check-in); sideways labels
        # are still caught by Tesseract's own rotation search above
        for ang2 in (0,):
            x = sm
            res, _ = _RAPID(x)
            tr = strip_acc(" ".join(r[1] for r in (res or [])))
            if KEY.search(tr) or BACK.search(tr):
                return True, tr
    return False, txt


def rapid_ingredients(a, res=None):
    """Ingredient list from RapidOCR boxes: take the boxes in the column under the 'INGREDIENTES' heading
    (tables printed beside it are left out by x), in reading order, until a stop phrase."""
    if res is None:
        if _RAPID is None:
            return None
        res, _ = _RAPID(a)
    if not res:
        return None
    bx = []
    for pts, text, conf in res:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        bx.append(dict(raw=text, t=strip_acc(text).lower(), x0=min(xs), x1=max(xs), y=(min(ys) + max(ys)) / 2, h=max(ys) - min(ys)))
    heads = [b for b in bx if re.search(r"ngredient", b["t"])]
    if not heads:
        return None
    hd = heads[0]
    w = hd["x1"] - hd["x0"]
    lo, hi = hd["x0"] - 0.9 * w, hd["x1"] + 0.9 * w
    # a list line starts near the heading's left edge (it may run far to the right); a box starting well to the
    # right of the heading belongs to a neighbouring column (maker address, a table)
    col = [b for b in bx if b is not hd and b["y"] > hd["y"] - 0.3 * hd["h"] and lo <= b["x0"] <= hd["x0"] + 1.2 * w
           and not re.fullmatch(r"[<\d.,\s]*(g|mg|ug|µg|μg|kcal|er)?[\d.,\s]*(g|mg|ug|µg|μg|kcal|er)?", b["t"].strip())]
    col.sort(key=lambda b: (round(b["y"] / max(hd["h"] * 0.6, 12)), b["x0"]))
    tail = re.split(r"ngredientes?\s*[:;.]?", hd["raw"], maxsplit=1, flags=re.I)
    parts = [tail[1].strip()] if len(tail) > 1 and tail[1].strip() else []
    for b in col:
        if re.search(STOP, b["t"]) and parts:
            m = re.search(STOP, b["t"])
            if m.start() > 0:
                parts.append(b["raw"][:m.start()])
            break
        parts.append(b["raw"])
    txt = " ".join(p.strip() for p in parts if p.strip())
    txt = re.sub(r"\s+", " ", txt).strip(" .,:;")
    return txt if len(txt) >= 20 else None


def _rapid_score(res):
    return sum(len(t) for _, t, c in (res or []) if float(c) > 0.8)


def _rapid_lines(res):
    """RapidOCR boxes -> reading-order text (boxes grouped into lines by their centre y)."""
    if not res:
        return ""
    bx = []
    for pts, t, c in res:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        bx.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), t))
    hs = sorted(b[1] for b in bx); mh = max(hs[len(hs) // 2], 8)
    bx.sort(key=lambda b: (b[0], b[2]))
    lines, cur, cy = [], [], None
    for b in bx:
        if cy is None or abs(b[0] - cy) <= 0.55 * mh:
            cur.append(b); cy = b[0] if cy is None else (cy + b[0]) / 2
        else:
            lines.append(cur); cur, cy = [b], b[0]
    if cur:
        lines.append(cur)
    return "\n".join(" ".join(x[3] for x in sorted(l, key=lambda b: b[2])) for l in lines)


def rapid_view(a):
    """Pick the orientation RapidOCR reads best: 0/90/270 (180 is fixed by its own classifier), then, when the
    text is still poorly read (curved cans, tilted phone photos), small deskews. Returns (image, res, angle)."""
    if _RAPID is None:
        return a, None, 0
    best = None
    for ang in (0, 90, 270):
        x = a if ang == 0 else cv2.rotate(a, ROT[ang])
        res, _ = _RAPID(x)
        sc = _rapid_score(res)
        if best is None or sc > best[0]:
            best = (sc, x, res, ang)
    if best[0] < 400:
        h, w = best[1].shape[:2]
        for sk in (-12, -6, 6, 12):
            M = cv2.getRotationMatrix2D((w / 2, h / 2), sk, 1)
            x = cv2.warpAffine(best[1], M, (w, h), borderValue=(255, 255, 255))
            res, _ = _RAPID(x)
            sc = _rapid_score(res)
            if sc > best[0] * 1.15:
                best = (sc, x, res, (best[3], sk))
    return best[1], best[2], best[3]


def _nn(d):
    return len(d.get("nutrition_per_100") or {}) + len(d.get("nutrition_per_serving") or {})


def _quality(d):
    """How much of a read we can trust: nutrients present, plus a bonus for each nutrient whose two columns agree
    with the serving size (a strong sign the right numbers landed in the right rows)."""
    p1, ps, sg = d.get("nutrition_per_100") or {}, d.get("nutrition_per_serving") or {}, d.get("serving_g")
    agree = 0
    if sg:
        for k in set(p1) & set(ps):
            a0, b0 = p1[k], ps[k]
            if a0 == 0 and b0 == 0:
                agree += 1
            elif a0 and b0 and abs(b0 / a0 - sg / 100.0) <= 0.25 * sg / 100.0 + 0.02:
                agree += 1
    return len(p1) + len(ps) + 2 * agree + (3 if d.get("ingredients") else 0)


def _strict_ok(d):
    """Same rules as ocr_batch.strict_reason (kept in step by hand): a per-100 table we would store as trusted."""
    n = d.get("nutrition_per_100") or {}
    num = lambda k: n.get(k) if isinstance(n.get(k), (int, float)) else None
    fat, carb, prot, kcal = num("fat_g"), num("carbohydrates_g"), num("protein_g"), num("energy_kcal")
    if kcal == 100 and (None in (fat, carb, prot) or abs(4 * prot + 4 * carb + 9 * fat - 100) > 5):
        return False
    if None in (fat, carb, prot) or n.get("decimal_repaired") or n.get("energy_estimated") or kcal is None:
        return False
    if fat + carb + prot > 100.5:
        return False
    for part, whole in (("saturated_fat_g", fat), ("sugars_g", carb), ("fiber_g", carb), ("polyols_g", carb)):
        v = num(part)
        if v is not None and v > whole + 0.5:
            return False
    pol, fib = num("polyols_g") or 0, num("fiber_g") or 0
    est = 9 * fat + 4 * (carb - pol - fib) + 2.4 * pol + 2 * fib + 4 * prot
    est2 = 9 * fat + 4 * carb + 4 * prot
    if kcal > 0 and min(abs(kcal - est), abs(kcal - est2)) / kcal > 0.25:
        return False
    ps, sg = d.get("nutrition_per_serving"), d.get("serving_g")
    if isinstance(ps, dict) and not d.get("per_100_derived_from_serving"):
        rs = sorted(ps[k] / v for k, v in n.items() if k.endswith(("_g", "_mg", "_kcal")) and isinstance(v, (int, float))
                    and v > 0.5 and isinstance(ps.get(k), (int, float)) and ps.get(k) > 0)
        if len(rs) >= 3 and rs[-1] / rs[0] <= 1.3:
            r = rs[len(rs) // 2]
            if abs(r - 1) > 0.05 or (isinstance(sg, (int, float)) and abs(sg - 100) <= 5):
                return True
        if isinstance(sg, (int, float)) and sg > 0:
            good = bad = 0
            for k, v100 in n.items():
                v = ps.get(k)
                if k.endswith(("_g", "_mg", "_kcal")) and isinstance(v, (int, float)) and isinstance(v100, (int, float)) and v100 > 0.5:
                    exp = v100 * sg / 100.0
                    if abs(v - exp) <= max(0.25 * exp, 0.6):
                        good += 1
                    else:
                        bad += 1
            if good + bad >= 3 and bad > good:
                return False
    return True


def _live_read(img):
    try:
        import ocr_reader_live as _lv
    except Exception:
        return None
    try:
        r = _lv.parse_image(img)
        r["rapid_engine"] = "live"
        return r
    except Exception:
        return None


def parse_image(img):
    """Reads a label with three readers and keeps the most trustworthy result (regression 2026-12-20 showed each
    wins on different labels): the previous reader ('live'), and the RapidOCR-view reader with the old PP-OCRv3
    and the PP-OCRv6 multilingual engine. A read that passes the strict table checks always beats one that does
    not; ties go to _quality (nutrients found, columns agreeing, ingredients). Fast path: when the previous reader
    already gives a strict-passing two-column table and ingredients, nothing else runs."""
    global _RAPID
    cands = []
    lv = _live_read(img)
    engines = list(_ENGINES)
    if lv is not None:
        lv_ok = _strict_ok(lv)
        if lv_ok and lv.get("ingredients"):
            return lv
        cands.append(lv)
        if lv_ok:   # table already trusted: one extra reader (the multilingual one) only to look for the ingredient list
            engines = [e for e in _ENGINES if e[0] == "v3"] or engines[:1]
    for name, eng in engines:
        _RAPID = eng
        try:
            r = _parse_image_one(img)
        except Exception:
            continue
        finally:
            _RAPID = _ENGINES[0][1] if _ENGINES else None
        r["rapid_engine"] = name
        cands.append(r)
    if not cands:
        return {"error": "unreadable"}
    best = max(cands, key=lambda d: (_strict_ok(d), _quality(d)))
    # ingredients: keep the longest clean list any reader found (a table winner may have missed it)
    if not best.get("ingredients"):
        ings = [c for c in cands if c.get("ingredients")]
        if ings:
            c = max(ings, key=lambda c: len(c["ingredients"]))
            best["ingredients"] = c["ingredients"]
            best["ingredients_source"] = c.get("ingredients_source") or c.get("rapid_engine")
    return best


def _parse_image_one(img):
    """Tesseract pass first (fast, good on flat upright labels); when it misses the nutrition table or the
    ingredients, a RapidOCR pass in the orientation RapidOCR reads best fills them in (phone photos, sideways
    tables, white-on-dark labels). 2026-12-20 calibration on 20 owner photos."""
    out = _parse_image_tess(img)
    need_nut = _nn(out) < 6 or not (out.get("nutrition_per_100") and out.get("nutrition_per_serving")) \
        or out.get("per_100_derived_from_serving")
    need_ing = not out.get("ingredients") or out.get("ingredients_source") == "rapidocr"
    if _RAPID is None or not (need_nut or need_ing):
        return out
    a = load(img, 1600)
    if a is None:
        return out
    x, res, ang = rapid_view(a)
    if not res:
        return out
    rtxt = _rapid_lines(res)
    r = parse_text(rtxt)
    nut = parse_inline(rtxt)
    tab = parse_table(x, res)
    sg = tab.pop("serving_g", None)
    for k, v in tab.items():
        if len(v) >= len(nut.get(k) or {}) or (tab.get("per_100") and tab.get("per_serving")):
            nut[k] = v
    alt = {}
    if nut.get("per_100"):
        alt["nutrition_per_100"] = nut["per_100"]
    if nut.get("per_serving"):
        alt["nutrition_per_serving"] = nut["per_serving"]
    if need_nut and _nn(alt) > _nn(out):
        out.pop("per_100_derived_from_serving", None)
        out.pop("parsed_single_column", None)
        out["nutrition_per_100"] = alt.get("nutrition_per_100") or out.get("nutrition_per_100")
        out["nutrition_per_serving"] = alt.get("nutrition_per_serving") or out.get("nutrition_per_serving")
        for k in ("nutrition_per_100", "nutrition_per_serving"):
            if not out.get(k):
                out.pop(k, None)
        out["nutrition_source"] = "rapidocr"
        if (sg or r.get("serving_g")) and not out.get("serving_g"):
            out["serving_g"] = sg or r.get("serving_g")
    if need_ing:
        ing = rapid_ingredients(x, res) or r.get("ingredients")
        # the RapidOCR view is the orientation the label reads best in, so its list wins over a rapid read of the
        # unrotated photo; a Tesseract list (flat, upright labels) is only replaced by a clearly longer one
        if ing and (out.get("ingredients_source") == "rapidocr" or not out.get("ingredients")
                    or len(ing) > 1.3 * len(out.get("ingredients") or "")):
            out["ingredients"] = ing
            out["ingredients_source"] = "rapidocr"
    for k in ("registro_sanitario", "allergens_contains", "allergens_traces", "claims", "servings_per_pack", "net_quantity"):
        if r.get(k) and not out.get(k):
            out[k] = r[k]
    out["rapid_view"] = str(ang)
    out["label_visible"] = bool(out.get("ingredients") or out.get("nutrition_per_100") or out.get("registro_sanitario"))
    return out


def _parse_image_tess(img):
    a = load(img)
    if a is None:
        return {"error": "unreadable"}
    ang, _ = best_rotation(load(img, 1100))
    if ang:
        a = cv2.rotate(a, ROT[ang])
    txt = ocr_text(a)
    out = parse_text(txt)
    if not out.get("ingredients") and re.search(r"edient|ngred", strip_acc(txt).lower() + " " + strip_acc(_gate_text(load(img, 1100))).lower()) \
            or (not out.get("ingredients") and BACK.search(strip_acc(txt))):
        ri = rapid_ingredients(a)
        if ri:
            out["ingredients"] = ri
            out["ingredients_source"] = "rapidocr"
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
