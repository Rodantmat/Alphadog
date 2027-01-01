"""Autonomous discovery loop - copies what works when Claude finds labels by hand, and repeats it forever.

What the manual searches showed: label photos and data come from (1) store/brand pages with schema.org Product data and
image galleries (several angles, often the back), (2) manufacturer nutrition sites, (3) image URLs named by barcode.
Every search reveals new domains; every domain covers thousands of products. So this job:

  A. LEARN DOMAINS  - collects hosts from cpdb.found_domains (Gemini finder), from page links / image hosts of the
                      web_found and img_search listings, and from ext/seed_domains.txt -> cpdb.domain_registry.
  B. PROBE          - new domains: robots.txt + sitemap + 6 sample pages (sitemap_probe.py). Score barcode / JSON-LD /
                      nutrition / ingredients / gallery. Learns the product-URL pattern. Status crawl | dead | blocked.
  C. CRAWL          - domains marked crawl and not crawled for 14 days: full sitemap crawl with page_crawl.py (gallery
                      images, barcode, ingredients and nutrition text), several domains in parallel, each ~1 req/s.
  D. LEARN TEMPLATES- any image URL that contains its own product barcode becomes a template (barcode -> {ean});
                      ean_image_probe.py then tries every template for every product still missing data.

Usage: python discovery_loop.py <out_dir> [max_probe=40] [max_crawl=8] [pages_per_domain=6000]
"""
import gzip, os, re, shutil, sys, json, subprocess, tempfile, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import psycopg  # noqa: F401
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_retry import Conn  # noqa: E402
from store_gate import foreign_address, judge  # noqa: E402

OUT = sys.argv[1]
MAX_PROBE = int(sys.argv[2]) if len(sys.argv) > 2 else 40
MAX_CRAWL = int(sys.argv[3]) if len(sys.argv) > 3 else 8
PAGES = int(sys.argv[4]) if len(sys.argv) > 4 else 6000
HERE = os.path.dirname(os.path.abspath(__file__))
# never crawled: terms forbid it, they block bots, or they are not product sources
DENY = re.compile(r"sex-?shop|lovestore|erotic|juguetesex|placer|rappi|mercadolibre|mlstatic|amazon|facebook|instagram|tiktok|youtube|pinterest|twitter|(?:^|[/.])x\.com(?![.\w])|google|gstatic|"
                  r"googleapis|(?:^|[/.])bing\.com|wikipedia|fitia|farmatodo|drogueriasanjorge|incibeauty|openfoodfacts|vtexassets|vteximg|"
                  r"cloudfront|shopify\.com|wp\.com|uber\.com|walmartimages|cdn\.|lookaside|reddit|scribd|pdfcoffee|exito\.com|"
                  r"carulla\.com|zapatoca|comapan|pidecolanta|netsuite\.com", re.I)

con = Conn()
q = con.execute
q("""CREATE TABLE IF NOT EXISTS cpdb.domain_registry (domain text PRIMARY KEY, status text DEFAULT 'new', origin text,
     url_rx text, score int, sitemap_urls int, last_probed timestamptz, last_crawled timestamptz, note text,
     first_seen timestamptz DEFAULT now())""")
q("""CREATE TABLE IF NOT EXISTS cpdb.ean_url_templates (template text PRIMARY KEY, host text, hits int, learned_at timestamptz DEFAULT now())""")


def host(u):
    h = (urlparse(u).netloc or "").lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


# ---------- A. learn domains ----------
cand = Counter()
for (d, n) in q("select domain, hits from cpdb.found_domains").fetchall():
    cand[host("https://" + d) if "//" not in d else host(d)] += n or 1
for (u,) in q("""select coalesce(link, '') from cpdb.listings where source in ('web_found','img_search') and link is not null""").fetchall():
    cand[host(u)] += 1
for (u,) in q("""select img from cpdb.listings, unnest(images) img where source in ('web_found','img_search')""").fetchall():
    cand[host(u)] += 1
seed = os.path.join(HERE, "seed_domains.txt")
if os.path.exists(seed):
    for l in open(seed):
        if l.strip() and not l.startswith("#"):
            cand[host("https://" + l.strip())] += 5
