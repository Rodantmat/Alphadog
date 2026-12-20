"""Colombian GABA/ICBF-style pass/fail criteria for score_food (BUILD_SPEC_p2 4.6, item 3).

Usage:  python3 scoring/criteria_food.py [path/to/score_module.py] [rows.json]
Each criterion selects real products from a pool (name + category text, accent-free regex, optional numeric predicate) and
checks either a band rule (>= pct of scored products at/under or at/over a band) or a pairwise median rule (group A median
score strictly below group B median).  Groups with < MIN_N scored products give NODATA (excluded from the pass rate).
"""
import importlib.util, json, re, statistics, sys, unicodedata

MIN_N = 4
ORDER = {"Malo": 0, "Regular": 1, "Bueno": 2, "Excelente": 3}


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def P(r):
    return r["nutrition"]["per_100"]


def G(rx, no=None, pred=None, field="name"):
    rx = re.compile(rx)
    nx = re.compile(no) if no else None

    def f(r):
        t = _n(r.get("name")) if field == "name" else _n(r.get("name")) + " | " + _n(r.get("category"))
        if not rx.search(t) or (nx and nx.search(t)):
            return False
        return pred(r) if pred else True
    return f


def sug(r):
    return P(r).get("sugars_g")


def ge(k, x):
    return lambda r: P(r).get(k) is not None and P(r)[k] >= x


def le(k, x):
    return lambda r: P(r).get(k) is not None and P(r)[k] <= x


def both(*fs):
    return lambda r: all(f(r) for f in fs)


C = []  # (id, description, kind, args)


def add(desc, kind, *args):
    C.append((len(C) + 1, desc, kind, args))


