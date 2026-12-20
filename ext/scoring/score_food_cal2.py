"""Food and drink general score (0-100) for the Colombia product DB.  Pure Python, no dependencies.

    score_food(product: dict) -> dict

Input (cpdb.products row, dict): ean, name, brand, category, ingredients (text), nutrition (jsonb with "per_100" dict),
allergens.  per_100 keys used: energy_kcal, fat_g, saturated_fat_g, trans_fat_g, carbohydrates_g, fiber_g, sugars_g,
added_sugars_g, protein_g, sodium_mg.  Optional extras in nutrition: fvl_pct (override of the fruit/veg/legume share),
basis ("ml"/"100ml" marks a drink).  Brand is never used (neutrality principle).

Output: {score 0-100|None, band, nutri_class A-E|None, parts{nutrition,additives,processing}, who_gate, seals, reasons,
         confidence, ...extra detail keys}.

Design (BUILD_SPEC_p2 4.1-4.3, 4.2): score = 0.55 nutrition + 0.25 additives + 0.20 processing, each part 0-100, then caps:
  * one A3 additive            -> score <= 49
  * WHO moderation gate        -> score <= 74 (best band Excelente unreachable)
  * non-water drink whose gate is triggered by sugar/sweetener/flavour/colour -> score <= 49 (design choice, CAP_DRINK_GATE)
  * final score <= min(top of the Nutri-Score class band, nutrition part + 10)  [design choice: E<=24, D<=49, C<=69, B<=84]
  * nutrition missing          -> band "Sin datos", no score.
Bands: Excelente 75-100, Bueno 50-74, Regular 25-49, Malo 0-24.

NUTRI-SCORE 2023 SOURCES (all tables verified against these, 20 Dec 2026):
  [S1] Santé publique France, "Nutri-Score Questions & Answers" (updated algorithm FAQ, V11, 2025-03-17), Tables 6-10,
       category definitions, Appendix 3 (non-nutritive sweeteners):
       https://www.santepubliquefrance.fr/sites/default/files/rdd/document/FAQ-updatedAlgo-V11.pdf
  [S2] Scientific Committee of the Nutri-Score, Second update report (beverages), 2023-03-30 (rijksoverheid.nl /
       AESAN copy http://www.aesan.gob.es/AECOSAN/docs/documentos/Nutri_Score/report_beverages_2023.pdf):
       beverage A/C points tables, NNS +4, B/C 2/3 and C/D 6/7 cut-offs.
  [S3] Nature Food 2024 perspective "Nutri-Score 2023 update" (s43016-024-00920-3), Fig. 1 and ESM: fats (energy from
       saturates 120 kJ/pt, saturates/fat ratio), red-meat protein cap 2, cheese rule, N>=11 / N>=7 protein rules.
  [S4] Cross-check of tables and letter cut-offs: arisenutrint.eu/tools/nutri-score-calculator and
       caloriesnotcount.com/methodology (agree with S1-S3 on every threshold).
"""
import re
import unicodedata

VERSION = "score_food-v1-cal2-2026-12-20"
NS_VERSION = "nutri-score-2023"
SEAL_VERSION = "res810-2492-2022"  # April 2026 draft (UPF rectangle, micro-seals, green seal) NOT final: not implemented

W_NUTRITION, W_ADDITIVES, W_PROCESSING = 0.55, 0.25, 0.20
CAP_A3 = 49
CAP_GATE = 74
CAP_DRINK_GATE = 49          # design choice (not in spec): a non-water drink that trips the WHO gate is never "Bueno"
SEAL_PENALTY = 5             # points per seal inside the Nutrition part (spec: "subtracts"); see SEAL_MODE
# --- calibration run 2 (work/calibration_run2.md) ---------------------------------------------------------------------
SEAL_MODE = "disagree"       # "per_seal": SEAL_PENALTY x seals (run 1) | "none": seals shown only | "disagree": penalty only when the Nutri-Score class is A-C yet a seal fires
SENSORY_DEDUCT = 5           # points deducted per sensory trigger (sweetener / flavour / colour) when the WHO gate fires on sensory triggers only
SENSORY_DEDUCT_MAX = 10      # cap on that deduction
CEILING_MARGIN = 10          # additives/processing may lift the score at most this far above the Nutrition part (offsetting guard); run 2 grid tests 4-10
# A3 (hard cap 49) is reserved for regulator-grade additives: EU-banned / not authorised, IARC 1-2A, FDA-revoked.  Everything
# else (sweeteners, emulsifiers, gums, colours with only cohort or label-warning evidence) stays A0-A2: it lowers the additives
# part but never caps the score.
REGULATOR_A3 = {"171", "127", "128", "173", "924", "924a"}      # E171 (EFSA 2021, EU ban), E127 (FDA 2025), E128 (EU ban), E173 (not authorised in EU), bromate (EU ban)
NITRITES = {"249", "250", "251", "252"}                          # A3 only inside processed meat (IARC Group 1: processed meat)
# evidence tag shown with each additive: regulatory | observational | technological
OBSERVATIONAL = {"951", "962", "955", "950", "954", "952", "961", "960", "466", "433", "407", "407a", "471", "472", "472e", "322", "412", "415", "440",
                 "414", "418", "410", "416", "401", "460", "461", "464", "150c", "150d", "150b", "1442", "1422", "1412", "1414", "1404", "1420", "1450",
                 "420", "421", "965", "967", "968", "953", "966"}
REGULATORY_WARN = {"102", "104", "110", "122", "124", "129", "131", "143"}        # EU label warning for children (Southampton); A2, no cap
# --- calibration run 1 (work/calibration_run1.md) ---------------------------------------------------------------------
CAP_PROCESSED_MEAT = 49      # processed meat (jamon, salchicha, chorizo...) is never "Bueno" (spec 4.2: processed meat heavier; GABA: moderate)
CAP_DISCRETIONARY = 49       # GABA "consumo moderado" foods (candy, fried bag snacks, ice cream, arequipe/bocadillo, soda, bouillon) never "Bueno"
DISCRETIONARY_TERMS = ["helado", "helados", "gomas", "gomitas", "caramelo", "caramelos", "masmelo", "masmelos", "malvavisco", "chicle", "chicles",
                       "chupeta", "chupetas", "mentas", "bon bon", "bocadillo", "bocadillos", "arequipe", "dulce de leche", "manjar", "cocada", "cocadas",
                       "melcocha", "leche condensada", "papas fritas", "papitas", "chips", "chicharron", "chicharrones", "rosquitas", "nachos", "doritos",
                       "cheetos", "tostitos", "platanitos", "gaseosa", "gaseosas", "coca cola", "pepsi", "sprite", "fanta", "colombiana", "kola", "postobon",
                       "quatro", "ginger ale", "malta", "maltas", "energizante", "energizantes", "speed max", "red bull", "monster energy", "vive 100", "vive100", "amper", "rockstar", "caldo en cubo", "cubos", "caldo", "caldos", "mayonesa", "salsa tartara"]
BANDS = [(75, "Excelente"), (50, "Bueno"), (25, "Regular"), (0, "Malo")]

# --------------------------------------------------------------------------------------------------------------
# Nutri-Score 2023 point tables.  Rule: one point for every threshold the value is strictly ABOVE ([S1] "> x").
GEN_ENERGY_KJ = [335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350]                       # [S1 T5]
GEN_SUGARS = [3.4, 6.8, 10, 14, 17, 20, 24, 27, 31, 34, 37, 41, 44, 48, 51]                       # [S1 T5]
GEN_SATFAT = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]                                                       # [S1 T5]
GEN_SALT = [round(0.2 * i, 1) for i in range(1, 21)]                                              # 0.2..4.0 g [S1 T5]
GEN_PROTEIN = [2.4, 4.8, 7.2, 9.6, 12, 14, 17]                                                    # [S1 T6]
GEN_FIBRE = [3.0, 4.1, 5.2, 6.3, 7.4]                                                             # [S1 T6]
GEN_FVL = [(80, 5), (60, 2), (40, 1)]                                                              # >80:5 >60:2 >40:1 [S1 T6]
# fats, oils, nuts, seeds [S1 T7/T8, S3]
FAT_ENERGY_SAT_KJ = [120, 240, 360, 480, 600, 720, 840, 960, 1080, 1200]                          # kJ from saturates (37 kJ/g)
FAT_SAT_RATIO = [10, 16, 22, 28, 34, 40, 46, 52, 58, 64]                                          # sat/total fat %, ">=" per S1 "<10% 0 .. >=64% 10"
SAT_KJ_PER_G = 37
# beverages [S1 T9/T10, S2]: values are UPPER bounds ("<= x" earns the lower points) -> points = bounds exceeded
BEV_ENERGY_KJ = [30, 90, 150, 210, 240, 270, 300, 330, 360, 390]
BEV_SUGARS = [0.5, 2, 3.5, 5, 6, 7, 8, 9, 10, 11]
BEV_PROTEIN = [1.2, 1.5, 1.8, 2.1, 2.4, 2.7, 3.0]
BEV_FVL = [(80, 6), (60, 4), (40, 2)]
BEV_NNS_POINTS = 4                                                                                  # [S2]

