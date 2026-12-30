"""Fetches the table pictures named in ext/data/maker_pics.json (maker's own site, robots.txt first) for a careful reader.   python ext/maker_pics.py <out_dir>"""
import io, json, os, sys, time
from urllib.parse import urlsplit

import requests
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import robots_rules as rr  # noqa: E402

out = sys.argv[1]; os.makedirs(out, exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = rr.UA; RP = {}; L = []
for i, o in enumerate(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "maker_pics.json")))):
    f = []
    for k, u in enumerate(o["pics"]):
        h = urlsplit(u).netloc
        if h not in RP:
            r = S.get(f"https://{h}/robots.txt", timeout=30); RP[h] = rr.parse(r.text if r.status_code == 200 and "<html" not in r.text[:400].lower() else "")
        if not rr.allowed(RP[h], u): print("MKP robots", u); continue
        time.sleep(1)
        try: r = S.get(u, timeout=60)
        except Exception as e: print("MKP", type(e).__name__, u); continue
        if r.status_code != 200: print("MKP", r.status_code, u); continue
        try: im = Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception as e: print("MKP not a picture", type(e).__name__, r.headers.get("content-type"), len(r.content), r.content[:24], u); continue
        im.thumbnail((1600, 1600)); n = f"m{i:03d}_{k}.jpg"; im.save(os.path.join(out, n), quality=90); f.append([n, u])
    L.append({**o, "files": f})
json.dump(L, open(os.path.join(out, "list.json"), "w"), ensure_ascii=False); print("MKP pictures", sum(len(x["files"]) for x in L))
