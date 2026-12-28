"""Second-generation nutrition parser (2026-12-28). The old one understands one layout (two columns under 'Por 100 g | Por porción');
on a bench of hard labels the letters were read correctly and the values still thrown away. This one reads like a person: every nutrient
name takes the numbers that follow it, up to the next name; then the basis (100 g / portion) is worked out from headings, sections and the
printed portion weight. Works on OCR boxes or plain text, for: two-column tables, running text ('Calorías 485, Grasa total 22 g, ...'),
separate 100 g / portion sections, old portion-only labels, side-by-side panels, tables with other text printed next to them.
parse(text) / parse_boxes([(quad, text, conf)]) -> dict like ocr_reader.parse_image's nutrition part, or {}."""
import re, unicodedata

try:
    import numpy as np
except ImportError:      # the crawl runners have no numpy; only parse_boxes needs it
    np = None
from math import log
from statistics import median

# order matters: specific before general. None = a row that must end the previous one but is not stored.
L = [
    (None, r"(?:calorias|energia|kcal|calor\.?)\s*(?:de|provenientes de|desde)\s*(?:la\s*)?gras\w*|calories from fat"),
    (None, r"gras\w*\s*(?:acid\w*\s*)?(?:poli|mono|poly)\W{0,2}\s*i?n?sat\w*|(?:poli|mono)\W?insat\w*|omega\s*-?\s*\d|a\W?g\W? (?:mono|poli)\w*"),
    ("saturated_fat_g", r"gras\w*\s*(?:acid\w*\s*)?s?at\w*\.?|gras\w*\W{0,2}satur\w*|acidos grasos sat\w*|satur?ated fat|sat\.? fat|\bsaturad[ao]s?"),
    ("trans_fat_g", r"gras\w*\s*(?:acid\w*\s*)?tr?ans\w*|acidos grasos trans|trans fat|gras\w*\.?\s*trans"),
    ("fat_g", r"gra[sz5]\w*\W{0,3}t[o0]t\w*|total fat|gasa total|lipidos(?: totales)?|materia grasa|\bgrasas?\b(?! de| veg| no| hidro| en)"),
    (None, r"coleste\w*|colest\b\.?|cholesterol"),
    ("added_sugars_g", r"az\w{0,8}\.?\s*a[nñ]?[nñai]?[aá]?d\w*|a[zs]\w{2,7}\s*(?:anad|afad|afiad|aiad|anid|aad)\w*|added sugars?|az\.?\s*\w{0,2}adid\w*"),
    (None, r"polialcohol\w*|polioles|alcohol(?:es)? de azucar|sugar alcohol|lactosa|sacarosa|maltodextrina|almidon"),
    ("sugars_g", r"a[zs][uúi]c\w*(?:\s*tot\w*)?|total sugars?|\bsugars?\b|azticares\w*(?:\s*tot\w*)?"),
    ("fiber_g", r"fibr\w*(?:\s*(?:diet\w*|aliment\w*|total))?|dietary fiber|\bfiber\b"),
    ("carbohydrates_g", r"c[ao]rb\w*[.,]?(?:[- ]*\n?\s*dratos)?(?:\s*(?:tot\w*|disp\w*))?|hidratos de carbono(?:\s*(?:tot\w*|disp\w*))?|\bcarb\W{0,3}tot\w*|total carb\w*|glucidos"),
    ("protein_g", r"pr[o0][t7][ae]?[ei]\w*"),
    ("sodium_mg", r"s[o0]d[il1]\w{0,2}\b|\bsodium\b"),
    ("salt_g", r"\bsal\b(?=\W{0,3}\d)"),
    ("energy_kcal", r"calor[ií1f]\w*(?:\s*\(?\s*[kx][ce]?[ao]l\)?)?|energ\w*(?:\s*\(?\s*kcal\)?)?|valor (?:energetico|calorico)|contenido (?:energetico|calorico)|calories"),
    (None, r"vit(?:amina)?\W{0,2}\s*[a-k]\d{0,2}\b|vitam\w*|calcio|hierro|zin[ce]|potas\w*|fosforo|magnesi\w*|yodo|iodo|selenio|cobre|mangan\w*|cromo|niacina|tiamina|"
           r"riboflavina|folat\w*|acido (?:folico|pantotenico|linol\w*|araquid\w*|docos\w*)|biotina|colina|taurina|inositol|cafeina|l-?carnitina|nucleotid\w*|cloruro|cloro|"
           r"calcium|iron|potassium|dha\b|ara\b|epa\b|ceniza\w*|humedad|creatina|leucina|isoleucina|valina|glutamina|bcaa\w*|colageno"),
]
LAB = re.compile("|".join(f"(?P<g{i}>{rx})" for i, (_, rx) in enumerate(L)))
NUM = r"\d{1,4}(?:[.,]\d{1,3})?"
BAD = 9999.999                                              # a number that was printed but could not be read
VAL = re.compile(rf"(?P<lt><|menos de|menor a)?\s*(?P<v>{NUM})\s*(?P<u>kcal|cal\b|kj|mcg|ug|mg|gr?\b|g(?=\d|[a-z(|,;]|$)|%)?", re.I)
P100 = re.compile(r"(?:por|per|en|x|cada)?\s*\(?\s*1[0o]{2}\s*(?:g|gr|gramos|m[l1i]|mililitros|cc)\b\.?\)?|por\s*100\b(?!\s*%)")
PPOR = re.compile(r"(?:cantidad|aporte)?\s*(?:por|/|x)\s*(?:cada\s*)?p[o0]r[cg]i[o0]n\w*|cantidad\s*(?:por|/)?\s*(?:racion|servicio)|por\s*(?:racion|servicio|envase|unidad|sobre|botella|lata)\b|per serving|amount per serving")
SERV = re.compile(r"(?:tamano|tam\.?|porci[o0]n|racion|serving size|serving)[^%]{0,70}?[(\[]?\s*(\d{1,4}(?:[.,]\d{1,2})?)\s*(g|gr|gramos|ml|cc)\b")
FOOT = re.compile(r"los porcentajes? de|porcentajes? (?:de )?valor\w* diari\w*|calorias por gramo|percent daily|menos de\s*\d+\s*(?:g|mg)\s*(?:menos de)?\s*\d+\s*(?:g|mg)")


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower() if not isinstance(t, bytes) else t.decode()
    return t


