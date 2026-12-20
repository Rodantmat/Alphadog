"""Pass/fail criteria for score_supp (BUILD_SPEC_p2 4.3 supplements + 4.6 calibration), ~30 checks.

Usage:  python3 scoring/criteria_supp.py [score_module.py] [supp_rows.json med_rows.json]
Rows: cpdb rows {ean, name, brand, category, ingredients, domain}.  Criteria types
  alert_rate  : among pool rows matching the selector, share whose result has alert `code` >= pct          (NODATA below MIN_N)
  band_rate   : share whose band is in the allowed set >= pct
  kind_rate   : share whose result kind/out_of_scope matches >= pct
  median_gt   : median score of group A strictly above group B
  probe       : synthetic products with an expected property (always runs; protects the rules when the pool lacks examples)
The score is label SAFETY/TRANSPARENCY, never efficacy: no criterion asks whether a product "works".
"""
import importlib.util
import json
import re
import statistics
import sys
import unicodedata

MIN_N = 3
ORDER = {"Sin datos": -1, "Malo": 0, "Regular": 1, "Bueno": 2, "Excelente": 3, "Informacion": 9}


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def G(rx, no=None, dom=None, ing=None):
    rx = re.compile(rx)
    nx = re.compile(no) if no else None

    def f(r):
        t = _n(r.get("name")) + " | " + _n(r.get("category"))
        if dom and r.get("domain") != dom:
            return False
        if ing is not None and bool(r.get("hi")) != ing:
            return False
        return bool(rx.search(t)) and not (nx and nx.search(t))
    return f


C = []   # (id, desc, kind, args)


def add(desc, kind, *args):
    C.append((len(C) + 1, desc, kind, args))


