// Product-type key ("ptype"): what the shopper thinks the product IS (arequipe, yogurt, gaseosa, shampoo ...).
// Retailer categories are messy free text, so the name decides first: the keyword that appears EARLIEST in the name wins
// (Colombian names lead with the head noun: "Galletas wafer arequipe" -> galleta, "Arequipe ALPINA vaso" -> arequipe,
// "Yogurt ... Arequipe" -> yogurt); on a tie the longer phrase wins. If no keyword matches, the deepest category segment
// is tried with the same rules, then used as a slug ("cat:<leaf>") unless it is too generic.
// Fragments are POSIX-ARE/JS compatible so the same text is used as a SQL prefilter (see ptypeSqlPattern).

const T = (key, family, re) => ({ key, family, re });

export const TYPES = [
  // --- sweet spreads / dairy sweets
  T("arequipe", "untable_dulce", "arequipes?|manjar(?:es)?(?: blanco)?|dulce de leche|cajeta"),
  T("leche_condensada", "leche_dulce", "leche condensada|lechera"),
  T("crema_untable", "untable_dulce", "nutella|esparcibles? (?:a base de|crema|de|sabor)|cremas? (?:nucita|con avellanas?)|cremas? de (?:avellanas?|chocolate|cacao|mani)|mantequilla de (?:mani|almendras?)|untable|crema de mani|pasta de mani"),
  T("mermelada", "mermelada", "mermeladas?|jaleas?|confituras?"),
  T("miel", "endulzante", "miel(?: de (?:abejas?|maple|agave|cana))?|sirope|jarabe de (?:maple|agave)"),
  T("endulzante", "endulzante", "azucar|panela|edulcorantes?|stevia|splenda|sucralosa"),
  // --- chocolate / candy
  T("chocolate_mesa", "chocolate_polvo", "chocolates? (?:de mesa|para taza|en polvo|instantaneo)|modificador(?:es)?(?: de leche)?|achocolatad[oa]s?|chocolisto|milo|cocoa|cacao (?:en polvo|dulce|amargo)"),
  T("chocolatina", "chocolate", "chocolatinas?|bombones?|barras? de chocolate|huevos? de chocolate"),
  T("chocolate_barra", "chocolate", "chocolates?|tabletas? de chocolate"),
  T("confiteria", "confiteria", "caramelos?|gomitas?|gomas?|chicles?|chupetas?|malvaviscos?|masmelos?|confites?|bon bon bum|trululu|dulces? surtidos?|mentas?|pastillas? de menta"),
  T("dulce_tipico", "dulce_tipico", "bocadillos?|brevas?|cocadas?|panelitas?|dulces? tipicos?|oblea|obleas|melcochas?|arroz con coco"),
  // --- bakery / biscuits / cereal
  T("galleta_salada", "galleta", "galletas? saladas?|galletas? de sal|crackers?|saltin(?:es)?|tosti"),
  T("galleta", "galleta", "galletas?|galletitas?|wafers?|barquillos?|deditos?|waffles?|alfajor(?:es)?"),
  T("ponque", "panaderia_dulce", "ponques?|brownies?|bizcochos?|tortas?|tartas?|muffins?|cupcakes?|submarinos?|gansito|pasteles?|paneton(?:es)?|mantecadas?|milhojas?|roscones?|donas?|donuts?"),
  T("pan", "pan", "panes?|pan|croissants?|pandebonos?|almojabanas?|tostaditas?|buñuelos?|bunuelos?|bagels?|tostadas?|pan tajado"),
  T("cereal", "cereal", "cereal(?:es)?|hojuelas?|granolas?|zucaritas|corn flakes|musli|muesli|chocapic|froot loops"),
  T("barra_cereal", "snack_dulce", "barras? (?:de )?(?:cereal|energeticas?|proteicas?|granola)|barritas?"),
  T("avena", "avena", "avenas?|quaker"),
  T("colada", "colada", "coladas?|bienestarina|fortificante"),
  T("natilla", "postre", "natillas?"),
  T("postre", "postre", "postres?|flan|flanes|gelatinas?|mousse|arroz con leche|tres leches|panna cotta|pudin"),
  T("mezcla_preparar", "mezcla", "premezclas?|mezclas? para|mezcla lista|mezclas? (?:\\w+ ){0,3}(?:pandebono|brownies?|torta|ponque|panqueques?|natilla|bunuelos?|arepa|almojabana|waffles?|pancakes?)|harina para (?:panqueques?|pancakes?)"),
  T("helado", "helado", "helados?|paletas?|conos? (?:de )?helado|sorbetes?"),
  // --- dairy
  T("yogurt", "lacteo_fermentado", "yogu?r?th?|yoghurt|yogurt|kumis|kefir"),
  T("leche_polvo", "leche", "leche (?:en polvo|instantanea)|leche polvo"),
  T("leche_vegetal", "leche_vegetal", "(?:leche|bebida) (?:vegetal|de (?:almendras?|soya|soja|coco|arroz|avena|maranon))|bebidas? (?!lactea|gaseosa|hidratante|energizante)(?:[a-z0-9]+ ){0,3}(?:almendras?|soya|avena|coco)"),
  T("leche_saborizada", "leche", "leche saborizada|leche achocolatada|leche con chocolate|leches? saborizadas?"),
  T("crema_leche", "crema_leche", "cremas? de leche|cremas? (?:para|de) batir"),
  T("leche", "leche", "leches?|lacteos?"),
  T("queso", "queso", "quesos?|quesitos?|cuajada|mozzarella|parmesano|cheddar|queso crema|feta"),
  T("mantequilla", "grasa_cocina", "esparcibles?|mantequillas?|margarinas?"),
  T("huevo", "huevo", "huevos?"),
  // --- pantry
  T("pasta", "pasta", "raviolis?|ravioles?|tortellinis?|cappellettis?|pastas?(?! de)|espagueti|spaghetti|fideos?|macarron(?:es)?|tallarines?|lasagna|penne"),
  T("arroz", "arroz", "arroz"),
  T("harina", "harina", "harinas?|maizena|polenta"),
  T("legumbre", "legumbre", "frijol(?:es)?|lentejas?|garbanzos?|arvejas?|alverjas?|habas?"),
  T("conserva_pescado", "conserva_pescado", "atun|sardinas?|salmon|anchoas?|caballa"),
  T("embutido", "embutido", "salchichas?|jamon(?:es|ada)?|mortadela|chorizos?|salchichon|tocino|bacon|butifarra|morcilla|pepperoni"),
  T("carne", "carne", "carne|pollo|pechugas?|res|cerdo|hamburguesas?|albondigas?|costillas?|lomo"),
  T("salsa_tomate", "salsa", "ketchup|catsup|salsa de tomate|pasta (?:de )?tomate|tomate triturado"),
  T("mayonesa", "salsa", "mayonesas?|aderezos?|vinagretas?|mostaza|salsa tartara"),
  T("salsa", "salsa", "salsas?|chimichurri|guacamole|ajies?|picante"),
  T("vinagre", "aceite", "vinagres?"),
  T("aceite", "aceite", "aceites?|aceite de oliva|oliva"),
  T("sal", "condimento", "sal|sales"),
  T("condimento", "condimento", "condimentos?|nuez moscada|curcuma|sazonador(?:es)?|pasta (?:de )?ajo|adobos?|especias?|comino|pimienta|oregano|consome|caldos? (?:en cubos?|concentrado)|cubos? de caldo"),
  T("sopa", "sopa", "sopas?|caldos?|cremas? maggi|cremas? knorr|cremas? de (?:pollo|tomate|champinones?|verduras?|ahuyama|esparragos?)|ramen|fideos? instantaneos?"),
  T("conserva_fruta", "conserva", "en almibar|duraznos?|cocktail de frutas|champinones?|maiz tierno|palmitos?|alcachofas?|aceitunas?|pepinillos?|encurtidos?"),
  T("fruto_seco", "fruto_seco", "frutos? secos?|mani|almendras?|nueces|nuez|pistachos?|maranon(?:es)?|avellanas?|pasas|semillas?|mix de frutos|uvas? pasas|arandanos? deshidratados?|dátiles?|datiles?"),
  T("snack_salado", "snack_salado", "rosquillas?|rosquitas?|roskas|achiras?|besitos|puffs?|natuchips|pringles|papas? (?:[a-z0-9]+ )?(?:margarita|pringles|super ricas|ramo|rizadas?|monterojo|natuchips|onduladas?|tipo kettle|kettle|lays|sabor|sal|limon|pollo|queso|bbq)|papas? fritas?|papitas?|chicharron(?:es)?|platanitos?|maduritos?|chitos?|cheetos|doritos|nachos?|tostitos|todo rico|pasabocas?|snacks?|yuquitas?|chips|popcorn|crispetas?|palomitas?|fritura"),
  T("arepa", "arepa", "arepas?|tortillas?|empanadas?|tamales?|pandeyuca"),
  T("congelado", "congelado", "pizzas?|nuggets?|papas? a la francesa|lasana|lasagna|apanados?|pollo apanado"),
  T("formula_infantil", "infantil", "formulas? (?:infantil|lactea)|enfamil|nutramigen|similac|aptamil"),
  T("compota", "infantil", "compotas?|papillas?|pures? de fruta|colados?"),
  // --- drinks
  T("bebida_polvo", "bebida_azucarada", "refrescos? (?:en polvo|clight|tang|zuko)|bebidas? en polvo|clight|tang|zuko|frutino|frutiño|jugo en polvo"),
  T("gaseosa", "bebida_azucarada", "gaseosas?|coca cola|coca-cola|pepsi|sprite|fanta|7 ?up|quatro|kola roman|colombiana|postobon|refrescos?|ginger ale|soda saborizada"),
  T("energizante", "bebida_energia", "energizantes?|energy drinks?|red bull|monster|speed max|vive 100|v220"),
  T("isotonica", "bebida_energia", "gatorade|powerade|isotonicas?|bebidas? hidratantes?|electrolit|suero oral|bebidas? deportivas?"),
  T("agua_saborizada", "bebida_azucarada", "aguas? saborizadas?|aguas? con sabor|aguas? tonicas?|agua con gas saborizada|aguas? aromatizadas?|aguas? gasificadas? saborizadas?"),
  T("agua", "agua", "aguas?(?: mineral| con gas| natural| purificada)?|soda"),
  T("malta", "bebida_azucarada", "maltas?|pony malta"),
  T("jugo", "bebida_azucarada", "jugos?|nectar(?:es)?|limonadas?|naranjadas?|bebidas? de (?:fruta|frutas)|agua de coco|pulpas? de fruta|tampico|zumos?"),
  T("cafe", "cafe", "cafe|cafes|capuchino|cappuccino|espresso|nescafe|sello rojo|juan valdez|cafe instantaneo"),
  T("te", "te", "te (?:verde|negro|helado|frio|chai|de)|tes? en bolsas?|infusion(?:es)?|aromaticas?|manzanilla|hatsu|lipton|matcha|tisana"),
  T("bebida_lactea", "bebida_lactea", "bebidas? lacteas?|kumis"),
  // --- alcohol
  T("cerveza", "cerveza", "cervezas?|club colombia|aguila|poker|corona|heineken|stella|costena|budweiser"),
  T("vino", "vino", "vinos?|espumosos?|champana|tinto|sangria|lambrusco"),
  T("licor", "licor", "aguardiente|ron|whisky|whiskey|vodka|tequila|ginebra|licor(?:es)?|brandy|cognac|aperitivo|crema de whisky"),
  // --- pets
  T("arena_gato", "mascota_gato", "arena (?:para )?gatos?|arena sanitaria"),
  T("mascota_gato", "mascota_gato", "gatos?|felinos?|cat chow|whiskas|gatitos?|friskies"),
  T("mascota_perro", "mascota_perro", "perros?|caninos?|cachorros?|dog chow|pedigree|dog|chunky"),
  // --- personal care
  T("shampoo", "cabello", "shampoo|champu|sh|shampoos"),
  T("acondicionador", "cabello", "acondicionador(?:es)?|enjuague capilar|crema de enjuague"),
  T("tratamiento_capilar", "cabello", "mascarillas? capilar(?:es)?|tratamientos? capilar(?:es)?|cremas? para peinar|gel capilar|gel para cabello|keratina|ampollas? capilar(?:es)?|serum capilar|aceite capilar|alisado|spray fijador|laca"),
  T("tinte", "tinte", "tintes?|tintura|coloracion|decolorante"),
  T("desodorante", "desodorante", "desodorantes?|antitranspirantes?|roll on"),
  T("jabon_ropa", "detergente", "jabon (?:en polvo|liquido para ropa|para ropa|de lavar|de lavanderia|rey|de barra para ropa)|jabon de ropa"),
  T("lavaplatos", "lavaplatos", "lavaplatos|lavavajillas|lava loza|lavaloza|jabon (?:lavaplatos|loza|para platos|lavavajillas)|axion|detergente (?:para )?(?:platos|loza)"),
  T("jabon_cuerpo", "jabon_cuerpo", "jabon(?:es)?|geles? de (?:ducha|bano)|body wash|gel de ducha|gel ducha|jabon liquido|jabon intimo|jabon antibacterial|jabon de manos"),
  T("crema_corporal", "crema_cuerpo", "aceite (?:\\w+ )?corporal|cremas? (?:corporal(?:es)?|para (?:manos|cuerpo|pies)|de manos|humectante|hidratante corporal)|lociones?|body lotion|humectante|manteca corporal|aceite corporal|vaselina|crema hidratante"),
  T("crema_facial", "crema_facial", "jabon (?:facial|para (?:el )?rostro)|limpiador(?:es)? facial(?:es)?|cremas? faciales?|serum|suero facial|limpiador facial|contorno de ojos|desmaquillante|agua micelar|tonico|mascarillas? facial(?:es)?|gel limpiador|exfoliante|crema antiedad|crema antiarrugas|hidratante facial|acido hialuronico"),
  T("protector_solar", "solar", "protector(?:es)? solar(?:es)?|bloqueador(?:es)?|filtro solar|sunscreen|bronceador|after sun|loci[oó]n solar"),
  T("pasta_dental", "higiene_bucal", "cremas? dental(?:es)?|pastas? dental(?:es)?|dentifricos?|gel dental|blanqueador dental"),
  T("enjuague_bucal", "higiene_bucal", "enjuagues? bucal(?:es)?|listerine|colutorios?|enjuague"),
  T("cepillo_dental", "higiene_bucal", "cepillos? (?:dental(?:es)?|de dientes)|hilo dental|palillos? dental(?:es)?|cepillo"),
  T("afeitado", "afeitado", "afeitar|rasuradoras?|espuma de afeitar|cuchillas?|gillette|crema de afeitar|maquinas? de afeitar|after shave|prestobarba"),
  T("toalla_higienica", "higiene_femenina", "toallas? (?:higienicas?|sanitarias?)|protectores? diarios?|tampones?|copa menstrual|toalla nosotras|nosotras|kotex|toallas? intimas?"),
  T("panal", "panales", "panales|panal|calzones? de entrenamiento|pants? desechables?|huggies|pequenin"),
  T("toallitas_humedas", "toallitas", "toallitas? humedas?|toallas? humedas?|pañitos? humedos?|panitos? humedos?|wipes?"),
  T("papel_higienico", "papel", "papel higienico|papel hig"),
  T("papel_cocina", "papel", "papel (?:de )?cocina|servilletas?|toallas? de cocina|toallas? cocina|rollos? de cocina|toallas? absorbentes?|papel absorbente|paño absorbente"),
  T("perfume", "perfume", "perfumes?|colonias?|eau de (?:parfum|toilette|cologne)|fragancias?|body splash|agua de colonia|parfum"),
  T("maquillaje", "maquillaje", "labial(?:es)?|bases? liquidas?|base de maquillaje|mascara de pestanas?|rubor|sombras?|delineador(?:es)?|correctores?|polvo compacto|maquillaje|brillo labial|iluminador|pestañina|pestanina|rimel|bb cream|cc cream|lapiz de (?:labios|cejas|ojos)|cejas"),
  T("labial_cuidado", "labial_cuidado", "balsamos? labial(?:es)?|protector(?:es)? labial(?:es)?|balsamo|lip balm|bálsamo de labios|balsamo de labios|manteca de cacao"),
  T("esmalte", "esmalte", "esmaltes?|removedor de esmalte|quita esmalte|quitaesmalte|acetona"),
  T("algodon", "accesorio_higiene", "algodon(?:es)?|cotonetes?|copitos?|hisopos?|discos? desmaquillantes?|palillos? de algodon"),
  T("repelente", "repelente", "repelentes?|insecto"),
  T("talco", "talco", "talcos?|polvos? (?:para pies|corporal|de talco)|antitranspirante en polvo"),
  // --- cleaning
  T("detergente", "detergente", "detergentes?|ariel|fab|persil|dersa|rey|jabon ropa|detergente liquido|lavadora"),
  T("suavizante", "suavizante", "suavizantes?|suavitel|downy|enjuague para ropa|acondicionador de telas|suavizante de telas"),
  T("blanqueador", "blanqueador", "blanqueador(?:es)?|cloro|clorox|limpido|hipoclorito|lejia|desmanchador de ropa"),
  T("quitamanchas", "quitamanchas", "quitamanchas?|vanish|desmanchador(?:es)?"),
  T("limpiavidrios", "limpiador", "limpiavidrios|limpia vidrios|limpia cristales?|limpiador de vidrios"),
  T("limpiador_bano", "limpiador", "limpiador(?:es)? (?:de )?(?:bano|sanitario|inodoro)|destapa ca(?:n|ñ)erias?|sapolio|limpia sanitarios?|limpiador de baños?"),
  T("desinfectante", "limpiador", "desinfectantes?|limpiadores? (?:multiusos?|de pisos?|liquido|desinfectante|antibacterial)|limpia pisos?|pinesol|fabuloso|mr musculo|mr\\.? musculo|multiusos?|desengrasante|cera (?:para )?pisos?|ambientador desinfectante|lysol|limpiador"),
  T("insecticida", "insecticida", "insecticidas?|raid|matamoscas?|cucarachas?|mata cucarachas?|mata hormigas?|veneno|trampas?"),
  T("ambientador", "ambientador", "ambientadores?|aromatizantes?|glade|air wick|velas? aromaticas?|velas?|difusores?|desodorante ambiental|desodorante de ambiente|aromatizador"),
  T("esponja", "utensilio", "esponjas?|estropajo|fibras?|bayetillas?|panos?|trapos?|trapero|escobas?|traperos?|mechas?|cepillo de lavar"),
  T("bolsa", "bolsa", "bolsas? (?:de )?(?:basura|plasticas?|para basura|ziploc|para alimentos|biodegradables?)|ziploc|papel aluminio|papel vinilpel|papel film|vinipel|envoltura"),
  // --- supplements
  T("proteina", "suplemento_deportivo", "proteinas?|whey|isolate|mass gainer|gainer|caseina|proteina vegetal|prote[ií]na"),
  T("creatina", "suplemento_deportivo", "creatina|bcaa|aminoacidos?|glutamina|pre entreno|pre-entreno|quemador(?:es)? de grasa|carnitina|l-carnitina"),
  T("colageno", "suplemento", "colageno|collagen|biotina"),
  T("omega", "suplemento", "omega|aceite de pescado|krill|dha"),
  T("probiotico", "suplemento", "probioticos?|prebioticos?|lactobacillus|fibra soluble"),
  T("mineral", "suplemento", "magnesio|zinc|calcio|hierro|potasio|selenio|yodo|multimineral"),
  T("vitamina", "suplemento", "vitaminas?|multivitaminicos?|vitamina [a-ek]|complejo b|vitamin"),
  T("melatonina", "suplemento", "melatonina|valeriana|ashwagandha|triptofano|5-htp|gaba"),
];

