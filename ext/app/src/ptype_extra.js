// Second pass for products src/ptype.js leaves without a family (tools/backfill_ptype.mjs only; the app does not import it,
// so scan results and alternatives are unchanged). Conservative: a product stays unclassified when the signals are weak.
import { norm } from "./ptype.js";

const BOUND = (re) => new RegExp(`(?:^|[^a-z0-9])(${re})(?![a-z0-9])`);
const rules = (list) => list.map(([family, key, re]) => ({ family, key, rx: BOUND(re) }));

// pharmacy: dosage form together with a strength, or a drug-only form
const FORM = BOUND("tabletas?|tabl?|tab|capsulas?|caps?|comprimidos?|grageas?|jarabe|suspension|ampollas?|gotas|inyectable|ovulos?|supositorios?|unguento|elixir|crema|solucion|gel|polvo|sobres?|spray|inhalador|parches?");
const STRENGTH = /[0-9] ?(?:mg|mcg|ug|ui)(?![a-z])/;
const DRUG_ONLY = BOUND("ovulos?|supositorios?|grageas?|oftalmic[oa]s?|otic[oa]s?|inyectable|jeringa prellenada|tabletas recubiertas|comprimidos recubiertos|capsulas? de liberacion|susp(?:ension)? oral|solucion oral|gotas nasales");

// words that make a "tablet/capsule with mg" a supplement, not a drug
const SUPP = BOUND("glucosamina|condroitina?|spirulina|espirulina|maca|moringa|propoleo|isoflavonas?|coenzima|co ?q ?10|resveratrol|curcuma|ginkgo|ginseng|alcachofa|valeriana|garcinia|chlorella|clorela|sen|noni|cartilago|levadura de cerveza|polen|jalea real|luteina|astaxantina|ashwagandha|suplemento|supplements?|gummy|gummies");

const DRUG_CATEGORY = /(?:^|[^a-z])(medicinas y medicamentos|rx medicamentos|genericos medicamentos|otc medicamentos|linea o\.?t\.?c|medicamentos?(?! dispositivos)|eticos|droga blanca|fitotepareuticos y homeopaticos|gripa-?tos)(?![a-z])/;
const DRUG_LEAF = new Set(["dolor", "sistema-nervioso", "sistema-circulatorio", "aparato-digestivo", "medicamentos-con-formula-medica", "antibioticos",
  "gripa-tos", "gripa-y-tos", "gripe-y-resfriado", "estomago", "formulados", "aparato-respiratorio", "antiinfecciosos", "antineoplasicos",
  "aparato-cardiovascular", "cardiovascular", "sistema-cardiovascular", "aparato-locomotor", "aparato-genito-urinario", "hormonales", "analgesicos",
  "antiparasitarios", "oftalmicos", "sistema-sanguineo", "alergias", "colesterol", "diabetes", "gastrico", "disfuncion-erectil", "botiquin-otc", "anticonceptivos"]);

const inn = "acetaminofen|ibuprofeno|naproxeno|diclofenaco|losartan|valsartan|irbesartan|telmisartan|amlodipino|enalapril|atorvastatina|rosuvastatina|lovastatina|metformina|vildagliptina|sitagliptina|levotiroxina|omeprazol|esomeprazol|lansoprazol|amoxicilina|ampicilina|azitromicina|claritromicina|cefalexina|ciprofloxacina|doxiciclina|dicloxacilina|clindamicina|metronidazol|albendazol|fluconazol|aciclovir|clotrimazol|ketoconazol|betametasona|dexametasona|prednisolona|desonida|loratadina|desloratadina|cetirizina|fexofenadina|clorfeniramina|montelukast|tramadol|meloxicam|etoricoxib|metocarbamol|pregabalina|gabapentina|sertralina|fluoxetina|escitalopram|quetiapina|carvedilol|metoprolol|hidroclorotiazida|furosemida|sildenafil|tadalafilo|isotretinoina|trimebutina|metoclopramida|hioscina|betahistina|levocetirizina|nimesulida|ivermectina|warfarina|rivaroxaban|apixaban|clopidogrel|alopurinol|colchicina|nitazoxanida|secnidazol|loperamida|bisacodilo|lactulosa|ambroxol|bromhexina|dextrometorfano|salbutamol|fluticasona|mometasona|budesonida|terbinafina|nistatina|mupirocina|gentamicina|neomicina";

