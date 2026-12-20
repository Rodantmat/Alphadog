"""Personal care and household cleaning score (0-100) for the Colombia product DB.  Pure Python, no dependencies.

    score_care(product: dict) -> dict

Input (cpdb.products row): ean, name, brand (never used), category, ingredients (text), plus optional
  invima_estado ("Vigente"/"Vencido"/None) or invima {"estado": ...}, claims (list of str), quantity.
Output: {score 0-100|None, band, subcategory, form, exposure, hazards[{inci,class,classes,why,source,confidence,penalty,eu_limit,
         limit_context,rule}], personal_flags[...], benefits[...], registration{status,code}, reasons[], confidence, caps[],
         n_ingredients, n_recognized, version, kb_version}.

Design (BUILD_SPEC_p2 4.1, 4.4; research in docs/SCORING_RESEARCH*.md and work/calibration_care.md):
  * Each ingredient found in scoring/care_kb.json carries a base penalty (severity) by hazard class; it is multiplied by the
    product context (same ingredient, different weight by subcategory) and by the exposure factor
    (leave-on 1.0, rinse-off 0.4, swallowed x1.5, children x1.5, spray x1.3, capped at 3.0).
  * Penalties are summed with diminishing weight (0.85^rank) so no single ingredient sets the grade ("worst ingredient" rule
    rejected: Think Dirty / Yuka cosmetics approach; see benchmark_systems.md section 5 item 8).
  * Legal facts are separate from risk: an ingredient prohibited in the EU (Annex II) or used in a product type where the EU
    forbids it shows a red fact flag and caps the score at 49 (design choice, regulator-grade evidence only).
  * Concentration is almost never on the label: the EU limit is shown as context; an assumed overdose is never scored.
    A declared percentage above the EU limit (e.g. "Octinoxate 12%") is scored as exceeding the limit.
  * No reward for short or vague lists: unknown ingredients add nothing, lists under 4 recognisable INCI tokens give "Sin datos",
    lists under 6 tokens cannot reach Excelente, confidence falls with unrecognised tokens.
  * Fragrance allergens (EU 81-entry list) are a small general penalty and a personal flag; 'perfume' alone is never penalised in
    toothpaste; comedogenicity is info-only; the personal flags are ranked by patch-test prevalence.
  * Bands as in score_food: Excelente 75-100, Bueno 50-74, Regular 25-49, Malo 0-24.  No INCI -> "Sin datos".
"""
import html
import json
import os
import re
import unicodedata
from datetime import date

VERSION = "score_care-v1-2026-12-20"
BANDS = [(75, "Excelente"), (50, "Bueno"), (25, "Regular"), (0, "Malo")]
TODAY = date(2026, 12, 20)

# ---- tunables (calibrated in work/calibration_care.md) ------------------------------------------------------------------
K_SCALE = 4.0               # converts summed penalty points to score points
DIMINISH = 0.85             # k-th largest penalty weighs DIMINISH**k
ALLERGEN_CAP = 4.0          # max summed fragrance-allergen points before exposure factors
FRAG_FLOOR = 2.0             # generic 'parfum' with no declared allergens: same floor as ~1 medium allergen pair (no reward for vague lists)
EXPO_LEAVE, EXPO_RINSE = 1.0, 0.4
EXPO_SWALLOW, EXPO_CHILD, EXPO_SPRAY, EXPO_MAX = 1.5, 1.5, 1.3, 3.0
CAP_LEGAL = 49              # prohibited / wrong-use-in-EU ingredient
CAP_SHORT = 74              # fewer than MIN_FULL tokens cannot reach Excelente
CAP_DEPIG = 24              # skin-lightening product without a visible notification
MIN_TOKENS, MIN_FULL = 4, 6
WRONG_USE_BASE = 22.0       # base penalty when a restriction rule triggers with cap
WRONG_USE_SOFT = 9.0        # same without cap (limit-context cases)
TOOTHPASTE_BASE, FLUORIDE_BONUS, FLUORIDE_NOPPM = 94.0, 6.0, 3.0

_KB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "care_kb.json")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


# ======================================================================================================================
# KB loading
# ======================================================================================================================
_KB = None


def load_kb(path=None):
    global _KB
    if _KB is not None and path is None:
        return _KB
    d = json.load(open(path or _KB_PATH, encoding="utf-8"))
    exact, rxs = {}, []
    for e in d["entries"]:
        for s in e["syn"]:
            exact.setdefault(s, []).append(e)
        for r in e.get("rx", []):
            rxs.append((re.compile(r), e))
    kb = dict(version=d["version"], entries=d["entries"], exact=exact, rx=rxs, by_id={e["id"]: e for e in d["entries"]}, sources=d["sources"])
    if path is None:
        _KB = kb
    return kb


# ======================================================================================================================
# Subcategory / form / context detection
# ======================================================================================================================
def _has(text, rx):
    return re.search(rx, text) is not None


R_PET = r"\b(mascotas?|perros?|gatos?|canin[oa]s?|felin[oa]s?|cachorros?|\bpet\b|dog|cat food|para mascota)\b"
R_SUPP = r"\b(suplemento|whey|creatina|bcaa|multivitaminic|capsulas? blandas|omega ?3|colageno hidrolizado|pre.?entreno|gomitas? (con|de) vitamin|best protein|isolat|proteina (en polvo|isolatada|whey)|probiotic)"
R_CLEAN = (r"(detergente|lavaplatos|lavavajillas|lavatrastes|lavaloza|desinfectante|limpiador (multi|de (pisos|vidrios|banos|cocina|hornos|superficies))|limpia ?(pisos|vidrios|banos|hornos|alfombras)|suavizante (de )?(ropa|telas)|blanqueador|cloro\b|lejia|"
           r"limpiavidrios|multiusos|quitamanchas|ambientador|aromatizante de ambiente|insecticida|desengrasante|jabon (liquido )?(para |de )?(ropa|trastes|loza|platos)|destapa|trapero|lavanderia|aseo del hogar|limpieza del hogar|"
           r"jabon en barra para ropa|jabon de lavar|antibacterial para superficies|pastillas para (inodoro|sanitario)|sanitario|fregador|esponja|limpiador de inodoros|quita ?sarro|desmanchador)")
