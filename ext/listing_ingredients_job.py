"""Fill empty products.ingredients from the explicit "Ingredientes:" section of store listing text we already hold
(description + spec fields, HTML allowed). All domains (food, pet, supplement, personal care, cleaning). No network.
Strict by design (a wrong value is worse than none): explicit full-list heading only, the list must be complete and
list-shaped, listings of one barcode must not contradict each other, name-matched listings are never used.
Never overwrites; every write is recorded with the old value in cpdb.ingredients_fill_log.

  python ext/listing_ingredients_job.py [--dry] [--show N]          (DATABASE_URL)
  python ext/listing_ingredients_job.py --input rows.json [--show N] (offline: {"rows":[{ean,source,k,v}]}, no writes)
"""
import argparse, collections, json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inci_parse import fold, html_to_text

# stores whose "Ingredientes" block is a highlighted-actives blurb, not the label list
BAD_SOURCE = {"dl_dermaexpress_com_mx"}
# keys whose text is never a full ingredient list
BAD_KEY = re.compile(r"(?i)principio|activo|material|nutri|allergen|alergen|label|receta")

_H = r"(?:(?:lista|listado) (?:completa )?de )?(?P<%s>ingredientes(?: completos)?|ingredients|inci)"
# a spec field whose NAME is the heading (VTEX "Componentes"): its value is the list itself, with no heading inside
LIST_KEY = re.compile(r"(?i)^\s*(componentes|ingredientes?|composici[oó]n|inci)\s*:?\s*$")
NAMED_FIELDS = True  # checked on 80 dry-run samples, 2026-12-27
# analysis tables filed under such a field are not ingredient lists
ANALYSIS = re.compile(r"\b(min|max|minimo|maximo|humedad|cenizas?|fibra cruda|proteina cruda|grasa cruda)\b")

# "Ingredientes:" anywhere, or the word alone on its own line
HEAD = re.compile(r"(?:\b" + _H % "h" + r"[ \t]*:|(?:^|(?<=\n))[ \t]*" + _H % "g" + r"[ \t]*(?=\n|$))")
# a heading that only announces highlighted / active ingredients never counts
BEFORE_BAD = re.compile(r"(principales|otros|other|activos?|destacados|clave|key|algunos|nuestros|sus|los|con|de)[ \t]*$")

SECTION = re.compile(
    r"\b(analisis (?:garantizado|proximal|calculado)|garantia (?:nutricional|de analisis)|componentes analiticos|guaranteed analysis|"
    r"informacion nutricional|tabla nutricional|nutrition facts|modo de (?:uso|empleo|preparacion|aplicacion)|forma de (?:uso|consumo|preparacion)|"
    r"como (?:usar|usarlo|se usa|preparar)|instrucciones|preparacion\s*:|uso(?:s)?(?: recomendado| sugerido| adicionales)?\s*:|sugerencias?|"
    r"recomendaciones|indicaciones|precaucion|precauciones|advertencias?|contraindicaciones|beneficios|caracteristicas|presentacion|"
    r"contenido(?: neto| energetico)?\s*:|peso neto|registro (?:sanitario|invima|ica)|reg\.? (?:san|ica)|notificacion sanitaria|nsoc|invima|"
    r"fabricado|fabricante|elaborado|importado|distribuido|conservese|conservacion|consevar|conservar|mantener|mantengase|almacenar|"
    r"almacenamiento|vida util|frecuencia|dosis|dosificacion|racion|tabla de|alimentacion diaria|calorias|energia metabolizable|"
    r"composici\S*(?:\s+garantizada)?\s*:|proteina (?:cruda|bruta)|presen\w*\s*$|contenido calorico|pais de origen|origen\s*:|marca\s*:|descripcion|garantia|directions|warnings?|how to use|storage|"
    r"alergenos?|informacion de alergenos|puede contener|contiene\s*:|formula macho|todas nuestras)\b")

