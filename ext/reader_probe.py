"""Known-answer check of the readers in the environment they run in. Prints versions, then compares each label in
reader_known.json with the table a person confirmed. Exit 1 on any miss, so a library or runner change can never quietly
break reading again. Usage: python reader_probe.py [-v]"""
import importlib.metadata as md, json, os, sys
V = "-v" in sys.argv
sys.argv = [sys.argv[0], "0", "1", "0"]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ocr_second as s  # noqa: E402
import ocr_block, ocr_reader  # noqa: E402,E401
print("python", sys.version.split()[0], *[f"{p} {md.version(p)}" for p in ("rapidocr", "onnxruntime", "opencv-python-headless", "numpy", "pytesseract")], flush=True)


def read(url):
    b = s.ob.fetch(url)
    return None if b is None else (len(b), ocr_block.decode(b))


miss = 0
for k in json.load(open(os.path.join(HERE, "reader_known.json"))):
    got = read(k["url"])
    if got is None:
        print("SKIP (picture not reachable)", k["ean"]); continue
    n, a = got
    r = ocr_block.read_nutrition(a)
    t = r.get("nutrition_per_100") or {}
    bad = {x: (t.get(x), v) for x, v in k["per_100"].items() if t.get(x) is None or abs(t[x] - v) > 0.051 * max(1, abs(v))}
    miss += bool(bad)
    print("KNOWN", "ok  " if not bad else "MISS", k["ean"], n, a.shape, bad if bad else "", flush=True)
    if bad and V:
        x, res, ang = ocr_reader.rapid_view(a)
        print("   angle", ang, "| text:", " ".join(str(r.get("label_text")).split())[:700], "| boxes", len(res or []), flush=True)
sys.exit(1 if miss else 0)