R_TOOTH = r"(crema dental|pasta dental|dentifric|pasta de dente|creme dental|toothpaste|gel dental|dental (cream|gel)|pasta dentifrica|crema dentifrica)"
R_MOUTH = r"(enjuague bucal|colutorio|mouthwash|enxaguante bucal|antiseptico bucal|enjuague dental|listerine|spray bucal|bucal (spray|enjuague))"
R_NAIL = r"(esmalte|unas\b|nail|manicur|top coat|base coat|gel semipermanente|removedor de esmalte|quitaesmalte|acetona|cuticula|polish)"
R_DYE = r"(tinte|tintura|coloracion|hair colou?r|\bdye\b|tonalizante|decolorante|oxidante|revelador|henna|matizador|coloracion permanente|kit de color)"
R_SUN = r"(protector solar|bloqueador|sunscreen|protetor solar|sun care|filtro solar|sun block|sunblock|proteccion solar|\bfps\s?\d|\bspf\s?\d|cuidado solar|after sun|bronceador|autobronceador|self.?tan)"
R_DEO = r"(desodorante|antitranspirante|deodorant|roll.?on|antiperspirant)"
R_PERF = r"(perfume|eau de|colonia\b|body mist|bruma corporal|fragancia (para|de)|\bparfum\b|splash|cologne|agua de colonia|perfumes/|/perfumes|aftershave|body splash)"
R_SHAM = r"(shampoo|champu|sampu|xampu|shampoing)"
R_COND = r"(acondicionador|enjuague capilar|conditioner|mascarilla (capilar|para (el )?cabello)|tratamiento capilar|crema para peinar|leave.?in|serum capilar|sérum capilar|ampolla capilar|keratina|hair mask|baño de crema|bano de crema|crema de tratamiento|capilar|cabello|pelo\b|hair)"
R_STYLE = r"(para peinar|gel (para )?(cabello|capilar)|cera (para )?(cabello|capilar)|gomina|fijador|laca\b|mousse|espuma (para )?(cabello|peinar)|hair spray|spray (para )?(cabello|fijador)|styling|pomada (para )?cabello|crema (de )?peinado|definidor)"
R_INTIM = r"(intim|higiene femenina|toallitas? intim|feminine|vaginal|lubricante|duchas? vaginal|protectores diarios)"
R_MAKEUP = (r"(maquillaje|labial|\bbase\b|corrector|rubor|sombra|delineador|pestanina|rimel|mascara de pesta|iluminador|polvo (compacto|suelto|facial|traslucido|volatil)|primer|\btint\b|\bgloss|brillo labial|"
            r"lapiz (de )?(cejas|labios|ojos)|cejas|bronzer|contorno|\blip\b|eyeliner|foundation|concealer|blush|\bmascara\b|highlighter|fijador de maquillaje|bb cream|cc cream|paleta|lip oil|bálsamo labial|balsamo labial|lipstick|pestanas|eyeshadow|brow)")
R_SOAP = r"(jabon|gel (de )?(ducha|bano|banio)|body wash|shower|bano de espuma|syndet|gel antibacterial|limpiador (corporal|de manos)|sabonete|sabao|exfoliante corporal|hand wash|jabon liquido|gel de manos)"
R_CREAM = (r"(crema|locion|serum|hidratante|emulsion|body lotion|aceite (corporal|facial|de)|balsamo|gel (facial|hidratante)|limpiador facial|contorno de ojos|tonico|mascarilla|exfoliante|desmaquillante|agua micelar|"
           r"retinol|acido hialuronico|vitamina c|niacinamida|protector labial|manteca corporal|pomada|talco|polvo corporal|cold cream|moisturi|cream|lotion|serum|toner|cleanser|essence|ampolla|parches|patch|peeling|aclarant|despigment|blanquead|anti.?edad|antiarrugas)")
R_BABY = r"(\bbebe|\bbebes|baby|infantil|nino|nina|ninos|kids|recien nacid|panal|pañal|pediatric|junior|toallitas humedas|mamas y bebes|cuidado del bebe)"
R_DEPIG = r"(despigment|aclarant|blanquead|whitening (cream|body)|skin lighten|aclarador|blanqueamiento de (la )?piel|corrector de manchas|quita manchas|manchas de la piel|hidroquinona)"
R_SPRAY = r"(spray|aerosol|atomizador|bruma|\bmist\b|pump spray|vaporizador|nebuliz)"
R_LIP = r"(\blabial|\blip\b|lip oil|brillo labial|balsamo labial|protector labial|lipstick|lip gloss|\bgloss|lip tint|labios|lips\b)"
R_POWDER = r"(polvo|powder|compacto|talco|suelto|translucido)"
R_NAPPY = r"(panal|diaper|nappy|rozadura|rash cream|dermatitis del panal|dermatitis de panal)"
R_FACE = r"(facial|rostro|\bcara\b|face|ojos|eye|contorno|labial|lip)"
R_BODY = r"(corporal|cuerpo|\bbody\b|manos|hand|piernas|brazos|aerosol|spray)"
R_RINSE_CONDITION = r"(para peinar|leave|sin enjuague|serum|sérum|crema de peinado|ampolla|leave.?in)"
R_FACE_WASH = r"(limpiador facial|facial wash|espuma limpiadora|cleanser|jabon facial|gel limpiador|exfoliante facial|mascarilla de arcilla)"
CLEAN_FORMS = [("dishwash", r"(lavaplatos|lavavajillas|lavatrastes|lavaloza|platos|trastes|loza)"), ("laundry", r"(ropa|suavizante|detergente|lavanderia|quitamanchas|desmanchador|lavadora)"),
               ("bleach", r"(blanqueador|cloro\b|lejia|hipoclorito)"), ("disinfectant", r"(desinfectante|antibacterial|bactericida|germicida)"),
               ("glass", r"(vidrios|limpiavidrios|cristales)"), ("toilet", r"(inodoro|sanitario|banos|sarro|destapa|acido muriatico)"), ("air", r"(ambientador|aromatizante de ambiente|air fresh)"),
               ("insecticide", r"(insecticida|plaguicida|mata (moscas|cucarachas|zancudos))"), ("surface", r"(multiusos|pisos|superficies|cocina|desengrasante|hornos|limpiador)")]


