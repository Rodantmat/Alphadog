"""Analysis only: what maker pages carry that our listings do not."""
import os, re, time, requests, psycopg, robots_rules as rr
from site_reprobe import signals
from urllib.parse import urlsplit
S = requests.Session(); S.headers["User-Agent"] = rr.UA
with psycopg.connect(os.environ["DATABASE_URL"]) as c:
    for src in ("dl_resuelveconbimbo_com", "dl_gatorade_lat", "dl_nestle_contigo_co", "dl_alpina_com", "zenu", "dl_tosh_com_co", "dl_chocolatecorona_com", "dl_medicamentosplm_com_co", "dl_novaventa_com_co", "dl_soytendero_com", "colsubsidio_mercado", "mercacentro", "lavaquita", "megatiendas", "mercasur", "dl_monteverde_com_co", "dl_distrimarketsas_com", "belalcazar"):
        if src == "zenu": continue   # refused us
        L = [u for (u,) in c.execute("select distinct link from cpdb.listings where source=%s and link like 'http%%' order by 1 limit 4000", (src,)).fetchall()]
        L = L[:: max(1, len(L) // 7)][:7]; rp = None
        for u in L:
            b = "https://" + urlsplit(u).netloc
            if rp is None:
                r = S.get(b + "/robots.txt", timeout=30); rp = rr.parse(r.text if r.status_code == 200 else "")
            if not rr.allowed(rp, u): print("LOOK", src, "robots refuses", u); break
            time.sleep(1)
            try: x = S.get(u, timeout=40)
            except requests.RequestException as e: print("LOOK", src, "err"); continue
            if x.status_code in (403, 429): print("LOOK", src, x.status_code); break
            print("LOOK", src, x.status_code, u[:110], signals(x.text), flush=True)
