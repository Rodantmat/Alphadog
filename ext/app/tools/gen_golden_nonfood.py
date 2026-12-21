"""Regenerate test/golden_{care,clean,supp}.json: Python outputs for the cached real DB rows in test/rows_*.json (pulled with SELECT)."""
import sys, json, os
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, "..", "..", "scoring"))
import score_care, score_clean, score_supp
fns = {"care": score_care.score_care, "clean": score_clean.score_clean, "supp": score_supp.score_supp}
for g, fn in fns.items():
    rows = json.load(open(os.path.join(here, "..", "test", f"rows_{g}.json")))
    out = [{"p": r, "e": json.loads(json.dumps(fn(r)))} for r in rows]
    json.dump(out, open(os.path.join(here, "..", "test", f"golden_{g}.json"), "w"), ensure_ascii=False)
    print(g, len(out))
