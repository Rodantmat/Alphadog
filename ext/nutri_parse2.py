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
    (None, r"(?:calorias|energia|kcal|calor\.?)\s*(?:de|provenientes de|desde)\s*(?:la\s*)?gras[a-z]*|calories from fat"),
    (None, r"gras[a-z]*\s*(?:acid[a-z]*\s*)?(?:poli|mono|poly)\W{0,2}\s*i?n?sat[a-z]*|(?:poli|mono)\W?insat[a-z]*|omega\s*-?\s*\d|a\W?g\W? (?:mono|poli)[a-z]*"),
    ("saturated_fat_g", r"gras[a-z]*?[\s_|.\-]*(?:acid[a-z]*\s*)?s\W?at[a-z]*\.?|gras[a-z]*\s+at[a-z]*|acidos grasos sat[a-z]*|satur?ated fat|\bsat\.? fat|\bsaturad[ao]s?"),
    ("trans_fat_g", r"gras[a-z]*\s*(?:acid[a-z]*\s*)?tr?ans[a-z]*|acidos grasos trans|trans fat|gras[a-z]*\.?\s*trans"),
    ("fat_g", r"gra[sz5][a-z]*\W{0,3}t[o0]t[a-z]*|total fat|gasa total|lipidos(?: totales)?|materia grasa|\bgrasas?\b(?! de| veg| no| hidro| en)"),
    (None, r"coleste[a-z]*|colest\b\.?|cholesterol"),
    ("added_sugars_g", r"a[a-z]{0,3}cares?\s*a[a-z]{0,4}did[a-z]*|az[a-z]{0,8}\.?\s*a[nñ]?[nñai]?[aá]?d[a-z]*|a[zs][a-z]{2,7}\s*(?:anad|afad|afiad|aiad|anid|aad)[a-z]*|added sugars?|az\.?\s*[a-z]{0,2}adid[a-z]*"),
    (None, r"polialcohol[a-z]*|polioles|alcohol(?:es)? de azucar|sugar alcohol|lactosa|sacarosa|maltodextrina|almidon"),
    ("sugars_g", r"a[a-z]{0,3}cares(?:\s*tot[a-z]*)?|a[zs][uúi]c[a-z]*(?:\s*tot[a-z]*)?|total sugars?|\bsugars?\b|azticares[a-z]*(?:\s*tot[a-z]*)?"),
    ("fiber_g", r"fibr[a-z]*(?:\s*(?:diet[a-z]*|aliment[a-z]*|total))?|dietary fiber|\bfiber\b"),
    ("carbohydrates_g", r"c[ao]r[bd][a-z]*[.,]?(?:[- ]*\n?\s*dratos)?(?:\s*(?:tot[a-z]*|disp[a-z]*))?|hidratos de carbono(?:\s*(?:tot[a-z]*|disp[a-z]*))?|\bcarb\W{0,3}tot[a-z]*|total carb[a-z]*|glucidos"),
    ("protein_g", r"pr[o0][t7][ae]?[ei][a-z]*"),
    ("sodium_mg", r"s[o0]d[il1][a-z]{0,2}\b|\bsodium\b"),
    ("salt_g", r"\bsal\b(?=\W{0,3}\d)"),
    ("energy_kcal", r"calor[ií1f][a-z]*(?:\s*\(?\s*[kx][ce]?[ao]l\)?)?|energ[a-z]*(?:\s*\(?\s*kcal\)?)?|valor (?:energetico|calorico)|contenido (?:energetico|calorico)|calories"),
    (None, r"vit(?:amina)?\W{0,2}\s*[a-k]\d{0,2}(?=\W|\d|o\s|$)|vitam[a-z]*|calcio|hierro|zin[ce]|potas[a-z]*|fosforo|magnesi[a-z]*|yodo|iodo|selenio|cobre|mangan[a-z]*|cromo|niacina|tiamina|"
           r"riboflavina|folat[a-z]*|acido (?:folico|pantotenico|linol[a-z]*|araquid[a-z]*|docos[a-z]*)|biotina|colina|taurina|inositol|cafeina|l-?carnitina|nucleotid[a-z]*|cloruro|cloro|"
           r"calcium|iron|potassium|dha\b|ara\b|epa\b|ceniza[a-z]*|humedad|creatina|leucina|isoleucina|valina|glutamina|bcaa[a-z]*|colageno"),
]
LAB = re.compile("|".join(f"(?P<g{i}>{rx})" for i, (_, rx) in enumerate(L)))
NUM = r"\d{1,4}(?:[.,]\d{1,3})?"
BAD = 9999.999                                              # a number that was printed but could not be read
VAL = re.compile(rf"(?P<lt><|menos de|menor a)?\s*(?P<v>{NUM})\s*(?P<u>kcal|cal\b|kj|mcg|ug|mg|gr?\b|g(?=\d|[a-z(|,;]|$)|%)?", re.I)
P100 = re.compile(r"(?:por|per|en|x|cada)?\s*\(?\s*1[0o]{2}\s*(?:g|gr|gramos|m[l1i]|mililitros|cc)\b\.?\)?|por\s*100\b(?!\s*%)")
PPOR = re.compile(r"(?:cantidad|aporte)?\s*(?:p[oa]r|/|x)\s*(?:cada\s*)?p[o0]r[cg]i[o0]n\w*|cantidad\s*(?:por|/)?\s*(?:racion|servicio)|por\s*(?:racion|servicio|envase|unidad|sobre|botella|lata)\b|per serving|amount per serving")
SERV = re.compile(r"\b(?:[tl]?amano|tam\.?|porci[o0]n|racion|serving size|serving)[^%]{0,70}?[(\[]?\s*(\d{1,4}(?:[.,]\d{1,2})?)\s*(g|gr|gramos|ml|cc)\b")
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
    t = re.sub(r"\b1[0o]{2}\s?[9q]\b(?!\s*(?:g|mg|kcal))", "100 g", t)               # '(100 9)', 'por 1009' : the g read as 9
    t = re.sub(r"(porci|taza|unid|cuch|barra|sobre|gallet|paquete|vaso|tajada|envase|porzi|size)([^()\n]{0,40})\((\d{1,3})\s?[9q]\)", r"\1\2(\3 g)", t)
    t = re.sub(r"(\d)\s?(?:q|y|a|o)\b(?=\s*(?:[,.;|)(]|\d|[a-z]{4,}|$))", r"\1 g", t)      # '19 q', '0 y': the g read as another letter
    t = re.sub(r"(?<![\d.,])o\s?(m?[g9])\b", lambda m: "0 " + m.group(1).replace("9", "g"), t)     # 'Og', 'Omg', 'O9'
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
        if not vals and key == "energy_kcal":                      # the kcal figures printed on their own line under the headings
            for l in t[m.end():m.end() + 160].split("\n")[1:5]:
                if LAB.search(l):
                    break
                if re.fullmatch(r"[\s|]*\d{1,4}(?:[.,]\d)?\s*(?:kcal)?[\s|]+\d{1,4}(?:[.,]\d)?\s*(?:kcal)?[\s|]*", l):
                    vals = [(f(v), "", False, v) for v in re.findall(r"\d+(?:[.,]\d)?", l)[:2]]
                    break
        if vals:
            out.append((key, vals, m.start()))
    return out


