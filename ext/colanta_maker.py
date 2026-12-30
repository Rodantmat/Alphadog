"""Colanta's own site: ingredient list as text and the official table as a picture for every package ("Ver tabla nutricional"). No barcode, so a product is
paired only when type, flavour and variant words are exactly the same. Writes the table pictures needed (one per picture, with the barcodes it serves)
for reading, and the pairs with the maker's list.   python ext/colanta_maker.py <out_dir> [--show N]   (DATABASE_URL, reads only)"""
import collections, html as H, json, os, re, sys, time
from urllib.parse import urljoin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fithub_match import line  # noqa: E402

BRAND = "Colanta"
# how it is packed or cut; says nothing about the recipe
PACK = {"bloque", "tajado", "tajada", "porcionado", "porcionada", "molde", "slim", "familiar", "personal", "edicion", "especial", "economica", "economico", "ultrapasteurizada", "ultrapasteurizado", "uht", "larga", "vida",
        "higienizada", "precio", "ahorro", "gratis", "pague", "lleve", "six", "institucional", "barra", "presentacione", "refrigerado", "refrigerada", "fresco", "entera", "entero", "tajadas", "cremosa", "copia", "tabla", "surt", "tipo", "cuna", "peso", "variable", "vacio", "maxilitro", "mlx", "gfa", "tretapack", "tretrapack", "cubito"}
SYN = {"mozzarela": "mozzarella", "mozarella": "mozzarella", "mozarela": "mozzarella", "mozz": "mozzarella", "yogourt": "yogur", "desl": "deslactosado", "deslactosada": "deslactosado", "semidescremada": "semidescremado", "descremada": "descremado",
       "arequ": "arequipe", "salch": "salchicha", "chicharronera": "chicharronera", "embolsada": "", "leche": "leche", "fre": "fresa", "monterrey": "monterey", "desl": "deslactosado", "melocot": "melocoton", "queso": "queso", "ques": "queso"}


def core(text):
    w = {SYN.get(x, x) for x in line(text, BRAND)}
    full = {x for x in w if x} - PACK
    return frozenset(full)


def entire(text):
    """'entera' is packaging talk on a ham but the variant on milk and yogurt: keep milk apart by its fat and lactose words"""
    return bool(re.search(r"\benter[ao]\b", (text or "").lower()))


def page(html):
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", html)
    title = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S) or re.search(r"<title>(.*?)(?:&mdash;|—|</title>)", t, re.S)
    clean = lambda s: " ".join(H.unescape(re.sub(r"<[^>]+>", " ", s)).split())
    out = []
    for m in re.finditer(r'(?s)campo-tabla.{0,900}?<a\b([^>]*)>', t):
        a = re.search(r'href="([^"]+\.(?:jpe?g|png|webp))"', m.group(1), re.I)
        if a and not any(a.group(1) == u for _, u in out):   # the picture's own file name says product and size: Salchichon-Fino-125-g-Tabla-...
            out.append((re.split(r"(?i)-?tabla", a.group(1).rsplit("/", 1)[1])[0].replace("-", " "), a.group(1)))
    return clean(title.group(1)) if title else "", out


def main():
    import io, psycopg, requests, robots_rules
    from PIL import Image
    out = sys.argv[1]; show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 30; os.makedirs(out, exist_ok=True)
    con = psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on")
    pages = con.execute("SELECT link, name, specs->>'ingredients_text' FROM cpdb.listings WHERE source='dl_colanta_com' AND link LIKE '%%/productos/%%' AND crawled_at > '2026-12-30 04:00+00' ORDER BY link").fetchall()
    prods = con.execute("""SELECT p.ean, p.name, p.ingredients IS NULL, cpdb.nut_missing(p.nutrition), coalesce(s.n_stores,0) FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) LEFT JOIN cpdb.price_summary s USING(ean)
      WHERE f.domain='food' AND (p.name ~* 'colanta' OR p.brand ~* 'colanta') AND (p.ingredients IS NULL OR cpdb.nut_missing(p.nutrition))""").fetchall()
    S = requests.Session(); S.headers["User-Agent"] = robots_rules.UA; rp = robots_rules.parse(S.get("https://colanta.com/robots.txt", timeout=30).text)
    by, n_tab = collections.defaultdict(list), 0
    for link, name, ing in pages:
        if not robots_rules.allowed(rp, link):
            continue
        time.sleep(1); r = S.get(link, timeout=40)
        if r.status_code in (403, 429):
            print("refused, stopping"); break
        ttl, tabs = page(r.text); ttl = ttl or re.split(r"&mdash;|—", name)[0]; n_tab += len(tabs)
        for nm in {ttl}:
            if nm and not re.search(r"(?i)surtid|sabores|combo|especial de temporada|paquete", nm):
                by[core(nm)].append((link, ttl, nm, ing, [(a, urljoin(link, u)) for a, u in tabs if not re.search(r"(?i)surt|sabores", a)], entire(nm)))
    print("CM pages", len(pages), "tables", n_tab, "names", len(by), "products with a gap", len(prods), flush=True)
    img, pairs, st = {}, [], collections.Counter()
    for ean, pname, no_ing, no_nut, n in prods:
        if re.search(r"(?i)combo|surtid|sabores|\+", pname):
            st["assortment"] += 1; continue
        k = core(pname); hit = [h for h in by.get(k, []) if k and (h[5] == entire(pname) or not re.search(r"(?i)leche|yogur|kumis|avena", pname))]
        if len({h[0] for h in hit}) != 1:
            st["no exact page" if not hit else "two pages"] += 1
            if n >= 3 and not hit: print("CM miss", ean, pname, sorted(k), flush=True)
            continue
        link, ttl, nm, ing, tabs, _ = hit[0]
        from name_match_all import sizes
        t = next((u for a, u in tabs if sizes(a) & sizes(pname)), tabs[0][1] if tabs else None)
        pairs.append({"ean": ean, "name": pname, "page": link, "title": ttl, "ingredients": ing if no_ing else None, "table": t if no_nut else None}); st["paired"] += 1; st["widely sold"] += n >= 3
        if len(pairs) <= show: print("CM pair", ean, "|", pname, "|", ttl, "|", nm, "| ing", bool(ing and no_ing), "| table", (t or "")[-60:] if no_nut else "-", flush=True)
        if t and no_nut: img.setdefault(t, []).append(ean)
    L = []
    for i, (u, e) in enumerate(sorted(img.items())):
        time.sleep(1); r = S.get(u, timeout=60)
        if r.status_code != 200: st["picture missing"] += 1; continue
        f = f"t{i:03d}.jpg"; im = Image.open(io.BytesIO(r.content)).convert("RGB"); im.thumbnail((1600, 1600)); im.save(os.path.join(out, f), quality=90)
        L.append({"file": f, "url": u, "eans": e, "name": next(p["title"] for p in pairs if p["ean"] == e[0])})
    json.dump(L, open(os.path.join(out, "list.jgz"), "w"), ensure_ascii=False); json.dump(pairs, open(os.path.join(out, "pairs.jgz"), "w"), ensure_ascii=False)
    print("CM total", dict(st), "pictures", len(L))


if __name__ == "__main__":
    main()