# letter cut-offs on the final raw score [S1/S2/S4]
CUTS_GENERAL = [("A", 0), ("B", 2), ("C", 10), ("D", 18), ("E", 10 ** 6)]          # A<=0, B 1-2, C 3-10, D 11-18, E>=19
CUTS_FATS = [("A", -6), ("B", 2), ("C", 10), ("D", 18), ("E", 10 ** 6)]            # A<=-6, B -5..2, ...
CUTS_BEV = [("B", 2), ("C", 6), ("D", 9), ("E", 10 ** 6)]                          # water = only A; B<=2, C 3-6, D 7-9, E>=10

# nutrition 0-100 per class (hi, lo) and the raw-score span that class covers (lo_raw, hi_raw); linear inside a class
CLASS_SCORE = {"A": (100, 85), "B": (84, 70), "C": (69, 50), "D": (49, 25), "E": (24, 0)}
CLASS_RAW = {
    "general": {"A": (-15, 0), "B": (1, 2), "C": (3, 10), "D": (11, 18), "E": (19, 40)},
    "fats": {"A": (-15, -6), "B": (-5, 2), "C": (3, 10), "D": (11, 18), "E": (19, 40)},
    "beverage": {"A": (-15, 0), "B": (-10, 2), "C": (3, 6), "D": (7, 9), "E": (10, 40)},
}
CLASS_ORDER = "ABCDE"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and f >= 0 else None


def _pts(value, thresholds, upper_bounds=False):
    """Points = number of thresholds the value is strictly above."""
    return sum(1 for t in thresholds if value > t)


def _fvl_pts(pct, table):
    for lim, p in table:
        if pct > lim:
            return p
    return 0


def _has(text, terms):
    for t in terms:
        if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", text):
            return True
    return False


def _first(text, terms):
    for t in terms:
        if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", text):
            return t
    return None


# --------------------------------------------------------------------------------------------------------------
# Term lists (accent-free, lowercase)
NO_SUGAR_PHRASES = ["sin azucar anadida", "sin azucares anadidos", "sin azucar", "libre de azucar", "cero azucar", "zero azucar", "sin azucares"]
ADDED_SUGAR = ["azucar", "sacarosa", "jarabe", "glucosa", "fructosa", "dextrosa", "maltosa", "miel", "panela", "melaza", "azucar invertido",
               "concentrado de jugo", "jugo concentrado", "jugo de fruta concentrado", "maltodextrina", "almibar", "sirope", "syrup", "sugar",
               "papelon", "raspadura", "azucar moreno", "azucar morena", "jarabe de maiz", "jmaf", "arequipe", "dulce de leche", "leche condensada"]
SUGAR_VARIETIES = ["jarabe de maiz", "jarabe de maiz alto en fructosa", "jmaf", "jarabe de glucosa", "jarabe de fructosa", "glucosa", "fructosa",
                   "dextrosa", "maltodextrina", "azucar invertido", "jarabe de glucosa y fructosa", "jarabe", "sirope", "melaza"]
SALT_ADDED = ["sal", "sal marina", "sal refinada", "cloruro de sodio", "sal yodada", "sal y sodio", "glutamato monosodico", "bicarbonato de sodio",
              "benzoato de sodio", "nitrito de sodio", "nitrato de sodio", "sodio", "sal curante", "sal de cura", "caldo", "salmuera", "fosfato de sodio",
              "citrato de sodio", "propionato de sodio", "metabisulfito de sodio", "sulfito de sodio", "salt"]
FAT_ADDED = ["aceite", "aceites", "grasa", "grasas", "manteca", "mantequilla", "margarina", "shortening", "oleina", "estearina", "crema de leche",
             "nata", "sebo", "grasa vegetal", "oil", "butter", "palma", "palmiste", "manteca de cacao", "cocoa butter"]
HYDROGENATED = ["hidrogenad", "parcialmente hidrogenad", "partially hydrogenated", "grasa trans", "aceite hidrogenado", "grasa hidrogenada",
                "grasa vegetal hidrogenada", "margarina"]
INTERESTERIFIED = ["interesterificad", "aceite modificado", "grasa modificada", "fraccionad", "fully hydrogenated", "totalmente hidrogenad"]
NNS_TERMS = ["aspartame", "aspartamo", "sucralosa", "acesulfame", "acesulfame k", "acesulfame de potasio", "acesulfamo", "sacarina", "ciclamato",
             "ciclamatos", "estevia", "stevia", "glicosidos de esteviol", "glucosidos de esteviol", "neotame", "neotamo", "advantame", "taumatina",
             "neohesperidina", "sucralose", "saccharin", "cyclamate", "monk fruit", "fruta del monje", "luo han guo"] + \
            [f"e{c}" for c in (950, 951, 952, 954, 955, 957, 959, 960, 961, 962, 969)] + \
            [f"ins {c}" for c in (950, 951, 952, 954, 955, 957, 959, 960, 961, 962, 969)] + \
            [f"e {c}" for c in (950, 951, 952, 954, 955, 957, 959, 960, 961, 962, 969)] + \
            [f"ins{c}" for c in (950, 951, 952, 954, 955, 957, 959, 960, 961, 962, 969)]
# Polyols do NOT count as NNS in the Nutri-Score drinks penalty [S1 Appendix 3: E420, E421, E953, E956, E964-E968];
# they still count as "sweetener" for the WHO gate and the Colombian edulcorante seal.
POLYOLS = ["sorbitol", "manitol", "isomalt", "maltitol", "lactitol", "xilitol", "eritritol", "polioles", "jarabe de maltitol", "alitame",
           "e420", "e421", "e953", "e964", "e965", "e966", "e967", "e968", "ins 420", "ins 421", "ins 953", "ins 965", "ins 966", "ins 967", "ins 968",
           "e 420", "e 421", "e 953", "e 965", "e 966", "e 967", "e 968"]
GENERIC_SWEETENER = ["edulcorante", "edulcorantes", "endulzante artificial", "endulzantes", "sweetener", "sweeteners"]
FLAVOUR = ["saborizante", "saborizantes", "sabor artificial", "sabores artificiales", "aroma artificial", "aromas artificiales", "aroma", "aromas",
           "aromatizante", "aromatizantes", "sabor natural", "sabores naturales", "sabor idetico al natural", "sabor identico al natural",
           "aroma natural", "aromas naturales", "vainillina", "etilvainillina", "flavor", "flavour", "flavoring", "saborizante natural"]
COLOUR = ["colorante", "colorantes", "color artificial", "colores artificiales", "color caramelo", "colorante caramelo", "caramelo clase iv",
          "caramelo iv", "extracto de annato", "annatto", "achiote", "betacaroteno", "curcumina", "tartrazina", "amarillo 5", "amarillo 6",
          "rojo 40", "azul 1", "azul brillante", "rojo 3", "eritrosina", "color"]
ENHANCER = ["glutamato", "glutamato monosodico", "potenciador de sabor", "resaltador de sabor", "acentuador del sabor", "realzador de sabor",
            "inosinato", "guanilato", "extracto de levadura", "msg"] + [f"e{c}" for c in range(620, 626)] + ["e627", "e631", "e635"] + \
           [f"ins {c}" for c in list(range(620, 626)) + [627, 631, 635]]
THICK_EMULS = ["emulsificante", "emulsionante", "emulsificantes", "estabilizante", "estabilizantes", "espesante", "espesantes", "gelificante",
               "lecitina", "mono y digliceridos", "monoglicéridos", "monogliceridos", "digliceridos", "polisorbato", "carragenina", "goma xantana",
               "goma guar", "goma", "carboximetilcelulosa", "celulosa", "pectina", "antiaglomerante", "antiespumante", "regulador de acidez",
               "acidulante"]
MOD_STARCH = ["almidon modificado", "almidon de maiz modificado", "almidon de yuca modificado", "almidon hidrolizado"]
PROTEIN_ISOLATE = ["proteina aislada", "aislado de proteina", "aislado de soya", "proteina de soya", "proteina hidrolizada", "proteina texturizada",
                   "proteina de suero", "concentrado de proteina", "caseinato", "gluten de trigo"]
ADDED_FIBRE = ["inulina", "polidextrosa", "fibra anadida", "fibra de maiz", "oligofructosa", "fibra soluble"]
PROC_AID = ["antioxidante", "conservante", "conservantes", "conservador", "acido ascorbico", "vitamina c", "acido citrico", "enzima", "enzimas",
            "cultivos lacticos", "fermentos lacticos", "cuajo", "sal yodada", "acido lactico", "vitaminas", "minerales"]
PROCESSED_MEAT = ["salchicha", "salchichas", "jamon", "jamonada", "mortadela", "chorizo", "salami", "salchichon", "tocineta", "tocino", "butifarra",
                  "embutido", "embutidos", "perro caliente", "hot dog", "pastrami", "carne procesada", "longaniza", "morcilla", "bologna", "bacon",
                  "carne curada", "cabano", "cabanos", "nuggets", "hamburguesa", "albondiga", "albondigas", "carne enlatada", "corned beef",
                  "paté", "pate", "chicharron prensado",
                  "pernil", "lomo de cerdo", "pechuga de pavo", "jamon de pavo", "cochinillo", "luncheon", "pinchos", "apanado", "apanados",
                  "especial de pavo", "carnes frias", "carnes maduradas"]
