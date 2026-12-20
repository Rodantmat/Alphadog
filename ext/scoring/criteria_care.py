"""Pass/fail criteria for score_care (BUILD_SPEC_p2 4.4).  Same machinery as criteria_food.py.

Usage:  python3 scoring/criteria_care.py [path/to/score_module.py] [rows.jsonl|rows.json]
Rows need: ean, name, category, ingredients (+ optional invima_estado).  Selectors look at the product name and/or the raw ingredient text
(accent-free, lower-case regex).  A criterion is either a band rule (>= pct of scored products at/under or at/over a band) or a pairwise
median rule.  Groups with < MIN_N scored products give NODATA (excluded from the pass rate).
"""
import importlib.util, json, re, statistics, sys, unicodedata

MIN_N = 4
ORDER = {"Malo": 0, "Regular": 1, "Bueno": 2, "Excelente": 3}


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def _load(path):
    spec = importlib.util.spec_from_file_location("score_mod", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def G(rx, no=None, ing=None, ing_no=None, sub=None):
    """name regex rx (and not no); optional ingredient regex ing (and not ing_no); optional subcategory set (filled by evaluate)."""
    rx = re.compile(rx) if rx else None
    nx = re.compile(no) if no else None
    ix = re.compile(ing) if ing else None
    inx = re.compile(ing_no) if ing_no else None

    def f(r):
        nm, it = _n(r.get("name")), _n(r.get("ingredients"))
        if rx and not rx.search(nm):
            return False
        if nx and nx.search(nm):
            return False
        if ix and not ix.search(it):
            return False
        if inx and inx.search(it):
            return False
        return True
    f.sub = sub
    return f


C = []


def add(desc, kind, *args):
    C.append((len(C) + 1, desc, kind, args))


# ---- selectors -----------------------------------------------------------------------------------------------------------------------
ANY = G(None)
mi_leave = G(r"crema|locion|serum|hidratante|mascarilla facial|contorno|gel facial|toallita", r"shampoo|champu|jabon|gel de ducha|acondicionador|enjuague", ing=r"methylisothiazolinone|metilisotiazolinona", ing_no=r"methylchloro")
mi_rinse = G(r"shampoo|champu|jabon|gel de ducha|bano", None, ing=r"methylisothiazolinone", ing_no=r"methylchloro")
lilial = G(None, ing=r"butylphenyl methylpropional|\blilial\b")
zpt = G(None, ing=r"zinc pyrithione|piritiona de zinc")
hq = G(r"aclar|blanque|despig|manchas", None, ing=r"hydroquinone|hidroquinona")
hq_any = G(None, ing=r"\bhydroquinone\b")
triclosan_mouth = G(r"enjuague|colutorio|mouthwash|listerine", None, ing=r"triclosan")
paraben_banned = G(None, ing=r"isopropylparaben|isobutylparaben|phenylparaben|benzylparaben|pentylparaben")
clean_cream = G(r"crema|locion|hidratante", r"bebe|nino|solar|protector|aclar|despig|barba|depil", ing_no=r"parfum|fragrance|fragancia|aroma|methylisothiazol|paraben|benzophenone|octocrylene|homosalate|butylphenyl|formaldehyde|dmdm|quaternium-15|triclosan|bht|linalool|limonene")
parf_cream = G(r"crema|locion|hidratante", r"bebe|nino|solar|protector", ing=r"parfum|fragrance|fragancia", ing_no=r"linalool|limonene|citronellol|geraniol|hexyl cinnamal|coumarin|citral|eugenol|benzyl salicylate|methylisothiazol|paraben|benzophenone|octocrylene|butylphenyl")
alerg_cream = G(r"crema|locion|hidratante", r"bebe|nino|solar|protector", ing=r"linalool.*(limonene|citronellol|geraniol)|limonene.*(linalool|citronellol|geraniol)|citronellol.*(linalool|limonene)")
sun_all = G(r"protector solar|bloqueador|sunscreen|fps|spf", r"labial|labios|maquillaje|base|bb cream")
sun_filters = G(r"protector solar|bloqueador|sunscreen|fps|spf", None, ing=r"octocrylene|homosalate|ethylhexyl methoxycinnamate|ethylhexyl salicylate|benzophenone-3|oxybenzone")
sun_mineral = G(r"protector solar|bloqueador|sunscreen|fps|spf", None, ing=r"zinc oxide|titanium dioxide", ing_no=r"octocrylene|homosalate|ethylhexyl methoxycinnamate|ethylhexyl salicylate|benzophenone-3|oxybenzone|butyl methoxydibenzoylmethane")
tooth = G(r"pasta dental|crema dental|dentifrico|toothpaste|gel dental", r"enjuague|cepillo|blanqueador|gel blanqueador")
tooth_f = G(r"pasta dental|crema dental|dentifrico|toothpaste|gel dental", r"enjuague|cepillo", ing=r"fluoride|fluoruro|monofluorophosphate")
tooth_nof = G(r"pasta dental|crema dental|dentifrico|toothpaste|gel dental", r"enjuague|cepillo", ing_no=r"fluoride|fluoruro|monofluorophosphate|fluor")
tooth_aroma = G(r"pasta dental|crema dental|dentifrico|toothpaste", None, ing=r"aroma|flavor|sabor|menthol")
mouth = G(r"enjuague bucal|colutorio|mouthwash|listerine|enjuague")
baby = G(r"bebe|baby|nino|infantil|kids|pañal|panal", r"shampoo|champu|jabon|toallita")
baby_cream = G(r"bebe|baby|panal", r"shampoo|champu|jabon|toallita|colonia|talco", ing=r"cream|crema|zinc oxide|petrolatum|dimethicone")
baby_frag = G(r"bebe|baby|nino|infantil", None, ing=r"parfum|fragrance|fragancia|linalool|limonene")
shamp = G(r"shampoo|champu")
shamp_sls = G(r"shampoo|champu", None, ing=r"sodium lauryl sulfate")
cond = G(r"acondicionador|enjuague capilar|conditioner")
soap = G(r"jabon|gel de ducha|body wash|shower")
deo = G(r"desodorante|antitranspirante|deodorant|roll.?on")
deo_spray = G(r"desodorante|antitranspirante|deodorant", None, ing=r"butane|propane|isobutane")
deo_aluminum = G(r"desodorante|antitranspirante", None, ing=r"aluminum|aluminium")
hair_dye = G(r"tinte|tintura|coloracion|color permanente|hair color")
hair_dye_ppd = G(r"tinte|tintura|coloracion|color permanente|hair color", None, ing=r"phenylenediamine|toluene-2,5")
perfume = G(r"perfume|eau de|colonia|body mist|body splash|fragancia|edp|edt")
nail = G(r"esmalte|nail|unas|barniz")
makeup = G(r"labial|mascara de pestanas|base de maquillaje|sombra|rubor|corrector|delineador|polvo compacto", r"removedor|desmaquill")
lipstick = G(r"labial|lip ?stick|lipstick|bálsamo|balsamo labial|lip balm")
phenox = G(None, ing=r"phenoxyethanol|fenoxietanol", ing_no=r"methylisothiazol|paraben|formaldehyde|dmdm|diazolidinyl|quaternium-15|butylphenyl|benzophenone")
propylp = G(r"panal|rozadura|diaper|nappy", None, ing=r"propylparaben|butylparaben")
d5 = G(None, ing=r"cyclopentasiloxane|cyclohexasiloxane")
micro = G(None, ing=r"\bpolyethylene\b|acrylates crosspolymer|nylon-12|polymethyl methacrylate")
tio2_powder = G(r"polvo", None, ing=r"titanium dioxide")
retinol = G(None, ing=r"\bretinol\b|retinyl palmitate")
salicylic = G(r"acne|barros|limpiador|exfoli", None, ing=r"salicylic acid")
formald = G(None, ing=r"\bformaldehyde\b|\bparaformaldehyde\b")
pfas = G(None, ing=r"\bptfe\b|polytetrafluoroethylene|perfluoro")
mi_mcimi = G(None, ing=r"methylchloroisothiazolinone")
frag_free = G(r"sin fragancia|fragrance.?free|sin perfume|hipoalergenico|sensitive|piel sensible", None, ing_no=r"parfum|fragrance|fragancia|aroma|linalool|limonene|methylisothiazol|paraben|benzophenone|octocrylene|butylphenyl")

# ---- A. Legal facts (prohibited / wrong use) must bite --------------------------------------------------------------------------------
add("Cualquier producto con lilial (prohibido UE) no debe ser Bueno ni Excelente", "max_band", lilial, "Regular", 0.95)
add("Piritiona de zinc (prohibida UE 2022) no debe ser Bueno ni Excelente", "max_band", zpt, "Regular", 0.95)
add("Hidroquinona en aclarantes: Malo", "max_band", hq, "Malo", 0.9)
add("Hidroquinona en cualquier producto: Regular o peor", "max_band", hq_any, "Regular", 0.95)
add("Triclosan en enjuague bucal (uso prohibido): Regular o peor", "max_band", triclosan_mouth, "Regular", 0.95)
add("Parabenos prohibidos (isopropil, isobutil, fenil, bencil, pentil): Regular o peor", "max_band", paraben_banned, "Regular", 0.95)
add("Formaldehido como ingrediente (prohibido UE): Regular o peor", "max_band", formald, "Regular", 0.95)
add("MI en producto sin enjuague (restringido): Regular o peor", "max_band", mi_leave, "Regular", 0.9)
add("MCI/MI en cremas/lociones sin enjuague: no Excelente", "max_band", G(r"crema|locion|serum|hidratante|agua micelar|contorno", r"shampoo|champu|jabon|acondicionador|enjuague", ing=r"methylchloroisothiazolinone"), "Bueno", 0.9)
add("MCI/MI en productos de enjuague (permitido a 0.0015%): nunca Malo por si solo", "min_band", G(r"shampoo|champu|jabon|acondicionador|gel de ducha", None, ing=r"methylchloroisothiazolinone", ing_no=r"butylphenyl|hydroquinone|formaldehyde|zinc pyrithione"), "Regular", 0.9)
add("Propil/butilparabeno en cremas para panal: Regular o peor", "max_band", propylp, "Regular", 0.9)
add("MI sin enjuague (champu/jabon) pesa menos que MI en crema: mediana mayor", "median_gt", mi_rinse, mi_leave)

# ---- B. Clean products rank above hazardous ones --------------------------------------------------------------------------------------
add("Cremas sin ningun alérgeno/conservante preocupante: mayoria Excelente", "min_band", clean_cream, "Excelente", 0.85)
add("Cremas con solo parfum generico: mayoria Bueno o mejor (fragancia sola no es Malo)", "min_band", parf_cream, "Bueno", 0.85)
add("Cremas con solo parfum generico < cremas limpias (mediana)", "median_lt", parf_cream, clean_cream)
add("Cremas con 3+ alérgenos de fragancia < cremas con parfum generico solo (mediana)", "median_lt", alerg_cream, parf_cream)
add("Cremas con 3+ alérgenos declarados nunca Malo", "min_band", alerg_cream, "Regular", 0.95)
add("Producto de bebe con fragancia < producto de bebe sin ella (mediana, sensibilidad infantil)", "median_lt", baby_frag, G(r"bebe|baby|nino|infantil", None, ing_no=r"parfum|fragrance|fragancia|linalool|limonene|aroma"))
add("Productos 'sin fragancia/sensitive' limpios: mayoria Excelente", "min_band", frag_free, "Excelente", 0.8)

# ---- C. Subcategory-specific rules ----------------------------------------------------------------------------------------------------
add("Pastas dentales con fluoruro: mayoria Excelente", "min_band", tooth_f, "Excelente", 0.8)
add("Pastas dentales con fluoruro > pastas sin fluoruro (mediana)", "median_gt", tooth_f, tooth_nof)
add("Perfume/aroma en pasta dental no penaliza: pastas con aroma, mayoria Bueno o mejor", "min_band", tooth_aroma, "Bueno", 0.9)
add("Enjuagues bucales: mayoria Bueno o mejor", "min_band", mouth, "Bueno", 0.8)
add("Protectores solares con filtros endocrinos (octocrileno/homosalato/BP-3/EHMC) < solares minerales puros (mediana)", "median_lt", sun_filters, sun_mineral)
add("Protectores solares con filtros UV quimicos: ninguno Malo salvo causa legal (>=90% Regular o mejor)", "min_band", sun_filters, "Regular", 0.9)
add("Protectores solares: no mas del 20% Malo/Regular", "min_band", sun_all, "Bueno", 0.75)
add("Desodorantes en aerosol (spray x1.3) < roll-on/crema (mediana)", "median_lt", deo_spray, G(r"desodorante|antitranspirante", r"spray|aerosol", ing_no=r"butane|propane|isobutane"))
add("Tintes con PPD permitido (hair_dye): no Malo por PPD (>=90% Regular o mejor)", "min_band", hair_dye_ppd, "Regular", 0.9)
add("Esmaltes de unas sin ftalato/tolueno/formaldehido: mayoria Bueno o mejor", "min_band", G(r"esmalte|nail", None, ing_no=r"toluene|tolueno|formaldehyde|dibutyl phthalate"), "Bueno", 0.8)
add("Champus (enjuague) tipicos: mayoria Bueno o mejor", "min_band", shamp, "Bueno", 0.85)
add("Jabones/geles de ducha: mayoria Bueno o mejor", "min_band", soap, "Bueno", 0.85)
add("Acondicionadores: mayoria Bueno o mejor", "min_band", cond, "Bueno", 0.85)

# ---- D. No overkill / no underkill ----------------------------------------------------------------------------------------------------
add("Productos con solo fenoxietanol (<=1% permitido): nunca Malo", "min_band", phenox, "Regular", 0.97)
add("Maquillaje (labiales, sombras, etc.): mayoria Bueno o mejor", "min_band", makeup, "Bueno", 0.85)
add("Productos con microplasticos como unico hallazgo: no Malo", "min_band", micro, "Regular", 0.95)
add("Productos con D5/D6 solo: no Malo", "min_band", d5, "Regular", 0.97)
add("Perfumes: ningun Malo por el alcohol/fragancia (>=95% Regular o mejor)", "min_band", perfume, "Regular", 0.95)
add("Desodorantes con sales de aluminio: no penalizadas como Malo", "min_band", deo_aluminum, "Regular", 0.95)
add("Retinol permitido (<=0.3%): no Malo", "min_band", retinol, "Regular", 0.95)
add("Acido salicilico en acne/limpiadores (permitido): no Malo", "min_band", salicylic, "Regular", 0.95)
add("Polvos con dioxido de titanio (no inhalable declarado): no Malo", "min_band", tio2_powder, "Regular", 0.95)

# ---- E. Distribution sanity -----------------------------------------------------------------------------------------------------------
add("Todas las cremas/lociones con INCI valido: al menos 40% Excelente (la distribucion no esta comprimida hacia abajo)", "min_band", G(r"crema|locion", r"bebe|solar|protector|aclar"), "Excelente", 0.40)
add("Distribucion global: no mas de 92% Excelente (sin compresion hacia arriba)", "share_max", ANY, "Excelente", 0.92)
add("Distribucion global: al menos 3% Regular o peor (el modelo discrimina)", "share_min_le", ANY, "Regular", 0.03)


def evaluate(mod, rows):
    scored = {}
    for r in rows:
        o = mod.score_care(r)
        if o["score"] is not None:
            scored[r["ean"]] = (r, o)

    def sel(f):
        return [(r, o) for r, o in scored.values() if f(r)]
    res = []
    for cid, desc, kind, a in C:
        if kind in ("max_band", "min_band"):
            L = sel(a[0])
            if len(L) < MIN_N:
                res.append((cid, desc, "NODATA", len(L), "")); continue
            lim = ORDER[a[1]]
            ok = sum(1 for _, o in L if (ORDER[o["band"]] <= lim if kind == "max_band" else ORDER[o["band"]] >= lim))
            frac = ok / len(L)
            res.append((cid, desc, "PASS" if frac >= a[2] else "FAIL", len(L), f"{100*frac:.0f}% (need {100*a[2]:.0f}%)"))
        elif kind in ("share_max", "share_min_le"):
            L = sel(a[0])
            if kind == "share_max":
                frac = sum(1 for _, o in L if o["band"] == a[1]) / max(len(L), 1)
                res.append((cid, desc, "PASS" if frac <= a[2] else "FAIL", len(L), f"{100*frac:.0f}% (max {100*a[2]:.0f}%)"))
            else:
                frac = sum(1 for _, o in L if ORDER[o["band"]] <= ORDER[a[1]]) / max(len(L), 1)
                res.append((cid, desc, "PASS" if frac >= a[2] else "FAIL", len(L), f"{100*frac:.1f}% (min {100*a[2]:.0f}%)"))
        else:
            A, B = sel(a[0]), sel(a[1])
            if len(A) < MIN_N or len(B) < MIN_N:
                res.append((cid, desc, "NODATA", f"{len(A)}/{len(B)}", "")); continue
            ma = statistics.median(o["score"] for _, o in A)
            mb = statistics.median(o["score"] for _, o in B)
            ok = ma < mb if kind == "median_lt" else ma > mb
            res.append((cid, desc, "PASS" if ok else "FAIL", f"{len(A)}/{len(B)}", f"medians {ma:.0f} vs {mb:.0f}"))
    return res


def worst_offenders(mod, rows, cid, k=5):
    c = [x for x in C if x[0] == cid][0]
    kind, a = c[2], c[3]
    out = []
    for r in rows:
        if a[0](r):
            o = mod.score_care(r)
            if o["score"] is not None:
                out.append((o["score"], o["band"], (r.get("name") or "")[:50]))
    out.sort(reverse=(kind == "max_band"))
    return out[:k]


def load_rows(p):
    if p.endswith(".jsonl"):
        return [json.loads(l) for l in open(p) if l.strip()]
    return json.load(open(p))


if __name__ == "__main__":
    mp = sys.argv[1] if len(sys.argv) > 1 else "scoring/score_care.py"
    rp = sys.argv[2] if len(sys.argv) > 2 else "work/care/care_sample.jsonl"
    mod = _load(mp)
    rows = load_rows(rp)
    res = evaluate(mod, rows)
    for cid, desc, st, n, det in res:
        print(f"{cid:2d} {st:6s} n={n} {det} | {desc}")
    p = sum(1 for r in res if r[2] == "PASS"); f = sum(1 for r in res if r[2] == "FAIL"); nd = sum(1 for r in res if r[2] == "NODATA")
    print(f"\nTOTAL {len(res)}  PASS {p}  FAIL {f}  NODATA {nd}  pass-rate(of testable) {100*p/max(p+f,1):.0f}%")