PROSE = re.compile(
    r"\b(ayuda\w*|proporciona\w*|brinda\w*|permite\w*|ideal|gracias|contribuy\w+|favorece\w*|disfruta|descubre|ofrece|conocid[oa]|"
    r"que|para|tu|tus|su|sus|nuestr\w+|este|esta|estos|estas|son|esta elaborado|formulad\w+|compuesto por|combinacion|mezcla (?:unica|"
    r"especial|potente|balanceada)|entre otros|entre otras|etc|y mas|y otros|principales|ademas|cuida\w*|aporta\w*|mejora\w*|"
    r"previene\w*|reduce\w*|contiene una|rico en|libre de)\b")
RECIPE = re.compile(r"\b(tazas?|cucharad\w*|cucharadit\w*|al gusto|pizca|dientes? de ajo|picad[oa]s?|rodajas|filetes?|julianas|"
                    r"en cubos|unidades? de|libras?|sazona|sazonar|sazonamos|sarten)\b")
NOT_FULL = re.compile(r"\b(excipientes?|c\.?s\.?p|c\.?b\.?p|cada (?:\d|tableta|capsula|sobre|porcion|ml)|principio activo|ingrediente activo)\b|\.\.\.|…|[{}<>=]|https?:|www\.")


BASE = re.compile(r"\b(agua|aqua|water|sal|salt|azucar\w*|sugar|glucosa|harina|flour|leche|milk|carne|pollo|salmon|cerdo|maiz|arroz|trigo|mani|"
                  r"aceite vegetal|oleina|conservant\w*|preservant\w*|antioxidante\w*|sorbato|benzoato|estearato|fragan\w*|parfum|perfume|"
                  r"phenoxyethanol|fenoxietanol|ci \d+|emulsi\w+|regulador|acidulante|dimethicone|talc\w*|wax|isododecane|"
                  r"celulosa|cellulose|maltodextrina|cacao|cloruro\\w*|sulfato\\w*|carbonato|taurina)\b")


def split_items(s):
    """Split at top-level commas / semicolons / bullets (commas inside brackets or decimals do not count)."""
    out, cur, depth = [], "", 0
    for i, c in enumerate(s):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        if depth == 0 and c in ",;•" and not (c == "," and i and s[i - 1].isdigit() and s[i + 1:i + 2].isdigit()):
            out.append(cur); cur = ""
        else:
            cur += c
    out.append(cur)
    return [x.strip(" .*") for x in out if x.strip(" .*")]


def _stop_line(f):
    """A line that starts a new section (or an obvious sentence) and therefore ends the list."""
    m = SECTION.search(f)
    return bool(m and m.start() <= 3) or bool(re.match(r"[^,()]{2,45}:", f))


def segment(after):
    """The text block that follows the heading. Returns (segment, ok_end): ok_end = the list visibly ends."""
    lines = [l.strip(" \t") for l in after.split("\n")]
    while lines and not lines[0].strip(" :.-•*"):
        lines.pop(0)
    if not lines:
        return "", False
    first = lines[0].lstrip(" :-•*")
    rest = lines[1:]
    if len(split_items(first)) >= 3:                      # normal one-paragraph list
        seg = first
        while rest and seg.rstrip().endswith((",", " y", "(")):
            seg += " " + rest.pop(0)
        nxt = next((l for l in rest if l), "")
        if nxt and not seg.rstrip().endswith(".") and not _stop_line(fold(nxt)) and rest and rest[0]:
            return "", False                               # list may continue on the next line: do not guess
    else:                                                  # one ingredient per line
        items = []
        for l in [first] + rest:
            s = l.strip(" :-•*")
            if not s:
                if items:
                    nxt = True
                continue
            if _stop_line(fold(s)):
                break
            if len(s) > 70 or len(s.split()) > 8:
                return "", False
            items.append(s.rstrip(",;. "))
        seg = ", ".join(items)
    m = SECTION.search(fold(seg))
    if m:
        seg = seg[:m.start()]
    if seg.count("|") > 1:
        return "", False
    return seg.split("|")[0].strip(), True


