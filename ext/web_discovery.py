"""Query-driven source discovery: the automated version of the owner's manual Google searches.

Generates many diverse Colombian-product queries (category words x label/barcode phrasing, plus brands already in the
database), runs them on keyless web search (Brave HTML, Bing HTML), and feeds every result host into cpdb.found_domains,
so discovery_loop.py probes and crawls each new site whole. One slow request at a time; on any block / challenge /
rate-limit answer (202, 403, 429, captcha page) that engine stops for the run - no evasion.

Usage: python web_discovery.py [max_queries=120]
"""
import os, re, sys, json, time, random, hashlib
from urllib.parse import quote, urlparse, unquote, parse_qs
import requests, psycopg

MAXQ = int(sys.argv[1]) if len(sys.argv) > 1 else 120
UA = {"User-Agent": "Mozilla/5.0 (compatible; AlphaDogSaludBot/1.0; +https://github.com/Rodantmat/Alphadog)",
      "Accept-Language": "es-CO,es;q=0.9"}
SKIP = re.compile(r"(^|\.)(brave\.com|bing\.com|microsoft\.com|live\.com|bingparachute\.com|w3\.org|schema\.org|google\.|gstatic|"
                  r"googleapis|youtube|facebook|instagram|tiktok|twitter|(?:^|[/.])x\.com(?![.\w])|pinterest|wikipedia|reddit|linkedin|scribd|studocu|"
                  r"pdfcoffee|slideshare|calameo|issuu|academia\.edu|researchgate|blogspot|wordpress\.com|amazon\.|ebay\.|aliexpress|"
                  r"mercadolibre|mlstatic|rappi|openfoodfacts)", re.I)

CATS = """leche entera|leche deslactosada|yogurt|queso campesino|kumis|arequipe|mantequilla|margarina|crema de leche|huevos|
arroz|pasta|harina de maiz|harina de trigo|arepas|avena|cereal desayuno|granola|galletas|galletas saladas|pan tajado|tortillas|
aceite de cocina|azucar|panela|sal|sal marina|salsa de tomate|mayonesa|mostaza|vinagre|salsa soya|aderezo|caldo en cubos|sazonador|
frijoles|lentejas|garbanzos|atun en lata|sardinas|enlatados|verduras en conserva|maiz tierno|mermelada|miel de abejas|
chocolate de mesa|cacao en polvo|cafe molido|cafe instantaneo|te filtrante|aromatica|bebida achocolatada|gaseosa|jugo|nectar|
agua embotellada|bebida energizante|bebida hidratante|cerveza|vino|ron|aguardiente|snacks|papas fritas|chicharron|mani|
frutos secos|barra de cereal|dulces|chocolatina|chicles|helado|postres|gelatina|flan|salchichas|jamon|chorizo|tocineta|
carne de res|pollo|pescado|congelados|pizza congelada|comida para bebe|compota|formula infantil|leche en polvo|
proteina en polvo|creatina|colageno|suplemento vitaminico|vitamina C|omega 3|magnesio|probioticos|multivitaminico|
jabon de bano|champu|acondicionador|crema dental|enjuague bucal|desodorante|protector solar|crema facial|crema corporal|
maquillaje|labial|esmalte|toallas higienicas|panales|papel higienico|detergente|suavizante|lavaloza|limpiador multiusos|
desinfectante|cloro|jabon de ropa|ambientador|insecticida|acetaminofen|ibuprofeno|jarabe para la tos|antigripal|
antiacido|analgesico|alimento para perros|alimento para gatos|snack para perros|arena para gatos""".replace("\n", "").split("|")
MODS = ["tabla nutricional colombia", "ingredientes etiqueta", "codigo de barras 770", "informacion nutricional EAN", "comprar online precio colombia",
        "registro invima", "fotos del empaque"]

con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
q = con.execute
q("""CREATE TABLE IF NOT EXISTS cpdb.web_discovery_log (qhash text, engine text, query text, searched_at timestamptz DEFAULT now(),
     n_hosts int, n_new int, PRIMARY KEY (qhash, engine))""")