def cands(key, tok):
    """Every reasonable meaning of one printed number, with a cost: [(value in our unit, cost, half of its last digit)]."""
    v, u, lt, raw = tok
    s = raw.replace(",", ".")
    if v == BAD:
        return []
    out = []

    def add(txt, unit, cost):
        if re.fullmatch(r"0\d+", txt):
            txt = "0." + txt[1:]                                    # '04 g' = 0.4: labels never print a leading zero without its point
        x = float(txt)
        res = 10.0 ** -(len(txt.split(".")[1]) if "." in txt else 0)
        if key == "energy_kcal":
            k = 1 / 4.184 if unit == "kj" else 1.0
        elif key == "sodium_mg":
            k = 1000.0 if unit in ("g", "gr") and x < 10 else 1.0
        else:
            k = 0.001 if unit == "mg" else 1.0
        if lt and x <= 1:
            out.append((0.0, cost, res * k)); return
        out.append((round(x * k, 5), cost, res * k / 2))
        if "." not in txt and len(txt) >= 2 and unit != "mg":
            out.append((round(x * k / 10, 5), cost + 2.0, res * k / 20))       # lost decimal point
    if key == "energy_kcal":
        if u in ("g", "gr", "mg", "mcg", "ug", "%"):
            return []
        add(s, u, 0.0)
    elif key == "sodium_mg":
        if u in ("%", "kcal", "cal", "kj", "mcg", "ug"):
            return []
        add(s, u or "mg", 0.0 if u else 0.6)
    else:
        if u in ("%", "kcal", "cal", "kj", "mcg", "ug"):
            return []
        if u:
            add(s, u, 0.0)
        else:
            if len(s) >= 2 and s[-1] == "9" and s[-2] != ".":
                add(s[:-1], "g", 0.3)                               # '39' is '3 g': the unit read as a 9
            if s in ("60", "6 0", "00", "og"):
                out.append((0.0, 0.7, 0.5))                         # '0g' read as '60'
            add(s, "g", 1.0 if s[-1] == "9" and len(s) >= 2 else 0.5)
    return out