cola = G(r"\\bcola\\b|pepsi|coca.?cola|gaseosa|sprite|fanta|colombiana|postobon|quatro|7.?up|\\bkola\\b", r"yogur|yogurt|colanta|kombucha|alimento|bebida lactea|zero|light|ligera|ligero|sin cal|sin azucar|s/azucar|cero|diet|agua|cacao|chocolate|crema|galleta|almojab", pred=ge("sugars_g", 7))
zero = G(r"(\\bcola\\b|pepsi|coca|gaseosa|sprite|fanta|colombiana|postobon|quatro|7.?up|\\bkola\\b).*(zero|light|ligera|ligero|sin cal|sin azucar|s/azucar|cero|diet)|(zero|light|ligera|diet).*(\\bcola\\b|pepsi|coca|gaseosa|sprite)", r"yogur|yogurt|colanta|agua|cacao|chocolate|crema|galleta|almojab|kombucha")
agua = G(r"^agua |^agua$|agua (mineral|natural|sin gas|purificada|cristal|brisa|manantial)|bottled water", r"sabor|con gas sabor|tonica|coco|limon|fruta|jugo|bebida|te |cola|energi|energy|vitamin|saborizada|line|maracuya|mangostino|panela|aloe|alcalina vitam", field="name")
jugo_az = G(r"jugo|nectar|refresco de fruta|bebida de fruta|hit |del valle", r"100%|natural sin azucar|sin azucar|light|exprimido", pred=ge("sugars_g", 5))
jugo_100 = G(r"jugo|zumo", r"nectar|bebida|refresco|con azucar", pred=le("sugars_g", 12))
# run 3 patch (criterion 7 only): disjoint selectors, "jugoso" (sazonador) excluded; criterion 6 keeps jugo_az unchanged
jugo_az7 = G(r"\bnectar\b|refresco de fruta|bebida de fruta|\bhit\b|del valle|\bjugo\b.*(azucar|sabor)", r"100%|natural sin azucar|sin azucar|light|exprimido|jugoso", pred=ge("sugars_g", 5))
jugo_100_7 = G(r"\bjugo\b|\bzumo\b", r"nectar|bebida|refresco|azucar|jugoso|\bhit\b|del valle", pred=le("sugars_g", 12))
dulce_drink = G(r"gaseosa|\\bcola\\b|jugo|nectar|refresco|te frio|te listo|ice tea|bebida energ|energizante|limonada", r"yogur|yogurt|colanta|lacteo|leche|colada|alpin|zero|light|sin azucar|sin cal|cero|agua |100%|polvo", pred=both(ge("sugars_g", 5), ge("energy_kcal", 20), le("energy_kcal", 80)))
leche_plain = G(r"^leche |leche entera|leche deslactosada|leche semidescremada|leche descremada|leche uht|leche pasteurizada|leche larga vida", r"chocolate|fresa|vainilla|sabor|saborizada|condensada|polvo|evaporada|arroz|almendra|soya|avena|coco|cafe|bebida|crema|queso|dulce|galleta|achocolat", pred=le("sugars_g", 6))
leche_sab = G(r"leche.*(chocolate|fresa|vainilla|saborizada|achocolatada|sabor)|chocoleche|leche con chocolate|bebida lactea.*(chocolate|fresa|vainilla)|bebida de leche", r"alpinito|crema untable|nucita|avena|polvo|yogur|yogurt|queso|galleta|helado|barra|alpin(ette)? cereal", pred=ge("sugars_g", 6))
yog_az = G(r"yogur|yogurt|yoghurt|kumis", r"natural|griego|sin azucar|sin endulzar|light|cuchara", pred=ge("sugars_g", 10))
yog_nat = G(r"yogur|yogurt|yoghurt|kumis|kefir", r"fresa|melocoton|mora|durazno|frutos|sabor|cereal|granola|vainilla|coco|chocolate|mango|arequipe|lulo|guanabana|bebible|azucar(?!es)", pred=le("sugars_g", 7))
yog_nat2 = G(r"natural|griego|sin azucar|sin endulzar", None, pred=both(le("sugars_g", 7), lambda r: re.search(r"yogur|yogurt|kumis|kefir", _n(r.get("name")) + _n(r.get("category"))) is not None))
mani_salado = G(r"mani|cacahuate|almendra|nuez|nueces|pistacho|marañon|maranon|mix de frutos|frutos secos", r"natural|sin sal|crudo|crudos|chocolate|yogur|confitado|acaramelado|barra|crema|mantequilla|avellana en polvo|leche|bebida|aceite|harina|snack bar", pred=ge("sodium_mg", 250))
mani_plain = G(r"mani|cacahuate|almendra|nuez|nueces|pistacho|marañon|maranon|frutos secos", r"chocolate|yogur|confitado|acaramelado|barra|crema|mantequilla|leche|bebida|aceite|harina|salad|sal |con sal|recubiert|garrapi|miel|bbq|picante|queso|chile", pred=le("sodium_mg", 60))
bocad = G(r"bocadillo|arequipe|dulce de leche|manjar blanco|cocada|melcocha|brevas|dulce de guayaba|guayaba en dulce", r"wafer|tarta|galleta|helado|natilla|dietetic|salsa|churros|cereal|torta|ponque|yogur|crema para|mix|paleta")
avena = G(r"avena (en )?(hojuelas|cruda|tradicional|integral)|hojuelas de avena|avena molida|avena instantanea", r"galleta|barra|bebida|liquida|sabor|leche|colada|fresa|chocolate|vainilla|canela|manzana|miel")
atun_agua = G(r"atun", r"aceite|girasol|tomate|ensalada|salsa|chipotle|picante|vegetal", pred=None)
atun_agua_t = G(r"atun.*(en agua|agua)|(en agua|agua).*atun")
atun_aceite = G(r"atun.*(aceite|girasol|oliva)|(aceite|girasol|oliva).*atun")
chips = G(r"papas fritas|papitas|\\bchips\\b|nachos|doritos|cheetos|tostitos|rosquitas|platanitos|ruffles|lays|papas margarita|detodito|todo rico|pringles", r"natuchips|proteina|probiotic|kombucha|congelad|bolsa de|salsa|queso crema|mani|frijol|palomitas|veget|arroz|pan |galleta|pollo|pizza")
chicharron = G(r"chicharron|chicharr|rizos|cerdo frito", r"salsa|pan |arroz")
salchicha = G(r"salchicha|perro caliente|hot dog|cabano|salchichon", r"vegetal|vegana|soya")
jamon = G(r"jamon|mortadela|chorizo|salami|tocineta|butifarra|longaniza|morcilla|pastrami", r"vegetal|vegana|soya|queso|pan |sandwich|pizza|pasta|sopa|snack|empanada")
pollo_fresco = G(r"pechuga|muslo|pollo|pavo|lomo de cerdo|solomillo|carne molida|bistec", r"salchicha|jamon|nugget|apanad|ahumad|embutido|empanizad|croqueta|hamburguesa|pasta|salsa|sopa|caldo|snack|chicharron|pincho|chorizo|empanada|congelad.*rebozad|curad")
choco_leche = G(r"chocolate|chocolatina|barra de chocolate|bombon|chocorramo", r"amargo|70|80|85|90|mesa|bebida|polvo|leche liquida|cocoa|cacao en polvo|helado|galleta|torta|ponque|cereal|barra de cereal|arequipe|avellana crema|nutella|untable|crema|jugo|leche saborizada|yogur|batido|alpin", pred=ge("sugars_g", 30))
choco_amargo = G(r"chocolate.*(amargo|70|72|80|85|90|oscuro|dark)|(amargo|dark|70%|85%).*chocolate|cacao 7|cacao 8", None)
dulce = G(r"^gomas|^gomitas|^caramelo|masmelo|malvavisco|chupeta|chicle|bon bon|mentas|lollipop|gummy", r"helado|cafe|proteina|vitamin|benet|caldo|brevas|mani|chocolate|chocolatina|barra|galleta|panela|bocadillo|arequipe|leche|mermelada|jalea")
helado = G(r"^helado|paleta de crema", r"polvo|malteada|yogur|sorbete|bebida|vaso de leche|yogurt|agua|fruta|batido|salsa|tarro de helado")
cereal_az = G(r"zucaritas|krispis|froot loops|fruit loops|trix|chocapic|cheerios miel|corn flakes azucar|cereal.*(chocolate|miel|azucar|frutas)|chocos\\b", r"barra|galleta|bebida|leche")
cereal_int = G(r"avena en hojuelas|cereal integral|salvado|all.?bran|muesli sin azucar|granola sin azucar|hojuelas de avena|corn flakes$|copos de maiz$", r"chocolate|miel|azucar|fruta")
gall_rell = G(r"galleta|oreo|festival|ducales|chokis|chips ahoy|tentacion|wafer|waffer|cookie", r"integral|salad|soda|avena|cracker|tosh|helado|torta|ponque|mezcla|harina", pred=ge("sugars_g", 15))
gall_int = G(r"integral|saltin|salad|soda|cracker|tostada|avena|maria|tosh integral|galleta de arroz|galletas de sal", r"chocolate|crema|relleno|dulce|azucar|vainilla|chips")
caldo = G(r"caldo|cubo|sazonador|consome|sopa instantanea|sopa de pollo en cubo|maggi", r"gallina vivir|bajo en sodio|sin sal|natural|verdura casera|res cocido")
enlatada_agua = G(r"(durazno|melocoton|piña|pina|mandarina|frutas|cocktail|pera|cereza|mango).*(agua|jugo natural|light)|(agua|light).*(durazno|piña|pina|cocktail)", r"almibar|syrup")
enlatada_almibar = G(r"(durazno|melocoton|piña|pina|mandarina|frutas|cocktail|pera|cereza|mango|brevas|guayaba).*(almibar|syrup|jarabe)")
bveg_ns = G(r"bebida de (almendra|soya|avena|coco|arroz)|leche de (almendra|soya|avena|coco|arroz)|almond|soy milk|oat milk", r"saborizada|chocolate|vainilla|azucar|dulce|sweet", pred=le("sugars_g", 3))
bveg_az = G(r"bebida de (almendra|soya|avena|coco|arroz)|leche de (almendra|soya|avena|coco|arroz)|almond|soy milk|oat milk", None, pred=ge("sugars_g", 6))
energ = G(r"energizante|energy drink|red bull|monster|speed max|vive 100|vive100|rockstar|amper|bebida energ", r"barra|gel|gomas|polvo|cafe|infusion|aromatica|stack|sin azucar")
malta = G(r"^malta|malta ", r"leona|cebada|hatuey|cerveza|aguila|polvo|mix|en polvo|0.0|ron", pred=ge("sugars_g", 7))
compota = G(r"compota|papilla", r"cereal|infantil en polvo|formula", pred=None)
ketchup = G(r"ketchup|salsa de tomate|catsup", r"organico|natural sin|sardina|atun|cherry|pasta|bolognesa|pizza|pollo|fresco|frito|casero")
mayo = G(r"^mayonesa|^salsa tartara|^aderezo|mayonnaise", r"light|vegana|vegetal|sin huevo|pollo|papa|snack|atun|sandwich")
pan_blanco = G(r"pan tajado|pan blanco|pan de molde|pan sandwich|pan perro|pan hamburguesa", r"integral|multigrano|multicereal|avena|centeno|semillas|quinoa|chia|proteico|salvado|linaza|whole")
pan_integral = G(r"pan.*(integral|multigrano|multicereal|centeno|semillas|avena|salvado)|integral.*pan", r"azucar|chocolate|crema|queso|jamon|dulce|brioche")
cond = G(r"^leche condensada|la lechera", r"churros|helado|cereal|salsa|paleta|mix|aloha|galleta|torta|yogur|bebida|light|sin azucar")
merm = G(r"mermelada|jalea de|jalea ", r"light|sin azucar|diet|bajo en azucar|sugar free|stevia")
frijol = G(r"frijol|lenteja|garbanzo|arveja seca|alverja|habichuela|fríjol|frijoles", r"salsa|snack|chips|harina|barra|tostado|sopa|crema|guiso|refrito|papas|caldo|bebida|galleta|hummus|dip|chocolate|sazonador|bogotano|cremoso|enlatado con|con chorizo|tocino|cerdo|pollo|res|carne|bolognesa|pasta|arroz con|ensalada")
arroz = G(r"^arroz |arroz blanco|arroz integral|arroz diana|arroz roa|arroz premium|arroz oro|arroz sabroso|arroz fluor", r"con leche|salsa|sazonado|precocido sabor|galleta|bebida|harina|tortilla|snack|pollo|chino|paella|risotto|sopa|barra|pasta|chaufa|mixto|torta|crispy|cereal|pop|leche|tamal|mix|vegetal|con verdura|con vegetales|sushi|nori|alga|cocido listo")
arepa = G(r"arepa", r"queso|rellen|dulce|choclo con queso|arepa de huevo|arepa con|cheese|mantequilla|chocolate|anis|vegana", pred=None)
oliva = G(r"aceite de oliva|olive oil", r"mayonesa|atun|sardina|aceituna|spray|pesto|salsa|crema|pan |vinagre|crackers|galleta|sal ")
palma_marg = G(r"margarina|aceite de palma|manteca vegetal|shortening|aceite vegetal|aceite de soya|aceite de girasol|aceite de canola", r"mayonesa|atun|sardina|aceituna|spray|pesto|salsa|oliva|crema|pan |vinagre|crackers|galleta|coco")
mantequilla = G(r"mantequilla", r"mani|almendra|cacao|man.de|de mani|de almendra|ghee|chocolate|ajo|hierbas|vegetal|nuez|galleta|cacahuate|avellana|sal.*pimienta|crema de mani")
arequipe_only = G(r"arequipe|dulce de leche|manjar", r"galleta|helado|torta|ponque|oblea|yogur|cereal|bebida|crema de leche|chocolate|mani")
zero_ok = G(r"sin calorias|zero|cero|light|ligero|sin azucar|diet", r"leche|yogur|gelatina|mermelada|agua|galleta|chocolate|salsa|cereal|dulce|barra|kombucha|helado|gomas|chicle|mentas|pan |mayonesa|queso")
dulces_tipicos = G(r"panelita|panela|melcocha|cocada|bocadillo|obleas|caramelo de leche|dulce de papaya|dulce de leche|brevas|arequipe|manjar", r"agua de panela|agua panela|bebida|cafe|jugo|polvo|chocolate de mesa")
panela_pol = G(r"panela|raspadura", r"agua|bebida|cafe|jugo|dulce|bocadillo|arequipe|galleta|cocada|melcocha|leche")
azucar_pol = G(r"^azucar |azucar blanca|azucar refinada|azucar morena|azucar morena|azucar glass|azucar organica|azucar de caña|azucar de cana|azucar rubia|azucar sulfitada", r"cero|light|sin azucar|stevia|sucralosa|bebida|galleta|cereal|gomas|dulce|chocolate|leche")
pasta = G(r"^pasta |espagueti|spaghetti|macarron|fideos|tallarin|penne|fusilli|lasana", r"salsa|sopa|instantane|con queso|cremosa|empacad|lista|rellena|con carne|pollo|atun|de arroz|de soya|proteina|lentejas|kit|mac and cheese|mac & cheese")
quesofresco = G(r"queso fresco|cuajada|queso campesino|quesito|queso costeno|requeson|queso cottage|queso ricotta", r"crema|tajado|mozzarella|doble crema|cheddar|parmesano|gouda|azul|sandwich|tostado|ahumado|salsa|dip|empanada|pan |galleta|snack")
queso_graso = G(r"crema de queso|queso crema|queso cheddar|queso parmesano|queso azul|queso gouda|queso doble crema|queso mozzarella|queso provolone|queso brie|queso sabana", r"salsa|dip|pan |galleta|snack|tostado|sandwich|pizza|empanada|pasta|bebida|polvo")
snack_barr = G(r"barra|granola bar|energy bar|protein bar", r"chocolate cobertura|cobertura de chocolate|bañad|banad|brownie|dulce|proteina.*cobertura", pred=ge("sugars_g", 15))
agua_gas = G(r"^agua|agua mineral|agua con gas|soda$|^soda ", r"sabor|saborizada|tonica|coco|limon|fruta|jugo|bebida|te |cola|energi|vitamin|cerveza")


