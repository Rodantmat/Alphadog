import re, json, time
import requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
for s in ["salsa-agridulce-el-fortin-x-165-g", "pan-brioche"]:
    time.sleep(1.0)
    r = requests.get("https://fithub.com.co/p/" + s, headers={"User-Agent": UA}, timeout=40)
    t = r.text
    print("DIAG " + json.dumps({"slug": s, "http": r.status_code, "len": len(t), "ctype": r.headers.get("content-type"), "final": r.url}))
    print("DIAG_HEAD " + json.dumps(t[:600]))
    print("DIAG_SCRIPTS " + json.dumps(re.findall(r'<script[^>]*src="([^"]+)"', t)[:12]))
    print("DIAG_LD " + json.dumps([x[:400] for x in re.findall(r'(?is)<script[^>]*application/(?:ld\+)?json[^>]*>(.*?)</script>', t)][:3]))
    print("DIAG_KW " + json.dumps({k: (k.lower() in t.lower()) for k in ["ingredientes", "nutricional", "__NEXT_DATA__", "gtin", "ean", "sku"]}))
