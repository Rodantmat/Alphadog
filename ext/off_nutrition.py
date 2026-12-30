"""Nutrition from the CURRENT Open Food Facts layout. Since schema 1003 the dump has no "nutriments": values are in nutrition.input_sets (what people typed from the
label, per 100 g/ml or per serving) and nutrition.aggregated_set. Our importer read only "nutriments", so 19,362 of 23,109 records came in empty (found 2026-12-29).
Same barcode only; estimates are never used; tables go through the same gates as our label readings (vision_apply.build). Empty tables only, nothing is replaced.
Usage: python off_nutrition.py scan <out.jsonl.gz>   |   python off_nutrition.py fill <in.jsonl.gz> [--apply]      Env: DATABASE_URL      Data licence: ODbL"""
import collections, gzip, io, json, os, re, sys, urllib.request

URL = "https://static.openfoodfacts.org/data/openfoodfacts-products.jsonl.gz"
KEY = {"energy-kcal": "energy_kcal", "fat": "fat_g", "saturated-fat": "saturated_fat_g", "trans-fat": "trans_fat_g", "carbohydrates": "carbohydrates_g", "fiber": "fiber_g",
       "sugars": "sugars_g", "added-sugars": "added_sugars_g", "proteins": "protein_g", "sodium": "sodium_mg", "polyols": "polyols_g"}
UNIT = {"kg": 1000.0, "g": 1.0, "mg": 1e-3, "µg": 1e-6, "mcg": 1e-6}
SOURCE = "openfoodfacts"
FLAGS = sys.argv[1:]
HELD = []


def variants(e):
    return {e, e.lstrip("0"), e.zfill(12), e.zfill(13), e.zfill(14)}


def typed(s):
    """One typed column -> our keys. Only numbers a person typed (value), never computed or estimated ones, never '<' values."""
    out = {}
    for k, v in (s.get("nutrients") or {}).items():
        x = v.get("value")
        if k == "salt" or k in KEY:
            if not isinstance(x, (int, float)) or isinstance(x, bool) or v.get("modifier") or x < 0:
                continue
            if k == "energy-kcal":
                if v.get("unit") == "kcal":
                    out["energy_kcal"] = float(x)
                continue
            u = UNIT.get(v.get("unit") or "g")
            if u is None:
                continue
            g = x * u
            out["salt" if k == "salt" else KEY[k]] = round(g * 1000, 2) if k == "sodium" else round(g, 4)
    salt = out.pop("salt", None)
    if salt is not None:
        if "sodium_mg" not in out:
            out["sodium_mg"] = round(salt * 400, 1)
    return out


def columns(p):
    """-> dict(per_100, basis, per_serving, serving_g, serving_unit) from the typed 'as sold' columns, or None."""
    r = {}
    for s in ((p.get("nutrition") or {}).get("input_sets") or []):
        if s.get("source") not in ("packaging", "manufacturer") or s.get("preparation") not in (None, "as_sold"):
            continue
        t = typed(s)
        if len(t) < 3:
            continue
        if s.get("per") in ("100g", "100ml"):
            if "per_100" not in r or s["source"] == "packaging":
                r["per_100"], r["basis"] = t, s["per"]
        elif s.get("per") == "serving":
            q, u = s.get("per_quantity"), s.get("per_unit") or "g"
            r["per_serving"], r["serving_unit"] = t, u
            r["serving_g"] = float(q) if isinstance(q, (int, float)) and q > 0 and u in ("g", "ml") else None
    return r or None


