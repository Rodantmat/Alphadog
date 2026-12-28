"""Best sellers first: read every photo we hold a link to and never opened, for products still missing data, ordered by how many
stores sell them (2026-12-28: 9,109 second-or-later photos of 1,181 widely sold foods had never been read, because the main queue
ranks by photo site and takes 6 photos a product). Every size/address of one picture is read once, the largest copy.
Reader = PP-OCRv6 small (ocr_block) + nutri_parse2; same gates as ocr_second. Every printed row is kept.
Usage: python wide_reader.py <shard> <nshards> <max_products> [minutes] [--dry]   Env: DATABASE_URL, MIN_STORES (default 2)"""
import json, os, re, sys, time
import concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_second as o2  # noqa: E402  (reads the arguments)
from column_audit import conflicts
import ocr_batch as ob, ocr_block, psycopg  # noqa: E401,E402
from match_guards import bad_images  # noqa: E402

JUNK = re.compile(r"favicon|logo|banner|_menu|menu_|icon|placeholder|sin[-_]?imagen|no[-_]?image|loader|/sprite|whatsapp|payment|medios-de-pago|/og\.jpg|\.svg|\.gif", re.I)
LABEL = re.compile(r"ngredient|composici|nutricional|nutrition|calor[ií]|energ[ií]a|grasa|carbohid|prote[ií]na|\binci\b|contiene", re.I)

PICK = r"""
WITH w AS (
  SELECT p.ean, p.name, f.domain, p.ingredients IS NULL ni, cpdb.nut_missing(p.nutrition) nn, coalesce(ps.n_stores,0) st
  FROM cpdb.products p JOIN cpdb.product_flags f USING (ean) LEFT JOIN cpdb.price_summary ps USING (ean)
  WHERE f.domain IN ('food','pet','supplement','personal_care','cleaning') AND coalesce(ps.n_stores,0) >= %s
    AND (p.ingredients IS NULL OR (cpdb.nut_missing(p.nutrition) AND f.domain IN ('food','pet','supplement')))
    AND (hashtext(p.ean) & 2147483647) %% %s = %s)
SELECT w.ean, w.name, w.domain, w.ni, (w.nn AND w.domain IN ('food','pet','supplement')), w.st,
       array_agg(DISTINCT u.url) FILTER (WHERE r.ean IS NULL AND (u.ord > 1 OR l.source LIKE 'dl\_%%' OR l.source IN ('ean_cdn','img_api','img_search','web_found','off'))) fresh,
       array_agg(DISTINCT u.url) FILTER (WHERE r.ean IS NOT NULL) known
FROM w JOIN cpdb.listings l USING (ean) CROSS JOIN LATERAL unnest(l.images) WITH ORDINALITY u(url, ord)
LEFT JOIN cpdb.label_reads r ON r.ean = w.ean AND r.image_url = u.url
WHERE u.url IS NOT NULL
GROUP BY 1,2,3,4,5,6
HAVING count(*) FILTER (WHERE r.ean IS NULL AND (u.ord > 1 OR l.source LIKE 'dl\_%%' OR l.source IN ('ean_cdn','img_api','img_search','web_found','off'))) > 0
ORDER BY (w.domain = 'food') DESC, w.st DESC, md5(w.ean)
"""