def check(seg):
    """Return the cleaned list, or a rejection reason as (None, reason)."""
    seg = re.sub(r"\s+", " ", seg).strip(" .,;:-–|•*")
    f = fold(seg)
    if not 25 <= len(seg) <= 3500:
        return None, "length"
    if seg.count("(") != seg.count(")") or seg.count("[") != seg.count("]"):
        return None, "brackets"
    if re.search(r"&[a-z]+;|\w- \w|\bpreparacion\b", f):
        return None, "dirty_or_recipe"
    # a full list names at least one base ingredient / additive; "highlighted actives" blurbs do not
    if not BASE.search(f):
        return None, "highlights_only"
    if "sacarina sodica alcohol" in f:      # carulla mouthwash blurb: separators lost and solvent base missing
        return None, "garbled"
    if NOT_FULL.search(f):
        return None, "not_full"
    # standard label wording inside real lists is not marketing
    if PROSE.search(re.sub(r"para (?:preservar(?: la)?(?: frescura)?|(?:mantener (?:la )?)?frescura|conservar(?: la frescura)?)", "", f)):
        return None, "prose"
    if RECIPE.search(f) or re.match(r"\d", f):
        return None, "recipe"
    if re.search(r"\b(activos?|inactivos?)\s*:", f):
        return None, "actives"
    if re.match(r"[^,(]{0,50}:", f):
        return None, "label_prefix"
    items = split_items(seg)
    if any(re.match(r"(otros?|others?|mas|more|tecnologia|complejo patentado)\b", fold(i)) for i in items):
        return None, "partial_list"
    if len(items) < 4:
        return None, "few_items"
    bare = [re.sub(r"[\(\[].*[\)\]]", "", i).strip() for i in items]
    if any(len(b.split()) > 9 or len(b) > 75 for b in bare):
        return None, "long_item"
    if any(re.search(r"(?<!\b\w)(?<!\bvit)(?<!\bsp)(?<!\bspp)\. +[A-ZÁÉÍÓÚ][a-záéíóú]+ [a-záéíóú]+ [a-záéíóú]+", i) for i in items):
        return None, "sentence_inside"
    return seg, "ok"


def extract(text):
    """All distinct candidate lists in one text field -> (list or None, reason)."""
    t = html_to_text(text) if "<" in text else text.replace("\xa0", " ").replace("\r", "\n")
    t = re.sub(r"[ \t]+", " ", re.sub(r"(?<=[a-záéíóú.)])(?=Ingredientes\s*:)", "\n", t))
    t = re.sub(r"(?<=[.:]);|; ?(?=Ingredientes\b)", "\n", t)
    ft = fold(t)
    found, reason = [], "no_heading"
    for m in HEAD.finditer(ft):
        if BEFORE_BAD.search(ft[max(0, m.start() - 20):m.start("h" if m.group("h") else "g")].rstrip(" :")):
            reason = "partial_heading"; continue
        after = t[m.end():m.end() + 4000]
        seg, ok_end = segment(after)
        if not ok_end:
            reason = "open_end"; continue
        got, why = check(seg)
        if got is None:
            reason = why; continue
        # cut-off guard: a list that runs into the very end of the field must be visibly closed (. ) ])
        tail = re.sub(r"\s+", " ", t[m.end():]).strip(' \n\t:;-•*"')
        last = re.findall(r"[a-z0-9]+", fold(got))[-1:] or [""]
        if tail.rstrip(" .;,:").endswith(got[-25:]) and not tail.endswith((".", ")", "]")) and not (
                (last[0] in VOCAB or last[0].isdigit()) and not 244 <= len(text) <= 256 and words_ok(got) >= 0.85):
            reason = "truncated"; continue
        found.append(got)
    if not found:
        return None, reason
    if len(found) > 1 and any(similar(found[0], x) < 0.6 for x in found[1:]):
        return None, "two_lists"                            # multi-product pack or two variants in one text
    return max(found, key=len), "ok"