known = {d for (d,) in q("select domain from cpdb.domain_registry").fetchall()}
new = [d for d, _ in cand.most_common() if d and "." in d and not DENY.search(d) and d not in known]
for d in new:
    q("insert into cpdb.domain_registry (domain, origin) values (%s, 'learned') on conflict do nothing", (d,))
print(json.dumps({"learned_new_domains": len(new)}), flush=True)

# ---------- B. probe ----------
q("update cpdb.domain_registry set status='new' where status='probing' and last_probed < now() - interval '4 hours'")   # a run that died
# atomic claim, so many parallel runs never probe the same domain
todo = [d for (d,) in q("""update cpdb.domain_registry set status='probing', last_probed=now() where domain in
    (select domain from cpdb.domain_registry where status='new' order by first_seen limit %s for update skip locked) returning domain""", (MAX_PROBE,)).fetchall()]
if todo:
    lst = os.path.join(OUT, "_probe_list.txt"); open(lst, "w").write("\n".join(todo))
    res_file = os.path.join(OUT, "_probe_res.json")
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "sitemap_probe.py"), lst, res_file], timeout=2 * 3600)
    except subprocess.TimeoutExpired:
        print("probe time-out: sites not reached go back to the queue", flush=True)
    res = json.load(open(res_file)) if os.path.exists(res_file) else []
    for r in res:
        good = [x for x in r.get("sample", []) if x.get("jsonld") or x.get("gtin") or x.get("nutri") or x.get("ingr")]
        rx = "."
        paths = [urlparse(x["url"]).path for x in good]
        if paths and all(p.rstrip("/").endswith("/p") for p in paths):
            rx = r"/p/?$"
        elif paths:
            segs = Counter("/" + p.strip("/").split("/")[0] + "/" for p in paths if p.strip("/").count("/") >= 1)
            if segs and segs.most_common(1)[0][1] >= max(2, len(paths) // 2):
                rx = re.escape(segs.most_common(1)[0][0])
        gt = sum(bool(x.get("gtin")) for x in r.get("sample", []))
        status = "blocked" if r.get("ai_block") else ("crawl" if (gt >= 1 or len(good) >= 2) and r.get("sitemap_urls", 0) > 0 else "dead")
        q("""update cpdb.domain_registry set status=%s, url_rx=%s, score=%s, sitemap_urls=%s, last_probed=now(), note=%s where domain=%s""",
          (status, rx, r.get("score"), r.get("sitemap_urls"), f"gtin_in_sample={gt} good={len(good)}", r["domain"]))
    for d in set(todo) - {r["domain"] for r in res}:
        q("update cpdb.domain_registry set status='new' where domain=%s", (d,))
print(json.dumps({"probed": len(todo)}), flush=True)

# ---------- C. crawl ----------
due = q("""update cpdb.domain_registry set last_crawled=now() where domain in
           (select domain from cpdb.domain_registry where status='crawl'
            and (last_crawled is null or last_crawled < now() - interval '14 days')
            -- Colombian sites first: a foreign site keeps only barcodes already known, so it adds very little
            order by (domain ~ '(\\.co$|colombia|bogota|medellin|antioquia|paisa)') desc,
              -- food first (2026-12-28: the first 250 new stores were mostly cosmetics; foods grew by only 650)
              (domain ~ '(merca|market|super|abarrot|aliment|food|organic|natural|cafe|coffee|panad|pan[^a-z]|ques|lacte|carn|viver|salud|fit|nutri|distribu|granj|huevo|snack|dulce|choco|cacao|miel|aceite|granos|semilla|especia|condiment|bebida|jugo|agua|vegan|gluten|cocina|despensa|tienda|galle|arepa|fruta|verdura|campo|gourmet|delic)') desc,
              score desc nulls last limit %s for update skip locked)
           returning domain, coalesce(url_rx,'.')""", (MAX_CRAWL,)).fetchall()


KNOWN = {e for (e,) in q("select ean from cpdb.products").fetchall()} if due else set()
for d, _ in due:   # claim first, so a parallel discovery run never crawls the same site twice
    q("update cpdb.domain_registry set last_crawled=now() where domain=%s", (d,))


def whole_lines(f):
    """Rows of a crawl file; a file cut short (time limit, killed writer) keeps every complete row and is rewritten whole."""
    recs, broken = [], False
    try:
        with gzip.open(f, "rt", encoding="utf-8") as g:
            for l in g:
                try:
                    recs.append(json.loads(l))
                except ValueError:
                    broken = True
    except (EOFError, OSError):
        broken = True
    if broken:
        with gzip.open(f, "wt", encoding="utf-8") as g:
            g.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
        print("cut file repaired", f, len(recs), "rows kept", flush=True)
    return recs


def crawl(d, rx):
    sid = "dl_" + re.sub(r"[^a-z0-9]+", "_", d)[:40]
    # 2026-12-29: a run cut by the time limit uploads its raw files; a foreign shop's file must not be there before it is filtered
    raw_dir = tempfile.mkdtemp() if foreign_address(d) else OUT
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "page_crawl.py"), sid, d, rx, os.path.join(raw_dir, sid + ".jsonl.gz"), str(PAGES)],
                       timeout=float(os.environ.get("CRAWL_SECONDS", "15000")))
    except subprocess.TimeoutExpired:
        print("crawl timeout", d, flush=True)
    f = os.path.join(raw_dir, sid + ".jsonl.gz")
    if not os.path.exists(f):
        return
    recs = whole_lines(f)
    verdict, keep, note = judge(d, recs, KNOWN)
    if verdict in ("adult", "weapon"):                     # out of scope for a family app: never loaded
        os.remove(f); q("update cpdb.domain_registry set status='blocked', note=%s where domain=%s", (note, d))
        print("not loaded", d, note, flush=True); return
    if verdict != "ok":
        with gzip.open(f, "wt", encoding="utf-8") as g:
            g.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in keep)
        q("update cpdb.domain_registry set note=%s where domain=%s", (note, d))
        print("gate", d, note, flush=True)
    if raw_dir != OUT:
        shutil.move(f, os.path.join(OUT, sid + ".jsonl.gz"))


