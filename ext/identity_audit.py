"""Two measurements over the whole table. Writes nothing.
A) SIZES: when two pack sizes of one product (same maker prefix, same name once size/pack words are removed) BOTH have data,
   how often do their labels agree? And how many products lacking data have such a sibling that has it?
B) INTERNAL CODES: store-internal barcodes (EAN-8 starting 0/2, EAN-13 starting 2) are reused by different stores, so data can
   come from another product. Counts products whose data comes only from listings with an unrelated name.
Usage: python identity_audit.py     Env: DATABASE_URL"""
import collections, json, os, re, sys, unicodedata
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nut_rules import nut_missing  # noqa: E402

SIZE = re.compile(r"\b\d+([.,]\d+)?\s*(x\s*\d+([.,]\d+)?\s*)?(kg|kgs|kilo|kilos|g|gr|grs|gramos|gm|mg|ml|mls|l|lt|lts|litro|litros|cc|cm3|oz|lb|lbs|libra|libras|und|unds|un|unid|unidad|unidades|uds|sobres?|rollos?|tabletas|tab|caps|capsulas|softgels|porciones)\b")
PACK = set("""x de del la el los las en con por para y a al the of presentacion bolsa bolsas caja cajas frasco botella pet lata tarro doypack doy pack
 paquete paq paqt pqt empaque sobre sobres unidad unidades und un display tetrapak tetra pouch vaso garrafa galon pote envase precio especial pe tamano personal
 familiar grande mediano pequeno mini maxi economico individual zipper ziper resellable neto contenido aprox g gr grs kg ml l lt lb oz cc""".split())
KIT = re.compile(r"\+|\bgratis\b|\bgts\b|\bgrts?\b|\boferta\b|\bof\b|\bsurtid|\bsurt\b|\bcombo\b|\bkit\b|\bobsequio|\bpague\b|\blleve\b|\bmix\b|\bvariad|\bdto\b|\bpromo")