def limit(key, grams):
    """Nothing in grams g of food can exceed this."""
    return 9.05 * grams + 5 if key == "energy_kcal" else 400.0 * grams if key == "sodium_mg" else 1.02 * grams + 0.5


def pair(key, x, y, sg):
    """Best (per 100, per portion) meaning of two printed numbers for a portion of sg grams -> (a, b, cost, proven)."""
    best = None
    for a, ca, ra in cands(key, x):
        if a > limit(key, 100):
            continue
        for b, cb, rb in cands(key, y):
            want = a * sg / 100.0
            tol = rb * 1.15 + ra * sg / 100.0 + 0.02 * b + (0.03 * b if key == "energy_kcal" else 0)
            d = abs(want - b)
            c = ca + cb + (0.0 if d <= tol else min(6.0, 1.0 + 6.0 * abs(log((want + 0.02) / (b + 0.02)))))
            if best is None or c < best[2]:
                best = (a, b, c, d <= tol and a > 0)
    return best


def two_columns(prs, sg, h_first100=True, known=True):
    """prs: {key: (tok, tok)} -> (per100, per_portion, proven, cost) choosing which column is the 100 g one."""
    res = []
    for flip in (False, True) if known else ((False,) if h_first100 else (True,)):
        a, b, ok, tot = {}, {}, [], 0.0
        for k, (x, y) in prs.items():
            p = pair(k, y, x, sg) if flip else pair(k, x, y, sg)
            if p is None:
                continue
            tot += min(p[2], 4.0)
            clean = (y if flip else x)
            if p[3] or p[2] < 1.0 or (p[0] == 0 and p[1] == 0):
                a[k], b[k] = p[0], p[1]
                if p[3]:
                    ok.append(k)
            elif clean[1] and clean[0] != BAD:                       # the two columns disagree: keep the 100 g figure only if it was printed whole
                q = cands(k, clean)
                if q and q[0][1] == 0:
                    a[k] = q[0][0]
        res.append((tot + (0.5 if flip == h_first100 else 0.0), a, b, ok))
    tot, a, b, ok = min(res, key=lambda r: r[0])
    return a, b, ok, tot


def portion_of(prs):
    """Portion weight implied by the two columns when it is not printed (or misread): several rows must agree."""
    rr = []
    for k, (x, y) in prs.items():
        if k != "trans_fat_g" and (x[1] or k == "energy_kcal") and (y[1] or k == "energy_kcal") and x[0] not in (0, BAD) and y[0] not in (0, BAD):
            cx, cy = cands(k, x), cands(k, y)
            if cx and cy and cx[0][0] and cy[0][0] and cy[0][0] >= 1:
                rr.append(100.0 * cy[0][0] / cx[0][0])
    if len(rr) < 3:
        return None
    m = median(rr)
    return round(m, 1) if sum(abs(r - m) <= 0.06 * m for r in rr) >= max(3, 0.6 * len(rr)) else None


