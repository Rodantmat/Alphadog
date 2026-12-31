"""One look at jotajotafoods.com (importer of Colombian food in Spain): product feed fields, data-sheet links. Usage: python jj_look.py"""
import json, re, time, requests, collections
import robots_rules as RR
H = {"User-Agent": RR.UA}; B = "https://jotajotafoods.com"
rp = RR.parse(requests.get(B + "/robots.txt", headers=H, timeout=30).text)
print("LOOK allowed", {u: RR.allowed(rp, B + u) for u in ("/producto/x/", "/wp-json/wc/store/v1/products", "/wp-content/uploads/2023/01/x.pdf")})
r = requests.get(B + "/wp-json/wc/store/v1/products?per_page=100&page=1&search=colombia", headers=H, timeout=60); print("LOOK total", r.headers.get("x-wp-total"), r.status_code)
L = r.json(); time.sleep(1)
for p in L[:3]: print("LOOK", json.dumps({k: p.get(k) for k in ("name", "sku", "permalink", "short_description", "description", "attributes", "brands")}, ensure_ascii=False)[:900])
print("LOOK skus", [p["sku"] for p in L[:25]])
for u in ("/producto/cafe-molido-sello-rojo-250-gr/", L[0]["permalink"].replace(B, "")):
    h = requests.get(B + u, headers=H, timeout=40).text; time.sleep(1)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", h)))
    print("LOOK page", u, "pdf", sorted(set(re.findall(r'https?://[^"\']+\.pdf', h)))[:4], "ean", re.findall(r"(?<!\d)7\d{12}(?!\d)", h)[:5]); i = t.lower().find("ingredientes"); print("LOOK text", t[max(0, i - 200):i + 700])
r = requests.get(B + "/wp-json/wp/v2/media?per_page=100&mime_type=application/pdf", headers=H, timeout=60); print("LOOK media", r.status_code, r.headers.get("x-wp-total"), [m["source_url"] for m in r.json()][:6] if r.status_code == 200 else r.text[:100])
