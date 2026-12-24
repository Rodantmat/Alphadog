"""Autopilot job: re-parse stored listing text + stored OCR text for products with ingredients IS NULL and APPLY only
confidence=high results. Never overwrites (UPDATE ... WHERE ingredients IS NULL), records the source per EAN in
cpdb.ingredient_reparse_log, appends one report line to ext/docs/LOG_V2.md-style file when --log is given and prints counts.
  python ext/reparse_apply_job.py [--dry] [--log path]     (DATABASE_URL; no secrets printed)
"""
import argparse, collections, datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import inci_parse as ip
import reparse_listing_text as rp

OCR_SQL = """SELECT r.ean, f.domain, p.name, r.result->>'ocr_text'
FROM cpdb.label_reads r JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean)
WHERE p.ingredients IS NULL AND f.domain = ANY(%s) AND r.result->>'ocr_text' IS NOT NULL AND length(r.result->>'ocr_text') > 40"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--log")
    ap.add_argument("--domains", default="personal_care,cleaning,supplement")
    a = ap.parse_args()
    doms = a.domains.split(",")
    url = os.environ["DATABASE_URL"]
    rows = list(rp.rows_from_db(doms))
    ocr = []
    with psycopg.connect(url, options="-c default_transaction_read_only=on") as con:
        cur = con.cursor(name="ocrq"); cur.itersize = 1000
        cur.execute(OCR_SQL, (doms,))
        for ean, dom, name, txt in cur:
            ocr.append(dict(ean=ean, domain=dom, name=name, ocr=txt[:6000]))
    best = rp.best_per_ean(rows, ocr)
    high = [g for g in best.values() if g["confidence"] == "high" and g.get("ingredients")]
    lanes = collections.Counter(); applied = collections.Counter()
    for g in best.values():
        lanes[(g["domain"], g["confidence"])] += 1
    if not a.dry and high:
        with psycopg.connect(url) as con:
            cur = con.cursor()
            cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.ingredient_reparse_log (ean text PRIMARY KEY, domain text, source text,
                source_kind text, quality text, confidence text, applied_at timestamptz DEFAULT now())""")
            for g in high:
                src = g.get("origin_source") or "listing"
                cur.execute("SELECT to_regclass('cpdb.ingredients_fill_log') IS NOT NULL")
                if cur.fetchone()[0]:
                    cur.execute("SELECT 1 FROM cpdb.ingredients_fill_log WHERE ean=%s AND source_key LIKE 'revert%%' AND old_ingredients=%s LIMIT 1", (g["ean"], g["ingredients"]))
                    if cur.fetchone():
                        continue
                cur.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients IS NULL", (g["ingredients"], g["ean"]))
                if cur.rowcount:
                    applied[g["domain"]] += 1
                    cur.execute("""INSERT INTO cpdb.ingredient_reparse_log(ean,domain,source,source_kind,quality,confidence) VALUES(%s,%s,%s,%s,%s,'high')
                        ON CONFLICT (ean) DO NOTHING""", (g["ean"], g["domain"], src, g.get("source_kind"), g.get("quality")))
            con.commit()
    cand = {f"{d}/{c}": n for (d, c), n in sorted(lanes.items())}
    line = (f"- {datetime.datetime.utcnow():%Y-%m-%d %H:%M} UTC reparse-apply{' (dry)' if a.dry else ''}: listing rows {len(rows)}, ocr reads {len(ocr)}, "
            f"high candidates {len(high)}, updated {sum(applied.values())} by lane {dict(applied)}; candidates {cand}")
    print(line)
    if a.log:
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        open(summ, "a").write(line + "\n")


if __name__ == "__main__":
    main()