# ---- a field that IS the ingredient list (VTEX "Componentes" / "Ingredientes"): the store already isolated it, so it is not judged
# like free text (2026-12-28: 1,822 products lacked ingredients while their Carulla list was held, rejected for having no final period)
VOCAB = set()          # words seen in 3+ stored lists; filled by main(), empty = the vocabulary rules are off (never accept)
VAGUE = re.compile(r"\b(etc|ver (?:la )?(?:etiqueta|empaque|tabla)|segun|varios|n/?a|no aplica|aminoacidos|electrolitos|bcaa|superalimento|variad[oa]s?|surtid[oa]s?|"
                   r"consultar|informacion|producto|marca|presentacion|importad[oa]|delicios[oa]|sabor unico|calidad|material|plastico|algodon|poliester|acero|vidrio|"
                   r"carton|bateria|cable|manual|unidad(?:es)?|piezas?)\b")
TAIL = re.compile(r"[\s.;,]*\b(puede contener|contiene (?:trazas|gluten|soya|soja|leche|lactosa|pescado|huevo|mani|tartrazina|sulfitos|lacteos)|contiene:|fenilcetonuricos|alergenos?|"
                  r"libre de|sin gluten|elaborad[oa] en|procesad[oa] en|producid[oa] en|registro|conservese|mantener|modo de|informacion nutricional).*$")


# wording that is normal INSIDE a full list but looked like prose (2026-12-29: 185 complete store lists refused): "Sal <1%", "chocolate 58% min",
# "sustancias para tratamiento de las harinas", "maiz para palomitas", "contiene 2% o menos de"
BENIGN = re.compile(r"<\s*\d+(?:[.,]\d+)?\s*%|(?:min|max)(?:imo)?\.?(?=\s*[(,;)])|(?:sustancias?|agentes?|mezclas?|enzimas?|condimentos?|mejorador(?:es)?|premezclas?|ingredientes?|polvo)?\s*para (?:el )?(?:tratamiento(?: de (?:las? )?harinas?)?|saboriz\w+|"
                    r"palomitas|conservar(?: la frescura)?|preservar(?: la frescura)?|hornear|panificacion|masas?|panes?|natillas?|jamon\w*)|contiene:|contains (?:less than )?2 ?% (?:or less )?of:?|contiene (?:menos de |un )?2 ?%(?: o menos)?(?: de)?:?|"
                    r"\*? ?= ?(?:mat\w* )?organ\w*")


def leaves(t):
    """How many ingredients the text names, also those inside brackets."""
    return len([x for x in re.split(r"[,;()\[\]]|\by\b", fold(t)) if len(x.strip()) >= 3])


def words_ok(text):
    w = re.findall(r"[a-z]{3,}", fold(text))
    return bool(VOCAB) and bool(w) and sum(x in VOCAB for x in w) / len(w)


