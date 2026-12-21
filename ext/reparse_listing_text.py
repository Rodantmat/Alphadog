"""Re-parse text we already hold (listings.description + specs, optionally stored OCR text) for ingredient lists.
No network, no writes: produces proposals for review.

  python reparse_listing_text.py --db  [--domains personal_care,cleaning,supplement] [--out out/]   (DATABASE_URL, SELECT only)
  python reparse_listing_text.py --input data/listing_sample.json [--ocr data/reads_sample.json] [--out out/]   (offline rows)

Outputs in --out:
  reparse_proposals.csv/.json   one row per EAN (best candidate), with confidence high|medium|low and reason columns
  reparse_apply.sql             UPDATE statements for confidence=high ONLY, never overwriting (WHERE ingredients IS NULL);
                                NOT executed by this script - review, then run through the normal loader path
  reparse_summary.json          counts per domain / quality / confidence
"""
import argparse, csv, json, os, re, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inci_parse as ip

LANE = {"personal_care": "pc", "cleaning": "clean", "supplement": "supp"}
SQL = """SELECT l.ean, l.source, f.domain, p.name, l.description, l.specs::text specs
FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean)
WHERE p.ingredients IS NULL AND f.domain = ANY(%s)
  AND (l.description ~* '(ingredientes?|composici[oó]n|ingredients|\\minci\\M|\\maqua\\M)' OR l.specs::text ~* '(ingredientes|composici)')"""
SPEC_KEY = re.compile(r"(?i)ingred|composici")


def rows_from_db(domains):
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on") as con:
        cur = con.cursor(name="rp")
        cur.itersize = 2000
        cur.execute(SQL, (domains,))
        for ean, source, domain, name, desc, specs in cur:
            yield dict(ean=ean, source=source, domain=domain, name=name, description=desc, specs=specs)


def rows_from_json(path):
    d = json.load(open(path, encoding="utf-8"))
    return d["rows"] if isinstance(d, dict) else d


def candidates(r):
    lane = LANE.get(r["domain"])
    if not lane:
        return
    texts = [("description", r.get("description") or "")]
    try:
        sp = json.loads(r.get("specs") or "{}") if isinstance(r.get("specs"), str) else (r.get("specs") or {})
    except ValueError:
        sp = {}
    for k, v in sp.items():
        if SPEC_KEY.search(k):
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str) and len(x) > 15:
                    texts.append(("spec:" + k, x))
    for kind, t in texts:
        g = ip.extract(t, lane, kind)
        if g:
            g.update(ean=r["ean"], origin_source=r["source"], domain=r["domain"], name=r.get("name"))
            yield g


RANK = {"high": 3, "medium": 2, "low": 1}


def best_per_ean(rows, ocr_rows=()):
    best = {}
    for r in rows:
        for g in candidates(r):
            k = g["ean"]
            if k not in best or (RANK[g["confidence"]], g["n_items"]) > (RANK[best[k]["confidence"]], best[k]["n_items"]):
                best[k] = g
    for r in ocr_rows:                       # stored OCR text: same parser, stricter confidence
        lane = LANE.get(r["domain"])
        g = ip.extract(r.get("ocr") or "", lane, "ocr") if lane else None
        if g:
            g.update(ean=r["ean"], origin_source="ocr-v1", domain=r["domain"], name=r.get("name"))
            k = g["ean"]
            if k not in best or (RANK[g["confidence"]], g["n_items"]) > (RANK[best[k]["confidence"]], best[k]["n_items"]):
                best[k] = g
    return best


def sql_quote(s):
    return "'" + s.replace("'", "''") + "'"


def write_outputs(best, outdir):
    os.makedirs(outdir, exist_ok=True)
    items = sorted(best.values(), key=lambda g: (g["domain"], -RANK[g["confidence"]], g["ean"]))
    cols = ["ean", "domain", "confidence", "quality", "heading", "n_items", "ratio", "origin_source", "source_kind", "name", "ingredients", "directions"]
    with open(os.path.join(outdir, "reparse_proposals.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(items)
    json.dump(items, open(os.path.join(outdir, "reparse_proposals.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(outdir, "reparse_apply.sql"), "w", encoding="utf-8") as f:
        f.write("-- PROPOSED, NOT EXECUTED. confidence=high only. Never overwrites: WHERE ingredients IS NULL.\n"
                "-- quality inci|generic is recorded in products.nutrition? no - kept in listings.specs by the loader path; here only text.\nBEGIN;\n")
        for g in items:
            if g["confidence"] == "high":
                f.write(f"UPDATE cpdb.products SET ingredients = {sql_quote(g['ingredients'])}, updated_at = now() "
                        f"WHERE ean = {sql_quote(g['ean'])} AND ingredients IS NULL; -- {g['domain']} {g['quality']} via {g['origin_source']}:{g['source_kind']}\n")
        f.write("-- COMMIT;  (left commented on purpose)\nROLLBACK;\n")
    summ = collections.Counter((g["domain"], g["confidence"]) for g in items)
    qual = collections.Counter((g["domain"], g["quality"]) for g in items)
    summary = {"eans_with_candidate": len(items),
               "by_domain_confidence": {f"{d}/{c}": n for (d, c), n in sorted(summ.items())},
               "by_domain_quality": {f"{d}/{q}": n for (d, q), n in sorted(qual.items())}}
    json.dump(summary, open(os.path.join(outdir, "reparse_summary.json"), "w"), indent=1)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="store_true")
    ap.add_argument("--input")
    ap.add_argument("--ocr")
    ap.add_argument("--domains", default="personal_care,cleaning,supplement")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    rows = rows_from_db(a.domains.split(",")) if a.db else rows_from_json(a.input)
    ocr = rows_from_json(a.ocr) if a.ocr else []
    best = best_per_ean(rows, ocr)
    print(json.dumps(write_outputs(best, a.out), indent=1))


if __name__ == "__main__":
    main()
