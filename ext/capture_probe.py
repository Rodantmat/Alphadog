"""Read-only probe: which store product PAGES publish a full ingredient list / nutrition table that we do not hold?
Samples products without ingredients per source, honours robots.txt, stops a host at 403/429/captcha, ~1 req/s per host.
  python ext/capture_probe.py <per_source> [source,source,...]     (DATABASE_URL). Writes nothing to the DB."""
import collections, os, re, sys, threading, time, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import psycopg, requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inci_parse import html_to_text
from listing_ingredients_job import extract

UA = "Mozilla/5.0 (compatible; colombia-product-db/1.0; +https://github.com/Rodantmat/colombia-product-db)"
N = int(sys.argv[1])
LOCK = threading.Lock()
RAW = os.environ.get("RAW") == "1"


def probe(src, links):
    s = requests.Session()
    s.headers["User-Agent"] = UA
    rps, c, ex, fails = {}, collections.Counter(), [], 0
    for ean, u in links:
        h = "{0.scheme}://{0.netloc}".format(urlsplit(u))
        try:
            if h not in rps:
                r = s.get(h + "/robots.txt", timeout=30)
                if r.status_code in (401, 403, 429):
                    c["robots_" + str(r.status_code)] += 1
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
            if fails > 3:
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
        if RAW and c["pages"] <= 3:
            seen = 0
            last = -2000
            for m in re.finditer(r"(?i)ingrediente|\bINCI\b", r.text):
                if m.start() - last < 1500:
                    continue
                last = m.start()
                ex.append(f"  RAW {u} :: " + re.sub(r"\s+", " ", r.text[max(0, m.start() - 120):m.start() + 420]))
                seen += 1
                if seen >= 3:
                    break
        vis = html_to_text(r.text)
        if re.search(r"(?im)ingredientes\s*:|^\s*ingredientes\s*$", vis):
            c["heading_visible"] += 1
        elif re.search(r"(?i)ingredientes?\b|\bINCI\b", r.text):
            c["word_only_in_scripts_or_prose"] += 1
        if re.search(r"(?i)(informaci[oó]n|tabla) nutricional", vis):
            c["nutrition_heading"] += 1
        got, why = extract(vis)
        c["why_" + why] += 1
        if got:
            c["CLEAN_LIST"] += 1
            if len(ex) < 2:
                ex.append(f"  EX {u} :: {got[:200]}")
        elif len(ex) < 3:
            m = re.search(r"(?i)ingredientes|informaci[oó]n nutricional", vis)
            if m:
                ex.append(f"  SNIP({why}) {u} :: " + re.sub(r"\s+", " / ", vis[max(0, m.start() - 40):m.start() + 260]))
    with LOCK:
        print(f"SOURCE {src}: {dict(c)}", flush=True)
        for e in ex:
            print(e, flush=True)


def main():
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    q = """WITH x AS (
      SELECT l.source, l.ean, l.link, row_number() OVER (PARTITION BY l.source ORDER BY md5(l.link)) rn, count(*) OVER (PARTITION BY l.source) tot
      FROM cpdb.listings l JOIN cpdb.products p ON p.ean=l.ean
      WHERE coalesce(p.ingredients,'')='' AND l.link LIKE 'http%%' AND l.source NOT IN ('off','obf','opf','opff','usda','dsld','web_found','ean_cdn','img_api'))
      SELECT source, ean, link FROM x WHERE rn <= %s AND tot >= 300 AND (%s::text[] IS NULL OR source = ANY(%s::text[])) ORDER BY source"""
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        rows = con.execute(q, (N, only, only)).fetchall()
    by = collections.defaultdict(list)
    for s, e, l in rows:
        by[s].append((e, l))
    # sources sharing a host are probed one after another
    hosts = collections.defaultdict(list)
    for s, v in by.items():
        hosts[urlsplit(v[0][1]).netloc.replace("www.", "")].append((s, v))
    with ThreadPoolExecutor(16) as tp:
        list(tp.map(lambda g: [probe(*x) for x in g], hosts.values()))


main()
