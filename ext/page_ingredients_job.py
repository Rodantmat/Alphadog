"""Capture full ingredient lists from the product PAGES our listings point to (fields the crawlers never stored:
VTEX "Ingredientes" specification embedded in the page state, "Material o Ingredientes" blocks, visible
"Ingredientes:" sections). Strict gates of listing_ingredients_job apply; empty products only; every fill logged.
robots.txt honoured, ~1 req/s per host, a host is dropped at the first 403/429/challenge.
  python ext/page_ingredients_job.py probe <per_source>            (no writes; yield per source)
  python ext/page_ingredients_job.py apply <source,source,...> [max_pages_per_source]        (DATABASE_URL)"""
import collections, html as H, json, os, re, sys, threading, time, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import psycopg, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inci_parse import html_to_text
from listing_ingredients_job import extract, similar
import vocab_gate

UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
MODE = sys.argv[1] if len(sys.argv) > 1 else ""
LOCK = threading.Lock()
FOUND = collections.defaultdict(list)   # ean -> [(list, source, kind)]
VTEX = re.compile(r'"name":"Ingredientes:?","(?:originalName":"[^"]*",")?values":\{"type":"json","json":\["((?:[^"\\]|\\.)*)"\]')
PDP = re.compile(r'(?is)class="pdp-desc__label"[^>]*>\s*(?:Material o )?Ingredientes\s*</strong>\s*<p[^>]*>(.*?)</p>')


# generic marketing "lists" (class names, examples) are not a label list
GENERIC = re.compile(r"(?i)p\.\s?ej|por ejemplo|\bemolientes\b|\bhumectantes\b|\bten[sc]i?oactivos?\b|\bpigmentos\b|fijadores|"
                     r"como veh|puede variar|\bvegano\b|parabenos \(|(^|, )activos\b|\bGUAR$|\b(facebook|twitter|pinterest|whatsapp|share|compartir|e-?mail|a[nñ]adir al)\b|^contiene |\bsin sal\b|proteínas de calidad|nuggets rellenos|value\d\s*:|^(incluyen|enriquecido)\b|100% naturales|\bcon filtro\b|\bpartum\b|ceras y|pol[ií]meros|\brellenos\b|base acuosa|ajustador|(^|[,;] ?)(ceras|conservantes?|solventes?|fragancia suave)($|[,;])")


# food labels name "espesante"/"agente"; in cosmetics shops those words mark a class summary
COSMETIC_SUMMARY = re.compile(r"(?i)\bespesantes?\b|\bagentes?\b(?! aglutinante)")
COSMETIC_SHOPS = ("dl_magnacosmetics_co", "dl_loi_com_uy")


def page_lists(text, src=""):
    got, kind, why = _page_lists(text)
    if got:  # a heading word repeated as the first item is not an ingredient
        got = re.sub(r"(?i)^\s*(ingredientes|ingredients|inci)\s*[,:;.\-]\s*", "", got)
    if got:  # trailing highlight / analysis blocks are not part of the list
        got = re.sub(r"(?i)\.?\s*(ingredientes destacados|an[aá]lisis garantizado)\s*:.*$", ".", got, flags=re.S)
    if got and (GENERIC.search(got) or (src in COSMETIC_SHOPS and COSMETIC_SUMMARY.search(got))):
        return None, kind, "generic"
    # magnacosmetics is seller-typed: its short comma lists were mostly partial or marketing
    if got and src == "dl_magnacosmetics_co" and 2 <= len(got.split(",")) <= 8:
        return None, kind, "short_seller_list"
    # seller-typed lists: every item must be a known ingredient / INCI name (typos hide allergens); nothing is corrected
    if got and src == "dl_magnacosmetics_co" and not vocab_gate.passes(got):
        return None, kind, "unknown_item"
    return got, kind, why


def _page_lists(text):
    for kind, rx in (("vtex_state", VTEX), ("pdp_block", PDP)):
        vals = set()
        for m in rx.finditer(text):
            v = m.group(1)
            if kind == "vtex_state":
                try:
                    v = json.loads('"' + v + '"')
                except ValueError:
                    continue
            vals.add(re.sub(r"\s+", " ", html_to_text(v)).strip())
        if len(vals) == 1:          # several different values = recommendation shelf or variants: do not guess
            v = vals.pop()
            v = re.sub(r"(?i)^ingredientes\s*:\s*", "", v)
            got, why = extract("Ingredientes: " + v.rstrip(". ") + ".")
            return got, kind, why
        if vals:
            return None, kind, "several_values"
    vis = html_to_text(re.sub(r"(?is)<(header|footer|nav)\b.*?</\1>", " ", text))
    got, why = extract(vis)
    return got, "visible", why


