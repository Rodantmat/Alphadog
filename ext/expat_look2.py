"""Second look: does a shop abroad show barcode + ingredients on product pages? Usage: python expat_look2.py"""
import gzip, re, time, requests, robots_rules as RR
H = {"User-Agent": RR.UA, "Accept-Language": "es"}
def g(u): time.sleep(1); return requests.get(u, headers=H, timeout=40)
def look(d, urls):
    rp = RR.parse(g("https://" + d + "/robots.txt").text)
    for u in urls:
        if not RR.allowed(rp, u): print("L2 refused", u); continue
        r = g(u); h = r.text; t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", h))); m = re.search(r"(?i)ingredient[es]*|zutaten", t)
        print("L2", r.status_code, u, "ean", sorted(set(re.findall(r"(?<!\d)7\d{12}(?!\d)", h)))[:4], "|", t[m.start():m.start() + 260] if m else "no ingredients")
def sm(u):
    r = requests.get(u, headers=H, timeout=60); time.sleep(1); x = r.content
    try: x = gzip.decompress(x)
    except OSError: pass
    return re.findall(r"<loc>\s*([^<]+)", x.decode("utf8", "ignore"))
L = [u for u in sm("https://latinoshop.fr/sitemap.xml") if "/produit/" in u]; print("L2 latinoshop", len(L)); look("latinoshop.fr", L[5:60:18])
S = [u for u in sm("https://www.latinando.de/sitemap.xml")]; P = []
for s in S[:2]: P += sm(s)
print("L2 latinando", len(P)); look("www.latinando.de", ["https://www.latinando.de/de/ducales-kekse-noel-kolumbien"] + [u for u in P if "colomb" in u or "kolumb" in u][:3])
r = g("https://mundofoods.com/339-chocolatinas-colombianas"); A = sorted(set(re.findall(r'https://mundofoods\.com/[^"\']+/\d+-[^"\']+\.html', r.text))); print("L2 mundofoods", r.status_code, len(A)); look("mundofoods.com", A[:3])
for d in ("latinocravings.ca", "thelatinchoice.co.uk"):
    J = g(f"https://{d}/products.json?limit=250").json()["products"]; print("L2", d, len(J), "barcode", sum(bool(v.get("barcode") or re.fullmatch(r"\d{12,13}", v.get("sku") or "")) for p in J for v in p["variants"][:1]), "ingredients", sum(bool(re.search("(?i)ingredient", p["body_html"] or "")) for p in J))
