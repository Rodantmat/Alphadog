"""VTEX catalogs found by the dead-domain probe (2026-12-24), read with the public repo's crawler/vtex.py.
robots.txt must allow both catalog paths; unlike a plain vtex.py run, the first 403 or 429 ends that store.

  (cd <colombia-product-db checkout> && python ../ext/vtex_extra_job.py)
"""
import os, sys, urllib.robotparser

sys.path.insert(0, os.path.join(os.getcwd(), "crawler"))
import vtex

STORES = {"farmanorte": "https://www.farmanorte.com.co", "almafondo": "https://www.almafondo.co",
          "cutepets": "https://www.cutepets.com.co", "tiendamondelez": "https://www.tiendamondelez.com.co"}
vtex.KEEP += ["gato", "perro", "galleta", "postre"]   # pet and biscuit shops name their top branches this way


class Blocked(Exception):
    pass


raw_get = vtex.S.get


def guarded_get(*a, **k):
    r = raw_get(*a, **k)
    if r.status_code in (403, 429):
        raise Blocked(f"HTTP {r.status_code}")
    return r


vtex.S.get = guarded_get

for sid, base in STORES.items():
    try:
        rp = urllib.robotparser.RobotFileParser()
        r = vtex.S.get(base + "/robots.txt", timeout=40)
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        agents = (vtex.S.headers["User-Agent"], "ClaudeBot", "*")
        paths = ("/api/catalog_system/pub/category/tree/5", "/api/catalog_system/pub/products/search")
        if not all(rp.can_fetch(a, base + p) for a in agents for p in paths):
            print(f"[{sid}] skipped: robots.txt disallows"); continue
        sys.argv = ["vtex.py", sid, base, f"../out/{sid}.jsonl.gz"]
        vtex.main()
    except Blocked as e:
        print(f"[{sid}] stopped: {e}", flush=True)
    except (Exception, SystemExit) as e:
        print(f"[{sid}] failed: {type(e).__name__} {e}", flush=True)