def plain(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def key(name):
    t = plain(name)
    if KIT.search(t):
        return None
    t = SIZE.sub(" ", t.replace("*", " x "))
    toks = {w for w in re.findall(r"[a-z0-9%]+", t) if w not in PACK and not re.fullmatch(r"\d+", w)}
    return " ".join(sorted(toks)) if len(toks) >= 2 else None


def words(t):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", plain(t)) if w not in PACK}


def per(n):
    h = (n or {}).get("per_100") or {}
    alt = {"energy_kcal": ("energy-kcal_100g", 1), "sugars_g": ("sugars_100g", 1), "saturated_fat_g": ("saturated-fat_100g", 1), "sodium_mg": ("sodium_100g", 1000), "protein_g": ("proteins_100g", 1),
           "fat_g": ("fat_100g", 1), "carbohydrates_g": ("carbohydrates_100g", 1)}
    out = {}
    for k, (a, m) in alt.items():
        v = h.get(k) if h.get(k) is not None else (h[a] * m if isinstance(h.get(a), (int, float)) else None)
        if isinstance(v, (int, float)):
            out[k] = float(v)
    return out


def same_table(a, b):
    a, b = per(a), per(b)
    tol = {"energy_kcal": (0.08, 8), "sodium_mg": (0.15, 25)}
    ks = set(a) & set(b)
    bad = [k for k in ks if abs(a[k] - b[k]) > max(tol.get(k, (0.12, 1.0))[0] * max(a[k], b[k]), tol.get(k, (0.12, 1.0))[1])]
    return (len(ks) >= 5) and not bad


def same_ing(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(1, len(a | b)) >= 0.7


def scaled(a, b):
    """b's table is a's table times one steady factor below 0.8 (per portion stored as per 100)? -> factor or None"""
    a, b = per(a), per(b)
    r = sorted(b[k] / a[k] for k in set(a) & set(b) if a[k] > (20 if k in ("energy_kcal", "sodium_mg") else 1.5) and b[k] > 0)
    if len(r) >= 4 and "energy_kcal" in a and r[-1] / r[0] <= 1.12 and r[len(r) // 2] < 0.8:
        return round(r[len(r) // 2], 3)
    return None


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    P = {}
    for ean, name, brand, ing, nut, dom in con.execute("""select p.ean, p.name, p.brand, p.ingredients, p.nutrition, f.domain from cpdb.products p
            join cpdb.product_flags f using (ean) where f.domain in ('food','supplement','pet','personal_care','cleaning')"""):
        P[ean] = dict(name=name, brand=brand, ing=ing, nut=None if nut_missing(nut) else nut, dom=dom, keys=collections.Counter())
    n = 0
    with psycopg.connect(os.environ["DATABASE_URL"]) as c2, c2.cursor(name="lst") as cur:
        cur.itersize = 20000
        cur.execute("select ean, name, source from cpdb.listings where ean is not null and name is not null")
        for ean, name, src in cur:
            if ean in P:
                k = key(name)
                if k:
                    P[ean]["keys"][k] += 1
            n += 1
    print("listings", n, "products", len(P), flush=True)
    internal = lambda e: (len(e) == 13 and e[0] == "2") or (len(e) == 8 and e[0] in "02")
    for label, keyset in (("product name only", lambda p: {key(p["name"])} - {None}),
                          ("any store name", lambda p: ({key(p["name"])} - {None}) | set(p["keys"])),
                          ("store name used twice or product name", lambda p: ({key(p["name"])} - {None}) | {k for k, v in p["keys"].items() if v >= 2})):
        groups = collections.defaultdict(set)
        for e, p in P.items():
            if len(e) == 13 and not internal(e):
                for k in keyset(p):
                    groups[(e[:7], k)].add(e)
        res = collections.defaultdict(collections.Counter); gain_n, gain_i = collections.Counter(), collections.Counter(); ex = []
        done_n, done_i, pairs = set(), set(), set()
        for (pre, k), es in groups.items():
            if not 2 <= len(es) <= 12:
                continue
            es = sorted(es)
            for i, a in enumerate(es):
                for b in es[i + 1:]:
                    if (a, b) in pairs:
                        continue
                    pairs.add((a, b)); A, B = P[a], P[b]
                    if A["nut"] and B["nut"]:
                        ok = same_table(A["nut"], B["nut"]); res[A["dom"]]["nut_ok" if ok else "nut_diff"] += 1
                        if not ok and len(ex) < 12:
                            ex.append((k, a, b, {x: (per(A["nut"]).get(x), per(B["nut"]).get(x)) for x in ("energy_kcal", "sugars_g", "sodium_mg")}))
                    if A["ing"] and B["ing"]:
                        res[A["dom"]]["ing_ok" if same_ing(A["ing"], B["ing"]) else "ing_diff"] += 1
            for a in es:
                if P[a]["dom"] in ("food", "supplement", "pet") and not P[a]["nut"] and any(P[b]["nut"] for b in es) and a not in done_n:
                    done_n.add(a); gain_n[P[a]["dom"]] += 1
                if not P[a]["ing"] and any(P[b]["ing"] for b in es) and a not in done_i:
                    done_i.add(a); gain_i[P[a]["dom"]] += 1
        print("SIZES", label, json.dumps({"agreement": res, "could_gain_table": gain_n, "could_gain_ingredients": gain_i}), flush=True)
        for x in ex:
            print("  DIFF", x, flush=True)
        if label == "any store name":
            sc = {}
            for a, b in pairs:
                for x, y in ((a, b), (b, a)):
                    if P[x]["nut"] and P[y]["nut"] and scaled(P[x]["nut"], P[y]["nut"]):
                        sc.setdefault(y, []).append((x, scaled(P[x]["nut"], P[y]["nut"])))
            print("SCALED", json.dumps({"tables_that_look_like_per_portion": len(sc)}), flush=True)
            for y, v in list(sc.items())[:30]:
                N = P[y]["nut"]
                print("  PORTION", y, (P[y]["name"] or "")[:40], N.get("source"), "serving", N.get("serving_size") or N.get("serving_g"), "derived", N.get("derived_from_serving"),
                      per(N).get("energy_kcal"), "vs", per(P[v[0][0]]["nut"]).get("energy_kcal"), v[0], flush=True)
    # B
    bad = []; tot = 0
    for ean, name, ing, nut in con.execute("""select ean, name, ingredients, nutrition from cpdb.products where (ingredients is not null or nutrition is not null)
            and ((length(ean)=13 and left(ean,1)='2') or (length(ean)=8 and left(ean,1) in ('0','2')))""").fetchall():
        tot += 1
        L = con.execute("select source, name, specs->>'ingredients_text', description from cpdb.listings where ean=%s", (ean,)).fetchall()
        names = [w for w in (words(x[1]) for x in L) if w]
        me = words(name)
        clash = len({x[0] for x in L}) >= 2 and any(not (me & w) for w in names)      # a listing that is plainly another product
        dump = any(x[0] in ("off", "obf", "opf", "opff", "usda") and not (me & words(x[1])) for x in L)
        if clash or dump:
            bad.append((ean, (name or '')[:40], (ing or "")[:60], [f"{x[0]}:{(x[1] or '')[:30]}" for x in L][:4]))
    print("INTERNAL", json.dumps({"with_data": tot, "mixed_products": len(bad)}), flush=True)
    for b in bad[:30]:
        print("  MIXED", b, flush=True)


if __name__ == "__main__":
    main()