const GENERIC_LEAF = new Set(["otros", "otras", "varios", "productos", "producto", "marketplace", "snacks", "snack", "bebidas", "despensa", "supermercado", "mercado",
  "alimentos", "alimentos y bebidas", "desayuno", "general", "colombiana", "productos colombianos", "bebidas colombiana", "bebidas y snacks", "salud y belleza", "hogar",
  "dulces y chocolates", "pasabocas y dulces", "nuevos", "ofertas", "promociones", "mascotas", "belleza", "cuidado personal", "aseo", "limpieza", "salud", "lacteos", "bebidas mezcladas",
  "bebidas, snacks y dulces", "cafeteria", "panaderia", "panaderia fresca", "congelados", "licores", "vinos y licores", "farmacia", "bebe", "bebes", "infantil", "natural", "naturales"]);

export const norm = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/&gt;/g, ">").replace(/[^a-z0-9+&%./,>\-\s]/g, " ").replace(/\s+/g, " ").trim();

const BOUND = (re) => new RegExp(`(?:^|[^a-z0-9])(${re})(?![a-z0-9])`, "g");
const COMPILED = TYPES.map((t) => ({ ...t, rx: BOUND(t.re) }));
const BY_KEY = new Map(TYPES.map((t) => [t.key, t]));
// leading marketing filler that must not hide the head noun
const FILLER = /^(?:oferta|promo(?:cion)?(?: \d{4})?|prom|combo|pack|paquete|caja(?: de [a-z]+)?|nuevo|nueva|super|mega|bono|2x1|3x2)\b\s*/;

