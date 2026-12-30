"""Analysis only: what a Makro list page already carries, and what a rendered Fithub page shows."""
import re, requests, time, json, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA
g = lambda u: (time.sleep(1), S.get(u, timeout=40))[1]
h = g("https://tienda.makro.com.co/ca/mercado-y-alimentos/despensa/CP_01/CP_01_02").text.replace('\\"', '"')
i = h.find('"ean":['); print("LOOK n ean", len(set(re.findall(r'"ean":\["(\d+)', h)))); print("LOOK ctx", h[max(0, i - 1500):i + 700].replace("\n", " "))
print("LOOK desc", len(re.findall("omponentes o ingredientes", h)))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(user_agent=rr.UA); pg = c.new_page()
    for u in ("mostaza-clasica-hacienda-gourmet-x-380-g", "waffle-tradicional-bakers-x-216-g", "cereal-de-vainilla-malu-pops-x-210-g"):
        try:
            pg.goto("https://fithub.com.co/p/" + u + "/", wait_until="networkidle", timeout=45000); t = pg.inner_text("body"); q = pg.content()
            print("LOOK FH", u, len(t), "ean", re.findall(r"\b77\d{11}\b", q)[:3], re.sub(r"\s+", " ", t)[:3000])
        except Exception as e: print("LOOK FH ERR", u, str(e)[:200])
        time.sleep(1)