# RESIZE=1: photos that were read as thumbnails or never opened because the shop's link is a template; now fetched at full size
RESIZE = os.environ.get("RESIZE") == "1"
SMALL = r"(\{|%7B)|/cdn/shop/.*_([0-9]{1,2}|[1-7][0-9]{2})x[0-9]{0,4}(_crop_[a-z]+)?(@[0-9]x)?(\.progressive)?\.[a-z]{3,4}|/cdn/shop/.*_(pico|icon|thumb|small|compact|medium|large|grande)\.[a-z]{3,4}|arquivos/ids/[0-9]+-[0-9]+-|wp-content/.*-[0-9]{2,3}x[0-9]{2,3}\."
PICK_SMALL = r"""
WITH w AS (
  SELECT p.ean, p.name, f.domain, p.ingredients IS NULL ni, cpdb.nut_missing(p.nutrition) nn, coalesce(ps.n_stores,0) st
  FROM cpdb.products p JOIN cpdb.product_flags f USING (ean) LEFT JOIN cpdb.price_summary ps USING (ean)
  WHERE f.domain IN ('food','pet','supplement','personal_care','cleaning')
    AND (p.ingredients IS NULL OR (cpdb.nut_missing(p.nutrition) AND f.domain IN ('food','pet','supplement')))
    AND (hashtext(p.ean) & 2147483647) %% %s = %s)
SELECT w.ean, w.name, w.domain, w.ni, (w.nn AND w.domain IN ('food','pet','supplement')), w.st,
       array_agg(r.image_url) FILTER (WHERE r.image_url ~* %s AND NOT r.result ? 'full'),
       array_agg(r.image_url) FILTER (WHERE (r.image_url !~* %s OR r.result ? 'full') AND NOT r.result ? 'error')
FROM w JOIN cpdb.label_reads r USING (ean)
GROUP BY 1,2,3,4,5,6 HAVING count(*) FILTER (WHERE r.image_url ~* %s AND NOT r.result ? 'full') > 0
ORDER BY (w.domain = 'food') DESC, w.st DESC, md5(w.ean)
"""


def canon(u):
    """One key for all sizes and addresses of a picture; and a rough size rank (bigger = better)."""
    p = re.sub(r"_(?:\{\w+\}|%7b\w+%7d)x?(?=[._])", "", re.sub(r"^https?:", "", u.split("?")[0].lower())).replace("//www.", "//").replace("vtexassets.com", "vteximg.com.br")
    size = 5000
    m = re.search(r"/ids/(\d+)(?:-(\d+)-(\d+))?/", p)
    if m:
        return p.split("/")[2] + "/ids/" + m.group(1), int(m.group(2) or 5000)
    m = re.search(r"[-_](\d{2,4})x(\d{0,4})(?:_crop_\w+)?(?:@(\d)x)?(?:\.progressive)?(?=\.\w+$)", p)
    if m:
        size = int(m.group(1)) * int(m.group(3) or 1); p = p.replace(m.group(0), "")
    m = re.search(r"_(pico|icon|thumb|small|compact|medium|large|grande)(?=\.\w+$)", p)
    if m:
        size = {"large": 480, "grande": 600, "medium": 240}.get(m.group(1), 100); p = p.replace(m.group(0), "")
    return p, size


def choose(fresh, known):
    done = {canon(u)[0] for u in known or []}
    best = {}
    for u in fresh or []:
        if JUNK.search(u) or not u.startswith("http"):
            continue
        k, s = canon(u)
        if k in done or (s < 350 and not RESIZE):
            continue
        if k not in best or s > best[k][0]:
            best[k] = (s, u)
    order = lambda u: (0 if re.search(r"nutri|tabla|ingred|label|etiqueta|reverso|back|posterior", u, re.I) else 1, u)
    return sorted((u for _, u in best.values()), key=order)[:14]


