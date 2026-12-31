"""Pet-food composition from the manufacturers' own product pages (ingredient list + guaranteed analysis table).
Sitemaps only, robots.txt respected, ~1 req/s, honest UA; a 403/429/challenge ends that site. Matching is strict: a
barcode gets a page only when line, species, wet/dry, age, size, special variant and flavour all agree and exactly one
page does. Fills EMPTY products.ingredients only, "<list>. Análisis garantizado: ..." (what scoring/pet.py reads);
every write is logged with the old value in cpdb.ingredients_fill_log.

  python ext/petbrand_job.py [--dry]                (DATABASE_URL)
"""
import collections, html, json, os, re, sys, time, unicodedata, urllib.robotparser
import robots_rules
import requests

UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
SITES = {  # source id: (base, url filter)
    "brand_purina_co": ("https://purina.com.co", r"/productos?/[^/]+$"),
    "brand_italcol": ("https://www.italcolmascotas.com", r"italcolmascotas\.com/(?!wp-content|location|listing)[^?]+/$"),
}
NUTRIENT = re.compile(r"(?i)^\s*(prote[ií]na|grasa|fibra|humedad|cenizas?|calcio|f[oó]sforo|taurina)")


class Blocked(Exception):
    pass


def clean(x):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x)).split())


def ingredients(h):
    """The first list-shaped text block after an 'Ingredientes' label."""
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</(p|li|h\d|div|button)>", "\n", h)
    lines = [l for l in (clean(x) for x in h.split("\n")) if l]
    found = set()
    for i, l in enumerate(lines):
        if re.fullmatch(r"(?i)ingredientes\s*:?", l):
            for nxt in lines[i + 1:i + 3]:
                if nxt.count(",") >= 7 and 80 <= len(nxt) <= 3500 and re.search(r"(?i)ma[ií]z|arroz|carne|pollo|harina|trigo|pescado|agua", nxt):
                    found.add(nxt.strip(" .")); break
    return found.pop() if len(found) == 1 else None      # none, or several recipes on one page: skip