def one_column(rows, t, grams=100.0):
    """One number per nutrient: the daily-value percentage printed beside it and the energy sum pick the meaning -> (values, proven)."""
    ms = list(LAB.finditer(t))
    opt, ok = {}, set()
    for key, vals, pos in rows:
        if key in ok:
            continue
        cs = cands(key, vals[0]) if vals[0][1] != "kj" or len(vals) == 1 else (cands(key, vals[1]) or cands(key, vals[0]))
        cs = [c for c in cs if c[0] <= limit(key, grams)]
        if not cs:
            continue
        if key in DV:
            i = next((i for i, m in enumerate(ms) if m.start() == pos), None)
            seg = t[pos:ms[i + 1].start() if i is not None and i + 1 < len(ms) else pos + 80]
            for p in [float(p) for p in re.findall(r"(\d{1,3})\s*%", seg)[:2]]:
                hit = [c for c in cs if c[0] > 0 and p >= 1 and abs(p - c[0] / DV[key] * 100) <= max(1.0, 0.06 * p, c[2] / DV[key] * 100 + 0.5)]
                if hit:
                    cs = [min(hit, key=lambda c: c[1])]; ok.add(key); opt.pop(key, None); break
                if p >= 5:                                          # off by 3x or more from its own percentage: misread
                    cs = [c for c in cs if c[0] and 1 / 3 < p / (c[0] / DV[key] * 100) < 3] or cs[:0]
            if not cs:
                continue
        opt[key] = opt[key] + [(c[0], c[1] + 0.6, c[2]) for c in cs] if key in opt else cs
    pick = {k: min(v, key=lambda c: c[1]) for k, v in opt.items()}
    M = ("energy_kcal", "fat_g", "carbohydrates_g", "protein_g")
    if all(k in opt for k in M):
        best = None
        for e in opt[M[0]][:6]:
            for fa in opt[M[1]][:6]:
                for c in opt[M[2]][:6]:
                    for p in opt[M[3]][:6]:
                        est = 9 * fa[0] + 4 * c[0] + 4 * p[0]
                        d = abs(est - e[0])
                        cost = e[1] + fa[1] + c[1] + p[1] + (0 if d <= max(10, 0.06 * e[0]) else min(8.0, 1 + 20.0 * d / max(est, e[0], 1)))
                        if best is None or cost < best[0]:
                            best = (cost, (e, fa, c, p))
        pick.update(dict(zip(M, best[1])))
    out = {k: c[0] for k, c in pick.items()}
    for part, whole in (("saturated_fat_g", "fat_g"), ("trans_fat_g", "fat_g"), ("sugars_g", "carbohydrates_g"), ("fiber_g", "carbohydrates_g"), ("added_sugars_g", "sugars_g")):
        if part in out and whole in out and out[part] > out[whole] + 0.3:
            fit = [c for c in opt[part] if c[0] <= out[whole] + 0.3]
            if fit:
                out[part] = min(fit, key=lambda c: c[1])[0]
            else:
                out.pop(part)
    return out, sorted(ok & set(out))


def toks_ok(key, vals):
    v = [x for x in vals if x[1] not in ("%", "ug", "mcg")]
    if key == "energy_kcal":
        v = [x for x in v if x[1] not in ("g", "gr", "mg")]
        if any(x[1] == "kj" for x in v) and any(x[1] in ("kcal", "") for x in v):
            v = [x for x in v if x[1] != "kj"]
    else:
        v = [x for x in v if x[1] not in ("kcal", "kj", "cal")]
    return v