def work(job):
    ean, name, dom, ni, nn, urls = job
    out = []
    real_fetch, real_nut = ob.fetch, ocr_block.read_nutrition
    prints = []
    for u in urls:
        if time.time() > o2.DEADLINE or not (ni or nn):
            break
        res, ing, nut = {"reader": "wide"}, None, None
        try:
            b = real_fetch(u)
            a = None if b is None else ocr_block.decode(b)
            if a is None:
                res["error"] = "download"; res["why"] = ob.FETCH_WHY.get(u)
                if res["why"] in ("host_failing", "refused_host", "403", "429"):
                    continue                           # the shop was left alone: not read, stays in the queue
                out.append((u, res, None, None)); continue
            fp = o2.print_of(a)
            if any(int((f0 != fp).sum()) <= 3 and len(b) <= 1.25 * n for f0, n in prints):
                res.update(gate="same_picture"); out.append((u, res, None, None)); continue
            prints.append((fp, len(b)))
            r = real_nut(a)
            txt = r.get("lines") or ""
            res["ocr_text"] = " ".join(txt.replace("|", " ").split())[:4000]
            if not LABEL.search(txt) or len(txt) < 60:
                res.update(gate="no_label_text", label_visible=False); res["ocr_text"] = res["ocr_text"][:600]
                out.append((u, res, None, None)); continue
            if ob.barcode_mismatch(ean, res["ocr_text"]):
                res["barcode_mismatch"] = True; out.append((u, res, None, None)); continue
            ob.fetch, ocr_block.read_nutrition = (lambda _u, b=b: b), (lambda _a, r=r: dict(r))
            try:
                _, got = o2.read((ean, name, dom, ni, nn, [(u, bool(re.search(r"(?i)ngredi|composic|\binci\b", txt)), True)]))
            finally:
                ob.fetch, ocr_block.read_nutrition = real_fetch, real_nut
            if got:
                _, v, ing, nut = got[0]
                v.setdefault("lines", txt); res["v6"] = v
                ni = ni and not ing
                nn = nn and (not nut or ob.nut_missing(nut))
        except Exception as e:  # noqa: BLE001  never stop the batch
            res["error"] = str(e)[:200]
        out.append((u, res, ing, nut))
    return ean, out


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ob.load_refused(con)
    cur = con.cursor()
    cur.execute(ob.NUT_MISSING_SQL); ob.build_vocab(cur)
    if RESIZE:
        cur.execute(PICK_SMALL, (o2.NSH, o2.SHARD, SMALL, SMALL, SMALL))
    else:
        cur.execute(PICK, (int(os.environ.get("MIN_STORES", "2")), o2.NSH, o2.SHARD))
    rows = [(e, n, d, ni, nn, choose(fr, kn)) for e, n, d, ni, nn, st, fr, kn in cur.fetchall()]
    rows = [r for r in rows if r[5]][:o2.MAXP]
    bad = bad_images(cur, [(r[0], u) for r in rows for u in r[5]])
    rows = [(*r[:5], [u for u in r[5] if (r[0], u) not in bad and not ob.is_refused(u.split("/")[2])]) for r in rows]
    rows = [r for r in rows if r[5]]
    print(f"wide reader shard {o2.SHARD}/{o2.NSH}: {len(rows)} products, {sum(len(r[5]) for r in rows)} pictures", flush=True)
    st = dict(products=0, images=0, label=0, ing=0, nut=0, download=0); t0 = time.time()
    with ob.pool() as ex:
        for fut in cf.as_completed([ex.submit(work, r) for r in rows]):
            ean, out = fut.result()
            st["products"] += bool(out)
            for u, res, ing, nut in out:
                if nut and conflicts(nut["per_100"], (res.get("v6") or {}).get("lines") or ""):
                    nut = None                         # the label's own portion column says otherwise
                st["images"] += 1; st["label"] += "v6" in res; st["ing"] += bool(ing); st["nut"] += bool(nut); st["download"] += "error" in res
                if o2.DRY:
                    if ing or nut:
                        print("DRY", ean, u[:110], (ing or "")[:160], json.dumps(nut and nut["per_100"]), flush=True)
                    continue
                if ing or nut:
                    cur.execute("""UPDATE cpdb.products SET ingredients=coalesce(ingredients, %s),
                        nutrition=CASE WHEN nutrition IS NULL OR nutrition->>'quality' = 'suspect' OR (cpdb.nut_missing(nutrition) AND NOT cpdb.nut_missing(%s::jsonb)) THEN coalesce(%s::jsonb, nutrition)
                                       ELSE nutrition END, updated_at=now() WHERE ean=%s""",
                                (ing, *[json.dumps(nut, ensure_ascii=False) if nut else None] * 2, ean))
                cur.execute("INSERT INTO cpdb.label_reads (ean, image_url, model, result, read_at) VALUES (%s,%s,'ocr-v1',%s::jsonb,now()) " + ("ON CONFLICT (ean, image_url) DO UPDATE SET read_at=now(), result=(cpdb.label_reads.result - 'error' - 'gate' - 'why') || EXCLUDED.result" if RESIZE else "ON CONFLICT (ean, image_url) DO NOTHING"),
                            (ean, u, json.dumps({**res, **({"full": 1} if RESIZE and ("error" not in res or res.get("why") in ("400", "404", "410", "short")) else {})}, ensure_ascii=False).replace("\\u0000", "")))
            if st["products"] and st["products"] % 25 == 0:
                print(st, f"{time.time()-t0:.0f}s", flush=True)
    print("DONE", json.dumps(st), f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
