"""Coca-Cola Colombia publishes the full nutrition table and ingredient list of every drink as plain text. Read them (robots checked, stops at
403/429) and fill the products of that exact drink. Fills empty or unusable data only, never replaces a complete table; logged.
Usage: python maker_cocacola.py [--apply]    Env: DATABASE_URL"""
import html, json, os, re, sys, time, urllib.robotparser as rp
import psycopg, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nut_rules as nr, nutri_parse2 as np2  # noqa: E401,E402

UA = "ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
B = "https://www.coca-cola.com/co/es/brands/"
PAGES = ("coca-cola", "sprite/productos", "quatro/productos", "powerade", "del-valle", "brisa", "fuze-tea", "fanta/productos")
ZERO = r"zero|sin\s*az|s/az|light"
# (page, heading on the page, what the product name must say, what it must not say)
RULES = [
    ("coca-cola", r"^coca.?cola zero$", r"coca.?cola.*(?:" + ZERO + ")", r"caf[eé]|cherry|vainilla|light"),
    ("coca-cola", r"^coca.?cola caf", r"coca.?cola.*caf[eé]", r"cafe[ií]na"),
    ("coca-cola", r"original familiar$", r"coca.?cola.*(?:familiar|1[.,]?5\s*l|1500|1[.,]75|2\s*l|2[.,]5|2500|3\s*l|3000|mega)", ZERO + r"|caf[eé]|cherry|vainilla|vidrio|retorn"),
    ("sprite/productos", r"^sabor original lima.?lim[oó]n$", r"sprite", ZERO), ("sprite/productos", r"^sprite zero", r"sprite.*(?:" + ZERO + ")", "$^"),
    ("quatro/productos", r"^quatro original", r"\bquatro\b", ZERO), ("quatro/productos", r"^quatro zero", r"\bquatro\b.*(?:" + ZERO + ")", "$^"),
    ("powerade", r"mora azul", r"powerade.*(?:mora|mountain|blast|azul)", ZERO), ("powerade", r"frutas tropicales", r"powerade.*tropical", ZERO),
    ("del-valle", r"fresh citrus", r"del valle.*(?:c[ií]tric|citrus)", ZERO), ("del-valle", r"fresh mandarina", r"del valle.*mandarina", r"pi[nñ]a|\bpi\b|" + ZERO),
    ("del-valle", r"ponche", r"del valle.*ponche", ZERO), ("del-valle", r"^del valle mango$", r"del valle.*mango", r"fresa|" + ZERO),
    ("del-valle", r"mango fresa", r"del valle.*mango.*fresa", ZERO), ("del-valle", r"^del valle mora$", r"del valle.*\bmora\b", ZERO),
    ("brisa", r"lima.?lim", r"brisa.*lim[oó]n", "$^"), ("brisa", r"manzana", r"brisa.*manzana", "$^"), ("brisa", r"maracuy", r"brisa.*maracuy", "$^"),
    ("fuze-tea", r"^durazno$", r"fuze.*durazno", "$^"), ("fuze-tea", r"mango manzanilla", r"fuze.*mango", "$^"),
    ("fuze-tea", r"manzana limonaria", r"fuze.*manzana", "$^"), ("fuze-tea", r"^lim[oó]n$", r"fuze.*lim[oó]n\b", r"manzana|limonaria"),
    ("fanta/productos", r"^fanta naranja", r"fanta.*naranja", ZERO), ("fanta/productos", r"^fanta rojo", r"fanta.*roj", ZERO),
    ("fanta/productos", r"^fanta premio", r"premio.*roj|fanta.*premio", ZERO + r"|gelatina"),
]
MIXED = r"\+|surtid|variad|gratis|lleva .*dto|combo|\b(?:quatro|sprite|premio|brisa)\b.*coca|coca.*\b(?:quatro|sprite|premio|brisa)\b"


def sections(page, text):
    c = [x.strip() for x in text.split("\n") if x.strip() and not re.search(r'class=|\\r|\\n', x)]
    idx = [i for i, x in enumerate(c) if re.fullmatch(r"(?i)car?lor[ií]as", x)]
    out = []
    for n, i in enumerate(idx):
        end = idx[n + 1] if n + 1 < len(idx) else min(len(c), i + 90)
        lo = idx[n - 1] if n else 0
        info = max([k for k in range(lo, i) if re.match(r"(?i)informaci[oó]n nutricional", c[k])] or [i])
        first = min([k for k in range(max(lo, i - 12), i) if re.match(r"(?i)informaci[oó]n nutricional", c[k])] or [i])
        heads = c[max(lo, first - 5):first]
        body = c[info:end]
        j = next((k for k, x in enumerate(body) if re.match(r"(?i)ingredientes", x)), None)
        if j is None:
            continue
        ing = re.sub(r"(?i)^ingredientes\s*:?\s*", "", body[j]) or (body[j + 1] if j + 1 < len(body) else "")
        tab = "\n".join(re.sub(r"(?i)^carlor", "Calor", x) for x in body[:j])
        r = np2.parse(tab)
        d = dict(r.get("nutrition_per_100") or {})
        nr.complete_from_label(d, tab)
        out.append(dict(page=page, heads=heads, per_100=d, per_200=r.get("nutrition_per_serving"), ingredients=ing.strip()))
    return out