def label_photos(p):
    """Links of the photos people marked as nutrition table and ingredient list (Spanish and English first, then the record's own language)."""
    code = str(p.get("code") or ""); c13 = code.zfill(13) if len(code) <= 13 else code
    folder = "/".join([c13[:3], c13[3:6], c13[6:9], c13[9:]]) if len(code) > 8 else code
    im = p.get("images") or {}; out = {}
    if not isinstance(im, dict):
        return out
    for kind in ("nutrition", "ingredients"):
        pool = dict((im.get("selected") or {}).get(kind) or {})
        pool.update({k[len(kind) + 1:]: v for k, v in im.items() if k.startswith(kind + "_") and isinstance(v, dict)})
        for lang in ["es", "en", str(p.get("lang") or "")] + sorted(pool):
            v = pool.get(lang)
            if isinstance(v, dict) and v.get("rev"):
                out[kind] = f"https://images.openfoodfacts.org/images/products/{folder}/{kind}_{lang}.{v['rev']}.full.jpg"
                if str(v.get("imgid") or "").isdigit():        # their guide: bulk downloads come from the AWS copy, not from the image server (429)
                    ang = (v.get("generation") or {}).get("angle", v.get("angle")) or 0
                    out[kind + "_aws"] = [f"https://openfoodfacts-images.s3.eu-west-3.amazonaws.com/data/{folder}/{v['imgid']}.jpg", int(float(ang)) if str(ang).replace(".", "", 1).lstrip("-").isdigit() else 0]
                break
    return out


def conflict(r):
    """The two typed columns must tell the same story."""
    h, ps, sg = r.get("per_100"), r.get("per_serving"), r.get("serving_g")
    if not (h and ps and sg):
        return False
    bad = n = 0
    for k, ab in (("energy_kcal", 8), ("fat_g", .7), ("carbohydrates_g", 1), ("protein_g", .7), ("sugars_g", 1), ("sodium_mg", 15)):
        if k in h and k in ps:
            n += 1; bad += abs(h[k] * sg / 100 - ps[k]) > max(ab, 0.15 * max(ps[k], h[k] * sg / 100))
    return n > 0 and bad >= 2


FREE = re.compile(r"\b(?:sin azucar(?:es)?|zero|cero|light|diet|sugar free|sans sucres?|no sugar|0 ?% ?azucar(?:es)?|sin endulzar|unsweetened|descremad[ao]|deslactosad[ao]|semidescremad[ao])\b")
STOP = set("para con sin por del los las the and with und mit der die das pour avec les des une aux con de la el en al x gr grs und unds unidades unidad bolsa caja lata frasco paquete marca exclusiva original producto sabor".split())


def fold(t):
    import unicodedata
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", str(t or "").lower()).encode("ascii", "ignore").decode()).split())


def words(t):
    return {w[:5] for w in fold(t).split() if len(w) >= 4 and w not in STOP and not w.isdigit()}


def contradicted(typed_rec, reads):
    """A careful reading of the label of this barcode against the typed table: two values that differ, or a photo of something else."""
    for x in reads:
        if x.get("match") == "no":
            return "photo of another product"
        for col in ("per_100", "per_serving"):
            a, b = typed_rec.get(col) or {}, x.get(col) or {}
            bad = [k for k, ab in (("energy_kcal", 12), ("fat_g", 1.2), ("carbohydrates_g", 2), ("protein_g", 1.2), ("sugars_g", 1.5), ("saturated_fat_g", 1), ("sodium_mg", 30))
                   if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float)) and abs(a[k] - b[k]) > max(ab, 0.12 * b[k])]
            if len(bad) >= 2:
                return "label numbers differ"
    return None


def wrong_product(r, name, brand):
    """Same digits, other product: store-internal codes, or a name that says something else."""
    e = r["ean"]
    if len(e.lstrip("0")) < 11 or re.match(r"0?2\d{11}$", e) or e.startswith("0000"):
        return "store-internal or short code"
    if (sorted(set(x.replace("semi", "") for x in FREE.findall(fold(name)))) == []) != (FREE.findall(fold(r.get("name"))) == []):
        return "light or sugar-free in only one of the names"
    ours, theirs = words(name) | words(brand), words(r.get("name")) | words(r.get("brand"))
    if not (ours & theirs):
        return "no shared word"
    return None