RED_MEAT = ["res", "carne de res", "ternera", "vacuno", "cerdo", "carne de cerdo", "cordero", "chivo", "cabra", "conejo", "bovino", "porcino", "ovino",
            "jamon", "jamonada", "tocineta", "tocino", "chorizo", "salami", "mortadela", "butifarra", "morcilla", "longaniza", "salchichon", "cabano",
            "cabanos", "pastrami", "bologna", "bacon", "pernil", "costilla", "lomo", "chicharron", "carne molida", "hamburguesa", "albondiga", "albondigas",
            "carne", "carne enlatada", "corned beef", "res y cerdo", "mixta"]
POULTRY_FISH = ["pollo", "pavo", "gallina", "pato", "pescado", "atun", "sardina", "salmon", "trucha", "tilapia", "camaron", "calamar", "mariscos", "aves"]
CHEESE_CAT = ["queso", "quesos", "cheese", "cuajada", "mozzarella", "parmesano", "cheddar", "mantecoso", "campesino", "costeno", "doble crema",
              "paipa", "pera", "quesillo", "provolone", "fundido", "queso crema"]
NOT_CHEESE = ["salsa de queso", "dip", "snack", "papas", "pasabocas", "galleta", "galletas", "pizza", "pan de queso", "pandebono", "almojabana",
              "arepa", "empanada", "ramen", "pasta", "sopa", "cracker", "tostada", "crema de queso y", "quark", "requeson"]
FAT_CAT = ["aceite", "aceites", "oliva", "mantequilla", "margarina", "manteca", "crema de leche", "nata", "crema para batir", "maní", "mani", "cacahuate",
           "almendra", "almendras", "nuez", "nueces", "pistacho", "pistachos", "marañon", "maranon", "anacardo", "avellana", "avellanas", "semillas",
           "semilla", "ajonjoli", "sesamo", "tahini", "girasol", "chia", "linaza", "linanza", "frutos secos", "nueces de brasil", "macadamia", "pecanas",
           "pecana", "pepas", "coco rallado", "crema de mani", "mantequilla de mani", "mantequilla de almendra", "pasta de mani", "shortening",
           "aceite de oliva", "aceite de coco", "ghee"]
NOT_FAT = ["galleta", "galletas", "chocolate", "bombon", "turron", "barra", "granola", "cereal", "mezcla", "pan ", "torta", "ponqué", "ponque",
           "helado", "salsa", "mayonesa", "sopa", "papas", "snack", "leche", "bebida", "jugo", "atun", "sardina", "arepa", "dulce", "bocadillo",
           "crema de leche vegetal", "aderezo", "vinagreta"]
BEVERAGE_CAT = ["bebida", "bebidas", "gaseosa", "gaseosas", "refresco", "jugo", "jugos", "nectar", "nectares", "agua", "aguas", "te frio", "te listo",
                "malta", "maltas", "energizante", "energizantes", "hidratante", "isotonica", "leche", "leches", "kumis", "avena liquida", "bebida vegetal",
                "bebida de avena", "bebida de almendra", "bebida de soya", "yogur liquido", "yogurt liquido", "yogur bebible", "yogurt bebible",
                "batido", "smoothie", "kefir", "cafe listo", "soda", "tonica", "refrescos", "limonada", "colada liquida", "chocolate liquido",
                "coca cola", "pepsi", "sprite", "fanta", "colombiana", "kola", "postobon", "quatro", "schweppes", "ginger ale", "kombucha", "refresco de fruta",
                "speed max", "red bull", "monster energy", "vive 100", "vive100", "amper", "rockstar"]
NOT_BEVERAGE = ["en agua", "atun", "sardina", "arroz con leche", "en polvo", "polvo", "condensada", "evaporada", "arequipe", "dulce de leche", "queso", "helado", "mantequilla", "crema", "concentrado",
                "sopa", "gelatina", "caldo", "cubo", "yogur cremoso", "yogurt cremoso", "yogur griego", "yogurt griego", "cuchareable", "cuchara", "barra",
                "galleta", "cereal", "sirope", "jarabe", "te en bolsa", "bolsitas", "cafe molido", "cafe instantaneo", "cafe soluble", "capsula", "capsulas",
                "mezcla", "pasta", "pan ", "sazon", "salsa", "aderezo", "vinagre", "chocolate de mesa", "panela",
                # parent retailer category "Bebidas, snacks y dulces/..." falsely marked nuts, sweets, biscuits as drinks
                "frutos secos", "nueces y semillas", "mani y mezclas", "mani", "nueces", "almendras", "dulces y chocolates", "confiteria", "galletas",
                "papas fritas", "rosquitas", "dulces tipicos", "gomitas", "caramelos", "chocolates", "pasabocas"]
WATER_WORDS = ["agua", "agua mineral", "agua de manantial", "agua purificada", "agua tratada", "agua potable", "agua natural", "agua embotellada",
               "agua sin gas", "agua con gas", "agua gasificada"]
WATER_NOT = ["saborizada", "sabor", "tonica", "tónica", "con azucar", "de coco", "coco", "aromatizada", "vitaminada", "hidratante", "de panela",
             "aguapanela", "agua de panela", "limon", "limonada", "fresa", "mango", "agua de cebada"]
JUICE = ["jugo", "jugos", "nectar", "nectares", "zumo", "smoothie", "pulpa"]
ALCOHOL = ["cerveza", "vino", "aguardiente", "ron ", "whisky", "vodka", "tequila", "ginebra", "licor", "brandy", "champana", "sidra", "alcohol",
           "cocktail", "coctel", "mezcal"]
OUT_OF_SCOPE = {"formula infantil": "fórmula infantil (modelo propio)", "formula de inicio": "fórmula infantil (modelo propio)",
                "formula de continuacion": "fórmula infantil (modelo propio)", "leche de formula": "fórmula infantil (modelo propio)",
                "suplemento": "suplemento (modelo propio)", "alimento para perros": "alimento para mascotas (modelo propio)",
                "alimento para gatos": "alimento para mascotas (modelo propio)", "concentrado para perro": "alimento para mascotas (modelo propio)",
                "concentrado para gato": "alimento para mascotas (modelo propio)", "mascota": "alimento para mascotas (modelo propio)",
                "colageno": "suplemento (modelo propio)", "proteina en polvo": "suplemento (modelo propio)"}
REFINED_GRAIN_CAT = ["pan", "pan tajado", "arepa", "arepas", "galleta", "galletas", "cereal", "cereales", "hojuelas", "corn flakes", "cornflakes",
                     "tostada", "tostadas", "cracker", "crackers", "pasta", "fideos", "tortilla", "tortillas", "pandebono", "ponque", "torta"]
WHOLE_GRAIN = ["integral", "integrales", "whole grain", "wholegrain", "grano entero", "granos enteros", "avena en hojuelas", "multicereal"]

FRUIT_VEG_LEG = [
    # fruits
    "fruta", "frutas", "manzana", "pera", "banano", "platano maduro", "naranja", "mandarina", "limon", "lima", "toronja", "uva", "uvas", "fresa", "fresas",
    "mora", "frambuesa", "arandano", "arandanos", "mango", "papaya", "pina", "guayaba", "maracuya", "lulo", "curuba", "guanabana", "melon", "sandia",
    "durazno", "melocoton", "ciruela", "cereza", "kiwi", "granadilla", "tomate de arbol", "pitaya", "mamey", "zapote", "borojo", "aguacate", "tamarindo",
    "coco rallado", "jugo de naranja", "jugo de manzana", "pulpa de fruta", "puree de fruta", "fruta deshidratada", "pasas", "uva pasa", "datil", "datiles",
    "higo", "higos", "tomate", "tomates", "salsa de tomate", "pasta de tomate", "pure de tomate",
    # vegetables
    "verdura", "verduras", "vegetales", "zanahoria", "espinaca", "brocoli", "coliflor", "lechuga", "repollo", "cebolla", "ajo", "pimenton", "pepino",
    "calabaza", "ahuyama", "remolacha", "apio", "champinon", "champinones", "maiz dulce", "choclo", "esparrago", "berenjena", "zucchini", "calabacin",
    "pimiento", "habichuela", "judia verde", "alcachofa", "puerro", "cilantro", "perejil", "acelga", "col", "rabano", "nabo",
    # legumes
    "frijol", "frijoles", "lenteja", "lentejas", "garbanzo", "garbanzos", "arveja", "arvejas", "haba", "habas", "soya en grano", "edamame", "alubia",
    "alubias", "judias", "guisantes", "chicharos", "legumbre", "legumbres", "hummus",
]
FVL_EXCLUDE = ["papa", "papas", "yuca", "platano verde", "arroz", "mani", "cacahuate", "almendra", "nuez", "nueces", "pistacho", "avellana",
               "harina", "almidon", "aceite", "jarabe", "azucar", "sabor", "saborizante", "aroma", "colorante", "extracto", "esencia", "pulpa de coco"]
# nuts/seeds do not count in the 2023 FVL component [S1/S3]; potatoes/tubers neither

