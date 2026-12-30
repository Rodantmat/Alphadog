"""Makro Colombia (and any store on the same Instaleap web shop): the category pages the shop itself serves carry, for 50
products each, name, barcode, price, picture and the label text ("Componentes o ingredientes") as plain text.
The sitemap of the shop is empty, so the old probe called it dead (LEAKS L47). Walks categories, then searches our own
common product words. robots.txt honoured, 1 request a second, stops after 3 refusals.
  python ext/makro_crawl.py <source> <base_url> <out.jsonl.gz> [minutes] [words.txt]"""
import gzip, html as H, json, os, re, sys, time
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CAT = re.compile(r"(?:C[A-Z]_[\w]+)(?:/[\w]+)*$")


def flight(page):
    """The page data (React stream) as {id: text chunk} plus the joined stream."""
    s = "".join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', page))
    b, chunks, i = s.encode("utf-8", "surrogatepass"), {}, 0
    for m in re.finditer(rb"(?:^|\n|(?<=.))([0-9a-f]{1,4}):T([0-9a-f]+),", b):
        if m.start() < i:
            continue
        n = int(m.group(2), 16); chunks[m.group(1).decode()] = b[m.end():m.end() + n].decode("utf-8", "replace"); i = m.end() + n
    return s, chunks


def products(s, chunks):
    dec = json.JSONDecoder()
    for m in re.finditer(r'"product":(?=\{"name")', s):
        try:
            p, _ = dec.raw_decode(s, m.end())
        except ValueError:
            continue
        for k in ("description", "nutritionalDetails"):
            v = p.get(k)
            if isinstance(v, str) and re.fullmatch(r"\$[0-9a-f]{1,4}", v):
                p[k] = chunks.get(v[1:], "")
        yield p


def rows(desc):
    """Two-column table -> {heading: text}."""
    out = {}
    for a, b in re.findall(r"(?is)<tr>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", desc or ""):
        t = [" ".join(H.unescape(re.sub(r"<[^>]+>", " ", x)).split()) for x in (a, b)]
        if t[0] and t[1]:
            out[t[0]] = t[1]
    return out


def gtin(e):
    """Shops drop leading zeros; a code is kept only when its check digit agrees."""
    e = re.sub(r"\D", "", str(e or ""))
    if not 8 <= len(e) <= 14:
        return None
    for n in (8, 12, 13, 14):
        if n < len(e):
            continue
        z = e.zfill(n); d = [int(x) for x in z]
        if sum(x * (3 if i % 2 == 0 else 1) for i, x in enumerate(reversed(d[:-1]))) % 10 == -d[-1] % 10:
            return z
        if n == len(e):
            return None
    return None


def record(source, base, p, now):
    r = rows(p.get("description")); low = {k.lower(): v for k, v in r.items()}
    ing = next((v for k, v in low.items() if "ingrediente" in k), None)
    if ing and re.fullmatch(r"(?i)\W*(n/?a|no aplica|sin informaci[oó]n|ver empaque|no)\W*", ing):
        ing = None
    codes = [c for c in map(gtin, p.get("ean") or []) if c]
    nut = " ".join(H.unescape(re.sub(r"<[^>]+>", " ", p.get("nutritionalDetails") or "")).split()) or None
    price = p.get("price")
    return {"source": source, "source_sku_id": str(p.get("sku")), "source_product_id": str(p.get("sku")), "ean": codes[0] if len(set(codes)) == 1 else None,
            "name": p.get("name"), "brand": p.get("brand"), "categories": [c.get("name") for c in p.get("categories") or [] if c.get("name")],
            "link": f"{base}/p/{p.get('slug')}", "images": [u for u in p.get("photosUrl") or [] if u], "description": low.get("descripción"),
            "specs": {**r, "ingredients_text": ing, "nutrition_text": nut}, "measurement_unit": None, "unit_multiplier": None,
            "price_cop": price if isinstance(price, (int, float)) and price > 0 else None, "seller": source, "crawled_at": now}


def main():
    import requests, robots_rules
    source, base, out = sys.argv[1], sys.argv[2].rstrip("/"), sys.argv[3]
    end = time.time() + 60 * float(sys.argv[4] if len(sys.argv) > 4 else 120)
    words = [w.strip() for w in open(sys.argv[5], encoding="utf-8")] if len(sys.argv) > 5 else []
    S = requests.Session(); S.headers["User-Agent"] = robots_rules.UA
    r = S.get(base + "/robots.txt", timeout=30); rp = robots_rules.parse(r.text if r.status_code == 200 else "")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds"); seen, refused, pages = {}, 0, 0
    todo, done = ["/"], set()

    def read(path):
        nonlocal refused, pages
        if refused >= 3 or time.time() > end or not robots_rules.allowed(rp, base + path):
            return ""
        time.sleep(1)
        try:
            x = S.get(base + path, timeout=60)
        except requests.RequestException:
            return ""
        refused = refused + 1 if x.status_code in (403, 429) else 0; pages += 1
        return x.text if x.status_code == 200 else ""

    def take(path):
        s, ch = flight(read(path)); new = 0
        for p in products(s, ch):
            k = str(p.get("sku"))
            if k not in seen:
                seen[k] = record(source, base, p, now); new += 1
        for c in re.findall(r'"(?:slug|path|url|href)":"/?(?:ca/)?([^"]+)"', s):
            if CAT.search(c) and "/" in c and "/ca/" + c not in done and "/ca/" + c not in todo and not c.startswith("CP_"):
                todo.append("/ca/" + c)
        t = re.search(r'"totalProducts":(\d+)', s)
        return new, int(t.group(1)) if t else None

    while todo and refused < 3 and time.time() < end:
        c = todo.pop(0); done.add(c); new, _ = take(c)
        if pages % 25 == 0:
            print(f"[{source}] {pages} pages, {len(todo)} waiting, {len(seen)} products", flush=True)
    print(f"[{source}] categories done: {len(done)}, {len(seen)} products", flush=True)
    dull = 0
    for w in words:
        new, tot = take("/search?name=" + quote(w))
        if tot and tot > 50:   # more than a page holds: ask again with the brands seen under this word
            br = {v["brand"] for v in seen.values() if v["brand"] and w.lower() in (v["name"] or "").lower()}
            for b in sorted(br)[:25]:
                take("/search?name=" + quote(f"{w} {b}".lower()))
        dull = 0 if new else dull + 1
        if refused >= 3 or time.time() > end or dull >= 120:
            break
        if pages % 50 < 2:
            print(f"[{source}] word {w}: {pages} pages, {len(seen)} products", flush=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for v in seen.values():
            f.write(json.dumps(v, ensure_ascii=False) + "\n")
    print(json.dumps({"source": source, "pages": pages, "skus": len(seen), "with_ean": sum(bool(v["ean"]) for v in seen.values()),
                      "with_ingredients": sum(bool(v["specs"]["ingredients_text"]) for v in seen.values()),
                      "with_nutrition": sum(bool(v["specs"]["nutrition_text"]) for v in seen.values()), "refused": refused}))


if __name__ == "__main__":
    main()
