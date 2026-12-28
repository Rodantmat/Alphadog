"""Consensus nutrition: use EVERY reading we hold of a product together instead of judging each one alone.
Klim (2026-12-28): the same correct table was read five times and rejected five times, one small slip at a time.
Per value: readings cluster; a value is accepted when 2+ readings agree, or one reading proves itself (per-100 column x portion = portion
column). All accepted values must come from readings that agree with each other on 3+ values (never a mix of two label versions), must obey
physics (parts <= wholes, energy = 4/4/9 within 12%), and only then a missing value may be filled if it is forced (added sugar = all
carbohydrate -> sugars) or declared not significant. Powders whose label states the prepared drink are stored as basis 100ml + as_prepared.
Usage: python consensus_job.py validate | dry | apply      Env: DATABASE_URL"""
import collections, json, os, re, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nut_rules as nr  # noqa: E402
import nutri_parse2 as np2  # noqa: E402
from column_audit import conflicts  # noqa: E402

F = ("energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "sugars_g", "added_sugars_g", "fiber_g", "protein_g", "sodium_mg")
MACRO = ("energy_kcal", "fat_g", "carbohydrates_g", "protein_g")
POWDER = re.compile(r"polvo|instant|chocolisto|modificador|f[oó]rmula|klim|milo|nesquik|frutiñ|suntea|refresco|gelatina|mezcla para|colada|bienestarina|nestum|pediasure|ensure|nan |nestogeno|similac|enfa|nutribén|nutriben|s-26|alimento l[aá]cteo", re.I)
DRY = re.compile(r"gallet|snack|papas? |chocolat|cereal|granola|man[ií]\b|caramel|tostad|avena|pasta|arroz|harina|barra|turr[oó]n|bomb[oó]n|platanit|chicharr|ponqu|brownie|wafer", re.I)
PREP = re.compile(r"porci[oó]n preparad|preparad[oa]\s*[:(]|por\s*100\s*ml|100\s*ml\s*(?:de\s*)?(?:producto\s*)?(?:preparad|reconstitu)|ya preparad|preparada\b|reconstitu", re.I)


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def close(k, a, b):
    if k == "energy_kcal":
        return abs(a - b) <= max(1.5, 0.015 * max(a, b))
    if k == "sodium_mg":
        return abs(a - b) <= max(1.5, 0.02 * max(a, b))
    if k == "trans_fat_g":
        return abs(a - b) <= max(0.06, 0.05 * max(a, b))
    return abs(a - b) <= max(0.06, 0.02 * max(a, b))


def grams(r):
    m = re.search(r"\(\s*(?:aprox\.?\s*)?(\d+(?:[.,]\d+)?)\s*(?:g|ml)\b", str(r.get("serving_size") or ""), re.I)
    v = float(m.group(1).replace(",", ".")) if m else num(r.get("serving_g"))
    return v if v and 1 <= v <= 1000 else None


def reading(r):
    """One table reading -> {values, proven, text} or None. Values derived from a portion are kept only if the portion grams were printed."""
    n, s, g = r.get("nutrition_per_100") or {}, r.get("nutrition_per_serving") or {}, grams(r)
    if r.get("per_100_derived_from_serving") and not re.search(r"\(\s*(?:aprox\.?\s*)?\d", str(r.get("serving_size") or "")):
        return None
    vals = {k: num(n.get(k)) for k in F if num(n.get(k)) is not None and num(n.get(k)) >= 0}
    if len(vals) < 3:
        return None
    if vals.get("energy_kcal") == 100 and not (g and num(s.get("energy_kcal")) and abs(num(s["energy_kcal"]) - g) <= 0.08 * g):
        vals.pop("energy_kcal")            # the '100 g' column heading read as kcal
    if n.get("energy_estimated"):
        vals.pop("energy_kcal", None)
    proven = set()
    if not r.get("per_100_derived_from_serving") and g and abs(g - 100) > 3:
        for k, v in vals.items():
            p = num(s.get(k))
            if p and v and abs(v * g / 100 - p) <= max(0.06 * p, 0.6 if k.endswith("_mg") or k == "energy_kcal" else 0.055):
                proven.add(k)
    proven |= {k for k in r.get("proven") or [] if k in vals}
    dv = set(r.get("proven") or []) if r.get("per_100_derived_from_serving") else set()
    if len(dv & {"fat_g", "carbohydrates_g", "sodium_mg", "saturated_fat_g", "protein_g"}) >= 3 and all(k in vals for k in MACRO):
        est = 9 * vals["fat_g"] + 4 * vals["carbohydrates_g"] + 4 * vals["protein_g"]
        if abs(est - vals["energy_kcal"]) <= 0.08 * max(est, vals["energy_kcal"], 1):
            proven |= {"energy_kcal", "protein_g", "sugars_g", "saturated_fat_g"} & set(vals)      # the whole portion label is confirmed by its daily values
    return {"v": vals, "p": proven, "g": g, "src": r.get("_src")}


def consensus(reads, name="", texts=()):
    """-> (per_100, info) or (None, reason)"""
    R = [x for x in (reading(r) for r in reads) if x]
    if not R:
        return None, "no_reading"
    # label version: the largest group of readings tied to a seed that agrees with them on 3+ values and contradicts them on fewer
    def tie(a, b):
        ks = set(a["v"]) & set(b["v"])
        ok = [k for k in ks if close(k, a["v"][k], b["v"][k])]
        nz = [k for k in ok if a["v"][k] > 0]
        return len(ok) >= 3 and len(nz) >= 2 and len(ok) > len(ks) - len(ok)
    best = max(([y for y in R if y is x or tie(x, y)] for x in R), key=lambda g: (len(g), sum(len(y["p"]) for y in g), sum(len(y["v"]) for y in g)))
    out, votes = {}, {}
    for k in F:
        vs = [(y["v"][k], k in y["p"], y["src"] or id(y)) for y in best if k in y["v"]]
        if not vs:
            continue
        cl = max(([w for w in vs if close(k, w[0], v[0])] for v in vs), key=lambda c: (len({w[2] for w in c}), sum(w[1] for w in c), len(c)))
        n, pr, tot = len({w[2] for w in cl}), sum(w[1] for w in cl), len({w[2] for w in vs})      # two parsers on one photo are ONE witness
        if (n >= 2 and n > 0.5 * tot) or (pr >= 1 and n >= 0.5 * tot):
            c = collections.Counter(w[0] for w in cl)
            out[k], votes[k] = c.most_common(1)[0][0], n
    if any(k not in out for k in MACRO):
        # a zero is often printed once per column and proves nothing; accept a lone macro only if energy closes with it (checked below)
        for k in MACRO:
            if k not in out:
                vs = {round(y["v"][k], 2) for y in best if k in y["v"]}
                if len(vs) == 1:
                    out[k] = vs.pop(); votes[k] = 1
    if any(k not in out for k in MACRO):
        return None, "macro_not_settled"
    lone = [k for k in MACRO if votes[k] == 1 and not any(k in y["p"] for y in best)]
    if len(lone) > 1:
        return None, "too_many_single_values"
    e, f, c, p = (out[k] for k in MACRO)
    fib = out.get("fiber_g") or 0
    ests = [9 * f + 4 * c + 4 * p, 9 * f + 4 * max(0, c - fib) + 2 * fib + 4 * p]
    tol = 0.12 if not lone else 0.05
    if f + c + p > 101 or e > 905:
        return None, "impossible"
    if min(abs(e - x) for x in ests) > max(tol * e, 6 if not lone else 3):
        return None, "energy_does_not_close"
    for part, whole in (("saturated_fat_g", "fat_g"), ("trans_fat_g", "fat_g"), ("sugars_g", "carbohydrates_g"), ("added_sugars_g", "carbohydrates_g"), ("fiber_g", "carbohydrates_g")):
        if part in out and out[part] > out[whole] + 0.15:
            if part in nr.REQUIRED:
                return None, part + "_over_whole"
            out.pop(part)
    if "added_sugars_g" in out and "sugars_g" in out and out["added_sugars_g"] > out["sugars_g"] + 0.15:
        out.pop("added_sugars_g")
    if out.get("saturated_fat_g") is not None and out["fat_g"] > 0 and votes.get("saturated_fat_g") == 1 and not any("saturated_fat_g" in y["p"] for y in best):
        return None, "saturated_single"
    if len({y['src'] or id(y) for y in best}) == 1:                     # one reading alone: every non-zero value the score needs must prove itself in the portion column
        need = [k for k in MACRO + ("saturated_fat_g", "sodium_mg", "sugars_g") if out.get(k)]
        if any(not any(k in y["p"] for y in best) for k in need):
            return None, "single_reading_unproven"
    if DRY.search(name) and not any(PREP.search(t or "") for t in texts) and not re.search(r"helad|bebida|crema|liquid|relleno|untar|leche", name, re.I) and out["energy_kcal"] < 300:
        return None, "portion_as_100g"     # biscuits, crisps, chocolate... are never below 300 kcal per 100 g
    done = nr.complete_from_label(out, " . ".join(t for t in texts if t))
    kcal100 = out["energy_kcal"]
    info = {"votes": {k: votes[k] for k in votes if k in out}, "readings": len(best), "of": len(R), "completed": done}
    if kcal100 < 200 and (POWDER.search(name) or any(PREP.search(t or "") for t in texts)):
        if not any(PREP.search(t or "") for t in texts) and kcal100 < 200 and f + c + p < 40:
            return None, "powder_basis_unclear"
        info["as_prepared"] = True
    return out, info


Q = """
select p.ean, p.name, p.nutrition,
  (select jsonb_agg(jsonb_build_object('r', r.result - 'ocr_text' - 'ingredients', 't', left(r.result->>'ocr_text', 4000), 'u', md5(r.image_url)))
   from cpdb.label_reads r where r.ean = p.ean and r.result->>'gate' is null and (r.result->>'barcode_mismatch') is distinct from 'true'
     and (r.result ? 'nutrition_per_100' or r.result->'v6' ? 'nut_read' or r.result->'v6' ? 'nutrition' or (r.result->>'ocr_text' ~* 'calor|energ' and r.result->>'ocr_text' ~* 'sodi|carbo|prote'))
     and r.image_url not in (select image_url from shared_img))
from cpdb.products p join cpdb.product_flags f using (ean)
where f.domain in ('food','supplement','pet') and exists (select 1 from cpdb.label_reads r where r.ean = p.ean and r.result->>'gate' is null
     and (r.result ? 'nutrition_per_100' or r.result->'v6' ? 'nut_read' or r.result->'v6' ? 'nutrition' or (r.result->>'ocr_text' ~* 'calor|energ' and r.result->>'ocr_text' ~* 'sodi|carbo|prote')))"""


NEWP = os.environ.get("NEWP", "1") == "1"


def evidence(blobs):
    reads, texts = [], []
    for b in blobs or []:
        r = b["r"]; texts.append(b.get("t") or "")
        r["_src"] = b["u"] + "a"
        if (r.get("v6") or {}).get("twin"):
            continue                                   # the same picture under another address
        if r.get("nutrition_per_100"):
            reads.append(r)
        if NEWP and b.get("t"):
            try:
                x = np2.parse(b["t"])
            except Exception as e:  # noqa: BLE001
                print("  PARSE-ERR", b["u"], repr(e)[:120]); x = {}
            if x.get("nutrition_per_100"):
                x["_src"] = b["u"] + "a"; reads.append(x)
        v = r.get("v6") or {}
        if v.get("lines"):
            texts.append(v["lines"])
            x = np2.parse(v["lines"])
            if x.get("nutrition_per_100"):
                x["_src"] = b["u"] + "b"; reads.append(x)
        if isinstance(v.get("nut_read"), dict):
            reads.append(dict(v["nut_read"], _src=b["u"] + "b"))
        elif isinstance(v.get("nutrition"), dict):
            t = v["nutrition"]
            reads.append({"_src": b["u"] + "b", "nutrition_per_100": t.get("per_100"), "nutrition_per_serving": t.get("per_serving"), "serving_size": t.get("serving_size"),
                          "per_100_derived_from_serving": t.get("derived_from_serving")})
    return reads, texts


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute(nr.NUT_MISSING_SQL)
    con.execute("create temp table shared_img as select image_url from cpdb.label_reads group by image_url having count(distinct ean) > 6")
    con.execute("create index on shared_img (image_url)"); con.execute("analyze shared_img")
    rows = con.execute(Q).fetchall()
    print("products with readings", len(rows), flush=True)
    why, field, nt = collections.Counter(), collections.defaultdict(lambda: [0, 0]), 0
    fills, shown = [], 0
    solo = collections.defaultdict(lambda: [0, 0, 0])
    for ean, name, nut, blobs in rows:
        reads, texts = evidence(blobs)
        src = (nut or {}).get("source") or ""
        truth = (nut or {}).get("per_100") if re.match(r"agent-label|maker_site|resource:", src) else None
        missing = nr.nut_missing(nut)
        if mode == "validate":
            if not truth or missing:
                continue
            got, info = consensus(reads, name or "", texts)
            why["truth:" + ("ok" if got else info)] += 1
            if NEWP:                                       # the new parser alone, value by value, against the known table
                for b in blobs or []:
                    x = np2.parse(b.get("t") or "").get("nutrition_per_100") or {}
                    if x and os.environ.get("SHOW") and hash(b["u"]) % 18 == 0 and shown < 40:
                        w = {k: (x.get(k), truth[k]) for k in nr.REQUIRED + ("fat_g", "carbohydrates_g") if num(truth.get(k)) is not None and (num(x.get(k)) is None or abs(x[k] - truth[k]) > max(0.05 * abs(truth[k]), 5 if k == "sodium_mg" else 3 if k == "energy_kcal" else 0.25))}
                        if w:
                            i = re.search(r"(?i)nutricional|calor", b["t"]); shown += 1
                            print("  WRONG", ean, json.dumps(w), "||", b["t"][max(0, i.start() - 40) if i else 0:][:650].replace("\n", " "), flush=True)
                    o = b["r"].get("nutrition_per_100") or {}
                    for k in F:
                        if num(truth.get(k)) is None or k == "trans_fat_g":
                            continue
                        for tag, z in (("new", x), ("old", o)):
                            if z:
                                solo[(tag, k)][0] += 1
                                if num(z.get(k)) is None:
                                    solo[(tag, k)][1] += 1
                                elif abs(z[k] - truth[k]) > max(0.05 * abs(truth[k]), 3 if k == "energy_kcal" else 5 if k == "sodium_mg" else 0.25):
                                    solo[(tag, k)][2] += 1
            if not got:
                continue
            bad = {}
            for k in F:
                if k in got and num(truth.get(k)) is not None:
                    ok = abs(got[k] - truth[k]) <= max(0.05 * abs(truth[k]), 3 if k == "energy_kcal" else 5 if k == "sodium_mg" else 0.25)
                    field[k][0] += 1; field[k][1] += not ok
                    if not ok:
                        bad[k] = (got[k], truth[k])
            nt += 1
            if bad and shown < 40:
                shown += 1; print("  DIFF", ean, (name or "")[:38], src[:30], bad, info["readings"], flush=True)
            continue
        if not missing:
            continue
        got, info = consensus(reads, name or "", texts)
        if not got:
            why[info] += 1
            if os.environ.get("SHOW") and info in ("macro_not_settled", "no_reading", "too_many_single_values", "energy_does_not_close") and hash(ean) % 40 == 0 and shown < 45:
                shown += 1; b = max(blobs or [{}], key=lambda b: len(re.findall(r"(?i)calor|gras|carbo|prote|sodi", b.get("t") or "")))
                z = np2.parse(b.get("t") or "")
                i = re.search(r"(?i)calor|nutricional", b.get("t") or "")
                print("  MISS", info, ean, (name or "")[:30], json.dumps(z.get("nutrition_per_100")), z.get("serving_g"), "||", (b.get("t") or "")[max(0, i.start() - 60) if i else 0:][:620].replace("\n", " "), flush=True)
            continue
        if any(conflicts(got, t or "") for t in texts):
            why["contradicted_by_portion_column"] += 1; continue
        new = {"per_100": got, "source": "consensus", "votes": info["votes"], "readings": info["readings"]}
        if info["completed"]:
            new["completed"] = info["completed"]
        if info.get("as_prepared"):
            new["basis"], new["as_prepared"] = "100ml", True
        if nr.nut_missing(new):
            why["still_missing:" + "+".join(k for k in nr.REQUIRED if k not in got)] += 1; continue
        why["filled" + (" as_prepared" if info.get("as_prepared") else "")] += 1
        fills.append((ean, name, nut, new))
    print("CONSENSUS", mode, json.dumps(why.most_common(25), ensure_ascii=False), flush=True)
    if mode == "validate":
        for (tag, k), (a, miss, bad) in sorted(solo.items()):
            print("  SOLO", tag, k, "tables", a, "absent", miss, "wrong", bad, flush=True)
        print("ACCURACY products", nt, json.dumps({k: {"n": a, "wrong": b, "pct_ok": round(100 * (1 - b / a), 1)} for k, (a, b) in field.items() if a}), flush=True)
        return
    for ean, name, _, new in fills[:: max(1, len(fills) // 25)][:25]:
        print("  FILL", ean, (name or "")[:42], json.dumps({k: v for k, v in new.items() if k != "source"}), flush=True)
    if mode != "apply":
        return
    con.execute("create table if not exists cpdb.nutrition_fill_log (ean text, old_nutrition jsonb, new_nutrition jsonb, source text, applied_at timestamptz default now())")
    n = 0
    for ean, _, old, new in fills:
        with con.transaction():
            u = con.execute("update cpdb.products set nutrition=%s::jsonb, updated_at=now() where ean=%s and cpdb.nut_missing(nutrition)", (json.dumps(new), ean)).rowcount
            if u:
                con.execute("insert into cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) values (%s,%s,%s,'consensus',now())", (ean, json.dumps(old) if old else None, json.dumps(new)))
                n += 1
    print("APPLIED", n, flush=True)


if __name__ == "__main__":
    main()