def analysis(h):
    tables = []
    for t in re.findall(r"(?is)<table.*?</table>", h):
        got = {}
        for tr in re.findall(r"(?is)<tr.*?</tr>", t):
            c = [clean(x) for x in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
            if len(c) < 3 or not NUTRIENT.match(c[0]):
                continue
            m = re.match(r"(?i)^(m[ií]n|m[aá]x)", c[1])
            pairs = [(m.group(1), c[2])] if m else [("mín", c[1]), ("máx", c[2])]
            for q, v in pairs:
                n = re.fullmatch(r"(\d{1,2}(?:[.,]\d+)?)\s*%", v)
                if n:
                    got[c[0].strip(" *:")] = f"({q.lower()}) {n.group(1)}%"
                    break
        if len(got) >= 4:
            tables.append(", ".join(f"{k} {v}" for k, v in got.items()))
    return tables[0] if len(set(tables)) == 1 else None


def get(s, rp, u):
    if not rp.can_fetch(UA, u) or not rp.can_fetch("ClaudeBot", u):
        return None
    try:
        r = s.get(u, timeout=40)
    except requests.RequestException:
        return None
    time.sleep(1.0)
    if r.status_code in (403, 429) or "<title>Just a moment" in r.text[:3000] or robots_rules.is_challenge(r.text):
        raise Blocked(f"HTTP {r.status_code}")
    return r if r.status_code == 200 else None


def crawl(sid, base, rx):
    s = requests.Session(); s.headers["User-Agent"] = UA
    rp = urllib.robotparser.RobotFileParser(); rp.parse([])
    pages = []
    try:
        r = get(s, rp, base + "/robots.txt")
        rp.parse(r.text.splitlines() if r else [])
        todo = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", r.text if r else "") or [base + "/sitemap.xml"]
        urls, seen = [], set()
        while todo and len(seen) < 60:
            u = todo.pop(0)
            if u in seen:
                continue
            seen.add(u)
            x = get(s, rp, u)
            for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", x.text if x else ""):
                (todo if loc.endswith(".xml") else urls).append(loc)
        for u in [u for u in dict.fromkeys(urls) if re.search(rx, u)][:600]:
            r = get(s, rp, u)
            if not r:
                continue
            ing = ingredients(r.text)
            if not ing:
                continue
            title = re.search(r"(?is)<title[^>]*>(.*?)</title>", r.text)
            h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", r.text)
            pages.append({"sid": sid, "url": u, "title": clean(title.group(1)) if title else "", "h1": clean(h1.group(1)) if h1 else "",
                          "ing": ing, "ga": analysis(r.text)})
    except Blocked as e:
        print(f"[{sid}] stopped: {e}", flush=True)
    print(f"[{sid}] pages with ingredients {len(pages)}, with analysis {sum(bool(p['ga']) for p in pages)}", flush=True)
    return pages


def fold(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


LINES = ["dog chow", "cat chow", "pro plan", "excellent", "felix", "gatsy", "dogui", "beneful", "campeon", "dentalife", "fancy feast",
         "chunky", "agility gold", "br for dog", "br for cat"]
AGE = {"young": r"cachorr|gatit|puppy|kitten", "senior": r"senior|mayor|edad madura|\b(?:7|11)\+", "adult": r"adult"}
SIZE = {"small": r"\bmini|peque", "medium": r"median|grande"}
SPECIAL = (r"esteriliz|urinary|hogaren|delmix|vida sana|alta proteina|light|peso|sensi|skin|derma|indoor|senior|dental|defense|salud visible|"
           r"triple|megamix|cremos|pate|delicat|delicaprich|nugget|nutri ?bar|estofado|menu natural|premio|snack|galleta|hairball|renal|"
           r"longevidad|seleccion|bocad|bocatid|frutas|extra ?life|colorantes|reforzad|primera fase|petits|queso|casserole")
FLAVOUR = r"pollo|carne|\bres\b|pescado|salmon|cordero|atun|leche|cerdo|pavo|higado|mariscos|\bmar\b|trucha|sardina"


def traits(t):
    t = fold(t).replace("-", " ").replace("_", " ")
    line = [l for l in LINES if re.search(r"\b" + l + r"\b", t)]
    species = "cat" if re.search(r"gat|\bcat\b|felin|felix|kitten", t) else "dog" if re.search(r"perr|\bdog\b|canin|cachorr|dogui", t) else None
    return {"line": line[0] if line else None, "species": species,
            "wet": bool(re.search(r"humed|sobre|pouch|salchich|\blata\b|\bpate\b|estofado|trozos en salsa|\b(?:85|100|156) ?gr?\b|multipack|pack", t)),
            "age": frozenset(k for k, r in AGE.items() if re.search(r, t)), "size": frozenset(k for k, r in SIZE.items() if re.search(r, t)),
            "special": frozenset(re.findall(SPECIAL, t)), "flavour": frozenset(x.strip() for x in re.findall(FLAVOUR, t))}


STOP = {"para", "perro", "perros", "gato", "gatos", "adulto", "adultos", "alimento", "comida", "todos", "tamanos"}


def match(name, brand, pages):
    """The one page that describes this product, or None."""
    p = traits(f"{brand or ''} {name}")
    if not p["line"] or re.search(r"arena|shampoo|jabon|antipulg|juguete|surtid|combo|kit|\+ ?(?:obsequio|gratis)", fold(name)):
        return None
    # A bare "Dog Chow 2 kg" names no recipe: it needs a species and at least one of age, size, variant or flavour.
    if not p["species"] or not (p["age"] or p["size"] or p["special"] or p["flavour"]):
        return None
    words = set(re.findall(r"[a-z]+", fold(f"{brand or ''} {name}")))
    ok = []
    for g, q in pages:
        if q["line"] != p["line"] or p["species"] != q["species"] or p["wet"] != q["wet"]:
            continue
        if p["age"] != q["age"] or p["special"] != q["special"]:
            continue
        if p["size"] != q["size"] and (p["size"] or len(q["size"]) == 1):
            continue
        if p["flavour"] != q["flavour"]:
            continue
        # Wet lines have many near-identical recipes: every word of the page's own name must be in the product's.
        if p["wet"] and {w for w in re.findall(r"[a-z]{4,}", fold(g["url"].rstrip("/").split("/")[-1]))} - STOP - words:
            continue
        ok.append(g)
    return ok[0] if len({g["ing"] for g in ok}) == 1 else None


def main():
    import psycopg
    dry = "--dry" in sys.argv
    pages = [p for sid, (base, rx) in SITES.items() for p in crawl(sid, base, rx)]
    tagged = []
    for p in pages:
        slug = p["url"].rstrip("/").split("/")
        brand = slug[3] if p["sid"] == "brand_purina_co" and len(slug) > 3 else ""
        t = traits(f"{brand.replace('catchow', 'cat chow').replace('dogchow', 'dog chow').replace('proplan', 'pro plan')} {p['h1']} {slug[-1]}")
        # A wet recipe can sit on a page whose name does not say so: trust the composition over the title.
        moist = re.search(r"Humedad \(m[aá]x\) (\d+)", p["ga"] or "")
        if re.match(r"(?i)\s*agua", p["ing"]) or (moist and int(moist.group(1)) > 40):
            t["wet"] = True
        tagged.append((p, t))
        print("PAGE", p["sid"], slug[-1], json.dumps({k: (sorted(v) if isinstance(v, frozenset) else v) for k, v in t.items()}), flush=True)
    stats = collections.Counter()
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        rows = con.execute("""select p.ean, p.name, p.brand from cpdb.products p join cpdb.product_ptype t using(ean)
                              where t.family in ('mascota_perro','mascota_gato') and coalesce(p.ingredients,'')='' and p.name is not null""").fetchall()
        for ean, name, brand in rows:
            g = match(name, brand, tagged)
            if not g:
                continue
            text = g["ing"] + (f". Análisis garantizado: {g['ga']}." if g["ga"] else ".")
            stats[g["sid"]] += 1
            if stats[g["sid"]] <= 60:
                print("MATCH", ean, name, "<-", g["url"].rstrip("/").split("/")[-1], flush=True)
            if dry:
                continue
            old = con.execute("select ingredients from cpdb.products where ean=%s and coalesce(ingredients,'')='' for update", (ean,)).fetchone()
            if old:
                con.execute("update cpdb.products set ingredients=%s, updated_at=now() where ean=%s", (text[:3900], ean))
                con.execute("insert into cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) values (%s,%s,%s,%s,%s)",
                            (ean, old[0], text[:3900], g["sid"], g["url"]))
    print("TOTAL", json.dumps({"candidates": len(rows), "matched": dict(stats), "dry": dry}), flush=True)


if __name__ == "__main__":
    main()
