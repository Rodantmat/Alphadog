"""Pass/fail criteria for score_clean (BUILD_SPEC_p2 4.6 item 3, cleaning version).  ~30 checks on real cleaning products.

Usage: python3 scoring/criteria_clean.py [path/to/score_clean.py] [ing_rows.json] [name_rows.json]
Rows with ingredients: work/calib_clean/ing250.json (pipeline domain 'cleaning' AND has_ingredients; includes mis-classified rows that the
scorer must reject).  Name-only rows: work/calib_clean/names500.json (deterministic md5 sample of domain 'cleaning' without ingredients).
Criterion kinds:
  band_max   all (>= pct) scored rows of a group at or under a band
  median_lt  median(A) < median(B)
  all_warn   every row of the group carries a warning code (rows need not be scored)
  all_flag   every scored/unscored row of the group has a flag status in a set
  no_score   group rows must have score None
  share      share of scored rows in a band set within [lo, hi]
  coverage   share of rows with a detected subcategory >= pct
"""
import importlib.util, json, re, statistics, sys, unicodedata

MIN_N = 2
ORDER = {"Malo": 0, "Regular": 1, "Bueno": 2, "Excelente": 3}


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def load(path):
    spec = importlib.util.spec_from_file_location("sc", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# Synthetic probe rows (labelled "synthetic-*"): the real set has <2 drain / ammonia / CMR-solvent products with usable ingredients.
SYNTH = [
    {"ean": "synthetic-1", "name": "Destapacaños en gel", "category": "", "ingredients": "Hidróxido de sodio 30%, hipoclorito de sodio, agua."},
    {"ean": "synthetic-2", "name": "Destapacaños en polvo", "category": "", "ingredients": "Hidróxido de sodio, aluminio, carbonato de sodio."},
    {"ean": "synthetic-3", "name": "Limpiavidrios con amoniaco", "category": "", "ingredients": "Agua, hidróxido de amonio, alcohol isopropílico, colorante."},
    {"ean": "synthetic-4", "name": "Limpiador multiusos amoniacal", "category": "", "ingredients": "Agua, amoniaco, tensoactivo no iónico, fragancia."},
    {"ean": "synthetic-5", "name": "Limpiador solvente", "category": "", "ingredients": "Tolueno, xileno, nafta."},
    {"ean": "synthetic-6", "name": "Quitaesmalte limpiador", "category": "", "ingredients": "Tolueno, acetona, fragancia."},
]
CHEM_CAT = re.compile(r"detergente|limpiador|ambientador|insecticida|suavizante|lavaloza|blanqueador|desinfect|quitamanchas|desmanchador|cuidado de superficies|limpieza para|cuidado del hogar|limpieza de superficies|aromatizante|lavaplatos|jabon (y|en) ")
NONCHEM = re.compile(r"utensilio|implemento|escoba|bolsa|desechable|papel|servilleta|accesorio|cepillo|esponja|guante|balde|caneca|baby|bebe|perro|mascota|velas|carbon")


def run(mod, ing_rows, name_rows):
    allrows = {}
    for r in SYNTH:
        allrows[r["ean"]] = r
    for r in ing_rows + name_rows:
        allrows.setdefault(r["ean"], r)
    out = {e: (r, mod.score_clean(r)) for e, r in allrows.items()}
    return out


def sub(k):
    return lambda r, o: o["subcategory"] == k


def cls(c):
    return lambda r, o: any(h["class"] == c for h in o["hazards"])


def scored(o):
    return o["score"] is not None


def has_ing(r):
    return bool((r.get("ingredients") or "").strip())


def name_rx(rx):
    rx = re.compile(rx)
    return lambda r, o: bool(rx.search(_n(r.get("name"))))


C = [
 # (id, description, kind, args)
 (1, "bleach products never Excelente (hazard by design)", "band_max", (sub("bleach"), "Bueno", 1.0)),
 (2, "insecticides never Excelente", "band_max", (sub("insecticide"), "Bueno", 1.0)),
 (3, "drain cleaners never above Regular", "band_max", (sub("drain"), "Regular", 1.0)),
 (4, "air fresheners never Excelente", "band_max", (sub("air_freshener"), "Bueno", 1.0)),
 (5, "products with isothiazolinone never Excelente", "band_max", (cls("isothiazolinone"), "Bueno", 1.0)),
 (6, "products with disinfectant quats never Excelente", "band_max", (cls("quat_disinfectant"), "Bueno", 1.0)),
 (7, "products with pyrethroids never above Bueno", "band_max", (cls("pyrethroid"), "Bueno", 1.0)),
 (8, "products with CMR solvents never above Regular", "band_max", (cls("solvent_cmr"), "Regular", 1.0)),
 (9, "dish soap median > air freshener median", "median_gt", (sub("dish"), sub("air_freshener"))),
 (10, "softener median > insecticide median", "median_gt", (sub("softener"), sub("insecticide"))),
 (11, "laundry median > insecticide median", "median_gt", (sub("laundry"), sub("insecticide"))),
 (12, "all-purpose cleaners median > aerosol air fresheners median", "median_gt", (sub("all_purpose"), lambda r, o: o["subcategory"] == "air_freshener" and bool(re.search(r"aerosol|aer\b|spray", _n(r["name"]))))),
 (13, "multi-pyrethroid insecticides score below single-active ones", "median_lt", (lambda r, o: o["subcategory"] == "insecticide" and any(h["class"] == "pyrethroid" and h["points"] > 30 for h in o["hazards"]), lambda r, o: o["subcategory"] == "insecticide" and any(h["class"] == "pyrethroid" and h["points"] <= 30 for h in o["hazards"]))),
 (14, "overall: Excelente share of scored cleaners <= 40% (no overkill of top band)", "share", (lambda r, o: True, {"Excelente"}, 0.0, 0.40)),
 (15, "overall: Malo share of scored cleaners <= 15% (no overkill of bottom band)", "share", (lambda r, o: True, {"Malo"}, 0.0, 0.15)),
 (16, "overall: Bueno+Regular share >= 50% (distribution is not degenerate)", "share", (lambda r, o: True, {"Bueno", "Regular"}, 0.50, 1.0)),
 (17, "every bleach-type row (name or ingredients) carries the bleach-mixing warning", "all_warn", (lambda r, o: o["subcategory"] == "bleach" or cls("hypochlorite")(r, o), "mix_bleach")),
 (18, "every insecticide row carries the insecticide warning (even name-only)", "all_warn", (sub("insecticide"), "insecticide")),
 (19, "every drain-cleaner row carries the corrosive warning", "all_warn", (sub("drain"), "corrosive")),
 (20, "every row with ammonia carries the acid/ammonia mixing warning", "all_warn", (cls("ammonia"), "mix_acid_ammonia")),
 (21, "every isothiazolinone row carries its warning", "all_warn", (cls("isothiazolinone"), "isothiazolinone")),
 (22, "every aerosol/spray-named cleaner carries the spray warning", "all_warn", (lambda r, o: o["subcategory"] not in ("no_aplica", None) and bool(re.search(r"aerosol|spray|atomizador|gatillo", _n(r["name"]))), "spray")),
 (23, "every row with named EU fragrance allergens carries the allergen warning", "all_warn", (cls("fragrance_allergen"), "fragrance_allergens")),
 (24, "rows without usable ingredients are never scored", "no_score", (lambda r, o: not has_ing(r) and o["band"] != "No aplica",)),
 (25, "mis-classified rows (food/diaper/cosmetic) are 'No aplica' or unscored, never scored", "no_score", (lambda r, o: bool(re.search(r"gaseosa|panal|tena|agua (de coco|con gas)|bebida|crema (humectante|corporal)|shampoo|colonia", _n(r["name"]))),)),
 (26, "isothiazolinone rows: eczema flag = avoid", "all_flag", (cls("isothiazolinone"), "eczema", {"avoid"})),
 (27, "insecticide rows: pets flag caution/avoid (even name-only)", "all_flag", (sub("insecticide"), "pets", {"caution", "avoid"})),
 (28, "drain rows: children flag caution/avoid", "all_flag", (sub("drain"), "children", {"caution", "avoid"})),
 (29, "bleach rows: asthma flag is not 'ok'", "all_flag", (sub("bleach"), "asthma", {"caution", "avoid", "unknown"})),
 (30, "subcategory coverage: >= 85% of name-only rows in chemical-cleaner retailer categories get a subcategory", "coverage", (lambda r, o: not has_ing(r) and o["band"] != "No aplica" and bool(CHEM_CAT.search(_n(r.get("category")))) and not NONCHEM.search(_n(r.get("category"))), 0.85)),
 (31, "no row with ingredients but no hazard hit gets confidence 'alta' while generic share >= 75%", "custom_conf", ()),
]


def evaluate(res):
    rows = list(res.values())
    out = []
    for cid, desc, kind, a in C:
        if kind == "band_max":
            L = [(r, o) for r, o in rows if scored(o) and a[0](r, o)]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for _, o in L if ORDER[o["band"]] <= ORDER[a[1]])
            out.append((cid, desc, "PASS" if ok / len(L) >= a[2] else "FAIL", len(L), "%d/%d" % (ok, len(L))))
        elif kind in ("median_lt", "median_gt"):
            A = [o["score"] for r, o in rows if scored(o) and a[0](r, o)]
            B = [o["score"] for r, o in rows if scored(o) and a[1](r, o)]
            if len(A) < MIN_N or len(B) < MIN_N:
                out.append((cid, desc, "NODATA", "%d/%d" % (len(A), len(B)), "")); continue
            ma, mb = statistics.median(A), statistics.median(B)
            ok = ma < mb if kind == "median_lt" else ma > mb
            out.append((cid, desc, "PASS" if ok else "FAIL", "%d/%d" % (len(A), len(B)), "medians %g vs %g" % (ma, mb)))
        elif kind == "all_warn":
            L = [(r, o) for r, o in rows if a[0](r, o)]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for _, o in L if any(w["code"] == a[1] for w in o["warnings"]))
            out.append((cid, desc, "PASS" if ok == len(L) else "FAIL", len(L), "%d/%d" % (ok, len(L))))
        elif kind == "all_flag":
            L = [(r, o) for r, o in rows if a[0](r, o)]
            if len(L) < MIN_N:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            ok = sum(1 for _, o in L if o["flags"].get(a[1], {}).get("status") in a[2])
            out.append((cid, desc, "PASS" if ok == len(L) else "FAIL", len(L), "%d/%d" % (ok, len(L))))
        elif kind == "no_score":
            L = [(r, o) for r, o in rows if a[0](r, o)]
            if not L:
                out.append((cid, desc, "NODATA", 0, "")); continue
            bad = [r["name"][:30] for r, o in L if o["score"] is not None]
            out.append((cid, desc, "PASS" if not bad else "FAIL", len(L), "scored: %s" % bad[:3]))
        elif kind == "share":
            L = [o for r, o in rows if scored(o) and a[0](r, o)]
            if len(L) < 10:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            sh = sum(1 for o in L if o["band"] in a[1]) / len(L)
            out.append((cid, desc, "PASS" if a[2] <= sh <= a[3] else "FAIL", len(L), "share %.0f%%" % (100 * sh)))
        elif kind == "coverage":
            L = [o for r, o in rows if a[0](r, o)]
            if len(L) < 10:
                out.append((cid, desc, "NODATA", len(L), "")); continue
            sh = sum(1 for o in L if o["subcategory"]) / len(L)
            out.append((cid, desc, "PASS" if sh >= a[1] else "FAIL", len(L), "%.0f%%" % (100 * sh)))
        elif kind == "custom_conf":
            L = [(r, o) for r, o in rows if scored(o) and o["confidence"] == "alta"]
            bad = [r["name"][:30] for r, o in L if any(h["class"] == "generic_list" and h["points"] >= 7.5 for h in o["hazards"])]
            out.append((cid, desc, "PASS" if not bad else "FAIL", len(L), str(bad[:3])))
    return out


if __name__ == "__main__":
    mp = sys.argv[1] if len(sys.argv) > 1 else "scoring/score_clean.py"
    ip = sys.argv[2] if len(sys.argv) > 2 else "work/calib_clean/ing250.json"
    npth = sys.argv[3] if len(sys.argv) > 3 else "work/calib_clean/names500.json"
    mod = load(mp)
    res = run(mod, json.load(open(ip)), json.load(open(npth)))
    r = evaluate(res)
    for cid, desc, st, n, det in r:
        print("%2d %-6s n=%s %s | %s" % (cid, st, n, det, desc))
    p = sum(1 for x in r if x[2] == "PASS"); f = sum(1 for x in r if x[2] == "FAIL"); nd = sum(1 for x in r if x[2] == "NODATA")
    print("\nTOTAL %d  PASS %d  FAIL %d  NODATA %d  pass-rate(testable) %d%%" % (len(r), p, f, nd, 100 * p // max(p + f, 1)))
