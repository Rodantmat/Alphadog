"""Analysis only: makers of the best sellers with a gap. For each site: robots, sitemap, 14 product-like pages, share with label text or a table picture."""
import re, time, random, requests, collections, robots_rules as rr
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, unquote
vis = lambda h: re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", h))
C = """alpina.com www.alpina.com.co colombina.com www.colombina.com laconstanciacolombina.com www.alimentosdoria.com alimentosdoria.com www.pastasdoria.com monticello.com.co pastascomarrico.com pastaslamuneca.com hazdeoros.com yupi.com.co superricas.com
www.superricas.com.co bary.com.co www.bary.com.co salsasbary.com lacoruna.com.co elrey.com.co condimentoselrey.com www.elrey.com.co comapan.com.co www.comapan.com.co toning.com.co www.toning.com.co laespecial.com.co manitoba.com.co www.manitoba.co levapan.com incauca.com cremhelado.com.co
heladospopsy.com www.heladospopsy.com bucanero.com.co pollosbucanero.com vitamar.com.co www.vitamar.co frutinal.co hatsu.co don-maiz.com donmaiz.com.co arrozdiana.com www.arrozdiana.com arrozroa.com.co www.arrozroa.com fruco.com.co www.fruco.com.co servipan.com.co www.badiaspices.com
abbottnutrition.com.co www.similac.com.co www.enfabebe.com.co casaluker.com www.casaluker.com lukerchocolate.com www.triguisar.com triguisar.com www.zafran.com.co zafran.com.co aderezos.com.co www.aderezossas.com aldor.com.co www.aldor.com.co supercoco.com.co www.italo.com.co dulcesdelvalle.com
www.sary.com.co sarycolombia.com respin.com.co www.lasantamaria.com.co santamariabakery.com www.bimbocolombia.com www.quala.com.co sellorojo.com.co cafesellorojo.com www.aguilaroja.com.co cafeaguilaroja.com juanvaldez.com granfundacion.com www.kikes.com.co huevoskikes.com sanfernando.com.co www.pollosavicampo.com
lafazenda.com.co www.cooratiendas.com freskaleche.com.co www.freskaleche.com.co lechesandina.com www.celema.com.co colacteos.com www.colacteos.com coolechera.com www.coolechera.com lacteosbetania.com delvecchio.com.co www.delvecchio.co proleche.com parmalat.com.co www.parmalat.com.co""".split()
def one(d):
    T = requests.Session(); T.headers["User-Agent"] = rr.UA
    def g(u): time.sleep(1); return T.get(u, timeout=25)
    b = "https://" + d
    try:
        q = g(b + "/robots.txt"); rp = rr.parse(q.text if q.status_code == 200 and "<html" not in q.text[:400].lower() else "")
        h = g(b + "/")
        if h.status_code != 200: return print("LOOK", d, "home", h.status_code, flush=True)
        maps = re.findall(r"(?i)sitemap:\s*(\S+)", q.text)[:4] or [b + "/sitemap.xml", b + "/sitemap_index.xml"]; L = []; seen = set()
        while maps and len(seen) < 14:
            m = maps.pop(0)
            if m in seen: continue
            seen.add(m)
            try: x = g(m)
            except Exception: continue
            u = [v.replace("&amp;", "&") for v in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?([^<\]\s]+)", x.text)]
            subs = [v for v in u if v.split("?")[0].endswith((".xml", ".gz"))]; maps += sorted(subs, key=lambda v: "product" not in v)[:8]; L += [v for v in u if v not in subs]
        if not L: L = [urljoin(h.url, v) for v in set(re.findall(r'href=["\']([^"\'#?]+)', h.text)) if urlsplit(urljoin(h.url, v)).netloc == urlsplit(h.url).netloc]
        P = [v for v in L if re.search(r"(?i)/product|/p$|/tienda/|/marca|/portafolio", v)] or L; dirs = collections.Counter(urlsplit(v).path.split("/")[1] if "/" in urlsplit(v).path else "" for v in L).most_common(5)
        random.seed(5); S = random.sample(P, min(14, len(P))); ing = nut = pic = 0; ex = ""; px = ""
        for u in S:
            if not rr.allowed(rp, u): continue
            try: x = g(u)
            except Exception: continue
            if x.status_code in (403, 429): ex = "BLOCK %d" % x.status_code; break
            t = vis(x.text); m = re.search(r"(?i)ingredientes?\s*:?\s", t); ing += bool(m and t[m.end():m.end() + 250].count(",") >= 3); nut += bool(re.search(r"(?i)(calor[ií]as|energ[ií]a).{0,120}(grasa|prote)", t))
            p = re.findall(r'(?i)["\'(]([^"\'()\s]*(?:tabla|nutri|ingredientes)[^"\'()\s]*\.(?:jpe?g|png|webp|pdf))', x.text); pic += bool(p); px = px or (p[0][:110] if p else "")
            if m and not ex: ex = u + " >> " + t[m.start():m.start() + 130]
        print("LOOK", d, h.url, "urls", len(L), "prod-like", len(P), dirs, "| read", len(S), "ing", ing, "nut", nut, "pic", pic, px, "|", ex[:330] or S[:2], flush=True)
    except Exception as e: print("LOOK", d, "ERR", type(e).__name__, flush=True)
with ThreadPoolExecutor(20) as ex: list(ex.map(one, C))