def main():
    apply = "--apply" in sys.argv
    s = requests.Session(); s.headers["User-Agent"] = UA
    r = s.get("https://www.coca-cola.com/robots.txt", timeout=30)
    if r.status_code != 200:
        sys.exit("robots.txt not readable: stop")
    rob = rp.RobotFileParser(); rob.parse(r.text.splitlines())
    secs = []
    for p in PAGES:
        if not rob.can_fetch(UA, B + p):
            print("robots says no:", p); continue
        x = s.get(B + p, timeout=40); time.sleep(3)
        if x.status_code in (403, 429):
            sys.exit(f"blocked {x.status_code}: stop")
        if x.status_code != 200:
            print("page", p, x.status_code); continue
        t = re.sub(r"(?s)<(script|style|noscript).*?</\1>", " ", x.content.decode("utf-8", "replace"))
        t = html.unescape(re.sub(r"<[^>]+>", "\n", t)).replace("\u200b", "").replace("\u2011", "-").replace("\xa0", " ")
        secs += sections(p, t)
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute(nr.NUT_MISSING_SQL)
    con.execute("create table if not exists cpdb.nutrition_fill_log (ean text, old_nutrition jsonb, new_nutrition jsonb, source text, applied_at timestamptz default now())")
    prods = con.execute("""select ean, name, nutrition, ingredients, cpdb.nut_missing(nutrition) from cpdb.products
                           where name ~* 'coca.?cola|sprite|quatro|powerade|del valle|brisa|fuze|fanta|premio' and ean ~ '^(7702535[0-9]{6}|77[0-9]{6})$'""").fetchall()
    hits = {}
    for i, (_, _, inc, exc) in enumerate(RULES):
        for ean, name, *_ in prods:
            if re.search("(?i)" + inc, name or "") and not re.search("(?i)" + exc, name or ""):
                hits.setdefault(ean, set()).add(i)
    n = dict(nut=0, ing=0, differ=0, same=0)
    for page, head, inc, exc in RULES:
        m = [q for q in secs if q["page"] == page and any(re.search("(?i)" + head, h) for h in q["heads"])]
        if not m:
            print("NOT FOUND ON PAGE", page, head); continue
        q = m[0]; d = q["per_100"]
        new = {"per_100": d, "basis": "100ml", "source": "maker_site:coca-cola.com/co", "url": B + page}
        if np2.coherent(d) is None or nr.nut_missing(new):
            print("INCOMPLETE", page, head, d); continue
        for ean, name, nut, ing, miss in prods:
            if not re.search("(?i)" + inc, name or "") or re.search("(?i)" + exc, name or "") or re.search("(?i)" + MIXED, name or ""):
                continue
            if len(hits.get(ean, ())) != 1:                 # a pack of two drinks, or a name that fits two: not this table
                print("  TWO-DRINKS", ean, name); continue
            if not miss:
                k = ((nut or {}).get("per_100") or {}).get("sugars_g")
                same = k is not None and abs(float(k) - d["sugars_g"]) <= 0.3
                n["same" if same else "differ"] += 1
                if not same:
                    print("  HELD-DIFFERS", ean, name, "held sugars", k, "official", d["sugars_g"], (nut or {}).get("source"))
            print("  MATCH", ean, name, "|", head, "| nut" if miss else "", "| ing" if not ing else "")
            if apply and miss:
                u = con.execute("update cpdb.products set nutrition=%s::jsonb, updated_at=now() where ean=%s and cpdb.nut_missing(nutrition)", (json.dumps(new), ean)).rowcount
                if u:
                    con.execute("insert into cpdb.nutrition_fill_log values (%s,%s,%s,'maker_cocacola',now())", (ean, json.dumps(nut) if nut else None, json.dumps(new)))
            if apply and not ing and len(q["ingredients"]) > 20:
                con.execute("update cpdb.products set ingredients=%s, updated_at=now() where ean=%s and ingredients is null", (q["ingredients"], ean))
            n["nut"] += miss; n["ing"] += not ing
    print("DONE", "applied" if apply else "dry", json.dumps(n))


if __name__ == "__main__":
    main()
