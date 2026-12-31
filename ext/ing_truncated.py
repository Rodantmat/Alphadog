"""Stored ingredient lists that are only a piece of what the product's own label says (2026-12-31: an old reader stopped at "[contiene niacina ..." and
dozens of best-selling biscuits were stored as "Harina de trigo fortificada ["). Compares each stored list with the text read on its own photos.
Usage: python ing_truncated.py <out>  -> trunc.json [{ean,name,domain,st,old,label,url,why}]   Env: DATABASE_URL"""
import collections, json, os, re, sys
from db_retry import Conn
from fithub_match import norm_text
out = sys.argv[1]; os.makedirs(out, exist_ok=True); con = Conn()
P = con.execute("""SELECT p.ean, p.name, g.domain, coalesce(s.n_stores,0), p.ingredients::text FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
  WHERE p.ingredients IS NOT NULL AND g.domain = ANY(%s)""", (["food", "supplement", "pet", "personal_care", "cleaning", "alcohol"],)).fetchall()
W = lambda t: re.findall(r"[a-z]{4,}", norm_text(t or "")); M = collections.defaultdict(set)
for r in P:
    for w in set(W(r[4])): M[w].add(r[0][:7])
VOC = {w for w, m in M.items() if len(m) >= 10}
HEAD = re.compile(r"(?i)\bingredient[a-z]*\b\s*[:/.]?"); END = re.compile(r"(?i)informaci[oó]n\s+(?:de\s+)?al[eé]rg|puede contener|may contain|manufacturad|elaborad[oa] (?:en|por)|fabricad|modo de|cons[eé]rv|informaci[oó]n nutric|tabla nutric|registro|importad|distribu|\blote\b|peso neto|cont\. ?neto|advertenc|precauc|\bNSA|\bRSA")
E = [r[0] for r in P]; T = collections.defaultdict(list)
for i in range(0, len(E), 2000):
    for e, u, t in con.execute("""SELECT ean, image_url, left(result->>'ocr_text', 6000) FROM cpdb.label_reads WHERE ean = ANY(%s) AND result->>'ocr_text' ~* 'ingredient' AND result->>'gate' IS DISTINCT FROM 'shared_image'""", (E[i:i + 2000],)).fetchall(): T[e].append((u, t))
O, c = [], collections.Counter()
for e, n, d, st, old in P:
    a = set(W(old)) & VOC; best = None
    for u, t in T.get(e, []):
        for m in HEAD.finditer(t):
            s = t[m.end():m.end() + 2500]; x = END.search(s); s = s[:x.start()] if x and x.start() > 15 else s
            b = set(W(s)) & VOC
            if not best or len(b) > len(best[0]): best = (b, " ".join(s.split()), u)
    opened = bool(re.search(r"[\[(]\s*$", old)) or (old.count("(") + old.count("[") > old.count(")") + old.count("]") and len(old) < 200)
    if best and len(best[0]) >= 5 and len(best[0] - a) >= 4 and len(a & best[0]) >= .6 * len(a) and len(a) <= .6 * len(best[0]): why = "piece"
    elif opened: why = "open"
    else: continue
    c[(d, why, st >= 3)] += 1; O.append(dict(ean=e, name=n, domain=d, st=st, old=old, label=best and best[1][:900], url=best and best[2], why=why, n_old=len(a), n_label=best and len(best[0])))
O.sort(key=lambda o: -o["st"]); json.dump(O, open(out + "/trunc.json", "w"), ensure_ascii=False); print("TRUNC checked", len(P), "with label text", len(T), "found", len(O), dict(c))