def detect_context(product, ing_norm=""):
    name = norm(product.get("name"))
    cat = norm(product.get("category"))
    hay = f"{name} | {cat}"
    claims = norm(" ".join(product.get("claims") or [])) if isinstance(product.get("claims"), (list, tuple)) else ""
    ctx = {"keys": set(), "out_of_scope": None, "form": None, "child": False, "baby": False, "lightening": False}
    keys = ctx["keys"]
    # out of scope ---------------------------------------------------------------------------------------------------
    cleaning_hit = _has(hay, R_CLEAN)
    if _has(hay, R_PET) and not _has(name, r"bebe|baby|nino|humano|persona"):
        ctx["out_of_scope"] = "producto para mascotas (otro modelo)"
    elif _has(name, R_SUPP) or _has(cat, r"suplement|nutricion deportiva|vitaminas"):
        ctx["out_of_scope"] = "suplemento (otro modelo)"
    elif _has(cat, r"medicamento|farmaco|medicin") and not _has(hay, r"crema|shampoo|jabon"):
        ctx["out_of_scope"] = "medicamento (fuera del alcance)"
    sub = None
    # order matters ---------------------------------------------------------------------------------------------------
    if cleaning_hit and not _has(name, r"(dental|bucal|corporal|capilar|facial|manos|shampoo|champu|desodorante|intim|bebe|piel)") :
        sub = "cleaning"
        for f, rx in CLEAN_FORMS:
            if _has(name, rx):
                ctx["form"] = f
                break
        ctx["form"] = ctx["form"] or "surface"
    elif _has(hay, R_TOOTH):
        sub = "toothpaste"
    elif _has(hay, R_MOUTH):
        sub = "mouthwash"
    elif _has(hay, R_NAIL) and not _has(name, r"crema|aceite para cuticula|serum"):
        sub = "nail"
    elif (_has(hay, R_DYE) and not _has(name, r"shampoo|champu|acondicionador|mascarilla")) or _has(name, r"(tinte|tintura|coloracion) ") or \
            (len(re.findall(r"(p-phenylenediamine|toluene-2,5-diamine|p-aminophenol|m-aminophenol|2-methylresorcinol|hydroxyethyl-p-phenylenediamine|p-fenilendiamina|toluen-2,5-diamina)", ing_norm)) >= 1
             and not _has(name, r"shampoo|champu|crema|locion|gel|jabon|desodorante|serum|mascarilla|acondicionador|protector|aceite")):
        sub = "hair_dye"
    elif _has(hay, R_SUN) and not _has(cat, r"maquillaje|makeup") and not (_has(name, r"\bbase\b|corrector|polvo|labial|bb cream") ):
        sub = "sunscreen"
    elif _has(hay, R_DEO):
        sub = "deodorant"
    elif _has(hay, R_PERF) and not _has(name, r"shampoo|crema|locion corporal|gel de ducha|jabon|desodorante"):
        sub = "perfume"
    elif _has(name, R_STYLE + r"|leave.?in|crema (para )?(peinar|pentear)|creme de pentear|sin enjuague") and not _has(name, r"shampoo|champu"):
        sub = "hair_styling"
    elif _has(hay, R_SHAM):
        sub = "shampoo"
    elif _has(hay, R_INTIM):
        sub = "intimate"
    elif _has(hay, R_MAKEUP) or _has(cat, r"maquillaje|makeup|cosmetic(s|os)"):
        sub = "makeup"
    elif _has(hay, R_COND) and not _has(name, r"crema (facial|corporal|de manos)|hidratante|serum facial"):
        sub = "hair_styling" if _has(name, R_STYLE) else "conditioner"
    elif _has(hay, R_SOAP):
        sub = "soap_gel"
    elif _has(hay, R_CREAM):
        sub = "face_body_cream"
    else:
        sub = "other_care"
    ctx["baby"] = _has(hay, R_BABY) and sub not in ("cleaning",)
    ctx["child"] = ctx["baby"]
    ctx["form"] = ctx["form"] or sub
    if ctx["baby"] and sub in ("shampoo", "conditioner", "hair_styling", "soap_gel", "face_body_cream", "other_care", "perfume", "sunscreen", "deodorant", "intimate"):
        ctx["form"] = sub
        sub = "baby_care"
    # exposure -------------------------------------------------------------------------------------------------------
    form = ctx["form"]
    rinse_forms = {"shampoo", "soap_gel", "toothpaste", "mouthwash", "hair_dye"}
    if form == "conditioner" and not _has(hay, R_RINSE_CONDITION):
        rinse = True
    elif form in rinse_forms:
        rinse = True
    elif form == "face_body_cream" and _has(name, R_FACE_WASH):
        rinse = True
    elif form == "intimate" and _has(name, r"jabon|gel|wash|limpiador"):
        rinse = True
    elif form == "cleaning" or sub == "cleaning":
        rinse = None
    else:
        rinse = False
    if sub == "cleaning":
        keys.update({"cleaning", "household"})
        keys.add("rinse_off_c")
    else:
        keys.add("personal_care")
        keys.add("rinse_off" if rinse else "leave_on")
    keys.add(form)
    keys.add(sub)
    if sub == "baby_care":
        keys.add("baby")
    if ctx["child"]:
        keys.add("baby")
    if sub in ("toothpaste", "mouthwash"):
        keys.add("oral")
    if _has(name, R_LIP) and sub in ("makeup", "face_body_cream", "baby_care", "other_care"):
        keys.add("lip"); keys.add("oral")
    if _has(hay, R_SPRAY) or _has(norm(product.get("ingredients")), r"\b(butane|isobutane|propane|dimethyl ether|hfc-152a|propano|butano)\b"):
        keys.add("spray")
    if _has(name, R_POWDER) and sub in ("makeup", "face_body_cream", "baby_care", "other_care", "sunscreen"):
        keys.add("powder")
        if _has(name, R_FACE) or sub == "makeup":
            keys.add("face_powder")
    if _has(hay, R_NAPPY):
        keys.add("nappy")
    if _has(hay, r"\b(spf|fps)\s?\d") or _has(norm(product.get("name")), r"protector|bloqueador|sunscreen"):
        keys.add("spf_claim")
    if _has(name, R_FACE) and not _has(name, r"corporal|cuerpo|body"):
        keys.add("face")
    if _has(name, r"(corporal|cuerpo|\bbody\b)") or (sub == "sunscreen" and "spray" in keys and "face" not in keys):
        keys.add("body")
    if sub == "soap_gel":
        keys.add("soap")
    if sub == "deodorant":
        keys.add("deodorant")
    if sub == "makeup":
        keys.add("makeup")
    if sub == "perfume":
        keys.add("perfume")
    if sub == "hair_dye":
        keys.add("hair_dye")
    ctx["lightening"] = _has(hay, R_DEPIG) or _has(claims, R_DEPIG)
    ctx["sub"] = sub
    ctx["rinse"] = rinse
    return ctx


def exposure_factor(ctx):
    k = ctx["keys"]
    if ctx["sub"] == "cleaning":
        base = 0.4
    else:
        base = EXPO_RINSE if "rinse_off" in k else EXPO_LEAVE
    f = base
    parts = [("rinse-off 0.4" if base == 0.4 else "leave-on 1.0")]
    if "oral" in k:
        f *= EXPO_SWALLOW
        parts.append("tragado x1.5")
    if "baby" in k:
        f *= EXPO_CHILD
        parts.append("niños x1.5")
    if "spray" in k:
        f *= EXPO_SPRAY
        parts.append("aerosol x1.3")
    return min(f, EXPO_MAX), parts


