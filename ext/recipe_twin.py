"""Does an identical nutrition table prove the same recipe? Two products of the same maker whose per-100 tables agree on EVERY value are usually one recipe in two sizes.
Measures it on pairs where both have their own ingredient list, then lists what could be filled. Usage: python recipe_twin.py <out>   Env: DATABASE_URL"""
import collections, itertools, json, os, re, sys
from db_retry import Conn
from fithub_match import line, norm_text

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
K = {"energy_kcal": "energy-kcal_100g", "fat_g": "fat_100g", "saturated_fat_g": "saturated-fat_100g", "carbohydrates_g": "carbohydrates_100g", "sugars_g": "sugars_100g", "protein_g": "proteins_100g", "sodium_mg": "sodium_100g", "fiber_g": "fiber_100g", "added_sugars_g": "added-sugars_100g"}
SIZE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:g|gr|grs|gramos|ml|kg|l|lt|lts|litros?|cc|oz|lb|und|uds|un|u|unidades)\b|\bx\s*\d+\b|\b\d+\b", re.I)
PACK = set("bolsa caja paquete pack frasco botella pet lata tarro doypack vaso garrafa bandeja sobre sobres display surtido promo oferta gratis pague lleve familiar mini personal grande pequeno und unidades unidad gr grs ml lt litro cm gm bot tetrapak tetra pak uht por con sin de la el en y x".split())


def table(n):
    p = (n or {}).get("per_100") or {}
    r = []
    for a, b in K.items():
        v = p.get(a)
        if v is None and p.get(b) is not None: v = p[b] * (1000 if a == "sodium_mg" else 1)
        try: r.append(None if v is None else round(float(v), 2))
        except Exception: r.append(None)
    return r


def core(name, brand):
    s = SIZE.sub(" ", norm_text(name or "")); b = set(re.findall(r"[a-z]+", norm_text(brand or "")))
    return frozenset(w.rstrip("s") for w in re.findall(r"[a-z]{3,}", s) if w not in PACK and w not in b)


def toks(t): return collections.Counter(w.rstrip("s") for w in re.findall(r"[a-z]{4,}", norm_text(t)))


def alike(a, b):
    a, b = set(toks(a)), set(toks(b)); return len(a & b) / max(1, len(a | b))


con = Conn(); cur = con.cursor()
cur.execute("""SELECT p.ean, p.name, p.brand, p.nutrition, p.ingredients::text, coalesce(s.n_stores,0) FROM cpdb.products p JOIN cpdb.product_flags f USING(ean)
 LEFT JOIN cpdb.price_summary s USING(ean) WHERE f.domain='food' AND p.nutrition IS NOT NULL""")
G = collections.defaultdict(list)
for e, n, b, nu, ing, st in cur.fetchall():
    t = table(nu if isinstance(nu, dict) else json.loads(nu))
    if any(v is None for v in t[:7]) or sum(1 for v in t if v) < 5: continue          # needs a rich table: plain oils, water and sweeteners are all alike
    G[(tuple(t[:7]), e[:7])].append(dict(ean=e, name=n or "", brand=b or "", ing=(ing or "").strip() or None, st=st, core=core(n, b), extra=t[7:]))
res = collections.defaultdict(list); fill = []
for k, L in G.items():
    H = [x for x in L if x["ing"]]
    for a, b in itertools.combinations(H[:12], 2):
        ne = "flavour equal" if a["core"] == b["core"] else "words inside" if a["core"] <= b["core"] or b["core"] <= a["core"] else "words differ"
        res[ne].append((alike(a["ing"], b["ing"]), a, b))
    for x in L:
        if x["ing"] or not H: continue
        c = sorted(((3 if h["core"] == x["core"] else 2 if h["core"] <= x["core"] or x["core"] <= h["core"] else 1), len(h["ing"]), i) for i, h in enumerate(H))[-1]
        fill.append(dict(ean=x["ean"], name=x["name"], brand=x["brand"], st=x["st"], level=c[0], src=H[c[2]]["ean"], src_name=H[c[2]]["name"], ing=H[c[2]]["ing"], n_src=len(H), agree=min([alike(p["ing"], q["ing"]) for p, q in itertools.combinations(H[:12], 2)] or [None]) if len(H) > 1 else None))
for k, v in res.items():
    s = sorted(x[0] for x in v); print("PAIRS", k, len(v), "share >=0.9:", round(sum(x >= .9 for x in s) / len(s), 3), ">=0.7:", round(sum(x >= .7 for x in s) / len(s), 3), "<0.4:", round(sum(x < .4 for x in s) / len(s), 3))
    for r, a, b in sorted(v, key=lambda x: x[0])[:8]: print("   ", round(r, 2), a["name"][:45], "|", b["name"][:45], "|", a["ing"][:90].replace("\n", " "), "||", b["ing"][:90].replace("\n", " "))
c = collections.Counter((f["level"], "3+" if f["st"] >= 3 else "2" if f["st"] == 2 else "0-1") for f in fill); print("FILL", len(fill), sorted(c.items()))
json.dump(fill, open(out + "/fill.json", "w"), ensure_ascii=False)
json.dump([(r, a["ean"], a["name"], a["ing"], b["ean"], b["name"], b["ing"], k) for k, v in res.items() for r, a, b in v], open(out + "/pairs.json", "w"), ensure_ascii=False)
