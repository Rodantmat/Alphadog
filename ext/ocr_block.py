"""Second-pass ingredient reader: PP-OCRv6 *medium* on the full-resolution photo, then the text block under the
ingredient heading (optionally cropped from the original, enlarged and read again). CTC OCR only: it can misread,
it cannot invent text. The accept gates stay in ocr_batch.good_ingredients."""
import logging
import os
import re
import unicodedata

import cv2
import numpy as np

import nutri_parse2
import ocr_reader

HEAD = re.compile(r"ngredi[ea]nt|ingr\.\s*:|composici[oó]n\s*[:;]|composition\s*[:;]|\binci\s*[:;]|formula cualitativa|componentes\s*:")
HEAD_CUT = re.compile(r"^.*?(ngredi[ea]nt[a-z]{0,2}|ingr\.|composici[oó]n|composition|\binci|formula cualitativa|componentes)\s*[:;.)/]?\s*", re.I)
STOP = re.compile(ocr_reader.STOP.replace("|ingredients:)", ")") + r"|precauci|instruccion|modo de (uso|empleo)|hech[oa] en|made in|directions|warning")
_ENG = {}


def fold(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def engine(size="medium"):
    if size not in _ENG:
        from rapidocr import ModelType, OCRVersion, RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        mt = ModelType.MEDIUM if size == "medium" else ModelType.SMALL
        _ENG[size] = RapidOCR(params={"Det.ocr_version": OCRVersion.PPOCRV6, "Rec.ocr_version": OCRVersion.PPOCRV6,
                                      "Det.model_type": mt, "Rec.model_type": mt, "Global.max_side_len": 3200,
                                      "Global.log_level": "warning",
                                      "EngineConfig.onnxruntime.intra_op_num_threads": int(os.environ.get("ORT_THREADS", "-1"))})
    return _ENG[size]


def decode(b, max_side=3200, min_side=1600):
    a = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_UNCHANGED)
    if a is None:
        return None
    a = ocr_reader.flatten(a)
    s = max(a.shape[:2])
    f = max_side / s if s > max_side else (min_side / s if s < min_side else 1.0)
    return a if f == 1.0 else cv2.resize(a, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)


def boxes(a, size="medium"):
    r = engine(size)(a)
    if r is None or r.boxes is None or r.txts is None:
        return []
    out = []
    for p, t, c in zip(r.boxes, r.txts, r.scores):
        xs, ys = [float(v[0]) for v in p], [float(v[1]) for v in p]
        out.append(dict(t=t, c=float(c), x0=min(xs), x1=max(xs), y0=min(ys), y1=max(ys), y=(min(ys) + max(ys)) / 2,
                        h=max(ys) - min(ys)))
    return out


def blocks(bx):
    """One candidate per heading: (text, mean confidence, bounding box). Follows the column under/right of the heading,
    line by line, and ends at a stop phrase or at a gap bigger than the line spacing."""
    out = []
    for hd in [b for b in bx if HEAD.search(fold(b["t"]))]:
        h = max(hd["h"], 8)
        used = [hd]
        first = [hd]
        for b in sorted(bx, key=lambda b: b["x0"]):   # rest of the heading's own line
            if b is not hd and abs(b["y"] - hd["y"]) < 0.6 * h and 0 <= b["x0"] - first[-1]["x1"] < 4 * h:
                first.append(b)
        used = list(first)
        lines = [" ".join(b["t"] for b in first)]
        lines[0] = HEAD_CUT.sub("", lines[0], count=1)
        L, R = hd["x0"], max(b["x1"] for b in first)
        last_y, lh = hd["y"], h
        rest = sorted((b for b in bx if b not in used and b["y"] > hd["y"] + 0.6 * h), key=lambda b: (b["y"], b["x0"]))
        while rest:
            near = [b for b in rest if b["y"] - last_y <= 2.3 * lh and 0.55 * lh <= b["h"] <= 1.8 * lh
                    and b["x0"] < R + lh and b["x1"] > L - lh and b["x0"] > L - max(6 * lh, 0.5 * (R - L))]
            if not near:
                break
            top = min(near, key=lambda b: b["y"])
            row = sorted((b for b in near if b["y"] - top["y"] < 0.6 * lh), key=lambda b: b["x0"])
            text = " ".join(b["t"] for b in row)
            m = STOP.search(fold(text))
            if m and sum(len(x) for x in lines) > 15:
                lines.append(text[:m.start()])
                break
            lines.append(text)
            used += row
            L, R = min(L, row[0]["x0"]), max(R, max(b["x1"] for b in row))
            last_y = float(np.mean([b["y"] for b in row]))
            lh = float(np.median([b["h"] for b in used]))
            rest = [b for b in rest if b not in row and b["y"] > last_y]
        txt = ""
        for ln in lines:
            ln = ln.strip()
            if not ln:
                continue
            txt = txt[:-1] + ln if txt.endswith("-") else (txt + " " + ln if txt else ln)
        m = STOP.search(fold(txt))
        if m and m.start() > 15 and len(fold(txt)) == len(txt):
            txt = txt[:m.start()]
        txt = re.sub(r"\s+", " ", txt).strip(" .,:;")
        if len(txt) >= 12:
            rect = (min(b["x0"] for b in used), min(b["y0"] for b in used), max(b["x1"] for b in used), max(b["y1"] for b in used))
            out.append((txt[:2500], float(np.mean([b["c"] for b in used])), rect, float(np.median([b["h"] for b in used]))))
    return sorted(out, key=lambda c: (c[0].count(","), len(c[0])), reverse=True)