# --------------------------------------------------------------------------------------------------------------
# Additives.  Class A0 (no concern) .. A3 (high).  code -> (class, name_es, note)
# Class decisions follow BUILD_SPEC_p2 4.2 table; classes for additives the spec table does not list are marked "ext"
# (judgement from docs/SCORING_RESEARCH.md round 7 + EFSA opinions) and are NOT verified in this module.
ADD_DB = {
    "171": ("A3", "dióxido de titanio (E171)", "EFSA 2021: genotoxicidad no descartada; prohibido en la UE"),
    "127": ("A3", "eritrosina (E127)", "Rojo 3: retirado en EE.UU. (FDA, ene 2025)"),
    "128": ("A3", "rojo 2G (E128)", "no autorizado en la UE (EFSA 2007)"),
    "173": ("A3", "aluminio (E173)", "no autorizado en la UE como colorante"),
    "924": ("A3", "bromato de potasio (E924)", "ext: prohibido en la UE; IARC 2B"),
    "924a": ("A3", "bromato de potasio (E924a)", "ext: prohibido en la UE; IARC 2B"),
    "249": ("A2", "nitrito de potasio (E249)", "A3 en carne procesada"), "250": ("A2", "nitrito de sodio (E250)", "A3 en carne procesada"),
    "251": ("A2", "nitrato de sodio (E251)", "A3 en carne procesada"), "252": ("A2", "nitrato de potasio (E252)", "A3 en carne procesada"),
    "102": ("A2", "tartrazina (E102)", "colorante Southampton: puede afectar la atención de los niños"),
    "104": ("A2", "amarillo de quinoleína (E104)", "colorante Southampton"), "110": ("A2", "amarillo ocaso (E110)", "colorante Southampton"),
    "122": ("A2", "azorrubina (E122)", "colorante Southampton"), "124": ("A2", "ponceau 4R (E124)", "colorante Southampton"),
    "129": ("A2", "rojo allura (E129)", "colorante Southampton"),
    "133": ("A1", "azul brillante (E133)", ""), "132": ("A1", "indigotina (E132)", ""), "143": ("A2", "verde rápido (E143)", "ext"),
    "951": ("A1", "aspartame (E951)", "IARC posible (2B), EFSA sin preocupación a la dosis actual; fuente de fenilalanina (PKU)"),
    "962": ("A1", "sal de aspartame-acesulfame (E962)", "fuente de fenilalanina (PKU)"),
    "955": ("A1", "sucralosa (E955)", "evita hornear"),
    "950": ("A0", "acesulfame K (E950)", "DDA 15 mg/kg (EFSA 2025); marcador de edulcorante"),
    "466": ("A1", "carboximetilcelulosa (E466)", "emulsionante: precaución en EII"), "433": ("A2", "polisorbato 80 (E433)", "emulsionante: precaución en EII"),
    "407": ("A2", "carragenina (E407)", "asociación observacional; precaución en EII"), "471": ("A1", "mono y diglicéridos (E471)", "emulsionante; asociación observacional"),
    "553b": ("A1", "talco (E553b)", "revaluación EFSA en curso"),
    # ext (not in the spec table)
    "954": ("A1", "sacarina (E954)", "ext"), "952": ("A1", "ciclamato (E952)", "ext"), "961": ("A1", "neotamo (E961)", "ext"), "960": ("A0", "glicósidos de esteviol (E960)", "ext"),
    "150d": ("A1", "caramelo IV (E150d)", "ext: 4-MEI"), "150c": ("A1", "caramelo III (E150c)", "ext"), "150a": ("A0", "caramelo I (E150a)", "ext"),
    "150b": ("A1", "caramelo II (E150b)", "ext"), "120": ("A1", "carmín (E120)", "ext: alérgeno, no vegano"),
    "211": ("A1", "benzoato de sodio (E211)", "ext: con vitamina C puede formar benceno"), "212": ("A1", "benzoato de potasio (E212)", "ext"),
    "202": ("A0", "sorbato de potasio (E202)", "ext"), "200": ("A0", "ácido sórbico (E200)", "ext"), "203": ("A0", "sorbato de calcio (E203)", "ext"),
    "320": ("A2", "BHA (E320)", "ext: IARC 2B, posible disruptor endocrino"), "321": ("A1", "BHT (E321)", "ext"), "319": ("A1", "TBHQ (E319)", "ext"),
    "310": ("A1", "galato de propilo (E310)", "ext"), "385": ("A1", "EDTA cálcico disódico (E385)", "ext"),
    "220": ("A1", "dióxido de azufre (E220)", "ext: sulfito, alérgeno"), "221": ("A1", "sulfito (E221)", "ext"), "223": ("A1", "metabisulfito (E223)", "ext"),
    "228": ("A1", "bisulfito (E228)", "ext"), "222": ("A1", "sulfito (E222)", "ext"), "224": ("A1", "metabisulfito (E224)", "ext"),
    "338": ("A1", "ácido fosfórico (E338)", "ext: fosfatos añadidos, precaución renal"), "339": ("A1", "fosfato de sodio (E339)", "ext"),
    "340": ("A1", "fosfato de potasio (E340)", "ext"), "341": ("A1", "fosfato de calcio (E341)", "ext"), "450": ("A1", "difosfatos (E450)", "ext"),
    "451": ("A1", "trifosfatos (E451)", "ext"), "452": ("A1", "polifosfatos (E452)", "ext"),
    "621": ("A0", "glutamato monosódico (E621)", "ext"), "627": ("A0", "guanilato disódico (E627)", "ext"), "631": ("A0", "inosinato disódico (E631)", "ext"),
    "635": ("A0", "ribonucleótidos (E635)", "ext"), "407a": ("A1", "alga euchema procesada (E407a)", "ext"),
    "160b": ("A1", "annato (E160b)", "ext"), "160a": ("A0", "carotenos (E160a)", "ext"), "160c": ("A0", "extracto de pimentón (E160c)", "ext"),
    "100": ("A0", "curcumina (E100)", "ext"), "101": ("A0", "riboflavina (E101)", "ext"), "140": ("A0", "clorofila (E140)", "ext"),
    "162": ("A0", "betanina (E162)", "ext"), "163": ("A0", "antocianinas (E163)", "ext"), "172": ("A0", "óxidos de hierro (E172)", "ext"),
    "170": ("A0", "carbonato de calcio (E170)", "ext"), "141": ("A0", "clorofilinas cúpricas (E141)", "ext"), "131": ("A2", "azul patente V (E131)", "ext"),
    "142": ("A1", "verde S (E142)", "ext"), "155": ("A1", "marrón HT (E155)", "ext"), "151": ("A1", "negro brillante (E151)", "ext"),
    "330": ("A0", "ácido cítrico (E330)", ""), "300": ("A0", "ácido ascórbico (E300)", ""), "322": ("A0", "lecitina (E322)", ""), "412": ("A0", "goma guar (E412)", ""),
    "415": ("A0", "goma xantana (E415)", ""), "440": ("A0", "pectina (E440)", ""), "500": ("A0", "bicarbonato de sodio (E500)", ""), "270": ("A0", "ácido láctico (E270)", ""),
    "296": ("A0", "ácido málico (E296)", ""), "331": ("A0", "citrato de sodio (E331)", ""), "332": ("A0", "citrato de potasio (E332)", ""), "333": ("A0", "citrato de calcio (E333)", ""),
    "334": ("A0", "ácido tartárico (E334)", ""), "260": ("A0", "ácido acético (E260)", ""), "262": ("A0", "acetato de sodio (E262)", ""), "281": ("A0", "propionato de sodio (E281)", ""),
    "282": ("A0", "propionato de calcio (E282)", ""), "325": ("A0", "lactato de sodio (E325)", ""), "326": ("A0", "lactato de potasio (E326)", ""), "327": ("A0", "lactato de calcio (E327)", ""),
    "401": ("A0", "alginato de sodio (E401)", ""), "410": ("A0", "goma de algarrobo (E410)", ""), "414": ("A0", "goma arábiga (E414)", ""),
    "416": ("A0", "goma karaya (E416)", ""), "418": ("A0", "goma gellan (E418)", ""), "460": ("A0", "celulosa (E460)", ""), "461": ("A0", "metilcelulosa (E461)", ""),
    "464": ("A0", "hidroxipropilmetilcelulosa (E464)", ""), "551": ("A0", "dióxido de silicio (E551)", ""), "552": ("A0", "silicato de calcio (E552)", ""),
    "554": ("A0", "silicato de sodio y aluminio (E554)", "ext"), "341i": ("A1", "fosfato monocálcico (E341i)", "ext"),
    "341ii": ("A1", "fosfato dicálcico (E341ii)", "ext"), "341iii": ("A1", "fosfato tricálcico (E341iii)", "ext"),
    "472e": ("A1", "ésteres de ácido diacetiltartárico (E472e)", "ext"), "472": ("A1", "ésteres de mono y diglicéridos (E472)", "ext"),
    "1442": ("A0", "almidón modificado (E1442)", ""), "1422": ("A0", "almidón modificado (E1422)", ""), "1412": ("A0", "almidón modificado (E1412)", ""),
    "1414": ("A0", "almidón modificado (E1414)", ""), "1404": ("A0", "almidón modificado (E1404)", ""), "1420": ("A0", "almidón modificado (E1420)", ""),
    "1450": ("A0", "almidón modificado (E1450)", ""), "903": ("A0", "cera carnauba (E903)", ""), "904": ("A0", "goma laca (E904)", "ext"),
    "901": ("A0", "cera de abejas (E901)", ""), "900": ("A0", "dimetilpolisiloxano (E900)", ""), "920": ("A0", "L-cisteína (E920)", ""),
    "535": ("A0", "ferrocianuro de sodio (E535)", ""), "420": ("A0", "sorbitol (E420)", "poliol"), "421": ("A0", "manitol (E421)", "poliol"),
    "965": ("A0", "maltitol (E965)", "poliol"), "967": ("A0", "xilitol (E967)", "poliol"), "968": ("A0", "eritritol (E968)", "poliol"),
    "953": ("A0", "isomalt (E953)", "poliol"), "966": ("A0", "lactitol (E966)", "poliol"),
    "1520": ("A0", "propilenglicol (E1520)", "ext"), "1521": ("A0", "polietilenglicol (E1521)", "ext"),
    "452i": ("A1", "polifosfato de sodio (E452i)", "ext"), "450i": ("A1", "difosfato disódico (E450i)", "ext"),
    "202a": ("A0", "sorbato (E202)", ""), "290": ("A0", "dióxido de carbono (E290)", ""), "941": ("A0", "nitrógeno (E941)", ""),
    "170i": ("A0", "carbonato de calcio (E170)", ""), "160e": ("A0", "beta-apo-8-carotenal (E160e)", "ext"),
}
ADD_NAMES = [  # accent-free name -> E code
    ("dioxido de titanio", "171"), ("eritrosina", "127"), ("rojo 2g", "128"), ("bromato de potasio", "924"), ("nitrito de sodio", "250"), ("nitrito de potasio", "249"),
    ("nitrato de sodio", "251"), ("nitrato de potasio", "252"), ("nitrito", "250"), ("sal curante", "250"), ("sal de cura", "250"),
    ("tartrazina", "102"), ("amarillo de quinoleina", "104"), ("amarillo ocaso", "110"), ("amarillo 6", "110"), ("amarillo 5", "102"),
    ("azorrubina", "122"), ("carmoisina", "122"), ("ponceau", "124"), ("rojo allura", "129"), ("rojo 40", "129"), ("azul brillante", "133"), ("azul 1", "133"),
    ("indigotina", "132"), ("verde rapido", "143"), ("aspartame", "951"), ("aspartamo", "951"), ("sucralosa", "955"), ("acesulfame", "950"),
    ("acesulfamo", "950"), ("sacarina", "954"), ("ciclamato", "952"), ("neotame", "961"), ("neotamo", "961"), ("glicosidos de esteviol", "960"),
    ("glucosidos de esteviol", "960"), ("carboximetilcelulosa", "466"), ("polisorbato 80", "433"), ("polisorbato", "433"), ("carragenina", "407"),
    ("mono y digliceridos", "471"), ("monodigliceridos", "471"), ("monoglicéridos", "471"), ("monogliceridos", "471"), ("talco", "553b"),
    ("caramelo clase iv", "150d"), ("caramelo iv", "150d"), ("caramelo clase iii", "150c"), ("color caramelo", "150a"), ("colorante caramelo", "150a"),
    ("carmin", "120"), ("cochinilla", "120"), ("benzoato de sodio", "211"), ("benzoato de potasio", "212"), ("sorbato de potasio", "202"),
    ("acido sorbico", "200"), ("bha", "320"), ("hidroxianisol butilado", "320"), ("bht", "321"), ("tbhq", "319"), ("terbutilhidroquinona", "319"),
    ("galato de propilo", "310"), ("edta", "385"), ("acido fosforico", "338"), ("fosfato de sodio", "339"), ("polifosfato", "452"), ("pirofosfato", "450"),
    ("tripolifosfato", "451"), ("glutamato monosodico", "621"), ("inosinato", "631"), ("guanilato", "627"), ("acido citrico", "330"),
    ("acido ascorbico", "300"), ("lecitina de soya", "322"), ("lecitina", "322"), ("goma guar", "412"), ("goma xantana", "415"), ("pectina", "440"),
    ("bicarbonato de sodio", "500"), ("acido lactico", "270"), ("acido malico", "296"), ("citrato de sodio", "331"), ("acido acetico", "260"),
    ("propionato de calcio", "282"), ("propionato de sodio", "281"), ("goma arabiga", "414"), ("goma gellan", "418"), ("alginato de sodio", "401"),
    ("goma de algarrobo", "410"), ("dioxido de silicio", "551"), ("betacaroteno", "160a"), ("curcumina", "100"), ("riboflavina", "101"),
    ("annato", "160b"), ("achiote", "160b"), ("antocianina", "163"), ("sorbitol", "420"), ("manitol", "421"), ("maltitol", "965"), ("xilitol", "967"),
    ("eritritol", "968"), ("isomalt", "953"), ("lactitol", "966"), ("sulfito", "221"), ("metabisulfito", "223"), ("dioxido de azufre", "220"),
    ("tbhq", "319"), ("propilenglicol", "1520"),
]
ADD_NAMES.sort(key=lambda x: -len(x[0]))
E_RX = re.compile(r"(?<![a-z0-9])(?:e|ins)[\s-]?(\d{3,4})\s*(?:\(?([ivx]{1,3})\)?)?([a-d])?(?![0-9a-z])")
CLASS_PENALTY = {"A0": 0.0, "A1": 8.0, "A2": 20.0, "A3": 45.0}   # design values, weighted by list position
# Processing (UPF marker) weights, subtracted from a base of 90; +10 "poco procesado" bonus.  Design values, spec 4.2 only gives the families.
PROC_WEIGHTS = {"flavour": 20, "sweetener": 20, "colour": 15, "enhancer": 15, "sugar_variety": 8, "hydrogenated_or_modified_oil": 12,
                "emulsifier_stabilizer": 6, "modified_starch": 3, "protein_isolate": 4, "added_fibre": 2, "processing_aid": 1}