if due:
    with ThreadPoolExecutor(len(due)) as ex:
        def safe(t):                                       # one shop's broken file or odd page must not lose the other 34 stores (2026-12-28: three runs lost)
            try:
                crawl(*t)
            except Exception as e:  # noqa: BLE001
                print("STORE FAILED", t[0], type(e).__name__, str(e)[:160], flush=True)
                # a shop that could not be checked is never loaded; it is crawled again in the next run
                bad = os.path.join(OUT, "dl_" + re.sub(r"[^a-z0-9]+", "_", t[0])[:40] + ".jsonl.gz")
                if os.path.exists(bad):
                    os.remove(bad)
                q("update cpdb.domain_registry set last_crawled=null, note=%s where domain=%s", (f"gate failed: {type(e).__name__}", t[0]))
        list(ex.map(safe, due))
print(json.dumps({"crawled": [d for d, _ in due]}), flush=True)

# ---------- D. learn barcode-named image templates ----------
rows = q("""select l.ean, img from cpdb.listings l, unnest(l.images) img
            where l.ean ~ '^\\d{8,14}$' and strpos(img, l.ean) > 0""").fetchall()
tpl = Counter()
for ean, u in rows:
    u = u.split("?")[0]
    if DENY.search(host(u)) and "googleapis" not in u:
        continue
    t = u.replace(ean, "{ean}", 1)
    t = re.sub(r"-(\d)\.(png|jpe?g|webp)$", r"-{n}.\2", t)   # numbered angles -> {n}
    tpl[t] += 1
n = 0
for t, c in tpl.items():
    if c >= 5 and t.count("{ean}") == 1:
        q("""insert into cpdb.ean_url_templates (template, host, hits) values (%s, %s, %s)
             on conflict (template) do update set hits = excluded.hits""", (t, host(t.replace("{ean}", "0").replace("{n}", "1")), c)); n += 1
print(json.dumps({"templates": n}), flush=True)