def pre(text):
    t = (text or "").replace("μ", "u").replace("µ", "u").replace("≤", "<").replace("＜", "<").replace("Ø", "0")
    t = norm(t)
    t = re.sub(r"([a-z])-\s*\n\s*([a-z])", r"\1\2", t)
    t = re.sub(r"(?<=[\s|(:])[o]{1,2}(?=\s*[.,]\s*\d|\s*(?:g|mg|mcg|ug|kcal)\b)", "0", t)     # 'O g', 'o.5 g'
    t = re.sub(r"(\d)\s*[.,]\s*[oO](?=\s*(?:g|mg|ug)\b)", r"\1.0", t)
    t = re.sub(r"(\d)\s*[.,]\s+(\d{1,2})(?=\s*(?:g|mg)\b)", r"\1.\2", t)
    t = re.sub(r"(\d)\.(\d{3})(?=\s*(?:mg|kcal|calor))", r"\1\2", t)          # 1.200 mg
    t = re.sub(r"(\d(?:[.,]\d+)?)\s*(?:9)(?=\s*\|)", r"\g<0>", t)
    t = re.sub(r"\d+(?:\.{2,}|'|\.\d+\.)\d+", " 9999.999 ", t)            # '6..6', "66'6", '1.2.3': unreadable, never half a number
    return t


def f(x):
    return float(x.replace(",", "."))


def to_unit(key, v, u):
    u = (u or "").lower()
    if key == "energy_kcal":
        return None if u in ("g", "gr", "mg", "mcg", "ug", "%") else (v / 4.184 if u == "kj" else v)
    if u in ("%", "kcal", "cal", "kj", "mcg", "ug"):
        return None
    if key == "sodium_mg":
        return v * 1000 if u in ("g", "gr") else v
    return v / 1000 if u == "mg" else v


DV = {"fat_g": 65.0, "saturated_fat_g": 20.0, "carbohydrates_g": 300.0, "sodium_mg": 2400.0, "protein_g": 50.0, "fiber_g": 25.0}


def dv_proof(t, one):
    """Old labels print each amount twice: as grams and as % of a fixed daily value. Keys whose two figures agree are proven."""
    ok, ms = [], list(LAB.finditer(t))
    for i, m in enumerate(ms):
        key = L[next(j for j in range(len(L)) if m.group(f"g{j}") is not None)][0]
        if key not in DV or key in ok or not one.get(key):
            continue
        seg = t[m.end():ms[i + 1].start() if i + 1 < len(ms) else m.end() + 60]
        for p in re.findall(r"(\d{1,3})\s*%", seg)[:2]:
            want = one[key] / DV[key] * 100
            if float(p) >= 1 and abs(float(p) - want) <= max(1.0, 0.05 * want):
                ok.append(key); break
    return ok