# 1-10 sweet drinks, dairy drinks, nuts
add("Gaseosa regular (cola, >=7 g azucar/100 ml): >=90% en Regular o Malo", "max_band", cola, "Regular", 0.9)
add("Gaseosa regular < gaseosa zero/light (mediana)", "median_lt", cola, zero)
add("Gaseosa zero/light NO es mejor que agua (mediana zero < agua)", "median_lt", zero, agua)
add("Bebidas azucaradas (>=5 g/100 ml, 20-80 kcal) < agua (mediana)", "median_lt", dulce_drink, agua)
add("Bebidas azucaradas: >=85% en Regular o Malo", "max_band", dulce_drink, "Regular", 0.85)
add("Jugo/nectar con azucar (>=5 g) < agua (mediana)", "median_lt", jugo_az, agua)
add("Jugo/nectar con azucar < jugo 100% (mediana)", "median_lt", jugo_az7, jugo_100_7)
add("Leche saborizada < leche entera/deslactosada (mediana)", "median_lt", leche_sab, leche_plain)
add("Leche saborizada (>=6 g azucar): >=80% Regular o Malo", "max_band", leche_sab, "Regular", 0.8)
add("Yogur azucarado (>=10 g) < yogur natural/griego sin azucar (mediana)", "median_lt", yog_az, yog_nat2)
add("Mani/nueces con sal (>=250 mg Na) < mani/nueces naturales (mediana)", "median_lt", mani_salado, mani_plain)
add("Nueces/mani naturales: >=70% Bueno o mejor", "min_band", mani_plain, "Bueno", 0.7)
add("Agua: >=90% Excelente", "min_band", agua, "Excelente", 0.9)
add("Malta (>=7 g azucar): >=85% Regular o Malo", "max_band", malta, "Regular", 0.85)
add("Energizantes: >=85% Regular o Malo", "max_band", energ, "Regular", 0.85)
# 16-25 Colombian sweets, snacks, processed meats
add("Bocadillo/arequipe/dulces tipicos: >=85% Regular o Malo", "max_band", bocad, "Regular", 0.85)
add("Leche condensada: >=90% Regular o Malo", "max_band", cond, "Regular", 0.9)
add("Mermelada/jalea con azucar: >=80% Regular o Malo", "max_band", merm, "Regular", 0.8)
add("Gomas/caramelos/chicles: >=90% Regular o Malo", "max_band", dulce, "Regular", 0.9)
add("Papas fritas/pasabocas de paquete: >=85% Regular o Malo", "max_band", chips, "Regular", 0.85)
add("Chicharron: >=85% Regular o Malo", "max_band", chicharron, "Regular", 0.85)
add("Salchichas/embutidos: >=85% Regular o Malo", "max_band", salchicha, "Regular", 0.85)
add("Jamon/mortadela/chorizo/tocineta: >=85% Regular o Malo", "max_band", jamon, "Regular", 0.85)
add("Embutidos < carne/pollo fresco (mediana)", "median_lt", jamon, pollo_fresco)
add("Chocolate con leche/chocolatina (>=30 g azucar): >=90% Regular o Malo", "max_band", choco_leche, "Regular", 0.9)
add("Chocolate con leche < chocolate amargo >=70% (mediana)", "median_lt", choco_leche, choco_amargo)
add("Helado: >=80% Regular o Malo", "max_band", helado, "Regular", 0.8)
add("Cereal azucarado < cereal integral/avena (mediana)", "median_lt", cereal_az, cereal_int)
add("Galleta rellena/dulce < galleta integral/salada (mediana)", "median_lt", gall_rell, gall_int)
add("Galleta rellena/dulce: >=85% Regular o Malo", "max_band", gall_rell, "Regular", 0.85)
add("Caldo/cubo/sopa instantanea (sodio): >=85% Regular o Malo", "max_band", caldo, "Regular", 0.85)
add("Ketchup/salsa de tomate: >=70% Regular o Malo", "max_band", ketchup, "Regular", 0.7)
add("Mayonesa/aderezos cremosos: >=80% Regular o Malo", "max_band", mayo, "Regular", 0.8)
# 36-48 staples that should do well
add("Avena en hojuelas: >=80% Bueno o mejor", "min_band", avena, "Bueno", 0.8)
add("Atun en agua > atun en aceite (mediana)", "median_gt", atun_agua_t, atun_aceite)
add("Frijol/lenteja/garbanzo: >=75% Bueno o mejor", "min_band", frijol, "Bueno", 0.75)
add("Arroz blanco/integral: >=70% Bueno o mejor", "min_band", arroz, "Bueno", 0.7)
add("Arepa sencilla (sin queso/dulce): >=70% Bueno o mejor", "min_band", arepa, "Bueno", 0.7)
add("Pasta seca: >=70% Bueno o mejor", "min_band", pasta, "Bueno", 0.7)
add("Leche entera/deslactosada sin sabor: >=70% Bueno o mejor", "min_band", leche_plain, "Bueno", 0.7)
add("Yogur natural/griego sin azucar: >=70% Bueno o mejor", "min_band", yog_nat2, "Bueno", 0.7)
add("Aceite de oliva > margarina/aceites de palma-soya (mediana)", "median_gt", oliva, palma_marg)
add("Mantequilla < aceite de oliva (mediana)", "median_lt", mantequilla, oliva)
add("Pan blanco tajado < pan integral (mediana)", "median_lt", pan_blanco, pan_integral)
add("Fruta en agua/jugo > fruta en almibar (mediana)", "median_gt", enlatada_agua, enlatada_almibar)
add("Bebida vegetal sin azucar (<=3 g) > bebida vegetal con azucar (>=6 g) (mediana)", "median_gt", bveg_ns, bveg_az)
add("Panela vs azucar: sin halo (|mediana panela - mediana azucar| <= 15)", "median_close", panela_pol, azucar_pol, 15)
add("Queso fresco/cuajada > quesos grasos curados/crema (mediana)", "median_gt", quesofresco, queso_graso)
add("Compota/papilla de fruta: >=70% Bueno o mejor", "min_band", compota, "Bueno", 0.7)