// store category decides first (these stores file whole aisles under one label)
const CATEGORY = [
  ["ropa", "ropa", /^ropa y accesorios$|^dama$|^caballero$/], ["juguete", "juguete", /^jugar y aprender$/],
  ["bebe_accesorio", "bebe_accesorio", /^(?:para comer|para dormir|pasear|bano|salud y seguridad)$/],
  ["fiesta", "fiesta", /^celebraciones$/], ["agro_jardin", "agro_jardin", /^(?:jardineria|semillas jardin|fertilizantes agro|control de plagas y enfermedades agro|herramientas agroindustriales)$/],
  ["tecnologia", "tecnologia", /tecnologia$/],
  ["dispositivo_medico", "dispositivo_medico", /dispositivos medicos$|^agujas medicas$|^equipos de fisioterapia$/],
];

const NAME = rules([
  // cosmetics / personal care written in other languages or with typos
  ["solar", "protector_solar", "sunscreen|sun screen|protetor solar|fotoprotector|asoleador|anthelios|uveblock|spf ?[0-9]+|fps ?[0-9]+"],
  ["cabello", "shampoo", "shampo|shampooing|champoo|xampu"],
  ["cabello", "tratamiento_capilar", "termoprotector|ampolleta|anti ?hair ?loss|tratamiento (?:anticaida|capilar)"],
  ["crema_facial", "crema_facial", "creme contour|contour des yeux|crema (?:para )?(?:el )?contorno|agua micelar|contorno de ojos|gel moussant"],
  ["crema_cuerpo", "crema_corporal", "crema anti ?estrias|crema (?:\\w+ )?antiestrias|body cream|locion corporal"],
  ["maquillaje", "maquillaje", "primer|base de polvo|polvo suelto|lip gloss|gloss|pestanas postizas|brocha (?:de )?maquillaje|corrector|brow"],
  ["utensilio_belleza", "utensilio_belleza", "brocha|pincel|encrespador|cortaunas|cortacuticula|alicate|lima (?:para )?(?:pies|unas)|peine|peinilla|cosmetiquera|sacapuntas"],
  ["electro_belleza", "electro_belleza", "plancha (?:para (?:el )?cabello|titanio|de pelo|alisadora)|secador(?: de (?:pelo|cabello))?|rizador|maquina (?:de )?(?:cortar|corte|motilar)|depiladora"],
  // health
  ["dispositivo_medico", "dispositivo_medico", "jeringa|gasas?|venda(?!val)|esparadrapo|micropore|microporo|cateter|sonda|canula|tensiometro|termometro|nebulizador|curas|apositos?|tapabocas?|guantes? (?:de )?(?:latex|nitrilo|vinilo|examen)|guante latex|prueba de embarazo|rodillera|munequera|cabestrillo|faja|aguja (?:hipodermica|insulina)|bajalenguas"],
  ["salud_sexual", "salud_sexual", "preservativos?|condon(?:es)?|lubricante intimo|gel lubricante"],
  // apparel, baby, home, toys
  ["ropa", "ropa", "conjunto|pijama|vestido|camiseta|camisilla|camisa|blusa|brasier|bralette|panty|panties|boxer|medias?|calcetin(?:es)?|pantymedia|pantalon|jeans?|legg?ings?|sudadera|chaqueta|buzo|bermuda|short|enterizo|mameluco|batola|bata|sandalias?|zapatos?|baletas?|valeta|tenis|braga|cachetero|gorros?|mitones|bikini|body (?:nina|nino|bebe|manga)|cinturon"],
  ["bebe_accesorio", "bebe_accesorio", "tetero|biberon|chupo|tetina|babero|mordedor|rasca ?encias|coche (?:paseador|cuna|para bebe|de bebe)|corral|cuna|cargador (?:de )?bebe|panalera|caminador|sonajero|banera|cambiador|lonchera|cobija"],
  ["mueble_hogar", "mueble_hogar", "colchon|colchoneta|sofa|closet|escritorio|gabinete|mueble|butaco|biblioteca|mesa|silla|cama|almohada|cojin|espejo|organizador|cajonero|sabana"],
  ["cocina_hogar", "cocina_hogar", "olla|sarten|caldero|vajilla|cuchillo|cuchara|espumadera|colador|exprimidor|licuadora|sanduchera|cafetera|chocolatera|bandeja|termo|recipiente|vaso (?:desechable|termico|antigoteo)|plato (?:plano|hondo|pando)"],
  ["juguete", "juguete", "peluche|muneca|muneco|juguete|volqueta|pelota|scooter|pista|rompecabezas"],
  ["electro_hogar", "electro_hogar", "lampara|linterna|bombillo|ventilador|aspiradora?|nevera|congelador|estufa|bateria|pilas?|audifonos|cable (?:usb|micro)|bascula"],
  ["papeleria_fiesta", "papeleria_fiesta", "cuaderno|album|bolsa regalo|globos?|velitas?|papel regalo|pegante"],
  // pets
  ["mascota_otro", "mascota_otro", "antipulgas|comedero (?:para )?(?:mascotas?|perros?|gatos?)|rascador|kong|arnes"],
  // food written in forms the first pass misses
  ["carne", "carne", "tocineta|muslos?|filete de (?:res|cerdo|pollo)|contramuslos?|pernil|ternera|pavo"],
  ["pescado_marisco", "pescado_marisco", "langostinos?|camaron(?:es)?|tilapia|mojarra|bagre|trucha|calamar|mariscos|filete de (?:pescado|merluza)"],
  ["verdura_fruta", "verdura_fruta", "papa (?:criolla|pastusa|r12)|tomates?|cebollas?|ajo (?:en )?(?:malla|x|pelado)|lechuga|mandarina|aguacate|arandanos?|physalis|uchuva|zanahoria|platano (?:verde|maduro)|limon tahiti|banano|manzanas?|brocoli|coliflor|espinaca|cilantro|pimenton"],
  ["bebida_azucarada", "jugo", "pulpa(?: de)?"],
  ["panaderia_dulce", "ponque", "chocoramo|rosquillas?|mogolla|achiras?"],
  ["confiteria", "confiteria", "trolli|nucita|frunas|halls|trident|millows|bom bom"],
  // supplements
  ["suplemento", "suplemento_otro", "suplemento (?:dietario|nutricional)|glucosamina|spirulina|espirulina|moringa|isoflavonas?|coenzima|ginkgo|sambucus|ensure|glucerna|ensoy|pediasure"],
]);