# ======================================================================================================================
# INCI extraction
# ======================================================================================================================
MARKER = re.compile(r"(?i)\b(ingredients?|ingredientes?|ingr[eé]dients?|inci|composition|composici[oó]n|composi[cç][aã]o|ingredientes cosm[eé]ticos|ingred\.)\s*[:\-–]")
TAIL = re.compile(r"(?i)(para consultar|puede contener|may contain|\(?\+/-\)?|<iln|advertenc|warnings?\b|modo de uso|how to use|directions|precauciones|ingredientes pueden variar|ingredients may vary|"
                  r"contenido neto|lote\b|lot\b|fabricado|manufactured|distribuido|importado por|registro sanitario|notificacion sanitaria|nso\b|conservar|keep out|mantener fuera)")
BENIGN = set("""aqua water agua eau glycerin glicerina dimethicone cetyl alcohol cetearyl stearic acid glyceryl stearate sodium chloride parfum fragrance fragancia aroma tocopherol tocopheryl acetate
panthenol allantoin xanthan gum carbomer triethanolamine citric lactic sorbitol sucralose saccharin mica silica talc kaolin bentonite iron oxides titanium dioxide zinc oxide petrolatum lanolin beeswax cera alba paraffin
squalane squalene jojoba shea butter aloe barbadensis glucose urea niacinamide retinol ceramide hyaluronate hyaluronic collagen keratin biotin caffeine menthol camphor eucalyptol thymol""".split())
INCI_PAT = re.compile(r"(?i)(extract|extracto|oil\b|aceite|butter|manteca|wax|cera\b|acid\b|acido|ate\b|ide\b|ine\b|ol\b|one\b|yl\b|ium\b|gum\b|glycol|glicol|alcohol|silica|silice|mica|polymer|copolymer|crosspolymer|starch|almidon|cellulose|celulosa|"
                       r"ester|ceramide|peptide|peptido|sodium|sodio|potassium|potasio|calcium|calcio|magnesium|zinc|aluminum|aluminium|iron|oxide|oxido|hydrolyzed|hidrolizad|hydrogenated|hidrogenad|tocopher|vitamin|ci ?\d{5}|^e ?\d{3}|"
                       r"^peg|^ppg|polyquaternium|dimethic|siloxane|silane|stearate|palmitate|oleate|laurate|benzoate|glyceride|betaine|betaina|sulfate|sulfato|sulfonate|phosphate|fosfato|chloride|cloruro|aqua|parfum|fragrance|fragancia|aroma|"
                       r"glycerin|glicerina|dioxido|talco|talc|sal de|polysorbate|sorbitan|lecithin|lecitina|amide|amine|amina|isononanoate|octyl|ethylhexyl|caprylic|capric|triglycerid|hectorite|bentonite|laureth|steareth|ceteth|oleth|ceteareth|panthenol|allantoin|"
                       r"urea|menthol|camphor|carbomer|xanthan|citrate|citrato|lactate|lactato|gluconate|glucoside|glucosid|benzyl|methyl|metil|ethyl|etil|propyl|butyl|butil|isopropyl|cyclo|tetra|poly|hexa|octa|deca|mono|di[a-z]{5,})")


def _clean_text(t):
    t = html.unescape(str(t or ""))
    t = re.sub(r"<[^>]*>", " ", t)
    t = t.replace("\r", " ").replace("\n", " ").replace("\u00a0", " ").replace("•", ",").replace("·", ",").replace(" | ", ",")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def extract_inci(raw):
    """Return (tokens, meta).  tokens: list of {raw, norm, pct}.  Handles marketing prefixes, HTML, Spanish/Portuguese labels."""
    t = _clean_text(raw)
    meta = {"marker": False, "dropped": 0, "pre_actives": []}
    if not t:
        return [], meta
    t = re.sub(r"(?i)\b(libres? de|libre de|free (of|from)|no contiene|sin|exento de|livre de|sem)\b[^.]{0,400}\.?", " ", t) if re.search(r"(?i)\b(libres? de|free (of|from)|no contiene|livre de)\b", t) else t
    ms = list(MARKER.finditer(t))
    if ms:
        # use the first marker that is followed by a list-like text (>= 3 commas)
        for m in ms:
            seg = t[m.end():]
            if seg.count(",") >= 3 or len(ms) == 1:
                pre = t[:m.start()]
                if "%" in pre and len(pre) < 260:
                    meta["pre_actives"] = [x for x in re.split(r"[,;]", pre) if "%" in x]
                t = seg
                meta["marker"] = True
                break
    tm = TAIL.search(t)
    if tm and tm.start() > 15:
        t = t[:tm.start()]
    if t.count(",") < 3:
        t = re.sub(r"\s[.\u2022\u00b7\-\u2013]\s", ",", t)
        t = re.sub(r"\s{2,}", ",", t)
    t = re.sub(r"(?i)\s*[\(\[]\s*(and|y|et|e)\s*[\)\]]\s*", ", ", t)   # INCI trade-mix notation "A (and) B"
    parts = re.split(r"[,;]", t)
    toks, seen = [], set()
    for p in parts + meta["pre_actives"]:
        p = p.strip(" .:-–_*\"'[]")
        p = re.sub(r"^\W+", "", p)
        p = re.sub(r"[^\w%)]+$", "", p)
        if p.count("(") < p.count(")"):
            p = p.rstrip(")")
        if not p:
            continue
        n_words = len(p.split())
        if len(p) > 80 or n_words > 9:
            meta["dropped"] += 1
            continue
        pct = None
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", p)
        if m:
            try:
                pct = float(m.group(1).replace(",", "."))
            except ValueError:
                pct = None
            p = re.sub(r"\(?\d+(?:[.,]\d+)?\s*%\)?", "", p).strip(" :-")
        n = norm(p)
        n = re.sub(r"^(and|y|e|\+)\s+", "", n)
        n = re.sub(r"[\"']", "", n).strip(" .")
        if len(n) < 2 or n in seen:
            continue
        seen.add(n)
        toks.append({"raw": p, "norm": n, "pct": pct})
    return toks, meta


def inci_like(n):
    if n in BENIGN:
        return True
    return INCI_PAT.search(n) is not None and len(n.split()) <= 7


