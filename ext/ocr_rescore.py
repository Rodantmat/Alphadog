"""Dry-run rescoring of STORED OCR reads (cpdb.label_reads.result->>'ocr_text', no new OCR, no writes) with the new
parsers: heading/INCI/composition extraction (per-lane gate) and supplement-facts tables.
  python ocr_rescore.py --input data/reads_sample.json --out out_ocr
Input rows: ean, image_url, domain, name, ing (stored OCR ingredients), lowq, gate, ocr.
Outputs: ocr_ingredients.csv, ocr_supp_facts.json, ocr_apply.sql (high only, never overwrites), ocr_summary.json
"""
import argparse, csv, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inci_parse as ip
from reparse_listing_text import LANE, RANK, sql_quote


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", default="out_ocr")
    a = ap.parse_args()
    rows = json.load(open(a.input, encoding="utf-8"))
    os.makedirs(a.out, exist_ok=True)
    best, facts = {}, {}
    stats = collections.Counter()
    for r in rows:
        lane = LANE.get(r["domain"])
        if not lane:
            continue
        stats[("reads", r["domain"])] += 1
        t = r.get("ocr") or ""
        # (a) stored low-quality OCR ingredient string re-judged by the per-lane gate
        if r.get("lowq") == "true" and r.get("ing"):
            ok, ratio, q = ip.good_ingredients_lane(r["ing"], lane)
            stats[("lowq_total", r["domain"])] += 1
            if ok:
                stats[("lowq_rescued_by_lane_gate", r["domain"])] += 1
                g = {"ingredients": r["ing"], "quality": q, "heading": "(stored)", "ratio": round(ratio, 3), "n_items": len(ip._split_items(r["ing"])),
                     "source_kind": "ocr", "confidence": "high" if ratio >= 0.9 else "medium", "lane": lane}
                g.update(ean=r["ean"], domain=r["domain"], name=r["name"], origin_source="ocr-v1")
                if r["ean"] not in best or RANK[g["confidence"]] > RANK[best[r["ean"]]["confidence"]]:
                    best[r["ean"]] = g
        # (b) heading / aqua-start parse of the stored text
        g = ip.extract(t, lane, "ocr")
        if g:
            g.update(ean=r["ean"], domain=r["domain"], name=r["name"], origin_source="ocr-v1")
            if r["ean"] not in best or (RANK[g["confidence"]], g["n_items"]) > (RANK[best[r["ean"]]["confidence"]], best[r["ean"]]["n_items"]):
                best[r["ean"]] = g
        # (c) supplement/nutrition facts table
        sf = ip.parse_supp_facts(t)
        if sf and ip.validate_supp_facts(sf):
            stats[("facts_parsed_reads", r["domain"])] += 1
            if r["ean"] not in facts or len(sf["rows"]) > len(facts[r["ean"]]["rows"]):
                sf["ean"], sf["domain"], sf["name"] = r["ean"], r["domain"], r["name"]
                facts[r["ean"]] = sf
    items = sorted(best.values(), key=lambda g: (g["domain"], -RANK[g["confidence"]], g["ean"]))
    with open(os.path.join(a.out, "ocr_ingredients.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["ean", "domain", "confidence", "quality", "heading", "n_items", "ratio", "name", "ingredients"], extrasaction="ignore")
        w.writeheader(); w.writerows(items)
    json.dump(list(facts.values()), open(os.path.join(a.out, "ocr_supp_facts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, "ocr_apply.sql"), "w", encoding="utf-8") as f:
        f.write("-- PROPOSED, NOT EXECUTED. high confidence only; never overwrites.\nBEGIN;\n")
        for g in items:
            if g["confidence"] == "high":
                f.write(f"UPDATE cpdb.products SET ingredients = {sql_quote(g['ingredients'])}, updated_at = now() WHERE ean = {sql_quote(g['ean'])} AND ingredients IS NULL; -- {g['domain']} {g['quality']}\n")
        for e, sf in facts.items():
            if sf.get("confidence") != "high":
                continue
            d = {k: v for k, v in sf.items() if k not in ("ean", "domain", "name")}
            f.write(f"-- supplement_facts {e} ({sf['domain']}, {len(sf['rows'])} rows) -> products.nutrition when NULL:\n"
                    f"UPDATE cpdb.products SET nutrition = {sql_quote(json.dumps(d, ensure_ascii=False))}::jsonb, updated_at = now() "
                    f"WHERE ean = {sql_quote(e)} AND nutrition IS NULL;\n")
        f.write("ROLLBACK;  -- review, then change to COMMIT\n")
    summ = {"reads_by_domain": {k[1]: v for k, v in stats.items() if k[0] == "reads"},
            "lowq_total": {k[1]: v for k, v in stats.items() if k[0] == "lowq_total"},
            "lowq_rescued_by_lane_gate": {k[1]: v for k, v in stats.items() if k[0] == "lowq_rescued_by_lane_gate"},
            "ean_ingredients_by_domain_confidence": {f"{d}/{c}": n for (d, c), n in sorted(collections.Counter((g["domain"], g["confidence"]) for g in items).items())},
            "supp_facts_eans_by_domain": dict(collections.Counter(sf["domain"] for sf in facts.values())),
            "supp_facts_high_by_domain": dict(collections.Counter(sf["domain"] for sf in facts.values() if sf.get("confidence") == "high")),
            "supp_facts_rows_total": sum(len(sf["rows"]) for sf in facts.values())}
    json.dump(summ, open(os.path.join(a.out, "ocr_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