def check_field(v, name="", domain="food"):
    """-> (list, 'ok') or (None, reason)"""
    t = html_to_text(v) if "<" in v else v
    t = re.sub(r"\s+", " ", t.replace("\xa0", " ").replace("\ufb01", "fi").replace("\ufb02", "fl")).strip(" .,;:-|•")
    if 244 <= len(v) <= 256 and not v.rstrip().endswith((".", ")")):
        return None, "cut_at_255"
    h = list(re.finditer(r"ingredientes?\s*:", fold(t)))
    if len(h) > 1:
        return None, "two_lists"
    if h:
        t = t[h[0].end():].strip(" .,;:-")
    f = fold(t)
    m = TAIL.search(f) if len(f) == len(t) else None
    if m and m.start() > 2:
        t = t[:m.start()].strip(" .,;:-"); f = fold(t)
    # ...with every bracket closed, not cut in its last word, not a list of highlights in code form, and not only additive classes
    whole = t.count("(") == t.count(")") and t.count("[") == t.count("]") and not t.lstrip().startswith("['") \
        and not re.search(r"[,;(\[]\s*\w{0,2}\s*$", t) and not re.search(r"\.\s?[A-ZÁÉÍÓÚ]\w+$", t) and not re.match(r"\W*(?:acidulantes?|edulcorantes?|colorantes?|sabor\w*)\b", f)
    full = whole and leaves(t) >= 8 and words_ok(t) >= 0.9            # a long list of known ingredient words
    f2 = BENIGN.sub(" ", f) if full else f
    if VAGUE.search(f2) or PROSE.search(re.sub(r"para (?:hornear|masa|panes?|preservar|conservar)|mejorador para \w+", "", f2)) or ANALYSIS.search(f2) or NOT_FULL.search(f2):
        return None, "vague_or_prose"
    if re.search(r"(?:^|[ ,(])(?:de|del|y|e|o|con|sin|la|el|los|las|en|para|por)$", f.rstrip(" .,;:-")) or re.search(r"[,;(\[]\s*[a-z]{1,2}$", f):
        return None, "cut_off"                              # ends on a joining word: the rest of the list is missing
    if len(t) > 3500 or abs(t.count("(") - t.count(")")) > 1:
        return None, "brackets"
    if t.count("(") == t.count(")") + 1:
        t += ")"
    if re.search("[\U0001F300-\U0001FAFF\u2600-\u27bf]|^#\\d|IL#", t) or re.match(r"contiene\b", f):
        return None, "advert"
    items = split_items(t.replace("\uff0c", ","))
    # a short list with unnamed groups ("agua, avena, sabores naturales") is not the label list: it could hide an allergen
    if len(items) <= 5 and not full and re.search(r"\b(sabores?|saboriz\w+|aromas?|conservantes?|colorantes?|estabilizantes?|emulsificantes?|especias|vitaminas|edulcorantes?|condimentos?|grasa)\b(?!\s*[:(\[]| (?:vegetal|de |artificial \())", f):
        return None, "unnamed_groups"
    if len(items) == 1 and re.search(r"\w\s*-\s*\w+.*-", t):
        items = [x.strip() for x in re.split(r"\s*-\s*", t) if x.strip()]; t = ", ".join(items)
    bare = [re.sub(r"[\(\[].*[\)\]]", "", i).strip() for i in items]
    if any(len(b.split()) > 14 for b in bare):
        return None, "long_item"
    share = words_ok(t)
    if len(items) >= 3 or full:
        if not BASE.search(f) and len(items) < 5 and share < 0.95:
            return None, "highlights_only"
        return (t, "ok") if share >= 0.85 else (None, "unknown_words")
    # dry pasta is made of wheat alone: the list says "semola de trigo", the pack says "spaghetti"
    if domain == "food" and re.fullmatch(r"(?:harina|semola|semolina|semolato|sem\w+)(?: de)? trigo(?: (?:duro|durum|ecologica|organica|100 ?%?))*", f.strip(" .")) and re.search(r"spagh?ett?i|espagueti|fusilli|penne|macarron|fideo|linguin|fettuc|tornill|conch|\bpasta\b", fold(name)) \
            and not re.search(r"salsa|rellen|ravioli|sopa|base|instant|huevo|espinac|dental", fold(name)):
        return t, "ok"
    # one or two ingredients: only when the product is named after it (rice, coffee, chickpeas, olive oil with garlic)
    stem = lambda s: {w[:5] for w in re.findall(r"[a-z]{4,}", fold(s))} - {"organ", "natur", "extra", "virge", "entero", "blanc"}
    if domain == "food" and len(t) >= 3 and share >= 0.95 and not re.search(r"sabor|lima limon", f) and stem(items[0]) and stem(items[0]) & stem(name):
        return t, "ok"
    return None, "few_items"