def hosts_of(html, engine):
    out = []
    if engine == "bing":
        urls = re.findall(r'<li class="b_algo".*?<a[^>]+href="(https?://[^"]+)"', html, re.S)
        urls = [(_bingu(u)) for u in urls]
    else:
        urls = re.findall(r'<a[^>]+href="(https?://[^"]+)"', html)
    for u in urls:
        h = (urlparse(u).netloc or "").lower().split(":")[0]
        h = h[4:] if h.startswith("www.") else h
        if h and "." in h and not SKIP.search(h):
            out.append(h)
    return list(dict.fromkeys(out))


def _bingu(u):
    m = re.search(r"[?&]u=a1([A-Za-z0-9_\-]+)", u)
    if m and "bing.com/ck" in u:
        import base64
        s = m.group(1); s += "=" * (-len(s) % 4)
        try:
            return base64.urlsafe_b64decode(s).decode()
        except Exception:
            return u
    return u


def search(engine, text):
    url = ("https://search.brave.com/search?q=" + quote(text) + "&source=web") if engine == "brave" else \
          ("https://www.bing.com/search?q=" + quote(text) + "&cc=co&setlang=es&count=50")
    r = requests.get(url, headers=UA, timeout=30)
    if r.status_code != 200 or re.search(r"captcha|unusual traffic|are you a robot", r.text[:4000], re.I):
        return None, r.status_code
    return hosts_of(r.text, engine), 200


# ---- query pool: category x modifier, plus brands from the database ----
pool = [f"{c.strip()} {m}" for c in CATS for m in MODS]
brands = [b for (b,) in q("""select brand from cpdb.products where brand is not null and length(brand) between 3 and 30
                              group by brand order by count(*) desc limit 4000""").fetchall()]
for b in brands:
    pool.append(f"{b} colombia tabla nutricional ingredientes")
    pool.append(f"{b} productos catalogo")
random.Random(int(time.time()) // 86400).shuffle(pool)   # a different order each day, so reruns explore

known = {d for (d,) in q("select domain from cpdb.domain_registry").fetchall()} | {d for (d,) in q("select domain from cpdb.found_domains").fetchall()}
engines = ["brave"]   # bing returned no parseable results from runners (tested 2026-12-21); DDG/Mojeek/Ecosia challenge or block = not used
alive = {"brave": True}
zeros = 0
done = 0
new_total = 0
for text in pool:
    if done >= MAXQ or not any(alive.values()):
        break
    h = hashlib.md5(text.encode()).hexdigest()
    for eng in engines:
        if not alive[eng]:
            continue
        if q("select 1 from cpdb.web_discovery_log where qhash=%s and engine=%s", (h, eng)).fetchone():
            continue
        try:
            hs, st = search(eng, text)
        except requests.RequestException as e:
            hs, st = None, -1
        time.sleep(1.5 + random.random())
        if hs is None:
            print(json.dumps({"engine_stopped": eng, "status": st}), flush=True)
            alive[eng] = False
            continue
        if not hs:   # empty page: not logged (so it is retried later); 5 in a row = soft block, stop
            zeros += 1
            if zeros >= 5:
                print(json.dumps({"engine_stopped": eng, "reason": "5 empty results in a row"}), flush=True)
                alive[eng] = False
            continue
        zeros = 0
        n_new = 0
        for d in hs:
            q("""insert into cpdb.found_domains (domain, hits) values (%s, 1)
                 on conflict (domain) do update set hits = cpdb.found_domains.hits + 1""", (d,))
            if d not in known:
                known.add(d); n_new += 1
        new_total += n_new
        q("insert into cpdb.web_discovery_log (qhash, engine, query, n_hosts, n_new) values (%s,%s,%s,%s,%s) on conflict do nothing",
          (h, eng, text, len(hs), n_new))
        done += 1
        if done % 20 == 0:
            print(json.dumps({"queries": done, "new_domains": new_total}), flush=True)
        break   # one engine per query (alternate by availability)
    engines.reverse()   # alternate brave / bing
print(json.dumps({"done_queries": done, "new_domains_found": new_total, "alive": alive}), flush=True)