def rows_of(t):
    """[(key, [(value, unit, lt)], position)] in reading order."""
    ms = [m for m in LAB.finditer(t)]
    out = []
    for i, m in enumerate(ms):
        idx = next(j for j in range(len(L)) if m.group(f"g{j}") is not None)
        key = L[idx][0]
        end = ms[i + 1].start() if i + 1 < len(ms) else min(len(t), m.end() + 160)
        seg = t[m.end():end]
        if key is None:
            continue
        # heading phrases inside the energy row ('Calorías (kcal) | Por 100 g | Por porción | 450 | 81') are not values
        s = P100.sub(lambda x: " " * len(x.group()), seg)
        s = PPOR.sub(lambda x: " " * len(x.group()), s)
        s = re.sub(r"\([^()]{0,14}%[^()]{0,8}\)|\d+\s*%(?:\s*vd)?|\bvd\b|%", lambda x: " " * len(x.group()), s)
        s = re.sub(r"\(\s*k?cal\s*\)|\bde\s+pro?du[cg]t[o0]\b|\bprepara\w*|\bdel?\b", lambda x: " " * len(x.group()), s)
        vals, pos = [], 0
        for v in VAL.finditer(s):
            gap = s[pos:v.start()]
            if re.search(r"[a-z]{3,}", gap) and (vals or key != "energy_kcal" or len(re.findall(r"[a-z]{3,}", gap)) > 3):
                if vals or re.search(r"[a-z]{4,}", gap):
                    break                                 # other words: text beside the table, not this row's value
            vals.append((f(v.group("v")), (v.group("u") or "").lower(), bool(v.group("lt")), v.group("v")))
            pos = v.end()
            if len(vals) == 4:
                break
        if vals:
            out.append((key, vals, m.start()))
    return out


def fix9(key, raw, u, other, ratio):
    """'22g' read as '229': when the unit is missing and the number ends in 9, prefer the reading that fits the other column."""
    v = f(raw)
    if u or not key.endswith("_g") or not re.fullmatch(r"\d+(?:[.,]\d+)?9", raw) or len(raw) < 2:
        return v
    alt = f(raw[:-1].rstrip(".,") or "0")
    if other and ratio:
        exp = other * ratio
        return min((v, alt), key=lambda c: abs(c - exp))
    return alt if v > 100 or (len(raw.split(".")[-1]) == 2 and ("." in raw or "," in raw)) else v


def table(rows, order100first, ratio, columns=False):
    a, b = {}, {}
    for key, vals, _ in rows:
        if columns and len(vals) == 1 and vals[0][0] != 0:
            continue                                        # two columns and one number: no telling which one it is
        if key == "energy_kcal":
            vals = [v for v in vals if v[1] not in ("g", "gr", "mg", "mcg", "ug")]
            if any(v[1] == "kj" for v in vals) and any(v[1] in ("kcal", "") for v in vals):
                vals = [v for v in vals if v[1] != "kj"]
        else:
            vals = [v for v in vals if v[1] not in ("kcal", "kj", "%", "ug", "mcg")]
        if not vals or key in a or key in b:
            continue
        x = vals[0]; y = vals[1] if len(vals) > 1 else None
        fx = to_unit(key, f(x[3]), x[1] or ("mg" if key == "sodium_mg" else "g")) if key != "energy_kcal" else to_unit(key, x[0], x[1])
        fy = (to_unit(key, f(y[3]), y[1] or ("mg" if key == "sodium_mg" else "g")) if key != "energy_kcal" else to_unit(key, y[0], y[1])) if y else None
        if key.endswith("_g"):
            r1 = ratio if order100first else (1 / ratio if ratio else None)
            nx = fix9(key, x[3], x[1], fy, r1); ny = fix9(key, y[3], y[1], nx, 1 / r1 if r1 else None) if y else None
            if not x[1]:
                fx = nx
            if y and not y[1]:
                fy = ny
        first, second = (a, b) if order100first else (b, a)
        if x[0] == BAD:
            fx = None
        if y and y[0] == BAD:
            fy = None
        if fx is not None:
            first[key] = round(0.0 if x[2] and fx <= 1 else fx, 4)
        if y and fy is not None:
            second[key] = round(0.0 if y[2] and fy <= 1 else fy, 4)
    return a, b