# Text a shop typed itself or that a crawler cut out of a page (key ingredients_text; Makro "Componentes o ingredientes"). These fields were never read
# before 2026-12-30 unless the text itself began with "Ingredientes". Some are a buyer's summary ("..., saborizantes, colorantes"), so the rule is harder than for a store's named field.
SHOP_KEY = re.compile(r"(?i)^ *(?:ingredients_text|componentes o ingredientes) *:? *$")
CHECK_PACK = re.compile(r"verificar|solicitar|proveedor|ficha tecnica|segun|autorizad|otros componentes|dependiendo|cumplimiento|resolucion|\by/o frutas|habituales|ver mas|\.\.\.|procuramos|nsa-?\d.*nsa-?\d")
# Measured 2026-12-30 against lists we already hold (shop_field_trust.py): Makro foods that carry the label's own heading agree 14 of 14, its buyers'
# summaries leave out additives (fish without its phosphates) or belong to a sister product; so a typed food field is refused. Full INCI lists of
# cosmetics shops agree, and most of their "differences" are marketing text on our side.
INCI = re.compile(r"\b(?:aqua|water|eau|parfum|glycerin|sodium|cetearyl|dimethicone|phenoxyethanol|tocopherol|butylene glycol|ci \d{5}|talc|mica|paraffinum)\b")
NO_SHOP = {"makro", "dl_healthana_co"}


def inci_list(v):
    """A complete INCI list: nine or more names, no selling sentences between them."""
    t = re.sub(r"\s+", " ", html_to_text(v) if "<" in v else v)
    t = re.sub(r"^(?:ingredientes?|ingredients|inci|es)\s*:\s*", "", t, flags=re.I)
    if t.count("\u2022") >= 5:
        t = re.sub(r"\s*\u2022\s*", ", ", t)
    t = re.sub(r"\.\s+(?:s[oó]lo |muy )?(?:l?igeramente|propiedades|no teste|libre de|sin (?:parab|alcohol|fragan)|modo de|dermatol[oó]g|hipoalerg).*$", ".", t, flags=re.I | re.S)
    f = fold(t)
    if re.search(r"[-\u2013\u2014] (?:helps?|ayuda|natural|rich|protect)|&#|\b(?:ayudan?|gracias|piel|cabello|skin|hair|contiene|activos?)\b", f) or len(set(re.findall(INCI, f))) < 2:
        return None
    return t if leaves(t) >= 9 and max(len(x.split()) for x in re.split(r"[,;]", t)) <= 14 else None


def check_shop(v, name="", domain="food", source=""):
    f = fold(html_to_text(v) if "<" in v else v)
    if CHECK_PACK.search(f):
        return None, "summary"
    if source not in ("usda", "off"):
        if source in NO_SHOP or domain != "personal_care":
            return None, "typed_by_shop"
        v = inci_list(v)
        if not v:
            return None, "not_inci"
    return check_field(v, name, domain)


def toks(s):
    return set(re.findall(r"[a-z]{3,}", fold(s)))


def similar(a, b):
    x, y = toks(a), toks(b)
    return len(x & y) / max(1, len(x | y))


def best_per_ean(rows):
    by, why = collections.defaultdict(list), collections.Counter()
    for r in rows:
        if r["source"] in BAD_SOURCE or BAD_KEY.search(r["k"]) or not r.get("v"):
            continue
        v = r["v"]
        if NAMED_FIELDS and LIST_KEY.match(r["k"]) and not HEAD.search(fold(v)):
            if ANALYSIS.search(fold(v)) or re.search("[\U0001F300-\U0001FAFF]", v):  # emoji lists are adverts
                why["analysis_table"] += 1
                continue
            got, reason = check_field(v, r.get("name") or "", r.get("domain") or "")
            why["field:" + reason] += 1
            if got:
                by[r["ean"]].append((got, r["source"], r["k"]))
            continue
        if SHOP_KEY.match(r["k"]) and not HEAD.search(fold(v)):
            got, reason = check_shop(v, r.get("name") or "", r.get("domain") or "", r["source"])
            why["shop:" + reason] += 1
            if got:
                by[r["ean"]].append((got, r["source"], r["k"]))
            continue
        got, reason = extract(v)
        if got and (re.search("[\U0001F300-\U0001FAFF]", got) or re.match(r"contiene\b", fold(got))):
            got, reason = None, "advert"
        why[reason] += 1
        if got:
            by[r["ean"]].append((got, r["source"], r["k"]))
    out = {}
    for ean, c in by.items():
        c.sort(key=lambda x: len(x[0]), reverse=True)
        if any(similar(c[0][0], x[0]) < 0.6 for x in c[1:]):
            why["stores_disagree"] += 1
            continue
        out[ean] = c[0]
    return out, why


