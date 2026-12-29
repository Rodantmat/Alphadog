"""Colombian shops on .com/.net/.store… addresses (2026-12-29: every known .co store was visited, the queue ran dry).
Common Crawl publishes the list of all domains of its web graph. Names that say Colombia or a Colombian city, outside .co, are kept unless they are
clearly not ours; discovery_loop.py then checks robots.txt, that the site sells in Colombian pesos and that its products are ours. No store is contacted here.
Usage: python cc_hosts.py [--apply]   Env: DATABASE_URL"""
import collections, os, re, sys, zlib
import psycopg, requests
from cc_discovery import DENY, NOT_OURS

PLACE = re.compile(r"colombia|bogota|medellin|barranquilla|bucaramanga|cartagena(?!spain)|manizales|pereira|villavicencio|antioquia|cundinamarca|santander(?!bank)|paisa", re.I)
SHOP = re.compile(r"tienda|store|shop|market|mercado|super|droguer|farmac|pharma|cosmet|bellez|beauty|natur|organic|saludable|health|vital|nutri|suplement|protein|fit|gym|pet|mascot|veterin|canin|felin|agro|campo|"
                  r"cafe|coffee|cacao|choco|dulce|candy|snack|galle|pan(?:ader|ela)|leche|lacte|queso|carne|pollo|huevo|pesc|fruta|verdura|aliment|food|gourmet|bebida|vino|licor|cervez|beer|aseo|limpi|clean|deterg|"
                  r"jabon|soap|skin|piel|cabello|hair|capilar|perfum|maquill|makeup|bebe|baby|panal|distribu|comerci|product|miel|aceite|especia|salsa|arepa|helad|te-|tea|kombucha|vegan|keto|gluten|asia|oriental|import", re.I)
NOT = re.compile(r"travel|tour|viaj|turis|abogad|law|legal|notari|univers|colegio|school|academ|curso|news|noticia|radio|tv\b|prensa|empleo|job|trabaj|bank|banco|credit|seguro|insur|real-?estate|propied|apart|casa(?!de)|"
                 r"constru|ingenier|arquitect|logist|cargo|transport|taxi|rent|auto|carro|car-|llanta|moto|bici|bike|hotel|hostel|restaur|event|boda|wedding|foto|photo|music|futbol|soccer|sport(?!fit)|casino|apuesta|bet|"
                 r"escort|girl|dating|cupid|putas|porn|webcam|modelo|tattoo|dentist|odonto|clinic|medic|cirug|surgery|hospital|psico|yoga|iglesia|church|polit|vota|software|tech|system|web|hosting|digital|marketing|agencia|"
                 r"publicid|diseno|design|solar|energ|electr|segurid|camara|celular|phone|telecom|joya|jewel|esmerald|emerald|ropa|fashion|moda|shoes|textil|uniforme|mueble|decor|flower|flores|florist|regalo|gift|juguet|toy|libro|book|"
                 r"real|inmo|embajad|consul|visa|migra|franquic|invest|inver|consult|auditor|contad|maquinaria|industr|plastic|metal|acero|ferret|pintur|quimic|laborator", re.I)


def names(url):
    """stream the gz vertices file (id <tab> reversed domain <tab> hosts)"""
    d, buf = zlib.decompressobj(31), b""
    with requests.get(url, stream=True, timeout=120, headers={"User-Agent": "ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"}) as r:
        r.raise_for_status()
        for chunk in r.iter_content(1 << 20):
            while chunk:
                buf += d.decompress(chunk)
                chunk = d.unused_data
                if chunk:
                    d = zlib.decompressobj(31)
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                p = ln.split(b"\t")
                if len(p) > 1:
                    yield p[1]


def keep(dom):
    if dom.endswith(".co") or not PLACE.search(dom) or DENY.search(dom) or NOT_OURS.search(dom) or NOT.search(dom):
        return False
    if len(dom.rsplit(".", 1)[-1]) == 2 or re.search(r"paisaj|paisag|cartagenas", dom):      # another country's address
        return False
    return bool(SHOP.search(dom)) or bool(re.fullmatch(r"[a-z0-9-]{2,18}colombia\.(?:com|net|store|shop|online)", dom))


def main():
    g = requests.get("https://index.commoncrawl.org/graphinfo.json", timeout=60).json()[0]
    gid = g["id"]; url = f"https://data.commoncrawl.org/projects/hyperlinkgraph/{gid}/domain/{gid}-domain-vertices.txt.gz"
    print("GRAPH", gid, url, flush=True)
    n = 0; place = 0; got = []
    for rev in names(url):
        n += 1
        if b"." not in rev:
            continue
        dom = ".".join(reversed(rev.decode("ascii", "ignore").split(".")))
        if PLACE.search(dom) and not dom.endswith(".co"):
            place += 1
            if keep(dom):
                got.append(dom)
    print("CCH domains", n, "with a Colombian place outside .co", place, "kept", len(got), collections.Counter(d.rsplit(".", 1)[-1] for d in got).most_common(8), flush=True)
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    known = {d for (d,) in con.execute("SELECT domain FROM cpdb.domain_registry UNION SELECT domain FROM cpdb.found_domains").fetchall()}
    new = [d for d in dict.fromkeys(got) if d not in known and "www." + d not in known]
    print("CCH new", len(new), "shop words", sum(bool(SHOP.search(PLACE.sub("", d))) for d in new), flush=True)
    for d in new[::max(1, len(new) // 25)]:
        print("CCH ex", d)
    if "--apply" in sys.argv:
        with con.cursor() as cur:
            cur.executemany("INSERT INTO cpdb.found_domains (domain, hits, first_seen) VALUES (%s, %s, now()) ON CONFLICT DO NOTHING",
                            [(d, 4 if SHOP.search(PLACE.sub("", d)) else 1) for d in new])      # names that say what they sell go first
        print("CCH written", len(new), flush=True)


if __name__ == "__main__":
    main()