def _load(path):
    s = importlib.util.spec_from_file_location("scoremod", path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def evaluate(mod, rows):
    scored = {}
    for r in rows:
        o = mod.score_food(r)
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
        else:
            A, B = sel(a[0]), sel(a[1])
            if len(A) < MIN_N or len(B) < MIN_N:
                res.append((cid, desc, "NODATA", f"{len(A)}/{len(B)}", "")); continue
            ma = statistics.median(o["score"] for _, o in A)
            mb = statistics.median(o["score"] for _, o in B)
            if kind == "median_lt":
                ok = ma < mb
            elif kind == "median_gt":
                ok = ma > mb
            else:
                ok = abs(ma - mb) <= a[2]
            res.append((cid, desc, "PASS" if ok else "FAIL", f"{len(A)}/{len(B)}", f"medians {ma:.0f} vs {mb:.0f}"))
    return res


def worst_offenders(mod, rows, cid, k=5):
    c = [x for x in C if x[0] == cid][0]
    kind, a = c[2], c[3]
    out = []
    for r in rows:
        if a[0](r):
            o = mod.score_food(r)
            if o["score"] is not None:
                out.append((o["score"], o["band"], r["name"][:50]))
    out.sort(reverse=(kind == "max_band"))
    return out[:k]


if __name__ == "__main__":
    mp = sys.argv[1] if len(sys.argv) > 1 else "scoring/score_food.py"
    rp = sys.argv[2] if len(sys.argv) > 2 else "work/calib/all_rows.json"
    mod = _load(mp)
    rows = json.load(open(rp))
    res = evaluate(mod, rows)
    for cid, desc, st, n, det in res:
        print(f"{cid:2d} {st:6s} n={n} {det} | {desc}")
    p = sum(1 for r in res if r[2] == "PASS"); f = sum(1 for r in res if r[2] == "FAIL"); nd = sum(1 for r in res if r[2] == "NODATA")
    print(f"\nTOTAL {len(res)}  PASS {p}  FAIL {f}  NODATA {nd}  pass-rate(of testable) {100*p/max(p+f,1):.0f}%")
