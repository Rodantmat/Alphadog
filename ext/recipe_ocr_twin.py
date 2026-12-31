"""Another size of the same product has a clean ingredient list, and this product's own label photo is only partly readable.
If the words we can read on its own label are the words of that list (and no other ingredient words), the recipe is the same.
Prints the reliability on products that have both, then lists what could be filled. Usage: python recipe_ocr_twin.py <out>   Env: DATABASE_URL"""
import collections, json, os, re, sys
_o = sys.argv[1]; os.makedirs(_o, exist_ok=True)
from db_retry import Conn
from fithub_match import norm_text
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "recipe_twin.py")).read(); a = src.index("SIZE ="); b = src.index("def table("); exec(src[a:b])
a = src.index("def core("); b = src.index("con = Conn()"); exec(src[a:b])
con = Conn()
DOM = ("food", "personal_care", "supplement", "pet", "cleaning")
P = con.execute("""SELECT p.ean, p.name, p.brand, p.ingredients::text, coalesce(s.n_stores,0), g.domain FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean) WHERE g.domain = ANY(%s) AND p.name IS NOT NULL""", (list(DOM),)).fetchall()
W = lambda t: re.findall(r"[a-z]{4,}", norm_text(t or ""))
V = collections.defaultdict(set)
for r in P:
    if r[3]:
        for w in set(W(r[3])): V[w].add(r[0][:7])
VOC = {w for w, m in V.items() if len(m) >= 12}; CUT = re.compile(r"(?i)\b(informacion nutricional|tabla nutricional|modo de|conserv(?:ar|ese|acion)|fabricado|elaborado|importado|distribuido|registro|nutrition|puede contener|lote|vence)")
G = collections.defaultdict(list)
for r in P:
    k = core(r[1], r[2])
    if k: G[(r[0][:7], r[5], k)].append(r)
G = {k: L for k, L in G.items() if len(L) > 1 and any(x[3] for x in L)}
need = [x[0] for L in G.values() for x in L]; print("GROUPS", len(G), "products", len(need), "without list", sum(not x[3] for L in G.values() for x in L), flush=True)
T = collections.defaultdict(list)
for i in range(0, len(need), 2000):
    for e, u, t in con.execute("""SELECT ean, image_url, left(result->>'ocr_text', 4000) FROM cpdb.label_reads WHERE ean = ANY(%s) AND result->>'gate' IS DISTINCT FROM 'shared_image' AND length(result->>'ocr_text') > 60""", (need[i:i + 2000],)).fetchall(): T[e].append((u, t))


def score(L, texts):
    """best photo: share of the list's words readable on it, how many, and ingredient words on it that the list does not have"""
    S = set(W(L)) & VOC; best = (0, 0, 9, None)
    if len(S) < 3: return best
    for u, t in texts:
        n = norm_text(t); m = re.search(r"ingr\w{4,10}|composicion", n); z = n[m.end():m.end() + 1500] if m else n
        if m:
            c = CUT.search(z); z = z[:c.start()] if c and c.start() > 25 else z
        w = set(W(z)); hit = S & w; extra = (w & VOC) - set(W(L)) if m else set()
        q = (len(hit) / len(S), len(hit), len(extra) if m else 5, u)
        if (q[0], -q[2]) > (best[0], -best[2]): best = q
    return best


test, fill = [], []
for k, L in G.items():
    H = [x for x in L if x[3]]
    for x in L:
        if not T.get(x[0]): continue
        for h in H:
            if h[0] == x[0]: continue
            s = score(h[3], T[x[0]])
            if s[1] < 3: continue
            row = dict(ean=x[0], name=x[1], st=x[4], domain=x[5], src=h[0], src_name=h[1], ing=h[3], share=round(s[0], 2), hits=s[1], extra=s[2], url=s[3])
            if x[3]: test.append(dict(row, own=x[3], alike=round(alike(x[3], h[3]), 2)))
            else: fill.append(row)
for lo in (.3, .4, .5, .6, .7, .8, .9):
    for mx in (0, 1, 2, 9):
        t = [q for q in test if q["share"] >= lo and q["extra"] <= mx]; f = {q["ean"] for q in fill if q["share"] >= lo and q["extra"] <= mx}
        if t: print("TEST share>=", lo, "extra<=", mx, "pairs", len(t), "same list (>=.8):", round(sum(q["alike"] >= .8 for q in t) / len(t), 3), "different (<.5):", round(sum(q["alike"] < .5 for q in t) / len(t), 3), "| fills", len(f), "best sellers", len({q["ean"] for q in fill if q["share"] >= lo and q["extra"] <= mx and q["st"] >= 3}))
print("ALL PAIRS", len(test), round(sum(q["alike"] >= .8 for q in test) / max(1, len(test)), 3))
json.dump(fill, open(_o + "/ofill.json", "w"), ensure_ascii=False); json.dump(test, open(_o + "/otest.json", "w"), ensure_ascii=False)