def unnamed_rows(t, a, b, g, ok):
    """Res. 810/2021 fixes the row order: ... added sugars, protein, sodium. When the names of those two rows were not read but their
    numbers were, they are taken only if both columns agree with the portion and the energy sum then closes."""
    if not g or "protein_g" in a or not all(k in a for k in ("fat_g", "carbohydrates_g", "energy_kcal")):
        return
    ls = t.split("\n")
    last = [i for i, l in enumerate(ls) if any(m.group(f"g{j}") is not None for m in LAB.finditer(l) for j in range(len(L)) if L[j][0] in ("added_sugars_g", "sugars_g"))]
    if not last or last[-1] + 1 >= len(ls):
        return
    got = []
    for l in ls[last[-1] + 1:last[-1] + 3]:
        v = [(f(m.group("v")), (m.group("u") or "").lower(), bool(m.group("lt")), m.group("v")) for m in VAL.finditer(l)]
        if LAB.search(l) or len(v) != 2 or re.search(r"[a-z]{4,}", l):
            break
        got.append(v)
    if not got or got[0][0][1] not in ("g", "gr"):
        return
    p = pair("protein_g", got[0][0], got[0][1], g)
    if not p or not p[3] or coherent(dict(a, protein_g=p[0])) > 0.05:
        return
    a["protein_g"], b["protein_g"] = p[0], p[1]; ok.append("protein_g")
    if len(got) > 1 and got[1][0][1] == "mg" and "sodium_mg" not in a:
        p = pair("sodium_mg", got[1][0], got[1][1], g)
        if p and p[3]:
            a["sodium_mg"], b["sodium_mg"] = p[0], p[1]; ok.append("sodium_mg")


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
    m = [x for x in SERV.finditer(t) if not re.search(r"azuc|gras|satur|carb|sodio|prote|fibra|calor|vit", x.group()[:x.start(1) - x.start()]) and 1 <= f(x.group(1)) <= 1000 and not re.search(r"por\s*$|1[0o]{2}\s*(?:g|ml)\s*$", t[max(0, x.start(1) - 5):x.start(1)] if f(x.group(1)) == 100 else "")]
    if not m:                                                       # the portion's words and its weight are apart: '1 taza (240 mL)'
        m = [x for x in re.finditer(r"\d\s*(?:/\s*\d+)?\s*(?:[a-z.]{2,14}\s*){1,3}[|]?\s*\((\d{1,4}(?:[.,]\d{1,2})?)\s*(g|gr|gramos|ml|cc)\)", t) if 1 <= f(x.group(1)) <= 1000]
    m.sort(key=lambda x: "(" not in x.group())                       # '(38 g)' is the printed form; a loose number only if there is none
    sg = f(m[0].group(1)) if m else None
    if sg:
        out["serving_g"], out["serving_size"] = sg, f"({m[0].group(1)} {'ml' if m[0].group(2) in ('ml', 'cc') else 'g'})"
    # everything after the daily-value footnote of old labels is a reference table
    ft = FOOT.search(t)
    rows = rows_of(t)
    if ft:
        before = [r for r in rows if r[2] < ft.start()]
        if {"energy_kcal", "fat_g", "carbohydrates_g", "protein_g"} <= {r[0] for r in before}:
            rows = before
        else:
            rows = [r for r in rows if not re.search(r"menos de\s*[|]?\s*\d{2,}|2000\s*[|]?\s*2500", t[r[2]:r[2] + 60])]
    if len({r[0] for r in rows}) < 3:
        return out
    h100 = [x.start() for x in P100.finditer(t)]
    hpor = [x.start() for x in PPOR.finditer(t)] + [x.start() for x in re.finditer(r"\(\s*porci[o0]n\s*\)|informacion nutricional\s*(?:por\s*)?porci[o0]n", t)]
    rows = [(k, toks_ok(k, v), p) for k, v, p in rows]
    rows = [r for r in rows if r[1]]
    keys = [r[0] for r in rows]
    two = {}
    for k, v, _ in rows:
        if len(v) >= 2 and k not in two:
            two[k] = (v[0], v[1])
    rep = sorted({k for k in keys if keys.count(k) >= 2})
    first100 = not (hpor and h100 and min(hpor) < min(h100) and False)

    def put(prs, order100, known, headed=False):
        g = sg
        est = portion_of(prs) if order100 else None
        if g is None and est and est > 105 and not headed:
            return False                                            # nothing printed says which list is the 100 g one
        if g is None or (est and abs(est - g) > 0.12 * g and not (100 * 100.0 / est) * 0.88 < g < (100 * 100.0 / est) * 1.12):
            g = est
            if g:
                out["serving_g"], out["serving_size"], out["serving_g_estimated"] = g, f"({g:g} g)", True
        if not g:
            return False
        a, b, ok, _ = two_columns(prs, g, order100, known)
        unnamed_rows(t, a, b, g, ok)
        if len(a) >= 3:
            out["nutrition_per_100"] = finish(a); out["proven"] = ok
        if len(b) >= 3:
            out["nutrition_per_serving"] = finish(b)
        return len(a) >= 3
    # sections: '(Por 100 g): ...  (Porción): ...', two full lists one after the other
    if len(rep) >= 3 and len(two) <= len(rows) - len(two):
        seen, cut = set(), None
        for i, r in enumerate(rows):
            if r[0] in seen and r[0] in rep and len(seen) >= 3:
                cut = i; break
            seen.add(r[0])
        if cut:
            d1, d2 = {}, {}
            for k, v, _ in rows[:cut]:
                d1.setdefault(k, v[0])
            for k, v, _ in rows[cut:]:
                d2.setdefault(k, v[0])
            prs = {k: (d1[k], d2[k]) for k in d1 if k in d2}
            p1, p2 = rows[0][2], rows[cut][2]
            near = lambda hs, p, lo: max([h for h in hs if lo <= h <= p + 25] or [-1])
            f1, fp, g1, gp = near(h100, p1, 0), near(hpor, p1, 0), near(h100, p2, rows[cut - 1][2]), near(hpor, p2, rows[cut - 1][2])
            order = False if g1 > gp else True if (gp > g1 or f1 > fp) else None
            if order is not None or sg:
                put(prs, order is not False, order is None or sg is not None)
                a = out.get("nutrition_per_100")
                if a is not None:                                   # nutrients read in one list only: the 100 g list's own clean figures
                    src = rows[:cut] if order is not False else rows[cut:]
                    extra, _ = one_column(src, t)
                    for k, v in extra.items():
                        a.setdefault(k, v)
                    return out
    if len(two) >= 3 and len(two) >= 0.4 * len(set(keys)) and not re.search(r"valor(?:es)? diario", t[:rows[-1][2]]):
        if not (h100 or sg):
            return out
        put(two, first100, sg is not None, bool(h100 and hpor and min(h100) < max(hpor) and "\n" not in t[min(h100):min([h for h in hpor if h > min(h100)] or [min(h100)])]))
        a = out.get("nutrition_per_100")
        if a is not None:
            for k, v, _ in rows:
                if k not in a and len(v) == 1 and cands(k, v[0]) and cands(k, v[0])[0][0] == 0:
                    a[k] = 0.0
            return out
        if h100 and hpor:
            return out
    if sg and len(two) >= 2 and not (h100 and hpor):                # headings lost, but two columns that fit the portion
        _, _, okp, _ = two_columns(two, sg, True, True)
        if len(okp) >= 2 and len(okp) >= 0.6 * len(two):
            put(two, True, True)
            return out
    # one value per nutrient
    one, ok = one_column(rows, t, sg if sg and not (h100 and not hpor) else 100.0)
    if len(one) < 3:
        return out
    one = finish(one)
    porlab = re.search(r"calorias de (?:la )?grasa|valor(?:es)? diario|%\s*vd|colesterol|colest|cantidad\s*(?:por|/)\s*porci", t)
    only100 = bool(h100) and not [h for h in hpor if not re.match(r".{0,40}envase", t[h:h + 60])]
    if h100 and hpor and len(two) >= 2:
        return out                                                  # two-column label of which too little was read
    if only100 and sg != 100:
        out["nutrition_per_100"] = one
    elif sg and not only100 and (hpor or porlab) and not (h100 and not porlab):
        out["nutrition_per_serving"], out["proven"] = one, ok
        out["nutrition_per_100"] = {k: round(v * 100.0 / sg, 2) for k, v in one.items()}
        out["per_100_derived_from_serving"] = True
    return out