def type_ranges(con):
    """Energy range of each product type from tables that do not come from this source."""
    rows = con.execute("""SELECT t.ptype, percentile_cont(ARRAY[0.05,0.95]) WITHIN GROUP (ORDER BY (p.nutrition->'per_100'->>'energy_kcal')::float) FROM cpdb.products p JOIN cpdb.product_ptype t USING (ean)
        WHERE p.nutrition->'per_100' ? 'energy_kcal' AND p.nutrition->>'source' NOT IN ('off','openfoodfacts') AND NOT cpdb.nut_missing(p.nutrition) GROUP BY 1 HAVING count(*) >= 15""").fetchall()
    return {t: q for t, q in rows}


def outside_type(nut, ptype, ranges):
    """Per-serving values typed into the per-100 column show as an energy far below (or above) the product type."""
    q = ranges.get(ptype)
    if not q:
        return "type unknown"
    e = nut["per_100"]["energy_kcal"]
    return None if q[0] * 0.8 - 5 <= e <= q[1] * 1.2 + 5 else "energy outside the product type"


def scan(out):
    import psycopg
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    want = {}
    for e, in con.execute("""SELECT p.ean FROM cpdb.products p JOIN cpdb.product_flags g USING (ean) WHERE g.domain IN ('food','supplement') AND length(p.ean) BETWEEN 8 AND 14
                             AND (cpdb.nut_missing(p.nutrition) OR EXISTS (SELECT 1 FROM cpdb.vision_reads v WHERE v.ean = p.ean AND v.result->>'match' = 'yes'))"""):
        for v in variants(e):
            want.setdefault(v, e)
    con.close()
    rx = re.compile(rb'"code":\s*"(\d+)"')
    st = collections.Counter()
    with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "AlphaDogSalud/1.0 (Colombian product database; github.com/Rodantmat/Alphadog)"}), timeout=120) as resp, gzip.open(out, "wt", encoding="utf-8") as f:
        for line in io.BufferedReader(gzip.GzipFile(fileobj=resp), 1 << 20):
            st["records"] += 1
            if not any(m.decode() in want for m in rx.findall(line)):
                continue
            try:
                p = json.loads(line)
            except ValueError:
                continue
            e = want.get(str(p.get("code") or "").strip())
            if not e:
                continue
            st["ours"] += 1
            r, ph = columns(p), label_photos(p)
            if ph:
                st["with label photo"] += 1; st["photo but no typed table"] += not r
            if not r and not ph:
                st["nothing"] += 1; continue
            r = dict(r or {}, photos=ph)
            r.update(ean=e, name=p.get("product_name_es") or p.get("product_name"), brand=p.get("brands"), quantity=p.get("quantity"), co="en:colombia" in (p.get("countries_tags") or []),
                     url="https://world.openfoodfacts.org/product/" + str(p["code"]))
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); st["with typed table"] += bool(r.get("per_100") or r.get("per_serving"))
    print("OFFN scan", json.dumps(st), flush=True)


