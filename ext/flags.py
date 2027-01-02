# Alphadog copy of scoring/flags.py (2026-12-19): word-bounded alcohol domain (biberón != ron), alcohol = diabetes caution not avoid,
# diet-breaking ingredients beat claims, OFF analysis estimates are not claims.
"""Per-product profile flags: diets, allergens, intolerances, health conditions (food), skin conditions (personal care)
and household-product sensitivities. Rule-based, Spanish-first (Colombian labels) with English/INCI terms.

Status vocabulary (kept short because one row is stored per product):
  diets / preferences : yes (certified or claimed) | likely (nothing conflicting found in a full ingredient list)
                        | caution (ambiguous ingredient) | no | unknown
  allergens           : contains | traces | free (claimed) | not_detected | unknown
  intolerances        : contains | traces | reduced | free | not_detected | unknown
  conditions          : avoid | caution | ok | unknown
Every non-unknown status carries reasons (matched ingredient / claim / nutrient), so the app can always explain a flag.
This is consumer information, not medical advice.
"""
import re
import unicodedata

VERSION = "flags-v2.2-2026-12-29"   # 80+ fragrance allergens, gout/celiac/IBS/heart/kidney calibration on owner photos


def norm(s):
    s = (s or "").replace("œ", "oe").replace("Œ", "OE").replace("ß", "ss").replace("æ", "ae").replace("Æ", "AE").replace("ø", "o").replace("’", "'")   # "œufs" became "ufs"
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def rx(terms, raw=()):
    """Compile a list of (accent-free) phrases into one word-boundary regex. raw: ready patterns (German compounds)."""
    parts = sorted({t for t in terms if t}, key=len, reverse=True)
    return re.compile(r"(?<![a-z0-9])(" + "|".join(list(raw) + [re.escape(t).replace(r"\ ", r"[\s-]*") for t in parts]) + r")(?![a-z0-9])")


def enums(*codes):
    """E-number / INS patterns, e.g. enums('102','951') matches E102, E-102, INS 102, (102)."""
    return [f"e{c}" for c in codes] + [f"e {c}" for c in codes] + [f"ins {c}" for c in codes] + [f"ins{c}" for c in codes]


# --------------------------------------------------------------------------------------------------------------
# Phrases removed before matching so they cannot trigger false positives
EXCLUDE = [
    "leche de coco", "leche de almendras", "leche de almendra", "leche de soya", "leche de soja", "leche de avena",
    "leche de arroz", "leche vegetal", "bebida vegetal", "mantequilla de mani", "mantequilla de cacao", "manteca de cacao",
    "crema de mani", "crema de cacao", "acido lactico", "lactato", "lactobacillus", "lactobacilos", "bacterias lacticas",
    "fermentos lacticos", "nuez moscada", "trigo sarraceno", "sin gluten", "libre de gluten", "gluten free", "sin lactosa",
    "libre de lactosa", "sin leche", "libre de leche", "sin huevo", "sin azucar", "sin azucar anadida", "cocoa butter",
    "coconut milk", "almond milk", "peanut butter", "lactic acid", "sodium lactate", "buckwheat", "nutmeg",
    "beurre de cacao", "beurre de karite", "beurre de cacahuete", "lait de coco", "creme de coco", "noix de coco", "noix de muscade", "noix muscade", "farine de sarrasin", "burro di cacao",
    "latte di cocco", "noce di cocco", "noci di cocco", "noce moscata", "noz moscada", "manteiga de cacau", "leite de coco", "sans gluten", "sans lactose", "sans lait", "senza glutine",
    "senza lattosio", "sem gluten", "sem lactose", "glutenfrei", "laktosefrei", "butternut", "kokosmilch", "milchsaure", "milchsaurebakterien", "buchweizen", "buchweizenmehl",
    "huevo de chocolate", "sin mani", "libre de mani", "jabon de leche", "milk of magnesia",
]
EXCLUDE_RX = rx(EXCLUDE)
TRACES_SPLIT = re.compile(r"(puede contener|podria contener|contiene trazas|trazas de|puede tener trazas|elaborad[oa] en (una )?"
                          r"(planta|linea|fabrica|instalacion)|peut (?:aussi )?contenir|traces? (?:eventuelles? )?d(?:e |'|autres)|puo contenere|kann (?:spuren|auch|andere)|pode conter|procesad[oa] en (una )?(planta|linea)|may contain|traces of"
                          r"|(se )?manufactur\w* en (una )?(planta|linea)|fabricad[oa] en (una )?(planta|linea)"
                          r"|en una planta (que|donde) (se )?(procesa|maneja|usa|utiliza))")

# ---------------------------------- ALLERGENS (Colombia Res. 5109/2005 + Res. 810/2021, EU Reg. 1169/2011 Annex II)
ALLERGENS = {
    "gluten": dict(label_es="Gluten (trigo, cebada, centeno, avena)", terms=[
        "trigo", "harina de trigo", "gluten", "cebada", "centeno", "espelta", "kamut", "triticale", "malta", "extracto de malta",
        "jarabe de malta", "semola", "salvado de trigo", "germen de trigo", "seitan", "cuscus", "bulgur", "cerveza", "avena",
        "wheat", "barley", "rye", "spelt", "malt", "oat", "oats", "triticum", "hordeum", "secale", "avena sativa"],
        off=["en:gluten"]),
    "crustaceans": dict(label_es="Crustáceos", terms=["camaron", "camarones", "langostino", "langostinos", "langosta", "cangrejo",
        "jaiba", "crustaceo", "crustaceos", "krill", "shrimp", "prawn", "crab", "lobster"], off=["en:crustaceans"]),
    "eggs": dict(label_es="Huevo", terms=["huevo", "huevos", "clara de huevo", "yema", "yema de huevo", "ovoalbumina", "albumina de huevo",
        "lisozima", "mayonesa", "merengue", "egg", "eggs", "egg white", "egg yolk", "ovalbumin", "lysozyme"] + enums("1105"),
        off=["en:eggs"]),
    "fish": dict(label_es="Pescado", terms=["pescado", "atun", "salmon", "sardina", "sardinas", "bacalao", "anchoa", "anchoas",
        "merluza", "tilapia", "trucha", "arenque", "caballa", "bagre", "mojarra", "aceite de pescado", "gelatina de pescado",
        "colageno marino", "surimi", "fish", "tuna", "cod", "anchovy", "fish oil", "fish gelatin"], off=["en:fish"]),
    "peanuts": dict(label_es="Maní", terms=["mani", "cacahuate", "cacahuete", "aceite de mani", "peanut", "peanuts", "arachis",
        "arachis hypogaea", "groundnut"], off=["en:peanuts"]),
    "soy": dict(label_es="Soya", terms=["soya", "soja", "lecitina de soya", "lecitina de soja", "proteina de soya", "proteina de soja",
        "tofu", "salsa de soya", "salsa de soja", "edamame", "miso", "tempeh", "soy", "soybean", "glycine soja", "glycine max"],
        off=["en:soybeans"], refined=["aceite de soya", "aceite de soja", "aceite vegetal de soya", "soybean oil", "glycine soja oil"]),
    "milk": dict(label_es="Leche y derivados", terms=["leche", "lacteo", "lacteos", "lactosa", "suero de leche", "lactosuero", "suero lacteo",
        "caseina", "caseinato", "caseinato de sodio", "mantequilla", "crema de leche", "nata", "queso", "quesos", "yogur", "yogurt",
        "kumis", "arequipe", "dulce de leche", "leche en polvo", "solidos lacteos", "solidos de leche", "ghee", "kefir",
        "lactoalbumina", "lactoglobulina", "proteina de leche", "proteina lactea", "whey", "milk", "butter", "cheese", "cream",
        "lactose", "casein", "yogurt", "buttermilk", "milk powder", "lac", "lactis proteinum"], off=["en:milk"]),
    "tree_nuts": dict(label_es="Frutos secos (nueces)", terms=["almendra", "almendras", "nuez", "nueces", "avellana", "avellanas",
        "maranon", "maranones", "anacardo", "castana", "castanas", "pistacho", "pistachos", "macadamia", "pecana", "nuez de brasil",
        "nuez del brasil", "almond", "hazelnut", "cashew", "walnut", "pecan", "pistachio", "brazil nut", "prunus amygdalus",
        "prunus amygdalus dulcis", "corylus avellana", "juglans regia", "macadamia ternifolia", "butyrospermum"], off=["en:nuts"]),
    "celery": dict(label_es="Apio", terms=["apio", "celery", "celeriac"], off=["en:celery"]),
    "mustard": dict(label_es="Mostaza", terms=["mostaza", "mustard"], off=["en:mustard"]),
    "sesame": dict(label_es="Ajonjolí / sésamo", terms=["ajonjoli", "sesamo", "tahini", "tahin", "sesame", "sesamum indicum"],
        off=["en:sesame-seeds"]),
    "sulphites": dict(label_es="Sulfitos", terms=["sulfito", "sulfitos", "metabisulfito", "bisulfito", "dioxido de azufre",
        "anhidrido sulfuroso", "sulphite", "sulfite", "sulphites", "sulfur dioxide", "sodium metabisulfite"]
        + enums("220", "221", "222", "223", "224", "225", "226", "227", "228"), off=["en:sulphur-dioxide-and-sulphites"]),
    "lupin": dict(label_es="Altramuz / chocho", terms=["altramuz", "lupino", "chocho", "chochos", "lupin", "lupine"], off=["en:lupin"]),
    "molluscs": dict(label_es="Moluscos", terms=["calamar", "pulpo", "mejillon", "mejillones", "almeja", "almejas", "ostra", "ostras",
        "ostion", "caracol", "molusco", "moluscos", "vieira", "squid", "octopus", "mussel", "clam", "oyster", "scallop"],
        off=["en:molluscs"]),
    "corn": dict(label_es="Maíz", terms=["maiz", "almidon de maiz", "fecula de maiz", "harina de maiz", "jarabe de maiz", "maicena",
        "aceite de maiz", "corn", "cornstarch", "zea mays"], off=[]),
    "coconut": dict(label_es="Coco", terms=["coco", "aceite de coco", "leche de coco", "coconut", "cocos nucifera"], off=[], noexclude=True),
    "latex_fruits": dict(label_es="Látex / frutas del síndrome látex-fruta", terms=["latex", "caucho natural", "hevea brasiliensis",
        "kiwi", "aguacate", "banano", "castana"], off=[]),
}
# Imported labels (2026-12-29: a French list with milk, hazelnuts and wheat said "not detected"; the English plurals were missing too)
FOREIGN = {
    "gluten": (["froment", "orge", "seigle", "avoine", "epeautre", "semoule", "farine de ble", "amidon de ble", "gluten de ble", "germe de ble", "son de ble", "flocons de ble", "semoule de ble",
                "ble tendre", "ble dur", "ble complet", "frumento", "grano duro", "grano tenero", "farina di grano", "orzo", "segale", "farro", "cevada", "centeio", "aveia", "barley malt", "couscous"],
               [r"(?<=de )ble", r"(?<=, )ble", r"(?<=: )ble", r"(?!buch)[a-z]*weizen[a-z]*", r"gersten?[a-z]*", r"roggen[a-z]*", r"hafer[a-z]*", r"dinkel[a-z]*"]),
    "crustaceans": (["crevette", "crevettes", "crabe", "crabes", "homard", "crustaces", "gambero", "gamberi", "gamberetti", "granchio", "crostacei", "camarao", "shrimps", "prawns", "crabs", "gamba", "gambas"],
                    [r"garnelen?", r"krebs[a-z]*", r"krabben?"]),
    "eggs": (["oeuf", "oeufs", "blanc d'oeuf", "jaune d'oeuf", "uovo", "uova", "albume", "tuorlo", "ovo", "ovos", "gema de ovo", "clara de ovo", "eggwhite", "egg yolks", "egg whites"],
             [r"huhnerei[a-z]*", r"vollei[a-z]*", r"[a-z]*eigelb[a-z]*", r"eiklar[a-z]*", r"eier[a-z]*", r"eipulver"]),
    "fish": (["poisson", "poissons", "thon", "saumon", "anchois", "morue", "cabillaud", "maquereau", "sardines", "pesce", "tonno", "acciughe", "acciuga", "merluzzo", "peixe", "atum", "bacalhau",
              "anchovies", "sardine", "herring", "mackerel", "trout", "hake", "haddock", "pollock"], [r"[a-z]*fisch[a-z]*", r"lachs[a-z]*", r"sardellen?[a-z]*", r"hering[a-z]*"]),
    "peanuts": (["arachide", "arachides", "arachidi", "cacahuetes", "cacahuates", "amendoim", "amendoins", "groundnuts"], [r"erdnu[a-z]*"]),
    "soy": (["soybeans", "soia", "lecithine de soja"], [r"soja[a-z]*"]),
    "milk": (["lait", "beurre", "creme fraiche", "creme de lait", "creme legere", "creme liquide", "creme entiere", "fromage", "fromages", "lactoserum", "petit lait", "caseine", "caseines", "babeurre", "yaourt",
              "latte", "burro", "panna", "formaggio", "siero di latte", "lattosio", "leite", "manteiga", "queijo", "queijos", "soro de leite", "natas", "iogurte", "lactosoro", "butterfat", "cheeses", "dairy"],
             [r"(?!kokos|mandel|soja|hafer|reis)[a-z]*milch[a-z]*", r"butterreinfett", r"butterfett", r"butterschmalz", r"sussrahm[a-z]*", r"sahne[a-z]*", r"rahm[a-z]*", r"[a-z]*molken?[a-z]*", r"kase[a-z]*", r"laktose", r"joghurt[a-z]*"]),
    "tree_nuts": (["noisette", "noisettes", "amande", "amandes", "noix", "noix de cajou", "pistache", "pistaches", "nocciola", "nocciole", "mandorla", "mandorle", "noci", "pistacchio", "pistacchi", "anacardi", "anacardos",
                   "avela", "avelas", "amendoa", "amendoas", "noz", "nozes", "castanha", "castanhas", "almonds", "hazelnuts", "cashews", "walnuts", "pecans", "pistachios", "brazil nuts", "macadamias", "tree nuts"],
                  [r"haselnu[a-z]*", r"mandeln?[a-z]*", r"walnuss[a-z]*", r"cashew[a-z]*", r"pistazien?[a-z]*", r"pekannu[a-z]*"]),
    "celery": (["celeri", "sedano", "aipo"], [r"sellerie[a-z]*"]),
    "mustard": (["moutarde", "senape", "mostarda"], [r"senf[a-z]*"]),
    "sesame": (["gergelim", "sesame seeds"], [r"sesam[a-z]*"]),
    "sulphites": (["sulfites", "solfiti", "solfito", "metabisulfite", "anhydride sulfureux", "anidride solforosa", "schwefeldioxid", "sulphur dioxide", "disulfite"], []),
    "lupin": (["lupins", "lupini", "tremoco"], [r"lupinen?[a-z]*"]),
    "molluscs": (["moules", "palourdes", "huitres", "calmar", "calmars", "poulpe", "seiche", "mollusques", "vongole", "cozze", "calamari", "molluschi", "mussels", "clams", "oysters", "scallops", "calamares", "pulpos"], [r"tintenfisch[a-z]*", r"muscheln?"]),
    "corn": (["mais", "farine de mais", "amidon de mais", "maisstarke", "milho"], []),
    "coconut": (["noix de coco", "cocco", "coconuts"], [r"kokos[a-z]*"]),
}
for _k, (_t, _r) in FOREIGN.items():
    ALLERGENS[_k]["terms"] = ALLERGENS[_k]["terms"] + _t
    ALLERGENS[_k]["raw"] = _r