def trusted(r):
    """The table proves itself: most of its figures agree with the portion column or the daily values, and the energy sum closes."""
    d, ok = r.get("nutrition_per_100") or {}, set(r.get("proven") or [])
    c = coherent(d)
    if c is None or (c > 0.10 and abs(d["energy_kcal"]) > 40):
        return False
    need = [k for k in ("energy_kcal", "fat_g", "saturated_fat_g", "carbohydrates_g", "protein_g", "sodium_mg", "sugars_g") if d.get(k)]
    if r.get("per_100_derived_from_serving"):
        need = [k for k in need if k in ("fat_g", "carbohydrates_g", "sodium_mg", "saturated_fat_g")]
    return not need or sum(k in ok for k in need) >= 0.7 * len(need)


KEEP = re.compile(r"porci|100|fuente|significativ|informaci|nutrici|calor|unidad|envase|valor|diari")


def side_text(t):
    """A sentence printed next to the table (ingredients, story, address): no nutrient, no heading, no number."""
    n = norm(t)
    if re.search(r"registro|sanitario|invima|\bnsoc|www\.|\.com|@|\btel\b|\bcalle\b|\bcra\b|carrera|industria col|\bnit\b|fabricad|importad|distribuid", n) and len(LAB.findall(n)) < 2:
        return True
    return len(re.findall(r"[a-z]", n)) >= 10 and not re.search(r"\d", n) and not LAB.search(n) and not KEEP.search(n)


