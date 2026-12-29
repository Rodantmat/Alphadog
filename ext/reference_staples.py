"""Plain staples without a nutrition table: reference values from USDA FoodData Central (SR Legacy 2018-04, public domain). Approved by the owner on
2026-12-29 (10:31 Bogota) for coffee, tea, oils, rice, sugar, salt, honey, spices, dry beans, nuts, flour, oats and raw fish with a one-item list.
Not a label: source 'usda_reference' + note. The name must BE the plain food; any flavour, addition, mix, prepared or cosmetic product is refused; a stored
ingredient list that names anything else refuses too. Foods whose USDA row lacks a required value (panela, laurel, romero, chia, quinoa, cargamanto,
arborio) are not listed. Coffee and tea are stored as the plain drink, per 100 ml, and the note says so."""
import re

K = ("energy_kcal", "protein_g", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g", "sodium_mg")
R = {   # key: (fdc_id, USDA name, values in the order of K)
 "coffee": (171890, "Coffee, brewed, prepared with tap water", (1, 0.12, 0.02, 0.002, 0, 0, 0, 0, 2)),
 "coffee_instant": (174130, "Coffee, instant, regular, prepared with water", (2, 0.1, 0, 0.0, 0, 0.34, 0, 0, 4)),
 "tea_black": (173227, "Tea, black, brewed, prepared with tap water", (1, 0, 0, 0, 0, 0.3, 0, 0, 3)),
 "tea_green": (171917, "Tea, green, brewed, regular", (1, 0.22, 0, 0, None, 0, 0, 0, 1)),
 "tea_chamomile": (174156, "Tea, herb, brewed, chamomile", (1, 0, 0, 0, 0, 0.2, 0, 0, 1)),
 "tea_hibiscus": (171946, "Tea, hibiscus, brewed", (0, 0, 0, 0, 0, 0, 0, 0, 4)),
 "tea_herb": (173232, "Tea, herb, other than chamomile, brewed", (1, 0, 0, 0, 0, 0.2, 0, 0, 1)),
 "oil_olive": (171413, "Oil, olive, salad or cooking", (884, 0, 100, 13.808, None, 0, 0, 0, 2)),
 "oil_sunflower": (171025, "Oil, sunflower, linoleic, (approx. 65%)", (884, 0, 100, 10.3, None, 0, 0, 0, 0)),
 "oil_canola": (172336, "Oil, canola", (884, 0, 100, 7.365, 0.395, 0, 0, 0, 0)),
 "oil_soy": (171411, "Oil, soybean, salad or cooking", (884, 0, 100, 15.65, 0.533, 0, 0, 0, 0)),
 "oil_coconut": (171412, "Oil, coconut", (892, 0, 99.06, 82.475, 0.028, 0, 0, 0, 0)),
 "oil_avocado": (173573, "Oil, avocado", (884, 0, 100, 11.56, None, 0, 0, 0, 0)),
 "oil_sesame": (171016, "Oil, sesame, salad or cooking", (884, 0, 100, 14.2, None, 0, 0, 0, 0)),
 "oil_flax": (167702, "Oil, flaxseed, cold pressed", (884, 0.11, 99.98, 8.976, 0.094, 0, 0, 0, 0)),
 "oil_grape": (171028, "Oil, grapeseed", (884, 0, 100, 9.6, None, 0, 0, 0, 0)),
 "rice": (168877, "Rice, white, long-grain, regular, raw", (365, 7.13, 0.66, 0.18, None, 79.95, 1.3, 0.12, 5)),
 "rice_parboiled": (169758, "Rice, white, long-grain, parboiled, dry", (374, 7.51, 1.03, 0.294, None, 80.89, 1.8, 0.33, 2)),
 "rice_brown": (169703, "Rice, brown, long-grain, raw", (367, 7.54, 3.2, 0.591, 0.001, 76.25, 3.6, 0.66, 5)),
 "sugar": (169655, "Sugars, granulated", (387, 0, 0, 0, None, 99.98, 0, 99.8, 1)),
 "sugar_brown": (168833, "Sugars, brown", (380, 0.12, 0, 0, None, 98.09, 0, 97.02, 28)),
 "sugar_powder": (169656, "Sugars, powdered", (389, 0, 0, 0, None, 99.77, 0, 97.81, 2)),
 "salt": (173468, "Salt, table", (0, 0, 0, 0, 0, 0, 0, 0, 38758)),
 "honey": (169640, "Honey", (304, 0.3, 0, 0, None, 82.4, 0.2, 82.12, 4)),
 "bean_red": (173744, "Beans, kidney, red, mature seeds, raw", (337, 22.53, 1.06, 0.154, 0, 61.29, 15.2, 2.1, 12)),
 "bean_black": (173734, "Beans, black, mature seeds, raw", (341, 21.6, 1.42, 0.366, 0, 62.36, 15.5, 2.12, 5)),
 "bean_white": (175202, "Beans, white, mature seeds, raw", (333, 23.36, 0.85, 0.219, 0, 60.27, 15.2, 2.11, 16)),
 "lentil": (172420, "Lentils, raw", (352, 24.63, 1.06, 0.154, 0, 63.35, 10.7, 2.03, 6)),
 "chickpea": (173756, "Chickpeas, mature seeds, raw", (378, 20.47, 6.04, 0.603, 0, 62.95, 12.2, 10.7, 24)),
 "pea_split": (172428, "Peas, green, split, mature seeds, raw", (364, 23.12, 3.89, 0.408, 0.004, 61.63, 22.2, 3.14, 5)),
 "cinnamon": (171320, "Spices, cinnamon, ground", (247, 3.99, 1.24, 0.345, 0, 80.59, 53.1, 2.17, 10)),
 "clove": (171321, "Spices, cloves, ground", (274, 5.97, 13, 3.952, 0.254, 65.53, 33.9, 2.38, 277)),
 "cumin": (170923, "Spices, cumin seed", (375, 17.81, 22.27, 1.535, None, 44.24, 10.5, 2.25, 168)),
 "garlic_powder": (171325, "Spices, garlic powder", (331, 16.55, 0.73, 0.249, 0, 72.73, 9, 2.43, 60)),
 "onion_powder": (171327, "Spices, onion powder", (341, 10.41, 1.04, 0.219, 0, 79.12, 15.2, 6.63, 73)),
 "ginger_ground": (170926, "Spices, ginger, ground", (335, 8.98, 4.24, 2.599, 0, 71.62, 14.1, 3.39, 27)),
 "nutmeg": (171326, "Spices, nutmeg, ground", (525, 5.84, 36.31, 25.94, None, 49.29, 20.8, 2.99, 16)),
 "oregano": (171328, "Spices, oregano, dried", (265, 9, 4.28, 1.551, 0, 68.92, 42.5, 4.09, 25)),
 "paprika": (171329, "Spices, paprika", (282, 14.14, 12.89, 2.14, 0, 53.99, 34.9, 10.34, 68)),
 "parsley_dried": (170930, "Spices, parsley, dried", (292, 26.63, 5.48, 1.378, 0, 50.64, 26.7, 7.27, 452)),
 "pepper": (170931, "Spices, pepper, black", (251, 10.39, 3.26, 1.392, 0, 63.95, 25.3, 0.64, 20)),
 "cayenne": (170932, "Spices, pepper, red or cayenne", (318, 12.01, 17.27, 3.26, None, 56.63, 27.2, 10.34, 30)),
 "thyme": (170938, "Spices, thyme, dried", (276, 9.11, 7.43, 2.73, 0, 63.94, 37, 1.71, 55)),
 "turmeric": (172231, "Spices, turmeric, ground", (312, 9.68, 3.25, 1.838, 0.056, 67.14, 22.7, 3.21, 27)),
 "basil_dried": (171317, "Spices, basil, dried", (233, 22.98, 4.07, 2.157, 0, 47.75, 37.7, 1.71, 76)),
 "almond": (170567, "Nuts, almonds", (579, 21.15, 49.93, 3.802, 0.015, 21.55, 12.5, 4.35, 1)),
 "cashew": (170162, "Nuts, cashew nuts, raw", (553, 18.22, 43.85, 7.783, None, 30.19, 3.3, 5.91, 12)),
 "macadamia": (170178, "Nuts, macadamia nuts, raw", (718, 7.91, 75.77, 12.061, None, 13.82, 8.6, 4.57, 5)),
 "walnut": (170187, "Nuts, walnuts, english", (654, 15.23, 65.21, 6.126, None, 13.71, 6.7, 2.61, 2)),
 "pecan": (170182, "Nuts, pecans", (691, 9.17, 71.97, 6.18, None, 13.86, 9.6, 3.97, 0)),
 "hazelnut": (170581, "Nuts, hazelnuts or filberts", (628, 14.95, 60.75, 4.464, None, 16.7, 9.7, 4.34, 0)),
 "pistachio": (170184, "Nuts, pistachio nuts, raw", (560, 20.16, 45.32, 5.907, 0, 27.17, 10.6, 7.66, 1)),
 "peanut": (172430, "Peanuts, all types, raw", (567, 25.8, 49.24, 6.279, 0, 16.13, 8.5, 4.72, 18)),
 "flaxseed": (169414, "Seeds, flaxseed", (534, 18.29, 42.16, 3.663, None, 28.88, 27.3, 1.55, 30)),
 "sesame": (170150, "Seeds, sesame seeds, whole, dried", (573, 17.73, 49.67, 6.957, None, 23.45, 11.8, 0.3, 11)),
 "sunflower_seed": (170562, "Seeds, sunflower seed kernels, dried", (584, 20.78, 51.46, 4.455, None, 20, 8.6, 2.62, 9)),
 "pumpkin_seed": (170556, "Seeds, pumpkin and squash seed kernels, dried", (559, 30.23, 49.05, 8.659, 0.064, 10.71, 6, 1.4, 7)),
 "coconut_dry": (170170, "Coconut meat, dried (desiccated), not sweetened", (660, 6.88, 64.53, 57.218, None, 23.65, 16.3, 7.35, 37)),
 "oats": (173904, "Cereals, oats, regular and quick, not fortified, dry", (379, 13.15, 6.52, 1.11, None, 67.7, 10.1, 0.99, 6)),
 "flour_wheat": (169761, "Wheat flour, white, all-purpose, unenriched", (364, 10.33, 0.98, 0.155, None, 76.31, 2.7, 0.27, 2)),
 "flour_rice": (169714, "Rice flour, white, unenriched", (366, 5.95, 1.42, 0.386, None, 80.13, 2.4, 0.12, 0)),
 "cornstarch": (169698, "Cornstarch", (381, 0.26, 0.05, 0.009, None, 91.27, 0.9, 0, 9)),
 "tilapia": (175176, "Fish, tilapia, raw", (96, 20.08, 1.7, 0.585, None, 0, 0, 0, 52)),
 "salmon": (175167, "Fish, salmon, Atlantic, farmed, raw", (208, 20.42, 13.42, 3.05, None, 0, 0, 0, 59)),
 "trout": (173717, "Fish, trout, rainbow, farmed, raw", (141, 19.94, 6.18, 1.383, 0.047, 0, 0, 0, 51)),
}
DRINK = {"coffee", "coffee_instant", "tea_black", "tea_green", "tea_chamomile", "tea_hibiscus", "tea_herb"}

# never a plain food, whatever else the name says
NO_ALL = re.compile(r"\bsabor|saboriz|surtid|\bmix\b|mixt|mezcla|\bkit\b|combo|\bcon\b(?! (?:antioxidantes|vitamina|omega|yodo|fluor|molino|dispensador|valvula|tapa|100|cafeina))|\bmas\b|\+|\bgratis\b|obsequi|\bpague\b|\blleve\b|oferta|ancheta|estuche|regalo|"
                    r"corporal|capilar|cabello|masaje|facial|\bpiel\b|cosmet|jabon|shampoo|exfoli|mascarilla|\bvela\b|incienso|esencial|difusor|repelente|bronceador|crema|locion|\bgel\b|athos|johnvery|drogam|disanfer|arrurru|\bricino\b|mineral\b|"
                    r"galleta|torta|ponque|\bpan\b(?! )|helado|yogur|kumis|chocolate|chocolatin|cocoa|caramel|arequipe|dulce|confit|goma|barra|snack|cereal|granola|bebida|jugo|nectar|gaseosa|\bsoda\b|energiz|licor|vino|cerveza|\bron\b|whisk|"
                    r"proteina|colageno|suplement|capsulas? blandas|tabletas?|\bmg\b|perro|gato|mascota|taza|\bmug\b|termo\b|filtro|cafetera|prensa|molinillo|recipiente|frasco vacio|juguete|semillas? para sembrar|"
                    r"\blata\b|enlatad|conserva|en agua|salmuera|refrit|cocid|listo|instantanea?s? de|precocid|preparad|marinad|adobad|apanad|ahumad|relleno|empanad|sopa|caldo|salsa|aderezo|vinagreta|sazon|guiso|leche\b|panela|stevia|endulz|light\b|zero|"
                    r"miel mostaza|limon|naranja|mandarina|maracuya|fresa|mora\b|durazno|manzana(?! )|vainilla|avellana\b(?=.*cafe)|coco\b(?=.*(?:cafe|arroz))|macadamia\b(?=.*cafe)|amaretto|baileys|irish|menta\b(?=.*cafe)|picante|\bbbq\b|tajin|parmesano|queso|pollo|carne|"
                    r"\bajo\b(?!.{0,12}(?:polvo|granul|molid|deshidrat))(?!$)|cebolla(?!.{0,12}(?:polvo|granul|molid))|finas hierbas|especias\b(?! puras)|hongo|ganoderma|adelgaz|slim|detox|probio|inmun|energy")
BAD_ING = re.compile(r"azucar(?! (?:blanco|morena|refinad|de cana$))|edulcor|sucralos|stevia|fructosa|glucosa|jarabe|maltodex|saboriz|sabor|\bleche|\bsal\b|sodio|harina|almidon|grasa|crema|cacao|colorante|glutamato|proteina|gelatin|extracto|\bmiel\b|"
                     r"panela|goma|conservante|benzoato|sorbato|fosfato|agua\b|\by/o\b")
ADD_OK = re.compile(r"vitaminas?(?: [abcde]\d{0,2})?|tbhq|tocoferol\w*|antioxidante\w*|sinergista|acido (?:citrico|folico|ascorbico)|niacina|hierro|zinc|fumarato ferroso|carboximetil\w*(?: ?celulosa)?|celulosa|gelificante|carbonato de calcio|yod\w+|fluor\w+|potasio|anti\w*glomerante|anticompactante|ferrocianuro|premezcla|minerales|sulfitos?|e ?\d{3}\w?")


# found by reading the first dry run (2,994 names): colours, merchandise, snacks and dishes that share the word
OILS = {"oil_olive": r"oliv|aceituna", "oil_sunflower": r"girasol|sunflower", "oil_canola": r"canola|colza", "oil_soy": r"soya|soja", "oil_coconut": r"\bcoco|coconut", "oil_avocado": r"aguacate|avocado", "oil_sesame": r"ajonjoli|sesam", "oil_flax": r"linaza|lino\b",
        "oil_grape": r"\buva"}
COFFEE_NO = re.compile(r"airtag|closet|escritorio|sobrecama|calcetin|cargador|canguro|portabolsas|globo|mural|plato|maquina|molino|manila|\bedt\b|display|\bporta\b|electric|espumador|mueble|silla|camis|zapat|bolso|cojin|tapete|alfajor|turron|maxti ?cafe|panderito|"
                       r"liquipop|yexis|choco|cacao|mocc|cookies|cream|avellana|frut|tropical|bergamota|vitalset|melena|\banis\b|tentacion|saltin|bandeja|\bpr\b|\bgts\b|arroz|milo|\bpalo\b|cuyabrito|salts|konfyt|aceite|harina|iced|caps\b|capsul|\bconf\b|\d+ ?(?:cm|mm|mt)\b|x metro|surt|teja|\by\b (?!maria|molido|tostado)")
COFFEE_YES = re.compile(r"molid|\ben grano\b|\bgrano\b|tostad|tostion|solubl|instant|liofil|descaf|granulad|sello rojo|juan valdez|lukafe|bastilla|colcafe|nescafe|aguila roja|matiz|buendia|arabic|excelso|microlote|\b\d{2,4}(?:[.,]\d+)? ?(?:g|gr|grs|gm|gramos)\b|\b\d(?:[.,]\d+)? ?(?:kg|kilos?|lb|libras?)\b")
NO_IN = {   # per group: words that make it another food or another thing
    "oil": re.compile(r"\batun\b|\bbody\b|\bcare\b|medislab|nutribell|coste?me|formulas|\bmct\b|titote|orujo|pomace|tostad|\bcolor\b|\b(?:10|15|30) ?ml\b|chile|\bcon\b|unif"),
    "rice": re.compile(r"natuchip|chaufa|teriyak|curry|primavera|congelad|porcion|coliflor|brocoli|pasas|nueces|arandan|maiz|tocinet|chocolat|jengibre|\bsusi\b|multigran|calentado|\broj[oa]\b(?! )|\brojo\b|delistto|\bcon\b|tarrina|\(\d+ und\)|tarr\b|\b\d{1,2} ?(?:g|gr|grs)\b|\b1[0-9]{2} ?(?:g|gr|grs)\b"),
    "legume": re.compile(r"miel|crunchy|petite|carmesi|\bsal\b|marina|carga?mento|cagamanto|\blentes\b|contacto|snack|ducal|\b(?:180|210) ?gr?\b"),
    "sweet": re.compile(r"escarcha|bubols|practix|violeta|fucsia|\broj[ao]\b|verde|azul|\bnegr[ao]\b|amarill|dorad[ao](?! x)|platead|rosad[ao](?=.*azucar)|trufa|fumage|sa?ozon|parrillera|pina|uchuva|manzana|frutos|semillas|tomillo|syrup|cereza|blue|senza|\bcero\b|carmencita|\bcon\b"),
    "nut": re.compile(r"\bres\b|mimos|estelar|salad|topping|bombon|italo|\by\b|tost|descortez|\bmix\b|candelosa|garap"),
    "tea": re.compile(r"chia|frutal|fruity|berries|berry|frambues|mango|melocoton|\bpina\b|manzana(?!illa)|arandan|aloe|moringa|surt|bioseven|\bella\b|mujer|x ?480|benefits|juventud|grosella|sauco|acacia|coco\b|alivio"),
    "other": re.compile(r"hojaldre|premezcla"),
}
GROUP = lambda k: ("coffee" if k.startswith("coffee") else "tea" if k.startswith("tea") else "oil" if k.startswith("oil") else "rice" if k.startswith("rice") else "legume" if k.startswith(("bean", "lentil", "chick", "pea_")) else
                   "sweet" if k.startswith(("sugar", "salt", "honey")) else "nut" if k in ("almond", "cashew", "macadamia", "walnut", "pecan", "hazelnut", "pistachio", "peanut", "flaxseed", "sesame", "sunflower_seed", "pumpkin_seed") else "other")


def refused(key, n, has_list):
    g = GROUP(key)
    if g == "coffee":
        return bool(COFFEE_NO.search(n)) or not (n.startswith("cafe") or re.search(r"molid|grano|solubl|instant", n)) or not (has_list or COFFEE_YES.search(n))
    if NO_IN[g].search(n.replace("abeja dorada", "").replace("cana dorada", "")):
        return True
    # these are usually sold roasted and salted: the name must say otherwise, or the list must
    return key in ("almond", "cashew", "macadamia", "pistachio", "peanut") and not has_list and not re.search(r"natural|crud|sin sal|lamina|tajad|lonja", n)


def food(name, category):
    """-> (key, words the ingredient list may use) or None. name/category already plain (lower case, no accents)."""
    n, c = name, category
    has = lambda rx: re.search(rx, n)
    if re.match(r"(?:\w+ ){0,2}cafe\b", n) and not has(r"cold ?brew|\bfrio\b|\bice\b|latte|capuch|cappuc|mocc?ha?\b|moka\b|macchiato|cortado|verde|granizad|bombon|cubiert|almendra|semilla|3 ?(?:en|in) ?1|dolce gusto|canela|dulce|tintico|achicoria|cebada|descanso|\bml\b"):
        inst = has(r"solubl|instant|liofil|granulad|nescafe|colcafe|\bdecaf\b.*sobres")
        return ("coffee_instant" if inst else "coffee"), r"cafes?|coffee|colombian[oa]?|tipo|exportacion|arabica|excelso|tostad[oa]s?|molid[oa]s?|granos?|solubl[ea]s?|liofilizad[oa]|descafeinad[oa]|micromolid[oa]|origen(?:es)?|otros|variedad|\w*altura|suave|medio|especial|organic[oa]|instantaneo|aglomerado|pepa|perfecto.*|elaborad.*|puede contener.*|alergenos.*|contiene.*"
    if re.match(r"(?:te|aromaticas?|infusion(?:es)?|tisana)\b", n):
        if has(r"\bml\b|\blitros?\b|\bl\b|\bcc\b|botella|liquid|polvo|matcha|suntea|hatsu|fuze|mr ?tea|lipton ice|frutos? rojos?.*g\b.*polvo|kombucha|frutas?\b|frutos|jengibre.*miel|miel|sen\b|laxant|super ?blends|digest|relax|matcha|chai") or not has(r"\d+ ?(?:und|unds|unidades|u\b|sobres?|bolsas?|bolsitas?|tisanas?|sb|bs)|x ?\d+|\d+ ?gr?\b"):
            return None
        ok = r"te|tea|black|green|negro|verde|hojas?|camellia|sinensis|manzanilla|hierbabuena|yerbabuena|cidron|toronjil|limonaria|limoncillo|albahaca|menta|flor(?:es)?|jamaica|hibisco|anis|tomillo|romero|calendula|canela|jengibre|oregano|poleo|cedron|deshidratad[oa]s?|sec[oa]s?|natural(?:es)?|triturad[oa]s?|organic[oa]s?|planta|plantas|aromaticas?|matricaria|chamomilla|chamomile|mentha|piperita|spicata|infusion"
        if has(r"manzanilla|chamomil") and not has(r"\by\b"):
            return "tea_chamomile", ok
        if has(r"jamaica|hibisc"):
            return "tea_hibiscus", ok
        if re.match(r"te\b", n):
            return ("tea_green", ok) if has(r"\bverde\b") else ("tea_black", ok) if has(r"\bnegro\b|earl gr[ae]y|english breakfast|ceylan|darjeeling|hindu.*original") else None
        return "tea_herb", ok
    if re.match(r"(?:\w+ )?aceite\b", n):
        if has(r"spray|aerosol|multiuso|palma|mezcla|\bajo\b|albahaca|trufa|\baji\b|romero|oregano|cannabis|almendra|vegetal(?!.*(?:girasol|canola|soya))|\bpuro\b.*coco.*\b(?:30|60|120) ml"):
            return None
        kinds = [k for k, rx in (("oil_olive", r"oliva"), ("oil_sunflower", r"girasol"), ("oil_canola", r"canola"), ("oil_soy", r"\bsoya\b"), ("oil_coconut", r"\bcoco\b"), ("oil_avocado", r"aguacate"), ("oil_sesame", r"ajonjoli|sesamo"),
                                 ("oil_flax", r"linaza"), ("oil_grape", r"(?:pepas?|semillas?) de uva")) if has(rx)]
        if len(kinds) != 1 or (kinds[0] == "oil_coconut" and (re.search(r"belleza|cuidado|cosmet|cabell|drogu", c) or has(r"\b(?:30|50|60|100|120|125) ?ml"))):
            return None
        return kinds[0], r"aceites?|oils?|olive|oliva|girasol|canola|soya|coco|aguacate|ajonjoli|sesamo|linaza|semillas?|pepas?|uva|vegetal(?:es)?|refinad[oa]s?|virgen|extra|extravirgen|prensad[oa]|frio|organic[oa]|coconut|sunflower|comestible|obtenido|directamente|aceitunas?|procedimientos|mecanicos|unicamente|mediante|categoria|superior"
    if re.match(r"arroz\b", n):
        if has(r"arborio|risotto|sushi|paella|soplad|mexican|fideo|chino|oriental|salvaje|silvestre|negro\b|basmati.*curry|verdura|vegetal|coco|inflad|atollad|festival|cauli|quinua|lenteja|cilantro|cerdo|camaron|glutinos|dulce|harina|vinagre|esparcible"):
            return None
        k = "rice_brown" if has(r"integral") else "rice_parboiled" if has(r"parbo|vaporizad") else "rice"
        return k, r"arroz|rice|white|blanco|integral|trillado|pulido|excelso|selecciona\w*|entero|partido|grano|largo|jazmin|jasmine|basmati|parbo\w+|tratado|termicamente|minimo|maximo|primera|premium"
    if re.match(r"azucar\b", n) and not has(r"\bsin\b|life|vital|cubos? de|avena|alulosa|canela|coco|dietet|light|manzana|invertid|glass.*sabor|decora|colorid|cafeter"):
        k = "sugar_powder" if has(r"pulveriz|glass?\b|impalpable") else "sugar_brown" if has(r"moren[ao]") else "sugar"
        return k, r"azucar|refinad[oa]|granulad[oa]|blanc[oa]|moren[oa]|organic[oa]|sacarosa|sin|refinar|cana|cruda|natural|especial|pulverizad[oa]|minima|sugar|cane"
    if re.match(r"sal\b", n) and not has(r"ligera|baja|light|lite|potasio|reducid|frutas|\bajo\b|cebolla|apio|paprika|tomillo|sazon|pimienta|parrillera.*(?:hierba|bbq)|carnes|hierbas|limon|ahumad|matrimonio|amarre|epsom|inglesa|bano|pies|laurel|perejil|chile|aji\b|piscina|ganad|ablanda|nitro|cura"):
        return "salt", r"sal|salt|pink|himalayan?|himalaya|marina|rosada|cloruro|sodio|refinad[oa]|cristales|salinos|lavad[oa]s?|molid[oa]s?|grano|gruesa|fina|tipo|yodada|fluorada|natural|sea"
    if re.match(r"miel(?: \w+){0,3}? (?:de )?ab?ejas?\b|miel (?:pura|natural)\b", n) and not has(r"maple|arce|rosas|cana|\bajo\b|peperon|propole|polen|jalea|jengibre|agave|eucalipto|mostaza|sobre.*te|panal|nueces|cacao|curcuma"):
        return "honey", r"miel|abejas?|honey|apis|mellifera|pura|natural|cruda|multiflora|organica"
    if re.match(r"(?:frijol(?:es)?|frisol(?:es)?|lentejas?|garbanzos?|arvejas?|caraotas?|blanquillos?)\b", n):
        if has(r"zenu|coruna|seletti|san jorge|del monte|goya|antioquen|natural\b|tocino|garra|chorizo|congelad|ricongel|zanahoria|frescos?|\bverdes?\b(?!.*(?:sec|partid))|cargamanto|cabe(?:cita|za)|harina|\btostad|frit[oa]|spread|humus|sprout|molid|vegetariano|\b(?:220|240|300|310|380|400|410|420|425|439|440|567|580) ?g"):
            return None
        ok = r"frijol(?:es)?|frisol|lentejas?|garbanzos?|arvejas?|caraotas?|blanquillos?|sec[oa]s?|granos?|partid[oa]s?|roj[oa]s?|negr[oa]s?|blanc[oa]s?|bola|calima|zaragoza|natural|seleccionad[oa]s?|verdes?|amarill[oa]s?|puede contener.*"
        if re.match(r"lenteja", n):
            return None if has(r"roja") else ("lentil", ok)                   # red lentils: USDA gives no sugars
        if re.match(r"garbanzo", n):
            return "chickpea", ok
        if re.match(r"arveja", n):
            return ("pea_split", ok) if has(r"\bsecas?\b|partida") and not has(r"amarill") else None
        if has(r"negro|caraota"):
            return "bean_black", ok
        if has(r"blanquillo|\bblancos?\b|alubia"):
            return "bean_white", ok
        return ("bean_red", ok) if has(r"bola roja|\brojos?\b|calima|radical|zaragoza") else None
    m = re.match(r"(?:condimento |especias? |badia |el rey |mccormick |comarrico )*(\w+)(?: (\w+))?", n)
    w, w2 = (m.group(1), m.group(2) or "") if m else ("", "")
    dry = re.search(r"condiment|especia|sazon", c) or has(r"badia|el rey|mccormick|comarrico|condimento|especia|molid|polvo|deshidrat|\bsec[oa]\b|granulad|triguisar|la gran cocina|carmencita")
    spice = {"canela": "cinnamon", "clavo": "clove", "clavos": "clove", "comino": "cumin", "cominos": "cumin", "oregano": "oregano", "tomillo": "thyme", "paprika": "paprika", "curcuma": "turmeric"}
    ok = r"\w*canela|astillas?|rama|clavos?|olor|cominos?|cumin|oregano|oreganum|origanum|vulgare|l|tomillo|paprika|pimenton|curcuma|turmeric|jengibre|ginger|pimientas?|pepper|black|red|crushed|cayenne|cayena|ground|negra|roja|nuez|moscada|nutmeg|ajo|garlic|cebolla|onion|perejil|parsley|albahaca|basil|molid[oa]s?|polvo|entera?|granulad[oa]|deshidratad[oa]s?|sec[oa]s?|pur[oa]s?|natural|hojas?|entre|otros|ecologica|organic[oa]|producto|obtenido.*|es el boton.*|especia|dulce"
    if dry and not has(r"\by\b|\bte\b|infusion|aromatica|avena|jarabe"):
        if w in spice:
            return spice[w], ok
        if w == "pimienta":
            return (None if has(r"blanca|jamaica|limon|dulce|olor|rosada|verde") else ("cayenne", ok) if has(r"roja|cayena|cayenne") else ("pepper", ok))
        if w == "nuez" and w2 == "moscada":
            return "nutmeg", ok
        if w in ("ajo", "cebolla", "jengibre") and has(r"polvo|granul|molid|deshidrat") and not has(r"picad|escama|hojuel|pasta|trozo"):
            return {"ajo": "garlic_powder", "cebolla": "onion_powder", "jengibre": "ginger_ground"}[w], ok
        if w in ("perejil", "albahaca") and not has(r"fresc|crespo|hortifresco|planta|organico x"):
            return {"perejil": "parsley_dried", "albahaca": "basil_dried"}[w], ok
    if not has(r"\bsal(?:ad[oa]s?)?\b(?<!sin sal)|frances|tostad|hornead|frit[oa]|\bmoto\b|mantequilla|harina|aceite|cubiert|garapin|azucarad|sticks?|kraks|manicero|la especial|croc|japones|recubiert|wasabi|ajonjoli\b.*mani|molid|granillo|fileteada.*azucar|leche") or has(r"^(?:mani|maranon(?:es)?|almendras?|pistachos?|nuez|nueces)\b.*sin sal\b(?!.*(?:moto|tostad|frit|azucar|leche))"):
        ok = r"almendras?|maranon(?:es)?|cashews?|macadamias?|nuez|nueces|nogal|pecan(?:as?|es|a)?|avellanas?|pistachos?|mani|cacahuate|peanuts?|semillas?|linaza|ajonjoli|sesamo|girasol|calabaza|ahuyama|coco|crud[oa]s?|natural(?:es)?|enter[oa]s?|pelad[oa]s?|deshidratad[oa]|rallado|100|puede contener.*|sin sal"
        if re.match(r"almendras?\b", n):
            return "almond", ok
        if re.match(r"(?:nuez (?:de(?:l)? )?)?maranon(?:es)?\b", n):
            return "cashew", ok
        if re.match(r"(?:nuez (?:de )?)?macadamias?\b", n):
            return "macadamia", ok
        if re.match(r"(?:nuez|nueces) (?:de )?(?:nogal|castilla)\b", n):
            return "walnut", ok
        if re.match(r"(?:nuez|nueces) (?:de )?pecan", n) or re.match(r"pecan", n):
            return "pecan", ok
        if re.match(r"avellanas?\b", n):
            return "hazelnut", ok
        if re.match(r"pistachos?\b", n) and has(r"sin sal|crud"):
            return "pistachio", ok
        if re.match(r"mani\b", n) and has(r"sin sal|crud"):
            return "peanut", ok
        m = re.match(r"(?:semillas? (?:de )?)?(linaza|ajonjoli|girasol|calabaza|ahuyama)\b", n)
        if m and not (m.group(1) in ("girasol", "calabaza", "ahuyama") and not n.startswith("semilla")) and not has(r"congelad|cubos|trozo|pure|negro|omega"):
            return {"linaza": "flaxseed", "ajonjoli": "sesame", "girasol": "sunflower_seed"}.get(m.group(1), "pumpkin_seed"), ok
        if re.match(r"coco (?:rallado|deshidratado)\b", n) and has(r"sin azucar"):
            return "coconut_dry", ok
    if re.match(r"avena (?:en )?(?:hojuelas?|molida)\b|hojuelas? de avena\b", n) and not has(r"canela|fruta|instant|granos|chia|linaza|salvado|quinua"):
        return "oats", r"avena|hojuelas?|molida|integral|entera|oats?|100|puede contener.*"
    if re.match(r"harina (?:de )?trigo\b", n) and not has(r"leudante|hornear|integral|torta|pasteler|bunuel|semola|polvo|premezcla"):
        return "flour_wheat", r"harina|trigo|wheat|flour|fortificada|enriquecida|tiamina|riboflavina|niacina"
    if re.match(r"harina (?:de )?arroz\b", n) and not has(r"integral|vainilla|peter|cereal"):
        return "flour_rice", r"harina|arroz|rice|flour"
    if re.match(r"(?:fecula|almidon)\b.*\bmaiz\b", n):
        return "cornstarch", r"almidon|fecula|maiz|corn|starch|contiene|premezcla"
    m = re.match(r"(?:filetes? (?:de )?)?(tilapia|salmon|trucha)\b", n)
    if m:
        return {"tilapia": "tilapia", "salmon": "salmon", "trucha": "trout"}[m.group(1)], "LIST_REQUIRED|filetes?|tilapia|salmon|trucha|arcoiris|salmonada|carne|pescado|roja|oreochromis|salar|salmo|oncorhynchus|mykiss"
    return None


def match(plain_name, plain_ing, plain_cat):
    n = re.sub(r"[^a-z0-9+%./ ]", " ", plain_name); n = re.sub(r"\s+", " ", n).strip()
    n = re.sub(r"^(?:condimento|\d+ ?(?:g|gr|ml|und?s?))\s+(?=\w)", lambda m: "condimento " if m.group(0).startswith("cond") else "", n)
    probe = re.sub(r"\bcon (?:antioxidantes?|vitaminas?|omega|yodo|fluor|molino|dispensador|valvula|tapa|cafeina)\b", " ", n)
    if NO_ALL.search(probe):
        return None
    got = food(n, plain_cat)
    if not got or not got[0]:
        return None
    key, ok = got
    i = re.sub(r"^\W+|\W+$", "", plain_ing or "")
    if key in OILS and any(re.search(rx, i) for k, rx in OILS.items() if k != key):
        return None                                                          # "aceite de oliva" cut with another oil
    if refused(key, n, bool(i)):
        return None
    if not i:
        return None if ok.startswith("LIST_REQUIRED") else key
    i = re.sub(r"\([^)]*\)", lambda m: " " + m.group(0)[1:-1] + " ", i)
    i = re.sub(ok if ".*" not in ok else rf"\b(?:{ok})", " ", i) if ".*" in ok else re.sub(rf"\b(?:{ok})\b", " ", i)
    i = ADD_OK.sub(" ", i)
    left = [w for w in re.findall(r"[a-z]{3,}", i) if w not in ("con", "del", "los", "las", "por", "para", "una", "uno", "ingredientes", "ingredient", "puro", "pura", "puros", "producto", "natural", "contiene", "fuente", "gluten", "libre", "and", "the", "organic")]
    return key if not left and not (BAD_ING.search(i)) else None


def table(key):
    fid, desc, vals = R[key]
    drink = key in DRINK
    return {"basis": "100ml" if drink else "100g", "source": "usda_reference", "per_100": {k: v for k, v in zip(K, vals) if v is not None},
            "note": ("Valor de referencia, no es de la etiqueta. " + ("Bebida preparada solo con agua, sin azúcar ni leche. " if drink else "") + f"USDA FoodData Central (SR Legacy) {fid}: {desc}.")}
