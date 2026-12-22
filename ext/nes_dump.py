"""Dump nutrition tables from nestlefamilynes.co /producto/* pages (robots allows; 1 req/s; stop on 403/429)."""
import re, json, time, html
import requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
sm = requests.get("https://www.nestlefamilynes.co/sitemap.xml", headers=H, timeout=40)
urls = sorted(set(re.findall(r"<loc>(https://www\.nestlefamilynes\.co/producto/[^<]+)</loc>", sm.text)))
print("NES_META " + json.dumps({"http": sm.status_code, "n": len(urls)}))
def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
for u in urls:
    time.sleep(1.0)
    r = requests.get(u, headers=H, timeout=40)
    if r.status_code in (403, 429):
        print("NES " + json.dumps({"stopped": r.status_code})); break
    if r.status_code != 200:
        print("NES " + json.dumps({"url": u, "http": r.status_code})); continue
    t = r.text
    title = clean(re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S).group(1)) if re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S) else ""
    heads = []
    rows = []
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        hd = [clean(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
        rs = []
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
            c = [clean(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(c) >= 2:
                rs.append(c[:3])
        if rs and any(re.search(r"Energ|Calor", x[0], re.I) for x in rs):
            heads, rows = hd, rs
            break
    print("NES " + json.dumps({"url": u, "title": title, "heads": heads, "rows": rows[:14]}, ensure_ascii=False))
print("NES_DONE")