def finish(d):
    d = dict(d)
    if "salt_g" in d:
        s = d.pop("salt_g")
        d.setdefault("sodium_mg", round(s * 400, 1))
    return d


def coherent(d):
    """How well a per-100 (or per-portion) set of values closes its energy sum: 0 = exact."""
    if not all(k in d for k in ("energy_kcal", "fat_g", "carbohydrates_g", "protein_g")):
        return None
    e = 9 * d["fat_g"] + 4 * d["carbohydrates_g"] + 4 * d["protein_g"]
    fib = d.get("fiber_g") or 0
    return min(abs(d["energy_kcal"] - x) / max(d["energy_kcal"], x, 8) for x in (e, e - 2 * fib, e - 4 * fib))


def parse(text):
    t = pre(text)
    if len(LAB.findall(t)) < 4:
        return {}
    out = {"label_text": " ".join((text or "").split())[:3000]}
    m = [x for x in SERV.finditer(t) if not re.search(r"azuc|gras|carb|sodio|prote|fibra|calor", x.group()[:x.start(1) - x.start()]) and 1 <= f(x.group(1)) <= 1000 and not re.search(r"por\s*$|1[0o]{2}\s*(?:g|ml)\s*$", t[max(0, x.start(1) - 5):x.start(1)] if f(x.group(1)) == 100 else "")]
    if not m:                                                       # the portion's words and its weight are apart: '1 taza (240 mL)'
        m = [x for x in re.finditer(r"\d\s*(?:/\s*\d)?\s*[a-z.]{2,14}\s*[|]?\s*\((\d{1,4}(?:[.,]\d{1,2})?)\s*(g|gr|gramos|ml|cc)\)", t) if 1 <= f(x.group(1)) <= 1000]
    sg = f(m[0].group(1)) if m else None
    if sg:
        out["serving_g"], out["serving_size"] = sg, f"({m[0].group(1)} {'ml' if m[0].group(2) in ('ml', 'cc') else 'g'})"
    # everything after the daily-value footnote of old labels is a reference table
    ft = FOOT.search(t)
    rows = rows_of(t)
    if ft:
        before = [r for r in rows if r[2] < ft.start()]
        if len({r[0] for r in before}) >= 5:
            rows = before
        else:
            rows = [r for r in rows if not re.search(r"menos de|2000|2500", t[r[2]:r[2] + 60])]
    if len({r[0] for r in rows}) < 3:
        return out
    # ---- sections: '... (Por 100 g): ...  ... (Porción): ...' or two full lists one after the other
    h100 = [x.start() for x in P100.finditer(t)]
    hpor = [x.start() for x in PPOR.finditer(t)] + [x.start() for x in re.finditer(r"\(\s*porci[o0]n\s*\)|informacion nutricional\s*(?:por\s*)?porci[o0]n", t)]
    keys = [r[0] for r in rows]
    two = [r for r in rows if len([v for v in r[1] if v[1] not in ("%", "kj")]) >= 2]
    n1 = len(rows) - len(two)
    rep = sorted({k for k in keys if keys.count(k) >= 2})
    if len(rep) >= 3 and n1 >= len(two):
        # split where the labels start again
        seen, cut = set(), None
        for i, r in enumerate(rows):
            if r[0] in seen and r[0] in rep and len(seen) >= 3:
                cut = i; break
            seen.add(r[0])
        if cut:
            s1, s2 = rows[:cut], rows[cut:]
            a1, _ = table(s1, True, None); a2, _ = table(s2, True, None)
            p1, p2 = s1[0][2], s2[0][2]
            near = lambda hs, p, lo: max([h for h in hs if lo <= h <= p + 25] or [-1])
            f100, f_por = near(h100, p1, 0), near(hpor, p1, 0)
            g100, gpor = near(h100, p2, s1[-1][2]), near(hpor, p2, s1[-1][2])
            first100 = None
            if g100 > gpor:
                first100 = False
            elif gpor > g100 or f100 > f_por:
                first100 = True
            if first100 is None and sg and sg != 100:
                rr = [a1[k] / a2[k] for k in a1 if a2.get(k)]
                first100 = bool(rr) and float(median(rr)) * (sg / 100) > 0.7 and float(median(rr)) * (sg / 100) < 1.4
            if first100 is not None:
                a, b = (a1, a2) if first100 else (a2, a1)
                if len(a) >= 3:
                    out["nutrition_per_100"] = finish(a)
                if len(b) >= 3:
                    out["nutrition_per_serving"] = finish(b)
                return out
    ratio = 100.0 / sg if sg else None
    if len(two) >= max(3, 0.45 * len(rows)):
        a, b = table(rows, True, ratio, True)
        rr = [a[k] / b[k] for k in a if b.get(k) and a[k] and k != "trans_fat_g"]
        med = float(median(rr)) if rr else None
        flip = False
        if med and ratio and abs(ratio - 1) > 0.08:
            flip = abs(log(med * ratio)) < abs(log(med / ratio))
        elif med and h100 and hpor:
            flip = min(hpor) < min(h100) and med < 1
        if not (h100 or hpor) and not (med and ratio and min(abs(log(med * ratio)), abs(log(med / ratio))) < 0.15):
            return out                                              # two numbers per row but nothing says what they are
        if flip:
            a, b = table(rows, False, ratio, True)
        if ratio:                                                   # a lost decimal point shows as a 10x break of the ratio
            for k in list(a):
                if b.get(k) and a[k]:
                    q = (a[k] / b[k]) / ratio
                    if 8.3 < q < 12:
                        a[k] = round(a[k] / 10, 4)
                    elif 8.3 < 1 / q < 12:
                        b[k] = round(b[k] / 10, 4)
        if len(a) >= 3:
            out["nutrition_per_100"] = finish(a)
        if len(b) >= 3:
            out["nutrition_per_serving"] = finish(b)
        return out
    # ---- one value per nutrient
    one, _ = table(rows, True, None)
    if len(one) < 3:
        return out
    one = finish(one)
    only100 = bool(h100) and not [h for h in hpor if not re.match(r".{0,40}envase", t[h:h + 60])]
    # 'Tamaño por porción: ... (100 g)' is a portion, not a heading
    if only100 and not (sg == 100):
        out["nutrition_per_100"] = one
    elif sg and hpor and not h100:
        out["nutrition_per_serving"] = one; out["proven_dv"] = dv_proof(t, one)
        out["nutrition_per_100"] = {k: round(v * 100.0 / sg, 2) for k, v in one.items()}
        out["per_100_derived_from_serving"] = True
    elif sg and re.search(r"calorias de (?:la )?grasa|valor(?:es)? diario|%\s*vd|colesterol|colest", t) and not h100:
        out["proven_dv"] = dv_proof(t, one)
        out["nutrition_per_serving"] = one                          # the pre-2021 label: always per portion
        out["nutrition_per_100"] = {k: round(v * 100.0 / sg, 2) for k, v in one.items()}
        out["per_100_derived_from_serving"] = True
    return out