ALLERGEN_NOTE = {"soy": "aceite de soya altamente refinado: normalmente tolerado, consulte a su médico"}

# ---------------------------------- INTOLERANCES / SENSITIVITIES
SOUTHAMPTON = enums("102", "104", "110", "122", "124", "129") + ["tartrazina", "amarillo de quinolina", "amarillo ocaso", "amarillo crepusculo",
    "azorrubina", "carmoisina", "rojo ponceau", "ponceau 4r", "rojo allura", "rojo 40", "amarillo 5", "amarillo 6", "tartrazine",
    "sunset yellow", "allura red", "carmoisine", "quinoline yellow", "ci 19140", "ci 15985", "ci 16035", "ci 16255", "ci 14720", "ci 47005"]
POLYOLS = ["sorbitol", "manitol", "xilitol", "maltitol", "isomalt", "isomaltitol", "eritritol", "lactitol", "jarabe de maltitol",
           "polioles", "sorbitol", "mannitol", "xylitol", "erythritol"] + enums("420", "421", "953", "965", "966", "967", "968")
INTOLERANCES = {
    "lactose": dict(label_es="Lactosa", via="milk", reduced=["deslactosad", "sin lactosa", "libre de lactosa", "0% lactosa",
        "lactasa", "lactose free", "baja en lactosa", "reducida en lactosa"]),
    "gluten_sensitivity": dict(label_es="Sensibilidad al gluten (no celíaca)", via="gluten"),
    "fructose": dict(label_es="Fructosa (malabsorción)", terms=["fructosa", "jarabe de maiz alto en fructosa", "jarabe de alta fructosa",
        "jarabe de fructosa", "jarabe de agave", "miel", "miel de abejas", "concentrado de jugo", "jugo concentrado", "pulpa de fruta",
        "fructose", "high fructose corn syrup", "agave syrup", "honey"] + POLYOLS),
    "polyols": dict(label_es="Polialcoholes (sorbitol, xilitol…)", terms=POLYOLS),
    "histamine": dict(label_es="Histamina", terms=["vino", "cerveza", "vinagre", "salsa de soya", "salsa de soja", "salsa inglesa",
        "anchoa", "anchoas", "atun", "sardina", "caballa", "queso madurado", "parmesano", "queso parmesano", "cheddar", "gouda",
        "salami", "chorizo", "jamon serrano", "embutido curado", "curado", "fermentado", "chucrut", "kimchi", "miso", "tempeh",
        "cacao", "chocolate", "fresa", "espinaca", "tomate", "extracto de levadura", "wine", "beer", "vinegar", "soy sauce"]),
    "sulphites": dict(label_es="Sulfitos", via="sulphites"),
    "caffeine": dict(label_es="Cafeína", terms=["cafe", "cafeina", "extracto de cafe", "guarana", "te negro", "te verde", "te rojo",
        "yerba mate", "mate", "extracto de te", "nuez de cola", "cola", "energizante", "caffeine", "coffee", "green tea",
        "black tea", "guarana", "paullinia cupana", "camellia sinensis"]),
    "msg_glutamate": dict(label_es="Glutamato (MSG)", terms=["glutamato monosodico", "glutamato", "extracto de levadura",
        "levadura autolizada", "proteina hidrolizada", "proteina vegetal hidrolizada", "monosodium glutamate", "yeast extract",
        "hydrolyzed protein"] + enums("620", "621", "622", "623", "624", "625")),
    "artificial_colours": dict(label_es="Colorantes artificiales (grupo Southampton)", terms=SOUTHAMPTON + enums("127", "129", "133", "151", "155")
        + ["eritrosina", "azul brillante", "negro brillante", "colorante artificial", "colorantes artificiales"]),
    "tartrazine": dict(label_es="Tartrazina (amarillo 5)", terms=enums("102") + ["tartrazina", "amarillo 5", "amarillo no 5", "tartrazine", "ci 19140"]),
    "benzoates": dict(label_es="Benzoatos", terms=["benzoato", "benzoato de sodio", "benzoato de potasio", "acido benzoico",
        "sodium benzoate", "benzoic acid"] + enums("210", "211", "212", "213")),
    "nitrites": dict(label_es="Nitritos / nitratos", terms=["nitrito", "nitrito de sodio", "nitrato", "nitrato de sodio", "nitrato de potasio",
        "sal de cura", "sal nitrada", "sodium nitrite", "nitrate"] + enums("249", "250", "251", "252")),
    "fodmap": dict(label_es="FODMAP (colon irritable)", terms=["cebolla", "ajo", "cebolla en polvo", "ajo en polvo", "inulina",
        "fructooligosacaridos", "fos", "oligofructosa", "achicoria", "raiz de achicoria", "frijol", "frijoles", "garbanzo", "garbanzos",
        "lenteja", "lentejas", "arveja", "manzana", "pera", "mango", "sandia", "miel", "jarabe de agave", "fructosa", "jarabe de maiz alto en fructosa",
        "trigo", "centeno", "cebada", "lactosa", "leche", "onion", "garlic", "inulin", "chicory"] + POLYOLS),
    "spicy_capsaicin": dict(label_es="Picante (capsaicina)", terms=["aji", "chile", "jalapeno", "habanero", "cayena", "chipotle", "pimienta de cayena",
        "capsaicina", "paprika picante", "chili", "capsicum"]),
    "alcohol_food": dict(label_es="Alcohol en alimentos", terms=["alcohol", "alcohol etilico", "licor", "ron", "brandy", "vino", "cerveza",
        "aguardiente", "whisky", "vodka", "tequila", "crema de whisky", "wine", "beer", "rum", "liqueur", "ethanol"]),
}

# ---------------------------------- DIET TERM GROUPS
MEAT = ["carne", "carnes", "res", "carne de res", "ternera", "cerdo", "carne de cerdo", "pollo", "pavo", "gallina", "pato", "cordero",
        "chivo", "conejo", "tocino", "tocineta", "panceta", "jamon", "salchicha", "salchichon", "chorizo", "mortadela", "salami",
        "pernil", "chicharron", "longaniza", "butifarra", "morcilla", "hamburguesa", "albondiga", "carne molida", "higado", "visceras",
        "callo", "mondongo", "paté", "pate", "caldo de pollo", "caldo de res", "caldo de carne", "consome", "extracto de carne",
        "grasa de res", "grasa de cerdo", "sebo", "manteca de cerdo", "manteca animal", "grasa animal", "beef", "pork", "chicken",
        "turkey", "bacon", "ham", "lard", "tallow", "meat", "chicken broth", "beef broth", "sausage", "pepperoni"]
LAND_ANIMAL_BY = ["gelatina", "grenetina", "colageno", "colageno hidrolizado", "cuajo", "cuajo animal", "sebo", "manteca de cerdo",
                  "gelatin", "collagen", "rennet", "bone broth", "caldo de huesos"] + enums("441")
FISH_SEAFOOD = ALLERGENS["fish"]["terms"] + ALLERGENS["crustaceans"]["terms"] + ALLERGENS["molluscs"]["terms"]
PORK = ["cerdo", "carne de cerdo", "tocino", "tocineta", "panceta", "jamon", "pernil", "chicharron", "manteca de cerdo", "manteca de puerco",
        "lomo de cerdo", "costilla de cerdo", "salami", "pepperoni", "pork", "bacon", "ham", "lard", "porcine"]
PORK_MAYBE = ["gelatina", "grenetina", "chorizo", "salchicha", "mortadela", "salchichon", "butifarra", "longaniza", "gelatin"]
BEE = ["miel", "miel de abejas", "cera de abejas", "propoleo", "propoleos", "jalea real", "honey", "beeswax", "cera alba", "propolis",
       "royal jelly"] + enums("901")
INSECT = ["carmin", "carmin de cochinilla", "cochinilla", "acido carminico", "goma laca", "laca", "shellac", "carmine", "cochineal",
          "carminic acid", "ci 75470"] + enums("120", "904")
OTHER_ANIMAL = ["lanolina", "lanolin", "queratina", "keratin", "escualeno de tiburon", "aceite de higado de bacalao", "seda", "silk",
                "baba de caracol", "mucina de caracol", "snail secretion filtrate", "guanina", "guanine", "isinglass", "cola de pescado",
                "vitamina d3", "colecalciferol", "omega 3 de pescado", "l cisteina", "l-cisteina", "estearina animal", "elastina", "elastin"]
ANIMAL_MAYBE = ["mono y digliceridos", "monogliceridos", "digliceridos", "estearato", "estearato de magnesio", "acido estearico",
                "glicerina", "glicerol", "lecitina", "vitamina d", "aroma natural", "saborizante natural", "sabor natural",
                "mono and diglycerides", "stearic acid", "glycerin", "squalene", "escualeno", "natural flavor"] + enums("471", "472", "422", "570", "920")
ROOT_VEG = ["papa", "papas", "cebolla", "ajo", "zanahoria", "remolacha", "jengibre", "yuca", "rabano", "nabo", "batata", "name", "arracacha",
            "potato", "onion", "garlic", "carrot", "ginger"]
GRAINS = ["trigo", "maiz", "arroz", "avena", "cebada", "centeno", "quinua", "harina", "semola", "salvado", "malta", "wheat", "corn", "rice",
          "oat", "flour", "cereal", "cereales", "almidon de maiz", "almidon de trigo"]
LEGUMES = ["soya", "soja", "frijol", "frijoles", "garbanzo", "garbanzos", "lenteja", "lentejas", "arveja", "arvejas", "haba", "habas",
           "mani", "cacahuate", "lupino", "chocho", "soy", "beans", "peanut", "lentils", "chickpea"]
REFINED_SUGARS = ["azucar", "azucar refinada", "azucar morena", "panela", "jarabe", "jarabe de maiz", "jarabe de glucosa", "glucosa",
                  "fructosa", "dextrosa", "maltodextrina", "sacarosa", "melaza", "miel", "jarabe de agave", "sugar", "syrup", "dextrose",
                  "maltodextrin", "sucrose"]
SWEETENERS = ["sucralosa", "aspartame", "aspartamo", "acesulfame", "acesulfame k", "acesulfamo", "sacarina", "ciclamato", "stevia",
              "estevia", "glucosidos de esteviol", "neotame", "advantame", "fruta del monje", "monk fruit", "sucralose", "saccharin",
              "cyclamate", "steviol glycosides"] + POLYOLS + enums("950", "951", "952", "954", "955", "957", "959", "960", "961", "962", "969")
SEED_OILS = ["aceite de soya", "aceite de soja", "aceite de canola", "aceite de girasol", "aceite de maiz", "aceite de algodon",
             "aceite vegetal", "aceites vegetales", "aceite de palma", "oleina de palma", "aceite de palmiste", "grasa vegetal",
             "margarina", "soybean oil", "canola oil", "sunflower oil", "vegetable oil", "palm oil"]