# --------------------------------------------------------------------------------------------------------------
def _per100(product):
    n = product.get("nutrition")
    if isinstance(n, str):
        try:
            import json
            n = json.loads(n)
        except Exception:
            n = None
    n = n if isinstance(n, dict) else {}
    p = n.get("per_100")
    if not isinstance(p, dict):
        p = product.get("per_100") if isinstance(product.get("per_100"), dict) else {}
    return p, n


def _fix_missing(p):
    """Return cleaned numeric dict and list of inferred fields.  Missing required values stay None."""
    v = {k: _num(p.get(k)) for k in ("energy_kcal", "fat_g", "saturated_fat_g", "trans_fat_g", "carbohydrates_g", "fiber_g", "sugars_g",
                                      "added_sugars_g", "protein_g", "sodium_mg")}
    inferred = []
    if v["sodium_mg"] is None and _num(p.get("salt_g")) is not None:
        v["sodium_mg"] = _num(p.get("salt_g")) * 400.0
        inferred.append("sodio desde sal")
    if v["saturated_fat_g"] is None and v["fat_g"] == 0:
        v["saturated_fat_g"] = 0.0
        inferred.append("grasa saturada = 0 (grasa total 0)")
    if v["sugars_g"] is None and v["carbohydrates_g"] == 0:
        v["sugars_g"] = 0.0
        inferred.append("azúcares = 0 (carbohidratos 0)")
    if v["energy_kcal"] is None and v["fat_g"] is not None and v["carbohydrates_g"] is not None and v["protein_g"] is not None:
        v["energy_kcal"] = 9 * v["fat_g"] + 4 * v["carbohydrates_g"] + 4 * v["protein_g"]
        inferred.append("energía calculada de macronutrientes")
    return v, inferred


def _ingredient_list(text):
    t = norm(text)
    t = re.sub(r"\b(contiene|puede contener|trazas de)\b.*$", "", t)
    return t


def _detect_additives(ing, processed_meat):
    """Return list of dicts {code,name,cls,note,pos(0-1),known}."""
    found = {}
    n = max(len(ing), 1)

    def add(code, pos):
        if code in found:
            found[code]["pos"] = min(found[code]["pos"], pos)
            return
        rec = ADD_DB.get(code)
        if rec:
            cls, name, note = rec
            if code in NITRITES:
                cls = "A3" if processed_meat else "A2"
            elif cls == "A3" and code not in REGULATOR_A3:      # safeguard: only regulator-grade additives may be A3
                cls = "A2"
            ev = "regulatory" if (code in REGULATOR_A3 or (code in NITRITES and processed_meat) or code in REGULATORY_WARN) \
                else "observational" if code in OBSERVATIONAL or code in NITRITES else "technological"
            found[code] = dict(code="E" + code.upper(), name=name, cls=cls, note=note, pos=pos, known=True, evidence=ev)
        else:
            found[code] = dict(code="E" + code.upper(), name="E" + code.upper(), cls="A0", note="sin clasificar", pos=pos, known=False, evidence="unknown")

    for m in E_RX.finditer(ing):
        num, rom, sfx = m.group(1), m.group(2) or "", m.group(3) or ""
        cands = [num + rom + sfx, num + sfx, num + rom, num]
        code = next((c for c in cands if c in ADD_DB), num + sfx)
        add(code, m.start() / n)
    for name, code in ADD_NAMES:
        m = re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", ing)
        if m:
            add(code, m.start() / n)
    return sorted(found.values(), key=lambda a: a["pos"])