# ======================================================================================================================
# Token -> KB matching
# ======================================================================================================================
def match_token(tok, kb):
    n = tok["norm"]
    stripped = re.sub(r"\s*\([^)]*\)", "", n).strip()
    inner = re.findall(r"\(([^)]*)\)", n)
    cands = [n, stripped] + [x.strip() for x in inner] + [n.replace("(", "").replace(")", "")] + [n.replace(" - ", ""), n.replace(" - ", "-")]
    # "aqua/water" style alternatives and slash lists
    if "/" in n:
        cands += [x.strip() for x in n.split("/")]
    hits, ids = [], set()
    for c in cands:
        for e in kb["exact"].get(c, []):
            if e["id"] not in ids:
                ids.add(e["id"]); hits.append((e, 0.95 if c == n or c == stripped else 0.85))
    if not hits:
        for rx, e in kb["rx"]:
            if rx.search(stripped) or rx.search(n):
                if e["id"] not in ids:
                    ids.add(e["id"]); hits.append((e, 0.8))
    if not hits and re.search(r"\s(and|y|e|et)\s", n):
        for part in re.split(r"\s(?:and|y|e|et)\s", n):
            part = part.strip()
            if len(part) < 4:
                continue
            for e in kb["exact"].get(part, []):
                if e["id"] not in ids:
                    ids.add(e["id"]); hits.append((e, 0.8))
            for rx, e in kb["rx"]:
                if e["id"] not in ids and rx.search(part):
                    ids.add(e["id"]); hits.append((e, 0.75))
    return hits


def _ctx_mult(entry, keys):
    c = entry.get("ctx") or {}
    if not c:
        return 1.0
    m, seen = 1.0, False
    for k, v in c.items():
        if k == "_default":
            continue
        if k in keys:
            m *= v
            seen = True
    if not seen and "_default" in c:
        m *= c["_default"]
    return m


def _cond(spec, keys):
    """spec 'a&b' = all of a and b in keys."""
    return all(p in keys for p in spec.split("&"))


def _rules(entry, keys):
    """Return list of triggered dicts {effect, cap, why, date?}."""
    out = []
    for r in entry.get("rules", []):
        eff = r["effect"]
        if eff == "prohibited":
            out.append(r)
        elif eff == "restricted_if":
            if any(_cond(x, keys) for x in r["if"]):
                out.append(r)
        elif eff == "restricted_unless":
            ok = False
            for a in r["allowed"]:
                if a in keys and not (a == "deodorant" and "spray" in keys):
                    ok = True
            if "personal_care" in keys and not ok:
                out.append(r)
        elif eff == "dated_ban_if":
            if any(_cond(x, keys) for x in r["if"]):
                out.append(r)
        elif eff == "dated_ban":
            out.append(r)
    return out


# declared-percentage limits (kb id -> (max %, label)).  Only where the Annex gives a single flat figure we verified online.
LIMITS = {"emhc": 10.0, "octocrylene": 10.0, "avobenzone": 5.0, "homosalate": 7.34, "phenoxyethanol": 1.0, "ppd": 2.0, "resorcinol": 1.25, "zno": 25.0, "triclosan": 0.3, "bp3": 6.0,
          "salicylic": 3.0, "kojic": 1.0, "retinol": 0.3, "methylparaben": 0.8, "propylparaben": 0.14, "triclocarban": 0.2}


# ======================================================================================================================
# Registration (INVIMA NSO)
# ======================================================================================================================
NSO_RX = re.compile(r"(?i)\bNSO[A-Z]{0,2}\s?\d{4,6}\s?-\s?\d{2}\s?[A-Z]{2}\b")


def registration(product):
    est = product.get("invima_estado")
    inv = product.get("invima")
    if not est and isinstance(inv, dict):
        est = inv.get("estado")
    text = f"{product.get('name') or ''} {product.get('ingredients') or ''} {product.get('description') or ''}"
    m = NSO_RX.search(text)
    if est:
        e = norm(est)
        if e.startswith("vigente"):
            return {"status": "vigente", "code": m.group(0) if m else None, "label": "Notificado ante INVIMA (vigente)"}
        return {"status": "vencido" if "vencid" in e else "otro", "code": m.group(0) if m else None, "label": "Notificación INVIMA %s" % est.lower()}
    if m:
        return {"status": "codigo_en_texto", "code": m.group(0), "label": "Código NSO visible en el texto (no verificado en INVIMA)"}
    return {"status": "no_visible", "code": None, "label": "sin notificación INVIMA visible"}


# ======================================================================================================================
# Benefits
# ======================================================================================================================
def fluoride_ppm(text):
    t = norm(text)
    best = None
    for m in re.finditer(r"(\d{3,4}(?:[.,]\d{3})?)\s*ppm", t):
        v = m.group(1).replace(",", "").replace(".", "")
        try:
            v = int(v)
        except ValueError:
            continue
        if 100 <= v <= 6000:
            best = max(best or 0, v)
    m = re.search(r"(0[.,]\d{1,3})\s*%\s*(?:de\s*)?(?:f\b|fluor|fluoride|fluoruro)", t)
    if m:
        best = max(best or 0, int(round(float(m.group(1).replace(",", ".")) * 10000)))
    m = re.search(r"(0[.,]\d{1,3})\s*%\s*(?:sodium monofluorophosphate|mfp|monofluorofosfato)", t)
    if m:
        best = max(best or 0, int(round(float(m.group(1).replace(",", ".")) * 10000 * 0.1319)))
    return best


def spf_info(text):
    t = norm(text)
    m = re.search(r"\b(?:spf|fps|fp)\s?[-:]?\s?(\d{1,3})\s?\+?", t)
    spf = int(m.group(1)) if m else None
    uva = bool(re.search(r"(uva|pa\+|amplio espectro|broad spectrum|uva circle|espectro amplio|protecao uva|proteccion uva)", t))
    return spf, uva


# ======================================================================================================================
# Main
# ======================================================================================================================
def _band(score):
    for lim, name in BANDS:
        if score >= lim:
            return name
    return "Malo"


CLASS_PRIORITY = ["cmr", "endocrine", "allergen_preservative", "sensitizer", "iarc", "respiratory", "corrosive", "irritant", "pfas", "environmental", "microplastic", "allergen_fragrance", "restricted_use", "prohibited_eu", "info"]


def _primary_class(cls):
    for c in CLASS_PRIORITY:
        if c in cls:
            return c
    return cls[0]


def _src_urls(entry, kb):
    return [kb["sources"].get(s, s) for s in entry.get("src", [])]