const HEAD_ONLY = new Set(["carne", "pescado_marisco", "verdura_fruta", "bebida_azucarada"]);

const LEAF = {
  "verdura_fruta": ["verduras-y-hortalizas", "frutas", "verduras", "hortalizas", "verduras-y-tuberculos", "pulpa-y-fruta-congelada", "verduras-congeladas"],
  "pescado_marisco": ["mariscos", "pescaderia", "pescado-congelado", "pescado-fresco", "pescados-y-mariscos", "pescado-y-mariscos", "langostinos"],
  "carne": ["carnes-especiales", "pollos", "ternera", "pavo", "tocineta", "filetes-especiales"],
  "bebe_accesorio": ["accesorios-de-aseo-bebe", "teteros-y-tetinas", "coche-paseador", "sillas-de-carro-para-bebe", "panalera", "caminadores", "coche-travel-system", "entretenedor-bebe", "coche-cuna", "cuna-para-bebe", "coche-compacto", "silla-de-comedor", "chupo", "gimnasios-y-tapetes", "mecedoras-y-columpios", "rascaencias", "banera-para-bebe", "bacinillas-y-reductores", "cargadores-para-bebe", "coches-dobles", "extractor-y-protector-de-lactancia", "monitores-para-bebe", "coches-para-bebe", "coches-y-paseadores", "coche-tres-ruedas", "esterilizador-y-calentador", "corrales-y-cunas", "teteros-y-chupos", "moviles-para-bebe", "chupos", "repuesto-chupo-bebe", "biberones-dosificadores", "sillas-para-auto", "barandas"],
  "cocina_hogar": ["platos-vasos-y-utensilios", "termos", "cubiertos", "platos"],
  "desechable": ["desechables", "vasos-desechables", "papeles-desechables"],
  "mueble_hogar": ["sillas-comedores", "accesorios-de-bano", "toallas-y-cortinas", "papel-de-colgadura", "canecas-y-basureros", "baldes"],
  "tabaco": ["vapeadores-y-otros", "cigarrillos"],
  "ferreteria": ["impermeabilizante-en-frio", "impermeabilizante-en-caliente", "ceras-y-sellantes"],
  "dispositivo_medico": ["insumos-medicos", "dispositivos-medicos", "vendas", "ostomias", "instrumental-medico", "equipos-medicos", "gasas", "apositos", "terapia-respiratoria", "accesorios-ortopedicos"],
  "flores": ["flores-y-plantas", "flores"],
  "hielo": ["hielo"],
};
const LEAF_FAMILY = new Map(Object.entries(LEAF).flatMap(([f, ls]) => ls.map((l) => [l, f])));
const INN = BOUND(inn);