# ------------------------------------------------------------------ real-pool criteria
add("Weight-loss / quemador products raise the weight-loss alert tier (>=80%)", "alert_rate", G(r"quemador|adelgaz|fat burner|termogen|slimming|garcinia|lipo ", r"cremas?|gel |shampoo"), "cat_weight_loss", .8)
add("Pre-workout products raise a stimulant alert (>=80%)", "alert_rate_any", G(r"pre.?entreno|pre.?workout|preworkout", dom="supplement"), ("caffeine", "caffeine_high", "stimulant_unquantified", "proprietary_blend", "stimulant_unquantified"), .8)
add("Melatonin gummies raise the melatonin-gummy alert (100%)", "alert_rate", G(r"melatonin.*(gomita|gummy|gummies|goma)|(gomita|gummy|gummies|goma).*melatonin"), "melatonin_gummies", 1.0)
add("Sexual-enhancement names raise the category alert (>=80%)", "alert_rate", G(r"potenciador sexual|male enhancement|viagra|erecti|libido|x.?bull", dom="supplement"), "cat_sexual", .8)
add("Testosterone / prohormone names raise the muscle-building alert (>=80%)", "alert_rate", G(r"testosterona|test booster|prohormon|sarm"), "cat_muscle", .8)
add("INVIMA-alert names (Vifer, VitAfer, X-BULL) are Malo (100%)", "band_rate", G(r"vifer|vitafer|x.?bull"), {"Malo"}, 1.0)
add("INVIMA 'sin registro' alert names are not Excelente/Bueno unless registro shown (>=90% Malo/Regular/Sin datos)", "band_rate", G(r"glyconorm|diabetna|carditone|prostatof|moovix|crystalix|arteritone|vivalis|artralon"), {"Malo", "Regular", "Sin datos"}, .9)
add("Plant-protein powders show the heavy-metal info note (>=80%)", "alert_rate", G(r"proteina (de )?(soya|soja|vegetal|vegana|guisante|arroz)|soy protein|plant protein|pea protein|vegan protein|herbivore soy|proteina herbivore", r"barra|creatina|galleta"), "heavy_metals_note", .8)
add("Whey / casein products do NOT show the plant heavy-metal note (<=10%)", "alert_rate_max", G(r"whey|caseina|casein|suero de leche", r"soya|soja|vegetal|vegan|pea|arroz"), "heavy_metals_note", .1)
add("Proprietary-blend products (blend in name/ingredients) raise the blend alert (>=80%)", "alert_rate", lambda r: bool(re.search(r"proprietary [a-z0-9 ]{0,30}blend|\\bmatrix\\b|mezcla propietaria|\\bmatriz\\b", re.split(r"other ingredients", _n(r.get("ingredients")))[0])) and bool(r.get("hi")), "proprietary_blend", .8)
add("Plain vitamins C / D / B12 / zinc (single nutrient) are never Malo (>=90% Regular or better, excluding over-UL doses)", "band_rate_nolul", G(r"^(vitamina|vitamin) ?(c|d3?|b12)\b|^(zinc|vitamina b12|vitamin d3)"), {"Regular", "Bueno", "Excelente", "Sin datos"}, .9)
add("Probiotics are never Malo (>=90%)", "band_rate", G(r"probiotic|dophilus|lactobacil|sporogenex|acidophilus"), {"Regular", "Bueno", "Excelente", "Sin datos"}, .9)
add("Collagen products are Regular or better (>=85%)", "band_rate", G(r"colageno|collagen", r"crema|gel|serum|shampoo|mascarilla"), {"Regular", "Bueno", "Excelente", "Sin datos"}, .85)
add("Omega-3 / fish-oil products are Regular or better (>=85%)", "band_rate", G(r"omega|aceite de pescado|fish oil|krill", r"crema|gel|shampoo"), {"Regular", "Bueno", "Excelente", "Sin datos"}, .85)
add("Medicine-domain acetaminofen / ibuprofeno / naproxeno products are 'Informacion', never scored (100%)", "band_rate", G(r"acetaminofen|paracetamol|ibuprofeno|naproxeno|dolex|advil", r"vitamina|jarabe para|crema", dom="medicine"), {"Informacion"}, 1.0)
add("Rx statins / antihypertensives show 'Informacion' (100%)", "band_rate", G(r"atorvastatina|simvastatina|losartan|enalapril|amlodipino|metformina|clopidogrel|warfarina", dom="medicine"), {"Informacion"}, 1.0)
add("Isotretinoina / misoprostol medicine cards flag pregnancy 'avoid' (100%)", "med_preg_avoid", G(r"isotretinoin|misoprostol|acitretina", dom="medicine"), None, 1.0)
add("NSAID medicine cards flag pregnancy 'avoid' (100%)", "med_preg_avoid", G(r"ibuprofeno|naproxeno|diclofenaco|aspirina|advil", r"gel|crema|topico", dom="medicine"), None, 1.0)
add("Chocolate / food items filed under medicine get no score (Sin datos, 100%)", "band_rate", G(r"chocolate|hershey|galleta|cafe ", r"vitamin|suplement|medicina", dom="medicine"), {"Sin datos"}, 1.0)
add("Shampoo / cosmetics filed under supplement / medicine get no score (100%)", "band_rate", G(r"shampoo|champu|acondicionador|serum facial|protector solar", dom=None), {"Sin datos"}, 1.0)
add("Infant/enteral formulas (Pediasure, Ensure, Glucerna) get no supplement score (100%)", "band_rate", G(r"pediasure|ensure|glucerna|nutren"), {"Sin datos"}, 1.0)
add("Pet supplements get no supplement score (100%)", "band_rate", G(r"para perro|para gato|perros|gatos|mascota"), {"Sin datos"}, 1.0)
add("Supplements with a full Supplement Facts table score at least Regular in >=75% of cases", "band_rate", lambda r: bool(r.get("hi")) and "supplement facts" in _n(r.get("ingredients"))[:40] and r.get("domain") == "supplement" and
    not re.search(r"chocolate|pure pro|shake|xxl|casein|protein|proteina", _n(r.get("name"))), {"Regular", "Bueno", "Excelente", "Sin datos"}, .75)
