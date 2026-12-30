"""Fithub draws its product pages by script, so our plain crawler stored 5,000 pages with empty label fields (LEAKS L47).
The shop welcomes AI crawlers in robots.txt and publishes the page list. This opens each page like a browser and reads the text:
ingredient list and the full table (per 100 g / per portion). One page at a time per shard, about 1 page every 2 seconds.
  python ext/fithub_render.py <out.jsonl.gz> <shard>/<shards> [minutes]"""
import gzip, json, os, re, sys, time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
END_ING = re.compile(r"(?i)\n\s*(informaci[oó]n nutricional|tama[nñ]o de la porci[oó]n|opciones similares|preguntas y opiniones|modo de (uso|empleo|preparaci[oó]n)|descripci[oó]n|al[eé]rgenos|beneficios|encu[eé]ntranos)\b")


def read(text):
    """Visible text of one page -> name, ingredients, nutrition rows, price. None when the product is gone."""
    if "La página que buscas no se encuentra disponible" in text:
        return None
    body = re.split(r"\n\s*(?:Opciones similares|Preguntas y opiniones)", text)[0]
    ing = None
    m = re.search(r"(?:^|\n)\s*Ingredientes\s*:?\s*\n(.+)", body, re.S)
    if m:
        ing = " ".join(END_ING.split(m.group(1), maxsplit=1)[0].split()).strip() or None
    nut = None
    m = re.search(r"(?:^|\n)\s*Información nutricional\s*\n(.+)", body, re.S)
    if m:
        nut = "\n".join(x.strip() for x in m.group(1).splitlines() if x.strip())[:2500] or None
    return {"ingredients_text": ing, "nutrition_text": nut}


def main():
    import requests, robots_rules
    from playwright.sync_api import sync_playwright
    out = sys.argv[1]; i, n = map(int, sys.argv[2].split("/")); end = time.time() + 60 * float(sys.argv[3] if len(sys.argv) > 3 else 300)
    base = "https://fithub.com.co"; S = requests.Session(); S.headers["User-Agent"] = robots_rules.UA
    rp = robots_rules.parse(S.get(base + "/robots.txt", timeout=30).text)
    urls = list(dict.fromkeys(re.findall(r"<loc>([^<]+)", S.get(base + "/sitemaps/products.xml", timeout=60).text)))
    urls = [u for u in urls if robots_rules.allowed(rp, u)][i::n]; print("pages", len(urls), flush=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds"); c = {"seen": 0, "gone": 0, "ing": 0, "nut": 0, "fail": 0}
    with sync_playwright() as p, gzip.open(out, "wt", encoding="utf-8") as f:
        b = p.chromium.launch(); cx = b.new_context(user_agent=robots_rules.UA, service_workers="block"); pg = cx.new_page()
        pg.route(re.compile(r"\.(png|jpe?g|webp|gif|svg|woff2?|mp4)(\?|$)"), lambda r: r.abort())
        for u in urls:
            if time.time() > end:
                break
            t0 = time.time(); c["seen"] += 1
            try:
                r = pg.goto(u, wait_until="domcontentloaded", timeout=45000)
                if r and r.status in (403, 429):
                    print("refused, stopping"); break
                pg.wait_for_function("() => /Agregar|no se encuentra disponible|Agotado|Av[ií]same|Información nutricional/.test(document.body.innerText)", timeout=20000)
                pg.wait_for_timeout(500); t = pg.inner_text("body")
            except Exception:  # noqa: BLE001
                c["fail"] += 1; continue
            d = read(t)
            if d is None:
                c["gone"] += 1
            else:
                h1 = re.sub(r"\s*\|\s*Fithub.*$", "", pg.title() or ""); imgs = re.findall(r'(https://[^"\'\s]+?\.(?:png|jpe?g|webp))', pg.inner_html("main") if pg.query_selector("main") else "")
                pr = re.search(r"\$\s?([\d.]{4,9})\s*\n\s*Agregar", t)
                c["ing"] += bool(d["ingredients_text"]); c["nut"] += bool(d["nutrition_text"])
                f.write(json.dumps({"source": "fithub", "source_sku_id": u, "source_product_id": u, "ean": None, "name": h1, "brand": None, "categories": [], "link": u.rstrip("/"),
                                    "images": list(dict.fromkeys(imgs))[:6], "description": None, "specs": d, "measurement_unit": None, "unit_multiplier": None,
                                    "price_cop": float(pr.group(1).replace(".", "")) if pr else None, "seller": "fithub", "crawled_at": now}, ensure_ascii=False) + "\n"); f.flush()
            if c["seen"] % 100 == 0:
                print("FH", json.dumps(c), flush=True)
            time.sleep(max(0, 2 - (time.time() - t0)))
        b.close()
    print("FH done", json.dumps(c))


if __name__ == "__main__":
    main()
