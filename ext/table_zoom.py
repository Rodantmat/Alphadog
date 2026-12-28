"""Nutrition table reader with a zoom: find the table in the whole photo, straighten and enlarge just that part, read it again.
In a store photo the table is often 300 px of a 1000 px picture: letters 8-10 px high, below what the recogniser reads well."""
import os, re, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_block, ocr_reader  # noqa: E402,E401

LABEL = re.compile(r"grasa|saturad|trans\b|carbohid|azucar|fibra|protein|sodio|calor|energia|porcion|nutricional|fat\b|sugar|sodium|colesterol|calcio|hierro|vitamina|zinc")


def quads(a, size="small"):
    r = ocr_block.engine(size)(a)
    if r is None or r.boxes is None or r.txts is None:
        return []
    return [(np.array(b, dtype=np.float32), t, float(c)) for b, t, c in zip(r.boxes, r.txts, r.scores)]


def hits(qs):
    return [q for q in qs if LABEL.search(ocr_block.fold(q[1]))]


def locate(a):
    """-> (image in reading orientation, label boxes, all boxes)"""
    best = (a, [], [])
    for code in (None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE):
        x = a if code is None else cv2.rotate(a, code)
        q = quads(x); h = hits(q)
        if len(h) > len(best[1]):
            best = (x, h, q)
        if len(h) >= 6:
            break
    return best


def crop(x, h, allq, target=40):
    hs = [np.linalg.norm(b[3] - b[0]) for b, _, _ in h]
    lh = max(6.0, float(np.median(hs)))
    ang = float(np.median([np.degrees(np.arctan2(b[1][1] - b[0][1], b[1][0] - b[0][0])) for b, _, _ in h if np.linalg.norm(b[1] - b[0]) > 3 * lh] or [0.0]))
    pts = np.concatenate([b for b, _, _ in h])
    x0, y0, x1, y1 = pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()
    w = x1 - x0
    for b, _, _ in allq:                                   # numbers printed right of the labels belong to the table
        cy, cx = b[:, 1].mean(), b[:, 0].mean()
        if y0 - lh <= cy <= y1 + lh and x0 - lh <= cx <= x1 + max(14 * lh, 1.2 * w):
            x1 = max(x1, b[:, 0].max()); x0 = min(x0, b[:, 0].min())
    m = 2.2 * lh
    H, W = x.shape[:2]
    if abs(ang) > 0.6 and abs(ang) < 20:
        M = cv2.getRotationMatrix2D(((x0 + x1) / 2, (y0 + y1) / 2), ang, 1)
        x = cv2.warpAffine(x, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    c = x[max(int(y0 - m), 0):min(int(y1 + m), H), max(int(x0 - m), 0):min(int(x1 + 3 * m), W)]
    if min(c.shape[:2]) < 20:
        return None, lh
    f = min(max(target / lh, 1.0), 6.0, 2600 / max(c.shape[:2]))
    return (cv2.resize(c, None, fx=f, fy=f, interpolation=cv2.INTER_LANCZOS4) if f > 1.05 else c), lh


def parse(a, qs):
    res = [[b.tolist(), t, c] for b, t, c in qs]
    txt = ocr_reader._rapid_lines(res)
    r = ocr_reader.parse_text(txt); r.pop("ingredients", None)
    r["label_text"] = " ".join(txt.split())[:3000]
    nut = ocr_reader.parse_inline(txt)
    tab = ocr_reader.parse_table(a, res)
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
    return r


def readings(raw):
    """-> list of independent readings of the table: whole photo, zoomed, zoomed with stronger contrast / bigger model."""
    a = ocr_block.decode(raw) if isinstance(raw, (bytes, bytearray)) else raw
    if a is None:
        return []
    x, h, q = locate(a)
    if len(h) < 3:
        return []
    out = [parse(x, q)]
    z, lh = crop(x, h, q)
    if z is None:
        return out
    out.append(parse(z, quads(z)))
    g = cv2.cvtColor(z, cv2.COLOR_BGR2GRAY)
    g = cv2.createCLAHE(2.0, (8, 8)).apply(g)
    z2 = cv2.cvtColor(cv2.addWeighted(g, 1.6, cv2.GaussianBlur(g, (0, 0), 2), -0.6, 0), cv2.COLOR_GRAY2BGR)
    out.append(parse(z2, quads(z2)))
    z3 = cv2.resize(z, None, fx=0.72, fy=0.72, interpolation=cv2.INTER_AREA)
    out.append(parse(z3, quads(z3, "medium")))
    return out