SQL = """
SELECT l.ean, l.source, x.k, x.v, p.name, f.domain
FROM cpdb.listings l JOIN cpdb.products p ON p.ean = l.ean LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
CROSS JOIN LATERAL (
  SELECT 'description' k, l.description v
  UNION ALL
  SELECT e.key, CASE WHEN jsonb_typeof(e.value) = 'array' THEN e.value->>0 ELSE e.value #>> '{}' END
  FROM jsonb_each(CASE WHEN jsonb_typeof(l.specs) = 'object' THEN l.specs ELSE '{}' END) e
  WHERE jsonb_typeof(e.value) IN ('string', 'array') AND e.key <> 'labels') x
WHERE coalesce(p.ingredients, '') = '' AND coalesce(l.specs->>'matched_by', '') = ''
  AND (x.v ~* 'ingredient|inci' OR x.k ~* '^ *(ingredients_text|componentes o ingredientes|componentes|ingredientes?|composici[oó]n|inci) *:? *$')
"""


INTERNAL = re.compile(r"0*(?:2\d{7}|2\d{11,12})$|^0\d{7}$")      # store-internal codes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--input", nargs="*")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--named-fields", action="store_true")
    a = ap.parse_args()
    global NAMED_FIELDS
    NAMED_FIELDS = NAMED_FIELDS or a.named_fields
    if a.input:
        rows = [r for f in a.input for r in json.load(open(f, encoding="utf-8"))["rows"]]
    else:
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on") as con:
            cur = con.execute(SQL)
            rows = [dict(zip(("ean", "source", "k", "v", "name", "domain"), r)) for r in cur.fetchall()]
            VOCAB.update(w for (w,) in con.execute(r"""SELECT w FROM (SELECT DISTINCT ean, w FROM cpdb.products,
                regexp_split_to_table(translate(lower(ingredients), 'áéíóúüñàèìòùâêîôûç', 'aeiouunaeiouaeiouc'), '[^a-z]+') w
                WHERE ingredients IS NOT NULL AND length(w) >= 3) x GROUP BY w HAVING count(*) >= 3""").fetchall())
            print("vocabulary", len(VOCAB), flush=True)
    out, why = best_per_ean(rows)
    print(f"listing-ingredients: rows {len(rows)}, products with a clean list {len(out)}, reasons {dict(why)}", flush=True)
    for ean in random.Random(7).sample(sorted(out), min(a.show, len(out))):
        print("SAMPLE", ean, out[ean][1], "||", len(out[ean][0]), out[ean][0][:110], "~~", out[ean][0][-70:])
    if a.dry or a.input:
        return
    applied, items = 0, sorted(out.items())
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS cpdb.ingredients_fill_log (ean text, old_ingredients text, new_ingredients text,
            source text, source_key text, applied_at timestamptz DEFAULT now())""")
        con.commit()
        for i in range(0, len(items), 100):
            for ean, (ing, src, key) in items[i:i + 100]:
                old = con.execute("SELECT ingredients FROM cpdb.products WHERE ean=%s AND coalesce(ingredients,'')='' FOR UPDATE", (ean,)).fetchone()
                if not old:
                    continue
                if con.execute("SELECT 1 FROM cpdb.ingredients_fill_log WHERE ean=%s AND (source_key LIKE 'revert%%' OR source_key LIKE 'hidden:%%') AND old_ingredients=%s LIMIT 1", (ean, ing)).fetchone():
                    continue
                if src in ("off", "obf", "opf", "opff", "usda") and INTERNAL.match(ean):
                    continue                                 # a shop's own code: abroad the same digits are another product (chicken got a cereal's list)
                got = con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s RETURNING ingredients", (ing, ean)).fetchone()
                if not got or not got[0]:
                    continue                                 # refused by the database lock: not a fill, so not in the log
                con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,%s)",
                            (ean, old[0], ing, src, key))
                applied += 1
            con.commit()
    print(f"listing-ingredients: applied {applied}", flush=True)


if __name__ == "__main__":
    main()