def _fvl_percent(ing, nutrition, category_text):
    """Estimate fruit+vegetable+legume share (%) (nuts, potatoes, cereals excluded).  Returns (pct, method)."""
    if isinstance(nutrition, dict) and _num(nutrition.get("fvl_pct")) is not None:
        return min(_num(nutrition["fvl_pct"]), 100.0), "dato"
    if not ing:
        return 0.0, "sin ingredientes"
    if re.search(r"100\s*%\s*(jugo|zumo|fruta|natural|puro)", ing) or re.search(r"(jugo|zumo) 100\s*%", ing):
        return 100.0, "100% jugo"
    tot = 0.0
    for m in re.finditer(r"([a-z][a-z ]{2,40}?)\s*\(?\s*(\d{1,3}(?:[.,]\d+)?)\s*%", ing):
        words, val = m.group(1), float(m.group(2).replace(",", "."))
        if _has(words, FRUIT_VEG_LEG) and not _has(words, FVL_EXCLUDE):
            tot += val
    for m in re.finditer(r"(\d{1,3}(?:[.,]\d+)?)\s*%\s*(?:de\s+)?([a-z][a-z ]{2,40})", ing):
        val, words = float(m.group(1).replace(",", ".")), m.group(2)
        if _has(words, FRUIT_VEG_LEG) and not _has(words, FVL_EXCLUDE):
            tot += val
    if tot > 0:
        return min(tot, 100.0), "porcentaje declarado"
    parts = [x.strip() for x in re.split(r"[,;.]", ing) if x.strip()]
    if parts:
        first = parts[0]
        if _has(first, FRUIT_VEG_LEG) and not _has(first, FVL_EXCLUDE):
            if len(parts) <= 2:
                return 100.0, "ingrediente único (heurística)"
            return 50.0, "primer ingrediente (heurística)"
    return 0.0, "ninguno"


def _classify(cuts, raw):
    for letter, hi in cuts:
        if raw <= hi:
            return letter
    return "E"


def _nutrition_score(cls, raw, model):
    hi, lo = CLASS_SCORE[cls]
    r_lo, r_hi = CLASS_RAW[model][cls]
    if r_hi == r_lo:
        return float(hi)
    x = min(max(raw, r_lo), r_hi)
    # lower raw = better = higher score
    return hi - (hi - lo) * (x - r_lo) / (r_hi - r_lo)


def _band(score):
    for lim, name in BANDS:
        if score >= lim:
            return name
    return "Malo"


def _nutri_class_rank(c):
    return CLASS_ORDER.index(c)