def crawl(src, links):
    s = requests.Session()
    s.headers["User-Agent"] = UA
    rps, c, ex, fails = {}, collections.Counter(), [], 0
    for n, (ean, u) in enumerate(links):
        h = "{0.scheme}://{0.netloc}".format(urlsplit(u))
        try:
            if h not in rps:
                r = s.get(h + "/robots.txt", timeout=30)
                if r.status_code in (401, 403, 429):
                    c["robots_%d" % r.status_code] += 1
                    break
                rp = urllib.robotparser.RobotFileParser()
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
                rps[h] = rp
            if not rps[h].can_fetch(UA, u):
                c["robots_disallow"] += 1
                continue
            r = s.get(u, timeout=40)
        except requests.RequestException:
            c["neterr"] += 1
            fails += 1
            if fails > 10:
                break
            continue
        time.sleep(1)
        if r.status_code in (403, 429) or "cf-challenge" in r.text[:5000]:
            c["blocked_%d" % r.status_code] += 1
            break
        if r.status_code != 200:
            c["http_%d" % r.status_code] += 1
            continue
        c["pages"] += 1
        got, kind, why = page_lists(r.text, src)
        # a VTEX address not ending in /p is a brand / search page: its list belongs to some other product
        if got and kind == "vtex_state" and not all(urlsplit(x).path.rstrip("/").endswith("/p") for x in (u, r.url)):
            got, why = None, "not_a_product_page"
        c[kind + ":" + why] += 1
        if got:
            c["CLEAN"] += 1
            with LOCK:
                FOUND[ean].append((got, src, kind))
            if len(ex) < 2:
                ex.append(f"  EX {kind} {u} :: {got[:170]} ~~ {got[-60:]}")
        if MODE == "apply" and n and n % 100 == 0:
            flush()
            print(f"... {src} {n}/{len(links)} clean {c['CLEAN']}", flush=True)
        if c["pages"] >= 300 and not c["CLEAN"]:
            break
    with LOCK:
        print(f"SOURCE {src}: {dict(c)}", flush=True)
        for e in ex:
            print(e, flush=True)


APPLIED = collections.Counter()
DB = threading.Lock()


def flush():
    if MODE != "apply":
        return
    with DB:
        with LOCK:
            items = list(FOUND.items())
            FOUND.clear()
        if not items:
            return
        with psycopg.connect(os.environ["DATABASE_URL"]) as con:
            for ean, c in items:
                c.sort(key=lambda x: len(x[0]), reverse=True)
                if any(similar(c[0][0], x[0]) < 0.6 for x in c[1:]):
                    continue
                ing, src, kind = c[0]
                old = con.execute("SELECT ingredients FROM cpdb.products WHERE ean=%s AND coalesce(ingredients,'')='' FOR UPDATE", (ean,)).fetchone()
                if old and con.execute("SELECT 1 FROM cpdb.ingredients_fill_log WHERE ean=%s AND source_key LIKE 'revert:%%' AND old_ingredients=%s LIMIT 1", (ean, ing)).fetchone():
                    continue                    # reverted once: never write the same value again
                if old:
                    con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,%s)",
                                (ean, old[0], ing, src, "page:" + kind))
                    con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s", (ing, ean))
                    APPLIED[src] += 1


# sites that refused us (lists in the database and ext/refused_hosts.txt, plus these) are never visited
ALSO_SKIP = {"mercadolibre.com.co", "pricesmart.com", "sumimascotas.com", "agrocampo.com.co", "todoaseo.com.co", "saludmarket.com.co",
             "farmaciatana.com", "krika.co", "zapatoca.com.co"}


def bare(host):
    host = host.lower().strip()
    return host[4:] if host.startswith("www.") else host


def skip_refused(rows, bad):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "refused_hosts.txt")
    with open(path, encoding="utf-8") as f:
        listed = [ln for ln in f if ln.strip() and not ln.startswith("#")]
    bad = {bare(h) for h in list(bad) + listed + list(ALSO_SKIP)}
    keep = [r for r in rows if not any(h == b or h.endswith("." + b) for h in [bare(urlsplit(r[2]).hostname or "")] for b in bad)]
    return keep, len(rows) - len(keep)


def main():
    only = sys.argv[2].split(",") if MODE == "apply" else None
    n = int(sys.argv[3] if MODE == "apply" and len(sys.argv) > 3 else (sys.argv[2] if MODE == "probe" else 100000))
    q = """WITH x AS (
      SELECT DISTINCT ON (l.source, l.link) l.source, l.ean, l.link
      FROM cpdb.listings l JOIN cpdb.products p ON p.ean=l.ean
      WHERE coalesce(p.ingredients,'')='' AND l.link LIKE 'http%%' AND coalesce(l.specs->>'matched_by','')=''
        AND l.source NOT IN ('off','obf','opf','opff','usda','dsld','web_found','ean_cdn','img_api')
        AND (%s::text[] IS NULL OR l.source = ANY(%s::text[]))
      ORDER BY l.source, l.link),
    y AS (SELECT *, row_number() OVER (PARTITION BY source ORDER BY md5(link)) rn, count(*) OVER (PARTITION BY source) tot FROM x)
    SELECT source, ean, link FROM y WHERE rn <= %s AND tot >= %s AND tot < %s ORDER BY source, rn"""
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        lo, hi = (1 if only else int(os.environ.get("LO", "50"))), (10 ** 9 if only else int(os.environ.get("HI", "1000000000")))
        rows = con.execute(q, (only, only, n, lo, hi)).fetchall()
        bad = {r[0] for r in con.execute("select host from cpdb.refused_hosts union select domain from cpdb.domain_registry where status='blocked'")}
    rows, left_out = skip_refused(rows, bad)
    print("pages left out (sites that refused us):", left_out, flush=True)
    by = collections.defaultdict(list)
    for s, e, l in rows:
        by[s].append((e, l))
    hosts = collections.defaultdict(list)
    for s, v in by.items():
        hosts[urlsplit(v[0][1]).netloc.replace("www.", "")].append((s, v))
    print("pages queued", len(rows), "hosts", len(hosts), flush=True)
    with ThreadPoolExecutor(24) as tp:
        list(tp.map(lambda g: [crawl(*x) for x in g], hosts.values()))
    flush()
    print("APPLIED", sum(APPLIED.values()), dict(APPLIED), flush=True)


if __name__ == "__main__":
    main()