ROW_ORDER = ["energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "added_sugars_g", "protein_g", "sodium_mg"]


def rows_at(Q, turn):
    """Boxes -> rows of text, the page turned by `turn` quarter turns and straightened."""
    long = [(b, t) for b, t in Q if len(t) >= 6]
    def ang(b):
        e = b[1] - b[0], b[3] - b[0]                                # the long side of a box is its text direction (up to 180 degrees)
        d = e[0] if np.hypot(*e[0]) >= np.hypot(*e[1]) else e[1]
        return np.arctan2(d[1], d[0])
    base = turn * np.pi / 2
    dev = [(ang(b) - base + np.pi / 4) % (np.pi / 2) - np.pi / 4 for b, t in long]
    a = base + (float(np.median(dev)) if dev else 0.0)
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


def lines(quads):
    """OCR boxes -> text in reading order, one printed row per line. The reader turns each box by itself, so a sideways or upside-down
    photo gives good words in the wrong order: every quarter turn that fits the box shapes is tried and the one that makes a table wins."""
    Q = [(np.asarray(b, dtype=float), str(t)) for b, t, *_ in quads if str(t).strip() and not side_text(str(t))]
    if not Q:
        return ""
    tall = sum(np.hypot(*(b[3] - b[0])) > np.hypot(*(b[1] - b[0])) for b, t in Q if len(t) >= 5)
    turns = (1, 3) if tall > 0.5 * max(1, sum(len(t) >= 5 for _, t in Q)) else (0, 2)
    best = None
    for i, turn in enumerate(turns):
        txt = rows_at(Q, turn)
        r = parse(txt)
        order, seen = [], set()
        for k, _, _ in rows_of(pre(txt)):
            if k in ROW_ORDER and k not in seen:
                seen.add(k); order.append(ROW_ORDER.index(k))
        down = sum(1 if y > x else -1 for x, y in zip(order, order[1:]))      # the regulated row order tells which way is up
        sc = 0.8 * down + 2 * len(r.get("proven") or []) + len(r.get("nutrition_per_100") or {}) + 0.1 * len(rows_of(pre(txt))) - 0.01 * i
        if best is None or sc > best[0]:
            best = (sc, txt)
    return best[1]


def parse_boxes(quads):
    return parse(lines(quads))
