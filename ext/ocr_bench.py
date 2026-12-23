"""Read-only benchmark of the second-pass reader on real products. Writes nothing to the database.
  trusted : products whose ingredient text came from a store/OFF source AND whose photo showed an ingredient heading
            -> correctness = word precision/recall against that text
  failed  : products whose OCR ingredient list was rejected by the gate -> accept rate
  nut     : products whose OCR nutrition table was rejected -> accept rate with unchanged gates
Usage: python ocr_bench.py <shard> <nshards> <n_trusted> <n_failed> <n_nut>   Env: DATABASE_URL"""
import json, os, re, sys, time
os.environ.setdefault("OMP_THREAD_LIMIT", "4")
ARGS = [int(x) for x in sys.argv[1:7]]
sys.argv = [sys.argv[0], "0", "1", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg, pytesseract, cv2  # noqa: E402
import ocr_batch as ob  # noqa: E402
import ocr_reader, ocr_block  # noqa: E402
SHARD, NSH, NT, NF, NN, NNT = ARGS

TRUSTED = """
SELECT DISTINCT ON (md5(p.ean || 'b')) p.ean, p.name, f.domain, r.image_url, p.ingredients, r.result->>'ingredients'
FROM cpdb.products p JOIN cpdb.label_reads r USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE r.model='ocr-v1' AND r.result->>'gate' IS NULL AND r.result->>'ocr_text' ~* 'ngredient'
  AND length(p.ingredients) BETWEEN 60 AND 1500 AND p.ingredients LIKE '%%,%%'
  AND NOT EXISTS (SELECT 1 FROM cpdb.label_reads x WHERE x.ean=p.ean AND x.model='ocr-v1' AND x.result->>'ingredients' = p.ingredients)
ORDER BY md5(p.ean || 'b'), r.image_url LIMIT %s"""
FAILED = """
SELECT DISTINCT ON (md5(p.ean || 'b')) p.ean, p.name, f.domain, r.image_url, NULL, r.result->>'ingredients'
FROM cpdb.products p JOIN cpdb.label_reads r USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE r.model='ocr-v1' AND p.ingredients IS NULL AND r.result->>'ingredients_low_quality' = 'true'
ORDER BY md5(p.ean || 'b'), (r.result->>'ocr_text' ~* 'ngredient') DESC, length(r.result->>'ocr_text') DESC NULLS LAST LIMIT %s"""
NUT = """
SELECT DISTINCT ON (md5(p.ean || 'b')) p.ean, p.name, f.domain, r.image_url, NULL, NULL
FROM cpdb.products p JOIN cpdb.label_reads r USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE r.model='ocr-v1' AND p.nutrition IS NULL AND r.result->>'nutrition_rejected' = 'true'
ORDER BY md5(p.ean || 'b'), r.image_url LIMIT %s"""


NUTTRUST = """
SELECT DISTINCT ON (md5(p.ean || 'b')) p.ean, p.name, f.domain, r.image_url, p.nutrition->>'per_100', NULL
FROM cpdb.products p JOIN cpdb.label_reads r USING (ean) LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
WHERE r.model='ocr-v1' AND r.result->>'gate' IS NULL AND p.nutrition IS NOT NULL AND coalesce(p.nutrition->>'source','') NOT LIKE 'ocr%%'
  AND coalesce(p.nutrition->>'quality','') <> 'suspect' AND r.result->>'ocr_text' ~* 'nutric|nutrition'
ORDER BY md5(p.ean || 'b'), r.image_url LIMIT %s"""


def words(t):
    return set(re.findall(r"[a-z]{3,}", ocr_block.fold(t or "")))


def score(t, truth, lane):
    ok = bool(t) and ob.good_ingredients(t, lane)
    d = dict(found=bool(t), ok=bool(ok))
    if truth and t:
        a, b = words(t), words(truth)
        d["p"] = round(len(a & b) / max(len(a), 1), 3)
        d["r"] = round(len(a & b) / max(len(b), 1), 3)
    return d


def full_url(u):
    """Same file without the store's resize parameters (same host, same path family)."""
    v = re.sub(r"([?&])(width|height)=\d+&?", r"\1", u).rstrip("?&")
    v = re.sub(r"_(\d{2,4}x\d{0,4}|x\d{2,4})(?=\.(jpe?g|png|webp))", "", v, flags=re.I)
    return re.sub(r"(/arquivos/ids/\d+)-\d+-(\d+|auto)", r"\1", v)


def get(u):
    f = full_url(u)
    b = ob.fetch(f) if f != u else None
    if b:
        a, o = ocr_block.decode(b, 10 ** 6, 0), ob.fetch(u)
        if o and max(a.shape[:2]) <= max(ocr_block.decode(o, 10 ** 6, 0).shape[:2]):
            return o, False
        return b, True
    return ob.fetch(u), False


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    cur = con.cursor()
    ob.build_vocab(cur)
    sets = {"trusted": (TRUSTED, NT), "failed": (FAILED, NF), "nut": (NUT, NN), "nuttrust": (NUTTRUST, NNT)}
    for name, (sql, n) in sets.items():
        rows = cur.execute(sql, (n,)).fetchall()[SHARD::NSH]
        print("SET", name, len(rows), flush=True)
        for ean, pname, dom, url, truth, old in rows:
            lane = ob.lane_for(dom, pname)
            rec = dict(set=name, ean=ean, lane=lane, url=url)
            b, bigger = get(url)
            if b is None:
                print("REC", json.dumps(dict(rec, error="download")), flush=True)
                continue
            rec["full_res"] = bigger
            raw = ocr_block.decode(b, 10 ** 6, 0)
            rec["px"] = int(max(raw.shape[:2]))
            a = ocr_block.decode(b)
            try:
                if name.startswith("nut"):
                    rec.update(nutrition(b, a, pname))
                    if truth:
                        rec["truth"] = json.loads(truth)
                else:
                    rec["old"] = score(old, truth, lane)
                    rec["old_txt"] = (old or "")[:300]
                    t0 = time.time()
                    cand, crop, cr = ocr_block.read_ingredients(a, "small")
                    full = cand[0][0] if cand else None
                    cropt = crop[0][0] if crop else None
                    conf = cand[0][1] if cand else 0
                    rec["new"] = dict(score(full, truth, lane), conf=round(conf, 3), agree=round(ocr_block.agree(full, cropt), 3),
                                      strict=bool(full and ob.good_ingredients(full, lane)
                                                  and ocr_block.strict(full, cropt, conf, ob.VOCAB, lane)))
                    rec["new_txt"] = (full or "")[:1500]
                    rec["secs"] = round(time.time() - t0, 1)
                    if truth:
                        rec["truth_txt"] = truth[:600]
            except Exception as e:  # keep going
                rec["error"] = str(e)[:200]
            print("REC", json.dumps(rec, ensure_ascii=False), flush=True)


def nutrition(b, a, pname):
    out = {}
    for size in ("small",):
        t0 = time.time()
        eng = ocr_block.engine(size)

        def call(img, eng=eng, **kw):
            r = eng(img)
            if r is None or r.boxes is None:
                return None, None
            return [[p.tolist(), t, float(c)] for p, t, c in zip(r.boxes, r.txts, r.scores)], None
        ocr_reader._RAPID = call
        x, res, _ = ocr_reader.rapid_view(a)
        r = {}
        if res:
            txt = ocr_reader._rapid_lines(res)
            r = ocr_reader.parse_text(txt)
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
        ok = bool(ob.plausible_rec(r, pname))
        out[size] = dict(found=bool(r.get("nutrition_per_100")), ok=ok)
        if ok:
            out[size + "_n"] = r["nutrition_per_100"]
        out[size + "_secs"] = round(time.time() - t0, 1)
    return out


if __name__ == "__main__":
    main()