def fill(path, apply):
    import vision_apply as va
    from db_retry import Conn
    con = Conn()
    names = {}; ranges = type_ranges(con); types = {}
    st, why, val = collections.Counter(), collections.Counter(), collections.Counter()
    careful = {e: (r, u) for e, r, u in con.execute("SELECT ean, result, 1 FROM cpdb.vision_reads WHERE result->>'match'='yes'").fetchall()}
    rows = [r for r in (json.loads(l) for l in gzip.open(path, "rt", encoding="utf-8")) if r.get("per_100") or r.get("per_serving")]
    E = [r["ean"] for r in rows]
    for i in range(0, len(E), 2000):
        for e, n, miss, b in con.execute("SELECT ean, name, cpdb.nut_missing(nutrition), brand FROM cpdb.products WHERE ean = ANY(%s)", (E[i:i + 2000],)).fetchall():
            names[e] = (n or "", miss, b)
        types.update(con.execute("SELECT ean, ptype FROM cpdb.product_ptype WHERE ean = ANY(%s)", (E[i:i + 2000],)).fetchall())
    shown = collections.Counter()
    # label photos of the same barcode read by eye: a photo of another product, or label numbers that differ, stop the typed table
    seen = {}
    for e, x in con.execute("SELECT ean, result FROM cpdb.vision_reads WHERE ean = ANY(%s)", (E,)).fetchall():
        seen.setdefault(e, []).append(x)
    for r in rows:
        name, miss, brand = names.get(r["ean"], ("", False, None))
        st["records"] += 1
        no = wrong_product(r, name, brand)
        if no:
            nut, v = None, no
        elif conflict(r):
            nut, v = None, "columns disagree"
        else:
            nut, v = va.build(dict(r, match="yes", note=""), name)
        if nut:
            o = outside_type(nut, types.get(r["ean"]), ranges)
            if o and not (o == "type unknown" and nut["derived_from_serving"]):
                nut, v = None, o
        why[v] += 1
        two = bool(r.get("per_100") and r.get("per_serving") and r.get("serving_g"))
        strata = ["co" if r["co"] or r["ean"].startswith("770") else "abroad", "derived" if nut and nut["derived_from_serving"] else "two columns" if two else "per 100 only"]
        if r["ean"] in careful and nut:                       # accuracy against the label read by eye
            ref, _ = va.build(careful[r["ean"]][0], name)
            if ref:
                a, b = nut["per_100"], ref["per_100"]
                off = [k for k, ab in (("energy_kcal", 12), ("fat_g", 1.2), ("carbohydrates_g", 2), ("protein_g", 1.2), ("sugars_g", 1.5), ("saturated_fat_g", 1), ("sodium_mg", 30)) if k in a and k in b and abs(a[k] - b[k]) > max(ab, 0.12 * b[k])]
                verdict = "same" if not off else "1 differs" if len(off) == 1 else "different"
                val[verdict] += 1; val[" ".join(strata) + ": " + verdict] += 1
                if len(off) > 1 and val["different"] <= 6:
                    print("OFFN differs", r["ean"], name[:40], off, {k: (a[k], b[k]) for k in off}, "derived" if nut["derived_from_serving"] else "", flush=True)
        if not (nut and miss):
            continue
        if strata[0] == "abroad" and "--abroad" not in FLAGS:      # 19% differ from the label (13% for Colombian records): held, 2026-12-29
            st["held, foreign record"] += 1; HELD.append(dict(ean=r["ean"], name=name, brand=brand, off_name=r.get("name"), url=r["url"], nut=nut)); continue
        st["can fill"] += 1; st[" ".join(strata)] += 1
        no = contradicted(r, seen.get(r["ean"], []))
        if no:
            st["label says no: " + no] += 1; continue
        st["no readable label"] += strata[0] == "abroad"
        nut.update(source=SOURCE, url=r["url"])
        if shown["x"] < 12 and hash(r["ean"]) % 60 == 0:
            shown["x"] += 1; print("OFFN new", r["ean"], name[:40], "|", (r.get("name") or "")[:40], json.dumps(nut["per_100"]), flush=True)
        if apply:
            with con.con.transaction():
                c = con.con.cursor()
                old = c.execute("SELECT nutrition FROM cpdb.products WHERE ean=%s", (r["ean"],)).fetchone()[0]
                c.execute("UPDATE cpdb.products SET nutrition=%s::jsonb, updated_at=now() WHERE ean=%s AND cpdb.nut_missing(nutrition)", (json.dumps(nut), r["ean"]))
                if c.rowcount:
                    st["written"] += 1
                    c.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,'openfoodfacts:layout1003',now())", (r["ean"], json.dumps(old) if old is not None else None, json.dumps(nut)))
    if HELD and os.path.isdir("../out"):
        os.makedirs("../out/pack", exist_ok=True); json.dump(HELD, open("../out/pack/held.jgz", "w"), ensure_ascii=False)
    print("OFFN why", json.dumps(why.most_common(30)), flush=True)
    print("OFFN against labels read by eye", json.dumps(val), flush=True)
    print("OFFN total", json.dumps(st), "applied" if apply else "dry", flush=True)


if __name__ == "__main__":
    a, sys.argv = sys.argv, sys.argv[:1]
    scan(a[2]) if a[1] == "scan" else fill(a[2], "--apply" in a)