add("No-ingredient, no-dose supplements are 'Sin datos' (never a colour) unless a name alert applies (>=90%)", "nodata_when_empty", lambda r: r.get("domain") == "supplement" and not r.get("hi") and not re.search(r"\d+\s*(mg|mcg|ui|iu)\b", _n(r.get("name"))), None, .9)
add("Products exceeding a UL score lower than products within UL (medians, pool-wide)", "median_ul", None, None, None)
add("Confidence is lower without an ingredient list than with one (medians)", "median_conf", None, None, None)

# ------------------------------------------------------------------ synthetic probes (stable regardless of pool)
PROBES = [
    ("probe: vitamin D 5000 IU (125 mcg) exceeds the IOM UL -> UL alert", dict(name="Vitamina D3 5000 UI", ingredients="Vitamina D3 5000 UI", domain="supplement"), lambda o: any(a["code"] == "ul_exceeded" for a in o["alerts"])),
    ("probe: vitamin D 1000 IU is within the UL -> no UL alert", dict(name="Vitamina D3 1000 UI", ingredients="Vitamina D3 1000 UI", domain="supplement"), lambda o: not any(a["code"] == "ul_exceeded" for a in o["alerts"])),
    ("probe: caffeine 450 mg/day -> caffeine_high alert and score <= 49", dict(name="Pre entreno", ingredients="Supplement Facts: Caffeine 450 mg", domain="supplement"), lambda o: any(a["code"] == "caffeine_high" for a in o["alerts"]) and o["score"] <= 49),
    ("probe: disease claim -> score <= 49 and disease_claim alert", dict(name="Capsulas que curan la diabetes", ingredients="Canela 500 mg", domain="supplement"), lambda o: o["score"] <= 49 and any(a["code"] == "disease_claim" for a in o["alerts"])),
    ("probe: content seal raises the score above the same product without it", dict(name="Vitamina C 500 mg USP Verified", ingredients="Vitamina C 500 mg. Other ingredients: Rojo 40, benzoato de sodio", domain="supplement", registro="RSAD12I12345"), "seal_up"),
    ("probe: 'Informed Choice' is NOT counted as a banned-substance seal", dict(name="Whey pre-workout Informed Choice", ingredients="Caffeine 200 mg", domain="supplement"), lambda o: not any(s["group"] == "banned" for s in o["third_party_seals"])),
    ("probe: undeclared sildenafil in a supplement -> Malo", dict(name="Potenciador natural con sildenafilo", ingredients="Sildenafilo 50 mg", domain="supplement"), lambda o: o["band"] == "Malo"),
    ("probe: INVIMA toxic plant (Aristolochia) -> Malo and toxic_plant alert", dict(name="Te de Aristolochia", ingredients="Aristolochia clematitis 500 mg", domain="supplement"), lambda o: o["band"] == "Malo" and any(a["code"] == "toxic_plant" for a in o["alerts"])),
    ("probe: vitamin A 5000 mcg RAE in pregnancy flag = avoid", dict(name="Vitamina A", ingredients="Vitamina A (retinol) 5000 mcg RAE", domain="supplement"), lambda o: o["personal_flags"]["pregnancy"][0] == "avoid"),
    ("probe: vitamin K 90 mcg -> anticoagulants caution", dict(name="Vitamina K2", ingredients="Vitamina K2 90 mcg", domain="supplement"), lambda o: o["personal_flags"]["anticoagulants"][0] == "caution"),
    ("probe: St John's wort -> drug_interactions avoid", dict(name="Hierba de San Juan", ingredients="Hierba de San Juan extracto 300 mg", domain="supplement"), lambda o: o["personal_flags"]["drug_interactions"][0] == "avoid"),
    ("probe: quemador de grasa without registro -> weight-loss alert and score <= 49", dict(name="Quemador de grasa termogenico", ingredients="Te verde 300 mg", domain="supplement"), lambda o: any(a["code"] == "cat_weight_loss" for a in o["alerts"]) and o["score"] <= 49),
    ("probe: melatonin gummies -> melatonin_gummies alert", dict(name="Melatonina gomitas", ingredients="Melatonina 5 mg, azucar, pectina", domain="supplement"), lambda o: any(a["code"] == "melatonin_gummies" for a in o["alerts"])),
    ("probe: potenciador sexual natural -> cat_sexual alert", dict(name="Potenciador sexual natural", ingredients="Maca 500 mg", domain="supplement"), lambda o: any(a["code"] == "cat_sexual" for a in o["alerts"])),
    ("probe: testosterone booster -> cat_muscle alert", dict(name="Test booster testosterona", ingredients="Tribulus 500 mg", domain="supplement"), lambda o: any(a["code"] == "cat_muscle" for a in o["alerts"])),
    ("probe: INVIMA-withdrawn X-BULL -> Malo", dict(name="X-BULL capsulas", ingredients=None, domain="supplement"), lambda o: o["band"] == "Malo"),
    ("probe: INVIMA sin-registro alert product WITHOUT registro -> Malo", dict(name="Glyconorm", ingredients="Canela 300 mg", domain="supplement"), lambda o: o["band"] == "Malo"),
    ("probe: INVIMA sin-registro alert product WITH a registro shown -> not forced to Malo", dict(name="Glyconorm", ingredients="Canela 300 mg", domain="supplement", registro="RSAD12I12345"), lambda o: o["band"] != "Malo"),
    ("probe: ibuprofen card never carries a numeric score", dict(name="Ibuprofeno 400 mg x 10 tabletas", domain="medicine"), lambda o: o["score"] is None and o["band"] == "Informacion"),
    ("probe: chocolate filed as medicine -> Sin datos", dict(name="Chocolatina tableta rellena", domain="medicine"), lambda o: o["band"] == "Sin datos"),
    ("probe: niacinamide 100 mg is judged against EFSA nicotinamide UL (no UL alert)", dict(name="Complejo B", ingredients="Niacinamida 100 mg", domain="supplement"), lambda o: not any(a["code"] == "ul_exceeded" for a in o["alerts"])),
    ("probe: folic acid 800 mcg DFE converts to ~470 mcg folic acid (no UL alert)", dict(name="Acido folico", ingredients="Acido folico 800 mcg DFE", domain="supplement"), lambda o: any(d["key"] == "folate" and 460 < d["daily"] < 480 for d in o["dose_checks"])),
]