PALM = ["aceite de palma", "oleina de palma", "estearina de palma", "aceite de palmiste", "grasa de palma", "palma", "palmiste",
        "palm oil", "palm kernel", "elaeis guineensis", "sodium palmate", "palmitato"]
HYDROGENATED = ["parcialmente hidrogenad", "aceite hidrogenado", "grasa hidrogenada", "hidrogenad", "partially hydrogenated", "hydrogenated"]
ALCOHOL_BEV = ["vino", "cerveza", "licor", "ron", "aguardiente", "whisky", "vodka", "tequila", "ginebra", "brandy", "champana",
               "espumoso", "sangria", "coctel", "wine", "beer", "liqueur", "gin", "rum"]
UPF_MARKERS = ["almidon modificado", "proteina hidrolizada", "proteina aislada", "aislado de proteina", "jarabe de maiz alto en fructosa",
               "maltodextrina", "saborizante artificial", "sabor artificial", "aroma artificial", "saborizante", "saborizantes",
               "potenciador de sabor", "resaltador de sabor", "acentuador del sabor", "emulsificante", "emulsionante", "estabilizante",
               "espesante", "colorante", "edulcorante", "glutamato", "carragenina", "goma xantana", "goma guar", "polisorbato",
               "carboximetilcelulosa", "dextrosa", "jarabe de glucosa", "grasa vegetal hidrogenada", "antiespumante"]
PHOSPHATES = ["fosfato", "fosfatos", "polifosfato", "pirofosfato", "tripolifosfato", "acido fosforico", "phosphate", "phosphoric acid"] \
    + enums("338", "339", "340", "341", "343", "450", "451", "452")
POTASSIUM_ADD = ["cloruro de potasio", "potassium chloride", "sal light", "sustituto de sal"] + enums("508")
PURINES = ["higado", "rinon", "visceras", "corazon", "mollejas", "anchoa", "anchoas", "sardina", "sardinas", "arenque", "mejillon",
           "mejillones", "extracto de levadura", "levadura de cerveza", "caldo de carne", "extracto de carne", "consome", "cerveza",
           "jarabe de maiz alto en fructosa", "fructosa"]
# moderate-purine foods: limit, not avoid (ACR 2020 / round 25 2026-12-20)
PURINES_MOD = ["trucha", "atun", "bacalao", "camaron", "langostino", "salmon", "carne de res", "cerdo", "cordero", "pollo"]
TYRAMINE = ["queso madurado", "parmesano", "cheddar", "gouda", "queso azul", "salami", "chorizo", "embutido curado", "jamon serrano",
            "salsa de soya", "salsa de soja", "miso", "chucrut", "kimchi", "vino", "cerveza", "extracto de levadura"]
REFLUX = ["cafe", "cafeina", "chocolate", "cacao", "menta", "hierbabuena", "peppermint", "alcohol", "aji", "chile", "picante", "jalapeno",
          "capsaicina", "limon", "naranja", "toronja", "tomate", "salsa de tomate", "ajo", "cebolla", "carbonatada", "gas carbonico",
          "dioxido de carbono", "agua carbonatada"]
HIGH_MERCURY = ["pez espada", "tiburon", "caballa rey", "blanquillo", "marlin", "atun aleta azul", "swordfish", "shark", "king mackerel"]
UNPASTEURIZED = ["sin pasteurizar", "no pasteurizad", "leche cruda", "leche sin pasteurizar", "raw milk", "unpasteurized"]
HERBS_PREGNANCY = ["regaliz", "orozuz", "ginseng", "ruda", "artemisa", "salvia", "poleo", "sen", "cascara sagrada", "aloe", "licorice",
                   "dong quai", "angelica", "hierba de san juan", "hiperico"]

# ---------------------------------- PERSONAL CARE (INCI)
FRAGRANCE = ["fragancia", "perfume", "parfum", "fragrance", "aroma", "aceite esencial", "aceites esenciales", "essential oil"]
EU_FRAGRANCE_ALLERGENS = ["amyl cinnamal", "benzyl alcohol", "cinnamyl alcohol", "citral", "eugenol", "hydroxycitronellal", "isoeugenol",
    "amylcinnamyl alcohol", "benzyl salicylate", "cinnamal", "coumarin", "geraniol", "hydroxyisohexyl 3 cyclohexene carboxaldehyde",
    "anise alcohol", "anisyl alcohol", "benzyl cinnamate", "farnesol", "butylphenyl methylpropional", "linalool", "benzyl benzoate",
    "citronellol", "hexyl cinnamal", "limonene", "d limonene", "methyl 2 octynoate", "alpha isomethyl ionone", "evernia prunastri",
    "evernia furfuracea", "oakmoss", "treemoss", "lyral", "lilial",
    # + the 56 added by Regulation (EU) 2023/1545 (labelling mandatory for new products from 31 Jul 2026)
    "3 propylidenephthalide", "acetyl cedrene", "alpha terpinene", "amyl salicylate", "anethole", "benzaldehyde",
    "beta caryophyllene", "camphor", "cananga odorata", "carvone", "cedrus atlantica", "cinnamomum cassia", "cinnamomum zeylanicum",
    "citrus aurantium bergamia", "citrus aurantium flower oil", "citrus aurantium peel oil", "citrus limon peel oil",
    "dimethyl phenethyl acetate", "eucalyptus globulus oil", "eugenia caryophyllus", "eugenyl acetate", "geranyl acetate",
    "hexadecanolactone", "hexamethylindanopyran", "isoeugenyl acetate", "jasmine oil", "jasminum", "juniperus virginiana",
    "laurus nobilis", "lavandula", "lemongrass oil", "cymbopogon", "linalyl acetate", "lippia citriodora", "mentha piperita",
    "mentha viridis", "menthol", "methyl salicylate", "myroxylon pereirae", "narcissus", "pelargonium graveolens", "pinene",
    "pinus mugo", "pinus pumila", "pogostemon cablin", "rose flower oil", "rosa damascena", "rose ketones", "damascone",
    "salicylaldehyde", "santalol", "santalum album", "sclareol", "terpineol", "terpinolene",
    "tetramethyl acetyloctahydronaphthalenes", "trimethylbenzenepropanol", "trimethylcyclopentenyl methylisopentenol",
    "turpentine", "vanillin", "6 methyl coumarin"]
ISOTHIAZOLINONES = ["methylisothiazolinone", "methylchloroisothiazolinone", "metilisotiazolinona", "metilcloroisotiazolinona", "kathon",
                    "benzisothiazolinone", "octylisothiazolinone"]
FORMALDEHYDE = ["formaldehyde", "formaldehido", "formalina", "dmdm hydantoin", "imidazolidinyl urea", "diazolidinyl urea", "quaternium 15",
                "bronopol", "2 bromo 2 nitropropane 1 3 diol", "sodium hydroxymethylglycinate", "methenamine", "glyoxal", "polyoxymethylene urea"]
PARABENS = ["paraben", "parabeno", "parabenos", "methylparaben", "ethylparaben", "propylparaben", "butylparaben", "isobutylparaben",
            "isopropylparaben", "metilparabeno", "propilparabeno", "butilparabeno", "etilparabeno"]
SULFATES = ["sodium lauryl sulfate", "sodium laureth sulfate", "ammonium lauryl sulfate", "ammonium laureth sulfate", "lauril sulfato de sodio",
            "laurilsulfato de sodio", "laureth sulfato de sodio", "lauril eter sulfato de sodio", "sodium coco sulfate", "sls", "sles"]
SLS_ONLY = ["sodium lauryl sulfate", "lauril sulfato de sodio", "laurilsulfato de sodio", "ammonium lauryl sulfate", "sls"]
DRYING_ALCOHOL = ["alcohol denat", "alcohol denaturado", "alcohol etilico", "ethanol", "sd alcohol", "isopropyl alcohol", "alcohol isopropilico"]
IRRITANT_COOLING = ["menthol", "mentol", "camphor", "alcanfor", "eucalyptus", "eucalipto", "mentha piperita", "peppermint oil", "hamamelis",
                    "witch hazel", "hamamelis virginiana"]
AHA_BHA = ["glycolic acid", "acido glicolico", "lactic acid", "mandelic acid", "salicylic acid", "acido salicilico", "betaine salicylate"]
RETINOIDS = ["retinol", "retinyl palmitate", "palmitato de retinilo", "retinaldehyde", "retinal", "tretinoin", "tretinoina", "adapalene",
             "isotretinoin", "hydroxypinacolone retinoate", "retinyl acetate"]
PREG_COSMETIC_AVOID = RETINOIDS + ["hydroquinone", "hidroquinona", "benzophenone 3", "oxybenzone", "oxibenzona"] + FORMALDEHYDE
PREG_COSMETIC_CAUTION = ["salicylic acid", "acido salicilico", "thioglycolate", "tioglicolato", "tea tree", "melaleuca alternifolia",
                         "aceite de arbol de te", "homosalate", "octinoxate", "ethylhexyl methoxycinnamate"]
COMEDOGENIC = ["cocos nucifera oil", "coconut oil", "aceite de coco", "theobroma cacao seed butter", "cocoa butter", "manteca de cacao",
               "isopropyl myristate", "isopropyl palmitate", "isopropyl isostearate", "myristyl myristate", "laureth 4", "oleth 3",
               "acetylated lanolin", "lanolin", "lanolina", "wheat germ oil", "triticum vulgare germ oil", "algae extract", "carrageenan",
               "decyl oleate", "ethylhexyl palmitate", "octyl palmitate", "isocetyl stearate", "butyl stearate", "myristyl lactate",
               "sodium lauryl sulfate", "linseed oil", "soybean oil", "glycine soja oil", "shea butter"]
PPD = ["p phenylenediamine", "phenylenediamine", "parafenilendiamina", "toluene 2 5 diamine", "ppd"]
ENDOCRINE = ["triclosan", "triclocarban", "propylparaben", "butylparaben", "isobutylparaben", "benzophenone 3", "oxybenzone", "bha",
             "butylated hydroxyanisole", "dibutyl phthalate", "diethyl phthalate", "phthalate", "ftalato", "cyclotetrasiloxane",
             "homosalate", "octinoxate", "ethylhexyl methoxycinnamate", "4 methylbenzylidene camphor"]
SILICONES = ["dimethicone", "dimeticona", "cyclopentasiloxane", "cyclomethicone", "amodimethicone", "cyclohexasiloxane", "siloxane",
             "silicona", "dimethiconol", "phenyl trimethicone"]
MINERAL_OIL = ["paraffinum liquidum", "mineral oil", "aceite mineral", "petrolatum", "vaselina", "petroleum jelly", "parafina", "paraffin"]
BABY_AVOID = ISOTHIAZOLINONES + ["camphor", "alcanfor", "menthol", "mentol", "eucalyptus", "eucalipto", "alcohol denat"]
NICKEL = ["nickel", "niquel"]

# ---------------------------------- HOUSEHOLD / CLEANING
RESPIRATORY = ["aerosol", "spray", "atomizador", "amoniaco", "ammonia", "hipoclorito", "hipoclorito de sodio", "cloro", "blanqueador",
               "sodium hypochlorite", "benzalkonium chloride", "cloruro de benzalconio", "amonio cuaternario", "quaternary ammonium",
               "acido clorhidrico", "acido muriatico", "hydrochloric acid", "solvente", "thinner", "trementina"] + FRAGRANCE
CORROSIVE = ["hidroxido de sodio", "soda caustica", "sodium hydroxide", "hidroxido de potasio", "potassium hydroxide", "acido clorhidrico",
             "acido muriatico", "hipoclorito", "acido sulfurico", "acido fosforico", "corrosivo"]

CLAIMS = {
    "vegan": ["vegano", "vegana", "vegan", "100% vegetal", "plant based", "certified vegan", "en:vegan", "en:vegan-society"],
    "vegetarian": ["vegetariano", "vegetariana", "vegetarian", "en:vegetarian"],
    "gluten_free": ["sin gluten", "libre de gluten", "gluten free", "sin tacc", "en:no-gluten", "en:gluten-free", "espiga barrada"],
    "lactose_free": ["sin lactosa", "libre de lactosa", "deslactosad", "0% lactosa", "lactose free", "en:no-lactose", "en:lactose-free"],
    "dairy_free": ["sin leche", "libre de leche", "sin lacteos", "libre de lacteos", "dairy free", "en:no-milk", "en:dairy-free"],
    "kosher": ["kosher", "en:kosher", "parve", "pareve", "ou kosher"],
    "halal": ["halal", "en:halal"],
    "organic": ["organico", "organica", "ecologico", "bio", "organic", "usda organic", "en:organic", "en:eu-organic"],
    "non_gmo": ["no gmo", "non gmo", "sin ogm", "libre de transgenicos", "no transgenico", "en:no-gmos", "en:non-gmo-project"],
    "sugar_free": ["sin azucar", "0% azucar", "cero azucar", "sugar free", "en:no-added-sugar", "sin azucares anadidos", "sin azucar anadida"],
    "palm_free": ["sin aceite de palma", "libre de aceite de palma", "palm oil free", "en:palm-oil-free"],
    "fragrance_free": ["sin fragancia", "sin perfume", "libre de fragancia", "fragrance free", "0% perfume", "sin perfumes"],
    "paraben_free": ["sin parabenos", "libre de parabenos", "0% parabenos", "paraben free"],
    "sulfate_free": ["sin sulfatos", "libre de sulfatos", "0% sulfatos", "sulfate free"],
    "alcohol_free": ["sin alcohol", "libre de alcohol", "0% alcohol", "alcohol free"],
    "silicone_free": ["sin siliconas", "libre de siliconas", "0% siliconas", "silicone free"],
    "hypoallergenic": ["hipoalergenico", "hipoalergenica", "hipoalergenicas", "hypoallergenic"],
    "cruelty_free": ["cruelty free", "cruelty-free", "libre de crueldad", "no testado en animales", "peta approved", "leaping bunny"],
    "non_comedogenic": ["no comedogenico", "no comedogenica", "non comedogenic", "non-comedogenic"],
    "pediatric": ["pediatras", "pediatrico", "para bebes", "para bebe", "baby", "no mas lagrimas"],
    "nut_free": ["sin mani", "libre de mani", "sin frutos secos", "nut free", "peanut free"],
    "egg_free": ["sin huevo", "libre de huevo", "egg free"],
}