KEEP = re.compile(r"porci|100|fuente|significativ|informaci|nutrici|calor|unidad|envase|valor|diari")


def side_text(t):
    """A sentence printed next to the table (ingredients, story, address): no nutrient, no heading, no number."""
    n = norm(t)
    return len(re.findall(r"[a-z]", n)) >= 10 and not re.search(r"\d", n) and not LAB.search(n) and not KEEP.search(n)


def lines(quads):
    """OCR boxes -> text in reading order, one printed row per line (follows the page's tilt)."""
    Q = [(np.asarray(b, dtype=float), t) for b, t, *_ in quads if str(t).strip() and not side_text(str(t))]
    if not Q:
        return ""
    sl = [np.arctan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b, t in Q if len(t) >= 6]
    a = float(np.median(sl)) if sl else 0.0
    c, s = np.cos(-a), np.sin(-a)
    it = []
    for b, t in Q:
        x, y = b[:, 0] * c - b[:, 1] * s, b[:, 0] * s + b[:, 1] * c
        it.append([(y.min() + y.max()) / 2, x.min(), x.max(), y.max() - y.min(), t])
    it.sort(key=lambda r: r[0])
    rows = []
    for r in it:
        best = None
        for g in rows[-6:]:
            h = min(g["h"], r[3])
            if abs(g["y"] - r[0]) < 0.5 * h and not any(r[1] < q[2] - 0.3 * h and r[2] > q[1] + 0.3 * h for q in g["i"]):
                if best is None or abs(g["y"] - r[0]) < abs(best["y"] - r[0]):
                    best = g
        if best:
            best["i"].append(r); best["y"] = float(np.mean([q[0] for q in best["i"]]))
        else:
            rows.append(dict(y=r[0], h=r[3], i=[r]))
    rows.sort(key=lambda g: g["y"])
    return "\n".join(" | ".join(q[4] for q in sorted(g["i"], key=lambda q: q[1])) for g in rows)


def parse_boxes(quads):
    return parse(lines(quads))