def crop_up(a, rect, lh, target_h=44):
    """Crop the block (generous margin, wider to the right/below where lines get lost) and enlarge small print."""
    x0, y0, x1, y1 = rect
    H, W = a.shape[:2]
    m = 2.5 * lh
    c = a[max(int(y0 - m), 0):min(int(y1 + 2 * m), H), max(int(x0 - m), 0):min(int(x1 + 2 * m), W)]
    f = min(max(target_h / max(lh, 6), 1.0), 4.0, 3200 / max(c.shape[:2]))
    return c if f <= 1.05 else cv2.resize(c, None, fx=f, fy=f, interpolation=cv2.INTER_LANCZOS4)


def read_ingredients(a, size="medium"):
    """-> (candidates from the full photo, candidates from the enlarged crop, crop). Rotates when no heading is found."""
    bx = boxes(a, size)
    cand = blocks(bx)
    if not cand and sum(len(b["t"]) for b in bx) > 80:
        for code in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE):
            x = cv2.rotate(a, code)
            c2 = blocks(boxes(x, size))
            if c2:
                a, cand = x, c2
                break
    if not cand:
        return [], [], None
    cr = crop_up(a, cand[0][2], cand[0][3])
    return cand, blocks(boxes(cr, size)), cr


# text that is under an ingredient-like heading but is not (only) an ingredient list: recipes, directions, warnings,
# marketing, nutrition-table rows leaking in from the next column. These only ever REJECT, on top of the normal gate.
JUNK = re.compile(r"porciones|\btazas?\b|cucharad|hornear|espolvor|indicaciones|dosificacion|posologia|rinse|contact with|keep out|"
                  r"manten\w* fuera|consulte|\?|proceso de|fuente de|nutritiva|disfruta|nuestr[oa]s?\b|\brutina|calorias|kcal|"
                  r"dietary fib|% ?vd\b|valor diario|www\.|@|\baprox|\d+ ?(huevos|tiras|arepas)|maximo|minimo|humedad|"
                  r"grasa (total|saturada|trans)|carbohidrat|contribuye|ingesta|temperatura|conservar|almacen")
# trailing statements that follow a list on the label: cut there
TAIL = re.compile(r"[.\s]*\b(empacado|manufacturado|se procesa|elaborado|por porcion|titular|alergenos|contiene:|conservese|no conservar|"
                  r"almacen|fabricado|importado|distribuido)")


def cut_tail(t):
    if not t:
        return t
    f = fold(t)
    m = TAIL.search(f) if len(f) == len(t) else None
    return t[:m.start()].strip(" .,:;") if m and m.start() > 15 else t


def agree(a, b):
    """Word overlap (Jaccard) of the two independent readings of the same block."""
    x, y = set(re.findall(r"[a-z]{3,}", fold(a or ""))), set(re.findall(r"[a-z]{3,}", fold(b or "")))
    return len(x & y) / max(len(x | y), 1)


def strict(full, crop, conf, vocab, lane):
    """-> True when the reading is safe to store: confident OCR, both readings agree, list shaped, no junk."""
    t = fold(full or "")
    if not full or conf < 0.93 or JUNK.search(t):
        return False
    if len(re.findall(r"[,;\u2022\u00b7]", full)) < 2 or agree(cut_tail(full), cut_tail(crop)) < 0.75:
        return False
    w = re.findall(r"[a-z]{3,}", t)
    if lane in ("pc", "clean", "supp"):
        return len(w) >= 3
    return len(w) >= 3 and sum(x in vocab for x in w) / len(w) >= 0.8


def read_nutrition(a):
    """Nutrition table with the PP-OCRv6 reader and the existing table/inline parsers (same record shape as parse_image)."""
    eng = engine("small")

    def call(img, **kw):
        r = eng(img)
        if r is None or r.boxes is None:
            return None, None
        return [[p.tolist(), t, float(c)] for p, t, c in zip(r.boxes, r.txts, r.scores)], None
    old, ocr_reader._RAPID = ocr_reader._RAPID, call
    try:
        x, res, _ = ocr_reader.rapid_view(a)
        if not res:
            return {}
        txt = ocr_reader._rapid_lines(res)
        r = ocr_reader.parse_text(txt)
        r["label_text"] = " ".join(txt.split())[:3000]     # for statements like 'No es fuente significativa de ...'
        r.pop("ingredients", None)
        nut = ocr_reader.parse_inline(txt)
        tab = ocr_reader.parse_table(x, res)
        sg = tab.pop("serving_g", None) or r.get("serving_g")
        for k, v in tab.items():
            if len(v) >= len(nut.get(k) or {}):
                nut[k] = v
        if nut.get("per_100"):
            r["nutrition_per_100"] = nut["per_100"]
        if nut.get("per_serving"):
            r["nutrition_per_serving"] = nut["per_serving"]
            if sg and not nut.get("per_100"):
                r["nutrition_per_100"] = {k: round(v * 100.0 / sg, 2) for k, v in nut["per_serving"].items()}
                r["per_100_derived_from_serving"] = True
        if sg:
            r["serving_g"] = sg
        r["lines"] = nutri_parse2.lines(res)[:5000]        # every printed row, kept so a better parser never needs the photo again
        n2 = nutri_parse2.parse(r["lines"])
        if n2.get("nutrition_per_100"):
            keep = dict(n2, lines=r["lines"], label_text=r["label_text"], old_read={k: r.get(k) for k in ("nutrition_per_100", "nutrition_per_serving", "serving_size", "serving_g") if r.get(k)})
            if nutri_parse2.trusted(n2):
                return keep
            r["new_read"] = {k: n2.get(k) for k in ("nutrition_per_100", "nutrition_per_serving", "serving_size", "serving_g", "proven", "per_100_derived_from_serving") if n2.get(k)}
        return r
    finally:
        ocr_reader._RAPID = old