# Compile
R = {}
for k, v in ALLERGENS.items():
    R["al_" + k] = rx(v["terms"], v.get("raw", ()))
    if v.get("refined"):
        R["al_" + k + "_ref"] = rx(v["refined"])
for k, v in INTOLERANCES.items():
    if v.get("terms"):
        R["in_" + k] = rx(v["terms"])
for name in ["MEAT", "LAND_ANIMAL_BY", "FISH_SEAFOOD", "PORK", "PORK_MAYBE", "BEE", "INSECT", "OTHER_ANIMAL", "ANIMAL_MAYBE", "ROOT_VEG",
             "GRAINS", "LEGUMES", "REFINED_SUGARS", "SWEETENERS", "SEED_OILS", "PALM", "HYDROGENATED", "ALCOHOL_BEV", "UPF_MARKERS",
             "PHOSPHATES", "POTASSIUM_ADD", "PURINES", "PURINES_MOD", "TYRAMINE", "REFLUX", "HIGH_MERCURY", "UNPASTEURIZED", "HERBS_PREGNANCY",
             "FRAGRANCE", "EU_FRAGRANCE_ALLERGENS", "ISOTHIAZOLINONES", "FORMALDEHYDE", "PARABENS", "SULFATES", "SLS_ONLY",
             "DRYING_ALCOHOL", "IRRITANT_COOLING", "AHA_BHA", "RETINOIDS", "PREG_COSMETIC_AVOID", "PREG_COSMETIC_CAUTION", "COMEDOGENIC",
             "PPD", "ENDOCRINE", "SILICONES", "MINERAL_OIL", "BABY_AVOID", "NICKEL", "RESPIRATORY", "CORROSIVE", "SOUTHAMPTON"]:
    R[name] = rx(globals()[name])
R["HYDROGENATED"] = re.compile("(" + "|".join(HYDROGENATED) + r")[a-z]*")
for k, v in CLAIMS.items():
    R["claim_" + k] = rx([norm(t) for t in v])

DOMAIN_RX = [
    ("medicine", re.compile(r"\b(medicamento\w*|farmaco\w*|analgesic\w*|antigripal\w*|antibiotic\w*|tableta\w*|capsula\w*|jarabe para la tos|suspension oral|droga)\b")),
    ("personal_care", re.compile(r"cuidado personal|belleza|cosmetic|maquillaje|dermocosm|cuidado (facial|corporal|capilar|del cabello)|"
                                 r"shampoo|champu|acondicionador|crema (facial|corporal)|desodorante|protector solar|bloqueador|jabon|"
                                 r"higiene|bebes? y mamas|panal|toallas higienicas|cuidado oral|crema dental|enjuague bucal|perfum|"
                                 r"afeitad|depilac|tinte|coloracion|unas|agua micelar|\bserum\b|crema hidratante|esmalte")),
    # 2026-12-20 fix: 'aseo' used to match inside gaseosa/paseo/caseo, 'cloro' inside clorofila, 'limpieza' in car/baby aisles.
    # Word-bounded; personal-hygiene and baby 'aseo' aisles are NOT cleaning (they fall through to other / personal_care rules).
    ("cleaning", re.compile(r"\b(aseo (del |de )?hogar|aseo y limpieza|implementos? (de|para la) (aseo|limpieza)|productos? de (aseo|limpieza)|"
                            r"aseo(?! (personal|del bebe|bebe|intimo|corporal|dental|oral|facial|capilar|de mascotas?|de manos))|"
                            r"limpieza (del hogar|de superficies|de pisos|de cocina|de banos?)|utensilios (de|para) limpieza|"
                            r"detergentes?|lavaloza\w*|lavaplatos|lavavajillas|desinfectantes?|blanqueadores?|suavizantes?|limpiadores? (multiusos|de pisos|de superficies|de vidrios)|"
                            r"ambientadores?|insecticidas?|cuidado (del hogar|de la ropa)|lavanderia|cloro|quitamanchas|desengrasantes?|limpiavidrios)\b")),
    ("pet", re.compile(r"\b(mascotas?|perros?|gatos?|concentrado para|alimento para (perro|gato)|arena para gato)\b")),
    ("tobacco", re.compile(r"cigarrill|\btabaco|\bheets\b|\biqos\b|\bvuse\b|vaper|\bvape\b|nicotina|cigarro|\bhabanos?\b|\bpuros? (?:cubano|dominicano|nicarag|habano|robusto|corona)|^puros?\b(?! (?:verde|campo|aroma))|terea")),
    ("alcohol", re.compile(r"\bvinos?\b|licor|cerveza|aguardiente|whisk(e)?y|\bron\b|vodka|tequila|ginebra|espumoso|champana")),
    ("supplement", re.compile(r"\b(suplemento\w*|vitamina\w*|proteina whey|nutricion deportiva|multivitamin\w*|colageno|collagen|clorofila)\b")),
    ("food", re.compile(r"supermercado|despensa|alimento|lacteo|bebida|snack|pasabocas|dulce|galleta|panaderia|carne|fruta|verdura|"
                        r"congelad|enlatad|cereal|pasta|arroz|aceite|salsa|condimento|cafe|\bte\b|jugo|gaseosa|"
                        r"\bagua\b(?! (micelar|oxigenada|termal|de rosas|de colonia|florida|destilada|de mar|nasal|bidestilada|blanqueadora|de lavanda|perfumada))|chocolate|en:")),
]
# Supplement-like NAMES win over category-derived domains (they used to land in personal_care 1,311, medicine 513, food 551, other 377, pet 130).
# STRONG tokens are unambiguous; WEAK tokens need the exclusions (topicals, foods, pets, cleaning).
SUPP_STRONG = re.compile(r"\b(suplementos?|softgels?|multivit\w*|probiotic\w*|whey|creatina|creatine|bcaa|melatonina|ashwagandha|"
                         r"coq ?10|coenzima q ?10|glucosamina|condroitina|aminoacidos?|l[- ]?(carnitina|glutamina|arginina)|colageno hidrolizado|"
                         r"nutricion deportiva|pre[ -]?entreno|pre[ -]?workout)\b")
SUPP_WEAK = re.compile(r"\b(vitaminas?|omega[ -]?3|colageno|collagen|magnesio|biotina|clorofila|quercetina|colostro|spirulina|espirulina|multimineral\w*)\b")
SUPP_MINERAL_FORM = re.compile(r"\b(zinc|hierro|calcio|potasio|selenio)\b.*\b(tabletas?|capsulas?|caps|gomitas?|gomas|polvo|sobres|softgel\w*|\d+ ?(tab|caps|und|gomitas))\b")
SUPP_TOPICAL_PET = re.compile(r"\b(crema|shampoo|champu|acondicionador|serum|locion|mascarilla|jabon|gel (facial|de ducha|limpiador)|tonico|desodorante|"
                              r"protector solar|bloqueador|labial|esmalte|spray|ampolla|tratamiento capilar|aceite (corporal|capilar)|enjuague|crema dental|"
                              r"pasta dental|toallitas|perros?|gatos?|mascotas?|caninos?|felinos?|cachorros?|detergente|ambientador|limpiador|exfoliante|maquillaje|maquina|"
                              r"facial|corporal|capilar|cabello|rostro|piel|ojos|labios|mascara|corrector|sombra|rubor|base liquida|lavaloza\w*|lava loza|loza|lavaplatos|"
                              r"ducha|filtro|cleansing|foam|skincare|espuma|tratamiento|canin[oe]s?|felin[oe]s?|kitten|puppy|dogs?|cats?)\b")
SUPP_FOOD = re.compile(r"\b(huevos?|infusion|agua|hierbas?|condimentos?|vinagre|aceites?|huile|shot|especias?|sazonador|leche|yogur\w*|galletas?|cereal|jugo|gaseosa|bebida|nectar|gelatina|harina|arroz|snack|barra|chocolate|cafe|te|fruta|salsa|aceite de (oliva|girasol|coco)|mantequilla)\b")
CLEAN_STRONG_NAME = re.compile(r"\b(detergente|lavaloza\w*|lavaplatos|lavavajillas|suavizante de ropa|blanqueador(?! (de |para )?cafe)|limpiavidrios|desengrasante|quitamanchas|"
                               r"ambientador|insecticida|limpiador (multiusos|de pisos|de superficies|de vidrios)|cloro)\b")


SUPP_PET_CAT = re.compile(r"\b(mascotas?|perros?|gatos?|animales|veterinari\w*)\b")


def supplement_by_name(name, category=""):
    """True when a product NAME is a supplement (see SUPP_*). Used before the category-derived domain rules."""
    if SUPP_TOPICAL_PET.search(name) or SUPP_PET_CAT.search(category):
        return False
    if SUPP_STRONG.search(name):
        return True
    if SUPP_WEAK.search(name) and not SUPP_FOOD.search(name):
        return True
    return bool(SUPP_MINERAL_FORM.search(name) and not SUPP_FOOD.search(name))


INVIMA_DOMAIN = {"ALIMENTOS": "food", "BEBIDAS ALCOHOLICAS": "alcohol", "COSMETICOS": "personal_care", "ASEO Y LIMPIEZA": "cleaning",
                 "SUPLEMENTO DIETARIO": "supplement", "PLAGUICIDAS": "cleaning", "MEDICAMENTOS": "medicine"}


# Unmistakable toiletry / household NAMES. They beat a "food" verdict: INVIMA links are sometimes wrong ("ALIMENTOS" on a
# shampoo) and supermarket aisles put these under "supermercado" (2026-12-23: ~100 shampoos, toothpastes... flagged food).
PC_NAME = re.compile(r"\b(shampoo|champu|acondicionador|desodorante|antitranspirante|crema (dental|corporal|facial|de manos|para peinar|exfoliante)|"
                     r"pasta dental|enjuague bucal|cepillo (de dientes|dental)|protector solar|(protector|balsamo|aceite) labial|^labial|esmalte|"
                     r"maquillaje|desmaquillante|mascarilla (capilar|facial)|exfoliante|toallitas (humedas|desmaquill\w*|\w+ humedas)|^toallitas|"
                     r"panales?|^colonia|colonia (para|infantil|bebe)|perfume|^locion|locion (capilar|corporal|facial|tonica?)|tonico facial|serum|"
                     r"gel (antibacterial|de ducha|fijador)|removedor de (cuticula|esmalte)|limpiador facial|aceite limpiador|repelente|"
                     r"tinte (capilar|para (el )?cabello)|jabon (liquido|de tocador|facial|corporal|intimo|antibacterial))\b")
CLEAN_NAME = re.compile(r"\b(detergente|lavaloza\w*|lavaplatos|lavavajillas|suavizante (de ropa|textil)|^suavizante|blanqueador(?! (de |para )?cafe)|"
                        r"limpiavidrios|limpiapisos|^limpiador|limpiador (multiusos|liquido|dielectrico|de (pisos|superficies|vidrios|cocina|banos?))|"
                        r"desengrasante|quitamanchas|ambientador|insecticida)\b")
FOOD_NAME = re.compile(r"^(dulce|caramelo|galletas?|chocolates?|gomitas?|chicles?|chupetas?|bombon(es)?|arroz|cafe|leche|queso|salsa|bebida)\b|"
                       r"\bcafe\b.*\bcolonia\b")


# "limpiador"/"blanqueador"/"suavizante" name a household product unless the rest says it goes on a person
BODY_CUE = re.compile(r"\b(facial|cara|rostro|piel|cutane[oa]|poros|puntos negros|espinillas|acne|dental|dientes|encias|protesis|brochas?|"
                      r"maquillaje|desmaquill\w*|micelar|pestanas|parpados|axilas|capilar|cabello|syndet|cerave|cetaphil|pond'?s|some by mi|pure active|oidos|lengua|cleans\w*)\b")
PAINT_NAME = re.compile(r"\besmalte\b.*\b(sintetico|anticorrosivo|alquidico|interiores|exteriores|\d* ?gal(on)?)\b")


