"""Analysis only: robots.txt, sitemaps and one product page of a few sites, to see why the probe called them dead."""
import re, requests, robots_rules as rr, json
S = requests.Session(); S.headers["User-Agent"] = rr.UA
P = {"https://tienda.makro.com.co": "/p/gomas-trululu-fresitas-100g-159284", "https://tomatelavida.com.co": "/gaseosas/pepsi-250ml", "https://fithub.com.co": "/p/mostaza-clasica-hacienda-gourmet-x-380-g",
     "https://pastaslamuneca.com": "/productos/lasagna", "https://colanta.com": "/productos/cuajada", "https://www.alqueria.com.co": "/productos/arequipe/arequipe", "https://novaventa.com": "/natilla-tradicional-maizena-x-300g-21364/p",
     "https://drogueriasunoa.com": "/products/ensure-advance-liquido-fresa-220-ml", "https://pyncompustar.com": "/producto/arroz-blanco-castellano-premium", "https://brinsaquimica.com.co": "/", "https://www.gourmet.com.co": "/productos/aceite-gourmet-vitaplus/",
     "https://colombina.com": "/co-es/product/detail/7702011070869/index.html", "https://www.farmatodo.com.co": "/producto/272650445-nepro-bp-nuitricion-especializada-liquido-vainilla-abbott-tarro-x-237-ml"}
for b, p in P.items():
    try:
        r = S.get(b + "/robots.txt", timeout=20); rp = rr.parse(r.text if r.status_code == 200 and "<html" not in r.text[:300].lower() else "")
        ok = rr.allowed(rp, b + p); print("LOOK", b, "robots", r.status_code, "allowed" if ok else "REFUSED", "maps", re.findall(r"(?i)sitemap:\s*(\S+)", r.text)[:4], flush=True)
        if not ok: continue
        for m in (re.findall(r"(?i)sitemap:\s*(\S+)", r.text)[:2] or [b + "/sitemap.xml"]):
            x = S.get(m, timeout=30); print("LOOK   map", m, x.status_code, len(x.content), re.findall(r"<loc>([^<]+)", x.text)[:5], x.text.count("<loc>"))
        x = S.get(b + p, timeout=30); t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x.text)
        i = re.search(r"(?i)ingredientes", x.text); j = re.search(r"(?i)ingredientes", t)
        print("LOOK   page", x.status_code, len(x.text), "raw", bool(i), "visible", bool(j), "ean", re.findall(r"\b77\d{11}\b", x.text)[:3], "| next" if "__NEXT_DATA__" in x.text else "", "| links", len(set(re.findall(r'href="(/[^"#?]{6,})"', x.text))))
        print("LOOK   text", re.sub(r"\s+", " ", (x.text[i.start():i.start() + 420] if i else t[:200])))
    except Exception as e: print("LOOK ERR", b, str(e)[:120])