/** Earliest keyword in a normalised text; ties -> longer match. */
function headType(text) {
  let t = text;
  for (let i = 0; i < 2; i++) t = t.replace(FILLER, "");
  let best = null;
  for (const c of COMPILED) {
    c.rx.lastIndex = 0;
    let m;
    while ((m = c.rx.exec(t))) {
      const word = m[1];
      const idx = m.index + (m[0].length - word.length);
      if (!best || idx < best.idx || (idx === best.idx && word.length > best.len)) best = { key: c.key, idx, len: word.length };
      break;   // first occurrence per type is enough
    }
  }
  return best ? refine(best.key, t) : null;
}
// the head noun is right, but a qualifier elsewhere in the name picks the sub-type
const REFINE = [
  ["galleta", /saladas?|saltin|cracker|tosti|\bsoda\b|\bde sal\b/, "galleta_salada"],
  ["leche", /\b(?:polvo|instantane)/, "leche_polvo"],
  ["leche", /saboriz|chocolat|fresa|vainilla|milo|cafe|arequipe/, "leche_saborizada"],
];
function refine(key, t) { for (const [k, rx, to] of REFINE) if (key === k && rx.test(t)) return to; return key; }

export function leafOf(category) {
  const raw = String(category ?? "");
  if (!raw || /^[a-z]{2}:/.test(raw.trim()) && !raw.includes("/")) return null;     // OFF "en:breakfasts" tags
  const parts = norm(raw.replace(/^[a-z]{2}:/i, "")).split(/\s*(?:\/|>)\s*/).filter(Boolean);
  if (parts.length < 2) return null;
  return parts[parts.length - 1];
}