def toiletry_by_name(name):
    """'personal_care' / 'cleaning' when the product name alone settles it, else None."""
    if FOOD_NAME.search(name) or SUPP_PET_CAT.search(name) or re.search(r"\bcanin[oa]s?\b|\bfelin[oa]s?\b", name):
        return None
    if PAINT_NAME.search(name):
        return "other"
    if re.search(r"\btoallitas? desinfectantes?\b", name):
        return "cleaning"
    if CLEAN_NAME.search(name):
        return "personal_care" if BODY_CUE.search(name) else "cleaning"
    return "personal_care" if PC_NAME.search(name) else None


# a product with no category at all: its first word(s) must be a food and nothing may point to an object, a toy or a cosmetic
FOOD_FIRST = re.compile(r"^(queso|quesito|cuajada|leche|yogur\w*|kumis|galletas?|galleta|chocolat\w+|arequipe|mermelada|arroz|pastas?|spaghetti|espagueti|fideos?|salsa|mayonesa|mostaza|"
                        r"atun|sardinas?|jugo|nectar|gaseosa|cereal|avena|harina|panela|azucar|frijol\w*|lentejas?|garbanzos?|arvejas?|pan|ponque|tostadas?|arepas?|papas?|"
                        r"mani|jamon|salchich\w+|chorizo|mortadela|tocineta|mantequilla|margarina|helado|bocadillo|gelatina|maizena|sopa|caldo|cafe|te|aromatica|aceite (de )?(oliva|girasol|canola|soya|cocina|vegetal))\b")
NOT_FOOD = re.compile(r"\b(corporal|capilar|facial|cabello|shampoo|champu|jabon|crema (de|para) manos|labial|esmalte|vela|aroma|ambientador|juguete|molde|rallador|taza|plato|"
                      r"vaso termico|cuchar\w+|cuchillo|tenedor|sarten|olla|recipiente|dispensador|porta\w*|bolsa para|perro|gato|mascota\w*|peluche|disfraz|libro|set|kit|maquina|cafetera|"
                      r"prensa|filtro|corporales|cuerpo|manos|piel|rostro|masaje|magnesia|limpiador\w*|bebe|panal\w*|tetero|extractor|formula)\b")


def food_by_name(name):
    return bool(FOOD_FIRST.search(name)) and not NOT_FOOD.search(name)


# 2026-12-28: 400 foods sat in the wrong section because of one word in their name ('aceitunas' -> toiletries, 'agua tonica', 'cafe Ginebras' -> alcohol,
# 'cafe ... capsulas', 'chocolate en tableta' -> medicines, 'Puro Verde' -> tobacco). A name that STARTS with a food is a food.
LEAD_FOOD = re.compile(r"^(?:aceitunas?|galletas?|queso|yogurt?h?|leche (?:entera|desl|semi|en polvo|condens)|cereal|granola|chocolates?|chocolatinas?|cafes?\b|arroz|salsa|atun|avena\b|pan\b|papas\b|snacks?|"
                       r"mermelada|jugo|gaseosa|agua tonica|mani\b|caramelos?|helados?|harina|panela|azucar|sopa|jamon|salchichas?|salchichon|frijol(?:es)?|lentejas?|compota|barra de (?:chocolate|protein|cereal|granola)|"
                       r"pasta (?!lassar|dent|moons|combust|ultralimp|sanit|task|negro|abrasiv|pulid|para (?:zapat|sold|pulir))|torta|pancake|protein (?:cake|pancake|bar)|dulce)")
LEAD_NOT = re.compile(r"shampoo|champu|jabon|crema (?:de manos|corporal|facial|para)|corporal|capilar|exfoliante|mascarilla|labial|brillo|tinte|perfume|colonia|locion|splash|aroma\b|\bvela|ambientador|dental|dientes|desodorante|"
                      r"esmalte|sombra|compacto|corrector|dermat|topic|antibact|granugena|cafete|detergente|lavavaj|sanitari|juguete|perro|gato|mascota|canin|felin|jeringa|unguento|pediculos|cigarr|vape|molde|recipiente|dispensador|cuchar|olla|"
                      r"\bpax\b|adelgaz|quemador")
LEAD_PET = re.compile(r"mascota|perr[oa]|gat[oa]s?\b|\bpets?\b|lopets|dog|\bcat\b|cachorr|canin|felin|puppy|purina|pedigree|whiskas|granugena|antipan")
LEAD_OTHER = re.compile(r"^(?:orquidea|tulipan|alstroemeria|girasoles x|rosas x|ramo de|colchoneta|coche (?:para|bebe)|juguete|pilas? (?:tronex|duracell|energizer|varta|alcalina)|bombillo|tapete)")


# a new store's own aisle text must not decide what the name already says (2026-12-28: 'Alimento Humedo Dog' into food, whey into toiletries)
BUN = re.compile(r"^lenguas? de gatos?\b|^(?:pan|panes|salchichas?|salchichon|salsa)\b.{0,20}\bperros?\b(?!.*(?:mascota|canin|dog ))")
PET_NAME = re.compile(r"\bcanine?\b|\bcanino\b|\bfelino?\b|\bhill'?s\b(?=.*(?:adult|science|diet|dog|cat|[ikzcw]/d|kitten|puppy|senior|lata))|\bpro ?plan\b|\bagility gold\b|\bnutra nuggets\b|\bsmartbones\b|\bdonkan\b|\bpedigree\b|\bbr for (?:dog|cat)|\bn&d\b|\bfarmina\b|\bequilibrio veterinary\b|\bdiamond care\b|\btotal max\b.*(?:adulto|raza|mature|cachorr|puppy)|\bexcellent adulto\b|\brazas? (?:pequen|median|grande)|\bpara (?:perr[oa]s?|gat[oa]s?|mascotas?|cachorros?|gatitos?)\b|\b(?:perros|gatos|gatitos|kitten|puppy|mascotas|pets)\b|\b(?:cat|dog) (?:snacks?|food|treats?|adult|chow)\b|\bdiet (?:dog|cat)\b"
                      r"|\b(?:churu|disugual|nexgard|simparica|credelio|bravecto|marboquin|prednizoo|predni zoo|michiko|supercan|bolfo|renalof pets)\b")
GYM_NAME = re.compile(r"\b(?:whey|proscience|nutramerican|megaplex|muscletech|nitro tech|cell tech|bipro|smart muscle|hydroxycut|creatina|creatine|bcaa|pre ?workout)\b")


# 2026-12-29: names in English/French/Spanish that settle the section by themselves ('pasta de dientes' was food, 'eau de parfum' was "other")
PC_LEAD = re.compile(r"\b(?:pasta de dientes|pasta dental|dentifrico|toothpaste|toothbrush|mouthwash|gel de ducha|shower gel|body ?wash|body (?:lotion|butter|milk|mist)|aceite lavante|eau de (?:parfum|toilette|cologne)|extrait de parfum|"
                     r"conditioner|hair (?:mask|oil|spray|gel)|nail polish|lip (?:liner|gloss|balm|tint|stick)|lipstick|sunscreen|eye ?(?:cream|liner|shadow)|(?:night|day|hand|face|facial) cream|contorno de ojos|mascara de pestanas|pestanina|"
                     r"perfilador de labios|rol+[ -]?on|deodorant|aceite de \w+(?: puro)? para el cabello|cepillo (?:colgate|oral ?b|de dientes)|cleansing gel|micellar|facial cleanser|face wash)\b|\b(?:edp|edt)\b.{0,12}\b\d+ ?ml\b|\b\d+ ?ml\b.{0,12}\b(?:edp|edt)\b")
FOOD_LEAD2 = re.compile(r"^(?:siggis?\b|chobani|(?:\w+ ){0,3}yogh?urt\b|yogurt|huevos?\b|polen\b|miel (?:de|maple|pura|organica|x)|coco (?:rallado|deshidratado)|sirope|syrup|jarabe de (?:maple|agave|arce|chocolate|maiz)|perlas explosivas|escarchador|"
                        r"tomates?\b|aceite (?:de |extra |virgen )*oliva|arepas?\b|tamarindo|laurel\b|comino\b|condimento|oregano\b|canela\b)|\b(?:cookies|brownies?|iced tea|cheddar|mozzarella|parmesan|parmesano|cream cheese)\b")
FOOD_LEAD2_NOT = re.compile(r"shampoo|champu|jabon|corporal|capilar|cabello|facial|piel|mascarilla|perfum|colonia|\bvela|ambientador|juguete|molde|esencial|locion|serum|crema (?:de manos|para)|canguil|incubad|cartucho|cubeta|kinder|dispensador|"
                            r"\bbra\b|unas|esmalte|labial|\bgel\b|tinte|planta|matera|semillas? de siembra|suplement|capsul|tablet|scent|candle|\bbody\b|\bhair\b|\blip\b|decora|taza|plato|peluche|vibrador|afrodis|dispenser|bote|estuche|cortador|separador|cocedor|hervidor|vape|smok|nicot|mg/ml|\bmg\b|exfoliante|bienestar|\biso ?100\b|\bwhey\b|\bprote[iy]n|nitro ?tech|\blibras?\b|\blbs?\b|roll|\bcaps\b|colagen|collagen|jarabe para|drogam|miel de rosas|probiotic")


# 2026-12-29: 150 body oils, razors, toothpastes and towels sat among the foods (a nutrition line, a "chocolate" or "naranja" in the name)
NOT_EATEN = re.compile(r"\b(?:aceite corporal|crema corporal|crema dental|pasta de dentes?|gillette|barber(?:blad\w*|gel|hovel)|oral b|strepsils cepillo|enjuague bucal|shampoo|champu|mascarilla (?:capilar|facial|corporal|hidratante|de arcilla|intensiva|tono)|"
                       r"(?:cuchillas?|espuma|gel|repuestos?|maquina) (?:de|para) afeitar|desodorante|talco|enzimoterapia|protector solar|toallas? humedas?)\b|^(?:talco|cepillo de dientes)\b")
HOUSE_ITEM = re.compile(r"^(?:juego (?:x )?\d+ )?(?:toallas? (?:de |para )?(?:cuerpo|manos|bano|cocina)|papel higienico|servilletas?|baberos?|aditivo|lapiz cejas)\b")
NOT_EATEN_NOT = re.compile(r"^(?:dulces?|chicles?|caramelos?|chupetas?|pan|miel|galletas?|gomitas)\b|\b(?:perros?|gatos?|mascotas?|canin\w*|felin\w*|dogs?|cats?)\b")


# 2026-12-31: hot-water bags, baby bottles, desks, notebooks, moulds and coffee machines were food because of one word in the name ("agua", "cafe", "chocolate")
OBJECT_LEAD = re.compile(r"^(?:(?:set|kit|combo|juego|pack|par|mini|\d+|x|de) )*(?:bolsas? (?:de |para )?agua (?:caliente|mediana|grande|pequena|con accesorios|sin accesorios|termica|de caucho)|bolsas? (?:para |de )(?:basura|hielo|vacio|cierre|regalo)|"
                         r"teteros?|biberon(?:es)?|chupos?|escritorios?|sillas?|cuadernos?|cafeteras?|moldes? (?:para|de|en)|dispensador(?:es)?|ollas?|sarten(?:es)?|licuadoras?|tostadoras?|freidoras?|neveras?|nevecon|"
                         r"vasos? (?:anti|termicos?|entrenador|plasticos?|tetero|bebe|para bebe|con pitillo|portable)|termos? (?:de|para|bebe|infantil|acero)|jarra (?:de|para|pitillo|vidrio|plastica)|platos? (?:corona|hondos?|llanos?|para|de ceramica|bebe|desechables?)|"
                         r"cucharas? (?:para|de|medidora|bebe)|tenedores|mugs?|colador(?:es)?|rallador(?:es)?|exprimidor(?:es)?|cepillo electrico|cepillos? (?:dental|para)|bote aero)\b")
OBJECT_NOT = re.compile(r"\b(?:gratis|relleno|rellena|comestible|dulce|gomitas?|masmelos?|mermelada|repuesto de cafe)\b|^chupos? chup|\b\d+ ?(?:g|gr|grs)\b")
HAIR_SKIN = re.compile(r"^(?!.*\b(?:perros?|gatos?|mascotas?|cepillo|gorro)\b)(?:aceite|oleo|tratamiento|coctel|ampolla)\b.*\b(?:capilar|cabello|reductor|corporal|masajes?|para bebes?|bebe|arrurru|estrias)\b|^aceite arrurru|^facial mask\b")

# 2027-01-02: ~300 pieces of furniture were "food" ("Alacena ..., Cafe Claro", "Tocador Zaha, Chocolate"): colour names read as food words
FURNITURE = re.compile(r"^(?:(?:set|kit|combo|juego|de) )*(?:alacenas?|gabinetes?|zapater[oa]s?|tocador(?:es)?|closets?|repisas?|muebles?|mesas? (?:de noche|auxiliar|para|de centro|de comedor|plegable)|barra de cocina|cajoner[oa]s?|rack para|"
                       r"butac[oa]s?|griferias?|congelador(?:es)?|sobrecamas?|comedor(?:es)?|armarios?|bibliotecas?|centro de entretenimiento|estanteria|lampara|anturio|cubrelecho|sofa)\b|\bincluye (?:una |un )?(?:mesa|comedor)\b|\b(?:puertas?|entrepanos?|cajones) (?:abatibles?|batientes?|deslizables?|multiples|organizador)\b")