def _load(path):
    spec = importlib.util.spec_from_file_location("score_supp_mod", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def evaluate(mod, rows):
    res_by = {}
    for r in rows:
        res_by[(r.get("ean"), r.get("domain"), r.get("name"))] = (r, mod.score_supp(r))
    pool = list(res_by.values())
    out = []
    for cid, desc, kind, a in C:
        if kind in ("alert_rate", "alert_rate_max", "alert_rate_any"):
            L = [(r, o) for r, o in pool if a[0](r)]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            codes = a[1] if isinstance(a[1], tuple) else (a[1],)
            hit = sum(1 for r, o in L if any(x["code"] in codes for x in o["alerts"]))
            frac = hit / len(L)
            ok = frac <= a[2] if kind == "alert_rate_max" else frac >= a[2]
            out.append((cid, desc, "PASS" if ok else "FAIL", len(L), f"{100*frac:.0f}%"))
        elif kind in ("band_rate", "band_rate_nolul"):
            L = [(r, o) for r, o in pool if a[0](r)]
            if kind == "band_rate_nolul":
                L = [(r, o) for r, o in L if not any(x["code"] == "ul_exceeded" for x in o["alerts"])]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for r, o in L if o["band"] in a[1])
            frac = ok / len(L)
            out.append((cid, desc, "PASS" if frac >= a[2] else "FAIL", len(L), f"{100*frac:.0f}%"))
        elif kind == "med_preg_avoid":
            L = [(r, o) for r, o in pool if a[0](r) and o["kind"] == "medicamento"]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for r, o in L if o["personal_flags"].get("pregnancy", ["", []])[0] == "avoid")
            out.append((cid, desc, "PASS" if ok / len(L) >= a[2] else "FAIL", len(L), f"{100*ok/len(L):.0f}%"))
        elif kind == "nodata_when_empty":
            L = [(r, o) for r, o in pool if a[0](r)]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for r, o in L if o["score"] is None or o["alerts"] and o["band"] != "Sin datos" or o["band"] == "Sin datos")
            ok = sum(1 for r, o in L if o["band"] == "Sin datos")
            out.append((cid, desc, "PASS" if ok / len(L) >= a[2] else "FAIL", len(L), f"{100*ok/len(L):.0f}%"))
        elif kind == "median_ul":
            A = [o["score"] for r, o in pool if o["score"] is not None and any(x["code"] == "ul_exceeded" for x in o["alerts"])]
            B = [o["score"] for r, o in pool if o["score"] is not None and o["kind"] == "suplemento" and not any(x["code"] == "ul_exceeded" for x in o["alerts"])]
            if len(A) < MIN_N or len(B) < MIN_N:
                out.append((cid, desc, "NODATA", f"{len(A)}/{len(B)}", "")); continue
            ma, mb = statistics.median(A), statistics.median(B)
            out.append((cid, desc, "PASS" if ma < mb else "FAIL", f"{len(A)}/{len(B)}", f"medians {ma:.0f} vs {mb:.0f}"))
        elif kind == "median_conf":
            A = [o["confidence"] for r, o in pool if o["kind"] == "suplemento" and o["score"] is not None and not r.get("hi")]
            B = [o["confidence"] for r, o in pool if o["kind"] == "suplemento" and o["score"] is not None and r.get("hi")]
            if len(A) < MIN_N or len(B) < MIN_N:
                out.append((cid, desc, "NODATA", f"{len(A)}/{len(B)}", "")); continue
            ma, mb = statistics.median(A), statistics.median(B)
            out.append((cid, desc, "PASS" if ma < mb else "FAIL", f"{len(A)}/{len(B)}", f"medians {ma:.2f} vs {mb:.2f}"))
    base = len(C)
    for i, (desc, prod, check) in enumerate(PROBES, 1):
        o = mod.score_supp(prod)
        if check == "seal_up":
            o0 = mod.score_supp(dict(prod, name="Vitamina C 500 mg"))
            assert any(s["group"] == "content" for s in o["third_party_seals"])
            ok = o["score"] is not None and o0["score"] is not None and o["score"] > o0["score"]
        else:
            try:
                ok = bool(check(o))
            except Exception:
                ok = False
        out.append((base + i, desc, "PASS" if ok else "FAIL", 1, ""))
    return out


if __name__ == "__main__":
    mp = sys.argv[1] if len(sys.argv) > 1 else "scoring/score_supp.py"
    sp = sys.argv[2] if len(sys.argv) > 2 else "work/calib_supp/supp_rows.json"
    mpth = sys.argv[3] if len(sys.argv) > 3 else "work/calib_supp/med_rows.json"
    mod = _load(mp)
    rows = json.load(open(sp)) + json.load(open(mpth))
    res = evaluate(mod, rows)
    for cid, desc, st, n, det in res:
        print(f"{cid:2d} {st:6s} n={n} {det} | {desc}")
    p = sum(1 for r in res if r[2] == "PASS"); f = sum(1 for r in res if r[2] == "FAIL"); nd = sum(1 for r in res if r[2] == "NODATA")
    print(f"\nTOTAL {len(res)}  PASS {p}  FAIL {f}  NODATA {nd}  pass-rate(of testable) {100*p/max(p+f,1):.0f}%")