# --------------------------------------------------------------------------------------------------------------
def score_food(product, _ctx=None):
    """_ctx: optional dict; when given it receives the pre-combination values (used by calibration tools)."""
    product = product or {}
    name = norm(product.get("name"))
    category = norm(product.get("category"))
    ing_raw = product.get("ingredients") or product.get("ingredients_text") or ""
    ing = _ingredient_list(ing_raw)
    has_ing = len(ing) >= 3
    hay = f"{name} {category}"
    reasons, seals, caps = [], [], []
    p, nutr = _per100(product)
    v, inferred = _fix_missing(p)

    base = dict(score=None, band="Sin datos", nutri_class=None, parts={"nutrition": None, "additives": None, "processing": None},
                who_gate=False, seals=[], reasons=reasons, confidence=0.0, version=VERSION, ns_version=NS_VERSION, seal_version=SEAL_VERSION,
                category_model=None, nutri_points=None, caps=caps, additives=[], markers=[])

    # ---- out of scope / own models ------------------------------------------------------------------------------
    for k, why in OUT_OF_SCOPE.items():
        if k in hay:
            reasons.append(f"Sin puntaje: {why}.")
            return base
    if _has(hay, ALCOHOL) and not _has(hay, ["sin alcohol", "0.0", "cero alcohol", "malta", "alcohol free"]):
        reasons.append("Sin puntaje: bebida alcohólica (fuera del alcance de Nutri-Score).")
        return base

    # ---- required nutrition ---------------------------------------------------------------------------------------
    required = ["energy_kcal", "sugars_g", "saturated_fat_g", "sodium_mg", "protein_g"]
    missing = [k for k in required if v[k] is None]
    if missing:
        reasons.append("Sin datos: falta información nutricional (" + ", ".join(missing) + "). No se muestra puntaje de color.")
        base["confidence"] = 0.0
        return base

    kcal = v["energy_kcal"]
    kj = kcal * 4.184
    sugars, sat, prot = v["sugars_g"], v["saturated_fat_g"], v["protein_g"]
    sodium_mg = v["sodium_mg"]
    salt_g = sodium_mg * 2.5 / 1000.0
    fat_total = v["fat_g"]
    trans = v["trans_fat_g"] or 0.0
    confidence = 1.0
    if inferred:
        confidence -= 0.05
    fibre = v["fiber_g"]
    if fibre is None:
        fibre = 0.0
        confidence -= 0.08
        reasons.append("Fibra no declarada: se asume 0 (menor confianza).")

    # ---- ingredient-derived facts ------------------------------------------------------------------------------
    ing_ns = ing
    for ph in NO_SUGAR_PHRASES:
        ing_ns = ing_ns.replace(ph, " ")
    added_sugar_evidence = has_ing and _has(ing_ns, ADDED_SUGAR)
    sweetener_specific = has_ing and _has(ing, NNS_TERMS)
    sweetener_generic = has_ing and _has(ing, GENERIC_SWEETENER)
    polyol = has_ing and _has(ing, POLYOLS)
    nns = bool(sweetener_specific or (sweetener_generic and not polyol))
    any_sweetener = bool(nns or polyol or sweetener_generic)
    ing_fl = re.sub(r"\b(?:added )?for (?:flavor|flavour)(?: and balance)?|para dar sabor|para sabor", " ", ing)   # mineral-water label "added for flavor and balance" is not a flavouring
    flavour = has_ing and _has(ing_fl, FLAVOUR)
    colour_codes = has_ing and bool(re.search(r"(?<![a-z0-9])(?:e|ins)[\s-]?1\d\d[a-z]?(?![0-9])", ing))
    colour = has_ing and (_has(ing, COLOUR) or colour_codes)
    enhancer = has_ing and _has(ing, ENHANCER)
    processed_meat = _has(hay, PROCESSED_MEAT) or (has_ing and _has(ing, ["nitrito", "nitrito de sodio", "sal curante", "e250", "e249", "ins 250"]) and _has(hay, RED_MEAT + ["carne", "pollo", "pavo"]))
    add_list = _detect_additives(ing, processed_meat) if has_ing else []

    # ---- category model ------------------------------------------------------------------------------------------
    nbasis = norm(nutr.get("basis")) if isinstance(nutr, dict) else ""
    liquid_flag = nbasis in ("ml", "100ml", "per_100ml", "100 ml")
    name_lead = " ".join(name.split()[:2])
    is_bev = liquid_flag or ((_has(category, BEVERAGE_CAT) or _has(name_lead, BEVERAGE_CAT)) and not _has(hay, NOT_BEVERAGE))
    if "leche" in hay and _has(hay, ["en polvo", "condensada", "evaporada", "polvo"]):
        is_bev = False
    if _has(hay, ["sopa", "caldo", "gazpacho", "crema de"]) and not liquid_flag:
        is_bev = False
    is_water = False
    if is_bev and _has(hay, WATER_WORDS) and not _has(hay, WATER_NOT):
        sweetish = nns or flavour or sugars > 0 or kcal > 0 or any_sweetener
        is_water = not sweetish and (not has_ing or _has(ing, ["agua", "sales minerales", "minerales", "dioxido de carbono", "co2", "carbonatada", "e290", "water", "carbon dioxide", "artesian", "mineral"]))
    is_cheese = (not is_bev) and _has(hay, CHEESE_CAT) and not _has(hay, NOT_CHEESE)
    is_fats = False
    if not is_bev and not is_cheese:
        if _has(hay, FAT_CAT) and not _has(hay, NOT_FAT):
            is_fats = True
        elif fat_total is not None and fat_total >= 80:
            is_fats = True
    is_red = False
    if not (is_bev or is_cheese or is_fats):
        meaty = _has(hay, RED_MEAT) and not _has(hay, POULTRY_FISH)
        meaty_ing = False
        if has_ing and _has(hay, ["embutido", "salchicha", "jamon", "carne", "chorizo", "mortadela", "hamburguesa", "salchichon", "tocineta"]):
            lead = " ".join([x for x in re.split(r"[,;.]", ing)][:2])
            meaty_ing = _has(lead, RED_MEAT) and not _has(lead.split(",")[0], POULTRY_FISH)
        is_red = bool(meaty and (meaty_ing or not has_ing or _has(hay, ["res", "cerdo", "cordero", "tocineta", "tocino", "jamon", "chorizo", "carne de res", "ternera"])))
        if _has(hay, ["enlatad", "conserva", "lata"]) and _has(hay, POULTRY_FISH):
            is_red = False
    model = "beverage" if is_bev else "fats" if is_fats else "general"
    variant = "beverage" if is_bev else "fats" if is_fats else "cheese" if is_cheese else "red_meat" if is_red else "general"
    base["category_model"] = variant

    # ---- fruit/veg/legume share -------------------------------------------------------------------------------
    fvl_pct, fvl_method = _fvl_percent(ing, nutr, category)
    if is_fats and has_ing and _has(ing, ["aceite de oliva", "aceite de aguacate", "oliva virgen", "aceite de oliva virgen"]) \
            and not isinstance(nutr.get("fvl_pct") if isinstance(nutr, dict) else None, (int, float)):
        # olive/avocado oils from the whole edible fruit count in the FVL component [S1 note * Table 8]
        if re.match(r"^\s*(aceite de (oliva|aguacate)|oliva)", ing) or "oliva" in name.split()[:3]:
            fvl_pct, fvl_method = 100.0, "aceite de oliva/aguacate"
    if fvl_pct > 0 and fvl_method.endswith("(heurística)"):
        confidence -= 0.04

    # ---- Nutri-Score 2023 points ---------------------------------------------------------------------------------
    pts = {}
    if model == "beverage":
        pts["energy"] = _pts(kj, BEV_ENERGY_KJ)
        pts["sugars"] = _pts(sugars, BEV_SUGARS)
        pts["sat_fat"] = _pts(sat, GEN_SATFAT)
        pts["salt"] = _pts(salt_g, GEN_SALT)
        pts["nns"] = BEV_NNS_POINTS if nns else 0
        N = sum(pts.values())
        pts["protein"] = _pts(prot, BEV_PROTEIN)
        pts["fibre"] = _pts(fibre, GEN_FIBRE)
        pts["fvl"] = _fvl_pts(fvl_pct, BEV_FVL)
        P = pts["protein"] + pts["fibre"] + pts["fvl"]
        raw = N - P
        cuts = CUTS_BEV
        if is_water:
            cls = "A"
        else:
            cls = _classify(cuts, raw)
    else:
        if model == "fats":
            pts["energy_sat"] = _pts(sat * SAT_KJ_PER_G, FAT_ENERGY_SAT_KJ)
            ratio = (100.0 * sat / fat_total) if fat_total else 0.0
            pts["sat_ratio"] = sum(1 for t in FAT_SAT_RATIO if ratio >= t)
        else:
            pts["energy"] = _pts(kj, GEN_ENERGY_KJ)
            pts["sat_fat"] = _pts(sat, GEN_SATFAT)
        pts["sugars"] = _pts(sugars, GEN_SUGARS)
        pts["salt"] = _pts(salt_g, GEN_SALT)
        N = sum(pts.values())
        pts["protein"] = _pts(prot, GEN_PROTEIN)
        if variant == "red_meat":
            pts["protein"] = min(pts["protein"], 2)                      # [S1/S3] red meat: max 2 protein points
        pts["fibre"] = _pts(fibre, GEN_FIBRE)
        pts["fvl"] = _fvl_pts(fvl_pct, GEN_FVL)
        n_limit = 7 if model == "fats" else 11
        if variant == "cheese" or N < n_limit:
            P = pts["protein"] + pts["fibre"] + pts["fvl"]
        else:                                                              # protein not counted when N >= limit [S1]
            P = pts["fibre"] + pts["fvl"]
            reasons.append("Puntos de proteína no contados (puntos negativos altos, regla Nutri-Score 2023).")
        raw = N - P
        cuts = CUTS_FATS if model == "fats" else CUTS_GENERAL
        cls = _classify(cuts, raw)
    base["nutri_points"] = dict(pts, N=N, P=P, raw=raw)

    # ---- refined low-fibre grain rule (NewTools fibre rule, spec 4.2): never A/B ------------------------------
    grain = (not is_bev) and _has(hay, REFINED_GRAIN_CAT) and not _has(hay, WHOLE_GRAIN) and not (has_ing and _has(ing.split(",")[0], WHOLE_GRAIN))
    if grain and fibre < 3.0 and _nutri_class_rank(cls) < 2:
        cls = "C"
        reasons.append("Grano refinado con poca fibra: no llega a A/B (regla de fibra).")
        caps.append("refined_grain_C")

    nut_score = _nutrition_score(cls, raw, model if model in CLASS_RAW else "general")
    if is_water:
        nut_score = 100.0
    if cls == "C" and "refined_grain_C" in caps:
        nut_score = min(nut_score, CLASS_SCORE["C"][0])

    # ---- Colombian seals (Res. 810/2021, 2492/2022; computed) --------------------------------------------------
    sodium_per_kcal = sodium_mg / kcal if kcal > 0 else (999 if sodium_mg > 0 else 0)
    non_caloric_drink = is_bev and kcal <= 5
    sodium_high = (sodium_mg >= 40) if non_caloric_drink else (sodium_per_kcal >= 1.0 or sodium_mg >= 300)
    # free sugars (g/100)
    if v["added_sugars_g"] is not None:
        free_sugar = v["added_sugars_g"]
        fs_src = "declarado"
    elif is_bev and (_has(hay, JUICE) or (has_ing and _has(ing, JUICE))):
        free_sugar, fs_src = sugars, "jugo (azúcar del jugo cuenta como libre)"
    elif added_sugar_evidence:
        free_sugar, fs_src = sugars, "estimado: ingredientes con azúcar añadido"
    else:
        free_sugar, fs_src = 0.0, "sin azúcar añadido"
    pct = lambda g, k: (g * k / kcal * 100.0) if kcal > 0 else 0.0
    free_pct = pct(free_sugar, 4)
    sat_pct = pct(sat, 9)
    trans_pct = pct(trans, 9)
    sugar_thr = 5.0 if is_bev else 10.0
    sodium_added = bool(has_ing and _has(ing, SALT_ADDED)) or (not has_ing and sodium_mg >= 300)
    fat_added = bool(has_ing and _has(ing, FAT_ADDED)) or (not has_ing and not is_cheese and sat_pct >= 10 and False)
    industrial_trans = bool(has_ing and (_has(ing, HYDROGENATED) or "hidrogenad" in ing))
    juice_100 = fs_src.startswith("jugo") and not added_sugar_evidence

    if free_pct >= 10.0 and (v["added_sugars_g"] is not None and v["added_sugars_g"] > 0 or added_sugar_evidence) and not juice_100:
        seals.append("EXCESO EN AZÚCARES LIBRES")
    if sat_pct >= 10.0 and fat_added:
        seals.append("EXCESO EN GRASAS SATURADAS")
    if trans_pct >= 1.0 and industrial_trans:
        seals.append("EXCESO EN GRASAS TRANS")
    if sodium_high and sodium_added:
        seals.append("EXCESO EN SODIO")
    if any_sweetener and not (polyol and not nns and not sweetener_generic and False):
        seals.append("CONTIENE EDULCORANTES - NO RECOMENDABLE EN NIÑOS")
    # info reasons
    if free_pct >= 10.0 and juice_100:
        reasons.append("Azúcar del jugo cuenta como libre para la moderación, pero no lleva sello (sin azúcar añadido).")
    nut_before_seals = nut_score
    if SEAL_MODE == "per_seal":
        seal_pen = SEAL_PENALTY * len(seals)
    elif SEAL_MODE == "disagree":
        seal_pen = SEAL_PENALTY * len(seals) if cls in ("A", "B", "C") else 0
    else:
        seal_pen = 0
    nut_score = max(0.0, nut_score - seal_pen)
    if seals:
        reasons.append("Sellos calculados: " + "; ".join(seals) + (f" (restan {seal_pen} puntos de Nutrición)." if seal_pen else " (se muestran; no restan puntos)."))

    # ---- WHO moderation gate --------------------------------------------------------------------------------------
    gate_reasons = []
    if sat_pct > 10.0:
        gate_reasons.append(f"grasa saturada {sat_pct:.0f}% de la energía (>10%)")
    if trans_pct > 1.0:
        gate_reasons.append(f"grasa trans {trans_pct:.1f}% de la energía (>1%)")
    fs_limit = 5.0 if is_bev else 10.0
    if free_pct > fs_limit:
        gate_reasons.append(f"azúcares libres {free_pct:.0f}% de la energía (>{fs_limit:.0f}%)")
    if non_caloric_drink:
        if sodium_mg > 40:
            gate_reasons.append("sodio >40 mg/100 mL")
    elif sodium_per_kcal > 1.0 or sodium_mg > 300:
        gate_reasons.append("sodio >1 mg/kcal o >300 mg/100 g")
    if any_sweetener:
        gate_reasons.append("contiene edulcorante")
    if flavour:
        gate_reasons.append("contiene saborizante/aroma")
    if colour:
        gate_reasons.append("contiene colorante")
    who_gate = bool(gate_reasons) and not is_water
    gate_nutrient = who_gate and who_gate_hard(gate_reasons)
    n_sensory = sum(1 for x in (any_sweetener, flavour, colour) if x)
    if who_gate and gate_nutrient:
        reasons.append("Moderación (OMS): " + "; ".join(gate_reasons) + ". La mejor banda queda bloqueada.")
    elif who_gate:
        reasons.append("Moderación (OMS, solo sensorial): " + "; ".join(gate_reasons) + ". Resta puntos; no bloquea la banda.")

    # ---- additives part ---------------------------------------------------------------------------------------------
    add_pen = 0.0
    add_view = []
    a3 = False
    obs = []
    unknown_add = 0
    for a in add_list:
        w = 1.0 - 0.5 * a["pos"]                          # earlier in the list = larger share = heavier
        pen = CLASS_PENALTY[a["cls"]] * w
        add_pen += pen
        add_view.append(dict(code=a["code"], name=a["name"], cls=a["cls"], note=a["note"], evidence=a["evidence"]))
        if a["cls"] == "A3":
            a3 = True
            reasons.append(f"Aditivo de riesgo alto (A3, evidencia regulatoria): {a['name']}. {a['note']}".strip())
        elif a["cls"] == "A2":
            reasons.append(f"Aditivo de riesgo moderado (A2): {a['name']}. {a['note']}".strip())
        if a["cls"] in ("A1", "A2") and a["evidence"] == "observational":
            obs.append(a["name"])
        if not a["known"]:
            unknown_add += 1
    if obs:
        reasons.append("Evidencia solo observacional (cohortes): " + ", ".join(obs) + ". Resta puntos de Aditivos, sin tope.")
    if has_ing:
        additives_part = max(0.0, 100.0 - add_pen)
    else:
        additives_part = None
    if unknown_add:
        confidence -= min(0.1, 0.03 * unknown_add)

    # ---- processing part --------------------------------------------------------------------------------------------
    markers = {}
    if has_ing:
        if flavour:
            markers["flavour"] = PROC_WEIGHTS["flavour"]
        if nns or polyol or sweetener_generic:
            markers["sweetener"] = PROC_WEIGHTS["sweetener"] if nns or sweetener_generic else 10
        if colour:
            markers["colour"] = PROC_WEIGHTS["colour"]
        if enhancer:
            markers["flavour_enhancer"] = PROC_WEIGHTS["enhancer"]
        sv = [t for t in SUGAR_VARIETIES if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", ing_ns)]
        if sv:
            markers["sugar_variety"] = min(2, len(set(sv))) * PROC_WEIGHTS["sugar_variety"]
        if _has(ing, HYDROGENATED + INTERESTERIFIED):
            markers["hydrogenated_or_modified_oil"] = PROC_WEIGHTS["hydrogenated_or_modified_oil"]
        if _has(ing, THICK_EMULS) or any(a["code"] in ("E471", "E466", "E433", "E407", "E322", "E472") for a in add_list):
            markers["emulsifier_stabilizer"] = PROC_WEIGHTS["emulsifier_stabilizer"]
        if _has(ing, MOD_STARCH):
            markers["modified_starch"] = PROC_WEIGHTS["modified_starch"]
        if _has(ing, PROTEIN_ISOLATE):
            markers["protein_isolate"] = PROC_WEIGHTS["protein_isolate"]
        if _has(ing, ADDED_FIBRE):
            markers["added_fibre"] = PROC_WEIGHTS["added_fibre"]
        mult = 1.0
        if processed_meat:
            mult = 1.5                                                    # processed meat heavier
        elif grain and _has(ing, WHOLE_GRAIN) or (_has(hay, ["cereal", "cereales", "hojuelas"]) and _has(ing.split(",")[0], WHOLE_GRAIN)):
            mult = 0.6                                                    # whole-grain UPF cereal lighter
        sensory = {"flavour", "sweetener", "colour", "flavour_enhancer"}
        clean_profile = cls in ("A", "B") and not who_gate_hard(gate_reasons)
        sens_mult = 0.7 if clean_profile else 1.0                         # CSPI: sensory markers matter less when profile is clean
        total_pen = 0.0
        for k, wgt in markers.items():
            m = mult * (sens_mult if k in sensory else 1.0)
            total_pen += wgt * m
        n_ing = len([x for x in re.split(r"[,;]", ing) if x.strip()])
        poco = (not markers) and n_ing <= 5 and add_pen <= 5 and not a3
        processing_part = 90.0 - total_pen + (10.0 if poco else 0.0)
        processing_part = max(0.0, min(100.0, processing_part))
        if markers:
            reasons.append("Marcadores de ultraprocesado: " + ", ".join(sorted(markers)) + ".")
        if poco:
            reasons.append("Poco procesado: lista corta sin marcadores de ultraprocesado.")
    else:
        processing_part = None

    # ---- combine ----------------------------------------------------------------------------------------------------
    parts = {"nutrition": round(nut_score, 1),
             "additives": None if additives_part is None else round(additives_part, 1),
             "processing": None if processing_part is None else round(processing_part, 1)}
    if not has_ing:
        confidence -= 0.30
        reasons.append("Sin lista de ingredientes: aditivos y procesamiento no evaluados (menor confianza).")
    drink_sweet = bool(is_bev and not is_water and any(("azúcares" in r or "edulcorante" in r or "saborizante" in r or "colorante" in r) for r in gate_reasons))
    cap_d = None
    if not is_water and (processed_meat or _has(hay, DISCRETIONARY_TERMS)):
        cap_d = CAP_PROCESSED_MEAT if processed_meat else CAP_DISCRETIONARY
    ctx = dict(nut=nut_score, add=additives_part, proc=processing_part, cls=cls, is_water=is_water, a3=a3, who_gate=who_gate,
               gate_nutrient=gate_nutrient, n_sensory=n_sensory, drink_sweet=drink_sweet, cap_d=cap_d,
               water_clean=not (add_list and any(a["cls"] != "A0" for a in add_list)))
    score, new_caps = _finalize(ctx)
    caps.extend(new_caps)

    if not reasons or (cls in ("A", "B") and not seals):
        reasons.insert(0, f"Nutri-Score 2023 (modelo {variant}): clase {cls} (puntos {raw:+d}).")
    else:
        reasons.insert(0, f"Nutri-Score 2023 (modelo {variant}): clase {cls} (puntos {raw:+d}).")
    if fvl_pct > 0:
        reasons.append(f"Fruta/verdura/legumbre ≈ {fvl_pct:.0f}% ({fvl_method}).")
    if inferred:
        reasons.append("Datos inferidos: " + "; ".join(inferred) + ".")
    if is_water:
        reasons.append("Agua: única bebida clase A.")

    base.update(score=score, band=_band(score), nutri_class=cls, parts=parts, who_gate=who_gate, seals=seals,
                confidence=round(max(0.05, min(1.0, confidence)), 2), additives=add_view,
                markers=sorted(markers) if has_ing else [])
    if _ctx is not None:
        _ctx.update(ctx)
    return base



def _finalize(ctx, w=None):
    """Combine the three parts and apply caps/deductions.  w = (nutrition, additives, processing) weights, default module values.
    Returns (score int, caps list).  Kept separate so calibration tools can re-run it for any weights without re-scoring."""
    wn, wa, wp = w if w else (W_NUTRITION, W_ADDITIVES, W_PROCESSING)
    nut, cls, is_water = ctx["nut"], ctx["cls"], ctx["is_water"]
    caps = []
    wsum, tot = wn, wn * nut
    if ctx["add"] is not None:
        wsum += wa
        tot += wa * ctx["add"]
    if ctx["proc"] is not None:
        wsum += wp
        tot += wp * ctx["proc"]
    score = tot / wsum
    # offsetting guard (design choice, spec 4.2 "nutrition stays the main driver" + HSR offsetting lesson): additives and
    # processing can lower the score but never lift it above the top of the Nutri-Score class band (E<=24, D<=49, C<=69, B<=84).
    ceiling = min(CLASS_SCORE[cls][0], nut + CEILING_MARGIN)
    if score > ceiling and not is_water:
        score = ceiling
        caps.append(f"nutrition_ceiling<={ceiling:.0f}")
    if ctx["who_gate"] and not ctx["gate_nutrient"] and ctx["n_sensory"]:
        ded = min(SENSORY_DEDUCT * ctx["n_sensory"], SENSORY_DEDUCT_MAX)
        score -= ded
        caps.append(f"sensory_deduction-{ded}")
    if ctx["a3"]:
        score = min(score, CAP_A3)
        caps.append("A3<=49")
    if ctx["who_gate"]:
        if ctx["gate_nutrient"]:
            score = min(score, CAP_GATE)
            caps.append("who_gate<=74")
        if ctx["drink_sweet"] and score > CAP_DRINK_GATE:
            score = CAP_DRINK_GATE
            caps.append("drink_gate<=49")
    if ctx["cap_d"] is not None and score > ctx["cap_d"]:
        score = ctx["cap_d"]
        caps.append(f"discretionary<={ctx['cap_d']}")
    score = int(round(max(0.0, min(100.0, score))))
    if is_water:
        score = 100 if ctx["water_clean"] else score
    if ctx["a3"]:
        score = min(score, CAP_A3)
    if ctx["who_gate"] and ctx["gate_nutrient"]:
        score = min(score, CAP_GATE)
    return score, caps


def who_gate_hard(gate_reasons):
    """True when the gate was triggered by a nutrient threshold (not just by a flavour/colour/sweetener)."""
    return any(("grasa" in r or "azúcares" in r or "sodio" in r) for r in gate_reasons)


if __name__ == "__main__":  # tiny CLI: python score_food.py product.json
    import json
    import sys
    data = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else json.load(sys.stdin)
    print(json.dumps(score_food(data), ensure_ascii=False, indent=2))