/**
 * p: { name, category, cum } (cum = barcode matched in the INVIMA medicine register CUM). main: ptypeOf(p) (null or family-less).
 * -> { key, family, source } or null. A "cat:<leaf>" key is kept; only its family is filled.
 */
export function extraType(p, main = null) {
  const name = norm(p?.name), cat = norm(p?.category);
  const out = (family, key, source) => ({ family, key: main?.key ?? key, source: main?.source ?? source });
  if (p?.cum) return out("medicamento", "medicamento", "invima_cum");
  if (name) {
    const drugish = (FORM.test(name) && STRENGTH.test(name)) || DRUG_ONLY.test(name);
    if (SUPP.test(name) && !INN.test(name)) { if (FORM.test(name) && STRENGTH.test(name)) return out("suplemento", "suplemento_otro", "extra"); }
    else if (DRUG_CATEGORY.test(cat) && (drugish || INN.test(name))) return out("medicamento", "medicamento", "extra");
    else if (INN.test(name) && (FORM.test(name) || STRENGTH.test(name))) return out("medicamento", "medicamento", "extra");
    else if (drugish && (!cat || DRUG_CATEGORY.test(cat))) return out("medicamento", "medicamento", "extra");
  }
  if (name && SUPP.test(name) && !INN.test(name) && /(?:^|[^a-z])(spirulina|espirulina|moringa|sambucus|isoflavonas?|glucosamina)(?![a-z])/.test(name)
    && !/(?:^|[^a-z])(crema|shampoo|gel|locion|jabon)(?![a-z])/.test(name)) return out("suplemento", "suplemento_otro", "extra");
  const leaf = main?.key?.startsWith("cat:") ? main.key.slice(4) : null;
  if (leaf && DRUG_LEAF.has(leaf) && name && (STRENGTH.test(name) || FORM.test(name) || INN.test(name))) return out("medicamento", "medicamento", "extra");
  if (leaf && LEAF_FAMILY.has(leaf)) return out(LEAF_FAMILY.get(leaf), null, "leaf");
  for (const [family, key, rx] of CATEGORY) if (rx.test(cat)) return out(family, key, "extra");
  if (!name) return null;
  let best = null;
  const topical = /(?:^|[^a-z])(crema|shampoo|gel|locion|serum|jabon|mascarilla|polvo compacto|labial)(?![a-z])/.test(name);
  for (const r of NAME) {
    if (r.family === "suplemento" && topical) continue;
    const m = r.rx.exec(name);
    if (!m) continue;
    const idx = m.index + m[0].length - m[1].length;
    if (HEAD_ONLY.has(r.family) && idx !== 0) continue;
    if (!best || idx < best.idx || (idx === best.idx && m[1].length > best.len)) best = { r, idx, len: m[1].length };
  }
  return best ? out(best.r.family, best.r.key, "extra") : null;
}