FURNITURE_BRAND = re.compile(r"^(?:rta (?:design|muebles)|virtual muebles.*|tuhome.*|gio home|electrolux|zak designs|vm hogar|prodehogar|maximuebles.*)$")


def domain_of(p):
    d = _domain_of(p)
    if d in ("food", "alcohol", "supplement", "medicine", "personal_care", "cleaning") and not p.get("nutrition") and not p.get("ingredients") \
            and (FURNITURE_BRAND.search(norm(p.get("brand") or "").strip()) or FURNITURE.search(norm(p.get("name") or "")) and not OBJECT_NOT.search(norm(p.get("name") or ""))):
        return "other"
    if d in ("food", "alcohol", "supplement", "medicine", "other"):
        name = norm(p.get("name") or "")
        if HAIR_SKIN.search(name) and not (d == "medicine" and "minoxidil" in name):
            return "personal_care"
        if d != "other" and OBJECT_LEAD.search(name) and not OBJECT_NOT.search(name) and not p.get("nutrition"):
            return "other"
    return d


def _domain_of(p):
    g = (p.get("invima_group") or "").upper()
    name = norm(p.get("name") or "")
    if re.search(r"^(?:alimento )?(?:whiskas|pedigree|felix|cat chow|dog chow|gatsy|chunky|purina|royal canin|dogourmet|ringo|oh maigat|monello)\b", name):
        return "pet"
    if BUN.search(name):
        return "food"
    if NOT_EATEN.search(name) and not NOT_EATEN_NOT.search(name):
        return "personal_care"
    if HOUSE_ITEM.search(name) and not NOT_EATEN_NOT.search(name):
        return "other"
    if PET_NAME.search(name):
        return "pet"
    if re.search(r"^(?:kotex|nosotras|toallas? (?:higienicas?|ultrafinas?|femeninas?)|protectores diarios)\b", name):
        return "personal_care"
    if re.search(r"\bjohnson'?s?\b", name) and not re.search(r"cera|raid|glade|pledge|ziploc", name):
        return "personal_care"
    if re.search(r"^jabon\b", name) and re.search(r"detergente|lavanderia|cuidado de la ropa", norm(p.get("category") or "")) and not re.search(r"manos|tocador|intimo|facial|corporal|antibacterial", name):
        return "cleaning"
    if PC_LEAD.search(name) and not FOOD_NAME.search(name) and not SUPP_PET_CAT.search(name) and not re.search(r"\bcanin|\bfelin|\bdogs?\b|\bcats?\b|juguete|porta|estuche para|organizador|molde", name):
        return "personal_care"
    if FOOD_LEAD2.search(name) and not FOOD_LEAD2_NOT.search(name) and not LEAD_PET.search(name + " " + norm(p.get("category") or "")):
        return "food"
    if re.search(r"\bjarabe (?:para )?(?:la )?tos\b", name):
        return "medicine"
    if GYM_NAME.search(name) and not re.search(r"shampoo|jabon|crema|camiseta|vaso|shaker|guante", name):
        return "supplement"
    if LEAD_OTHER.search(name):
        return "other"
    cat0 = norm(p.get("category") or "")
    if LEAD_FOOD.search(name) and not LEAD_NOT.search(name) and not LEAD_PET.search(name + " " + cat0):
        return "food"
    if re.search(r"^(?:vinho|vino|whisky|whiskey|tequila|ron|vodka|ginebra|cerveza|aguardiente|bacardi|champagne|espumante)\b", name) and not re.search(r"vinagre|copa|vaso|salsa|sin alcohol|0[.,]0|shampoo|champu|polariza|capilar|cabello|corporal|jabon|esmalte|labial", name):
        return "alcohol"
    found = [v for k, v in INVIMA_DOMAIN.items() if k in g]
    if not found or found[0] == "food":
        t = toiletry_by_name(name)
        if t:
            return t
    if found:
        return found[0]
    # shared store aisles ("licores y cigarrillos") must not decide between alcohol and tobacco: the name does
    for d, r in DOMAIN_RX:
        if d in ("tobacco", "alcohol") and r.search(name):
            return d
    if supplement_by_name(name, norm(p.get("category") or "")):
        return "supplement"
    if CLEAN_STRONG_NAME.search(name):
        return "cleaning"
    text = norm((p.get("category") or "") + " " + (p.get("name") or ""))
    for d, r in DOMAIN_RX:
        if d == "tobacco" and not r.search(name):
            continue
        if r.search(text):
            return d
    if p.get("nutrition") or (not (p.get("category") or "").strip(" /") and food_by_name(name)):
        return "food"
    return "other"


def hits(key, text):
    if not text:
        return []
    return sorted({m.group(1) for m in R[key].finditer(text)})


# ---------------------------------- TAXONOMY EXPOSED TO THE APP (account settings)
TAXONOMY = {
    "diets": {
        "vegan": "Vegano", "vegetarian": "Vegetariano (lacto-ovo)", "lacto_vegetarian": "Lacto-vegetariano (sin huevo)",
        "ovo_vegetarian": "Ovo-vegetariano (sin lácteos)", "pescatarian": "Pescetariano", "no_red_meat": "Sin carnes rojas",
        "no_pork": "Sin cerdo", "halal": "Halal", "kosher": "Kosher", "jain": "Jainista (sin raíces, carne, huevo, miel)",
        "gluten_free": "Sin gluten", "dairy_free": "Sin lácteos", "keto": "Keto", "low_carb": "Bajo en carbohidratos",
        "paleo": "Paleo", "whole30": "Whole30", "mediterranean": "Mediterránea", "dash": "DASH (presión arterial)",
        "low_sodium": "Bajo en sodio", "low_sugar": "Bajo en azúcar", "sugar_free": "Sin azúcar", "no_sweeteners": "Sin edulcorantes",
        "low_fat": "Bajo en grasa", "high_protein": "Alto en proteína", "high_fiber": "Alto en fibra", "low_fodmap": "Baja en FODMAP",
        "alcohol_free": "Sin alcohol", "organic": "Orgánico", "non_gmo": "Sin transgénicos", "palm_oil_free": "Sin aceite de palma",
        "no_ultra_processed": "Sin ultraprocesados", "no_seed_oils": "Sin aceites de semillas", "clean_beauty": "Cosmética 'limpia'",
        "vegan_cosmetics": "Cosmética vegana", "cruelty_free": "Cruelty-free (no testado en animales)", "fragrance_free": "Sin fragancia",
        "paraben_free": "Sin parabenos", "sulfate_free": "Sin sulfatos", "silicone_free": "Sin siliconas", "mineral_oil_free": "Sin aceite mineral",
    },
    "allergies": {k: v["label_es"] for k, v in ALLERGENS.items()} | {
        "fragrance_allergens": "Alérgenos de fragancia (lista UE, 80+)", "isothiazolinones": "Metilisotiazolinona (MI/MCI)",
        "formaldehyde": "Formaldehído y liberadores", "parabens": "Parabenos", "ppd_hair_dye": "PPD (tintes de cabello)",
        "lanolin": "Lanolina", "nickel": "Níquel", "propylene_glycol": "Propilenglicol", "cocamidopropyl_betaine": "Cocamidopropil betaína"},
    "intolerances": {k: v["label_es"] for k, v in INTOLERANCES.items()},
    "conditions": {
        "diabetes": "Diabetes / prediabetes / resistencia a la insulina", "hypertension": "Hipertensión",
        "high_cholesterol": "Colesterol alto / dislipidemia", "heart_disease": "Enfermedad cardiovascular",
        "kidney_disease": "Enfermedad renal crónica", "gout": "Gota / ácido úrico alto", "celiac": "Enfermedad celíaca",
        "pku": "Fenilcetonuria (PKU)", "ibs": "Colon irritable (SII)", "gerd": "Reflujo / gastritis", "obesity": "Sobrepeso / control de peso",
        "fatty_liver": "Hígado graso", "pregnancy": "Embarazo", "breastfeeding": "Lactancia", "infant": "Bebés (menores de 1 año)",
        "young_children": "Niños pequeños (1-3 años)", "adhd": "TDAH / hiperactividad (colorantes)", "migraine": "Migraña",
        "osteoporosis": "Osteoporosis", "anxiety_insomnia": "Ansiedad / insomnio (cafeína)", "asthma": "Asma / sensibilidad respiratoria",
        "atopic_dermatitis": "Dermatitis atópica / eccema", "contact_dermatitis": "Dermatitis de contacto",
        "psoriasis": "Psoriasis", "rosacea": "Rosácea", "acne": "Piel con tendencia acnéica", "sensitive_skin": "Piel sensible",
        "photosensitivity": "Fotosensibilidad", "seborrheic_dermatitis": "Dermatitis seborreica",
    },
}


