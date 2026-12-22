"""Dump title, ingredients and nutrition lines from fithub.com.co product pages (robots allows; 1 req/s; stop on 403/429)."""
import re, json, time, html
import requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
H = {"User-Agent": UA}
SLUGS = """aceite-de-oliva-colavita-extra-virgen-colavita-x-750-ml,achiras-con-bocadillo-naruna-foods-x-75-g,alimento-de-perro-con-carne-dogourmet-x-1000-g,alimento-humedo-para-gatitos-whiskas-atun-x-85-g,alimento-humedo-para-perro-pedigree-cachorro-pollo-x-100-g,almendras-enteras-members-selection-x-907-g,arandanos-con-chocolate-frukizz-x-140-g,arepa-de-arroz-integral-con-almendras-moltovida-x-5-uds,arepa-de-maiz-con-semillas-de-chia-sary-x-350-g,avena-en-hojuelas-paranice-x-1000-g,banano-con-chocolate-frukizz-x-140-g,barra-de-frutas-con-banano-y-cacao-zubu-x-30-g,barra-de-frutas-de-datiles-con-almendras-zubu-x-30-g,bebida-de-coco-con-probioticos-mils-x-270-ml,bebida-hidratante-de-fresa-kiwi-sin-azucar-gatorade-x-500-ml,blondie-macadamia-blanco-bites-by-milahs-x-70-g,butifarra-especial-la-parisienne-x-500-g,cafe-juan-valdez-liofilizado-dulce-de-leche-x-95-g,cafe-juan-valdez-molido-huila-x-283-g,cafe-juan-valdez-molido-organico-x-283-g,cereal-de-manzana-y-canela-x-amira-x-360-g,cereal-musli-y-frutas-quinoa-club-x-130-g,champinones-tajados-metoo-280g,chocolate-blanco-con-maracuya-magia-negra-x-60-g,crema-del-huerto-foody-x-300-g,ensalada-baby-leaf-pet-fruttivos-x-150-g,ensure-advance-botella-x-237-ml,fresa-con-chocolate-frukizz-x-140-g,fresa-extra-xilema-x-500g,galleta-de-macadamia-mivassi-x-70-g,galletas-triple-zero-de-arandanos-santiveri-x-205-g,galletas-triple-zero-y-nibs-de-cacao-santiveri-x-210-g,harina-de-almendra-paranice-x-250-g,lenteja-roja-granipack-x-500-g,maranon-natural-kju-x-100-g,masa-pandeyuca-porcionada-pavaarte-x-500-g,miel-pura-la-cumbre-x-180-ml,miel-pura-la-cumbre-x-270-ml,mini-cake-de-chocolate-atalu-x-160-g,mogollas-sagu-arequipe-damar-snacks-300g,pan-con-harina-de-arroz-con-semillas-amapola-damar-snacks-400g,pan-de-arroz-tajado-en-molde-reborn-x-500-g,pan-integral-con-inulina-philippe-x-400-g,pan-tajado-de-arroz-vida-sana-x-400-g,pan-tajado-de-quinoa-vida-sana-x-400-g,pasta-fusilli-sagu-quinoa-mauka-x-227-g,pasta-spaguetti-sagu-quinoa-mauka-x-227-g,pate-larga-vida-la-parisienne-x-120-g,platano-extra-verde-fruttivos-x-1-g,pure-de-tomate-passata-colavita-x-680-g,sachet-isolate-gourmet-vitanas-x-1-uds,salsa-agridulce-el-fortin-x-165-g,salsa-al-curry-el-fortin-x-165-g,salsa-para-aves-el-fortin-x-165-g,salsa-soya-oriental-el-fortin-x-165-g,salsa-tabasco-sweet-and-spicy-tabasco-x-60-ml,te-blanco-mangostino-tetra-pack-hatsu-x-200-ml,te-hatsu-con-te-rojo-y-sabor-a-frutos-rojos-hatsu-x-400-ml,tocineta-ahumada-la-parisienne-x-150-g,tocineta-catalan-x-250-g,tomate-rose-fruttivos-x-500-g,vinagre-de-cidra-con-yacon-yayote-x-500ml,waffles-de-pandeyuca-mariapilera-x-500-g,wafle-de-pandeyuca-tradicional-pavaarte-x-240-g,whey-pure-vainilla-smart-nutrition-x-2-l,yogurt-finesse-natural-con-cereal-alpina-x-170-g,yogurt-griego-entero-con-chocolate-dejamu-x-1000-g,yucas-chips-marchello-s-x-120-g,zanahoria-baby-x-250-g""".split(",")
print("FIT_META " + json.dumps({"n": len(SLUGS)}))
def lines(t):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?i)</?(div|p|h[1-6]|li|tr|td|th|span|br|section|ul|table)[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return [re.sub(r"\s+", " ", x).strip() for x in t.split("\n") if x.strip()]
for s in SLUGS:
    time.sleep(1.0)
    u = "https://fithub.com.co/p/" + s
    r = requests.get(u, headers=H, timeout=40)
    if r.status_code in (403, 429):
        print("FIT " + json.dumps({"stopped": r.status_code})); break
    if r.status_code != 200:
        print("FIT " + json.dumps({"slug": s, "http": r.status_code})); continue
    L = lines(r.text)
    title = ""
    m = re.search(r"<title>(.*?)</title>", r.text, re.S)
    if m: title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()
    ingr = ""
    for i, x in enumerate(L):
        if x.lower() == "ingredientes" and i + 1 < len(L):
            ingr = L[i + 1]; break
    nut = []
    for i, x in enumerate(L):
        if x.lower().startswith("información nutricional"):
            nut = L[i + 1:i + 64]; break
    print("FIT " + json.dumps({"slug": s, "title": title[:90], "ingr": ingr[:700], "nut": nut}, ensure_ascii=False))
print("FIT_DONE")