const PET_RX = /(?:^|[^a-z0-9])(perros?|caninos?|cachorros?|gatos?|felinos?|gatitos?|mascotas?|dogs?|cats?|kitten)(?![a-z0-9])/;
/** -> { key, source: "name" | "category" | "leaf", family } or null when nothing sensible can be said. */
export function ptypeOf(p) {
  const name = norm(p?.name);
  let byName = name ? headType(name) : null;
  const pet = name.match(PET_RX) || norm(p?.category).match(PET_RX);
  if (pet && byName !== "arena_gato") byName = /gat|felin|cat|kitten/.test(pet[1]) ? "mascota_gato" : "mascota_perro";
  if (byName) return { key: byName, source: "name", family: BY_KEY.get(byName).family };
  const leaf = leafOf(p?.category);
  if (!leaf) return null;
  const byCat = headType(leaf);
  if (byCat) return { key: byCat, source: "category", family: BY_KEY.get(byCat).family };
  if (GENERIC_LEAF.has(leaf) || leaf.length < 4) return null;
  return { key: "cat:" + leaf.replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""), source: "leaf", family: null, leaf };
}

export const ptypeKey = (p) => ptypeOf(p)?.key ?? null;
export const familyTypes = (family) => (family ? TYPES.filter((t) => t.family === family).map((t) => t.key) : []);

/**
 * SQL prefilter for a ptype: a Postgres regex over translate(lower(name), accents) that is a SUPERSET of the products
 * typed `key`; rows are re-checked in JS with ptypeKey so the earliest-keyword rule stays the single source of truth.
 * keys may be several (same type + family). Leaf-slug keys use a category LIKE instead (returned in `leafLike`).
 */
export function ptypeSqlFilter(keys) {
  const frags = [], leaves = [];
  for (const k of new Set(keys)) {
    if (k.startsWith("cat:")) { leaves.push(k.slice(4)); continue; }
    const t = BY_KEY.get(k);
    if (t) frags.push(t.re);
  }
  const pattern = frags.length ? `(^|[^a-z0-9])(${frags.join("|")})([^a-z0-9]|$)` : null;
  return { pattern, leaves };
}
export const SQL_NAME_NORM = "translate(lower(p.name), 'áéíóúñü', 'aeiounu')";