def compute(p):
    """p: {ean,name,category,invima_group,ingredients,claims:[...],label_allergens:[...],off_allergens:[...],off_traces:[...],
            off_labels:[...],off_analysis:[...],nova,nutrition:{kcal,sugars_g,added_sugars_g,sat_fat_g,trans_fat_g,sodium_mg,fat_g,
            protein_g,carbs_g,fiber_g,is_liquid},seals:{exceso_sodio,...}}"""
    dom = domain_of(p)
    raw = norm(p.get("ingredients"))
    # OFF "analysis" tags (en:vegan, en:palm-oil-free...) are OFF's own estimates from ingredients, not package claims
    claims_txt = norm(" ".join([str(x) for x in (p.get("claims") or [])] + (p.get("off_labels") or [])
                               + [p.get("name") or ""]))
    has_ing = len(raw) >= 8
    text = EXCLUDE_RX.sub(" ", raw)
    m = TRACES_SPLIT.search(text)
    main, traces = (text[:m.start()], text[m.start():]) if m else (text, "")
    if p.get("label_allergens"):
        traces_extra = norm(" ".join(map(str, p["label_allergens"])))
    else:
        traces_extra = ""
    off_al = set(p.get("off_allergens") or [])
    off_tr = set(p.get("off_traces") or [])
    claim = {k: bool(R["claim_" + k].search(claims_txt)) for k in CLAIMS}
    n = p.get("nutrition") or {}
    s = p.get("seals") or {}
    out = {"domain": dom}
    F = {}

    def put(k, status, reasons=()):
        F[k] = [status, sorted(set(r for r in reasons if r))[:6]]

    # ---------------- allergens
    for k, v in ALLERGENS.items():
        if dom in ("medicine",):
            continue
        h = hits("al_" + k, main) if not v.get("noexclude") else hits("al_" + k, raw)
        ref = hits("al_" + k + "_ref", main) if v.get("refined") else []
        if k == "soy" and ref and not h:
            # only highly refined soy oil
            put("al_soy", "traces", ["aceite de soya refinado"])
            continue
        if dom in ("personal_care", "cleaning") and k == "milk":
            # cosmetic "body milk", "leche limpiadora", "cream", "shea butter" are product types, not dairy
            h = [x for x in h if x not in ("milk", "leche", "cream", "butter", "mantequilla", "nata")]
        t = hits("al_" + k, traces)
        offc = any(o in off_al for o in v.get("off", []))
        offt = any(o in off_tr for o in v.get("off", []))
        freeclaim = (k == "gluten" and claim["gluten_free"]) or (k == "milk" and claim["dairy_free"]) or \
                    (k in ("peanuts", "tree_nuts") and claim["nut_free"]) or (k == "eggs" and claim["egg_free"])
        if k == "gluten" and h and set(h) <= {"avena", "oat", "oats", "avena sativa"}:
            put("al_gluten", "free" if freeclaim else "traces", ["avena (posible contaminación con gluten)"])
            continue
        if h or offc:
            put("al_" + k, "contains", h or ["Open Food Facts"])
        elif t or offt or (traces_extra and R["al_" + k].search(traces_extra) and "trazas" in traces_extra):
            put("al_" + k, "traces", t or ["trazas declaradas"])
        elif freeclaim:
            put("al_" + k, "free", ["declaración en el empaque"])
        elif has_ing:
            put("al_" + k, "not_detected")
        else:
            put("al_" + k, "unknown")

    # ---------------- cosmetic allergens
    if dom in ("personal_care", "cleaning"):
        for k, key in [("fragrance_allergens", "EU_FRAGRANCE_ALLERGENS"), ("isothiazolinones", "ISOTHIAZOLINONES"),
                       ("formaldehyde", "FORMALDEHYDE"), ("parabens", "PARABENS"), ("ppd_hair_dye", "PPD"), ("nickel", "NICKEL")]:
            h = hits(key, text)
            if k == "fragrance_allergens":
                h += hits("FRAGRANCE", text)
            put("al_" + k, "contains" if h else ("not_detected" if has_ing else "unknown"), h)
        for k, terms in [("lanolin", ["lanolin", "lanolina", "lanolin alcohol", "adeps lanae"]),
                         ("propylene_glycol", ["propylene glycol", "propilenglicol"]),
                         ("cocamidopropyl_betaine", ["cocamidopropyl betaine", "cocamidopropil betaina"])]:
            h = [t for t in terms if t in text]
            put("al_" + k, "contains" if h else ("not_detected" if has_ing else "unknown"), h)

    # ---------------- intolerances
    if dom in ("food", "supplement", "alcohol", "other"):
        for k, v in INTOLERANCES.items():
            if v.get("via"):
                base = F.get("al_" + v["via"], ["unknown", []])
                st, rs = base
                if k == "lactose" and st == "contains":
                    red = [r for r in v["reduced"] if r in raw or r in claims_txt]
                    if red:
                        st, rs = "reduced", red
                if k == "lactose" and claim["lactose_free"] and st in ("not_detected", "unknown"):
                    st, rs = "free", ["declaración en el empaque"]
                put("in_" + k, st, rs)
                continue
            h = hits("in_" + k, main)
            t = hits("in_" + k, traces)
            put("in_" + k, "contains" if h else ("traces" if t else ("not_detected" if has_ing else "unknown")), h or t)
        if dom == "alcohol":
            put("in_alcohol_food", "contains", ["bebida alcohólica"])
            put("in_sulphites", "contains" if R["al_sulphites"].search(text) or "vino" in norm(p.get("category")) else
                F["in_sulphites"][0], F["in_sulphites"][1] or ["vino (contiene sulfitos)"])

    # ---------------- diets
    meat, landby = hits("MEAT", main), hits("LAND_ANIMAL_BY", main)
    fish = hits("al_fish", main) + hits("al_crustaceans", main) + hits("al_molluscs", main)
    dairy = F.get("al_milk", ["", []])[0] == "contains"
    egg = F.get("al_eggs", ["", []])[0] == "contains"
    bee, insect, other, maybe = hits("BEE", main), hits("INSECT", main), hits("OTHER_ANIMAL", main), hits("ANIMAL_MAYBE", main)
    pork, porkm = hits("PORK", main), hits("PORK_MAYBE", main)
    alcohol_ing = hits("in_alcohol_food", main) or (["bebida alcohólica"] if dom == "alcohol" else [])
    an = p.get("off_analysis") or []

    def diet(k, bad, maybe_=(), claimed=False, need_ing=True):
        if bad:   # an ingredient that breaks the diet beats any claim (wrong/old claims, OFF estimates)
            put(k, "no", bad)
        elif claimed:
            put(k, "yes", ["certificación / declaración"])
        elif maybe_:
            put(k, "caution", maybe_)
        elif has_ing or not need_ing:
            put(k, "likely")
        else:
            put(k, "unknown")

    if dom in ("food", "supplement", "alcohol", "other"):
        diet("d_vegan", meat + landby + fish + (["lácteos"] if dairy else []) + (["huevo"] if egg else []) + bee + insect + other
             + (["no vegano (OFF)"] if "en:non-vegan" in an else []), maybe, claim["vegan"])
        diet("d_vegetarian", meat + landby + fish + insect + (["no vegetariano (OFF)"] if "en:non-vegetarian" in an else []),
             [], claim["vegetarian"] or claim["vegan"])
        diet("d_lacto_vegetarian", meat + landby + fish + insect + (["huevo"] if egg else []), [], claim["vegan"])
        diet("d_ovo_vegetarian", meat + landby + fish + insect + (["lácteos"] if dairy else []), [], claim["vegan"])
        diet("d_pescatarian", meat + [x for x in landby if "pescado" not in x], [], claim["vegan"] or claim["vegetarian"])
        diet("d_no_red_meat", [x for x in meat if x not in ("pollo", "pavo", "gallina", "pato", "chicken", "turkey", "caldo de pollo",
                                                                "chicken broth")], [], claim["vegan"] or claim["vegetarian"])
        diet("d_no_pork", pork, porkm, claim["vegan"] or claim["vegetarian"] or claim["halal"] or claim["kosher"])
        halal_bad = pork + alcohol_ing
        put("d_halal", "yes", ["certificación halal"]) if claim["halal"] else \
            put("d_halal", "no", halal_bad) if halal_bad else put("d_halal", "unknown", porkm + landby)
        shell = hits("al_crustaceans", main) + hits("al_molluscs", main)
        kosher_bad = pork + shell + (["carne con lácteos"] if meat and dairy else [])
        put("d_kosher", "yes", ["certificación kosher"]) if claim["kosher"] else \
            put("d_kosher", "no", kosher_bad) if kosher_bad else put("d_kosher", "unknown")
        diet("d_jain", meat + landby + fish + (["huevo"] if egg else []) + bee + insect + hits("ROOT_VEG", main), maybe)
        gl = F.get("al_gluten", ["unknown", []])
        put("d_gluten_free", {"free": "yes", "contains": "no", "traces": "caution", "not_detected": "likely"}.get(gl[0], "unknown"), gl[1])
        ml = F.get("al_milk", ["unknown", []])
        put("d_dairy_free", {"free": "yes", "contains": "no", "traces": "caution", "not_detected": "likely"}.get(ml[0], "unknown"), ml[1])
        put("d_alcohol_free", "no" if alcohol_ing else ("likely" if has_ing else "unknown"), alcohol_ing)
        put("d_organic", "yes" if claim["organic"] else "unknown")
        put("d_non_gmo", "yes" if claim["non_gmo"] else "unknown")
        palm = hits("PALM", main)
        put("d_palm_oil_free", "yes" if claim["palm_free"] else ("no" if palm or "en:palm-oil" in an else ("likely" if has_ing else "unknown")), palm)
        sw = hits("SWEETENERS", main)
        put("d_no_sweeteners", "no" if sw or s.get("contiene_edulcorante") else ("likely" if has_ing else "unknown"), sw)
        seeds = hits("SEED_OILS", main)
        put("d_no_seed_oils", "no" if seeds else ("likely" if has_ing else "unknown"), seeds)
        upf = hits("UPF_MARKERS", main) + sw + hits("HYDROGENATED", main)
        nova = str(p.get("nova") or "")
        put("d_no_ultra_processed", "no" if nova == "4" or len(upf) >= 1 else ("likely" if has_ing and nova in ("", "1", "2", "3") else "unknown"),
            upf + (["NOVA 4"] if nova == "4" else []))
        grains, legumes, sugars = hits("GRAINS", main), hits("LEGUMES", main), hits("REFINED_SUGARS", main)
        diet("d_paleo", grains + legumes + (["lácteos"] if dairy else []) + sugars + seeds + upf)
        diet("d_whole30", grains + legumes + (["lácteos"] if dairy else []) + sugars + sw + alcohol_ing + seeds
             + hits("in_msg_glutamate", main) + hits("al_sulphites", main) + (["carragenina"] if "carragenina" in main else []))
        fod = hits("in_fodmap", main)
        put("d_low_fodmap", "no" if fod else ("likely" if has_ing else "unknown"), fod)

    # nutrition-based diets (food/drink only)
    kcal, carbs, fiber = n.get("kcal"), n.get("carbs_g"), n.get("fiber_g")
    liquid = bool(n.get("is_liquid"))
    if dom in ("food", "supplement", "alcohol", "other") and n:
        if carbs is not None:
            net = max(0.0, float(carbs) - float(fiber or 0))
            put("d_keto", "yes" if net <= (2 if liquid else 5) else ("caution" if net <= 10 else "no"), [f"{net:.1f} g carb. netos/100{'ml' if liquid else 'g'}"])
            put("d_low_carb", "yes" if net <= 15 else ("caution" if net <= 30 else "no"), [f"{net:.1f} g carb. netos/100{'ml' if liquid else 'g'}"])
        na = n.get("sodium_mg")
        if na is not None:
            put("d_low_sodium", "yes" if na <= 120 else ("caution" if na <= 300 and not s.get("exceso_sodio") else "no"), [f"{na:.0f} mg sodio/100"])
        sug = n.get("sugars_g")
        if sug is not None:
            lim = 2.5 if liquid else 5
            put("d_low_sugar", "yes" if sug <= lim and not s.get("exceso_azucares") else ("no" if s.get("exceso_azucares") or sug > (11.25 if liquid else 22.5) else "caution"),
                [f"{sug:.1f} g azúcares/100"])
            put("d_sugar_free", "yes" if sug <= 0.5 else "no", [f"{sug:.1f} g azúcares/100"])
        fat = n.get("fat_g")
        if fat is not None:
            put("d_low_fat", "yes" if fat <= (1.5 if liquid else 3) else ("caution" if fat <= 17.5 else "no"), [f"{fat:.1f} g grasa/100"])
        prot = n.get("protein_g")
        if prot is not None and kcal:
            share = prot * 4 / kcal
            put("d_high_protein", "yes" if share >= 0.20 else "no", [f"{share*100:.0f}% energía de proteína"])
        if fiber is not None:
            put("d_high_fiber", "yes" if fiber >= 6 else ("caution" if fiber >= 3 else "no"), [f"{fiber:.1f} g fibra/100"])
        seals_on = [k for k in ("exceso_sodio", "exceso_grasas_saturadas", "exceso_grasas_trans", "exceso_azucares") if s.get(k)]
        put("d_dash", "no" if any(s.get(k) for k in ("exceso_sodio", "exceso_grasas_saturadas", "exceso_grasas_trans")) else "likely",
            [x.replace("_", " ") for x in seals_on])
        sweet_hi = (n.get("sugars_g") or 0) >= 15 or bool(hits("REFINED_SUGARS", main.split(",")[0] if main else ""))
        upf = F.get("d_no_ultra_processed", [""])[0] == "no"
        put("d_mediterranean", "no" if s.get("exceso_grasas_trans") or len(seals_on) >= 2 else
            ("caution" if seals_on or hits("HYDROGENATED", main) or sweet_hi or upf else "likely"),
            [x.replace("_", " ") for x in seals_on] + hits("HYDROGENATED", main) + (["dulce / alto en azúcares"] if sweet_hi else [])
            + (["ultraprocesado"] if upf else []))
    # if no nutrition: sugar_free claim
    if dom in ("food", "supplement") and claim["sugar_free"] and "d_sugar_free" not in F:
        put("d_sugar_free", "yes", ["declaración en el empaque"])

    # ---------------- personal-care preferences
    if dom in ("personal_care",):
        animal_cos = hits("BEE", text) + hits("INSECT", text) + hits("OTHER_ANIMAL", text) + hits("al_milk", main) \
            + [x for x in hits("LAND_ANIMAL_BY", text)]
        diet("d_vegan_cosmetics", animal_cos, [m for m in hits("ANIMAL_MAYBE", text) if m in ("squalene", "escualeno", "estearato", "acido estearico")],
             claim["vegan"])
        put("d_cruelty_free", "yes" if claim["cruelty_free"] else "unknown")
        fr = hits("FRAGRANCE", text) + hits("EU_FRAGRANCE_ALLERGENS", text)
        put("d_fragrance_free", "yes" if claim["fragrance_free"] and not fr else ("no" if fr else ("likely" if has_ing else "unknown")), fr)
        pb = hits("PARABENS", text)
        put("d_paraben_free", "no" if pb else ("yes" if claim["paraben_free"] else ("likely" if has_ing else "unknown")), pb)
        sf = hits("SULFATES", text)
        put("d_sulfate_free", "no" if sf else ("yes" if claim["sulfate_free"] else ("likely" if has_ing else "unknown")), sf)
        si = hits("SILICONES", text)
        put("d_silicone_free", "no" if si else ("yes" if claim["silicone_free"] else ("likely" if has_ing else "unknown")), si)
        mo = hits("MINERAL_OIL", text)
        put("d_mineral_oil_free", "no" if mo else ("likely" if has_ing else "unknown"), mo)
        ed = hits("ENDOCRINE", text) + hits("FORMALDEHYDE", text) + hits("ISOTHIAZOLINONES", text)
        put("d_clean_beauty", "no" if ed else ("likely" if has_ing else "unknown"), ed)
        put("d_alcohol_free", "no" if hits("DRYING_ALCOHOL", text) else ("yes" if claim["alcohol_free"] else ("likely" if has_ing else "unknown")),
            hits("DRYING_ALCOHOL", text))

    # ---------------- conditions: food
    C = {}

    def cond(k, avoid, caution=(), ok_if=True):
        if avoid:
            C[k] = ["avoid", avoid]
        elif caution:
            C[k] = ["caution", list(caution)]
        elif ok_if:
            C[k] = ["ok", []]
        else:
            C[k] = ["unknown", []]

    if dom in ("food", "supplement", "alcohol", "other"):
        know = has_ing or bool(n)
        sug = n.get("sugars_g")
        sweet = hits("REFINED_SUGARS", main)
        first = main.split(",")[0] if main else ""
        cond("diabetes", (["sello exceso en azúcares"] if s.get("exceso_azucares") else []) + ([f"{sug:.0f} g azúcares/100"] if sug and sug >= 22.5 else [])
             + (["azúcar es el primer ingrediente"] if R["REFINED_SUGARS"].search(first) else []),
             sweet + (["harinas refinadas"] if hits("GRAINS", main) and (carbs or 0) > 60 else [])
             + [x + " (señal cardiovascular en estudios 2023-24)" for x in [y for y in hits("in_polyols", main) if any(w in y for w in ("eritritol", "erythritol", "xilitol", "xylitol"))]]
             + (["bebida alcohólica (consumo moderado y con comida)"] if dom == "alcohol" else []), know)
        na = n.get("sodium_mg")
        cond("hypertension", (["sello exceso en sodio"] if s.get("exceso_sodio") else []) + ([f"{na:.0f} mg sodio/100"] if na and na >= 600 else []),
             ([f"{na:.0f} mg sodio/100"] if na and na >= 300 else []) + hits("in_msg_glutamate", main) + (["alcohol"] if alcohol_ing else []), know)
        hyd = hits("HYDROGENATED", main)
        # fully hydrogenated fats carry ~no trans; when the label declares 0 trans, a 'hidrogenado' word is a caution, not avoid
        tr = n.get("trans_fat_g")
        hyd_avoid, hyd_caut = (hyd, []) if not (isinstance(tr, (int, float)) and tr <= 0.1) else ([], [h + " (0 g trans declarados)" for h in hyd])
        polyol_ing = hits("in_polyols", main)
        sugar_alc = [x for x in polyol_ing if any(w in x for w in ("eritritol", "erythritol", "xilitol", "xylitol", "968", "967"))]
        cond("high_cholesterol", (["sello exceso en grasas trans"] if s.get("exceso_grasas_trans") else []) + hyd_avoid
             + (["sello exceso en grasas saturadas"] if s.get("exceso_grasas_saturadas") else []),
             hyd_caut + hits("PALM", main) + [x for x in ("manteca", "mantequilla", "aceite de coco", "tocino", "crema de leche") if x in main], know)
        cond("heart_disease", [k.replace("exceso_", "exceso en ").replace("_", " ") for k in ("exceso_sodio", "exceso_grasas_trans", "exceso_grasas_saturadas") if s.get(k)] + hyd_avoid,
             hyd_caut + (["sello exceso en azúcares"] if s.get("exceso_azucares") else []) + (["alcohol"] if alcohol_ing else [])
             + [x + " (estudios 2023-24: señal en coagulación; precaución)" for x in sugar_alc], know)
        phos = [x for x in hits("PHOSPHATES", main) if not ("pirofosfato" in x and re.search(r"pirofosfato ferrico|ferric pyrophosphate", main))]
        cond("kidney_disease", phos + hits("POTASSIUM_ADD", main) + (["sello exceso en sodio"] if s.get("exceso_sodio") else []),
             (["alto en proteína"] if F.get("d_high_protein", [""])[0] == "yes" else []), know)
        sugary_drink = bool(re.search(r"gaseosa|refresco|bebida azucarada|jugo|nectar|soda", norm(p.get("name") or ""))) and (n.get("sugars_g") or 0) >= 5
        cond("gout", hits("PURINES", main) + (["bebida alcohólica"] if dom == "alcohol" and "cerveza" in norm(p.get("name")) else [])
             + (["bebida azucarada (fructosa)"] if sugary_drink else []),
             (["alcohol"] if alcohol_ing else []) + hits("PURINES_MOD", main) + meat[:3] + hits("al_crustaceans", main), know)
        gl = F.get("al_gluten", ["unknown", []])
        items = [x.strip() for x in re.split(r",|\by\b", main) if x.strip()]
        risky = re.search(r"harina|almidon|cereal|malta|avena|cebada|centeno|trigo|saboriz|sabor|aroma|espesante|proteina vegetal|"
                          r"hidrolizad|extracto|salsa|condimento|especia|levadura|modificad|maltodextrina|jarabe|fibra|galleta|pan", main)
        simple_gf = gl[0] == "not_detected" and 0 < len(items) <= 5 and not risky
        C["celiac"] = {"contains": ["avoid", gl[1]], "traces": ["avoid", gl[1] or ["trazas de gluten"]], "free": ["ok", ["declarado sin gluten en el empaque (< 20 mg/kg)"]],
                       "not_detected": (["ok", ["ingredientes naturalmente sin gluten"]] if simple_gf else
                                        ["caution", ["sin gluten en la lista de ingredientes, pero no certificado: verifique el empaque"]])}.get(gl[0], ["unknown", []])
        asp = [x for x in hits("SWEETENERS", main) if x.startswith(("aspart", "e951", "e 951", "ins 951", "e962", "e 962", "ins 962"))]
        cond("pku", asp + (["contiene fuente de fenilalanina"] if "fenilalanina" in raw else []),
             (["alto en proteína"] if F.get("d_high_protein", [""])[0] == "yes" else []), know)
        pol100 = n.get("polyols_g")
        pol_fodmap = [x for x in hits("in_polyols", main) if not any(w in x for w in ("eritritol", "erythritol", "968"))]
        top3 = ",".join(main.split(",")[:3])
        strong = (isinstance(pol100, (int, float)) and pol100 >= 10) or any(x in top3 for x in pol_fodmap)
        lax = ([f"{pol100:.0f} g polialcoholes/100: efecto laxante" if isinstance(pol100, (int, float)) and pol100 >= 10
                else "polialcoholes entre los primeros ingredientes: efecto laxante"] if strong and pol_fodmap else
               (["polialcoholes: efecto laxante en exceso"] if pol_fodmap else []))
        lactfree = bool(re.search(r"lactasa|deslactosad|sin lactosa|lactose free", main + " " + claims_txt))
        fod = [x for x in hits("in_fodmap", main) if not (lactfree and x in ("leche", "lactosa", "milk", "lactose"))]
        cond("ibs", [], pol_fodmap[:2] + lax + fod + hits("in_caffeine", main) + hits("in_spicy_capsaicin", main), know)
        fat = n.get("fat_g")
        cond("gerd", [], hits("REFLUX", main) + ([f"{fat:.0f} g grasa/100"] if fat and fat >= 17.5 else []) + (["alcohol"] if alcohol_ing else []), know)
        nseals = sum(1 for k in ("exceso_sodio", "exceso_grasas_saturadas", "exceso_grasas_trans", "exceso_azucares") if s.get(k))
        cond("obesity", ([f"{nseals} sellos de advertencia"] if nseals >= 2 else []) + ([f"{kcal:.0f} kcal/100"] if kcal and kcal >= 400 and nseals else []),
             ([f"{nseals} sello"] if nseals == 1 else []) + (["ultraprocesado"] if F.get("d_no_ultra_processed", [""])[0] == "no" else []), know)
        cond("fatty_liver", [x for x in hits("in_fructose", main) if "fructosa" in x or "fructose" in x] + (["alcohol"] if alcohol_ing else [])
             + (["sello exceso en azúcares"] if s.get("exceso_azucares") else []), (["sello exceso en grasas saturadas"] if s.get("exceso_grasas_saturadas") else []), know)
        caf = hits("in_caffeine", main)
        energy = bool(re.search(r"energizante|energy drink|bebida energetica", norm((p.get("name") or "") + " " + (p.get("category") or ""))))
        cond("pregnancy", alcohol_ing + hits("UNPASTEURIZED", raw) + hits("HIGH_MERCURY", main) + (["bebida energizante"] if energy else [])
             + [x for x in ("higado", "pate", "paté") if x in main],
             caf + hits("HERBS_PREGNANCY", main) + [x for x in hits("SWEETENERS", main) if "sacarina" in x or "ciclamato" in x], know)
        cond("breastfeeding", alcohol_ing + (["bebida energizante"] if energy else []), caf, know)
        cond("infant", [x for x in hits("BEE", main) if "miel" in x or "honey" in x] + alcohol_ing + caf + hits("SWEETENERS", main)
             + (["sello exceso en sodio"] if s.get("exceso_sodio") else []) + (["sello exceso en azúcares"] if s.get("exceso_azucares") else []),
             hits("SOUTHAMPTON", main) + hits("in_spicy_capsaicin", main), know)
        cond("young_children", alcohol_ing + caf + (["bebida energizante"] if energy else []),
             lax + hits("SWEETENERS", main) + hits("SOUTHAMPTON", main) + (["sello exceso en azúcares"] if s.get("exceso_azucares") else []), know)
        cond("adhd", hits("SOUTHAMPTON", main), hits("in_benzoates", main) + caf, know)
        # 2025 evidence holds only for alcohol and caffeine (pass 4, 2026-12-20); MSG/aspartame/nitrites/tyramine are info only
        cond("migraine", [], caf + alcohol_ing, know)
        cond("osteoporosis", [], [x for x in hits("PHOSPHATES", main) if "fosforico" in x or "338" in x] + caf
             + (["sello exceso en sodio"] if s.get("exceso_sodio") else []) + (["alcohol"] if alcohol_ing else []), know)
        cond("anxiety_insomnia", (["bebida energizante"] if energy else []), caf, know)
        cond("asthma", [], hits("al_sulphites", main), know)

    # ---------------- conditions: personal care
    if dom == "personal_care":
        know = has_ing
        fr = hits("FRAGRANCE", text) + hits("EU_FRAGRANCE_ALLERGENS", text)
        mi, fo, sls = hits("ISOTHIAZOLINONES", text), hits("FORMALDEHYDE", text), hits("SLS_ONLY", text)
        alc, cool, aha, ret = hits("DRYING_ALCOHOL", text), hits("IRRITANT_COOLING", text), hits("AHA_BHA", text), hits("RETINOIDS", text)
        lan = [t for t in ("lanolin", "lanolina") if t in text]
        pg = [t for t in ("propylene glycol", "propilenglicol") if t in text]
        cab = [t for t in ("cocamidopropyl betaine", "cocamidopropil betaina") if t in text]
        cond("atopic_dermatitis", fr + mi + fo + sls, alc + lan + pg + cab + cool, know)
        cond("contact_dermatitis", mi + fo + hits("EU_FRAGRANCE_ALLERGENS", text) + hits("PPD", text), hits("FRAGRANCE", text) + lan + cab + hits("PARABENS", text), know)
        cond("psoriasis", sls + alc, fr + cool, know)
        cond("rosacea", alc + cool + [x for x in aha if "glicol" in x or "glycol" in x], fr + sls + ret, know)
        cond("acne", hits("COMEDOGENIC", text), hits("MINERAL_OIL", text), know)
        cond("sensitive_skin", fr + mi + alc + sls, cool + aha + ret + fo, know)
        cond("photosensitivity", ret + [x for x in aha if "salicyl" not in x and "salicil" not in x],
             [t for t in ("bergamot", "bergamota", "citrus aurantium bergamia", "lime oil", "aceite de lima") if t in text], know)
        cond("seborrheic_dermatitis", [], alc + fr, know)
        cond("pregnancy", hits("PREG_COSMETIC_AVOID", text), hits("PREG_COSMETIC_CAUTION", text) + ["aceites esenciales"] * bool(hits("FRAGRANCE", text) and "esencial" in text), know)
        cond("breastfeeding", [], ret + [t for t in ("hydroquinone", "hidroquinona") if t in text], know)
        cond("infant", mi + [x for x in hits("BABY_AVOID", text) if x not in mi] + alc, fr + hits("PARABENS", text), know)
        cond("young_children", mi + [x for x in cool if "camphor" in x or "alcanfor" in x], fr + alc, know)
        spray = bool(re.search(r"aerosol|spray|atomizador", norm(p.get("name"))))
        cond("asthma", [], (["aerosol/spray"] + fr) if spray else [], know)

    # ---------------- conditions: household / cleaning
    if dom == "cleaning":
        know = has_ing or True
        nm = norm((p.get("name") or "") + " " + (p.get("ingredients") or ""))
        resp = sorted({m.group(1) for m in R["RESPIRATORY"].finditer(nm)})
        corr = sorted({m.group(1) for m in R["CORROSIVE"].finditer(nm)})
        cond("asthma", [r for r in resp if r in ("amoniaco", "ammonia", "hipoclorito", "hipoclorito de sodio", "cloro", "acido clorhidrico", "acido muriatico")],
             [r for r in resp if r not in ("amoniaco", "ammonia", "hipoclorito", "cloro")], know)
        cond("atopic_dermatitis", corr + hits("ISOTHIAZOLINONES", text), hits("FRAGRANCE", nm) + hits("SLS_ONLY", text), know)
        cond("contact_dermatitis", hits("ISOTHIAZOLINONES", text) + hits("FORMALDEHYDE", text) + corr, hits("FRAGRANCE", nm), know)
        cond("pregnancy", [], [r for r in resp if r in ("solvente", "thinner", "trementina")], know)
        cond("infant", corr, resp, know)

    for k, v in C.items():
        F["c_" + k] = [v[0], sorted(set(v[1]))[:6]]

    if dom == "tobacco":
        # tobacco / nicotine products: no food flags; harmful for these profiles whatever the ingredients
        F = {k: v for k, v in F.items() if not k.startswith(("al_", "in_", "d_"))}
        for k in ("pregnancy", "breastfeeding", "heart_disease", "hypertension", "asthma", "young_children", "infant"):
            F["c_" + k] = ["avoid", ["tabaco / nicotina"]]

    # claims useful in UI
    out["claims"] = sorted(k for k, v in claim.items() if v)
    out["flags"] = F
    out["has_ingredients"] = has_ing
    out["version"] = VERSION
    return out