def score_care(product):
    product = product or {}
    kb = load_kb()
    reasons, caps, benefits, hazards, pflags, notes = [], [], [], [], [], []
    ing_norm = norm(_clean_text(product.get("ingredients") or product.get("ingredients_text") or ""))
    ctx = detect_context(product, ing_norm)
    keys, sub = ctx["keys"], ctx["sub"]
    reg = registration(product)
    base = dict(score=None, band="Sin datos", subcategory=sub, form=ctx["form"], exposure=None, hazards=hazards, ingredient_notes=notes, personal_flags=pflags, benefits=benefits,
                registration=reg, reasons=reasons, confidence=0.0, caps=caps, n_ingredients=0, n_recognized=0, version=VERSION, kb_version=kb["version"])
    if ctx["out_of_scope"]:
        reasons.append("Sin puntaje: " + ctx["out_of_scope"] + ".")
        base["subcategory"] = "fuera_de_alcance"
        return base
    raw = product.get("ingredients") or product.get("ingredients_text") or ""
    toks, meta = extract_inci(raw)
    n_like = sum(1 for t in toks if inci_like(t["norm"]))
    matched = []
    for t in toks:
        hs = match_token(t, kb)
        matched.append((t, hs))
    n_kb = sum(1 for t, hs in matched if hs)
    n_recog = sum(1 for t, hs in matched if hs or inci_like(t["norm"]))
    base["n_ingredients"], base["n_recognized"] = len(toks), n_recog
    if not toks or n_recog < MIN_TOKENS or n_recog / max(len(toks), 1) < 0.4:
        reasons.append("Sin datos: no hay lista INCI utilizable (%d ingredientes reconocidos). No se muestra puntaje de color." % n_recog)
        if reg["status"] == "no_visible" and ctx["lightening"]:
            reasons.append("Producto aclarante sin notificación INVIMA visible: patrón de fraude conocido (mercurio, esteroides, hidroquinona).")
        return base

    n_base = sum(1 for t in toks if t["norm"] in BENIGN or re.match(r"(aqua|water|agua|eau)", t["norm"]))
    n_haz_pro = sum(1 for t, hs in matched for e, c in hs if "prohibited_eu" in e["cls"] or "cmr" in e["cls"])
    if n_base == 0 and n_haz_pro >= 3:
        reasons.append("Sin datos: el texto parece una lista de 'libre de…' (declaraciones sin ingredientes reales), no una lista INCI.")
        return base
    expo, expo_parts = exposure_factor(ctx)
    base["exposure"] = {"factor": round(expo, 2), "parts": expo_parts}
    pens = []          # (penalty, fact_flag) fact_flag=True -> not diminished
    allergen_raw = []  # (token, entry, pen_raw)
    fragrance_present, allergen_names = False, []
    cap_legal = False
    food_hits, comedo, microplastic_hit, has_fluoride, uv_filters, mineral_uv, mix_warn = [], [], False, False, [], [], []
    seen_hazard = set()
    for tok, hs in matched:
        for e, conf in hs:
            eid = e["id"]
            if eid in seen_hazard:
                continue
            seen_hazard.add(eid)
            cls = e["cls"]
            note = e.get("note") or ""
            mult = _ctx_mult(e, keys)
            conf_h = conf * (0.85 if e["verified"] == "memory-unverified" else 1.0)
            trig = _rules(e, keys)
            rule_txt, rule_cap, rule_pen = None, False, None
            for r in trig:
                if r["effect"] == "prohibited":
                    rule_txt, rule_cap, rule_pen = e["why_es"], True, 30.0
                    break
                if r["effect"] in ("restricted_if", "restricted_unless"):
                    rule_txt, rule_cap = r["why"], bool(r.get("cap"))
                    rule_pen = WRONG_USE_BASE if rule_cap else WRONG_USE_SOFT
                    break
                if r["effect"] in ("dated_ban_if", "dated_ban"):
                    rule_txt, rule_cap, rule_pen = r.get("why") or e["why_es"], False, max(e["sev"], 3.0)
            h = dict(inci=tok["raw"], kb_id=eid, canonical=e["inci"], class_=None, classes=cls, why=e["why_es"], source=_src_urls(e, kb), confidence=round(conf_h, 2),
                     penalty=0.0, eu_limit=e.get("eu", {}).get("limit") or e.get("eu", {}).get("reach") or e.get("eu", {}).get("note"), limit_context=bool(e.get("eu")), rule=rule_txt,
                     verified=e["verified"], evidence=e["evidence"], status=e["status"])
            # declared percentage above limit
            if tok.get("pct") is not None and eid in LIMITS and tok["pct"] > LIMITS[eid]:
                h["rule"] = "Concentración declarada %.2f %% supera el límite UE (%s %%)." % (tok["pct"], LIMITS[eid])
                rule_pen, rule_cap, rule_txt = WRONG_USE_BASE, True, h["rule"]
            if "fluoride" == note:
                has_fluoride = True
            if note == "uva_filter":
                uv_filters.append(("UVA", e["inci"]))
            if note == "mineral_uv":
                mineral_uv.append(e["inci"])
            if note.startswith("food_allergen:"):
                food_hits.append((note.split(":")[1], tok["raw"]))
            if note == "comedogenic":
                comedo.append(tok["raw"])
            if note.startswith("mix_warning"):
                mix_warn.append(note.split(":")[1])
            if "microplastic" in cls:
                microplastic_hit = True
            if "allergen_fragrance" in cls and e["id"].startswith("frag_"):
                allergen_names.append((tok["raw"], e))
            if e["id"] == "fragrance_generic":
                fragrance_present = True
            if "uv" in e["id"] or eid in ("bp3", "octocrylene", "emhc", "avobenzone", "homosalate", "ethylhexyl_salicylate", "dhhb", "benzophenone_other"):
                uv_filters.append(("UV", e["inci"]))
            # penalty ---------------------------------------------------------------------------------------------------
            if rule_pen is not None and rule_txt:
                pen = rule_pen
                fact = True
                h["class_"] = "prohibited_eu" if any(r["effect"] == "prohibited" for r in trig) else ("restricted_use" if rule_cap or "restricted_use" in cls else cls[0])
                if rule_cap:
                    cap_legal = True
                if e["status"] == "prohibited_eu_dated" or any(r["effect"] in ("dated_ban_if", "dated_ban") for r in trig):
                    h["class_"] = "restricted_use"
                    fact = False
                    pen = max(e["sev"], 3.0) * mult * expo
            else:
                sev = e["sev"] if _primary_class(cls) != "info" else 0.0
                pen = sev * mult
                fact = False
                if e["id"].startswith("frag_"):
                    allergen_raw.append((h, pen))
                    continue
                pen *= expo
                h["class_"] = _primary_class(cls)
            h["penalty"] = round(pen, 2)
            if h["class_"] is None:
                h["class_"] = _primary_class(cls)
            if pen > 0 or h["class_"] not in ("info",):
                if pen > 0 or h["class_"] in ("prohibited_eu", "restricted_use"):
                    hazards.append(h)
                else:
                    notes.append(h)
            elif e.get("eu"):
                notes.append(h)
            if pen > 0:
                pens.append((pen, fact))
            # personal flags --------------------------------------------------------------------------------------------
            pat = e.get("patch")
            pers = e.get("personal") or {}
            if pat and e["id"] != "fragrance_generic" and not e["id"].startswith("frag_"):
                pflags.append(dict(profile="contact_allergy", level="avoid" if (rule_cap and "leave_on" in keys) else "caution", inci=tok["raw"], prevalence_pct=pat.get("pct"), basis=pat.get("what"),
                                   source=pat.get("src"), why="Alérgeno de contacto frecuente en pruebas de parche." if pat.get("pct") else "Alérgeno de contacto conocido."))
            elif any(c in cls for c in ("allergen_preservative", "sensitizer")):
                pflags.append(dict(profile="contact_allergy", level="caution", inci=tok["raw"], prevalence_pct=None, basis="sensibilizante conocido (sin cifra de prevalencia verificada)", source=None,
                                   why=e["why_es"]))
            if pers.get("pregnancy"):
                pflags.append(dict(profile="pregnancy", level=pers["pregnancy"], inci=tok["raw"], prevalence_pct=None, basis="vitamina A tópica", source="reg2024_996",
                                   why="Vitamina A (retinoides): la UE exige el aviso de ingesta diaria; en embarazo consulte a su médico."))
            if eid in ("sls", "alcohol_denat", "propylene_glycol", "lanolin"):
                pflags.append(dict(profile="eczema_sensitive_skin", level="caution", inci=tok["raw"], prevalence_pct=None, basis="irritante / sensibilizante frecuente", source=None, why=e["why_es"]))
    # fragrance allergens: cap and context ---------------------------------------------------------------------------------
    if fragrance_present and not allergen_raw and "toothpaste" not in keys:
        fm = _ctx_mult(kb["by_id"]["fragrance_generic"], keys) * _ctx_mult(kb["by_id"]["frag_linalool"], keys)
        if fm > 0:
            pens.append((FRAG_FLOOR * fm * expo, False))
            notes.append(dict(inci="fragancia/parfum", kb_id="fragrance_generic", canonical="Parfum", class_="allergen_fragrance", classes=["allergen_fragrance"],
                              why="Fragancia sin alérgenos declarados: se aplica un piso pequeño para no premiar listas vagas (regla: sin premio por INCI corto o vago).",
                              source=[], confidence=0.7, penalty=round(FRAG_FLOOR * fm * expo, 2), eu_limit=None, limit_context=False, rule=None, verified="design", evidence="design", status="info"))
    if allergen_raw:
        tot = sum(p for _, p in allergen_raw)
        if fragrance_present:
            tot = max(tot, FRAG_FLOOR)
        scale = min(1.0, ALLERGEN_CAP / tot) if tot > 0 else 1.0
        if fragrance_present and sum(p for _, p in allergen_raw) < FRAG_FLOOR:
            scale = FRAG_FLOOR / sum(p for _, p in allergen_raw)
        for h, p in allergen_raw:
            pen = p * scale * expo
            h["penalty"] = round(pen, 2)
            h["class_"] = "allergen_fragrance"
            if pen > 0:
                pens.append((pen, False))
            hazards.append(h)
    # sort hazards by penalty
    # personal flags: fragrance allergens & fragrance in general ----------------------------------------------------------------
    if allergen_names:
        top = sorted(allergen_names, key=lambda x: -((x[1].get("patch") or {}).get("pct") or {"strong": 3, "medium": 2, "weak": 1}.get(x[1].get("tier"), 1) * 0.1))
        names = ", ".join(sorted({n for n, _ in top})[:6])
        pf_pct = max([((e.get("patch") or {}).get("pct") or 0) for _, e in allergen_names] + [0])
        pflags.append(dict(profile="sensitive_skin", level="caution", inci="alérgenos de fragancia (%d): %s" % (len(allergen_names), names), prevalence_pct=pf_pct or None,
                           basis="mezcla de fragancias I 8,7 % (NACDG 2023-24); lista UE de 81 alérgenos", source="nacdg_2023_24",
                           why="Contiene %d alérgenos de fragancia de declaración obligatoria en la UE; solo relevante para piel sensible o alérgica." % len(allergen_names)))
    if fragrance_present or allergen_names:
        pflags.append(dict(profile="fragrance_free", level="avoid", inci="fragancia/parfum" if fragrance_present else "alérgenos de fragancia", prevalence_pct=None, basis="preferencia sin fragancia",
                           source=None, why="Contiene fragancia."))
    if comedo:
        pflags.append(dict(profile="acne_prone", level="info", inci=", ".join(comedo[:4]), prevalence_pct=None, basis="comedogenicidad (modelo de conejo; evidencia humana inconsistente)", source="jaad_comedo",
                           why="Informativo: ingrediente con alta calificación comedogénica en el modelo animal; no se usa para puntuar."))
    for fa, nm in food_hits:
        pflags.append(dict(profile="food_allergy:" + fa, level="info", inci=nm, prevalence_pct=None, basis="ingrediente de origen alimentario", source=None,
                           why="Ingrediente de origen alimentario (informativo para alergia alimentaria)."))
    if "baby" in keys and (fragrance_present or allergen_names):
        pflags.append(dict(profile="children", level="caution", inci="fragancia en producto infantil", prevalence_pct=None, basis="Kemiluppen: perfume + extractos alergénicos peor en productos infantiles", source="kemiluppen",
                           why="Fragancia en producto para niños: se pondera x2 en la puntuación general."))

    # ---- aggregate ---------------------------------------------------------------------------------------------------------
    facts = sorted([p for p, f in pens if f], reverse=True)
    risks = sorted([p for p, f in pens if not f], reverse=True)
    total = sum(facts) + K_SCALE * sum(p * (DIMINISH ** k) for k, p in enumerate(risks))
    start = TOOTHPASTE_BASE if sub == "toothpaste" else 100.0
    score = start - total
    # ---- benefits ----------------------------------------------------------------------------------------------------------
    ftext = f"{product.get('name') or ''} {raw} {' '.join(product.get('claims') or []) if isinstance(product.get('claims'), (list, tuple)) else ''}"
    if sub == "toothpaste":
        ppm = fluoride_ppm(ftext)
        if has_fluoride and ppm and ppm >= 1000:
            score += FLUORIDE_BONUS
            lo = "1000-1500 ppm" if ppm <= 1500 else "más de 1500 ppm (sobre el máx. UE de 1500 ppm de F)"
            benefits.append(dict(kind="fluoruro", ppm=ppm, note="Fluoruro declarado %d ppm: %s (≥1000 ppm previene caries; 1350-1500 ppm para ≥7 años)." % (ppm, lo)))
            if ppm > 1500:
                benefits[-1]["warning"] = True
        elif has_fluoride and ppm:
            score += FLUORIDE_NOPPM
            benefits.append(dict(kind="fluoruro", ppm=ppm, note="Contiene fluoruro pero solo %d ppm (< 1000 ppm): beneficio anticaries limitado." % ppm))
        elif has_fluoride:
            score += FLUORIDE_NOPPM
            benefits.append(dict(kind="fluoruro", ppm=None, note="Contiene fluoruro; ppm no declarado (beneficio completo requiere ≥ 1000 ppm)."))
        else:
            benefits.append(dict(kind="sin_fluoruro", ppm=None, note="Sin fluoruro identificable: no se puede esperar efecto anticaries."))
            reasons.append("Dentífrico sin fluoruro identificable (el beneficio anticaries requiere ≥ 1000 ppm).")
    if sub == "sunscreen" or "sunscreen" in keys or _has(norm(product.get("name")), R_SUN):
        spf, uva = spf_info(ftext)
        if spf or uva:
            benefits.append(dict(kind="spf", spf=spf, uva=uva, note="Declara SPF %s%s (información; no cambia el puntaje)." % (spf or "?", " y protección UVA" if uva else "")))
        if sub == "sunscreen" and not uv_filters and not mineral_uv:
            reasons.append("No se identifica ningún filtro UV en la lista: puede estar incompleta.")
    if "deodorant" in keys and any(h["kb_id"] == "aluminium_salts" for h in hazards):
        benefits.append(dict(kind="aviso", note="Contiene sales de aluminio (antitranspirante): aviso informativo; SCCS las considera seguras dentro de los límites."))
    if microplastic_hit:
        dd = "16 oct 2027" if "rinse_off" in keys else ("16 oct 2029" if "leave_on" in keys and "makeup" not in keys else "16 oct 2035")
        benefits.append(dict(kind="microplasticos", note="Posible microplástico sintético (INCI no permite confirmarlo). Reg. UE 2023/2055: prohibido en este tipo de producto desde %s (nota informativa)." % dd))
    for mw in sorted(set(mix_warn)):
        benefits.append(dict(kind="advertencia_mezcla", note="Producto con %s: nunca mezclar con amoníaco ni con otros limpiadores ácidos (libera gases tóxicos)." % ("cloro" if mw == "bleach" else "ácido")))
    # ---- caps --------------------------------------------------------------------------------------------------------------
    score = max(0.0, min(100.0, score))
    if cap_legal and score > CAP_LEGAL:
        score = CAP_LEGAL
        caps.append("legal<=49")
    if len(toks) < MIN_FULL and score > CAP_SHORT:
        score = CAP_SHORT
        caps.append("lista_corta<=74")
        reasons.append("Lista de solo %d ingredientes: no se puede asegurar que esté completa; no alcanza 'Excelente'." % len(toks))
    if ctx["lightening"] and reg["status"] in ("no_visible", "vencido", "otro") and any(h["kb_id"] in ("hydroquinone", "mercury", "kojic") for h in hazards):
        score = min(score, CAP_DEPIG)
        caps.append("aclarante_sin_notificacion<=24")
        reasons.append("Producto aclarante con ingrediente restringido y sin notificación INVIMA vigente visible (patrón de fraude conocido).")
    elif ctx["lightening"] and reg["status"] == "no_visible":
        reasons.append("Producto aclarante sin notificación INVIMA visible: verifique el código NSO antes de usar.")
    score = int(round(score))
    # ---- reasons -----------------------------------------------------------------------------------------------------------
    reasons.insert(0, "Exposición %s (%s)." % (str(round(expo, 2)), ", ".join(expo_parts)))
    pro = [h for h in hazards if h["class_"] == "prohibited_eu"]
    wrong = [h for h in hazards if h["class_"] == "restricted_use" and h.get("rule")]
    for h in pro:
        reasons.append("Prohibido en la UE: %s." % h["canonical"])
    for h in wrong:
        reasons.append("Uso restringido: %s — %s" % (h["canonical"], h["rule"]))
    top = sorted([h for h in hazards if h["penalty"] > 0 and h["class_"] not in ("prohibited_eu",)], key=lambda h: -h["penalty"])[:3]
    if top:
        reasons.append("Mayores aportes: " + "; ".join("%s (%s, -%.1f)" % (h["canonical"], h["class_"], h["penalty"]) for h in top) + ".")
    if allergen_names:
        reasons.append("%d alérgenos de fragancia declarados (aviso solo para piel sensible)." % len(allergen_names))
    if not hazards:
        reasons.append("No se identificaron ingredientes de preocupación en la base de conocimiento (no equivale a 'seguro': lista %d ingredientes, %d reconocidos)." % (len(toks), n_recog))
    reg_txt = reg["label"]
    if reg["status"] == "no_visible":
        reasons.append("Registro: " + reg_txt + " (la base INVIMA enlazada es parcial; no se penaliza).")
    else:
        reasons.append("Registro: " + reg_txt + ".")
    # ---- confidence --------------------------------------------------------------------------------------------------------
    cov = n_recog / max(len(toks), 1)
    conf = 0.55 * cov + 0.3 * min(1.0, len(toks) / 15.0) + 0.15 * (0.0 if sub in ("other_care",) else 1.0)
    if meta["dropped"] > 3:
        conf -= 0.1
    conf = max(0.05, min(1.0, conf))
    # order hazards
    hazards.sort(key=lambda h: (-(h["class_"] == "prohibited_eu"), -h["penalty"]))
    pflags.sort(key=lambda p: (-(p["prevalence_pct"] or 0), {"avoid": 0, "caution": 1, "info": 2}.get(p["level"], 3)))
    for h in hazards + notes:
        h["class"] = h.pop("class_")
    base.update(score=score, band=_band(score), confidence=round(conf, 2))
    return base


if __name__ == "__main__":  # python3 score_care.py product.json
    import sys
    data = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else json.load(sys.stdin)
    print(json.dumps(score_care(data), ensure_ascii=False, indent=2))
