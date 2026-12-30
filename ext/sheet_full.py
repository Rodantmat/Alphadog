"""Full-size copies of the photos pointed at on the contact sheets (ext/data/sheet_picks.json: [{ean,name,brand,quantity,need,stores,urls}]), in reader batches.
Usage: python sheet_full.py <out> [per_batch]   Env: DATABASE_URL"""
import concurrent.futures as cf, json, os, sys

_a, sys.argv = sys.argv, [sys.argv[0], "x"]
import label_pack as lp  # noqa: E402
sys.argv = _a
from db_retry import Conn  # noqa: E402

out, per = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sheet_picks.json")))
con = Conn(); lp.ob.load_refused(con)


def one(p):
    r = []
    for u in p["urls"]:
        try: im = lp.get(u, p["ean"])
        except Exception: im = None
        if im is not None: r.append((u, im))
    return p, r


b = n = 0; L = []
with cf.ThreadPoolExecutor(16) as ex:
    for p, r in ex.map(one, P):
        if not r: continue
        d = f"{out}/{b:03d}"; os.makedirs(d, exist_ok=True); f = []
        for k, (u, im) in enumerate(r):
            fn = f"{len(L):02d}_{p['ean']}_{k}.jpg"; im.save(f"{d}/{fn}", quality=84); f.append([fn, u])
        L.append({**{k: v for k, v in p.items() if k != "urls"}, "files": f}); n += 1
        if len(L) == per: json.dump(L, open(d + "/list.json", "w"), ensure_ascii=False, indent=0); b += 1; L = []
if L: json.dump(L, open(f"{out}/{b:03d}/list.json", "w"), ensure_ascii=False, indent=0)
print("FULL products", n, "of", len(P), lp.OWN, flush=True)
